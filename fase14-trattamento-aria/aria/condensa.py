"""Condensa e muffa sulla superficie interna, ventilazione e vapore prodotto in casa: gemello Python di
fase5-sito/sito/condensa.js (pagina «Trattamento aria › Condensa e muffa»). Stessi nomi, stessi numeri (test di parità
tests/test_pareti.py).

    fRsi = (Tsup − Te)/(Ti − Te)        da U: R = 1/U − 0,13; fRsi = R/(R + Rsi); da misura: le tre temperature insieme
    UR in superficie = pw/psat(Tsup)     muffa oltre la soglia (80 %), condensa al 100 %
    x interna di equilibrio = x esterna + G/ṁ

Le serie arrivano come nel browser (Float32Array): qui si arrotondano a float32 prima del calcolo."""
from __future__ import annotations

import math

import numpy as np

from . import psicro as P

RSI_U, RV, SOGLIA, MESI_ESTATE, TOLL_X = 0.13, 461.5, 80.0, (6, 7, 8, 9), 1e-7


def f_rsi_da_u(U, rsi):
    R = 1 / U - RSI_U
    return R / (R + rsi) if R > 0 else 0.0


def u_da_f_rsi(f, rsi):
    return 1 / RSI_U if f <= 0 else 0.0 if f >= 1 else 1 / (RSI_U + rsi * f / (1 - f))


def f_rsi_da_misura(ti, tsup, te):
    return None if abs(ti - te) < 3 else (tsup - te) / (ti - te)


def superficie(ti, ur, te, f, soglia=SOGLIA) -> dict:
    pw, tsup = ur / 100 * P.psat(ti), te + f * (ti - te)
    t_cond, t_muffa = P.t_rugiada_pw(pw), P.t_rugiada_pw(pw / (soglia / 100))
    ur_sup = pw / P.psat(tsup) * 100

    def nec(t):
        return max(0.0, (t - te) / (ti - te)) if ti - te > 0.01 else None
    return {"tsup": tsup, "pw": pw, "urSup": ur_sup, "tCondensa": t_cond, "tMuffa": t_muffa, "fMuffa": nec(t_muffa),
            "fCondensa": nec(t_cond), "margineT": tsup - t_muffa, "urMax": soglia * P.psat(tsup) / P.psat(ti),
            "esito": "condensa" if ur_sup >= 100 else "muffa" if ur_sup > soglia else "tranquillo"}


def rimedi(ti, ur, te, f, rsi, soglia=SOGLIA, d_t=2.0, d_ur=10.0, isolante=0.1, lam=0.035) -> dict:
    a = superficie(ti, ur, te, f, soglia)
    U = u_da_f_rsi(f, rsi)
    u_iso = 1 / (1 / U + isolante / lam) if U > 0 else 0.0
    ur_caldo = a["pw"] / P.psat(ti + d_t) * 100
    casi = [("scaldare", superficie(ti + d_t, ur_caldo, te, f, soglia), ur_caldo, te + (a["tMuffa"] - te) / f if f > 0 else None),
            ("ventilare", superficie(ti, max(0.0, ur - d_ur), te, f, soglia), max(0.0, ur - d_ur), a["urMax"]),
            ("isolare", superficie(ti, ur, te, f_rsi_da_u(u_iso, rsi) if u_iso else 1.0, soglia), ur,
             u_da_f_rsi(a["fMuffa"], rsi) if a["fMuffa"] is not None and a["fMuffa"] < 1 else None)]
    passi = [{"chi": c, "urSup": s["urSup"], "tsup": s["tsup"], "urDentro": u, "basta": b, "guadagno": a["urSup"] - s["urSup"]}
             for c, s, u, b in casi]
    passi[2]["U"] = u_iso
    return {"partenza": a, "U": U, "passi": passi, "migliore": max(passi, key=lambda x: x["guadagno"])["chi"], "soglia": soglia}


def _psat_v(t):
    T = np.asarray(t, float) + P.K0
    with np.errstate(invalid="ignore"):
        g = (-5674.5359 / T + 6.3925247 - 0.009677843 * T + 0.00000062215701 * T * T + 0.0000000020747825 * T ** 3
             - 9.484024e-13 * T ** 4 + 4.1635019 * np.log(T))
        a = (-5800.2206 / T + 1.3914993 - 0.048640239 * T + 0.000041764768 * T * T - 0.000000014452093 * T ** 3
             + 6.5459673 * np.log(T))
    return np.exp(np.where(T - P.K0 <= 0.01, g, a))


def _serie(t, ur, mese):
    t, ur = np.asarray(t, np.float32).astype(float), np.asarray(ur, np.float32).astype(float)
    return t, ur, np.asarray(mese), ~(np.isnan(t) | np.isnan(ur))


def clima_mensile(t, ur, mese) -> list[dict]:
    t, ur, mese, ok = _serie(t, ur, mese)
    pe = ur / 100 * _psat_v(t)
    out = []
    for m in range(1, 13):
        k = ok & (mese == m)
        n = int(k.sum())
        T, pw = (float(t[k].mean()), float(pe[k].mean())) if n else (math.nan, math.nan)
        out.append({"mese": m, "ore": n, "t": T, "pw": pw, "ur": min(100.0, pw / P.psat(T) * 100) if n else math.nan})
    return out


def media_mobile(v, ore: int) -> np.ndarray:
    v = np.asarray(v, float)
    ok = ~np.isnan(v)
    s, k = np.concatenate([[0], np.cumsum(np.where(ok, v, 0))]), np.concatenate([[0], np.cumsum(ok)])
    i = np.arange(len(v))
    da = np.maximum(0, i + 1 - ore)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(ok, (s[i + 1] - s[da]) / (k[i + 1] - k[da]), np.nan)


def delta_p(G, V, n, ti):
    return G / 24 / (n * V) * RV * (ti + 273.15)


def interno(o: dict, m: int, te, pe):
    """Ti e pressione di vapore interna di un mese (te, pe numeri o vettori)."""
    c = o["estate"] if m in o.get("mesiEstate", MESI_ESTATE) else o["inverno"]
    if o.get("modo") != "produzione":
        return c["t"], c["ur"] / 100 * P.psat(c["t"])
    ti = np.maximum(c["t"], te)
    pw = np.minimum(_psat_v(ti), pe + delta_p(o["G"], o["V"], o["n"], ti))
    return (float(ti), float(pw)) if np.ndim(te) == 0 else (ti, pw)


def rischio(o: dict) -> dict:
    """o: t, ur, mese, anni, f, inverno, estate, mesiEstate, modo, G, V, n, soglia, inerzia (come condensa.js)."""
    s, k = o.get("soglia", SOGLIA), max(1, round(o.get("inerzia") or 24))
    t, ur, mese, ok = _serie(o["t"], o["ur"], o["mese"])
    pe = np.where(ok, ur / 100 * _psat_v(t), np.nan)
    tm, pm = media_mobile(t, k), media_mobile(pe, 24)
    buone = ~(np.isnan(tm) | np.isnan(pm))
    mesi = []
    for c in clima_mensile(o["t"], o["ur"], mese):
        m = c["mese"]
        if not c["ore"]:
            mesi.append({**c, "oreAnno": 0, "oreMuffa": 0, "oreCondensa": 0, "sup": None})
            continue
        i = buone & (mese == m)
        ti, pw = interno(o, m, tm[i], pm[i])
        r = pw / _psat_v(tm[i] + o["f"] * (ti - tm[i])) * 100
        td, pd = interno(o, m, c["t"], c["pw"])
        ur_int = pd / P.psat(td) * 100
        mesi.append({**c, "ti": td, "urInt": ur_int, "oreAnno": int(i.sum()) / o["anni"], "oreMuffa": int((r > s).sum()) / o["anni"],
                     "oreCondensa": int((r >= 100).sum()) / o["anni"], "sup": superficie(td, ur_int, c["t"], o["f"], s)})
    return {"mesi": mesi, **{q: sum(x[q] for x in mesi) for q in ("oreAnno", "oreMuffa", "oreCondensa")}}


def ventilazione(o: dict) -> dict:
    t, ur, mese, ok = _serie(o["t"], o["ur"], o["mese"])
    pw = ur / 100 * _psat_v(t)
    xe = P.EPS * pw / (o["p"] - pw)
    mesi = []
    for m in range(1, 13):
        c = o["estate"] if m in o.get("mesiEstate", MESI_ESTATE) else o["inverno"]
        xi = P.x_da_ur(c["t"], c["ur"], o["p"])
        k = xe[ok & (mese == m)]
        media = float(k.mean()) if len(k) else math.nan
        mesi.append({"mese": m, "ore": len(k) / o["anni"], "asciuga": int((k < xi - TOLL_X).sum()) / o["anni"],
                     "bagna": int((k > xi + TOLL_X).sum()) / o["anni"], "xe": media, "xi": xi,
                     "grammiM3": (xi - media) * 1000 / P.volume(c["t"], xi, o["p"])})
    return {"mesi": mesi}


def ricambio(G, V, ti, ur_max, xe, p, n_base, n_max) -> dict:
    xi = P.x_da_ur(ti, ur_max, p)
    v, dx = P.volume(ti, xi, p), xi - xe

    def kg24(n):
        return n * V / v * 24
    n = G / dx / 24 * v / V if dx > TOLL_X else None
    usato = n_base if n is None else min(max(n, n_base), max(n_max, n_base))
    litri = max(0.0, G - kg24(usato) * dx)
    ur_base = min(100.0, P.pw_da_x(xe + G / kg24(n_base), p) / P.psat(ti) * 100)
    return {"xi": xi, "n": n, "portata": None if n is None else n * V, "usato": usato, "litri": 0.0 if litri < 1e-9 else litri,
            "urBase": ur_base, "esito": "fuori-umido" if n is None else "basta" if n <= n_base else "ventilare" if n <= n_max else "deumidificare"}


def vapore(persone, ore, kgOra, pasti, kgPasto, docce, kgDoccia, bucati, kgBucato) -> dict:
    v = {"persone": persone * ore * kgOra, "cucina": pasti * kgPasto, "docce": docce * kgDoccia, "panni": bucati / 7 * kgBucato}
    return {**v, "totale": sum(v.values())}
