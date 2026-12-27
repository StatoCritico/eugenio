"""«Cosa c'è intorno?»: impianti FV a terra già realizzati per fasce di distanza scelte dall'utente (agente E, 30/11/2026).

Decisioni di Paolo del 30/11/2026 (20:00) sul cumulo:
  * OpenStreetMap (ODbL) e TZ-SAM (CC BY-NC 4.0) in **due archivi separati** (`impianti_fv_osm.sqlite`,
    `impianti_fv_tzsam.sqlite`, formato § 2 del contratto); i numeri aggregati si **sommano senza doppioni**: un impianto
    TZ-SAM che si sovrappone a uno OSM conta una volta (quello OSM);
  * niente «radar» come quello del post: le **distanze in km le sceglie l'utente** (predefinite 1, 3, 5, 10, 20; al più 50
    km e 8 fasce); la valutazione dà per ogni fascia **numero, ettari e MWp stimati**; gli impianti nel cerchio sono uno
    **strato accendibile** della mappa (OSM e TZ-SAM come strati distinti, con le attribuzioni; TZ-SAM con la nota «CC BY-NC
    4.0, uso non commerciale»), letto dalla rotta /api/fv-vincoli/strati.

    cumulo_fasce(terreno, ctx, fasce_km) -> dict

Se il modulo `cumulo` (agente D, rifatto il 30/11 sera) espone `cumulo(terreno, ctx, fasce_km)` si usa quello e la sua
uscita (per fascia `osm`, `tzsam_solo`, `totale`) si traduce nel formato di qui con `da_cumulo_d` (adattatore semplice);
se espone `per_fasce` (stesso formato di qui) si usa quello; altrimenti il calcolo è qui, sugli archivi del § 2 (ripiego
da togliere quando il modulo di D è unito). Per compatibilità con il primo archivio unito dell'agente D
(`impianti_fv.sqlite`), se quello OSM manca si legge quello come OSM (gli impianti con la sola fonte «tzsam» negli attributi
contano come TZ-SAM).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import shapely
import shapely.geometry

from .archivio import bbox_allargato, in_metri, leggi_info

FASCE_KM = (1.0, 3.0, 5.0, 10.0, 20.0)
FASCE_MAX_KM = 50.0
FASCE_MAX_N = 8
DENSITA_MWP_HA = 0.5          # se l'archivio non ha la potenza stimata (D: 0,45 entro il 2017, 0,65 dal 2018, 0,50 senza anno)
NOTA_NC = "include dati TZ-SAM (TransitionZero), CC BY-NC 4.0, uso non commerciale"
NOTA_MANCA = "archivio non ancora preparato sul server"

# archivi del cumulo: se il registro ha uno strato con lo stesso id (lo aggiunge l'agente D) vale quello del registro
ARCHIVI = {
    "impianti_fv_osm": {
        "id": "impianti_fv_osm", "nome": "Impianti FV a terra esistenti – OpenStreetMap", "sigla": "OSM", "gruppo": "cumulo",
        "effetto": "informa", "fonte": "OpenStreetMap", "licenza": "ODbL 1.0", "mostrabile": True,
        "url": "https://www.openstreetmap.org/copyright",
        "attribuzione": "© contributori OpenStreetMap (ODbL 1.0)", "nota": "",
    },
    "impianti_fv_tzsam": {
        "id": "impianti_fv_tzsam", "nome": "Impianti FV a terra esistenti – TZ-SAM", "sigla": "TZ-SAM", "gruppo": "cumulo",
        "effetto": "informa", "fonte": "TransitionZero Solar Asset Mapper (TZ-SAM)", "licenza": "CC BY-NC 4.0",
        "mostrabile": True, "url": "https://www.transitionzero.org/products/solar-asset-mapper",
        "attribuzione": "TZ-SAM © TransitionZero (CC BY-NC 4.0, uso non commerciale)", "nota": "CC BY-NC 4.0, uso non commerciale",
        # condizioni d'uso CC BY: dire se e come i dati sono stati modificati (vale quella scritta nell'archivio, se c'è)
        "modifiche": ("dati modificati da EuGEnio: ritaglio sull'Italia, geometrie convertite e semplificate per la mappa, "
                      "potenza stimata dalla superficie, impianti già in OpenStreetMap esclusi dai conteggi"),
    },
}
UNITO = "impianti_fv"        # archivio unito del primo ramo dell'agente D (letto come OSM se quello OSM manca)


def fasce_valide(valori=None) -> list[float]:
    """Fasce in km ordinate, senza doppioni, tra 0,1 e 50 km, al più 8 (le più vicine); predefinite 1, 3, 5, 10, 20.
    ValueError se un valore non è un numero o è fuori dall'intervallo."""
    if valori is None or (isinstance(valori, (list, tuple)) and not valori):
        return list(FASCE_KM)
    if isinstance(valori, str):
        valori = [x for x in valori.replace(";", ",").split(",") if x.strip()]
    out = set()
    for v in valori:
        try:
            x = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
        except (TypeError, ValueError):
            raise ValueError(f"fascia del cumulo non valida: «{v}»") from None
        if not 0.1 <= x <= FASCE_MAX_KM:
            raise ValueError(f"le fasce del cumulo vanno da 0,1 a {FASCE_MAX_KM:g} km")
        out.add(round(x, 2))
    return sorted(out)[:FASCE_MAX_N]


def archivi(strati: list[dict] | None = None) -> dict:
    """Descrizione degli archivi del cumulo (registro se c'è, altrimenti i valori di ARCHIVI)."""
    per_id = {s["id"]: s for s in (strati or [])}
    return {k: {**v, **{x: per_id[k][x] for x in ("nome", "fonte", "licenza", "attribuzione", "url", "mostrabile")
                         if per_id.get(k, {}).get(x) not in (None, "")}} for k, v in ARCHIVI.items()}


def _leggi(percorso: Path, bbox) -> list[tuple]:
    db = sqlite3.connect(f"file:{percorso}?mode=ro&immutable=1", uri=True)
    try:
        return db.execute(
            "SELECT e.id, e.wkb, e.nome, e.attributi FROM elementi e JOIN elementi_rt r ON e.id = r.id "
            "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?",
            (bbox[2], bbox[0], bbox[3], bbox[1])).fetchall()
    finally:
        db.close()


def _impianti(righe: list[tuple], fonte: str, t_m, raggio_m: float) -> list[dict]:
    """Impianti entro il raggio: un elemento per impianto (i pezzi su griglia dello stesso impianto, se ci sono, si uniscono
    per id di origine negli attributi `rif`/`id_origine` o per nome+tipo uguale e geometrie che si toccano)."""
    if not righe:
        return []
    geoms = in_metri(shapely.from_wkb([r[1] for r in righe]))
    dist = shapely.distance(geoms, t_m)
    out: dict = {}
    for (iid, _w, nome, attr), g, d in zip(righe, geoms, dist):
        if d > raggio_m:
            continue
        a = json.loads(attr or "{}") if isinstance(attr, str) else (attr or {})
        f = fonte
        fs = a.get("fonti")
        if fonte == "osm" and isinstance(fs, (list, dict)) and fs and "osm" not in fs:
            f = "tzsam" if "tzsam" in fs else fonte          # archivio unito: impianti visti solo da TZ-SAM
        chiave = (f, str(a.get("id_origine") or a.get("rif") or f"#{iid}"))
        x = out.get(chiave)
        if x is None:
            out[chiave] = {"fonte": f, "geom": g, "distanza_m": float(d), "nome": nome or "",
                           "mwp": float(a["mwp_stimati"]) if a.get("mwp_stimati") not in (None, "") else None,
                           "area_attr": float(a["area_m2"]) if a.get("area_m2") not in (None, "") else None,
                           "anno": int(a["anno"]) if str(a.get("anno") or "").isdigit() else None}
        else:
            x["geom"] = x["geom"].union(g)
            x["distanza_m"] = min(x["distanza_m"], float(d))
    for x in out.values():
        area = x["area_attr"] or float(x["geom"].area)
        x["area_m2"] = area
        if x["mwp"] is None:
            x["mwp"] = area / 10000 * DENSITA_MWP_HA
    return list(out.values())


def da_cumulo_d(r: dict, fasce: list[float], strati: list[dict] | None = None, dati=None) -> dict:
    """Adattatore: uscita di `cumulo.cumulo` dell'agente D → formato di `cumulo_fasce` (quello che leggono pagina e PDF).
    Si tengono i numeri aggregati (mai l'elenco degli impianti: sulla mappa vanno come strati accendibili)."""
    arch = archivi(strati)
    dati = Path(dati or "")
    out = {"disponibile": bool(r.get("disponibile")), "fasce_km": r.get("fasce_km") or fasce, "raggio_km": max(fasce),
           "fasce": [], "archivi": [], "doppioni": None, "piu_vicino_m": None, "fonti": [], "nota": r.get("nota") or "",
           "nota_nc": "", "calcolo": "cumulo degli impianti esistenti", "metodo": r.get("metodo") or "",
           "licenza": r.get("licenza") or "", "indici": r.get("indici") or {}, "progetti_iter": r.get("progetti_iter")}
    for f in r.get("fasce") or []:
        o, t, tot = f.get("osm") or {}, f.get("tzsam_solo") or {}, f.get("totale") or {}
        out["fasce"].append({"km": f.get("km"), "n": int(tot.get("n") or 0), "n_osm": int(o.get("n") or 0),
                             "n_tzsam": int(t.get("n") or 0), "ettari": float(tot.get("ettari") or 0),
                             "mwp": float(tot.get("mwp_stimati") or 0),
                             "quota_superficie_pct": tot.get("quota_superficie_pct"), "area_fascia_km2": f.get("area_fascia_km2")})
    imp = r.get("impianti") or []
    if imp:
        out["piu_vicino_m"] = min(float(x.get("distanza_m") or 0) for x in imp)
    if any(f["n_tzsam"] for f in out["fasce"]) or "NC" in str(r.get("licenza") or ""):
        out["nota_nc"] = NOTA_NC
    for aid, a in arch.items():
        presente = (dati / f"{aid}.sqlite").exists()
        info = leggi_info(dati / f"{aid}.sqlite") if presente else {}
        out["archivi"].append({"id": aid, "nome": a["nome"], "sigla": a["sigla"], "licenza": a["licenza"],
                               "attribuzione": a["attribuzione"], "url": a.get("url", ""), "mostrabile": bool(a.get("mostrabile")),
                               "nota": a.get("nota", "") if presente else NOTA_MANCA, "disponibile": presente,
                               "archivio": aid, "edizione": info.get("edizione") or info.get("anno") or "",
                               "modifiche": info.get("modifiche") or a.get("modifiche", "")})
    for x in r.get("fonti") or []:
        if isinstance(x, dict) and x.get("usata", True):
            testo = x.get("attribuzione") or x.get("fonte") or ""
            if x.get("licenza") and x["licenza"] not in testo:
                testo += f" ({x['licenza']})"
            if x.get("modifiche"):
                testo += f"; {x['modifiche']}"
            if testo:
                out["fonti"].append({"testo": testo, "licenza": x.get("licenza", "")})
    if r.get("cabina_primaria"):
        out["cabina_primaria"] = r["cabina_primaria"]
    return out


def cumulo_fasce(terreno, ctx: dict, fasce_km=None, strati: list[dict] | None = None) -> dict:
    """Numeri aggregati per fascia (cumulativi: «entro k km» dal bordo del terreno) degli impianti FV a terra esistenti,
    OSM e TZ-SAM sommati senza doppioni."""
    from . import modulo
    fasce = fasce_valide(fasce_km)
    d = modulo("cumulo")
    f_d = getattr(d, "cumulo", None) if d else None
    if callable(f_d):
        r = f_d(terreno, ctx, fasce)
        if isinstance(r, dict):
            return da_cumulo_d(r, fasce, strati, (ctx or {}).get("dati"))
    f = getattr(d, "per_fasce", None) if d else None
    if callable(f):
        r = f(terreno, ctx, fasce)
        if isinstance(r, dict):
            return {**r, "fasce_km": r.get("fasce_km", fasce), "calcolo": r.get("calcolo", "cumulo.per_fasce")}
    arch = archivi(strati)
    dati = Path((ctx or {}).get("dati") or "")
    raggio_m = max(fasce) * 1000.0
    out = {"disponibile": False, "fasce_km": fasce, "raggio_km": max(fasce), "fasce": [], "archivi": [], "doppioni": 0,
           "piu_vicino_m": None, "fonti": [], "nota": "", "nota_nc": "", "calcolo": "intorno.cumulo_fasce",
           "metodo": ("impianti FV a terra già realizzati con distanza minima dal bordo del terreno entro la fascia; OSM e "
                      "TZ-SAM letti da archivi separati e sommati senza doppioni (un impianto TZ-SAM che si sovrappone a uno "
                      f"OSM conta una volta); potenza stimata dalla superficie (in mancanza: {DENSITA_MWP_HA:g} MWp/ha); se OSM non "
                      "ha l'anno, l'epoca è quella di TZ-SAM")}
    t_m = in_metri(terreno)
    bbox = bbox_allargato(terreno, raggio_m + 50)
    per_fonte: dict[str, list[dict]] = {"osm": [], "tzsam": []}
    for aid, fonte in (("impianti_fv_osm", "osm"), ("impianti_fv_tzsam", "tzsam")):
        a = arch[aid]
        p = dati / f"{aid}.sqlite"
        usato = aid
        if not p.exists() and fonte == "osm" and (dati / f"{UNITO}.sqlite").exists():
            p, usato = dati / f"{UNITO}.sqlite", UNITO
        voce = {"id": aid, "nome": a["nome"], "sigla": a["sigla"], "licenza": a["licenza"], "attribuzione": a["attribuzione"],
                "url": a.get("url", ""), "mostrabile": bool(a.get("mostrabile")), "nota": a.get("nota", ""),
                "disponibile": p.exists(), "archivio": usato, "modifiche": a.get("modifiche", "")}
        if p.exists():
            info = leggi_info(p)
            voce["modifiche"] = info.get("modifiche") or voce["modifiche"]
            voce["edizione"] = info.get("edizione") or info.get("anno") or ""
            voce["data"] = info.get("data_costruzione", "")
            try:
                per = _impianti(_leggi(p, bbox), fonte, t_m, raggio_m)
            except sqlite3.Error as e:
                voce["disponibile"] = False
                voce["nota"] = f"archivio non leggibile ({e.__class__.__name__})"
                per = []
            for x in per:
                per_fonte[x["fonte"]].append(x)
        else:
            voce["nota"] = NOTA_MANCA
        out["archivi"].append(voce)
    osm, tz = per_fonte["osm"], per_fonte["tzsam"]
    # epoca degli impianti OSM senza anno dal poligono TZ-SAM che li ricopre (decisione di Paolo, 02/12/2026; come
    # cumulo._impianti): densità per epoca di impianti_fv invece di «anno ignoto», area OSM
    if osm and tz:
        from .impianti_fv import epoca_da_tzsam, mwp_stimati
        senza = [x for x in osm if x["anno"] is None]
        for x, e in zip(senza, epoca_da_tzsam([x["geom"] for x in senza], [t["geom"] for t in tz],
                                              [t["anno"] for t in tz])):
            if e is not None:
                x.update({"anno": e, "anno_fonte": "tzsam", "mwp": mwp_stimati(x["area_m2"], e)})
    # doppioni: un impianto TZ-SAM che si sovrappone (area comune > 0) a uno OSM conta una volta
    if osm and tz:
        albero = shapely.STRtree([x["geom"] for x in osm])
        tenuti = []
        for x in tz:
            sovr = any(x["geom"].intersection(osm[i]["geom"]).area > 0 for i in albero.query(x["geom"], predicate="intersects"))
            if sovr:
                out["doppioni"] += 1
            else:
                tenuti.append(x)
        tz = tenuti
    tutti = osm + tz
    out["disponibile"] = any(a["disponibile"] for a in out["archivi"])
    for k in fasce:
        dentro = [x for x in tutti if x["distanza_m"] <= k * 1000]
        out["fasce"].append({"km": k, "n": len(dentro), "n_osm": sum(x["fonte"] == "osm" for x in dentro),
                             "n_tzsam": sum(x["fonte"] == "tzsam" for x in dentro),
                             "ettari": round(sum(x["area_m2"] for x in dentro) / 10000, 2),
                             "mwp": round(sum(x["mwp"] for x in dentro), 2)})
    if tutti:
        out["piu_vicino_m"] = round(min(x["distanza_m"] for x in tutti))
        out["sovrapposti"] = sum(1 for x in tutti if x["distanza_m"] <= 0.01)
    if any(f["n_tzsam"] for f in out["fasce"]) or any(x.get("anno_fonte") == "tzsam" for x in osm):
        out["nota_nc"] = NOTA_NC                     # anche quando TZ-SAM ha dato solo l'epoca a impianti OSM
    out["osm_epoca_tzsam"] = sum(1 for x in osm if x.get("anno_fonte") == "tzsam")
    mancano = [a["sigla"] for a in out["archivi"] if not a["disponibile"]]
    if not out["disponibile"]:
        out["nota"] = f"censimento degli impianti esistenti: {NOTA_MANCA}"
    elif mancano:
        out["nota"] = f"archivio {', '.join(mancano)} {NOTA_MANCA}: i numeri contano solo l'altro"
    out["fonti"] = [{"testo": f"{a['nome']}: {a['attribuzione']}" + (f"; {a['modifiche']}" if a.get("modifiche") else ""),
                     "url": a.get("url", ""), "licenza": a["licenza"]} for a in out["archivi"] if a["disponibile"]]
    # cabina primaria più vicina anche senza il modulo dell'agente D (tappa 1, 01/12/2026: prima mancava in questo ripiego)
    cab = [c for c in (ctx or {}).get("cabine") or [] if c.get("lon") is not None and c.get("lat") is not None]
    if cab:
        dist = [(float(t_m.distance(in_metri(shapely.Point(c["lon"], c["lat"])))), i) for i, c in enumerate(cab)]
        d, i = min(dist)
        out["cabina_primaria"] = {**cab[i], "distanza_m": round(d)}
    return out


def impianti_mappa(terreno, ctx: dict, fasce_km=None, fonte: str = "osm", strati: list[dict] | None = None,
                   massimo: int = 6000) -> dict:
    """GeoJSON degli impianti FV esistenti di una fonte («osm» o «tzsam») dentro la fascia più lontana, per lo strato
    accendibile della mappa. Con il modulo dell'agente D si usa `cumulo.strato_mappa` (TZ-SAM senza gli impianti già in
    OSM, con licenza, attribuzione, nota NC e modifiche ai dati); altrimenti la lettura diretta dell'archivio."""
    from . import modulo
    if fonte not in ("osm", "tzsam"):
        raise ValueError("fonte: osm o tzsam")
    fasce = fasce_valide(fasce_km)
    aid = f"impianti_fv_{fonte}"
    a = archivi(strati)[aid]
    d = modulo("cumulo")
    f = getattr(d, "strato_mappa", None) if d else None
    if callable(f):
        r = f(terreno, ctx, fasce)
        fc = dict((r or {}).get(fonte) or {"type": "FeatureCollection", "features": []})
    else:
        dati = Path((ctx or {}).get("dati") or "")
        p = dati / f"{aid}.sqlite"
        fc = {"type": "FeatureCollection", "features": [], "disponibile": p.exists()}
        if p.exists():
            t_m = in_metri(terreno)
            for x in _impianti(_leggi(p, bbox_allargato(terreno, max(fasce) * 1000 + 50)), fonte, t_m, max(fasce) * 1000):
                if x["fonte"] != fonte:
                    continue
                from .archivio import in_gradi
                fc["features"].append({"type": "Feature", "geometry": shapely.geometry.mapping(
                    in_gradi(x["geom"]).simplify(0.00002, preserve_topology=True)),
                    "properties": {"nome": x["nome"], "distanza_m": round(x["distanza_m"]), "superficie_m2": round(x["area_m2"]),
                                   "mwp_stimati": round(x["mwp"], 3)}})
            fc["modifiche"] = leggi_info(p).get("modifiche") or a.get("modifiche", "")
    fc["features"] = fc.get("features", [])[:massimo]
    fc.update(strato=aid, nome=a["nome"], licenza=fc.get("licenza") or a["licenza"],
              attribuzione=fc.get("attribuzione") or a["attribuzione"], fasce_km=fasce)
    fc.setdefault("disponibile", True)
    if fonte == "tzsam":
        fc["nota"] = fc.get("nota") or NOTA_NC
        fc["modifiche"] = fc.get("modifiche") or a.get("modifiche", "")
    return fc
