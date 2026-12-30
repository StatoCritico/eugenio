"""Cogenerazione › pagine cog-* nel browser (30/12/2026), con i file d'esempio inventati e le rotte del meteo finte.

Niente prezzi precompilati, dati mancanti chiesti; nessuna richiesta con consumi o prezzi; prezzi dai file dell'utente e scelta della zona; file
scaricati apribili; collegamento senza consumi né prezzi ricavati dai file; passaggio tra pagine; inverno mite; 390 px e temi."""
from __future__ import annotations

import functools
import io
import json
import re
import threading
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

pw = pytest.importorskip("playwright.sync_api")
SITO = Path(__file__).resolve().parents[1] / "sito"
MAC = {"kWe": "300", "etaE": "39", "etaT": "45", "ManutOverride": "20"}
PREZZI = {"Acq1": "0,21", "Acq2": "0.2", "Acq3": "0,17", "PGcald": "0,48", "Ces1": "0,11", "Ces2": "0,11", "Ces3": "0,09"}
PAGINE = ["cog-spark-spread", "cog-simulazione", "cog-confronto", "cog-rischio", "cog-car", "cog-emissioni"]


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
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"Chromium non disponibile: {e}")
        yield b
        b.close()


def meteo(r):
    u = urlparse(r.request.url)
    if "clima-orario" in u.path:
        anno = int(parse_qs(u.query)["anno"][0])
        n = 8784 if anno % 4 == 0 else 8760
        d = {"istat": "099014", "comune": "Rimini", "anno": anno, "inizio": f"{anno}-01-01T00:00:00+00:00", "passo_ore": 1, "fonte": "prova", "t": [12 - 10 * (1 if i < 2000 or i > 7000 else -1) for i in range(n)]}
    elif "gradi-giorno" in u.path:
        gg = [420, 350, 280, 150, 40, 0, 0, 0, 10, 120, 280, 400]
        d = {"mesi": [{"mese": f"{a}-{m + 1:02d}", "gg20": g * (0.8 + 0.04 * (a - 2015)), "giorni": 30} for a in range(2015, 2026) for m, g in enumerate(gg)]}
    else:
        return r.fulfill(status=404, body="{}")
    r.fulfill(status=200, content_type="application/json", body=json.dumps(d))


def apri(browser, url, larghezza=1300, tema=None, ctx=None):
    ctx = ctx or browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori, pg.richieste = [], []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.on("request", lambda r: pg.richieste.append((r.method, r.url, r.post_data)))
    pg.route("**/api/**", meteo)
    if tema:
        pg.add_init_script(f"localStorage.setItem('tema', '{tema}')")
    pg.goto(url)
    if "emissioni" in url:
        pg.wait_for_function("document.getElementById('anno-fattori').options.length > 0")
    else:
        pg.wait_for_function("document.documentElement.dataset.cogPronto")
    return ctx, pg


def scrivi(pg, d):
    for k, x in d.items():
        e = pg.locator(f"#cog-{k}")
        if isinstance(x, bool):
            e.set_checked(x)
        elif e.evaluate("e => e.tagName") == "SELECT":
            e.select_option(x)
        else:
            e.fill(x)


def pronto(pg, completo=False):
    pg.wait_for_timeout(250)
    pg.wait_for_function("document.documentElement.dataset.cogPronto === 'sì'", timeout=30000)
    if completo:
        pg.wait_for_function("document.documentElement.dataset.cogCompleto === 'sì'", timeout=60000)


def pulite(pg):
    """solo richieste GET di file del sito o del meteo di un comune, senza numeri dell'utente"""
    assert not pg.errori, pg.errori
    for metodo, url, corpo in pg.richieste:
        if url.startswith(("blob:", "data:")):
            continue
        u = urlparse(url)
        assert metodo == "GET" and not corpo, url
        if "/api/" in u.path:
            assert re.fullmatch(r"/api/edifici/(clima-orario|gradi-giorno)/\d{6}", u.path) and re.fullmatch(r"(anno=\d{4})?", u.query), url
        elif not u.path.endswith(".html"):
            assert re.fullmatch(r"(v=\w+)?", u.query), url


def contenuto(b, k):
    if k == "pdf":
        assert b[:5] == b"%PDF-"
        from pypdf import PdfReader
        return " ".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)
    if k in ("xlsx", "ods"):
        z = zipfile.ZipFile(io.BytesIO(b))
        assert z.testzip() is None
        return " ".join(re.sub(r"<[^>]+>", " ", z.read(n).decode("utf-8")) for n in z.namelist() if n.endswith(".xml"))
    return b.decode("utf-8-sig")


def scarica(pg, k):
    with pg.expect_download(timeout=60000) as d:
        pg.click(f"[data-formato={k}]")
    return contenuto(Path(d.value.path()).read_bytes(), k)


def test_si_parte_senza_prezzi_e_senza_correzioni(browser, base):
    for n in PAGINE[:5]:
        ctx, pg = apri(browser, f"{base}{n}.html")
        assert pg.locator("#cog-esito").is_hidden() and "Per il risultato manca ancora" in pg.inner_text("#cog-manca"), n
        for k in PREZZI:
            if pg.locator(f"#cog-{k}").count():
                assert pg.input_value(f"#cog-{k}") == "", (n, k)
        for k in ("UsaRendReali", "UsaMonostadio", "UsaCaldaieCHP"):
            if pg.locator(f"#cog-{k}").count():
                assert not pg.is_checked(f"#cog-{k}"), (n, k)
        assert "forum" not in pg.inner_text("main").lower() and "fotovoltaic" not in pg.inner_text("main").lower(), n
        pulite(pg)
        ctx.close()


def test_simulazione_download_collegamento_e_passaggio(browser, base):
    ctx, pg = apri(browser, base + "cog-simulazione.html")
    scrivi(pg, MAC | PREZZI)
    pg.click("#cog-consumi-esempio")
    pronto(pg, True)
    assert "DATI INVENTATI" in pg.inner_text("[data-blocco=testa]") and "rispetto alle centrali termoelettriche" in pg.inner_text("[data-blocco=testa]")
    prima = pg.inner_text("[data-blocco=testa] .cifre")
    for b in ("calore", "durata-calore", "settimana-inverno", "cause", "regimi", "taglie", "prudente"):
        assert pg.locator(f"[data-blocco={b}]").count() == 1, b
    # accumulo e assorbitore cambiano il risultato e aggiungono le loro righe
    scrivi(pg, {"RegimeScelto": "3. Inseguimento termico", "CapAcc": "800"})
    pronto(pg, True)
    assert pg.locator("[data-blocco=volumi]").count() == 1 and pg.inner_text("[data-blocco=testa] .cifre") != prima
    # ogni file si apre, ha la citazione e i dati inventati dichiarati
    for k in ("csv", "xlsx", "ods", "pdf"):
        t = scarica(pg, k)
        assert "Fonte: EuGEnio" in t and "DATI INVENTATI" in t and "Risparmio" in t or "risparmio" in t, k
    ore = scarica(pg, "ore").splitlines()
    assert ore[1].startswith("data;ora;fascia") and len(ore) == 2 + 8760
    # collegamento: scelte e prezzi sì, consumi no
    link = pg.input_value("#collegamento-indirizzo")
    assert "kWe=300" in link and "Acq1=0.21" in link and "154236" not in link and "GasFattM" not in link and "ElMis" not in link
    risultato = pg.inner_text("[data-blocco=testa] .fv-frase")
    # stessa scheda: la pagina dopo riparte dagli stessi dati
    pg.goto(base + "cog-confronto.html")
    pronto(pg)
    assert pg.locator("#cog-ripreso").is_visible() and pg.input_value("#cog-kWe") == "300" and pg.input_value("#cog-Acq2") == "0,2"
    assert "DATI INVENTATI" in pg.inner_text("[data-blocco=testa]") and pg.locator("[data-blocco=tabella] tbody tr").count() == 2
    pg.goto(base + "cog-emissioni.html")
    pg.wait_for_selector("#passo-risultati", state="visible")
    assert pg.locator("#ripreso-emissioni").is_visible() and "Rispetto alle centrali termoelettriche" in pg.inner_text("#messaggio-emissioni")
    pulite(pg)
    ctx.close()
    # scheda nuova: il collegamento rimette le scelte e chiede i consumi
    ctx, pg = apri(browser, link)
    pg.wait_for_function("document.documentElement.dataset.collegamentoPronto !== undefined")
    assert pg.input_value("#cog-CapAcc") == "800" and pg.input_value("#cog-RegimeScelto") == "3. Inseguimento termico" and "gas dei 12 mesi" in pg.inner_text("#cog-manca")
    pg.click("#cog-consumi-esempio")
    pronto(pg)
    assert pg.inner_text("[data-blocco=testa] .fv-frase") == risultato
    ctx.close()


def test_correzioni_prudenti_spente_poi_accese(browser, base):
    ctx, pg = apri(browser, base + "cog-simulazione.html")
    scrivi(pg, MAC | PREZZI)
    pg.click("#cog-consumi-esempio")
    pronto(pg, True)
    n = lambda s: float(re.sub(r"[^\d,−-]", "", s).replace(",", ".").replace("−", "-"))   # noqa: E731
    r = pg.locator("[data-blocco=prudente] tbody tr").first.locator("td, th").all_inner_texts()
    base0 = n(pg.locator(".cifra b").first.inner_text())
    assert n(r[1]) == base0 > n(r[2])
    for k in ("UsaRendReali", "UsaMonostadio", "UsaCaldaieCHP"):
        scrivi(pg, {k: True})
    pronto(pg, True)
    assert n(pg.locator(".cifra b").first.inner_text()) == n(r[2])
    assert not re.search(r"torre|ritorno dell'acqua|perdite della rete di calore", pg.inner_text("#cog-modulo"), re.I)
    ctx.close()


def test_prezzi_dai_file_dell_utente(browser, base, tmp_path):
    ctx, pg = apri(browser, base + "cog-spark-spread.html")
    scrivi(pg, MAC | {k: v for k, v in PREZZI.items() if k.startswith("Acq")} | {"u": "90"})
    pg.locator(".cog-gme summary").click()
    # due zone: si sceglie
    f = tmp_path / "prezzi.csv"
    f.write_text("Data;Ora;NORD;CSUD\n" + "\n".join(f"{g:02d}/01/2025;{h};{100 + h},5;{h}" for g in range(1, 32) for h in range(1, 25)), encoding="utf-8")
    pg.set_input_files("#cog-gme-el", str(f))
    pg.wait_for_selector("#cog-gme-el-zona", state="visible")
    assert "Scegli la zona" in pg.inner_text(".cog-gme")
    pg.select_option("#cog-gme-el-zona", "NORD")
    pg.wait_for_function("document.querySelector('#cog-Ces1').value !== ''")
    assert pg.input_value("#cog-OriginePrezzoImm") == "medie dei dati GME" and pg.locator("#cog-Ces1").evaluate("e => e.readOnly")
    ces = float(pg.input_value("#cog-Ces1").replace(",", "."))
    assert 0.1 < ces < 0.13
    scrivi(pg, {"CostoVendita": "10"})
    pg.wait_for_function(f"Math.abs(+document.querySelector('#cog-Ces1').value.replace(',', '.') - {ces - 0.01}) < 1e-4")
    pg.click("#cog-gme-gas-esempio")
    pronto(pg)
    assert "0,0107" in pg.inner_text(".cog-gme")
    scrivi(pg, {"OraPerOra": True})
    pg.wait_for_timeout(300)
    assert "quota fissa" in pg.inner_text("#cog-manca")
    scrivi(pg, {"FissaEl": "70"})
    pronto(pg)
    assert pg.locator("[data-blocco=ore]").count() == 1 and "744" in pg.inner_text("[data-blocco=conv]")
    pg.wait_for_timeout(500)
    link = pg.input_value("#collegamento-indirizzo")
    assert "OriginePrezzoImm=" in link and "Ces1" not in link and "PGcald" not in link          # mai i prezzi ricavati dal file
    t = scarica(pg, "csv")
    assert "caricati da chi ha fatto il calcolo" in t and "PREZZI INVENTATI" in t
    pulite(pg)
    ctx.close()


def test_confronto_con_pompa_di_calore_e_comune(browser, base):
    ctx, pg = apri(browser, base + "cog-confronto.html")
    scrivi(pg, MAC | PREZZI)
    pg.click("#cog-consumi-esempio")
    scrivi(pg, {"PotAss": "120", "PdcKW": "250"})
    pg.wait_for_timeout(300)
    assert "COP della pompa di calore" in pg.inner_text("#cog-manca")
    scrivi(pg, {"PdcCOP": "3,2", "PdcSolo": False})
    pronto(pg, True)
    assert pg.locator("[data-blocco=tabella] tbody tr").count() == 5 and pg.locator("[data-blocco=tri]").count() == 1
    cop = pg.locator("[data-blocco=pdc] tbody tr").first.inner_text()
    pg.fill("#cog-Comune", "Rimini")
    pg.locator(".proposte-comuni li").first.click()
    pg.wait_for_function("document.querySelector('#cog-meteo').textContent.includes('Temperature del 2025')")
    pronto(pg)
    pg.wait_for_function("c => document.querySelector('[data-blocco=pdc] tbody tr').innerText !== c", arg=cop)
    pulite(pg)
    ctx.close()


def test_rischio(browser, base):
    ctx, pg = apri(browser, base + "cog-rischio.html")
    scrivi(pg, MAC | PREZZI)
    pg.click("#cog-consumi-esempio")
    pronto(pg)
    assert pg.locator("[data-blocco=fisso] td").count() == 25 and pg.locator("[data-blocco=fisso] .cog-segnata").count() == 1 and pg.locator("[data-blocco=mesi]").count() == 0
    assert "Si azzera se" in pg.inner_text(".fv-frase")
    pg.locator(".cog-gme summary").click()
    pg.click("#cog-gme-el-esempio")
    pg.click("#cog-gme-gas-esempio")
    pg.wait_for_selector("[data-blocco=mesi]")
    assert pg.locator("[data-blocco=mesi] tbody tr").count() == 12
    pulite(pg)
    ctx.close()


def test_budget_car_inverno_mite(browser, base):
    ctx, pg = apri(browser, base + "cog-car.html")
    pg.click("#cog-car-esempio")
    scrivi(pg, {"AnnoCostruzione": "2024"})
    pronto(pg)
    riga = lambda t: pg.locator("[data-blocco=scenari] tbody tr", has_text=t).inner_text().split("\t")[1:]   # noqa: E731
    v = [float(x.replace(".", "").replace(",", ".")) for x in riga("Calore ancora dissipabile")]
    assert v[0] < v[1] <= v[2]                                                # mite, medio, rigido
    assert "inverno è mite" in pg.inner_text(".fv-frase") and "Il caso da temere è l'inverno mite" in " ".join(pg.inner_text("main").split())
    pg.fill("#cog-Comune", "Rimini")
    pg.locator(".proposte-comuni li").first.click()
    pg.wait_for_function("document.querySelector('[data-blocco=budget] > p.aiuto').textContent.includes('anni misurati')")
    link = pg.input_value("#collegamento-indirizzo")
    assert "MesiFatti=9" in link and "346" not in link                       # le misure restano fuori
    assert "%PDF" not in scarica(pg, "pdf")
    pulite(pg)
    ctx.close()


def test_emissioni_controlli(browser, base):
    ctx, pg = apri(browser, base + "cog-emissioni.html")
    pg.click("#calcola-emissioni")
    assert "evita 74,6 t" in pg.inner_text("#messaggio-emissioni") and "366,5 g/kWh" in pg.inner_text("#risultati-emissioni")
    pg.fill("#calore", "1150.5")                                              # il punto decimale non è un separatore di migliaia
    assert pg.locator("#passo-risultati").is_hidden()                          # niente risultato vecchio accanto a dati nuovi
    pg.click("#calcola-emissioni")
    assert "1.150,5" in pg.inner_text("#risultati-emissioni")
    for calore, parola in (("5000", "non è possibile"), ("", "Calore utile: scrivi un numero")):
        pg.fill("#calore", calore)
        pg.click("#calcola-emissioni")
        assert parola in pg.inner_text("#messaggio-emissioni") and pg.locator("#passo-risultati").is_hidden() and pg.get_attribute("#gas" if calore else "#calore", "aria-invalid") == "true"
    pg.fill("#calore", "1150")
    pg.click("#calcola-emissioni")
    for k in ("csv", "xlsx", "ods", "pdf"):
        assert "Fonte: EuGEnio" in scarica(pg, k), k
    pulite(pg)
    ctx.close()


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_telefono_e_temi(browser, base, tema):
    for n in PAGINE:
        ctx, pg = apri(browser, f"{base}{n}.html", 390, tema)
        if n == "cog-emissioni":
            pg.click("#calcola-emissioni")
        elif n == "cog-car":
            pg.click("#cog-car-esempio")
            scrivi(pg, {"AnnoCostruzione": "2024"})
            pronto(pg)
        else:
            scrivi(pg, MAC | PREZZI | ({"u": "90"} if "spark" in n else {}))
            if "spark" not in n:
                pg.click("#cog-consumi-esempio")
            pronto(pg)
        assert pg.evaluate("document.documentElement.scrollWidth") <= 390, n
        assert pg.locator("main svg[role=img]").count() >= 1 and not pg.errori, (n, pg.errori)
        ctx.close()


def test_arrivo_da_calcolo_chp(browser, base):
    """i valori lasciati da «Calcolo CHP in autoconsumo» hanno i nomi del catalogo e le tabelle a righe: qui diventano campi"""
    modelli = json.loads((SITO / "dati/chp/modelli.json").read_text(encoding="utf-8"))["modelli"]
    m = next(x for x in modelli if 200 < x["kWe"] < 400)
    s = {"versione": 1, "comune": None, "sintesi": {"TotEel": 1.5e6, "TotUtile": 1.8e6, "TotGasCHP": 4e5, "TotImm": 0, "Pel_n": m["kWe"]}, "ingressi": {
        "Anno": 2025, "ModelloScelto": m["nome"], "Scala": 1, "EtaCaldaie": 0.92, "TipoSoggetto": "impresa", "ManutOverride": 22, "PrezzoAcqF": [[0.2, 0.19, 0.17]], "PrezzoCesF": [[0.1, 0.1, 0.08]], "PGcald": 0.5, "PGchp": 0.5,
        "GasFattM": [[50000]] * 12, "ElFattMF": [[80000, 50000, 70000]] * 12, "FrigoMese": [[None]] * 12, "RegimeScelto": "3. Inseguimento termico", "OriginePrezzoImm": "a mano", "CapAcc": 0, "PotAss": 0}}
    ctx = browser.new_context(viewport={"width": 1300, "height": 900}, accept_downloads=True)
    ctx.add_init_script(f"if (!sessionStorage.getItem('eugenio-chp')) sessionStorage.setItem('eugenio-chp', {json.dumps(json.dumps(s))})")
    for n in ("cog-simulazione", "cog-confronto", "cog-rischio"):
        _, pg = apri(browser, f"{base}{n}.html", ctx=ctx)
        pronto(pg)
        assert pg.input_value("#cog-Modello") == m["nome"] and pg.input_value("#cog-kWe") == str(m["kWe"]) and pg.input_value("#cog-EtaCaldaie") == "92" and pg.input_value("#cog-TipoSoggetto") == "impresa", n
        assert pg.locator("#cog-ripreso").is_visible() and pg.input_value("#cog-Ces3") == "0,08", n
        pulite(pg)
        pg.close()
    _, pg = apri(browser, base + "cog-emissioni.html", ctx=ctx)
    pg.wait_for_selector("#passo-risultati", state="visible")
    assert pg.input_value("#gas").startswith("4") and pg.input_value("#eta-caldaia") == "92"
    ctx.close()
