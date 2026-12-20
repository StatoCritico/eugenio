"""Rinnovabili › «Siti idroelettrici» (idro-siti.html, idro_siti.js; 20/12/2026, richiesta di Paolo).

Sui file: voce attiva e sperimentale del menu Rinnovabili (tendina e telefono), avviso sperimentale, script nell'ordine
giusto, niente localStorage né dati di mercato, numeri con numeri.js, fonti e licenze nel piè.
In Chromium con ?prova=1 (siti SINTETICI generati dalla pagina, nessun server): slider della potenza a due indicatori sui
gradini logaritmici dell'archivio, filtri della ricerca (regione, comune, potenza, tipologia) che valgono per mappa e
tabella, tabella ordinabile con l'intestazione, clic su una riga = sito scelto, clic su una regione della mappa = regione
in primo piano e nel filtro, «Tutta Italia», collegamento, CSV, nessun errore JS.
Con una risposta finta di /api/idro/siti nella forma del server (colonne + righe): stessi dati nella tabella.
"""
from __future__ import annotations

import functools
import json
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parents[1]
SITO = QUI / "sito"
sys.path.insert(0, str(QUI))
import costruisci_pagine as C  # noqa: E402

S = "window.EUGENIO_SITI_IDRO"


# ---------------------------------------------------------------------------------------------- file
def test_menu_pagina_e_script():
    t = (C.PARTI / "testata.html").read_text(encoding="utf-8")
    assert t.count('href="idro-siti.html"') == 2 and 'data-pagina="idro-siti.html"' not in t
    assert '<li><a href="idro-siti.html">Siti idroelettrici <span class="cantiere prova">sperimentale</span></a></li>' in t
    gruppi = {g["id"]: g for g in C.gruppi_menu(t)}
    rin = gruppi["rinnovabili"]["voci"]
    assert [v["pagina"] for v in rin[-2:]] == ["idro.html", "idro-siti.html"] and rin[-1]["tipo"] == ""
    s = (SITO / "idro-siti.html").read_text(encoding="utf-8")
    assert "<h1>Siti idroelettrici</h1>" in s and '<p class="gruppo-servizio">Rinnovabili</p>' in s
    assert 'class="messaggio attenzione sperimentale"' in s and "<title>EuGEnio – Siti idroelettrici</title>" in s
    assert len(re.findall(r'href="idro-siti.html"[^>]*aria-current="page"', s)) == 2
    assert re.search(r'<script src="tabella_ordinabile\.js\?v=\w+"></script>', s)
    assert re.search(r'<script src="rete\.js\?v=\w+"></script>\s*<script src="cursore_periodo\.js\?v=\w+"></script>\s*'
                     r'<script src="idro_siti\.js\?v=\w+"></script>', s)
    piatto = re.sub(r"\s+", " ", s)
    for x in ("JRC Hydro-power plants database", "Global Energy Monitor", "ODbL 1.0", "IODL 2.0", "CC0 1.0", "ISTAT",
              "nominale di concessione", 'id="cursore-potenza"', 'id="filtro-regione"', 'id="filtro-comune"', 'id="filtro-tipologie"'):
        assert x in piatto, x
    assert "idro-siti.html" in (C.PARTI / "home.toml").read_text(encoding="utf-8")
    assert 'href="idro-siti.html' in (SITO / "esempi.html").read_text(encoding="utf-8")
    assert C.main(["--controlla"]) == 0
    js = (SITO / "idro_siti.js").read_text(encoding="utf-8")
    codice = "\n".join(r for r in js.splitlines() if not r.lstrip().startswith("//"))
    assert "localStorage" not in codice and "sessionStorage" not in codice and "arcgis.com" not in js
    assert not re.search(r"(?i)\b(pun|psv|igi|ttf)\b", codice)
    assert "toLocaleString(" not in codice and "Intl.NumberFormat" not in codice
    assert "/api/idro/siti" in js


# ---------------------------------------------------------------------------------------------- Chromium
RISPOSTA = {"colonne": ["id", "nome", "lon", "lat", "regione", "comune", "potenza_kw", "potenza_da", "tipologia", "salto_m",
                        "fonte", "n_fonti", "stato", "posizione", "licenza"],
            "righe": [["c1", "Suviana", 11.05, 44.13, "Emilia-Romagna", "", 44000, "installata", "bacino", 120, "jrc", 2, "", "esatta", "CC BY 4.0"],
                      ["c2", "Capoponte", 10.24, 44.41, "Emilia-Romagna", "Tizzano Val Parma", 180.5, "concessione", "fluente", 12, "arpae_er", 1, "", "esatta", "CC BY 4.0"],
                      ["c3", "Bargi", 11.07, 44.16, "Emilia-Romagna", "", 330000, "installata", "pompaggio", 400, "jrc", 3, "", "esatta", "CC BY 4.0"],
                      ["o4", "Centralina", 7.30, 45.10, "Piemonte", "", None, "", "nd", None, "osm", 1, "", "esatta", "ODbL 1.0"]],
            "n": 4, "potenza_kw": {"min": 180.5, "max": 330000}, "tipologie": {}, "fonti": {"arpae_er": "Arpae Emilia-Romagna"},
            "edizioni": {}, "attribuzione": {}, "nota": "", "disponibile": True}


class Silenzioso(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/api/idro/siti"):
            corpo = json.dumps(RISPOSTA).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        return super().do_GET()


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
            b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"Chromium non disponibile: {e}")
        yield b
        b.close()


def _apri(browser, base, query="?prova=1", larghezza=1500):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 950}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.goto(base + "idro-siti.html" + query)
    pg.wait_for_function(f"{S} && {S}.st.pronto && {S}.st.siti.length", timeout=30000)
    return ctx, pg


def test_slider_filtri_tabella_e_collegamento(browser, base):
    ctx, pg = _apri(browser, base)
    assert pg.locator(".rete-prova").is_visible()                         # dati sintetici dichiarati
    st = f"{S}.st"
    n = pg.evaluate(f"{st}.siti.length")
    assert n > 300 and pg.evaluate(f"{st}.filtrati.length") == n
    # gradini logaritmici dalla potenza più piccola alla più grande
    v = pg.evaluate(f"{st}.valori")
    pot = pg.evaluate(f"{st}.siti.map(s => s.potenza_kw).filter(x => x > 0)")
    assert v[0] == min(pot) and v[-1] == max(pot) and v == sorted(v) and len(v) > 20
    assert pg.inner_text("#potenza-min") and pg.inner_text("#potenza-max")
    # indicatore sinistro: «da … in su»
    pg.evaluate("() => { const i = document.getElementById('potenza-da'); i.value = 25; i.dispatchEvent(new Event('input')); i.dispatchEvent(new Event('change')); }")
    pmin = pg.evaluate(f"{st}.pmin")
    assert pmin == v[25] and float(pg.input_value("#filtro-pmin")) == pmin
    assert pg.evaluate(f"{st}.filtrati.every(s => s.potenza_kw === null || s.potenza_kw >= {pmin})")
    # indicatore destro: «fino a …»
    pg.evaluate("() => { const i = document.getElementById('potenza-a'); i.value = 40; i.dispatchEvent(new Event('input')); i.dispatchEvent(new Event('change')); }")
    pmax = pg.evaluate(f"{st}.pmax")
    assert pmax == v[40] and pg.evaluate(f"{st}.filtrati.every(s => s.potenza_kw === null || (s.potenza_kw >= {pmin} && s.potenza_kw <= {pmax}))")
    # senza i siti con la potenza non nota
    pg.uncheck("#senza-potenza")
    assert pg.evaluate(f"{st}.filtrati.every(s => s.potenza_kw !== null)")
    pg.check("#senza-potenza")
    # potenza scritta nei campi della ricerca: filtro esatto, slider sul gradino vicino
    pg.fill("#filtro-pmin", "1000"); pg.dispatch_event("#filtro-pmin", "change")
    pg.fill("#filtro-pmax", ""); pg.dispatch_event("#filtro-pmax", "change")
    assert pg.evaluate(f"{st}.pmin") == 1000 and pg.evaluate(f"{st}.pmax") is None
    assert "1 MW" in pg.inner_text("#potenza-scelta")
    # regione dal menu della ricerca: mappa e tabella
    pg.select_option("#filtro-regione", "03")
    pg.wait_for_timeout(300)
    assert pg.evaluate(f"{st}.filtrati.length > 0 && {st}.filtrati.every(s => s.cod === '03')")
    righe = pg.locator("#tabella-siti tbody tr")
    assert righe.count() == pg.evaluate(f"Math.min({st}.filtrati.length, 300)")
    assert all("Lombardia" == pg.inner_text(f"#tabella-siti tbody tr:nth-child({i + 1}) td:nth-child(2)") for i in range(min(3, righe.count())))
    # tipologia
    pg.uncheck("#tip-fluente")
    assert pg.evaluate(f"{st}.filtrati.every(s => s.tipologia !== 'fluente')")
    # ordinamento con l'intestazione della potenza: crescente, poi decrescente
    th = pg.locator("#tabella-siti th button").nth(3)
    th.click(); pg.wait_for_timeout(150)
    assert pg.get_attribute("#tabella-siti th:nth-child(4)", "aria-sort") == "ascending"
    asc = pg.evaluate(f"{st}.ordinati.map(s => s.potenza_kw).filter(x => x !== null)")
    assert asc == sorted(asc)
    th.click(); pg.wait_for_timeout(150)
    disc = pg.evaluate(f"{st}.ordinati.map(s => s.potenza_kw)")
    nn = [x for x in disc if x is not None]
    assert nn == sorted(nn, reverse=True) and disc[: len(nn)] == nn               # vuoti in fondo
    # comune (calcolato dai confini ISTAT) e clic su una riga
    pg.wait_for_function(f"{st}.comuniFatti", timeout=20000)
    com = pg.evaluate(f"(() => {{ const s = {st}.filtrati.find(x => x.istat); return s.comune + ' (' + s.prov + ')'; }})()")
    pg.fill("#filtro-comune", com); pg.dispatch_event("#filtro-comune", "change")
    pg.wait_for_timeout(300)
    assert pg.evaluate(f"{st}.filtrati.length >= 1 && {st}.filtrati.every(s => s.comune + ' (' + s.prov + ')' === {json.dumps(com)})")
    pg.locator("#tabella-siti tbody tr").first.click()
    pg.wait_for_timeout(400)
    assert pg.evaluate(f"{st}.sel") is not None and pg.locator("#passo-scelto").is_visible()
    assert com.split(" (")[0] in pg.inner_text("#scheda-sito")
    # collegamento: si riapre con le stesse scelte
    pg.wait_for_timeout(600)
    q = pg.evaluate("location.search")
    for k in ("pmin=1000", "reg=03", "tip=bacino_pompaggio_nd", "sito="):
        assert k in q, (k, q)
    ctx2 = browser.new_context(viewport={"width": 1500, "height": 950})
    pg2 = ctx2.new_page(); pg2.goto(base + "idro-siti.html" + q)
    pg2.wait_for_function("document.documentElement.dataset.collegamentoPronto !== undefined", timeout=30000)
    pg2.wait_for_timeout(500)
    assert pg2.evaluate(f"[{st}.reg, {st}.pmin, [...{st}.tipi].join('_'), {st}.sel !== null]") == ["03", 1000, "bacino_pompaggio_nd", True]
    ctx2.close()
    # CSV della ricerca
    with pg.expect_download() as d:
        pg.click("#scarica-dati button[data-formato='csv']")
    testo = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert "Fonte: EuGEnio" in testo and "DATI SINTETICI" in testo and "Licenza della riga" in testo and "ODbL" not in testo.split("Licenza della riga")[0]
    # azzera
    pg.click("#azzera-filtri")
    assert pg.evaluate(f"{st}.filtrati.length") == n and pg.evaluate(f"{st}.reg") == ""
    assert pg.errori == []
    ctx.close()


def test_clic_su_regione_e_tutta_italia(browser, base):
    ctx, pg = _apri(browser, base)
    st = f"{S}.st"
    pg.wait_for_timeout(800)
    # un punto della Sardegna senza siti sotto (i cerchi non contano sotto lo zoom 9)
    xy = pg.evaluate(f"""(() => {{ const m = {st}.m, r = document.getElementById('mappa-siti').getBoundingClientRect();
      for (let lat = 39.3; lat < 40.9; lat += 0.05) for (let lon = 8.7; lon < 9.6; lon += 0.05) {{
        const p = m.project([lon, lat]);
        if (!m.queryRenderedFeatures([[p.x - 6, p.y - 6], [p.x + 6, p.y + 6]], {{ layers: ['siti-punto'] }}).length) return [r.left + p.x, r.top + p.y];
      }} return null; }})()""")
    assert xy
    pg.mouse.click(*xy)
    pg.wait_for_function(f"{st}.reg === '20' && {st}.m.getZoom() > 6", timeout=10000)
    assert pg.input_value("#filtro-regione") == "20" and pg.evaluate(f"{st}.filtrati.every(s => s.cod === '20')")
    # clic sul punto di un sito: sito scelto, regione invariata
    xy2 = pg.evaluate(f"""(() => {{ const m = {st}.m, r = document.getElementById('mappa-siti').getBoundingClientRect(); const s = {st}.filtrati[0];
      const p = m.project([s.lon, s.lat]); return [r.left + p.x, r.top + p.y, s.k]; }})()""")
    pg.mouse.click(xy2[0], xy2[1])
    pg.wait_for_timeout(500)
    assert pg.evaluate(f"{st}.sel") == xy2[2] and pg.evaluate(f"{st}.reg") == "20"
    assert pg.locator("#tabella-siti tbody tr.evidenziata").count() == 1
    pg.click("#tutta-italia")
    pg.wait_for_function(f"{st}.reg === '' && {st}.m.getZoom() < 6", timeout=10000)
    assert "Acqua fluente" in pg.inner_text("#legenda-siti") and "1 GW" in pg.inner_text("#legenda-siti")
    assert pg.errori == []
    ctx.close()


def test_risposta_del_server(browser, base):
    """Forma vera di /api/idro/siti (colonne + righe): potenza di concessione segnata, siti senza potenza, nomi delle fonti."""
    ctx, pg = _apri(browser, base, query="")
    st = f"{S}.st"
    assert pg.evaluate(f"{st}.siti.length") == 4 and pg.locator(".rete-prova").count() == 0
    assert pg.evaluate(f"{st}.valori[0]") == 180.5 and pg.evaluate(f"{st}.valori.at(-1)") == 330000
    testo = pg.inner_text("#tabella-siti")
    assert "Suviana" in testo and "181 conc." in testo and "Arpae Emilia-Romagna" in testo and "JRC (+1)" in testo
    assert "4 siti" in pg.inner_text("#riassunto-siti") and "(1 senza potenza nota)" in pg.inner_text("#riassunto-siti")
    pg.uncheck("#senza-potenza")
    assert pg.evaluate(f"{st}.filtrati.length") == 3
    assert pg.errori == []
    ctx.close()
