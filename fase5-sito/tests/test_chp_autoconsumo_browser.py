"""«Calcolo CHP in autoconsumo» nel browser (30/12/2026) con il caso d'esempio inventato: quattro schede da tastiera, dati mancanti chiesti e non
inventati, prezzi dell'utente, listini finti, modelli senza costi, richieste di rete senza consumi, collegamento, file scaricati (Excel
ricalcolato con LibreOffice e confrontato con la pagina, Word aperto e controllato), telefono e temi."""
from __future__ import annotations

import functools
import io
import json
import re
import shutil
import subprocess
import threading
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
ESEMPI = SITO / "esempi"
MODELLO = SITO / "strumenti" / "CHP_autoconsumo.xlsx"
CATALOGO = json.loads((SITO / "dati/chp/campi.json").read_text(encoding="utf-8"))
SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")
P = "EUGENIO_CHP_PAGINA"
RIMINI = "?regione=08&comune=099014"


def _mesi(v):
    return {"2025": [v] * 12, "2026": [v] * 11 + [None]}


FASCE = {"F1": _mesi(120), "F2": _mesi(110), "F3": _mesi(90)}
LISTINI = {"aggiornato": "2026-12-30", "anni": [2025, 2026], "in_attesa": [], "sezioni": [
    {"id": "elettricita", "titolo": "Energia elettrica", "indici": [
        {"id": "intercenter-ee19-2026", "titolo": "Intercent-ER, prova", "fonte": "Intercent-ER", "unita": "€/MWh", "lotti": {"1": {"nome": "Lotto 1", "varianti": FASCE}}},
        {"id": "pun", "titolo": "borsa", "fonte": "borsa", "unita": "€/MWh", "lotti": {"": {"nome": "", "varianti": {k: _mesi(666) for k in FASCE}}}}]},
    {"id": "gas", "titolo": "Gas", "indici": [{"id": "psv-da-arera", "titolo": "Indice del gas, ARERA", "fonte": "ARERA", "licenza": "CC BY-SA 4.0", "unita": "€/MWh", "lotti": {"": {"nome": "", "varianti": {"": _mesi(40)}}}}]}]}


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
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            chrome = shutil.which("google-chrome")
            if not chrome:
                pytest.skip(f"Chromium non disponibile: {e}")
            b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        yield b
        b.close()


def _meteo():
    import datetime as dt
    g = [dt.date(2023, 1, 1) + dt.timedelta(days=i) for i in range(1450)]
    return {"storico": {"t": [str(x) for x in g], "gg20": [max(0.0, round(15 - abs(x.timetuple().tm_yday - 197) / 9 * -1 - 15, 2)) for x in g]}}


@pytest.fixture
def apri(base, browser):
    aperti = []

    def _apri(query=RIMINI, larghezza=1440, tema=None, worker=True):
        cx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
        aperti.append(cx)
        if tema:
            cx.add_init_script(f"localStorage.setItem('tema', '{tema}')")
        if not worker:
            cx.add_init_script("delete window.Worker")
        pg = cx.new_page()
        pg.errori, pg.richieste = [], []
        pg.on("pageerror", lambda e: pg.errori.append(str(e)))
        pg.on("console", lambda m: pg.errori.append(m.text) if m.type == "error" else None)
        pg.on("request", lambda r: pg.richieste.append((r.method, unquote(r.url), r.post_data_buffer or b"")))
        pg.route("**/api/**", lambda r: r.fulfill(json=_meteo()) if "/api/meteo/" in r.request.url else r.fulfill(json={}))
        pg.route("**/dati/prezzi/indici.json*", lambda r: r.fulfill(json=LISTINI))
        pg.goto(base + "chp-autoconsumo.html" + query)
        pg.wait_for_function(f"window.{P} && {P}.st.pronto")
        return pg
    yield _apri
    for c in aperti:
        c.close()


def _finito(pg):
    pg.wait_for_function(f"{P}.st.conf || {P}.st.erroreCalcolo", timeout=90000)
    assert not pg.evaluate(f"{P}.st.erroreCalcolo")


def _esempio(pg):
    pg.click("#chp-esempio")
    _finito(pg)


def _scheda(pg, nome):
    pg.click(f"#scheda-{nome}")
    pg.wait_for_selector(f"#pannello-{nome}:not([hidden])")


def _scarica(pg, selettore):
    with pg.expect_download(timeout=90000) as d:
        pg.click(selettore)
    return d.value


def test_schede_e_dati_mancanti(apri):
    pg = apri("")
    assert pg.locator("#lato-luogo").is_visible() and pg.locator(".sperimentale").is_visible()
    pg.focus("#scheda-dati")
    for tasto, nome in (("ArrowRight", "valori"), ("End", "sintesi"), ("ArrowRight", "dati"), ("ArrowLeft", "sintesi"), ("Home", "dati"), ("ArrowRight", "valori")):
        pg.keyboard.press(tasto)
        assert pg.evaluate("document.activeElement.dataset.scheda") == nome
        assert pg.evaluate("[...document.querySelectorAll('[role=tabpanel]')].filter((p) => !p.hidden).map((p) => p.id)") == [f"pannello-{nome}"]
    # niente numeri finché mancano i dati: prezzi vuoti e obbligatori
    manca = pg.evaluate("[...document.querySelectorAll('#chp-manca-valori [data-manca]')].map((b) => b.dataset.manca)")
    assert manca == ["Anno", "ElFattMF", "GasFattM", "ModelloScelto", "PrezzoAcqF", "PGcald", "PGchp"]
    assert pg.locator("#riga-PrezzoAcqF .fv-segno.errori").inner_text() == "MANCA" and pg.locator("#riga-PrezzoCesF .fv-segno.errori").inner_text() == "MANCA"
    assert pg.evaluate(f"{P}.st.ris") is None and pg.locator("#lato-manca").is_visible()
    pg.click("#chp-manca-valori [data-manca=PGcald]")
    assert pg.evaluate("document.activeElement.id") == "v-PGcald"
    assert not pg.errori, pg.errori


def test_tabella_uguale_al_catalogo(apri):
    pg = apri()
    gruppi = pg.evaluate("[...document.querySelectorAll('#chp-gruppi .fv-gruppo')].map((d) => d.querySelector('summary span').textContent)")
    vivi = [g for g in CATALOGO["gruppi"] if g["n"] != 16]
    assert gruppi == [f"{g['n']}. {g['titolo']}" for g in vivi]
    nel_widget = {"FiltroMarca", "FiltroTec", "FiltroKWmin", "FiltroKWmax", "FiltroCerca"}
    attesi = {c["id"] for c in CATALOGO["campi"] if c["attivo"] and c["id"] not in nel_widget}
    trovati = set(pg.evaluate("[...document.querySelectorAll('#chp-gruppi tr[id^=riga-]')].map((r) => r.id.slice(5))"))
    assert attesi <= trovati
    spenti = {c["id"] for c in CATALOGO["campi"] if not c["attivo"]}
    assert not spenti & trovati and "TempRitorno" in spenti and "TorreEl" in spenti
    # valori: limiti, percentuali, ritorno al predefinito, IVA dal soggetto
    _scheda(pg, "valori")
    pg.fill("#v-EtaCaldaie", "90")
    assert pg.evaluate(f"{P}.valore('EtaCaldaie')") == 0.9
    pg.fill("#v-EtaCaldaie", "900")
    assert pg.get_attribute("#v-EtaCaldaie", "aria-invalid") == "true" and "Rendimento" in pg.inner_text("#chp-messaggio-valori")
    pg.click("#riga-EtaCaldaie .fv-ripristina")
    assert pg.input_value("#v-EtaCaldaie") == "95" and pg.get_attribute("#v-EtaCaldaie", "aria-invalid") == "false"
    _scheda(pg, "dati")
    pg.select_option("#chp-luogo-campi select >> nth=0", "impresa")
    assert pg.evaluate(f"{P}.valore('IVAdet')") == "Sì"
    assert not pg.errori, pg.errori


def test_esempio_risultati_e_privacy(apri):
    pg = apri()
    pg.wait_for_function(f"{P}.st.clima")
    _esempio(pg)
    r = pg.evaluate(f"(() => {{ const r = {P}.st.ris; return {{ E: r.TotEel, a: r.TotAuto, i: r.TotImm, p: r.TotPrel, c: r.TotCaricoEl, u: r.TotUtile, k: r.TotCaldaie, q: r.TotCaricoTh, VAN: r.VAN, targa: r.targa.VAN, prud: r.prudente.VAN, co2: r.CO2termo }}; }})()")
    assert r["E"] == pytest.approx(r["a"] + r["i"]) and r["a"] + r["p"] == pytest.approx(r["c"], rel=1e-2) and r["u"] + r["k"] == pytest.approx(r["q"])
    assert r["VAN"] == r["targa"] and r["prud"] < r["targa"]
    _scheda(pg, "risultati")
    blocchi = pg.evaluate("[...document.querySelectorAll('#chp-risultati [data-blocco]')].map((b) => b.dataset.blocco)")
    for b in ("cifre", "targa", "semafori", "t-car", "g-el-mesi", "g-th-mesi", "g-durata-el", "g-durata-th", "g-settimana-el", "g-limiti", "g-cassa", "g-sensibilita", "g-taglie-van", "t-modelli", "t-costi"):
        assert b in blocchi, b
    assert pg.evaluate("[...document.querySelectorAll('#chp-risultati .fv-tela svg')].filter((s) => s.getBoundingClientRect().width > 200).length") >= 12
    testo = pg.inner_text("#chp-risultati")
    assert "undefined" not in testo and "NaN" not in testo and "centrali termoelettriche" in testo and "medio" not in testo.split("CO₂")[1][:80]
    # una correzione accesa dal riquadro cambia il risultato principale
    pg.check("[data-correzione=UsaRendReali]")
    pg.wait_for_function(f"{P}.st.ris && {P}.st.ris.VAN < {r['VAN']}")
    assert pg.evaluate(f"{P}.st.ris.targa.VAN") == pytest.approx(r["targa"])
    _finito(pg)
    # rete: al server solo il codice del comune; nel collegamento e nelle richieste nessun consumo
    api = [u for m, u, b in pg.richieste if "/api/" in u]
    assert api and all(re.search(r"/api/meteo/099014\?modalita=lungo&giorni=\d+$", u) for u in api)
    assert all(m == "GET" and not b for m, u, b in pg.richieste)
    pg.wait_for_function("location.search.includes('UsaRendReali')")
    q = unquote(pg.evaluate("location.search"))
    assert "comune=099014" in q and not re.search(r"ElFattMF|GasFattM|NomeProgetto|PrezzoAcqF", q)      # l'esempio inventato non va nel collegamento
    s = pg.evaluate("JSON.parse(sessionStorage.getItem('eugenio-chp'))")
    assert s["versione"] == 1 and s["comune"]["istat"] == "099014" and s["sintesi"]["VAN"] and "ElMis" not in s["ingressi"] and len(s["ingressi"]["ElFattMF"]) == 12
    assert not pg.errori, pg.errori


def test_prezzi_utente_listini_e_modelli(apri):
    pg = apri()
    _esempio(pg)
    pg.set_input_files("#file-gme", str(ESEMPI / "chp_prezzi_orari_dati_inventati.csv"))
    pg.wait_for_function(f"{P}.st.gme.el && {P}.st.ris && {P}.st.ris.prezzoImmesso")
    m = pg.evaluate(f"[{P}.st.ris.prezzoImmesso.medie, {P}.st.usati.PrezzoCesF, {P}.valore('OriginePrezzoImm')]")
    assert m[2] == "medie dei dati GME" and m[1] == pytest.approx([m[0][f"f{i}"] / 1000 for i in (1, 2, 3)])
    assert "€/MWh" in pg.inner_text("#esito-gme") and "ore in cui immetti" in pg.inner_text("#esito-gme")
    pg.fill("#chp-gme input[id^=v-CostoVendita]", "10")
    pg.wait_for_function(f"{P}.st.usati && Math.abs({P}.st.usati.PrezzoCesF[0] - {m[1][0]} + 0.01) < 1e-9")
    pg.set_input_files("#file-gme", str(ESEMPI / "chp_prezzi_gas_dati_inventati.csv"))
    pg.wait_for_function(f"{P}.st.gme.gas && {P}.st.usati && {P}.st.usati.PGcald === {P}.st.usati.PGchp")
    pg.click("#esito-gme section:last-child button:has-text('Togli il file')")
    # listini: fonte e data accanto al valore, mai la borsa
    _scheda(pg, "valori")
    pg.click("#chp-listini")
    pg.wait_for_selector("[data-offerta^=intercenter]")
    assert "666" not in pg.inner_text(".chp-listini") and pg.locator("[data-offerta=pun]").count() == 0
    pg.fill("#chp-aggiungi-el", "0,05")
    pg.click("[data-offerta^=intercenter] button")
    assert pg.evaluate(f"{P}.valore('PrezzoAcqF')") == [pytest.approx([0.17, 0.16, 0.14])]
    riga = pg.inner_text("#riga-PrezzoAcqF")
    assert "Intercent-ER" in riga and "2026" in riga and "da listino" in riga
    # un modello vero non ha costi: si chiedono, e quelli indicativi si dichiarano
    nome = pg.evaluate(f"{P}.st.modelliJson.modelli.find((m) => m.kWe > 300 && m.stimato.length).nome")
    pg.select_option("#v-ModelloScelto", nome)
    pg.wait_for_function(f"!{P}.st.ris")
    assert pg.evaluate("[...document.querySelectorAll('#chp-manca-valori [data-manca]')].map((b) => b.dataset.manca)") == ["InvestOverride", "ManutOverride"]
    assert "stimato da EuGEnio" in pg.inner_text(".chp-modello") and pg.locator(".chp-modello a[href^=http]").count() >= 1
    pg.click("#chp-costi-indicativi")
    _finito(pg)
    assert any(x["codice"] == "COSTI" for x in pg.evaluate(f"{P}.st.ris.semafori")) and "indicativo" in pg.inner_text("#riga-InvestOverride")
    # il collegamento riapre le stesse scelte, senza consumi
    pg.wait_for_function("location.search.includes('InvestOverride')")
    altra = apri(pg.evaluate("location.search"))
    altra.wait_for_function(f"{P}.valore('ModelloScelto') === {json.dumps(nome)}")
    assert altra.evaluate(f"{P}.valore('PrezzoAcqF')") == [pytest.approx([0.17, 0.16, 0.14])] and altra.evaluate(f"{P}.st.ris") is None
    assert not pg.errori and not altra.errori, (pg.errori, altra.errori)


def _virgola(x):
    return f"{x:.6f}".rstrip("0").replace(".", ",")


def test_passaggio_alle_altre_pagine(apri, base):
    """stessa scheda del browser, sessionStorage vero: le altre pagine del gruppo ripartono da luogo, macchina, consumi e prezzi di qui"""
    pg = apri()
    pg.wait_for_function(f"{P}.st.clima")
    _esempio(pg)
    # prezzi di un altro anno: medie con le fasce del loro anno, e nel foglio (un calendario solo) vanno i tre valori
    testo = (ESEMPI / "chp_prezzi_orari_dati_inventati.csv").read_text(encoding="utf-8").replace("/2025;", "/2023;")
    pg.set_input_files("#file-gme", {"name": "prezzi 2023.csv", "mimeType": "text/csv", "buffer": testo.encode()})
    pg.wait_for_function(f"{P}.st.usati && {P}.st.ris && {P}.st.ris.prezzoImmesso")
    r = pg.evaluate(f"""(() => {{ const p = {P}, x = p.st.gme.el, m = EUGENIO_CHP.medieFasce(x.serie, EUGENIO_CHP.calendario(2023, null)), e = p.ingressiExcel();
        return {{ anno: x.anno, m: [m.f1, m.f2, m.f3], u: p.st.usati.PrezzoCesF, pes: p.st.ris.prezzoImmesso.pesate, xl: [e.valori.OriginePrezzoImm, e.valori.PrezzoCesF, e.serie.PrezzoZonaleOra], kWe: p.st.ris.Pel_n, gas: p.st.ris.TotCaricoTh, VAN: p.st.ris.VAN }}; }})()""")
    assert r["anno"] == 2023 and r["u"] == pytest.approx([x / 1000 for x in r["m"]]) and r["pes"] is None
    assert r["xl"][0] == "a mano" and r["xl"][1] == [pytest.approx(r["u"])] and r["xl"][2] is None
    assert "2023" in pg.inner_text("#esito-gme .messaggio.attenzione")
    _finito(pg)
    for n in ("cog-simulazione", "cog-confronto", "cog-rischio", "cog-spark-spread", "cog-car"):
        pg.goto(f"{base}{n}.html")
        pg.wait_for_selector("#cog-ripreso:visible", timeout=30000)
        pg.wait_for_timeout(1500)
        v = pg.evaluate("Object.fromEntries([...document.querySelectorAll('input[id^=cog-], select[id^=cog-]')].map((e) => [e.id.slice(4), e.value]))")
        if "kWe" in v:
            assert float(v["kWe"].replace(".", "").replace(",", ".")) == pytest.approx(r["kWe"]), n
        for k, x in zip(("Acq1", "Acq2", "Acq3"), (0.165, 0.16, 0.14)):
            assert k not in v or v[k] == _virgola(x), (n, k)
        for k, x in zip(("Ces1", "Ces2", "Ces3"), r["u"]):
            assert k not in v or float(v[k].replace(",", ".")) == pytest.approx(x, abs=1e-5), (n, k)
        assert not pg.errori, (n, pg.errori)
    assert "ElMis" not in pg.evaluate("JSON.parse(sessionStorage.getItem('eugenio-chp')).ingressi")


def test_solo_bollette_e_senza_worker(apri):
    pg = apri(worker=False)
    pg.set_input_files("#file-bollette", str(ESEMPI / "chp_bollette_mensili_dati_inventati.csv"))
    pg.evaluate(f"""() => {{ const p = {P}; p.imposta('PrezzoAcqF', [[0.17, 0.16, 0.14]]); p.imposta('PGcald', 0.48); p.imposta('PGchp', 0.46);
        p.imposta('ModelloScelto', p.st.cat.tabelle.find((t) => t.id === 'modelli').righe_predefinite[0][0]); }}""")
    _finito(pg)
    r = pg.evaluate(f"[{P}.st.ris.TotCaricoEl, {P}.valore('ElFattMF').flat().reduce((a, b) => a + b, 0), {P}.st.ris.avvisi.some((a) => a.codice === 'X1'), {P}.st.gradi && {P}.st.gradi.anno]")
    assert r[0] == pytest.approx(r[1]) and r[2] is True and r[3] == 2025
    assert not pg.errori, pg.errori


def test_scheda_word_pdf_e_dati(apri, tmp_path):
    docx = pytest.importorskip("docx")
    pg = apri()
    _esempio(pg)
    _scheda(pg, "sintesi")
    classe = pg.evaluate(f"{P}.st.ris.giudizio.classe")
    assert classe in pg.inner_text(".chp-verdetto") and pg.evaluate(f"{P}.st.ris.giudizio.motivi.length") >= 3
    d = _scarica(pg, "[data-formato=scheda-docx]")
    assert re.fullmatch(r"eugenio_chp_autoconsumo_rimini_\d{4}-\d\d-\d\d_scheda\.docx", d.suggested_filename)
    f = tmp_path / "scheda.docx"
    d.save_as(f)
    w = docx.Document(str(f))
    testo = "\n".join(p.text for p in w.paragraphs) + "\n".join(c.text for t in w.tables for r in t.rows for c in r.cells)
    for x in ("Scheda di fattibilità di un cogeneratore", f"Giudizio: {classe}.", "DATI INVENTATI", "Verifica di alto rendimento (CAR)", "Risparmio di energia primaria (PES)", "centrali termoelettriche", "Fonti", "Di targa"):
        assert x in testo, x
    assert not re.search(r"undefined|NaN|\bnull\b|Paolo|forum", testo) and len(w.inline_shapes) >= 8
    van = pg.evaluate(f"EUGENIO_NUMERI.formato({P}.st.ris.VAN, 0)")
    assert van in testo and "EuGEnio" in w.sections[0].footer.paragraphs[0].text
    if SOFFICE:
        subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(tmp_path), str(f)], check=True, capture_output=True, timeout=180)
        assert (tmp_path / "scheda.pdf").stat().st_size > 50000
    assert _scarica(pg, "[data-formato=scheda-pdf]").path().read_bytes()[:5] == b"%PDF-"
    c = _scarica(pg, "[data-formato=csv]").path().read_text(encoding="utf-8-sig")
    assert c.startswith("Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0)") and "Confronto fra modelli" in c and "undefined" not in c
    o = _scarica(pg, "[data-formato=ore]").path().read_text(encoding="utf-8-sig").splitlines()
    assert len(o) == 8762 and o[2].startswith("01/01/2025;0;F3;")
    z = zipfile.ZipFile(io.BytesIO(_scarica(pg, "[data-formato=immagini]").path().read_bytes()))
    assert len(z.namelist()) >= 11 and all(z.read(n)[:4] == b"\x89PNG" for n in z.namelist())
    for k in ("xlsx", "ods"):
        assert zipfile.is_zipfile(_scarica(pg, f"[data-formato={k}]").path())
    assert not pg.errori, pg.errori


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_telefono_e_temi(apri, tema):
    pg = apri(larghezza=390, tema=tema)
    _esempio(pg)
    for s in ("dati", "valori", "risultati", "sintesi"):
        _scheda(pg, s)
        pg.wait_for_timeout(300)
        assert pg.evaluate("document.documentElement.scrollWidth") <= 390, s
    _scheda(pg, "risultati")
    q = pg.evaluate("(() => { const b = document.querySelector('.chp-targa .tabella-scorre'); return [b.scrollWidth, b.clientWidth]; })()")
    assert q[0] <= q[1] + 1                                                    # «prudente» si vede senza scorrere
    assert not pg.errori, pg.errori


# ------------------------------------------------------------------ Excel compilato, ricalcolato e confrontato
@pytest.mark.skipif(not MODELLO.exists() or not CATALOGO.get("excel"), reason="manca il foglio modello")
@pytest.mark.skipif(not SOFFICE, reason="LibreOffice non disponibile")
@pytest.mark.parametrize("caso", ["esempio", "modello_vero"])
def test_excel_ricalcolato(apri, tmp_path, caso):
    openpyxl = pytest.importorskip("openpyxl")
    pg = apri()
    _esempio(pg)
    if caso == "modello_vero":                                                 # un altro percorso: correzioni accese, prezzi dell'utente, modello dell'elenco, prestito
        pg.set_input_files("#file-gme", str(ESEMPI / "chp_prezzi_orari_dati_inventati.csv"))
        pg.wait_for_function(f"{P}.st.gme.el")
        _scheda(pg, "valori")
        pg.select_option("#v-ModelloScelto", pg.evaluate(f"{P}.st.modelliJson.modelli.find((m) => m.kWe > 300).nome"))
        pg.click("#chp-costi-indicativi")
        pg.evaluate(f"""() => {{ const p = {P}; for (const k of ['UsaRendReali', 'UsaMonostadio', 'UsaCaldaieCHP']) p.imposta(k, 'Sì');
            p.imposta('FinQuota', 0.5); p.imposta('FinTasso', 0.03); p.imposta('FinAnni', 8); p.imposta('CostoOfficina', 6000); p.imposta('InvConnessione', 20000); p.imposta('LimImmissione', 50); }}""")
        pg.wait_for_timeout(400)
        _finito(pg)
    _scheda(pg, "sintesi")
    d = _scarica(pg, "#chp-excel")
    f = tmp_path / "foglio.xlsx"
    d.save_as(f)
    assert "Download avviato" in pg.inner_text("#chp-messaggio-excel")
    (tmp_path / "out").mkdir()
    subprocess.run([SOFFICE, "--headless", "--convert-to", "xlsx", "--outdir", str(tmp_path / "out"), str(f)], check=True, capture_output=True, timeout=600)
    wb = openpyxl.load_workbook(tmp_path / "out" / "foglio.xlsx", data_only=True)

    def nome(n):
        x = wb.defined_names[n].attr_text
        foglio, cella = x.rsplit("!", 1)
        return wb[foglio.strip("'")][cella.replace("$", "")].value
    nomi = ["TotCaricoEl", "TotCaricoTh", "TotEel", "TotAuto", "TotImm", "TotPrel", "TotUtile", "TotDissip", "TotCaldaie", "TotComb", "PES", "EtaGlob", "RISP", "CB", "C_Pre", "C_Post", "Risparmio", "InvTot", "VAN", "TIR"]
    r = pg.evaluate(f"(n) => n.map((k) => {P}.st.ris[k])", nomi)
    presenti = [n for n in nomi if n in wb.defined_names]
    assert len(presenti) >= 15, presenti
    for n, atteso in zip(nomi, r):
        if n in presenti:
            assert nome(n) == pytest.approx(atteso, rel=1e-6, abs=1e-6), n
    # foglio «Analisi»: gli indicatori in più e il confronto di targa/prudente sono gli stessi della pagina
    an = {}
    for riga in wb["Analisi"].iter_rows(max_row=140, values_only=True):
        x = [v for v in riga if v is not None]
        if x and isinstance(x[0], str) and len(x) > 1:
            an.setdefault(x[0], x[1:])
    ris = pg.evaluate(f"({{ i: {P}.st.ris.indicatori, t: {P}.st.ris.targa, p: {P}.st.ris.prudente, c: {P}.st.ris.CO2termo }})")
    for voce, k in (("TIR modificato (MIRR)", "MIRR"), ("Indice di profitto", "IndiceProfitto"), ("Benefici / costi", "BeneficiCosti"), ("Rendita annua equivalente", "RenditaAnnua"), ("ROI", "ROI")):
        assert an[voce][0] == pytest.approx(ris["i"][k], rel=1e-6), voce
    if caso == "modello_vero":
        assert an["LLCR"][0] == pytest.approx(ris["i"]["LLCR"], rel=1e-6) and an["TIR prima del debito"][0] == pytest.approx(ris["i"]["TIRprimaDebito"], rel=1e-6)
    assert [v for v in an["VAN, scenario base"] if isinstance(v, (int, float))][:2] == pytest.approx([ris["t"]["VAN"], ris["p"]["VAN"]], rel=1e-6)
    # nessuna cella d'errore nei fogli visibili
    errori = [(s.title, c.coordinate, c.value) for s in wb.worksheets for riga in s.iter_rows(max_row=400) for c in riga if isinstance(c.value, str) and re.match(r"#(REF|NAME|VALUE|DIV/0|NUM|N/A)", c.value)]
    assert not errori, errori[:10]
    assert not pg.errori, pg.errori
