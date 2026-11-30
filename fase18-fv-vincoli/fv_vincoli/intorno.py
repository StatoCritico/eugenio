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

Se il modulo `cumulo` (agente D) espone `per_fasce(terreno, ctx, fasce_km)` si usa quello (stesso formato di uscita);
altrimenti il calcolo è qui, sugli archivi del § 2. Per compatibilità con il primo archivio unito dell'agente D
(`impianti_fv.sqlite`), se quello OSM manca si legge quello come OSM (gli impianti con la sola fonte «tzsam» negli attributi
contano come TZ-SAM).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import shapely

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
                           "area_attr": float(a["area_m2"]) if a.get("area_m2") not in (None, "") else None}
        else:
            x["geom"] = x["geom"].union(g)
            x["distanza_m"] = min(x["distanza_m"], float(d))
    for x in out.values():
        area = x["area_attr"] or float(x["geom"].area)
        x["area_m2"] = area
        if x["mwp"] is None:
            x["mwp"] = area / 10000 * DENSITA_MWP_HA
    return list(out.values())


def cumulo_fasce(terreno, ctx: dict, fasce_km=None, strati: list[dict] | None = None) -> dict:
    """Numeri aggregati per fascia (cumulativi: «entro k km» dal bordo del terreno) degli impianti FV a terra esistenti,
    OSM e TZ-SAM sommati senza doppioni."""
    from . import modulo
    fasce = fasce_valide(fasce_km)
    d = modulo("cumulo")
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
                      f"OSM conta una volta); potenza stimata dalla superficie (in mancanza: {DENSITA_MWP_HA:g} MWp/ha)")}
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
                "disponibile": p.exists(), "archivio": usato}
        if p.exists():
            info = leggi_info(p)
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
    # doppioni: un impianto TZ-SAM che si sovrappone (area comune > 0) a uno OSM conta una volta
    osm, tz = per_fonte["osm"], per_fonte["tzsam"]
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
    if any(f["n_tzsam"] for f in out["fasce"]):
        out["nota_nc"] = NOTA_NC
    mancano = [a["sigla"] for a in out["archivi"] if not a["disponibile"]]
    if not out["disponibile"]:
        out["nota"] = f"censimento degli impianti esistenti: {NOTA_MANCA}"
    elif mancano:
        out["nota"] = f"archivio {', '.join(mancano)} {NOTA_MANCA}: i numeri contano solo l'altro"
    out["fonti"] = [{"testo": f"{a['nome']}: {a['attribuzione']}", "url": a.get("url", ""), "licenza": a["licenza"]}
                    for a in out["archivi"] if a["disponibile"]]
    return out
