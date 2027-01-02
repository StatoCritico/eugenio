"""Condensa dentro la parete col diagramma di Glaser, mese per mese: gemello Python di fase5-sito/sito/glaser.js (pagina
«Trattamento aria › Verifica di Glaser»). Strati dall'interno all'esterno; d in m, λ in W/(m·K), Sd in m, quantità in g/m².

La pressione di vapore è la spezzata convessa più alta sotto la saturazione (inviluppo convesso inferiore): dove tocca la
saturazione c'è un piano di condensa, g = δ0·(pendenza interna − pendenza esterna). Un piano con acqua resta alla
saturazione finché non si asciuga (il mese si divide in quel momento).

Superficie interna (02/01/2027): Tsup = Te + fRsi·(Ti − Te), fRsi = R/(R + Rsi), umidità = pi/psat(Tsup), con le stesse
condizioni mensili; la Rsi di questo conto è 0,25 di partenza, scelta di EuGEnio modificabile. Test: tests/test_pareti.py."""
from __future__ import annotations

import math

from . import condensa as K
from . import psicro as P

DELTA0, R_MAX, M_MIN, G_MIN = 2e-10, 0.25, 1e-9, 1e-14
RSI_SUP, LAMBDA_ISO, SALTO_MAX = 0.25, 0.035, 15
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


def f_rsi(par, rsi: float = RSI_SUP) -> float:
    R = par["Rtot"] - par["rsi"]
    return R / (R + rsi)


def superficiale(mesi, f, interni=None, soglia=K.SOGLIA, sogliaCondensa=100, rsi=RSI_SUP, R=None, **altro) -> dict:
    """verifica della superficie interna nei 12 mesi di condizioni(); con R anche l'isolante che manca (λ: altro["lambda"])"""
    s, sc, o = soglia, sogliaCondensa, interni or {}
    prod, estivi = o.get("modo") == "produzione", o.get("mesiEstate") or K.MESI_ESTATE

    def ti_basta(c):
        if not f > 0:
            return None
        t = c["ti"]
        for _ in range(60):
            pw = min(P.psat(t), c["pe"] + K.delta_p(o["G"], o["V"], o["n"], t)) if prod else c["pi"]
            t = c["te"] + (P.t_rugiada_pw(pw / (s / 100)) - c["te"]) / f
            if not t <= c["ti"] + 4 * SALTO_MAX:
                return None
        return t if t <= c["ti"] + SALTO_MAX else None

    out = []
    for k, c in enumerate(mesi):
        ur = c["pi"] / P.psat(c["ti"]) * 100
        a, b = K.superficie(c["ti"], ur, c["te"], f, s), K.superficie(c["ti"], ur, c["te"], f, sc)
        esito = "condensa" if a["urSup"] >= sc else "muffa" if a["urSup"] > s else "tranquillo"
        male, spazio = esito != "tranquillo", s / 100 * P.psat(a["tsup"]) - c["pe"]
        out.append({"mese": k + 1, "te": c["te"], "ti": c["ti"], "pi": c["pi"], "urInt": ur, "tsup": a["tsup"], "urSup": a["urSup"],
                    "fMuffa": a["fMuffa"], "fCondensa": b["fMuffa"], "urMax": min(100, a["urMax"]), "esito": esito, "estate": k + 1 in estivi,
                    "tiBasta": ti_basta(c) if male else None,
                    "nBasta": K.delta_p(o["G"], o["V"], 1, c["ti"]) / spazio if male and prod and spazio > 0 else None})
    male = [m for m in out if m["esito"] != "tranquillo"]
    freddi, caldi = [m for m in male if not m["estate"]], [m for m in male if m["estate"]]

    def peggio(elenco, k):
        return {"basta": None if any(m[k] is None for m in elenco) else max(m[k] for m in elenco)} if elenco else None

    def minimo(elenco):
        return min((m["urMax"] for m in elenco), default=None)
    critico = max(out, key=lambda m: m["urSup"])
    pretende = max((m for m in out if m["fMuffa"] is not None), key=lambda m: m["fMuffa"], default=None)
    isolante = None
    if male and R is not None:
        serve = 1 if any(m["fMuffa"] is None for m in male) else max(m["fMuffa"] for m in male)
        ok = serve < 1 and all(c["pi"] / P.psat(c["te"] + serve * (c["ti"] - c["te"])) * 100 <= s + 1e-6 for c in mesi)
        manca = max(0, serve * rsi / (1 - serve) - R) if ok else None
        isolante = {"R": manca, "cm": None if manca is None else manca * (altro.get("lambda") or LAMBDA_ISO) * 100}
    return {"f": f, "soglia": s, "sogliaCondensa": sc, "mesi": out, "critico": critico["mese"],
            "fMin": pretende and pretende["fMuffa"], "meseFMin": pretende and pretende["mese"],
            **{k: [m["mese"] for m in out if m["esito"] == k] for k in ("muffa", "condensa")},
            "esito": "condensa" if any(m["esito"] == "condensa" for m in out) else "muffa" if male else "tranquillo",
            "rimedi": {"ur": None if prod else minimo(freddi), "urEstate": None if prod else minimo(caldi), "ti": peggio(freddi, "tiBasta"),
                       "tiEstate": peggio(caldi, "tiBasta"), "n": peggio(male, "nBasta") if prod else None, "isolante": isolante}}


def percento_massa(par, piano) -> list[dict]:
    j = piano["strato"]
    vicini = [j, j + 1] if piano["interfaccia"] and j + 1 < len(par["strati"]) else [j]
    return [{"strato": k, "percento": piano["massimo"] / 1000 / (par["strati"][k]["rho"] * par["strati"][k]["d"]) * 100
             if par["strati"][k]["rho"] else None} for k in vicini]
