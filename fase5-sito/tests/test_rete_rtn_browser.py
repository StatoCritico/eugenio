"""Linea AT/AAT e stazione RTN più vicine (18/12/2026, decisione di Paolo, opzione B) nelle tre pagine, in Chromium senza
server: «Valutazione vincoli per fotovoltaico a terra» (?prova=1: blocco nel terzo riquadro, CSV con le distanze come
numeri, colonne del confronto), «CER – Sviluppo impianti FV» (?prova=1: colonne dei terreni, scheda, file) e «Cabine
primarie» (API simulate: riga nella scheda della cabina, colonne nel CSV). Sempre le due diciture fisse e l'ODbL;
niente cavidotto stimato."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fv_vincoli_browser import S, _apri, _riga, base, browser  # noqa: E402,F401 - fixture comuni
from test_rete_browser import CABINE, GSE, _aspetta, _pagina  # noqa: E402

NOTA = "Distanza in linea d'aria; posizioni da OpenStreetMap (ODbL), indicative"
CAPACITA = "Capacità di connessione: non ancora pubblicata da Terna"


def _analizza(pg):
    pg.evaluate(f"{S}.st.esito = null")
    pg.click("#analizza")
    pg.wait_for_function(f"{S}.st.esito && !document.querySelector('#scarica-relazione').disabled", timeout=30000)


def test_valutazione_vincoli(browser, base):  # noqa: F811
    ctx, pg = _apri(browser, base)
    _riga(pg, 0, "Rimini (RN)", "73", "140")
    _analizza(pg)
    terzo = pg.locator("#esiti .domanda-vincoli").nth(2).inner_text()
    assert "Rete di trasmissione nazionale (RTN)" in terzo
    assert "Linea AT/AAT più vicina" in terzo and "linea AT 132 kV «Linea di prova» (prova)" in terzo
    assert "2,4 km in linea d'aria" in terzo and "SE DI PROVA (380/132 kV, prova)" in terzo and "18,4 km in linea d'aria" in terzo
    assert NOTA in terzo and CAPACITA in terzo and "© contributori OpenStreetMap (ODbL 1.0)" in terzo
    assert "cavidotto" not in pg.inner_text("#esiti").lower()
    with pg.expect_download() as d:
        pg.click("#scarica-numeri")
    csv = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert "Rete di trasmissione nazionale: linea AT/AAT e stazione RTN più vicine" in csv and CAPACITA in csv
    righe = [r for r in csv.splitlines() if r.startswith(("Linea AT/AAT più vicina;", "Stazione RTN più vicina;"))]
    assert righe[0].endswith(";2350") and righe[1].endswith(";18400"), righe          # distanze come numeri
    # confronto: due colonne in più
    _riga(pg, 0, "Rimini (RN)", "73", "150")
    _analizza(pg)
    t = pg.inner_text("#confronto-tabella")
    assert "Linea AT/AAT" in t and "Stazione RTN" in t and "18,4 km" in t and CAPACITA in t
    assert not pg.errori, pg.errori
    ctx.close()


def test_cer_sviluppo_impianti(browser, base):  # noqa: F811
    ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    pg = ctx.new_page()
    errori = []
    pg.on("pageerror", lambda e: errori.append(str(e)))
    pg.goto(base + "fv-cer.html?prova=1")
    pg.wait_for_function("window.EUGENIO_CER_FV_PAGINA && window.EUGENIO_CER_FV_PAGINA.st.pronto", timeout=20000)
    pg.click("#esempio")
    pg.wait_for_function("!document.querySelector('#calcola').disabled", timeout=60000)
    pg.click("#calcola")
    pg.wait_for_function("!document.querySelector('#cerca-terreni').disabled", timeout=120000)
    pg.click("#cerca-terreni")
    pg.wait_for_function("/adatti/.test(document.querySelector('#messaggio-terreni').textContent)", timeout=60000)
    testo = pg.inner_text("#elenco-terreni")
    assert "Linea AT/AAT (km)" in testo and "Stazione RTN (km)" in testo and NOTA in testo and CAPACITA in testo
    assert "ODbL 1.0" in testo
    sc = pg.evaluate("""(() => { const P = window.EUGENIO_CER_FV_PAGINA, c = P.st.cabine.find(x => x.terreni && x.terreni.length);
      return P.schedaTerreno(c.cod_ac, c.terreni[0].ref).righe; })()""")
    assert any(r.startswith("Linea AT/AAT più vicina: linea AT 132 kV (SINTETICA) a ") for r in sc), sc
    assert any(r.startswith("Stazione RTN più vicina: SE DI PROVA (380/132 kV, prova) a ") for r in sc), sc
    assert f"{NOTA}. {CAPACITA}." in sc
    d = pg.evaluate("(() => { const d = window.EUGENIO_CER_FV_PAGINA.datiFile(); const s = d.csv[1].find(x => x.titolo.startsWith('A')); "
                    "return { int: s.intestazioni, riga: s.righe[0], piede: d.csv[2] }; })()")
    i = d["int"].index("Distanza dalla stazione RTN (m)")
    assert isinstance(d["riga"][i], int) and d["riga"][i] >= 8000
    assert isinstance(d["riga"][d["int"].index("Distanza dalla linea AT/AAT (m)")], int)
    assert any(CAPACITA in x and "ODbL" in x for x in d["piede"])
    assert not errori, errori
    ctx.close()


def test_cabine_primarie(browser, base, tmp_path):  # noqa: F811
    ctx, pg = _pagina(browser)
    cab = json.loads(json.dumps(CABINE))
    cab["features"][0]["properties"].update(rtn_nome="SE Forlì", rtn_tensione="380/132 kV", rtn_gestore="Terna", rtn_distanza_m=12345)
    cab["features"][1]["properties"].update(rtn_nome=None, rtn_distanza_m=None)

    def api(r):
        if urlparse(r.request.url).path == "/api/rete/cabine":
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(cab))
        return r.fulfill(status=404, content_type="application/json", body="{}")
    pg.route("**/api/**", api)

    def gse(r):
        corpo = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": None,
                 "properties": {"COD_AC": "AC001E00776", "RAG_SOC": "e-distribuzione S.p.A.", "COD_CONSEG": "30092025"}}]}
        r.fulfill(status=200, content_type="application/geo+json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps(corpo))
    pg.route(GSE + "/query**", gse)
    pg.goto(base + "fv-cabine.html?lat=44.1326&lon=12.2597")
    _aspetta(pg, "() => window.EUGENIO_CABINE && window.EUGENIO_CABINE.st.cabine.length === 2")
    testo = pg.locator("#elenco-cabine").inner_text()
    assert "Stazione RTN più vicina: SE Forlì (380/132 kV, Terna) a 12,3 km" in testo
    assert testo.count("Stazione RTN più vicina") == 1 and NOTA in testo and CAPACITA in testo
    with pg.expect_download() as d:
        pg.click("#scarica-dati button[data-formato=csv]")
    f = tmp_path / "dati.csv"
    d.value.save_as(f)
    t = f.read_text(encoding="utf-8-sig")
    assert "Distanza dalla stazione RTN (m)" in t and ";SE Forlì;380/132 kV;Terna;12345" in t and CAPACITA in t
    assert not pg.errori, pg.errori
    ctx.close()
