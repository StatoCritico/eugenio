"""Statistiche › «Archivio normativo» (normativa.html, normativa.js; 01/01/2027, richiesta di Paolo).

Sui file: dati aggiornati alle fonti della fase 21, voce del menu, collegamenti https e http ben formati. In Chromium (si salta
se manca): schede, colori, riquadretto al passaggio del mouse, clic con pagine, atti e bollettino, indirizzo, 375 px.
"""
from __future__ import annotations

import functools
import json
import re
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parents[1]
SITO = QUI / "sito"
FASE = QUI.parent / "fase21-archivio-normativo"
DATI = json.loads((SITO / "dati/normativa/archivio.json").read_text(encoding="utf-8"))
PRONTA = "() => window.EUGENIO_NORMATIVA && window.EUGENIO_NORMATIVA.stato.pronto"


def test_dati_aggiornati():
    r = subprocess.run([sys.executable, str(FASE / "costruisci.py"), "--controlla"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_dati_coerenti():
    assert len(DATI["enti"]) == 21 and len(DATI["argomenti"]) >= 7
    for e in DATI["enti"].values():
        assert e["bur"].startswith("http") and e["sito"].startswith("http")
    for a in DATI["argomenti"]:
        assert set(a["regioni"]) == set(DATI["enti"])
        for cod, r in a["regioni"].items():
            assert all(k in DATI["atti"] for k in r["a"]) and set(r["l"]) <= set(r["a"])
            assert r["c"] != "V" or r.get("nota"), (a["id"], cod)
            assert not any(DATI["atti"][k]["s"] == "proposta" for k in r["l"])
    for k, x in DATI["atti"].items():
        assert x["e"] and (not x.get("u") or re.match(r"https?://[^\s]+$", x["u"])), k


def test_menu_e_pagina():
    t = (QUI / "parti/testata.html").read_text(encoding="utf-8")
    assert t.count('href="normativa.html"') == 2 and t.index('href="normativa.html"') > t.index('href="suolo.html"')
    s = (SITO / "normativa.html").read_text(encoding="utf-8")
    assert "Servizio sperimentale non ancora verificato" in s and "Francesco Bertozzi" in s and s.count('aria-current="page"') == 2
    assert 'id="archivio-normativo"' in (SITO / "metodo.html").read_text(encoding="utf-8")


class _Zitto(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Zitto, directory=str(SITO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            try:
                b = p.chromium.launch(channel="chrome")
            except Exception:
                pytest.skip("Chromium non disponibile")
        yield b
        b.close()


def apri(browser, base, query="", **kw):
    pg = browser.new_page(**kw)
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.goto(f"{base}/normativa.html{query}")
    pg.wait_for_function(PRONTA)
    return pg


def passa_sopra(pg, cod):
    """Un punto dentro la forma (il centro del riquadro può cadere fuori)."""
    x, y = pg.evaluate("""(c) => { const p = document.querySelector(`[data-cod="${c}"]`), b = p.getBBox(), m = p.getScreenCTM(), s = p.ownerSVGElement;
      for (let i = 1; i < 20; i++) for (let j = 1; j < 20; j++) { const q = s.createSVGPoint(); q.x = b.x + b.width * i / 20; q.y = b.y + b.height * j / 20;
        const t = q.matrixTransform(m); if (p.isPointInFill(q) && document.elementFromPoint(t.x, t.y) === p) return [t.x, t.y]; } return [0, 0]; }""", cod)
    pg.mouse.move(x, y)
    return x, y


def test_mappa_riquadretto_e_clic(browser, base):
    pg = apri(browser, base, "?argomento=termici", viewport={"width": 1400, "height": 900})
    assert pg.locator("#schede-norme [role=tab]").count() == len(DATI["argomenti"])
    assert pg.locator(".regioni-norme path").count() == 21 and pg.locator(".minimappa").count() == 0
    passa_sopra(pg, "08")
    t = pg.locator(".etichetta-mappa").inner_text()
    assert "Emilia-Romagna" in t and "Legge regionale: sì" in t and "CRITER" in t
    termici = [a for a in DATI["argomenti"] if a["id"] == "termici"][0]["regioni"]
    passa_sopra(pg, next(c for c, r in termici.items() if not r["l"] and r["c"] != "V" and c not in ("TN", "BZ")))
    assert "Legge regionale: no" in pg.locator(".etichetta-mappa").inner_text()
    x, y = passa_sopra(pg, "08")
    pg.mouse.click(x, y)
    s = pg.locator("#scheda-regione")
    assert pg.locator("#titolo-regione").inner_text() == "Emilia-Romagna"
    assert s.locator('a[href*="criter/normativa"]').count() == 1 and s.locator('a[href="https://bur.regione.emilia-romagna.it/"]').count() == 1
    assert s.locator(".atti-norme li").count() == len([a for a in DATI["argomenti"] if a["id"] == "termici"][0]["regioni"]["08"]["a"])
    pg.click("#scheda-accelerazione")
    passa_sopra(pg, "10")
    assert "Piano: approvato" in pg.locator(".etichetta-mappa").inner_text()
    pg.wait_for_function("() => location.search.includes('argomento=accelerazione') && location.search.includes('ente=08')")
    assert not pg.errori
    pg.close()


def test_tutti_gli_argomenti_e_gli_enti(browser, base):
    pg = apri(browser, base)
    n = pg.evaluate("""() => { const E = window.EUGENIO_NORMATIVA; let n = 0;
      for (const a of E.stato.dati.argomenti) { E.cambia(a.id); for (const c of Object.keys(E.stato.dati.enti)) { E.scegli(c);
        if (!document.querySelector("#scheda-regione .esito-norma") || /\\b(undefined|null)\\b/.test(document.querySelector("main").innerText)) throw a.id + c; n++; } } return n; }""")
    assert n == 21 * len(DATI["argomenti"]) and not pg.errori
    pg.close()


NOVITA = {"controllato": "2027-01-04", "fonti": 189, "lette": 121, "voci": [
    {"k": "03-dgr-6912-2026", "ente": "03", "arg": ["emissioni"], "t": "dgr", "e": "D.G.R. Lombardia 12 ottobre 2026, n. 6912", "data": "2026-10-12", "anno": 2026,
     "o": "<img src=x onerror=window.rotto=1> Monitoraggio del PRIA", "u": "https://www.regione.lombardia.it/x.pdf", "fonte": "PRIA", "trovato": "2027-01-04"},
    {"k": "z", "ente": "03", "arg": ["cer"], "t": "dgr", "e": "cattivo", "data": None, "anno": 2026, "o": "", "u": "javascript:alert(1)", "fonte": "x", "trovato": "2027-01-04"}]}


def test_aggiornamenti_pubblicati(browser, base):
    pg = browser.new_page(viewport={"width": 375, "height": 800})
    pg.route("**/normativa_novita/indice.json", lambda r: r.fulfill(json=NOVITA))
    pg.goto(f"{base}/normativa.html?argomento=termici")
    pg.wait_for_function(PRONTA)
    v = pg.locator("#novita-norme")
    assert v.locator("> li").count() == 1 and "non ancora controllato" in v.inner_text() and "12/10/2026" in v.inner_text()
    assert "04/01/2027, 121 fonti lette su 189" in pg.locator("#stato-novita-norme").inner_text()
    assert not pg.locator("#novita-altre").is_visible() and pg.locator("#filtri-novita").is_visible()
    assert pg.evaluate("window.rotto") is None and pg.evaluate("document.documentElement.scrollWidth") <= 375
    prima = pg.evaluate("EUGENIO_NORMATIVA.stato.dati.argomenti.find((a) => a.id === 'emissioni').regioni['03'].c")
    v.locator("button").click()                                  # la regione apre la sua scheda sull'argomento dell'atto
    assert pg.evaluate("[EUGENIO_NORMATIVA.stato.argomento, EUGENIO_NORMATIVA.stato.ente]") == ["emissioni", "03"]
    assert "D.G.R. Lombardia 12 ottobre 2026, n. 6912" in pg.locator("#scheda-regione").inner_text()
    assert prima == [a for a in DATI["argomenti"] if a["id"] == "emissioni"][0]["regioni"]["03"]["c"]
    pg.select_option("#novita-argomento", "luce")
    assert v.locator("> li").count() == 0 and "Nessun aggiornamento con questa scelta" in pg.locator("#stato-novita-norme").inner_text()
    pg.close()


def test_senza_aggiornamenti(browser, base):
    """Sul server un file che manca dà la pagina iniziale (try_files): la pagina deve reggere."""
    pg = browser.new_page()
    pg.route("**/normativa_novita/indice.json", lambda r: r.fulfill(body="<!doctype html><p>home</p>", content_type="text/html"))
    pg.goto(f"{base}/normativa.html")
    pg.wait_for_function(PRONTA)
    assert "non ha ancora pubblicato" in pg.locator("#stato-novita-norme").inner_text()
    pg.close()


def test_telefono(browser, base):
    pg = apri(browser, base, "?argomento=aree&ente=TN", viewport={"width": 375, "height": 800})
    assert pg.evaluate("document.documentElement.scrollWidth") <= 375
    assert "Legge provinciale: sì" in pg.locator("#scheda-regione").inner_text() and not pg.errori
    pg.close()
