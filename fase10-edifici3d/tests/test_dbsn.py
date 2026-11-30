"""DBSN dell'IGM in GeoPackage e LiDAR PST sul momento (30/11/2026, edifici3d/dbsn.py), senza rete: GeoPackage scritto e
riletto (anche da GDAL, se c'è), celle della griglia del PST, altezze da DTM e DSM sintetici, scaricamento dal servizio
del MASE simulato (richiesta, notifica SSE, file), raster cancellati dopo il calcolo. La prova dal vivo (Rimini,
riquadro D44051256_0101, 1.812 sagome, 435 altezze, volo 2008, 35 s) è in AGGIORNAMENTO_2026-11-30.md.
"""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("shapely")
from shapely.geometry import box  # noqa: E402

from edifici3d import dbsn as DB  # noqa: E402

LON, LAT = 16.5945, 38.9055            # Catanzaro (cella 1659_3890)


def _quadrato(dx_m, dy_m, lato_m=20.0, lon=LON, lat=LAT):
    kx, ky = 111320 * np.cos(np.radians(lat)), 110574
    x, y = lon + dx_m / kx, lat + dy_m / ky
    return box(x, y, x + lato_m / kx, y + lato_m / ky)


def _gpkg(tmp_path, n=4):
    righe = [{"geom": _quadrato(40 * k, 0), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 400.0,
              "quota_dbsn": 300.0 + k if k else None} for k in range(n)]
    f = tmp_path / "CZ.gpkg"
    info = DB.scrivi_gpkg(f, righe, {"sigla": "CZ", "regione": "calabria", "data_dbsn": DB.DATA_DBSN})
    DB.scrivi_indice(tmp_path)
    return f, info


def test_celle_e_anni():
    assert DB.nome_cella(12.565, 44.058) == "1256_4405"           # griglia del PST: riquadro D44051256 (12,56–12,57 E)
    assert DB.centro_cella("1256_4405") == pytest.approx((12.565, 44.055))
    assert DB.anno_volo("080213 - 080610") == 2008 and DB.anno_volo(" ") is None
    assert set(DB.celle_attorno(12.565, 44.055, 400)) >= {"1256_4405"} and len(DB.celle_attorno(12.565, 44.055, 400)) <= 9
    assert DB.regione_di("CZ") == "calabria" and DB.regione_di("RN") is None


def test_gpkg_scritto_e_riletto(tmp_path):
    f, info = _gpkg(tmp_path)
    assert info["edifici"] == 4 and info["riquadro"][0] == pytest.approx(LON, abs=1e-6)
    con = sqlite3.connect(f)
    assert con.execute("PRAGMA application_id").fetchone()[0] == 1196444487
    assert con.execute("SELECT table_name, data_type, srs_id FROM gpkg_contents").fetchall() == [("edifici", "features", 4326)]
    con.close()
    eds = DB.sagome(f, [DB.nome_cella(LON + 0.0001, LAT + 0.0001)])
    assert len(eds) == 4 and eds[0]["geom"].equals_exact(_quadrato(0, 0), 1e-9) and eds[0]["edi_uso"] == "01"
    assert eds[1]["quota_dbsn"] == 301.0 and eds[0]["quota_dbsn"] is None
    # riquadro: solo le sagome dentro
    assert len(DB.sagome(f, [eds[0]["cella"]], (LON - 0.001, LAT - 0.001, LON + 0.0003, LAT + 0.001))) == 1
    v = DB.archivi(tmp_path)
    assert [x["sigla"] for x in v] == ["CZ"] and v[0]["edifici"] == 4 and v[0]["file"] == f
    pyogrio = pytest.importorskip("pyogrio")
    assert pyogrio.read_info(f, layer="edifici")["features"] == 4      # GeoPackage valido anche per GDAL


def _raster(path, valori, lon0, lat0):
    import rasterio
    from rasterio.transform import from_origin
    with rasterio.open(path, "w", driver="GTiff", width=1000, height=1000, count=1, dtype="float32", crs="EPSG:4326",
                       transform=from_origin(lon0, lat0 + 0.01, 1e-5, 1e-5), nodata=-9999) as d:
        d.write(valori.astype("float32"), 1)


def test_misura_altezze(tmp_path):
    pytest.importorskip("rasterio")
    f, _ = _gpkg(tmp_path)
    eds = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    lon0, lat0 = 16.59, 38.90
    dtm = np.full((1000, 1000), 250.0)
    dsm = dtm.copy()
    from rasterio.transform import rowcol, from_origin
    tr = from_origin(lon0, lat0 + 0.01, 1e-5, 1e-5)
    for k, h in [(0, 12.0), (1, 1.0), (2, 9.0)]:          # 1: troppo basso (edificio dopo il volo); 3: senza DSM
        x0, y0, x1, y1 = eds[k]["geom"].bounds
        r0, c0 = rowcol(tr, x0, y1); r1, c1 = rowcol(tr, x1, y0)
        dsm[r0:r1, c0:c1] = 250.0 + h
    x0, y0, x1, y1 = eds[3]["geom"].bounds
    r0, c0 = rowcol(tr, x0, y1); r1, c1 = rowcol(tr, x1, y0)
    dsm[r0:r1, c0:c1] = -9999
    _raster(tmp_path / "dtm.tif", dtm, lon0, lat0)
    _raster(tmp_path / "dsm.tif", dsm, lon0, lat0)
    m = DB.misura(tmp_path / "dtm.tif", tmp_path / "dsm.tif", eds)
    assert m[eds[0]["fid"]]["h"] == 12.0 and m[eds[0]["fid"]]["quota"] == 250.0 and m[eds[0]["fid"]]["pixel"] > 100
    assert m[eds[1]["fid"]]["h"] is None and m[eds[2]["fid"]]["h"] == 9.0
    assert eds[3]["fid"] not in m                           # nessun pixel valido


def _zip_tif(tmp_path, nome, valori):
    _raster(tmp_path / nome, valori, 16.59, 38.90)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.write(tmp_path / nome, nome)
        z.writestr("quadro_unione/quadro.shp", b"x")
        z.writestr("../fuori.tif", b"no")                   # nomi pericolosi ignorati
    (tmp_path / nome).unlink()
    return b.getvalue()


def test_calcola_cella_dal_servizio_simulato(tmp_path):
    pytest.importorskip("rasterio")
    httpx = pytest.importorskip("httpx")
    f, _ = _gpkg(tmp_path)
    eds = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    dtm = np.full((1000, 1000), 250.0)
    dsm = dtm.copy()
    from rasterio.transform import rowcol, from_origin
    tr = from_origin(16.59, 38.91, 1e-5, 1e-5)
    for e in eds:
        x0, y0, x1, y1 = e["geom"].bounds
        r0, c0 = rowcol(tr, x0, y1); r1, c1 = rowcol(tr, x1, y0)
        dsm[r0:r1, c0:c1] = 265.0
    zips = {"dtm_1x1": _zip_tif(tmp_path, "calabria_204_D38901659_0101_DTM.tiff", dtm),
            "dsm_first_1x1": _zip_tif(tmp_path, "calabria_204_D38901659_0101_DSMFirst.tiff", dsm)}
    visti = []

    def gestisci(req: httpx.Request):
        visti.append(f"{req.method} {req.url.path}")
        if req.url.path.endswith("/FeatureServer/2/query"):
            return httpx.Response(200, json={"features": [{"attributes": {"fid": 9, "tavola": "D38901659_0101", "regione": "Calabria",
                                                                            "contratto": "204", "data": "120705"}}]})
        if req.method == "POST" and req.url.path.endswith("/downloads"):
            layer = json.loads(req.content)["layer"]
            return httpx.Response(202, json={"idSessione": layer, "reason": "OK", "numberOfUrl": 1})
        if req.url.path.endswith("/events"):
            sid = req.url.path.split("/")[-2]
            corpo = ("event: notification\ndata: " + json.dumps({"idSessione": sid, "url": f"http://mase-api-gateway.priv/api/v1/downloads/{sid}/file/1",
                                                                  "reason": "METADATA_WARNING"}) + "\n\nevent: end\ndata: \n\n")
            return httpx.Response(200, text=corpo, headers={"content-type": "text/event-stream"})
        if "/file/" in req.url.path:
            assert req.url.host == "sim.mase.gov.it" and req.url.path.startswith("/core/api/esri/api/v1/downloads/")
            return httpx.Response(200, content=zips[req.url.path.split("/")[-3]])
        if req.url.path.endswith("/ack"):
            return httpx.Response(200)
        return httpx.Response(404)
    cl = httpx.Client(transport=httpx.MockTransport(gestisci))
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    r = DB.calcola_cella(f, DB.nome_cella(LON, LAT), tmp, cl)
    assert r["stato"] == "fatto" and r["anno"] == 2012 and r["con_altezza"] == 4 and r["tavola"] == "D38901659_0101"
    assert not list(tmp.iterdir())                           # raster cancellati
    eds = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    assert all(e["h_lidar"] == 15.0 and e["quota_lidar"] == 250.0 and e["anno_volo"] == 2012 for e in eds)
    p = DB.proprieta_altezza(eds[0])
    assert p["origine_altezza"] == "pst_lidar" and "volo 2012" in p["fonte_altezza"] and p["quota_terreno"] == 250.0
    assert DB.stato_celle(f, [DB.nome_cella(LON, LAT)])[DB.nome_cella(LON, LAT)]["stato"] == "fatto"
    assert sum(1 for v in visti if v.endswith("/ack")) == 2


def test_cella_senza_lidar(tmp_path):
    httpx = pytest.importorskip("httpx")
    f, _ = _gpkg(tmp_path)
    cl = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"features": []})))
    r = DB.calcola_cella(f, DB.nome_cella(LON, LAT), tmp_path, cl)
    assert r["stato"] == "non_disponibile" and r["edifici"] == 4


def test_url_pubblico():
    assert DB.url_pubblico("http://mase-api-gateway.apps.dxap-prod.ocp.mase.priv/api/v1/downloads/ab/file/7") == \
        "https://sim.mase.gov.it/core/api/esri/api/v1/downloads/ab/file/7"
    u = "https://sim.mase.gov.it/core/api/esri/api/v1/downloads/ab/file/7"
    assert DB.url_pubblico(u) == u


def test_vicini_lidar():
    fs = []
    for k in range(4):
        g = _quadrato(30 * k, 0)
        p = {"origine_altezza": "pst_lidar", "gronda": 10.0 + k} if k < 3 else {"origine_altezza": "fissa", "gronda": 9.0}
        fs.append({"geometry": g.__geo_interface__, "properties": p})
    assert DB.altezze_da_vicini_lidar(fs) == 1
    assert fs[3]["properties"]["origine_altezza"] == "lidar_vicini" and fs[3]["properties"]["gronda"] == 11.0


def test_righe_dal_geodatabase_senza_geopandas(tmp_path, monkeypatch):
    """30/11/2026: sul server l'immagine della fase 10 non ha geopandas («geopandas is required to use
    pyogrio.read_dataframe()»): `righe_gdb` legge con `pyogrio.raw` e non deve importare geopandas né pyarrow."""
    pyogrio = pytest.importorskip("pyogrio")
    import builtins
    import shapely
    from pyogrio.raw import write
    g = [shapely.to_wkb(shapely.Polygon([(7400000, 4310000, 250), (7400020, 4310000, 250), (7400020, 4310020, 250), (7400000, 4310020, 250)])),
         shapely.to_wkb(shapely.Polygon([(7400100, 4310000, 0), (7400101, 4310000, 0), (7400101, 4310001, 0)]))]          # sotto 4 m²: scartata
    f = tmp_path / "Prova_dbsn.gdb"
    write(f, np.array(g, dtype=object), [np.array(["01", "08"], dtype=object), np.array(["01", "01"], dtype=object),
                                         np.array(["04", "02"], dtype=object)],
          fields=["edifc_uso", "edifc_ty", "meta_ist"], layer="edifc", driver="OpenFileGDB", crs="EPSG:7794",
          geometry_type="Polygon Z")
    vero = builtins.__import__

    def senza(nome, *a, **k):
        if nome.split(".")[0] in ("geopandas", "pyarrow"):
            raise ImportError(nome)
        return vero(nome, *a, **k)
    monkeypatch.setattr(builtins, "__import__", senza)
    righe = list(DB.righe_gdb(f))
    assert len(righe) == 1 and righe[0]["edi_uso"] == "01" and righe[0]["fonte_dbsn"] == "04" and righe[0]["quota_dbsn"] == 250.0
    assert righe[0]["area"] == 400.0 and 16 < righe[0]["geom"].centroid.x < 17 and 38 < righe[0]["geom"].centroid.y < 39.5
