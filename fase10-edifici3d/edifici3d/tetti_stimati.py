"""Falde principali **stimate** da ortofoto e LiDAR (31/12/2026, decisione di Paolo delle 20:48; acceso con soglia 0,6).

Solo per i pezzi che `tetti_dsm` lascia «piano, forma non riconosciuta» e che nella foto hanno tegole o coppi
(`tetti_ortofoto`). Le forme riconosciute dal rilievo e le soglie `segmenta_*` non cambiano.

1. **ipotesi**: ogni parte della pianta può avere una falda, una capanna (colmo su uno dei due assi, anche fuori centro), un
   padiglione, un padiglione a una testa o essere piana; la pianta si taglia con rette parallele ai lati, al più in
   `parti_max` parti, solo se il taglio conviene. Abbaini, camini e lucernari non hanno ipotesi: restano fuori;
2. **costo congiunto**: scarto robusto dalle quote del LiDAR più scarto fra la luminosità della foto e quella attesa per il
   verso delle falde con il sole del volo (`sole_dai_tetti`, misurato sui tetti già riconosciuti della stessa cella). La foto
   da sola non basta: le zone di colore non battono una divisione a caso;
3. **pendenza**: dal LiDAR se cade nell'intervallo plausibile, altrimenti il valore di stima del TOML; il colmo non supera mai
   i massimi del rilievo oltre una tolleranza;
4. **fiducia** da 0 a 1: sotto la soglia il tetto resta piano con la nota NOTA;
5. **innesto** (`innesta`, chiamato da `tetti_dsm.forme` nella misura della cella): tessere della foto dal proxy, calcolo in un
   **processo a parte** a bassa priorità, con tempo massimo; quello che non fa in tempo resta piano, con l'esito scritto.
   `spegni` riporta al piano le stime già salvate quando l'interruttore è spento.

Ogni parte è un tetto concavo: z = c + tan(p) · min_i(o_i − d_i · (x, y)), con d_i verso di discesa della falda i.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time

import numpy as np

from . import tetti_ortofoto as TO

log = logging.getLogger(__name__)
ORIGINE = "tetto stimato da ortofoto e LiDAR"
NOTA = "tetto probabilmente a falde (tegole nell'ortofoto), forma non ricostruita"


def acceso(R: dict | None = None) -> bool:
    """Interruttore unico: TETTI_STIMATI dell'ambiente (se c'è), altrimenti `[stimati] attiva` del TOML."""
    v = os.environ.get("TETTI_STIMATI", "").strip().lower()
    if v:
        return v not in ("false", "0", "no", "spento")
    try:
        return bool((R or TO.regole()["stimati"])["attiva"])
    except Exception:   # noqa: BLE001 - TOML assente (immagine vecchia): spento
        return False


def luminanza(lab: np.ndarray) -> np.ndarray:
    """L di Lab → luminanza lineare (la legge della luce vale su questa, non su L)."""
    Lu = np.asarray(lab)[:, 0]
    return np.where(Lu > 8, ((Lu + 16) / 116) ** 3, Lu / 903.3)


def sole_dai_tetti(gruppi: list, R: dict | None = None) -> dict:
    """{gx, gy, azimut, tetti, valido} dai tetti già riconosciuti dal rilievo nella stessa foto. `gruppi` = per ogni tetto la
    lista delle falde (pendenza °, verso di discesa °, luminanza mediana, area). Dentro un tetto:
    Y / Y medio = 1 + tan(p) · (g · d). Minima somma
    degli scarti assoluti: con i minimi quadrati bastano poche falde sbagliate per girare il sole di 40°. Conviene dare solo
    tetti di tegole."""
    R = R or TO.regole()["stimati"]
    A, B, n = [], [], 0
    for fs in gruppi:
        if len(fs) < 2:
            continue
        q = np.array([f[:4] for f in fs], dtype=float)
        k, az, w = np.tan(np.radians(q[:, 0])), np.radians(q[:, 1]), q[:, 3]
        N = np.column_stack([k * np.sin(az), k * np.cos(az)])
        A.append(N - np.average(N, axis=0, weights=w))
        B.append(q[:, 2] / np.average(q[:, 2], weights=w) - 1)
        n += 1
    if n < R["sole_tetti_min"]:
        return {"gx": 0.0, "gy": 0.0, "azimut": None, "tetti": n, "valido": False}
    A, B = np.concatenate(A), np.concatenate(B)
    g, err = None, np.inf
    for a0 in np.radians(np.arange(90, 271, 30)):                    # somma degli scarti minima, da più direzioni di partenza
        h = 0.7 * np.array([math.sin(a0), math.cos(a0)])
        for _ in range(30):
            w = 1 / np.maximum(np.abs(B - A @ h), 0.02)
            h = np.linalg.solve((A * w[:, None]).T @ A + 1e-9 * np.eye(2), (A * w[:, None]).T @ B)
        e = float(np.abs(B - A @ h).sum())
        if e < err:
            g, err = h, e
    az = math.degrees(math.atan2(g[0], g[1])) % 360
    # il sole a mezzogiorno sta a sud: fuori da est–sud–ovest la stima è sbagliata
    return {"gx": round(float(g[0]), 3), "gy": round(float(g[1]), 3), "azimut": round(az, 0), "tetti": n,
            "valido": bool(90 <= az <= 270 and np.hypot(*g) >= R["sole_forza_min"])}


# ================================================================================================ ipotesi di una parte
def assi(g) -> list[float]:
    """Direzioni (radianti, 0–90°) dei lati della pianta, pesate con la lunghezza; la seconda solo se lontana almeno 15°."""
    ps = [g] if g.geom_type == "Polygon" else list(g.geoms)
    a, w = [], []
    for p in ps:
        c = np.asarray(p.simplify(0.4).exterior.coords)[:, :2]
        d = np.diff(c, axis=0)
        a.append(np.arctan2(d[:, 1], d[:, 0]) % (math.pi / 2)); w.append(np.hypot(d[:, 0], d[:, 1]))
    a, w = np.concatenate(a), np.concatenate(w)
    bins = np.radians(np.arange(0, 90, 2.0))
    diff = np.abs((bins[:, None] - a + math.pi / 4) % (math.pi / 2) - math.pi / 4)
    s = (np.maximum(0, 1 - diff / math.radians(6)) * w).sum(axis=1)
    i = int(s.argmax())

    def fine(b):
        dd = (a - b + math.pi / 4) % (math.pi / 2) - math.pi / 4
        k = np.abs(dd) < math.radians(6)
        return float(b + np.average(dd[k], weights=w[k])) if k.any() else float(b)
    out = [fine(bins[i])]
    lontane = np.abs((bins - bins[i] + math.pi / 4) % (math.pi / 2) - math.pi / 4) >= math.radians(15)
    j = int(np.where(lontane, s, -1).argmax())
    if s[j] >= 0.6 * s[i]:
        out.append(fine(bins[j]))
    return out


def _ipotesi(x, y, direzioni, R) -> list[tuple[str, np.ndarray]]:
    """[(nome, falde)] con falde = righe (dx, dy, o): altezza di una falda = o − dx·x − dy·y per pendenza unitaria."""
    out = [("piano", np.zeros((0, 3)))]
    for th in direzioni:
        u, v = np.array([math.cos(th), math.sin(th)]), np.array([-math.sin(th), math.cos(th)])
        s, t = x * u[0] + y * u[1], x * v[0] + y * v[1]
        s0, s1 = np.percentile(s, [1, 99]); t0, t1 = np.percentile(t, [1, 99])
        ms, mt = (s0 + s1) / 2, (t0 + t1) / 2
        F = lambda d, o: (d[0], d[1], o)                             # noqa: E731
        for d, o in ((u, s1), (-u, -s0), (v, t1), (-v, -t0)):
            out.append(("una_falda", np.array([F(d, o)])))
        for d, m, semi in ((v, mt, (t1 - t0) / 2), (u, ms, (s1 - s0) / 2)):
            for f in R["colmo_scarti"]:
                c = m + f * semi
                out.append(("capanna", np.array([F(d, c), F(-d, -c)])))      # quota 0 al colmo
        # padiglioni: quattro falde (o tre, con una testa a timpano), quota 0 alla gronda
        quattro = [F(u, s1), F(-u, -s0), F(v, t1), F(-v, -t0)]
        out.append(("padiglione", np.array(quattro)))
        for k in range(4):
            out.append(("padiglione_testa", np.array([q for i, q in enumerate(quattro) if i != k])))
    return out


def _altezza(falde, x, y):
    """(altezza per pendenza unitaria, indice della falda) nei punti."""
    if not len(falde):
        return np.zeros(len(x)), np.zeros(len(x), int)
    H = falde[:, 2][:, None] - falde[:, 0][:, None] * x - falde[:, 1][:, None] * y
    i = H.argmin(axis=0)
    return H[i, np.arange(len(x))], i


def _mediane(M):
    """Mediana di ogni riga (valore centrale basso: basta e costa un ordinamento parziale solo)."""
    k = (M.shape[1] - 1) // 2
    return np.partition(M, k, axis=1)[:, k]


def _migliore(pl, pf, direzioni, g, R, pesi):
    """L'ipotesi migliore per una parte: (costo, nome, falde, c, tan, dal_lidar, costo_lidar, costo_foto). Tutte le ipotesi
    insieme in matrici ipotesi × punti: è il passo che si ripete per ogni taglio provato (circa 5 volte più svelto che una
    alla volta)."""
    x, y = (pl[0], pl[1]) if len(pl[0]) >= 8 else (pf[0], pf[1])
    ip = _ipotesi(x, y, direzioni, R)
    n = len(ip)
    P = np.zeros((n, 4, 3))
    P[:, :, 2] = 1e9                                                 # falde che non ci sono: mai le più basse
    for i, (_nome, f) in enumerate(ip):
        P[i, :len(f)] = f if len(f) else 0
    P[0, 0] = 0.0                                                    # piano: altezza 0 ovunque
    k = np.full(n, math.tan(math.radians(R["pendenza"])))
    k[0] = 0.0
    dal = np.zeros(n, bool)
    z = pl[2]
    cl, c = np.full(n, 4.0), np.zeros(n)
    if len(z):
        H = (P[:, :, 2, None] - P[:, :, 0, None] * pl[0] - P[:, :, 1, None] * pl[1]).min(axis=1)
        if pesi[0] > 0 and len(z) >= 6:
            u = np.ones(H.shape, bool)
            kk = np.zeros(n)
            for _ in range(3):                                       # pendenza ai minimi quadrati, tolti i punti lontani
                m = u.sum(axis=1)
                hm, zm = (H * u).sum(axis=1) / m, (z * u).sum(axis=1) / m
                a = (H - hm[:, None]) * u
                va = (a * a).sum(axis=1)
                kk = np.where(va > 1e-6, (a * (z - zm[:, None])).sum(axis=1) / np.maximum(va, 1e-6), 0.0)
                e = z - kk[:, None] * H
                e = np.abs(e - _mediane(e)[:, None])
                u = e <= np.maximum(2.5 * 1.4826 * _mediane(e), 0.3)[:, None]
            lo, hi = (math.tan(math.radians(q)) for q in R["intervallo"])
            dal = (kk >= lo) & (kk <= hi)
            dal[0] = False
            k = np.where(dal, kk, k)
        r = z - k[:, None] * H
        c = _mediane(r)
        cl = np.minimum(((r - c[:, None]) / R["sigma_lidar"]) ** 2, 9).mean(axis=1)
    cf = np.zeros(n)
    if pesi[1] > 0:
        cf[:] = 2.0
        Y = pf[2]
        if len(Y) >= 8:
            i = (P[:, :, 2, None] - P[:, :, 0, None] * pf[0] - P[:, :, 1, None] * pf[1]).argmin(axis=1)
            q = np.maximum(k[:, None] * (P[:, :, 0] * g[0] + P[:, :, 1] * g[1]), -0.8)      # luminanza attesa per falda
            q = np.take_along_axis(q, i, axis=1)
            m = _mediane(Y / (1 + q))
            cf = np.minimum(((Y / m[:, None] - 1 - q) / R["sigma_foto"]) ** 2, 4).mean(axis=1)
    tot = pesi[0] * cl + pesi[1] * cf + R["costo_falda"] * np.array([len(f) for _n, f in ip])
    b = int(tot.argmin())
    return float(tot[b]), ip[b][0], ip[b][1], float(c[b]), float(k[b]), bool(dal[b]), float(cl[b]), float(cf[b])


def cerca(pl, pf, direzioni, g, R, pesi, passo2: float, fine: float = math.inf) -> list[tuple[np.ndarray, tuple]]:
    """Taglio della pianta: [(semipiani, parte migliore)]. Un semipiano è (a, b, c): a·x + b·y ≤ c. `passo2` = m² per punto."""
    def dentro(P, sp):
        k = np.ones(len(P[0]), bool)
        for a, b, c in sp:
            k &= a * P[0] + b * P[1] <= c
        return tuple(q[k] for q in P)
    foglie = [[[], pl, pf, _migliore(pl, pf, direzioni, g, R, pesi), None]]          # l'ultimo campo: taglio migliore già cercato
    area = lambda P: len(P[0]) * passo2                              # noqa: E731
    while len(foglie) < R["parti_max"]:
        if time.monotonic() > fine:
            raise TimeoutError
        scelta = None
        for n, (sp, L1, F1, m, fatto) in enumerate(foglie):
            if fatto is None:
                best = (0.0, None, None, None)
                if area(L1) >= 2 * R["parte_min"]:
                    def prova(d, c, best):
                        A, B = dentro(L1, [(*d, c)]), dentro(L1, [(-d[0], -d[1], -c)])
                        if min(area(A), area(B)) < R["parte_min"]:
                            return best
                        fa, fb = dentro(F1, [(*d, c)]), dentro(F1, [(-d[0], -d[1], -c)])
                        ma, mb = (_migliore(p, q, direzioni, g, R, pesi) for p, q in ((A, fa), (B, fb)))
                        # guadagno in «costo × m²» sull'area della parte, meno il prezzo di una parte in più
                        gg = m[0] * area(L1) - ma[0] * area(A) - mb[0] * area(B) - R["costo_parte"]
                        if gg <= best[0]:
                            return best
                        return gg, (([*sp, (*d, c)], A, fa, ma), ([*sp, (-d[0], -d[1], -c)], B, fb, mb)), d, c
                    for th in direzioni:
                        for d in ((math.cos(th), math.sin(th)), (-math.sin(th), math.cos(th))):
                            t = L1[0] * d[0] + L1[1] * d[1]
                            for c in np.arange(t.min() + R["taglio_passo"], t.max(), R["taglio_passo"]):
                                best = prova(d, c, best)
                    if best[1]:                                      # il taglio migliore si affina a mezzo metro
                        d, c0 = best[2], best[3]
                        for dc in np.arange(-R["taglio_passo"] + 0.5, R["taglio_passo"], 0.5):
                            best = prova(d, c0 + dc, best)
                foglie[n][4] = fatto = best
            if fatto[1] and (scelta is None or fatto[0] > scelta[0]):
                scelta = (fatto[0], n, fatto[1])
        if not scelta:
            break
        foglie[scelta[1]:scelta[1] + 1] = [[*f, None] for f in scelta[2]]
    return [(f[0], f[3]) for f in foglie]


# ================================================================================================ un pezzo
def stima(pz, x, y, z, foto: TO.Foto, sposta: tuple[float, float], sole: dict, R: dict | None = None,
          pesi: tuple[float, float] | None = None) -> dict | None:
    """Tetto stimato di un pezzo: `x, y, z` punti del DSM dentro il pezzo, `sposta` = scarto foto–sagoma. None se manca il sole
    della zona o i punti. {parti, pezzi: [{poli, forma, falde}], falde: [{poli, piano, pendenza, orientamento, pendenza_da}],
    fiducia, …}."""
    from shapely import affinity
    from shapely.geometry import MultiPoint, MultiPolygon, Polygon, box
    R = R or TO.regole()["stimati"]
    pesi = pesi or (1.0, R["peso_foto"])
    if len(z) < R["punti_min"] or (pesi[1] > 0 and not sole.get("valido")):
        return None
    cx, cy = pz.centroid.x, pz.centroid.y
    passo2 = pz.area / len(z)
    q = affinity.translate(pz, *sposta)
    fx, fy = TO.punti(q, R["passo_foto"], 0.6)
    lab = TO.campiona(foto, fx, fy)
    ok = np.isfinite(lab).all(axis=1)
    ok &= lab[:, 0] >= R["ombra_l"]                                  # le ombre portate non dicono il verso della falda
    cl = TO.classi_pixel(np.nan_to_num(lab), TO.regole()["materiale"])
    ok &= cl == 1                                                    # solo il manto: via lucernari, pannelli, camini, terrazze
    pf = (fx[ok] - sposta[0] - cx, fy[ok] - sposta[1] - cy, luminanza(lab[ok]))
    pl = (np.asarray(x) - cx, np.asarray(y) - cy, np.asarray(z, dtype=float))
    dirz = assi(pz)
    g = (sole["gx"], sole["gy"])
    parti = cerca(pl, pf, dirz, g, R, pesi, passo2, time.monotonic() + R["tempo_pezzo"])
    tetto_max = float(np.percentile(pl[2], 98)) + R["colmo_tolleranza"]
    locale = affinity.translate(pz, -cx, -cy)
    grande = 4 * max(locale.bounds[2] - locale.bounds[0], locale.bounds[3] - locale.bounds[1]) + 50
    previsto = np.full(len(z), np.nan)
    pezzi = []

    def taglia(p, semipiani):
        for a, b, c in semipiani:
            n = math.hypot(a, b)
            if n < 1e-9:
                if c < 0:
                    return Polygon()
                continue
            quad = affinity.rotate(box(-grande * 2, -grande, 0, grande), math.degrees(math.atan2(b, a)), origin=(0, 0))
            p = p.intersection(affinity.translate(quad, a / n * c / n, b / n * c / n))
        return p

    def poligoni(p, area_min=0.0):
        ps = [t for t in getattr(p, "geoms", [p]) if isinstance(t, Polygon) and t.area > area_min]
        return None if not ps else ps[0] if len(ps) == 1 else MultiPolygon(ps)

    def falda(poli, piano, k, orient, dal):
        r = affinity.translate(poli, cx, cy)
        return {"poli": r, "piano": (*piano, cx, cy), "area": r.area, "pendenza": round(math.degrees(math.atan(k)), 1),
                "orientamento": orient, "pendenza_da": None if orient is None else "LiDAR" if dal else "stima"}
    for sp, (_p, nome, fs, c, k, dal, _cl, _cf) in parti:
        reg = poligoni(taglia(locale, sp))
        if reg is None:
            continue
        dentro = np.ones(len(z), bool)
        for a, b, cc in sp:
            dentro &= a * pl[0] + b * pl[1] <= cc
        # brandelli lontani dai punti del rilievo: lì il piano della falda sarebbe inventato, restano piani
        vicino = MultiPoint(np.column_stack([pl[0][dentro], pl[1][dentro]])).buffer(R["brandello"]) if dentro.any() else Polygon()
        comp = list(getattr(reg, "geoms", [reg]))
        buoni = [q for q in comp if q.intersects(vicino) and q.intersection(vicino).area >= 0.5 * q.area]
        resto = poligoni(MultiPolygon([q for q in comp if q not in buoni])) if len(buoni) < len(comp) else None
        reg = poligoni(MultiPolygon(buoni)) if buoni else None
        zmed = float(np.median(pl[2][dentro])) if dentro.any() else float(np.median(pl[2]))
        if resto is not None:
            pezzi.append({"poli": affinity.translate(resto, cx, cy), "forma": "piano", "falde": [falda(resto, (0.0, 0.0, zmed), 0.0, None, dal)]})
        if reg is None:
            continue
        if not len(fs):
            previsto[dentro] = c
            pezzi.append({"poli": affinity.translate(reg, cx, cy), "forma": "piano", "falde": [falda(reg, (0.0, 0.0, c), 0.0, None, dal)]})
            continue
        # colmo (anche nei vertici, non solo nei punti) mai sopra i massimi del rilievo: la parte si abbassa
        fs = _senza_falde_piccole(fs, reg, taglia, R["falda_min"])
        V = np.concatenate([np.asarray(q.exterior.coords)[:, :2] for q in getattr(reg, "geoms", [reg])] + [np.column_stack([pl[0][dentro], pl[1][dentro]])])
        regioni = [poligoni(taglia(reg, [(o[0] - f[0], o[1] - f[1], o[2] - f[2]) for j, o in enumerate(fs) if j != i]), 0.05)
                   for i, f in enumerate(fs)]                        # la falda i dove è la più bassa: o_i − d_i·p ≤ o_j − d_j·p
        V = np.concatenate([V] + [np.asarray(q.exterior.coords)[:, :2] for r in regioni if r is not None for q in getattr(r, "geoms", [r])])
        c -= max(0.0, c + k * float(_altezza(fs, V[:, 0], V[:, 1])[0].max()) - tetto_max)
        previsto[dentro] = c + k * _altezza(fs, pl[0][dentro], pl[1][dentro])[0]
        ff = [falda(r, (-k * f[0], -k * f[1], c + k * f[2]), k, round(math.degrees(math.atan2(f[0], f[1])) % 360, 1), dal)
              for f, r in zip(fs, regioni) if r is not None]
        pezzi.append({"poli": affinity.translate(reg, cx, cy), "forma": "padiglione" if nome == "padiglione_testa" else nome, "falde": ff})
    out = {"origine": ORIGINE, "stima": True, "parti": len(parti), "pezzi": pezzi, "falde": [f for q in pezzi for f in q["falde"]]}
    ok = np.isfinite(previsto)
    out.update(_fiducia(tuple(q[ok] for q in pl), pf, parti, previsto[ok], g, R))
    return out


def _senza_falde_piccole(fs, reg, taglia, minima: float):
    """Toglie dalla parte le falde sotto `minima` m² (in pianta), la più piccola per volta: le altre si prolungano."""
    while len(fs) > 1:
        a = [taglia(reg, [(o[0] - f[0], o[1] - f[1], o[2] - f[2]) for j, o in enumerate(fs) if j != i]).area for i, f in enumerate(fs)]
        i = int(np.argmin(a))
        if a[i] >= minima:
            break
        fs = np.delete(fs, i, axis=0)
    return fs


def _fiducia(pl, pf, parti, previsto, g, R) -> dict:
    """Quanto il LiDAR e la foto, ognuno per conto suo, preferiscono queste falde al piano."""
    z = pl[2]
    e0 = np.minimum(np.abs(z - np.median(z)), 3.0)
    e1 = np.minimum(np.abs(z - previsto), 3.0)
    gl = 1 - float(np.sqrt((e1 ** 2).mean()) / max(np.sqrt((e0 ** 2).mean()), 1e-6))       # riduzione dell'errore
    # foto: correlazione fra luminanza e verso previsto, tolta la media di ogni parte
    P, Q = [], []
    for sp, m in parti:
        k = np.ones(len(pf[0]), bool)
        for a, b, c in sp:
            k &= a * pf[0] + b * pf[1] <= c
        if k.sum() < 8 or not len(m[2]):
            continue
        _h, i = _altezza(m[2], pf[0][k], pf[1][k])
        q = m[4] * (m[2][i, 0] * g[0] + m[2][i, 1] * g[1])
        P.append(q - q.mean()); Q.append(pf[2][k] / np.median(pf[2][k]) - 1)
        Q[-1] = np.clip(Q[-1] - Q[-1].mean(), -0.5, 0.5)
    r = 0.0
    if P:
        P, Q = np.concatenate(P), np.concatenate(Q)
        if P.std() > 1e-3 and Q.std() > 1e-6:
            r = float((P * Q).mean() / (P.std() * Q.std()))
    vicino = float((np.abs(z - previsto) <= 0.5).mean())
    a, b, c, d = R["fiducia_pesi"]
    f = 1 / (1 + math.exp(-(a + b * gl + c * r + d * vicino)))
    return {"fiducia": round(f, 2), "lidar_guadagno": round(gl, 2), "foto_accordo": round(r, 2), "entro_mezzo_metro": round(vicino, 2),
            "rmse": round(float(np.sqrt(np.mean((z - previsto) ** 2))), 2), "rmse_piano": round(float(np.sqrt(np.mean((z - np.median(z)) ** 2))), 2)}


# ================================================================================================ innesto
def ammesso(tetto: dict, ind: dict | None) -> bool:
    """Solo i pezzi che il rilievo lascia «piano, forma non riconosciuta» e che nella foto sono di tegole."""
    return candidato(tetto) and bool(ind and ind.get("falde_probabili"))


def candidato(tetto: dict) -> bool:
    return tetto.get("forma") == "piano" and tetto.get("motivo") == "forma non riconosciuta"


def _semplici(p) -> list:
    """Poligono (anche con buchi o in più parti) → poligoni senza buchi: ogni buco si apre con un taglio per il suo centro."""
    from shapely.geometry import MultiPolygon, Polygon, box
    if isinstance(p, MultiPolygon):
        return [q for g in p.geoms for q in _semplici(g)]
    if not isinstance(p, Polygon) or p.is_empty:
        return []
    if not p.interiors:
        return [p]
    c = Polygon(p.interiors[0]).centroid
    x0, y0, x1, y1 = p.bounds
    out = []
    for b in (box(x0 - 1, y0 - 1, c.x, y1 + 1), box(c.x, y0 - 1, x1 + 1, y1 + 1)):
        out += _semplici(p.intersection(b))
    return out


def _voci(s: dict, tetto: dict, quota_piede: float, R: dict) -> list[tuple]:
    """Tetto stimato → [(poligono semplice, tetto nel formato di `tetti_dsm.adatta`)]."""
    from .tetti_dsm import _z_vertici
    out = []
    for q in s["pezzi"]:
        for poli in _semplici(q["poli"]):
            if poli.area < 2.0:
                continue
            ff = []
            for f in q["falde"]:
                for r in _semplici(f["poli"].intersection(poli)):
                    if r.area >= 0.5:
                        ff.append({**f, "poli": r, "area": r.area})
            if not ff:
                continue
            zv = [_z_vertici(f, quota_piede) for f in ff]
            gronda, colmo = min(float(v.min()) for v in zv), max(float(v.max()) for v in zv)
            princ = max(ff, key=lambda f: f["area"])
            out.append((poli, {
                "forma": q["forma"], "origine": ORIGINE, "stima": True, "fiducia": s["fiducia"], "qualita": "stimata",
                "rmse": s["rmse"], "gronda": round(gronda, 2), "colmo": round(colmo, 2), "pendenza": princ["pendenza"],
                "pendenza_da": princ["pendenza_da"], "azimut": princ["orientamento"], "manto": "tegole o coppi", "falde": ff}))
    alte = [v for v in out if v[1]["colmo"] >= R["cortile_max"]]
    if len(alte) >= 1:                                               # cortili e terreno dentro la sagoma: non si disegnano
        out = alte
    for _p, t in out:
        t["gronda"] = max(t["gronda"], 0.5)
    return out


def applica(pz, tetto: dict, ind: dict | None, x, y, z, quota_piede: float, foto: TO.Foto, sposta, sole: dict,
            R: dict | None = None) -> tuple[list[tuple], str]:
    """([(poligono, tetto)], esito) al posto di (pz, tetto di `tetti_dsm.adatta`): una voce per parte del tetto stimato, ognuna
    con la sua gronda (così `_componi` le tratta come i pezzi del rilievo e i muri di una parte bassa non abbassano le
    altre). Se il pezzo non è ammesso o la fiducia non basta resta la voce di prima, con la nota quando ci sono le tegole."""
    R = R or TO.regole()["stimati"]
    if not ammesso(tetto, ind):
        return [(pz, tetto)], "senza tegole"
    prima = [(pz, {**tetto, "nota": NOTA, "manto": "tegole o coppi"})]
    try:
        s = stima(pz, x, y, z, foto, sposta, sole, R)
    except TimeoutError:
        return prima, "tempo scaduto"
    if not s:
        return prima, "sole o rilievo insufficienti"
    prima[0][1]["fiducia"] = s["fiducia"]
    if s["fiducia"] < R["fiducia_min"] or s["rmse"] >= s["rmse_piano"] or all(f["orientamento"] is None for f in s["falde"]):
        return prima, "fiducia bassa"
    return (_voci(s, tetto, quota_piede, R) or prima), "stimato"


# ------------------------------------------------------------------------------------------------ la cella, in un processo a parte
FORME_SOLE = ("capanna", "padiglione", "piramide", "rettangoli")


def innesta(lavori: list[dict], dsm, crs: str, foto, scadenza: float | None = None, R: dict | None = None) -> dict:
    """Sostituisce in `lavori` i pezzi ammessi con le falde stimate. `lavori` = per ogni sagoma {g (metri), h (altezza mediana),
    quota, risultati: [(pezzo, tetto)]}. `foto(riquadro lon/lat, secondi)` dà le tessere: {fonte, citazione, licenza, zoom,
    tessere: {(x, y): (byte, "2024")}} o None. Restituisce {esito: numero di pezzi, "secondi": …, "foto": …}."""
    import pickle
    import subprocess
    import sys
    import tempfile
    from collections import Counter
    from pathlib import Path
    from pyproj import Transformer
    R = R or TO.regole()["stimati"]
    t0 = time.monotonic()
    scadenza = scadenza if scadenza is not None else t0 + R["tempo_cella"] + R["tempo_foto"]
    cand = [(n, k) for n, l in enumerate(lavori) for k, (pz, r) in enumerate(l["risultati"]) if candidato(r) and pz.area >= R["area_min"]]
    if not cand:
        return {}
    esiti: Counter = Counter()

    def tutti(esito):
        for n, k in cand:
            lavori[n]["risultati"][k][1]["stima_esito"] = esito
        return {esito: len(cand), "secondi": round(time.monotonic() - t0, 1)}
    if scadenza - t0 < 20:
        return tutti("tempo scaduto")
    X = np.array([l["g"].bounds for l in lavori])
    m = 25.0
    a = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform_bounds(X[:, 0].min() - m, X[:, 1].min() - m,
                                                                                X[:, 2].max() + m, X[:, 3].max() + m)
    try:
        f = foto(a, min(R["tempo_foto"], scadenza - t0 - 15))
    except Exception as e:   # noqa: BLE001 - la foto è un di più: il tetto resta com'è
        log.warning("tetti stimati: ortofoto non letta (%s)", e)
        f = None
    if not f or not f.get("tessere"):
        return tutti("ortofoto non disponibile")
    from .tetti_dsm import _campiona
    pezzi = []
    for n, l in enumerate(lavori):
        for k, (pz, r) in enumerate(l["risultati"]):
            c = (n, k) in cand
            sole = r.get("forma") in FORME_SOLE and (r.get("rmse") or 9) <= 0.25
            if not (c or sole):
                continue
            v = {"n": n, "k": k, "poli": pz, "candidato": c, "tetto": {q: w for q, w in r.items() if q != "volumi"}, "quota": l["quota"]}
            if c:
                x, y, rr, cc = _campiona(pz, dsm, 0.5)
                z = dsm.z[rr, cc].astype("float64")
                ok = np.isfinite(z)
                v["punti"] = (x[ok], y[ok], z[ok])
            pezzi.append(v)
    dati = {"crs": crs, "foto": f, "sagome": [(l["g"], l["h"]) for l in lavori], "pezzi": pezzi,
            "regole": {**TO.regole(), "stimati": R}}
    uscite = {}
    with tempfile.TemporaryDirectory(prefix="tetti_") as td:
        fi, fo = Path(td) / "dati.pkl", Path(td) / "esiti.pkl"
        fi.write_bytes(pickle.dumps(dati, protocol=5))
        amb = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
               "PYTHONPATH": os.pathsep.join([str(Path(__file__).resolve().parents[1]), os.environ.get("PYTHONPATH", "")])}
        massimo = max(5.0, min(R["tempo_cella"], scadenza - time.monotonic()))
        errore = ""
        try:
            pr = subprocess.run([sys.executable, "-m", "edifici3d.tetti_stimati", str(fi), str(fo)], env=amb, timeout=massimo,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            if pr.returncode:
                errore = pr.stderr.decode("utf-8", "replace").strip()[-300:] or f"uscita {pr.returncode}"
        except subprocess.TimeoutExpired:
            log.warning("tetti stimati: tempo della cella scaduto (%.0f s)", massimo)
        except OSError as e:
            errore = str(e)
        if errore:
            log.warning("tetti stimati: calcolo interrotto (%s)", errore)
        if fo.exists():                                              # quello che è finito prima dell'interruzione vale
            with open(fo, "rb") as h:
                while True:
                    try:
                        q = pickle.load(h)
                    except (EOFError, pickle.UnpicklingError, AttributeError, ValueError):
                        break
                    uscite[(q["n"], q["k"])] = q
    mancano = "calcolo interrotto" if errore else "tempo scaduto"
    for n, l in enumerate(lavori):
        nuovi, gruppo = [], 0
        restano = len(l["risultati"])
        nf = sum(len(r.get("falde") or []) or 1 for _p, r in l["risultati"])
        sostituiti = {}
        for k in sorted((k for m2, k in cand if m2 == n), key=lambda k: -l["risultati"][k][0].area):
            u = uscite.get((n, k))
            pz, r = l["risultati"][k]
            if u is None:
                esiti[mancano] += 1
                r["stima_esito"] = mancano
                continue
            voci, esito = u["voci"], u["esito"]
            if esito == "stimato":
                dn, df = len(voci) - 1, sum(len(t["falde"]) for _p, t in voci) - 1
                if restano + dn > R["pezzi_max"] or nf + df > R["falde_max"]:
                    esito, voci = "troppe falde per la sagoma", [(pz, {**r, "nota": NOTA})]
                else:
                    restano, nf = restano + dn, nf + df
            esiti[esito] += 1
            sostituiti[k] = (voci, esito)
        for k, (pz, r) in enumerate(l["risultati"]):
            if k not in sostituiti:
                nuovi.append((pz, r))
                continue
            voci, esito = sostituiti[k]
            if esito == "stimato":
                gruppo += 1
                for p, t in voci:
                    nuovi.append((p, {**t, "gruppo": gruppo, "foto": {"fonte": f["fonte"], "anno": u_anno(uscite[(n, k)], f)}}))
                l.setdefault("prima", {})[gruppo] = (pz, r)
            else:
                # il piano resta quello del rilievo (con i suoi volumi): dalla foto solo nota, manto, fiducia ed esito
                nuovi.append((pz, {**r, **{q: voci[0][1][q] for q in ("nota", "manto", "fiducia") if q in voci[0][1]}, "stima_esito": esito}))
        l["risultati"] = nuovi
    return {**esiti, "secondi": round(time.monotonic() - t0, 1), "foto": f["fonte"], "tessere": len(f["tessere"])}


def u_anno(u: dict, f: dict) -> str:
    return u.get("anno") or f.get("anno") or ""


def _mosaico(f: dict, crs: str, riq, passo: float):
    """Ritaglio della foto in metri dalle tessere web mercator: (RGB uint8 righe × colonne × 3, coperto, anni) o None."""
    import io
    from PIL import Image
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject
    R_T = 20037508.342789244
    t = 2 * R_T / 2 ** f["zoom"]
    w, s, e, n = Transformer.from_crs(crs, "EPSG:3857", always_xy=True).transform_bounds(*riq)
    c0, c1, r0, r1 = int((w + R_T) // t), int((e + R_T) // t), int((R_T - n) // t), int((R_T - s) // t)
    M = np.zeros((4, (r1 - r0 + 1) * 256, (c1 - c0 + 1) * 256), "uint8")
    anni = set()
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            v = f["tessere"].get((c, r))
            if not v:
                continue
            im = np.asarray(Image.open(io.BytesIO(v[0])).convert("RGBA").resize((256, 256)))
            M[:, (r - r0) * 256:(r - r0 + 1) * 256, (c - c0) * 256:(c - c0 + 1) * 256] = im.transpose(2, 0, 1)
            anni |= set(filter(None, str(v[1]).split(",")))
    if not M[3].any():
        return None
    W, H = int(math.ceil((riq[2] - riq[0]) / passo)), int(math.ceil((riq[3] - riq[1]) / passo))
    out = np.zeros((4, H, W), "uint8")
    reproject(M, out, src_transform=from_origin(-R_T + c0 * t, R_T - r0 * t, t / 256, t / 256), src_crs="EPSG:3857",
              dst_transform=from_origin(riq[0], riq[3], passo, passo), dst_crs=crs, resampling=Resampling.bilinear)
    return out[:3].transpose(1, 2, 0), out[3] >= 250, ",".join(sorted(anni, reverse=True))


def lavora(d: dict):
    """Generatore degli esiti dei candidati: {n, k, voci, esito, anno}. Prima passata per zone (scarto della foto, manto, sole dai
    tetti già riconosciuti), seconda passata sui candidati, dal più grande."""
    from shapely import affinity
    tutte = d["regole"]
    R = tutte["stimati"]
    sag = d["sagome"]
    C = np.array([[g.centroid.x, g.centroid.y] for g, _h in sag])
    zona = np.floor((C - C.min(axis=0)) / R["zona"]).astype(int)
    pezzi_di: dict = {}
    for p in d["pezzi"]:
        pezzi_di.setdefault(tuple(zona[p["n"]]), []).append(p)
    tetti_sole, pronti = [], []
    for z, pp in sorted(pezzi_di.items()):
        idx = np.nonzero((zona == z).all(axis=1))[0]
        b = np.array([sag[i][0].bounds for i in idx])
        riq = (b[:, 0].min() - 14, b[:, 1].min() - 14, b[:, 2].max() + 14, b[:, 3].max() + 14)
        cand = [p for p in pp if p["candidato"]]
        m = _mosaico(d["foto"], d["crs"], riq, R["passo"])
        if m is None:
            for p in cand:
                yield {"n": p["n"], "k": p["k"], "voci": [(p["poli"], p["tetto"])], "esito": "ortofoto non disponibile"}
            continue
        rgb, coperto, anno = m
        lab = TO.rgb_in_lab(rgb)
        lab[~coperto] = np.nan
        piena = TO.Foto(np.nan_to_num(lab), riq[0], riq[3], R["passo"])
        sz = TO.scarto_zona(piena, [sag[i][0] for i in idx], [sag[i][1] for i in idx], tutte["allineamento"])
        if not sz["valido"]:
            for p in cand:
                yield {"n": p["n"], "k": p["k"], "voci": [(p["poli"], p["tetto"])], "esito": "foto non allineabile"}
            continue
        foto = TO.Foto(lab, riq[0], riq[3], R["passo"])
        for p in pp:
            h = sag[p["n"]][1]
            ind = TO.indizi(foto, p["poli"], h, sz, tutte) if h is not None else None
            sp = (h * sz["kx"], h * sz["ky"]) if h is not None else (0.0, 0.0)
            if p["candidato"]:
                if not ind or ind["materiale"] == "non_letto":
                    yield {"n": p["n"], "k": p["k"], "voci": [(p["poli"], p["tetto"])], "esito": "ortofoto non disponibile"}
                elif not ind.get("falde_probabili"):
                    yield {"n": p["n"], "k": p["k"], "voci": [(p["poli"], p["tetto"])], "esito": "senza tegole"}
                else:                                                # si tiene solo il ritaglio che serve
                    x0, y0, x1, y1 = affinity.translate(p["poli"], *sp).bounds
                    c0, c1 = max(0, int((x0 - 2 - foto.x0) / foto.passo)), int((x1 + 2 - foto.x0) / foto.passo) + 1
                    r0, r1 = max(0, int((foto.y1 - y1 - 2) / foto.passo)), int((foto.y1 - y0 + 2) / foto.passo) + 1
                    rit = TO.Foto(foto.lab[r0:r1, c0:c1].copy(), foto.x0 + c0 * foto.passo, foto.y1 - r0 * foto.passo, foto.passo)
                    pronti.append((p, ind, rit, sp, anno))
            elif ind and ind.get("falde_probabili"):
                fs = []
                for fa in p["tetto"].get("falde") or []:
                    if fa["pendenza"] <= 8 or fa["poli"].area < 15:
                        continue
                    l = TO.campiona(foto, *TO.punti(affinity.translate(fa["poli"], *sp), 0.4, 1.0))
                    l = l[np.isfinite(l).all(axis=1)]
                    if len(l) >= 30 and (l[:, 0] < R["ombra_l"]).mean() < 0.3:
                        fs.append((fa["pendenza"], fa["orientamento"], float(np.median(luminanza(l))), fa["poli"].area))
                if len(fs) >= 2:
                    tetti_sole.append(fs)
    sole = sole_dai_tetti(tetti_sole, R)
    for p, _ind, _rit, _sp, anno in pronti:                          # se il tempo della cella scade, vale questa voce
        yield {"n": p["n"], "k": p["k"], "voci": [(p["poli"], {**p["tetto"], "nota": NOTA, "manto": "tegole o coppi"})],
               "esito": "tempo scaduto", "anno": anno}
    for p, ind, rit, sp, anno in sorted(pronti, key=lambda q: -q[0]["poli"].area):
        voci, esito = applica(p["poli"], p["tetto"], ind, *p["punti"], p["quota"], rit, sp, sole, R)
        yield {"n": p["n"], "k": p["k"], "voci": voci, "esito": esito, "anno": anno}


def spegni(t: dict) -> dict:
    """Tetto salvato con le stime → com'era prima (piano, forma non riconosciuta), per l'interruttore spento."""
    if not isinstance(t, dict) or not (t.get("stimato") or t.get("nota")):
        return t
    t = json.loads(json.dumps(t))
    prima = {str(q["gruppo"]): q for q in t.pop("senza_stima", [])}
    pezzi, visti = [], set()
    for q in t.get("pezzi") or []:
        g = str(q.get("gruppo") or "")
        if g and g in prima:
            if g not in visti:
                visti.add(g)
                pezzi.append({k: v for k, v in prima[g].items() if k != "gruppo"})
            continue
        pezzi.append({k: v for k, v in q.items() if k not in ("nota", "manto", "fiducia", "stima_esito")})
    if not pezzi and prima:
        pezzi = [{k: v for k, v in q.items() if k != "gruppo"} for q in prima.values()]
    for k in ("stimato", "nota", "manto", "fiducia", "stima_esito", "origine", "stima", "pendenza_da", "foto"):
        t.pop(k, None)
    if not pezzi:
        return t
    if len(pezzi) == 1:
        t.pop("pezzi", None)
        t.update({k: v for k, v in pezzi[0].items() if k != "anello"})
        return t
    princ = max(pezzi, key=lambda q: q.get("area") or 0)
    pesi = [max(q.get("area") or 1, 1) for q in pezzi]
    t.update(forma="composto", pezzi=pezzi, gronda=round(sum(q["gronda"] * w for q, w in zip(pezzi, pesi)) / sum(pesi), 2),
             colmo=max(q.get("colmo") or q["gronda"] for q in pezzi), pendenza=princ.get("pendenza"), azimut=princ.get("azimut"),
             falde=[f for q in pezzi for f in q.get("falde") or []])
    return t


def main(argv: list[str]) -> int:
    """Processo della cella: legge i dati, scrive un esito per volta (se viene interrotto, quelli scritti valgono)."""
    import pickle
    try:
        os.nice(10)                                                  # le pagine del sito passano davanti
    except OSError:
        pass
    with open(argv[0], "rb") as h:
        d = pickle.load(h)
    with open(argv[1], "wb") as h:
        for q in lavora(d):
            pickle.dump(q, h, protocol=5)
            h.flush()
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
