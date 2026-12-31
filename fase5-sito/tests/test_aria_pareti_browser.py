"""Condensa e muffa e Verifica di Glaser nel browser (Chromium, Playwright) con la serie sintetica ?prova=1: controlli
numerici, campi sbagliati, collegamento, strati, CSV, documento del report accettato e reso in PDF dal servizio, temi e larghezze."""
from __future__ import annotations

import functools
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


def apri(browser, indirizzo, tema="scuro", larghezza=1366):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light');")
    pg.goto(indirizzo)
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA && window.EUGENIO_ARIA_PAGINA.risultati()", timeout=20000)
    pg.wait_for_timeout(500)
    return ctx, pg


def scrivi(pg, sel, v):
    pg.fill(sel, str(v))
    pg.wait_for_timeout(450)


def test_condensa_controlli_e_campi(base, browser):
    ctx, pg = apri(browser, base + "aria-condensa.html?prova=1")
    pg.check("input[name=cond-modo][value=misura]")
    for sel, v in (("#cond-te", "0"), ("#cond-tsup", "14")):
        scrivi(pg, sel, v)
    e = pg.locator("#cond-esito")
    assert "Tranquillo" in e.inner_text() and "12,6" in e.inner_text() and "0,63" in e.inner_text() and "0,70" in e.inner_text()
    scrivi(pg, "#cond-ur", "65")
    assert "Rischio di muffa" in e.inner_text() and "16,7" in e.inner_text() and "0,83" in e.inner_text()
    scrivi(pg, "#cond-tsup", "10")
    assert e.locator(".cond-parola").inner_text() == "Condensa"
    # misura senza senso o differenza troppo piccola: nessun numero, il motivo
    scrivi(pg, "#cond-te", "18")
    assert e.locator(".cond-parola").inner_text() == "—" and "meno di 3" in e.inner_text() and pg.evaluate("EUGENIO_ARIA_PAGINA.risultati()") is None
    pg.check("input[name=cond-modo][value=parete]")
    scrivi(pg, "#cond-te", "")
    scrivi(pg, "#cond-u", "ciao")
    assert pg.get_attribute("#cond-u", "aria-invalid") == "true" and e.locator(".cond-parola").inner_text() == "—"
    pg.select_option("#cond-parete", "4")
    pg.wait_for_timeout(450)
    assert pg.input_value("#cond-u") == "0,28" and e.locator(".cond-parola").inner_text() == "Tranquillo"
    v = pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().ventilazione.map((m) => m.asciuga + m.bagna - m.ore)")
    assert all(-1 < x <= 1e-9 for x in v)
    with pg.expect_download() as d:
        pg.click("#cond-csv")
    t = Path(d.value.path()).read_text("utf-8-sig")
    assert "DATI SINTETICI" in t and "ore aprire asciuga" in t and "né una diagnosi" in t
    assert not pg.errori, pg.errori
    ctx.close()


def test_condensa_collegamento(base, browser):
    ctx, pg = apri(browser, base + "aria-condensa.html?prova=1")
    scrivi(pg, "#cond-ur", "63")
    pg.select_option("#cond-rsi", "0.5")
    pg.check("input[name=cond-umidita][value=produzione]")
    pg.wait_for_timeout(900)
    u, a = pg.input_value(".collegamento-simulazione input"), pg.locator("#cond-esito").inner_text()
    ctx.close()
    ctx, pg = apri(browser, u)
    pg.wait_for_timeout(900)
    assert pg.input_value("#cond-ur") == "63" and pg.locator("#cond-esito").inner_text() == a and pg.is_checked("input[name=cond-umidita][value=produzione]")
    ctx.close()


def test_glaser_strati_collegamento_e_report(base, browser):
    ctx, pg = apri(browser, base + "aria-glaser.html?prova=1")
    esito = lambda: pg.locator(".gla-esito b").inner_text()   # noqa: E731
    assert esito() == "Nessuna condensa"
    pg.click("[data-esempio=interno]")
    scrivi(pg, "#gla-ur", "60")
    a = pg.evaluate("(() => { const a = EUGENIO_ARIA_PAGINA.risultati().anno; return [a.massimo, a.condensata, a.evaporata, a.residuo]; })()")
    assert a[0] > 100 and a[1] - a[2] == pytest.approx(a[3], abs=1e-3) and esito() != "Nessuna condensa"
    assert pg.locator("#grafico-glaser svg circle").count() >= 1
    # col freno al vapore l'acqua cala molto
    pg.click("[data-esempio=interno_freno]")
    pg.wait_for_timeout(300)
    assert pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().anno.massimo") < a[0] / 5
    pg.click("[data-esempio=interno]")
    pg.locator("#gla-strati > li").nth(1).locator("[data-fa='↓']").click()        # la lana passa oltre il muro: niente più condensa interna
    assert [q["m"] for q in pg.evaluate("EUGENIO_ARIA_PAGINA.strati()")] == [14, 3, 10, 1]
    pg.click("[data-esempio=interno]")
    pg.locator("#gla-strati > li").nth(1).locator("[data-campo=cm]").fill("")
    pg.wait_for_timeout(500)
    assert pg.evaluate("EUGENIO_ARIA_PAGINA.risultati()") is None and "Completa gli strati" in pg.locator("#aria-risultati").inner_text() and not pg.locator("#gla-report").is_visible()
    pg.locator("#gla-strati > li").nth(1).locator("[data-campo=cm]").fill("10")
    pg.wait_for_timeout(500)
    pg.select_option("#gla-asse", "sd")
    pg.wait_for_timeout(800)
    with pg.expect_download() as d:
        pg.click("#gla-report [data-formato=csv]")
    t = Path(d.value.path()).read_text("utf-8-sig")
    assert "Mese per mese" in t and "non è una verifica di legge" in t and "DATI SINTETICI" in t
    docs = {f: pg.evaluate(f"JSON.stringify(EUGENIO_ARIA_PAGINA.documento('{f}'))") for f in ("pdf", "xlsx", "ods")}
    u, m = pg.input_value(".collegamento-simulazione input"), pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().anno.massimo")
    assert not pg.errori, pg.errori
    ctx.close()
    ctx, pg = apri(browser, u)
    assert pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().anno.massimo") == pytest.approx(m) and pg.input_value("#gla-asse") == "sd"
    ctx.close()
    pytest.importorskip("fpdf")
    sys.path.insert(0, str(RADICE / "fase4-server"))
    report = pytest.importorskip("servizio.report")
    for f, testo in docs.items():
        b = report.genera(report.Documento.model_validate_json(testo), f)
        assert b[:4] == (b"%PDF" if f == "pdf" else b"PK\x03\x04") and len(b) > 5000
        Path(f"/tmp/pareti_glaser.{f}").write_bytes(b)


@pytest.mark.parametrize("pagina", ["aria-condensa", "aria-glaser"])
@pytest.mark.parametrize("tema,larghezza", [("scuro", 1366), ("chiaro", 375)])
def test_temi_e_larghezze(base, browser, pagina, tema, larghezza):
    ctx, pg = apri(browser, f"{base}{pagina}.html?prova=1", tema, larghezza)
    assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza + 1
    assert pg.evaluate("[...document.querySelectorAll('.pannello')].every((e) => e.scrollWidth <= e.clientWidth + 1)")
    assert not pg.errori, pg.errori
    ctx.close()
