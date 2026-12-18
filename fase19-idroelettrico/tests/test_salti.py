"""Ricerca dei salti (tipi A e B) e profilo sull'archivio costruito dal DTM sintetico (agente B)."""
from __future__ import annotations

import numpy as np
import pytest
from pyproj import Transformer

from conftest import CG, CPONTE, PASSO, R0, X0, Y0, dtm_sintetico
from idro import rete, salti

A3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
DA3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
CAMPI_B = {"id", "tipo", "fiume", "presa", "restituzione", "tracciato", "salto_m", "lunghezza_m", "area_km2"}


@pytest.fixture
def archivio(tmp_path, dtm_tif, bacini_geojson):
    par = rete.parametri(area_min_km2=0.05, passo_nodi_m=50.0)
    r = rete.costruisci("prova", bacini_geojson, dtm=dtm_tif, dest=tmp_path / "dati", lavoro=tmp_path / "lavoro",
                        riquadro=(10, 44, 13, 45), par=par)
    assert r["mancano"] == 0
    return tmp_path / "dati" / "rete_prova.sqlite"


def _col(n):
    x, _ = A3035.transform(n["lon"], n["lat"])
    return (x - X0) / PASSO - 0.5


def _nodo_asta(r: salti.Rete, colonna: float):
    """Nodo dell'asta principale di B (area ≥ 50 km²) più vicino alla colonna."""
    ns = [n for n in r.nodi.values() if n["area_km2"] >= 50 and r.tratti[n["tratto"]]["bacino"] == "2080000002"]
    return min(ns, key=lambda n: abs(_col(n) - colonna))


def test_coppie_salto_e_lunghezza(archivio):
    r = salti.leggi_rete(archivio)
    p = _nodo_asta(r, 160)
    cc = salti.coppie(r, 500.0, 3.0, [p["id"]])
    assert cc, "nessuna coppia trovata"
    for c in cc:
        assert c["lunghezza_m"] <= 500.0 and c["salto_m"] >= 3.0
        q = r.nodi[c["restituzione"]]
        cp, cr = _col(p), _col(q)
        attesa = 0.2 * (cr - cp) + (4.0 if cp < CG <= cr else 0.0)     # pendenza 2 % più il gradino se attraversato
        assert c["salto_m"] == pytest.approx(attesa, abs=0.05)
        assert c["lunghezza_m"] == pytest.approx((cr - cp) * PASSO, abs=0.5)
    # la più lunga arriva a 500 m e attraversa il gradino a colonna 200: 0,2 × 50 + 4 = 14 m
    lunga = max(cc, key=lambda c: c["lunghezza_m"])
    assert lunga["lunghezza_m"] == pytest.approx(500.0, abs=0.5) and lunga["salto_m"] == pytest.approx(14.0, abs=0.05)
    # la prima coppia con salto ≥ 3 m è a 150 m (0,2 m ogni 10 m)
    assert min(c["lunghezza_m"] for c in cc) == pytest.approx(150.0, abs=0.5)


def test_coppie_oltre_la_confluenza(archivio):
    r = salti.leggi_rete(archivio)
    affluente = next(t for t in r.tratti.values() if t["area_monte_km2"] < 1 and t["bacino"] == "2080000002"
                     and r.tratti[t["valle"]]["area_monte_km2"] >= 50)
    p = r.per_tratto[affluente["id"]][-1]          # ultimo nodo dell'affluente, prima della confluenza
    cc = salti.coppie(r, 400.0, 0.5, [p["id"]])
    oltre = [c for c in cc if r.nodi[c["restituzione"]]["tratto"] == affluente["valle"]]
    assert oltre, "le coppie devono continuare sull'asta a valle della confluenza"
    c = oltre[0]
    rr = r.nodi[c["restituzione"]]
    assert c["lunghezza_m"] == pytest.approx(affluente["lunghezza_m"] - p["progressiva_m"] + rr["progressiva_m"], abs=0.2)
    assert c["salto_m"] == pytest.approx(p["quota_m"] - rr["quota_m"], abs=0.01)
    assert [iv[0] for iv in c["intervalli"]] == [affluente["id"], affluente["valle"]]


def test_scelta_golosa_senza_sovrapposizioni(archivio):
    r = salti.leggi_rete(archivio)
    cand = salti.coppie(r, 500.0, 3.0)
    q = lambda n: 0.01 * n["area_km2"]   # noqa: E731 - portata proporzionale all'area (prova)
    scelte = salti.scelta_golosa(cand, q, r, 0.8)
    assert len(scelte) >= 3
    migliore = max(cand, key=lambda c: c["potenza_teorica_kw"])
    assert scelte[0]["potenza_teorica_kw"] == migliore["potenza_teorica_kw"]
    p0 = r.nodi[scelte[0]["presa"]]
    assert scelte[0]["potenza_teorica_kw"] == pytest.approx(0.8 * 9.81 * 0.01 * p0["area_km2"] * scelte[0]["salto_m"], abs=0.1)
    pezzi = [(t, a, b) for c in scelte for t, a, b in c["intervalli"]]
    for i, (t1, a1, b1) in enumerate(pezzi):
        for t2, a2, b2 in pezzi[i + 1:]:
            if t1 == t2:
                assert not (a1 < b2 and a2 < b1), "due derivazioni scelte si sovrappongono"
    pot = [c["potenza_teorica_kw"] for c in scelte]
    assert pot == sorted(pot, reverse=True)


def test_salti_esistenti_gradino_e_sbarramenti(archivio):
    r = salti.leggi_rete(archivio)
    t = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    y = Y0 - (R0 + 0.5) * PASSO
    lon_g, lat_g = t.transform(X0 + CG * PASSO, y)          # sul gradino
    lon_n, lat_n = t.transform(X0 + 250.5 * PASSO, y)       # tratto regolare: nessun salto
    lon_f, lat_f = t.transform(X0 + 250.5 * PASSO, y + 2000)  # lontano dalla rete
    alt = salti.salti_esistenti(r, [{"lon": lon_g, "lat": lat_g, "id": "T1", "nome": "traversa"},
                                    (lon_n, lat_n), (lon_f, lat_f)])
    gradini = [a for a in alt if a["origine"] == "gradino_dtm"]
    sbarr = [a for a in alt if a["origine"] == "sbarramento"]
    assert len(gradini) == 1 and gradini[0]["salto_m"] == pytest.approx(4.2, abs=0.05)
    assert len(sbarr) == 1 and sbarr[0]["id"] == "A-sT1" and sbarr[0]["salto_m"] == pytest.approx(4.0, abs=0.3)
    for a in alt:
        assert CAMPI_B <= set(a) and a["tipo"] == "A" and a["tracciato"]["type"] == "LineString"


def test_cerca_salti_formato_del_contratto(archivio):
    q = lambda n: 0.01 * n["area_km2"]   # noqa: E731
    o, s = DA3035.transform(X0 + 150 * PASSO, Y0 - 160 * PASSO)
    e, n = DA3035.transform(X0 + 300 * PASSO, Y0)
    r = salti.cerca_salti(archivio, (o, s, e, n), q, parametri_={"L_max_m": 500.0})
    assert r["B"] and r["A"] and r["coppie_valutate"] >= len(r["B"])
    for a in r["B"]:
        assert CAMPI_B <= set(a) and a["tipo"] == "B" and a["id"].startswith("B-")
        assert len(a["presa"]) == 2 and len(a["restituzione"]) == 2
        assert a["tracciato"]["type"] == "LineString" and len(a["tracciato"]["coordinates"]) >= 2
        assert o <= a["presa"][0] <= e and a["salto_m"] >= 3.0 and a["lunghezza_m"] <= 500.0
        assert a["fiume"] == salti.SENZA_NOME
        # il tracciato va dalla presa alla restituzione
        assert np.allclose(a["tracciato"]["coordinates"][0], a["presa"], atol=2e-4)
        assert np.allclose(a["tracciato"]["coordinates"][-1], a["restituzione"], atol=2e-4)


def test_profilo_dalla_rete_e_dtm_fine(archivio, dtm_tif):
    r = salti.leggi_rete(archivio)
    a, b = _nodo_asta(r, 160), _nodo_asta(r, 295)
    p = salti.profilo(archivio, a["id"], b["id"])
    q = [x["quota_monotona_m"] for x in p["punti"]]
    assert p["fonte"] == "rete" and all(y <= x for x, y in zip(q, q[1:]))
    assert p["salto_m"] == pytest.approx(a["quota_m"] - b["quota_m"], abs=0.01)
    assert p["lunghezza_m"] == pytest.approx((_col(b) - _col(a)) * PASSO, abs=0.5)
    # DTM migliore come funzione: lo stesso DTM sintetico (con il ponte) letto nei punti
    z = dtm_sintetico()

    def quote_sintetiche(lon, lat):
        x, y = A3035.transform(lon, lat)
        c = np.clip(np.floor((np.asarray(x) - X0) / PASSO).astype(int), 0, z.shape[1] - 1)
        rr = np.clip(np.floor((Y0 - np.asarray(y)) / PASSO).astype(int), 0, z.shape[0] - 1)
        return z[rr, c].astype(float)

    pf = salti.profilo(r, a["id"], b["id"], dtm_fine=quote_sintetiche, passo_m=2.0)
    qm = [x["quota_monotona_m"] for x in pf["punti"]]
    assert len(pf["punti"]) > 5 * len(p["punti"]) and all(y <= x for x, y in zip(qm, qm[1:]))
    assert any(x["quota_m"] > x["quota_monotona_m"] + 2 for x in pf["punti"])   # il ponte c'è nel grezzo …
    assert len(pf["gradini"]) == 1 and pf["gradini"][0]["eccesso_m"] == pytest.approx(4.0, abs=0.3)  # … non nei gradini
    assert abs(pf["gradini"][0]["progressiva_m"] - (CG - _col(a) - 0.5) * PASSO) < 15
    # DTM migliore come file raster
    pr = salti.profilo(archivio, a["id"], b["id"], dtm_fine=str(dtm_tif), passo_m=5.0)
    assert pr["salto_m"] == pytest.approx(p["salto_m"], abs=0.3) and pr["fonte"] == str(dtm_tif)
    assert CPONTE > _col(a)


def test_profilo_nodo_non_a_valle(archivio):
    r = salti.leggi_rete(archivio)
    a, b = _nodo_asta(r, 160), _nodo_asta(r, 200)
    with pytest.raises(ValueError):
        salti.profilo(r, b["id"], a["id"])
