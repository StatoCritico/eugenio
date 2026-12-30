"""Batterie ad acqua di un'UTA, fredda e calda: gemello Python di fase5-sito/sito/batterie_aria.js (30/12/2026).

Stesse chiavi dei dizionari del modulo JavaScript, metodo e fonti scritti lì in testa. In breve: ε-NTU e LMTD per la batteria
asciutta; differenza media logaritmica di entalpia fra l'aria e l'aria satura alla temperatura dell'acqua (Threlkeld;
Braun 1988) per quella bagnata; UA che cambia con le portate e le temperature come in Wetter 1999 (LBNL-42355) ed
EnergyPlus; proprietà dell'acqua glicolata da polinomi ricavati da CoolProp 8.2 (dati ASHRAE, % in volume).
Unità: °C, kg/kg, kg/s di aria secca, kW (positivi: resa), l/h di acqua, UA kW/K, Pa. None = non calcolabile.
"""
from __future__ import annotations

import math

from . import psicro as P

QUOTA_ARIA, ESP_ARIA, ESP_ACQUA, KT_ARIA, KT_ACQUA = 2 / 3, 0.8, 0.85, 0.004769, 0.014
V_MAX_BAGNATA, V_MAX_ASCIUTTA, R0 = 2.5, 3.5, 2501.0

H2O = {"rho": [1000.35, 0.0467088, -0.00742155, 4.08066e-05, -1.28786e-07],
       "cp": [4.21353, -0.00272488, 6.83152e-05, -6.89281e-07, 2.79957e-09]}
GLICOLI = {
    "etilenico": {"rho": [1001.0, 1.8192, -0.0043233, -0.19467, -0.0024295, -0.0025923, -5.4611e-06, -9.3605e-08],
                  "cp": [4.097, -0.015571, -4.6494e-05, 0.0011761, -1.1395e-08, 5.7194e-05, -7.1e-08, -4.0308e-10],
                  "gelo": [-0.32309, -0.0043252, -7.9866e-05]},
    "propilenico": {"rho": [1000.7, 1.3962, -0.0070775, -0.17061, -0.0025012, -0.0063291, 1.8362e-05, -1.1926e-06],
                    "cp": [4.131, -0.0078802, -0.00011354, 0.0010366, 1.2706e-08, 5.7168e-05, -1.6931e-08, -1.252e-09],
                    "gelo": [-0.35274, 0.0027707, -0.00018421]},
}


def _fin(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _pos(v) -> bool:
    return _fin(v) and v > 0


def _poli(k, t):
    s = 0.0
    for v in reversed(k):
        s = s * t + v
    return s


def _miscela(k, c, t):
    return k[0] + k[1] * c + k[2] * c * c + k[3] * t + k[4] * t * t + k[5] * c * t + k[6] * c * c * t + k[7] * c * t * t


def acqua(tm, fluido=None) -> dict:
    f = fluido or {}
    g = GLICOLI.get(f.get("glicole"))
    c = max(0.0, min(60.0, float(f.get("percento") or 0))) if g else 0.0
    tw = max(0.0, min(100.0, tm))
    pura = {"rho": _poli(H2O["rho"], tw), "cp": _poli(H2O["cp"], tw), "tGelo": 0.0}
    if not c > 0:
        return pura
    ck = max(10.0, c)
    t_gelo = g["gelo"][0] * ck + g["gelo"][1] * ck * ck + g["gelo"][2] * ck * ck * ck
    t, q = max(t_gelo, min(100.0, tm)), min(1.0, c / 10)
    return {"rho": pura["rho"] + q * (_miscela(g["rho"], ck, t) - pura["rho"]),
            "cp": pura["cp"] + q * (_miscela(g["cp"], ck, t) - pura["cp"]), "tGelo": q * t_gelo}


def litri_ora(C, w):
    return C / w["cp"] / w["rho"] * 3.6e6


def capacita(lh, w):
    return lh * w["rho"] * w["cp"] / 3.6e6


def media_log(a, b):
    if not a > 0 or not b > 0:
        return None
    return (a + b) / 2 if abs(a - b) < 1e-6 * max(a, b) else (a - b) / math.log(a / b)


def lmtd(t_in, t_out, w_in, w_out, verso="controcorrente"):
    s = 1 if t_in + t_out >= w_in + w_out else -1
    if verso == "equicorrente":
        return media_log(s * (t_in - w_in), s * (t_out - w_out))
    return media_log(s * (t_in - w_out), s * (t_out - w_in))


def efficacia(ntu, r, verso="controcorrente"):
    if not ntu > 0:
        return 0.0
    if verso == "equicorrente":
        return (1 - math.exp(-ntu * (1 + r))) / (1 + r)
    if verso == "incrociato":
        inv = r > 1
        n, c = (ntu * r, 1 / r) if inv else (ntu, r)
        e = 1 - math.exp(-n) if c < 1e-9 else 1 - math.exp(n ** 0.22 / c * (math.exp(-c * n ** 0.78) - 1))
        return e / r if inv else e
    if abs(1 - r) < 1e-9:
        return ntu / (1 + ntu)
    if -ntu * (1 - r) > 700:           # limite: l'esponenziale diventerebbe infinito
        return 1 / r
    k = math.exp(-ntu * (1 - r))
    return (1 - k) / (1 - r * k)


def ntu_da(eps, r, verso="controcorrente"):
    if not eps > 0 or not efficacia(1e3, r, verso) > eps:
        return None
    lo, hi = 0.0, 1e3
    for _ in range(100):
        m = (lo + hi) / 2
        if efficacia(m, r, verso) < eps:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def h_sat(t, p):
    return P.entalpia(t, P.x_sat(t, p))


def cs_medio(a, b, p):
    if abs(b - a) > 0.01:
        return (h_sat(b, p) - h_sat(a, p)) / (b - a)
    return (h_sat(a + 0.05, p) - h_sat(a - 0.05, p)) / 0.1


def adp_di(t1, x1, t2, x2, p):
    """ADP: primo incontro con la saturazione della retta T–x oltre l'uscita, cercato a passi finché x è positiva; None se non c'è."""
    dt, dx = t2 - t1, x2 - x1

    def f(s):
        return x1 + s * dx - P.x_sat(t1 + s * dt, p)
    if not dt < 0 or not dx < 0 or f(1) >= 0:
        return None
    fine, n, lo, hi = min(-x1 / dx, (-60 - t1) / dt), 400, 1.0, None
    for i in range(1, n + 1):
        s = 1 + (fine - 1) * i / n
        if f(s) >= 0:
            hi = s
            break
        lo = s
    if hi is None:
        return None
    for _ in range(60):
        m = (lo + hi) / 2
        if f(m) < 0:
            lo = m
        else:
            hi = m
    s = (lo + hi) / 2
    return {"t": t1 + s * dt, "x": x1 + s * dx}


def _n1(v):
    return P.fisso(v, 1)


def _quota(v):
    return max(0.05, min(0.95, v)) if _fin(v) else QUOTA_ARIA


def _velocita(o, p, avvisi, bagnata):
    if not _pos(o.get("superficieFrontale")):
        return None
    v = o["m"] * P.volume(o["ingresso"]["t"], o["ingresso"]["x"], p) / o["superficieFrontale"]
    if bagnata and v > V_MAX_BAGNATA:
        avvisi.append(f"Velocità frontale {_n1(v)} m/s con batteria che condensa: oltre circa 2,5 m/s le gocce vengono trascinate. Serve un separatore di gocce o una batteria più grande.")
    elif not bagnata and v > V_MAX_ASCIUTTA:
        avvisi.append(f"Velocità frontale {_n1(v)} m/s: alta anche per una batteria asciutta (perdite di carico).")
    return v


def _gelo(o, w, avvisi):
    if o["wIn"] <= w["tGelo"]:
        avvisi.append(f"Acqua a {_n1(o['wIn'])} °C: è alla temperatura di congelamento del fluido ({_n1(w['tGelo'])} °C) o sotto.")
    elif o["wIn"] < w["tGelo"] + 3:
        avvisi.append(f"Acqua a {_n1(o['wIn'])} °C, a meno di 3 K dal congelamento del fluido ({_n1(w['tGelo'])} °C): rischio di gelo.")
    if o["ingresso"]["t"] < w["tGelo"] + 2:
        avvisi.append(f"Aria in ingresso a {_n1(o['ingresso']['t'])} °C e fluido che gela a {_n1(w['tGelo'])} °C: se l'acqua si ferma la batteria può gelare. Servono antigelo, preriscaldamento o glicole.")


def _incrocio(t1, t2, w1, w2):
    return f"Le temperature di aria e acqua si incrociano (aria {_n1(t1)} → {_n1(t2)} °C, acqua {_n1(w1)} → {_n1(w2)} °C): la batteria non può funzionare così."


def fredda(o: dict) -> dict:
    p, a, b, m = o.get("p") or 101325.0, o["ingresso"], o["uscita"], o["m"]
    w_in, w_out, avvisi, q = o["wIn"], o["wOut"], [], _quota(o.get("quotaAria"))
    h1, h2, cpm = P.entalpia(a["t"], a["x"]), P.entalpia(b["t"], b["x"]), P.cp_umido((a["x"] + b["x"]) / 2)
    Qt, Ql, bagnata = m * (h1 - h2), m * (a["x"] - b["x"]) * R0, a["x"] - b["x"] > 1e-6
    w, dw = acqua((w_in + w_out) / 2, o.get("fluido")), w_out - w_in
    portata = litri_ora(Qt / dw, w) if Qt > 0 and dw > 0 else None
    if not dw > 0:
        avvisi.append("L'acqua di una batteria fredda deve uscire più calda di come entra: controlla le temperature.")
    if not Qt > 0:
        avvisi.append("L'aria in uscita ha più entalpia di quella in ingresso: non è un raffreddamento.")
    if b["x"] - a["x"] > 1e-6:
        avvisi.append("L'aria in uscita ha più umidità di quella in ingresso: una batteria fredda non umidifica, controlla gli stati.")
    if b["x"] > P.x_sat(b["t"], p) * 1.0001:
        avvisi.append("Aria in uscita oltre la saturazione: stato non fisico.")
    adp = None
    if bagnata:
        satura = b["x"] >= P.x_sat(b["t"], p) * 0.9999
        adp = {"t": b["t"], "x": b["x"]} if satura else adp_di(a["t"], a["x"], b["t"], b["x"], p)
    t_adp = adp["t"] if adp else None
    bf = (b["t"] - adp["t"]) / (a["t"] - adp["t"]) if adp else None
    if bagnata and not adp:
        avvisi.append("La retta fra ingresso e uscita non incontra la curva di saturazione: con una sola batteria questa trasformazione non si fa. Serve raffreddare di più e poi riscaldare.")
    if adp and w_in >= t_adp:
        avvisi.append(f"Acqua troppo calda per deumidificare: entra a {_n1(w_in)} °C ma la superficie dovrebbe stare in media a {_n1(t_adp)} °C (ADP).")
    elif adp and w_in > t_adp - 1.5:
        avvisi.append(f"Margine stretto per deumidificare: l'acqua entra a {_n1(w_in)} °C e l'ADP è {_n1(t_adp)} °C. Di solito servono almeno 2 K.")
    if adp and t_adp < 0:
        avvisi.append("ADP sotto 0 °C: sulla batteria si forma brina.")
    L = lmtd(a["t"], b["t"], w_in, w_out)
    ok = L is not None and a["t"] > w_out and b["t"] > w_in and Qt > 0 and dw > 0
    if not a["t"] > w_out or not b["t"] > w_in:
        avvisi.append(_incrocio(a["t"], b["t"], w_in, w_out))
    UA = UAh = dhlm = None
    if bagnata:
        dhlm = media_log(h1 - h_sat(w_out, p), h2 - h_sat(w_in, p))
        if ok and dhlm is not None:
            UAh = Qt / dhlm
            UA = UAh * (cpm * q + cs_medio(w_in, w_out, p) * (1 - q))
        elif ok:
            avvisi.append("L'entalpia dell'aria è più bassa di quella dell'aria satura alla temperatura dell'acqua: acqua troppo calda per questa trasformazione.")
    elif ok:
        UA = Qt / L
        ts, tr = w_in + (b["t"] - w_in) * (1 - q), P.t_rugiada(a["x"], p)
        if ts < tr:
            avvisi.append(f"Con acqua a {_n1(w_in)} °C la superficie scende a circa {_n1(ts)} °C, sotto la rugiada dell'aria ({_n1(tr)} °C): si formerà condensa, il calcolo «asciutto» è ottimistico sull'umidità.")
    vel = _velocita(o, p, avvisi, bagnata)
    _gelo(o, w, avvisi)
    return {"Qt": Qt, "Qs": Qt - Ql, "Ql": Ql, "condensa": max(0.0, m * (a["x"] - b["x"]) * 3600), "portataAcqua": portata, "tAdp": t_adp,
            "bf": bf, "lmtd": L, "dhlm": dhlm, "UAh": UAh, "UA": UA, "bagnata": bagnata,
            "metodo": "entalpia" if bagnata else "temperatura", "velocita": vel, "avvisi": avvisi}


def calda(o: dict) -> dict:
    p, a, avvisi, w_in, w_out, t2 = o.get("p") or 101325.0, o["ingresso"], [], o["wIn"], o["wOut"], o["tOut"]
    Qt = o["m"] * P.cp_umido(a["x"]) * (t2 - a["t"])
    w, dw = acqua((w_in + w_out) / 2, o.get("fluido")), w_in - w_out
    if not dw > 0:
        avvisi.append("L'acqua di una batteria calda deve uscire più fredda di come entra: controlla le temperature.")
    if not Qt > 0:
        avvisi.append("L'aria in uscita non è più calda di quella in ingresso: non è un riscaldamento.")
    incrocio = not w_in > t2 or not w_out > a["t"]
    L = None if incrocio else lmtd(a["t"], t2, w_in, w_out)
    if incrocio:
        avvisi.append(_incrocio(a["t"], t2, w_in, w_out))
    ok = L is not None and Qt > 0 and dw > 0
    vel = _velocita(o, p, avvisi, False)
    _gelo(o, w, avvisi)
    return {"Qt": Qt, "portataAcqua": litri_ora(Qt / dw, w) if Qt > 0 and dw > 0 else None, "lmtd": L, "UA": Qt / L if ok else None,
            "velocita": vel, "avvisi": avvisi}


def resa(mod: dict, c: dict):
    """Resa di una batteria tarata (mod) alle condizioni c = {m, t, x, p, wIn, Cw, k}: None se non scambia nel verso giusto."""
    fredda_ = mod["tipo"] == "fredda"
    xa = max(0.5, 1 + KT_ARIA * (c["t"] - mod["t"]))
    xw = max(0.3, 1 + KT_ACQUA * (c["wIn"] - mod["wIn"]) / (1 + KT_ACQUA * mod["wIn"]))
    k = c["k"] if _fin(c.get("k")) else 1.0
    UAe = k * mod["UAe"] * (c["m"] / mod["m"]) ** ESP_ARIA * xa
    UAi = k * mod["UAi"] * (c["Cw"] / mod["Cw"]) ** ESP_ACQUA * xw
    UA, cp, s = 1 / (1 / UAe + 1 / UAi), P.cp_umido(c["x"]), -1 if fredda_ else 1
    Ca = c["m"] * cp
    eps = efficacia(UA / Ca, Ca / c["Cw"], mod["verso"])
    Qd = eps * Ca * s * (c["wIn"] - c["t"])
    if not Qd > 0:
        return None
    asciutta = {"Q": Qd, "t": c["t"] + s * Qd / Ca, "x": c["x"], "wOut": c["wIn"] - s * Qd / c["Cw"], "UA": UA, "eps": eps, "bagnata": False}
    if not fredda_ or not c["x"] > P.x_sat(c["wIn"], c["p"]):
        return asciutta
    h1, hw = P.entalpia(c["t"], c["x"]), h_sat(c["wIn"], c["p"])
    if not h1 > hw:
        return asciutta
    w_out, Q, e = asciutta["wOut"], 0.0, 0.0
    for _ in range(60):
        cs = cs_medio(c["wIn"], w_out, c["p"])
        UAh = 1 / (cp / UAe + cs / UAi)
        e = efficacia(UAh / c["m"], c["m"] * cs / c["Cw"], mod["verso"])
        Q = e * c["m"] * (h1 - hw)
        n = c["wIn"] + Q / c["Cw"]
        fermo = abs(n - w_out) < 1e-9
        w_out = n
        if fermo:
            break
    if not Q > Qd:
        return asciutta
    h2 = h1 - Q / c["m"]
    n_a = (mod.get("ntuAria") or mod["UAe"] / (mod["m"] * cp)) * (UAe / mod["UAe"]) * (mod["m"] / c["m"])
    bf = math.exp(-n_a)
    ts = P.t_sat_da_h(h1 - (h1 - h2) / (1 - bf), c["p"])
    t = max(P.t_sat_da_h(h2, c["p"]), ts + (c["t"] - ts) * bf)
    x = P.x_da_ht(h2, t)
    if x < c["x"]:
        return {"Q": Q, "t": t, "x": x, "wOut": w_out, "UA": UA, "eps": e, "bagnata": True}
    return {"Q": Q, "t": P.t_da_hx(h2, c["x"]), "x": c["x"], "wOut": w_out, "UA": UA, "eps": e, "bagnata": False}


def resa_con_uscita(mod, c, w_out):
    s = -1 if mod["tipo"] == "fredda" else 1
    if not s * (c["wIn"] - w_out) > 0 or not s * (w_out - c["t"]) > 0:
        return None
    lo, hi = math.log(mod["Cw"] * 1e-3), math.log(mod["Cw"] * 1e3)

    def f(v):
        r = resa(mod, {**c, "Cw": math.exp(v)})
        return s * (r["wOut"] - w_out) if r else -1
    if f(hi) < 0 or f(lo) > 0:
        return None
    for _ in range(80):
        m = (lo + hi) / 2
        if f(m) < 0:
            lo = m
        else:
            hi = m
    Cw = math.exp((lo + hi) / 2)
    r = resa(mod, {**c, "Cw": Cw})
    return {**r, "Cw": Cw} if r else None


def verifica(o: dict) -> dict:
    tipo, M = "fredda" if o.get("tipo") == "fredda" else "calda", o["misure"]
    a, w, p, avvisi = M["aria"], M["acqua"], M.get("p") or 101325.0, []
    verso = "incrociato" if M.get("verso") == "incrociato" else "controcorrente"
    q, s, calda_ = _quota(M.get("quotaAria")), -1 if tipo == "fredda" else 1, tipo == "calda"

    def no(motivo):
        return {"ok": False, "motivo": motivo, "avvisi": avvisi, "attuale": None, "nuova": None, "servono": None}
    ha_x2, x1, per_costruzione = _fin(a.get("x2")), a.get("x1"), False
    if not all(_fin(v) for v in (a.get("t1"), x1, a.get("t2"), w.get("wIn"), w.get("wOut"))):
        return no("Mancano temperature dell'aria o dell'acqua.")
    t1, t2, w1, w2 = a["t1"], a["t2"], w["wIn"], w["wOut"]
    if not s * (t2 - t1) > 0:
        return no("L'aria in uscita deve essere più calda di quella in ingresso." if calda_ else "L'aria in uscita deve essere più fredda di quella in ingresso.")
    if not s * (w1 - w2) > 0:
        return no("L'acqua in uscita deve essere più fredda di quella in ingresso." if calda_ else "L'acqua in uscita deve essere più calda di quella in ingresso.")
    if not s * (w1 - t2) > 0 or not s * (w2 - t1) > 0:
        return no("Le temperature di aria e acqua si incrociano: una di quelle misurate non torna.")
    x2 = x1 if calda_ or not ha_x2 else a["x2"]
    if not calda_ and ha_x2 and a["x2"] > x1:
        x2 = x1
        if a["x2"] > x1 * 1.03:
            avvisi.append("L'umidità assoluta misurata in uscita è più alta di quella in ingresso: impossibile in una batteria fredda. Qui si calcola senza condensa; controlla l'igrometro.")
    if _pos(a.get("m")):
        m_aria = a["m"]
    elif _pos(a.get("V")):
        m_aria = a["V"] / 3600 / (P.volume(t1, x1, p) if a.get("rifV") == "ingresso" else P.volume(t2, x2, p))
    else:
        m_aria = None
    fl = acqua((w1 + w2) / 2, M.get("fluido"))
    dw, h1 = abs(w1 - w2), P.entalpia(t1, x1)
    Qacqua = capacita(w["portata"], fl) * dw if _pos(w.get("portata")) else None
    if not calda_ and not ha_x2 and m_aria is not None and Qacqua is not None:
        x = P.x_da_ht(h1 - Qacqua / m_aria, t2)
        if 0 < x < x1:
            x2, per_costruzione = x, True
            avvisi.append("Umidità in uscita ricavata dalla potenza dell'acqua: in questo caso il bilancio aria/acqua torna per costruzione e non è una prova.")
    elif not calda_ and not ha_x2:
        avvisi.append("Senza UR in uscita né portata d'acqua non si vede la condensa: la potenza calcolata è solo quella sensibile.")
    dh = P.cp_umido(x1) * (t2 - t1) if calda_ else h1 - P.entalpia(t2, x2)
    if not dh > 0:
        return no("L'aria non cambia entalpia nel verso giusto: controlla temperature e umidità.")
    Qaria = m_aria * dh if m_aria is not None else None
    if Qaria is None and Qacqua is None:
        return no("Serve almeno una portata: quella dell'aria o quella dell'acqua.")
    scarto = (Qaria - Qacqua) / ((Qaria + Qacqua) / 2) * 100 if Qaria is not None and Qacqua is not None else None
    tol = M["tolleranza"] if _fin(M.get("tolleranza")) else 10
    chiude = None if scarto is None or per_costruzione else abs(scarto) <= tol
    if chiude is False:
        avvisi.append(f"Il bilancio non chiude: l'aria dice {_n1(Qaria)} kW, l'acqua {_n1(Qacqua)} kW ({_n1(abs(scarto))} % di differenza, tollerato {_n1(tol)} %). Prima di usare la resa ripeti le misure, a partire dalle portate.")
    if scarto is None:
        avvisi.append("C'è una portata sola: il bilancio aria/acqua non si può controllare.")
    base = "acqua" if Qaria is None else "aria" if Qacqua is None else M["base"] if M.get("base") in ("aria", "acqua") else "media"
    Q = Qacqua if base == "acqua" else Qaria if base == "aria" else (Qaria + Qacqua) / 2
    m, Cw, cp, bagnata = Q / dh, Q / dw, P.cp_umido(x1), not calda_ and x1 - x2 > 1e-6
    ntu_aria = cs = None
    if bagnata:
        hw = h_sat(w1, p)
        cs, eps = cs_medio(w1, w2, p), dh / (h1 - hw) if h1 != hw else math.inf
        ntu = ntu_da(eps, m * cs / Cw, verso) if h1 > hw else None
        if ntu is None:
            return no("Con queste misure l'aria uscirebbe più fredda di quanto l'acqua permette: controlla UR, temperature e portate.")
        UA = ntu * m * (cp * q + cs * (1 - q))
        adp = adp_di(t1, x1, t2, x2, p)
        if adp:
            ntu_aria = -math.log(max(0.01, min(0.9, (t2 - adp["t"]) / (t1 - adp["t"]))))
    else:
        Ca = Q / abs(t2 - t1)
        eps = (t2 - t1) / (w1 - t1)
        ntu = ntu_da(eps, Ca / Cw, verso)
        if ntu is None:
            return no("Con queste misure la batteria renderebbe più del massimo possibile: controlla temperature e portate.")
        UA = ntu * Ca
    mod = {"tipo": tipo, "verso": verso, "a": q, "UAe": UA / q, "UAi": UA / (1 - q), "m": m, "Cw": Cw, "t": t1, "wIn": w1, "ntuAria": ntu_aria}
    area = M["superficieFrontale"] if _pos(M.get("superficieFrontale")) else None

    def vel(mm, t, x):
        return mm * P.volume(t, x, p) / area if area else None
    att = {"Qaria": Qaria, "Qacqua": Qacqua, "Q": Q, "base": base, "scarto": scarto, "chiude": chiude, "m": m, "V": m * P.volume(t2, x2, p) * 3600,
           "portataAcqua": litri_ora(Cw, fl), "eps": eps, "ntu": ntu, "UA": UA, "lmtd": lmtd(t1, t2, w1, w2), "bagnata": bagnata,
           "condensa": m * (x1 - x2) * 3600 if bagnata else 0, "x2": x2, "velocita": vel(m, t1, x1), "cs": cs}
    out = {"ok": True, "avvisi": avvisi, "attuale": att, "nuova": None, "servono": None, "modello": mod}
    N = o.get("nuova")
    if not N or not _fin(N.get("wIn")):
        return out
    tn = N["t1"] if _fin(N.get("t1")) else t1
    xn = N["x1"] if _fin(N.get("x1")) else x1
    m_n = N["m"] if _pos(N.get("m")) else m * N["V"] / att["V"] if _pos(N.get("V")) else m
    ha_out = _fin(N.get("wOut"))
    fl_n = acqua((N["wIn"] + N["wOut"]) / 2 if ha_out else N["wIn"], N.get("fluido") or M.get("fluido"))

    def calcola(mm, k):
        c = {"m": mm, "t": tn, "x": xn, "p": p, "wIn": N["wIn"], "k": k}
        if ha_out:
            return resa_con_uscita(mod, c, N["wOut"])
        C = capacita(N["portata"] if _pos(N.get("portata")) else att["portataAcqua"], fl_n)
        r = resa(mod, {**c, "Cw": C})
        return {**r, "Cw": C} if r else None
    r = calcola(m_n, 1)
    if not r:
        avvisi.append(f"Con le nuove temperature la batteria non può lavorare: l'acqua non è abbastanza {'calda' if calda_ else 'fredda'} per quest'aria, o l'uscita dell'acqua chiesta non si raggiunge.")
        return out
    lh = litri_ora(r["Cw"], fl_n)
    rap = lh / att["portataAcqua"]
    nu = {"Q": r["Q"], "quota": r["Q"] / Q * 100, "t2": r["t"], "x2": r["x"], "ur2": P.stato(r["t"], {"x": r["x"]}, p)["ur"], "wOut": r["wOut"],
          "portataAcqua": lh, "rapportoAcqua": rap, "rapportoPerdita": rap ** 1.75, "UA": r["UA"], "eps": r["eps"], "bagnata": r["bagnata"],
          "condensa": m_n * (xn - r["x"]) * 3600 if r["bagnata"] else 0, "m": m_n, "velocita": vel(m_n, tn, xn)}
    out["nuova"] = nu
    if rap > 1.3:
        avvisi.append(f"Servono {P.fisso(rap, 1)} volte l'acqua di oggi: la perdita di carico della batteria sale di circa {P.fisso(nu['rapportoPerdita'], 1)} volte. Verifica pompa, tubazioni e valvola.")
    if rap < 0.4:
        avvisi.append("Con così poca acqua il moto nei tubi può diventare laminare: la resa vera può essere più bassa di quella calcolata.")
    if area and r["bagnata"] and nu["velocita"] > V_MAX_BAGNATA:
        avvisi.append(f"Velocità frontale {_n1(nu['velocita'])} m/s con batteria che condensa: oltre circa 2,5 m/s serve un separatore di gocce.")
    if N["wIn"] < fl_n["tGelo"] + 3:
        avvisi.append(f"Acqua a {_n1(N['wIn'])} °C e fluido che gela a {_n1(fl_n['tGelo'])} °C: rischio di gelo.")
    if N.get("senzaServono"):
        return out
    ob = N["Qobiettivo"] if _pos(N.get("Qobiettivo")) else Q
    S = {"Q": ob, "fattoreV": None, "V": None, "t2V": None, "velocitaV": None, "fattoreUA": None, "ranghi": None, "t2UA": None}

    def cerca(f, massimo):
        def g(k):
            z = f(k)
            return z["Q"] if z else -1
        if g(1) >= ob:
            return 1
        if g(massimo) < ob:
            return None
        lo, hi = 1.0, float(massimo)
        for _ in range(60):
            k = (lo + hi) / 2
            if g(k) < ob:
                lo = k
            else:
                hi = k
        return (lo + hi) / 2
    S["fattoreV"] = cerca(lambda k: calcola(m_n * k, 1), 5)
    if S["fattoreV"] is not None:
        z = calcola(m_n * S["fattoreV"], 1)
        S["V"], S["t2V"], S["velocitaV"] = att["V"] * m_n / m * S["fattoreV"], z["t"], vel(m_n * S["fattoreV"], tn, xn)
    S["fattoreUA"] = cerca(lambda k: calcola(m_n, k), 20)
    if S["fattoreUA"] is not None:
        S["t2UA"] = calcola(m_n, S["fattoreUA"])["t"]
        # ranghi interi, per eccesso; entro 0,1 rango si arrotonda per difetto (meno dell'incertezza delle misure)
        S["ranghi"] = math.ceil(M["ranghi"] * S["fattoreUA"] - 0.1) if _pos(M.get("ranghi")) else None
    out["servono"] = S
    return out
