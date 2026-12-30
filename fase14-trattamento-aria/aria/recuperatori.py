"""Recuperatori di calore a confronto, ora per ora: gemello Python di fase5-sito/sito/recuperatori.js (30/12/2026).

Stima con un modello semplice, non una simulazione dell'edificio. V è la portata d'aria esterna che attraversa il
recuperatore (portate bilanciate); f è la quota di portata dell'ora (profilo di 24 ore, feriali lun–ven e festivi).

Ore: raffrescamento se T_e > T di bilancio. In raffrescamento il recuperatore sta in by-pass quando conviene l'aria esterna
così com'è (T_e ≤ T di mandata, oppure economizzatore attivo) o quando non raffredda. Sono le regole di freecooling.py: con
gli stessi dati «piastre» ed «entalpico» danno gli stessi numeri.

Tipi passivi: T = T_e + εs·(T_R − T_e), x = x_e + εl·(x_R − x_e); εl > 0 solo nel rotativo entalpico.
    Efficienza stagionale (inverno) = Σ calore sensibile recuperato / Σ ṁ·(h(T_R, x_e) − h_e).
Brina: come freecooling.py. Rimedi, sempre calcolati tutti e tre:
    nessuno     recupero pieno, si contano le ore
    by-pass     lo scambio scende finché l'espulsione resta al limite
    preriscaldo l'aria esterna entra almeno a T_pre: energia ṁ·(h(T_pre, x_e) − h_e), recupero da T_pre; dove la brina resta,
                by-pass per il resto. Il preriscaldo è calore utile per l'edificio: quello che si perde è recupero.
Doppia batteria: solo sensibile; pompa con portata d'acqua di pari capacità termica, Q = ṁ·cp/(ρc), P = Q·H/η.
Rotativi: ore «umide» = recupero d'estate con x_e < x_R (la ruota porta dentro umidità); «senza by-pass» = tutte le ore di
    raffrescamento con x_e < x_R.
Evaporativo indiretto (tipi solo sensibili, d'estate, se riduce il carico): l'aria espulsa si avvicina al bulbo umido lungo
    l'isoentalpica, T' = T_R − η·(T_R − T_bu); acqua = ṁ·(x' − x_R)·(1 + spurgo).
Termodinamico: pompa di calore fra aria espulsa e aria esterna.
    COP inverno = min(COP max, ηC·Tc/(Tc − Te)), Tc = T di mandata + ΔTc, Te = T espulsa in uscita − ΔTe;
    EER estate  = min(COP max, ηC·Te/(Tc − Te)), Te = T di mandata − ΔTe, Tc = T espulsa in uscita + ΔTc;
    la T espulsa in uscita dipende dal COP: 12 passi di sostituzione. In alternativa curva T esterna → COP dell'utente.
    Limiti: T esterna minima e massima, T espulsa minima (inverno, con la condensa) e massima (estate), potenza massima.
Ventilatori: P = 2·V·ΔP/η·f^n nelle ore di recupero, con n scritto dall'utente.
"""
from __future__ import annotations

import math

from . import psicro as P

TIPI = ["piastre", "sensibile", "entalpico", "batteria", "termo"]
K0, ORE_ANNO = 273.15, 8766
RHO_CP_ACQUA = 3.9                               # MJ/(m³·K), acqua con circa il 30 % di glicole
SALTO_MINIMO, PASSI = 5, 12
PREDEFINITI = {
    "V": 3000, "riferimento": 0, "estate": {"t": 26, "ur": 50}, "inverno": {"t": 20, "ur": 40}, "tMandata": 16, "tBilancio": 12,
    "economizzatore": "entalpico", "xMax": None, "regolaBrina": "rugiada", "tSoglia": -5, "antigelo": "bypass", "tPre": -5, "etaV": 0.6,
    "profilo": {"feriali": [1] * 24, "festivi": [1] * 24}, "esponente": 2, "dPtot": 800,
    "evaporativo": {"attivo": False, "eta": 0.8, "spurgo": 0.5, "dP": 40},
    "tipi": {
        "piastre": {"epsS": 0.73, "epsL": 0, "dP": 150, "ausiliari": 0},
        "sensibile": {"epsS": 0.75, "epsL": 0, "dP": 130, "ausiliari": 0.1},
        "entalpico": {"epsS": 0.75, "epsL": 0.6, "dP": 130, "ausiliari": 0.1},
        "batteria": {"epsS": 0.68, "epsL": 0, "dP": 180, "ausiliari": 0, "prevalenza": 150, "etaPompa": 0.5},
        "termo": {"dP": 120, "ausiliari": 0, "modo": "carnot", "rendimento": 0.45, "copMax": 7, "dtCond": 8, "dtEvap": 8, "tInverno": 20, "tEstate": 26,
                  "espMin": 2, "espMax": 45, "estMin": -15, "estMax": 43, "kWmax": None, "curvaInverno": [[-7, 3], [2, 3.6], [7, 4.2]],
                  "curvaEstate": [[25, 5], [35, 3.8]]},
    },
}
MENSILI = ["kwhInverno", "kwhEstate", "kwhEl", "oreBypass", "oreBrina", "kwhPre", "acqua", "oreUmida"]


def _num(v, d):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return d
    return v if math.isfinite(v) else d


def _lim(v, a, b):
    return min(b, max(a, v))


def _curva(v, pred):
    c = sorted(([q[0], min(q[1], 20)] for q in (v or []) if q[1] >= 1), key=lambda q: q[0])
    return c or pred


def dalla_curva(c, t):
    if t <= c[0][0]:
        return c[0][1]
    for a, b in zip(c, c[1:]):
        if t <= b[0]:
            return b[1] if b[0] == a[0] else a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0])
    return c[-1][1]


def opzioni(o: dict | None, p: float) -> dict:
    o, d = o or {}, PREDEFINITI
    est, inv, ev, pr = (o.get(k) or {} for k in ("estate", "inverno", "evaporativo", "profilo"))

    def n(k, a, b, da=o, pred=d):
        return _lim(_num(da.get(k), pred[k]), a, b)

    def profilo(v):
        v = list(v or [])
        return [_lim(_num(v[i] if i < len(v) else None, 1), 0, 1) for i in range(24)]

    xm = _num(o.get("xMax"), 0)
    r = {
        "V": n("V", 0, 1e7), "riferimento": int(_lim(math.floor(_num(o.get("riferimento"), 0) + 0.5), 0, 3)),
        "estate": {"t": n("t", 10, 40, est, d["estate"]), "ur": n("ur", 1, 100, est, d["estate"])},
        "inverno": {"t": n("t", 5, 35, inv, d["inverno"]), "ur": n("ur", 1, 100, inv, d["inverno"])},
        "tMandata": n("tMandata", 0, 35), "tBilancio": n("tBilancio", -30, 40),
        "economizzatore": "temperatura" if o.get("economizzatore") == "temperatura" else "entalpico",
        "xMax": xm if xm > 0 else P.x_da_ur(26, 60, p),
        "regolaBrina": "soglia" if o.get("regolaBrina") == "soglia" else "rugiada", "tSoglia": n("tSoglia", -40, 20),
        "antigelo": o.get("antigelo") if o.get("antigelo") in ("preriscaldo", "nessuno") else "bypass", "tPre": n("tPre", -30, 15),
        "etaV": n("etaV", 0.05, 1), "profilo": {"feriali": profilo(pr.get("feriali")), "festivi": profilo(pr.get("festivi"))},
        "esponente": n("esponente", 1, 3), "dPtot": n("dPtot", 0, 5000),
        "evaporativo": {"attivo": ev.get("attivo") is True, "eta": n("eta", 0, 1, ev, d["evaporativo"]), "spurgo": n("spurgo", 0, 5, ev, d["evaporativo"]),
                        "dP": n("dP", 0, 2000, ev, d["evaporativo"])},
        "tipi": {},
    }
    for k in TIPI:
        a, b = (o.get("tipi") or {}).get(k) or {}, d["tipi"][k]
        q = {"dP": n("dP", 0, 5000, a, b), "ausiliari": n("ausiliari", 0, 1000, a, b)}
        if k != "termo":
            q["epsS"] = n("epsS", 0, 1, a, b)
            q["epsL"] = n("epsL", 0, 1, a, b) if k == "entalpico" else 0
        if k == "batteria":
            q["prevalenza"], q["etaPompa"] = n("prevalenza", 0, 2000, a, b), n("etaPompa", 0.05, 1, a, b)
        if k == "termo":
            q["modo"] = "curva" if a.get("modo") == "curva" else "carnot"
            for c, mn, mx in (("rendimento", 0.05, 1), ("copMax", 1, 20), ("dtCond", 0, 40), ("dtEvap", 0, 40), ("tInverno", 5, 45), ("tEstate", 5, 35),
                              ("espMin", -20, 20), ("espMax", 25, 70), ("estMin", -40, 20), ("estMax", 20, 60)):
                q[c] = n(c, mn, mx, a, b)
            kw = _num(a.get("kWmax"), 0)
            q["kWmax"] = kw if kw > 0 else None
            q["curvaInverno"], q["curvaEstate"] = _curva(a.get("curvaInverno"), b["curvaInverno"]), _curva(a.get("curvaEstate"), b["curvaEstate"])
        r["tipi"][k] = q
    return r


def potenza_ventilatore(V, dP, eta):
    return 2 * (V / 3600) * dP / eta / 1000


def pompa(V, prevalenza, eta) -> dict:
    q = V / 3600 / P.volume(20, 0, 101325) * P.CPA / (RHO_CP_ACQUA * 1000)
    return {"portata": q * 3600, "kW": q * prevalenza / eta}


def prepara(o_in, p) -> dict:
    o = opzioni(o_in, p)
    E, I, K = o["estate"], o["inverno"], {"o": o, "p": p}
    K["xrE"], K["xrI"], K["trE"], K["trI"] = P.x_da_ur(E["t"], E["ur"], p), P.x_da_ur(I["t"], I["ur"], p), E["t"], I["t"]
    K["hrE"], K["hrI"] = P.entalpia(E["t"], K["xrE"]), P.entalpia(I["t"], K["xrI"])
    K["vE"], K["vI"], K["vStd"] = P.volume(E["t"], K["xrE"], p), P.volume(I["t"], K["xrI"], p), P.RA * 293.15 / 101.325
    e = o["evaporativo"]
    K["tEv"] = E["t"] - e["eta"] * (E["t"] - P.t_bulbo_umido(E["t"], K["xrE"], p))
    K["xEv"] = max(K["xrE"], P.x_da_ht(K["hrE"], K["tEv"]))
    K["pVent"] = {k: potenza_ventilatore(o["V"], o["tipi"][k]["dP"], o["etaV"]) for k in TIPI}
    K["pAus"] = {k: o["tipi"][k]["ausiliari"] for k in TIPI}
    K["pompa"] = pompa(o["V"], o["tipi"]["batteria"]["prevalenza"], o["tipi"]["batteria"]["etaPompa"])
    K["pAus"]["batteria"] += K["pompa"]["kW"]
    K["pEv"] = o["V"] / 3600 * e["dP"] / o["etaV"] / 1000
    K["pTot"] = potenza_ventilatore(o["V"], o["dPtot"], o["etaV"])
    T = o["tipi"]["termo"]
    n = max(1, math.floor((I["t"] - T["espMin"]) / 0.1 + 0.5))
    ts = [T["espMin"] + (I["t"] - T["espMin"]) * i / n for i in range(n + 1)]
    K["esp"] = {"t": ts, "h": [P.entalpia(t, min(K["xrI"], P.x_sat(t, p))) for t in ts]}
    K["qEvapMax"] = max(0.0, K["hrI"] - K["esp"]["h"][0])
    return K


def _interpola(xs, ys, v):
    if v <= xs[0]:
        return ys[0]
    if v >= xs[-1]:
        return ys[-1]
    a, b = 0, len(xs) - 1
    while b - a > 1:
        m = (a + b) // 2
        if xs[m] <= v:
            a = m
        else:
            b = m
    return ys[a] + (ys[b] - ys[a]) * (v - xs[a]) / (xs[b] - xs[a])


FUORI = {"q": 0.0, "cop": 0.0, "fuori": True, "limitato": False}


def _termo_inverno(K, te, xe, he, m):
    T = K["o"]["tipi"]["termo"]
    tout = T["tInverno"]
    if te >= tout:
        return None
    if te < T["estMin"] or te > T["estMax"]:
        return FUORI
    pieno = P.entalpia(tout, xe) - he
    tetto = min(pieno, T["kWmax"] / m if T["kWmax"] and m > 0 else math.inf)
    q, curva = tetto, T["modo"] == "curva"
    cop = dalla_curva(T["curvaInverno"], te) if curva else min(4, T["copMax"])
    for _ in range(PASSI):
        q = min(tetto, K["qEvapMax"] / (1 - 1 / cop)) if cop > 1 else tetto
        if curva:
            break
        tx = _interpola(K["esp"]["h"], K["esp"]["t"], K["hrI"] - q * (1 - 1 / cop))
        tc, tv = tout + T["dtCond"], tx - T["dtEvap"]
        cop = max(1, min(T["copMax"], T["rendimento"] * (tc + K0) / max(SALTO_MINIMO, tc - tv)))
    return {"q": q, "cop": cop, "fuori": False, "limitato": q < pieno - 1e-9}


def _termo_estate(K, te, xe, he, m, tr, xr):
    T = K["o"]["tipi"]["termo"]
    tout = min(T["tEstate"], te)
    pieno = he - P.entalpia(tout, min(xe, P.x_sat(tout, K["p"])))
    if not pieno > 0:
        return None
    if te < T["estMin"] or te > T["estMax"]:
        return FUORI
    cp = P.cp_umido(xr)
    qc_max, tetto = max(0.0, cp * (T["espMax"] - tr)), min(pieno, T["kWmax"] / m if T["kWmax"] and m > 0 else math.inf)
    q, curva = tetto, T["modo"] == "curva"
    eer = dalla_curva(T["curvaEstate"], te) if curva else min(4, T["copMax"])
    for _ in range(PASSI):
        q = min(tetto, qc_max / (1 + 1 / eer))
        if curva:
            break
        tc, tv = tr + q * (1 + 1 / eer) / cp + T["dtCond"], tout - T["dtEvap"]
        eer = max(1, min(T["copMax"], T["rendimento"] * (tv + K0) / max(SALTO_MINIMO, tc - tv)))
    return {"q": q, "cop": eer, "fuori": False, "limitato": q < pieno - 1e-9}


def _scambio(K, T, te, xe, he):
    o, tr, xr, eS, eL = K["o"], K["trI"], K["xrI"], T["epsS"], T["epsL"]
    pieno = max(0.0, P.entalpia(te + eS * (tr - te), xe + eL * (xr - xe)) - he)
    sens = P.entalpia(te + eS * (tr - te), xe) - he
    t_lim = 0.0
    if o["regolaBrina"] == "soglia":
        brina, t_lim = te < o["tSoglia"], tr - eS * (tr - o["tSoglia"])
    else:
        tx = tr - eS * (tr - te)
        brina = tx < 0 and tx < P.t_rugiada(xr - eL * (xr - xe), K["p"])
    if not brina:
        return {"pieno": pieno, "by": pieno, "sens": sens, "sensBy": sens, "brina": False}
    e = min(eS, max(0.0, (tr - t_lim) / (tr - te)))
    el = eL * e / eS if eS > 0 else 0
    return {"pieno": pieno, "by": max(0.0, P.entalpia(te + e * (tr - te), xe + el * (xr - xe)) - he), "sens": sens,
            "sensBy": P.entalpia(te + e * (tr - te), xe) - he, "brina": True}


def ora(K, tipo, te, xe, he, f=1.0) -> dict:
    """Una sola ora (kW, kg/s). Stesse chiavi del gemello JS."""
    o = K["o"]
    T, raff, rif = o["tipi"][tipo], te > o["tBilancio"], o["riferimento"]
    r = {"raff": raff, "rec": 0.0, "perso": 0.0, "pre": 0.0, "bypass": False, "brina": False, "residua": False, "comp": 0.0, "acqua": 0.0, "evap": 0.0, "evapOn": False,
         "umida": False, "umidaSempre": False, "kgUmida": 0.0, "sens": 0.0, "max": 0.0, "fuori": False, "limitato": False,
         "nessuno": 0.0, "conBypass": 0.0, "conPre": 0.0, "energiaPre": 0.0}
    v = P.volume(te, xe, K["p"]) if rif == 0 else (K["vE"] if raff else K["vI"]) if rif == 1 else K["vStd"] if rif == 2 else (1 + xe) / 1.2
    m = r["m"] = f * o["V"] / 3600 / v

    def termo(q):
        r["fuori"], r["limitato"], r["rec"] = q["fuori"], q["limitato"], m * q["q"]
        r["comp"] = r["rec"] / q["cop"] if q["cop"] > 0 else 0.0
        return r

    if raff:
        attivo = te <= o["tMandata"] or ((he < K["hrE"] and xe <= o["xMax"]) if o["economizzatore"] == "entalpico" else te < K["trE"])
        if tipo == "entalpico" and T["epsL"] > 0 and xe < K["xrE"]:
            r["umidaSempre"] = True
        if attivo:
            r["bypass"] = True
            return r
        if tipo == "termo":
            q = _termo_estate(K, te, xe, he, m, K["trE"], K["xrE"])
            if q is None:
                r["bypass"] = True
                return r
            return termo(q)
        dh = he - P.entalpia(te + T["epsS"] * (K["trE"] - te), xe + T["epsL"] * (K["xrE"] - xe))
        ev = o["evaporativo"]
        if ev["attivo"] and T["epsL"] == 0:
            to = te + T["epsS"] * (K["tEv"] - te)
            dhe = he - P.entalpia(to, min(xe, P.x_sat(to, K["p"])))
            if dhe > max(0, dh):
                r["evapOn"], r["evap"] = True, m * (dhe - max(0, dh))
                r["acqua"] = m * (K["xEv"] - K["xrE"]) * 3600 * (1 + ev["spurgo"])
                dh = dhe
        if dh > 0:
            r["rec"] = m * dh
            if r["umidaSempre"]:
                r["umida"], r["kgUmida"] = True, m * T["epsL"] * (K["xrE"] - xe) * 3600
        else:
            r["bypass"] = True
        return r
    if not te < K["trI"]:
        return r
    r["max"] = m * (P.entalpia(K["trI"], xe) - he)
    if tipo == "termo":
        q = _termo_inverno(K, te, xe, he, m)
        return r if q is None else termo(q)
    a = b = _scambio(K, T, te, xe, he)
    r["brina"], r["nessuno"], r["conBypass"] = a["brina"], m * a["pieno"], m * a["by"]
    if te < o["tPre"]:
        h1 = P.entalpia(o["tPre"], xe)
        r["energiaPre"] = m * (h1 - he)
        b = _scambio(K, T, o["tPre"], xe, h1)
    r["conPre"] = m * b["by"]
    if o["antigelo"] == "preriscaldo":
        r["rec"], r["pre"], r["residua"], r["sens"] = r["conPre"], r["energiaPre"], b["brina"], m * b["sensBy"]
    elif o["antigelo"] == "nessuno":
        r["rec"], r["residua"], r["sens"] = r["nessuno"], a["brina"], m * a["sens"]
    else:
        r["rec"], r["sens"] = r["conBypass"], m * a["sensBy"]
    r["perso"] = r["nessuno"] - r["rec"]
    return r


def fascia(h, dow):
    if dow == 6:
        return 2
    if dow == 5:
        return 1 if 7 <= h < 23 else 2
    return 0 if 8 <= h < 19 else 1 if h == 7 or 19 <= h < 23 else 2


def confronta(d: dict, o_in: dict | None = None, tipi=None) -> dict:
    """d: t, x, h (sequenze, NaN = ora senza dati), p, mese 1–12, ora, dow (0 = lunedì), anni. Somme dell'anno medio."""
    K = prepara(o_in, d["p"])
    o, a, tipi = K["o"], max(d["anni"], 1 / ORE_ANNO), tipi or TIPI
    campi = ("kwhInverno kwhEstate kwhPerso kwhPre oreBypass oreBrina oreBrinaResidua oreRecupero kwhVent kwhAus kwhComp kwhEvap oreEvap acqua oreUmida "
             "oreUmidaSempre kgUmida piccoInverno piccoEstate oreFuori oreLimitate compInverno compEstate elInverno elEstate "
             "_sens _max _nessuno _bypass _pre _energiaPre _orePre").split()
    S = {k: {**{c: 0.0 for c in campi}, "mensile": {c: [0.0] * 12 for c in MENSILI}} for k in tipi}
    valide = accesa = 0
    vp = vv = quota = 0.0
    fasce = [0, 0, 0]
    for te, xe, he, mese, h, dow in zip(d["t"], d["x"], d["h"], d["mese"], d["ora"], d["dow"]):
        te, xe, he = float(te), float(xe), float(he)
        if te != te or xe != xe or he != he:
            continue
        valide += 1
        f = o["profilo"]["festivi" if dow > 4 else "feriali"][int(h)]
        vp += K["pTot"]
        if not f > 0:
            continue
        g, mm = f ** o["esponente"], int(mese) - 1
        accesa += 1
        quota += f
        vv += K["pTot"] * g
        fasce[fascia(h, dow)] += 1
        for k in tipi:
            s, r = S[k], ora(K, k, te, xe, he, f)
            M = s["mensile"]
            if r["rec"] > 0:
                ve = K["pVent"][k] * g + (K["pEv"] * g if r["evapOn"] else 0)
                el, st = ve + K["pAus"][k] + r["comp"], "Estate" if r["raff"] else "Inverno"
                s["oreRecupero"] += 1
                s["kwhVent"] += ve
                s["kwhAus"] += K["pAus"][k]
                s["kwhComp"] += r["comp"]
                s["kwh" + st] += r["rec"]
                M["kwh" + st][mm] += r["rec"]
                s["comp" + st] += r["comp"]
                s["el" + st] += el
                s["picco" + st] = max(s["picco" + st], r["rec"])
                M["kwhEl"][mm] += el
            if r["evapOn"]:
                s["oreEvap"] += 1
                s["kwhEvap"] += r["evap"]
                s["acqua"] += r["acqua"] / 1000
                M["acqua"][mm] += r["acqua"] / 1000
            for flag, c in (("bypass", "oreBypass"), ("brina", "oreBrina"), ("umida", "oreUmida")):
                if r[flag]:
                    s[c] += 1
                    M[c][mm] += 1
            for flag, c in (("residua", "oreBrinaResidua"), ("umidaSempre", "oreUmidaSempre"), ("fuori", "oreFuori"), ("limitato", "oreLimitate")):
                s[c] += r[flag]
            s["kwhPerso"] += r["perso"]
            s["kwhPre"] += r["pre"]
            M["kwhPre"][mm] += r["pre"]
            for c, q in (("kgUmida", "kgUmida"), ("_sens", "sens"), ("_max", "max"), ("_nessuno", "nessuno"), ("_bypass", "conBypass"), ("_pre", "conPre"), ("_energiaPre", "energiaPre")):
                s[c] += r[q]
            s["_orePre"] += r["energiaPre"] > 0
    fuori = {}
    for k, s in S.items():
        q = {c: v if c.startswith("picco") else v / a for c, v in s.items() if c != "mensile" and c[0] != "_"}
        q["mensile"] = {c: [v / a for v in s["mensile"][c]] for c in MENSILI}
        q["kwhEl"], q["kwhTot"] = q["kwhVent"] + q["kwhAus"] + q["kwhComp"], q["kwhInverno"] + q["kwhEstate"]
        q["rapporto"] = q["kwhTot"] / q["kwhEl"] if q["kwhEl"] > 0 else math.nan
        q["efficienza"] = s["_sens"] / s["_max"] if k != "termo" and s["_max"] > 0 else math.nan
        q["copInverno"] = q["kwhInverno"] / q["compInverno"] if q["compInverno"] > 0 else math.nan
        q["eerEstate"] = q["kwhEstate"] / q["compEstate"] if q["compEstate"] > 0 else math.nan
        q["antigelo"] = None if k == "termo" else {"nessuno": s["_nessuno"] / a, "bypass": s["_bypass"] / a, "preriscaldo": s["_pre"] / a,
                                                    "energiaPre": s["_energiaPre"] / a, "orePre": s["_orePre"] / a}
        fuori[k] = q
    return {"opzioni": o, "anni": a, "pompa": K["pompa"], "aspirata": {"t": K["tEv"], "x": K["xEv"]},
            "comune": {"ore": accesa / a, "oreValide": valide / a, "ventPieno": vp / a, "ventProfilo": vv / a, "portataMedia": quota / accesa if accesa else 0,
                       "fasce": [v / accesa for v in fasce] if accesa else [0, 0, 0]}, "tipi": fuori}


def t_brina(o, tipo):
    e = o["tipi"][tipo].get("epsS", 0)
    return (o["tSoglia"] if o["regolaBrina"] == "soglia" else o["inverno"]["t"] - o["inverno"]["t"] / e) if e > 0 else None


def economia(q: dict, e: dict) -> dict:
    """Euro all'anno (prezzi del kWh utile), rientro semplice e VAN a tasso reale. Un prezzo che serve e manca dà None."""
    def c(k):
        return math.nan if e.get(k) is None else e[k]

    def serve(v, x):
        return 0.0 if abs(v) < 1e-9 else v * x

    caldo, freddo, el, acqua = serve(q["kwhInverno"], c("caldo")), serve(q["kwhEstate"], c("freddo")), serve(q["kwhEl"], c("elettricita")), serve(q["acqua"], c("acqua"))
    pre = 0.0 if e.get("preriscaldo") is None else serve(q["kwhPre"], e["preriscaldo"] - c("caldo"))
    man, inv = _num(e.get("manutenzione"), 0), _num(e.get("investimento"), None)
    r, n = _num(e.get("tasso"), 0.06), math.floor(_num(e.get("anni"), 15) + 0.5)
    netto = caldo + freddo - el - acqua - pre - man
    con = math.isfinite(netto) and inv is not None and inv >= 0
    somma = n if r == 0 else (1 - (1 + r) ** -n) / r

    def z(v):
        return v if math.isfinite(v) else None

    return {"caldo": z(caldo), "freddo": z(freddo), "elettricita": z(el), "acqua": z(acqua), "preriscaldo": z(pre), "manutenzione": man, "netto": z(netto),
            "rientro": inv / netto if con and netto > 0 else None, "van": netto * somma - inv if con else None}


# Regolamento (UE) 1253/2014, testo consolidato al 30/07/2020, allegati II, III e IX (fasi 2016 e 2018)
LIMITI = {
    2016: {"eta": 0.67, "etaFluido": 0.63, "altro": (1200, 900), "fluido": (1700, 1400), "uni": 250, "F": {"completi": 0, "medio": 160, "fine": 200, "entrambi": 360}},
    2018: {"eta": 0.73, "etaFluido": 0.68, "altro": (1100, 800), "fluido": (1600, 1300), "uni": 230, "F": {"completi": 0, "medio": 150, "fine": 190, "entrambi": 340}},
}


def sfp_limite(anno, V, fluido, eta, filtri="completi", bidirezionale=True) -> float:
    """SFPint_limit [W/(m³/s)] delle unità non residenziali; V in m³/h, eta certificata (0–1)."""
    L = LIMITI[2016 if anno < 2018 else 2018]
    if not bidirezionale:
        return L["uni"]
    minimo, base, q = L["etaFluido"] if fluido else L["eta"], L["fluido"] if fluido else L["altro"], V / 3600
    bonus = (eta - minimo) * 3000 if eta >= minimo else 0
    return base[0] + bonus - 300 * q / 2 - L["F"][filtri] if q < 2 else base[1] + bonus - L["F"][filtri]
