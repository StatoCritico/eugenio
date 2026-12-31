"""Piani stimati per corpo (10/12/2026): regole di `fonti/piani.toml`, parità tra `edifici3d/piani.py` e
`fase5-sito/sito/edifici_calcoli.js` (in node, come test_tetti.py), calibrazione dell'interpiano con la sezione ISTAT 2011
e comando `dbsn-piani` su un GeoPackage DBSN di prova con confini delle sezioni sintetici (stesso formato dello shapefile
ISTAT: EPSG:32632, campi SEZ2011, PRO_COM, SEZ) e la tabella della fase 7."""
from __future__ import annotations

import copy
import json
import math
import shutil
import sqlite3
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
from edifici3d import piani as PI  # noqa: E402

SITO = QUI.parents[1] / "fase5-sito" / "sito"
R = PI.regole()
# regole con la calibrazione ISTAT accesa e l'interpiano di prima (3,0 m): il codice resta e si prova, l'interruttore è nel TOML
RC = copy.deepcopy(R)
RC["calibrazione"]["attiva"] = True
for _c in ("residenziale", "altro"):
    RC["categoria"][_c]["interpiano"] = 3.0

CASI_STIMA = [
    {"nome": "res_9", "a": [9, "residenziale"]},
    {"nome": "res_6_2", "a": [6.2, "residenziale"]},
    {"nome": "res_7_8", "a": [7.8, "residenziale"]},          # (7,8 − 0,3) ÷ 3,5 = 2,1 → 2 piani
    {"nome": "res_9_05", "a": [9.05, "residenziale"]},        # (9,05 − 0,3) ÷ 3,5 = 2,5 → metà verso l'alto: 3 piani
    {"nome": "res_9_04", "a": [9.04, "residenziale"]},        # appena sotto: 2 piani
    {"nome": "res_30", "a": [30, "residenziale"]},
    {"nome": "basso", "a": [2.4, None]},
    {"nome": "senza_gronda", "a": [None, "residenziale"]},
    {"nome": "sotto_minimo", "a": [1.2, "residenziale"]},
    {"nome": "testo", "a": ["9,5", "residenziale"]},
    {"nome": "commerciale", "a": [10.6, "commerciale"]},
    {"nome": "uffici", "a": [14.3, "uffici"]},
    {"nome": "ospedale", "a": [18, "ospedale"]},
    {"nome": "scuola", "a": [7.3, "scuola"]},
    {"nome": "capannone", "a": [11, "capannone"]},
    {"nome": "capannone_senza_gronda", "a": [None, "capannone"]},
    {"nome": "tettoia_tipo", "a": [4.5, None, "tettoia"]},
    {"nome": "industriale_tipo", "a": [9, None, "edificio industriale"]},
    {"nome": "chiesa", "a": [18, None, "Chiesa"]},
    {"nome": "campanile", "a": [40, "residenziale", "campanile"]},
    {"nome": "monumentale", "a": [12, "residenziale", None, True]},
    {"nome": "culto", "a": [12, "culto"]},
    {"nome": "codice_05", "a": [12, None, None, False, 200], "o": {"codiceUso": "0501"}},
    {"nome": "area_piccola", "a": [6, "residenziale", None, False, 3]},
    {"nome": "uso_ignoto", "a": [12.4, "pizzeria"]},
    {"nome": "sezione", "a": [9, "residenziale"], "o": {"interpianoSezione": 3.4}},
    {"nome": "sezione_uffici", "a": [9, "uffici"], "o": {"interpianoSezione": 3.4}},   # non calibrabile: ignorato
    {"nome": "sezione_base", "a": [9, "residenziale"], "o": {"interpianoSezione": 3.0}},
    {"nome": "nota", "a": [9, "residenziale"], "o": {"notaGronda": "gronda misurata sul tetto (DSM)"}},
]
CASI_CORPO = [
    {"nome": "lidar_p90", "p": {"gronda": 12, "origine_altezza": "pst_lidar", "uso": "residenziale"}},
    {"nome": "lidar_regionale", "p": {"gronda": 10, "origine_altezza": "lidar_regionale"}},
    {"nome": "testo_p90", "p": {"gronda": 10, "fonte_altezza": "Toscana: 90° percentile di DSM − DTM"}},
    {"nome": "regionale", "p": {"gronda": 12, "origine_altezza": "regionale", "uso": "residenziale"}},
    {"nome": "dbtr", "p": {"gronda": 9, "altezza": 9, "fonte_altezza": "DBTR H_UVL", "uso": "residenziale", "tipo_edificio": "edificio civile"}},
    {"nome": "tetto_dsm", "p": {"gronda": 14, "origine_altezza": "pst_lidar", "tetto": {"gronda": 9.4}}},
    {"nome": "solo_altezza", "p": {"altezza": 6.5}},
    {"nome": "osm_piani", "p": {"gronda": 12, "piani": 4, "origine_altezza": "osm_piani"}},
    {"nome": "osm_piani_esplicito", "p": {"gronda": 12, "piani": 4, "piani_osm": 5, "origine_altezza": "osm_piani"}},
    {"nome": "utente", "p": {"gronda": 12, "origine_altezza": "osm_piani", "piani": 4}, "o": {"pianiUtente": 3}},
    {"nome": "utente_testo", "p": {"gronda": 12}, "o": {"pianiUtente": "2"}},
    {"nome": "utente_senza_gronda", "p": {}, "o": {"pianiUtente": 2}},
    {"nome": "destinazione_culto", "p": {"gronda": 15, "destinazione": "Religiosa - chiesa"}},
    {"nome": "codice_uso", "p": {"gronda": 15, "codice_uso": "05"}},
    {"nome": "sezione", "p": {"gronda": 12.5, "origine_altezza": "pst_lidar", "uso": "residenziale"}, "o": {"interpianoSezione": 3.25}},
    {"nome": "vuoto", "p": {}},
]
CALIBRA = [
    {"nome": "vicina", "g": [6.3, 6.5, 9.2, 9.0, 6.4, 12.1], "i": [0, 3, 2, 1]},
    {"nome": "alte", "g": [8.4, 8.6, 8.8, 8.5, 6.8, 7.0, 8.2, 8.7], "i": [0, 6, 2, 0]},
    {"nome": "basse", "g": [5.0, 5.2, 5.4, 7.6, 7.7, 5.1], "i": [0, 0, 6, 0]},
    {"nome": "pochi_corpi", "g": [9, 9, 9], "i": [0, 0, 3, 0]},
    {"nome": "pochi_istat", "g": [9, 9, 9, 9, 9, 9], "i": [0, 0, 3, 0]},
    {"nome": "irraggiungibile", "g": [3.1, 3.2, 3.3, 3.4, 3.2], "i": [0, 0, 0, 9]},
]

NODE = """
const E = require(process.argv[1]); const k = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const out = { regole: E.REGOLE_PIANI, stima: {}, corpo: {}, calibra: {} };
for (const c of k.stima) { const a = c.a.slice(); while (a.length < 5) a.push(a.length === 3 ? false : null); out.stima[c.nome] = E.pianiStimati(...a, c.o || {}); }
for (const c of k.corpo) out.corpo[c.nome] = E.pianiCorpo(c.p, c.o || {});
for (const c of k.calibra) out.calibra[c.nome] = E.calibraInterpiano(c.g, c.i);
out.accesa = { stima: {}, corpo: {}, calibra: {} };
for (const c of k.stima) { const a = c.a.slice(); while (a.length < 5) a.push(a.length === 3 ? false : null); out.accesa.stima[c.nome] = E.pianiStimati(...a, { ...(c.o || {}), regole: k.regole }); }
for (const c of k.corpo) out.accesa.corpo[c.nome] = E.pianiCorpo(c.p, { ...(c.o || {}), regole: k.regole });
for (const c of k.calibra) out.accesa.calibra[c.nome] = E.calibraInterpiano(c.g, c.i, k.regole);
out.testi = [3, 3.25, 1.5, 3.005, 12.999].map(E.testoMetriPiani);
console.log(JSON.stringify(out));
"""


def py_stima(c, R=None):
    a = list(c["a"]) + [None] * (5 - len(c["a"]))
    o = c.get("o", {})
    return PI.piani_stimati(a[0], a[1], a[2], bool(a[3]), a[4], interpiano_sezione=o.get("interpianoSezione"),
                            codice_uso=o.get("codiceUso"), nota_gronda=o.get("notaGronda"), R=R)


def py_corpo(c, R=None):
    o = c.get("o", {})
    return PI.piani_corpo(c["p"], piani_utente=o.get("pianiUtente"), interpiano_sezione=o.get("interpianoSezione"), R=R)


def uguali(a, b, percorso=""):
    if isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b), (percorso, a, b)
        for k in a:
            uguali(a[k], b[k], f"{percorso}.{k}")
    elif isinstance(a, list):
        assert isinstance(b, list) and len(a) == len(b), (percorso, a, b)
        for i, (x, y) in enumerate(zip(a, b)):
            uguali(x, y, f"{percorso}[{i}]")
    elif isinstance(a, (int, float)) and not isinstance(a, bool):
        assert isinstance(b, (int, float)) and not isinstance(b, bool) and math.isclose(a, b, abs_tol=1e-9), (percorso, a, b)
    else:
        assert a == b, (percorso, a, b)


@pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
def test_parita_python_js(tmp_path):
    f = tmp_path / "casi.json"
    f.write_text(json.dumps({"stima": CASI_STIMA, "corpo": CASI_CORPO, "calibra": CALIBRA, "regole": RC}), encoding="utf-8")
    r = subprocess.run(["node", "-e", NODE, str(SITO / "edifici_calcoli.js"), str(f)], capture_output=True, text=True,
                       check=True, timeout=60)
    js = json.loads(r.stdout)
    # la costante del sito è il TOML
    uguali(tomllib.loads(PI.FILE_REGOLE.read_text(encoding="utf-8")), js["regole"], "regole")
    for c in CASI_STIMA:
        uguali(py_stima(c), js["stima"][c["nome"]], c["nome"])
    for c in CASI_CORPO:
        uguali(py_corpo(c), js["corpo"][c["nome"]], c["nome"])
    for c in CALIBRA:
        uguali(PI.calibra_interpiano(c["g"], c["i"]), js["calibra"][c["nome"]], c["nome"])
    for c in CASI_STIMA:                                       # stesse prove con la calibrazione accesa
        uguali(py_stima(c, RC), js["accesa"]["stima"][c["nome"]], c["nome"])
    for c in CASI_CORPO:
        uguali(py_corpo(c, RC), js["accesa"]["corpo"][c["nome"]], c["nome"])
    for c in CALIBRA:
        uguali(PI.calibra_interpiano(c["g"], c["i"], RC), js["accesa"]["calibra"][c["nome"]], c["nome"])
    assert js["testi"] == [PI.testo_metri(x) for x in [3, 3.25, 1.5, 3.005, 12.999]]


NODE_DISEGNO = """
const fs = require('fs'), vm = require('vm'); const w = { addEventListener() {} }; w.window = w; w.self = w;
w.document = { addEventListener() {}, getElementById() { return null; }, querySelector() { return null; } }; vm.createContext(w);
for (const f of ['edifici_calcoli.js', 'vista3d.js']) vm.runInContext(fs.readFileSync(process.argv[1] + '/' + f, 'utf8'), w);
const E = w.EUGENIO_EDIFICI, ring = [[0, 0], [20, 0], [20, 10], [0, 10], [0, 0]];
const casi = [{ gronda: 18.1, uso: 'residenziale' }, { gronda: 11, uso: 'commerciale' },
  { gronda: 12, uso: 'residenziale', pianiDato: { n: 4, interpiano: 3.5, piano_terra: 3.5, fonte: 'stima' }, piani: 4 }];
console.log(JSON.stringify(casi.map((c) => ({ g: c.gronda, p: w.EUGENIO_VISTA3D._calcoli.pianiDi(c), s: E.superfici([{ id: 'a', ring, ...c }]) }))));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
def test_disegno_e_superfici_con_i_piani_nuovi():
    """(31/12/2026) Nel disegno ogni piano è alto gronda ÷ piani; finestre e superfici contano gli stessi piani."""
    r = json.loads(subprocess.run(["node", "-e", NODE_DISEGNO, str(SITO)], capture_output=True, text=True, check=True, timeout=60).stdout)
    assert [x["p"]["n"] for x in r] == [5, 3, 4]
    for x in r:
        assert x["p"]["interpiano"] == x["p"]["piano_terra"] == pytest.approx(x["g"] / x["p"]["n"])
    for x in (r[0], r[2]):
        assert x["s"]["piani_fuori_terra"]["valore"] == x["p"]["n"] and x["s"]["superficie_lorda"]["valore"] == 200 * x["p"]["n"]


def test_regole_della_stima():
    s = {c["nome"]: py_stima(c) for c in CASI_STIMA}
    assert s["res_9"] == {"piani": 2, "interpiano": 3.5, "piano_terra": 3.5, "motivo": None,
                          "fonte": "stima dalla gronda 9 m: interpiano 3,5 m (residenziale)"}
    assert s["res_6_2"]["piani"] == 2 and s["res_7_8"]["piani"] == 2 and s["res_9_05"]["piani"] == 3 and s["res_9_04"]["piani"] == 2
    assert s["res_30"]["piani"] == 8 and s["basso"]["piani"] == 1 and s["testo"]["piani"] == 3
    assert s["senza_gronda"]["piani"] is None and s["senza_gronda"]["motivo"] == "gronda non disponibile"
    assert s["sotto_minimo"]["motivo"] == "gronda sotto 1,5 m" and s["area_piccola"]["motivo"] == "corpo sotto 4 m²"
    # commerciale: piano terra 4 m, poi 3,2: 10,6 − 0,3 − 4 = 6,3 → 2 piani sopra → 3
    assert (s["commerciale"]["piani"], s["commerciale"]["piano_terra"], s["commerciale"]["interpiano"]) == (3, 4.0, 3.2)
    assert "piano terra 4 m" in s["commerciale"]["fonte"]
    assert s["uffici"]["piani"] == 4 and s["uffici"]["interpiano"] == 3.5          # (14,3 − 0,3) ÷ 3,5 = 4
    assert s["ospedale"]["piani"] == 5 and s["scuola"]["piani"] == 2
    for k in ("capannone", "tettoia_tipo", "industriale_tipo"):
        assert s[k]["piani"] == 1 and s[k]["motivo"].startswith("uso produttivo"), k
    assert s["capannone"]["piano_terra"] == 10.7
    assert s["capannone_senza_gronda"] == {"piani": 1, "interpiano": None, "piano_terra": None, "fonte": "stima: un piano",
                                           "motivo": "uso produttivo, sportivo o tettoia: un piano"}
    for k in ("chiesa", "campanile", "monumentale", "culto", "codice_05"):
        assert s[k]["piani"] is None and s[k]["fonte"] is None and "luogo di culto" in s[k]["motivo"], k
    assert s["uso_ignoto"]["piani"] == 3 and "(altro)" in s["uso_ignoto"]["fonte"]
    # calibrazione spenta: l'interpiano della sezione non conta, neanche quello già scritto nei GeoPackage
    assert not PI.calibrazione_attiva() and s["sezione"] == s["res_9"] == s["sezione_base"]
    a = {c["nome"]: py_stima(c, RC) for c in CASI_STIMA}                          # accesa
    assert a["res_9"]["piani"] == 3 and a["sezione"]["piani"] == 3 and a["sezione"]["interpiano"] == 3.4
    assert a["sezione"]["fonte"].endswith("; interpiano adattato alla sezione ISTAT 2011")
    assert a["sezione_uffici"]["interpiano"] == 3.5 and "ISTAT" not in a["sezione_uffici"]["fonte"]
    assert "ISTAT" not in a["sezione_base"]["fonte"]
    assert s["nota"]["fonte"].endswith("; gronda misurata sul tetto (DSM)")


def test_precedenza_e_gronda():
    c = {k["nome"]: py_corpo(k) for k in CASI_CORPO}
    # LiDAR p90 12 m → gronda 10,5 m → 3 piani; p90 13 m → 3 (senza la correzione 4)
    assert c["lidar_p90"]["piani"] == 3 and "90° percentile − 1,5 m" in c["lidar_p90"]["fonte"]
    assert PI.piani_stimati(13, "residenziale")["piani"] == 4 and PI.piani_corpo({"gronda": 13, "origine_altezza": "pst_lidar"})["piani"] == 3
    assert "90° percentile" in c["lidar_regionale"]["fonte"] and "90° percentile" in c["testo_p90"]["fonte"]
    assert c["regionale"]["piani"] == 3 and "LiDAR" not in c["regionale"]["fonte"]          # DB regionale = gronda
    assert c["tetto_dsm"]["piani"] == 3 and "gronda misurata sul tetto" in c["tetto_dsm"]["fonte"]
    assert c["solo_altezza"]["piani"] == 2
    assert c["osm_piani"]["piani"] == 4 and c["osm_piani"]["fonte"].startswith("OpenStreetMap")
    assert c["osm_piani"]["interpiano"] == 2.93                                              # (12 − 0,3) ÷ 4
    assert c["osm_piani_esplicito"]["piani"] == 5
    assert c["utente"]["piani"] == 3 and c["utente"]["fonte"].startswith("piani dichiarati dall'utente")
    assert c["utente_testo"]["piani"] == 2
    assert c["utente_senza_gronda"] == {"piani": 2, "interpiano": None, "piano_terra": None, "motivo": None,
                                        "fonte": "piani dichiarati dall'utente (Patrimonio)"}
    assert c["destinazione_culto"]["piani"] is None and c["codice_uso"]["piani"] is None
    # 12,5 − 1,5 = 11 m: con 3,5 m 3 piani; l'interpiano della sezione (3,25) vale solo a calibrazione accesa
    assert c["sezione"]["piani"] == 3 and c["sezione"]["interpiano"] == 3.5
    assert py_corpo(next(k for k in CASI_CORPO if k["nome"] == "sezione"), RC)["interpiano"] == 3.25
    assert c["vuoto"]["piani"] is None


def test_calibrazione_spenta_solo_controllo():
    k = {c["nome"]: PI.calibra_interpiano(c["g"], c["i"]) for c in CALIBRA}
    assert all(not x["adattato"] and x["interpiano"] == 3.5 and x["scarto_prima"] == x["scarto_dopo"] for x in k.values())
    assert k["irraggiungibile"]["scarto_prima"] == 2 and k["irraggiungibile"]["motivo"].endswith("solo controllo")
    assert k["pochi_corpi"]["scarto_prima"] is None


def test_calibrazione():
    k = {c["nome"]: PI.calibra_interpiano(c["g"], c["i"], RC) for c in CALIBRA}
    assert not k["vicina"]["adattato"] and k["vicina"]["interpiano"] == 3.0
    # gronde ~8,2–8,8 m: con 3 m quasi tutte a 3 piani, l'ISTAT dice soprattutto 2 piani → interpiano più alto
    assert k["alte"]["adattato"] and k["alte"]["interpiano"] == 3.35 and k["alte"]["scarto_dopo"] == 0
    assert k["alte"]["scarto_dopo"] < k["alte"]["scarto_prima"] and k["alte"]["motivo"] == "interpiano adattato alla sezione ISTAT"
    # gronde ~5 m, l'ISTAT dice 3 piani: interpiano più basso, mai sotto 2,8
    assert k["basse"]["interpiano"] >= 2.8 and k["basse"]["interpiano"] < 3.0
    assert not k["pochi_corpi"]["adattato"] and not k["pochi_istat"]["adattato"]
    assert k["irraggiungibile"]["interpiano"] == 3.0 and not k["irraggiungibile"]["adattato"]
    # deterministico: stesso risultato con le gronde in un altro ordine
    assert PI.calibra_interpiano(list(reversed(CALIBRA[1]["g"])), CALIBRA[1]["i"], RC) == k["alte"]
    assert PI.classi([1, 2, 2, 3, 4, 7, 0]) == [2, 2, 1, 2]
    assert PI.scarto([1, 1, 0, 0], [0, 0, 1, 1]) == 2.0 and PI.scarto([1, 2, 3, 4], [2, 4, 6, 8]) == 0.0


def test_codice_sezione():
    assert PI.codice_sezione(330010000001) == "0330010000001"
    assert PI.codice_sezione(None, 33001, 1) == "0330010000001"
    assert PI.codice_sezione(None, None, None) is None


# --------------------------------------------------------------------------------------------- GeoPackage e comando
LON, LAT = 12.5683, 44.0594            # Rimini
KX, KY = 111320 * math.cos(math.radians(LAT)), 110574


def _quadrato(dx, dy, lato=12.0):
    from shapely.geometry import box
    x, y = LON + dx / KX, LAT + dy / KY
    return box(x, y, x + lato / KX, y + lato / KY)


def _confini(cartella: Path) -> Path:
    """Shapefile delle sezioni nel formato ISTAT (EPSG:32632, SEZ2011/PRO_COM/SEZ) dentro uno zip R08_11_WGS84.zip: due
    sezioni, a ovest e a est del punto (x = 0 m)."""
    import numpy as np
    import pyogrio.raw as PR
    import shapely
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
    x0, y0 = tr.transform(LON, LAT)
    g = [shapely.box(x0 - 500, y0 - 500, x0, y0 + 500), shapely.box(x0, y0 - 500, x0 + 500, y0 + 500)]
    shp = cartella / "R08_11_WGS84" / "R08_11_WGS84.shp"
    shp.parent.mkdir(parents=True)
    PR.write(str(shp), shapely.to_wkb(np.array(g, dtype=object)),
             [np.array([990140000001, 990140000002], dtype="int64"), np.array([99014.0, 99014.0]), np.array([1.0, 2.0])],
             ["SEZ2011", "PRO_COM", "SEZ"], geometry_type="Polygon", crs="EPSG:32632", driver="ESRI Shapefile")
    z = cartella / "confini"
    z.mkdir()
    with zipfile.ZipFile(z / "R08_11_WGS84.zip", "w") as zf:
        for f in shp.parent.iterdir():
            zf.write(f, f"R08_11_WGS84/{f.name}")
    return z


def _tabella_istat(f: Path) -> Path:
    con = sqlite3.connect(f)
    con.execute("CREATE TABLE sezioni_istat_2011 (sez INTEGER PRIMARY KEY, procom INTEGER, regione INTEGER, E17 INTEGER, "
                "E18 INTEGER, E19 INTEGER, E20 INTEGER)")
    # sezione 1 (ovest): quasi tutto a 2 piani; sezione 2 (est): come le stime (3 piani)
    con.executemany("INSERT INTO sezioni_istat_2011 VALUES (?,?,?,?,?,?,?)",
                    [(990140000001, 99014, 8, 0, 9, 1, 0), (990140000002, 99014, 8, 0, 0, 8, 0)])
    con.commit(); con.close()
    return f


@pytest.fixture()
def provincia(tmp_path):
    pytest.importorskip("pyogrio")
    from edifici3d import dbsn as DB
    righe = []
    for k in range(8):                                        # 8 residenziali a ovest, LiDAR 9,8–10 m (8,3–8,5 m di gronda)
        righe.append({"geom": _quadrato(-450 + 50 * k, 0), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 144.0})
    for k in range(6):                                        # 6 residenziali a est
        righe.append({"geom": _quadrato(50 + 50 * k, 100), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 144.0})
    righe.append({"geom": _quadrato(100, -200), "edi_uso": "08", "edi_ty": "01", "fonte_dbsn": "04", "area": 144.0})   # capannone
    righe.append({"geom": _quadrato(200, -200), "edi_uso": "05", "edi_ty": "01", "fonte_dbsn": "04", "area": 144.0})   # chiesa
    righe.append({"geom": _quadrato(5000, 5000), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 144.0})  # fuori
    f = tmp_path / "RN.gpkg"
    DB.scrivi_gpkg(f, righe, {"sigla": "RN", "regione": "emilia_romagna", "data_dbsn": DB.DATA_DBSN})
    con = sqlite3.connect(f)
    for fid in range(1, 9):
        con.execute("UPDATE edifici SET h_lidar = ? WHERE fid = ?", (9.8 + 0.1 * (fid % 3), fid))
    con.executemany("UPDATE edifici SET h_lidar = 10.5 WHERE fid = ?", [(i,) for i in range(9, 15)])
    con.commit(); con.close()
    return f, _confini(tmp_path), _tabella_istat(tmp_path / "sezioni_istat_2011.sqlite")


def test_elabora_provincia(provincia):
    f, confini, tab = provincia
    # calibrazione spenta (regole attive): tutti i residenziali con la base, ISTAT solo come controllo
    s = PI.elabora_provincia(f, confini, tab)
    assert s["sezioni_adattate"] == 0 and s["interpiano_adattato"] == 0 and s["sezioni_controllate"] == 2
    con = sqlite3.connect(f)
    assert {x[0] for x in con.execute("SELECT interpiano_stima FROM edifici WHERE fid < 15")} == {3.5}
    assert json.loads(con.execute("SELECT valore FROM info WHERE chiave = 'piani_istat'").fetchone()[0])["sezioni_vicine_istat"] == s["sezioni_vicine_istat"]
    for n, _ in PI.COLONNE:
        con.execute(f"ALTER TABLE edifici DROP COLUMN {n}")
    con.commit(); con.close()
    r = PI.elabora_provincia(f, confini, tab, RC)                               # accesa, con la base di prima
    assert r["colonne_aggiunte"] == ["sez_istat", "piani_stima", "interpiano_stima"]
    assert (r["sagome"], r["con_sezione"], r["con_istat"], r["sezioni"]) == (17, 16, 16, 2)
    assert r["sezioni_adattate"] == 1
    con = sqlite3.connect(f)
    righe = {fid: (s, n, ip) for fid, s, n, ip in con.execute("SELECT fid, sez_istat, piani_stima, interpiano_stima FROM edifici")}
    voce = json.loads(con.execute("SELECT valore FROM info WHERE chiave = 'piani_istat'").fetchone()[0])
    con.close()
    ovest = [righe[i] for i in range(1, 9)]
    assert {x[0] for x in ovest} == {"0990140000001"}
    assert all(x[1] == 2 and 3.0 < x[2] <= 3.6 for x in ovest), ovest            # interpiano adattato: 2 piani come l'ISTAT
    est = [righe[i] for i in range(9, 15)]
    assert all(x == ("0990140000002", 3, 3.0) for x in est), est                 # 9 m → 3 piani, come l'ISTAT
    assert righe[15][1] == 1 and righe[16][1] is None                           # capannone; luogo di culto (05): nessuna stima
    assert righe[17] == (None, None, None)                                      # fuori dalle sezioni, senza altezza
    assert voce["versione"] == R["versione"] and voce["sezioni_adattate"] == 1 and "ISTAT" in voce["attribuzione"]
    assert PI.gia_fatta(f)
    # di nuovo: stesso risultato (deterministico), nessuna colonna da aggiungere
    r2 = PI.elabora_provincia(f, confini, tab, RC)
    assert r2["colonne_aggiunte"] == [] and r2["interpiano_adattato"] == r["interpiano_adattato"]


def test_comando_dbsn_piani(provincia, capsys):
    from edifici3d.__main__ import main
    f, confini, tab = provincia
    a = ["dbsn-piani", "--province", "RN", "--uscita", str(f.parent), "--istat", str(tab), "--confini", str(confini)]
    assert main(a) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["sezioni"] == 2
    assert main(a + ["--salta-presenti"]) == 0
    assert "saltata" in json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert main(["dbsn-piani", "--province", "XX", "--uscita", str(f.parent), "--istat", str(tab), "--confini", str(confini)]) == 1


def test_sagome_legge_le_colonne(provincia):
    from edifici3d import dbsn as DB
    f, confini, tab = provincia
    assert "sez_istat" not in DB.sagome(f, [DB.nome_cella(LON, LAT)])[0]       # GeoPackage di prima: le colonne non ci sono
    PI.elabora_provincia(f, confini, tab)
    e = [x for x in DB.sagome(f, list({DB.nome_cella(LON - 0.004, LAT), DB.nome_cella(LON, LAT)})) if x["fid"] == 1][0]
    assert e["sez_istat"] == "0990140000001" and e["piani_stima"] == 2 and e["interpiano_stima"] == 3.5
