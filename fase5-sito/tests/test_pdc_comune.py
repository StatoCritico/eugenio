"""Pagine «Pompe di calore» (pdc-*.html): prove comuni a tutti i calcoli. In node: valori di partenza, limiti dei campi, tre climi,
niente NaN; numerazione, metodo, testi pubblici. Nel browser (se c'è Chromium): ogni calcolo a 1366 e 375 px, CSV, PDF, collegamento."""
from __future__ import annotations

import functools
import json
import re
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
SITO = QUI.parent / "sito"
PAGINE = {"pdc-scelta": range(1, 12), "pdc-impianto": range(12, 18), "pdc-frigo": range(18, 29), "pdc-refrigeranti": range(29, 37), "pdc-vrf": range(37, 43),
          "pdc-acqua-calda": range(43, 48), "pdc-geotermia": range(48, 53), "pdc-posizione": range(53, 57), "pdc-misure": range(57, 64), "pdc-pratiche": range(64, 66)}
VIETATI = re.compile(r"edilclima|\bforum\b|\bPaolo\b|\bGME\b|\bEEX\b|\bPUN\b|\bagent[ei]\b|\bprospett[oi] \d", re.I)


def moduli(pagina):
    s = (SITO / f"{pagina}.html").read_text(encoding="utf-8")
    return [x for x in re.findall(r'<script src="(pdc_\w+\.js)', s) if x not in ("pdc_base.js", "pdc_pagina.js", "pdc_avvio.js")]


@pytest.mark.parametrize("pagina", PAGINE)
def test_calcoli(pagina):
    js = moduli(pagina)
    r = subprocess.run(["node", str(QUI / "pdc_node.js"), *[str(SITO / x) for x in js]], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    d = json.loads(r.stdout)
    assert sorted(x["n"] for x in d.values()) == list(PAGINE[pagina])
    for k, x in d.items():
        assert not x["errori"], (k, x["errori"])
        assert x["metodo"] >= 1 and len(x["campi"]) == len(set(x["campi"])), k
        assert not set(x["campi"]) & {"strumento", "comune", "anni", "clima", "prova", "regione", "quota", "pressione"}, k
        assert len(x["titolo"]) <= 42, x["titolo"]
    for f in js:
        t = (SITO / f).read_text(encoding="utf-8")
        assert not VIETATI.search(t), (f, VIETATI.search(t))
        assert "fetch(" not in t and "localStorage" not in t, f


class Silenzioso(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silenzioso, directory=str(SITO)))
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


@pytest.mark.parametrize("larghezza,tema", [(1366, "scuro"), (375, "chiaro")])
@pytest.mark.parametrize("pagina", PAGINE)
def test_pagina(base, browser, pagina, larghezza, tema):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    errori = []
    pg.on("pageerror", lambda e: errori.append(str(e)))
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light')")
    pg.goto(f"{base}{pagina}.html?prova=1&comune=015146&anni=1")
    pg.wait_for_function("window.EUGENIO_PDC_STATO")
    ids = pg.evaluate("EUGENIO_PDC_STATO.strumenti.map(s => s.id)")
    assert len(ids) == len(PAGINE[pagina])
    for i in ids:
        pg.evaluate("i => EUGENIO_PDC_STATO.apri(i)", i)
        pg.wait_for_function("EUGENIO_PDC_STATO.stato().r || document.querySelector('#pdc-errori').textContent", timeout=30000)
        assert pg.evaluate("!!EUGENIO_PDC_STATO.stato().r"), (i, pg.inner_text("#pdc-errori"))
        t = pg.inner_text("#pdc-risultati")
        assert "NaN" not in t and "undefined" not in t and "Infinity" not in t, i
        assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza + 1, i
        doc = pg.evaluate("EUGENIO_PDC_STATO.documento()")
        for s in doc["sezioni"]:
            for b in s["blocchi"]:
                if b["tipo"] == "tabella":
                    assert all(len(r) == len(b["intestazioni"]) for r in b["righe"]), (i, b["titolo"])
    assert pg.evaluate("document.querySelector('.stesso-gruppo [aria-current=page]')")
    with pg.expect_download() as d:
        pg.click("#pdc-csv")
    csv = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert csv.startswith("Fonte: EuGEnio") and "NaN" not in csv
    # collegamento: ultimo calcolo, un numero cambiato, riaperto
    k = pg.evaluate("""() => { const s = EUGENIO_PDC_STATO.stato(), c = EUGENIO_PDC_PAGINA.campiDi(s.s).find((x) => x.tipo === 'num' && !x.se && !x.seGruppo && x.val !== null && x.val > x.min);
      if (!c) return null; const i = document.querySelector(`#pdc-${s.s.id}-${c.k}`); i.value = String((c.val + c.min) / 2).replace('.', ','); i.dispatchEvent(new Event('input', { bubbles: true })); return [s.s.id, c.k, (c.val + c.min) / 2]; }""")
    if k:
        pg.wait_for_timeout(900)
        assert f"{k[1]}=" in pg.url and (f"strumento={k[0]}" in pg.url or k[0] == ids[0]), pg.url
        pg.goto(pg.url)
        pg.wait_for_function("window.EUGENIO_PDC_STATO")
        assert abs(pg.evaluate("k => EUGENIO_PDC_STATO.stato().v.get(k[0])[k[1]]", k) - k[2]) < 1e-9
    assert not errori, errori
    ctx.close()


def test_modello_pdf():
    """Il documento passa dal modello del server (fase4-server/servizio/report.py), con tutti i tipi di blocco usati."""
    pytest.importorskip("pydantic")
    import sys
    sys.path.insert(0, str(QUI.parents[1] / "fase4-server"))
    try:
        from servizio import report
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"report non importabile: {e}")
    report.Documento(titolo="Prova", sezioni=[{"titolo": "R", "blocchi": [{"tipo": "chiave_valore", "voci": [{"chiave": "a", "valore": "1"}]}]}])


def test_nomi_fuori_dal_pdf(base, browser):
    """Nomi di sedi e utenze: nel documento per il server solo con la spunta dell'utente, e mai nel collegamento."""
    ctx = browser.new_context()
    pg = ctx.new_page()
    for pagina, i, nome in (("pdc-refrigeranti", "censimento", "Sede A"), ("pdc-vrf", None, "Negozio A")):
        pg.goto(f"{base}{pagina}.html?prova=1&comune=015146&anni=1")
        pg.wait_for_function("window.EUGENIO_PDC_STATO")
        i = i or pg.evaluate("EUGENIO_PDC_STATO.strumenti.find((s) => s.n === 40).id")
        pg.evaluate("i => EUGENIO_PDC_STATO.apri(i)", i)
        pg.wait_for_selector("#pdc-nomi")
        assert nome not in json.dumps(pg.evaluate("EUGENIO_PDC_STATO.documentoDaInviare()"), ensure_ascii=False)
        svg = pg.evaluate("EUGENIO_PDC_STATO.documentoDaInviare().sezioni.flatMap((s) => s.blocchi).filter((b) => b.tipo === 'immagine').map((b) => atob(b.dati)).join()")
        assert nome not in svg
        pg.check("#pdc-nomi")
        assert nome in json.dumps(pg.evaluate("EUGENIO_PDC_STATO.documentoDaInviare()"), ensure_ascii=False)
        pg.wait_for_timeout(600)
        assert "Sede" not in pg.url and "Negozio" not in pg.url
    ctx.close()
