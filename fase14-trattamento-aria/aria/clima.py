"""Clima per il trattamento aria (30/12/2026): gemello Python di fase5-sito/sito/clima_aria.js.

- giornata_tipo(): 24 ore di progetto (estate o inverno), media dei giorni reali vicini al livello scelto;
- bin_tabella(): ore per classe di T × mese × fascia oraria con T, UR, x, h medie coincidenti;
- plausibile(): la coppia T/UR si trova nelle ore reali?
- brina_esterna(): ore a rischio di brina sulla batteria esterna di una pompa di calore (indicatore);
- da_anno_tipo(): risposta di /api/anno-tipo/{istat}/ore → serie {t, ur, inizio (UTC), n}.
«serie» = {"t", "ur": array °C e %, "p": Pa, "inizio": datetime UTC}. Come nel browser T, UR, x e h sono in float32; le ore
del giorno sono quelle locali (psicro.campi_orari). Statistiche della serie, non valori di norma.
"""
from __future__ import annotations

import datetime as dt
import math
import re

import numpy as np

from . import psicro as P
from .ore import _vettori32

FASCE = ((0, 4), (4, 8), (8, 12), (12, 16), (16, 20), (20, 24))
BRINA = {"tMin": -5, "tMax": 5, "urMin": 90}
GIORNI, GIORNI_MINIMI, SCARTO_MAX, ORE_MINIME = 15, 5, 1.0, 30


def _prepara(serie):
    t, ur, V = _vettori32(serie["t"], serie["ur"], serie["p"])
    return t, ur, V, P.campi_orari(serie["inizio"], len(t))


def _valide(V, indici):
    sel = np.arange(len(V["x"])) if indici is None else np.asarray(indici, dtype=np.int64)
    return sel[np.isfinite(V["x"][sel])]


def giornata_tipo(serie, stagione, livello=None, giorni=GIORNI, indici=None) -> dict | None:
    """T di progetto = percentile delle ore; giorni locali completi con la massima (inverno: minima) più vicina, entro 1 K e
    almeno 5; media di T e x ora per ora, UR e h della coppia media."""
    inverno = stagione == "inverno"
    t, ur, V, C = _prepara(serie)
    lv = livello if livello is not None else (99 if inverno else 1)
    sel = _valide(V, indici)
    if len(sel) < 24:
        return None
    tp = P.quantile(np.sort(t[sel].astype(np.float32)), 1 - lv / 100)
    chiave = C["anno"].astype(np.int64) * 10000 + C["mmgg"]
    inizi = np.concatenate([[0], np.nonzero(np.diff(chiave))[0] + 1, [len(t)]])
    nel = np.ones(len(t), dtype=bool) if indici is None else np.isin(np.arange(len(t)), sel)
    cand = []
    for a, b in zip(inizi[:-1], inizi[1:]):
        if b - a == 24 and np.isfinite(V["x"][a:b]).all() and (C["ora"][a:b] == np.arange(24)).all() and nel[a:b].any():
            cand.append((abs((t[a:b].min() if inverno else t[a:b].max()) - tp), int(a)))
    if not cand:
        return None
    cand.sort()
    usati = [c for k, c in enumerate(cand) if k < max(1, round(giorni)) and (c[0] <= SCARTO_MAX or k < GIORNI_MINIMI)]
    tm = np.mean([t[a:a + 24] for _, a in usati], axis=0)
    xm = np.mean([V["x"][a:a + 24] for _, a in usati], axis=0)
    hm = [P.entalpia(a, b) for a, b in zip(tm, xm)]
    um = [min(100.0, 100 * P.pw_da_x(b, serie["p"]) / P.psat(a)) for a, b in zip(tm, xm)]
    picco = np.argmin if inverno else np.argmax
    return {"stagione": "inverno" if inverno else "estate", "livello": lv, "tProgetto": tp, "t": tm.tolist(), "x": xm.tolist(),
            "ur": um, "h": hm, "giorniUsati": len(usati),
            "giorni": [f"{C['anno'][a]}-{C['mese'][a]:02d}-{C['giorno'][a]:02d}" for a in sorted(a for _, a in usati)],
            "scartoMax": usati[-1][0], "oraPiccoT": int(picco(tm)), "oraPiccoH": int(picco(hm))}


def nella_fascia(ora, fascia):
    da, a = fascia
    return da <= ora < a if da < a else ora >= da or ora < a


def bin_tabella(serie, indici=None, passo=1, fasce=FASCE) -> list[dict]:
    t, ur, V, C = _prepara(serie)
    di_ora = np.array([next((k for k, f in enumerate(fasce) if nella_fascia(o, f)), -1) for o in range(24)])
    sel = _valide(V, indici)
    sel = sel[di_ora[C["ora"][sel]] >= 0]
    k = np.stack([np.floor(t[sel] / passo).astype(int), C["mese"][sel], di_ora[C["ora"][sel]]], axis=1)
    if not len(k):
        return []
    chiavi, inv = np.unique(k, axis=0, return_inverse=True)
    inv = inv.ravel()
    ore = np.bincount(inv)
    m = {n: np.bincount(inv, weights=v[sel]) / ore for n, v in (("t", t), ("ur", ur), ("x", V["x"]), ("h", V["h"]))}
    return [{"da": float(c * passo), "a": float((c + 1) * passo), "mese": int(me), "fascia": int(f), "ore": int(ore[i]),
             **{n: float(v[i]) for n, v in m.items()}} for i, (c, me, f) in enumerate(chiavi)]


def plausibile(serie, t, ur) -> dict:
    """Campo di UR fra 0,5 % e 99,5 % delle ore entro ±1 °C dalla T; ok None con meno di 30 ore."""
    T = np.asarray(serie["t"], dtype=np.float32).astype(float)
    U = np.asarray(serie["ur"], dtype=np.float32).astype(float)
    v = np.isfinite(T) & np.isfinite(U)
    T, U = T[v], U[v]
    q = U[np.abs(T - t) <= 1 + 1e-6]
    fuori = bool(not len(T) or t < T.min() or t > T.max())
    if len(q) < ORE_MINIME:
        return {"ok": None, "urMin": math.nan, "urMax": math.nan, "urTipica": math.nan, "ore": len(q), "fuori": fuori}
    o = np.sort(q)
    lo, hi = P.quantile(o, 0.005), P.quantile(o, 0.995)
    return {"ok": bool(lo <= ur <= hi), "urMin": lo, "urMax": hi, "urTipica": float(q.mean()), "ore": len(q), "fuori": fuori}


def brina_esterna(serie, indici=None, tMin=BRINA["tMin"], tMax=BRINA["tMax"], urMin=BRINA["urMin"]) -> dict:  # noqa: N803
    t, ur, V, C = _prepara(serie)
    sel = _valide(V, indici)
    si = sel[(t[sel] >= tMin) & (t[sel] <= tMax) & (ur[sel] >= urMin)]
    return {"ore": len(si), "oreValide": len(sel), "mesi": np.bincount(C["mese"][si], minlength=13)[1:].tolist()}


def da_anno_tipo(j: dict) -> dict:
    """Le 8.760 ore dell'anno tipo sono in ora solare (UTC+1 fisso): l'inizio passa in UTC, come le serie orarie."""
    if not j.get("ur"):
        raise ValueError("la risposta dell'anno tipo non ha l'umidità relativa")
    inizio = dt.datetime.fromisoformat(re.sub(r"Z$", "+00:00", j["inizio"])).astimezone(dt.timezone.utc)
    return {"t": np.asarray(j["t"], dtype=np.float32), "ur": np.asarray(j["ur"], dtype=np.float32), "inizio": inizio, "n": len(j["t"]),
            "p": P.pressione(j.get("quota_m") or 0), "annoTipo": True}
