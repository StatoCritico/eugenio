"""Verifica UTA esistente: gemello Python della parte di calcolo di fase5-sito/sito/aria_verifica.js (30/12/2026).

Stato dell'ambiente dalla mandata, efficienza del recuperatore, quota di aria esterna, SFP del ventilatore e incertezza combinata
degli strumenti. La verifica della batteria è in batterie.py. Stesse chiavi del JavaScript; None = non calcolabile.
"""
from __future__ import annotations

import math

from . import batterie as B
from . import psicro as P

R0, DT_MINIMA = 2501.0, 8
_fin, _pos, _n1 = B._fin, B._pos, B._n1


def propaga(f, valori: dict, incertezze: dict) -> dict:
    base = f(valori) or {}
    som = {k: 0.0 if _fin(v) else None for k, v in base.items()}
    for c, u in incertezze.items():
        if not _pos(u) or not _fin(valori.get(c)):
            continue
        a, b = f({**valori, c: valori[c] + u}) or {}, f({**valori, c: valori[c] - u}) or {}
        for k in som:
            if som[k] is None:
                continue
            fa, fb = _fin(a.get(k)), _fin(b.get(k))
            d = (a[k] - b[k]) / 2 if fa and fb else a[k] - base[k] if fa else base[k] - b[k] if fb else None
            som[k] = None if d is None else som[k] + d * d
    return {k: None if v is None else math.sqrt(v) for k, v in som.items()}


def ambiente(o: dict):
    p = o.get("p") or 101325.0
    if not all(_fin(o.get(k)) for k in ("ts", "us", "V", "Qs", "Ql")) or not o["V"] > 0:
        return None
    S = P.stato(o["ts"], {"ur": o["us"]}, p)
    m, avvisi = o["V"] / 3600 / S["v"], []
    x = S["x"] + o["Ql"] / 1000 / (m * R0)
    t = o["ts"] + o["Qs"] / 1000 / (m * P.cp_umido(x))
    if not x > 0:
        avvisi.append("L'umidità dell'ambiente risulterebbe negativa: il carico latente non torna con questa portata.")
    A = P.stato_tx(t, x, p) if x > 0 else None
    if A and A["ur"] > 100:
        avvisi.append(f"L'aria dell'ambiente supererebbe la saturazione (UR {_n1(A['ur'])} %): con questa mandata si formerebbe condensa.")
    if abs(t - o["ts"]) > 15:
        avvisi.append(f"Fra mandata e ambiente ci sono {_n1(abs(t - o['ts']))} K: portata troppo piccola per questi carichi, o carichi da rivedere.")
    tot = o["Qs"] + o["Ql"]
    out = {"m": m, "xs": S["x"], "t": t if A else None, "x": x if A else None, "ur": A["ur"] if A else None, "h": A["h"] if A else None,
           "tdew": A["tdew"] if A else None, "R": o["Qs"] / tot if tot != 0 else None, "reali": None, "avvisi": avvisi}
    if _fin(o.get("tm")) and _fin(o.get("um")):
        M = P.stato(o["tm"], {"ur": o["um"]}, p)
        out["reali"] = {"x": M["x"], "Qs": m * P.cp_umido(M["x"]) * (o["tm"] - o["ts"]) * 1000, "Ql": m * (M["x"] - S["x"]) * R0 * 1000}
    return out


def recuperatore(o: dict):
    p, avvisi = o.get("p") or 101325.0, []
    te, tm, tr, tx = o.get("te"), o.get("tm"), o.get("tr"), o.get("tx")
    if not (_fin(te) and _fin(tm) and _fin(tr)) or abs(tr - te) < 0.5:
        return None
    dT = tr - te

    def x(t, u):
        return P.x_da_ur(t, u, p) if _fin(t) and _fin(u) else None
    xe, xm, xr, xx = x(te, o.get("ue")), x(tm, o.get("um")), x(tr, o.get("ur")), x(tx, o.get("ux"))
    eta_m, eta_r = (tm - te) / dT * 100, (tr - tx) / dT * 100 if _fin(tx) else None

    def port(V, t, y):
        return V / 3600 / P.volume(t, 0.006 if y is None else y, p) if _pos(V) else None
    mm, mr = port(o.get("Vm"), tm, xe if xm is None else xm), port(o.get("Vr"), tr, xr)
    Cm = None if mm is None else mm * P.cp_umido(0.006 if xe is None else xe)
    Cr = None if mr is None else mr * P.cp_umido(0.006 if xr is None else xr)
    rap = Cm / Cr if Cm is not None and Cr is not None else None
    eps = None if rap is None else eta_m * max(1, rap)
    ntu = B.ntu_da(eta_m / 100, 1 if rap is None else rap, "controcorrente") if eta_m > 0 else None
    eta_b = None if ntu is None else ntu / (1 + ntu) * 100
    Qm = None if Cm is None else Cm * (tm - te)
    Qr = None if Cr is None or eta_r is None else Cr * (tr - tx)
    scarto = (Qm - Qr) / ((Qm + Qr) / 2) * 100 if Qm is not None and Qr is not None and Qm * Qr > 0 else None
    dx = xr - xe if xr is not None and xe is not None else None
    eta_x = (xm - xe) / dx * 100 if dx is not None and xm is not None and abs(dx) > 0.0005 else None
    he, hr = None if xe is None else P.entalpia(te, xe), None if xr is None else P.entalpia(tr, xr)
    eta_h = (P.entalpia(tm, xm) - he) / (hr - he) * 100 if he is not None and hr is not None and xm is not None and abs(hr - he) > 2 else None
    if abs(dT) < DT_MINIMA:
        avvisi.append(f"Fra ripresa ed esterna ci sono solo {_n1(abs(dT))} K: ripeti la misura in un giorno più freddo (o più caldo), con almeno {DT_MINIMA}–10 K.")
    if eta_m > 100 or eta_m < 0:
        avvisi.append("La mandata è fuori dall'intervallo fra esterna e ripresa: impossibile per un recuperatore. Controlla i punti di misura (una batteria o il ventilatore in mezzo?).")
    if eta_r is not None and (eta_r > 100 or eta_r < 0):
        avvisi.append("L'espulsione è fuori dall'intervallo fra esterna e ripresa: controlla il punto di misura.")
    if rap is not None and (rap < 0.9 or rap > 1.1):
        avvisi.append(f"Portate sbilanciate: la mandata è {_n1(rap * 100)} % della ripresa. Il rapporto sulle temperature della mandata da solo ingannerebbe: guarda l'efficienza riportata a portate uguali.")
    if scarto is not None and abs(scarto) > 15:
        avvisi.append(f"I due lati non tornano: la mandata riceve {_n1(Qm)} kW, la ripresa ne cede {_n1(Qr)} ({_n1(abs(scarto))} % di differenza). Possibili cause: portate, trafilamenti, calore di un ventilatore, condensa nella ripresa.")
    if rap is None and eta_r is not None and abs(eta_m - eta_r) > 10:
        avvisi.append("I rendimenti dei due lati sono diversi: probabilmente le portate non sono uguali. Misurale per un confronto corretto con la targa.")
    mancante = (o["targa"] - eta_b) / 100 * Cm * abs(dT) if _fin(o.get("targa")) and eta_b is not None and Cm is not None else None
    return {"etaM": eta_m, "etaR": eta_r, "rap": rap, "eps": eps, "etaB": eta_b, "Qm": Qm, "Qr": Qr, "scarto": scarto, "etaX": eta_x, "etaH": eta_h,
            "xe": xe, "xm": xm, "xr": xr, "xx": xx, "dT": dT, "mancante": mancante, "avvisi": avvisi}


def aria_esterna(o: dict) -> dict:
    def q(r, e, m):
        return (r - m) / (r - e) * 100 if _fin(r) and _fin(e) and _fin(m) and r != e else None
    fT, fC, avvisi = q(o.get("tr"), o.get("te"), o.get("tm")), q(o.get("cr"), o.get("ce"), o.get("cm")), []
    if fT is not None and abs(o["tr"] - o["te"]) < DT_MINIMA:
        avvisi.append(f"Fra ripresa ed esterna ci sono solo {_n1(abs(o['tr'] - o['te']))} K: con le temperature la quota non è affidabile. Usa la CO₂ o ripeti in un giorno più freddo.")
    if fC is not None and abs(o["cr"] - o["ce"]) < 200:
        avvisi.append(f"Fra ripresa ed esterna ci sono solo {P.fisso(abs(o['cr'] - o['ce']), 0)} ppm di CO₂: con così poca differenza la misura non vale. Ripeti con i locali occupati.")
    for f, n in ((fT, "La temperatura"), (fC, "La CO₂")):
        if f is not None and (f < 0 or f > 100):
            avvisi.append(f"{n} della miscela è fuori dall'intervallo fra ripresa ed esterna: una delle tre misure è sbagliata, o il punto di miscela non è ben mescolato.")
    if fT is not None and fC is not None and abs(fT - fC) > 15:
        avvisi.append("Temperatura e CO₂ danno quote molto diverse: l'aria nel punto di miscela è probabilmente stratificata. Fai più letture su tutta la sezione.")

    def port(f):
        return o["V"] * f / 100 if f is not None and _pos(o.get("V")) and 0 <= f <= 100 else None

    def a(v):
        return v / o["persone"] if v is not None and _pos(o.get("persone")) else None
    VT, VC = port(fT), port(fC)
    return {"fT": fT, "fC": fC, "VT": VT, "VC": VC, "aPersonaT": a(VT), "aPersonaC": a(VC), "avvisi": avvisi}


def ventilatore(o: dict):
    if not _pos(o.get("Pel")) or not _pos(o.get("V")):
        return None
    p, q, Pel, avvisi = o.get("p") or 101325.0, o["V"] / 3600, o["Pel"], []
    Pu = q * o["dp"] / 1000 if _pos(o.get("dp")) else None
    eta = None if Pu is None else Pu / Pel * 100
    m = q / P.volume(o["t"] if _fin(o.get("t")) else 20, 0.007, p)
    if eta is not None and eta > 100:
        avvisi.append("La potenza data all'aria supera quella elettrica: una delle misure è sbagliata.")
    elif eta is not None and eta > 75:
        avvisi.append(f"Rendimento complessivo {_n1(eta)} %: molto alto per ventilatore, trasmissione, motore e inverter insieme. Ricontrolla portata e prevalenza.")
    elif eta is not None and eta < 35:
        avvisi.append(f"Rendimento complessivo {_n1(eta)} %: basso. Ventilatore lontano dal suo punto di lavoro, cinghie, motore sovradimensionato o misura da ripetere.")
    in_piu = Pel - o["sfpRif"] * q if _pos(o.get("sfpRif")) else None
    return {"sfp": Pel / q, "whm3": Pel * 1000 / o["V"], "Pu": Pu, "eta": eta, "dT": Pel / (m * P.cp_umido(0.007)), "kWh": Pel * o["ore"] if _pos(o.get("ore")) else None,
            "inPiu": in_piu, "kWhInPiu": in_piu * o["ore"] if in_piu is not None and _pos(o.get("ore")) else None, "avvisi": avvisi}
