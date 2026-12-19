"""Rete di drenaggio su DTM sintetici (agente B): direzioni, accumulo, apporti a monte, profilo, gradini, archivio."""
from __future__ import annotations

import json
import sqlite3

import numpy as np
import pytest
from pyproj import Transformer

from conftest import C1, C2, CG, CPONTE, CU, NC, NR, PASSO, R0, X0, dtm_sintetico, quota_asta, trasformazione
from idro import d8, rete

A3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
CELLA = PASSO * PASSO / 1e6


def _par(**k):
    return rete.parametri(area_min_km2=0.05, passo_nodi_m=50.0, **k)


def _elabora(z=None):
    z = dtm_sintetico() if z is None else z
    dentro = np.zeros(z.shape, dtype=bool)
    dentro[:, CU:] = True
    return rete.elabora_griglia(z, trasformazione(), "EPSG:3035", dentro, [(~dentro, 50.0, "U")], _par())


def _colonna(lon, lat):
    x, _y = A3035.transform(lon, lat)
    return (x - X0) / PASSO - 0.5


# ------------------------------------------------------------------------------------------- direzioni e accumulo
def test_c_e_python_uguali():
    rng = np.random.default_rng(3)
    z = (rng.random((30, 40)) * 20 + np.arange(40)[None, :] * 0.5).astype(np.float32)
    z[5:8, 10:14] = np.nan                       # buco senza dato (come il mare)
    z[15:20, 20:25] = 1.0                        # conca da riempire
    r_c, d_c = d8.riempi_e_direzioni(z, usa_c=True)
    r_p, d_p = d8.riempi_e_direzioni(z, usa_c=False)
    assert d8.libreria() is not None, "gcc deve compilare la libreria nelle prove"
    np.testing.assert_array_equal(d_c, d_p)
    np.testing.assert_allclose(np.nan_to_num(r_c), np.nan_to_num(r_p))
    peso = np.ones(z.shape)
    np.testing.assert_allclose(d8.accumula(d_c, peso, usa_c=True), d8.accumula(d_p, peso, usa_c=False))


def test_direzioni_senza_cicli_e_conca_riempita():
    z = np.full((9, 9), 10.0, dtype=np.float32)
    z[4, 4] = 2.0                                # pozzo al centro
    z[:, 0] = 5.0                                # uscita a ovest più bassa del bordo
    riempito, d = d8.riempi_e_direzioni(z)
    assert riempito[4, 4] == pytest.approx(10.0)  # la conca si riempie fino alla soglia
    acc = d8.accumula(d, np.ones(z.shape))
    assert acc.sum() > 0 and np.isfinite(acc).all()
    # ogni cella arriva a un'uscita: la somma dell'accumulo nelle uscite è uguale al numero di celle
    assert acc[d == 0].sum() == pytest.approx(z.size)


def test_direzioni_valle_a_v():
    _r, d = d8.riempi_e_direzioni(dtm_sintetico(ponte=False))
    assert (d[R0, CU:NC - 1] == 1).all()          # l'asta principale scorre verso est
    assert d[R0 - 10, 60] == 3                    # il versante nord scende verso sud
    assert d[R0 + 10, 60] == 7                    # il versante sud scende verso nord
    assert d[R0 - 20, C1] == 3                    # l'affluente nord scende verso l'asta


def test_accumulo_e_area_a_monte_inclusa():
    r = _elabora()
    acc = r["acc"]
    area_b = NR * (NC - CU) * CELLA
    assert r["ingressi"]["U"] == (R0, CU)          # il bacino a monte entra dove l'asta attraversa il confine
    assert acc[R0, NC - 1] == pytest.approx(50.0 + area_b, rel=1e-9)   # all'uscita: tutto B più i 50 km² di U
    assert 50.0 < acc[R0, CU] <= 50.0 + NR * CELLA      # 50 km² più la sola colonna di B che scende sull'asta
    assert acc[R0, CU - 1] == 0.0                   # le celle di U non si contano (ci pensa l'apporto)


def test_tratti_confluenze_e_affluenti():
    r = _elabora()
    tr = r["tratti"]
    asta = [t for t in tr if t["area_monte_km2"] >= 50]
    affluenti = [t for t in tr if t["area_monte_km2"] < 50]
    assert len(asta) == 3 and len(affluenti) == 2
    chiavi = {t["chiave"] for t in asta}
    for t in affluenti:                           # i due affluenti finiscono in un tratto dell'asta
        assert t["valle"] in chiavi
    assert sum(1 for t in asta if t["valle"] is None) == 1
    # ordine da monte a valle e confluenze dove sono gli affluenti
    inizi = sorted(round(_colonna(*t["geom"].coords[0])) for t in asta)
    assert inizi[0] == CU and abs(inizi[1] - C1) <= 1 and abs(inizi[2] - C2) <= 1


def test_profilo_monotono_e_ponte_ignorato():
    r = _elabora()
    for t in r["tratti"]:
        q = [n["quota_m"] for n in t["nodi"]]
        assert all(b <= a + 1e-9 for a, b in zip(q, q[1:])), "il profilo non deve mai risalire verso valle"
    ultimo = max(r["tratti"], key=lambda t: t["area_valle_km2"])
    for n in ultimo["nodi"]:
        c = _colonna(n["lon"], n["lat"])
        if abs(c - CG) > 1 and abs(c - CPONTE) > 1:
            assert n["quota_m"] == pytest.approx(float(quota_asta(round(c))), abs=0.02)
    # il rilevato del ponte (3 m) non crea un gradino né risalite
    assert all(abs(_colonna(g["lon"], g["lat"]) - CPONTE) > 5 for g in r["gradini"])


def test_gradino_trovato():
    r = _elabora()
    assert len(r["gradini"]) == 1
    g = r["gradini"][0]
    assert abs(_colonna(g["lon"], g["lat"]) - (CG - 0.5)) <= 1.0
    assert g["eccesso_m"] == pytest.approx(4.0, abs=0.05)
    assert g["salto_m"] == pytest.approx(4.2, abs=0.05) and g["lunghezza_m"] == pytest.approx(10.0)


def test_trova_gradini_pendenza_uniforme_nessun_gradino():
    s = np.arange(0, 1000, 5.0)
    assert rete.trova_gradini(s, 100 - 0.1 * s, 1.0, 50.0, 500.0) == []   # torrente ripido ma regolare
    z = 100 - 0.01 * s - np.where(s >= 500, 2.0, 0.0)
    g = rete.trova_gradini(s, z, 1.0, 50.0, 500.0)
    assert len(g) == 1 and g[0]["eccesso"] == pytest.approx(2.0, abs=0.01)


def test_passo_finestra():
    assert rete.passo_finestra((0, 0, 10_000, 10_000), 5.0, 60_000_000) == 5.0
    assert rete.passo_finestra((0, 0, 50_000, 50_000), 5.0, 60_000_000) == 10.0


def test_aree_a_monte_da_next_down():
    tutti = {"1": {"next_down": "3", "sub_area": 10.0, "up_area": 0.0},
             "2": {"next_down": "3", "sub_area": 5.0, "up_area": 0.0},
             "3": {"next_down": "0", "sub_area": 2.0, "up_area": 0.0}}
    a = rete.aree_a_monte(tutti)
    assert a == {"1": 10.0, "2": 5.0, "3": 17.0}
    assert sorted(rete.apporti("3", tutti, a)) == [("1", 10.0), ("2", 5.0)]


# ---------------------------------------------------------------------------------------- archivio e ripresa
def _reticolo(tmp_path):
    """Reticolo regionale simulato: l'asta principale con un nome (GeoJSON in EPSG:4326)."""
    t = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    y = 2_380_000.0 - (R0 + 0.5) * PASSO + 20.0       # 20 m a nord dell'asta del DTM
    xs = [X0 + c * PASSO for c in (0, 100, 200, 300)]
    co = [list(t.transform(x, y)) for x in xs]
    f = tmp_path / "reticolo.geojson"
    f.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": co},
         "properties": {"NOME": "PROVA", "ETICHETTA": "T. PROVA"}}]}), encoding="utf-8")
    return f


def test_archivio_e_ripresa(tmp_path, dtm_tif, bacini_geojson):
    par = _par()
    kw = dict(dtm=dtm_tif, dest=tmp_path / "dati", lavoro=tmp_path / "lavoro", riquadro=(10, 44, 13, 45), par=par,
              reticolo=[_reticolo(tmp_path)], correggi=True)
    r1 = rete.costruisci("prova", bacini_geojson, limite=1, **kw)
    assert r1["fatti_ora"] == 1 and r1["mancano"] == 1 and "nota" in r1
    assert not (tmp_path / "dati" / "rete_prova.sqlite").exists()
    r2 = rete.costruisci("prova", bacini_geojson, **kw)
    assert r2["saltati_gia_fatti"] == 1 and r2["fatti_ora"] == 1 and r2["mancano"] == 0
    f = tmp_path / "dati" / "rete_prova.sqlite"
    assert f.exists() and r2["tratti"] > 0 and r2["nodi"] > 0 and r2["gradini"] == 1
    db = sqlite3.connect(f)
    info = dict(db.execute("SELECT chiave, valore FROM info"))
    assert info["id"] == "rete_prova" and info["versione_formato"] == "1" and "Lehner" in info["attribuzione"]
    assert "CC BY 4.0" in info["licenza"]
    assert db.execute("SELECT COUNT(*) FROM tratti_rt").fetchone()[0] == r2["tratti"]
    assert db.execute("SELECT COUNT(*) FROM nodi_rt").fetchone()[0] == r2["nodi"]
    # il tratto di U si collega al tratto di B che parte dal punto d'ingresso
    righe = db.execute("SELECT id, bacino, valle, area_monte_km2, nome, fonte_tracciato, ordine FROM tratti").fetchall()
    di_u = [x for x in righe if x[1] == "2080000001"]
    assert di_u and r2["collegamenti"] >= 1
    principale_u = max(di_u, key=lambda x: x[3])
    valle = next(x for x in righe if x[0] == principale_u[2])
    assert valle[1] == "2080000002" and valle[3] == pytest.approx(50.0, abs=0.02)
    # nomi e tracciato dal reticolo regionale sull'asta principale di B
    asta_b = [x for x in righe if x[1] == "2080000002" and x[3] >= 50]
    assert all(x[4] == "T. PROVA" for x in asta_b) and all(x[5] == "reticolo_regionale" for x in asta_b)
    assert all(x[6] >= 1 for x in righe)
    # una terza corsa non rifà niente
    r3 = rete.costruisci("prova", bacini_geojson, **kw)
    assert r3["fatti_ora"] == 0 and r3["saltati_gia_fatti"] == 2


def test_rifai_i_bacini_a_passo_largo(tmp_path, dtm_tif, bacini_geojson):
    """(19/12/2026) --rifai-oltre: i bacini fatti a passo più largo (finestra oltre celle_max) si tolgono e si rifanno,
    gli altri restano; l'archivio finale torna uguale."""
    par = _par()
    kw = dict(dtm=dtm_tif, dest=tmp_path / "dati", lavoro=tmp_path / "lavoro", riquadro=(10, 44, 13, 45), par=par)
    r1 = rete.costruisci("prova", bacini_geojson, **kw)
    lav = sqlite3.connect(tmp_path / "lavoro" / "rete_prova.lavoro.sqlite")
    passo = lav.execute("SELECT MIN(risoluzione_m) FROM bacini").fetchone()[0]
    lav.execute("UPDATE bacini SET risoluzione_m = ? WHERE hybas_id = '2080000001'", (passo * 4,))
    lav.commit()
    n_prima = lav.execute("SELECT COUNT(*) FROM tratti WHERE bacino = '2080000002'").fetchone()[0]
    lav.close()
    r2 = rete.costruisci("prova", bacini_geojson, rifai_oltre=passo, **kw)
    assert r2["tolti_per_rifarli"] == 1 and r2["fatti_ora"] == 1 and r2["saltati_gia_fatti"] == 1
    assert r2["tratti"] == r1["tratti"] and r2["gradini"] == r1["gradini"]
    lav = sqlite3.connect(tmp_path / "lavoro" / "rete_prova.lavoro.sqlite")
    assert lav.execute("SELECT MAX(risoluzione_m) FROM bacini").fetchone()[0] == passo
    assert lav.execute("SELECT COUNT(*) FROM tratti WHERE bacino = '2080000002'").fetchone()[0] == n_prima
    assert lav.execute("SELECT COUNT(*) FROM nodi WHERE tratto NOT IN (SELECT id FROM tratti)").fetchone()[0] == 0
    # senza bacini a passo largo non toglie niente
    r3 = rete.costruisci("prova", bacini_geojson, rifai_oltre=passo, **kw)
    assert r3["tolti_per_rifarli"] == 0 and r3["fatti_ora"] == 0
