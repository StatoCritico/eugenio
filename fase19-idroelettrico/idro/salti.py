"""Ricerca dei salti sulla rete di drenaggio (tipi A e B dello scouting, agente B, 18/12/2026).

- **Tipo B (derivazione)**: coppie presa–restituzione lungo la stessa asta, anche oltre le confluenze verso valle, con
  lunghezza lungo il corso d'acqua ≤ `L_max_m` e salto lordo ≥ `H_min_m` (quote del profilo monotono dei nodi); poi
  scelta **golosa** delle coppie migliori che non si sovrappongono, ordinate per potenza teorica η·9,81·Q·H con la portata
  data da una funzione `q_nodo(nodo) -> m³/s` (la fornisce `portate.py`; nelle prove una portata proporzionale all'area).
- **Tipo A (salto esistente)**: gradini netti del profilo trovati costruendo la rete (tabella `gradini`) e sbarramenti
  passati come punti (es. dall'archivio `impianti.sqlite`), con il salto misurato sul profilo a monte e a valle.
- `profilo(archivio, da_nodo, a_nodo, dtm_fine=None)`: quote lungo il percorso per l'approfondimento; con un DTM migliore
  (file, URL, funzione o «pst» per il LiDAR del PST letto sul momento come la fase 10) ricalcola il profilo del tracciato.

Legge l'archivio con sqlite3 + numpy + shapely + pyproj (va bene anche nell'api); rasterio solo per `dtm_fine`.
Le alternative hanno i campi del § 3 del contratto che competono a questo modulo: id, tipo, fiume, presa, restituzione,
tracciato, salto_m, lunghezza_m, area_km2 (più `nodi` e `origine` per l'approfondimento).
"""
from __future__ import annotations

import logging
import math
import sqlite3
from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely import wkb as swkb
from shapely.geometry import LineString, Point, mapping

from . import sezione
from .rete import trova_gradini

log = logging.getLogger(__name__)

_A_3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
_DA_3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
G = 9.81
SENZA_NOME = "corso d'acqua senza nome"


def parametri(**sovrascritti) -> dict:
    """Parametri della sezione [salti] di regole.toml (con i valori predefiniti della proposta)."""
    p = {"L_max_m": 2000.0, "H_min_m": 5.0, "H_min_A_m": 1.0, "gradino_min_m": 1.0, "gradino_max_lunghezza_m": 50.0,
         "gradino_finestra_fondo_m": 500.0, "raggio_sbarramento_m": 200.0, "rendimento_ordine": 0.8,
         "passo_profilo_fine_m": 2.0}
    p.update(sezione("salti"))
    p.update({k: v for k, v in sovrascritti.items() if v is not None})
    return p


def _in_3035(g):
    return shapely.transform(g, lambda c: np.column_stack(_A_3035.transform(c[:, 0], c[:, 1])))


def _in_4326(g):
    return shapely.transform(g, lambda c: np.column_stack(_DA_3035.transform(c[:, 0], c[:, 1])))


def _connetti(archivio: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{Path(archivio)}?mode=ro&immutable=1", uri=True, check_same_thread=False)


def allarga(bbox, metri: float):
    o, s, e, n = bbox
    lat = (s + n) / 2
    dy = metri / 110_574.0
    dx = metri / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    return o - dx, s - dy, e + dx, n + dy


# ------------------------------------------------------------------------------------------------- rete in memoria
class Rete:
    """Tratti, nodi e gradini caricati (tutta la rete o un riquadro), con le liste dei nodi per tratto."""

    def __init__(self, tratti: dict, nodi: dict, gradini: list | None = None):
        self.tratti = tratti            # id → {id, geom (4326), valle, nome, area_monte_km2, lunghezza_m, …}
        self.nodi = nodi                # id → {id, lon, lat, quota_m, area_km2, tratto, progressiva_m}
        self.gradini = gradini or []
        per = defaultdict(list)
        for n in nodi.values():
            per[n["tratto"]].append(n)
        self.per_tratto = {t: sorted(v, key=lambda n: n["progressiva_m"]) for t, v in per.items()}
        self.monte = defaultdict(list)
        for t in tratti.values():
            if t.get("valle") is not None:
                self.monte[t["valle"]].append(t["id"])
        self._g3035: dict = {}

    def geom_3035(self, tid):
        if tid not in self._g3035:
            self._g3035[tid] = _in_3035(self.tratti[tid]["geom"])
        return self._g3035[tid]

    def a_valle(self, nodo_id: int, d_max: float) -> Iterable[tuple[dict, float, list]]:
        """Nodi a valle di `nodo_id` (escluso) entro `d_max` lungo il corso d'acqua: (nodo, distanza, intervalli), dove
        gli intervalli [(tratto, s_da, s_a)] sono i pezzi di corso d'acqua fra il nodo di partenza e quello trovato."""
        n0 = self.nodi[nodo_id]
        t = n0["tratto"]
        s0 = n0["progressiva_m"]
        offset = -s0                      # distanza = offset + progressiva nel tratto corrente
        fatti = []
        visti = set()
        while t in self.tratti and t not in visti:
            visti.add(t)
            for n in self.per_tratto.get(t, []):
                if n["progressiva_m"] <= (s0 if t == n0["tratto"] else -1):
                    continue
                d = offset + n["progressiva_m"]
                if d > d_max:
                    return
                yield n, d, fatti + [(t, s0 if t == n0["tratto"] else 0.0, n["progressiva_m"])]
            L = float(self.tratti[t]["lunghezza_m"] or 0)
            fatti = fatti + [(t, s0 if t == n0["tratto"] else 0.0, L)]
            offset += L
            if offset > d_max:
                return
            t = self.tratti[t].get("valle")

    def quota_a(self, tid: int, s: float) -> float | None:
        """Quota del profilo (interpolata fra i nodi) alla progressiva s del tratto."""
        ns = self.per_tratto.get(tid) or []
        if not ns:
            return None
        ss = [n["progressiva_m"] for n in ns]
        qq = [n["quota_m"] for n in ns]
        if s > ss[-1]:
            v = self.tratti[tid].get("valle")
            L = float(self.tratti[tid]["lunghezza_m"] or ss[-1])
            nv = self.per_tratto.get(v) if v is not None else None
            if nv:
                ss = ss + [L]
                qq = qq + [nv[0]["quota_m"]]
            else:
                ss = ss + [L]
                qq = qq + [self.tratti[tid].get("quota_valle_m", qq[-1])]
        return float(np.interp(s, ss, qq))

    def punto_a(self, tid: int, s: float) -> tuple[float, float]:
        g = self.geom_3035(tid)
        L = float(self.tratti[tid]["lunghezza_m"] or g.length or 1.0)
        p = _in_4326(g.interpolate(min(max(s / L, 0.0), 1.0), normalized=True))
        return p.x, p.y

    def tracciato(self, intervalli: list) -> LineString:
        """Linea (4326) che unisce i pezzi [(tratto, s_da, s_a)] (le progressive in m, scalate sulla linea del tratto)."""
        from shapely.ops import substring
        coord = []
        for tid, a, b in intervalli:
            g = self.geom_3035(tid)
            L = float(self.tratti[tid]["lunghezza_m"] or g.length or 1.0)
            pezzo = substring(g, min(a / L, 1.0), min(b / L, 1.0), normalized=True)
            cc = list(pezzo.coords) if pezzo.geom_type == "LineString" else [pezzo.coords[0]]
            if coord and cc and coord[-1] == cc[0]:
                cc = cc[1:]
            coord.extend(cc)
        if len(coord) < 2:
            coord = coord * 2 if coord else [(0, 0), (0, 0)]
        return _in_4326(LineString(coord))


def leggi_rete(archivio: Path, bbox=None, margine_m: float = 0.0) -> Rete:
    """Rete dall'archivio `rete_<regione>.sqlite`: tutta, o i tratti che toccano bbox (O, S, E, N) allargato di
    `margine_m` (per le derivazioni si allarga di L_max, così le restituzioni fuori dal riquadro ci sono)."""
    db = _connetti(archivio)
    try:
        if bbox is not None:
            o, s, e, n = allarga(bbox, margine_m) if margine_m else bbox
            righe = db.execute("SELECT t.* FROM tratti_rt r JOIN tratti t ON t.id = r.id "
                               "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?", (e, o, n, s)).fetchall()
        else:
            righe = db.execute("SELECT * FROM tratti").fetchall()
        campi = [c[1] for c in db.execute("PRAGMA table_info(tratti)")]
        tratti = {}
        for r in righe:
            t = dict(zip(campi, r))
            t["geom"] = swkb.loads(t.pop("wkb"))
            tratti[t["id"]] = t
        nodi = {}
        gradini = []
        ids = list(tratti)
        for k in range(0, len(ids), 500):
            pezzo = ids[k:k + 500]
            segni = ",".join("?" * len(pezzo))
            for r in db.execute(f"SELECT id, lon, lat, quota_m, area_km2, tratto, progressiva_m FROM nodi "
                                f"WHERE tratto IN ({segni})", pezzo):
                nodi[r[0]] = dict(zip(("id", "lon", "lat", "quota_m", "area_km2", "tratto", "progressiva_m"), r))
            try:
                cg = ("id", "tratto", "lon", "lat", "progressiva_m", "salto_m", "eccesso_m", "lunghezza_m",
                      "quota_monte_m", "quota_valle_m")
                for r in db.execute(f"SELECT {', '.join(cg)} FROM gradini WHERE tratto IN ({segni})", pezzo):
                    gradini.append(dict(zip(cg, r)))
            except sqlite3.OperationalError:
                pass
    finally:
        db.close()
    return Rete(tratti, nodi, gradini)


# --------------------------------------------------------------------------------------------- tipo B: derivazioni
def coppie(rete: Rete, L_max_m: float, H_min_m: float, prese: Iterable[int] | None = None) -> list[dict]:
    """Tutte le coppie presa–restituzione con lunghezza ≤ L_max_m e salto lordo ≥ H_min_m. Il salto è la quota della presa
    meno la quota minima incontrata fino alla restituzione (profilo monotono anche fra tratti diversi)."""
    out = []
    for pid in (prese if prese is not None else rete.nodi):
        p = rete.nodi[pid]
        zp = p["quota_m"]
        zmin = zp
        for n, d, iv in rete.a_valle(pid, L_max_m):
            zmin = min(zmin, n["quota_m"])
            h = zp - zmin
            if h >= H_min_m:
                out.append({"presa": pid, "restituzione": n["id"], "salto_m": round(h, 2), "lunghezza_m": round(d, 1),
                            "area_km2": p["area_km2"], "intervalli": iv})
    return out


def _sovrapposte(a: list, presi: dict) -> bool:
    for tid, s1, s2 in a:
        for u1, u2 in presi.get(tid, []):
            if s1 < u2 and u1 < s2:
                return True
    return False


def scelta_golosa(candidati: list[dict], q_nodo: Callable[[dict], float], rete: Rete, rendimento: float = 0.8,
                  massimo: int | None = None) -> list[dict]:
    """Coppie dalla potenza teorica più alta che non si sovrappongono lungo il corso d'acqua (gli estremi possono
    toccarsi: la restituzione di una può essere la presa della successiva)."""
    cache: dict = {}
    for c in candidati:
        pid = c["presa"]
        if pid not in cache:
            try:
                cache[pid] = max(0.0, float(q_nodo(rete.nodi[pid]) or 0.0))
            except Exception as e:   # noqa: BLE001 - una portata che manca esclude la sola presa
                log.warning("portata non disponibile al nodo %s: %s", pid, e)
                cache[pid] = 0.0
        c["q_presa"] = cache[pid]
        c["potenza_teorica_kw"] = round(rendimento * G * cache[pid] * c["salto_m"], 1)
    presi: dict = defaultdict(list)
    scelti = []
    for c in sorted(candidati, key=lambda c: (-c["potenza_teorica_kw"], c["lunghezza_m"], c["presa"])):
        if c["potenza_teorica_kw"] <= 0:
            break
        if _sovrapposte(c["intervalli"], presi):
            continue
        for tid, s1, s2 in c["intervalli"]:
            presi[tid].append((s1, s2))
        scelti.append(c)
        if massimo and len(scelti) >= massimo:
            break
    return scelti


def alternativa_b(c: dict, rete: Rete) -> dict:
    p, r = rete.nodi[c["presa"]], rete.nodi[c["restituzione"]]
    return {"id": f"B-{c['presa']}-{c['restituzione']}", "tipo": "B",
            "fiume": rete.tratti[p["tratto"]].get("nome") or SENZA_NOME,
            "presa": [round(p["lon"], 6), round(p["lat"], 6)], "restituzione": [round(r["lon"], 6), round(r["lat"], 6)],
            "tracciato": mapping(rete.tracciato(c["intervalli"])), "salto_m": c["salto_m"], "lunghezza_m": c["lunghezza_m"],
            "area_km2": round(p["area_km2"], 2), "nodi": [c["presa"], c["restituzione"]], "origine": "derivazione",
            "potenza_teorica_kw": c.get("potenza_teorica_kw")}


# ------------------------------------------------------------------------------------------ tipo A: salti esistenti
def _vicino(rete: Rete, lon: float, lat: float, raggio_m: float):
    """(tratto, progressiva) del punto più vicino della rete entro raggio, dal nodo più vicino e dalla proiezione sulla
    linea del suo tratto (e dei tratti a monte e a valle)."""
    if not rete.nodi:
        return None
    ids = np.fromiter(rete.nodi, dtype=np.int64)
    lo = np.array([rete.nodi[i]["lon"] for i in ids])
    la = np.array([rete.nodi[i]["lat"] for i in ids])
    X, Y = _A_3035.transform(lo, la)
    x, y = _A_3035.transform(lon, lat)
    d = np.hypot(X - x, Y - y)
    k = int(np.argmin(d))
    if d[k] > raggio_m + 100:          # i nodi stanno ogni 100 m: la linea può essere più vicina del nodo
        return None
    t0 = rete.nodi[int(ids[k])]["tratto"]
    cand = {t0, *rete.monte.get(t0, [])}
    if rete.tratti[t0].get("valle") in rete.tratti:
        cand.add(rete.tratti[t0]["valle"])
    pt = Point(x, y)
    meglio = None
    for t in cand:
        g = rete.geom_3035(t)
        dd = g.distance(pt)
        if meglio is None or dd < meglio[0]:
            L = float(rete.tratti[t]["lunghezza_m"] or g.length or 1.0)
            meglio = (dd, t, g.project(pt, normalized=True) * L)
    if meglio is None or meglio[0] > raggio_m:
        return None
    return meglio[1], meglio[2]


def _monte_principale(rete: Rete, tid: int):
    m = rete.monte.get(tid) or []
    return max(m, key=lambda t: rete.tratti[t].get("area_valle_km2") or 0) if m else None


def _quota_spostata(rete: Rete, tid: int, s: float, delta: float):
    """(quota, tratto, progressiva) a `delta` metri dal punto (negativo verso monte, lungo l'asta principale)."""
    s2 = s + delta
    while s2 < 0:
        m = _monte_principale(rete, tid)
        if m is None:
            s2 = 0.0
            break
        tid = m
        s2 += float(rete.tratti[tid]["lunghezza_m"] or 0)
    while s2 > float(rete.tratti[tid]["lunghezza_m"] or 0):
        v = rete.tratti[tid].get("valle")
        if v is None or v not in rete.tratti:
            s2 = float(rete.tratti[tid]["lunghezza_m"] or 0)
            break
        s2 -= float(rete.tratti[tid]["lunghezza_m"] or 0)
        tid = v
    return rete.quota_a(tid, s2), tid, s2


def salti_esistenti(rete: Rete, sbarramenti: Iterable | None = None, par: dict | None = None,
                    entro=None) -> list[dict]:
    """Alternative di tipo A: gradini netti della rete e sbarramenti passati come punti ({lon, lat, nome?, id?, …} o
    (lon, lat)). Per gli sbarramenti il salto è la differenza di quota del profilo fra `gradino_max_lunghezza_m` a monte
    e a valle del punto (con almeno un nodo per parte), meno la caduta della pendenza di fondo."""
    par = par or parametri()
    hmin = float(par["H_min_A_m"])
    out = []
    for g in rete.gradini:
        if g["salto_m"] < hmin or (entro is not None and not entro.covers(Point(g["lon"], g["lat"]))):
            continue
        t = g["tratto"]
        a = max(0.0, g["progressiva_m"] - g["lunghezza_m"] / 2)
        b = g["progressiva_m"] + g["lunghezza_m"] / 2
        intervalli = [(t, a, min(b, float(rete.tratti[t]["lunghezza_m"] or b)))]
        pa, pb = rete.punto_a(t, a), rete.punto_a(t, intervalli[0][2])
        tr = rete.tratti[t]
        out.append({"id": f"A-g{g['id']}", "tipo": "A", "fiume": tr.get("nome") or SENZA_NOME,
                    "presa": [round(pa[0], 6), round(pa[1], 6)], "restituzione": [round(pb[0], 6), round(pb[1], 6)],
                    "tracciato": mapping(rete.tracciato(intervalli)), "salto_m": round(g["salto_m"], 2),
                    "lunghezza_m": round(g["lunghezza_m"], 1), "area_km2": round(_area_a(rete, t, a), 2),
                    "origine": "gradino_dtm", "eccesso_m": g.get("eccesso_m"), "posizione": [g["lon"], g["lat"]],
                    "nodi": _nodi_vicini(rete, t, a, b)})
    meta = float(par["gradino_max_lunghezza_m"])
    raggio = float(par["raggio_sbarramento_m"])
    for k, sb in enumerate(sbarramenti or []):
        if isinstance(sb, dict):
            lon, lat = float(sb["lon"]), float(sb["lat"])
        else:
            lon, lat = float(sb[0]), float(sb[1])
            sb = {}
        if entro is not None and not entro.covers(Point(lon, lat)):
            continue
        v = _vicino(rete, lon, lat, raggio)
        if v is None:
            continue
        t, s = v
        # almeno fino al nodo prima e al nodo dopo (i nodi stanno ogni passo_nodi_m)
        ns = rete.per_tratto.get(t) or []
        prima = max([n["progressiva_m"] for n in ns if n["progressiva_m"] <= s - meta] or [max(0.0, s - meta)])
        zm, tm, sm = _quota_spostata(rete, t, s, -(max(meta, s - prima)))
        zv, tv, sv = _quota_spostata(rete, t, s, max(meta, _passo(rete, t)))
        if zm is None or zv is None:
            continue
        lordo = zm - zv
        lung = abs(_distanza(rete, tm, sm, tv, sv))
        fondo = _pendenza_fondo(rete, t, s, float(par["gradino_finestra_fondo_m"]), lung)
        salto = max(0.0, lordo - fondo * lung)
        if salto < hmin:
            continue
        intervalli = _intervalli(rete, tm, sm, tv, sv)
        pa, pb = rete.punto_a(tm, sm), rete.punto_a(tv, sv)
        out.append({"id": f"A-s{sb.get('id', k)}", "tipo": "A", "fiume": rete.tratti[t].get("nome") or sb.get("fiume")
                    or SENZA_NOME, "presa": [round(pa[0], 6), round(pa[1], 6)],
                    "restituzione": [round(pb[0], 6), round(pb[1], 6)], "tracciato": mapping(rete.tracciato(intervalli)),
                    "salto_m": round(salto, 2), "salto_lordo_profilo_m": round(lordo, 2), "lunghezza_m": round(lung, 1),
                    "area_km2": round(_area_a(rete, t, s), 2), "origine": "sbarramento", "posizione": [lon, lat],
                    "sbarramento": {k2: v2 for k2, v2 in sb.items() if k2 not in ("lon", "lat")},
                    "nodi": _nodi_vicini(rete, t, s - meta, s + meta)})
    return out


def _passo(rete: Rete, tid: int) -> float:
    ns = rete.per_tratto.get(tid) or []
    return float(ns[1]["progressiva_m"] - ns[0]["progressiva_m"]) if len(ns) > 1 else 100.0


def _area_a(rete: Rete, tid: int, s: float) -> float:
    ns = [n for n in rete.per_tratto.get(tid) or [] if n["progressiva_m"] <= s + 1e-6]
    if ns:
        return float(ns[-1]["area_km2"])
    return float(rete.tratti[tid].get("area_monte_km2") or 0.0)


def _nodi_vicini(rete: Rete, tid: int, a: float, b: float) -> list:
    ns = rete.per_tratto.get(tid) or []
    prima = [n["id"] for n in ns if n["progressiva_m"] <= a]
    dopo = [n["id"] for n in ns if n["progressiva_m"] >= b]
    return [prima[-1] if prima else (ns[0]["id"] if ns else None), dopo[0] if dopo else (ns[-1]["id"] if ns else None)]


def _intervalli(rete: Rete, t1: int, s1: float, t2: int, s2: float) -> list:
    if t1 == t2:
        return [(t1, s1, s2)]
    out = [(t1, s1, float(rete.tratti[t1]["lunghezza_m"] or 0))]
    t = rete.tratti[t1].get("valle")
    visti = {t1}
    while t is not None and t != t2 and t in rete.tratti and t not in visti:
        visti.add(t)
        out.append((t, 0.0, float(rete.tratti[t]["lunghezza_m"] or 0)))
        t = rete.tratti[t].get("valle")
    out.append((t2, 0.0, s2))
    return out


def _distanza(rete: Rete, t1, s1, t2, s2) -> float:
    return sum(b - a for _t, a, b in _intervalli(rete, t1, s1, t2, s2))


def _pendenza_fondo(rete: Rete, tid: int, s: float, finestra: float, escludi: float) -> float:
    """Pendenza di fondo attorno al punto (fra i nodi a più di metà `escludi` dal punto, entro `finestra`)."""
    z1, *_ = _quota_spostata(rete, tid, s, -finestra / 2)
    z2, *_ = _quota_spostata(rete, tid, s, -escludi / 2)
    z3, *_ = _quota_spostata(rete, tid, s, escludi / 2)
    z4, *_ = _quota_spostata(rete, tid, s, finestra / 2)
    if None in (z1, z2, z3, z4):
        return 0.0
    tratto = max(1.0, finestra - escludi)
    return max(0.0, ((z1 - z2) + (z3 - z4)) / tratto)


# ---------------------------------------------------------------------------------------------- funzione principale
def cerca_salti(archivio: Path, bbox, q_nodo: Callable[[dict], float], sbarramenti=None, parametri_: dict | None = None,
                entro=None, massimo: int | None = None) -> dict:
    """Scouting dei tipi A e B nel riquadro (O, S, E, N) o nell'area `entro` (shapely 4326, prese dentro l'area).
    Restituisce {"A": [...], "B": [...], "coppie_valutate": n} con le alternative nel formato del § 3."""
    par = parametri(**(parametri_ or {}))
    if entro is not None and bbox is None:
        bbox = entro.bounds
    rete = leggi_rete(archivio, bbox, margine_m=float(par["L_max_m"]))
    o, s, e, n = bbox
    prese = [i for i, x in rete.nodi.items() if o <= x["lon"] <= e and s <= x["lat"] <= n
             and (entro is None or entro.covers(Point(x["lon"], x["lat"])))]
    cand = coppie(rete, float(par["L_max_m"]), float(par["H_min_m"]), prese)
    scelte = scelta_golosa(cand, q_nodo, rete, float(par["rendimento_ordine"]), massimo)
    area = entro if entro is not None else shapely.box(o, s, e, n)
    return {"A": salti_esistenti(rete, sbarramenti, par, area), "B": [alternativa_b(c, rete) for c in scelte],
            "coppie_valutate": len(cand)}


# ----------------------------------------------------------------------------------------- profilo (approfondimento)
def percorso(rete: Rete, da_nodo: int, a_nodo: int, d_max: float = 200_000.0) -> tuple[list, list, float, list]:
    """(nodi, intervalli, lunghezza, distanze dei nodi) da `da_nodo` a `a_nodo` verso valle; ValueError se a_nodo non è
    a valle."""
    nodi = [rete.nodi[da_nodo]]
    dist = [0.0]
    for n, d, iv in rete.a_valle(da_nodo, d_max):
        nodi.append(n)
        dist.append(d)
        if n["id"] == a_nodo:
            return nodi, iv, d, dist
    raise ValueError(f"il nodo {a_nodo} non è a valle del nodo {da_nodo} entro {d_max:.0f} m")


def _quote_raster(percorso_raster: str, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Quote di un raster nei punti (NaN fuori o senza dato)."""
    import rasterio
    from .rete import opzioni_gdal, percorso_dtm
    p = percorso_dtm(percorso_raster)
    if p.startswith("/vsicurl/"):
        import os
        for k, v in opzioni_gdal().items():
            os.environ.setdefault(k, v)
    with rasterio.open(p) as ds:
        t = Transformer.from_crs("EPSG:4326", ds.crs, always_xy=True)
        x, y = t.transform(lon, lat)
        o, s, e, n = min(x), min(y), max(x), max(y)
        w = rasterio.windows.from_bounds(o, s, e, n, transform=ds.transform).round_offsets().round_lengths()
        w = rasterio.windows.Window(w.col_off - 2, w.row_off - 2, w.width + 5, w.height + 5)
        dati = ds.read(1, window=w, boundless=True, masked=True)
        z = np.ma.filled(dati.astype(np.float64), np.nan)
        tw = ds.window_transform(w)
        rr, cc = rasterio.transform.rowcol(tw, np.asarray(x), np.asarray(y))
        rr, cc = np.asarray(rr, dtype=int), np.asarray(cc, dtype=int)
        ok = (rr >= 0) & (cc >= 0) & (rr < z.shape[0]) & (cc < z.shape[1])
        out = np.full(len(lon), np.nan)
        out[ok] = z[rr[ok], cc[ok]]
        out[(out < -500) | (out > 9000)] = np.nan
    return out


def quote_pst(lon: np.ndarray, lat: np.ndarray, cartella: Path | None = None) -> np.ndarray:
    """Quote dal DTM 1 m del LiDAR PST del MASE scaricato sul momento (funzioni della fase 10: `edifici3d.dbsn`
    `riquadro_pst` e `scarica_pst`), riquadro per riquadro, file cancellati alla fine. NaN dove il LiDAR non c'è."""
    import shutil
    import sys
    import tempfile
    radice = Path(__file__).resolve().parents[2] / "fase10-edifici3d"
    if str(radice) not in sys.path:
        sys.path.insert(0, str(radice))
    from edifici3d import dbsn   # noqa: E402 - modulo della fase 10
    tmp = Path(tempfile.mkdtemp(prefix="idro_pst_", dir=cartella))
    out = np.full(len(lon), np.nan)
    try:
        fatti: dict = {}
        passo = max(1, len(lon) // 50)
        for k in list(range(0, len(lon), passo)) + [len(lon) - 1]:
            rq = dbsn.riquadro_pst(float(lon[k]), float(lat[k]))
            if not rq or rq.get("tavola") in fatti:
                continue
            c = tmp / str(rq["tavola"])
            c.mkdir()
            fatti[rq["tavola"]] = dbsn.scarica_pst(rq, "dtm_1x1", c)
        for tif in fatti.values():
            z = _quote_raster(str(tif), lon, lat)
            out = np.where(np.isnan(out), z, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def profilo(archivio, da_nodo: int, a_nodo: int, dtm_fine=None, passo_m: float | None = None) -> dict:
    """Profilo fra due nodi della rete (da monte a valle). `archivio`: percorso dell'archivio o una `Rete` già letta.

    Senza `dtm_fine`: le quote dei nodi (profilo monotono della rete). Con `dtm_fine` (percorso o URL di un raster,
    funzione `quote(lon, lat) -> array`, oppure "pst" per il LiDAR del PST letto sul momento): il tracciato si
    campiona ogni `passo_profilo_fine_m` e il profilo si rifà monotono; dove il DTM fine non ha dato restano le quote
    della rete. Restituisce {punti: [{progressiva_m, lon, lat, quota_m, quota_monotona_m}], salto_m, lunghezza_m,
    fonte, gradini: [...]}."""
    par = parametri()
    rete = archivio if isinstance(archivio, Rete) else _rete_per_percorso(Path(archivio), da_nodo, a_nodo)
    nodi, intervalli, L, dist = percorso(rete, da_nodo, a_nodo)
    if dtm_fine is None:
        s = np.array(dist)
        lon = np.array([n["lon"] for n in nodi])
        lat = np.array([n["lat"] for n in nodi])
        q = np.array([n["quota_m"] for n in nodi], dtype=float)
        fonte = "rete"
    else:
        passo = float(passo_m or par["passo_profilo_fine_m"])
        linea = _in_3035(rete.tracciato(intervalli))
        n = max(2, int(linea.length // passo) + 1)
        fr = np.linspace(0.0, 1.0, n)
        pts = [linea.interpolate(f, normalized=True) for f in fr]
        X = np.array([p.x for p in pts])
        Y = np.array([p.y for p in pts])
        lon, lat = _DA_3035.transform(X, Y)
        lon, lat = np.asarray(lon), np.asarray(lat)
        s = fr * L
        if callable(dtm_fine):
            q = np.asarray(dtm_fine(lon, lat), dtype=float)
            fonte = getattr(dtm_fine, "__name__", "funzione")
        elif str(dtm_fine).lower() == "pst":
            q = quote_pst(lon, lat)
            fonte = "LiDAR PST del MASE (CC BY 4.0)"
        else:
            q = _quote_raster(str(dtm_fine), lon, lat)
            fonte = str(dtm_fine)
        q_rete = np.interp(s, np.array(dist), [x["quota_m"] for x in nodi])
        q = np.where(np.isnan(q), q_rete, q)
    qm = np.minimum.accumulate(q)
    gr = trova_gradini(s, qm, float(par["gradino_min_m"]), float(par["gradino_max_lunghezza_m"]),
                       float(par["gradino_finestra_fondo_m"]))
    return {"punti": [{"progressiva_m": round(float(a), 1), "lon": round(float(b), 7), "lat": round(float(c), 7),
                       "quota_m": round(float(d), 2), "quota_monotona_m": round(float(e), 2)}
                      for a, b, c, d, e in zip(s, lon, lat, q, qm)],
            "salto_m": round(float(qm[0] - qm[-1]), 2), "lunghezza_m": round(float(L), 1), "fonte": fonte,
            "gradini": [{"progressiva_m": round(float((s[g["i"]] + s[g["j"]]) / 2), 1), "salto_m": round(g["salto"], 2),
                         "eccesso_m": round(g["eccesso"], 2)} for g in gr]}


def _rete_per_percorso(archivio: Path, da_nodo: int, a_nodo: int) -> Rete:
    db = _connetti(archivio)
    try:
        r = db.execute("SELECT MIN(lon), MIN(lat), MAX(lon), MAX(lat) FROM nodi WHERE id IN (?, ?)",
                       (da_nodo, a_nodo)).fetchone()
    finally:
        db.close()
    if r is None or r[0] is None:
        raise ValueError("nodi non trovati nell'archivio")
    return leggi_rete(archivio, r, margine_m=2000.0)


# -------------------------------------------------------------------------------------------- riga di comando
def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("salti", help="cerca i salti (tipi A e B) in un riquadro dell'archivio della rete")
    p.add_argument("--archivio", required=True)
    p.add_argument("--riquadro", required=True, help="O,S,E,N in gradi")
    p.add_argument("--q-specifica", type=float, default=0.02,
                   help="SOLO PROVA: portata = q_specifica × area (m³/s per km²) finché non c'è portate.py")
    p.add_argument("--sbarramenti", default=None, help="GeoJSON di punti (sbarramenti, traverse)")
    p.add_argument("--massimo", type=int, default=50)
    p.set_defaults(funzione=_comando_salti)
    p = sub.add_parser("profilo", help="profilo fra due nodi della rete (approfondimento)")
    p.add_argument("--archivio", required=True)
    p.add_argument("--da", type=int, required=True)
    p.add_argument("--a", type=int, required=True)
    p.add_argument("--dtm-fine", default=None, help="raster, URL o «pst» (LiDAR PST sul momento)")
    p.set_defaults(funzione=_comando_profilo)


def _comando_salti(a) -> dict:
    import json
    rq = tuple(float(v) for v in a.riquadro.split(","))
    sb = None
    if a.sbarramenti:
        d = json.loads(Path(a.sbarramenti).read_text(encoding="utf-8"))
        sb = [{"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1],
               **(f.get("properties") or {})} for f in d.get("features", [])]
    q = lambda n: a.q_specifica * n["area_km2"]   # noqa: E731 - solo prova
    r = cerca_salti(Path(a.archivio), rq, q, sbarramenti=sb, massimo=a.massimo)
    r["nota"] = f"portata di prova = {a.q_specifica} m³/s per km² × area (non è la portata di portate.py)"
    return r


def _comando_profilo(a) -> dict:
    return profilo(Path(a.archivio), a.da, a.a, dtm_fine=a.dtm_fine)
