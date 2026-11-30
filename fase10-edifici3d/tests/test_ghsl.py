"""Altezze GHSL GHS-BUILT-H al posto dei 9 m fissi (30/11/2026, tappa 4, edifici3d/ghsl.py), senza rete: tessera
sintetica nella griglia Mollweide del JRC → COG ritagliato (un byte, mezzi metri), campionamento una volta per sagoma
(pixel del centro, media dei 3 × 3 se il centro è vuoto, 2–80 m), colonna `h_ghsl` aggiunta a un GeoPackage DBSN già
fatto, comando `dbsn-ghsl tutte`, altezze al volo dei corpi «fissa». La prova con le tessere vere sull'Italia (4 tessere,
87 MB di zip → COG di 6,3 MB, Milano 26 m, Roma Prati 11,5 m, Bari 23,5 m) è nel README della fase 10.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
rasterio = pytest.importorskip("rasterio")
pytest.importorskip("shapely")
from pyproj import Transformer  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from shapely.geometry import box  # noqa: E402

from edifici3d import dbsn as DB, ghsl as GH  # noqa: E402

LON, LAT = 16.5945, 38.9055            # Catanzaro
A_MOLL = Transformer.from_crs("EPSG:4326", GH.CRS, always_xy=True)
A_WGS = Transformer.from_crs(GH.CRS, "EPSG:4326", always_xy=True)


def tessera_sintetica(cartella: Path, valori: dict | None = None, base: float = 12.3) -> tuple[Path, tuple]:
    """GeoTIFF float32 40 × 40 px (100 m, nodata −1) nella griglia del JRC attorno a Catanzaro. Colonne 25–39 senza edifici
    (0), riga 0 nodata; `valori` {(riga, colonna): altezza}. Restituisce il file e l'origine (x0, y0) della tessera."""
    x, y = A_MOLL.transform(LON, LAT)
    x0 = GH.ORIGINE[0] + np.floor((x - GH.ORIGINE[0]) / 100) * 100 - 2000
    y0 = GH.ORIGINE[1] - np.floor((GH.ORIGINE[1] - y) / 100) * 100 + 2000
    a = np.full((40, 40), base, dtype="float32")
    a[:, 25:] = 0
    a[0, :] = -1
    for (r, c), v in (valori or {}).items():
        a[r, c] = v
    f = cartella / "tessera.tif"
    with rasterio.open(f, "w", driver="GTiff", width=40, height=40, count=1, dtype="float32", crs=GH.CRS,
                       transform=from_origin(x0, y0, 100, 100), nodata=-1) as d:
        d.write(a, 1)
    return f, (x0, y0)


def lonlat(origine, riga, col):
    """Centro del pixel (riga, colonna) della tessera sintetica in lon/lat."""
    return A_WGS.transform(origine[0] + (col + 0.5) * 100, origine[1] - (riga + 0.5) * 100)


@pytest.fixture()
def raster(tmp_path):
    t, o = tessera_sintetica(tmp_path, {(10, 10): 95.0, (12, 12): 1.0, (20, 24): 30.0})
    esito = GH.ritaglia([t], tmp_path / "ghsl" / "italia.tif", riquadro=(LON - 0.03, LAT - 0.03, LON + 0.03, LAT + 0.03))
    return tmp_path / "ghsl" / "italia.tif", o, esito


def test_tessere_italia():
    assert GH.tessere_per() == ["R4_C19", "R4_C20", "R5_C19", "R5_C20"]
    assert GH.tessere_per((16.5, 38.8, 16.7, 39.0)) == ["R5_C20"]


def test_ritaglio_cog(raster):
    f, _, esito = raster
    assert esito["mb"] < 1 and esito["con_edifici"] > 0 and esito["versione"].startswith("GHS-BUILT-H R2023A")
    with rasterio.open(f) as r:
        assert r.dtypes == ("uint8",) and r.nodata == 0 and r.scales == (0.5,) and r.crs.to_string() == GH.CRS
        assert r.profile["compress"].lower() == "zstd" and r.profile["tiled"]
        assert r.tags()["licenza"] == "CC BY 4.0" and "Joint Research Centre" in r.tags()["attribuzione"]
        assert r.transform.a == 100 and (r.transform.c - GH.ORIGINE[0]) % 100 == 0     # stessa griglia del JRC
    assert not list(f.parent.glob("ghsl_*")) and not f.with_name(f.name + ".nuovo").exists()   # temporanei cancellati


def test_campionamento(raster):
    f, o, _ = raster
    punti = {"pieno": (20, 5), "alto": (10, 10), "basso": (12, 12), "bordo": (20, 25), "lontano": (20, 35),
             "nodata": (0, 5), "fuori": None}
    lo, la = [], []
    for k, rc in punti.items():
        p = lonlat(o, *rc) if rc else (LON + 1, LAT + 1)
        lo.append(p[0]); la.append(p[1])
    with GH.Campionatore(f) as cam:
        v = dict(zip(punti, cam.valori(np.array(lo), np.array(la))))
    assert v["pieno"] == 12.5                                  # 12,3 m → mezzo metro più vicino
    assert np.isnan(v["alto"]) and np.isnan(v["basso"])        # fuori 2–80 m → nessun valore (→ 9 m)
    # centro senza edifici al bordo dell'isolato: media dei pixel con edifici dei 3 × 3 (12,5 12,5 30)
    assert v["bordo"] == pytest.approx((12.5 + 12.5 + 30) / 3)
    assert np.isnan(v["lontano"]) and np.isnan(v["fuori"])
    assert v["nodata"] == 12.5                                 # riga 0 nodata: media dei vicini con edifici


def _gpkg(cartella: Path, o) -> Path:
    righe = []
    for k, (r, c) in enumerate([(20, 5), (21, 6), (20, 35), (10, 10)]):
        x, y = lonlat(o, r, c)
        righe.append({"geom": box(x - 0.0001, y - 0.0001, x + 0.0001, y + 0.0001), "edi_uso": "01", "edi_ty": "01",
                      "fonte_dbsn": "04", "area": 300.0, "quota_dbsn": None})
    f = cartella / "CZ.gpkg"
    DB.scrivi_gpkg(f, righe, {"sigla": "CZ", "regione": "calabria", "data_dbsn": DB.DATA_DBSN})
    return f


def test_colonna_in_geopackage_gia_fatto(raster, tmp_path):
    f_r, o, _ = raster
    g = _gpkg(tmp_path, o)
    celle = sorted({DB.nome_cella(*lonlat(o, 20, 5)), DB.nome_cella(*lonlat(o, 20, 35)), DB.nome_cella(*lonlat(o, 10, 10))})
    assert "h_ghsl" not in DB.sagome(g, celle)[0]                        # file di prima: la colonna non c'è
    e = GH.campiona_gpkg(g, f_r)
    assert e["edifici"] == 4 and e["con_valore"] == 2
    con = sqlite3.connect(g)
    assert "h_ghsl" in {r[1] for r in con.execute("PRAGMA table_info(edifici)")}
    assert [r[0] for r in con.execute("SELECT h_ghsl FROM edifici ORDER BY fid")] == [12.5, 12.5, None, None]
    info = json.loads(con.execute("SELECT valore FROM info WHERE chiave = 'ghsl'").fetchone()[0])
    con.close()
    assert info["con_valore"] == 2 and info["licenza"] == "CC BY 4.0"
    assert GH.campiona_gpkg(g, f_r)["con_valore"] == 2                     # di nuovo: stessa colonna, nessun errore
    eds = {e["fid"]: e for e in DB.sagome(g, celle)}
    assert eds[1]["h_ghsl"] == 12.5 and eds[3]["h_ghsl"] is None


def test_comando_dbsn_ghsl(raster, tmp_path, capsys):
    from edifici3d.__main__ import main
    f_r, o, _ = raster
    _gpkg(tmp_path, o)
    assert main(["dbsn-ghsl", "tutte", "--uscita", str(tmp_path), "--raster", str(f_r)]) == 0
    riga = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert riga["sigla"] == "CZ" and riga["con_valore"] == 2
    assert main(["dbsn-ghsl", "--regioni", "calabria", "--uscita", str(tmp_path), "--raster", str(tmp_path / "manca.tif")]) == 1


def test_altezze_al_volo(raster):
    f_r, o, _ = raster
    x, y = lonlat(o, 20, 5)
    sq = {"type": "Polygon", "coordinates": [[[x, y], [x + 1e-4, y], [x + 1e-4, y + 1e-4], [x, y + 1e-4], [x, y]]]}
    fs = [{"geometry": sq, "properties": {"origine_altezza": "fissa", "gronda": 9.0, "colmo": 11, "licenza": "ODbL 1.0"}},
          {"geometry": sq, "properties": {"origine_altezza": "fissa", "gronda": 9.0, "_h_ghsl": 21.0}},     # dal GeoPackage
          {"geometry": sq, "properties": {"origine_altezza": "fissa", "gronda": 9.0, "_h_ghsl": None}},     # campionato, vuoto
          {"geometry": sq, "properties": {"origine_altezza": "lidar_vicini", "gronda": 7.0, "_h_ghsl": 21.0}}]
    with GH.Campionatore(f_r) as cam:
        assert GH.altezze_da_ghsl(fs, cam) == 2
    p = [f["properties"] for f in fs]
    assert p[0]["origine_altezza"] == "ghsl" and p[0]["gronda"] == 12.5 and "colmo" not in p[0] and p[0]["qualita"] == "stima"
    assert p[0]["fonte_altezza"].startswith(GH.NOTA) and p[0]["licenza"] == "ODbL 1.0; altezza CC BY 4.0"
    assert p[1]["origine_altezza"] == "ghsl" and p[1]["gronda"] == 21.0 and p[1]["piani"] == 7
    assert p[2]["origine_altezza"] == "fissa" and p[2]["gronda"] == 9.0                 # niente GHSL: restano i 9 m
    assert p[3]["origine_altezza"] == "lidar_vicini" and p[3]["gronda"] == 7.0          # i vicini vengono prima
    assert all("_h_ghsl" not in x for x in p)
    fs2 = [{"geometry": sq, "properties": {"origine_altezza": "fissa", "gronda": 9.0}}]
    assert GH.altezze_da_ghsl(fs2, None) == 0 and fs2[0]["properties"]["origine_altezza"] == "fissa"   # nessun raster
