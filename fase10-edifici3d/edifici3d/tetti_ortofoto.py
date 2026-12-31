"""Indizi sulla forma dei tetti dall'ortofoto (31/12/2026), usati da `tetti_stimati.py`; regole in `fonti/tetti_ortofoto.toml`.

L'ortofoto porta un'informazione che il rilievo non ha (colore del manto, linee di colmo a 20 cm, anno più recente), ma
**non misura l'inclinazione**: la luminosità di una falda dipende insieme da pendenza, orientamento, sole, materiale e
sporco. Da qui escono solo indizi dichiarati come tali:

1. `allinea`   scarto fra la foto e la sagoma (per edificio, tenuto vicino allo scarto della cella): i tetti sono spostati
               perché l'ortofoto è corretta sul terreno, non sulla quota del tetto;
2. `materiale` classe del manto dal colore (Lab) dei pixel della sagoma ristretta, con regole leggibili;
3. `colmo`     direzione del colmo dal contrasto di luminosità fra i due lati di una linea, provata lungo i due assi del
               rettangolo minimo;
4. `indizi`    tutto insieme per una sagoma;
5. `ipotesi`   capanna dichiarata come stima dove il DSM non c'è (interruttore a parte, spento).

Asimmetria importante: le tegole dicono «a falde» (92 su 92 nelle etichette, 106 su 111 in quelle di OpenStreetMap); un manto
grigio o chiaro **non** dice «piano» (a Bolzano e Trento molti tetti a falde sono grigi): in quel caso non si dice nulla.

Solo numpy, scipy e shapely (già nell'immagine): niente rete neurale, niente GPU.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

FILE_REGOLE = Path(__file__).resolve().parent.parent / "fonti" / "tetti_ortofoto.toml"


@lru_cache(maxsize=2)
def regole() -> dict:
    import tomllib
    return tomllib.loads(FILE_REGOLE.read_text(encoding="utf-8"))


@dataclass
class Foto:
    """Ortofoto in un sistema metrico: `lab` (righe, colonne, 3), angolo in alto a sinistra e passo in metri."""
    lab: np.ndarray
    x0: float
    y1: float
    passo: float


def rgb_in_lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB 0–255 (…, 3) → CIE Lab (D65). Formule standard, senza dipendenze."""
    c = np.asarray(rgb, dtype="float32") / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]], dtype="float32")
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883], dtype="float32")
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def campiona(foto: Foto, x, y) -> np.ndarray:
    """Lab dei punti (vicino più vicino); NaN fuori dalla foto."""
    c = np.floor((np.asarray(x) - foto.x0) / foto.passo).astype(int)
    r = np.floor((foto.y1 - np.asarray(y)) / foto.passo).astype(int)
    ok = (c >= 0) & (r >= 0) & (c < foto.lab.shape[1]) & (r < foto.lab.shape[0])
    out = np.full((len(c), 3), np.nan, dtype="float32")
    out[ok] = foto.lab[r[ok], c[ok]]
    return out


def punti(g, passo: float = 0.4, rientro: float = 0.0):
    """Punti a griglia dentro la sagoma ristretta di `rientro` m (se la ristretta è vuota: la sagoma)."""
    import shapely
    s = g.buffer(-rientro) if rientro else g
    if s.is_empty:
        s = g
    x0, y0, x1, y1 = s.bounds
    gx, gy = np.meshgrid(np.arange(x0 + passo / 2, x1, passo), np.arange(y0 + passo / 2, y1, passo))
    gx, gy = gx.ravel(), gy.ravel()
    d = shapely.contains_xy(s, gx, gy)
    return gx[d], gy[d]


# ================================================================================================ riallineamento
def bordi(foto: Foto, sigma: float = 0.4) -> np.ndarray:
    """Gradiente (d/dx verso est, d/dy verso nord) di L, a e b dopo una sfocatura di `sigma` m: (righe, colonne, 3, 2)."""
    from scipy.ndimage import gaussian_filter
    s = sigma / foto.passo
    out = np.empty((*foto.lab.shape, 2), dtype="float32")
    for k in range(3):
        c = foto.lab[..., k]
        out[..., k, 0] = gaussian_filter(c, s, order=(0, 1))
        out[..., k, 1] = -gaussian_filter(c, s, order=(1, 0))
    return out


def _contorno(g, passo: float = 0.5):
    """Punti sul perimetro (anche dei cortili) con la normale."""
    ps = [g] if g.geom_type == "Polygon" else [p for p in g.geoms if p.geom_type == "Polygon"]
    X, Y, NX, NY = [], [], [], []
    for p in ps:
        for an in (p.exterior, *p.interiors):
            cs = np.asarray(an.coords)[:, :2]
            for (a, b), (c, d) in zip(cs[:-1], cs[1:]):
                lung = math.hypot(c - a, d - b)
                n = int(lung / passo)
                if n < 1:
                    continue
                t = (np.arange(n) + 0.5) / n
                X.append(a + t * (c - a)); Y.append(b + t * (d - b))
                NX.append(np.full(n, (d - b) / lung)); NY.append(np.full(n, -(c - a) / lung))
    if not X:
        return (np.empty(0),) * 4
    return tuple(np.concatenate(v) for v in (X, Y, NX, NY))


def _punteggi(foto: Foto, grad: np.ndarray, contorno, dx, dy) -> np.ndarray:
    """Gradiente medio della foto attraverso il perimetro spostato di ognuno degli scarti (dx, dy) (vettori)."""
    x, y, nx, ny = contorno
    H, W = foto.lab.shape[:2]
    dx, dy = np.asarray(dx, float)[:, None], np.asarray(dy, float)[:, None]
    c = np.clip(((x + dx - foto.x0) / foto.passo).astype(int), 0, W - 1)
    r = np.clip(((foto.y1 - (y + dy)) / foto.passo).astype(int), 0, H - 1)
    G = grad[r, c]                                                 # (scarti, punti, 3 canali, 2)
    v = np.abs(G[..., 0] * nx[:, None] + G[..., 1] * ny[:, None]).sum(axis=-1)
    return np.minimum(v, 12.0).mean(axis=1)                        # un bordo fortissimo (ombra) non decide da solo


def scarto_zona(foto: Foto, sagome: list, altezze: list, R: dict | None = None) -> dict:
    """{kx, ky, sicurezza, edifici, valido}: di quanto si sposta un tetto nella foto per ogni metro di altezza.

    L'ortofoto è raddrizzata sul terreno: un tetto alto h appare spostato di h · k, con k quasi uguale per i tetti vicini
    (direzione che si allontana dal punto sotto l'aereo). Uno scarto cercato edificio per edificio si aggancia all'ombra o
    al marciapiede; qui si cerca **un solo k per la zona** (qualche centinaio di metri), quello che posa meglio tutte le
    sagome insieme. `sicurezza` = distacco dal miglior k lontano almeno `k_lontano`, in deviazioni standard: sotto
    `sicurezza_min` (di solito passa di lì la giunzione fra due fotogrammi) la zona non è valida e la foto non si usa."""
    R = R or regole()["allineamento"]
    grad = bordi(foto)
    kk = np.arange(-R["k_massimo"], R["k_massimo"] + 1e-9, R["k_passo"])
    KX, KY = (m.ravel() for m in np.meshgrid(kk, kk))
    tot, n = np.zeros(len(KX)), 0
    for g, h in zip(sagome, altezze):
        if h is None or not np.isfinite(h) or h < R["altezza_min"]:
            continue                                               # i bassi si spostano poco: non dicono k
        c = _contorno(g)
        if len(c[0]) < 16:
            continue
        s = _punteggi(foto, grad, c, h * KX, h * KY)
        tot += (s - s.mean()) / (s.std() + 1e-6)
        n += 1
    if n < R["edifici_min"]:
        return {"kx": 0.0, "ky": 0.0, "sicurezza": 0.0, "edifici": n, "valido": False}
    i = int(tot.argmax())
    lontani = np.hypot(KX - KX[i], KY - KY[i]) >= R["k_lontano"]
    sic = float((tot[i] - tot[lontani].max()) / (tot.std() + 1e-6))
    return {"kx": round(float(KX[i]), 3), "ky": round(float(KY[i]), 3), "sicurezza": round(sic, 2), "edifici": n,
            "valido": sic >= R["sicurezza_min"]}


def sposta(g, h: float, zona: dict):
    """La sagoma posata sul tetto della foto."""
    from shapely import affinity
    return affinity.translate(g, h * zona["kx"], h * zona["ky"])


# ================================================================================================ materiale
def classi_pixel(lab: np.ndarray, R: dict) -> np.ndarray:
    """Classe di ogni pixel: 0 ombra, 1 tegola, 2 vegetazione, 3 blu scuro (pannelli o vetro), 4 chiaro, 5 grigio."""
    Lu, a, b = lab[:, 0], lab[:, 1], lab[:, 2]
    croma = np.hypot(a, b)
    tinta = np.degrees(np.arctan2(b, a))
    out = np.full(len(lab), 5)
    out[Lu >= R["chiaro_l"]] = 4
    out[(tinta >= R["tegola_tinta"][0]) & (tinta <= R["tegola_tinta"][1]) & (croma >= R["tegola_croma"])] = 1
    out[(a <= R["verde_a"]) & (b >= R["verde_b"])] = 2
    out[(b <= R["blu_b"]) & (Lu < R["blu_l"])] = 3
    out[Lu < R["ombra_l"]] = 0
    return out


NOMI_CLASSI = ("in_ombra", "tegole_coppi", "vegetazione", "blu_scuro", "chiaro", "grigio")


def materiale(lab: np.ndarray, R: dict | None = None) -> dict:
    """{classe, quota (frazione dei pixel al sole della classe scelta), ombra, quote} dai pixel della sagoma ristretta."""
    R = R or regole()["materiale"]
    lab = lab[np.isfinite(lab).all(axis=1)]
    if len(lab) < R["pixel_min"]:
        return {"classe": "non_letto", "quota": 0.0, "ombra": 0.0, "quote": {}}
    q = np.bincount(classi_pixel(lab, R), minlength=6) / len(lab)
    if q[0] > R["ombra_max"]:
        return {"classe": "in_ombra", "quota": round(float(q[0]), 2), "ombra": round(float(q[0]), 2), "quote": {}}
    s = q[1:] / max(1 - q[0], 1e-6)
    i = int(s.argmax())
    classe = NOMI_CLASSI[i + 1] if s[i] >= R["quota_min"] else "misto"
    if s[0] >= R["tegola_quota"]:
        classe, i = "tegole_coppi", 0
    return {"classe": classe, "quota": round(float(s[i]), 2), "ombra": round(float(q[0]), 2),
            "quote": {n: round(float(v), 2) for n, v in zip(NOMI_CLASSI[1:], s)}}


# ================================================================================================ colmo
def colmo(x, y, lab: np.ndarray, g, R: dict | None = None) -> dict:
    """Direzione del colmo dal contrasto fra i due lati di una linea parallela a un asse del rettangolo minimo.

    Per ogni asse la linea si prova a più distanze dal centro; `forza` = quota della varianza di L spiegata dai due lati
    (0 = tetto uniforme, 1 = due falde nettissime). {asse: lungo|corto, azimut 0–180, forza, forza_altro, scarto, chiaro}
    dove `chiaro` è l'azimut verso cui guarda la falda più luminosa."""
    from . import lidar as L
    R = R or regole()["colmo"]
    centro, u, sl, sc = L._rettangolo(g)
    Lu = lab[:, 0]
    ok = np.isfinite(Lu) & (Lu >= R["ombra_l"])
    if ok.sum() < R["pixel_min"]:
        return {"asse": None}
    x, y, Lu = np.asarray(x)[ok] - centro[0], np.asarray(y)[ok] - centro[1], Lu[ok]
    lo, hi = np.percentile(Lu, [3, 97])                            # camini, lucernari
    Lu = np.clip(Lu, lo, hi)
    var = float(Lu.var()) + 1e-6
    ris = []
    for nome, asse, semi in (("lungo", u, sc), ("corto", (-u[1], u[0]), sl)):
        n = (-asse[1], asse[0])
        t = (x * n[0] + y * n[1]) / semi
        best = (0.0, 0.0, 0.0)
        for o in np.arange(-R["scarto_max"], R["scarto_max"] + 1e-9, 0.05):
            s = t > o
            p = s.mean()
            if p < 0.2 or p > 0.8:
                continue
            d = float(Lu[s].mean() - Lu[~s].mean())
            e = p * (1 - p) * d * d / var
            if e > best[0]:
                best = (e, float(o), d)
        e, o, d = best
        v = n if d > 0 else (-n[0], -n[1])
        ris.append({"asse": nome, "azimut": round(math.degrees(math.atan2(asse[0], asse[1])) % 180, 1), "forza": round(e, 3),
                    "scarto": round(o * semi, 2), "salto": round(abs(d), 1),
                    "chiaro": round(math.degrees(math.atan2(v[0], v[1])) % 360, 1)})
    a, b = sorted(ris, key=lambda r: -r["forza"])
    return {**a, "forza_altro": b["forza"]}


# ================================================================================================ insieme
def indizi(foto: Foto, g, altezza: float, zona: dict, R: dict | None = None) -> dict | None:
    """Indizi della foto per una sagoma (metri, sistema della foto); None se lo scarto della zona non è affidabile."""
    R = R or regole()
    if not zona.get("valido") or altezza is None or not np.isfinite(altezza):
        return None
    p = sposta(g, altezza, zona)
    x, y = punti(p, 0.4, R["materiale"]["rientro"])
    lab = campiona(foto, x, y)
    m = materiale(lab, R["materiale"])
    out = {"materiale": m["classe"], "quota": m["quota"], "ombra": m["ombra"]}
    if m["classe"] == "tegole_coppi":
        out["falde_probabili"] = True                              # mai False: il grigio non dice «piano»
    c = colmo(x, y, lab, p, R["colmo"])
    if c.get("asse") and c["forza"] >= R["colmo"]["forza_min"]:
        out["colmo"] = {k: c[k] for k in ("asse", "azimut", "forza")}
    return out


def ipotesi(g, ind: dict | None, R: dict | None = None) -> dict | None:
    """Dove il DSM non c'è: capanna col colmo letto nella foto e pendenza **dichiarata come stima**. Solo con tegole, colmo
    netto e pianta rettangolare (stessa regola di `tetti_dsm`), e solo se `[ipotesi] attiva` è vero."""
    from . import lidar as L
    from .tetti_dsm import _rettangolare
    R = R or regole()
    I = R["ipotesi"]
    if not I["attiva"] or not ind or not ind.get("falde_probabili") or "colmo" not in ind or not _rettangolare(g):
        return None
    _c, _u, sl, sc = L._rettangolo(g)
    semi = sc if ind["colmo"]["asse"] == "lungo" else sl
    return {"forma": "capanna", "stima": True, "azimut_colmo": ind["colmo"]["azimut"], "pendenza": I["pendenza"],
            "pendenza_intervallo": I["intervallo"], "salita": round(semi * math.tan(math.radians(I["pendenza"])), 2),
            "motivo": "colmo dall'ortofoto, pendenza stimata dal manto di tegole"}
