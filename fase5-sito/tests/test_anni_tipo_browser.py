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


PRONTA = "(n) => [...document.querySelectorAll('#mappa path')].some((p) => p.dataset.nome === n)"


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
    pg.wait_for_function(PRONTA, arg="Rimini")
    pg.click("#at-calcola")
    assert "Scegli prima un comune" in pg.inner_text("#at-messaggio") and not chieste
    pg.wait_for_selector(".minimappa")                                      # la piccola mappa d'Italia accanto al titolo
    clic = """() => [...document.querySelectorAll('#mappa path')].find(p => p.dataset.nome === 'Rimini').dispatchEvent(new MouseEvent('click', {bubbles: true}))"""
    pg.evaluate(clic)
    pg.wait_for_function("document.getElementById('at-comune').value === 'Rimini (RN)'")
    assert pg.locator("#mappa path.scelto").count() == 1
    pg.evaluate(clic)                                                       # secondo clic: lo toglie
    pg.wait_for_function("document.getElementById('at-comune').value === ''")
    assert pg.locator("#mappa path.scelto").count() == 0
    pg.fill("#at-comune", "rimini")
    pg.press("#at-comune", "Enter")
    pg.wait_for_selector("#mappa path.scelto")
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
    assert pg.input_value("#at-comune") == "Palermo (PA)" and "/082053?" in chieste[0] and "inclinazione=20" in chieste[0]
    m, d = (pg.locator(x).bounding_box() for x in (".mappa-area", ".pannello"))
    assert m["x"] + m["width"] <= d["x"] + 1 and pg.locator(".divisore").count() == 1
    pg.wait_for_timeout(900)
    assert "comune=082053" in pg.url and "regione=19" in pg.url
    pg.click(".minimappa path[data-cod='08']", force=True)                  # clic sulla piccola mappa d'Italia
    pg.wait_for_function(PRONTA, arg="Rimini")
    pg.wait_for_timeout(900)
    assert "regione=08" in pg.url and "comune=" not in pg.url and pg.input_value("#at-comune") == "" and pg.input_value("#at-inclinazione") == "20" and len(chieste) == 1


def test_elenco_dei_comuni_allineato_alle_mappe():
    d = json.loads((SITO / "dati/mappa/comuni.json").read_text(encoding="utf-8"))
    assert len(d["comuni"]) == len(d["regioni"]) == 20 and sum(map(len, d["comuni"].values())) > 7800
    for cod, comuni in d["comuni"].items():
        m = json.loads((SITO / f"dati/mappa/{cod}.json").read_text(encoding="utf-8"))
        assert sorted(tuple(c[:3]) for c in comuni) == sorted((c["istat"], c["nome"], c["prov"]) for c in m["comuni"]), cod


def test_comune_scritto_in_tutta_italia(base, browser):
    """25/12/2026, Paolo: si scrive liberamente, non solo nella regione scelta, e cambia qualcosa solo scegliendo un comune."""
    pg = browser.new_context(viewport={"width": 1366, "height": 850}).new_page()
    chieste, errori = [], []
    pg.on("pageerror", lambda e: errori.append(str(e)))
    pg.route("**/api/**", lambda r: (chieste.append(r.request.url), r.fulfill(json=RISPOSTA)))
    pg.goto(base + "anni-tipo.html?regione=08&comune=099014")
    pg.wait_for_selector("#at-esito:not([hidden])")
    pg.wait_for_timeout(700)
    pg.evaluate("window.stessaPagina = true")
    voci = lambda: pg.locator("#at-comune-proposte li").all_inner_texts()   # noqa: E731
    # scrivere senza scegliere: risultato, mappa e indirizzo restano; uscendo o con Esc torna il comune di prima
    pg.fill("#at-comune", "paler")
    pg.wait_for_selector("#at-comune-proposte li[aria-selected=true]")
    assert voci()[0].startswith("Palermo (PA)") and "Sicilia" in voci()[0]
    assert pg.is_visible("#at-esito") and "comune=099014" in pg.url and pg.locator("#mappa path.scelto").get_attribute("data-nome") == "Rimini"
    pg.press("#at-comune", "Escape")
    assert pg.input_value("#at-comune") == "Rimini (RN)" and pg.is_hidden("#at-comune-proposte")
    pg.fill("#at-comune", "zzzz")
    pg.wait_for_selector("#at-comune-proposte li.nessuna")
    pg.press("#at-comune", "Enter")
    pg.click("h1")
    assert pg.input_value("#at-comune") == "Rimini (RN)" and "comune=099014" in pg.url and pg.is_visible("#at-esito")
    # ricerca: accenti, apostrofi, parole incomplete, sigla
    for scritto, primo in (("roma", "Roma (RM)"), ("l aquila", "L'Aquila (AQ)"), ("LAQUILA", "L'Aquila (AQ)"), ("aglie", "Agliè (TO)"),
                           ("reggio em", "Reggio nell'Emilia (RE)"), ("castro le", "Castro (LE)"), ("torino", "Torino (TO)"), ("napoli", "Napoli (NA)")):
        assert pg.evaluate("async (t) => { const c = (await EUGENIO_SCELTA_COMUNE.cerca(t))[0]; return `${c.nome} (${c.prov})`; }", scritto) == primo
    # comune di un'altra regione: la mappa cambia senza ricaricare la pagina e le altre scelte restano
    pg.click("details.at-scelte >> nth=0 >> summary")
    pg.fill("#at-inclinazione", "35")
    pg.fill("#at-comune", "palermo")
    pg.click("#at-comune-proposte li >> nth=0")
    pg.wait_for_function("(document.querySelector('#mappa path.scelto') || {dataset: {}}).dataset.nome === 'Palermo'")
    assert pg.is_hidden("#at-esito") and "Palermo (PA): premi" in pg.inner_text("#at-messaggio") and pg.input_value("#at-inclinazione") == "35"
    pg.wait_for_timeout(700)
    assert "regione=19" in pg.url and "comune=082053" in pg.url and pg.evaluate("window.stessaPagina") is True and len(chieste) == 1
    assert pg.locator("#mappa svg").count() == 1 and pg.locator("#mappa .italia-sfondo path.attiva").get_attribute("data-cod") == "19"
    pg.click("#at-calcola")
    pg.wait_for_selector("#at-esito:not([hidden])")
    assert "/082053?" in chieste[-1] and "inclinazione=35" in chieste[-1]
    # frecce: la seconda proposta
    pg.fill("#at-comune", "san giovanni")
    pg.wait_for_selector("#at-comune-proposte li >> nth=1")
    secondo = pg.locator("#at-comune-proposte li >> nth=1").inner_text().split(")")[0] + ")"
    pg.press("#at-comune", "ArrowDown")
    pg.press("#at-comune", "Enter")
    pg.wait_for_function("(t) => document.getElementById('at-messaggio').textContent.startsWith(t)", arg=secondo)
    assert not errori, errori


def test_mappa_non_disponibile_resta_il_comune_di_prima(base, browser):
    pg = browser.new_context(viewport={"width": 1366, "height": 850}).new_page()
    pg.route("**/api/**", lambda r: r.fulfill(json=RISPOSTA))
    pg.route("**/dati/mappa/19.json*", lambda r: r.fulfill(status=503, body=""))
    pg.goto(base + "anni-tipo.html?regione=08&comune=099014")
    pg.wait_for_selector("#at-esito:not([hidden])")
    pg.fill("#at-comune", "palermo")
    pg.wait_for_selector("#at-comune-proposte li[aria-selected=true]")
    pg.press("#at-comune", "Enter")
    pg.wait_for_function("document.getElementById('at-messaggio').textContent.includes('non si carica')")
    pg.wait_for_function("document.getElementById('at-comune').value === 'Rimini (RN)'")
    assert pg.is_enabled("#at-calcola") and pg.locator("#mappa path.scelto").get_attribute("data-nome") == "Rimini"
