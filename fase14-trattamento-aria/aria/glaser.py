"""Condensa dentro la parete col diagramma di Glaser, mese per mese: gemello Python di fase5-sito/sito/glaser.js (pagina
«Trattamento aria › Verifica di Glaser»). Strati dall'interno all'esterno; d in m, λ in W/(m·K), Sd in m, quantità in g/m².

La pressione di vapore è la spezzata convessa più alta sotto la saturazione (inviluppo convesso inferiore): dove tocca la
saturazione c'è un piano di condensa, g = δ0·(pendenza interna − pendenza esterna). Un piano con acqua resta alla
saturazione finché non si asciuga (il mese si divide in quel momento). Test: tests/test_pareti.py."""
from __future__ import annotations

import math

from . import condensa as K
from . import psicro as P

DELTA0, R_MAX, M_MIN, G_MIN = 2e-10, 0.25, 1e-9, 1e-14
GIORNI = (31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def parete(strati: list[dict], rsi: float = 0.13, rse: float = 0.04) -> dict:
    if not strati:
        raise ValueError("serve almeno uno strato")
    nodi = [{"s": 0.0, "r": rsi, "x": 0.0, "strato": 0, "interfaccia": True}]
    conti, s, r, x = [], 0.0, rsi, 0.0
    for j, q in enumerate(strati):
        sd = q["sd"] if q.get("sd") else (q.get("mu") or 0) * q["d"]
        if not (q["d"] > 0 and q["lambda"] > 0 and sd > 0):
            raise ValueError(f"strato {j + 1}: servono spessore, conducibilità e μ (o Sd) maggiori di zero")
        R = q["d"] / q["lambda"]
        n = max(1, math.ceil(R / R_MAX - 1e-9))
        nodi += [{"s": s + sd * k / n, "r": r + R * k / n, "x": x + q["d"] * k / n, "strato": j, "interfaccia": k == n} for k in range(1, n + 1)]
        s, r, x = s + sd, r + R, x + q["d"]
        conti.append({"R": R, "sd": sd, "d": q["d"], "rho": q.get("rho") or None})
    return {"nodi": nodi, "strati": conti, "rsi": rsi, "rse": rse, "Rtot": r + rse, "U": 1 / (r + rse), "sd": s, "spessore": x}


def pressioni(s, ps, pi, pe, bagnati=None) -> dict:
    N = len(s) - 1
    y = list(ps)
    y[0], y[N] = min(pi, ps[0]), min(pe, ps[N])
    tocca, da = [0], 0
    for f in range(1, N + 1):
        if f != N and not (bagnati and bagnati[f]):
            continue
        pila = [da]
        for i in range(da + 1, f + 1):
            while len(pila) > 1:
                a, b = pila[-2], pila[-1]
                if (y[b] - y[a]) * (s[i] - s[a]) >= (y[i] - y[a]) * (s[b] - s[a]):
                    pila.pop()
                else:
                    break
            pila.append(i)
        tocca += pila[1:]
        da = f
    p, g = [0.0] * (N + 1), [0.0] * (N + 1)
    for a, b in zip(tocca, tocca[1:]):
        for i in range(a, b + 1):
            p[i] = y[a] + (y[b] - y[a]) * (s[i] - s[a]) / (s[b] - s[a])
    for a, b, c in zip(tocca, tocca[1:], tocca[2:]):
        q = DELTA0 * ((y[a] - y[b]) / (s[b] - s[a]) - (y[b] - y[c]) / (s[c] - s[b]))
        g[b] = 0.0 if abs(q) < G_MIN else q
    return {"p": p, "g": g, "superficie": pi >= ps[0]}


def temperature(par, ti, te):
    return [ti - (ti - te) * n["r"] / par["Rtot"] for n in par["nodi"]]


def mese(par, c, M, secondi) -> dict:
    s = [n["s"] for n in par["nodi"]]
    T = temperature(par, c["ti"], c["te"])
    ps = [P.psat(t) for t in T]
    resta, primo, cond, evap = secondi, None, 0.0, 0.0
    for _ in range(200):
        if resta <= 1e-6:
            break
        q = pressioni(s, ps, c["pi"], c["pe"], [v > 0 for v in M])
        primo = primo or q
        dt = min([resta] + [m / -g for m, g in zip(M, q["g"]) if m > 0 and g < 0])
        for i, g in enumerate(q["g"]):
            if g:
                dm = g * dt
                if dm > 0:
                    cond += dm
                else:
                    evap -= dm
                M[i] += dm
                if M[i] <= M_MIN:
                    M[i] = 0.0
        resta -= dt
    return {"T": T, "psat": ps, "p": primo["p"], "g": primo["g"], "superficie": primo["superficie"],
            "condensata": cond * 1000, "evaporata": evap * 1000}


def anno(par, mesi) -> dict:
    N = len(par["nodi"])
    forma = [mese(par, c, [0.0] * N, GIORNI[k] * 86400)["condensata"] > 0 for k, c in enumerate(mesi)]
    partenze = [k for k in range(12) if forma[k] and not forma[k - 1]] or [9]
    meglio = None
    for k0 in partenze:
        M, out, massimi = [0.0] * N, [None] * 12, [0.0] * N
        for j in range(12):
            k = (k0 + j) % 12
            q = mese(par, mesi[k], M, GIORNI[k] * 86400)
            acqua = [v * 1000 for v in M]
            massimi = [max(a, b) for a, b in zip(massimi, acqua)]
            out[k] = {"mese": k + 1, **mesi[k], **q, "acqua": acqua, "totale": sum(acqua)}
        residuo, massimo = out[(k0 + 11) % 12]["totale"], max(q["totale"] for q in out)
        if meglio is None or residuo < meglio["residuo"] - 1e-6 or (abs(residuo - meglio["residuo"]) <= 1e-6 and massimo > meglio["massimo"]):
            meglio = {"inizio": k0 + 1, "mesi": out, "massimi": massimi, "residuo": residuo, "massimo": massimo}
    r = meglio
    r["condensata"], r["evaporata"] = (sum(q[k] for q in r["mesi"]) for k in ("condensata", "evaporata"))
    r["meseMassimo"] = next(q["mese"] for q in r["mesi"] if q["totale"] == r["massimo"]) if r["massimo"] > 0 else None
    r["piani"] = [{"nodo": i, "massimo": v, **{k: par["nodi"][i][k] for k in ("x", "strato", "interfaccia")}} for i, v in enumerate(r["massimi"]) if v > 0]
    r["esito"] = "nessuna" if not r["condensata"] > 0 else "residua" if r["residuo"] > 1e-3 else "asciuga"
    return r


def condizioni(clima, o) -> list[dict]:
    out = []
    for c in clima:
        ti, pi = K.interno(o, c["mese"], c["t"], c["pw"])
        out.append({"ti": ti, "pi": pi, "te": c["t"], "pe": c["pw"]})
    return out


def percento_massa(par, piano) -> list[dict]:
    j = piano["strato"]
    vicini = [j, j + 1] if piano["interfaccia"] and j + 1 < len(par["strati"]) else [j]
    return [{"strato": k, "percento": piano["massimo"] / 1000 / (par["strati"][k]["rho"] * par["strati"][k]["d"]) * 100
             if par["strati"][k]["rho"] else None} for k in vicini]
