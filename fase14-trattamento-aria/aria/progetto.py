"""Progetto UTA: gemello Python di fase5-sito/sito/progetto_uta.js (stessi nomi, stesse formule: FORMULE_PROGETTO.md).

Ingressi in ../progetto_campi.csv. Unità: °C, kg/kg, kW, kg/s di aria secca, Pa, UR %; portate in m³/h d'aria a 20 °C alla
pressione del luogo. Le batterie lato acqua le calcola aria/batterie.py; qui c'è tutto il lato aria.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

from . import psicro as P

R0, HV, EPS_X = P.R0, P.H_VAPORE, 1e-7
T_IMM = (0, 60)                      # immissioni realizzabili
RISERVA = {"quota": 120, "est_t": 32, "est_ur": 50, "inv_t": -5, "inv_ur": 80}


def predefiniti() -> dict:
    with open(Path(__file__).resolve().parents[1] / "progetto_campi.csv", encoding="utf-8", newline="") as f:
        return {r["nome"]: (float(r["partenza"]) if r["partenza"] else None) if r["tipo"] == "numero" else (r["partenza"] or None)
                for r in csv.DictReader(f, delimiter=";")}


def _pos(v):
    return max(0.0, v)


def _mescola(a, b, f, p):
    x, h = f * a["x"] + (1 - f) * b["x"], f * a["h"] + (1 - f) * b["h"]
    return P.stato_tx(P.t_da_hx(h, x), x, p)


def portata(I: dict, p: float) -> dict:
    vref = P.RA * 293.15 / (p / 1000)
    kv = 3600 * vref
    cp_e, cp_i = P.cp_umido(P.x_da_ur(I["est_ta"], I["est_ura"], p)), P.cp_umido(P.x_da_ur(I["inv_ta"], I["inv_ura"], p))
    volume, avvisi, co2 = I["superficie"] * I["altezza"], [], 0.0
    if I["co2_max"] > 0:
        if I["co2_max"] > I["co2_esterna"]:
            co2 = I["persone"] * I["co2_persona"] * 1000 / (I["co2_max"] - I["co2_esterna"])
        else:
            avvisi.append("co2_non_valida")
    criteri = [("persone", I["persone"] * I["oa_persona"]), ("ricambi", I["oa_ricambi"] * volume), ("co2", co2)]
    nome, rin = None, 0.0
    for k, v in criteri:
        if v > rin:
            nome, rin = k, v
    primaria = I["modo"] == "primaria"
    calcolo = primaria or I["oa_modo"] == "calcolo"
    carico = {"estate": 0.0 if primaria else I["est_qs"] / (cp_e * I["est_dt"]) * kv,
              "inverno": 0.0 if primaria else I["inv_qs"] / (cp_i * I["inv_dt"]) * kv}
    if I["v_imposta"] is not None:
        V, comanda = I["v_imposta"], "imposta"
    else:
        V = max(carico["estate"], carico["inverno"])
        comanda = "carico_estate" if carico["estate"] >= carico["inverno"] else "carico_inverno"
        if calcolo and rin > V:
            V, comanda = rin, f"rinnovo_{nome}"
    base = {"vref": vref, "volume": volume, "criteri": criteri, "rinnovo": rin if calcolo else None, "carico": carico, "avvisi": avvisi}
    if not V > 0:
        return {**base, "V": None, "errore": "rinnovo_nullo" if primaria else "carichi_nulli"}
    voa = V if primaria else min(V, rin) if calcolo else V * I["oa_percento"] / 100
    if calcolo and V < rin - 1e-6:
        avvisi.append("portata_sotto_rinnovo")
    return {**base, "V": V, "VOA": voa, "comanda": comanda, "m": V / kv, "mOA": voa / kv, "quota": voa / V,
            "ricambi": V / volume, "ricambiEsterna": voa / volume, "errore": None}


def raffredda(ing, t_obj, x_obj, bf, m, p, doppia=0.0) -> dict:
    fermo = {"modo": "nessuno", "pre": ing, "uscita": ing, "dopo": ing, "tADP": None, "Qdoppia": 0.0, "Qt": 0.0, "Qs": 0.0, "Ql": 0.0, "condensa": 0.0, "m": m}

    def chiudi(modo, pre, t, x, t_adp, q=0.0):
        u = P.stato_tx(t, x, p)
        qt, ql = m * (pre["h"] - u["h"]), m * (pre["x"] - x) * R0
        return {"modo": modo, "pre": pre, "uscita": u, "dopo": P.stato_tx(t + q, x, p) if q > 0 else u, "tADP": t_adp,
                "Qdoppia": m * (ing["h"] - pre["h"]) if q > 0 else 0.0, "Qt": qt, "Ql": ql, "Qs": qt - ql, "condensa": m * (pre["x"] - x) * 3600, "m": m}

    if ing["x"] > x_obj + EPS_X:
        x_adp = (x_obj - bf * ing["x"]) / (1 - bf)
        if not x_adp > 1e-5:
            return {**fermo, "modo": "impossibile"}
        t_adp = P.t_rugiada(x_adp, p)
        ts, linea = P.t_rugiada(x_obj, p), t_adp + bf * (ing["t"] - t_adp)
        t1 = max(linea, ts)
        manca = t_obj - t1
        if manca >= -1e-9:
            if not (doppia > 0 and manca > 1e-6):
                return chiudi("umidita", ing, t1, x_obj, t_adp)
            k = P.cp_umido(x_obj) / P.cp_umido(ing["x"])
            bk, limite = bf * k if linea >= ts else 0.0, _pos(ing["t"] - ing["tdew"]) / k
            q = min(manca / (1 - bk), doppia * (ing["t"] - t1) / (1 - doppia * bk), limite)
            if linea >= ts and linea - bf * k * q < ts:
                q = min(t_obj - ts, doppia * (ing["t"] - ts), limite)
            return chiudi("umidita", P.stato_tx(ing["t"] - k * q, ing["x"], p), max(linea - bf * k * q, ts), x_obj, t_adp, q)
    if ing["t"] > t_obj + 1e-9:
        t_adp = (t_obj - bf * ing["t"]) / (1 - bf)
        x_adp = P.x_sat(t_adp, p)
        if x_adp >= ing["x"]:
            return chiudi("sensibile", ing, t_obj, ing["x"], None)
        return chiudi("temperatura", ing, t_obj, min(x_adp + bf * (ing["x"] - x_adp), P.x_sat(t_obj, p)), t_adp)
    return fermo


def espulsa(A, E, R, p):
    x, h = A["x"] - (R["x"] - E["x"]), A["h"] - (R["h"] - E["h"])
    t = P.t_da_hx(h, x)
    if x <= P.x_sat(t, p):
        return P.stato_tx(t, x, p), False
    ts = P.t_sat_da_h(h, p)
    return P.stato_tx(ts, P.x_sat(ts, p), p), True


def _ur_ambiente(imm, x_imm, x_e, A, d, quota, eps_l, trattata, p):
    if abs(imm["x"] - x_imm) < 1e-6:
        return A["ur"]
    f = quota * (1 - eps_l)
    x = x_e + d / f if not trattata and f > 1e-6 else imm["x"] + d
    return P.stato_tx(A["t"], x, p)["ur"]


def estate(I, Po, p, E, sequenza) -> dict:
    m, m_oa, f, dtv = Po["m"], Po["mOA"], Po["quota"], I["dt_ventilatore"]
    A = P.stato(I["est_ta"], {"ur": I["est_ura"]}, p)
    cp_a, primaria, d_lat = P.cp_umido(A["x"]), I["modo"] == "primaria", I["est_ql"] / (m * R0)
    t_imm = (I["prim_t_est"] if I["prim_immissione"] == "fredda" else A["t"]) if primaria else A["t"] - I["est_qs"] / (m * cp_a)
    x_imm, t_obj = A["x"] - d_lat * (I["prim_latente"] / 100 if primaria else 1), t_imm - dtv
    motivi, eps, eps_l = [], I["rec_eps_s"] / 100, I["rec_eps_l"] / 100
    attivo = (eps > 0 or eps_l > 0) and m_oa > 0 and (E["h"] > A["h"] if eps_l > 0 else E["t"] > A["t"])
    R = P.stato_tx(E["t"] + eps * (A["t"] - E["t"]), E["x"] + eps_l * (A["x"] - E["x"]), p) if attivo else E
    punti, batterie, possibile, q_doppia, post = [("E", E, m_oa)], [], x_imm > 0 and t_imm > T_IMM[0], 0.0, 0.0
    if attivo:
        punti.append(("R", R, m_oa))
    if not t_imm > T_IMM[0]:
        motivi.append("portata_insufficiente")
    elif not possibile:
        motivi.append("x_impossibile")

    def fredda(r, ident):
        nonlocal q_doppia
        q_doppia += r["Qdoppia"]
        if r["Qdoppia"] > 0:
            punti.append(("P", r["pre"], r["m"]))
        if r["Qt"] > 1e-9:
            punti.append((ident, r["uscita"], r["m"]))
            batterie.append({"id": f"fredda_{ident}", "tipo": "fredda", "ingresso": r["pre"], "uscita": r["uscita"], "m": r["m"],
                             "Qt": r["Qt"], "Qs": r["Qs"], "Ql": r["Ql"], "condensa": r["condensa"], "tADP": r["tADP"]})
        if r["Qdoppia"] > 0:
            punti.append(("D", r["dopo"], r["m"]))

    if sequenza == "B":
        if not f > 0:
            possibile = False
            motivi.append("b_senza_esterna")
        if I["post_recupero"] == "doppia":
            motivi.append("b_senza_doppia")
        if possibile:
            c1 = raffredda(R, math.inf, (x_imm - (1 - f) * A["x"]) / f, I["bf"], m_oa, p)
        else:
            c1 = {"modo": "impossibile", "uscita": R, "m": m_oa, "Qt": 0.0, "Qdoppia": 0.0}
        if c1["modo"] == "impossibile":
            possibile = False
            if f > 0 and x_imm > 0 and t_imm > T_IMM[0]:
                motivi.append("b_impossibile")
        fredda(c1, "C")
        M = _mescola(c1["uscita"], A, f, p) if f < 1 else c1["uscita"]
        if f < 1:
            punti.append(("M", M, m))
        c2 = raffredda(M, t_obj, x_imm, I["bf"], m, p)
        if c2["modo"] == "impossibile":
            possibile = False
        fredda(c2, "C2")
        modo, cur = c2["modo"] if c1["modo"] == "nessuno" else c1["modo"], c2["uscita"]
    else:
        M = _mescola(R, A, f, p) if f < 1 else R
        if f < 1:
            punti.append(("M", M, m))
        c = raffredda(M, t_obj, x_imm, I["bf"], m, p, I["doppia_eps"] / 100 if I["post_recupero"] == "doppia" else 0.0)
        if c["modo"] == "impossibile":
            possibile = False
            if not motivi:
                motivi.append("x_impossibile")
        fredda(c, "C")
        modo, cur = c["modo"], c["dopo"]
    t_post = min(t_obj, I["t_imm_min"] - dtv) if modo == "nessuno" else t_obj
    if possibile and cur["t"] < t_post - 1e-6:
        H = P.stato_tx(t_post, cur["x"], p)
        post = m * (H["h"] - cur["h"])
        punti.append(("H", H, m))
        batterie.append({"id": "post", "tipo": "calda", "ingresso": cur, "uscita": H, "m": m, "Qt": post})
        cur = H
    V = P.stato_tx(cur["t"] + dtv, cur["x"], p)
    punti.append(("I", V, m))
    frigo = sum(b["Qt"] for b in batterie if b["tipo"] == "fredda")
    q_lat = sum(b["Ql"] for b in batterie if b["tipo"] == "fredda")
    ventilatore = m * (V["h"] - cur["h"])
    disp = frigo * (1 + 1 / I["cond_eer"]) * I["cond_quota"] / 100 if I["post_recupero"] == "condensazione" else 0.0
    post_cond = min(post, disp)
    X, cond_x = espulsa(A, E, R, p) if attivo else (A, False)
    m_modo = {"nessuno": "freddo_non_serve", "sensibile": "freddo_sensibile", "temperatura": "comanda_temperatura"}.get(modo)
    if m_modo:
        motivi.append(m_modo)
    t_min = min([b["uscita"]["t"] if b["tADP"] is None else b["tADP"] for b in batterie if b["tipo"] == "fredda"], default=math.inf)
    if possibile and t_min <= I["fredda_in"]:
        motivi.append("acqua_non_basta")
    if possibile and t_min < 1:
        motivi.append("brina_batteria")
    if A["t"] - V["t"] > I["est_dt_max"] + 0.005:
        motivi.append("est_dt_max")
    if V["t"] < I["t_imm_min"] - 0.005:
        motivi.append("t_imm_min")
    qs, ql = m * cp_a * (A["t"] - V["t"]), m * (A["x"] - V["x"]) * R0
    terminali = {"sensibile": I["est_qs"] - qs, "latente": I["est_ql"] - ql, "copertoSensibile": qs, "copertoLatente": ql} if primaria else None
    if terminali and I["terminale"] == "radiante" and terminali["latente"] > 0.01:
        motivi.append("radiante_deumidifica")
    return {"stagione": "estate", "sequenza": sequenza, "possibile": possibile, "motivi": motivi, "modo": modo, "esterno": E, "ambiente": A,
            "tImm": t_imm, "xImm": x_imm, "R": R, "immissione": V, "espulsa": X, "espulsaCondensa": cond_x, "recAttivo": attivo,
            "recupero": abs(m_oa * (E["h"] - R["h"])), "punti": punti, "batterie": batterie, "frigo": frigo, "frigoLatente": q_lat,
            "frigoSensibile": frigo - q_lat, "condensa": sum(b.get("condensa", 0) for b in batterie), "post": post, "postDoppia": q_doppia,
            "postCondensazione": post_cond, "postNetto": post - post_cond, "postTotale": post + q_doppia, "ventilatore": ventilatore, "dt": A["t"] - V["t"],
            "urAmbiente": _ur_ambiente(V, x_imm, E["x"], A, d_lat, f, eps_l if attivo else 0, modo not in ("nessuno", "sensibile"), p),
            "origine": {"ambiente": m * (A["h"] - V["h"]), "esterna": m_oa * (E["h"] - A["h"]), "recupero": -m_oa * (E["h"] - R["h"]), "ventilatore": ventilatore},
            "terminali": terminali}


def inverno(I, Po, p, E) -> dict:
    m, m_oa, f, dtv = Po["m"], Po["mOA"], Po["quota"], I["dt_ventilatore"]
    A = P.stato(I["inv_ta"], {"ur": I["inv_ura"]}, p)
    cp_a, primaria, d_lat, motivi = P.cp_umido(A["x"]), I["modo"] == "primaria", I["inv_ql"] / (m * R0), []
    t_imm = (I["prim_t_inv"] if I["prim_t_inv"] is not None else A["t"]) if primaria else A["t"] + I["inv_qs"] / (m * cp_a)
    x_imm, t_obj = A["x"] - d_lat, t_imm - dtv
    tipo = I["umidificazione"] if x_imm > 0 else "nessuna"
    eps, eps_l = I["rec_eps_s"] / 100, I["rec_eps_l"] / 100
    puo = E["t"] < A["t"] and m_oa > 0 and (eps > 0 or eps_l > 0)
    h9 = P.entalpia(P.t_rugiada_pw(P.pw_da_x(x_imm, p) / (I["umid_ur"] / 100)), x_imm) if tipo == "adiabatica" else math.nan

    def dopo_rec(g):
        R = P.stato_tx(E["t"] + g * eps * (A["t"] - E["t"]), E["x"] + g * eps_l * (A["x"] - E["x"]), p) if g > 0 else E
        return R, (_mescola(R, A, f, p) if f < 1 else R)

    def t_prima(x):
        dx = 0.0 if tipo == "nessuna" else _pos(x_imm - x)
        if not dx > EPS_X:
            return t_obj
        return P.t_da_hx(P.entalpia(t_obj, x + dx) - dx * HV, x) if tipo == "vapore" else max(P.t_da_hx(h9, x), 0.0)

    g = 1.0 if puo else 0.0
    R, M = dopo_rec(g)
    if puo and eps > 0:
        t_lim = max(t_obj, t_prima(M["x"]))
        g1 = ((t_lim - (1 - f) * A["t"]) / f - E["t"]) / (eps * (A["t"] - E["t"]))
        if g1 < 1:
            g = _pos(g1)
            R, M = dopo_rec(g)
    punti, batterie, cur = [("E", E, m_oa)], [], M
    if g > 0:
        punti.append(("R", R, m_oa))
    if f < 1:
        punti.append(("M", M, m))

    def scalda(t, ident, punto):
        nonlocal cur
        if not t > cur["t"] + 1e-6:
            return 0.0
        H = P.stato_tx(t, cur["x"], p)
        q = m * (H["h"] - cur["h"])
        punti.append((punto, H, m))
        batterie.append({"id": ident, "tipo": "calda", "ingresso": cur, "uscita": H, "m": m, "Qt": q})
        cur = H
        return q

    dx = 0.0 if tipo == "nessuna" else _pos(x_imm - M["x"])
    umida = dx > EPS_X
    pre, vapore, post = scalda(t_prima(M["x"]), "pre", "P"), 0.0, 0.0
    if umida:
        h, x = cur["h"] + (dx * HV if tipo == "vapore" else 0), cur["x"] + dx
        vapore = m * dx * HV if tipo == "vapore" else 0.0
        cur = P.stato_tx(P.t_da_hx(h, x), x, p)
        punti.append(("U", cur, m))
        if tipo == "adiabatica":
            post = scalda(t_obj, "post", "H")
    V = P.stato_tx(cur["t"] + dtv, cur["x"], p)
    ventilatore = m * (V["h"] - cur["h"])
    punti.append(("I", V, m))
    X, cond_x = espulsa(A, E, R, p) if g > 0 else (A, False)
    for si, codice in ((t_imm > T_IMM[1], "portata_insufficiente"), 
                       (cur["t"] > t_obj + 0.1, "inv_troppo_caldo"), (not umida and M["x"] > x_imm + 1e-5, "inv_umido"),
                       (tipo == "nessuna" and M["x"] < x_imm - 1e-5, "inv_secco"), (0 < g < 1, "rec_parzializzato"),
                       (V["t"] - A["t"] > I["inv_dt_max"] + 0.005, "inv_dt_max"), (g > 0 and X["t"] < 0, "rec_brina")):
        if si:
            motivi.append(codice)
    qs = m * cp_a * (V["t"] - A["t"])
    return {"stagione": "inverno", "possibile": t_imm <= T_IMM[1], "motivi": motivi, "modo": tipo if umida else "nessuna", "esterno": E, "ambiente": A, "tImm": t_imm,
            "xImm": x_imm, "R": R, "immissione": V, "espulsa": X, "espulsaCondensa": cond_x, "recParte": g, "recupero": m_oa * (R["h"] - E["h"]),
            "punti": punti, "batterie": batterie, "caldo": pre + post, "pre": pre, "post": post, "vapore": vapore, "acqua": m * dx * 3600 if umida else 0.0,
            "ventilatore": ventilatore, "dt": V["t"] - A["t"], "urAmbiente": _ur_ambiente(V, x_imm, E["x"], A, d_lat, f, g * eps_l, umida, p),
            "origine": {"ambiente": m * (V["h"] - A["h"]), "esterna": m_oa * (A["h"] - E["h"]), "recupero": -m_oa * (R["h"] - E["h"]), "ventilatore": -ventilatore},
            "terminali": {"sensibile": I["inv_qs"] - qs, "copertoSensibile": qs} if primaria else None}


def _scelta(I, Po):
    return "B" if I["sequenza"] == "B" and Po["quota"] < 1 - 1e-9 else "A"


def giornata(I, Po, p, g, k):
    if not g:
        return None
    ore = []
    for t, x in zip(g["t"], g["x"]):
        E = P.stato_tx(t, x, p)
        s = estate(I, Po, p, E, _scelta(I, Po)) if k == "estate" else inverno(I, Po, p, E)
        ore.append((s["frigo"] if k == "estate" else s["caldo"]) if s["possibile"] else None)
    buone = [v for v in ore if v is not None]
    if not buone:
        return None
    picco = max(buone)
    return {"ore": ore, "picco": picco, "oraPicco": ore.index(picco) if picco > 1e-6 else None, "energia": sum(buone)}


def calcola(ingressi: dict | None = None, p: float | None = None, giornate: dict | None = None) -> dict:
    I = predefiniti()
    I.update({k: v for k, v in (ingressi or {}).items() if v is not None and v != ""})
    for k, v in RISERVA.items():
        if I[k] is None:
            I[k] = v
    p = p or P.pressione(I["quota"])
    Po = portata(I, p)
    if Po["errore"]:
        return {"ingressi": I, "p": p, "portata": Po, "errore": Po["errore"]}
    Ee, Ei = P.stato(I["est_t"], {"ur": I["est_ur"]}, p), P.stato(I["inv_t"], {"ur": I["inv_ur"]}, p)
    a, b, gg = estate(I, Po, p, Ee, "A"), estate(I, Po, p, Ee, "B"), giornate or {}
    inv = inverno(I, Po, p, Ei)
    for s in (a, b, inv):
        if s["possibile"] and s["urAmbiente"] is not None and s["urAmbiente"] > 100:
            s["motivi"].append("ur_oltre_100")
    return {"ingressi": I, "p": p, "portata": Po, "errore": None, "estate": b if _scelta(I, Po) == "B" else a, "inverno": inv,
            "confronto": {"A": a, "B": b}, "giornate": {k: giornata(I, Po, p, gg.get(k), k) for k in ("estate", "inverno")}}
