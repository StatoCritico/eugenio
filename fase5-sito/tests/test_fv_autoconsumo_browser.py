"""«Calcolo FV in autoconsumo» (26/12/2026) nel browser, con le rotte del meteo finte e il motore vero: quattro schede da tastiera,
tabella dei valori uguale al catalogo, curva di carico letta sul posto, richieste di rete senza consumi, dati mancanti chiesti e non
inventati, collegamento, file scaricati, passaggio da «Vincoli», telefono e temi."""
from __future__ import annotations

import functools
import json
import math
import os
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
MODELLO = SITO / "strumenti" / "FV_autoconsumo.xlsx"
CATALOGO = json.loads((SITO / "dati/fv/campi.json").read_text(encoding="utf-8"))
pytestmark = pytest.mark.skipif(not (SITO / "fv_autoconsumo_calcolo.js").exists(), reason="manca il motore della fase 20")


def _ore() -> dict:
    """Clima inventato di Rimini: 8.760 ore in ora solare, con giorni sereni e coperti."""
    g, d, t = [], [], []
    for i in range(8760):
        n, h = i // 24, i % 24 + 0.5
        dec, w = math.radians(-23.4 * math.cos(2 * math.pi * (n + 10) / 365)), math.radians((h - 12.15) * 15)
        s = math.sin(math.radians(44)) * math.sin(dec) + math.cos(math.radians(44)) * math.cos(dec) * math.cos(w)
        k = 0.45 + 0.55 * ((n * 7919 % 100) / 100)
        x = max(0.0, 950 * s * k)
        g.append(round(x, 1))
        d.append(round(x * (1.1 - k), 1))
        t.append(round(14 - 9 * math.cos(2 * math.pi * (n - 20) / 365) + 4 * math.sin((h - 8) / 24 * 6.28), 1))
    return {"ghi": g, "dhi": d, "t": t}


ORE = _ore()
GL = ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"]                      # vista 3D di «Producibilità»
FONTE = "EuGEnio, dati Open-Meteo.com, CC BY 4.0"
TIPO = {"istat": "099014", "comune": "Rimini", "lat": 44.06, "lon": 12.57, "quota_m": 12, "anni": [2016, 2025], "anno": "tipo", "periodo": "2016-2025", "inizio": "2025-01-01T00:00:00+01:00",
        "passo_ore": 1, "riferimento": "inizio", "tempo": "solare", "con_orizzonte": False, "note": [], "scarto_ghi_annuo_pct": 3.0, "fonte": FONTE, "licenza": "CC BY 4.0", **ORE}


def reale(anno):
    n = 8784 if anno % 4 == 0 else 8760
    return {"istat": "099014", "comune": "Rimini", "anno": anno, "inizio": f"{anno}-01-01T00:00:00+00:00", "passo_ore": 1, "fonte": FONTE, **{k: (v + v)[:n] for k, v in ORE.items()}}


@pytest.fixture(scope="module")
def base():
    class Zitto(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Zitto, directory=str(SITO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=GL)
        except Exception as e:  # noqa: BLE001
            chrome = shutil.which("google-chrome")
            if not chrome:
                pytest.skip(f"Chromium non disponibile: {e}")
            b = p.chromium.launch(executable_path=chrome, args=[*GL, "--no-sandbox"])
        yield b
        b.close()


@pytest.fixture
def apri(base, browser):
    aperti = []

    def _apri(query="", larghezza=1440, tema=None, api=None, pagina="fv-autoconsumo.html"):
        cx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
        aperti.append(cx)
        if tema:
            cx.add_init_script(f"localStorage.setItem('tema', '{tema}')")
        pg = cx.new_page()
        pg.errori, pg.richieste = [], []
        pg.on("pageerror", lambda e: pg.errori.append(str(e)))
        pg.on("request", lambda r: pg.richieste.append((r.method, unquote(r.url), r.post_data_buffer or b"", json.dumps(r.headers))))

        def finta(r):
            u = r.request.url
            if api and api(r, u):
                return
            if "/api/anno-tipo/" in u and "/ore" in u:
                r.fulfill(json=TIPO)
            elif "clima-orario" in u:
                r.fulfill(json=reale(int(u.split("anno=")[1])))
            else:
                r.fulfill(status=503, json={"detail": "prova"})
        pg.route("**/api/**", finta)
        pg.goto(base + pagina + query)
        return pg
    yield _apri
    for c in aperti:
        c.close()


PRONTO = "window.EUGENIO_FV_PAGINA && EUGENIO_FV_PAGINA.st.ris && EUGENIO_FV_PAGINA.st.conf"
RIMINI = "?regione=08&comune=099014"


def _curva(browser_page):
    return browser_page.evaluate("EUGENIO_CURVE.esempio(2024, 98765)")


def _scheda(pg, nome):
    pg.click(f"#scheda-{nome}")
    pg.wait_for_selector(f"#pannello-{nome}:not([hidden])")


def test_schede_da_tastiera_e_nell_indirizzo(apri):
    pg = apri()
    pg.wait_for_selector("#fv-gruppi .fv-gruppo", state="attached")
    assert pg.locator("#pannello-luogo").is_visible() and pg.locator("#lato-luogo").is_visible() and pg.locator("#lato-cifre").is_hidden()
    pg.focus("#scheda-luogo")
    for tasto, nome in (("ArrowRight", "valori"), ("ArrowRight", "risultati"), ("End", "sintesi"), ("ArrowRight", "luogo"), ("ArrowLeft", "sintesi"), ("Home", "luogo"), ("ArrowRight", "valori")):
        pg.keyboard.press(tasto)
        assert pg.evaluate("document.activeElement.dataset.scheda") == nome
        assert pg.evaluate("[...document.querySelectorAll('#schede [role=tab]')].filter((b) => b.tabIndex === 0 && b.getAttribute('aria-selected') === 'true').map((b) => b.dataset.scheda)") == [nome]
        assert pg.evaluate("[...document.querySelectorAll('[role=tabpanel]')].filter((p) => !p.hidden).map((p) => p.id)") == [f"pannello-{nome}"]
    assert pg.locator("#lato-cifre").is_visible() and pg.locator("#lato-luogo").is_hidden()
    pg.wait_for_function("location.search.includes('scheda=valori')")
    pg.emulate_media(media="print")
    assert pg.evaluate("[...document.querySelectorAll('[role=tabpanel]')].every((p) => getComputedStyle(p).display !== 'none')")
    assert not pg.errori, pg.errori


def test_tabella_uguale_al_catalogo(apri):
    pg = apri("?scheda=valori")
    pg.wait_for_selector("#fv-gruppi .fv-gruppo")
    pg.check("input[name=fv-livello][value=avanzato]")
    x = pg.evaluate("""() => [...document.querySelectorAll('#fv-gruppi tr[id^=riga-]')].map((r) => { const c = r.querySelector('.fv-cella'), n = r.querySelector('.fv-nota');
        return { id: r.id.slice(5), nome: r.querySelector('label, .fv-nome').textContent, cella: c ? c.textContent : (n.textContent.match(/Cella (\\S+)\\.$/) || [])[1], gruppo: r.closest('details').dataset.gruppo, vede: r.offsetParent !== null || !r.closest('details').open }; })""")
    campi = {c["id"]: c for c in CATALOGO["campi"] if not c["id"].startswith("curva_quarto_")}      # i quarti d'ora arrivano con la curva di carico
    assert sorted(r["id"] for r in x) == sorted(campi)                                  # ognuno una volta sola
    ordine = [c["id"] for c in CATALOGO["campi"] if c["tipo"] != "oraria"]
    gruppi = list(dict.fromkeys(c["gruppo"] for c in CATALOGO["campi"]))
    assert list(dict.fromkeys(r["gruppo"] for r in x if r["gruppo"] in gruppi)) == [g for g in gruppi if any(r["gruppo"] == g for r in x)]
    for g in gruppi:                                                                   # nel gruppo: sottogruppi riuniti, poi ordine del catalogo
        voci = [c for c in CATALOGO["campi"] if c["gruppo"] == g and c["tipo"] != "oraria"]
        attese = [c["id"] for s in dict.fromkeys(c["sottogruppo"] for c in voci) for c in voci if c["sottogruppo"] == s]
        assert [r["id"] for r in x if r["gruppo"] == g and r["id"] in ordine] == attese, g
    for r in x:
        c = campi[r["id"]]
        assert r["cella"] == c["cella"] and r["nome"].startswith(c["nome"]) and r["vede"], r
    # niente esce dal pannello, dove non si vedrebbe (le griglie scorrono dentro di sé)
    fuori = """() => { const d = document.querySelector('.pannello').getBoundingClientRect().right; return [...document.querySelectorAll('#fv-gruppi input, #fv-gruppi select, #fv-gruppi .fv-cella, #fv-gruppi .fv-griglia')]
        .filter((e) => e.offsetParent && !(e.tagName === 'INPUT' && e.closest('.fv-griglia')) && e.getBoundingClientRect().right > d + 1).map((e) => e.id || e.className); }"""
    pg.evaluate("document.querySelectorAll('#fv-gruppi details').forEach((d) => { d.open = true; })")
    for larghezza in (1440, 1000, 390):
        pg.set_viewport_size({"width": larghezza, "height": 900})
        assert pg.evaluate(fuori) == [], larghezza
    pg.set_viewport_size({"width": 1440, "height": 900})
    # essenziali: solo le voci di base (e la curva di carico)
    pg.check("input[name=fv-livello][value=base]")
    visti = set(pg.evaluate("[...document.querySelectorAll('#fv-gruppi tr[id^=riga-]')].filter((r) => !r.hidden).map((r) => r.id.slice(5))"))
    assert visti == {c["id"] for c in CATALOGO["campi"] if c["livello"] == "base"} | {"curva_consumi"}
    assert not pg.errori, pg.errori


def test_valori_limiti_predefiniti_e_dati_mancanti(apri):
    pg = apri(RIMINI + "&scheda=valori")
    pg.wait_for_function(PRONTO)
    # senza consumi e prezzo: nessun VAN, si chiedono i dati
    assert pg.evaluate("EUGENIO_FV_PAGINA.st.ris.economia") is None and pg.evaluate("EUGENIO_FV_PAGINA.st.ris.anno.produzione") > 300000
    assert "VAN" not in pg.inner_text("#lato-numeri") and "Per il risultato completo manca" in pg.inner_text("#lato-cifre")
    _scheda(pg, "risultati")
    pg.click("#fv-manca button:has-text('il consumo annuo')")
    assert pg.evaluate("document.activeElement.id") == "v-consumo_annuo" and pg.locator("#pannello-valori").is_visible()
    pg.fill("#v-consumo_annuo", "400.000")
    pg.fill("#v-prezzo_f1", "0,21")
    pg.wait_for_function("EUGENIO_FV_PAGINA.st.ris && EUGENIO_FV_PAGINA.st.ris.economia")
    assert pg.evaluate("EUGENIO_FV_PAGINA.st.valori.consumo_annuo") == 400000 and "VAN" in pg.inner_text("#lato-numeri") and "manca" not in pg.inner_text("#lato-cifre")
    # limiti: il valore sbagliato non si usa e si dice quale
    pg.fill("#v-inclinazione", "120")
    assert pg.get_attribute("#v-inclinazione", "aria-invalid") == "true" and "al massimo 90" in pg.inner_text("#riga-inclinazione") and "1 errore" in pg.inner_text("#fv-conta")
    assert "inclinazione" not in pg.evaluate("Object.keys(EUGENIO_FV_PAGINA.st.valori)")
    pg.fill("#v-inclinazione", "12,5")
    assert "3 valori cambiati" in pg.inner_text("#fv-conta") and "1 cambiato" in pg.inner_text("[data-gruppo^='2'] summary")
    pg.fill("#v-inclinazione", "")
    pg.press("#v-inclinazione", "Tab")
    assert pg.input_value("#v-inclinazione") == "30" and "2 valori cambiati" in pg.inner_text("#fv-conta")
    pg.fill("#v-inclinazione", "10")
    pg.click("[data-gruppo^='2'] .fv-gruppo-azioni button")
    assert pg.input_value("#v-inclinazione") == "30" and pg.input_value("#v-consumo_annuo") == "400000"
    # dodici mesi incollati da Excel in verticale
    pg.check("input[name=fv-livello][value=avanzato]")
    pg.evaluate("""() => { const e = document.querySelector('[aria-label="Consumi mensili in F1, gen"]'), d = new DataTransfer(); d.setData('text', Array.from({ length: 12 }, (_, i) => `${i + 1}.500,5`).join('\\r\\n'));
        e.closest('details').open = true; e.focus(); e.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }""")
    assert pg.evaluate("EUGENIO_FV_PAGINA.st.valori.consumi_f1[0]") == [i * 1000 + 500.5 for i in range(1, 13)]
    assert not pg.errori, pg.errori


def test_la_curva_e_i_consumi_non_escono_dal_browser(apri, tmp_path):
    """Tutte le richieste della pagina, corpo e indirizzo: solo file del sito e rotte del meteo, tutte GET, senza un valore dei consumi."""
    pg = apri(RIMINI + "&scheda=valori")
    pg.wait_for_function(PRONTO)
    testo = _curva(pg)
    f = tmp_path / "RISERVATO_IT001E12345678.csv"
    f.write_text(testo, encoding="utf-8")
    pg.set_input_files("#file-curva_consumi", str(f))
    pg.wait_for_function("EUGENIO_FV_PAGINA.st.curve.curva_consumi")
    t = pg.inner_text("#fv-gruppi")
    totale = pg.evaluate("Math.round(EUGENIO_FV_PAGINA.st.curve.curva_consumi.kwh)")                # 98.765 meno il 29 febbraio
    assert 98000 < totale < 98765 and "8.760 (100,0 %)" in t and f"{totale / 1000:.3f} kWh" in t and "1 cambiato" in pg.inner_text("[data-gruppo^='3'] summary") and "La curva di carico è del 2024" in t
    pg.fill("#v-prezzo_f1", "0,2137")
    pg.check("input[name=fv-livello][value=avanzato]")
    pg.evaluate("EUGENIO_FV_PAGINA.imposta('spesa_annua', 87654); EUGENIO_FV_PAGINA.imposta('prelievo_misurato', [[7771, 7772, 7773, 7774, 7775, 7776, 7777, 7778, 7779, 7770, 7769, 7768]])")
    pg.click("#riga-curva_consumi + tr button:has-text('Usa il meteo del 2024')")
    pg.wait_for_function("EUGENIO_FV_PAGINA.st.meteo && EUGENIO_FV_PAGINA.st.meteo.anno === 2024 && EUGENIO_FV_PAGINA.st.conf && EUGENIO_FV_PAGINA.st.ris.economia")
    assert pg.evaluate("EUGENIO_FV_PAGINA.st.ris.anno.consumo") == pytest.approx(totale, rel=1e-4)
    _scheda(pg, "risultati")
    pg.wait_for_selector("[data-blocco=t-consuntivo]")
    _scheda(pg, "sintesi")
    formati = ["csv", "xlsx", "ods", "pdf", "ore"]
    for k in formati:
        with pg.expect_download() as d:
            pg.click(f"#fv-scarica-dati [data-formato={k}]")
        assert os.path.getsize(d.value.path()) > 2000, k
    if MODELLO.exists():
        with pg.expect_download(timeout=90000) as d:
            pg.click("#fv-excel")
        assert os.path.getsize(d.value.path()) > 100000
    pg.wait_for_timeout(600)
    valori = {r.split(";")[2] for r in testo.splitlines()[1:] if len(r.split(";")[2]) >= 6}
    vietati = ["RISERVATO", "IT001E", "98765", "87654", "7771", "7774", "98.765", str(totale), f"{totale / 1000:.3f}"]
    assert len(pg.richieste) > 20 and any("clima-orario/099014?anno=2024" in u for _, u, _, _ in pg.richieste)
    for metodo, url, corpo, testate in pg.richieste:
        assert metodo == "GET" and corpo == b"", (metodo, url)
        p = urlparse(url)
        if p.scheme in ("blob", "data"):
            continue
        if "/api/" in p.path:
            assert re.fullmatch(r"/api/(anno-tipo/099014/ore|edifici/clima-orario/099014)", p.path) and set(parse_qs(p.query)) <= {"anno", "estremi_rad", "periodo", "terreno"}, url
        for v in vietati:
            assert v not in url and v not in testate.replace("fv-autoconsumo.html", ""), (v, url)
        assert not any(v in url or v.replace(",", ".") in url for v in valori), url
    # nemmeno nel collegamento, nella memoria del browser o in quella della scheda
    ind = unquote(pg.input_value("#collegamento-indirizzo") + pg.url + pg.evaluate("JSON.stringify(localStorage) + JSON.stringify(sessionStorage)"))
    assert "prezzo_f1*0.2137" in ind and not any(v in ind for v in vietati)
    assert not pg.errori, pg.errori


def test_consumi_automatici_inverter_ottimizzato_e_indicatori(apri):
    """30/12/2026: senza curva valgono le bollette (o il totale annuo), con la curva sempre la curva; gli zeri restano zeri; l'inverter
    scelto è quello con il VAN più alto; tabella degli indicatori con il MIRR."""
    pg = apri("?istat=099014&scheda=valori&valori=potenza_kwp*120*scelta_inverter*ottimizzata*prezzo_f1*0.21*prezzo_zonale*80*profilo_f*ospedale")
    pg.wait_for_function("document.documentElement.dataset.fvPronto > 1", timeout=30000)
    righe = "data_ora;kWh\n" + "\n".join(f"2025-{m:02d}-{g:02d} {h:02d}:00;{0 if h < 6 else 90}" for m, n in enumerate([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], 1) for g in range(1, n + 1) for h in range(24))
    pg.set_input_files("#file-curva_consumi", {"name": "curva.csv", "mimeType": "text/csv", "buffer": righe.encode()})
    pg.wait_for_function("document.querySelector('#lato-numeri').textContent.includes('per ripagarsi')", timeout=20000)
    pg.click("[role=tab] >> text=Grafici e risultati")
    pg.wait_for_selector("[data-blocco=g-dc-ac-van]", timeout=20000)
    cifre = pg.inner_text("[data-blocco=cifre]")
    assert "inverter scelto dal calcolo" in cifre and "su 591 MWh" in cifre.replace("\u00a0", " ")                      # 18 ore × 365 × 90 kWh: gli zeri non si stimano
    tab = pg.inner_text("[data-blocco=t-indicatori]")
    assert all(x in tab for x in ("TIR modificato (MIRR)", "Indice di profitto", "Rapporto benefici/costi", "Rendita annua equivalente")) and "LLCR" not in tab
    assert "inverter scelto" in pg.inner_text("[data-blocco=g-dc-ac-van]")
    pg.click("[role=tab] >> text=Sintesi")
    assert "curva di carico" in pg.text_content("#fv-ipotesi") and not pg.errori


def test_collegamento_riaperto(apri):
    pg = apri(RIMINI)
    pg.wait_for_function(PRONTO)
    pg.select_option("#fv-sole", "anno_p90")
    pg.wait_for_function("EUGENIO_FV_PAGINA.st.meteo && EUGENIO_FV_PAGINA.st.meteo.testo.includes('P90')")
    _scheda(pg, "valori")
    pg.fill("#v-potenza_kwp", "123,4")
    pg.fill("#v-prezzo_f1", "0,3")
    pg.fill("#v-consumo_annuo", "77777")
    pg.select_option("#v-scenario", "cer")
    pg.evaluate("EUGENIO_FV_PAGINA.imposta('iper_aliquote', [[170, null, 40]]); EUGENIO_FV_PAGINA.imposta('data_cer', '2026-02-03')")
    pg.wait_for_function("document.querySelector('#collegamento-indirizzo').value.includes('data_cer')")
    pg.wait_for_timeout(500)
    u = pg.input_value("#collegamento-indirizzo")
    assert "77777" not in u and len(u) < 600
    pg2 = apri("?" + u.split("?", 1)[1])
    pg2.wait_for_function(PRONTO)
    pg2.wait_for_timeout(500)
    v = pg2.evaluate("EUGENIO_FV_PAGINA.st.valori")
    assert v == {"potenza_kwp": 123.4, "prezzo_f1": 0.3, "scenario": "cer", "iper_aliquote": [[170, None, 40]], "data_cer": "2026-02-03"}
    assert pg2.locator("#pannello-valori").is_visible() and pg2.input_value("#fv-sole") == "anno_p90" and pg2.input_value("#fv-comune") == "Rimini (RN)" and pg2.input_value("#v-potenza_kwp") == "123,4"
    assert parse_qs(urlparse(pg2.input_value("#collegamento-indirizzo")).query) == parse_qs(urlparse(u).query)
    assert "il consumo annuo" in pg2.inner_text("#lato-cifre")
    # valori fuori limite, sconosciuti o riservati scritti a mano nell'indirizzo: ignorati
    pg3 = apri(RIMINI + "&valori=inclinazione*900*boh*1*consumo_annuo*5*scenario*xx*azimut*-90")
    pg3.wait_for_function(PRONTO)
    assert pg3.evaluate("EUGENIO_FV_PAGINA.st.valori") == {"azimut": -90}
    assert not pg.errori + pg2.errori + pg3.errori


def test_anno_sostituito_e_server_spento(apri):
    def api(r, u):
        if "clima-orario" in u:
            r.fulfill(json=reale(2025))
            return True
        return False
    pg = apri(RIMINI, api=api)
    pg.wait_for_function(PRONTO)
    pg.select_option("#fv-anno-reale", "2023", force=True)
    pg.check("input[name=fv-fonte][value=anno_reale]")
    pg.wait_for_function("document.getElementById('fv-messaggio-meteo').textContent.includes('il 2023 non c')")
    assert pg.evaluate("EUGENIO_FV_PAGINA.st.meteo") is None
    pg = apri(RIMINI, api=lambda r, u: r.fulfill(status=503, json={"detail": "i dati meteo di questo comune non sono ancora sul server"}) or True)
    pg.wait_for_function("document.getElementById('fv-messaggio-meteo').classList.contains('errore')")
    assert "non sono ancora sul server" in pg.inner_text("#fv-messaggio-meteo")
    # resta la strada del file, con le coordinate scritte a mano
    righe = "GHI;DHI;T\n" + "\n".join(f"{g};{d};{t}" for g, d, t in zip(ORE["ghi"], ORE["dhi"], ORE["t"]))
    pg.check("input[name=fv-fonte][value=file]")
    pg.set_input_files("#fv-file-meteo", {"name": "stazione.csv", "mimeType": "text/csv", "buffer": righe.encode()})
    pg.wait_for_function("EUGENIO_FV_PAGINA.st.meteo")
    pg.fill("#fv-lat", "44,06")
    pg.press("#fv-lat", "Tab")
    pg.fill("#fv-lon", "12,57")
    pg.press("#fv-lon", "Tab")
    pg.wait_for_function(PRONTO)
    assert pg.evaluate("EUGENIO_FV_PAGINA.st.ris.anno.produzione") > 300000


@pytest.mark.parametrize("larghezza,tema", [(1440, "dark"), (390, "light")])
def test_grafici_tabelle_e_nessuno_scorrimento(apri, larghezza, tema):
    pg = apri(RIMINI + "&scheda=risultati&valori=prezzo_f1*0.21*capacita*100*scenario*cer*potenza_impegnata*60", larghezza, tema)
    pg.wait_for_function(PRONTO)
    pg.evaluate("EUGENIO_FV_PAGINA.imposta('consumo_annuo', 400000)")
    pg.wait_for_selector("[data-blocco=g-sensibilita] svg")
    # tutte le cifre dell'anno e dell'economia ci sono, e il bilancio torna
    a = pg.evaluate("EUGENIO_FV_PAGINA.st.ris.anno")
    for k in ("produzione", "consumo", "autoconsumo", "immissione", "prelievo", "tagliata", "picco_prelievo", "condivisa"):
        assert isinstance(a[k], (int, float)), (k, a[k])
    assert a["autoconsumo"] + a["prelievo"] == pytest.approx(a["consumo"]) and pg.evaluate("Object.values(EUGENIO_FV_PAGINA.st.ris.ambiente).slice(0, 3).every(Number.isFinite)")
    assert pg.evaluate("EUGENIO_FV_PAGINA.st.ris.economia.ricavi_1") > 0
    assert not re.search(r"(?m)^[–−]\s*$|[–−]0(?![,.\d])", pg.inner_text(".cifre"))
    blocchi = pg.evaluate("[...document.querySelectorAll('#fv-risultati [data-blocco]')].map((b) => b.dataset.blocco)")
    for b in ("flussi", "giorno", "ore-mesi", "settimana", "durata", "taglie", "taglie-van", "capacita", "capacita-van", "dc-ac", "dc-ac-van", "cassa", "sensibilita", "mensile-orario", "condivisa"):
        assert f"g-{b}" in blocchi, b
    for b in ("mesi", "fasce", "cassa", "c-taglie", "c-capacita", "c-dc_ac", "sens"):
        assert f"t-{b}" in blocchi, b
    assert pg.evaluate("[...document.querySelectorAll('#fv-risultati .fv-tela')].every((g) => g.querySelector('svg') && g.querySelector('.grafico-apri') && g.nextElementSibling.querySelectorAll('button').length === 2)")
    assert not pg.evaluate("[...document.querySelectorAll('#fv-risultati svg *')].some((e) => [...e.attributes].some((a) => /NaN|undefined|Infinity/.test(a.value)))")
    assert not re.search(r"NaN|undefined|Infinity|\[object", pg.inner_text("main"))
    # valori al passaggio, da tastiera
    pg.focus("[data-blocco=g-giorno] svg.osservabile")
    pg.keyboard.press("ArrowRight")
    assert "produzione" in pg.evaluate("[...document.querySelectorAll('[aria-live]')].map((e) => e.textContent).join(' ')")
    pg.select_option("#fv-mese", "0")
    assert "Giorno medio di gennaio" in pg.inner_text("#fv-risultati")
    # tabella ordinabile
    pg.click("[data-blocco=t-mesi] button.ordina >> nth=1")
    assert pg.locator("[data-blocco=t-mesi] tbody tr >> nth=0").inner_text().split()[0] in ("dicembre", "gennaio")
    with pg.expect_download() as d:
        pg.click("[data-blocco=g-flussi] .fv-immagini button:has-text('SVG')")
    s = Path(d.value.path()).read_text(encoding="utf-8")
    assert "var(--" not in s and "Fonte: EuGEnio" in s and "#ffffff" in s
    assert pg.evaluate("document.documentElement.dataset.theme || 'dark'") == tema
    for n in ("luogo", "valori", "risultati", "sintesi"):
        _scheda(pg, n)
        assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), n
        assert not re.search(r"NaN|undefined|\[object", pg.inner_text("main")), n
    assert not pg.errori, pg.errori


def test_arrivo_da_altre_pagine(apri):
    pg = apri("?istat=099014&kwp=998.5&lat=44.10000&lon=12.50000&incl=25&az=-10&perdite=12&gamma=-0.41&noct=47&tipo=terra&da=vincoli&p=099014**12*34")
    pg.wait_for_function(PRONTO)
    v = pg.evaluate("EUGENIO_FV_PAGINA.st.valori")
    assert (v["potenza_kwp"], v["inclinazione"], v["azimut"], v["perdite"], v["posa"], v["lat"], v["lon"]) == (998.5, 25, -10, 12, "terra", 44.1, 12.5)
    assert (v["gamma"], v["noct"]) == (-0.41, 47) and pg.input_value("#v-gamma") == "-0,41"
    t = pg.inner_text("#fv-da-altra-pagina")
    assert "Valutazione vincoli" in t and "a terra" in t and "calcolato" not in pg.get_attribute("#fv-da-altra-pagina a", "href")
    pg.wait_for_timeout(600)
    assert "da=" not in pg.url and "kwp=" not in pg.url and "potenza_kwp*998.5" in unquote(pg.url)          # resta solo il collegamento normale
    # cinque aree disegnate su un tetto: le più piccole si uniscono
    aree = [{"id": i, "kwp": k, "inclinazione": 20, "azimut": a, "ombre": 5} for i, (k, a) in enumerate([(50, 0), (40, -90), (10, 80), (20, 100), (5, 90)])]
    dati = {"versione": 1, "origine": "producibilita", "comune": {"istat": "099014", "nome": "Rimini"}, "lat": 44.06, "lon": 12.56, "modulo": {"gamma": -0.4, "noct": 48}, "perdite": 11.5, "aree": aree}
    pg = apri()
    pg.evaluate("(d) => sessionStorage.setItem('eugenio-fv-aree', JSON.stringify(d))", dati)
    pg.goto(pg.url.split("?")[0] + "?da=aree")
    pg.wait_for_function(PRONTO)
    v = pg.evaluate("EUGENIO_FV_PAGINA.st.valori")
    assert v["potenza_kwp"] == 50 and v["potenza_kwp_2"] == 40 and v["potenza_kwp_3"] == 35 and v["ombre"] == 5 and abs(pg.evaluate("EUGENIO_FV_PAGINA.valore('azimut_3')") - 92.86) < 0.6
    assert (v["gamma"], v["noct"], v["perdite"]) == (-0.4, 48, 11.5) and pg.evaluate("EUGENIO_FV_PAGINA.ingressi().valori.gamma") == -0.4
    assert "Le aree sono 5" in pg.inner_text("#fv-da-altra-pagina")
    assert not pg.errori, pg.errori


def test_pulsante_dai_vincoli(apri):
    pg = apri("?prova=1", pagina="fv-vincoli.html")
    pg.wait_for_function("window.EUGENIO_FV_VINCOLI && EUGENIO_FV_VINCOLI.st.pronto")
    assert pg.is_hidden("#verso-autoconsumo-box")
    r = pg.locator("#righe-particelle .riga-particella >> nth=0").locator("input")
    for i, v in ((0, "Rimini (RN)"), (2, "73"), (3, "140")):
        r.nth(i).fill(v)
    pg.click("#analizza")
    pg.wait_for_selector("#verso-autoconsumo-box:not([hidden])", timeout=20000)
    q = {k: v[0] for k, v in parse_qs(urlparse(pg.get_attribute("#verso-autoconsumo", "href")).query).items()}
    e = pg.evaluate("EUGENIO_FV_VINCOLI.st.esito")
    assert q["da"] == "vincoli" and q["istat"] == e["particelle"][0]["istat"] and 0 < float(q["kwp"]) <= e["potenza_kwp"] + 0.1 and q["tipo"] in ("terra", "agri")
    if "az" in q:
        assert float(q["az"]) == e["sole"]["orientamento"] - 180
    assert "Calcolo FV in autoconsumo" in pg.inner_text("#verso-autoconsumo-nota")


@pytest.mark.skipif(not MODELLO.exists() or not shutil.which("soffice"), reason="servono il modello Excel e LibreOffice")
@pytest.mark.parametrize("caso", ["annuo", "curva_batteria", "cer_anno_reale"])
def test_excel_ricalcolato_uguale_alla_pagina(apri, tmp_path, caso):
    """Il file scaricato, ricalcolato da LibreOffice, dà gli stessi risultati della pagina (sezione «Controllo» di Dati)."""
    openpyxl = pytest.importorskip("openpyxl")
    pg = apri(RIMINI + "&scheda=sintesi&valori=prezzo_f1*0.21*prezzo_zonale*70" + {"curva_batteria": "*capacita*100*potenza_kwp*150", "annuo": "", "cer_anno_reale":
              "*scenario*cer*potenza_kwp*90*potenza_kwp_2*60*azimut_2*-90*inclinazione_2*10*quota_debito*50*tasso_debito*5*tipo_soggetto*impresa*limite_immissione*70&fonte=anno_reale&anno_meteo=2024"}[caso])
    pg.wait_for_function(PRONTO)
    if caso == "cer_anno_reale":                                                       # meteo in UTC, bollette per fascia, due orientamenti, imposte e debito
        assert pg.evaluate("[EUGENIO_FV_PAGINA.st.meteo.riferimento, EUGENIO_FV_PAGINA.valore('anno')]") == ["utc", 2024]
        pg.evaluate("EUGENIO_FV_PAGINA.imposta('modo_consumi', 'mensili_fasce'); ['consumi_f1', 'consumi_f2', 'consumi_f3'].forEach((k, j) => EUGENIO_FV_PAGINA.imposta(k, [Array.from({ length: 12 }, (_, i) => 9000 / (j + 1) + 137 * i)]))")
    elif caso == "annuo":
        pg.evaluate("EUGENIO_FV_PAGINA.imposta('consumo_annuo', 400000)")
    else:
        f = tmp_path / "curva.csv"
        f.write_text("\n".join(r for i, r in enumerate(_curva(pg).splitlines()) if i == 0 or i % 97), encoding="utf-8")       # con buchi da ricostruire
        pg.set_input_files("#file-curva_consumi", str(f))
    pg.wait_for_function("EUGENIO_FV_PAGINA.st.ris && EUGENIO_FV_PAGINA.st.ris.economia && EUGENIO_FV_PAGINA.st.conf")
    with pg.expect_download(timeout=90000) as d:
        pg.click("#fv-excel")
    d.value.save_as(tmp_path / "fv.xlsx")
    ris = pg.evaluate("(({ anno, economia }) => ({ anno, economia }))(EUGENIO_FV_PAGINA.st.ris)")
    subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp_path}/lo", "--headless", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", str(tmp_path / "ric"), str(tmp_path / "fv.xlsx")], check=True, capture_output=True, timeout=400)
    wb = openpyxl.load_workbook(tmp_path / "ric" / "fv.xlsx", data_only=True, read_only=True)
    dati = {}
    for riga in wb["Dati"].iter_rows(min_row=340, max_row=380, max_col=8):
        for c in riga:
            if c.value is not None:
                dati[c.coordinate] = c.value
    confronti = 0
    for c in CATALOGO["controllo"]:
        if not c["percorso"] or not c["cella_foglio"]:
            continue
        a, b = c["percorso"].split(".")
        atteso, pagina, foglio = ris[a][b], dati.get(c["cella"]), dati.get(c["cella_foglio"])
        if atteso is None:
            continue
        assert pagina == pytest.approx(atteso, rel=1e-9, abs=1e-9), c["id"]
        assert foglio == pytest.approx(atteso, rel=1e-4 if a == "economia" else 1e-6, abs=1e-6), f"{c['id']}: pagina {atteso}, foglio {foglio}"
        confronti += 1
    assert confronti >= 9


@pytest.mark.parametrize("quante", [1, 3])
def test_stesso_totale_di_producibilita(base, browser, quante):
    """Aree disegnate in «Producibilità con le ombre» e portate qui con il pulsante: stesso meteo, stesse perdite, stesso totale entro lo 0,1 %."""
    import test_fv3d_browser as P3
    ctx, pg = P3._apri(browser, base + "fv-producibilita.html?archivio=demo")
    try:
        pg.route("**/api/anno-tipo/**", lambda r: r.fulfill(json=TIPO))                    # la risposta intera del server, per le due pagine
        P3._demo(pg)
        pg.click("#aree-tutte")
        if quante == 1:
            pg.evaluate(f"(() => {{ {P3.S}.aree.splice(1); }})()")
        pg.evaluate("(() => { const e = document.getElementById('gamma'); e.value = -0.31; e.dispatchEvent(new Event('change', { bubbles: true })); })()")
        pg.click("#calcola-fv")
        P3.attendi(pg, "!document.getElementById('porta-autoconsumo').disabled", 60000)
        kwh = float(re.search(r"([\d.]+) kWh all'anno", pg.inner_text("#messaggio-fv")).group(1).replace(".", ""))
        pg.click("#porta-autoconsumo")
        pg.wait_for_url("**/fv-autoconsumo.html?*")
        pg.wait_for_function(PRONTO)
        v = pg.evaluate("({ v: EUGENIO_FV_PAGINA.st.valori, a: EUGENIO_FV_PAGINA.st.ris.anno, aree: JSON.parse(sessionStorage.getItem('eugenio-fv-aree')) })")
        assert len(v["aree"]["aree"]) == quante and v["v"]["gamma"] == -0.31 and pg.evaluate("EUGENIO_FV_PAGINA.valore('noct')") == v["aree"]["modulo"]["noct"]
        assert v["a"]["potenza_kwp"] == pytest.approx(sum(a["kwp"] for a in v["aree"]["aree"]), abs=0.02)
        # qui in più c'è l'inverter vero: rendimento a carico parziale, avvio e taglio. Senza, i totali coincidono; con, la differenza è piccola e la pagina la dice
        scarto = v["a"]["produzione"] / kwh - 1
        assert -0.005 < scarto <= 0.003, f"{scarto:+.4%}"
        assert "ai diversi carichi" in pg.inner_text("#fv-da-altra-pagina")
        ideale = pg.evaluate("""() => { const i = EUGENIO_FV_PAGINA.ingressi(); Object.assign(i.valori, { curva_inverter: [[5, 10, 20, 30, 50, 100], [100, 100, 100, 100, 100, 100]], soglia_avvio: 0, dc_ac: 0.8 });
            return EUGENIO_AUTOCONSUMO.calcola(i).anno.produzione; }""")
        assert ideale == pytest.approx(kwh, rel=1e-3), f"{ideale / kwh - 1:+.4%}"
        assert not pg.errori, pg.errori
    finally:
        ctx.close()
