"""Pagina «Trattamento aria › Trasformazioni (UTA)» (14/11/2026): gemello Python della parte pura di
fase5-sito/sito/aria_trasformazioni.js.

- ``stima_stagionale``: la stima stagionale del foglio psicro_UTA.xlsx (UTA!B77:H85), solo calore sensibile dell'aria
  esterna di rinnovo da T esterna a 20 °C con i gradi giorno base 20 °C;
- ``celle_excel``: le celle gialle del foglio compilate da una configurazione della pagina (stesso ordine del JS);
- ``calcola_configurazione``: estate, inverno e stima come la pagina;
- ``risolvi_ventilatori``: righe «Ventilatore» dalle perdite di carico (P2 = calore all'aria);
- ``valuta``, ``ur_ambiente``, ``rimedio``: la stagione è riuscita, umidità a cui si assesta l'ambiente, correzione proposta
  quando la batteria fredda AUTO non lavora perché l'aria esterna è già più secca dell'immissione.

Le sequenze si calcolano con ``aria.psicro.sequenza`` (già in parità col JS e col foglio). Test:
tests/test_trasformazioni.py (parità con il JS in node e con il foglio ricalcolato da LibreOffice, se c'è)."""
from __future__ import annotations

import math
import re

from . import psicro as P

RIGHE_FOGLIO = 6
_MIGLIAIA = re.compile(r"^[-+]?\d{1,3}(\.\d{3})+(,\d*)?$")
_NUM = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$")


def numero(v) -> float:
    """numero scritto all'italiana ("1.234,5", "0,7") o all'inglese ("0.7"); NaN se non è un numero (come il JS)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if v is None:
        return math.nan
    s = re.sub(r"\s", "", str(v)).replace("−", "-")
    if not s:
        return math.nan
    if _MIGLIAIA.match(s):
        s = s.replace(".", "")
    s = s.replace(",", ".", 1)
    return float(s) if _NUM.match(s) else math.nan


def stima_stagionale(inv: dict, est: dict, righe_inverno, d: dict) -> dict:
    """inv, est = risultati di psicro.sequenza; righe_inverno = [[tipo, P1, P2, P3], …];
    d = {gg, ore, rendimento, pci, oreEq, eer}. εs = P1 della prima riga «Recuperatore di calore» (0 se non è un numero)."""
    rec = next((r for r in (righe_inverno or []) if P.codice_tipo(r[0]) == 3), None)
    lp = P.leggi_parametro(rec[1]) if rec else None
    eps = lp.v if lp and lp.ha else 0.0
    m_oa, cp = inv["mOA"], inv["cpA"]
    fabbisogno = m_oa * cp * d["gg"] * d["ore"]
    recuperata = fabbisogno * eps
    netto = fabbisogno - recuperata
    combustibile = netto / (d["rendimento"] * d["pci"]) if d["rendimento"] * d["pci"] > 0 else 0.0
    frigo = est["riepilogo"]["frigoTotale"] * d["oreEq"]
    elettrica = frigo / d["eer"] if d["eer"] > 0 else 0.0
    return {"mOA": m_oa, "eps": eps, "cp": cp, "fabbisogno": fabbisogno, "recuperata": recuperata, "netto": netto,
            "combustibile": combustibile, "frigo": frigo, "elettrica": elettrica}


def _testo_par(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return str(v).replace(".", ",")
    return str(v)


def _par(v):
    s = _testo_par(v).strip()
    if not s:
        return None
    if s.upper() == "AUTO":
        return "AUTO"
    n = numero(s)
    return n if math.isfinite(n) else s


def celle_excel(c: dict) -> list:
    """[[cella, valore]] delle celle gialle del foglio UTA (prime 6 righe di ogni sequenza), come celleExcel del JS."""
    pi = c.get("pressioneImposta")
    rif = c.get("riferimento", 0)
    out = [["D6", c["quota"]], ["D8", pi if isinstance(pi, (int, float)) and math.isfinite(pi) else None], ["D10", c["V"]],
           ["D11", c["quotaEsterna"]], ["D14", P.RIF_PORTATA[rif] if 0 <= rif < len(P.RIF_PORTATA) else P.RIF_PORTATA[0]]]
    for k, r0, s0 in (("estate", 18, 28), ("inverno", 48, 58)):
        s = c[k]
        out += [[f"D{r0}", s["esterno"]["t"]], [f"D{r0 + 1}", s["esterno"]["ur"]], [f"D{r0 + 2}", s["ambiente"]["t"]],
                [f"D{r0 + 3}", s["ambiente"]["ur"]], [f"D{r0 + 4}", s["Qs"]], [f"D{r0 + 5}", s["Ql"]]]
        for i in range(RIGHE_FOGLIO):
            r = s["righe"][i] if i < len(s["righe"]) else ["Nessuna", "", "", ""]
            out += [[f"C{s0 + i}", P.TIPI[P.codice_tipo(r[0]) - 1]], [f"D{s0 + i}", _par(r[1])], [f"E{s0 + i}", _par(r[2])],
                    [f"F{s0 + i}", _par(r[3])]]
    st = c["stima"]
    out += [["D78", st["gg"]], ["D79", st["ore"]], ["D80", st["rendimento"]], ["D81", st["pci"]], ["D82", st["oreEq"]], ["D83", st["eer"]]]
    return out


MAX_RIGHE = 10
PERDITE = ("filtri", "batterie", "recuperatore", "canali")


def risolvi_ventilatori(righe, d: dict) -> dict:
    """righe [[tipo, P1, P2, P3, (ventilatore)]] → {righe a 4 elementi, ventilatori}; d = {V, rho, quotaEsterna}."""
    im = next((i for i, r in enumerate(righe) if P.codice_tipo(r[0]) == 2), -1)
    f = 0.0
    if im >= 0:
        lp = P.leggi_parametro(righe[im][1])
        f = max(0.0, min(1.0, lp.v if lp.ha else 1 - d["quotaEsterna"] / 100))
    out, ventilatori = [], []
    for i, r in enumerate(righe):
        v = r[4] if len(r) > 4 else None
        if not v or P.codice_tipo(r[0]) != 11:
            out.append(list(r[:4]))
            continue
        V = d["V"] * (1 - f if i < im else 1)
        e = P.ventilatore(V, [v[k] for k in PERDITE], v["etaVent"], v["etaMot"], v.get("motore") is not False, d["rho"])
        ventilatori.append({"riga": i + 1, "V": V, **v, **e})
        out.append([r[0], "", _testo_num(math.floor(e["Qaria"] * 1e6 + 0.5) / 1e6) if math.isfinite(e["Qaria"]) else "", ""])
    return {"righe": out, "ventilatori": ventilatori}


def _testo_num(v: float) -> str:
    """come String(n) del JS con la virgola (18 e non 18,0)."""
    return (str(int(v)) if v == int(v) else repr(v)).replace(".", ",")


def opz_stagione(c: dict, k: str) -> dict:
    return {"p": c["p"], "V": c["V"], "quotaEsterna": c["quotaEsterna"], "riferimento": c.get("riferimento", 0), "stagione": k,
            "esterno": c[k]["esterno"], "ambiente": c[k]["ambiente"], "Qs": c[k]["Qs"], "Ql": c[k]["Ql"], "righe": c[k]["righe"]}


def ur_ambiente(opz: dict, r: dict):
    """UR a cui si assesta l'ambiente: x_amb = x_uscita(x_amb) + Ql/(ṁ·2501); None se non c'è un equilibrio fisico."""
    ta, ql = opz["ambiente"]["t"], opz["Ql"] / 1000 / (r["mtot"] * P.R0)

    def ur(x):
        return 100 * P.pw_da_x(x, r["p"]) / P.psat(ta)

    def g(x):
        return P.sequenza({**opz, "ambiente": {"t": ta, "ur": ur(x)}})["uscita"]["x"] + ql if x > 0 and ur(x) <= 100 else math.nan
    x = r["uscita"]["x"] + ql
    for _ in range(8):
        a = g(x)
        b = g(a) if math.isfinite(a) else math.nan
        if not (math.isfinite(a) and math.isfinite(b)):
            return None
        if abs(a - x) < 1e-8:
            return ur(x)
        den = b - 2 * a + x
        x = x - (a - x) ** 2 / den if abs(den) > 1e-12 else b
    return None


def valuta(opz: dict, r: dict) -> dict:
    """{modo: SI | UMIDITA | NO, urAmbiente}, come valuta() del JS (i testi stanno solo nella pagina)."""
    if r["raggiungibile"]:
        return {"modo": "SI", "urAmbiente": opz["ambiente"]["ur"]}
    inv, sc, u = r["stagione"] == "inverno", r["scostamento"], r["uscita"]
    if (not any(o["nonRaggiungibile"] for o in r["righe"]) and abs(sc["t"]) <= 0.3 and (sc["xg"] > 0 if inv else sc["xg"] < 0)
            and u["phi"] <= 1.0001):
        ur = ur_ambiente(opz, r)
        if ur is not None:
            return {"modo": "UMIDITA", "urAmbiente": ur}
    return {"modo": "NO", "urAmbiente": None}


def rimedio(opz: dict, r: dict, righe: list):
    """Correzione proposta d'estate {azione, riga, righe, t}, None se non ce n'è una semplice; come rimedio() del JS."""
    if r["stagione"] != "estate" or valuta(opz, r)["modo"] != "NO":
        return None
    cod, rr = [o["codice"] for o in r["righe"]], r["righe"]

    def prova(nuove, **d):
        o = {**opz, "righe": [q[:4] for q in nuove]}
        return {"righe": nuove, **d} if valuta(o, P.sequenza(o))["modo"] != "NO" else None

    def valle(i):
        return sum(o["ventilatoreDT"] for o in rr[i:])

    def riga(t):
        return ["Raffreddamento sensibile", _testo_num(math.floor(t * 100 + 1e-6) / 100), "", ""]

    def buona(ing, t):
        return t < ing["t"] - 0.05 and t >= P.t_rugiada(ing["x"], r["p"]) - 0.01
    if not r["uscita"]["x"] <= r["immissione"]["x"] + 1e-4:
        if 5 not in cod:
            return None
        i = cod.index(5)
        return prova([["Raffreddamento con deumidificazione", "AUTO", "0,1", ""] if j == i else q for j, q in enumerate(righe)],
                     azione="deumidifica", riga=i + 1)
    if not (any(o["nonRaggiungibile"] for o in rr) or r["scostamento"]["t"] > 0.3):
        return None
    i = next((j for j, o in enumerate(rr) if (o["codice"] in (6, 14) and o["dettagli"]["nessuna"]) or o["codice"] == 5), -1)
    if i >= 0:
        t = r["immissione"]["t"] - valle(i + 1)
        return prova([riga(t) if j == i else q for j, q in enumerate(righe)], azione="sostituisci", riga=i + 1, t=t) if buona(rr[i]["ingresso"], t) else None
    if 6 in cod or 14 in cod:
        return None

    def ultimo(c):
        return max((j for j, q in enumerate(cod) if q == c), default=-1)
    dopo = max(ultimo(c) for c in (2, 3, 12, 13, 15))
    i = next((j for j, c in enumerate(cod) if j > dopo and c in (10, 11)), len(cod))
    t, vuota = r["immissione"]["t"] - valle(i), ultimo(1)
    if not buona(rr[i]["ingresso"] if i < len(rr) else r["uscita"], t):
        return None
    nuove = list(righe)
    nuove.insert(i, riga(t))
    if vuota >= 0:
        del nuove[vuota + 1 if vuota >= i else vuota]
    return prova(nuove, azione="aggiungi", riga=i if 0 <= vuota < i else i + 1, t=t) if len(nuove) <= MAX_RIGHE else None


def calcola_configurazione(c: dict) -> dict:
    """come calcolaConfigurazione del JS: {estate, inverno, stima}."""
    est, inv = P.sequenza(opz_stagione(c, "estate")), P.sequenza(opz_stagione(c, "inverno"))
    return {"estate": est, "inverno": inv, "stima": stima_stagionale(inv, est, c["inverno"]["righe"], c["stima"])}
