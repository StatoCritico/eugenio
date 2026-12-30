"""Verifica UTA esistente nel browser (Chromium headless, Playwright; 30/12/2026): le cinque verifiche nei due temi, a 1366 e 375 px,
senza comune e con la serie di prova; cambi di dati, misure impossibili, collegamento, CSV e corpo del PDF. Si salta senza Chromium."""
from __future__ import annotations

import json
import re

import pytest
from test_aria_browser import SITO, base, browser  # noqa: F401  (fixture)

VERIFICHE = ["batteria", "ambiente", "recuperatore", "esterna", "ventilatore"]


def apri(browser, base, query="", tema="scuro", larghezza=1366):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900})
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light')")
    pg.goto(base + "aria-verifica.html" + query)
    pg.wait_for_selector("#ver-esito")
    return ctx, pg


def scrivi(pg, campo, valore):
    pg.fill(f"#ver-campi [data-campo={campo}]", valore)
    pg.wait_for_timeout(300)


@pytest.mark.parametrize("tema,larghezza", [("scuro", 1366), ("chiaro", 375)])
def test_cinque_verifiche_senza_comune(base, browser, tema, larghezza):
    ctx, pg = apri(browser, base, "", tema, larghezza)
    assert pg.evaluate("window.EUGENIO_ARIA_PAGINA.scelta.serie()") is None
    for v in VERIFICHE:
        pg.click(f"[data-verifica={v}]")
        pg.wait_for_timeout(150)
        assert pg.get_attribute(f"[data-verifica={v}]", "aria-pressed") == "true"
        assert pg.locator("#ver-schema svg").count() == 1 and pg.locator(".cifra").count() >= 3
        assert "±" in pg.locator("#aria-risultati").inner_text() and "NaN" not in pg.locator("main").inner_text()
        assert pg.locator("#ver-esito.errore").count() == 0
        assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza
    assert not pg.errori, pg.errori
    ctx.close()


def test_caldaia_pompa_di_calore_e_cambi(base, browser):
    ctx, pg = apri(browser, base)
    assert pg.input_value("[data-campo=w1]") == "70" and pg.input_value("[data-campo=n1]") == "45" and pg.input_value("[data-campo=n2]") == "40"
    r = pg.evaluate("window.EUGENIO_ARIA_PAGINA.risultati().r")
    assert 60 < r["nuova"]["quota"] < 90 and r["servono"]["V"] > r["attuale"]["V"] and r["servono"]["ranghi"] > 2
    assert "esempio" in pg.locator("#ver-esempio").inner_text()
    scrivi(pg, "n1", "70")
    scrivi(pg, "n2", "50")
    assert pg.evaluate("window.EUGENIO_ARIA_PAGINA.risultati().r.nuova.quota") == pytest.approx(100, abs=0.1)
    assert pg.locator("#ver-esempio").inner_text() == "" and pg.locator("#ver-esito.successo").count() == 1
    # bilancio che non chiude
    scrivi(pg, "W", "6.000")
    assert "non chiude" in pg.locator(".ver-avvisi").inner_text()
    # misura impossibile: niente «0 kW», ma il motivo
    scrivi(pg, "t2", "80")
    t = pg.locator("#aria-risultati").inner_text()
    assert "Risultato non disponibile" in t and "incrociano" in t and "0 kW" not in t
    scrivi(pg, "t2", "abc")
    assert pg.get_attribute("[data-campo=t2]", "aria-invalid") == "true" and "Manca" in pg.locator("#ver-esito").inner_text()
    pg.click("#ver-ripristina")
    assert pg.input_value("[data-campo=t2]") == "32"
    pg.select_option("#ver-tipo", "fredda")
    assert pg.evaluate("window.EUGENIO_ARIA_PAGINA.risultati().r.attuale.bagnata") is True
    # strumenti più precisi, incertezza più piccola
    prima = pg.evaluate("window.EUGENIO_ARIA_PAGINA.risultati().u.Q")
    pg.evaluate("document.querySelector('#ver-strumenti').open = true")
    pg.fill("[data-strumento=dT]", "0,1")
    pg.wait_for_timeout(400)
    assert pg.evaluate("window.EUGENIO_ARIA_PAGINA.risultati().u.Q") < prima
    assert not pg.errori, pg.errori
    ctx.close()


def test_misura_debole_della_quota_esterna(base, browser):
    ctx, pg = apri(browser, base, "?verifica=esterna")
    for c in ("cr", "ce", "cm"):
        scrivi(pg, c, "")
    scrivi(pg, "te", "18")
    scrivi(pg, "tm", "20,2")
    t = pg.locator(".ver-avvisi").inner_text()
    assert "non è affidabile" in t and "troppo piccola per questi strumenti" in t and pg.locator("#ver-esito.attenzione").count() == 1
    ctx.close()


def test_clima_collegamento_csv_e_pdf(base, browser):
    ctx, pg = apri(browser, base, "?prova=1&verifica=recuperatore")
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA.scelta.serie()", timeout=20000)
    pg.wait_for_timeout(500)
    assert "Dati sintetici di prova" in pg.locator(".ver-clima").inner_text()
    scrivi(pg, "tm", "15")
    pg.wait_for_timeout(600)
    assert "re_tm=15" in pg.url and "verifica=recuperatore" in pg.url
    with pg.expect_download() as dl:
        pg.click("#ver-csv")
    testo = open(dl.value.path(), encoding="utf-8-sig").read()
    assert testo.startswith("Fonte: EuGEnio") and "Mandata, dopo il recuperatore;15;°C;0,5" in testo and "Batteria" not in testo.split("Esito")[0]
    corpi = []
    pg.route("**/api/report?formato=pdf", lambda r: (corpi.append(r.request.post_data), r.fulfill(status=200, body="%PDF-1.4 prova", headers={
        "Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="verifica.pdf"'})))
    with pg.expect_download() as dl:
        pg.click("#ver-pdf")
    assert dl.value.suggested_filename == "verifica.pdf"
    doc = json.loads(corpi[0])
    assert [s["titolo"] for s in doc["sezioni"]] == ["Recuperatore", "Metodo e limiti"]
    assert any(b["tipo"] == "immagine" for b in doc["sezioni"][0]["blocchi"])
    url = pg.url
    ctx.close()
    ctx, pg = apri(browser, base, "?" + url.split("?", 1)[1].replace("prova=1", "p=1"))
    assert pg.input_value("[data-campo=tm]") == "15" and not pg.errori
    # server dei report assente: messaggio chiaro
    pg.click("#ver-pdf")
    pg.wait_for_selector("#ver-messaggio.errore")
    assert "CSV" in pg.locator("#ver-messaggio").inner_text()
    ctx.close()


def test_testi_puliti():
    for f in ("aria_verifica.js", "batterie_aria.js"):
        t = (SITO / f).read_text(encoding="utf-8")
        assert not re.search(r"\b(GME|EEX|PUN|Paolo|Edilclima|forum)\b", t, re.I), f
