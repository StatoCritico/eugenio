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


def sup(pg, k="sup"):
    return pg.evaluate(f"(() => {{ const r = EUGENIO_ARIA_PAGINA.risultati().{k}; return r && {{ f: r.f, esito: r.esito, critico: r.critico, fMin: r.fMin, rimedi: r.rimedi, mesi: r.mesi }}; }})()")


def test_glaser_superficie_interna(base, browser):
    ctx, pg = apri(browser, base + "aria-glaser.html?prova=1")
    # muratura: R = 0,015/0,7 + 0,30/0,75 + 0,02/0,9 + 0,04 = 0,4836; con Rsi 0,25 fRsi = 0,6592
    r = sup(pg)
    assert r["f"] == pytest.approx(0.4836 / 0.7336, abs=1e-3) and len(r["mesi"]) == 12
    # stesse condizioni della verifica dentro la parete
    assert pg.evaluate("(() => { const r = EUGENIO_ARIA_PAGINA.risultati(); return r.sup.mesi.every((m, i) => m.ti === r.anno.mesi[i].ti && m.pi === r.anno.mesi[i].pi && m.te === r.anno.mesi[i].te); })()")
    assert pg.locator("#gla-superficie tbody tr").count() == 12 and pg.locator("#gla-superficie tr.gla-scelto").count() == 1
    assert "mese critico" in pg.locator("#gla-superficie tr.gla-scelto").inner_text() and pg.locator("#grafico-superficie svg rect").count() >= 12
    scrivi(pg, "#gla-ur", "65")
    r = sup(pg)
    assert r["esito"] != "tranquillo" and r["rimedi"]["isolante"]["cm"] > 0
    t = pg.locator("#aria-risultati").inner_text()
    assert "Isolare: almeno" in t and "Togliere vapore" in t and "Scaldare" in t
    # aggiunto l'isolante che la pagina chiede, la verifica è superata
    cm = r["rimedi"]["isolante"]["cm"]
    pg.click("#gla-aggiungi")
    riga = pg.locator("#gla-strati > li").last
    riga.locator("[data-campo=cm]").fill(f"{cm + 0.01:.3f}".replace(".", ","))
    riga.locator("[data-campo=lambda]").fill("0,035")
    pg.wait_for_timeout(500)
    assert sup(pg)["esito"] == "tranquillo" and "Superficie asciutta" in pg.locator(".gla-sup").first.inner_text()
    # soglia più severa, soglie incoerenti, ponte termico
    pg.evaluate("document.querySelectorAll('details').forEach((d) => { d.open = true; })")
    scrivi(pg, "#gla-soglia-muffa", "60")
    assert sup(pg)["esito"] == "muffa"
    scrivi(pg, "#gla-soglia-condensa", "50")
    assert pg.evaluate("EUGENIO_ARIA_PAGINA.risultati()") is None and "non può essere più bassa" in pg.locator("#aria-risultati").inner_text()
    scrivi(pg, "#gla-soglia-condensa", "100")
    scrivi(pg, "#gla-soglia-muffa", "80")
    scrivi(pg, "#gla-frsi-ponte", "0,4")
    b = sup(pg, "ponte")
    assert b["f"] == 0.4 and b["esito"] == "condensa" and b["rimedi"]["isolante"] is None and pg.locator("#gla-ponte tbody tr").count() == 12
    assert pg.locator(".gla-sup").count() == 2 and pg.locator("#grafico-superficie svg circle").count() == 12
    docs = {f: pg.evaluate(f"JSON.stringify(EUGENIO_ARIA_PAGINA.documento('{f}'))") for f in ("pdf", "xlsx")}
    with pg.expect_download() as d:
        pg.click("#gla-report [data-formato=csv]")
    c = Path(d.value.path()).read_text("utf-8-sig")
    assert "Superficie interna, mese per mese" in c and "Angolo o ponte termico" in c and "CC BY 4.0" in c and "fRsi che serve" in c and "(critico)" in c
    # indirizzo salvabile e passaggio a Condensa e muffa con gli stessi numeri
    pg.wait_for_timeout(900)
    u, condensa = pg.input_value(".collegamento-simulazione input"), pg.evaluate("document.getElementById('gla-condensa').href")
    assert not pg.errori, pg.errori
    ctx.close()
    ctx, pg = apri(browser, u)
    pg.wait_for_timeout(900)
    assert pg.input_value("#gla-frsi-ponte") == "0,4" and sup(pg, "ponte")["critico"] == b["critico"]
    ctx.close()
    ctx, pg = apri(browser, condensa)
    pg.wait_for_timeout(900)
    v = pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().rischio.mesi.map((m) => m.sup.urSup)")
    assert v == pytest.approx([m["urSup"] for m in b["mesi"]], rel=1e-6)
    ritorno = pg.evaluate("document.querySelector('#cond-a-glaser a').href")
    ctx.close()
    ctx, pg = apri(browser, ritorno)
    pg.wait_for_timeout(900)
    assert [m["urSup"] for m in sup(pg, "ponte")["mesi"]] == pytest.approx([m["urSup"] for m in b["mesi"]], rel=1e-3)
    ctx.close()
    sys.path.insert(0, str(RADICE / "fase4-server"))
    report = pytest.importorskip("servizio.report")
    for f, testo in docs.items():                                         # il PDF per ultimo: dove manca fpdf la prova si ferma lì
        report.Documento.model_validate_json(testo)
    for f, testo in sorted(docs.items(), reverse=True):
        pytest.importorskip("fpdf" if f == "pdf" else "openpyxl")
        x = report.genera(report.Documento.model_validate_json(testo), f)
        assert x[:4] == (b"%PDF" if f == "pdf" else b"PK\x03\x04")
        Path(f"/tmp/pareti_superficie.{f}").write_bytes(x)


def test_glaser_tipo_e_porta_nell_edificio(base, browser):
    ctx, pg = apri(browser, base + "aria-glaser.html?prova=1")
    pg.click("[data-esempio=tetto]")
    pg.wait_for_timeout(400)
    assert pg.input_value("#gla-tipo") == "tetto" and pg.evaluate("document.getElementById('gla-rsi').value") == "0,10"
    pg.select_option("#gla-tipo", "pavimento")
    pg.wait_for_timeout(400)
    assert pg.evaluate("EUGENIO_ARIA_PAGINA.risultati().par.rsi") == 0.17
    pg.evaluate("document.querySelectorAll('details').forEach((d) => { d.open = true; })")
    scrivi(pg, "#gla-rsi", "0,2")
    pg.select_option("#gla-tipo", "tetto")                                # un valore scritto dall'utente resta
    pg.wait_for_timeout(400)
    assert pg.input_value("#gla-rsi") == "0,2"
    pg.fill("#gla-nome", "Tetto di prova")
    U = pg.evaluate("+EUGENIO_ARIA_PAGINA.risultati().par.U.toFixed(3)")
    pg.click("#gla-porta")
    pg.wait_for_url("**/edificio-fabbisogno.html?*")
    pg.wait_for_function(f"Number(document.getElementById('u-tetto').value) === {U}", timeout=15000)
    d = pg.evaluate("JSON.parse(localStorage.getItem('eugenio-glaser-parete'))")
    assert d["nome"] == "Tetto di prova" and d["tipo"] == "tetto" and d["U"] == U and len(d["strati"]) == 4 and d["strati"][2]["cm"] == 16 and d["quando"].startswith("20")
    ctx.close()


def test_glaser_senza_memoria_del_browser(base, browser):
    ctx, pg = apri(browser, base + "aria-glaser.html?prova=1")
    pg.evaluate("(() => { Storage.prototype.setItem = () => { throw new Error('chiusa'); }; })()")
    pg.click("#gla-porta")
    pg.wait_for_url("**/edificio-fabbisogno.html?u_parete=*")
    ctx.close()
