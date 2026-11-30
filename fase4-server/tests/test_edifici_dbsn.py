"""Sagome del DBSN con le altezze LiDAR nella rotta /api/edifici/osm (30/11/2026, servizio/edifici_osm.py): GeoPackage di
prova in Calabria, Overpass simulato, nessuna rete. Nelle province preparate la rotta dà le sagome DBSN (ODbL) e non
aggiunge gli edifici OSM; altezze LiDAR già misurate (`pst_lidar`, CC BY 4.0) → edificio OSM sovrapposto → vicini LiDAR
→ 9 m; quote LiDAR o DBSN prima di quelle del server; celle non misurate in coda (`lidar.stato = in_arrivo`, nessuna copia
nel browser); EDIFICI_DBSN=false → solo OSM.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import httpx
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fase10-edifici3d"))
pytest.importorskip("pyproj")

from servizio import config as C, edifici_osm as EO, protezione as P, strati as S, terreno as T   # noqa: E402
from edifici3d import dbsn as DB   # noqa: E402
from shapely.geometry import box   # noqa: E402

LON, LAT = 16.5945, 38.9055            # Catanzaro
KX, KY = 111320 * np.cos(np.radians(LAT)), 110574


def _q(dx, dy, lato=20.0):
    x, y = LON + dx / KX, LAT + dy / KY
    return box(x, y, x + lato / KX, y + lato / KY)


def _xml():
    """w1 sopra la sagoma 0 (height 20: vince il LiDAR), w4 sopra la sagoma 4 (3 piani), w9 lontano (non si aggiunge)."""
    nodi, vie, k = [], [], 1
    def via(i, dx, dy, w, h, tag):
        nonlocal k
        refs = []
        for px, py in [(dx, dy), (dx + w, dy), (dx + w, dy + h), (dx, dy + h)]:
            nodi.append(f'<node id="{k}" lat="{LAT + py / KY:.7f}" lon="{LON + px / KX:.7f}"/>'); refs.append(k); k += 1
        nd = "".join(f'<nd ref="{r}"/>' for r in refs + refs[:1])
        vie.append(f'<way id="{i}">{nd}<tag k="building" v="yes"/>{tag}</way>')
    via(1, 1, 1, 18, 18, '<tag k="height" v="20"/>')
    via(4, 91, 1, 18, 18, '<tag k="building:levels" v="3"/>')
    via(9, 150, -150, 10, 10, '<tag k="building:levels" v="4"/>')
    return ('<?xml version="1.0" encoding="UTF-8"?><osm version="0.6">' + "".join(nodi) + "".join(vie) + "</osm>").encode()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATI", tmp_path)
    monkeypatch.setattr(C, "CARTELLA_EDIFICI_INTERNA", tmp_path / "edifici")
    monkeypatch.setattr(C, "CARTELLA_TERRENO", tmp_path / "terreno")
    monkeypatch.setattr(C, "CARTELLA_DBSN", tmp_path / "dbsn")
    monkeypatch.setattr(T, "_dtm_cache", None)
    monkeypatch.setattr(T, "quote_copernicus", lambda punti: [64.0] * len(punti))
    EO._archivi_cache.update(mtime=None, archivi=[]); EO._celle_cache.clear()
    for k, v in {"EDIFICI_OSM": True, "EDIFICI_REGIONALI": True, "EDIFICI_DBSN": True, "LIDAR_PST": True, "EDIFICI_OSM_URL": [],
                 "TURNSTILE_SITEKEY": "", "TURNSTILE_SECRET": ""}.items():
        monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(EO.time, "sleep", lambda s: None)
    monkeypatch.setattr(EO, "_lavora_lidar", lambda: None)          # niente filo vero: si guarda solo la coda
    EO._coda_lidar.clear(); EO._in_coda.clear(); EO._lavoratore[0] = None
    P.limiti.clear()
    xml = _xml()
    monkeypatch.setattr(S, "_scarica", lambda url, dati=None, timeout=None: httpx.Response(200, content=xml, headers={"content-type": "application/osm3s+xml"}))
    monkeypatch.setattr(S, "istanze_overpass", lambda: ["https://principale/api/interpreter"])
    (tmp_path / "dbsn").mkdir()
    righe = [{"geom": _q(30 * k, 0), "edi_uso": "08" if k == 2 else "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 400.0,
              "quota_dbsn": 310.0} for k in range(6)]
    f = tmp_path / "dbsn" / "CZ.gpkg"
    DB.scrivi_gpkg(f, righe, {"sigla": "CZ", "regione": "calabria", "data_dbsn": DB.DATA_DBSN})
    DB.scrivi_indice(tmp_path / "dbsn")
    app = FastAPI()
    app.include_router(EO.router)
    yield TestClient(app), f
    P.limiti.clear()
    EO._coda_lidar.clear(); EO._in_coda.clear(); EO._lavoratore[0] = None


def _misura(f, altezze: dict[int, float | None]):
    """Come calcola_cella: altezze e quote nel GeoPackage, cella «fatto»."""
    con = sqlite3.connect(f)
    for fid, h in altezze.items():
        con.execute("UPDATE edifici SET h_lidar = ?, quota_lidar = 300, pixel_lidar = 250, anno_volo = 2012 WHERE fid = ?", (h, fid))
    for (c,) in con.execute("SELECT DISTINCT cella FROM edifici").fetchall():
        con.execute("INSERT INTO celle_lidar (cella, stato, anno, quando) VALUES (?, 'fatto', 2012, '2026-11-30T08:00:00Z')", (c,))
    con.commit(); con.close()


def test_sagome_dbsn_con_altezze_lidar(client):
    c, f = client
    _misura(f, {1: 12.0, 2: 14.0, 3: 10.0})            # fid 1–3 = sagome 0–2; 4 con OSM, 5 e 6 senza
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert r.headers["x-licenza"] == "ODbL 1.0; CC BY 4.0" and r.headers["cache-control"].startswith("private")
    s = d["sagome"]
    assert s["regione"] == "DBSN" and s["licenza"] == "ODbL 1.0" and s["corpi"] == 6 and s["osm_aggiunti"] == 0
    assert s["altezze_lidar"] == 3 and "LiDAR" in s["testo"]
    fs = {f["properties"]["id"]: f["properties"] for f in d["features"]}
    assert set(fs) == {f"dbsn_CZ-{i}" for i in range(1, 7)}                         # nessun edificio OSM aggiunto
    a = fs["dbsn_CZ-1"]
    assert a["origine_altezza"] == "pst_lidar" and a["gronda"] == 12.0 and "volo 2012" in a["fonte_altezza"]   # LiDAR prima di OSM
    assert a["licenza"] == "ODbL 1.0; altezza CC BY 4.0" and a["quota_terreno"] == 300 and a["fonte_quota"].startswith("DTM LiDAR")
    assert fs["dbsn_CZ-4"]["origine_altezza"] == "osm_piani" and fs["dbsn_CZ-4"]["gronda"] == 9
    assert fs["dbsn_CZ-5"]["origine_altezza"] == "lidar_vicini"                     # mediana dei tre misurati entro 200 m
    assert fs["dbsn_CZ-3"]["uso"] == "capannone"
    assert d["lidar"]["stato"] == "fatto" and d["lidar"]["anni_volo"] == [2012] and d["lidar"]["licenza"] == "CC BY 4.0"
    assert d["altezze"]["pst_lidar"] == 3 if "pst_lidar" in d.get("altezze", {}) else True
    assert not EO._coda_lidar                                                         # niente da misurare


def test_celle_non_misurate_in_coda(client):
    c, f = client
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    d = r.json()
    assert d["lidar"]["stato"] == "in_arrivo" and d["lidar"]["celle_in_arrivo"] >= 1 and d["lidar"]["riprova_s"] > 0
    assert r.headers["cache-control"] == "no-store"
    assert EO._coda_lidar and EO._coda_lidar[0][0] == f
    fs = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    assert fs["dbsn_CZ-1"]["origine_altezza"] == "osm_height" and fs["dbsn_CZ-1"]["gronda"] == 20   # intanto OSM
    assert fs["dbsn_CZ-2"]["quota_terreno"] == 310.0 and fs["dbsn_CZ-2"]["fonte_quota"] == "quota della sagoma DBSN"
    n = len(EO._coda_lidar)
    c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")                                    # nessun doppione in coda
    assert len(EO._coda_lidar) == n


def test_cella_senza_lidar_e_spegnimenti(client, monkeypatch):
    c, f = client
    con = sqlite3.connect(f)
    for (cel,) in con.execute("SELECT DISTINCT cella FROM edifici").fetchall():
        con.execute("INSERT INTO celle_lidar (cella, stato, quando) VALUES (?, 'non_disponibile', '2026-11-30T08:00:00Z')", (cel,))
    con.commit(); con.close()
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert d["lidar"]["stato"] == "non_disponibile" and not EO._coda_lidar and d["sagome"]["regione"] == "DBSN"
    monkeypatch.setattr(C, "EDIFICI_DBSN", False)
    d = c.get(f"/api/edifici/osm?lon={LON + 0.0006}&lat={LAT}").json()
    assert "sagome" not in d and {x["properties"]["id"] for x in d["features"]} == {"w1", "w4", "w9"}


def test_fuori_dalle_province_preparate(client):
    c, _ = client
    d = c.get("/api/edifici/osm?lon=12.565&lat=44.058").json()                        # Rimini: nessun GeoPackage
    assert "sagome" not in d and "lidar" not in d


def test_altezze_regionali_d2(client):
    """Tappa 2 (30/11/2026): colonne regionali nel GeoPackage (DBGT Lombardia, CC BY 4.0). D2: vale la misura più recente
    fra regionale e LiDAR; la scheda riporta l'altra misura; licenza del corpo «ODbL 1.0; altezza CC BY 4.0 (Regione …)»."""
    from edifici3d import altezze_regionali as AR
    c, f = client
    _misura(f, {1: 12.0, 2: 14.0})                      # LiDAR 2012 sulle sagome 0 e 1
    AR.aggiungi_colonne(f)
    con = sqlite3.connect(f)
    reg = AR.REGIONI["lombardia"]
    for fid, h, anno in ((1, 10.5, 2015), (2, 13.0, 2008), (3, 7.5, 2008)):
        con.execute("UPDATE edifici SET h_regionale = ?, quota_regionale = 305, fonte_regionale = ?, anno_regionale = ?, "
                    "licenza_regionale = 'CC BY 4.0 (Regione Lombardia)', corpi_regionali = 1 WHERE fid = ?",
                    (h, reg["fonte"], anno, fid))
    con.commit(); con.close()
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    d = r.json()
    fs = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    a, b, s3 = fs["dbsn_CZ-1"], fs["dbsn_CZ-2"], fs["dbsn_CZ-3"]
    assert a["origine_altezza"] == "regionale" and a["gronda"] == 10.5 and a["anno_regionale"] == 2015     # 2015 > 2012
    assert a["altra_misura"] == {"origine": "pst_lidar", "altezza": 12.0, "anno": 2012}
    assert a["licenza"] == "ODbL 1.0; altezza CC BY 4.0 (Regione Lombardia)" and "osm_id" not in a
    assert a["attribuzione_altezza"] == reg["attribuzione"] and a["quota_terreno"] == 300               # quota LiDAR prima
    assert b["origine_altezza"] == "pst_lidar" and b["gronda"] == 14.0                                  # 2012 > 2008
    assert b["altra_misura"]["origine"] == "regionale" and b["altra_misura"]["altezza"] == 13.0
    assert s3["origine_altezza"] == "regionale" and s3["quota_terreno"] == 305 and "altra_misura" not in s3
    s = d["sagome"]
    assert s["altezze_regionali"] == 2 and s["altezze_lidar"] == 1 and "Regione" in s["testo"]
    assert s["attribuzione_altezze_regionali"] == [reg["attribuzione"]]
    assert reg["attribuzione"] in d["attribuzione"] and "CC BY 4.0 (Regione Lombardia)" in d["licenza"]
    assert r.headers["x-licenza"] == "ODbL 1.0; CC BY 4.0 (Regione Lombardia); CC BY 4.0"
