"""Rinnovabili › «Opportunità idroelettriche» (idro.html, idro.js; fase 19, agente F, 18/12/2026).

Sui file: voce attiva e sperimentale del menu Rinnovabili (tendina e telefono), avviso sperimentale, script nell'ordine
giusto, niente localStorage né dati di mercato, indirizzo del GSE solo in rete.js, numeri con numeri.js.
In Chromium con ?prova=1 (risposte sintetiche della pagina, nessun server): comune scelto per nome, scouting finto con la
tabella delle alternative filtrabile per tipo, scheda e «Approfondisci» con i grafici, collegamento senza poligoni del GSE,
nessun errore JS. Lo screenshot va in /home/claude/idro_pagina.png se la cartella c'è.
"""
from __future__ import annotations

import functools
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

S = "window.EUGENIO_IDRO"


# ---------------------------------------------------------------------------------------------- file
def test_menu_pagina_e_script():
    t = (C.PARTI / "testata.html").read_text(encoding="utf-8")
    assert t.count('href="idro.html"') == 2 and 'data-pagina="idro.html"' not in t
    assert '<li><a href="idro.html">Opportunità idroelettriche <span class="cantiere prova">sperimentale</span></a></li>' in t
    assert re.search(r'<li><a href="idro.html">Opportunità idroelettriche <span class="cantiere prova breve" title="sperimentale">', t)
    gruppi = {g["id"]: g for g in C.gruppi_menu(t)}
    rin = gruppi["rinnovabili"]["voci"]
    # (20/12/2026) dopo «Opportunità idroelettriche» viene «Siti idroelettrici» (idro-siti.html)
    assert [v["pagina"] for v in rin[-2:]] == ["idro.html", "idro-siti.html"] and rin[-2]["tipo"] == ""
    assert "idro.html" not in C.pagine_in_corso(t)
    s = (SITO / "idro.html").read_text(encoding="utf-8")
    assert "<h1>Opportunità idroelettriche</h1>" in s and '<p class="gruppo-servizio">Rinnovabili</p>' in s
    assert 'class="messaggio attenzione sperimentale"' in s and "<title>EuGEnio – Opportunità idroelettriche</title>" in s
    assert len(re.findall(r'href="idro.html"[^>]*aria-current="page"', s)) == 2
    assert re.search(r'<script src="grafici\.js\?v=\w+"></script>\s*<script src="tabella_ordinabile\.js\?v=\w+"></script>', s)
    assert re.search(r'<script src="righello\.js\?v=\w+"></script>\s*<script src="rete\.js\?v=\w+"></script>\s*<script src="idro\.js\?v=\w+"></script>', s)
    piatto = re.sub(r"\s+", " ", s)
    for x in ("CC BY-NC-SA 3.0 IT", "Contains modified Copernicus Emergency Management Service information", "ODbL 1.0",
              "AMBER Barrier Atlas", "solo il codice", "Valori economici (tuoi)", "FER X"):
        assert x in piatto, x
    assert "idro.html" in (C.PARTI / "home.toml").read_text(encoding="utf-8")
    assert C.main(["--controlla"]) == 0
    js = (SITO / "idro.js").read_text(encoding="utf-8")
    codice = "\n".join(r for r in js.splitlines() if not r.lstrip().startswith("//"))
    assert "arcgis.com" not in js and "localStorage" not in codice and "sessionStorage" not in codice
    assert not re.search(r"(?i)\b(pun|psv|igi|ttf)\b", codice)
    assert "toLocaleString(" not in codice and "Intl.NumberFormat" not in codice
    # collegamento: mai il poligono del GSE (solo il codice «cod»)
    leggi = codice[codice.index("leggi: () =>"):codice.index("applica:")]
    assert "cod: a && a.tipo === \"cabina\" ? a.cod_ac" in leggi and "st.gse" not in leggi and "geometria" in leggi
    assert "a.tipo === \"poligono\" ? vertici(a.geometria" in leggi


# ---------------------------------------------------------------------------------------------- Chromium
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
            b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"Chromium non disponibile: {e}")
        yield b
        b.close()


def _apri(browser, base, larghezza=1366, query="?prova=1"):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900})
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.goto(base + "idro.html" + query)
    pg.wait_for_function(f"{S} && {S}.st.pronto", timeout=30000)
    return ctx, pg


def test_scouting_alternative_e_approfondimento(browser, base):
    ctx, pg = _apri(browser, base)
    assert pg.locator(".rete-prova").is_visible()                         # dati sintetici dichiarati
    assert pg.input_value("#par-hmin") == "5" and pg.input_value("#par-pmin") == "50" and pg.input_value("#par-minimo") == "15"
    assert pg.input_value("#lettura") == "prudente"
    pg.fill("#comune", "Bardi (PR)")
    pg.click("#trova-comune")
    pg.wait_for_function(f"{S}.st.area && {S}.st.area.tipo === 'comune'", timeout=20000)
    assert "Comune di Bardi" in pg.inner_text("#area-stato")
    pg.click("#analizza")
    pg.wait_for_function(f"{S}.st.esito && !document.querySelector('#scarica-relazione').disabled", timeout=30000)
    assert "Scouting rimasti in quest'ora: 9 di 10" in pg.inner_text("#valutazioni-rimaste")
    testo = pg.inner_text("#esiti")
    assert "Indice di sfruttamento" in testo and "Copertura dei dati sugli impianti" in testo and "Licenze e fonti" in testo
    righe = pg.locator("#tabella-alternative tbody tr:not(.riga-dettaglio)")
    # (19/12/2026) schede per potenza: «≥ 50 kW» (predefinita) e «< 50 kW»; insieme fanno tutte le alternative
    sopra = pg.evaluate(f"{S}.st.esito.alternative.filter((a) => a.potenza_kw >= 50).length")
    assert 0 < sopra < 12 and righe.count() == sopra
    assert "≥ 50 kW" in pg.inner_text("#scheda-pot-sopra") and pg.get_attribute("#scheda-pot-sopra", "aria-selected") == "true"
    pg.click("#scheda-pot-sotto")
    assert righe.count() == 12 - sopra and "pot=sotto" in pg.evaluate("location.search")
    nb = pg.evaluate(f"{S}.st.esito.alternative.filter((a) => a.tipo === 'B' && a.potenza_kw < 50).length")
    assert pg.inner_text(".conta-tipo[data-tipo='B']") == str(nb)            # conteggi dei tipi nella scheda scelta
    pg.click("#scheda-pot-sopra")
    assert righe.count() == sopra
    # filtro per tipo: senza B restano le altre (nella scheda scelta)
    pg.locator(".filtri-idro input[data-tipo='B']").uncheck()
    assert righe.count() == sopra - pg.evaluate(f"{S}.st.esito.alternative.filter((a) => a.tipo === 'B' && a.potenza_kw >= 50).length")
    pg.locator(".filtri-idro input[data-tipo='B']").check()
    pg.select_option("#filtro-classe", "non idonea")
    assert righe.count() == pg.evaluate(f"{S}.st.esito.alternative.filter((a) => a.classe === 'non idonea' && a.potenza_kw >= 50).length")
    pg.select_option("#filtro-classe", "")
    # la scelta di un'alternativa dell'altra scheda (es. dalla mappa) porta su quella scheda
    piccola = pg.evaluate(f"{S}.st.esito.alternative.find((a) => a.potenza_kw < 50).id")
    pg.evaluate(f"{S}.scegli('{piccola}')")
    assert pg.get_attribute("#scheda-pot-sotto", "aria-selected") == "true"
    pg.click("#avviso-scelta .chiudi")
    pg.click("#scheda-pot-sopra")
    # numeri col punto delle migliaia
    assert re.search(r"\d\.\d{3}", pg.inner_text("#tabella-alternative"))
    # (19/12/2026) colonna dei motivi compatta: solo i codici; un clic apre e chiude il dettaglio, il doppio clic sceglie
    assert pg.locator("#tabella-alternative td.colonna-codici .codice-h").count() >= 12
    dett = pg.locator("#tabella-alternative tr.riga-dettaglio")
    prima = pg.evaluate(f"{S}.st.sel")
    righe.first.click()
    assert dett.count() == 1 and " – " in dett.first.inner_text()
    assert pg.evaluate(f"{S}.st.sel") == prima                                # il clic semplice non sceglie
    righe.first.click()
    assert dett.count() == 0
    righe.first.dblclick()
    assert "Controlli H1–H11" in pg.inner_text("#scheda-alternativa")
    assert pg.locator("#avviso-scelta").is_visible() and "Vai alla scheda" in pg.inner_text("#avviso-scelta")
    pg.click("#avviso-scelta .bottone")
    assert pg.locator("#avviso-scelta").count() == 0
    # dal dettaglio, il pulsante «Scegli e apri la scheda» (per il telefono, senza doppio clic)
    id2 = righe.nth(1).locator("td").first.inner_text().strip()
    righe.nth(1).click()
    righe.nth(1).locator("xpath=following-sibling::tr[1]").locator("button").click()
    assert pg.evaluate(f"{S}.st.sel") == id2
    righe.first.dblclick()
    pg.click("#approfondisci")
    pg.wait_for_function("document.querySelector('#grafico-profilo svg') && document.querySelector('#grafico-durata svg')", timeout=20000)
    ap = pg.inner_text("#approfondimento")
    assert "Iter autorizzativo" in ap and "Registro dei rischi" in ap and "R.D. 1775/1933" in ap
    assert pg.locator("#grafico-mesi svg rect").count() >= 12
    assert pg.locator("#approfondimento .grafico-apri").count() >= 3            # pulsante ↗ dei grafici
    # alternative sulla mappa
    n = pg.evaluate(f"{S}.st.m.getSource('idro-alt').serialize().data.features.length")
    assert n == 2 * sopra                                                   # solo la scheda scelta, presa e tracciato
    url = pg.evaluate("location.search")
    assert "tipo=comune" in url and "comune=034002" in url and "alt=" in url
    pg.evaluate(f"() => {{ const s = {S}.st; s.m.fitBounds([[9.62, 44.55], [9.82, 44.70]], {{ duration: 0 }}); }}")
    pg.locator("#tabella-alternative").scroll_into_view_if_needed()
    pg.wait_for_timeout(800)
    cartella = Path("/home/claude")
    if cartella.exists():
        pg.screenshot(path=str(cartella / "idro_pagina.png"), full_page=False)
    assert not pg.errori, pg.errori
    ctx.close()


def test_poligono_ed_economia(browser, base):
    ctx, pg = _apri(browser, base)
    pg.click("#modo-poligono")
    pg.evaluate(f"""() => {{ const s = {S}.st; s.disegno = [[9.70, 44.60], [9.80, 44.60], [9.80, 44.66]]; }}""")
    pg.click("#fine-poligono")
    assert pg.evaluate(f"{S}.st.area.tipo") == "poligono"
    pg.click("#riquadro-economia summary")
    pg.check("#economia-attiva")
    pg.fill("#costo-kw", "5000")
    assert "FER X" in pg.inner_text("#nota-fer-x") and "inserisci il tuo" in pg.inner_text("#nota-fer-x")
    pg.click("#analizza")
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    corpo = pg.evaluate(f"{S}.st.corpo")
    assert corpo["economia"] == {"costo_eur_kw": 5000, "ricavo_eur_mwh": None}
    assert corpo["parametri"]["minimo_tecnico"] == 0.15
    url = pg.evaluate("location.search")
    assert "tipo=poligono" in url and "pol=9.7%2C44.6" in url
    assert not pg.errori, pg.errori
    ctx.close()


def test_telefono_senza_scorrimento(browser, base):
    ctx, pg = _apri(browser, base, larghezza=375)
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert not pg.errori, pg.errori
    ctx.close()


def test_ortofoto_vuota_saltata_da_sola(browser, base):
    """(20/12/2026, Bardi) La RER 2023-24 non ha immagini nella val Ceno: il server le dichiara vuote (X-Ortofoto-Vuota) e
    la pagina deve passare da sola alla fonte successiva (prima restava sulla RER e si vedeva solo il contesto sfocato)."""
    import io
    import json
    from PIL import Image
    fonti = {"fonti": [
        {"id": "rer2023", "nome": "Ortofoto RER 2023-24 (20 cm)", "licenza": "CC BY 4.0", "citazione": "RER", "scheda": "https://x/",
         "copia": True, "zoom": [12, 19], "riquadro": [9.19, 43.73, 12.84, 45.16], "tessere": "/api/ortofoto/rer2023/{z}/{x}/{y}.jpg?t=1"},
        {"id": "agea", "nome": "AGEA – ortofoto RGB", "licenza": "CC BY 4.0", "citazione": "AGEA", "scheda": "https://x/",
         "copia": True, "zoom": [10, 18], "riquadro": [6, 36, 19, 48], "tessere": "/api/ortofoto/agea/{z}/{x}/{y}.jpg"}]}
    b = io.BytesIO(); Image.new("RGBA", (256, 256), (0, 0, 0, 0)).save(b, "PNG"); vuota = b.getvalue()
    b = io.BytesIO(); Image.new("RGB", (256, 256), (90, 120, 80)).save(b, "JPEG"); foto = b.getvalue()
    ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    pg = ctx.new_page()
    errori = []
    pg.on("pageerror", lambda e: errori.append(str(e)))
    pg.route("**/api/ortofoto/fonti", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(fonti)))
    hv = {"X-Ortofoto-Vuota": "1", "Access-Control-Expose-Headers": "X-Ortofoto-Vuota"}
    pg.route(re.compile(r".*/api/ortofoto/rer2023/.*"), lambda r: r.fulfill(status=200, body=vuota, headers={"Content-Type": "image/png", **hv}))
    pg.route(re.compile(r".*/api/ortofoto/agea/.*"), lambda r: r.fulfill(status=200, body=foto, headers={"Content-Type": "image/jpeg"}))
    pg.goto(base + "idro.html?prova=1")
    pg.wait_for_function(f"{S} && {S}.st.pronto", timeout=30000)
    pg.evaluate(f"{S}.st.m.jumpTo({{ center: [9.745, 44.62], zoom: 16 }})")
    pg.wait_for_function(f"{S}.st.fonte && {S}.st.fonte.id === 'agea'", timeout=20000)
    assert pg.input_value("#fonte-dettaglio") == "agea"
    assert not errori, errori
    ctx.close()
