"""Destratificazione dei capannoni: gemello Python di fase5-sito/sito/destratificazione.js (stessi nomi dei campi e stessi
numeri, prove in tests/test_destratificazione.py). Formule, fonti e limiti: FORMULE_DESTRATIFICAZIONE.md."""
from __future__ import annotations

import math

import numpy as np

CP, RA, G = 1006.0, 287.042, 9.81
SISTEMI = {"aerotermi": (0.2, 0.5, 1.0), "generatori": (0.2, 0.5, 1.0), "radianti": (0.1, 0.2, 0.4),
           "pavimento": (0.05, 0.1, 0.2), "altro": (0.2, 0.4, 1.0)}
DT_RIF, INCERTEZZA_MISURA = 20.0, 0.25
MACCHINE = {
    "piccoli": dict(D=0.8, Q=5000, P=100, h=7.5, passo=14, s=100, gRes=0.1, verso="giu", getto="aperto"),
    "hvls": dict(D=6, Q=200000, P=1100, h=7, passo=24, s=30, gRes=0.1, verso="giu", getto="concentrato"),
}
K_GETTO = {"concentrato": 7.0, "aperto": 3.5}
G_RES_SU, PERDITE_AZIONAMENTO, V_CORRENTE = 0.25, 0.1, 0.2


def geometria(c: dict) -> dict:
    dh, pianta = max(0.0, c["hColmo"] - c["hTrave"]), c["L"] * c["W"]
    cop = c["L"] * 2 * math.hypot(c["W"] / 2, dh)
    luc, per = cop * c["lucernari"] / 100, 2 * (c["L"] + c["W"])
    return dict(pianta=pianta, volume=pianta * (c["hTrave"] + dh / 2), copertura=cop, lucernari=luc, opaca=cop - luc, perimetro=per,
                pareteBassa=per * c["zr"], pareteAlta=per * (c["hTrave"] - c["zr"]), timpani=c["W"] * dh,
                zCopertura=c["hTrave"] + dh / 2, zTimpani=c["hTrave"] + dh / 3, zPareteAlta=(c["hTrave"] + c["zr"]) / 2)


def coefficienti(c: dict, p: float) -> dict:
    q, rho, zr = geometria(c), p / (RA * (c["tb"] + 273.15)), c["zr"]
    aria = c["ricambi"] * q["volume"] / 3600 * rho * CP
    H = dict(copertura=q["opaca"] * c["uCopertura"], lucernari=q["lucernari"] * c["uLucernari"],
             pareteAlta=(q["pareteAlta"] + q["timpani"]) * c["uPareteAlta"], pareteBassa=q["pareteBassa"] * c["uPareteBassa"],
             pavimento=q["pianta"] * c["uPavimento"], aria=aria)
    K = dict(copertura=H["copertura"] * (q["zCopertura"] - zr), lucernari=H["lucernari"] * (q["zCopertura"] - zr),
             pareti=c["uPareteAlta"] * (q["pareteAlta"] * (q["zPareteAlta"] - zr) + q["timpani"] * (q["zTimpani"] - zr)),
             aria=aria * max(0.0, c["zUscita"] - zr))
    H["totale"], K["totale"] = sum(H.values()), sum(K.values())
    return dict(H=H, K=K, rho=rho)


def da_misura(m: dict) -> dict:
    g = (m["tAlto"] - m["tBasso"]) / (m["zAlto"] - m["zBasso"])
    return dict(basso=g * (1 - INCERTEZZA_MISURA), tipico=g, alto=g * (1 + INCERTEZZA_MISURA), dtRif=m["tBasso"] - m["tEsterna"])


def energia(te, mese, anni: float, c: dict, p: float, strat: dict, vent: dict | None) -> dict:
    k = coefficienti(c, p)
    H, K, app, dz = k["H"], k["K"], c["apporti"] * c["L"] * c["W"], c["zAlto"] - c["zr"]
    te, mese = np.asarray(te, float), np.asarray(mese, int)
    ok = te < c["tb"]
    te, mese = te[ok], mese[ok]
    g = np.full(len(te), float(strat["g"])) if strat["modello"] == "costante" else strat["g"] * np.clip((c["tb"] - te) / strat["dtRif"], 0, 1)
    base = H["totale"] * (c["tb"] - te) - app
    s = np.maximum(0, base + K["totale"] * g) / 1000
    v = s > 0
    te, mese, g, base, s = te[v], mese[v], g[v], base[v], s[v]
    u = np.maximum(0, base) / 1000
    acceso = (g * dz >= vent["soglia"]) & (g > vent["gRes"]) if vent else np.zeros(len(te), bool)
    d = np.where(acceso, np.maximum(0, base + K["totale"] * (vent["gRes"] if vent else 0)) / 1000, s)
    serie = dict(uniforme=u, stratificato=s, dopo=d, elettrici=acceso * (vent["kW"] if vent else 0.0))
    out = {n: float(x.sum() / anni) for n, x in serie.items()}
    out["mensile"] = {n: [float(x[mese == m].sum() / anni) for m in range(1, 13)] for n, x in serie.items()}
    ecc = float((s - u).sum() / anni)
    out.update(ore=len(te) / anni, oreVentilatori=float(acceso.sum() / anni), eccesso=ecc, risparmio=out["stratificato"] - out["dopo"],
               quota=(out["stratificato"] - out["dopo"]) / out["stratificato"] if out["stratificato"] > 0 else None,
               quotaEccesso=ecc / out["uniforme"] if out["uniforme"] > 0 else None,
               parti={n: ecc * K[n] / K["totale"] if K["totale"] > 0 else 0.0 for n in ("copertura", "lucernari", "pareti", "aria")},
               picco=float(s.max()) if len(s) else 0.0, dtMax=float((g * dz).max()) if len(s) else 0.0, teMedia=float(te.mean()) if len(te) else None)
    return out


def ventilatori(c: dict, mac: dict, ricambi: float, g_freddo: float) -> dict:
    q, s = geometria(c), mac["s"] / 100
    qi, serve = mac["Q"] * s, ricambi * q["volume"]
    n_portata = max(1, math.ceil(serve / qi - 1e-9))
    nx, ny = max(1, math.ceil(c["L"] / mac["passo"] - 1e-9)), max(1, math.ceil(c["W"] / mac["passo"] - 1e-9))
    n_passo = nx * ny
    while nx * ny < n_portata:
        if c["L"] / nx >= c["W"] / ny:
            nx += 1
        else:
            ny += 1
    n, px, py, A, q3 = nx * ny, c["L"] / nx, c["W"] / ny, math.pi * mac["D"] ** 2 / 4, qi / 3600
    v = q3 / A
    p_uno = mac["P"] * (1 if s >= 1 else PERDITE_AZIONAMENTO + (1 - PERDITE_AZIONAMENTO) * s ** 3)
    rend = 2 * 1.2 * mac["Q"] / 3600 * (mac["Q"] / 3600 / A) ** 2 / mac["P"]
    x, giu, M = mac["h"] - c["zr"], mac["verso"] != "su", 2 * q3 * v
    spinta = G * max(0.0, g_freddo * x) / (c["tb"] + 273.15) * q3
    arrivo = (1.85 * M ** 0.75 / math.sqrt(spinta) if spinta > 0 else math.inf) if giu else None
    v_sotto = macchia = None
    if giu:
        v_sotto = 0.0 if arrivo <= x else min(1.4 * v, K_GETTO[mac["getto"]] * math.sqrt(M) / x) * math.sqrt(1 - (x / arrivo) ** 2)
        macchia = max(mac["D"], 0.4 * x * K_GETTO["concentrato"] / K_GETTO[mac["getto"]])
    avvisi = [n_ for n_, si in (("macchina-impossibile", rend > 1), ("macchina-dubbia", 0.7 < rend <= 1), ("non-arriva", giu and arrivo <= x),
                                ("corrente", giu and v_sotto > V_CORRENTE), ("troppo-vicini", mac["D"] > 0.5 * min(px, py)),
                                ("troppo-alto", mac["h"] > c["hColmo"] - 0.2), ("ripresa-bassa", giu and mac["h"] < 0.8 * q["zCopertura"]),
                                ("troppo-basso", mac["h"] < 3)) if si]
    return dict(portataServe=serve, nPortata=n_portata, nPasso=n_passo, nx=nx, ny=ny, n=n, passoL=px, passoW=py, areaServita=px * py,
                portataUno=qi, portata=qi * n, ricambi=qi * n / q["volume"], pUno=p_uno, kW=p_uno * n / 1000, vDisco=v, rendimento=rend,
                arrivo=arrivo, vSotto=v_sotto, macchia=macchia, gRes=mac["gRes"] if giu else max(G_RES_SU, mac["gRes"]),
                punti=[[px * (i + 0.5), py * (j + 0.5)] for j in range(ny) for i in range(nx)], avvisi=avvisi)


def convenienza(e: dict, eco: dict) -> dict:
    ha = lambda *v: all(x is not None and math.isfinite(x) for x in v)  # noqa: E731
    comb = e["risparmio"] / eco["rendimento"] / eco["pci"]
    r = dict(combustibile=comb, elettrici=e["elettrici"])
    r["euroCalore"] = comb * eco["prezzo"] if ha(eco["prezzo"]) else None
    r["euroElettrici"] = e["elettrici"] * eco["prezzoEl"] if ha(eco["prezzoEl"]) else None
    r["netto"] = r["euroCalore"] - r["euroElettrici"] - eco["manutenzione"] if ha(r["euroCalore"], r["euroElettrici"], eco["manutenzione"]) else None
    conto, i = ha(r["netto"], eco["investimento"]), eco["tasso"] / 100
    r["rientro"] = (eco["investimento"] / r["netto"] if r["netto"] > 0 else math.inf) if conto else None
    r["van"] = r["netto"] * ((1 - (1 + i) ** -eco["anni"]) / i if i > 0 else eco["anni"]) - eco["investimento"] if conto else None
    r["co2"] = e["risparmio"] / eco["rendimento"] * eco["co2"] - e["elettrici"] * eco["co2El"] if ha(eco["co2"], eco["co2El"]) else None
    return r


def analisi(te, mese, anni, c, p, strat, mac, imp, eco) -> dict:
    V = ventilatori(c, mac, imp["ricambi"], strat["tipico"])
    vent = dict(gRes=V["gRes"], soglia=imp["soglia"], kW=V["kW"])

    def uno(g):
        e = energia(te, mese, anni, c, p, dict(g=g, dtRif=strat["dtRif"], modello=strat["modello"]), vent)
        return dict(g=g, energia=e, conto=convenienza(e, eco))
    casi, pareggio = {k: uno(strat[k]) for k in ("basso", "tipico", "alto")}, None
    if casi["tipico"]["conto"]["van"] is not None:
        a, b = 0.0, 3.0
        if uno(b)["conto"]["van"] > 0:
            for _ in range(24):
                x = (a + b) / 2
                a, b = (a, x) if uno(x)["conto"]["van"] > 0 else (x, b)
            pareggio = b
        else:
            pareggio = math.inf
    return dict(ventilatori=V, casi=casi, pareggio=pareggio)
