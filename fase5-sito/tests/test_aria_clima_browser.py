"""Funzioni del clima nelle pagine «Trattamento aria» (30/12/2026), nel browser (Chromium, Playwright) con la serie di prova:

- Ore di funzionamento: giornata tipo di progetto, tabella BIN (fasce scritte, mese, CSV, documento per Excel e ODS accettato dal
  servizio dei report con la citazione in ogni foglio), brina sulla batteria esterna, avviso «condizione irreale»;
- Carichi latenti: potenza frigorifera totale con e senza recupero, condizione esterna scritta a mano con il suo avviso;
- anno tipo: ore ed energia dall'anno tipo, condizioni di progetto e potenze sempre dagli anni reali; senza umidità sul server
  la pagina lo dice e resta sugli anni reali; collegamento a questa simulazione; 1366 e 375 px, due temi.
"""
from __future__ import annotations

import functools
import io
import json
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
QUI = Path(__file__).resolve().parents[1]
PAG = "window.EUGENIO_ARIA_PAGINA"


class Silenzioso(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silenzioso, directory=str(QUI / "sito")))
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


def apri(browser, base, pagina, q="prova=1", tema="scuro", larghezza=1366, api=None):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route("**/api/**", api or (lambda r: r.fulfill(status=404, body="{}")))
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light')")
    pg.goto(f"{base}{pagina}?{q}")
    pronta = "stato.ris && document.querySelector('#grafico-giornata svg')" if "ore" in pagina else "frigo()"
    pg.wait_for_function(f"{PAG} && {PAG}.scelta.serie() && {PAG}.{pronta}", timeout=40000)
    pg.wait_for_timeout(400)
    return ctx, pg


def scarica_testo(pg, selettore):
    with pg.expect_download() as d:
        pg.click(selettore)
    return Path(d.value.path()).read_text(encoding="utf-8-sig")


def numero(t):
    return float(t.replace(".", "").replace(",", ".").replace("−", "-"))


def test_giornata_bin_e_brina(base, browser):
    ctx, pg = apri(browser, base, "aria-ore.html")
    g = pg.evaluate(f"{PAG}.stato.giornata.ris")
    assert len(g["estate"]["t"]) == 24 and g["estate"]["giorniUsati"] == 15 and max(g["estate"]["t"]) == pytest.approx(g["estate"]["tProgetto"], abs=1.5)
    assert min(g["inverno"]["t"]) == pytest.approx(g["inverno"]["tProgetto"], abs=1.5)
    strati = f"{PAG}.diagramma.strati().map((s) => s.nome)"
    assert {"giornata-estate", "giornata-inverno", "zona-brina"} <= set(pg.evaluate(strati))
    pg.uncheck("#ore-giornata-mostra")
    pg.uncheck("#ore-brina-mostra")
    assert not {"giornata-estate", "giornata-inverno-picco", "zona-brina", "zona-brina-bordo"} & set(pg.evaluate(strati))
    csv = scarica_testo(pg, "#ore-giornata-csv")
    assert csv.count("\n") >= 34 and "Dati sintetici di prova" in csv and "eugenio.statocritico.it" in csv
    # BIN: il totale delle ore torna, le fasce si riscrivono, il mese filtra
    tot = pg.evaluate(f"{PAG}.stato.bin.ris.righe.reduce((a, r) => a + r.ore, 0)")
    assert tot == pg.evaluate(f"(() => {{ const s = {PAG}.scelta.serie(); return s.n - s.mancanti; }})()")
    assert pg.locator("#ore-bin thead th").count() == 11
    pg.fill("#ore-bin-fasce", "8-12, 10-14")
    assert "sta in due fasce" in pg.inner_text("#ore-bin-stato") and pg.get_attribute("#ore-bin-fasce", "aria-invalid") == "true"
    pg.fill("#ore-bin-fasce", "22-6, 8-18")
    assert "6 ore del giorno restano fuori" in pg.inner_text("#ore-bin-stato") and pg.locator("#ore-bin thead th").count() == 7
    pg.select_option("#ore-bin-mese", "1")
    assert "Ore di gennaio" in pg.inner_text("#ore-bin")
    t = scarica_testo(pg, "[data-bin=csv]")
    assert "BIN mese e fascia" in t and "Ore 22–6" in t and "Ore l'anno per mese" in t
    # brina: soglie più larghe, più ore; limiti sbagliati, nessun numero
    ore = f"{PAG}.stato.brina.ris && {PAG}.stato.brina.ris.oreAnno"
    prima = pg.evaluate(ore)
    pg.fill("#ore-brina-urMin", "70")
    assert pg.evaluate(ore) > prima
    pg.fill("#ore-brina-tMin", "9")
    assert pg.evaluate(ore) is None and "Controlla le soglie" in pg.inner_text("#ore-brina")
    assert not pg.errori, pg.errori
    ctx.close()


def test_documento_bin_accettato_dal_servizio(base, browser):
    ctx, pg = apri(browser, base, "aria-ore.html")
    visto = {}

    def rispondi(r):
        visto.update(url=r.request.url, corpo=r.request.post_data)
        r.fulfill(status=200, content_type="application/vnd.openxmlformats", headers={"Content-Disposition": 'attachment; filename="bin.xlsx"'}, body=b"PK")
    pg.route("**/api/report**", rispondi)
    with pg.expect_download() as d:
        pg.click("[data-bin=xlsx]")
    assert d.value.suggested_filename == "bin.xlsx" and visto["url"].endswith("/api/report?formato=xlsx")
    # senza server: si dice, e il CSV resta
    pg.route("**/api/report**", lambda r: r.fulfill(status=503, body="{}"))
    pg.click("[data-bin=ods]")
    pg.wait_for_function("document.querySelector('#ore-bin-msg').classList.contains('errore')")
    assert "scaricare il CSV" in pg.inner_text("#ore-bin-msg")
    ctx.close()
    pytest.importorskip("pydantic")
    openpyxl = pytest.importorskip("openpyxl")
    pytest.importorskip("odf")
    sys.path.insert(0, str(QUI.parent / "fase4-server"))
    from servizio import report
    doc = report.Documento.model_validate_json(visto["corpo"])
    wb = openpyxl.load_workbook(io.BytesIO(report.genera(doc, "xlsx")))
    assert wb.sheetnames == ["Info", "BIN mese e fascia", "Ore l anno per mese", "Ore l anno per fascia"]
    for ws in wb.worksheets:
        assert "eugenio.statocritico.it" in ws["A1"].value and "eugenio.statocritico.it" in ws.oddFooter.left.text, ws.title
    ws = wb["BIN mese e fascia"]
    assert ws["A2"].value == "T da (°C)" and isinstance(ws["F3"].value, int) and ws.max_row > 300
    assert len(report.genera(doc, "ods")) > 5000


def test_avviso_condizione_irreale(base, browser):
    ctx, pg = apri(browser, base, "aria-ore.html")
    assert pg.locator("#ore-irreale").count() == 0
    c = pg.locator(".aria-ore-campo[data-campo=invUR]").nth(1)
    c.fill("3")
    c.press("Tab")
    pg.wait_for_selector("#ore-irreale")
    assert "Condizione irreale" in pg.inner_text("#ore-irreale") and "Il calcolo va avanti" in pg.inner_text("#ore-irreale")
    pg.click("#ore-ripristina")
    assert pg.locator("#ore-irreale").count() == 0 and not pg.errori
    ctx.close()


def test_potenza_frigorifera(base, browser):
    ctx, pg = apri(browser, base, "aria-latenti.html")
    kw = f"{PAG}.frigo().righe.map((r) => r.kW)"
    a, ar, m, mr = pg.evaluate(kw)
    assert 0 < ar < a < m and ar < mr < m
    assert [numero(x.split()[0]) for x in pg.locator("#latenti-frigo .cifra b").all_inner_texts()] == pytest.approx([a, ar, m, mr], abs=0.051)
    pg.fill("#lat-frigo-es", "0")
    b = pg.evaluate(kw)
    assert b[1] == pytest.approx(a) and b[3] == pytest.approx(m)
    pg.fill("#lat-frigo-tm", "11")
    assert pg.evaluate(kw)[2] > m
    assert pg.locator("#lat-irreale").count() == 0
    pg.fill("#lat-frigo-te", "20")
    pg.fill("#lat-frigo-ure", "5")
    assert "Condizione irreale" in pg.inner_text("#lat-irreale") and pg.evaluate(kw)[2] > m
    pg.wait_for_timeout(600)
    assert "frigo=11*95*0*0*20*5" in pg.url.replace("%2A", "*")
    t = scarica_testo(pg, "#lat-csv")
    assert "Potenza frigorifera totale" in t and "fino alla mandata;11;95;senza recupero" in t
    assert not pg.errori, pg.errori
    ctx.close()


def test_anno_tipo(base, browser):
    ctx, pg = apri(browser, base, "aria-ore.html")
    assert pg.is_checked("#aria-clima-reali")                                    # si parte dagli anni reali
    prog = f"JSON.stringify({PAG}.risultati().gruppi.map((g) => [g.progetto.inverno.t, g.progetto.estate.twb]))"
    prima, giornata = pg.evaluate(prog), pg.evaluate(f"JSON.stringify({PAG}.stato.giornata.ris)")
    pg.check("#aria-clima-tipo")
    pg.wait_for_function(f"{PAG}.risultati() && {PAG}.risultati().serie.annoTipo")
    pg.wait_for_timeout(500)
    assert pg.evaluate(f"{PAG}.scelta.serie().n") == 8760 and pg.evaluate(f"{PAG}.scelta.serieReale().n") > 170_000
    assert pg.evaluate(prog) == prima and pg.evaluate(f"JSON.stringify({PAG}.stato.giornata.ris)") == giornata   # progetto: anni reali
    assert pg.evaluate(f"{PAG}.risultati().gruppi[0].stat.ore") == pg.evaluate(f"{PAG}.risultati().gruppi[2].stat.ore") < 122 * 24 + 1
    # nomi e ore dell'anno tipo (31/12/2026): prima i gruppi restavano «ultimi 5 anni» e la tabella BIN dava 8.766 ore
    nomi = f"{PAG}.risultati().gruppi.map((g) => g.nome)"
    assert pg.evaluate(nomi)[0] == "Estate, anno tipo (progetto: ultimi 5 anni)"
    valide = pg.evaluate(f"{PAG}.scelta.serie().n - {PAG}.scelta.serie().mancanti")
    assert f"{valide:,} in tutto".replace(",", ".") in pg.inner_text("main") and valide <= 8760
    assert "Condizioni di progetto: anni reali" in pg.inner_text(".aria-disponibilita") and "stessi numeri" in pg.inner_text("#ore-stat")
    pg.wait_for_timeout(500)
    assert "clima=tipo" in pg.url
    pg.check("#aria-clima-reali")
    pg.wait_for_function(f"{PAG}.risultati() && !{PAG}.risultati().serie.annoTipo")
    pg.wait_for_function(f"{nomi}[0] === 'Estate, ultimi 5 anni'")
    assert not pg.errori, pg.errori
    ctx.close()
    # Carichi latenti: energia dall'anno tipo, potenze dagli anni reali
    ctx, pg = apri(browser, base, "aria-latenti.html")
    p = f"[{PAG}.risultati().estate.picco, {PAG}.risultati().estate.piccoLivello, {PAG}.frigo().righe[2].kW]"
    prima, e = pg.evaluate(p), pg.evaluate(f"{PAG}.risultati().estate.energiaAnno")
    pg.check("#aria-clima-tipo")
    pg.wait_for_function(f"{PAG}.scelta.annoTipo() && document.querySelector('#aria-risultati').innerText.includes('anno tipo')")
    assert pg.evaluate(p) == prima and pg.evaluate(f"{PAG}.risultati().estate.energiaAnno") != e
    assert not pg.errori, pg.errori
    ctx.close()


def test_anno_tipo_senza_umidita_sul_server(base, browser):
    n = 26_300
    serie = {"istat": "099014", "comune": "Rimini", "quota_m": 9, "inizio": "2023-12-31T00:00Z", "n": n, "fonte": "prova", "note": [],
             "t": [100 + (i % 24) * 5 + (i // 24 % 365) // 4 for i in range(n)], "ur": [60 + i % 24 for i in range(n)]}
    tipo = {"istat": "099014", "comune": "Rimini", "quota_m": 9, "inizio": "2025-01-01T00:00:00+01:00", "periodo": "2017-2026", "t": [10.5] * 8760, "note": []}
    chiesti = []

    def api(r):
        if "/api/psicro/serie/" in r.request.url:
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(serie))
        if "/api/anno-tipo/" in r.request.url:
            chiesti.append(r.request.url)
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(tipo))
        return r.fulfill(status=404, body="{}")
    ctx, pg = apri(browser, base, "aria-ore.html", "comune=099014&regione=08&anni=2&clima=tipo", api=api)
    assert "non ha ancora l'umidità" in pg.inner_text(".aria-anno-tipo-stato") and "Uso gli anni reali" in pg.inner_text(".aria-anno-tipo-stato")
    assert pg.is_checked("#aria-clima-reali") and not pg.evaluate(f"{PAG}.scelta.annoTipo()") and len(chiesti) == 1
    # quando il server avrà il campo UR funziona da sé, con l'ora solare portata in UTC
    tipo["ur"] = [70] * 8760
    pg.check("#aria-clima-tipo")
    pg.wait_for_function(f"{PAG}.scelta.annoTipo()")
    s = pg.evaluate(f"(() => {{ const s = {PAG}.scelta.serie(); return [new Date(s.inizio).toISOString(), s.t[0], s.ur[0], s.n]; }})()")
    assert s == ["2024-12-31T23:00:00.000Z", 10.5, 70, 8760] and "2017–2026" in pg.inner_text(".aria-disponibilita")
    assert not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("pagina", ["aria-ore.html", "aria-latenti.html"])
@pytest.mark.parametrize("tema,larghezza", [("scuro", 1366), ("chiaro", 375)])
def test_senza_scorrimento_laterale(base, browser, pagina, tema, larghezza):
    ctx, pg = apri(browser, base, pagina, tema=tema, larghezza=larghezza)
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth") and not pg.errori
    ctx.close()


def test_collegamenti():
    dati = (QUI / "sito" / "dati.html").read_text(encoding="utf-8")
    ore = (QUI / "sito" / "aria-ore.html").read_text(encoding="utf-8")
    assert 'href="aria-ore.html#passo-bin"' in dati and 'id="passo-bin"' in ore
    assert re.search(r"Non è la brina\s+dentro un <b>recuperatore</b>", ore) and "indicatore" in ore
