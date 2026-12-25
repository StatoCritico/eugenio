"""Clima e meteo › «Download anni tipo» (24/12/2026): pagina, menu e, in Chromium con una risposta finta dell'API, richiesta con le
scelte, collegamenti ai file, file vecchi tolti quando cambia una scelta, errori leggibili, telefono."""
from __future__ import annotations

import functools
import json
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

QUI = Path(__file__).resolve().parents[1]
SITO = QUI / "sito"
sys.path.insert(0, str(QUI))
import costruisci_pagine as C  # noqa: E402

RISPOSTA = {"istat": "099014", "comune": "Rimini", "anni": [2016, 2025], "scelte": {"inclinazione": 30, "azimut": 0}, "orizzonte": [],
            "mensile": {k: [10.0] * 12 for k in ("ghi", "dhi", "gti", "t", "t_min", "t_max", "ur", "vento", "pioggia", "gg20")}, "vento_da": [5, 5, 10, 10, 10, 40, 10, 10],
            "anno": {"ghi": 1518, "dhi": 650, "gti": 1794, "gg20": 1889, "pioggia": 816, "giorni_pioggia": 105, "t": 16.4, "t_min": 1.1, "t_max": 33.6},
            "giorni": {"ghi": [4.0] * 365, "t": [15.0] * 365, "t_min": [10.0] * 365, "t_max": [20.0] * 365}, "note": ["nota di prova"], "avviso": "Anno sintetico"}


def test_pagina_e_menu():
    t = (C.PARTI / "testata.html").read_text(encoding="utf-8")
    clima = next(g for g in C.gruppi_menu(t) if g["id"] == "clima")
    assert clima["voci"][-1] == {"pagina": "anni-tipo.html", "nome": "Download anni tipo", "tipo": ""}
    s = (SITO / "anni-tipo.html").read_text(encoding="utf-8")
    assert "<h1>Download anni tipo</h1>" in s and '<p class="gruppo-servizio">Clima e meteo</p>' in s and "sperimentale non ancora verificato" in s
    p = re.sub(r"\s+", " ", s)
    assert "non usa dati né tabelle di Meteonorm" in p and "non è collegato a Meteotest" in p and "CC BY 4.0" in p
    assert len(re.findall(r'href="anni-tipo.html" aria-current="page"', s)) == 2
    assert '<main class="strumento' in s and 'class="mappa-area"' in s and 'class="pannello"' in s
    assert re.search(r"divisore\.js.*minimappa\.js.*anni_tipo\.js", s, re.S)
    assert "file per PVsyst non è verificato" in p and "leggermente diversi da quelli di Meteonorm" in p and "alcuni punti percentuali" in p
    assert s.count("<div") == s.count("</div>")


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


@pytest.mark.parametrize("larghezza", [1366, 375])
def test_calcola_e_scarica(base, browser, larghezza):
    pg = browser.new_context(viewport={"width": larghezza, "height": 850}).new_page()
    errori, chieste = [], []
    pg.on("pageerror", lambda e: errori.append(str(e)))

    def api(r):
        u = urlparse(r.request.url)
        chieste.append((u.path, {k: v[0] for k, v in parse_qs(u.query).items()}))
        if "seme=9" in u.query:
            return r.fulfill(status=503, body=json.dumps({"detail": "dati non pronti"}), content_type="application/json")
        r.fulfill(json=RISPOSTA)
    pg.route("**/api/**", api)
    pg.goto(base + "anni-tipo.html")
    assert pg.is_hidden("#at-esito") and not pg.is_enabled("#at-decennio")
    pg.wait_for_selector("#at-comune option[value='099014']", state="attached")
    pg.click("#at-calcola")
    assert "Scegli prima un comune" in pg.inner_text("#at-messaggio") and not chieste
    pg.wait_for_selector(".minimappa")                                      # la piccola mappa d'Italia accanto al titolo
    clic = """() => [...document.querySelectorAll('#mappa path')].find(p => p.dataset.nome === 'Rimini').dispatchEvent(new MouseEvent('click', {bubbles: true}))"""
    pg.evaluate(clic)
    assert pg.input_value("#at-comune") == "099014" and pg.locator("#mappa path.scelto").count() == 1
    pg.evaluate(clic)                                                       # secondo clic: lo toglie
    assert pg.input_value("#at-comune") == "" and pg.locator("#mappa path.scelto").count() == 0
    pg.select_option("#at-comune", "099014")
    assert pg.locator("#mappa path.scelto").get_attribute("data-nome") == "Rimini"
    pg.click("details.at-scelte >> nth=0 >> summary")
    pg.fill("#at-inclinazione", "22,5")
    pg.select_option("#at-scenario", "ssp245")
    pg.click("#at-calcola")
    pg.wait_for_selector("#at-esito:not([hidden])")
    assert chieste == [("/api/anno-tipo/099014", {"inclinazione": "22.5", "scenario": "ssp245", "decennio": "2050"})]
    link = pg.get_attribute("a[data-formato=epw]", "href")
    assert "/api/anno-tipo/099014/file?" in link and "formato=epw" in link and "inclinazione=22.5" in link
    assert pg.locator("#at-file a").count() == 7 and pg.locator("#at-grafico-sole rect").count() >= 365
    assert "Sud-Ovest" in pg.inner_text("#at-cifre") and "816" in pg.inner_text("#at-cifre") and "Pioggia (mm)" in pg.inner_text("#at-tabella")
    assert "1.518" in pg.inner_text("#at-cifre") and "nota di prova" in pg.inner_text("#at-note")
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    pg.select_option("#at-periodo", "storico")
    assert pg.is_hidden("#at-esito") and not pg.is_enabled("#at-scenario") and "Calcola" in pg.inner_text("#at-messaggio")
    pg.click("details.at-scelte >> nth=1 >> summary")
    pg.select_option("#at-seme", "9")
    pg.click("#at-calcola")
    pg.wait_for_function("document.getElementById('at-messaggio').textContent.includes('dati non pronti')")
    assert pg.is_hidden("#at-esito") and pg.is_enabled("#at-calcola") and "scenario" not in chieste[-1][1]
    assert not errori, errori


def test_due_colonne_collegamento_e_altra_regione(base, browser):
    pg = browser.new_context(viewport={"width": 1366, "height": 850}).new_page()
    chieste = []
    pg.route("**/api/**", lambda r: (chieste.append(r.request.url), r.fulfill(json=RISPOSTA)))
    pg.goto(base + "anni-tipo.html?regione=19&comune=082053&inclinazione=20")
    pg.wait_for_selector("#at-esito:not([hidden])")
    assert pg.input_value("#at-comune") == "082053" and "/082053?" in chieste[0] and "inclinazione=20" in chieste[0]
    m, d = (pg.locator(x).bounding_box() for x in (".mappa-area", ".pannello"))
    assert m["x"] + m["width"] <= d["x"] + 1 and pg.locator(".divisore").count() == 1
    pg.wait_for_timeout(900)
    assert "comune=082053" in pg.url and "regione=19" in pg.url
    pg.click(".minimappa path[data-cod='08']", force=True)                  # clic sulla piccola mappa d'Italia
    pg.wait_for_selector("#at-comune option[value='099014']", state="attached")
    pg.wait_for_timeout(900)
    assert "regione=08" in pg.url and "comune=" not in pg.url and pg.input_value("#at-inclinazione") == "20" and len(chieste) == 1
