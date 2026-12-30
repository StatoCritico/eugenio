"""FORMULE.md, parti B–F: consumi, bilancio orario con batteria, economia, confronti."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np

from .motore import ORE, Calendario, pos, produzione, verso_rete

CAMPI = Path(__file__).resolve().parents[2] / "fase5-sito" / "sito" / "dati" / "fv" / "campi.json"
PROFILI = ["costante", "abitazione", "albergo", "commercio", "cinema", "industria", "ospedale", "scuola", "ufficio", "universita", "personale"]
KG = {1: [1, 1, 1, 1, 1, .4, .9, .3, .3, .5, 1], 2: [1, 1, 1, .4, 1, .3, .85, .3, .3, .3, 1]}
CASE = ("abitazione_principale", "altra_abitazione", "condominio")


def completi(valori: dict) -> dict:
    v = {c["id"]: c["predefinito"] for c in json.loads(CAMPI.read_text(encoding="utf-8"))["campi"] if c["tipo"] != "oraria"}
    v.update({k: x for k, x in valori.items() if x is not None and x != ""})
    for k, x in list(v.items()):
        if isinstance(x, list) and len(x) == 1 and isinstance(x[0], list):
            v[k] = x[0]
    for k in ("consumi_f1", "consumi_f2", "consumi_f3", "temperatura_mensile", "escursione_mensile", "mesi_chiusi"):
        v[k] = v[k] or [None] * 12
    s = v["tipo_soggetto"]
    si = lambda k, pred: pred if v[k] is None else v[k] in ("si", True)     # noqa: E731
    v["x"] = {"detraibile": si("iva_detraibile", s == "impresa"), "imposte": si("imposte", s == "impresa"), "tip_tassata": si("tip_tassata", s == "impresa"),
              "pubblico": si("edificio_pubblico", s == "ente_pubblico")}
    if v["iva_bolletta"] is None:
        v["iva_bolletta"] = 10 if s in CASE else 22
    if v["detrazione_aliquota"] is None:
        dopo = v["anno_spesa"] >= 2027
        v["detrazione_aliquota"] = (36 if dopo else 50) if s == "abitazione_principale" else (30 if dopo else 36) if s in CASE else 0
    for k in ("prezzo", "prezzo_mercato"):
        for f in (2, 3):
            if v[f"{k}_f{f}"] is None:
                v[f"{k}_f{f}"] = v[f"{k}_f1"]
    return v


def gradino(tab, x, riga=1):
    return next((tab[riga][i] for i, lim in enumerate(tab[0]) if lim is not None and x <= lim + 1e-9), None)


def anni_tra(a, b):
    return 0 if not a or not b else int((dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days // 365.25)


# ---------------------------------------------------------------------------------------------- B. consumi
def modo_consumi(v, serie):
    """Automatico: la curva se c'è, altrimenti le bollette, altrimenti il consumo annuo."""
    if v["modo_consumi"] != "automatico":
        return v["modo_consumi"]
    x = serie.get("curva_consumi")
    if x is not None and not np.isnan(np.asarray(x, float)).all():
        return "curva"
    return "mensili_fasce" if any(y is not None for f in (1, 2, 3) for y in v[f"consumi_f{f}"]) else "annuo"


def consumi(v, cal, serie):
    j = PROFILI.index(v["profilo_f"])
    prof = np.array([r[j] or 0 for r in v["profili_orari"]], float)
    kg = np.select([cal.tipo == 1, cal.tipo == 2], [KG[1][j], KG[2][j]], 1.0)
    w = cal.fisiche * prof[cal.ora] * kg
    if v["modo_consumi"] == "annuo":
        chiuso = np.array([bool(x) for x in v["mesi_chiusi"]])[cal.mese]
        w = w * np.where(chiuso, v["consumo_base_chiusura"] / 100, 1)
        return v["consumo_annuo"] * w / w.sum(), np.full(ORE, 3)
    B = np.array([[np.nan if x is None else x for x in v[f"consumi_f{f}"]] for f in (1, 2, 3)], float).T.ravel()      # [mese*3+fascia]
    somma = lambda x: np.bincount(cal.mf, x, 36)       # noqa: E731
    if v["modo_consumi"] == "mensili_fasce":
        ore = somma(cal.fisiche)
        for f in range(3):
            k = np.arange(f, 36, 3)
            ok = ~np.isnan(B[k])
            media = B[k][ok].sum() / ore[k][ok].sum()
            B[k] = np.where(ok, np.nan_to_num(B[k]), media * ore[k])
        ws = somma(w)
        return (B[cal.mf] * w / np.where(ws > 0, ws, 1)[cal.mf]), np.full(ORE, 1)
    x = np.asarray(serie["curva_consumi"], float)
    ok = ~np.isnan(x)
    manca = ~ok & (cal.fisiche > 0)
    c, orig = np.where(ok, np.nan_to_num(x), 0.0), np.where(manca, 2, 0)
    wm, mis = somma(np.where(manca, w, 0)), somma(c)
    buone = ok & (cal.fisiche > 0)
    for h in np.flatnonzero(manca):
        k = cal.mf[h]
        if v["metodo_ore_mancanti"] != "media_misurata" and B[k] >= mis[k] and wm[k] > 0:
            c[h], orig[h] = (B[k] - mis[k]) * w[h] / wm[k], 1
            continue
        ora = buone & (cal.ora == cal.ora[h])
        for sel in (ora & (cal.mf == k), ora & (cal.mese == cal.mese[h]), ora, buone):
            if sel.any():
                c[h] = x[sel].mean()
                break
    return c, orig


def quote_quarti(v, serie):
    """Quota di ogni quarto d'ora nel consumo dell'ora [8760 × 4]: dalla curva quartoraria, altrimenti un quarto ciascuno."""
    z = np.full((ORE, 4), .25)
    if v["modo_consumi"] == "curva" and serie.get("curva_quarto_1") is not None:
        q = np.nan_to_num(np.array([serie[f"curva_quarto_{j}"] for j in (1, 2, 3, 4)], float).T)
        t = q.sum(1)
        z = np.where(t[:, None] > 0, q / np.where(t > 0, t, 1)[:, None], z)
    return z


def carichi(v, cal, p, serie):
    """→ consumi, consumi prima degli spostamenti, origine."""
    c, orig = consumi(v, cal, serie)
    c = c * v["fattore_consumi"]
    if v["pdc_fabbisogno"] > 0:
        inverno = (cal.mese <= 3) | (cal.mese >= 9)
        u = cal.fisiche * np.where(inverno, pos(v["pdc_t_base"] - p["ta"]), 0) / np.maximum(0.3, 1 + v["pdc_cop_pendenza"] / 100 * (p["ta"] - 7))
        c = c + v["pdc_fabbisogno"] / v["pdc_scop"] * u / u.sum()
    cq, s = c, v["quota_spostabile"] / 100
    if s > 0:
        P, C = p["P"].reshape(365, 24), c.reshape(365, 24)
        buio = P == 0
        U = (s * C * buio).sum(1, keepdims=True)
        e = np.where(buio, 0, np.minimum(pos(P - C), np.inf if v["potenza_spostabile"] is None else v["potenza_spostabile"]))
        S = e.sum(1, keepdims=True)
        X = np.minimum(U, S)
        c = np.where(buio, C * (1 - s * X / np.where(U > 0, U, 1)), C + e * X / np.where(S > 0, S, 1)).ravel()
    return c, cq, orig


# ---------------------------------------------------------------------------------------------- C. bilancio
def bilancio(v, cal, Q, Tinv, Pinv, pac, C, z, B=0.0, Pb=None, scaldacqua=True, membri=None):
    lim = np.inf if v["limite_immissione"] is None else v["limite_immissione"]
    pi = v["potenza_impegnata"]
    dc = v["accoppiamento"] == "dc" and B > 0
    eta, Pb = np.sqrt(v["rendimento_batteria"] / 100), 0.5 * B if Pb is None else Pb
    Emin = B * max(v["soc_minimo"], v["riserva_emergenza"]) / 100
    picchi = v["taglio_picchi"] == "si" and pi is not None and B > 0
    Eo = Emin + (B - Emin) / 2 if picchi else Emin
    acs = v["acs_giorno"] if scaldacqua and v["diverter"] != "no" else 0
    cop = 1 if v["diverter"] == "resistenza" else v["diverter_cop"]
    P, cq = Q.sum(1), C[:, None] * z
    eq = pos(Q - cq)
    e1 = eq.sum(1)
    D = P - e1
    N, elim = pos(C - D), pos(eq - lim / 4).sum(1)
    npk, epk = 4 * pos((cq - Q).max(1)), 4 * eq.max(1)
    q, car, cart, sca, soc = (np.zeros(ORE) for _ in range(5))
    E, cal_g = max(Emin, B * v["soc_iniziale"] / 100), 0.0
    for h in range(ORE):
        if h % 24 == 0:
            cal_g = 0.0
        s0, n = e1[h], N[h]
        if acs > 0:
            q[h] = min(s0, v["diverter_kw"], max(0, acs - cal_g) / cop)
            cal_g += q[h] * cop
        if B > 0:
            td = Tinv[h] if dc else 0.0
            liml = np.inf if not dc else 0.0 if td > 0 else max(0, pac - Pinv[h])
            car[h] = min(s0 - q[h] + td, Pb, max(0, B - E) / eta)
            cart[h] = min(td, car[h])
            sca[h] = min(n, Pb, liml, max(0, E - Eo) * eta)
            if picchi and npk[h] > pi:
                sca[h] = max(sca[h], min(npk[h] - pi, n, Pb, liml, max(0, E - Emin) * eta))
            E += car[h] * eta - sca[h] / eta
        soc[h] = E
    ecc = e1 - q - (car - cart)
    I = ecc - np.minimum(ecc, pos(elim - q - (car - cart)))
    R = N - sca
    rpk = pos(npk - sca)
    Ic = np.minimum(I, np.nan_to_num(np.asarray(membri, float))) if membri is not None else I * v["quota_condivisa"] / 100
    mf = lambda x: np.bincount(cal.mf, x, 36)       # noqa: E731
    return {"P": P, "C": C + q, "D": D, "q": q, "sca": sca, "car": car, "carT": cart, "I": I, "R": R, "Tlim": ecc - I, "Tinv": Tinv - cart, "soc": soc, "Ic": Ic, "A": D + q + sca, "B": B,
            "cicli": sca.sum() / eta / (B - Emin) if B > Emin else 0.0, "e": {"P": P.sum(), "C": (C + q).sum(), "I": I.sum(), "R": R.sum(), "A": (D + q + sca).sum(), "car": car.sum(),
            "maxC": (4 * C * z.max(1) + q).max(), "maxR": rpk.max(), "maxI": np.minimum(lim, pos(epk - q - (car - cart))).max(), "Ad": mf(D + q), "As": mf(sca), "Im": mf(I), "Ic": mf(Ic), "Rm": mf(R)}, "eta": eta}


# ---------------------------------------------------------------------------------------------- F. obbligo
def potenza_minima(v):
    if v["potenza_minima"] is not None:
        return v["potenza_minima"]
    if v["obbligo_attivo"] != "si" or v["superficie_pianta"] is None:
        return None
    d, t = v["data_titolo"] or "9999", v["tipo_intervento"]
    nuova, demo = t == "nuova_costruzione", t == "demolizione_ricostruzione"
    if d >= "2026-08-03":
        k = .05 if nuova or demo else .025
    elif d >= "2022-06-13":
        k = .05 if nuova else .025 if demo else 0
    else:
        k = 0 if not (nuova or demo) else next((1 / n for g, n in (("2017-01-01", 50), ("2014-01-01", 65), ("2012-05-31", 80)) if d >= g), 0)
    return max(k, v["k_locale"] or 0) * v["superficie_pianta"] * (1.1 if v["x"]["pubblico"] else 1)


# ---------------------------------------------------------------------------------------------- D, E. economia
def tir(fl):
    from scipy.optimize import brentq
    if fl[0] >= 0 or sum(fl) <= 0:
        return None
    van = lambda r: sum(x / (1 + r) ** n for n, x in enumerate(fl))       # noqa: E731
    b = 0.05
    while van(b) > 0:
        b *= 2
        if b > 1000:
            return None
    return 100 * brentq(van, 0, b, xtol=1e-15, rtol=1e-14, maxiter=500)


def rientro(fl):
    U = np.cumsum(fl)
    if U[-1] < 0:
        return None
    neg = np.flatnonzero(U < 0)
    return 0 if len(neg) == 0 else float(neg[-1] - U[neg[-1]] / fl[neg[-1] + 1])


def economia(v, e, cicli, kwp, pac, B, extra=0.0, tasso=None, crescita=None, terzo=None, **k):
    kp, ke, kc, ka, ki = (k.get(n, 1) for n in ("prezzo", "energia", "costo", "annui", "immessa"))
    x, sc, vita = v["x"], v["scenario"], round(v["vita"])
    infl, gi = v["inflazione"] / 100, v["crescita_prezzo_immessa"] / 100
    r, gp = (v["tasso_sconto"] if tasso is None else tasso) / 100, (v["crescita_prezzo"] if crescita is None else crescita) / 100
    rn = (1 + r) * (1 + infl) - 1
    iva = lambda a: 1 if x["detraibile"] or terzo is not None else 1 + a / 100       # noqa: E731
    ivab = 1 if x["detraibile"] else 1 + v["iva_bolletta"] / 100
    p = np.array([v[f"prezzo_f{f}"] for f in (1, 2, 3)], float) * ivab * kp - (v["oneri_autoconsumo"] * v["quota_oneri_autoconsumo"] / 100 + v["accisa_autoconsumo"]) * ivab
    pf = lambda a: a.reshape(12, 3).sum(0)       # noqa: E731
    rdd, rds = ke * pf(e["Ad"]) @ p, ke * pf(e["As"]) @ p
    rpot = max(0, e["maxC"] - e["maxR"]) * v["quota_potenza"] * ivab if v["taglio_picchi"] == "si" else 0
    P1, Ad, As, I1, car = (ke * y for y in (e["P"], e["Ad"].sum(), e["As"].sum(), e["I"], e["car"]))

    def prezzi(tab, unico):
        m = np.array([[np.nan if y is None else y for y in r_] for r_ in v[tab]], float).T.ravel()
        return np.where(np.isnan(m), np.nan if v[unico] is None else v[unico], m)
    pz, pun = prezzi("prezzi_zonali_mf", "prezzo_zonale"), prezzi("pun_mf", "pun")
    manca = bool((np.isnan(pz) & (e["Im"] > 1e-6)).any())
    pz1 = 0 if manca else (0 if np.isnan(pz).any() else pz.mean()) if e["I"] < 1e-3 else np.nansum(np.nan_to_num(pz) * e["Im"]) / e["I"]
    P0 = potenza_minima(v) or 0
    fn = max(0, kwp - P0) / kwp if P0 > 0 and v["tipo_intervento"] in ("nuova_costruzione", "demolizione_ricostruzione") else 1
    qc = min(v["contributo"], 40) / 40
    zona = v["zona_incentivi"] or "sud"
    inc1 = val1 = 0.0
    if sc == "cer":
        tb, tt = (gradino(v["tab_tip"], kwp, i) if v[n] is None else v[n] for i, n in ((1, "tip_base"), (2, "tip_tetto")))
        mz = {"sud": 0, "centro": 4, "nord": 10}[zona] if v["tip_zona"] is None else v["tip_zona"]
        if kwp <= 1000 and tb is not None:
            var = np.nan_to_num(pos(v["tip_soglia"] - pz), nan=0.0)
            t = (np.minimum(tt, tb + var) + mz) * (1 - .5 * qc * (1 - v["quota_enti_esenti"] / 100)) * fn
            inc1 = (e["Ic"] * t).sum() / 1000 * v["quota_produttore"] / 100
        va = np.full(36, float(v["valorizzazione"]))
        if v["configurazione"] == "gruppo":
            pe = (2.6 if kwp <= 100 else 1.2) if v["perdite_evitate"] is None else v["perdite_evitate"]
            va = va + v["valorizzazione_gruppo"] + np.nan_to_num(pz) * pe / 100
        val1 = (e["Ic"] * va).sum() / 1000 * v["quota_produttore"] / 100
    ntip = max(0, v["durata_tip"] - anni_tra(v["data_esercizio"], v["data_adesione"]))
    soglia = min(v["pmg_soglia"], 100) if sc == "cer" else v["pmg_soglia"]
    crid = v["rid_corrispettivo"] if v["rid_corrispettivo"] is not None else 0 if kwp <= 3 else min(10000, .7 * min(kwp, 20) + .65 * min(max(0, kwp - 20), 180) + .6 * max(0, kwp - 200))
    ccer, cssp = (0 if kwp <= 3 else b if kwp <= 20 else b + kwp - 20 for b in (15, 30))
    nssp = max(0, 15 - anni_tra(v["ssp_prima_firma"], v["data_esercizio"])) if sc == "ssp" and v["ssp_prima_firma"] else 0
    cusf = v["cusf"]
    if cusf is None:
        j = v["tab_cusf"][0].index(v["ssp_utenza"])
        reti, oneri = v["tab_cusf"][1][j], v["tab_cusf"][2][j]
        cusf = reti + (oneri if kwp <= 20 else 0 if kwp > 200 or v["ssp_incentivi"] == "si" else min(oneri, max(0, v["ssp_limite"] - reti)))
    tx = (v["tab_ferx"][1][v["tab_ferx"][0].index(zona)] if v["ferx_prezzo"] is None else v["ferx_prezzo"]) + (27 if v["ferx_amianto"] == "si" else 0)

    # E2
    ni = max(1, v["n_impianti"])
    tab = v["tab_costo_terra"] if v["posa"] == "terra" else v["tab_costo_copertura"]
    ck = v["costo_kwp"] if v["costo_kwp"] is not None else gradino(tab, kwp / ni) or [y for y in tab[1] if y is not None][-1]
    cb = v["costo_batteria"] if v["costo_batteria"] is not None else 650 if B <= 20 else 350
    cfv = kc * (kwp * ck + ni * v["costo_fisso"] + sum(v["costo_" + n] for n in ("connessione", "quadri", "sicurezza_tetto", "strutture", "amianto")) - v["costo_evitato_tetto"]
                + v["costo_copertura_m2"] * kwp * 1000 / v["potenza_modulo"] * v["lato_lungo"] * v["lato_corto"] / 1e6 + (v["costo_diverter"] if v["diverter"] != "no" else 0) + extra)
    cbat = kc * B * cb
    contr = 1 - v["contributo"] / 100
    I0 = (cfv * iva(v["iva_impianto"]) + cbat * iva(v["iva_batteria"])) * contr
    fissi = v["costi_fissi"] if v["costi_fissi"] is not None else 20 if kwp <= 20 else 1000
    annui = ka * iva(v["iva_servizi"]) * (v["om_kwp"] * kwp + v["assicurazione"] / 100 * (cfv + cbat) + fissi + v["pulizia"] + v["accantonamento_guasti"] * kwp + (v["costi_cer"] if sc == "cer" else 0))
    nb = max(1, int(min(v["anni_batteria"], v["cicli_garantiti"] / cicli) if cicli > 0 else v["anni_batteria"]))
    kb = int((vita - nb / 4) // nb)
    ai = v["anno_inverter"]
    kin = int((vita - ai / 4) // ai) if ai else 0

    n = np.arange(1, vita + 1)
    fp = np.where(n == 1, 1, (1 - v["degrado_1"] / 100) * (1 - v["degrado"] / 100) ** (n - 2.0))
    fb = (1 - v["degrado_batteria"] / 100) ** (n - 1 - nb * np.minimum((n - 1) // nb, kb))
    ii, ip, ie = (1 + infl) ** (n - 1), ((1 + infl) * (1 + gp)) ** (n - 1), ((1 + infl) * (1 + gi)) ** (n - 1)
    Pn, An, In = P1 * fp, Ad * fp + As * fb, pos(I1 * fp + car * (fp - fb))
    Rn, En, qi = pos(e["C"] - An), In / 1000, In / I1 if I1 > 0 else 0 * n
    risp = (rdd * fp + rds * fb + rpot) * ip
    if terzo is not None:
        risp = terzo * ip * An / e["A"]
    pmg = v["pmg"] * ii if kwp <= soglia else 0 * ii
    rid = np.where(In > 1e-3, (pmg * np.minimum(En, 1500) if manca else np.maximum(En * pz1 * ie, np.where(pmg > 0, pmg * np.minimum(En, 1500) + pz1 * ie * pos(En - 1500), 0))) - crid, 0)
    vend = rid
    if sc == "mercato":
        vend = ke * (pf(e["Im"]) @ np.array([v[f"prezzo_mercato_f{f}"] for f in (1, 2, 3)], float)) * qi * ie
    elif sc == "ferx" and kwp <= 1000:
        vend = np.where(n <= 20, En * fn * tx * (1 - .35 * qc) + En * (1 - fn) * pz1 * ie, rid)
    elif sc == "ssp" and nssp > 0:
        oe, cei = (e["Rm"] * np.nan_to_num(pun)).sum() / 1000 * Rn / e["R"] * ip, En * pz1 * ie
        vend = np.where(n <= nssp, np.minimum(oe, cei) + cusf * np.minimum(In, Rn) / 1000 + (pos(cei - oe) if v["ssp_liquida"] == "si" else 0) - cssp, rid)
    vend = vend * ki
    inc, val = np.where(n <= ntip, inc1 * ke * qi, 0), val1 * ke * qi * ii
    cost = annui * ii + (ccer * ka if sc == "cer" else 0)
    sost = np.zeros(vita)
    if ai:
        sost += np.where((n % ai == 0) & (n / ai <= kin), (v["costo_inverter"] * pac + v["quota_revisione"] / 100 * cfv) * iva(v["iva_servizi"]) * ii, 0)
    if B > 0:
        sost += np.where((n % nb == 0) & (n / nb <= kb), cbat * v["costo_sostituzione_batteria"] / 100 * iva(v["iva_batteria"]) * ii, 0)
    fine = np.where(n == vita, v["valore_residuo"] / 100 * cfv - v["costo_smaltimento"] * kwp * ii, 0)
    nr = round(v["detrazione_rate"])
    rata_d = 0 if terzo is not None else min(v["detrazione_aliquota"] / 100 * min(I0, v["detrazione_tetto"] * v["unita_immobiliari"]) / nr, np.inf if v["irpef_capiente"] is None else v["irpef_capiente"])
    detr = np.where(n <= nr, rata_d, 0.0)
    altro = np.where(n <= v["altro_beneficio_anni"], v["altro_beneficio"], 0.0) if terzo is None else 0 * ii
    affitto = v["affitto_tetto"] * ii if terzo is not None else 0 * ii
    tasse = x["imposte"] or terzo is not None
    qa = pos(np.minimum(v["ammortamento"] / 100, 1 - v["ammortamento"] / 100 * (n - 1)))
    iper = 0.0
    if tasse and terzo is None and v["iper"] == "si":
        bfv = min(cfv, kwp * (gradino(v["tab_iper_c" if v["iper_modulo"] == "c" else "tab_iper_b"], kwp) or 0))
        X = (bfv + min(cbat, bfv * (gradino(v["tab_iper_alfa"], kwp) or 0))) * contr
        a = v["iper_aliquote"]
        iper = a[0] / 100 * min(X, 2.5e6) + a[1] / 100 * min(max(0, X - 2.5e6), 7.5e6) + a[2] / 100 * min(max(0, X - 1e7), 1e7)
    de, i, nd = 0 if terzo is not None else I0 * v["quota_debito"] / 100, (v["tasso_debito"] or 0) / 100, round(v["durata_debito"])
    rata, inter, res = np.zeros(vita), np.zeros(vita), de
    if de > 0:
        quota = de * i / (1 - (1 + i) ** -nd) if i > 0 else de / nd
        for a_ in range(min(nd, vita)):
            inter[a_], rata[a_] = res * i, quota
            res -= quota - inter[a_]
    base = risp + vend + val + altro + (inc if x["tip_tassata"] or terzo is not None else 0) - cost - sost + fine - affitto - I0 * qa
    imposte = (v["irap"] / 100 * base + v["ires"] / 100 * (base - inter - iper * qa)) if tasse else 0 * base
    fo = risp + vend + inc + val + detr + altro - cost - sost + fine - affitto - imposte
    F = np.concatenate([[-I0 + de], fo - rata])
    d = (1 + rn) ** np.arange(vita + 1.0)
    att = F / d
    t = tir(list(F))
    van, D, N = att.sum(), (1 + rn) ** (vita - np.arange(vita + 1.0)), np.arange(1, vita + 1)
    ben, cos = ((risp + vend + inc + val + detr + altro) / d[1:]).sum(), I0 + ((cost + sost - fine) / d[1:]).sum()
    su, giu = (F[F > 0] * D[F > 0]).sum(), -(F[F < 0] / d[F < 0]).sum()
    altri = {"tir_progetto": tir([-I0, *fo]), "tirm": 100 * ((su / giu) ** (1 / vita) - 1) if su > 0 and giu > 0 else None, "indice_profitto": van / I0 if I0 > 0 else None, "benefici_costi": ben / cos if cos > 0 else None,
             "rendita_annua": van * r / (1 - (1 + r) ** -vita) if r > 0 else van / vita, "roi": 100 * F.sum() / I0 if I0 > 0 else None, "llcr": (fo * (N <= nd) / (1 + i) ** N).sum() / de if de > 0 else None}
    return {"investimento": I0, "flussi": F, "van": van, "tir": t, **altri, "tir_reale": None if t is None else 100 * ((1 + t / 100) / (1 + infl) - 1), "pbt": rientro(F), "pbt_attualizzato": rientro(att),
            "lcoe": (I0 + ((cost + sost - fine) / d[1:]).sum()) / (Pn / d[1:]).sum(), "risparmio_1": risp[0], "ricavi_1": vend[0] + inc[0] + val[0], "costi_1": cost[0] + affitto[0], "rn": rn,
            "dscr_minimo": float((fo[rata > 0] / rata[rata > 0]).min()) if de > 0 else None, "co2_vita": ((An * v["co2_rete"] + In * v["co2_immessa"]) / 1e6).sum(), "cbat": cbat, "ck": ck}


def terzo_investitore(v, e, cicli, kwp, pac, B, extra=0.0):
    A = (e["Ad"] + e["As"]).reshape(12, 3).sum(0)
    p = np.array([v[f"prezzo_f{f}"] for f in (1, 2, 3)], float)
    q = min(1, v["ppa_quota_max"] / 100 * e["C"] / e["A"])
    iv = 1 if v["x"]["detraibile"] else 1 + v["iva_bolletta"] / 100
    out = []
    for j, sc in enumerate(("ppa_sconto", "ppa_sconto_2", "ppa_sconto_3")):
        s = p * (1 - v[sc] / 100)
        pp = (np.full(3, v["ppa_prezzo"]) if v["ppa_modo"] == "prezzo" else s) if j == 0 else np.array([s[f] if v["ppa_prezzi_ipotesi"][f][j - 1] is None else v["ppa_prezzi_ipotesi"][f][j - 1] for f in range(3)])
        r = economia(v, e, cicli, kwp, pac, B, extra, terzo=q * A @ pp)
        out.append({"risparmio_cliente_1": q * A @ (p - pp) * iv, "van": r["van"], "tir": r["tir"], "pbt": r["pbt"]})
    return out


# ---------------------------------------------------------------------------------------------- tutto insieme
def confronto_inverter(v, cal, rif, Cq, z, membri):
    """Rapporti DC/AC, solo fotovoltaico, consumi prima degli spostamenti; parte dall'inverter di riferimento."""
    out = []
    for q in (x for x in v["dc_ac_confronto"] if x is not None):
        pa = rif["kwp"] / q
        Q, inv, taglio = verso_rete(rif["Pu"], rif["k"], pa, rif["k0"], v["perdita_distacchi"])
        bb = bilancio(v, cal, Q, taglio, inv, pa, Cq, z, scaldacqua=False, membri=membri)
        ee = economia(v, bb["e"], 0, rif["kwp"], pa, 0, extra=v["costo_inverter"] * (pa - rif["pac"]))
        out.append({"dc_ac": q, "potenza_ac": pa, "produzione": bb["e"]["P"], "autoconsumo": bb["e"]["A"], "immissione": bb["e"]["I"], "van": ee["van"], "pbt": ee["pbt"], "da_batteria": 0.0, "tagliata": taglio.sum()})
    return out


def calcola(valori: dict, serie: dict, confronti: bool = True) -> dict:
    v = completi(valori)
    cal = Calendario(v["anno"], v["ora_legale"] == "si", [f for f in v["festivi"] if f], None if v["festivo_4_ottobre"] is None else v["festivo_4_ottobre"] == "si")
    v["modo_consumi"], mem = modo_consumi(v, serie), serie.get("curva_membri")
    p = rif = produzione(v, cal, serie["irradianza"], serie.get("irradianza_diffusa"), serie.get("temperatura"))
    C, Cq, orig = carichi(v, cal, p, serie)
    z = quote_quarti(v, serie)
    dcac = None
    if v["scelta_inverter"] == "ottimizzata":
        dcac = confronto_inverter(v, cal, rif, Cq, z, mem)
        p = produzione(v, cal, serie["irradianza"], serie.get("irradianza_diffusa"), serie.get("temperatura"), max(dcac, key=lambda y: y["van"])["potenza_ac"])
        C = carichi(v, cal, p, serie)[0]
    B, kwp, pac = v["capacita"] or 0, p["kwp"], p["pac"]
    X0 = v["costo_inverter"] * (pac - rif["pac"])
    kw = {"membri": mem}
    b = bilancio(v, cal, p["Q"], p["Tinv"], p["Pinv"], pac, C, z, B, v["potenza_batteria"], **kw)
    eco = economia(v, b["e"], b["cicli"], kwp, pac, B, X0)
    mesi = lambda x: np.bincount(cal.mese, x, 12)       # noqa: E731
    r = {"v": v, "cal": cal, "p": p, "b": b, "origine": orig, "economia": eco, "mesi": {n: mesi(b[k]) for n, k in (("produzione", "P"), ("consumo", "C"), ("autoconsumo", "A"), ("da_batteria", "sca"),
         ("immissione", "I"), ("prelievo", "R"), ("condivisa", "Ic"))}, "resa": b["e"]["P"] / kwp, "pr": b["e"]["P"] / sum(c[0] * c[1] for c in p["campi"]), "potenza_minima": potenza_minima(v),
         "terzo": terzo_investitore(v, b["e"], b["cicli"], kwp, pac, B, X0) if v["terzo"] == "si" else None}
    r["mesi"]["tagliata"] = mesi(b["Tinv"] + b["Tlim"])
    if not confronti:
        return r
    solo = {"scaldacqua": False, "membri": mem}
    sommario = lambda bb, ee: {"produzione": bb["e"]["P"], "autoconsumo": bb["e"]["A"], "immissione": bb["e"]["I"], "van": ee["van"], "pbt": ee["pbt"], "da_batteria": bb["sca"].sum()}       # noqa: E731
    r["taglie"], r["dc_ac"], r["capacita"] = [], dcac or confronto_inverter(v, cal, rif, Cq, z, mem), []
    for t in (x for x in v["taglie"] if x is not None):
        k = t / 100
        bb = bilancio(v, cal, p["Q"] * k, p["Tinv"] * k, p["Pinv"], pac * k, C, z, **solo)
        r["taglie"].append(sommario(bb, economia(v, bb["e"], 0, kwp * k, pac * k, 0, X0 * k)))
    for c in (x for x in v["capacita_confronto"] if x is not None):
        bb = bilancio(v, cal, p["Q"], p["Tinv"], p["Pinv"], pac, C, z, c * kwp, **kw)
        r["capacita"].append(sommario(bb, economia(v, bb["e"], bb["cicli"], kwp, pac, c * kwp, X0)))
    b0 = bilancio(v, cal, p["Q"], p["Tinv"], p["Pinv"], pac, C, z, **kw)
    g = lambda x: np.median(x.reshape(365, 24).sum(1))       # noqa: E731
    r["suggerita"] = min(g(b0["I"] + b0["Tlim"]), g(np.where(p["P"] == 0, b0["R"], 0))) / b0["eta"]
    if B > 0:
        d = eco["flussi"] - economia(v, b0["e"], 0, kwp, pac, 0, X0)["flussi"]
        r["batteria"] = {"van": (d / (1 + eco["rn"]) ** np.arange(len(d))).sum(), "tir": tir(list(d)), "pbt": rientro(d)}
    f = lambda **k: economia(v, b["e"], b["cicli"], kwp, pac, B, X0, **k)["van"]       # noqa: E731
    r["sensibilita"] = [(f(**{n: 1 - d}), f(**{n: 1 + d})) for n, d in (("prezzo", .2), ("energia", .1), ("costo", .2), ("annui", .2), ("immessa", .2))]
    r["sensibilita"].append((f(tasso=v["tasso_sconto"] - 1), f(tasso=v["tasso_sconto"] + 1)))
    r["scenari"] = [f(tasso=a, crescita=c) for a, c in [(v["tasso_sconto"], v["crescita_prezzo"]), *zip(v["scenari_tasso_sconto"], v["scenari_crescita_prezzo"])]]
    return r
