"""Altezze GHSL al posto dei 9 m nella rotta /api/edifici/osm (30/11/2026, tappa 4, servizio/edifici_osm.py), senza rete:
GeoPackage DBSN di prova a Catanzaro (come test_edifici_dbsn.py), raster GHSL sintetico ritagliato con `ghsl.ritaglia`.
Ordine: misura LiDAR > OSM > vicini misurati > **GHSL** > 9 m; valore del GeoPackage (`h_ghsl`) prima del raster; edifici
OSM al volo dal raster; GHSL=false → 9 m; la chiave interna `_h_ghsl` non esce mai.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import httpx
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fase10-edifici3d"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
rasterio = pytest.importorskip("rasterio")

from servizio import config as C, edifici_osm as EO, strati as S   # noqa: E402
from edifici3d import ghsl as GH   # noqa: E402
from rasterio.transform import from_origin   # noqa: E402
from pyproj import Transformer   # noqa: E402
from test_edifici_dbsn import LAT, LON, KX, KY, _misura, client   # noqa: E402,F401  (fixture del GeoPackage DBSN)


def _raster(cartella: Path, valore: float) -> Path:
    """Tessera Mollweide 60 × 60 px (100 m) tutta a `valore` attorno a Catanzaro → COG come sul server."""
    x, y = Transformer.from_crs("EPSG:4326", GH.CRS, always_xy=True).transform(LON, LAT)
    x0 = GH.ORIGINE[0] + np.floor((x - GH.ORIGINE[0]) / 100) * 100 - 3000
    y0 = GH.ORIGINE[1] - np.floor((GH.ORIGINE[1] - y) / 100) * 100 + 3000
    cartella.mkdir(parents=True, exist_ok=True)
    t = cartella / f"tessera_{valore:g}.tif"
    with rasterio.open(t, "w", driver="GTiff", width=60, height=60, count=1, dtype="float32", crs=GH.CRS,
                       transform=from_origin(x0, y0, 100, 100), nodata=-1) as d:
        d.write(np.full((60, 60), valore, dtype="float32"), 1)
    out = cartella / f"ghsl_{valore:g}.tif"
    GH.ritaglia([t], out, riquadro=(LON - 0.02, LAT - 0.02, LON + 0.02, LAT + 0.02))
    return out


@pytest.fixture()
def con_ghsl(client, tmp_path, monkeypatch):
    c, f = client
    r = _raster(tmp_path / "ghsl", 12.3)
    monkeypatch.setattr(C, "GHSL", True)
    monkeypatch.setattr(C, "GHSL_FILE", r)
    EO._ghsl.update(mtime=None, cam=None)
    yield c, f, tmp_path
    if EO._ghsl["cam"] is not None:
        EO._ghsl["cam"].close()
    EO._ghsl.update(mtime=None, cam=None)


def _props(r):
    assert r.status_code == 200, r.text
    d = r.json()
    assert all("_h_ghsl" not in x["properties"] for x in d["features"])
    return d, {x["properties"]["id"]: x["properties"] for x in d["features"]}


def test_ghsl_dopo_misure_e_osm_prima_dei_9_m(con_ghsl):
    c, f, _ = con_ghsl
    _misura(f, {1: 12.0})                        # un solo edificio misurato: niente vicini LiDAR (ne servono 3)
    d, p = _props(c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}"))
    assert p["dbsn_CZ-1"]["origine_altezza"] == "pst_lidar" and p["dbsn_CZ-4"]["origine_altezza"] == "osm_piani"
    for k in (2, 3, 5, 6):                       # GeoPackage senza colonna h_ghsl: valore dal raster del server
        q = p[f"dbsn_CZ-{k}"]
        assert q["origine_altezza"] == "ghsl" and q["gronda"] == 12.5 and q["qualita"] == "stima", q
        assert q["fonte_altezza"].startswith(GH.NOTA) and q["licenza"] == "ODbL 1.0; altezza CC BY 4.0"
    assert d["altezze"]["ghsl"] == 4 and d["altezze"]["fissa"] == 0 and d["altezze"]["pst_lidar"] == 1
    assert d["ghsl"]["corpi"] == 4 and d["ghsl"]["nota"] == GH.NOTA and d["ghsl"]["licenza"] == "CC BY 4.0"
    assert "Joint Research Centre" in d["attribuzione"] and GH.NOTA in d["nota"]
    assert "CC BY 4.0" in c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").headers["x-licenza"]


def test_vicini_misurati_prima_del_ghsl(con_ghsl):
    c, f, _ = con_ghsl
    _misura(f, {1: 12.0, 2: 14.0, 3: 10.0})
    _, p = _props(c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}"))
    assert p["dbsn_CZ-5"]["origine_altezza"] == "lidar_vicini" and p["dbsn_CZ-6"]["origine_altezza"] == "lidar_vicini"
    assert not any(q["origine_altezza"] == "ghsl" for q in p.values())


def test_valore_del_geopackage_prima_del_raster(con_ghsl):
    c, f, tmp = con_ghsl
    _misura(f, {1: 12.0})
    GH.campiona_gpkg(f, _raster(tmp / "altro", 20.0))          # campionato una volta per sagoma: 20 m
    con = sqlite3.connect(f)
    con.execute("UPDATE edifici SET h_ghsl = NULL WHERE fid = 6")  # campionato ma senza valore: restano i 9 m
    con.commit(); con.close()
    _, p = _props(c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}"))
    assert p["dbsn_CZ-2"]["origine_altezza"] == "ghsl" and p["dbsn_CZ-2"]["gronda"] == 20.0     # non i 12,5 del raster
    assert p["dbsn_CZ-6"]["origine_altezza"] == "fissa" and p["dbsn_CZ-6"]["gronda"] == 9.0


def test_ghsl_spento(con_ghsl, monkeypatch):
    c, f, _ = con_ghsl
    monkeypatch.setattr(C, "GHSL", False)
    d, p = _props(c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}"))
    assert "ghsl" not in d and p["dbsn_CZ-2"]["origine_altezza"] == "fissa" and p["dbsn_CZ-2"]["gronda"] == 9.0


def test_edifici_osm_al_volo(con_ghsl, monkeypatch, tmp_path):
    c, f, _ = con_ghsl
    monkeypatch.setattr(C, "EDIFICI_DBSN", False)               # fuori dalle province DBSN: edifici OSM
    nodi = "".join(f'<node id="{k + 1}" lat="{LAT + dy / KY:.7f}" lon="{LON + dx / KX:.7f}"/>'
                   for k, (dx, dy) in enumerate([(0, 0), (15, 0), (15, 15), (0, 15)]))
    xml = ('<?xml version="1.0" encoding="UTF-8"?><osm version="0.6">' + nodi
           + '<way id="7"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/><tag k="building" v="yes"/></way></osm>').encode()
    monkeypatch.setattr(S, "_scarica", lambda url, dati=None, timeout=None: httpx.Response(200, content=xml, headers={"content-type": "application/osm3s+xml"}))
    d, p = _props(c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}"))
    (q,) = p.values()
    assert q["origine_altezza"] == "ghsl" and q["gronda"] == 12.5 and q["licenza"] == "ODbL 1.0; altezza CC BY 4.0"
    copia = EO.leggi_copia(EO.cella(LON, LAT)[2])               # la copia su disco resta quella di OpenStreetMap
    assert copia["features"][0]["properties"].get("origine_altezza") != "ghsl"
