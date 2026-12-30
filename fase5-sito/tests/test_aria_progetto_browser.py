"""Progetto UTA nel browser (Chromium headless, Playwright) con la serie sintetica (?prova=1): temi, 1366 e 375 px, nessun
errore JavaScript, comandi che cambiano i risultati, motivi scritti al posto di «0 kW», schema, collegamento, relazione e CSV.
Si salta se Playwright o Chromium non ci sono."""
from __future__ import annotations

import base64
import csv
import functools
import json
import re
import shutil
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
QUI = Path(__file__).resolve().parents[1]
SITO = QUI / "sito"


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


def apri(browser, base, query="", tema="scuro", larghezza=1366):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900})
    pg = ctx.new_page()
    pg.errori, pg.documenti = [], []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))

    def api(r):
        if "/api/report" in r.request.url:
            pg.documenti.append(json.loads(r.request.post_data))
            return r.fulfill(status=200, content_type="application/pdf", body=b"%PDF-1.4\n" + b" " * 9000)
        return r.fulfill(status=404, body="{}")
    pg.route("**/api/**", api)
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light')")
    pg.goto(base + "aria-progetto.html?prova=1" + query)
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA && window.EUGENIO_ARIA_PAGINA.scelta.serie()", timeout=20000)
    pg.wait_for_timeout(500)
    return ctx, pg


def cifra(pg, k):
    return pg.locator(f"[data-cifra={k}] b").inner_text()


def scrivi(pg, campo, valore):
    e = pg.locator(f"#progetto-{campo}")
    e.select_option(valore) if e.evaluate("e => e.tagName") == "SELECT" else e.fill(str(valore))
    pg.wait_for_timeout(300)


@pytest.mark.parametrize("tema,larghezza", [("scuro", 1366), ("chiaro", 375)])
def test_pagina(base, browser, tema, larghezza):
    ctx, pg = apri(browser, base, "&dati=oa_percento*30", tema, larghezza)
    assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza
    assert "kW" in cifra(pg, "frigo") and "m³/h" in cifra(pg, "V")
    assert "aria esterna" in pg.locator("#progetto-schema svg[role=img]").get_attribute("aria-label")
    prima = pg.locator("#progetto-schema svg[role=img]").inner_html()
    pg.click("[data-stagione-schema=inverno]")
    assert pg.locator("#progetto-schema svg[role=img]").inner_html() != prima
    assert pg.locator(".progetto-giornata svg[role=img]").count() == 1 and "massimo di freddo" in pg.locator("#progetto-picco").inner_text()
    assert "Batterie lato acqua" in pg.locator("#progetto-risultati").inner_text()
    assert pg.get_attribute("#progetto-excel", "href") == "strumenti/progetto_UTA.xlsx" and "cella D7" in pg.locator("#passo-scarica").inner_text()
    assert {a.split("#")[1] for a in pg.eval_on_selector_all("main a[href^='faq.html#']", "a => a.map(x => x.getAttribute('href'))")} >= {
        "aria-primaria", "retta-ambiente", "bypass", "temperatura-immissione", "ur-obiettivo"}
    assert not pg.errori, pg.errori
    ctx.close()


def test_comandi_e_motivi(base, browser):
    ctx, pg = apri(browser, base)
    v = cifra(pg, "V")
    scrivi(pg, "est_qs", 20)
    assert cifra(pg, "V") != v
    scrivi(pg, "est_qs", "abc")
    assert pg.get_attribute("#progetto-est_qs", "aria-invalid") == "true" and "Scrivi un valore" in pg.locator("#passo-ambiente").inner_text()
    scrivi(pg, "est_qs", 10)
    assert pg.locator("#progetto-oa_persona").is_hidden()
    scrivi(pg, "oa_modo", "calcolo")
    assert pg.locator("#progetto-oa_persona").is_visible() and "800" in cifra(pg, "VOA")
    # clima secco, freddo che non serve, latente impossibile: sempre un motivo, mai «0 kW»
    scrivi(pg, "oa_modo", "percento"), scrivi(pg, "est_t", 33), scrivi(pg, "est_ur", 20)
    assert "raffreddamento sensibile" in pg.locator("#progetto-esito").inner_text() and cifra(pg, "post") == "nessuno"
    scrivi(pg, "est_t", 30), scrivi(pg, "est_ur", 100)
    assert "irreale" in pg.locator("#progetto-irreale").inner_text()
    scrivi(pg, "est_ur", 20), scrivi(pg, "est_t", 14)
    assert cifra(pg, "frigo") == "non serve" and "Non serve freddo" in pg.locator("#progetto-esito").inner_text()
    scrivi(pg, "est_ql", 60)
    assert cifra(pg, "frigo") == "—" and pg.locator("#progetto-esito .messaggio.errore").count() == 1 and pg.locator("#progetto-schema-no").is_visible()
    pg.click("#progetto-ripristina"), pg.click("#progetto-partenza")
    pg.wait_for_timeout(300)
    assert pg.locator("#progetto-irreale").inner_text() == ""
    # aria primaria con i radianti: avviso se resta latente
    scrivi(pg, "modo", "primaria"), scrivi(pg, "terminale", "radiante"), scrivi(pg, "prim_latente", 50)
    assert "non possono togliere umidità" in pg.locator("#progetto-esito").inner_text()
    scrivi(pg, "post_recupero", "condensazione")
    assert "coprono il post-riscaldamento" in pg.locator("#progetto-risultati").inner_text()
    assert not pg.errori, pg.errori
    ctx.close()


def test_carichi_nulli(base, browser):
    ctx, pg = apri(browser, base, "&dati=est_qs*0,inv_qs*0")
    assert "portata non si può ricavare" in pg.locator("#progetto-esito").inner_text() and pg.locator("#progetto-scarica").is_hidden()
    assert not pg.errori, pg.errori
    ctx.close()


def test_collegamento_relazione_csv(base, browser):
    ctx, pg = apri(browser, base)
    scrivi(pg, "oa_percento", 40), scrivi(pg, "sequenza", "B"), scrivi(pg, "destinazione", "sala prove")
    pg.wait_for_timeout(700)
    url, frigo = pg.url, cifra(pg, "frigo")
    assert "oa_percento*40" in url and "sala" not in url          # il testo libero non va nell'indirizzo
    pg.click("#progetto-pdf")
    pg.wait_for_function("document.querySelector('#progetto-messaggio').textContent.startsWith('Download avviato')")
    doc = pg.documenti[0]
    testo = json.dumps([[b for b in s["blocchi"] if b["tipo"] != "immagine"] for s in doc["sezioni"]], ensure_ascii=False)
    assert "NaN" not in testo and "undefined" not in testo and "sala prove" in doc["sottotitolo"]
    assert ["Risultati principali", "Schema della macchina", "Diagramma dell'aria"] == [s["titolo"] for s in doc["sezioni"][:3]] and doc["sezioni"][-1]["titolo"] == "Ipotesi e limiti"
    svg = [b for s in doc["sezioni"] for b in s["blocchi"] if b["tipo"] == "immagine" and b["formato"] == "svg"]
    assert len(svg) == 2 and all("var(" not in base64.b64decode(b["dati"]).decode() for b in svg)
    sys.path.insert(0, str(QUI.parent / "fase4-server"))
    report = pytest.importorskip("servizio.report")
    report.Documento(**doc)                                          # il servizio dei report accetta il documento
    with pg.expect_download() as dl:
        pg.click("#progetto-csv")
    csv = Path(dl.value.path()).read_text(encoding="utf-8-sig")
    assert csv.startswith("Fonte: EuGEnio") and "Batteria fredda" in csv and "DATI SINTETICI" in csv
    ctx2 = browser.new_context()
    p2 = ctx2.new_page()
    p2.goto(url)
    p2.wait_for_function("window.EUGENIO_ARIA_PAGINA && window.EUGENIO_ARIA_PAGINA.scelta.serie()")
    p2.wait_for_timeout(500)
    assert cifra(p2, "frigo") == frigo and p2.input_value("#progetto-sequenza") == "B"
    assert not pg.errori, pg.errori
    ctx.close(), ctx2.close()


def test_foglio_excel(base, browser, tmp_path):
    """Il collegamento scarica il foglio; la colonna copiata, incollata da D7, dà nel foglio gli stessi risultati della pagina."""
    openpyxl = pytest.importorskip("openpyxl")
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    pg = ctx.new_page()
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    pg.goto(base + "aria-progetto.html?prova=1&dati=oa_percento*35,sequenza*B,bf*0.12,umidificazione*adiabatica,glicole*etilenico,v_imposta*3400,sup_frontale*0.45")
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA && window.EUGENIO_ARIA_PAGINA.scelta.serie()", timeout=20000)
    pg.wait_for_timeout(500)
    scrivi(pg, "destinazione", '=sala "A"')
    with pg.expect_download() as dl:
        pg.click("#progetto-excel")
    file = Path(dl.value.path())
    assert dl.value.suggested_filename == "progetto_UTA.xlsx" and file.read_bytes() == (SITO / "strumenti" / "progetto_UTA.xlsx").read_bytes()
    pg.click("#progetto-excel-copia")
    pg.wait_for_function("document.querySelector('#progetto-messaggio').textContent.startsWith('Ingressi copiati')")
    righe = pg.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n").split("\n")
    r = pg.evaluate("(() => { const r = EUGENIO_ARIA_PAGINA.risultati(); return { V: r.portata.V, frigo: r.estate.frigo, caldo: r.inverno.caldo, acqua: r.inverno.acqua, UA: r.acqua.estate[0].UA, lh: r.acqua.estate[0].portataAcqua }; })()")
    ctx.close()
    wb = openpyxl.load_workbook(SITO / "strumenti" / "progetto_UTA.xlsx")
    ws, campi = wb["Dati"], [x["nome"] for x in _campi()]
    nomi = [(ws[f"I{7 + i}"].value or "")[2:] for i in range(len(righe))]
    assert [n for n in nomi if n] == campi and all(not righe[i] for i, n in enumerate(nomi) if not n)           # ogni valore sulla sua riga
    assert not (ws[f"I{7 + len(righe)}"].value or "").startswith("d_")                                         # e si ferma prima del trattamento singolo
    if not shutil.which("soffice"):
        pytest.skip("LibreOffice non installato")
    for i, t in enumerate(righe):                       # come Excel in italiano: i numeri con la virgola diventano numeri
        ws[f"D{7 + i}"].value = float(t.replace(",", ".")) if re.fullmatch(r"-?\d+(,\d+)?", t) else t or None
    f = tmp_path / "excel_incollato.xlsx"
    wb.save(f)
    sys.path[:0] = [str(QUI.parent / "fase14-trattamento-aria" / "foglio_progetto")]
    import genera_foglio as GF
    import ricalcola as RC
    v, celle = RC.valori(RC.converti([f], tmp_path / "fuori")[0]), GF.costruisci().celle
    leggi = lambda n: v[celle[n][0]][celle[n][1]]
    for n, x in (("R.V", r["V"]), ("R.frigo", r["frigo"]), ("R.caldo", r["caldo"]), ("R.acqua", r["acqua"]), ("R.q1.UA", r["UA"]), ("R.q1.acqua", r["lh"])):
        assert leggi(n) == pytest.approx(x, rel=1e-3, abs=0.01), n
    assert v["Risultati"]["A4"] == "sala ”A”" and not RC.errori(v)


def _campi():
    with open(QUI.parent / "fase14-trattamento-aria" / "progetto_campi.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))
