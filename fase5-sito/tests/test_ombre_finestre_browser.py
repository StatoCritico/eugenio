"""Facciate e tetti del 02/01/2027 nel browser: ombre vicine, schermature per lato, elenco delle finestre, con e senza condizionatore, settimana
più calda, testo del tetto; stessi dati nelle altre pagine. Demo sintetica, rotte /api simulate. Si salta senza Playwright."""
from __future__ import annotations

import re

import pytest

from test_edifici_energia_browser import PAGINE, P, _apri_demo, _calcola, _campo
from test_fv3d_browser import EE
from test_mappe_browser import attendi, base, browser  # noqa: F401

O = "window.EUGENIO_OMBRE.stato"


def _segno(pg, segno, v):
    pg.evaluate("([s, v]) => { const e = document.querySelector(`[data-segno=\"${s}\"]`); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }", [segno, v])


def _premi(pg, id_):
    pg.evaluate("(i) => document.getElementById(i).click()", id_)


SOLE = f"(() => {{ const r = {P}.M.ris.r.soleSettori; return Object.fromEntries(Object.entries(r).map(([k, x]) => [k, x.estate])); }})()"


@pytest.mark.parametrize("pagina", PAGINE)
def test_campi_in_ogni_pagina(browser, base, pagina):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, pagina, "&epoca=E12&ombre=tutte.p120.s40_S.t150&schermi_tipo=S.te&schermi=S30")
    assert pg.evaluate(f"{O}.ombre") == {"tutte": {"sporto": 1.2, "sopra": 0.4}, "S": {"tenda": 1.5}}
    assert pg.input_value("#om-sporto") == "1.2" and "sud" in pg.text_content("#om-riepilogo").lower()
    assert pg.evaluate("document.querySelector('[data-segno=tS]').value") == "te" and pg.evaluate("document.querySelectorAll('#tabella-schermi tbody tr').length") >= 4
    inv = pg.evaluate(f"{P}.involucro().schermo")
    assert inv["S"] == 0.3 and inv["N"] == 0.6
    assert not pg.errori
    ctx.close()


def test_ombre_cambiano_il_sole_e_restano_nell_indirizzo(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "involucro")
    _campo(pg, "epoca", "E12")
    _calcola(pg)
    prima = pg.evaluate(SOLE)
    assert pg.evaluate(f"{P}.M.ris.b.sole.vetri") is None
    _campo(pg, "om-modello", "balcone")
    assert "Hai cambiato i dati" in pg.inner_text("#messaggio-energia")
    _calcola(pg)
    dopo = pg.evaluate(SOLE)
    assert all(dopo[s] <= prima[s] + 1e-6 for s in prima) and sum(dopo.values()) < 0.9 * sum(prima.values())
    assert "Quanto servono sporti, balconi e tende" in pg.inner_text("#risultati-energia")
    # solo un lato: gli altri restano senza ombre
    _premi(pg, "om-togli")
    _campo(pg, "om-lato", "S")
    _campo(pg, "om-tenda", "1,5" if pg.get_attribute("#om-tenda", "type") == "text" else "1.5")
    attendi(pg, "location.search.includes('ombre=S.t150')", 5000)
    _calcola(pg)
    solo = pg.evaluate(SOLE)
    diversi = [s for s in prima if abs(solo[s] - prima[s]) > 1]
    assert diversi == ["S"]
    c = pg.evaluate(f"{EE}.corpoReport()")
    assert any("tenda di 1,5 m" in t for s in c["sezioni_edificio"] for t in s["testi"])
    # lo stesso collegamento dà lo stesso sole nel Fabbisogno
    q = pg.evaluate("location.search")
    pg.goto(f"{base}/edificio-fabbisogno.html{q}")
    pg.wait_for_selector("html[data-collegamento-pronto]", state="attached", timeout=30000)
    attendi(pg, f"{EE}.stato.pronto && {EE}.stato.corpi.length > 0", 30000)
    _calcola(pg)
    assert pg.evaluate(SOLE)["S"] == pytest.approx(solo["S"], rel=1e-6)
    assert not pg.errori
    ctx.close()


def test_schermature_per_lato_e_gtot(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "involucro", "&epoca=E12")
    attendi(pg, "document.querySelector('[data-segno=tS]')", 10000)
    _segno(pg, "tS", "ta")
    assert pg.evaluate(f"{P}.involucro().schermo.S") == 0.2
    riga = "[...document.querySelectorAll('#tabella-schermi tbody tr')].find((r) => r.cells[0].textContent === 'sud').textContent"
    assert "rispettato" in pg.evaluate(riga)                                    # g 0,80 × 20 % = 0,16
    _segno(pg, "gS", "0.4")                                                     # dalla scheda: 0,40 / 0,80
    assert pg.evaluate(f"{P}.involucro().schermo.S") == pytest.approx(0.5) and "superato" in pg.evaluate(riga)
    attendi(pg, "location.search.includes('schermi=S50') && location.search.includes('schermi_tipo=S.ta')", 5000)
    _segno(pg, "tS", "")
    assert pg.evaluate(f"{P}.involucro().schermo") == 0.6
    assert not pg.errori
    ctx.close()


def test_elenco_finestre(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "involucro", "&epoca=E12")
    attendi(pg, f"{P}.M.facciate", 10000)
    f0 = pg.evaluate(f"(() => {{ const f = {P}.superfici().settori; return Object.fromEntries(Object.entries(f).map(([k, x]) => [k, x.vetrata])); }})()")
    _premi(pg, "elenco-aggiungi")
    _segno(pg, "n0", "4"); _segno(pg, "U0", "1.3"); _segno(pg, "g0", "0.5"); _segno(pg, "sch0", "te")
    attendi(pg, f"Math.abs({P}.superfici().settori.S.vetrata - 7.2) < 1e-6", 8000)                         # 4 × 1,2 × 1,5
    s = pg.evaluate(f"{P}.superfici().settori")
    assert all(s[k]["vetrata"] == pytest.approx(f0[k]) for k in f0 if k != "S")                            # gli altri lati non cambiano
    inv, tot = pg.evaluate(f"{P}.involucro()"), sum(x["vetrata"] for x in s.values())
    assert inv["U"]["finestra"] == pytest.approx((7.2 * 1.3 + (tot - 7.2) * 4.5) / tot) and inv["schermo"]["S"] == pytest.approx(0.3)
    assert pg.evaluate("document.querySelector('#tabella-finestre [data-settore=S]').disabled")
    with pg.expect_download() as d:
        _premi(pg, "elenco-csv")
    testo = open(d.value.path(), encoding="utf-8-sig").read()
    assert "0;S;1,2;1,5;4;1,3;0,5;tenda esterna a caduta" in testo and "CC BY 4.0" in testo
    _calcola(pg)
    assert pg.evaluate(f"{P}.M.ris.ed.superfici.S.vetrata") == pytest.approx(7.2)
    attendi(pg, "location.search.includes('elenco=0.S.120.150.4.130.50.te')", 5000)
    # spento: tornano le quote di prima
    _campo(pg, "elenco-usa", False)
    attendi(pg, f"Math.abs({P}.superfici().settori.S.vetrata - {f0['S']}) < 1e-6", 8000)
    # da file, con lati scritti a parole
    pg.set_input_files("#elenco-file", {"name": "f.csv", "mimeType": "text/csv", "buffer": "lato;larghezza_m;altezza_m;numero\nsud;1,0;2,0;3\nnord;1,0;1,0;2\nboh;1;1;1\n".encode()})
    attendi(pg, f"Math.abs({P}.superfici().settori.S.vetrata - 6) < 1e-6 && Math.abs({P}.superfici().settori.N.vetrata - 2) < 1e-6", 8000)
    assert "Lette 2 righe" in pg.text_content("#messaggio-elenco") and "riga 4" in pg.text_content("#messaggio-elenco")
    # riaperto dal collegamento: stesso risultato
    q = pg.evaluate("location.search")
    pg.goto(f"{base}/edificio-impianti.html{q}")
    attendi(pg, f"window.EUGENIO_EDIFICI_PAGINA && {P}.M.daElenco && Math.abs({P}.superfici().settori.S.vetrata - 6) < 1e-6", 30000)
    assert not pg.errori
    ctx.close()


def test_riempi_dal_3d_resta_vicino_ai_metri_disegnati(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "involucro", "&epoca=E12")
    attendi(pg, f"{P}.M.facciate", 10000)
    tot = f"Object.values({P}.superfici().settori).reduce((a, x) => a + x.vetrata, 0)"
    prima = pg.evaluate(tot)
    _premi(pg, "elenco-riempi")
    attendi(pg, f"{P}.M.daElenco && {P}.M.daElenco.size > 0", 8000)
    assert pg.evaluate(tot) == pytest.approx(prima, rel=0.06)
    assert not pg.errori
    ctx.close()


def test_con_e_senza_condizionatore(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "involucro", "&epoca=E12")
    for k, v in (("prezzo-gas", "1"), ("prezzo-el", "0.25"), ("tetto-costo", "15"), ("tetto-costo-verde", "60"), ("sopra", "freddo"), ("tetto-vincolo", "Nessun vincolo")):
        _campo(pg, k, v)
    _calcola(pg)
    assert "il sottotetto non ha volume" in pg.inner_text("#risultati-energia")                       # tetto piano della demo
    pg.evaluate(f"{EE}.stato.geometria.volume_sottotetto = 900")
    _calcola(pg)
    t = pg.inner_text("#risultati-energia")
    righe = pg.evaluate("[...document.querySelectorAll('#risultati-energia table')].find((t) => t.textContent.includes('Soffitta, massima')).innerText").split("\n")
    soffitta = {x.split("\t")[0]: int(x.split("\t")[-2]) for x in righe[1:]}
    assert soffitta["Ventilato dalle aperture"] < soffitta["Chiuso"]
    assert "di elettricità per il condizionatore" in t and "Freddo kWh" in t and "La settimana più calda" in t and "Sottotetto d'estate" in t
    assert pg.evaluate("document.querySelectorAll('#risultati-energia .grafico svg').length") >= 2
    rel = pg.input_value("#testo-tetto")
    assert "paragrafo 2.3, comma 3" in rel and "valore attuale netto in 20 anni" in rel and "Nessun vincolo" in rel and not re.search(r"NaN|undefined|null", rel + t)
    csv = pg.evaluate(f"{P}.M.csv.length")
    assert csv > 168
    _campo(pg, "condizionatore", "no")
    _calcola(pg)
    t = pg.inner_text("#risultati-energia")
    assert "la temperatura più alta dentro" in t and "non fanno risparmiare energia" in t and "Freddo kWh" not in t and "Elettricità kWh" not in t and "Ore troppo calde" in t
    assert "il beneficio estivo è di benessere" in pg.input_value("#testo-tetto") and not re.search(r"NaN|undefined|null", t)
    assert not pg.errori
    ctx.close()


def test_telefono(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "involucro", "&epoca=E12&sopra=freddo&ombre=tutte.p120&elenco=0.S.120.150.4.130.50.te", larghezza=375, altezza=800)
    pg.evaluate("document.querySelectorAll('.pannello details').forEach((d) => { d.open = true; })")
    _calcola(pg)
    assert pg.evaluate("document.documentElement.scrollWidth") <= 376
    assert not pg.errori
    ctx.close()
