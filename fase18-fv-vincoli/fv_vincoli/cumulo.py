"""Cumulo: «radar» degli impianti FV a terra già realizzati attorno al terreno (§ 7 del contratto).

`radar(terreno, ctx, raggio_km=30)` legge `impianti_fv.sqlite` (costruito da `impianti_fv.py`) con l'indice R*Tree e
restituisce, per gli impianti entro il raggio (distanza minima dal bordo del terreno, in EPSG:3035):

  * l'elenco (distanza, superficie, MWp stimati dalla superficie, MWp dichiarati se ci sono, anno, fonti, comune);
  * conteggi e somme per fascia cumulativa 1, 3, 5, 10, 20, 30 km (quelle oltre il raggio scelto non ci sono);
  * indici per le relazioni sugli impatti cumulativi:
      - `quota_superficie`: superficie degli impianti dentro l'area di studio / area di studio (terreno allargato del
        raggio), in %; anche per ogni fascia;
      - `mwp_km2`: MWp stimati per km² dell'area di studio;
      - `ipc_puglia`: Indice di Pressione Cumulativa del Criterio A della D.G.R. Puglia 2122/2012 e D.D. Servizio Ecologia
        162/2014: IPC = 100 × S_IT / AVA, con R = √(S_i/π) (S_i superficie dell'impianto in progetto, qui il terreno),
        R_AVA = 6·R, AVA = π·R_AVA² − aree non idonee, S_IT = superfici degli impianti FV (realizzati, autorizzati e in
        autorizzazione) dentro l'AVA compreso quello in progetto; sostenibile se IPC ≤ 3. Qui è **indicativo**: S_IT ha solo
        gli impianti realizzati (più il terreno) e le aree non idonee non sono tolte dall'AVA, quindi l'IPC vero è più alto.
        Si calcola sempre, ma la nota dice che la regola vale per i progetti in Puglia;
  * se c'è `econnextion.sqlite` (solo sul server, mai nel repository: § decisione del 20/11 sui dati Terna) i **progetti in
    iter** di connessione FV nei comuni toccati dal cerchio: potenza per stato di avanzamento, ripartita per la quota
    della superficie del comune dentro il cerchio, e una somma pesata per la maturità dell'iter (pesi in
    `econnextion.PESI_STATO`). Solo elaborazioni aggregate: niente righe del file.

Prestazioni: una lettura R*Tree del riquadro, trasformazioni vettoriali di shapely 2; < 0,3 s a 30 km in Puglia.
"""
from __future__ import annotations

import json
import math
import sqlite3
import time
from pathlib import Path

import shapely
from shapely import wkb as swkb

from .impianti_fv import ID, in_gradi, in_metri

FASCE_KM = (1, 3, 5, 10, 20, 30)
RAGGIO_MIN_KM, RAGGIO_MAX_KM = 1.0, 50.0
MAX_ELENCO = 300            # impianti elencati (i più vicini); i totali li contano tutti
SOGLIA_IPC = 3.0
NORMA_IPC = ("D.G.R. Puglia 23/10/2012 n. 2122 e D.D. Servizio Ecologia 06/06/2014 n. 162, Criterio A: "
             "IPC = 100·S_IT/AVA, R_AVA = 6·√(S_i/π), soglia 3")
NOTA_MANCA = "archivio non ancora preparato sul server"


def _archivio(dati, nome: str) -> Path | None:
    """ctx["dati"] è la cartella degli archivi (…/fv_vincoli); si accetta anche la cartella sopra."""
    if not dati:
        return None
    for p in (Path(dati) / nome, Path(dati) / "fv_vincoli" / nome):
        if p.exists():
            return p
    return None


def _info(con) -> dict:
    return {k: v for k, v in con.execute("SELECT chiave, valore FROM info")}


def _riquadro(g3035, metri: float) -> tuple:
    """Riquadro lon/lat che contiene il terreno allargato di `metri` (con un piccolo margine)."""
    x0, y0, x1, y1 = in_gradi(shapely.box(*g3035.buffer(metri * 1.02, 8).bounds)).bounds
    return x0, y0, x1, y1


def radar(terreno, ctx: dict, raggio_km: float = 30) -> dict:
    t0 = time.perf_counter()
    raggio_km = max(RAGGIO_MIN_KM, min(RAGGIO_MAX_KM, float(raggio_km or 30)))
    fasce = [f for f in FASCE_KM if f < raggio_km] + [raggio_km]
    fasce = sorted(set(float(f) for f in fasce))
    out = {"raggio_km": raggio_km, "disponibile": False, "n_impianti": 0, "superficie_ha": 0.0, "mwp_stimati": 0.0,
           "fasce": [], "impianti": [], "indici": {}, "progetti_iter": None, "fonti": [], "nota": ""}
    arch = _archivio((ctx or {}).get("dati"), f"{ID}.sqlite")
    t3035 = in_metri(terreno)
    if arch is None:
        out["nota"] = NOTA_MANCA
        out["progetti_iter"] = progetti_iter(t3035, ctx, raggio_km)
        return out
    r_m = raggio_km * 1000.0
    studio = t3035.buffer(r_m, 32)
    area_studio = studio.area
    con = sqlite3.connect(f"file:{arch}?mode=ro", uri=True)
    try:
        info = _info(con)
        x0, y0, x1, y1 = _riquadro(t3035, r_m)
        righe = con.execute(
            "SELECT e.id, e.wkb, e.nome, e.attributi FROM elementi e JOIN elementi_rt r ON e.id = r.id "
            "WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ?", (x0, x1, y0, y1)).fetchall()
    finally:
        con.close()
    if righe:
        geoms = in_metri(shapely.from_wkb([r[1] for r in righe]))
        dist = shapely.distance(geoms, t3035)
    else:
        geoms, dist = [], []
    imp = []
    for (iid, _w, nome, attr), g, d in zip(righe, geoms, dist):
        if d > r_m:
            continue
        a = json.loads(attr or "{}")
        area = float(a.get("area_m2") or g.area)
        imp.append({"id": iid, "nome": nome, "distanza_m": round(float(d), 0), "superficie_m2": round(area, 0),
                    "mwp_stimati": round(float(a.get("mwp_stimati") or 0), 3),
                    "mwp_dichiarati": a.get("mwp_osm"), "mwp_tzsam": a.get("mwp_tzsam"), "anno": a.get("anno"),
                    "fonti": a.get("fonti", []), "comune": a.get("comune"), "prov": a.get("prov"),
                    "lon": a.get("lon"), "lat": a.get("lat"), "sovrapposto": bool(d == 0),
                    "_g": g})
    imp.sort(key=lambda x: (x["distanza_m"], -x["superficie_m2"]))
    # fasce cumulative: conteggi, somme, quota della superficie della corona di studio coperta da impianti
    for f in fasce:
        dentro = [x for x in imp if x["distanza_m"] <= f * 1000]
        zona = t3035.buffer(f * 1000, 32) if f != raggio_km else studio
        area_in = sum(x["_g"].intersection(zona).area for x in dentro)
        out["fasce"].append({"km": f, "n": len(dentro), "superficie_ha": round(sum(x["superficie_m2"] for x in dentro) / 1e4, 2),
                             "mwp_stimati": round(sum(x["mwp_stimati"] for x in dentro), 2),
                             "quota_superficie_pct": round(100 * area_in / zona.area, 3)})
    tot = out["fasce"][-1]
    out.update({"disponibile": True, "n_impianti": tot["n"], "superficie_ha": tot["superficie_ha"],
                "mwp_stimati": tot["mwp_stimati"]})
    # IPC indicativo (Criterio A Puglia)
    s_i = float((ctx or {}).get("superficie_m2") or t3035.area)
    r_ava = 6 * math.sqrt(s_i / math.pi)
    ava = t3035.centroid.buffer(r_ava, 32)
    s_it = sum(x["_g"].intersection(ava).area for x in imp if x["distanza_m"] <= r_ava) + s_i \
        - sum(x["_g"].intersection(t3035).area for x in imp if x["sovrapposto"])
    ipc = 100 * s_it / ava.area if ava.area else None
    regione = str((ctx or {}).get("regione") or "")
    out["indici"] = {
        "area_studio_km2": round(area_studio / 1e6, 1),
        "quota_superficie_pct": tot["quota_superficie_pct"],
        "mwp_km2": round(tot["mwp_stimati"] / (area_studio / 1e6), 3) if area_studio else None,
        "superficie_media_ha": round(tot["superficie_ha"] / tot["n"], 2) if tot["n"] else None,
        "mwp_medi": round(tot["mwp_stimati"] / tot["n"], 2) if tot["n"] else None,
        "impianti_sovrapposti": sum(1 for x in imp if x["sovrapposto"]),
        "superficie_sovrapposta_m2": round(sum(x["_g"].intersection(t3035).area for x in imp if x["sovrapposto"]), 0),
        "ipc_puglia": {"valore": round(ipc, 2) if ipc is not None else None, "soglia": SOGLIA_IPC,
                       "supera": bool(ipc is not None and ipc > SOGLIA_IPC), "r_ava_m": round(r_ava, 0),
                       "s_i_m2": round(s_i, 0), "s_it_m2": round(s_it, 0), "norma": NORMA_IPC,
                       "applicabile": regione.lower() == "puglia",
                       "nota": "indicativo: solo impianti realizzati e AVA senza togliere le aree non idonee "
                               "(l'IPC vero è più alto); la regola vale per i progetti in Puglia"},
    }
    out["impianti"] = [{k: v for k, v in x.items() if k != "_g"} for x in imp[:MAX_ELENCO]]
    out["elenco_troncato"] = len(imp) > MAX_ELENCO
    out["fonti"] = [{"fonte": info.get("fonte", ""), "licenza": info.get("licenza", ""),
                     "attribuzione": info.get("attribuzione", ""), "edizione": info.get("edizione", ""),
                     "data_costruzione": info.get("data_costruzione", "")}]
    out["metodo"] = (f"impianti a terra ≥ {info.get('soglia_m2', '2000')} m²; potenza stimata = superficie × "
                     "densità per epoca di costruzione (MWp/ha) " + info.get("densita_mwp_ha", "?") +
                     "; distanza minima dal bordo del terreno")
    out["progetti_iter"] = progetti_iter(t3035, ctx, raggio_km)
    if out["progetti_iter"] and out["progetti_iter"].get("fonte"):
        out["fonti"].append({"fonte": out["progetti_iter"]["fonte"], "licenza": out["progetti_iter"]["licenza"],
                             "attribuzione": out["progetti_iter"]["fonte"], "edizione": out["progetti_iter"]["data"]})
    out["tempo_s"] = round(time.perf_counter() - t0, 3)
    return out


def progetti_iter(t3035, ctx: dict, raggio_km: float) -> dict | None:
    """Progetti FV in iter di connessione (Econnextion, Terna) nei comuni toccati dal cerchio; None se manca l'archivio."""
    arch = _archivio((ctx or {}).get("dati"), "econnextion.sqlite")
    if arch is None:
        return None
    from .econnextion import PESI_STATO, ORDINE_STATI
    cerchio = t3035.buffer(raggio_km * 1000.0, 32)
    x0, y0, x1, y1 = _riquadro(t3035, raggio_km * 1000.0)
    con = sqlite3.connect(f"file:{arch}?mode=ro", uri=True)
    try:
        info = _info(con)
        com = con.execute("SELECT c.istat, c.nome, c.wkb FROM comuni c JOIN comuni_rt r ON c.rid = r.id "
                          "WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ?", (x0, x1, y0, y1)).fetchall()
        quote = {}
        for istat, nome, w in com:
            g = in_metri(swkb.loads(w))
            if g.intersects(cerchio):
                q = g.intersection(cerchio).area / g.area if g.area else 0
                if q > 0:
                    quote[istat] = (nome, q)
        stati: dict = {}
        if quote:
            segnaposti = ",".join("?" * len(quote))
            for istat, stato, mw in con.execute(
                    f"SELECT istat, stato, SUM(potenza_mw) FROM progetti WHERE fonte = 'Solare' AND istat IN ({segnaposti}) "
                    "GROUP BY istat, stato", list(quote)):
                s = stati.setdefault(stato, {"stato": stato, "mw_comuni": 0.0, "mw_quota": 0.0, "peso": PESI_STATO.get(stato, 0)})
                s["mw_comuni"] += mw
                s["mw_quota"] += mw * quote[istat][1]
    finally:
        con.close()
    elenco = sorted(stati.values(), key=lambda s: ORDINE_STATI.index(s["stato"]) if s["stato"] in ORDINE_STATI else 99)
    for s in elenco:
        s["mw_comuni"] = round(s["mw_comuni"], 1)
        s["mw_quota"] = round(s["mw_quota"], 1)
    return {"comuni": [{"istat": k, "nome": v[0], "quota_area": round(v[1], 3)} for k, v in
                       sorted(quote.items(), key=lambda kv: -kv[1][1])],
            "stati": elenco,
            "mw_quota_totale": round(sum(s["mw_quota"] for s in elenco), 1),
            "mw_pesati": round(sum(s["mw_quota"] * s["peso"] for s in elenco), 1),
            "fonte": info.get("attribuzione", "Terna, Econnextion"), "licenza": info.get("licenza", ""),
            "data": info.get("edizione", ""),
            "nota": "progetti in iter di connessione alla rete (non autorizzazioni), per comune: la potenza di ogni comune "
                    "è ripartita per la quota della sua superficie dentro il cerchio; i pesi stimano quanto è avanzato "
                    "l'iter e non sono una probabilità di realizzazione"}


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esito § 4 per il registro (strato «impianti_fv», effetto «informa»): impianti vicini entro 1 km / 3 km."""
    r = radar(terreno, ctx, raggio_km=float((ctx or {}).get("raggio_cumulo_km") or 30))
    base = {"strato": ID, "nome": "Impianti FV a terra esistenti (cumulo)", "gruppo": "cumulo", "effetto": "informa",
            "norma": "D.Lgs. 152/2006 all. VII (impatti cumulativi); " + NORMA_IPC.split(",")[0]}
    if not r["disponibile"]:
        return [{**base, "esito": "non_disponibile", "area_m2": 0, "quota": 0, "distanza_m": None, "elementi": [],
                 "fonte": "", "licenza": "", "anno": "", "nota": r["nota"]}]
    vicini = r["impianti"]
    dmin = vicini[0]["distanza_m"] if vicini else None
    esito = "interferenza" if dmin == 0 else ("vicino" if dmin is not None and dmin <= 3000 else "nessuna")
    sovr = float(r["indici"].get("superficie_sovrapposta_m2") or 0)
    sup = float((ctx or {}).get("superficie_m2") or in_metri(terreno).area or 1)
    f = r["fonti"][0]
    return [{**base, "esito": esito, "area_m2": sovr, "quota": round(min(1.0, sovr / sup), 4), "distanza_m": dmin,
             "elementi": [{"nome": x["nome"], "tipo": "fv_terra", "distanza_m": x["distanza_m"],
                           "area_m2": x["superficie_m2"]} for x in vicini[:10]],
             "fonte": f["fonte"], "licenza": f["licenza"], "anno": f["edizione"][:4],
             "nota": f"{r['n_impianti']} impianti entro {r['raggio_km']:g} km, {r['mwp_stimati']:.0f} MWp stimati"}]
