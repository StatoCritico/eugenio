"""Destratificazione nel browser (Chromium, serie sintetica ?prova=1): temi e larghezze, controlli, valori mancanti o
sbagliati, collegamento, CSV e documento del PDF. Si salta se Playwright o Chromium non ci sono."""
from __future__ import annotations

import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
RADICE = Path(__file__).resolve().parents[2]
SITO = RADICE / "fase5-sito" / "sito"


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
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"Chromium non disponibile: {e}")
        yield b
        b.close()


def apri(browser, base, tema="scuro", larghezza=1366, altro="", indirizzo=None):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light')")
    pg.goto(indirizzo or f"{base}aria-destratificazione.html?prova=1{altro}")
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA && EUGENIO_ARIA_PAGINA.risultati()", timeout=30000)
    pg.wait_for_timeout(700)
    return ctx, pg


def scrivi(pg, campo, valore):
    pg.fill(f"#de-{campo}", valore)
    pg.wait_for_timeout(350)


def caso(pg, tipo="hvls", quale="tipico"):
    return pg.evaluate(f"(() => {{ const r = EUGENIO_ARIA_PAGINA.risultati(); return r && r.tipi.{tipo}.casi.{quale}; }})()")


@pytest.mark.parametrize("tema,larghezza", [("scuro", 1366), ("chiaro", 1366), ("scuro", 375), ("chiaro", 375)])
def test_pagina(base, browser, tema, larghezza):
    ctx, pg = apri(browser, base, tema, larghezza)
    assert caso(pg)["energia"]["risparmio"] > 0
    for x in ("sezione", "pianta", "mesi"):
        assert pg.locator(f"#de-{x} svg").first.is_visible()
    t = pg.inner_text("#aria-risultati")
    assert "Manca il prezzo del combustibile" in t and "progettista antincendio" in t and "non la raffreddano" in t and "NaN" not in t and "undefined" not in t
    assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza + 1
    assert not pg.errori
    ctx.close()


def test_controlli_ed_errori(base, browser):
    ctx, pg = apri(browser, base)
    a = caso(pg)["energia"]
    scrivi(pg, "u_tetto", "2")
    assert caso(pg)["energia"]["risparmio"] > a["risparmio"] * 1.3
    pg.select_option("#de-sistema", "radianti")
    pg.wait_for_timeout(300)
    assert pg.input_value("#de-g_tipico") == "0,2" and "vantaggio è piccolo" in pg.inner_text("#aria-risultati")
    pg.select_option("#de-modo", "misurata")
    pg.wait_for_timeout(300)
    assert not pg.is_visible("#de-g_tipico") and caso(pg)["g"] == pytest.approx(5 / 6.5)
    scrivi(pg, "m_alto", "17")
    assert caso(pg) is None and "non c'è stratificazione" in pg.inner_text("#de-messaggio") and pg.inner_text("#aria-risultati") == ""
    scrivi(pg, "m_alto", "24")
    scrivi(pg, "lunghezza", "abc")
    assert caso(pg) is None and "Lunghezza" in pg.inner_text("#de-messaggio")
    scrivi(pg, "lunghezza", "1.000")
    assert pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().c.L") == 1000
    scrivi(pg, "trave", "4")
    assert "non servono" in pg.inner_text("#aria-risultati") or "non servono" in pg.inner_text("#de-messaggio") or caso(pg) is None
    assert not pg.errori
    ctx.close()


def test_costi_collegamento_csv_e_pdf(base, browser):
    ctx, pg = apri(browser, base)
    for k, v in (("prezzo", "0,9"), ("prezzo_el", "0,25"), ("spesa_hvls", "9000"), ("manutenzione_hvls", "0"), ("quota_alto", "7,5")):
        scrivi(pg, k, v)
    pg.click("#de-ispra")
    pg.wait_for_timeout(700)
    c = caso(pg)["conto"]
    assert c["van"] is not None and c["co2"] is not None and caso(pg, "piccoli")["conto"]["van"] is None
    with pg.expect_download() as d:
        pg.click("#de-csv")
    testo = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert testo.startswith("Fonte: EuGEnio") and "DATI SINTETICI" in testo and "Dati inseriti" in testo and "NaN" not in testo
    doc = pg.evaluate("EUGENIO_ARIA_PAGINA.documento()")
    sys.path.insert(0, str(RADICE / "fase4-server"))
    try:
        from servizio import report
    except ImportError:
        report = None
    if report:
        report.Documento.model_validate_json(json.dumps(doc))
    pg.click("#de-pdf")
    pg.wait_for_timeout(500)
    assert "PDF non preparato" in pg.inner_text("#de-esito")
    ind = pg.input_value(".collegamento-simulazione input")
    assert "prezzo=0" in ind
    ctx2, p2 = apri(browser, base, indirizzo=ind)
    p2.wait_for_timeout(800)
    assert caso(p2)["conto"]["van"] == pytest.approx(c["van"]) and p2.input_value("#de-quota_alto") == "7,5"
    assert not pg.errori and not p2.errori
    ctx2.close()
    ctx.close()


def test_anno_tipo(base, browser):
    """(31/12/2026) anno tipo: un anno solo di ore, stesso ordine di grandezza degli anni reali; resta nel collegamento."""
    ctx, pg = apri(browser, base)
    reali = caso(pg)["energia"]
    pg.check("#aria-clima-tipo")
    pg.wait_for_function("EUGENIO_ARIA_PAGINA.risultati() && EUGENIO_ARIA_PAGINA.risultati().serie.annoTipo", timeout=30000)
    pg.wait_for_timeout(500)
    tipo = caso(pg)["energia"]
    assert 0.98 < pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().anni") < 1.02
    assert 0.4 < tipo["stratificato"] / reali["stratificato"] < 2.5 and tipo["ore"] > 0
    assert "anno tipo" in pg.inner_text("#aria-risultati") and "NaN" not in pg.inner_text("#aria-risultati")
    assert not pg.errori
    ctx.close()
