"""Firma energetica con la temperatura esterna a periodo scelto: gemello Python di fase5-sito/sito/firma_energetica.js
(pagina «Consumi, firma energetica e priorità»). Stesse funzioni, stesse chiavi, stessi numeri.

Consumi nell'unità del vettore (kWh o Smc), potenze medie in unità all'ora (kW o Smc/h), T in °C, istanti in ms UTC.

Modelli (y = potenza media del periodo, T = temperatura esterna media sulle stesse ore):
    costante  y = b                              retta  y = b + s·T                               (un tratto)
    risc      y = b + sh·max(0, Th − T)          raffr  y = b + sc·max(0, T − Tc)                 (due tratti)
    entrambi  y = b + sh·max(0, Th − T) + sc·max(0, T − Tc),  Th ≤ Tc                             (tre tratti)

Per ogni coppia di T di cambio i minimi quadrati sono esatti (somme progressive); le T si cercano a griglia (0,5 °C per
`entrambi`, poi 0,1 e 0,01 °C) con almeno max(3, 5 %) punti su ogni tratto inclinato e pendenze positive.
Scelta automatica: BIC = n'·ln(SSE/n) + k·ln n', con k parametri (T di cambio comprese) e n' = n / A.
A (campo `allarga`) = varianza della media di residui AR(1) con correlazione ρ fra periodi vicini, su sequenze lunghe in media
L periodi, rispetto a residui indipendenti:
    A = 1 + 2ρ/(1−ρ) − 2ρ(1−ρ^L) / (L(1−ρ)²)
Covarianza dei parametri = A·s²·(JᵀJ)⁻¹, s² = SSE/(n−k), J derivate della firma (linearizzata nelle T di cambio); intervalli al
95 % con la t di Student a n−k gradi di libertà. CV(RMSE) = s / media.
Confronto fra riferimento ed esame: Var = gᵀ·Cov·g + A·s²·Σore², g = Σ ore·∂y/∂parametri.

I controlli dei dati (`coerenza`) segnalano e basta: chi usa la firma decide che cosa escludere (`escluse` in `periodi`).
"""
from __future__ import annotations

import datetime as dt
import math
from bisect import bisect_left, bisect_right
from functools import lru_cache

import numpy as np

ORA, GIORNO = 3600000, 86400000
MODELLI = ["costante", "retta", "risc", "raffr", "entrambi"]
MINIMI = {"costante": 3, "retta": 4, "risc": 6, "raffr": 6, "entrambi": 9}
EPOCA = dt.date(1970, 1, 1)
NAN = float("nan")


def _fin(x) -> bool:
    return x is not None and isinstance(x, (int, float, np.floating, np.integer)) and math.isfinite(x)


# ------------------------------------------------------------------------------------------------ calendario italiano
def _utc(a: int, mese: int, g: int, minuti: float = 0) -> int:
    return int((dt.date(a, mese, 1) - EPOCA).days + g - 1) * GIORNO + int(minuti) * 60000


def _data(d: int) -> dt.date:
    return EPOCA + dt.timedelta(days=int(d))


@lru_cache(None)
def _cambi(a: int) -> tuple[int, int]:
    def ultima(m):
        x = dt.date(a, m, 31)
        return x.day - (x.weekday() + 1) % 7
    return _utc(a, 3, ultima(3), 60), _utc(a, 10, ultima(10), 60)


def scarto(ms: int) -> int:
    c = _cambi(_data(ms // GIORNO).year)
    return 2 if c[0] <= ms < c[1] else 1


def da_civile(a: int, mese: int, g: int, minuti: float, seconda: bool = False) -> int | None:
    w = _utc(a, mese, g, minuti)
    u2, u1 = w - 2 * ORA, w - ORA
    e2, e1 = scarto(u2) == 2, scarto(u1) == 1
    if e1 and e2:
        return u1 if seconda else u2
    return u2 if e2 else u1 if e1 else None


def _doppia(a, mese, g, minuti) -> bool:
    w = _utc(a, mese, g, minuti)
    return scarto(w - 2 * ORA) == 2 and scarto(w - ORA) == 1


@lru_cache(None)
def _pasqua(a: int) -> int:
    """Pasqua gregoriana (algoritmo di Meeus/Jones/Butcher), in giorni dal 1/1/1970."""
    b, c, d = a % 19, a // 100, a % 100
    e, f, g = c // 4, c % 4, (8 * c + 13) // 25
    j = (19 * b + c - e - g + 15) % 30
    n = (32 + 2 * f + 2 * (d // 4) - j - d % 4) % 7
    q = (b + 11 * j + 22 * n) // 451
    m = j + n - 7 * q + 114
    return (dt.date(a, m // 31, m % 31 + 1) - EPOCA).days


FISSE = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}


@lru_cache(None)
def festivo(d: int) -> bool:
    if (d + 4) % 7 == 0:
        return True
    x = _data(d)
    return (x.month, x.day) in FISSE or d == _pasqua(x.year) + 1 or (x.year >= 2026 and (x.month, x.day) == (10, 4))


def sabato(d: int) -> bool:
    return (d + 4) % 7 == 6


def giorno_locale(ms: int) -> int:
    return (ms + scarto(ms) * ORA) // GIORNO


def ora_locale(ms: int) -> int:
    return (ms + scarto(ms) * ORA) // ORA % 24


# ------------------------------------------------------------------------------------------------ dalle righe alle ore
def serie_oraria(righe: list[dict], passo: int) -> dict | None:
    """righe = [{a, mese, g, min, kwh|None, ms?, piega?}] (EUGENIO_CURVE.leggiRighe) → serie oraria UTC con i difetti contati."""
    per = 60 / passo
    visti: dict[int, float] = {}
    out = {"passo": passo, "doppi": 0, "inesistenti": 0, "sdoppiate": 0, "parziali": 0, "senza_valore": 0}
    diversi, negativi, singole = set(), set(), {}
    lunghi = {_utc(x["a"], x["mese"], x["g"]) for x in righe if x.get("ms") is None and x.get("piega") and x["min"] >= 1380}
    for x in righe:
        ms, due, con_ms = x.get("ms"), False, x.get("ms") is not None
        if not con_ms:
            g0 = _utc(x["a"], x["mese"], x["g"])
            if g0 in lunghi:
                ms = g0 - 2 * ORA + (1440 if x.get("piega") else x["min"]) * 60000
            else:
                ms = da_civile(x["a"], x["mese"], x["g"], x["min"], bool(x.get("piega")))
                if ms is None:
                    out["inesistenti"] += bool(x["kwh"])
                    continue
                due = _doppia(x["a"], x["mese"], x["g"], x["min"])
        c_e = ms in visti
        if c_e and due and not x.get("piega"):
            ms += ORA
            c_e = ms in visti
            singole.pop(ms - ORA, None)
        elif due:
            if x.get("piega"):
                singole.pop(ms - ORA, None)
            else:
                singole[ms] = True
        k = float(x["kwh"]) if _fin(x["kwh"]) else NAN
        if not c_e:
            visti[ms] = k
            continue
        y = visti[ms]
        c = _cambi(_data(ms // GIORNO).year)[1]
        zero = lambda v: v != v or v == 0                                                      # noqa: E731
        if not con_ms and giorno_locale(ms) == giorno_locale(c) and not due and (zero(k) or zero(y)):
            visti[ms] = (0 if zero(y) else y) + (0 if zero(k) else k)
            continue
        out["doppi"] += 1
        if k == k and y == y and abs(k - y) > 1e-9:
            diversi.add(ms // ORA)
        if k == k:
            visti[ms] = k
    if not visti:
        return None
    h0 = min(visti) // ORA
    n = max(visti) // ORA - h0 + 1
    somma, conta = np.zeros(n), np.zeros(n, int)
    for ms, y in visti.items():
        i = ms // ORA - h0
        if y == y:
            somma[i] += y
            conta[i] += 1
            if y < 0:
                negativi.add(i)
        else:
            out["senza_valore"] += 1
    v = np.where(conta >= per, somma, np.nan)
    out["parziali"] = int(((conta > 0) & (conta < per)).sum())
    for a in dict.fromkeys(ms // ORA - h0 for ms in singole):
        vic = [v[j] for j in (a - 1, a + 2) if 0 <= j < n and v[j] == v[j]]
        if a + 1 < n and v[a + 1] != v[a + 1] and v[a] > 0 and v[a] >= 1.5 * max([0.0, *vic]):
            v[a] /= 2
            v[a + 1] = v[a]
            out["sdoppiate"] += 1
    return {"inizio": h0 * ORA, "n": int(n), "v": v, **out, "negativi": sorted(negativi), "diversi": sorted(h - h0 for h in diversi),
            "conOra": any(x.get("ms") is not None for x in righe)}


def allinea_meteo(s: dict, m: dict) -> np.ndarray:
    t = np.full(s["n"], np.nan)
    d = round((s["inizio"] - m["inizio"]) / ORA)
    mt = np.array([NAN if x is None else x for x in m["t"]], float)
    a, b = max(0, -d), min(s["n"], len(mt) - d)
    if b > a:
        t[a:b] = mt[a + d:b + d]
    return t


# ------------------------------------------------------------------------------------------------ statistica di base
def quantile(o, q: float) -> float:
    p = q * (len(o) - 1)
    i = math.floor(p)
    return float(o[i] + (p - i) * (o[i + 1] - o[i])) if i + 1 < len(o) else float(o[i])


def _beta_inc(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    f = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))

    def cf(a, b, x):
        c, d = 1.0, 1 - (a + b) * x / (a + 1)
        d = 1 / (d if abs(d) >= 1e-300 else 1e-300)
        h = d
        for m in range(1, 501):
            for pari, k in ((True, m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))), (False, -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)))):
                d = 1 + k * d
                d = 1 / (d if abs(d) >= 1e-300 else 1e-300)
                c = 1 + k / c
                c = c if abs(c) >= 1e-300 else 1e-300
                h *= d * c
            if abs(d * c - 1) < 1e-14:
                return h
        return h
    return f * cf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - f * cf(b, a, 1 - x) / b


@lru_cache(4096)
def t95(gl: float) -> float:
    """t di Student: valore con probabilità 95 % fra −t e +t, per bisezione sulla beta incompleta."""
    a, b = 1.9, 13.0
    for _ in range(60):
        m = (a + b) / 2
        if _beta_inc(gl / 2, 0.5, gl / (gl + m * m)) > 0.05:
            a = m
        else:
            b = m
    return (a + b) / 2


# ------------------------------------------------------------------------------------------------ controlli dei dati
def _tratti(vero, minimo: int) -> list[list[int]]:
    out, da = [], -1
    for i, x in enumerate([*vero, False]):
        if x and da < 0:
            da = i
        if not x and da >= 0:
            if i - da >= minimo:
                out.append([da, i - 1])
            da = -1
    return out


def _espandi(tratti) -> list[int]:
    return [i for a, b in tratti for i in range(a, b + 1)]


def _salti(s: dict) -> list[dict]:
    v, n = s["v"], s["n"]
    D = np.array([giorno_locale(s["inizio"] + i * ORA) for i in range(n)])
    D -= D[0]
    nd, prima = int(D[-1]) + 1, {}
    for i, d in enumerate(D):
        prima.setdefault(int(d), i)
    inizi = [prima.get(d) for d in range(nd)] + [n]
    giorni = [v[inizi[d]:inizi[d + 1]] for d in range(nd)]

    def quant(a, b):
        x = np.concatenate(giorni[a:b])
        x = np.sort(x[np.isfinite(x)])
        return None if len(x) < 120 else [quantile(x, q) for q in (0.1, 0.5, 0.9)]

    H = [ora_locale(s["inizio"] + i * ORA) for i in range(n)]

    def mediane(a, b):
        x = [[] for _ in range(24)]
        for i in range(inizi[a], inizi[b]):
            if np.isfinite(v[i]):
                x[H[i]].append(v[i])
        return [quantile(np.sort(o), 0.5) if o else 0 for o in x]

    def stessa_forma(d, f):
        """Un cambio di unità non tocca la forma della giornata: anche le singole ore cambiano di quel rapporto."""
        e = sorted(abs(math.log(b / a / f)) for a, b in zip(mediane(max(0, d - 14), d), mediane(d, min(nd, d + 14))) if a > 0 and b > 0)
        return len(e) < 6 or quantile(np.array(e), 0.5) < 0.2

    def prova(d):
        if d < 7 or nd - d < 7:
            return None
        A, B = quant(max(0, d - 14), d), quant(d, min(nd, d + 14))
        if not A or not B:
            return None
        r = [math.log(b / a) for a, b in zip(A, B) if a > 0 and b > 0]
        if len(r) < 2:
            return None
        for f, tol in ((4, 0.12), (0.25, 0.12), (1000, 0.25), (0.001, 0.25)):
            e = [abs(x - math.log(f)) for x in r]
            if max(e) < tol:
                return (f, sum(e)) if stessa_forma(d, f) else None
        return None
    out, d = [], 7
    while d <= nd - 7:
        m = prova(d)
        if m:
            dove = d
            for k in range(d + 1, d + 14):
                x = prova(k)
                if x and x[0] == m[0] and x[1] < m[1]:
                    m, dove = x, k
            out.append({"i": inizi[dove], "fattore": m[0]})
            d = dove + 13
        d += 1
    return out


def _spostamenti(s: dict, salta: set) -> list[dict]:
    v, fine, out = s["v"], s["inizio"] + s["n"] * ORA, []

    def profilo(da, a):
        S, C = [0.0] * 24, [0] * 24
        for ms in range(max(da, s["inizio"]), min(a, fine), ORA):
            i, d = (ms - s["inizio"]) // ORA, giorno_locale(ms)
            if v[i] != v[i] or i in salta or festivo(d) or sabato(d):
                continue
            h = ora_locale(ms)
            S[h] += v[i]
            C[h] += 1
        if min(C) < 8:
            return None
        m = [x / c for x, c in zip(S, C)]
        d = [m[h] - m[h - 1] for h in range(24)]
        q = math.sqrt(sum(x * x for x in d))
        return [x / q for x in d] if q > 1e-9 * max(map(abs, m)) else None
    for a in range(_data(s["inizio"] // GIORNO).year, _data(fine // GIORNO).year + 1):
        for k, c in enumerate(_cambi(a)):
            P, Q = profilo(c - 28 * GIORNO, c), profilo(c, c + 28 * GIORNO)
            if not P or not Q:
                continue
            r = [sum(p * Q[(h + j) % 24] for h, p in enumerate(P)) for j in (-2, -1, 0, 1, 2)]
            m = 2
            for j, x in enumerate(r):
                if x > r[m] + 1e-12:
                    m = j
            netto = m != 2 and r[m] > 0.85 and r[m] - r[2] > 0.1
            out.append({"anno": a, "quando": "ottobre" if k else "marzo", "ore": m - 2 if netto else 0, "r0": r[2], "r": r[m]})
    return out


def coerenza(s: dict, t, *, bollette=(), stessa_unita=True, zeri=24, fermi=48, tolleranza=0.03) -> list[dict]:
    v, n, out = s["v"], s["n"], []
    ok = lambda x: "ok" if x else "attenzione"                                                  # noqa: E731

    def metti(id_, esito, dati, ore=()):
        out.append({"id": id_, "esito": esito, "dati": dati, "ore": list(ore), "escludibile": len(ore) > 0})
    lungo = lambda tt: sorted(tt, key=lambda x: (-(x[1] - x[0]), x[0]))[:5]                      # noqa: E731
    massimo = lambda tt: max([b - a + 1 for a, b in tt], default=0)                              # noqa: E731
    presenti = np.isfinite(v)
    buchi = _tratti(~presenti, 1)
    metti("mancanti", ok(not buchi), {"ore": int(n - presenti.sum()), "tratti": len(buchi), "massimo": massimo(buchi), "parziali": s["parziali"],
                                       "valide": int(presenti.sum()), "elenco": lungo(buchi)})
    metti("doppioni", ok(not s["doppi"] and not s["inesistenti"]), {"doppi": s["doppi"], "diversi": len(s["diversi"]), "sdoppiate": s["sdoppiate"],
                                                                    "inesistenti": s["inesistenti"]}, s["diversi"])
    metti("negativi", ok(not s["negativi"]), {"ore": len(s["negativi"])}, s["negativi"])
    zz = _tratti([x == x and abs(x) < 1e-9 for x in v], zeri)
    metti("zeri", ok(not zz), {"ore": len(_espandi(zz)), "tratti": len(zz), "minimo": zeri, "massimo": massimo(zz), "elenco": lungo(zz)}, _espandi(zz))
    ff, da = [], 0
    for i in range(1, n + 1):
        if i == n or v[i] != v[da]:
            if i - da >= fermi and v[da] == v[da] and abs(v[da]) >= 1e-9:
                ff.append([da, i - 1])
            da = i
    metti("fermi", ok(not ff), {"ore": len(_espandi(ff)), "tratti": len(ff), "minimo": fermi, "elenco": ff[:5]}, _espandi(ff))
    J, livelli = _salti(s), [(0, 1)]
    for x in J:
        livelli.append((x["i"], livelli[-1][1] * x["fattore"]))
    conta, tratto = {}, []
    for k, (i, f) in enumerate(livelli):
        b = livelli[k + 1][0] if k + 1 < len(livelli) else n
        conta[f] = conta.get(f, 0) + b - i
        tratto.append((i, b - 1, f))
    buono = max(conta, key=conta.get)
    fuori = [i for i in _espandi([(a, b) for a, b, f in tratto if f != buono]) if v[i] == v[i]] if J else []
    metti("unita", ok(not J), {"salti": J}, fuori)
    esclusi = set(fuori)
    base = np.sort([x for i, x in enumerate(v) if x == x and x >= 1e-9 and i not in esclusi])
    limite, picchi = None, []
    if len(base) >= 100:
        p99 = quantile(base, 0.99)
        limite = max(p99 + 3 * (p99 - quantile(base, 0.5)), 1.5 * p99)
        picchi = [i for i, x in enumerate(v) if x > limite and i not in esclusi]
    metti("anomali", "non_verificabile" if limite is None else ok(not picchi), {"ore": len(picchi), "limite": limite, "massimo": float(max([v[i] for i in picchi], default=0))}, picchi)
    C = _spostamenti(s, set(picchi))
    voti = [x["ore"] if x["quando"] == "marzo" else -x["ore"] for x in C if x["ore"]]
    concordi = bool(voti) and len(set(voti)) == 1 and len(voti) * 2 >= len(C)
    metti("ora", "non_verificabile" if not C else ok(not concordi), {"cambi": C, "ore": voti[0] if concordi else 0})
    if bollette and stessa_unita:
        mesi = {x["k"]: x["y"] * x["attese"] for x in periodi(s, None, periodo="mese", copertura=0.99)["punti"]}
        r = [{"mese": b["mese"], "bolletta": b["consumo"], "curva": mesi.get(int(b["mese"][:4]) * 12 + int(b["mese"][5:7]) - 1)} for b in bollette]
        r = [x for x in r if x["curva"] is not None and _fin(x["bolletta"])]
        tc, tb = sum(x["curva"] for x in r), sum(x["bolletta"] for x in r)
        q = tc / tb if tb > 0 else None
        fattore = next((k for k in (4, 0.25, 1000, 0.001) if abs(q / k - 1) < 0.1), None) if q and q > 0 else None
        buona = q is not None and abs(q - 1) <= tolleranza and all(abs(x["curva"] - x["bolletta"]) <= 0.05 * max(abs(x["bolletta"]), 0.02 * tb) for x in r)
        metti("bollette", "non_verificabile" if q is None else ok(buona), {"mesi": r, "curva": tc, "totale": tb, "rapporto": q, "fattore": fattore})
    else:
        metti("bollette", "non_verificabile", {"mesi": [], "rapporto": None, "fattore": None, "unita": bool(bollette)})
    if t is not None:
        senza = int((presenti & ~np.isfinite(t)).sum())
        metti("meteo", ok(not senza), {"ore": senza, "valide": int(presenti.sum())})
    else:
        metti("meteo", "non_verificabile", {"ore": None, "valide": int(presenti.sum())})
    visti = {_data(giorno_locale(s["inizio"] + i * ORA)).month for i in range(0, n, 24) if v[i] == v[i]}
    metti("stagioni", ok(len(visti) == 12), {"mesi": len(visti), "giorni": n / 24})
    return out


# ------------------------------------------------------------------------------------------------ punti della firma
def periodi(s: dict, t, *, periodo="settimana", giorni="insieme", sabato_come="feriale", copertura=0.9, escluse=None, da=None, a=None) -> dict:
    """Un punto per periodo: y = potenza media e t = T media sulle stesse ore valide; sotto la copertura minima il periodo si scarta."""
    margine = {"ora": 0, "mese": 32 * 24}.get(periodo, 8 * 24)
    h0, v, gruppi = s["inizio"] // ORA, s["v"], {}
    for i in range(-margine, s["n"] + margine):
        ms = s["inizio"] + i * ORA
        d = giorno_locale(ms)
        f = festivo(d) or (sabato_come == "festivo" and sabato(d))
        if (giorni == "feriali" and f) or (giorni == "festivi" and not f):
            continue
        g = 0 if giorni == "insieme" else int(f)
        if periodo == "ora":
            k = h0 + i
        elif periodo == "giorno":
            k = d
        elif periodo == "settimana":
            k = (d + 3) // 7
        else:
            x = _data(d)
            k = x.year * 12 + x.month - 1
        x = gruppi.setdefault((k, g), {"k": k, "g": g, "da": ms, "ore": 0, "attese": 0, "e": 0.0, "st": 0.0})
        x["attese"] += 1
        if (i < 0 or i >= s["n"] or v[i] != v[i] or (t is not None and t[i] != t[i]) or (escluse is not None and escluse[i])
                or (da is not None and ms < da) or (a is not None and ms >= a)):
            continue
        x["ore"] += 1
        x["e"] += float(v[i])
        if t is not None:
            x["st"] += float(t[i])
    punti, scartati = [], 0
    for x in gruppi.values():
        if not x["ore"]:
            continue
        if x["ore"] < copertura * x["attese"]:
            scartati += 1
            continue
        punti.append({**{k: x[k] for k in ("k", "g", "da", "ore", "attese", "e")}, "t": x["st"] / x["ore"] if t is not None else None, "y": x["e"] / x["ore"]})
    return {"punti": punti, "scartati": scartati}


def punti_bollette(mesi: list[dict], m: dict, copertura: float = 0.9) -> dict:
    out, scartati, mt = [], 0, np.array([NAN if x is None else x for x in m["t"]], float)
    for b in mesi:
        a, me = int(b["mese"][:4]), int(b["mese"][5:7])
        da, fine = da_civile(a, me, 1, 0), da_civile(a + me // 12, me % 12 + 1, 1, 0)
        attese, j = round((fine - da) / ORA), round((da - m["inizio"]) / ORA)
        x = mt[max(0, j):max(0, j + attese)]
        x = x[np.isfinite(x)]
        if len(x) < copertura * attese or not _fin(b["consumo"]):
            scartati += 1
            continue
        out.append({"k": a * 12 + me - 1, "g": 0, "da": da, "ore": attese, "attese": attese, "e": b["consumo"], "t": float(sum(x.tolist()) / len(x)), "y": b["consumo"] / attese})
    return {"punti": sorted(out, key=lambda p: p["k"]), "scartati": scartati}


# ------------------------------------------------------------------------------------------------ modelli a tratti
def valore(F: dict, T: float) -> float:
    y = F["base"]
    if F["modello"] == "retta":
        y += F["s"] * T
    if F["sh"] is not None and T < F["th"]:
        y += F["sh"] * (F["th"] - T)
    if F["sc"] is not None and T > F["tc"]:
        y += F["sc"] * (T - F["tc"])
    return y


def derivate(F: dict, T: float) -> list[float]:
    d = {"base": lambda: 1.0, "s": lambda: T, "sh": lambda: max(0.0, F["th"] - T), "sc": lambda: max(0.0, T - F["tc"]),
         "th": lambda: F["sh"] if T < F["th"] else 0.0, "tc": lambda: -F["sc"] if T > F["tc"] else 0.0}
    return [d[p]() for p in F["nomi"]]


class _Punti:
    """Punti in ordine di T con le somme progressive: minimi quadrati esatti per ogni T di cambio senza rileggere i punti."""

    def __init__(self, punti):
        o = sorted(punti, key=lambda p: (p["t"], p["k"], p["g"]))
        self.n, self.T = len(o), [p["t"] for p in o]
        self.my = sum(p["y"] for p in o) / self.n
        T, y = np.array(self.T), np.array([p["y"] for p in o]) - self.my
        self.cum = [np.concatenate([[0.0], np.cumsum(x)]).tolist() for x in (T, T * T, y, T * y)]
        self.syy = float((y * y).sum())
        self.minimo = max(3, math.ceil(0.05 * self.n))

    def H(self, th):
        i, c = bisect_left(self.T, th), self.cum
        a, b = c[0][i], c[1][i]
        return i, th * i - a, th * th * i - 2 * th * a + b, th * c[2][i] - c[3][i]

    def C(self, tc):
        i, n, c = bisect_right(self.T, tc), self.n, self.cum
        m, a, b = n - i, c[0][n] - c[0][i], c[1][n] - c[1][i]
        return m, a - tc * m, b - 2 * tc * a + tc * tc * m, c[3][n] - c[3][i] - tc * (c[2][n] - c[2][i])


def _con_soglie(P: _Punti, modello, th, tc, liberi):
    n, m = P.n, P.minimo if liberi else 1
    if modello == "entrambi":
        if th > tc:
            return None
        h, c = P.H(th), P.C(tc)
        if h[0] < m or c[0] < m:
            return None
        a, b, d = h[2] - h[1] * h[1] / n, c[2] - c[1] * c[1] / n, -h[1] * c[1] / n
        D = a * b - d * d
        if D <= 1e-9 * a * b:
            return None
        sh, sc = (h[3] * b - c[3] * d) / D, (c[3] * a - h[3] * d) / D
        if sh <= 0 or sc <= 0:
            return None
        return {"sse": P.syy - sh * h[3] - sc * c[3], "base": P.my - (sh * h[1] + sc * c[1]) / n, "s": None, "sh": sh, "sc": sc}
    x = P.H(th) if modello == "risc" else P.C(tc)
    if x[0] < m or (liberi and n - x[0] < m):
        return None
    a = x[2] - x[1] * x[1] / n
    if a <= 1e-12:
        return None
    b = x[3] / a
    if b <= 0:
        return None
    return {"sse": P.syy - b * x[3], "base": P.my - b * x[1] / n, "s": None, "sh": b if modello == "risc" else None, "sc": b if modello == "raffr" else None}


def _tondo(x: float) -> int:
    return math.floor(x + 0.5)                      # Math.round di JavaScript


def _cerca(P: _Punti, modello, fh, fc):
    lo, hi, best = P.T[0], P.T[-1], [None]

    def prova(th, tc, lib):
        r = _con_soglie(P, modello, th, tc, lib)
        if r and (best[0] is None or r["sse"] < best[0]["sse"] * (1 - 1e-12) - 1e-300):
            best[0] = {**r, "th": th, "tc": tc}
    if modello != "entrambi":
        fisso = fh if modello == "risc" else fc
        p = (lambda x, lib: prova(x, None, lib)) if modello == "risc" else (lambda x, lib: prova(None, x, lib))
        if fisso is not None:
            p(fisso, False)
            return best[0]
        for i in range(math.ceil(lo * 10), math.floor(hi * 10) + 1):
            p(i / 10, True)
        if best[0] is None:
            return None
        c = _tondo((best[0]["th"] if modello == "risc" else best[0]["tc"]) * 100)
        for i in range(c - 9, c + 10):
            p(i / 100, True)
        return best[0]
    lib = fh is None and fc is None

    def griglia(div, ch, cc, r):
        def valori(f, c):
            if f is not None:
                return [f]
            a, b = (math.ceil(lo * div), math.floor(hi * div)) if c is None else (_tondo(c * div) - r, _tondo(c * div) + r)
            return [i / div for i in range(a, b + 1)]
        B = valori(fc, cc)
        for x in valori(fh, ch):
            for y in B:
                if x <= y:
                    prova(x, y, lib)
    griglia(2, None, None, 0)
    if best[0] is None:
        return None
    griglia(10, best[0]["th"], best[0]["tc"], 5)
    griglia(100, best[0]["th"], best[0]["tc"], 10)
    return best[0]


def _correlazione(punti, r) -> dict:
    n = len(punti)
    d = {(p["k"], p["g"]): x for p, x in zip(punti, r)}
    vicini = [d[(p["k"] - 1, p["g"])] * x for p, x in zip(punti, r) if (p["k"] - 1, p["g"]) in d]
    c, q = len(vicini), sum(x * x for x in r)
    rho = 0.0 if c < 3 or q <= 0 else min(0.99, max(0.0, (sum(vicini) / c) / (q / n)))
    L = n / max(1, n - c)
    return {"rho": rho, "allarga": max(1.0, 1 + 2 * rho / (1 - rho) - 2 * rho * (1 - rho ** L) / (L * (1 - rho) ** 2))}


def _un_modello(P: _Punti, punti, modello, fh, fc) -> dict | None:
    if P.n < MINIMI[modello]:
        return None
    if modello == "costante":
        m = {"base": P.my, "s": None, "sh": None, "sc": None}
    elif modello == "retta":
        x = P.C(P.T[0] - 1)
        a = x[2] - x[1] * x[1] / P.n
        if a <= 1e-12:
            return None
        s = x[3] / a
        m = {"base": P.my - s * x[1] / P.n - s * (P.T[0] - 1), "s": s, "sh": None, "sc": None}
    else:
        m = _cerca(P, modello, fh, fc)
        if m is None:
            return None
    F = {"modello": modello, "base": m["base"], "s": m["s"], "sh": m["sh"], "sc": m["sc"], "th": m["th"] if m["sh"] is not None else None,
         "tc": m["tc"] if m["sc"] is not None else None, "n": P.n}
    F["nomi"] = (["base"] + ["s"] * (modello == "retta") + ["sh"] * (F["sh"] is not None) + ["sc"] * (F["sc"] is not None)
                 + ["th"] * (F["sh"] is not None and fh is None) + ["tc"] * (F["sc"] is not None and fc is None))
    F["k"] = len(F["nomi"])
    r = [p["y"] - valore(F, p["t"]) for p in punti]
    F.update(sse=sum(x * x for x in r), media=P.my, residui=r, **_correlazione(punti, r))
    F["r2"] = max(0.0, 1 - F["sse"] / P.syy) if P.syy > 0 else 0.0
    return F


def adatta(punti: list[dict], *, modello="auto", th=None, tc=None) -> dict | None:
    if len(punti) < 3:
        return None
    P = _Punti(punti)
    tutti = [f for f in (_un_modello(P, punti, k, th, tc) for k in (MODELLI if modello == "auto" else [modello])) if f]
    if not tutti:
        return None
    mig = tutti[0]
    for f in tutti:
        mig = f if f["sse"] < mig["sse"] else mig
    nE = max(mig["k"] + 2, P.n / mig["allarga"])
    for f in tutti:
        f["bic"] = nE * math.log(max(f["sse"], 1e-12 * P.syy, 1e-300) / P.n) + f["k"] * math.log(nE)
        f["rmse"] = math.sqrt(f["sse"] / max(1, f["n"] - f["k"]))
        f["cv"] = f["rmse"] / abs(f["media"]) if f["media"] else None
    F = tutti[0]
    for f in tutti:
        F = f if f["bic"] < F["bic"] - 1e-9 else F
    F["nEff"], F["gl"] = F["n"] / F["allarga"], max(1, F["n"] - F["k"])
    F["t95"] = t95(F["gl"])
    J = np.array([derivate(F, p["t"]) for p in punti])
    M = J.T @ J
    try:
        F["cov"] = (np.linalg.inv(M) * F["rmse"] ** 2 * F["allarga"]).tolist()
    except np.linalg.LinAlgError:
        F["cov"] = None
    F["ic"] = {p: F["t95"] * math.sqrt(F["cov"][i][i]) if F["cov"] and F["cov"][i][i] >= 0 else None for i, p in enumerate(F["nomi"])}
    F["scelta"] = "automatica" if modello == "auto" else "utente"
    F["prove"] = [{k: f[k] for k in ("modello", "bic", "r2", "cv")} for f in tutti]
    return F


def lontani(punti, F) -> list[int]:
    r = [p["y"] - valore(F, p["t"]) for p in punti]
    if len(r) < 6:
        return []
    m = quantile(sorted(r), 0.5)
    s = 1.4826 * quantile(sorted(abs(x - m) for x in r), 0.5)
    minimo = max(3.5 * s, 1e-6 * abs(F["media"]))
    return [i for i, x in enumerate(r) if abs(x - m) > minimo]


# ------------------------------------------------------------------------------------------------ consumo normalizzato
def _varianza(F, punti, pesi, rumore: bool):
    if not F["cov"]:
        return None
    w = np.array(pesi, float)
    g = np.array([derivate(F, p["t"]) for p in punti]).T @ w
    return float(g @ np.array(F["cov"]) @ g) + (float((w * w).sum()) * F["rmse"] ** 2 * F["allarga"] if rumore else 0.0)


def confronta(coppie: list[tuple[dict, list[dict]]]) -> dict | None:
    """[(firma del riferimento, periodi in esame)] → consumo atteso con il clima dell'esame, reale, differenza e incertezza al 95 %."""
    coppie = [(F, p) for F, p in coppie if p]
    if not coppie:
        return None
    atteso = sum(valore(F, p["t"]) * p["ore"] for F, pp in coppie for p in pp)
    reale = sum(p["y"] * p["ore"] for _, pp in coppie for p in pp)
    V = [_varianza(F, pp, [p["ore"] for p in pp], True) for F, pp in coppie]
    u = None if None in V else t95(min(F["gl"] for F, _ in coppie)) * math.sqrt(max(0.0, sum(V)))
    d = reale - atteso
    return {"atteso": atteso, "reale": reale, "ore": sum(p["ore"] for _, pp in coppie for p in pp), "differenza": d, "percento": 100 * d / atteso if atteso else None,
            "incertezza": u, "incertezza_percento": 100 * u / abs(atteso) if u is not None and atteso else None, "significativa": u is not None and abs(d) > u}


def consumo_normale(coppie: list[tuple[dict, list[dict]]]) -> dict | None:
    ore = sum(p["attese"] for _, pp in coppie for p in pp)
    if not ore:
        return None
    coppie = [(F, p) for F, p in coppie if p]
    pesi = [[p["attese"] * 8760 / ore for p in pp] for _, pp in coppie]
    V = [_varianza(F, pp, w, False) for (F, pp), w in zip(coppie, pesi)]
    return {"valore": sum(valore(F, p["t"]) * x for (F, pp), w in zip(coppie, pesi) for p, x in zip(pp, w)),
            "incertezza": None if None in V else t95(min(F["gl"] for F, _ in coppie)) * math.sqrt(max(0.0, sum(V)))}


def durata(v, soglia: float) -> dict | None:
    x = np.asarray(v, float)
    o = np.sort(x[np.isfinite(x)])[::-1]
    if not len(o):
        return None
    s = o[o > soglia]
    return {"ordinati": o, "n": len(o), "massimo": float(o[0]), "minimo": float(o[-1]), "media": float(o.sum() / len(o)), "mediana": quantile(o[::-1], 0.5), "totale": float(o.sum()),
            "sopra": len(s), "percento": 100 * len(s) / len(o), "energia_sopra": float(s.sum()), "oltre": float((s - soglia).sum())}
