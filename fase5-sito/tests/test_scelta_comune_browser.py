"""Campo del comune che si scrive (sito/scelta_comune.js) nelle pagine con la mappa di una regione (25/12/2026, Paolo): tutta
Italia, qualunque regione sia sulla mappa; cambia qualcosa solo scegliendo un comune; niente ricarica della pagina."""
from __future__ import annotations

import functools
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
ARIA = ["aria-trasformazioni", "aria-ore", "aria-latenti", "aria-recuperatori"]
# pagina, campo, parametri in più
UNO = [("legge10", "#comune", ""), ("previsioni", "#comune", ""), *[(p, "#aria-comune", "&prova=1") for p in ARIA]]
SCELTO = "(document.querySelector('#mappa path.scelto') || {dataset: {}}).dataset.nome"


@pytest.fixture(scope="module")
def base():
    class Zitto(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Zitto, directory=str(SITO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"Chromium non disponibile: {e}")
        yield b
        b.close()


def _apri(browser, url, larghezza=1366):
    pg = browser.new_context(viewport={"width": larghezza, "height": 850}).new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route("**/api/**", lambda r: r.fulfill(status=503, json={"detail": "prova"}))
    pg.goto(url)
    return pg


def _scegli(pg, campo, nome):
    pg.fill(campo, nome)
    pg.locator(f"{campo}-proposte li", has_text=re.compile(rf"^{re.escape(nome)} \(")).first.click()


@pytest.mark.parametrize("larghezza", [1366, 375])
@pytest.mark.parametrize("pagina,campo,altro", UNO)
def test_comune_di_tutta_italia(base, browser, pagina, campo, altro, larghezza):
    pg = _apri(browser, base + f"{pagina}.html?regione=08{altro}", larghezza)
    pg.wait_for_function("document.querySelectorAll('#mappa path').length > 300")
    pg.evaluate("window.stessaPagina = true")
    _scegli(pg, campo, "Rimini")
    pg.wait_for_function(f"{SCELTO} === 'Rimini'")
    # scrivere senza scegliere non cambia niente
    pg.fill(campo, "palerm")
    pg.wait_for_selector(f"{campo}-proposte li[aria-selected=true]")
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert pg.locator(f"{campo}-proposte li").first.inner_text().startswith("Palermo (PA)")
    assert pg.evaluate(SCELTO) == "Rimini"
    pg.press(campo, "Escape")
    assert pg.input_value(campo) == "Rimini (RN)"
    # un comune di un'altra regione: mappa nuova, stessa pagina, indirizzo giusto
    _scegli(pg, campo, "Palermo")
    pg.wait_for_function(f"{SCELTO} === 'Palermo'")
    pg.wait_for_function("location.search.includes('comune=082053') && location.search.includes('regione=19')")
    assert pg.input_value(campo) == "Palermo (PA)" and pg.evaluate("window.stessaPagina") is True
    assert pg.locator("#mappa > svg").count() == 1 and pg.locator("#mappa path.scelto").count() == 1
    assert pg.locator("#mappa .italia-sfondo path.attiva").get_attribute("data-cod") == "19"
    indirizzo = pg.url
    # secondo clic sulla mappa: lo toglie anche dal campo
    pg.evaluate("document.querySelector('#mappa path.scelto').dispatchEvent(new MouseEvent('click', {bubbles: true}))")
    pg.wait_for_function("(c) => document.querySelector(c).value === ''", arg=campo)
    assert not pg.errori, pg.errori
    # il collegamento riapre lo stesso comune, anche senza la regione
    for u in (indirizzo, re.sub(r"regione=19&?", "", indirizzo)):
        pg = _apri(browser, u, larghezza)
        pg.wait_for_function(f"{SCELTO} === 'Palermo'")
        assert pg.input_value(campo) == "Palermo (PA)" and not pg.errori, pg.errori


@pytest.mark.parametrize("pagina,campo,altro", UNO)
def test_mappa_non_disponibile_resta_il_comune_di_prima(base, browser, pagina, campo, altro):
    pg = _apri(browser, base + f"{pagina}.html?regione=08{altro}")
    pg.route("**/dati/mappa/19.json*", lambda r: r.fulfill(status=503, body=""))
    pg.wait_for_function("document.querySelectorAll('#mappa path').length > 300")
    _scegli(pg, campo, "Rimini")
    pg.wait_for_function(f"{SCELTO} === 'Rimini'")
    _scegli(pg, campo, "Palermo")
    pg.wait_for_function("(c) => document.querySelector(c).value === 'Rimini (RN)'", arg=campo)
    assert pg.evaluate(SCELTO) == "Rimini" and pg.evaluate("window.EUGENIO.regione") == "08"
    _scegli(pg, campo, "Cesena")                                          # e la pagina funziona ancora
    pg.wait_for_function(f"{SCELTO} === 'Cesena'")
    assert not pg.errori, pg.errori


@pytest.mark.parametrize("pagina,campo", [("legge10", "#comune"), ("previsioni", "#comune")])
def test_piccola_mappa_senza_ricaricare(base, browser, pagina, campo):
    pg = _apri(browser, base + f"{pagina}.html?regione=08")
    pg.wait_for_function("document.querySelectorAll('#mappa path').length > 300")
    pg.evaluate("window.stessaPagina = true")
    _scegli(pg, campo, "Rimini")
    pg.wait_for_function(f"{SCELTO} === 'Rimini'")
    pg.click(".minimappa path[data-cod='19']", force=True)
    pg.wait_for_function("[...document.querySelectorAll('#mappa path')].some((p) => p.dataset.nome === 'Palermo' && !p.dataset.cod)")
    pg.wait_for_function("location.search.includes('regione=19') && !location.search.includes('comune=')")
    assert pg.input_value(campo) == "" and pg.locator("#mappa path.scelto").count() == 0 and pg.evaluate("window.stessaPagina") is True
    assert not pg.errori, pg.errori


def test_previsioni_ricerca_del_comune_in_tutta_italia_e_calcolo_fermo(base, browser):
    pg = _apri(browser, base + "previsioni.html?regione=08&cosa=clima")
    pg.wait_for_function("document.querySelectorAll('#mappa path').length > 300")
    pg.fill("#cerca", "Palermo")
    pg.click("#risultati button")
    pg.wait_for_function(f"{SCELTO} === 'Palermo'")
    assert pg.is_enabled("#calcola") and pg.locator("#mappa .segnaposto").count() == 1 and "Palermo" in pg.inner_text("#comune-scelto")
    # mentre si apre la mappa di un altro comune non si calcola per quello di prima
    attesa = []
    pg.route("**/dati/mappa/03.json*", lambda r: attesa.append(r))
    _scegli(pg, "#comune", "Milano")
    pg.wait_for_function("document.getElementById('calcola').disabled")
    while not attesa:
        pg.wait_for_timeout(50)
    attesa[0].continue_()
    pg.wait_for_function(f"{SCELTO} === 'Milano'")
    assert pg.is_enabled("#calcola") and not pg.errori, pg.errori


def test_dati_storici_comuni_di_regioni_diverse(base, browser):
    pg = _apri(browser, base + "dati.html?regione=08")
    pg.wait_for_function("document.querySelectorAll('#mappa path').length > 300")
    pg.evaluate("document.getElementById('area-comuni').hidden = false; for (let e = document.getElementById('area-comuni'); e; e = e.parentElement) e.hidden = false")
    for nome in ("Faenza", "Palermo"):
        _scegli(pg, "#cerca-comune", nome)
        pg.wait_for_function("document.getElementById('cerca-comune').value === ''")
    chip = lambda: pg.locator("#comuni-scelti .comune-chip").all_inner_texts()   # noqa: E731
    assert chip() == ["Faenza (RA)", "Palermo (PA)"]
    pg.fill("#cerca-comune", "Palermo")
    pg.wait_for_selector("#cerca-comune-proposte li:has-text('già scelto')")
    pg.press("#cerca-comune", "Enter")
    assert chip() == ["Faenza (RA)"] and not pg.errori, pg.errori


def test_rete_elettrica_comune_di_un_altra_regione(base, browser):
    pg = _apri(browser, base + "rete-elettrica.html?prova=1&regione=08")
    pg.wait_for_function("window.EUGENIO_RETE_PAGINA && window.EUGENIO_RETE_PAGINA.st.pronta === '08'", timeout=30000)
    _scegli(pg, "#cerca-comune-rete", "Palermo")
    pg.wait_for_function("window.EUGENIO_RETE_PAGINA.st.scelto === '082053'", timeout=30000)
    assert pg.evaluate("window.EUGENIO_RETE_PAGINA.st.regione") == "19" and pg.input_value("#cerca-comune-rete") == "Palermo (PA)"
    assert "Palermo (PA)" in pg.inner_text("#scheda-comune") and "comune=082053" in pg.url and not pg.errori, pg.errori
