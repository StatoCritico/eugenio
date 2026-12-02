"""Cumulo: impianti FV a terra già realizzati attorno al terreno, per fasce scelte dall'utente (§ 7 del contratto, con le
decisioni di Paolo del 30/11/2026, 20:00 e 21:16).

Due archivi separati, mai uniti in un file:
  * `impianti_fv_osm.sqlite`   OpenStreetMap, ODbL 1.0 (con la carta ISPRA dei cambiamenti, CC BY 4.0, se usata);
  * `impianti_fv_tzsam.sqlite` TransitionZero TZ-SAM, **CC BY-NC 4.0** (solo uso non commerciale).
L'unione senza doppioni si fa **al momento della domanda** (`impianti_fv.doppioni`): un impianto TZ-SAM che si sovrappone a
uno OSM conta una volta sola e valgono area e potenza dell'impianto OSM; restano «solo TZ-SAM» gli altri.

Funzioni:
  * `cumulo(terreno, ctx, fasce_km=[1, 3, 5, 10, 20])`: per ogni fascia (cumulativa, distanza minima dal bordo del
    terreno, massimo 50 km) numero, ettari e MWp stimati, separati per fonte (`osm`, `tzsam_solo`) e sommati (`totale`);
    `licenza` dei numeri e la nota «include dati TZ-SAM, CC BY-NC 4.0» quando ci sono numeri TZ-SAM; elenco dei più vicini;
    indici (quota della superficie coperta, MWp/km², IPC indicativo pugliese); progetti in iter per comune (Econnextion,
    solo numeri); distanza dalla cabina primaria più vicina se `ctx["cabine"]` c'è.
  * `strato_mappa(terreno, ctx, fasce_km)`: GeoJSON separato per fonte degli impianti dentro la fascia più ampia, con
    attribuzione; quello TZ-SAM con la nota NC e le modifiche fatte ai dati (come chiedono le condizioni d'uso).
  * `distanza_cabina(terreno, cabine)`: cabina primaria più vicina da un elenco qualsiasi (lo passa l'agente E da
    `servizio/rete.py` e dal raccordo delle cabine: qui nessuna lettura di archivi di rete).
  * `radar(terreno, ctx, raggio_km=30)`: compatibilità col contratto, = `cumulo` con le fasce standard fino al raggio.
  * `valuta(terreno, ctx)`: esito § 4 dello strato `impianti_fv_osm` per i due archivi (effetto «informa»).

IPC (Criterio A, D.G.R. Puglia 2122/2012 e D.D. Servizio Ecologia 162/2014): IPC = 100 × S_IT / AVA, R = √(S_i/π),
R_AVA = 6·R dal baricentro dell'impianto in valutazione, AVA = π·R_AVA² − aree non idonee (R.R. 24/2010), S_IT = Σ superfici
degli impianti FV del «dominio» (realizzati, autorizzati, in corso di autorizzazione) dentro l'AVA; sostenibile se ≤ 3.
Verifica della tappa 4 (01/12/2026): il testo della D.D. 162/2014 sul BURP **non è stato trovato** in rete; la formula è
quella dello stralcio della D.D. riprodotto in tre relazioni di VIA sul portale del MASE (va.mite.gov.it, documenti 756742,
775866, 1012963), che contano in S_IT **solo gli altri impianti** (non quello in valutazione): corretto qui (prima S_i era
sommato). Resta **indicativo**: AVA senza togliere le aree non idonee (l'IPC vero è più alto) e S_IT con gli impianti
realizzati di OSM/TZ-SAM più, se c'è l'archivio `impianti_fer_puglia.sqlite`, quelli autorizzati e in valutazione
dell'anagrafe FER della Puglia (unione delle superfici, senza la parte sul terreno). `valore_con_progetto` aggiunge S_i
(lettura prudente). `applicabile` solo in Puglia: altrove il numero resta nella risposta come informazione ma pagina e
relazione non lo mostrano (non è una regola di quelle regioni).

Prestazioni: due letture R*Tree del riquadro, trasformazioni vettoriali di shapely 2: centesimi di secondo a 20 km.
"""
from __future__ import annotations

import math
import sqlite3
import time
from pathlib import Path

import shapely
from shapely import wkb as swkb

from .impianti_fv import (ID_OSM, ID_TZSAM, MODIFICHE_TZSAM, NOTA_TZSAM, doppioni, epoca_da_tzsam, in_gradi, in_metri,
                          leggi_archivio, mwp_stimati)

FASCE_PREDEFINITE = (1, 3, 5, 10, 20)
FASCE_RADAR = (1, 3, 5, 10, 20, 30)
FASCIA_MAX_KM = 50.0
MAX_ELENCO = 300            # impianti elencati (i più vicini); i conteggi li contano tutti
SOGLIA_IPC = 3.0
NORMA_IPC = ("D.G.R. Puglia 23/10/2012 n. 2122 e D.D. Servizio Ecologia 06/06/2014 n. 162, Criterio A: "
             "IPC = 100·S_IT/AVA, R_AVA = 6·√(S_i/π), soglia 3")
NOTA_MANCA = "archivio non ancora preparato sul server"
LICENZA_OSM = "ODbL 1.0 (© OpenStreetMap contributors)"
LICENZA_TZSAM = "CC BY-NC 4.0 (TransitionZero TZ-SAM)"


def _archivio(dati, nome: str) -> Path | None:
    """ctx["dati"] è la cartella degli archivi (…/fv_vincoli); si accetta anche la cartella sopra."""
    if not dati:
        return None
    for p in (Path(dati) / nome, Path(dati) / "fv_vincoli" / nome):
        if p.exists():
            return p
    return None


def _info(percorso: Path) -> dict:
    con = sqlite3.connect(f"file:{percorso}?mode=ro", uri=True)
    try:
        return {k: v for k, v in con.execute("SELECT chiave, valore FROM info")}
    finally:
        con.close()


def _riquadro(g3035, metri: float) -> tuple:
    """Riquadro lon/lat che contiene il terreno allargato di `metri` (con un piccolo margine)."""
    return in_gradi(shapely.box(*g3035.buffer(metri * 1.02, 8).bounds)).bounds


def fasce_valide(fasce_km) -> list[float]:
    """Fasce in km, ordinate, senza doppioni, tra 0,1 e 50; vuote o sbagliate → quelle predefinite."""
    try:
        f = sorted({round(float(x), 3) for x in (fasce_km or []) if 0.1 <= float(x) <= FASCIA_MAX_KM})
    except (TypeError, ValueError):
        f = []
    return f or [float(x) for x in FASCE_PREDEFINITE]


def _impianti(t3035, ctx: dict, r_m: float) -> tuple[list[dict], dict]:
    """Impianti dei due archivi entro r_m dal terreno, con `fonte` («osm» o «tzsam») e, per TZ-SAM, `doppione`."""
    dati = (ctx or {}).get("dati")
    arch = {"osm": _archivio(dati, f"{ID_OSM}.sqlite"), "tzsam": _archivio(dati, f"{ID_TZSAM}.sqlite")}
    bbox = _riquadro(t3035, r_m)
    out, info = [], {}
    for fonte, p in arch.items():
        if p is None:
            continue
        info[fonte] = _info(p)
        righe = leggi_archivio(p, bbox)
        if not righe:
            continue
        geoms = in_metri([r[1] for r in righe])
        dist = shapely.distance(geoms, t3035)
        for (iid, g4, nome, a), g, d in zip(righe, geoms, dist):
            if d <= r_m:
                out.append({"id": iid, "fonte": fonte, "nome": nome, "distanza_m": round(float(d), 0),
                            "superficie_m2": round(float(a.get("area_m2") or g.area), 0),
                            "mwp_stimati": round(float(a.get("mwp_stimati") or 0), 3), "mwp_osm": a.get("mwp_osm"),
                            "mwp_tzsam": a.get("mwp_tzsam"), "anno": a.get("anno"), "comune": a.get("comune"),
                            "prov": a.get("prov"), "lon": a.get("lon"), "lat": a.get("lat"),
                            "sovrapposto": bool(d == 0), "_g": g, "_g4": g4})
    osm = [x for x in out if x["fonte"] == "osm"]
    tz = [x for x in out if x["fonte"] == "tzsam"]
    for x, d in zip(tz, doppioni([o["_g"] for o in osm], [t["_g"] for t in tz])):
        x["doppione"] = d
    # epoca degli impianti OSM senza anno dal poligono TZ-SAM dello stesso impianto (densità «entro il 2017» invece di
    # «ignota»; ricerca D_brindisi_densita.md): l'impianto resta OSM (area OSM), la potenza si ricalcola con l'epoca
    senza = [o for o in osm if o["anno"] is None]
    for o, e in zip(senza, epoca_da_tzsam([o["_g"] for o in senza], [t["_g"] for t in tz], [t["anno"] for t in tz])):
        if e is not None:
            o.update({"anno": e, "anno_fonte": "tzsam", "mwp_stimati": mwp_stimati(o["superficie_m2"], e)})
    return out, info


def _somma(lista: list[dict], zona) -> dict:
    return {"n": len(lista), "ettari": round(sum(x["superficie_m2"] for x in lista) / 1e4, 2),
            "mwp_stimati": round(sum(x["mwp_stimati"] for x in lista), 2),
            "_area_in": sum(x["_g"].intersection(zona).area for x in lista)}


def cumulo(terreno, ctx: dict, fasce_km=FASCE_PREDEFINITE) -> dict:
    t0 = time.perf_counter()
    fasce = fasce_valide(fasce_km)
    r_m = fasce[-1] * 1000.0
    t3035 = in_metri(terreno)
    out = {"fasce_km": fasce, "disponibile": False, "fasce": [], "impianti": [], "indici": {}, "licenza": "",
           "nota": "", "fonti": [], "progetti_iter": None, "cabina_primaria": None}
    imp, info = _impianti(t3035, ctx, r_m)
    out["progetti_iter"] = progetti_iter(t3035, ctx, fasce[-1])
    if ctx and ctx.get("cabine"):
        out["cabina_primaria"] = distanza_cabina(terreno, ctx["cabine"])
    if not info:
        out["nota"] = NOTA_MANCA
        return out
    validi = [x for x in imp if not x.get("doppione")]
    validi.sort(key=lambda x: (x["distanza_m"], -x["superficie_m2"]))
    for f in fasce:
        zona = t3035.buffer(f * 1000, 32)
        dentro = [x for x in validi if x["distanza_m"] <= f * 1000]
        o = _somma([x for x in dentro if x["fonte"] == "osm"], zona)
        t = _somma([x for x in dentro if x["fonte"] == "tzsam"], zona)
        tot = {"n": o["n"] + t["n"], "ettari": round(o["ettari"] + t["ettari"], 2),
               "mwp_stimati": round(o["mwp_stimati"] + t["mwp_stimati"], 2),
               "quota_superficie_pct": round(100 * (o["_area_in"] + t["_area_in"]) / zona.area, 3)}
        for d in (o, t):
            d.pop("_area_in")
        out["fasce"].append({"km": f, "osm": o, "tzsam_solo": t, "totale": tot,
                             "area_fascia_km2": round(zona.area / 1e6, 2)})
    con_tz = (any(f["tzsam_solo"]["n"] for f in out["fasce"])
              or any(x.get("anno_fonte") == "tzsam" for x in validi if x["distanza_m"] <= r_m))   # epoca da TZ-SAM
    out["disponibile"] = True
    out["licenza"] = LICENZA_OSM + (" + " + LICENZA_TZSAM if con_tz else "")
    note = [NOTA_TZSAM] if con_tz else []
    if "osm" not in info:
        note.append(f"archivio OpenStreetMap: {NOTA_MANCA}")
    if "tzsam" not in info:
        note.append("archivio TZ-SAM non presente: solo OpenStreetMap")
    out["nota"] = "; ".join(note)
    ultima = out["fasce"][-1]
    s_i = float((ctx or {}).get("superficie_m2") or t3035.area)
    sovr = sum(x["_g"].intersection(t3035).area for x in validi if x["sovrapposto"])
    ipc_d = ipc_puglia(t3035, s_i, [x["_g"] for x in validi], ctx)
    tot = ultima["totale"]
    out["indici"] = {
        "area_studio_km2": ultima["area_fascia_km2"], "quota_superficie_pct": tot["quota_superficie_pct"],
        "mwp_km2": round(tot["mwp_stimati"] / ultima["area_fascia_km2"], 3) if ultima["area_fascia_km2"] else None,
        "superficie_media_ha": round(tot["ettari"] / tot["n"], 2) if tot["n"] else None,
        "mwp_medi": round(tot["mwp_stimati"] / tot["n"], 2) if tot["n"] else None,
        "impianti_sovrapposti": sum(1 for x in validi if x["sovrapposto"]),
        "superficie_sovrapposta_m2": round(sovr, 0),
        "ipc_puglia": ipc_d,
    }
    out["impianti"] = [{k: v for k, v in x.items() if not k.startswith("_") and k != "doppione"}
                       for x in validi[:MAX_ELENCO]]
    out["elenco_troncato"] = len(validi) > MAX_ELENCO
    for fonte, i in info.items():
        out["fonti"].append({"fonte": i.get("fonte", ""), "licenza": i.get("licenza", ""),
                             "attribuzione": i.get("attribuzione", ""), "edizione": i.get("edizione", ""),
                             "modifiche": i.get("modifiche", ""), "usata": fonte == "osm" or con_tz})
    densita = next((i.get("densita_mwp_ha") for i in info.values() if i.get("densita_mwp_ha")), "?")
    out["metodo"] = (f"impianti a terra ≥ 2.000 m²; potenza stimata = superficie × densità per epoca (MWp/ha) {densita}; "
                     "distanza minima dal bordo del terreno; un impianto TZ-SAM sovrapposto a uno OSM conta una volta "
                     "con area OSM; se OSM non ha l'anno, l'epoca è quella di TZ-SAM")
    if out["progetti_iter"] and out["progetti_iter"].get("fonte"):
        out["fonti"].append({"fonte": out["progetti_iter"]["fonte"], "licenza": out["progetti_iter"]["licenza"],
                             "attribuzione": out["progetti_iter"]["fonte"], "edizione": out["progetti_iter"]["data"],
                             "usata": True})
    out["tempo_s"] = round(time.perf_counter() - t0, 3)
    return out


ANAGRAFE_PUGLIA = "impianti_fer_puglia.sqlite"
CATEGORIE_DOMINIO = ("realizzato", "autorizzato", "in_valutazione")


def _anagrafe_puglia(ctx: dict, t3035, r_m: float) -> dict[str, list]:
    """Poligoni dell'anagrafe FER della Puglia (archivio solo per elaborazioni) entro r_m, per categoria, in EPSG:3035."""
    p = _archivio((ctx or {}).get("dati"), ANAGRAFE_PUGLIA)
    out: dict[str, list] = {c: [] for c in CATEGORIE_DOMINIO}
    if p is None:
        return out
    from .archivio import cerca
    for g, _nome, tipo, _a in cerca(p, _riquadro(t3035, r_m)):
        if tipo in out:
            gm = in_metri(g)
            if shapely.distance(gm, t3035) <= r_m:
                out[tipo].append(gm)
    return out


def ipc_puglia(t3035, s_i: float, realizzati: list, ctx: dict | None = None) -> dict:
    """IPC indicativo del Criterio A (vedi la nota in testa al modulo). `realizzati`: poligoni EPSG:3035 degli impianti
    esistenti (OSM e solo TZ-SAM, già senza doppioni). Le superfici si uniscono (nessun doppio conteggio tra fonti) e
    si toglie la parte sul terreno in valutazione."""
    r_ava = 6 * math.sqrt(s_i / math.pi) if s_i > 0 else 0.0
    ava = t3035.centroid.buffer(r_ava, 64)
    pu = _anagrafe_puglia(ctx or {}, t3035, r_ava)
    fuori = ava.difference(t3035)
    vicini = [g for g in realizzati if shapely.distance(g, ava) == 0]
    parti, gia = {}, None
    for cat, gs in (("realizzato", vicini + pu["realizzato"]), ("autorizzato", pu["autorizzato"]),
                    ("in_valutazione", pu["in_valutazione"])):
        u = shapely.union_all(gs).intersection(fuori) if gs else shapely.Polygon()
        if gia is not None and not u.is_empty:
            u = u.difference(gia)
        parti[cat] = float(u.area)
        gia = u if gia is None else shapely.union_all([gia, u])
    s_it = sum(parti.values())
    area = float(ava.area)
    ipc = 100 * s_it / area if area else None
    con = 100 * (s_it + s_i) / area if area else None
    anagrafe = any(pu.values()) or _archivio((ctx or {}).get("dati"), ANAGRAFE_PUGLIA) is not None
    nota = ("indicativo: AVA senza togliere le aree non idonee (l'IPC vero è più alto); S_IT = impianti realizzati "
            "(OpenStreetMap e TZ-SAM)" + (" più quelli realizzati, autorizzati e in valutazione dell'anagrafe FER della Puglia"
                                          if anagrafe else ", senza gli autorizzati e quelli in autorizzazione") +
            ", senza l'impianto in valutazione (come negli stralci della D.D. 162/2014 nelle relazioni di VIA; il testo sul "
            "BURP non è stato letto); la regola vale per i progetti in Puglia")
    return {"valore": round(ipc, 2) if ipc is not None else None, "soglia": SOGLIA_IPC,
            "supera": bool(ipc is not None and ipc > SOGLIA_IPC),
            "valore_con_progetto": round(con, 2) if con is not None else None,
            "supera_con_progetto": bool(con is not None and con > SOGLIA_IPC),
            "r_ava_m": round(r_ava, 0), "ava_m2": round(area, 0), "s_i_m2": round(s_i, 0), "s_it_m2": round(s_it, 0),
            "s_it_per_categoria_m2": {k: round(v, 0) for k, v in parti.items()}, "anagrafe_puglia": anagrafe,
            "norma": NORMA_IPC, "applicabile": str((ctx or {}).get("regione") or "").lower() == "puglia", "nota": nota}


def radar(terreno, ctx: dict, raggio_km: float = 30) -> dict:
    """Compatibilità col § 7 del contratto: `cumulo` con le fasce 1, 3, 5, 10, 20, 30 km fino al raggio (1–50 km)."""
    r = max(1.0, min(FASCIA_MAX_KM, float(raggio_km or 30)))
    return cumulo(terreno, ctx, [f for f in FASCE_RADAR if f < r] + [r])


def strato_mappa(terreno, ctx: dict, fasce_km=FASCE_PREDEFINITE, semplifica_gradi: float = 0.00002) -> dict:
    """{"osm": FeatureCollection, "tzsam": FeatureCollection, "fasce_km"} degli impianti dentro la fascia più ampia,
    separati per fonte, ciascuno con la sua attribuzione. In «tzsam» solo gli impianti che non sono già in OSM (come nei
    conteggi), con la nota NC e le modifiche fatte ai dati. Collezioni vuote se l'archivio manca."""
    fasce = fasce_valide(fasce_km)
    t3035 = in_metri(terreno)
    imp, info = _impianti(t3035, ctx, fasce[-1] * 1000.0)
    out = {}
    for fonte in ("osm", "tzsam"):
        i = info.get(fonte, {})
        feats = []
        for x in imp:
            if x["fonte"] != fonte or x.get("doppione"):
                continue
            g = x["_g4"].simplify(semplifica_gradi, preserve_topology=True) if semplifica_gradi else x["_g4"]
            feats.append({"type": "Feature", "geometry": shapely.geometry.mapping(g),
                          "properties": {"id": x["id"], "nome": x["nome"], "distanza_m": x["distanza_m"],
                                         "superficie_m2": x["superficie_m2"], "mwp_stimati": x["mwp_stimati"],
                                         "anno": x["anno"], "fonte": "OpenStreetMap" if fonte == "osm" else "TZ-SAM"}})
        fc = {"type": "FeatureCollection", "features": feats, "fonte": i.get("fonte", ""),
              "licenza": LICENZA_OSM if fonte == "osm" else LICENZA_TZSAM,
              "attribuzione": i.get("attribuzione", ""), "edizione": i.get("edizione", ""), "disponibile": bool(i)}
        if fonte == "tzsam":
            fc["nota"] = NOTA_TZSAM
            fc["modifiche"] = i.get("modifiche") or MODIFICHE_TZSAM
        out[fonte] = fc
    out["fasce_km"] = fasce
    return out


def distanza_cabina(terreno, cabine) -> dict | None:
    """Cabina primaria più vicina al terreno (distanza minima dal bordo, EPSG:3035).

    `cabine`: elenco di dict con almeno `lon`, `lat` (WGS84) e, se ci sono, `nome`, `codice`, `gestore`, `fonte`…
    (li passa chi le legge, l'agente E da `servizio/rete.py` e dal raccordo delle cabine). Tutti i campi della cabina
    tornano nella risposta, più `distanza_m`; None se l'elenco è vuoto o senza coordinate valide."""
    t = in_metri(terreno)
    valide = [c for c in (cabine or []) if c.get("lon") is not None and c.get("lat") is not None]
    if not valide:
        return None
    punti = in_metri(shapely.points([[float(c["lon"]), float(c["lat"])] for c in valide]))
    d = shapely.distance(punti, t)
    i = int(d.argmin())
    return {**valide[i], "distanza_m": round(float(d[i]), 0)}


def progetti_iter(t3035, ctx: dict, raggio_km: float) -> dict | None:
    """Progetti FV in iter di connessione (Econnextion, Terna) nei comuni toccati dal cerchio: solo numeri aggregati
    (nessuna riga del file); None se manca l'archivio (che sta solo sul server)."""
    arch = _archivio((ctx or {}).get("dati"), "econnextion.sqlite")
    if arch is None:
        return None
    from .econnextion import ORDINE_STATI, PESI_STATO
    cerchio = t3035.buffer(raggio_km * 1000.0, 32)
    x0, y0, x1, y1 = _riquadro(t3035, raggio_km * 1000.0)
    con = sqlite3.connect(f"file:{arch}?mode=ro", uri=True)
    try:
        info = {k: v for k, v in con.execute("SELECT chiave, valore FROM info")}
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
                s = stati.setdefault(stato, {"stato": stato, "mw_comuni": 0.0, "mw_quota": 0.0,
                                             "peso": PESI_STATO.get(stato, 0)})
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
    """Esito § 4 per il registro (strato «impianti_fv_osm», che vale per i due archivi; effetto «informa»): impianti
    sovrapposti al terreno o entro 3 km."""
    r = cumulo(terreno, ctx, (ctx or {}).get("fasce_cumulo_km") or FASCE_PREDEFINITE)
    base = {"strato": ID_OSM, "nome": "Impianti FV a terra esistenti (cumulo: OpenStreetMap + solo TZ-SAM)", "gruppo": "cumulo", "effetto": "informa",
            "norma": "D.Lgs. 152/2006 all. VII (impatti cumulativi); " + NORMA_IPC.split(",")[0]}
    if not r["disponibile"]:
        return [{**base, "esito": "non_disponibile", "area_m2": 0, "quota": 0, "distanza_m": None, "elementi": [],
                 "fonte": "", "licenza": "", "anno": "", "nota": r["nota"]}]
    vicini = r["impianti"]
    dmin = vicini[0]["distanza_m"] if vicini else None
    esito = "interferenza" if dmin == 0 else ("vicino" if dmin is not None and dmin <= 3000 else "nessuna")
    sovr = float(r["indici"].get("superficie_sovrapposta_m2") or 0)
    sup = float((ctx or {}).get("superficie_m2") or in_metri(terreno).area or 1)
    ult = r["fasce"][-1]
    nota = f"{ult['totale']['n']} impianti entro {ult['km']:g} km, {ult['totale']['mwp_stimati']:.0f} MWp stimati"
    if r["nota"]:
        nota += "; " + r["nota"]
    fonti = [f for f in r["fonti"] if f.get("usata") and "Terna" not in f["fonte"]]
    return [{**base, "esito": esito, "area_m2": sovr, "quota": round(min(1.0, sovr / sup), 4), "distanza_m": dmin,
             "elementi": [{"nome": x["nome"], "tipo": "fv_terra", "distanza_m": x["distanza_m"],
                           "area_m2": x["superficie_m2"]} for x in vicini[:10]],
             "fonte": " + ".join(f["fonte"] for f in fonti), "licenza": r["licenza"],
             "anno": next((f["edizione"][:4] for f in fonti if f.get("edizione")), ""), "nota": nota}]
