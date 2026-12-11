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


def _ali_a_capanna(X, Y, dsm, ali, gronda, pend):
    """Ogni ala (x0, y0, x1, y1, asse del colmo) col suo tetto a capanna; dove le ali si toccano vale la più alta."""
    t = math.tan(math.radians(pend))
    for x0, y0, x1, y1, asse in ali:
        m = _dentro(X, Y, box(X0 + x0, Y0 + y0, X0 + x1, Y0 + y1))
        d = np.minimum(Y - (Y0 + y0), Y0 + y1 - Y) if asse == "x" else np.minimum(X - (X0 + x0), X0 + x1 - X)
        dsm[m] = np.maximum(np.where(dsm[m] > TERRENO, dsm[m], 0), (TERRENO + gronda + t * d)[m])


def test_casa_a_elle_con_i_timpani(tmp_path):
    (X, Y), n = _griglia()
    dsm = np.full((n, n), TERRENO)
    _ali_a_capanna(X, Y, dsm, [(10, 10, 40, 20, "x"), (10, 20, 20, 40, "y")], 6, 30)
    elle = box(X0 + 10, Y0 + 10, X0 + 40, Y0 + 20).union(box(X0 + 10, Y0 + 20, X0 + 20, Y0 + 40))
    r = _forme(tmp_path, dsm, [_ed(1, elle)])[1]
    assert r["forma"] == "rettangoli"
    assert abs(r["pendenza"] - 30) < 4
    assert len(r["falde"]) >= 4


def test_casa_a_corte(tmp_path):
    import shapely
    (X, Y), n = _griglia()
    corte = box(X0 + 10, Y0 + 10, X0 + 40, Y0 + 40).difference(box(X0 + 18, Y0 + 18, X0 + 32, Y0 + 32))
    # a padiglione tutto attorno (falde verso la strada e verso il cortile)
    dsm = np.full((n, n), TERRENO)
    m = _dentro(X, Y, corte)
    d = shapely.distance(shapely.points(X[m], Y[m]), corte.boundary)
    dsm[m] = TERRENO + 7 + math.tan(math.radians(25)) * d
    r = _forme(tmp_path, dsm, [_ed(1, corte)])[1]
    assert r["forma"] == "padiglione_generale"
    # quattro ali a capanna con i timpani verso l'esterno
    dsm2 = np.full((n, n), TERRENO)
    _ali_a_capanna(X, Y, dsm2, [(10, 10, 40, 18, "x"), (10, 32, 40, 40, "x"), (10, 18, 18, 32, "y"), (32, 18, 40, 32, "y")], 7, 30)
    r2 = _forme(tmp_path / "..", dsm2, [_ed(2, corte)])[2]
    assert r2["forma"] in ("rettangoli", "padiglione_generale")
    assert abs(r2["pendenza"] - 30) < 6


def test_rettangoli_della_pianta():
    elle = box(0, 0, 30, 10).union(box(0, 10, 10, 30))
    parti = T.rettangoli(elle)
    assert len(parti) == 2 and abs(sum(p.area for p in parti) - elle.area) < 1
    assert T.rettangoli(box(0, 0, 20, 10)) is None                        # rettangolo: niente da scomporre
    assert len(T.rettangoli(box(0, 0, 30, 30).difference(box(8, 8, 22, 22)))) == 4


@pytest.mark.parametrize("onda,attesa", [
    (lambda t, P: t / P, "shed"),
    (lambda t, P: 1 - np.abs(2 * t / P - 1), "capanne_ripetute"),
    (lambda t, P: 1 - (2 * t / P - 1) ** 2, "botti_ripetute"),
])
def test_capannoni(tmp_path, onda, attesa):
    """(Paolo, 21:36) Capannone industriale rettangolare oltre 1.000 m²: shed, capanne ripetute, volte a botte."""
    (X, Y), n = _griglia()
    dsm = np.full((n, n), TERRENO)
    a = box(X0 + 10, Y0 + 20, X0 + 70, Y0 + 60)                        # 60 × 40 = 2.400 m²
    m = _dentro(X, Y, a)
    P = 12.0 if attesa != "botti_ripetute" else 20.0
    t = (X - (X0 + 10)) % P
    dsm[m] = (TERRENO + 7 + 2.5 * onda(t, P))[m]
    r = _forme(tmp_path, dsm, [_ed(1, a, uso="0801")])[1]
    assert r["forma"] == attesa, r.get("forma")
    assert len(r["falde"]) >= 4
    zs = [p[2] for f in r["falde"] for p in f["anello"]]
    assert 6.3 < min(zs) < 7.7 and 8.8 < max(zs) < 10.2


def test_botte_sola_e_capannone_piano(tmp_path):
    (X, Y), n = _griglia()
    dsm = np.full((n, n), TERRENO)
    a = box(X0 + 10, Y0 + 10, X0 + 70, Y0 + 40)                        # 60 × 30, una volta sul lato corto
    m = _dentro(X, Y, a)
    dsm[m] = (TERRENO + 6 + 4 * (1 - (2 * (Y - (Y0 + 10)) / 30 - 1) ** 2))[m]
    b = box(X0 + 10, Y0 + 60, X0 + 70, Y0 + 100)
    dsm[_dentro(X, Y, b)] = TERRENO + 8
    r = _forme(tmp_path, dsm, [_ed(1, a, uso="0801"), _ed(2, b, uso="0801")])
    assert r[1]["forma"] == "botte"
    assert r[2]["forma"] == "piano"
    # la stessa volta su un edificio non industriale non si cerca
    r3 = _forme(tmp_path / "..", dsm, [_ed(3, a, uso="0201")])[3]
    assert r3["forma"] not in ("botte", "botti_ripetute")



def test_isolato_con_molte_falde(tmp_path):
    """(11/12/2026) Isolato del centro storico: una sola sagoma DBSN a corte con case a capanna di gronde, pendenze e
    colmi diversi (salti piccoli, sotto `salto_pezzi`). Prima diventava «piano, forma non riconosciuta»; ora ogni pezzo
    ha falde (da una forma o lette dal rilievo) e nessuno resta piano."""
    (X, Y), n = _griglia()
    x0, y0 = X0 + 20, Y0 + 20
    isolato = box(x0, y0, x0 + 60, y0 + 40).difference(box(x0 + 12, y0 + 12, x0 + 48, y0 + 28))
    dsm = np.full((n, n), TERRENO)
    case = [  # (riquadro, gronda, pendenza, asse del colmo)
        (box(x0, y0, x0 + 14, y0 + 12), 8.0, 30, "x"), (box(x0 + 14, y0, x0 + 26, y0 + 12), 8.8, 20, "x"),
        (box(x0 + 26, y0, x0 + 44, y0 + 12), 7.6, 35, "x"), (box(x0 + 44, y0, x0 + 60, y0 + 12), 8.4, 25, "y"),
        (box(x0, y0 + 28, x0 + 22, y0 + 40), 8.3, 25, "x"), (box(x0 + 22, y0 + 28, x0 + 60, y0 + 40), 7.8, 32, "x"),
        (box(x0, y0 + 12, x0 + 12, y0 + 28), 8.1, 28, "y"), (box(x0 + 48, y0 + 12, x0 + 60, y0 + 28), 8.6, 22, "y")]
    for r, gr, pend, asse in case:
        m = _dentro(X, Y, r)
        bx0, by0, bx1, by1 = r.bounds
        dsm[m] = _capanna(X, Y, bx0, by0, bx1 - bx0, by1 - by0, gr, pend, asse)[m]
    r = _forme(tmp_path, dsm, [_ed(1, isolato)])[1]
    pezzi = r.get("pezzi", [r])
    assert all(p["forma"] != "piano" for p in pezzi), [p["forma"] for p in pezzi]
    falde = [f for p in pezzi for f in p.get("falde", [])]
    assert sum(1 for f in falde if f["pendenza"] > 15) >= 8


def test_falde_lette_dal_rilievo():
    """Due case a capanna di gronde e pendenze diverse nello stesso rettangolo: quattro falde, errore piccolo."""
    R = T.regole()
    xs, ys = np.meshgrid(np.arange(0.5, 30), np.arange(0.5, 12))
    x, y = xs.ravel(), ys.ravel()
    d = np.minimum(y, 12 - y)
    z = np.where(x < 14, 8 + math.tan(math.radians(35)) * d, 9 + math.tan(math.radians(20)) * d)
    m = T.falde_rilevate(x - 15, y - 6, z, box(-15, -6, 15, 6), 1.0, R)
    assert m is not None and m.nome == "falde_rilevate"
    inclinate = [f for f in m.falde if f.pendenza > 15]
    assert len(inclinate) == 4, [round(f.pendenza) for f in m.falde]
    assert m.rmse < 0.25
    # tetto piano: una sola regione quasi orizzontale
    m2 = T.falde_rilevate(x - 15, y - 6, np.full_like(x, 10.0), box(-15, -6, 15, 6), 1.0, R)
    assert m2 is not None and all(f.pendenza < 2 for f in m2.falde)


def test_falde_lette_dal_rilievo_col_rumore():
    """Con il rumore del LiDAR (0,12 m) le falde non si spezzano in tanti pezzetti: regioni sullo stesso piano unite."""
    R = T.regole()
    rng = np.random.default_rng(1)
    xs, ys = np.meshgrid(np.arange(0.5, 60), np.arange(0.5, 40))
    x, y = xs.ravel(), ys.ravel()
    d = np.minimum(y % 13, 13 - (y % 13))
    z = np.where(x < 25, 8 + math.tan(math.radians(35)) * d, 9 + math.tan(math.radians(20)) * d) + rng.normal(0, 0.12, x.shape)
    m = T.falde_rilevate(x - 30, y - 20, z, box(-30, -20, 30, 20), 1.0, R)
    assert m is not None and m.rmse < 0.2
    assert 12 <= len(m.falde) <= 20
