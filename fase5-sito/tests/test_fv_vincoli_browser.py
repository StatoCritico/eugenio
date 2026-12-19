"""Fotovoltaico › «Valutazione vincoli per fotovoltaico a terra» (fv-vincoli.html, fv_vincoli.js; fase 18, 30/11/2026).

Sui file: voce sperimentale del menu dopo «CER – Sviluppo impianti FV» (tendina e telefono), avviso sperimentale, script
nell'ordine giusto, niente localStorage né dati di mercato, indirizzo del GSE solo in rete.js, avvertenza legale.
In Chromium con ?prova=1 (risposte sintetiche della pagina, nessun server): casella CER disabilitata e spenta sopra 1 MWp e
attiva sotto, particelle dai dati catastali e dal clic sulla mappa (Maiuscolo + clic le aggiunge), analisi finta con
giudizio, semafori e aree idonee in evidenza con la CER, scarico della relazione PDF, collegamento salvabile con i soli dati
catastali e le opzioni, 375 px senza scorrimento orizzontale, nessun errore JS.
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

S = "window.EUGENIO_FV_VINCOLI"


# ---------------------------------------------------------------------------------------------- file
def test_menu_pagina_e_script():
    t = (C.PARTI / "testata.html").read_text(encoding="utf-8")
    # (18/12/2026) prima voce di Fotovoltaico: CER – Sviluppo impianti FV, che stava prima, è passata a Rinnovabili
    assert ('<details class="pannello-gruppo" data-gruppo="fotovoltaico"><summary>Fotovoltaico</summary>\n          <ul>'
            '<li><a href="fv-vincoli.html">Valutazione vincoli per fotovoltaico a terra <span class="cantiere prova">sperimentale</span></a></li>') in t
    assert re.search(r'data-gruppo="fotovoltaico"><summary>Fotovoltaico</summary>\s*<ul class="tendina">\s*'
                     r'<li><a href="fv-vincoli.html">Valutazione vincoli per fotovoltaico a terra <span class="cantiere prova breve" title="sperimentale">', t)
    assert t.count('href="fv-vincoli.html"') == 2
    s = (SITO / "fv-vincoli.html").read_text(encoding="utf-8")
    assert "<h1>Valutazione vincoli per fotovoltaico a terra</h1>" in s and 'class="messaggio attenzione sperimentale"' in s
    assert "<title>EuGEnio – Valutazione vincoli per fotovoltaico a terra</title>" in s
    assert re.search(r'<script src="rete\.js\?v=\w+"></script>\s*<script src="cerca_luogo\.js\?v=\w+"></script>\s*<script src="fv_vincoli\.js\?v=\w+"></script>', s)
    assert re.search(r'<script src="collegamento\.js\?v=\w+"></script>', s)
    piatto = re.sub(r"\s+", " ", s)
    assert "CC BY-NC-SA 3.0 IT" in piatto and "certificato di destinazione urbanistica" in piatto and "nei file c'è solo il codice" in piatto
    for k in ("kwp", "unita", "fasce", "lettura", "margine", "pezzo", "cer", "agri", "pn", "pp", "sin"):
        assert f'data-collegamento="{k}"' in s
    assert C.main(["--controlla"]) == 0
    js = (SITO / "fv_vincoli.js").read_text(encoding="utf-8")
    codice = "\n".join(r for r in js.splitlines() if not r.lstrip().startswith("//"))
    assert "arcgis.com" not in js and "localStorage" not in codice and "sessionStorage" not in codice
    assert not re.search(r"(?i)\b(pun|psv|igi|ttf)\b", codice)
    assert "toLocaleString(" not in codice and "Intl.NumberFormat" not in codice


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
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.goto(base + "fv-vincoli.html" + query)
    pg.wait_for_function(f"{S} && {S}.st.pronto", timeout=30000)
    return ctx, pg


def _riga(pg, i, comune, foglio, particella):
    r = pg.locator("#righe-particelle .riga-particella").nth(i)
    campi = r.locator("input")
    if comune is not None:
        campi.nth(0).fill(comune)
    campi.nth(2).fill(foglio)
    campi.nth(3).fill(particella)


def test_casella_cer(browser, base):
    ctx, pg = _apri(browser, base)
    assert pg.locator(".rete-prova").is_visible()                       # dati sintetici dichiarati
    assert not pg.locator("#cer").is_disabled()                          # 999 kWp (predefinita dall'08/12/2026): attiva
    pg.check("#cer")
    pg.fill("#potenza", "1000")                                          # 1 MWp esatto: non vale più
    assert pg.locator("#cer").is_disabled() and not pg.locator("#cer").is_checked()
    assert "non vale" in pg.inner_text("#nota-cer")
    pg.fill("#potenza", "999")
    assert not pg.locator("#cer").is_disabled() and not pg.locator("#cer").is_checked()
    pg.fill("#potenza", "2")
    pg.select_option("#unita", "mwp")                                    # 2 MWp
    assert pg.locator("#cer").is_disabled()
    pg.fill("#potenza", "0.5")                                           # 0,5 MWp
    assert not pg.locator("#cer").is_disabled()
    assert not pg.errori, pg.errori
    ctx.close()


def test_analisi_relazione_e_collegamento(browser, base):
    ctx, pg = _apri(browser, base)
    _riga(pg, 0, "Rimini (RN)", "73", "140")
    pg.click("#aggiungi-particella")
    _riga(pg, 1, None, "73", "141")                                      # il comune si ripete da solo
    assert pg.locator("#righe-particelle .riga-particella").nth(1).locator("input").first.input_value() == "Rimini (RN)"
    pg.click("#trova-particelle")
    pg.wait_for_function("document.querySelectorAll('.riga-particella.trovata').length === 2", timeout=20000)
    assert "2 particelle trovate" in pg.inner_text("#messaggio-terreno")
    assert "Al massimo 10 valutazioni all'ora" in pg.inner_text("#valutazioni-rimaste")
    pg.check("#cer")
    pg.click("#analizza")
    pg.wait_for_function(f"{S}.st.esito && !document.querySelector('#scarica-relazione').disabled", timeout=30000)
    assert "Valutazioni rimaste in quest'ora: 9 di 10" in pg.inner_text("#valutazioni-rimaste")   # 01/12/2026
    testo = pg.inner_text("#esiti")
    assert "Giudizio sintetico: da verificare" in testo and "paesaggistici e beni culturali non ancora verificati" in testo
    # tre blocchi come le tre domande, nell'ordine
    titoli = pg.locator("#esiti .domanda-vincoli > h3").all_inner_texts()
    assert [t.split("\n")[-1].strip() for t in titoli] == ["Si può fare?", "Dove sono i vincoli?", "Cosa c'è intorno?"], titoli
    assert "Per particella" in testo and "Impianti FV esistenti per fascia" in testo
    assert pg.locator("[data-titolo='Area utile nei due scenari'] tbody tr").count() == 2
    assert pg.locator("[data-titolo='Per particella'] tbody tr").count() == 2
    assert "Cabina primaria più vicina" in testo and "con licenza CC BY-NC 4.0" in testo and "MWp stimati dalla superficie" in testo
    # tappa 4: «Concorrenza sulla rete» nel terzo blocco, una riga per fascia, solo numeri aggregati
    assert "Concorrenza sulla rete" in testo and "massimo tra le fonti" in testo
    assert pg.locator("[data-titolo='Progetti FV in iter nei comuni dentro le fasce'] tbody tr").count() == 5
    terzo = pg.locator("#esiti .domanda-vincoli").nth(2).inner_text()
    assert "Concorrenza sulla rete" in terzo and "Cabina primaria più vicina: CP DI PROVA" in terzo
    # con la CER e la classe «ordinaria» niente «non riconosciuta: regime ordinario»
    assert "non riconosciuta" not in testo and "Per la CER l'area idonea non serve" in testo
    for v in ("Destinazione urbanistica", "Usi civici", "MT/BT", "Gasdotti", "Acquedotti"):
        assert v in pg.inner_text("#verifiche-non-fatte")
    # lettura predefinita «prudente» (V1): area utile non disegnata, retino unico della parte esclusa (V2)
    assert "Area utile (lettura «prudente»)" in testo and "non si disegna" in testo
    assert pg.evaluate("window.EUGENIO_FV_VINCOLI.st.det.getSource('fv-utile').serialize().data.type") == "FeatureCollection"
    assert pg.evaluate("window.EUGENIO_FV_VINCOLI.st.det.getSource('fv-esclusa').serialize().data.type") == "Feature"
    assert "parte esclusa dai vincoli (tutti insieme)" in pg.inner_text("#legenda-vincoli")
    # «norma»: esiti aggiornati senza rifare l'analisi
    pg.select_option("#lettura", "norma")
    assert "Area utile (lettura «norma»)" in pg.inner_text("#esiti") and pg.evaluate(f"{S}.st.corpo.lettura") == "norma"
    assert pg.evaluate("window.EUGENIO_FV_VINCOLI.st.det.getSource('fv-utile').serialize().data.type") == "Feature"
    assert not pg.locator("#scarica-relazione").is_disabled() and not pg.locator("#scarica-utile").is_disabled()
    with pg.expect_download() as d:
        pg.click("#scarica-utile")
    import json
    gj = json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
    assert gj["features"][0]["geometry"]["type"] == "Polygon" and gj["features"][0]["properties"]["licenza"] == "CC BY-SA 4.0"   # D16: come la relazione
    pg.select_option("#lettura", "prudente")
    # impianti esistenti: strati accendibili distinti, nel cerchio della fascia più lontana
    pg.check("#strato-tzsam")
    pg.wait_for_function(f"{S}.st.impianti.get('impianti_fv_tzsam') && {S}.st.impianti.get('impianti_fv_tzsam').n === 6", timeout=10000)
    assert "TZ-SAM (6 nel cerchio), CC BY-NC 4.0, uso non commerciale; dati modificati" in pg.inner_text("#legenda-vincoli")
    # altri impianti da fonti rinnovabili (Global Energy Monitor, 06/12/2026): cerchi colorati per fonte, tabella per fascia
    assert "Altri impianti da fonti rinnovabili" in testo and "Eolico in progetto" in testo and "Parco eolico di prova" in testo
    assert "GEM" in pg.locator("[data-titolo='Progetti FV in iter nei comuni dentro le fasce'] thead").inner_text()
    pg.check("#strato-gem")
    pg.wait_for_function(f"{S}.st.gem && {S}.st.gem.n === 4", timeout=10000)
    leg = pg.inner_text("#legenda-vincoli")
    assert "Global Energy Monitor (4 nel cerchio)" in leg and "geotermia" in leg
    assert pg.evaluate(f"{S}.st.det.getLayoutProperty('fv-gem', 'visibility')") == "visible"
    assert pg.evaluate(f"{S}.st.det.getSource('fv-raggio').serialize().data.features.length") == 5
    assert "Aree idonee e area del GSE (CER)" in testo and pg.locator(".riquadro-idonee.in-evidenza").count() == 1
    # V4: classe con testo e colore propri («idonea, da confermare» nella prova con la CER)
    cl = pg.locator(".riquadro-idonee .classe-idonee-idonea_da_confermare")
    assert cl.count() == 1 and "da confermare" in cl.inner_text() and "valgono solo se confermati" in testo
    # 10/12/2026 (richiesta di Paolo): scheda riassuntiva per tema in cima ai risultati (otto temi, classi colorate), pendenza
    # per fasce con la parte oltre la soglia in evidenza, producibilità con la nota, registro dei rischi negli allegati
    sr = pg.locator("#scheda-riassuntiva")
    assert sr.count() == 1 and sr.locator("tbody tr").count() == 8 and sr.locator("tbody .classe-idonee").count() == 8
    assert pg.evaluate("document.querySelector('#esiti .giudizio').compareDocumentPosition(document.querySelector('#scheda-riassuntiva')) & 4")
    assert pg.evaluate("document.querySelector('#scheda-riassuntiva').compareDocumentPosition(document.querySelector('#esiti .domanda-vincoli')) & 4")
    for x in ("Pendenza del terreno", "Rete elettrica e cabina primaria più vicina", "Impianti esistenti, concorrenza e cumulo"):
        assert x in sr.inner_text(), x
    assert pg.locator("[data-titolo='Superficie per fasce di pendenza'] tbody tr").count() == 5
    assert "Pendenza del terreno" in testo and pg.locator(".barra-pendenza .fascia-pendenza").count() >= 5
    assert pg.locator(".barra-pendenza .oltre-soglia").count() >= 1 and "oltre la soglia: tolta dall'area utile" in testo
    assert "Producibilità stimata" in testo and "non sostituisce un calcolo di producibilità" in testo and "30° verso sud" in testo
    # 18/12/2026: «Norme regionali e scadenze» (registro normativo, dati di prova), prima delle verifiche non fatte
    nr = pg.locator("#norme-regionali")
    assert "Norme regionali e scadenze" in nr.text_content() and "L.R. di prova" in nr.text_content()
    assert nr.locator("a[href='https://www.example.org/']").count() >= 1 and "Atti nazionali" in nr.text_content()
    assert pg.evaluate("() => { const a = document.getElementById('norme-regionali'), b = document.getElementById('verifiche-non-fatte'); return !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING); }")
    allegati = pg.locator("#allegati-relazione").text_content()
    assert "Allegato 4 – Registro dei rischi" in allegati and "Condizione per procedere" in allegati and "registro dei rischi" in allegati
    assert cl.evaluate("e => getComputedStyle(e).backgroundColor") == "rgb(0, 121, 107)"
    # file: numeri in CSV con la licenza (CC BY-NC per i numeri TZ-SAM); area utile in GeoJSON solo se disegnabile
    assert pg.locator("#scarica-utile").is_disabled()                    # lettura prudente: tagliata da strati chiusi
    with pg.expect_download() as d:
        pg.click("#scarica-numeri")
    csv = Path(d.value.path()).read_text(encoding="utf-8-sig")
    # D16: alluvioni (CC BY-SA 4.0) vicine al terreno → CSV CC BY-SA, con l'asterisco e la nota TZ-SAM (CC BY-NC)
    assert "Licenza di questo file: CC BY-SA 4.0*" in csv and "con licenza CC BY-NC 4.0: quella parte" in csv
    # D4: concorrenza nel CSV (solo numeri aggregati per fascia, colonne per stato, righe a parte D2, cabina)
    assert "Concorrenza sulla rete: progetti FV in iter per fascia" in csv and "VIA favorevoli scadute (più di 5 anni) n, fuori totale" in csv
    assert "Comuni con fonte prevalente Terna" in csv and "Concorrenza: cabina primaria più vicina" in csv and "pesat" not in csv.lower()
    assert "Fascia strade senza classifica m;20" in csv
    assert "Impianti FV esistenti per fascia" in csv and "Pendenza esclusa prudente %;15" in csv
    assert "Altri impianti da fonti rinnovabili per fascia (Global Energy Monitor, CC BY 4.0)" in csv
    # D9: allegato 2 della relazione come elenco nel CSV; i tre allegati nel riquadro a scomparsa della pagina
    assert "Allegato 2 – Verifiche non fatte automaticamente" in csv and "Controlli senza dati aperti;Gasdotti" in csv
    al = pg.locator("#allegati-relazione")
    assert al.count() == 1 and al.evaluate("e => e.open") is False
    al.locator("summary").click()
    ta = al.inner_text()
    for x in ("Allegato 1 – Nota sulla legislazione regionale", "Emilia-Romagna", "Allegato 2 – Verifiche non fatte automaticamente",
              "Allegato 3 – Nota sulle licenze", "Perché solo numeri", "Elaborazione su dati Terna (prova)"):
        assert x in ta, x
    # tappa 2: licenza dei risultati nella pagina e nota «cartografia ricognitiva» con i collegamenti per il vincolo vero
    lic = pg.locator("#esiti .licenza-risultati.licenza-sa")
    assert lic.count() == 1 and "CC BY-SA 4.0*" in lic.text_content() and "GeoJSON dell'area utile" in lic.text_content()
    assert lic.locator("a").get_attribute("href").startswith("https://creativecommons.org/licenses/by-sa/4.0")
    note = pg.locator("#esiti .nota-ricognitiva")
    assert note.count() == 2 and "non certificativa" in note.first.text_content()
    assert note.first.locator("a").first.get_attribute("href") == "https://sitap.cultura.gov.it/"
    assert pg.locator(".gruppo-vincoli .semaforo").count() == 5 and "dato non ancora disponibile" in pg.text_content("#esiti")
    assert "regione=" not in pg.evaluate("location.search")             # la regione della piccola mappa non va nel collegamento
    assert re.search(r"252\.008 m²", testo)                              # punto delle migliaia
    corpo = pg.evaluate(f"{S}.st.corpo")
    assert corpo["cer"] is True and corpo["potenza_kwp"] == 999 and [p["particella"] for p in corpo["particelle"]] == ["140", "141"]
    assert corpo["particelle"][0]["comune"] == "099014"
    # relazione PDF (in prova: PDF sintetico fatto nel browser)
    with pg.expect_download() as d:
        pg.click("#scarica-relazione")
    f = d.value
    assert f.suggested_filename.endswith(".pdf") and Path(f.path()).read_bytes().startswith(b"%PDF")
    assert "Download avviato" in pg.inner_text("#messaggio-relazione")
    # collegamento: solo dati catastali e opzioni, poi pagina nuova che rifà l'analisi
    pg.wait_for_function("/calcolato=1/.test(document.getElementById('collegamento-indirizzo').value)", timeout=10000)
    link = pg.input_value("#collegamento-indirizzo")
    assert "p=099014**73*140_099014**73*141" in link and "cer=1" in link and "kwp=999" in link
    ctx.close()
    ctx, pg = _apri(browser, base, query="?" + link.split("?", 1)[1])
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    assert pg.locator("#cer").is_checked() and pg.locator(".riga-particella.trovata").count() == 2
    assert not pg.errori, pg.errori
    ctx.close()


def test_fasce_e_parametri(browser, base):
    ctx, pg = _apri(browser, base)
    assert pg.evaluate(f"{S}.fasceKm()")["valori"] == [1, 3, 5, 10, 20]
    pg.fill("#fasce", "2, 7.5;30 2")
    assert pg.evaluate(f"{S}.fasceKm()")["valori"] == [2, 7.5, 30]
    pg.fill("#fasce", "1, 60")
    _riga(pg, 0, "Rimini (RN)", "73", "140")
    pg.click("#analizza")
    pg.wait_for_function("/50/.test(document.getElementById('messaggio-analisi').textContent)", timeout=10000)
    pg.fill("#fasce", "4, 12")
    pg.click(".parametri-vincoli summary")
    pg.fill("#margine", "10")
    pg.fill("#pezzo", "2000")
    pg.fill("#pendenza-prudente", "12")
    pg.uncheck("#sin-idonei")
    pg.click("#analizza")
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    c = pg.evaluate(f"{S}.st.corpo")
    assert "20 % della superficie necessaria" not in pg.inner_text("#esiti")       # pezzo scritto dall'utente
    assert c["pendenza_prudente_pct"] == 12 and c["pendenza_norma_pct"] == 20 and c["sin_idonei"] is False
    assert "oltre il 12 % nella «prudente»" in pg.inner_text("#esiti") and "non considerati aree idonee" in pg.inner_text("#esiti")
    assert c["fasce_km"] == [4, 12] and c["margine_m"] == 10 and c["pezzo_min_m2"] == 2000 and c["lettura"] == "prudente"
    assert "12 km" in pg.inner_text("#esiti") and "pezzo minimo 2.000 m²" in pg.inner_text("#esiti")
    pg.wait_for_function("/fasce=/.test(document.getElementById('collegamento-indirizzo').value)", timeout=10000)
    link = pg.input_value("#collegamento-indirizzo")
    assert "margine=10" in link and "pp=12" in link and "sin=0" in link
    # cambiare la lettura con una soglia di pendenza propria chiede di rifare l'analisi (la soglia passata è quella scelta)
    pg.select_option("#lettura", "norma")
    assert pg.locator("#scarica-relazione").is_disabled()
    assert not pg.errori, pg.errori
    ctx.close()


def test_scegli_sulla_mappa_e_telefono(browser, base):
    ctx, pg = _apri(browser, base, 375)
    pg.click("#modo-mappa")
    assert pg.locator("#aiuto-mappa").is_visible() and not pg.locator("#aiuto-catasto").is_visible()
    pg.evaluate(f"{S}.st.det.jumpTo({{center: [12.60, 44.03], zoom: 15}})")
    pg.locator("#mappa-dettaglio").scroll_into_view_if_needed()
    box = pg.locator("#mappa-dettaglio").bounding_box()
    pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    pg.wait_for_function("document.querySelectorAll('.riga-particella.trovata').length === 1", timeout=20000)
    pg.keyboard.down("Shift")
    pg.mouse.click(box["x"] + box["width"] / 2 + 120, box["y"] + box["height"] / 2)
    pg.keyboard.up("Shift")
    pg.wait_for_function("document.querySelectorAll('.riga-particella.trovata').length === 2", timeout=20000)
    pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)                 # senza Maiuscolo: ricomincia
    pg.wait_for_function("document.querySelectorAll('.riga-particella.trovata').length === 1", timeout=20000)
    pg.click("#analizza")
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    assert not pg.errori, pg.errori
    ctx.close()


def test_trova_indirizzo(browser, base):
    """08/12/2026 (Paolo): senza dati catastali «Trova sulla mappa» cerca l'indirizzo (come nelle pagine degli edifici):
    trovato → mappa sul punto con il segnaposto e «Scegli sulla mappa»; non trovato → comune."""
    import json as J
    risposte = {"Viale Ghirotti 286": {"righe": [{"lat": 44.1326, "lon": 12.2597, "esito": "ok", "indirizzo_trovato": "VIALE GIOVANNI GHIROTTI 286",
                                               "comune_catasto": "CESENA", "fonte_punto": "ANNCSU", "mappale": "", "foglio_catasto": ""}]},
                "via che non c'è": {"righe": [{"esito": "non_trovato", "lat": None, "lon": None, "nota": "via non trovata"}]}}
    def patrimonio(route):
        testo = route.request.post_data_buffer.decode("utf-8", "replace")
        chiave = next(k for k in risposte if k in testo)
        route.fulfill(status=200, content_type="application/json", body=J.dumps(risposte[chiave]))
    ctx, pg = _apri(browser, base)
    pg.route("**/api/patrimonio", patrimonio)
    assert pg.input_value("#potenza") == "999"                         # (08/12/2026) potenza predefinita
    r = pg.locator("#righe-particelle .riga-particella").nth(0).locator("input")
    r.nth(0).fill("Cesena"); r.nth(2).fill(""); r.nth(3).fill("")
    pg.fill("#terreno-indirizzo", "Viale Ghirotti 286")
    pg.click("#trova-particelle")
    pg.wait_for_function("() => /Trovato: VIALE GIOVANNI GHIROTTI 286, CESENA/.test(document.getElementById('messaggio-terreno').textContent)", timeout=15000)
    pg.wait_for_function(f"() => !{S}.st.det.isMoving() && {S}.st.det.getZoom() > 15", timeout=10000)
    c = pg.evaluate(f"() => [{S}.st.det.getCenter().lng, {S}.st.det.getCenter().lat]")
    assert abs(c[0] - 12.2597) < 0.01 and abs(c[1] - 44.1326) < 0.01, c
    assert pg.locator("#mappa-dettaglio .maplibregl-marker").count() == 1
    assert pg.get_attribute("#modo-mappa", "aria-pressed") == "true"
    # indirizzo non trovato: la mappa va sul comune
    pg.fill("#terreno-indirizzo", "via che non c'è")
    pg.click("#trova-particelle")
    pg.wait_for_function("() => /non trovato \\(o senza coordinate\\): la mappa è sul comune/.test(document.getElementById('messaggio-terreno').textContent)", timeout=15000)
    # con foglio e particella vale il catasto, l'indirizzo non si cerca
    _riga(pg, 0, "Rimini", "73", "140")
    pg.click("#trova-particelle")
    pg.wait_for_function("() => /Particella trovata/.test(document.getElementById('messaggio-terreno').textContent)", timeout=15000)
    assert not pg.errori, pg.errori
    ctx.close()


def test_trova_solo_comune(browser, base):
    """«Trova sulla mappa» con il solo comune (07/12/2026, Paolo): la mappa si ingrandisce sui confini del comune."""
    ctx, pg = _apri(browser, base)
    r = pg.locator("#righe-particelle .riga-particella").nth(0).locator("input")
    r.nth(0).fill("Cesena")
    r.nth(2).fill("")
    r.nth(3).fill("")
    pg.click("#trova-particelle")
    pg.wait_for_function("() => /Comune di Cesena/.test(document.getElementById('messaggio-terreno').textContent)", timeout=15000)
    pg.wait_for_timeout(1500)                                          # fine dell'animazione della mappa
    c = pg.evaluate(f"() => {{ const m = {S}.st.det, b = m.getBounds(); return [m.getCenter().lng, m.getCenter().lat, b.getEast() - b.getWest()]; }}")
    assert abs(c[0] - 12.25) < 0.2 and abs(c[1] - 44.12) < 0.2 and c[2] < 1.0, c
    assert pg.evaluate(f"() => {S}.st.det.querySourceFeatures('fv-comune').length") >= 1
    r.nth(0).fill("Comune che non esiste")
    pg.click("#trova-particelle")
    pg.wait_for_function("() => /non riconosciuto/.test(document.getElementById('messaggio-terreno').textContent)", timeout=5000)
    assert not pg.errori, pg.errori
    ctx.close()
