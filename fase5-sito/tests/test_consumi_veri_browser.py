"""Pagina Consumi nel browser (02/01/2027): letture con le date, fiducia, stagioni, potenza del generatore, confronto, usi elettrici, classifica
dal file, firma mensile con mesi mancanti, indirizzo salvabile, report, telefono. Meteo finto con parametri noti, niente rete."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
from pathlib import Path

import pytest

from test_edificio_firma_browser import N, T, apri, carica, comune, periodo, _curva
from test_fv3d_browser import _clima
from test_mappe_browser import base, browser  # noqa: F401

Q = "window.EUGENIO_CONSUMI_PAGINA"
GIORNI = [float(T[24 * i + 12]) for i in range(N // 24)]           # media di ogni giorno civile dal 01/01/2024


def _consumo(a: dt.date, b: dt.date) -> float:
    """3 Smc al giorno più 2 per ogni grado sotto 15 °C, dal giorno a al giorno b escluso"""
    i = (a - dt.date(2024, 1, 1)).days
    return sum(3 + 2 * max(0, 15 - t) for t in GIORNI[i:i + (b - a).days])


def _letture():
    d = [dt.date(2024, 1, 1) + dt.timedelta(days=x) for x in (0, 25, 49, 80, 101, 130, 165, 200, 250, 285, 310, 333, 361, 389, 420, 447, 480, 520, 600, 640, 668, 700, 731)]
    return "\n".join(f"{a:%d/%m/%Y};{b - dt.timedelta(days=1):%d/%m/%Y};{_consumo(a, b):.1f}".replace(".", ",") for a, b in zip(d, d[1:]))


def _prepara(pg, vettore="gas"):
    comune(pg)
    pg.select_option("#fe-vettore", vettore)
    pg.check("input[name=fe-fonte][value=letture]")
    pg.fill("#fe-letture", _letture())
    pg.locator("#fe-letture").blur()
    pg.wait_for_selector("#fe-risultato .fe-firma")
    pg.wait_for_function(f"{Q}.stato.zona === 'E'")


def _rotta_clima(pg):
    pg.route("**/api/edifici/clima-orario/**", lambda r: r.fulfill(json=_clima(False)))


def test_letture_fiducia_stagioni_e_potenza(browser, base):  # noqa: F811
    ctx, pg = apri(browser, base)
    _prepara(pg)
    f = pg.evaluate("(() => { const f = EUGENIO_FIRMA_PAGINA.stato.ris.gruppi[0].F; return [f.base * 24, f.sh * 24, f.th, f.n]; })()")
    assert f[0] == pytest.approx(3, abs=1.5) and f[1] == pytest.approx(2, rel=0.08) and f[2] == pytest.approx(15, abs=0.7) and f[3] == 22
    assert "22 periodi letti" in pg.inner_text("#fe-letture-esito") and "Quanto fidarsi" in pg.inner_text("#co-fiducia")
    # 2024/25 è l'unico inverno completo
    t = pg.inner_text("#co-stagioni")
    assert "2024/25" in t and t.count("inverno non completo") == 2 and "a clima medio" in t
    # potenza: 2/24 Smc/h per grado × (15 + 2) × 9,525 × 0,9, mezza giornata, 10 %
    pg.fill("#co-tp", "-2")
    pg.fill("#co-ore", "12")
    pg.fill("#co-installata", "60")
    X = pg.evaluate(f"{Q}.stato.potenza.X")
    assert X["continua"] == pytest.approx(2 / 24 * 17 * 9.525 * 0.9, rel=0.06) and X["scelta"] == pytest.approx(2.2 * X["continua"])
    assert "60,0 kW" in pg.inner_text("#co-potenza") and "abbondante" in pg.inner_text("#co-potenza")
    # potere calorifico scritto dall'utente
    pg.locator("#co-poteri summary").click()
    pg.fill("[data-pci=gas]", "10")
    pg.locator("[data-pci=gas]").blur()
    assert pg.evaluate(f"{Q}.stato.potenza.X.continua") == pytest.approx(X["continua"] * 10 / 9.525)
    pg.wait_for_function("location.search.includes('poteri=gas%3A10') && location.search.includes('firma_ore=12')")
    assert "820" not in pg.evaluate("location.search") and all(m == "GET" for m, _, _ in pg.inviati)          # le letture non vanno nell'indirizzo né al server
    titoli = [s["titolo"] for s in pg.evaluate("EUGENIO_FIRMA_PAGINA.corpo().sezioni_edificio")]
    assert titoli[:3] == ["Quanto fidarsi della firma", "Stagione per stagione", "Potenza del generatore dal consumo vero"] and len(titoli) == len(set(titoli))
    # elettricità: senza COP niente potenza
    pg.select_option("#fe-vettore", "elettricita")
    assert "serve il COP" in pg.inner_text("#co-potenza")
    assert not pg.errori, pg.errori
    ctx.close()


def test_teleriscaldamento_in_mwh_e_curva(browser, base):  # noqa: F811
    ctx, pg = apri(browser, base)
    comune(pg)
    pg.select_option("#fe-vettore", "calore_mwh")
    pg.check("input[name=fe-fonte][value=letture]")
    pg.fill("#fe-letture", "01/01/2024;31/01/2024;4.170")
    pg.locator("#fe-letture").blur()
    pg.wait_for_function("document.getElementById('fe-letture-esito').textContent.includes('4.170 kWh')")
    carica(pg, _curva())
    a = pg.evaluate("EUGENIO_FIRMA_PAGINA.stato.S.v[5]")
    pg.select_option("#fe-vettore", "calore")
    assert pg.evaluate("EUGENIO_FIRMA_PAGINA.stato.S.v[5]") == pytest.approx(a / 1000)
    periodo(pg, "giorno")
    assert pg.evaluate(f"{Q}.stato.fiducia.voto").startswith("Firma buona")
    assert not pg.errori, pg.errori
    ctx.close()


def test_il_mio_consumo_e_normale(browser, base):  # noqa: F811
    ctx, pg = apri(browser, base)
    _rotta_clima(pg)
    pg.click("#no-calcola")
    assert "Mancano i consumi" in pg.inner_text("#no-msg")
    _prepara(pg)
    pg.fill("#no-netta", "150")
    pg.click("#no-calcola")
    assert "Scegli l'epoca" in pg.inner_text("#no-msg")
    pg.select_option("#no-epoca", "E12")
    pg.fill("#no-piani", "2")
    pg.click("#no-calcola")
    pg.wait_for_selector("#no-esito table")
    t = pg.inner_text("#no-esito")
    assert "del consumo atteso" in t and "731 giorni" in t and not re.search("NaN|undefined|Infinity", t)
    T_ = pg.evaluate(f"{Q}.stato.normale.T")
    assert T_["vero"] == pytest.approx(_consumo(dt.date(2024, 1, 1), dt.date(2026, 1, 1)) * 9.525, rel=1e-3) and T_["att"] > 0
    # scuola: compare il consumo misurato, con la fonte
    pg.select_option("#no-uso", "scuola")
    assert "Hai cambiato i dati" in pg.inner_text("#no-msg") and pg.inner_text("#no-esito") == ""
    pg.click("#no-calcola")
    pg.wait_for_selector("#no-esito table")
    assert "102,5 kWh/m²" in pg.inner_text("#no-esito") and pg.locator("#no-esito a[href*='rds-par2013-126']").count() == 1
    assert not pg.errori, pg.errori
    ctx.close()


def test_usi_elettrici_indirizzo_e_csv(browser, base):  # noqa: F811
    ctx, pg = apri(browser, base)
    pg.click("#us-tipiche")
    r = pg.locator("#us-tabella tbody tr").first
    for k, v in (("w", "1.000,5"), ("ore", "10"), ("giorni", "200"), ("quanti", "2")):
        r.locator(f"[data-campo={k}]").fill(v)
    pg.fill("#us-bolletta", "5000")
    assert "4.002" in pg.inner_text("#us-esito") and "80 %" in pg.inner_text("#us-esito") and "Manca qualcosa" in pg.inner_text("#us-esito")
    with pg.expect_download() as d:
        pg.click("#us-csv")
    t = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert "Luci;1000,5;10;200;2;4002" in t and "Fonte: EuGEnio" in t
    pg.wait_for_function("location.search.includes('usi=Luci')")
    coda = pg.evaluate("location.search")
    ctx.close()
    ctx, pg = apri(browser, base, coda=coda)
    pg.wait_for_function("document.getElementById('us-esito').textContent.includes('4.002')")
    assert not pg.errori, pg.errori
    ctx.close()


def test_classifica_dal_file(browser, base):  # noqa: F811
    ctx, pg = apri(browser, base)
    righe = ["nome;superficie;uso;comune;consumo_termico;unita_termico;combustibile;consumo_elettrico",
             "Scuola A;1000;scuola;Rimini;10000;mc;gas;20000", "Scuola B;1000;Scuola media;Rimini (RN);100;GJ;teleriscaldamento;15000",
             "Scuola C;1000;scuola;099014;5000;litri;gasolio;", "Ufficio;500;uffici;;3000;bidoni;;9000"]
    pg.set_input_files("#file-priorita", {"name": "sedi.csv", "mimeType": "text/csv", "buffer": "\n".join(righe).encode()})
    pg.wait_for_selector("#priorita table")
    s = {x["nome"]: x for x in pg.evaluate("EUGENIO_EDIFICIO3D.stato.priorita.righe")}
    assert s["Scuola A"]["termico"] == pytest.approx(95250) and s["Scuola B"]["termico"] == pytest.approx(100 / 0.0036) and s["Scuola C"]["termico"] == pytest.approx(5000 * 0.84 * 42.873 / 3.6)
    assert s["Ufficio"]["termico"] is None and s["Ufficio"]["elettrico"] == 9000 and "«bidoni» non riconosciuta" in pg.inner_text("#messaggio-priorita")
    assert s["Scuola A"]["gg"] == s["Scuola B"]["gg"] == s["Scuola C"]["gg"] > 2000 and s["Scuola A"]["gruppi"]["intensita"] == "scuola" and s["Scuola A"]["posto"] == 1
    assert "un solo vettore" in pg.inner_text("#priorita")
    assert not pg.errori, pg.errori
    ctx.close()


def test_firma_mensile_con_mesi_mancanti(browser, base):  # noqa: F811
    """Sette mesi di riscaldamento: l'anno si stima (1.000 + 5 × 10), non si moltiplica per 12/7."""
    gg = [430, 330, 260, 110, 0, 0, 0, 0, 0, 120, 260, 400]
    ctx, pg = apri(browser, base, coda="?archivio=demo", meteo=False)
    mesi = [{"mese": f"2025-{i + 1:02d}", "gg20": g, "giorni": 30} for i, g in enumerate(gg)]
    pg.route("**/api/edifici/gradi-giorno/**", lambda r: r.fulfill(json={"mesi": mesi, "fonte": "prova"}))
    pg.evaluate("(() => { const E = window.EUGENIO_EDIFICIO3D, c = E.stato.indice.centro; E.scegli2d('E-DEMO', c[0], c[1]); })()")
    pg.wait_for_timeout(800)
    pg.evaluate("""() => { const s = EUGENIO_EDIFICIO3D.stato; document.getElementById('passo-consumi').hidden = false; s.comune = { istat: '099014', nome: 'Rimini' }; s.superfici = { superficie_lorda: { valore: 1000 } }; }""")

    def calcola(l, unita="mc"):
        pg.fill("#unita-consumi", unita)
        pg.fill("#consumi", "\n".join(f"2025-{m:02d};{10 + gg[m - 1] * 0.5:.1f}" for m in l))
        pg.evaluate("document.getElementById('firma').innerHTML = ''")
        pg.click("#calcola-firma")
        pg.wait_for_selector("#firma table")
        return pg.evaluate("EUGENIO_EDIFICIO3D.stato.firma.anno")

    a = calcola([1, 2, 3, 4, 10, 11, 12])
    assert a["modo"] == "stima" and a["valore"] == pytest.approx(120 + 0.5 * sum(gg)) and "stimato con la firma" in pg.inner_text("#firma")
    pg.evaluate("document.getElementById('aggiungi-priorita').disabled = false; document.getElementById('aggiungi-priorita').click()")
    pg.wait_for_selector("#priorita table")
    s = pg.evaluate("EUGENIO_EDIFICIO3D.stato.priorita.righe[0]")
    assert s["termico"] == pytest.approx(a["valore"] * 9.525) and s["elettrico"] is None and s["gg"] > 2000
    a = calcola([12, 1, 2], "secchi")
    assert a["valore"] is None and "mancano 9 mesi" in pg.inner_text("#firma") and "non riconosciuta" in pg.inner_text("#firma")
    assert not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("tema", ["scuro", "chiaro"])
@pytest.mark.parametrize("larghezza", [1366, 375])
def test_telefono_e_temi(browser, base, larghezza, tema):  # noqa: F811
    ctx, pg = apri(browser, base, larghezza, tema)
    _rotta_clima(pg)
    _prepara(pg, "gpl_l")
    pg.evaluate("document.querySelectorAll('#passo-firma-t details').forEach((d) => { d.open = true; })")
    pg.fill("#co-installata", "60")
    pg.fill("#no-netta", "150")
    pg.select_option("#no-epoca", "E12")
    pg.click("#no-calcola")
    pg.wait_for_selector("#no-esito table")
    pg.click("#us-tipiche")
    assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza
    fuori = pg.evaluate("""() => ['passo-firma-t', 'passo-normale', 'passo-usi', 'passo-priorita'].flatMap((id) => { const p = document.getElementById(id), d = p.getBoundingClientRect().right + 1;
      return [...p.querySelectorAll('*')].filter((e) => e.getClientRects().length && !e.closest('.tabella-scorre, .proposte-comuni, svg, .solo-lettori') && e.getBoundingClientRect().right > d).map((e) => e.id || e.className || e.tagName); })""")
    assert not fuori, fuori
    cartella = os.environ.get("FOTO_CONSUMI")
    if cartella:
        for k in ("passo-firma-t", "passo-normale", "passo-usi", "passo-priorita"):
            pg.locator(f"#{k}").screenshot(path=f"{cartella}/{k}_{larghezza}_{tema}.png")
    assert not pg.errori, pg.errori
    ctx.close()


def test_edificio_della_mappa(browser, base):  # noqa: F811
    """Con un edificio scelto il confronto usa la sua geometria; la sede va in classifica con il gas sul potere calorifico inferiore"""
    from test_fv3d_browser import EE, S, _apri
    ctx, pg = _apri(browser, f"{base}edificio-consumi.html?archivio=demo")

    corpo = json.dumps({"istat": "099014", "comune": "Rimini", "inizio": "2023-12-31T23:00Z", "passo_h": 1, "n": int(N), "t": [int(round(x * 10)) for x in T], "ur": [70] * int(N), "fonte": "serie finta di prova", "licenza": "—"})
    pg.route("**/api/psicro/serie/**", lambda r: r.fulfill(status=200, content_type="application/json", body=corpo))
    pg.evaluate(f"(() => {{ const c = {S}.indice.centro; {EE}.scegli2d('E-DEMO', c[0], c[1]); }})()")
    pg.evaluate("document.getElementById('genera-3d').click()")
    pg.wait_for_function(f"{S}.corpi.length === 3 && {S}.geometria && !document.getElementById('passo-consumi').hidden", timeout=30000)
    assert pg.input_value("#no-forma") == "mappa" and pg.get_attribute("#no-netta", "placeholder")
    _prepara(pg)
    pg.select_option("#no-epoca", "E11")
    pg.click("#no-calcola")
    pg.wait_for_selector("#no-esito table")
    t = pg.inner_text("#no-esito")
    assert "geometria dell'edificio sulla mappa" in t and "più basso" in t and not re.search("NaN|undefined", t)
    pg.click("#esempio-consumi")
    pg.wait_for_function("document.getElementById('consumi').value.length > 20")
    pg.click("#calcola-firma")
    pg.wait_for_selector("#firma table")
    pg.click("#aggiungi-priorita")
    pg.wait_for_selector("#priorita table")
    r, anno = pg.evaluate(f"[{S}.priorita.righe[0], {S}.firma.anno]")
    assert anno["modo"] == "completo" and r["termico"] == pytest.approx(anno["valore"] * 9.525)
    c = pg.evaluate(f"{EE}.corpoReport()")
    titoli = [s["titolo"] for s in c["sezioni_edificio"]]
    assert "Il mio consumo è normale?" in titoli and "Classifica: consumi corretti per il clima" in titoli and len(titoli) == len(set(titoli)) and c["priorita"]["sedi"][0]["kwh_m2"] > 0
    if os.environ.get("FOTO_CONSUMI"):
        pg.locator("#passo-priorita").screenshot(path=os.environ["FOTO_CONSUMI"] + "/prio.png")
        pg.locator("#passo-consumi").screenshot(path=os.environ["FOTO_CONSUMI"] + "/mensile.png")
    assert not pg.errori, pg.errori
    ctx.close()
