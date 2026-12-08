"""Clima e meteo › «Atlante meteo dettagliato» (atlante-meteo.html, atlante_meteo.js; 06/12/2026, richiesta di Paolo).

Sui file: voce di menu dopo Previsioni (senza «S» né avviso sperimentale: Paolo, 06/12 alle 09:52), licenze, niente dati di mercato.
In Chromium (si salta se Playwright o Chromium non ci sono), senza rete, con /api/… intercettate e un punto meteo
sintetico per ogni comune d'Italia (dai file dati/mappa del sito):
  - mappa su tutta Italia con i colori (sorgente «image»), scala graduata sopra la mappa, opacità predefinita 40 %;
  - nomi delle regioni; clic su «Toscana» → solo le province toscane; clic su «Firenze» → comuni della provincia;
  - avviso «Interpolazione attiva» solo dallo zoom 8; valore sotto la mappa dopo una sosta del mouse;
  - periodo (settimana, mese, anno), calcolo (media, picchi, confidenza 95/99 %, totale solo dove ha senso), cursore dei
    periodi da mostrare, «Calcola», «Indietro», «Avanti», «Anima» con lo step in secondi;
  - una sola grandezza alla volta, CSV con una colonna per periodo, collegamento salvabile;
  - niente scorrimento orizzontale a 375 px, nessun errore JavaScript.
"""
from __future__ import annotations

import functools
import json
import math
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

QUI = Path(__file__).resolve().parents[1]
SITO = QUI / "sito"
sys.path.insert(0, str(QUI))
import costruisci_pagine as C  # noqa: E402

PRIMO, ULTIMO_STORICO, OGGI, ULTIMO = "2015-01-01", "2026-12-01", "2026-12-06", "2027-01-06"


def _t(nome: str) -> str:
    return (SITO / nome).read_text(encoding="utf-8")


def test_menu_file_e_licenze():
    t = (C.PARTI / "testata.html").read_text(encoding="utf-8")
    assert t.count('href="atlante-meteo.html"') == 2
    gruppi = {g["id"]: g for g in C.gruppi_menu(t)}
    clima = [v["pagina"] for v in gruppi["clima"]["voci"]]
    assert clima.index("atlante-meteo.html") == clima.index("previsioni.html") + 1
    s = _t("atlante-meteo.html")
    assert "<h1>Atlante meteo dettagliato</h1>" in s and '<p class="gruppo-servizio">Clima e meteo</p>' in s
    assert "Servizio sperimentale non ancora verificato" not in s            # (Paolo, 06/12 alle 09:52)
    assert "Atlante meteo dettagliato <span" not in t
    assert 'id="opacita" type="range" min="0" max="100" step="5" value="40"' in s
    for k in ("Settimana", "Mese", "Anno", "Media", "Picco massimo", "Picco minimo", "Confidenza 95 %", "Confidenza 99 %",
              ">Calcola<", "Indietro", "Avanti", "Anima", 'id="step" type="number" min="0.2" max="10" step="0.1" value="1"',
              "CC BY 4.0", "Open-Meteo.com", "ISTAT"):
        assert k in s, k
    assert re.search(r'<script src="cursore_periodo\.js\?v=\w+"></script>\s*<script src="atlante_meteo\.js\?v=\w+"></script>', s)
    j = _t("atlante_meteo.js")
    for vietato in ("PUN", "TTF", "PSV", "IGI", "GME"):
        assert vietato not in j, vietato
    assert C.main(["--controlla"]) == 0


# ---------------------------------------------------------------- punti sintetici dai file della mappa
S, AX, AY = 0.0010012596459353985, -313.67365575107954, 5226.851664605516


def _utm_lonlat(E: float, N: float) -> tuple[float, float]:
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f); ep2 = e2 / (1 - e2); k0 = 0.9996; l0 = math.radians(9)
    x = E - 500000; M = N / k0
    mu = M / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    f1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
          + (151 * e1 ** 3 / 96) * math.sin(6 * mu))
    s, c, t = math.sin(f1), math.cos(f1), math.tan(f1)
    C1, T1 = ep2 * c * c, t * t
    N1 = a / math.sqrt(1 - e2 * s * s); R1 = a * (1 - e2) / (1 - e2 * s * s) ** 1.5; D = x / (N1 * k0)
    lat = f1 - (N1 * t / R1) * (D * D / 2 - (5 + 3 * T1 + 10 * C1 - 4 * C1 * C1 - 9 * ep2) * D ** 4 / 24)
    lon = l0 + (D - (1 + 2 * T1 + C1) * D ** 3 / 6) / c
    return math.degrees(lon), math.degrees(lat)


@functools.lru_cache(maxsize=1)
def punti() -> list[list]:
    out = []
    for p in sorted((SITO / "dati" / "mappa").glob("[0-2][0-9].json")):
        for c in json.loads(p.read_text(encoding="utf-8")).get("comuni", []):
            lon, lat = _utm_lonlat((c["x"] - AX) / S, (AY - c["y"]) / S)
            out.append([c["istat"], c["nome"], c.get("prov", ""), round(lat, 5), round(lon, 5)])
    return sorted(out)


MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def valori(variabile: str, calcolo: str, periodo: str, da: int, a: int) -> dict:
    pp = punti()
    viste = []
    for k in range(a, da - 1, -1):
        vv = []
        for i, (_, _, _, lat, lon) in enumerate(pp):
            if variabile == "pioggia_mm":
                v = 2 + 3 * (lat - 36) / 11 + 0.5 * math.sin(lon * 3) + 0.1 * k
            else:
                v = 18 - 1.1 * (lat - 37) + 2 * math.sin(lon * 2) + (i % 7) * 0.1 - 0.3 * k
            vv.append(None if i % 97 == 0 else round(v, 1))
        ok = [x for x in vv if x is not None]
        m = 2026 * 12 + 11 - k
        et = {"anno": str(2026 - k), "mese": f"{MESI[m % 12]} {m // 12}"}.get(periodo, f"settimana {49 - k}")
        viste.append({"etichetta": et, "dal": "2026-11-01", "al": "2026-11-30", "giorni": 30,
                      "giorni_misurati": 0 if k == 0 else 30, "giorni_previsti": 6 if k == 0 else 0,
                      "giorni_clima": 25 if k == 0 else 0, "con_valore": len(ok), "min": min(ok), "max": max(ok), "valori": vv})
    return {"variabile": variabile, "nome": "Precipitazione" if variabile == "pioggia_mm" else "Temperatura media",
            "calcolo": calcolo, "nome_calcolo": {"media": "media giornaliera", "p95": "confidenza 95 %"}.get(calcolo, calcolo),
            "unita": "mm al giorno" if variabile == "pioggia_mm" else "°C", "decimali": 1, "periodo": periodo, "da": da, "a": a,
            "firma": "f1", "punti": len(pp), "viste": viste, "min": min(x["min"] for x in viste), "max": max(x["max"] for x in viste),
            "fonte": "Open-Meteo.com (CC BY 4.0)", "licenza": "CC BY 4.0"}


T5 = ["media", "massimo", "minimo", "p95", "p99"]
CATALOGO = {"grandezze": [
    {"id": "t_media", "nome": "Temperatura media", "unita": "°C", "aggregazione": "mean", "gruppo": "Temperature", "decimali": 1, "calcoli": T5},
    {"id": "t_min", "nome": "Temperatura minima", "unita": "°C", "aggregazione": "min", "gruppo": "Temperature", "decimali": 1, "calcoli": T5},
    {"id": "pioggia_mm", "nome": "Precipitazione (pioggia e neve fusa)", "unita": "mm", "aggregazione": "sum", "gruppo": "Precipitazioni", "decimali": 0, "calcoli": T5 + ["totale"]}],
    "calcoli": [], "periodi": {"settimana": {"massimo": 621}, "mese": {"massimo": 143}, "anno": {"massimo": 11}}, "max_viste": 60,
    "primo": PRIMO, "ultimo_storico": ULTIMO_STORICO, "oggi": OGGI, "punti": 0, "firma": "f1",
    "fonte": "Open-Meteo.com", "licenza": "CC BY 4.0", "regole": {}}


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


def _pagina(browser, chiesti, larghezza=1366):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))

    def api(route):
        u = route.request.url
        chiesti.append(u)
        if "/api/atlante/catalogo" in u:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(CATALOGO))
        if "/api/atlante/punti" in u:
            return route.fulfill(status=200, content_type="application/json",
                                 body=json.dumps({"firma": "f1", "colonne": [], "punti": punti()}))
        if "/api/atlante/valori" in u:
            q = parse_qs(urlparse(u).query)
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(
                valori(q["variabile"][0], q["calcolo"][0], q["periodo"][0], int(q["da"][0]), int(q["a"][0]))))
        return route.fulfill(status=404, content_type="application/json", body="{}")
    ctx.route("**/api/**", api)
    return ctx, pg


def _attendi_mappa(pg):
    pg.wait_for_function("window.EUGENIO_ATLANTE && EUGENIO_ATLANTE.stato.val && EUGENIO_ATLANTE.stato.ultima", timeout=30000)


def test_mappa_nomi_valori_periodi(base, browser):
    chiesti: list[str] = []
    ctx, pg = _pagina(browser, chiesti)
    pg.goto(base + "atlante-meteo.html")
    _attendi_mappa(pg)
    # predefiniti: mese, media, da 12 mesi fa al mese scorso; si mostra il più recente
    assert any("variabile=t_media&calcolo=media&periodo=mese&da=1&a=12" in u for u in chiesti)
    assert "12 mesi fa a 1 mese fa: dicembre 2025 … novembre 2026 (12 viste)" in pg.inner_text("#viste-scelte")
    assert pg.inner_text("#vista-corrente") == "Vista 12 di 12: novembre 2026"
    assert pg.is_disabled("#avanti") and not pg.is_disabled("#indietro")
    assert pg.is_disabled("input[name=calcolo][value=totale]")            # la temperatura non si somma
    scala = pg.inner_text("#scala-atlante")
    assert "Temperatura media – media giornaliera, °C · novembre 2026" in scala and "Senza colore" in scala
    assert pg.evaluate("getComputedStyle(document.querySelector('.scala-barra')).backgroundImage").startswith("linear-gradient")
    assert pg.evaluate("EUGENIO_ATLANTE.stato.mappa.getPaintProperty('atlante','raster-opacity')") == 0.4
    # colori disegnati: pixel pieni nel canvas, vuoti fuori dall'Italia
    pieni = pg.evaluate("(()=>{const c=EUGENIO_ATLANTE.stato.tela,d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<d.length;i+=4)if(d[i])n++;return n/(d.length/4)})()")
    assert 0.08 < pieni < 0.9
    assert pg.is_hidden("#avviso-interpolazione")
    # nomi: le 20 regioni (meno quelle che si sovrappongono)
    reg = pg.eval_on_selector_all(".etichetta-atlante.livello-regione", "els=>els.map(e=>e.textContent)")
    assert "Toscana" in reg and "Sicilia" in reg and len(reg) >= 12
    assert not any("/" in r for r in reg)                          # «Valle d'Aosta», non «Valle d'Aosta/Vallée d'Aoste»
    pg.click(".etichetta-atlante.livello-regione >> text=Toscana")
    pg.wait_for_function("document.querySelectorAll('.etichetta-atlante.livello-provincia').length > 3", timeout=15000)
    pg.wait_for_timeout(900)
    prov = pg.eval_on_selector_all(".etichetta-atlante", "els=>els.map(e=>e.textContent)")
    assert "Firenze" in prov and "Siena" in prov and "Bologna" not in prov and "Perugia" not in prov
    pg.click(".etichetta-atlante.livello-provincia >> text=Firenze")
    pg.wait_for_function("document.querySelectorAll('.etichetta-atlante.livello-comune').length > 5", timeout=15000)
    pg.wait_for_timeout(900)
    com = pg.eval_on_selector_all(".etichetta-atlante", "els=>els.map(e=>e.textContent)")
    assert "Prato" not in com and "Pisa" not in com and len(com) > 5
    # zoom ≥ 8: interpolazione con l'avviso in basso a sinistra
    assert pg.evaluate("EUGENIO_ATLANTE.stato.mappa.getZoom()") >= 9
    pg.wait_for_function("!document.getElementById('avviso-interpolazione').hidden", timeout=5000)
    assert pg.evaluate("EUGENIO_ATLANTE.stato.ultima.interp") is True
    # valore sotto la mappa dopo una sosta del mouse
    b = pg.query_selector("#mappa-atlante").bounding_box()
    pg.mouse.move(b["x"] + b["width"] / 2 + 37, b["y"] + b["height"] / 2 + 23)
    pg.wait_for_function("document.getElementById('valore-punto').textContent.includes('stima interpolata')", timeout=5000)
    v = pg.inner_text("#valore-punto")
    assert "stima interpolata" in v and "punto meteo più vicino" in v and " km" in v
    # clic su un comune: valore nel suo punto meteo
    primo = pg.inner_text(".etichetta-atlante.livello-comune >> nth=0")
    pg.click(".etichetta-atlante.livello-comune >> nth=0")
    pg.wait_for_function(f"document.getElementById('valore-punto').textContent.startsWith({json.dumps(primo)})", timeout=5000)
    # collegamento: periodi e vista nell'indirizzo
    pg.wait_for_timeout(600)
    assert "da=12" in pg.url and "a=1" in pg.url and "vista=12" in pg.url and "z=" in pg.url
    # indietro e avanti: una vista, stessa scala
    lo = pg.evaluate("EUGENIO_ATLANTE.stato.lo")
    pg.click("#indietro")
    assert pg.inner_text("#vista-corrente") == "Vista 11 di 12: ottobre 2026" and pg.evaluate("EUGENIO_ATLANTE.stato.lo") == lo
    pg.click("#avanti")
    assert pg.inner_text("#vista-corrente") == "Vista 12 di 12: novembre 2026"
    n = len(chiesti)
    # anima: in ciclo ogni «step» secondi, senza nuove richieste
    pg.fill("#step", "0.3")
    pg.click("#anima")
    assert pg.get_attribute("#anima", "aria-pressed") == "true"
    pg.wait_for_function("document.getElementById('vista-corrente').textContent.startsWith('Vista 3 di 12')", timeout=5000)
    pg.click("#anima")
    assert pg.get_attribute("#anima", "aria-pressed") == "false"
    assert not [u for u in chiesti[n:] if "/api/atlante/valori" in u]
    # anno, confidenza 95 %, da 3 anni fa a quello in corso; «Anima» calcola da sé se le scelte sono cambiate
    pg.check("input[name=periodo][value=anno]")
    assert "10 anni fa a 1 anno fa" in pg.inner_text("#viste-scelte")
    pg.check("input[name=calcolo][value=p95]")
    pg.evaluate("(()=>{const d=document.getElementById('vista-da'),a=document.getElementById('vista-a');a.value=a.max;d.value=String(+d.max-3);for(const r of [a,d]){r.dispatchEvent(new Event('input'));r.dispatchEvent(new Event('change'));}})()")
    assert "3 anni fa a quello in corso: 2023 … 2026 (4 viste)" in pg.inner_text("#viste-scelte")
    assert "premi «Calcola»" in pg.inner_text("#messaggio-periodo")
    pg.click("#calcola")
    pg.wait_for_function("EUGENIO_ATLANTE.stato.dati.periodo === 'anno' && !EUGENIO_ATLANTE.stato.vecchi", timeout=10000)
    assert any("calcolo=p95&periodo=anno&da=0&a=3" in u for u in chiesti)
    assert pg.inner_text("#vista-corrente") == "Vista 4 di 4: 2026"
    rie = pg.inner_text("#riepilogo-atlante")
    assert "previsione del sito" in rie and "clima medio" in rie and "uguale per tutte le 4 viste" in rie
    # al più 60 periodi: l'altro indicatore segue
    pg.check("input[name=periodo][value=settimana]")
    pg.evaluate("(()=>{const d=document.getElementById('vista-da');d.value='0';d.dispatchEvent(new Event('input'));d.dispatchEvent(new Event('change'));})()")
    assert "(60 viste)" in pg.inner_text("#viste-scelte")
    pg.check("input[name=periodo][value=mese]")
    pg.check("input[name=grandezza][value=pioggia_mm]")
    assert not pg.is_disabled("input[name=calcolo][value=totale]")
    pg.check("input[name=calcolo][value=totale]")
    pg.click("#calcola")
    pg.wait_for_function("EUGENIO_ATLANTE.stato.dati.variabile === 'pioggia_mm' && EUGENIO_ATLANTE.stato.dati.calcolo === 'totale'", timeout=10000)
    assert pg.eval_on_selector_all("input[name=grandezza]:checked", "e=>e.length") == 1
    assert "grandezza=pioggia_mm" in pg.url and "calcolo=totale" in pg.url and "periodo=mese" in pg.url
    # opacità
    pg.evaluate("(()=>{const r=document.getElementById('opacita'); r.value='70'; r.dispatchEvent(new Event('input'));})()")
    assert pg.inner_text("#opacita-valore") == "70 %"
    assert pg.evaluate("EUGENIO_ATLANTE.stato.mappa.getPaintProperty('atlante','raster-opacity')") == 0.7
    # confini e nomi spegnibili
    pg.uncheck("#strato-nomi")
    pg.wait_for_timeout(300)
    assert pg.eval_on_selector_all(".etichetta-atlante", "e=>e.length") == 0
    pg.uncheck("#strato-confini")
    assert pg.evaluate("EUGENIO_ATLANTE.stato.mappa.getLayoutProperty('confini-regioni','visibility')") == "none"
    # ordine dei livelli: colori sotto i confini e sopra l'ortofoto (se c'è)
    ids = pg.evaluate("EUGENIO_ATLANTE.stato.mappa.getStyle().layers.map(l=>l.id)")
    assert ids.index("atlante") < ids.index("confini-regioni")
    # CSV
    with pg.expect_download() as d:
        pg.click("#scarica-csv")
    csv = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert csv.startswith("Fonte: EuGEnio – eugenio.statocritico.it") and "CC BY 4.0" in csv and "istat;comune;provincia;lat;lon;dicembre 2025" in csv
    assert "novembre 2026 (2026-11-01 – 2026-11-30)" in csv and "Confidenza 95 %" in csv
    # nomi senza riquadro (Paolo, 06/12 alle 09:52)
    pg.check("#strato-nomi")
    pg.wait_for_selector(".etichetta-atlante")
    st_ = pg.evaluate("(()=>{const s=getComputedStyle(document.querySelector('.etichetta-atlante'));return [s.backgroundColor,s.borderTopWidth,s.textShadow]})()")
    assert st_[0] in ("rgba(0, 0, 0, 0)", "transparent") and st_[1] == "0px" and st_[2] != "none"
    assert pg.errori == []
    ctx.close()


def test_collegamento_e_telefono(base, browser):
    chiesti: list[str] = []
    ctx, pg = _pagina(browser, chiesti, larghezza=375)
    pg.goto(base + "atlante-meteo.html?grandezza=pioggia_mm&periodo=anno&calcolo=p99&da=5&a=2&vista=2")
    _attendi_mappa(pg)
    assert any("variabile=pioggia_mm&calcolo=p99&periodo=anno&da=2&a=5" in u for u in chiesti)
    assert pg.is_checked("input[name=grandezza][value=pioggia_mm]") and pg.is_checked("input[name=periodo][value=anno]")
    assert pg.inner_text("#vista-corrente") == "Vista 2 di 4: 2022"
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert pg.errori == []
    ctx.close()


PIENI = "(()=>{const c=EUGENIO_ATLANTE.stato.tela,d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<d.length;i+=4)if(d[i])n++;return n})()"


def test_soglie(base, browser):
    """Soglia inferiore e superiore (Paolo, 06/12/2026 alle 15:01): si colorano solo le zone oltre le soglie."""
    chiesti: list[str] = []
    ctx, pg = _pagina(browser, chiesti)
    pg.goto(base + "atlante-meteo.html")
    _attendi_mappa(pg)
    tutti = pg.evaluate(PIENI)
    assert pg.inner_text(".unita-soglia >> nth=0") == "°C"
    n = len(chiesti)
    pg.fill("#soglia-max", "15")
    pg.wait_for_function(f"{PIENI} < {tutti} * 0.9", timeout=5000)
    sopra = pg.evaluate(PIENI)
    assert 0 < sopra < tutti
    assert not [u for u in chiesti[n:] if "/api/atlante/valori" in u]            # niente ricalcolo
    assert pg.query_selector(".scala-barra .scala-nascosta") and pg.query_selector(".scala-barra .scala-soglia")
    assert "colorate solo le zone sopra 15,0 °C" in pg.inner_text("#scala-atlante")
    assert "Soglie" in pg.inner_text("#riepilogo-atlante") and "punti meteo su" in pg.inner_text("#riepilogo-atlante")
    pg.wait_for_timeout(500)
    assert "sopra=15" in pg.url
    # tutte e due (con la virgola): fuori dalla fascia 12–15
    pg.fill("#soglia-min", "12,0")
    pg.wait_for_function(f"{PIENI} > {sopra}", timeout=5000)
    assert "sotto 12,0 °C o sopra 15,0 °C" in pg.inner_text("#scala-atlante")
    # soglie incoerenti o non numeriche: avviso
    pg.fill("#soglia-min", "20")
    pg.wait_for_function("document.getElementById('messaggio-soglie').textContent.includes('sopra la superiore')", timeout=5000)
    pg.fill("#soglia-min", "abc")
    pg.wait_for_function("document.getElementById('messaggio-soglie').textContent.includes('non è un numero')", timeout=5000)
    # togli le soglie: di nuovo tutta la mappa
    pg.click("#soglie-via")
    pg.wait_for_function(f"{PIENI} === {tutti}", timeout=5000)
    assert not pg.query_selector(".scala-barra .scala-nascosta")
    # cambiando grandezza le soglie si tolgono (unità diversa)
    pg.fill("#soglia-max", "15")
    pg.wait_for_timeout(400)
    pg.check("input[name=grandezza][value=pioggia_mm]")
    assert pg.input_value("#soglia-max") == "" and "grandezza è cambiata" in pg.inner_text("#messaggio-soglie")
    assert pg.errori == []
    ctx.close()


def test_soglie_dal_collegamento(base, browser):
    chiesti: list[str] = []
    ctx, pg = _pagina(browser, chiesti)
    pg.goto(base + "atlante-meteo.html?sotto=10&sopra=16")
    _attendi_mappa(pg)
    assert pg.input_value("#soglia-min") == "10" and pg.input_value("#soglia-max") == "16"
    assert "sotto 10,0 °C o sopra 16,0 °C" in pg.inner_text("#scala-atlante")
    assert pg.errori == []
    ctx.close()


def test_contagocce(base, browser):
    """Contagocce (Paolo, 06/12/2026 alle 15:03): clic su un punto → sequenza del punto meteo più vicino e CSV."""
    chiesti: list[str] = []
    ctx, pg = _pagina(browser, chiesti)
    pg.goto(base + "atlante-meteo.html")
    _attendi_mappa(pg)
    assert pg.is_disabled("#scarica-goccia")
    croci = "EUGENIO_ATLANTE.stato.mappa.getLayoutProperty('punti-meteo','visibility')"
    assert pg.evaluate(croci) == "none"
    pg.click("#contagocce")
    assert pg.get_attribute("#contagocce", "aria-pressed") == "true"
    # croci dei punti meteo con un valore (Paolo, 06/12 alle 15:45): da lontano una parte, da vicino di più
    assert pg.evaluate(croci) == "visible"
    tot = pg.evaluate("EUGENIO_ATLANTE.stato.dati.viste[EUGENIO_ATLANTE.stato.i].con_valore")
    assert pg.evaluate("EUGENIO_ATLANTE.stato.chiaveCroci").split("|")[1] == str(tot)
    pg.wait_for_function("EUGENIO_ATLANTE.stato.mappa.queryRenderedFeatures({layers:['punti-meteo']}).length > 50", timeout=10000)
    lontano = pg.evaluate("EUGENIO_ATLANTE.stato.mappa.queryRenderedFeatures({layers:['punti-meteo']}).length")
    assert lontano < tot
    # clic vicino a Bologna, anche sopra un nome (col contagocce acceso i nomi lasciano passare il clic)
    pg.query_selector("#mappa-atlante").scroll_into_view_if_needed()
    pg.wait_for_timeout(300)
    xy = pg.evaluate("(()=>{const p=EUGENIO_ATLANTE.stato.mappa.project([11.343,44.494]);return [p.x,p.y]})()")
    b = pg.query_selector("#mappa-atlante").bounding_box()
    pg.mouse.click(b["x"] + xy[0], b["y"] + xy[1])
    pg.wait_for_selector(".tabella-goccia")
    testo = pg.inner_text("#goccia")
    assert "punto meteo di Bologna (BO)" in testo
    righe = pg.eval_on_selector_all(".tabella-goccia tbody tr", "r=>r.map(x=>x.textContent)")
    assert len(righe) == 12 and righe[0].startswith("dicembre 2025") and righe[-1].startswith("novembre 2026")
    assert pg.query_selector(".tabella-goccia tr.vista-attuale") and pg.query_selector(".segno-goccia")
    # un clic su una riga mostra quella vista
    pg.click(".tabella-goccia tbody tr >> nth=0")
    assert pg.inner_text("#vista-corrente") == "Vista 1 di 12: dicembre 2025"
    # i valori sono quelli del punto meteo nella sequenza
    i = pg.evaluate("EUGENIO_ATLANTE.stato.goccia.i")
    v0 = pg.evaluate(f"EUGENIO_ATLANTE.stato.dati.viste[0].valori[{i}]")
    assert ("–" if v0 is None else f"{v0:.1f}".replace(".", ",")) in righe[0]
    with pg.expect_download() as d:
        pg.click("#scarica-goccia")
    csv = Path(d.value.path()).read_bytes().decode("utf-8-sig")
    assert csv.startswith("Fonte: EuGEnio") and "punto meteo più vicino: Bologna (BO, ISTAT 037006)" in csv
    assert "periodo;dal;al;valore (°C);giorni misurati" in csv and csv.count("\r\n") > 16 and "CC BY 4.0" in csv
    pg.wait_for_timeout(500)
    assert "goccia=037006" in pg.url
    # da vicino (zoom 11 su Bologna) si vedono tutte le croci della zona, senza buchi
    pg.evaluate("EUGENIO_ATLANTE.stato.mappa.jumpTo({center:[11.34,44.49],zoom:11})")
    pg.wait_for_timeout(800)
    vicino = pg.evaluate("(()=>{const m=EUGENIO_ATLANTE.stato.mappa,b=m.getBounds(),P=EUGENIO_ATLANTE.stato.punti,v=EUGENIO_ATLANTE.stato.val.valori;let n=0;for(let i=0;i<P.n;i++)if(v[i]!==null&&b.contains([P.lon[i],P.lat[i]]))n++;return [n,m.queryRenderedFeatures({layers:['punti-meteo']}).length]})()")
    assert vicino[0] > 0 and vicino[1] >= vicino[0]          # (anche le croci a cavallo del bordo)
    # Esc spegne il contagocce e le croci
    pg.keyboard.press("Escape")
    assert pg.get_attribute("#contagocce", "aria-pressed") == "false"
    assert pg.evaluate(croci) == "none"
    assert pg.errori == []
    ctx.close()


def test_predefiniti_fermi_sull_ultimo_aggiornamento_completo(base, browser, monkeypatch):
    """08/12/2026 (Paolo): in partenza le viste finiscono sull'ultimo periodo con i dati di tutti i punti meteo
    (catalogo: ultimo_completo per tipo, completo_fino), non sul periodo appena chiuso."""
    cat = json.loads(json.dumps(CATALOGO))
    cat["periodi"]["mese"]["ultimo_completo"] = 2
    cat["periodi"]["settimana"]["ultimo_completo"] = 1
    cat["periodi"]["anno"]["ultimo_completo"] = 1
    cat["completo_fino"] = "2026-10-31"
    monkeypatch.setitem(globals(), "CATALOGO", cat)
    chiesti = []
    ctx, pg = _pagina(browser, chiesti)
    pg.goto(base + "atlante-meteo.html")
    _attendi_mappa(pg)
    v = [u for u in chiesti if "/api/atlante/valori" in u]
    q = parse_qs(urlparse(v[0]).query)
    assert q["periodo"] == ["mese"] and q["da"] == ["2"] and q["a"] == ["13"]      # 12 mesi fino a ottobre
    assert "31/10/2026" in pg.text_content("#completo-fino")
    pg.check("input[name=periodo][value=anno]")
    assert pg.evaluate("[EUGENIO_ATLANTE.stato.da, EUGENIO_ATLANTE.stato.a]") == [10, 1]
    assert not pg.errori, pg.errori
    ctx.close()
