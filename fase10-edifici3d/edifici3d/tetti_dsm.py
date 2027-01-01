"""Forma dei tetti dal DSM nella misura «sul momento» delle celle (10/12/2026).

Decisioni di Paolo del 10/12/2026: in Territorio › Modelli 3D i tetti si mostrano con le falde **stimate dal rilievo**
(cambia la decisione del 09/11 c «tutti piani»; gli strumenti per modellarli a mano restano nelle pagine di Edificio).
Niente ipotesi dalla sola sagoma (il 09/11 l'ipotesi 22°/32° rendeva a falde l'Ospedale Infermi di Rimini, piano con le
UTA, e piane le case a falde di via Ovidio): o la forma esce dal DSM, o il tetto è piano alla gronda.

Per ogni sagoma, sugli stessi raster DSM/DTM già scaricati per l'altezza (`dbsn.misura`, nessun download in più):
1. **pezzi**: la sagoma si divide dove il rilievo ha un salto di quota (pixel vicini con |Δh| ≥ `salto_pezzi`), come la
   segmentazione dei corpi LiDAR (`lidar_corpi._componenti`); i pezzi piccoli si uniscono al vicino; ogni pixel della
   sagoma va al pezzo più vicino, così i pezzi coprono la sagoma senza buchi (decisione di Paolo: «dividerla in pezzi»);
2. **forma di ogni pezzo**: i modelli di `lidar.modelli` (piano, una falda, capanna, padiglione) più il **padiglione
   generalizzato** sulle piante non rettangolari (L, T, U, cortili: falde tutte con la stessa pendenza, ognuna legata al
   lato più vicino); vince il più semplice che riduce davvero l'errore; poi le regole del TOML: piramide, una falda
   appoggiata o libera, piano sotto la pendenza minima, «forma non riconosciuta» oltre l'errore massimo;
3. **uscita** (JSON della colonna `edifici.tetto` e proprietà `tetto` dei corpi): forma, gronda, colmo, pendenza e azimut
   principali, qualità, fonte e anno, pezzi con la loro sagoma e falde come anelli 3D `[lon, lat, z]` (z sopra la quota
   al piede della sagoma intera).

Soglie in `fonti/tetti_dsm.toml` (gruppi `lidar` e `fotogrammetria`). Solo geometria e minimi quadrati.
"""
from __future__ import annotations

import json
import logging
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Polygon, box, shape
from shapely.geometry.polygon import orient
from shapely.ops import transform, unary_union

from . import lidar as L

log = logging.getLogger(__name__)

VERSIONE = "3"   # celle_lidar.tetti: le celle misurate senza forma o con un'altra versione tornano in coda. 3: falde stimate da
#                  ortofoto e LiDAR (31/12/2026); 2: falde lette dal rilievo (11/12/2026)
VERSIONE_SENZA_STIME = "2"


def versione() -> str:
    """Versione delle regole in uso: con i tetti stimati spenti (tetti_stimati.acceso) resta la 2, quindi accendendoli le celle
    misurate nel frattempo si rifanno, e finché sono spenti non si rifà niente."""
    try:
        from .tetti_stimati import acceso
        return VERSIONE if acceso() else VERSIONE_SENZA_STIME
    except ImportError:
        return VERSIONE_SENZA_STIME

FILE_REGOLE = Path(__file__).resolve().parent.parent / "fonti" / "tetti_dsm.toml"
NOMI = {"piano": "piano", "monofalda": "una_falda", "capanna": "capanna", "padiglione": "padiglione",
        "padiglione_generale": "padiglione_generale", "rettangoli": "rettangoli", "shed": "shed",
        "capanne_ripetute": "capanne_ripetute", "botte": "botte", "botti_ripetute": "botti_ripetute",
        "falde_rilevate": "falde_rilevate"}
COMPLESSI = ("padiglione", "padiglione_generale", "rettangoli", "shed", "capanne_ripetute", "botte", "botti_ripetute")
FACCE_BOTTE = 6           # falde piane con cui si disegna ogni volta a botte
MAX_RETTANGOLI = 6


@lru_cache(maxsize=4)
def regole(tecnica: str | None = None) -> dict:
    """Soglie del gruppo della tecnica («lidar» o «fotogrammetria»)."""
    import tomllib
    d = tomllib.loads(FILE_REGOLE.read_text(encoding="utf-8"))
    return dict(d["fotogrammetria" if tecnica == "fotogrammetria" else "lidar"])


# ============================================================================================== raster in metri
def griglie(dtm_path, dsm_path, crs: str | None, lon0: float):
    """(dsm, dtm, avanti, indietro): le due Griglie in un sistema metrico e le trasformazioni WGS84 ↔ quel sistema.
    Raster in gradi (PST) → ricampionati in UTM 32/33 a 1 m (bilineare); raster in metri → letti così come sono."""
    import rasterio
    from pyproj import CRS, Transformer
    with rasterio.open(dtm_path) as a, rasterio.open(dsm_path) as b:
        crs_r = crs or (a.crs.to_string() if a.crs else "EPSG:4326")
        geografico = CRS.from_user_input(crs_r).is_geographic
        if not geografico:
            za, zb = a.read(1).astype("float32"), b.read(1).astype("float32")
            tr, nda, ndb = a.transform, a.nodata, b.nodata
            dest = crs_r
        else:
            from rasterio.warp import Resampling, calculate_default_transform, reproject
            dest = f"EPSG:{32632 if lon0 < 12 else 32633}"
            tr, w, h = calculate_default_transform(crs_r, dest, a.width, a.height, *a.bounds, resolution=1.0)
            za = np.full((h, w), np.nan, dtype="float32")
            zb = np.full((h, w), np.nan, dtype="float32")
            for src, out in ((a, za), (b, zb)):
                s = src.read(1).astype("float32")
                if src.nodata is not None:
                    s[s == src.nodata] = np.nan
                s[s < -100] = np.nan
                reproject(s, out, src_transform=src.transform, src_crs=crs_r, dst_transform=tr, dst_crs=dest,
                          resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
            nda = ndb = None
    for z, nd in ((za, nda), (zb, ndb)):
        if nd is not None:
            z[z == nd] = np.nan
        z[z < -100] = np.nan
    passo = abs(tr.a)
    dtm = L.Griglia(za, tr.c, tr.f, passo)
    dsm = L.Griglia(zb, tr.c, tr.f, passo)
    avanti = Transformer.from_crs("EPSG:4326", dest, always_xy=True).transform
    indietro = Transformer.from_crs(dest, "EPSG:4326", always_xy=True).transform
    return dsm, dtm, avanti, indietro


def _campiona(g, dsm: L.Griglia, rientro: float):
    """Centri dei pixel dentro la sagoma rientrata: (x, y) e indici di riga e colonna nella griglia."""
    import shapely
    s = g.buffer(-rientro) if rientro else g
    if s.is_empty:
        s = g
    x0, y0, x1, y1 = s.bounds
    p = dsm.passo
    c0 = max(0, int(math.floor((x0 - dsm.x0) / p))); c1 = min(dsm.z.shape[1], int(math.ceil((x1 - dsm.x0) / p)))
    r0 = max(0, int(math.floor((dsm.y1 - y1) / p))); r1 = min(dsm.z.shape[0], int(math.ceil((dsm.y1 - y0) / p)))
    if c1 <= c0 or r1 <= r0:
        return np.empty(0), np.empty(0), np.empty(0, int), np.empty(0, int)
    cc, rr = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
    cc, rr = cc.ravel(), rr.ravel()
    x = dsm.x0 + (cc + 0.5) * p
    y = dsm.y1 - (rr + 0.5) * p
    dentro = shapely.contains_xy(s, x, y)
    return x[dentro], y[dentro], rr[dentro], cc[dentro]


# ============================================================================================== pezzi
def pezzi(g, dsm: L.Griglia, dtm: L.Griglia, R: dict) -> list:
    """La sagoma (in metri) divisa dove il rilievo ha un salto di quota; [g] se il pezzo è uno solo."""
    from rasterio.features import shapes
    from rasterio.transform import Affine
    from scipy.ndimage import distance_transform_edt
    from .lidar_corpi import _componenti
    x, y, rr, cc = _campiona(g, dsm, 0.0)
    if len(x) < 2 * R["min_punti"]:
        return [g]
    r0, c0 = rr.min(), cc.min()
    H, W = rr.max() - r0 + 1, cc.max() - c0 + 1
    h = np.full((H, W), np.nan)
    h[rr - r0, cc - c0] = dsm.z[rr, cc] - dtm.z[rr, cc]
    dentro = np.zeros((H, W), bool)
    dentro[rr - r0, cc - c0] = True
    alta = dentro & np.isfinite(h) & (h >= 2.0)
    lab = _componenti(np.nan_to_num(h), alta, R["salto_pezzi"])
    area_px = dsm.passo ** 2
    conti = np.bincount(lab.ravel())
    grandi = [k for k in range(1, len(conti)) if conti[k] * area_px >= R["area_pezzo_min"]]
    # un pezzo deve affacciarsi sul perimetro della sagoma per almeno un quarto del suo contorno: un gruppo chiuso dentro
    # il tetto (UTA, vano scala, torrino) non è un pezzo dell'edificio ma un volume sopra il tetto
    if len(grandi) > 1:
        from scipy.ndimage import binary_erosion, distance_transform_edt as dte
        bordo_sag = dte(np.pad(dentro, 1))[1:-1, 1:-1] <= 1.5
        tenuti = []
        for k in grandi:
            mk = lab == k
            contorno = mk & ~binary_erosion(mk)
            if (contorno & bordo_sag).sum() >= 0.25 * contorno.sum():
                tenuti.append(k)
        grandi = tenuti
    if len(grandi) <= 1:
        return [g]
    tieni = np.isin(lab, grandi)
    # ogni pixel della sagoma al pezzo grande più vicino: i pezzi coprono la sagoma senza buchi
    _, (ir, ic) = distance_transform_edt(~tieni, return_indices=True)
    pieno = lab[ir, ic]
    pieno[~dentro] = 0
    tr = Affine(dsm.passo, 0, dsm.x0 + c0 * dsm.passo, 0, -dsm.passo, dsm.y1 - r0 * dsm.passo)
    parti: dict[int, list] = {}
    for geo, v in shapes(pieno.astype("int32"), mask=pieno > 0, transform=tr):
        parti.setdefault(int(v), []).append(shape(geo))
    # pixel → poligoni a gradini: si tagliano con la sagoma e si semplificano; l'ultimo pezzo prende il resto
    out, preso = [], None
    ordinati = sorted(parti.items(), key=lambda kv: -sum(p.area for p in kv[1]))
    for i, (_k, ps) in enumerate(ordinati):
        u = unary_union(ps).buffer(0).simplify(dsm.passo * 0.6).buffer(0)
        pz = g.intersection(u)
        if preso is not None:
            pz = pz.difference(preso)
        if i == len(ordinati) - 1:
            resto = g.difference(unary_union([preso, pz]) if preso is not None else pz)
            pz = unary_union([pz, resto]) if not resto.is_empty else pz
        pz = _poligoni(pz)
        if pz is not None:                              # via le strisce sottili lasciate dalle differenze
            pz = _poligoni(pz.buffer(-0.05, join_style=2).buffer(0.05, join_style=2))
            if pz is not None and isinstance(pz, MultiPolygon):
                pz = _poligoni(unary_union([q for q in pz.geoms if q.area >= 1.0]))
        if pz is None or pz.area < 4:
            continue
        out.append(pz)
        preso = pz if preso is None else unary_union([preso, pz])
    return out or [g]


def _poligoni(g):
    """Solo le parti poligonali di una geometria (o None)."""
    if g is None or g.is_empty:
        return None
    if isinstance(g, (Polygon, MultiPolygon)):
        return g.buffer(0)
    ps = [p for p in getattr(g, "geoms", []) if isinstance(p, (Polygon, MultiPolygon))]
    return unary_union(ps).buffer(0) if ps else None


# ============================================================================================== padiglione generalizzato
def _lati(sagoma) -> list[tuple[float, float, float, float, float, float]]:
    """Lati della pianta (anche dei cortili) come (x0, y0, x1, y1, nx, ny) con la normale verso l'interno."""
    polys = [sagoma] if isinstance(sagoma, Polygon) else list(getattr(sagoma, "geoms", []))
    out = []
    for p in polys:
        p = orient(p.simplify(0.5), 1.0)          # esterno antiorario, cortili orari: la sinistra è sempre dentro
        for anello in [p.exterior, *p.interiors]:
            cs = list(anello.coords)
            for (a, b), (c, d) in zip(cs[:-1], cs[1:]):
                lung = math.hypot(c - a, d - b)
                if lung < 0.3:
                    continue
                out.append((a, b, c, d, -(d - b) / lung, (c - a) / lung))
    return out


def _distanze_lati(x, y, lati):
    """Distanza di ogni punto da ogni lato (segmento): matrice punti × lati."""
    X0 = np.array([l[0] for l in lati]); Y0 = np.array([l[1] for l in lati])
    X1 = np.array([l[2] for l in lati]); Y1 = np.array([l[3] for l in lati])
    dx, dy = X1 - X0, Y1 - Y0
    lung2 = np.maximum(dx * dx + dy * dy, 1e-9)
    t = np.clip(((x[:, None] - X0) * dx + (y[:, None] - Y0) * dy) / lung2, 0, 1)
    px, py = X0 + t * dx, Y0 + t * dy
    return np.hypot(x[:, None] - px, y[:, None] - py)


def padiglione_generale(x, y, z, sagoma) -> L.Modello | None:
    """Falde tutte con la stessa pendenza, una per lato della pianta: z = c + k · distanza dal lato più vicino.
    Le regioni delle falde sono i punti della pianta più vicini a ogni lato (campionati a 0,25 m)."""
    from rasterio.features import shapes
    from rasterio.transform import Affine
    import shapely
    lati = _lati(sagoma)
    if len(lati) < 4 or len(lati) > 80:
        return None
    D = _distanze_lati(x, y, lati)
    d = D.min(axis=1)
    A = np.column_stack([d, np.ones_like(d)])
    (k, c), *_ = np.linalg.lstsq(A, z, rcond=None)
    if k <= 0:
        return None
    res = z - A @ np.array([k, c])
    # regioni: griglia fine dentro la pianta, ogni cella al lato più vicino
    passo = 0.25
    x0, y0, x1, y1 = sagoma.bounds
    gx, gy = np.meshgrid(np.arange(x0 + passo / 2, x1, passo), np.arange(y1 - passo / 2, y0, -passo))
    dentro = shapely.contains_xy(sagoma, gx.ravel(), gy.ravel()).reshape(gx.shape)
    et = np.zeros(gx.shape, dtype="int32")
    if dentro.any():
        Dg = _distanze_lati(gx[dentro], gy[dentro], lati)
        et[dentro] = Dg.argmin(axis=1) + 1
    tr = Affine(passo, 0, x0, 0, -passo, y1)
    regioni: dict[int, list] = {}
    for geo, v in shapes(et, mask=et > 0, transform=tr):
        regioni.setdefault(int(v) - 1, []).append(shape(geo))
    lab = D.argmin(axis=1)
    falde = []
    for j, ps in regioni.items():
        reg = sagoma.intersection(unary_union(ps).buffer(0).simplify(passo))
        if reg.is_empty or reg.area < 0.5:
            continue
        a0, b0, _a1, _b1, nx, ny = lati[j]
        sel = lab == j
        falde.append(L.Falda(k * nx, k * ny, c - k * (a0 * nx + b0 * ny), reg, int(sel.sum()),
                             L._rmse(res[sel]) if sel.any() else 0.0))
    if not falde:
        return None
    return L.Modello("padiglione_generale", 4, falde, L._rmse(res), res)


# ============================================================================================== pianta in rettangoli
def rettangoli(sagoma, passo: float = 0.25, area_min: float = 12.0, verso: int = 0) -> list | None:
    """Pianta quasi ortogonale (L, T, U, a corte) scomposta in rettangoli: si ruota sugli assi del rettangolo minimo, le
    coordinate dei vertici formano una griglia, le celle dentro la pianta si raccolgono nel rettangolo più grande possibile,
    poi nel più grande del resto, fino a `MAX_RETTANGOLI`. Le celle avanzate vanno al rettangolo vicino. None se la pianta
    non è ortogonale (oltre il 6 % di differenza) o se viene un rettangolo solo. A parità di area `verso` 0 preferisce i
    rettangoli lunghi sull'asse lungo della pianta, 1 quelli sull'asse corto (corte: ali nord-sud o est-ovest intere)."""
    import shapely
    if not isinstance(sagoma, Polygon):
        return None
    c = sagoma.centroid
    (_cx, _cy), u, _sl, _sc = L._rettangolo(sagoma)
    ang = math.degrees(math.atan2(u[1], u[0]))
    r = affinity.rotate(sagoma, -ang, origin=c).simplify(0.5)
    xs = sorted({round(x / passo) * passo for x, _y in r.exterior.coords} | {round(x / passo) * passo for a in r.interiors for x, _y in a.coords})
    ys = sorted({round(y / passo) * passo for _x, y in r.exterior.coords} | {round(y / passo) * passo for a in r.interiors for _x, y in a.coords})
    if len(xs) > 30 or len(ys) > 30 or len(xs) < 2 or len(ys) < 2:
        return None
    nx, ny = len(xs) - 1, len(ys) - 1
    cx = np.array([(xs[i] + xs[i + 1]) / 2 for i in range(nx)]); cy = np.array([(ys[j] + ys[j + 1]) / 2 for j in range(ny)])
    GX, GY = np.meshgrid(cx, cy)                                  # righe = y, colonne = x
    dentro = shapely.contains_xy(r, GX, GY)
    w = np.diff(xs); h = np.diff(ys)
    aree = np.outer(h, w)
    if abs(aree[dentro].sum() - r.area) > 0.06 * r.area:
        return None
    libero = dentro.copy()
    scelti = []
    while libero.any() and len(scelti) < MAX_RETTANGOLI:
        best, ba, bp = None, 0.0, -1e9
        for j0 in range(ny):
            for i0 in range(nx):
                if not libero[j0, i0]:
                    continue
                for j1 in range(j0, ny):
                    if not libero[j1, i0]:
                        break
                    i1 = i0
                    while i1 + 1 < nx and libero[j0:j1 + 1, i1 + 1].all():
                        i1 += 1
                    a = aree[j0:j1 + 1, i0:i1 + 1].sum()
                    lx, ly = xs[i1 + 1] - xs[i0], ys[j1 + 1] - ys[j0]
                    pref = (lx - ly) if verso == 0 else (ly - lx)
                    if a > ba + 1e-6 or (best is not None and abs(a - ba) <= 1e-6 and pref > bp):
                        best, ba, bp = (i0, i1, j0, j1), a, pref
        if best is None or ba < area_min:
            break
        i0, i1, j0, j1 = best
        libero[j0:j1 + 1, i0:i1 + 1] = False
        scelti.append(best)
    if len(scelti) < 2:
        return None
    poligoni = [box(xs[i0], ys[j0], xs[i1 + 1], ys[j1 + 1]) for i0, i1, j0, j1 in scelti]
    # celle avanzate (pezzetti) al rettangolo che toccano
    for j, i in zip(*np.nonzero(libero)):
        cella = box(xs[i], ys[j], xs[i + 1], ys[j + 1])
        k = min(range(len(poligoni)), key=lambda q: poligoni[q].distance(cella))
        poligoni[k] = unary_union([poligoni[k], cella])
    return [affinity.rotate(q.intersection(r).buffer(0), ang, origin=c) for q in poligoni]


def tetto_a_rettangoli(x, y, z, sagoma) -> L.Modello | None:
    """Case a L, T, U o a corte con i timpani: un tetto (capanna, padiglione o una falda) per ogni rettangolo della pianta,
    il migliore di ognuno. Ogni punto va al rettangolo che lo contiene (o al più vicino)."""
    migliore = None
    for verso in (0, 1):
        parti = rettangoli(sagoma, verso=verso)
        if not parti:
            continue
        m = _tetto_su_parti(x, y, z, parti)
        if m and (migliore is None or m.rmse < migliore.rmse):
            migliore = m
    return migliore


def _tetto_su_parti(x, y, z, parti) -> L.Modello | None:
    import shapely
    D = np.stack([shapely.distance(q, shapely.points(x, y)) for q in parti], axis=1)
    lab = D.argmin(axis=1)
    falde, residui, par = [], np.zeros_like(z), 0
    for k, q in enumerate(parti):
        sel = lab == k
        if sel.sum() < 3 * L.MIN_PUNTI_FALDA:
            return None
        ms = [m for m in L.modelli(x[sel], y[sel], z[sel], q) if m.nome != "piano"]
        if not ms:
            return None
        m = min(ms, key=lambda m: m.rmse)
        residui[sel] = m.residui
        falde += m.falde
        par += m.parametri
    return L.Modello("rettangoli", par, falde, L._rmse(residui), residui)


# ============================================================================================== capannoni
def coperture_industriali(x, y, z, sagoma, R: dict) -> list[L.Modello]:
    """Coperture tipiche dei capannoni su una pianta rettangolare (decisione di Paolo delle 21:36): shed (dente di sega),
    capanne ripetute e volte a botte (una o più), ripetute con passo P lungo uno dei due assi del rettangolo minimo.
    Per ogni forma si cercano asse, passo (a mezzo metro) e fase (a mezzo metro) col minimo errore; l'altezza è lineare
    nella «forma d'onda» (z = c + k · onda). Le falde sono strisce piane (le botti divise in `FACCE_BOTTE` facce)."""
    centro, u, sl, sc = L._rettangolo(sagoma)
    out = []
    pmin, pmax = R["periodo_min"], R["periodo_max"]
    for nome, onda in (("shed", _dente), ("capanne_ripetute", _triangolo), ("botte", _parabola)):
        migliore = None
        for asse, semi in ((u, sl), ((-u[1], u[0]), sc)):
            s = (x - centro[0]) * asse[0] + (y - centro[1]) * asse[1] + semi          # 0 … lato
            lato = 2 * semi
            passi = np.arange(pmin, min(pmax, lato) + 0.25, 0.5)
            if nome == "botte":
                passi = np.unique(np.append(passi, lato))                             # anche una botte sola
            for P in passi:
                n = lato / P
                if nome != "botte" and n < 1.8:                                       # almeno due denti
                    continue
                if nome == "botte" and abs(n - round(n)) > 0.15:                       # botti intere
                    continue
                for fase in np.arange(0, P, 0.5):
                    w = onda((s - fase) % P, P)
                    A = np.column_stack([w, np.ones_like(w)])
                    coef, *_ = np.linalg.lstsq(A, z, rcond=None)
                    if coef[0] <= 0:
                        continue
                    res = z - A @ coef
                    r = L._rmse(res)
                    if migliore is None or r < migliore[0]:
                        migliore = (r, asse, semi, P, fase, coef, res)
        if migliore is None:
            continue
        r, asse, semi, P, fase, (k, c), res = migliore
        falde = _strisce(nome, onda, sagoma, centro, asse, semi, P, fase, k, c)
        if falde:
            n_botti = round(2 * semi / P)
            nm = "botti_ripetute" if nome == "botte" and n_botti > 1 else nome
            out.append(L.Modello(nm, 5, falde, r, res))
    return out


def _dente(t, P):
    return t / P                                   # sale per tutto il passo, poi cade (shed)


def _triangolo(t, P):
    return 1 - np.abs(2 * t / P - 1)               # sale a metà passo e riscende (capanne ripetute)


def _parabola(t, P):
    return 1 - (2 * t / P - 1) ** 2                # volta a botte (parabola: freccia a metà passo)


def _strisce(nome, onda, sagoma, centro, asse, semi, P, fase, k, c) -> list[L.Falda]:
    """Falde piane della copertura ripetuta: tra due punti di rottura dell'onda la falda è la corda."""
    n = (-asse[1], asse[0])
    lato = 2 * semi
    rotture = {"shed": [0.0, 1.0], "capanne_ripetute": [0.0, 0.5, 1.0]}.get(nome) or list(np.linspace(0, 1, FACCE_BOTTE + 1))
    tagli = sorted({min(max(fase + (j + f) * P, 0.0), lato) for j in range(-1, int(lato / P) + 2) for f in rotture})
    falde = []
    grande = 4 * lato + 50
    for a, b in zip(tagli[:-1], tagli[1:]):
        if b - a < 0.2:
            continue
        ta, tb = (a - fase) % P, (b - fase) % P or P
        if tb <= ta:                                # la striscia passa una rottura dello shed: si prende la parte finale
            tb = P
        za = c + k * float(onda(np.array([ta]), P)[0]); zb = c + k * float(onda(np.array([tb - 1e-6]), P)[0])
        pend = (zb - za) / (b - a)                  # z = za + pend · (s − a)
        # s = (p − centro)·asse + semi  →  z = a_x x + a_y y + c'
        ax, ay = pend * asse[0], pend * asse[1]
        cc = za + pend * (semi - a - (centro[0] * asse[0] + centro[1] * asse[1]))
        p0 = (centro[0] + asse[0] * (a - semi), centro[1] + asse[1] * (a - semi))
        p1 = (centro[0] + asse[0] * (b - semi), centro[1] + asse[1] * (b - semi))
        striscia = Polygon([(p0[0] - n[0] * grande, p0[1] - n[1] * grande), (p1[0] - n[0] * grande, p1[1] - n[1] * grande),
                            (p1[0] + n[0] * grande, p1[1] + n[1] * grande), (p0[0] + n[0] * grande, p0[1] + n[1] * grande)])
        reg = sagoma.intersection(striscia)
        if reg.is_empty or reg.area < 0.5:
            continue
        falde.append(L.Falda(ax, ay, cc, reg, 0, 0.0))
    return falde


def falde_rilevate(x, y, z, sagoma, passo: float, R: dict) -> L.Modello | None:
    """(11/12/2026, 00:40, decisione di Paolo: «falde lette dal rilievo») Falde trovate nel rilievo, quante servono, senza
    una forma prefissata: nel centro storico una sagoma DBSN è spesso un isolato intero con molte case e molte falde, che
    nessuna forma semplice spiega (a Padova 1.192 tetti «piani» con errore mediano 0,68 m).

    1. piano locale di ogni pixel (vicini 3×3): pendenza e scarto;
    2. regioni che crescono dai pixel più regolari, unendo i vicini con la stessa pendenza e orientamento
       (`segmenta_gradiente`) e vicini al piano della regione (`segmenta_scarto`);
    3. regioni sotto `segmenta_area_min` m² sciolte; pixel rimasti alla regione vicina col piano più vicino;
    4. regioni in poligoni (celle del rilievo), unite alla sagoma: i buchi vanno alla falda confinante.
    Vale solo se copre almeno `segmenta_copertura` dei punti."""
    import shapely
    from rasterio.features import shapes
    from rasterio.transform import Affine
    if len(z) < R["min_punti"]:
        return None
    gs, ga, tol = R["segmenta_gradiente"], R["segmenta_area_min"], R["segmenta_scarto"]
    xm, ym = float(np.min(x)), float(np.max(y))
    ci = np.rint((x - xm) / passo).astype(int); ri = np.rint((ym - y) / passo).astype(int)
    nr, nc = int(ri.max()) + 1, int(ci.max()) + 1
    Z = np.full((nr, nc), np.nan); Z[ri, ci] = z
    X = xm + np.arange(nc) * passo; Y = ym - np.arange(nr) * passo
    # 1. piano locale (minimi quadrati su 3×3)
    G = np.full((nr, nc, 2), np.nan); S = np.full((nr, nc), np.inf)
    for r, c in zip(ri, ci):
        r0, r1, c0, c1 = max(0, r - 1), min(nr, r + 2), max(0, c - 1), min(nc, c + 2)
        zz = Z[r0:r1, c0:c1]; ok = np.isfinite(zz)
        if ok.sum() < 6:
            continue
        xx, yy = np.meshgrid(X[c0:c1] - X[c], Y[r0:r1] - Y[r])
        A = np.column_stack([xx[ok], yy[ok], np.ones(ok.sum())])
        sol, *_ = np.linalg.lstsq(A, zz[ok], rcond=None)
        G[r, c] = sol[:2]
        S[r, c] = float(np.sqrt(np.mean((A @ sol - zz[ok]) ** 2)))
    # 2. crescita delle regioni
    et = np.zeros((nr, nc), dtype="int32")
    ordine = sorted(((S[r, c], r, c) for r, c in zip(ri, ci) if np.isfinite(S[r, c]) and S[r, c] < tol), key=lambda t: t[0])
    n_reg, piani = 0, {}
    vicini4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
    for _s, r0, c0 in ordine:
        if et[r0, c0]:
            continue
        n_reg += 1
        k = n_reg
        et[r0, c0] = k
        membri = [(r0, c0)]
        gr = G[r0, c0].copy()
        pa = np.array([gr[0], gr[1], Z[r0, c0] - gr[0] * X[c0] - gr[1] * Y[r0]])
        coda, aggiunti = [(r0, c0)], 0
        while coda:
            r, c = coda.pop()
            for dr, dc in vicini4:
                rn, cn = r + dr, c + dc
                if not (0 <= rn < nr and 0 <= cn < nc) or et[rn, cn] or not np.isfinite(Z[rn, cn]) or not np.isfinite(G[rn, cn, 0]):
                    continue
                if np.hypot(*(G[rn, cn] - gr)) > gs:
                    continue
                if abs(pa[0] * X[cn] + pa[1] * Y[rn] + pa[2] - Z[rn, cn]) > tol:
                    continue
                et[rn, cn] = k
                membri.append((rn, cn)); coda.append((rn, cn)); aggiunti += 1
                if aggiunti % 25 == 0 and len(membri) >= 6:      # piano della regione rifatto ogni tanto
                    mr, mc = np.array(membri).T
                    A = np.column_stack([X[mc], Y[mr], np.ones(len(mr))])
                    pa, *_ = np.linalg.lstsq(A, Z[mr, mc], rcond=None)
                    gr = pa[:2].copy()
        piani[k] = membri
    # 3. regioni piccole sciolte; piani finali
    min_px = max(4, int(math.ceil(ga / passo ** 2)))
    finali = {}
    for k, membri in piani.items():
        if len(membri) < min_px:
            for r, c in membri:
                et[r, c] = 0
            continue
        mr, mc = np.array(membri).T
        # regione «a striscia» (una riga di pixel lungo un colmo o un salto): il piano non è determinato, si scioglie
        xy = np.column_stack([X[mc], Y[mr]]); xy = xy - xy.mean(axis=0)
        if np.linalg.svd(xy, compute_uv=False)[-1] / math.sqrt(len(mr)) < 0.6 * passo:
            for r, c in membri:
                et[r, c] = 0
            continue
        A = np.column_stack([X[mc], Y[mr], np.ones(len(mr))])
        pa, *_ = np.linalg.lstsq(A, Z[mr, mc], rcond=None)
        if math.degrees(math.atan(math.hypot(pa[0], pa[1]))) > 65:       # muri o salti, non falde
            for r, c in membri:
                et[r, c] = 0
            continue
        finali[k] = pa
    if not finali:
        return None
    # regioni confinanti sullo stesso piano (il rumore del rilievo spezza una falda in più regioni): unite se il piano
    # comune le spiega entro metà dello scarto ammesso
    def _piano(k):
        mr, mc = np.nonzero(et == k)
        A = np.column_stack([X[mc], Y[mr], np.ones(len(mr))])
        pa, *_ = np.linalg.lstsq(A, Z[mr, mc], rcond=None)
        return pa, L._rmse(A @ pa - Z[mr, mc])
    unito = True
    while unito and len(finali) > 1:
        unito = False
        coppie = set()
        for a1, b1 in ((et[:, :-1], et[:, 1:]), (et[:-1, :], et[1:, :])):
            m = (a1 != b1) & (a1 > 0) & (b1 > 0)
            coppie |= {(min(p, q), max(p, q)) for p, q in zip(a1[m], b1[m]) if p in finali and q in finali}
        for p, q in sorted(coppie, key=lambda t: float(np.hypot(*(finali[t[0]][:2] - finali[t[1]][:2])))):
            if p not in finali or q not in finali or np.hypot(*(finali[p][:2] - finali[q][:2])) > 2 * gs:
                continue
            mq = et == q
            et[mq] = p
            pa, e = _piano(p)
            if e <= tol * 0.6:
                finali[p] = pa; del finali[q]; unito = True
            else:
                et[mq] = q
    for _giro in range(6):                                      # pixel rimasti: alla regione confinante più vicina
        liberi = [(r, c) for r, c in zip(ri, ci) if not et[r, c]]
        cambi = 0
        for r, c in liberi:
            best, dmin = 0, 2 * tol
            for dr, dc in vicini4 + ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                rn, cn = r + dr, c + dc
                if 0 <= rn < nr and 0 <= cn < nc and et[rn, cn] in finali:
                    pa = finali[et[rn, cn]]
                    d = abs(pa[0] * X[c] + pa[1] * Y[r] + pa[2] - Z[r, c])
                    if d < dmin:
                        best, dmin = et[rn, cn], d
            if best:
                et[r, c] = best; cambi += 1
        if not cambi:
            break
    assegnati = et[ri, ci] > 0
    if assegnati.mean() < R["segmenta_copertura"]:
        return None
    res = np.array([finali[et[r, c]][0] * X[c] + finali[et[r, c]][1] * Y[r] + finali[et[r, c]][2] - Z[r, c]
                    for r, c in zip(ri[assegnati], ci[assegnati])])
    rmse = L._rmse(res)
    # 4. poligoni: celle del rilievo per regione, unite alla sagoma; i buchi alla falda col confine più lungo
    tr = Affine(passo, 0, xm - passo / 2, 0, -passo, ym + passo / 2)
    regioni: dict[int, list] = {}
    for geo, v in shapes(et, mask=et > 0, transform=tr):
        regioni.setdefault(int(v), []).append(shape(geo))
    poli = {k: sagoma.intersection(unary_union(ps).buffer(0)) for k, ps in regioni.items() if k in finali}
    resto = sagoma.difference(unary_union(list(poli.values())))
    for pezzo in (getattr(resto, "geoms", None) or ([resto] if not resto.is_empty else [])):
        if pezzo.area < 0.05:
            continue
        k = max(poli, key=lambda q: pezzo.buffer(passo * 0.6).intersection(poli[q]).area)
        poli[k] = unary_union([poli[k], pezzo])
    falde = []
    for k, g in poli.items():
        g = _poligoni(g.buffer(0).simplify(passo * 0.6))
        if g is None or g.area < 0.5:
            continue
        a, b, c = finali[k]
        falde.append(L.Falda(float(a), float(b), float(c), g, int((et == k).sum()), 0.0))
    if not falde:
        return None
    return L.Modello("falde_rilevate", 3 * len(falde), falde, rmse)


def _rettangolare(s) -> bool:
    if not isinstance(s, Polygon) or len(s.interiors):
        return False
    r = s.minimum_rotated_rectangle
    return r.area > 0 and s.area / r.area >= 0.85


# ============================================================================================== un pezzo
def residenziale(e: dict) -> bool:
    """Sagoma residenziale (DBSN `edifc_uso` 01…, o uso «residenziale» già tradotto)."""
    u = str(e.get("edi_uso") or e.get("uso") or "")
    return u.startswith("01") or u.lower().startswith("residenz")


def adatta(pz, dsm: L.Griglia, dtm: L.Griglia, quota_piede: float, R: dict, volumi_ok: bool = True,
           industriale: bool = False) -> dict:
    """Forma del tetto di un pezzo (coordinate metriche). z delle falde sopra `quota_piede`. Con `volumi_ok` falso (edifici
    residenziali, decisione di Paolo delle 20:51: «tengono i tetti a falda o piani») niente volumi tecnici."""
    x, y, rr, cc = _campiona(pz, dsm, R["bordo"])
    if len(x) < R["min_punti"]:
        x, y, rr, cc = _campiona(pz, dsm, min(R["bordo"], 0.25))
    attesi = max(len(x), 1)
    z = dsm.z[rr, cc].astype("float64") if len(x) else np.empty(0)
    t = dtm.z[rr, cc].astype("float64") if len(x) else np.empty(0)
    ok = np.isfinite(z) & np.isfinite(t)
    x, y, z, t = x[ok], y[ok], z[ok], t[ok]
    copertura = len(z) / attesi
    if len(z) < R["min_punti"] or copertura < L.COPERTURA_MIN:
        return {"forma": "piano", "motivo": "pochi punti del rilievo", "qualita": "bassa", "punti": int(len(z))}
    h = z - t
    hm = float(np.median(h))
    if hm < L.ALTEZZA_MIN:
        return {"forma": "piano", "motivo": "non presente nel rilievo", "qualita": "bassa", "punti": int(len(z))}
    grezzi = (x.copy(), y.copy(), z.copy())                     # per i volumi tecnici (prima del filtro dei camini)
    mad = float(np.median(np.abs(h - hm))) or 0.1
    tieni = np.abs(h - hm) <= max(4 * 1.4826 * mad, 1.0)        # camini, antenne, rami
    if tieni.sum() >= R["min_punti"]:
        x, y, z = x[tieni], y[tieni], z[tieni]
    cx, cy = pz.centroid.x, pz.centroid.y
    xl, yl = x - cx, y - cy
    sag = affinity.translate(pz, -cx, -cy)
    ms = L.modelli(xl, yl, z, sag)
    if not _rettangolare(pz) and pz.area >= R["area_forme_complesse"]:
        for f in (padiglione_generale, tetto_a_rettangoli):    # L, T, U, corte (decisioni di Paolo, 21:03 e 21:04)
            m = f(xl, yl, z, sag)
            if m:
                ms.append(m)
    if industriale and _rettangolare(pz) and pz.area >= R["industriali_area_min"]:
        ms += coperture_industriali(xl, yl, z, sag, R)
    if pz.area < R["area_forme_complesse"]:
        ms = [m for m in ms if m.nome not in COMPLESSI]
    m = _scegli(ms, R)
    if m.rmse > R["rmse_max"]:
        # nessuna forma semplice spiega il rilievo: falde lette dal rilievo, quante servono (11/12/2026)
        fr = falde_rilevate(xl, yl, z, sag, dsm.passo, R)
        if fr is not None and fr.rmse <= R["rmse_max"]:
            m = fr
    forma, motivo = NOMI.get(m.nome, m.nome), None
    if forma != "piano" and max(f.pendenza for f in m.falde) < R["pendenza_min"]:
        forma, motivo = "piano", f"pendenza sotto {R['pendenza_min']:g}°"
    if m.rmse > R["rmse_max"]:
        forma, motivo = "piano", "forma non riconosciuta"
    if forma == "padiglione":
        _c, _u, sl, sc = L._rettangolo(sag)
        if sl - sc < R["piramide_colmo"] * sl:
            forma = "piramide"
    qb, qm = R["qualita_buona"], R["qualita_media"]
    qualita = "buona" if (m.rmse <= qb[0] and copertura >= qb[1]) else "media" if (m.rmse <= qm[0] and copertura >= qm[1]) else "bassa"
    base = {"forma": forma, "modello": m.nome, "rmse": round(m.rmse, 3), "qualita": qualita, "punti": int(len(z)),
            "copertura": round(copertura, 2)}
    if motivo:
        base["motivo"] = motivo
    if forma == "piano":
        z0, volumi = volumi_tecnici(pz, *grezzi, dsm.passo, R)
        if not volumi_ok:
            volumi = []
        q = z0 - quota_piede
        out = {**base, "gronda": round(q, 2), "colmo": round(q, 2), "pendenza": 0.0, "azimut": None,
               "falde": [{"poli": pz, "piano": (0.0, 0.0, z0, 0.0, 0.0), "pendenza": 0.0, "orientamento": None}]}
        if volumi:
            out["volumi"] = [{"poli": v["poli"], "alto": round(v["alto"] - quota_piede, 2)} for v in volumi]
        return out
    falde = []
    for f in m.falde:
        reg = affinity.translate(f.regione, cx, cy)
        reg = _poligoni(reg.intersection(pz))
        if reg is None or reg.area < 0.5:
            continue
        falde.append({"poli": reg, "piano": (f.a, f.b, f.c, cx, cy), "pendenza": round(f.pendenza, 1),
                      "orientamento": round(f.orientamento % 360, 1), "area": reg.area})
    if not falde:
        return {**base, "forma": "piano", "motivo": "forma non riconosciuta"}
    zv = [_z_vertici(fa, quota_piede) for fa in falde]
    gronda = min(float(np.min(v)) for v in zv)
    colmo = max(float(np.max(v)) for v in zv)
    princ = max(falde, key=lambda fa: fa["area"])
    return {**base, "gronda": round(gronda, 2), "colmo": round(colmo, 2), "pendenza": princ["pendenza"],
            "azimut": princ["orientamento"], "falde": falde}


def volumi_tecnici(pz, x, y, z, passo: float, R: dict) -> tuple[float, list[dict]]:
    """(quota del piano del tetto, volumi tecnici). Il piano è la mediana dei punti «di tetto» (iterata: le macchine non lo
    alzano); i volumi sono gruppi di pixel vicini sopra il piano di almeno `volumi_altezza_min`, di almeno `volumi_area_min`
    m² e lisci (le chiome sono ruvide), ognuno come scatola (rettangolo minimo se lo riempie per il 70 %, altrimenti la sua
    sagoma semplificata) alta quanto la mediana dei suoi punti."""
    from rasterio.features import shapes
    from rasterio.transform import Affine
    from scipy.ndimage import label
    z0 = float(np.median(z))
    for _ in range(3):
        bassi = z[z < z0 + 0.5]
        if len(bassi):
            z0 = float(np.median(bassi))
    sopra = z - z0 >= R["volumi_altezza_min"]
    if sopra.sum() * passo * passo < R["volumi_area_min"]:
        return z0, []
    c = np.round((x - x.min()) / passo).astype(int)
    r = np.round((y.max() - y) / passo).astype(int)
    H, W = r.max() + 1, c.max() + 1
    m = np.zeros((H, W), bool)
    m[r[sopra], c[sopra]] = True
    zz = np.full((H, W), np.nan)
    zz[r, c] = z
    lab, n = label(m, structure=np.ones((3, 3)))
    tr = Affine(passo, 0, x.min() - passo / 2, 0, -passo, y.max() + passo / 2)
    out = []
    for k in range(1, n + 1):
        sel = lab == k
        if sel.sum() * passo * passo < R["volumi_area_min"]:
            continue
        v = zz[sel]
        if float(np.nanstd(v)) > R["volumi_ruvidezza_max"]:
            continue
        geo = unary_union([shape(g) for g, val in shapes(sel.astype("uint8"), mask=sel, transform=tr) if val])
        rett = geo.minimum_rotated_rectangle
        poli = rett if rett.area > 0 and geo.area / rett.area >= 0.7 else geo.simplify(passo * 0.5)
        poli = _poligoni(poli.intersection(pz))
        if poli is None or poli.area < R["volumi_area_min"] * 0.5:
            continue
        out.append({"poli": poli, "alto": float(np.nanmedian(v))})
    return z0, out


def _scegli(ms: list, R: dict):
    ms = sorted(ms, key=lambda m: m.parametri)
    best = ms[0]
    for m in ms[1:]:
        if m.rmse < best.rmse * (1 - R["migliora_rel"]) and best.rmse - m.rmse > R["migliora_ass"]:
            best = m
    return best


def _anelli(poli) -> list[list[tuple[float, float]]]:
    ps = [poli] if isinstance(poli, Polygon) else [p for p in getattr(poli, "geoms", []) if isinstance(p, Polygon)]
    return [list(orient(p, 1.0).exterior.coords) for p in ps if p.area >= 0.5]


def _z_vertici(fa: dict, quota_piede: float) -> np.ndarray:
    a, b, c, cx, cy = fa["piano"]
    v = np.array([p for an in _anelli(fa["poli"]) for p in an])
    if not len(v):
        return np.array([c - quota_piede])
    return a * (v[:, 0] - cx) + b * (v[:, 1] - cy) + c - quota_piede


# ============================================================================================== appoggio
def _lato_alto(pz, discesa: float) -> list[LineString]:
    """Lati del pezzo rivolti verso la salita della falda (la direzione opposta alla discesa)."""
    az = math.radians((discesa + 180) % 360)
    sx, sy = math.sin(az), math.cos(az)                      # est, nord
    out = []
    for an in _anelli(pz):                                    # antiorario: normale esterna = destra del lato
        for (a, b), (c, d) in zip(an[:-1], an[1:]):
            lung = math.hypot(c - a, d - b)
            if lung < 1.0:
                continue
            nx, ny = (d - b) / lung, -(c - a) / lung
            if nx * sx + ny * sy > 0.7:
                out.append(LineString([(a, b), (c, d)]))
    return out


def appoggiata(pz, tetto: dict, vicini: list[tuple], R: dict) -> dict | None:
    """Se il lato alto di una falda sola tocca (per `appoggio_contatto` della sua lunghezza) un vicino che arriva almeno al
    colmo meno la tolleranza: {lato, vicino}; altrimenti None. `vicini` = [(poligono metrico, altezza, nome)]."""
    lati = _lato_alto(pz, tetto["azimut"])
    tot = sum(l.length for l in lati)
    if not lati or tot < 1.0:
        return None
    for poli, h, nome in vicini:
        if h is None or h < tetto["colmo"] - R["appoggio_tolleranza"]:
            continue
        vic = poli.buffer(R["appoggio_distanza"])
        tocca = sum(l.intersection(vic).length for l in lati)
        if tocca >= R["appoggio_contatto"] * tot:
            return {"lato": round((tetto["azimut"] + 180) % 360, 1), "vicino": nome}
    return None


# ============================================================================================== cella
def forme(dtm_path, dsm_path, edifici: list[dict], crs: str | None = None, misure: dict | None = None,
          tecnica: str | None = None, fonte: str | None = None, anno=None, foto=None, scadenza: float | None = None,
          conteggi: dict | None = None) -> dict[int, dict]:
    """{fid: tetto} per le sagome (geom WGS84) della cella sui due raster. `misure` = risultato di `dbsn.misura` (quota al
    piede e altezza dei vicini). Le sagome senza pixel utili non compaiono.

    (31/12/2026) `foto` = funzione che dà le tessere dell'ortofoto (`tetti_stimati.innesta`): i pezzi «forma non riconosciuta» con
    le tegole prendono le falde stimate da ortofoto e LiDAR. Senza `foto`, o con l'interruttore spento, tutto come prima.
    `scadenza` = istante (time.monotonic) entro cui finire; `conteggi` riceve gli esiti."""
    from shapely.strtree import STRtree
    if not edifici:
        return {}
    R = regole(tecnica)
    misure = misure or {}
    lon0 = edifici[0]["geom"].representative_point().x
    dsm, dtm, avanti, indietro = griglie(dtm_path, dsm_path, crs, lon0)
    metr = []
    for e in edifici:
        try:
            g = transform(avanti, e["geom"]).buffer(0)
        except Exception:   # noqa: BLE001
            g = None
        metr.append(g if g is not None and not g.is_empty else None)
    validi = [(i, g) for i, g in enumerate(metr) if g is not None]
    albero = STRtree([g for _i, g in validi]) if validi else None
    out = {}
    lavori = []
    for i, e in enumerate(edifici):
        g = metr[i]
        if g is None:
            continue
        try:
            l = _pezzi_edificio(e, g, dsm, dtm, R, misure)
        except Exception as ex:   # noqa: BLE001 - una sagoma storta non ferma la cella
            log.warning("tetto della sagoma %s: %s", e.get("fid"), ex)
            continue
        if l:
            lavori.append({**l, "e": e, "g": g})
    if foto is not None and tecnica != "fotogrammetria":
        from . import tetti_stimati as TS
        if TS.acceso():
            try:
                esiti = TS.innesta(lavori, dsm, _sistema(dtm_path, crs, lon0), foto, scadenza)
                if conteggi is not None:
                    conteggi.update(esiti)
            except Exception as ex:   # noqa: BLE001 - la stima è un di più: restano i tetti del rilievo
                log.warning("tetti stimati: %s", ex)
    for l in lavori:
        e, g = l["e"], l["g"]
        try:
            r = _componi(l, g, R, misure, edifici, validi, albero, indietro)
        except Exception as ex:   # noqa: BLE001 - una sagoma storta non ferma la cella
            log.warning("tetto della sagoma %s: %s", e.get("fid"), ex)
            continue
        if r:
            r["fonte"], r["anno"] = fonte, anno
            out[e["fid"]] = r
    return out


def _sistema(dtm_path, crs: str | None, lon0: float) -> str:
    """Il sistema metrico di `griglie`: quello dei raster, o UTM se i raster sono in gradi."""
    import rasterio
    from pyproj import CRS
    with rasterio.open(dtm_path) as a:
        c = crs or (a.crs.to_string() if a.crs else "EPSG:4326")
    return f"EPSG:{32632 if lon0 < 12 else 32633}" if CRS.from_user_input(c).is_geographic else c


def _pezzi_edificio(e, g, dsm, dtm, R, misure) -> dict | None:
    """Prima parte: i pezzi della sagoma col tetto di ognuno. {quota, h (altezza mediana), risultati: [(pezzo, tetto)]}."""
    v = misure.get(e["fid"]) or {}
    quota = v.get("quota")
    if quota is None:
        x, y, rr, cc = _campiona(g, dsm, 0.0)
        t = dtm.z[rr, cc] if len(x) else np.empty(0)
        t = t[np.isfinite(t)]
        if not len(t):
            return None
        quota = float(np.median(t))
    ps = pezzi(g, dsm, dtm, R)
    res = residenziale(e)
    ind = str(e.get("edi_uso") or "")[:2] in R["usi_industriali"]
    intero = None
    if ind and _rettangolare(g) and g.area >= R["industriali_area_min"]:
        # capannone: i salti degli shed non devono dividere la sagoma; prima si prova la copertura intera
        r0 = adatta(g, dsm, dtm, quota, R, volumi_ok=True, industriale=True)
        if r0.get("forma") in ("shed", "capanne_ripetute", "botte", "botti_ripetute"):
            intero = [(g, r0)]
    risultati = intero or [(pz, adatta(pz, dsm, dtm, quota, R, volumi_ok=not res, industriale=ind)) for pz in ps]
    if all(r.get("gronda") is None for _pz, r in risultati):
        return None
    _x, _y, rr, cc = _campiona(g, dsm, 1.0)
    h = dsm.z[rr, cc] - dtm.z[rr, cc]
    h = h[np.isfinite(h)]
    return {"quota": quota, "h": float(np.median(h)) if len(h) > 5 else None, "risultati": risultati}


def _componi(l: dict, g, R, misure, edifici, validi, albero, indietro) -> dict | None:
    """Seconda parte: appoggi, JSON dei pezzi e valori della sagoma intera."""
    quota, risultati = l["quota"], l["risultati"]
    # vicini per la falda appoggiata: gli altri pezzi della stessa sagoma e le sagome della cella che la toccano
    vicini_ed = []
    if albero is not None:
        for j in albero.query(g.buffer(1.0)):
            k, gv = validi[int(j)]
            if gv is g:
                continue
            vicini_ed.append((gv, (misure.get(edifici[k]["fid"]) or {}).get("h")))
    pezzi_out = []
    for n, (pz, r) in enumerate(risultati):
        if r.get("forma") == "una_falda" and not r.get("stima") and pz.area >= R["area_forme_complesse"]:
            vic = [(q, rq.get("colmo"), f"pezzo {m + 1}") for m, (q, rq) in enumerate(risultati) if m != n]
            vic += [(gv, hv, "edificio vicino") for gv, hv in vicini_ed]
            a = appoggiata(pz, r, vic, R)
            if a:
                r["forma"] = "una_falda_appoggiata"
                r["appoggio"] = a
        pezzi_out.append(_serializza(pz, r, quota, indietro))
    pezzi_out = [p for p in pezzi_out if p]
    if not pezzi_out:
        return None
    aree = [p["_area"] for p in pezzi_out]
    princ = pezzi_out[int(np.argmax(aree))]
    gr = [p["gronda"] for p in pezzi_out if p.get("gronda") is not None]
    out = {"forma": princ["forma"] if len(pezzi_out) == 1 else "composto",
           "gronda": round(float(np.average(gr, weights=[p["_area"] for p in pezzi_out if p.get("gronda") is not None])), 2) if gr else None,
           "colmo": max(p["colmo"] for p in pezzi_out if p.get("colmo") is not None) if gr else None,
           "pendenza": princ.get("pendenza"), "azimut": princ.get("azimut"), "qualita": princ.get("qualita"),
           "rmse": princ.get("rmse"), "falde": [f for p in pezzi_out for f in p["falde"]]}
    vol = [v for p in pezzi_out for v in p.get("volumi", [])]
    if vol:
        out["volumi"] = vol
    if len(pezzi_out) == 1:
        for k in ("motivo", "appoggio", *CAMPI_STIMA):
            if princ.get(k) is not None:
                out[k] = princ[k]
    else:
        out["pezzi"] = [{k: v for k, v in p.items() if not k.startswith("_") and k not in ("origine", "foto")} for p in pezzi_out]
        if any(p.get("nota") for p in pezzi_out):
            out["nota"] = next(p["nota"] for p in pezzi_out if p.get("nota"))
    stimati = [p for p in pezzi_out if p.get("stima")]
    if stimati:
        da = {f.get("pendenza_da") for p in stimati for f in p["falde"] if f.get("pendenza_da")}
        out["stimato"] = {"pezzi": len({p["gruppo"] for p in stimati}), "parti": len(stimati), "origine": stimati[0]["origine"],
                          "fiducia": min(p["fiducia"] for p in stimati), "pendenza_da": da.pop() if len(da) == 1 else "LiDAR e stima",
                          "foto": stimati[0].get("foto")}
        # com'era prima della stima: serve a spegnerla senza rifare la cella (tetti_stimati.spegni)
        prima = []
        for n, (pz, r) in l.get("prima", {}).items():
            q = _serializza(pz, {k: v for k, v in r.items() if k not in ("nota", "stima_esito")}, quota, indietro)
            if q:
                prima.append({**{k: v for k, v in q.items() if not k.startswith("_")}, "gruppo": n, "area": round(pz.area, 1)})
        out["senza_stima"] = prima
    return out


# campi dei tetti stimati e della nota (31/12/2026, tetti_stimati.py): dal pezzo al JSON
CAMPI_STIMA = ("origine", "stima", "fiducia", "pendenza_da", "nota", "manto", "stima_esito", "foto", "gruppo")


def _serializza(pz, r: dict, quota: float, indietro) -> dict | None:
    """Pezzo → dizionario JSON: sagoma in lon/lat, falde come anelli 3D [lon, lat, z sopra la quota al piede]."""
    falde = []
    for fa in r.get("falde") or []:
        a, b, c, cx, cy = fa["piano"]
        for an in _anelli(fa["poli"]):
            xs = np.array([p[0] for p in an]); ys = np.array([p[1] for p in an])
            zs = a * (xs - cx) + b * (ys - cy) + c - quota
            lo, la = indietro(xs, ys)
            falde.append({"anello": [[round(float(p), 7), round(float(q), 7), round(float(w), 2)] for p, q, w in zip(lo, la, zs)],
                          "pendenza": fa["pendenza"], "orientamento": fa["orientamento"],
                          **({"pendenza_da": fa["pendenza_da"]} if fa.get("pendenza_da") else {})})
    if not falde and r.get("gronda") is not None:
        for an in _anelli(pz):
            xs = np.array([p[0] for p in an]); ys = np.array([p[1] for p in an])
            lo, la = indietro(xs, ys)
            falde.append({"anello": [[round(float(p), 7), round(float(q), 7), r["gronda"]] for p, q in zip(lo, la)],
                          "pendenza": 0.0, "orientamento": None})
    volumi = []
    for v in r.get("volumi") or []:
        for an in _anelli(v["poli"]):
            lo, la = indietro(np.array([p[0] for p in an]), np.array([p[1] for p in an]))
            volumi.append({"anello": [[round(float(p), 7), round(float(q), 7)] for p, q in zip(lo, la)],
                           "base": r["gronda"], "alto": v["alto"]})
    an = _anelli(pz)
    if not an:
        return None
    lo, la = indietro(np.array([p[0] for p in an[0]]), np.array([p[1] for p in an[0]]))
    out = {k: r[k] for k in ("forma", "gronda", "colmo", "pendenza", "azimut", "qualita", "rmse", "motivo", "appoggio", *CAMPI_STIMA) if r.get(k) is not None}
    out["anello"] = [[round(float(p), 7), round(float(q), 7)] for p, q in zip(lo, la)]
    out["falde"] = falde
    if volumi:
        out["volumi"] = volumi
    out["_area"] = pz.area
    return out


def in_json(t: dict | None) -> str | None:
    return json.dumps(t, separators=(",", ":"), ensure_ascii=False) if t else None
