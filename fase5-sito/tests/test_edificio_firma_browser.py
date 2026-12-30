"""Consumi, firma energetica e priorità › «Firma con la temperatura» nel browser (Chromium headless, Playwright):

- curva d'esempio sintetica: controllo dei dati, firma, durata, consumo normalizzato, dichiarazione «inventati»;
- curva dell'utente con il meteo del comune (serie finta con parametri noti), file mai inviato al server;
- periodi non possibili spenti con il motivo, bollette, modello scelto a mano, punti lontani esclusi solo su richiesta;
- la firma mensile contro i gradi giorno dà gli stessi numeri di prima; senza dati «—» e il motivo, mai zero;
- CSV, corpo del report, collegamento, temi, 1366 e 375 px senza scorrimento di lato."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

from test_mappe_browser import base, browser  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fase14-trattamento-aria"))
from aria import firma as F  # noqa: E402

DA, A = F.da_civile(2024, 1, 1, 0), F.da_civile(2026, 1, 1, 0)
N = (A - DA) // F.ORA
P = "window.EUGENIO_FIRMA_PAGINA"


def _temperatura():
    g = (DA / F.ORA + np.arange(N)) / 24
    giorno = np.floor(g + 1 / 24)
    return np.round(14 - 11 * np.cos(2 * np.pi * (giorno - 20) / 365.25) + 3 * np.sin(giorno * 1.7), 1)     # costante nel giorno


T = _temperatura()


def _curva(guasti=()):
    r = np.random.default_rng(2)
    med = np.array([T[i] for i in range(N)])
    y = 20 + 1.5 * np.maximum(0, 15 - med) + r.normal(0, 0.3, N)
    righe = ["data_ora;kWh"]
    for i in range(N):
        ms = DA + i * F.ORA
        if i in guasti:
            continue
        d = F._data(ms // F.GIORNO)
        righe.append(f"{d:%Y-%m-%d} {ms % F.GIORNO // F.ORA:02d}:00Z;{y[i]:.3f}".replace(".", ","))
    return "\n".join(righe).encode()


def apri(browser, base, larghezza=1366, tema="scuro", coda="", meteo=True):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True, locale="it-IT")
    pg = ctx.new_page()
    pg.errori, pg.inviati = [], []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.on("request", lambda r: pg.inviati.append((r.method, r.url, r.post_data or "")))
    pg.route(lambda u: not u.startswith("http://127.0.0.1"), lambda r: r.abort())
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    pg.route(re.compile(r"^http://127\.0\.0\.1:\d+/edifici3d/"), lambda r: r.fulfill(status=404, body="{}"))
    if meteo:
        corpo = json.dumps({"istat": "099014", "comune": "Rimini", "inizio": "2023-12-31T23:00Z", "passo_h": 1, "n": int(N), "t": [int(round(x * 10)) for x in T], "ur": [70] * int(N),
                            "fonte": "serie finta di prova", "licenza": "—"})
        pg.route("**/api/psicro/serie/**", lambda r: r.fulfill(status=200, content_type="application/json", body=corpo))
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light')")
    pg.goto(base + "edificio-consumi.html" + coda)
    pg.wait_for_function(f"{P} && window.EUGENIO_EDIFICIO3D && window.EUGENIO_EDIFICIO3D.stato.pronto", timeout=30000)
    pg.wait_for_selector("html[data-collegamento-pronto]", state="attached", timeout=30000)
    return ctx, pg


def comune(pg):
    pg.fill("#fe-comune", "Rimini")
    pg.locator(".proposte-comuni li", has_text="Rimini").first.click()


def carica(pg, dati):
    pg.set_input_files("#fe-carica", {"name": "curva.csv", "mimeType": "text/csv", "buffer": dati})
    pg.wait_for_selector("#fe-file p", timeout=20000)


def periodo(pg, p):
    pg.check(f"input[name=fe-periodo][value={p}]")


def test_senza_dati_un_trattino_e_il_motivo(browser, base):
    ctx, pg = apri(browser, base)
    assert "—" in pg.inner_text("#fe-risultato") and "Carica una curva" in pg.inner_text("#fe-risultato")
    assert "—" in pg.inner_text("#fe-confronto") and pg.locator("#fe-scarica").is_hidden()
    assert pg.is_checked("input[name=fe-periodo][value=settimana]")
    pg.set_input_files("#fe-carica", {"name": "x.csv", "mimeType": "text/csv", "buffer": b"a;b\nc;d\n"})
    pg.wait_for_function("document.getElementById('fe-msg').textContent.startsWith('Curva non letta')")
    assert not pg.errori, pg.errori
    ctx.close()


def test_curva_dell_utente_con_parametri_noti(browser, base):
    ctx, pg = apri(browser, base)
    carica(pg, _curva(guasti=set(range(3000, 3010))))
    assert "Scrivi il comune" in pg.inner_text("#fe-risultato") and "kW" not in pg.inner_text("#fe-risultato")
    comune(pg)
    pg.wait_for_selector("#fe-risultato .fe-firma")
    periodo(pg, "giorno")
    f = pg.evaluate(f"(() => {{ const f = {P}.stato.ris.gruppi[0].F; return {{ m: f.modello, b: f.base, s: f.sh, t: f.th }}; }})()")
    assert f["m"] == "risc" and f["b"] == pytest.approx(20, abs=0.1) and f["s"] == pytest.approx(1.5, abs=0.02) and f["t"] == pytest.approx(15, abs=0.1)
    r = pg.locator("[data-controllo=mancanti]")
    assert r.get_attribute("data-esito") == "attenzione" and "10 ore" in r.inner_text()
    assert pg.locator("[data-controllo=unita]").get_attribute("data-esito") == "ok"
    # modello a mano
    pg.select_option("#fe-modello", "retta")
    assert "scelto da te" in pg.inner_text("#fe-risultato")
    pg.select_option("#fe-modello", "auto")
    # stesso consumo nei due anni: la differenza sta nell'incertezza o quasi
    k = pg.evaluate(f"{P}.stato.confronto.K")
    assert abs(k["percento"]) < 0.5
    # il file non esce dal browser
    assert all(m == "GET" for m, _, _ in pg.inviati) and any("/api/psicro/serie/099014?anni=10" in u for _, u, _ in pg.inviati)
    assert "firma_comune=099014" in pg.evaluate("EUGENIO_COLLEGAMENTO.aggiorna(); location.search") or pg.wait_for_function("location.search.includes('firma_comune=099014')")
    assert not pg.errori, pg.errori
    ctx.close()


def test_esempio_controlli_esclusioni_csv_e_report(browser, base):
    ctx, pg = apri(browser, base)
    pg.click("#fe-esempio")
    pg.wait_for_selector("#fe-risultato .fe-firma")
    assert "inventate" in pg.inner_text("#fe-file")
    esiti = {x.get_attribute("data-controllo"): x.get_attribute("data-esito") for x in pg.locator("[data-controllo]").all()}
    assert {k for k, v in esiti.items() if v == "attenzione"} == {"mancanti", "zeri", "anomali"}
    # niente si toglie da solo; escludere è una scelta
    assert pg.evaluate(f"{P}.stato.escluse.reduce((a, b) => a + b, 0)") == 0
    periodo(pg, "giorno")
    n = pg.evaluate(f"{P}.stato.ris.gruppi.map((g) => [g.tutti.length, g.F.n, g.L.size])")
    assert all(a == b for a, b, _ in n) and sum(x[2] for x in n) > 0
    pg.locator("#fe-lontani summary").click()
    pg.locator("#fe-lontani button").first.click()
    m = pg.evaluate(f"{P}.stato.ris.gruppi.map((g) => [g.tutti.length, g.F.n, g.L.size])")
    assert all(a - b == c for a, b, c in m)
    assert "lontano, escluso" in pg.evaluate(f"{P}.csvFirma()")
    pg.locator("[data-controllo=zeri] input").check()
    pg.locator("[data-controllo=anomali] input").check()
    assert pg.evaluate(f"{P}.stato.escluse.reduce((a, b) => a + b, 0)") == 73
    k = pg.evaluate(f"{P}.stato.confronto.K")
    assert k["percento"] == pytest.approx(-15, abs=1.5) and k["significativa"]
    # soglia della durata
    pg.fill("#fe-soglia", "20")
    pg.wait_for_function("document.getElementById('fe-durata-esito').textContent.startsWith('Sopra 20 kW')")
    with pg.expect_download() as d:
        pg.click("#fe-csv")
    t = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert "DATI SINTETICI" in t and "zeri lunghi (72 ore)" in t and "\nperiodo;inizio;" in t.replace("\r", "")
    c = pg.evaluate(f"{P}.corpo()")["firma_temperatura"]
    assert c["sintetico"] and "punti" not in c and len(c["controlli"]) == 11 and c["confronto"]["righe"]
    pg.check("#fe-con-valori")
    c = pg.evaluate(f"{P}.corpo()")
    assert len(c["immagini"]) == 2 and c["firma_temperatura"]["punti"]["righe"]
    assert not pg.errori, pg.errori
    ctx.close()


def test_bollette_e_voci_spente_con_il_motivo(browser, base):
    ctx, pg = apri(browser, base)
    comune(pg)
    pg.check("input[name=fe-fonte][value=bollette]")
    pg.locator("details.fe-bollette summary").click()
    mesi = F.periodi({"inizio": DA, "n": int(N), "v": 20 + 1.5 * np.maximum(0, 15 - T)}, T, periodo="mese")["punti"]
    pg.fill("#fe-bollette", "\n".join(f"{p['k'] // 12}-{p['k'] % 12 + 1:02d};{p['e']:.1f}".replace(".", ",") for p in mesi))
    pg.locator("#fe-bollette").blur()
    pg.wait_for_selector("#fe-risultato .fe-firma")
    for p in ("ora", "giorno", "settimana"):
        i = pg.locator(f"input[name=fe-periodo][value={p}]")
        assert i.is_disabled() and "un valore al mese" in i.locator("xpath=..").inner_text()
    assert pg.is_checked("input[name=fe-periodo][value=mese]") and "serve una curva" in pg.inner_text("#fe-durata-perche")
    f = pg.evaluate(f"(() => {{ const f = {P}.stato.ris.gruppi[0].F; return [f.modello, f.base, f.sh, f.n]; }})()")
    assert f[0] == "risc" and f[1] == pytest.approx(20, abs=0.6) and f[2] == pytest.approx(1.5, abs=0.15) and f[3] == 24
    # con la curva insieme alle bollette il totale si controlla
    carica(pg, _curva())
    assert pg.is_checked("input[name=fe-fonte][value=curva]") and pg.is_checked("input[name=fe-periodo][value=settimana]")
    pg.wait_for_selector("[data-controllo=bollette][data-esito=ok]")
    assert not pg.errori, pg.errori
    ctx.close()


def test_firma_mensile_come_prima(browser, base):
    """numeri della firma contro i gradi giorno, calcolati qui da capo"""
    ctx, pg = apri(browser, base, coda="?archivio=demo", meteo=False)
    d = json.loads((Path(__file__).resolve().parents[1] / "sito/dati/edifici3d/consumi_esempio.json").read_text(encoding="utf-8"))["mesi"]
    pg.evaluate("(() => { const E = window.EUGENIO_EDIFICIO3D, c = E.stato.indice.centro; E.scegli2d('E-DEMO', c[0], c[1]); })()")
    pg.wait_for_timeout(500)
    pg.evaluate("document.getElementById('passo-consumi').hidden = false")
    pg.click("#esempio-consumi")
    pg.wait_for_function("document.getElementById('consumi').value.length > 20")
    pg.click("#calcola-firma")
    pg.wait_for_selector("#firma table")
    b, a = np.polyfit([m["gg_esempio"] for m in d], [m["gas_smc"] for m in d], 1)
    f = pg.evaluate("(() => { const f = window.EUGENIO_EDIFICIO3D.stato.firma; return [f.base, f.pendenza, f.n]; })()")
    assert f == [pytest.approx(a), pytest.approx(b), len(d)]
    assert not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("tema", ["scuro", "chiaro"])
@pytest.mark.parametrize("larghezza", [1366, 375])
def test_larghezze_e_temi(browser, base, larghezza, tema):
    ctx, pg = apri(browser, base, larghezza, tema)
    pg.click("#fe-esempio")
    pg.wait_for_selector("#fe-risultato .fe-firma")
    for p in ("ora", "mese", "settimana"):
        periodo(pg, p)
        assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza
    fuori = pg.evaluate("""() => { const p = document.getElementById('passo-firma-t'), d = p.getBoundingClientRect().right + 1;
      return [...p.querySelectorAll('*')].filter((e) => e.getClientRects().length && !e.closest('.tabella-scorre, .proposte-comuni, svg, .solo-lettori') && e.getBoundingClientRect().right > d).map((e) => e.id || e.className || e.tagName); }""")
    assert not fuori, fuori
    assert not pg.errori, pg.errori
    ctx.close()


def test_collegamento_riapre_le_scelte(browser, base):
    ctx, pg = apri(browser, base, coda="?firma_comune=099014&firma_periodo=giorno&firma_giorni=separati&firma_modello=risc&firma_soglia_t=18")
    pg.wait_for_function(f"{P}.stato.comune && {P}.stato.comune.nome === 'Rimini'")
    assert pg.is_checked("input[name=fe-periodo][value=giorno]") and pg.input_value("#fe-giorni") == "separati" and pg.input_value("#fe-modello") == "risc" and pg.input_value("#fe-soglia-t") == "18"
    assert not pg.errori, pg.errori
    ctx.close()
