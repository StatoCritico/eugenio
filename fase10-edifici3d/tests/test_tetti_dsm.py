"""Forma dei tetti dal DSM (tetti_dsm.py, 10/12/2026) su rilievi sintetici."""
import math

import numpy as np
import pytest

rasterio = pytest.importorskip("rasterio")
from pyproj import Transformer  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import transform  # noqa: E402

from edifici3d import tetti_dsm as T  # noqa: E402

CRS = "EPSG:32633"
X0, Y0 = 500000.0, 4900000.0          # angolo in basso a sinistra del riquadro di 120 m
LATO = 120
TERRENO = 50.0
INDIETRO = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True).transform
AVANTI = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform


def _griglia(passo=1.0):
    n = int(LATO / passo)
    xs = X0 + (np.arange(n) + 0.5) * passo
    ys = Y0 + LATO - (np.arange(n) + 0.5) * passo
    return np.meshgrid(xs, ys), n


def _scrivi(tmp_path, dsm, passo=1.0):
    from rasterio.transform import from_origin
    n = dsm.shape[0]
    tr = from_origin(X0, Y0 + LATO, passo, passo)
    pd, pt = tmp_path / "dsm.tif", tmp_path / "dtm.tif"
    for p, v in ((pd, dsm), (pt, np.full_like(dsm, TERRENO))):
        with rasterio.open(p, "w", driver="GTiff", width=n, height=n, count=1, dtype="float32", crs=CRS, transform=tr,
                           nodata=-9999) as f:
            f.write(v.astype("float32"), 1)
    return pt, pd


def _ed(fid, poli_m, uso="0101"):
    return {"fid": fid, "geom": transform(INDIETRO, poli_m), "edi_uso": uso}


def _capanna(X, Y, x0, y0, lx, ly, gronda, pend, asse="x"):
    """Colmo lungo x (lato lungo lx) a metà di ly."""
    t = math.tan(math.radians(pend))
    d = np.minimum(Y - y0, y0 + ly - Y) if asse == "x" else np.minimum(X - x0, x0 + lx - X)
    return TERRENO + gronda + t * d


def _dentro(X, Y, poli):
    import shapely
    return shapely.contains_xy(poli, X, Y)


def _forme(tmp_path, dsm, eds, passo=1.0, tecnica=None):
    from edifici3d import dbsn
    pt, pd = _scrivi(tmp_path, dsm, passo)
    m = dbsn.misura(pt, pd, eds)
    return T.forme(pt, pd, eds, None, m, tecnica=tecnica, fonte="prova", anno=2020)


def test_capanna_e_piramide(tmp_path):
    (X, Y), n = _griglia()
    dsm = np.full((n, n), TERRENO)
    a = box(X0 + 10, Y0 + 10, X0 + 26, Y0 + 20)                        # 16 × 10, colmo lungo x
    b = box(X0 + 60, Y0 + 60, X0 + 72, Y0 + 72)                        # 12 × 12, piramide
    ma = _dentro(X, Y, a)
    dsm[ma] = _capanna(X, Y, X0 + 10, Y0 + 10, 16, 10, 6, 30)[ma]
    mb = _dentro(X, Y, b)
    t = math.tan(math.radians(25))
    d = np.minimum.reduce([X - (X0 + 60), X0 + 72 - X, Y - (Y0 + 60), Y0 + 72 - Y])
    dsm[mb] = (TERRENO + 6 + t * d)[mb]
    r = _forme(tmp_path, dsm, [_ed(1, a), _ed(2, b)])
    assert r[1]["forma"] == "capanna"
    assert abs(r[1]["pendenza"] - 30) < 3
    assert abs(r[1]["gronda"] - 6) < 0.8 and abs(r[1]["colmo"] - (6 + 5 * math.tan(math.radians(30)))) < 0.8
    assert r[2]["forma"] == "piramide"
    # falde come anelli 3D in lon/lat con z sopra la quota al piede
    f = r[1]["falde"][0]["anello"]
    assert len(f[0]) == 3 and 10 < f[0][0] < 20 and 40 < f[0][1] < 50 and 4 < f[0][2] < 12


def test_piano_con_uta_e_residenziale_senza(tmp_path):
    (X, Y), n = _griglia()
    dsm = np.full((n, n), TERRENO)
    a = box(X0 + 10, Y0 + 10, X0 + 40, Y0 + 30)
    dsm[_dentro(X, Y, a)] = TERRENO + 12
    for u in (box(X0 + 14, Y0 + 14, X0 + 20, Y0 + 18), box(X0 + 28, Y0 + 20, X0 + 34, Y0 + 26)):
        dsm[_dentro(X, Y, u)] = TERRENO + 14.5
    ospedale = _forme(tmp_path, dsm, [_ed(1, a, uso="0302")])[1]
    assert ospedale["forma"] == "piano"
    assert abs(ospedale["gronda"] - 12) < 0.3
    assert len(ospedale["volumi"]) == 2
    assert all(abs(v["alto"] - 14.5) < 0.3 for v in ospedale["volumi"])
    casa = _forme(tmp_path, dsm, [_ed(1, a, uso="0101")])[1]
    assert casa["forma"] == "piano" and "volumi" not in casa


def test_albero_sul_tetto_non_e_un_volume(tmp_path):
    (X, Y), n = _griglia()
    rng = np.random.default_rng(1)
    dsm = np.full((n, n), TERRENO)
    a = box(X0 + 10, Y0 + 10, X0 + 40, Y0 + 40)
    dsm[_dentro(X, Y, a)] = TERRENO + 9
    r2 = (X - (X0 + 25)) ** 2 + (Y - (Y0 + 25)) ** 2
    chioma = r2 < 16
    dsm[chioma] = (TERRENO + 9 + 4 * np.sqrt(1 - r2 / 16) + rng.normal(0, 1.2, r2.shape))[chioma]
    r = _forme(tmp_path, dsm, [_ed(1, a, uso="0302")])[1]
    assert r["forma"] == "piano"
    assert "volumi" not in r


def test_veranda_appoggiata_separata_e_nella_stessa_sagoma(tmp_path):
    (X, Y), n = _griglia()
    dsm = np.full((n, n), TERRENO)
    casa = box(X0 + 10, Y0 + 10, X0 + 22, Y0 + 22)
    dsm[_dentro(X, Y, casa)] = TERRENO + 8
    veranda = box(X0 + 22, Y0 + 10, X0 + 27, Y0 + 22)                  # sale verso ovest, contro la casa
    mv = _dentro(X, Y, veranda)
    dsm[mv] = (TERRENO + 3 + 0.35 * (X0 + 27 - X))[mv]
    r = _forme(tmp_path, dsm, [_ed(1, casa), _ed(2, veranda)])
    assert r[2]["forma"] == "una_falda_appoggiata"
    assert r[2]["appoggio"]["vicino"] == "edificio vicino"
    assert abs(r[2]["appoggio"]["lato"] - 270) < 20                      # lato alto a ovest
    # la stessa cosa in una sagoma sola: due pezzi
    unica = casa.union(veranda)
    u = _forme(tmp_path / "..", dsm, [_ed(3, unica)])[3]
    assert u["forma"] == "composto"
    forme = sorted(p["forma"] for p in u["pezzi"])
    assert forme == ["piano", "una_falda_appoggiata"]
    assert abs(sum(Polygon(transform(AVANTI, Polygon(p["anello"]))).area for p in u["pezzi"]) - unica.area) < 0.05 * unica.area


def test_pianta_a_elle(tmp_path):
    (X, Y), n = _griglia()
    elle = Polygon([(X0 + 10, Y0 + 10), (X0 + 40, Y0 + 10), (X0 + 40, Y0 + 20), (X0 + 20, Y0 + 20), (X0 + 20, Y0 + 40),
                    (X0 + 10, Y0 + 40)])
    dsm = np.full((n, n), TERRENO)
    m = _dentro(X, Y, elle)
    import shapely
    d = shapely.distance(shapely.points(X[m], Y[m]), elle.exterior)
    dsm[m] = TERRENO + 6 + math.tan(math.radians(28)) * d
    r = _forme(tmp_path, dsm, [_ed(1, elle)])[1]
    assert r["forma"] == "padiglione_generale"
    assert abs(r["pendenza"] - 28) < 4


def test_iride_rumore_e_tetto_storto_piano(tmp_path):
    (X, Y), n = _griglia()
    rng = np.random.default_rng(3)
    dsm = np.full((n, n), TERRENO)
    a = box(X0 + 10, Y0 + 10, X0 + 30, Y0 + 22)
    ma = _dentro(X, Y, a)
    dsm[ma] = _capanna(X, Y, X0 + 10, Y0 + 10, 20, 12, 7, 32)[ma]
    dsm = dsm + rng.normal(0, 0.4, dsm.shape)
    r = _forme(tmp_path, dsm, [_ed(1, a)], tecnica="fotogrammetria")[1]
    assert r["forma"] == "capanna"
    # un tetto «a caso» (blocchi di quote diverse dentro la sagoma, nessun salto grande) non diventa a falde
    dsm2 = np.full((n, n), TERRENO)
    b = box(X0 + 50, Y0 + 50, X0 + 75, Y0 + 70)
    mb = _dentro(X, Y, b)
    dsm2[mb] = (TERRENO + 10 + 1.5 * np.sign(np.sin(X / 2.3) * np.cos(Y / 1.7)))[mb]
    r2 = _forme(tmp_path / "..", dsm2, [_ed(2, b, uso="0302")])[2]
    assert r2["forma"] in ("piano", "composto")
    assert all(p["forma"] == "piano" for p in r2.get("pezzi", [r2]))


def test_raster_in_gradi(tmp_path):
    """PST: raster in EPSG:4326 ricampionato in UTM."""
    from rasterio.transform import from_origin
    lon0, lat0 = 12.5, 44.0
    k = 1 / 111320 / math.cos(math.radians(lat0)); kl = 1 / 110574
    n = 200
    lons = lon0 + (np.arange(n) + 0.5) * k
    lats = lat0 + n * kl - (np.arange(n) + 0.5) * kl
    LO, LA = np.meshgrid(lons, lats)
    a = box(lon0 + 50 * k, lat0 + 50 * kl, lon0 + 66 * k, lat0 + 60 * kl)
    import shapely
    m = shapely.contains_xy(a, LO, LA)
    d = np.minimum(LA - (lat0 + 50 * kl), lat0 + 60 * kl - LA) / kl
    dsm = np.full((n, n), TERRENO)
    dsm[m] = (TERRENO + 6 + math.tan(math.radians(30)) * d)[m]
    tr = from_origin(lon0, lat0 + n * kl, k, kl)
    pd, pt = tmp_path / "dsm.tif", tmp_path / "dtm.tif"
    for p, v in ((pd, dsm), (pt, np.full_like(dsm, TERRENO))):
        with rasterio.open(p, "w", driver="GTiff", width=n, height=n, count=1, dtype="float32", crs="EPSG:4326",
                           transform=tr, nodata=-9999) as f:
            f.write(v.astype("float32"), 1)
    r = T.forme(pt, pd, [{"fid": 1, "geom": a, "edi_uso": "0101"}], None, {}, fonte="pst", anno=2010)[1]
    assert r["forma"] == "capanna" and abs(r["pendenza"] - 30) < 4
