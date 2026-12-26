"""Obbligo di rinnovabili negli edifici (sito/obbligo_fer.js, 26/12/2026): date, interventi, Regioni e minimo nazionale.

Valori attesi dai testi ufficiali letti il 26/12/2026: D.Lgs. 28/2011 (Allegato 3), D.Lgs. 199/2021 (Allegato III, testo
fino al 3/2/2026 e vigente), DGR Emilia-Romagna 1261/2022 e 792/2026, Decreto Lombardia 6437/2026."""
from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
NODE = shutil.which("node")
senza_node = pytest.mark.skipif(not NODE, reason="Node non disponibile")


def calcola(casi: list[dict]) -> list[dict]:
    prova = ("const O = require(process.argv[1] + '/obbligo_fer.js'); console.log(JSON.stringify(JSON.parse(process.argv[2]).map((c) => {"
             " try { return O.calcola(c); } catch (e) { return { errore: e.message }; } })));")
    r = subprocess.run([NODE, "-e", prova, str(SITO), json.dumps(casi)], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout)


def uno(**c) -> dict:
    return calcola([{"superficie": 1000, "data": "2026-12-26", **c}])[0]


def sintesi(r):
    return r["esito"], r["kw"], r["quote"]["acs"], r["quote"]["totale"]


@senza_node
def test_emilia_romagna_e_lombardia_piu_severe_dello_stato():
    """Gli errori online fino al 26/12/2026: a Rimini 60 e 65 % invece di 80 e 88; a Milano 40 % invece di 50."""
    r = uno(intervento="nuovo", regione="08")
    assert sintesi(r) == ("obbligo", 50, 80, 80) and (r["nazionale"]["kw"], r["nazionale"]["quote"]) == (50, {"acs": 60, "totale": 60})
    assert "792/2026" in r["norma"]["nome"] and r["norma"]["indirizzo"].startswith("https://energia.regione.emilia-romagna.it/")
    r = uno(intervento="nuovo", regione="08", pubblico=True)
    assert sintesi(r) == ("obbligo", 55, 88, 88) and r["nazionale"]["quote"] == {"acs": 65, "totale": 65}
    assert sintesi(uno(intervento="rilevante", regione="08", pubblico=True)) == ("obbligo", 27.5, 88, 88)
    assert sintesi(uno(intervento="primo", regione="08", pubblico=True)) == ("obbligo", 27.5, 45, 45)
    assert sintesi(uno(intervento="impianto", regione="08")) == ("obbligo", 25, 50, 15)
    assert sintesi(uno(intervento="impianto", regione="08", pubblico=True)) == ("obbligo", 27.5, 50, 20)
    s = uno(intervento="secondo", regione="08")
    assert sintesi(s) == ("obbligo", 25, None, 15) and any("50 % dell'acqua calda" in n for n in s["note"])
    r = uno(intervento="primo", regione="03")
    assert sintesi(r) == ("obbligo", 25, 50, 50) and r["nazionale"]["quote"] == {"acs": 40, "totale": 40} and "6437/2026" in r["norma"]["nome"]
    assert sintesi(uno(intervento="primo", regione="03", pubblico=True)) == ("obbligo", 27.5, 55, 55)


@senza_node
def test_nazionale_per_data():
    casi = [("2012-05-31", 12.5, 50, 20), ("2013-12-31", 12.5, 50, 20), ("2014-01-01", 1000 / 65, 50, 35), ("2016-12-31", 1000 / 65, 50, 35),
            ("2017-01-01", 20, 50, 35), ("2018-01-01", 20, 50, 50), ("2022-06-12", 20, 50, 50), ("2022-06-13", 50, 60, 60),
            ("2026-08-02", 50, 60, 60), ("2026-08-03", 50, 60, 60)]
    for (d, kw, acs, tot), r in zip(casi, calcola([{"superficie": 1000, "intervento": "nuovo", "regione": "09", "data": c[0]} for c in casi])):
        assert r["esito"] == "obbligo" and r["kw"] == pytest.approx(kw) and r["quote"] == {"acs": acs, "totale": tot}, d
        assert r["regionale"] is None and any("Toscana" in a for a in r["avvisi"])
    assert uno(intervento="nuovo", data="2015-01-01", pubblico=True)["quote"] == {"acs": 55, "totale": 38.5}     # +10 % su tutto
    r = uno(intervento="nuovo", data="2012-05-30")
    assert r["esito"] == "verificare" and r["kw"] is None and "31/5/2012" in r["avvisi"][0]
    # titolo del 2024: secondo livello e impianto non obbligati, rilevante al 60 % (prima la pagina applicava le regole di oggi)
    assert uno(intervento="secondo", data="2024-05-01")["esito"] == "nessuno" and uno(intervento="impianto", data="2026-08-02")["esito"] == "nessuno"
    assert sintesi(uno(intervento="rilevante", data="2024-05-01")) == ("obbligo", 25, 60, 60)
    assert sintesi(uno(intervento="primo")) == ("obbligo", 25, 40, 40) and sintesi(uno(intervento="secondo", pubblico=True)) == ("obbligo", 27.5, None, 20)
    # demolizione e ricostruzione: esistente fino al 2/8/2026, poi come nuova, con la nota
    assert uno(intervento="demolizione", data="2026-08-02")["kw"] == 25 and uno(intervento="demolizione", data="2026-08-03")["kw"] == 50
    assert any("nostra lettura" in n for n in uno(intervento="demolizione", data="2026-08-02")["note"])
    for i in ("ampliamento", "generatore"):
        assert uno(intervento=i)["esito"] == "nessuno"


@senza_node
def test_regionali_per_data():
    er = [("2022-07-28", 60), ("2022-07-29", 60), ("2023-12-31", 60), ("2024-01-01", 70), ("2025-12-31", 70), ("2026-01-01", 80), ("2026-08-03", 80)]
    ris = calcola([{"superficie": 1000, "intervento": "nuovo", "regione": "08", "data": d} for d, _ in er])
    assert [r["quote"]["totale"] for r in ris] == [q for _, q in er] and ris[0]["regionale"] is None and ris[1]["regionale"]
    # fino al 2/8/2026 il maggiore fra S × 0,05 e 1 kW per alloggio (0,5 kW ogni 100 m² climatizzati)
    assert uno(intervento="nuovo", regione="08", data="2025-03-01", superficie=200, alloggi=20)["kw"] == 20
    assert uno(intervento="nuovo", regione="08", data="2025-03-01", superficie=200, residenziale=False, superficieClimatizzata=4000)["kw"] == 20
    assert any("non è verificato" in n for n in uno(intervento="nuovo", regione="08", data="2025-03-01")["note"])
    assert sintesi(uno(intervento="impianto", regione="08", data="2025-03-01")) == ("obbligo", None, 50, None)
    # Lombardia: dal 3/6/2026, anche dove lo Stato non chiede ancora niente; 65 % e usi particolari dal 2027
    assert uno(intervento="secondo", regione="03", data="2026-06-02")["esito"] == "nessuno"
    r = uno(intervento="secondo", regione="03", data="2026-06-03")
    assert sintesi(r) == ("obbligo", 25, None, 15) and r["nazionale"]["esito"] == "nessuno"
    assert uno(intervento="nuovo", regione="03", data="2026-12-31")["quote"]["totale"] == 60
    r = uno(intervento="nuovo", regione="03", data="2027-01-01", pubblico=True)
    assert r["quote"] == {"acs": 70, "totale": 70} and r["nazionale"]["quote"]["totale"] == 65
    r = uno(intervento="nuovo", regione="03", data="2027-01-01", superficie=40000, usoLombardo="logistica_grande")
    assert r["kw"] == 3200 and r["nazionale"]["kw"] == 2000
    assert uno(intervento="nuovo", regione="03", data="2026-12-31", usoLombardo="logistica_grande")["k"] == 0.05
    r = uno(intervento="ampliamento", regione="03", data="2027-01-01", usoLombardo="vendita", superficieAmpliata=500)
    assert r["esito"] == "obbligo" and r["kw"] == 30 and r["nazionale"]["esito"] == "nessuno"
    r = uno(intervento="ampliamento", regione="08", superficieAmpliata=300)
    assert r["esito"] == "verificare" and r["kw"] == 15


@senza_node
def test_minimo_nazionale_centri_storici_millesimi_errori():
    r = uno(intervento="nuovo", regione="08", centroStorico=True)
    assert r["regionale"]["kw"] == 25 and r["regionale"]["quote"]["totale"] == 40
    assert r["kw"] == 50 and r["quote"]["totale"] == 60 and "199/2021" in r["norma"]["nome"] and any("meno severa" in n for n in r["note"])
    r = uno(intervento="impianto", superficie=1060, regione="08", millesimi=50)
    assert r["kw"] == pytest.approx(26.5) and r["millesimi"]["kw"] == pytest.approx(1.325) and "analogia" in r["millesimi"]["nota"]
    assert "analogia" not in uno(intervento="impianto", regione="03", millesimi=50)["millesimi"]["nota"]
    assert uno(intervento="primo", superficie=1041)["kwMinimo"] == 26.1 and uno(intervento="primo", superficie=1060)["kwMinimo"] == 26.5   # per eccesso
    for c in ({"intervento": "boh"}, {"intervento": "nuovo", "superficie": 0}, {"intervento": "nuovo", "data": "ieri"}, {"intervento": "nuovo", "millesimi": 1200},
              {"intervento": "toString"}):
        assert "errore" in uno(**c), c
    assert any("Regione non riconosciuta" in a for a in uno(intervento="nuovo")["avvisi"])
    assert len(uno(intervento="nuovo", data=None)["data"]) == 10                     # predefinita: oggi


@senza_node
def test_regione_di_tutti_i_comuni():
    comuni = {p.stem: [c["istat"] for c in json.loads(p.read_text(encoding="utf-8"))["comuni"]] for p in sorted((SITO / "dati" / "mappa").glob("[0-2][0-9].json"))}
    assert len(comuni) == 20
    prova = "const O = require(process.argv[1]); const d = JSON.parse(require('fs').readFileSync(0)); console.log(JSON.stringify(Object.entries(d).flatMap(([r, v]) => v.filter((i) => O.regioneDaIstat(i) !== r))))"
    r = subprocess.run([NODE, "-e", prova, str(SITO / "obbligo_fer.js")], input=json.dumps(comuni), capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == []


# ---------------------------------------------------------------- pagina in Chromium, con la demo di Rimini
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


def apri(browser, indirizzo, **contesto):
    pg = browser.new_context(viewport={"width": 1366, "height": 900}, **contesto).new_page()
    pg.errori = []
    pg.route("**/api/**", lambda r: r.fulfill(status=404, content_type="application/json", body="{}"))
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    for giro in range(3):              # senza scheda grafica ogni tanto la mappa WebGL non parte al primo colpo
        pg.goto(indirizzo)
        try:
            pg.wait_for_function("() => window.EUGENIO_EDIFICIO3D && (window.EUGENIO_EDIFICIO3D.stato.obblighi || {}).kw != null", timeout=20000)
            break
        except Exception:  # noqa: BLE001
            if giro == 2:
                raise
    return pg


def valori(pg):
    return pg.evaluate("Object.fromEntries([...document.querySelectorAll('#obblighi tbody tr')].map((r) => [r.cells[0].textContent, r.cells[1].textContent]))")


def test_pagina_obblighi(browser, base):
    pg = apri(browser, base + "edificio-obblighi.html?archivio=demo&edificio=E-DEMO&intervento=nuovo&pubblico=1&titolo=2026-12-26")
    pg.wait_for_function("/88 %/.test(document.querySelector('#obblighi').textContent)", timeout=20000)      # il collegamento rimette le scelte
    v = valori(pg)
    assert "Rimini (Emilia-Romagna)" in v["Titolo edilizio e luogo"] and v["Quota rinnovabile dei consumi previsti"].startswith("88 % dell'acqua calda")
    assert v["Minimo nazionale della quota rinnovabile"].startswith("65 %") and v["Potenza minima da rinnovabili, P = k · S"].startswith("58,3 kW")
    assert "792/2026" in pg.inner_text("#obblighi") and "collegate nella tabella" in pg.inner_text("#nota-obblighi")
    assert not pg.is_visible("#uso-lombardo") and not pg.is_visible("#superficie-ampliata")
    # titolo del 2024: regole di allora, e i campi degli alloggi
    pg.fill("#data-titolo", "2024-05-01"); pg.dispatch_event("#data-titolo", "change")
    pg.wait_for_function("/1261\\/2022/.test(document.querySelector('#obblighi').textContent)")
    assert valori(pg)["Quota rinnovabile dei consumi previsti"].startswith("77 %") and pg.is_visible("#alloggi")
    pg.select_option("#intervento-199", "secondo")
    pg.wait_for_function("/nessun obbligo/.test(document.querySelector('#obblighi').textContent)")
    pg.wait_for_function("/titolo=2024-05-01/.test(location.search)", timeout=5000)
    assert not pg.errori, pg.errori
    pg.context.close()


def test_pagina_dlgs199_eredita(browser, base):
    pg = apri(browser, base + "fv-dlgs199.html?archivio=demo&edificio=E-DEMO&intervento=nuovo")
    pg.wait_for_function("/80 %/.test(document.querySelector('#obblighi').textContent)", timeout=20000)
    v = valori(pg)
    assert v["Quota rinnovabile dei consumi previsti"].startswith("80 %") and v["Minimo nazionale della quota rinnovabile"].startswith("60 %")
    assert not pg.errori, pg.errori
    pg.context.close()


def test_modulo_in_tutte_le_pagine_3d():
    for p in SITO.glob("*.html"):
        s = p.read_text(encoding="utf-8")
        if 'src="edificio3d.js' in s:
            assert re.search(r'src="obbligo_fer\.js\?v=\w+"', s) and s.index("obbligo_fer.js") < s.index('src="edificio3d.js'), p.name
