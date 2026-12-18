"""Prove della fase 19 (agente B): DTM sintetici costruiti al momento, nessun servizio esterno."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

RADICE = Path(__file__).resolve().parents[1]
if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))


@pytest.fixture(autouse=True)
def _cache_c(tmp_path_factory, monkeypatch):
    # la libreria C compilata va in una cartella delle prove, mai nella home
    monkeypatch.setenv("IDRO_CACHE", str(tmp_path_factory.getbasetemp() / "cache_c"))


# griglia sintetica: 10 m, 160 righe × 300 colonne, in EPSG:3035 vicino a Bologna
PASSO = 10.0
NR, NC = 160, 300
X0, Y0 = 4_430_000.0, 2_380_000.0          # angolo in alto a sinistra
R0 = 80                                     # riga dell'asta principale (scorre verso est)
C1, C2 = 100, 150                           # colonne delle confluenze dei due affluenti (da nord e da sud)
CG = 200                                    # colonna del gradino di 4 m
CU = 40                                     # colonne < CU: bacino a monte simulato
CPONTE = 285                                # colonna del rilevato di 3 m (ponte) sull'asta principale


def quota_asta(c):
    """Quota analitica dell'asta principale al centro della colonna c (prima del ponte)."""
    c = np.asarray(c, dtype=float)
    return 200.0 - 0.2 * c - np.where(c >= CG, 4.0, 0.0)


def dtm_sintetico(ponte: bool = True) -> np.ndarray:
    r, c = np.indices((NR, NC)).astype(float)
    z_main = quota_asta(c) + 0.8 * np.abs(r - R0)
    z1 = np.where(r < R0, quota_asta(C1) + 0.3 * (R0 - r) + 0.8 * np.abs(c - C1), np.inf)
    z2 = np.where(r > R0, quota_asta(C2) + 0.3 * (r - R0) + 0.8 * np.abs(c - C2), np.inf)
    z = np.minimum(z_main, np.minimum(z1, z2)).astype(np.float32)
    if ponte:
        z[R0 - 3:R0 + 4, CPONTE] += 3.0
    return z


def trasformazione():
    from rasterio.transform import from_origin
    return from_origin(X0, Y0, PASSO, PASSO)


def poligono_colonne(c_da, c_a):
    """Poligono EPSG:4326 delle colonne [c_da, c_a) della griglia."""
    import shapely
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    xa, xb = X0 + c_da * PASSO, X0 + c_a * PASSO
    ya, yb = Y0 - NR * PASSO, Y0
    g = shapely.box(xa, ya, xb, yb).segmentize(50)
    return shapely.transform(g, lambda co: np.column_stack(t.transform(co[:, 0], co[:, 1])))


@pytest.fixture
def dtm_tif(tmp_path):
    import rasterio
    f = tmp_path / "dtm.tif"
    z = dtm_sintetico()
    with rasterio.open(f, "w", driver="GTiff", width=NC, height=NR, count=1, dtype="float32", crs="EPSG:3035",
                       transform=trasformazione(), nodata=-9999.0) as ds:
        ds.write(z, 1)
    return f


@pytest.fixture
def bacini_geojson(tmp_path):
    """HydroBASINS simulato: U (a monte, 50 km² dichiarati) che scarica in B (la valle con gli affluenti)."""
    import json
    import shapely
    u = poligono_colonne(-5, CU)
    b = poligono_colonne(CU, NC + 5)
    fs = [{"type": "Feature", "geometry": shapely.geometry.mapping(u),
           "properties": {"HYBAS_ID": 2080000001, "NEXT_DOWN": 2080000002, "SUB_AREA": 50.0, "UP_AREA": 50.0}},
          {"type": "Feature", "geometry": shapely.geometry.mapping(b),
           "properties": {"HYBAS_ID": 2080000002, "NEXT_DOWN": 0, "SUB_AREA": 4.2, "UP_AREA": 54.2}}]
    f = tmp_path / "hybas_prova.geojson"
    f.write_text(json.dumps({"type": "FeatureCollection", "features": fs}), encoding="utf-8")
    return f
