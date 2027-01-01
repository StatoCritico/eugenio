"""Falde principali stimate da ortofoto e LiDAR (tetti_stimati.py, 31/12/2026) su casi sintetici."""
import math

import numpy as np
import pytest

pytest.importorskip("rasterio")
from shapely.geometry import box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from edifici3d import tetti_ortofoto as O  # noqa: E402
from edifici3d import tetti_stimati as S  # noqa: E402

SOLE = {"gx": 0.4, "gy": -0.6, "azimut": 146, "tetti": 50, "valido": True}
R = {**O.regole()["stimati"], "attiva": True}
IND = {"materiale": "tegole_coppi", "falde_probabili": True}
PIANO = {"forma": "piano", "motivo": "forma non riconosciuta", "gronda": 9.0, "colmo": 9.0, "falde": []}


def _due_case(rumore=0.25, seme=1):
    """Isolato 24 × 12 m: casa ovest con colmo nord-sud (falde a ovest e a est), casa est con colmo est-ovest."""
    rng = np.random.default_rng(seme)
    t = math.tan(math.radians(20))

    def quota(x, y):
        a = 60 + t * (6 - np.abs(x - 6))
        b = 61 + t * (6 - np.abs(y - 6))
        return np.where(x < 12, a, b)

    def verso(x, y):
        az = np.where(x < 12, np.where(x < 6, 270, 90), np.where(y < 6, 180, 0))
        return np.sin(np.radians(az)), np.cos(np.radians(az))
    X, Y = np.meshgrid(np.arange(0.5, 24), np.arange(0.5, 12))
    X, Y = X.ravel(), Y.ravel()
    Z = quota(X, Y) + rng.normal(0, rumore, X.shape)
    p = 0.2
    fx, fy = np.meshgrid(-5 + (np.arange(170) + 0.5) * p, 17 - (np.arange(110) + 0.5) * p)
    dx, dy = verso(fx, fy)
    luce = 1 + t * (SOLE["gx"] * dx + SOLE["gy"] * dy)
    rgb = np.array([190, 130, 100]) / 255
    rgb = 255 * np.clip((rgb ** 2.2 * luce[..., None]) ** (1 / 2.2) + rng.normal(0, 0.02, (*luce.shape, 1)), 0, 1)
    return box(0, 0, 24, 12), X, Y, Z, O.Foto(O.rgb_in_lab(rgb), -5.0, 17.0, p)


def _quota(falde, x, y):
    from shapely import contains_xy
    q = np.full(len(x), np.nan)
    for f in falde:
        a, b, c, cx, cy = f["piano"]
        k = contains_xy(f["poli"].buffer(0.01), x, y)
        q[k] = a * (x[k] - cx) + b * (y[k] - cy) + c
    return q


def test_isolato_di_due_case():
    g, x, y, z, foto = _due_case()
    s = S.stima(g, x, y, z, foto, (0.0, 0.0), SOLE, R)
    assert s["stima"] is True and s["origine"] == S.ORIGINE
    assert abs(unary_union([f["poli"] for f in s["falde"]]).area - g.area) < 0.5          # coprono la pianta
    assert sum(f["poli"].area for f in s["falde"]) == pytest.approx(g.area, abs=0.5)       # senza sovrapporsi
    q = _quota(s["falde"], x, y)
    assert np.sqrt(np.nanmean((q - z) ** 2)) < 0.4 < z.std()
    aree = {}
    for f in s["falde"]:
        if f["orientamento"] is not None:
            k = round(f["orientamento"] / 90) % 4 * 90
            aree[k] = aree.get(k, 0) + f["area"]
    assert all(aree.get(k, 0) == pytest.approx(72, abs=20) for k in (0, 90, 180, 270))
    assert s["fiducia"] >= R["fiducia_min"]


def test_pendenza_fuori_intervallo_diventa_stima_e_colmo_entro_il_rilievo():
    g, x, y, z, foto = _due_case(rumore=0.05)
    ripido = 60 + 3.0 * (z - 60)                              # circa 47°: fuori dall'intervallo
    s = S.stima(g, x, y, ripido, foto, (0.0, 0.0), SOLE, R)
    inclinate = [f for f in s["falde"] if f["orientamento"] is not None]
    assert any(f["pendenza_da"] == "stima" and f["pendenza"] == pytest.approx(20) for f in inclinate)
    assert all(R["intervallo"][0] <= f["pendenza"] <= R["intervallo"][1] for f in inclinate)
    assert np.nanmax(_quota(s["falde"], x, y)) <= np.percentile(ripido, 98) + R["colmo_tolleranza"] + 1e-6


def test_sole_dai_tetti_resiste_alle_falde_sbagliate():
    rng = np.random.default_rng(3)
    gruppi = []
    for i in range(40):
        a, p = rng.uniform(0, 360), rng.uniform(15, 25)
        t = math.tan(math.radians(p))
        fs = []
        for az in (a, a + 180):
            luce = 1 + t * (0.4 * math.sin(math.radians(az)) - 0.6 * math.cos(math.radians(az)))
            fs.append((p, az, 0.3 * luce * (1.6 if i % 7 == 0 and az == a else 1) * rng.normal(1, 0.02), 50))
        gruppi.append(fs)
    s = S.sole_dai_tetti(gruppi, R)
    assert s["valido"] and s["azimut"] == pytest.approx(146, abs=6)
    assert not S.sole_dai_tetti(gruppi[:3], R)["valido"]


def test_interruttore_unico(monkeypatch):
    """Spento nel TOML finché non c'è la prova sul server; TETTI_STIMATI nell'ambiente vale di più. La versione delle regole lo segue:
    accendendoli le celle misurate da spento (versione 2) tornano in coda."""
    from edifici3d import tetti_dsm as TD
    monkeypatch.delenv("TETTI_STIMATI", raising=False)
    assert S.acceso() is False and S.acceso({"attiva": True}) is True and TD.versione() == "2"
    monkeypatch.setenv("TETTI_STIMATI", "false")
    assert S.acceso() is False
    monkeypatch.setenv("TETTI_STIMATI", "true")
    assert S.acceso({"attiva": False}) is True and TD.versione() == TD.VERSIONE == "3"


def test_applica_solo_ai_pezzi_ammessi():
    g, x, y, z, foto = _due_case()
    arg = (x, y, z, 50.0, foto, (0.0, 0.0), SOLE)
    parti, esito = S.applica(g, PIANO, IND, *arg, R)
    assert esito == "stimato" and len(parti) >= 2 and sum(p.area for p, _t in parti) == pytest.approx(g.area, abs=0.5)
    for _p, t in parti:
        assert t["origine"] == S.ORIGINE and t["stima"] and t["manto"] == "tegole o coppi"
        assert 9 < t["gronda"] < t["colmo"] < 14 and t["pendenza_da"] in ("LiDAR", "stima")
    for fermo in ({**PIANO, "motivo": "pendenza sotto 5°"}, {"forma": "capanna", "falde": []}):
        assert S.applica(g, fermo, IND, *arg, R) == ([(g, fermo)], "senza tegole")          # gli altri tetti non cambiano
    assert S.applica(g, PIANO, {"materiale": "grigio"}, *arg, R)[0][0][1] is PIANO


def test_sotto_la_fiducia_resta_piano_con_la_nota():
    g, x, y, _z, foto = _due_case()
    caos = 60 + np.random.default_rng(0).uniform(-2, 2, len(x))
    [(_p, t)], esito = S.applica(g, PIANO, IND, x, y, caos, 50.0, foto, (0.0, 0.0), SOLE, R)
    assert esito == "fiducia bassa" and t["forma"] == "piano" and "probabilmente a falde" in t["nota"]


def test_molte_parti_senza_sovrapposizioni():
    """Quattro case in fila con quote diverse: ogni taglio vale solo per la sua parte (una parte non si ripete)."""
    rng = np.random.default_rng(5)
    t = math.tan(math.radians(20))
    X, Y = (m.ravel() for m in np.meshgrid(np.arange(0.5, 40), np.arange(0.5, 12)))
    i = (X // 10).astype(int)
    alto = np.array([60.0, 61.5, 60.4, 62.0])[i]
    Z = alto + t * np.where(i % 2 == 0, 5 - np.abs(X % 10 - 5), 6 - np.abs(Y - 6)) + rng.normal(0, 0.1, X.shape)
    foto = O.Foto(np.full((90, 230, 3), [60.0, 15.0, 20.0]), -3.0, 15.0, 0.2)
    s = S.stima(box(0, 0, 40, 12), X, Y, Z, foto, (0.0, 0.0), SOLE, R)
    assert s["parti"] >= 4
    assert sum(f["poli"].area for f in s["falde"]) == pytest.approx(480, abs=1)


def test_brandello_lontano_dal_rilievo_resta_piano():
    """Una striscia staccata senza punti del DSM non prende la falda prolungata (colmo inventato)."""
    g, x, y, z, foto = _due_case()
    con = unary_union([g, box(60, 0, 60.4, 12)])
    s = S.stima(con, x, y, z, foto, (0.0, 0.0), SOLE, R)
    from edifici3d.tetti_dsm import _z_vertici
    assert max(float(_z_vertici(f, 0.0).max()) for f in s["falde"]) <= np.percentile(z, 98) + R["colmo_tolleranza"] + 0.01
    assert sum(f["poli"].area for f in s["falde"]) == pytest.approx(con.area, abs=0.5)


# ------------------------------------------------------------------------------------------------ innesto nella cella
CRS = "EPSG:32632"
E0, N0 = 724700.0, 5031900.0                                 # vicino a Padova, dentro la fonte AGEA


def _quartiere_vero():
    """Raster 1 m e foto a tessere web mercator dello stesso posto: 16 case a capanna (per il sole e per posare la foto) e un
    isolato di quattro case con colmi diversi in una sagoma sola, che nessuna forma semplice spiega."""
    from edifici3d import lidar as L
    rng = np.random.default_rng(2)
    n = 200
    t = math.tan(math.radians(20))
    X = E0 + np.arange(n) + 0.5
    Y = N0 + n - np.arange(n) - 0.5
    XX, YY = np.meshgrid(X, Y)
    z = np.full((n, n), 10.0)
    verso = np.full((n, n), np.nan)
    sag = []

    def casa(x0, y0, lx, ly, gronda, asse):
        m = (XX > E0 + x0) & (XX < E0 + x0 + lx) & (YY > N0 + y0) & (YY < N0 + y0 + ly)
        dx, dy = XX - (E0 + x0 + lx / 2), YY - (N0 + y0 + ly / 2)
        z[m] = 10 + gronda + (t * (ly / 2 - np.abs(dy)) if asse == "x" else t * (lx / 2 - np.abs(dx)))[m]
        verso[m] = (np.where(dy > 0, 0, 180) if asse == "x" else np.where(dx > 0, 90, 270))[m]
    for i in range(16):
        x0, y0 = 8 + 48 * (i % 4), 6 + 28 * (i // 4)
        casa(x0, y0, 16, 10, 6 + i % 5, "x" if i % 2 else "y")
        sag.append(box(E0 + x0, N0 + y0, E0 + x0 + 16, N0 + y0 + 10))
    for k, (x0, y0, lx, ly, g, a) in enumerate([(60, 130, 20, 14, 9, "x"), (80, 130, 14, 14, 9.8, "y"), (60, 144, 20, 16, 10.4, "y"), (80, 144, 14, 16, 9.4, "x")]):
        casa(x0, y0, lx, ly, g, a)
    isolato = box(E0 + 60, N0 + 130, E0 + 94, N0 + 160)
    sag.append(isolato)
    dsm = L.Griglia((z + rng.normal(0, 0.12, z.shape)).astype("float32"), E0, N0 + n, 1.0)
    dtm = L.Griglia(np.full((n, n), 10.0, dtype="float32"), E0, N0 + n, 1.0)
    return dsm, dtm, sag, verso


def _tessere(verso, fuori=None):
    """Foto delle tegole al sole di SOLE, in tessere dello zoom 18 (senza spostamento prospettico)."""
    import io
    from PIL import Image
    from pyproj import Transformer
    R_T, zoom = 20037508.342789244, 18
    t = 2 * R_T / 2 ** zoom
    a = Transformer.from_crs(CRS, "EPSG:3857", always_xy=True)
    da = Transformer.from_crs("EPSG:3857", CRS, always_xy=True)
    w, s, e, n = a.transform_bounds(E0 - 40, N0 - 40, E0 + 240, N0 + 240)
    out = {}
    for y in range(int((R_T - n) // t), int((R_T - s) // t) + 1):
        for x in range(int((w + R_T) // t), int((e + R_T) // t) + 1):
            px, py = np.meshgrid(-R_T + x * t + (np.arange(256) + 0.5) * t / 256, R_T - y * t - (np.arange(256) + 0.5) * t / 256)
            X, Y = da.transform(px, py)
            c, r = np.floor(X - E0).astype(int), np.floor(N0 + 200 - Y).astype(int)
            ok = (c >= 0) & (r >= 0) & (c < 200) & (r < 200)
            az = np.full(X.shape, np.nan)
            az[ok] = verso[r[ok], c[ok]]
            luce = 1 + math.tan(math.radians(20)) * (SOLE["gx"] * np.sin(np.radians(az)) + SOLE["gy"] * np.cos(np.radians(az)))
            rgb = np.where(np.isnan(az)[..., None], (95, 125, 70), 255 * np.clip((np.array([.7, .45, .33]) ** 2.2 * np.nan_to_num(luce, nan=1.0)[..., None]), 0, 1) ** (1 / 2.2))
            b = io.BytesIO()
            Image.fromarray(rgb.astype("uint8")).save(b, "PNG")
            out[(x, y)] = (b.getvalue(), "2024")
    return {"fonte": "agea", "citazione": "AGEA {anni}", "licenza": "CC BY 4.0", "zoom": zoom, "tessere": out, "anno": "2024"}


@pytest.fixture(scope="module")
def cella():
    from edifici3d import tetti_dsm as TD
    dsm, dtm, sag, verso = _quartiere_vero()
    RR = TD.regole("lidar")

    def lavori():
        out = []
        for i, g in enumerate(sag):
            pz = {**TD.adatta(g, dsm, dtm, 10.0, RR)}
            if i == len(sag) - 1:                               # come nei centri storici: il rilievo da solo non basta
                pz = {"forma": "piano", "motivo": "forma non riconosciuta", "gronda": 10.0, "colmo": 10.0, "pendenza": 0.0, "azimut": None,
                      "qualita": "bassa", "rmse": 0.8, "falde": [{"poli": g, "piano": (0.0, 0.0, 20.0, 0.0, 0.0), "pendenza": 0.0, "orientamento": None}]}
            out.append({"g": g, "h": 9.0, "quota": 10.0, "risultati": [(g, pz)]})
        return out
    return dsm, lavori, _tessere(verso)


def _compone(l):
    from pyproj import Transformer
    from edifici3d import tetti_dsm as TD
    ind = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True).transform
    return TD._componi(l, l["g"], TD.regole("lidar"), {}, [], [], None, ind)


def test_innesta_stima_l_isolato_e_si_spegne(cella, monkeypatch):
    import json
    from edifici3d import dbsn, tetti_dsm as TD
    monkeypatch.setenv("TETTI_STIMATI", "true")
    dsm, lavori, foto = cella
    ll = lavori()
    n = S.innesta(ll, dsm, CRS, lambda riq, s: foto)
    assert n["stimato"] == 1 and n["foto"] == "agea" and n["secondi"] < 60, n
    assert [len(l["risultati"]) for l in ll[:-1]] == [1] * 16 and all(l["risultati"][0][1]["forma"] == "capanna" for l in ll[:-1])
    t = json.loads(json.dumps(_compone(ll[-1])))
    assert t["forma"] == "composto" and t["stimato"]["origine"] == S.ORIGINE and t["stimato"]["fiducia"] >= 0.6
    assert t["stimato"]["foto"] == {"fonte": "agea", "anno": "2024"} and t["stimato"]["pendenza_da"] in ("LiDAR", "stima", "LiDAR e stima")
    assert len(t["pezzi"]) >= 3 and all(q["stima"] and q["gronda"] > 0 for q in t["pezzi"])
    assert all(f["pendenza_da"] in ("LiDAR", "stima") for q in t["pezzi"] for f in q["falde"] if f["orientamento"] is not None)
    # la rotta: acceso = stima (senza il ricordo di prima), spento = il piano di prima
    e = {"fid": 1, "h_lidar": 13.0, "quota_lidar": 10.0, "pixel_lidar": 900, "fonte_lidar": "pst", "anno_volo": 2010, "tetto": json.dumps({**t, "fonte": "pst"})}
    p = dbsn.proprieta_altezza(e)
    assert p["tetto"]["stimato"] and "senza_stima" not in p["tetto"] and p["gronda"] == t["gronda"]
    monkeypatch.setenv("TETTI_STIMATI", "false")
    p = dbsn.proprieta_altezza(e)
    assert p["tetto"]["forma"] == "piano" and p["tetto"]["motivo"] == "forma non riconosciuta" and p["gronda"] == 10.0
    assert not {"stimato", "nota", "pezzi", "senza_stima", "foto"} & set(p["tetto"])
    assert TD.VERSIONE == "3"


def test_innesta_senza_foto_o_senza_tempo_resta_com_era(cella):
    import time
    dsm, lavori, foto = cella
    ll = lavori()
    assert S.innesta(ll, dsm, CRS, lambda riq, s: None)["ortofoto non disponibile"] == 1
    r = ll[-1]["risultati"][0][1]
    assert r["forma"] == "piano" and r["stima_esito"] == "ortofoto non disponibile" and "nota" not in r
    t = _compone(ll[-1])
    assert t["stima_esito"] == "ortofoto non disponibile" and "stimato" not in t
    ll = lavori()
    assert S.innesta(ll, dsm, CRS, lambda riq, s: foto, scadenza=time.monotonic() + 5)["tempo scaduto"] == 1

    def rotta(riq, s):
        raise OSError("rete")
    assert S.innesta(lavori(), dsm, CRS, rotta)["ortofoto non disponibile"] == 1


def test_tempo_per_pezzo_scaduto_lascia_il_piano_con_la_nota(cella):
    dsm, lavori, foto = cella
    ll = lavori()
    n = S.innesta(ll, dsm, CRS, lambda riq, s: foto, R={**O.regole()["stimati"], "tempo_pezzo": -1.0})
    r = ll[-1]["risultati"][0][1]
    assert n["tempo scaduto"] == 1 and r["forma"] == "piano" and "probabilmente a falde" in r["nota"]
    assert _compone(ll[-1])["nota"] == S.NOTA


def test_falda_piccola_si_toglie():
    """Un padiglione con le teste sotto la superficie minima diventa una capanna che copre tutta la pianta."""
    g, x, y, z, foto = _due_case()
    s = S.stima(g, x, y, z, foto, (0.0, 0.0), SOLE, {**R, "falda_min": 30.0})
    assert all(f["area"] >= 29 for f in s["falde"] if f["orientamento"] is not None)
    assert sum(f["area"] for f in s["falde"]) == pytest.approx(g.area, abs=0.5)


def test_poligoni_con_cortile_senza_buchi():
    from shapely.geometry import Polygon
    p = Polygon([(0, 0), (20, 0), (20, 20), (0, 20)], [[(8, 8), (12, 8), (12, 12), (8, 12)]])
    q = S._semplici(p)
    assert len(q) == 2 and not any(r.interiors for r in q) and sum(r.area for r in q) == pytest.approx(p.area)
