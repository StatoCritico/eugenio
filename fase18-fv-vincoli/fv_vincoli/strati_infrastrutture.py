"""Strati delle infrastrutture per le aree idonee (fase 18, agente C, 30/11/2026).

Da OpenStreetMap (ODbL 1.0, «© contributori OpenStreetMap»), estratto Italia di Geofabrik filtrato sull'host con
pyosmium, oppure da Overpass per un riquadro di prova (istanza ovp.dresel.systems: overpass-api.de dal server non
risponde). Strati (un archivio `<id>.sqlite` ciascuno, formato del § 2 del contratto):

  autostrade          highway=motorway (tipo «autostrada» con sigla A…, «raccordo» RA…, «altra_autostrada»),
                      motorway_link («svincolo»), aree di servizio («area_autostradale»)      art. 11-bis c. 1 lett. e, l n. 2
  strade_principali   highway=trunk («superstrada» se a carreggiate separate con ≥ 2 corsie, altrimenti
                      «extraurbana_principale»)                                                L.R. Piemonte 15/2026 art. 4 d
  ferrovie            railway=rail/narrow_gauge («linea»), disused/abandoned («linea_dismessa»),
                      landuse=railway («area_ferroviaria»)                                     lett. e; DPR 753/1980 art. 49
  zone_industriali    landuse=industrial («industriale»), commercial e retail («commerciale»)   lett. l n. 4
  stabilimenti        man_made=works («stabilimento»), centrali non rinnovabili («centrale»),
                      impianti di trattamento rifiuti («trattamento_rifiuti»)                  lett. l n. 1 (+ 350 m)
  aeroporti           aeroway=aerodrome («aeroporto», «militare», «aviosuperficie»)              lett. f
  discariche          landuse=landfill («discarica»)                                           lett. d
  servizio_idrico     man_made=wastewater_plant («depuratore»), water_works («potabilizzatore»)  lett. l n. 7
  stazioni_elettriche power=substation ≥ 40 kV («cabina_primaria», «stazione_rtn»)             leggi regionali (Sicilia,
                                                                                               Liguria, Puglia)
  linee_elettriche_at power=line e power=cable ≥ 40 kV («linea_at» 40–150 kV, «linea_aat» ≥ 220 kV, «cavo_at»)
                      (tappa 1, 01/12/2026: segnala, per servitù di elettrodotto, DPA e distanze CEI 11-4)
  reticolo_polizia_idraulica
                      waterway=river («fiume»), stream («torrente_rio»), canal («canale»), drain e ditch solo se hanno
                      un nome («canale_minore»), alvei (natural=water + water=river/canal, waterway=riverbank: «alveo»);
                      esclusi i tratti intubati (tunnel=culvert/yes/flooded, location=underground)
                      (18/12/2026: segnala, prudente condiziona per decisione di Paolo del 18/12; fascia di 10 m,
                      R.D. 523/1904 art. 96 lett. f; stesso giro del PBF)

OpenStreetMap dà la geometria, non la titolarità né la destinazione urbanistica: per questo le regole che usano questi
strati (regole_idonee.toml) hanno quasi tutte affidabilità «media» e danno «da verificare».

Sull'host:
    python -m fv_vincoli scarica --modulo strati_infrastrutture            (scarica l'estratto Geofabrik e costruisce)
    python -m fv_vincoli costruisci --modulo strati_infrastrutture         (con FV_VINCOLI_PBF=/percorso/italy.osm.pbf)
    python -m fv_vincoli.strati_infrastrutture overpass --bbox 12.50 43.98 12.62 44.08 --dest /tmp/prova
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import math
import os
import re
import shutil
import sqlite3
import sys
import tomllib
import urllib.parse
import urllib.request
from collections.abc import Iterable, Iterator
from pathlib import Path

import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

log = logging.getLogger(__name__)

QUI = Path(__file__).resolve().parent
REGISTRO = QUI / "registro.toml"
REGOLE = QUI / "regole_idonee.toml"
MODULO = "strati_infrastrutture"
URL_GEOFABRIK = "https://download.geofabrik.de/europe/italy/italy-latest.osm.pbf"   # 20/12/2026: indirizzo nuovo (il vecchio risponde 301)
URL_OVERPASS = "https://ovp.dresel.systems/api/interpreter"
LICENZA = "ODbL 1.0"
ATTRIBUZIONE = "© contributori OpenStreetMap (ODbL 1.0), www.openstreetmap.org/copyright"
UA = "EuGEnio-fv-vincoli/1.0 (https://eugenio.statocritico.it)"
DATI = Path(os.environ.get("FV_VINCOLI_DATI") or (Path(os.environ.get("DATI", "/srv/energia/dati")) / "fv_vincoli"))
TEMPORANEI = Path(os.environ.get("FV_VINCOLI_TMP", "/srv/lavoro/fv_vincoli_tmp"))

STRATI = ("autostrade", "strade_principali", "ferrovie", "zone_industriali", "stabilimenti", "aeroporti", "discariche",
          "servizio_idrico", "stazioni_elettriche", "linee_elettriche_at", "linee_elettriche_mt",
          "reticolo_polizia_idraulica")
NOMI = {"autostrade": "Autostrade (OpenStreetMap)", "strade_principali": "Superstrade e strade extraurbane principali (OpenStreetMap)",
        "ferrovie": "Ferrovie e aree ferroviarie (OpenStreetMap)",
        "zone_industriali": "Zone industriali, artigianali e commerciali (OpenStreetMap)",
        "stabilimenti": "Stabilimenti e impianti industriali (OpenStreetMap)", "aeroporti": "Aeroporti (OpenStreetMap)",
        "discariche": "Discariche (OpenStreetMap)", "servizio_idrico": "Impianti del servizio idrico (OpenStreetMap)",
        "stazioni_elettriche": "Cabine primarie e stazioni elettriche (OpenStreetMap)",
        "linee_elettriche_at": "Linee elettriche ad alta tensione (OpenStreetMap)",
        "linee_elettriche_mt": "Linee elettriche aeree di media tensione (OpenStreetMap)",
        "reticolo_polizia_idraulica": "Corsi d'acqua e fascia di polizia idraulica di 10 m (OpenStreetMap)"}

# filtro dei tag per il PBF: (chiave, valore)
FILTRO = [("highway", v) for v in ("motorway", "motorway_link", "trunk", "services", "rest_area")] + \
    [("railway", v) for v in ("rail", "narrow_gauge", "disused", "abandoned")] + \
    [("landuse", v) for v in ("railway", "industrial", "commercial", "retail", "landfill")] + \
    [("man_made", v) for v in ("works", "wastewater_plant", "water_works")] + \
    [("power", "plant"), ("power", "substation"), ("power", "line"), ("power", "minor_line"), ("power", "cable"),
     ("aeroway", "aerodrome"),
     ("amenity", "waste_disposal"), ("industrial", "waste_handling")] + \
    [("waterway", v) for v in ("river", "stream", "canal", "drain", "ditch", "riverbank")] + \
    [("water", v) for v in ("river", "canal")]       # reticolo_polizia_idraulica (18/12/2026), stesso giro del PBF

# Reticolo per la polizia idraulica (18/12/2026, agente nazionale-reticolo). Scelte motivate:
#  * river, stream e canal sì: sono i «fiumi, torrenti, rivi … e canali» dell'art. 96 del R.D. 523/1904 (le acque
#    superficiali sono pubbliche: D.Lgs. 152/2006 art. 144);
#  * drain e ditch solo se hanno un nome: senza nome sono quasi sempre fossi interpoderali privati (a Rimini 313 drain di
#    cui 283 con nome, e quelli con nome sono gli scoli dei Consorzi di bonifica, es. «Mavone grande», che il DBTR
#    regionale porta come corso d'acqua); per i canali di bonifica valgono le distanze del R.D. 368/1904 art. 133;
#  * esclusi i tratti intubati o sotterranei (tunnel=culvert/yes/flooded, location=underground): l'art. 96 parla di
#    sponde e argini, che un tratto tombinato non ha (la tombinatura resta demaniale: lo dice la nota).
WATERWAY_RETICOLO = {"river": "fiume", "stream": "torrente_rio", "canal": "canale"}
WATERWAY_CON_NOME = {"drain": "canale_minore", "ditch": "canale_minore"}
TUNNEL_ESCLUSI = {"culvert", "yes", "flooded"}


def tipo_reticolo(t: dict, forma: str) -> str | None:
    """Tipo dello strato reticolo_polizia_idraulica per un oggetto OSM (None se non ne fa parte)."""
    if str(t.get("tunnel") or "").lower() in TUNNEL_ESCLUSI or str(t.get("location") or "").lower() == "underground":
        return None
    w = t.get("waterway")
    if forma == "linea":
        if w in WATERWAY_RETICOLO:
            return WATERWAY_RETICOLO[w]
        if w in WATERWAY_CON_NOME and (t.get("name") or "").strip():
            return WATERWAY_CON_NOME[w]
        return None
    if forma == "area" and (w == "riverbank" or (t.get("natural") == "water" and t.get("water") in ("river", "canal"))):
        return "alveo"
    return None


RINNOVABILI = {"solar", "wind", "hydro", "biomass", "biogas", "geothermal", "tidal", "wave", "biofuel", "photovoltaic"}
_RE_A = re.compile(r"(^|[;\s])A\s?\d", re.I)
_RE_RA = re.compile(r"(^|[;\s])RA\s?\d", re.I)


# ------------------------------------------------------------------------------------------------ classificazione
def _kv(tags: dict, k: str) -> float | None:
    """Tensione massima in kV dal tag voltage («132000;20000» → 132)."""
    vals = []
    for x in str(tags.get(k) or "").replace(",", ";").split(";"):
        x = x.strip()
        if x.isdigit():
            vals.append(int(x) / 1000)
    return max(vals) if vals else None


def _intero(x) -> int | None:
    try:
        return int(str(x).split(";")[0].strip())
    except (TypeError, ValueError):
        return None


def classifica_tag(tags: dict, forma: str) -> list[tuple[str, str]]:
    """(strato, tipo) per un oggetto OSM. `forma`: «linea» (way aperta o chiusa lineare), «area» (poligono), «punto»."""
    t = {k: str(v) for k, v in (tags or {}).items()}
    out: list[tuple[str, str]] = []
    hw, rw, lu, mm = t.get("highway"), t.get("railway"), t.get("landuse"), t.get("man_made")
    if forma == "linea":
        if hw == "motorway":
            ref = t.get("ref", "")
            out.append(("autostrade", "autostrada" if _RE_A.search(ref) else "raccordo" if _RE_RA.search(ref)
                        else "altra_autostrada"))
        elif hw == "motorway_link":
            out.append(("autostrade", "svincolo"))
        elif hw == "trunk":
            corsie = _intero(t.get("lanes"))
            separata = t.get("oneway") in ("yes", "-1", "true", "1")
            out.append(("strade_principali", "superstrada" if separata and (corsie or 0) >= 2 else "extraurbana_principale"))
        if rw in ("rail", "narrow_gauge") and t.get("usage") not in ("tourism", "military"):
            out.append(("ferrovie", "linea"))
        elif rw in ("disused", "abandoned"):
            out.append(("ferrovie", "linea_dismessa"))
        if t.get("power") in ("line", "cable"):
            kv = _kv(t, "voltage")
            terna = "terna" in (t.get("operator", "") + t.get("owner", "")).lower()
            # la tensione decide la classe; il gestore Terna conta solo se la tensione manca (Terna ha anche linee a
            # 132 kV: prova del 01/12/2026 a Rimini, «Linea 352» e «Santarcangelo-Unicem»)
            if t.get("power") == "cable" and (kv or 0) >= 40:
                out.append(("linee_elettriche_at", "cavo_at"))
            elif t.get("power") == "line" and kv is not None and kv >= 220:
                out.append(("linee_elettriche_at", "linea_aat"))
            elif t.get("power") == "line" and ((kv is not None and kv >= 40) or (kv is None and terna)):
                out.append(("linee_elettriche_at", "linea_at"))
            elif t.get("power") == "line" and kv is not None and kv >= 1:
                out.append(("linee_elettriche_mt", "linea_mt"))          # power=line sotto 40 kV (04/12/2026)
        # linee MT aeree (04/12/2026, confronto AUSL: CSI segnava la fascia dei «tralicci MT» che EuGEnio non vedeva).
        # Le linee in cavo (interrato o elicord) non hanno fascia: power=cable sotto 40 kV resta fuori.
        if t.get("power") == "minor_line":
            kv = _kv(t, "voltage")
            if kv is None or 1 <= kv < 40:
                out.append(("linee_elettriche_mt", "linea_mt"))
        tr = tipo_reticolo(t, "linea")
        if tr:
            out.append(("reticolo_polizia_idraulica", tr))
        return out
    if forma == "area":
        if hw in ("services", "rest_area"):
            out.append(("autostrade", "area_autostradale"))
        if lu == "railway":
            out.append(("ferrovie", "area_ferroviaria"))
        if lu == "industrial":
            out.append(("zone_industriali", "industriale"))
        elif lu in ("commercial", "retail"):
            out.append(("zone_industriali", "commerciale"))
        if mm == "works":
            out.append(("stabilimenti", "stabilimento"))
        if t.get("power") == "plant":
            fonte = {x.strip() for x in (t.get("plant:source") or t.get("generator:source") or "").split(";") if x.strip()}
            if fonte and not fonte & RINNOVABILI:
                out.append(("stabilimenti", "centrale"))
        if t.get("industrial") == "waste_handling" or t.get("amenity") == "waste_disposal":
            out.append(("stabilimenti", "trattamento_rifiuti"))
        if lu == "landfill":
            out.append(("discariche", "discarica"))
        if mm == "wastewater_plant":
            out.append(("servizio_idrico", "depuratore"))
        elif mm == "water_works":
            out.append(("servizio_idrico", "potabilizzatore"))
        if tipo_reticolo(t, "area"):
            out.append(("reticolo_polizia_idraulica", "alveo"))
    if forma in ("area", "punto"):
        if t.get("aeroway") == "aerodrome":
            tipo_a = (t.get("aerodrome:type") or t.get("aerodrome") or "").lower()
            if "military" in tipo_a or t.get("military") or t.get("landuse") == "military":
                out.append(("aeroporti", "militare"))
            elif tipo_a in ("international", "regional", "public", "airport") or t.get("iata"):
                out.append(("aeroporti", "aeroporto"))
            else:
                out.append(("aeroporti", "aviosuperficie"))
        if t.get("power") == "substation":
            kv = _kv(t, "voltage")
            sub = t.get("substation", "")
            terna = "terna" in (t.get("operator", "") + t.get("owner", "")).lower()
            if sub in ("traction", "minor_distribution", "industrial", "converter"):
                pass
            elif terna or (kv is not None and kv >= 220):
                out.append(("stazioni_elettriche", "stazione_rtn"))
            elif kv is not None and kv >= 40:
                out.append(("stazioni_elettriche", "cabina_primaria"))
    return out


def nome_osm(tags: dict) -> str:
    n = tags.get("name") or tags.get("official_name") or ""
    ref = tags.get("ref") or ""
    if ref and ref not in n:
        n = f"{ref} {n}".strip()
    return n[:160]


def attributi_osm(tags: dict, osm_id: str) -> dict:
    tenere = ("ref", "operator", "owner", "lanes", "oneway", "usage", "service", "voltage", "substation", "aerodrome:type",
              "iata", "icao", "plant:source", "product", "landuse", "man_made", "start_date", "end_date",
              "waterway", "water", "intermittent", "tunnel")
    return {"osm": osm_id, **{k: tags[k] for k in tenere if tags.get(k)}}


# ------------------------------------------------------------------------------------------------ lettura del PBF
def filtra_pbf(pbf: Path, uscita: Path) -> Path:
    """Estratto ridotto con i soli oggetti utili e i nodi/way che servono a costruirli (pyosmium BackReferenceWriter)."""
    import osmium
    uscita.parent.mkdir(parents=True, exist_ok=True)
    if uscita.exists():
        uscita.unlink()
    with osmium.BackReferenceWriter(str(uscita), ref_src=str(pbf), overwrite=True) as w:
        for o in osmium.FileProcessor(str(pbf)).with_filter(osmium.filter.TagFilter(*FILTRO)):
            w.add(o)
    return uscita


def oggetti_pbf(pbf: Path) -> Iterator[tuple[dict, str, object, str]]:
    """(tag, forma, geometria shapely 4326, id OSM) dagli oggetti dell'estratto (già filtrato)."""
    import osmium
    from shapely import wkb as swkb
    fab = osmium.geom.WKBFactory()
    for o in osmium.FileProcessor(str(pbf)).with_locations().with_areas():
        try:
            tags = {t.k: t.v for t in o.tags}
            if not tags:
                continue
            if o.is_area():
                if not classifica_tag(tags, "area") and not classifica_tag(tags, "punto"):
                    continue
                g = swkb.loads(fab.create_multipolygon(o), hex=True)
                yield tags, "area", g, f"{'w' if o.from_way() else 'r'}{o.orig_id()}"
            elif o.is_way():
                if not classifica_tag(tags, "linea"):
                    continue
                g = swkb.loads(fab.create_linestring(o), hex=True)
                yield tags, "linea", g, f"w{o.id}"
            elif o.is_node():
                if not classifica_tag(tags, "punto"):
                    continue
                yield tags, "punto", Point(o.location.lon, o.location.lat), f"n{o.id}"
        except Exception as e:   # noqa: BLE001  (geometrie rotte di OSM: si salta l'oggetto)
            log.debug("oggetto OSM saltato: %s", e)


# ------------------------------------------------------------------------------------------------ Overpass (prove)
def query_overpass(bbox: tuple[float, float, float, float]) -> str:
    o, s, e, n = bbox
    b = f"{s},{o},{n},{e}"
    parti = []
    for k, v in FILTRO:
        parti.append(f'nwr["{k}"="{v}"]({b});')
    return f"[out:json][timeout:120];({''.join(parti)});out geom;"


def scarica_overpass(bbox, url: str = URL_OVERPASS, timeout: float = 180) -> dict:
    dati = urllib.parse.urlencode({"data": query_overpass(bbox)}).encode()
    req = urllib.request.Request(url, data=dati, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _anelli(membri: list[dict], ruolo: str) -> list:
    linee = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in membri
             if m.get("type") == "way" and m.get("role", "outer") in (ruolo, "" if ruolo == "outer" else ruolo)
             and len(m.get("geometry") or []) >= 2]
    return list(polygonize(unary_union(linee))) if linee else []


def oggetti_overpass(d: dict) -> Iterator[tuple[dict, str, object, str]]:
    """(tag, forma, geometria, id) dalla risposta JSON di Overpass (`out geom`)."""
    for el in d.get("elements", []):
        tags = el.get("tags") or {}
        if not tags:
            continue
        tid = {"node": "n", "way": "w", "relation": "r"}[el["type"]] + str(el["id"])
        try:
            if el["type"] == "node":
                if classifica_tag(tags, "punto"):
                    yield tags, "punto", Point(el["lon"], el["lat"]), tid
            elif el["type"] == "way":
                pts = [(p["lon"], p["lat"]) for p in el.get("geometry") or []]
                if len(pts) < 2:
                    continue
                chiusa = len(pts) >= 4 and pts[0] == pts[-1]
                if classifica_tag(tags, "linea"):
                    yield tags, "linea", LineString(pts), tid
                if chiusa and (classifica_tag(tags, "area") or classifica_tag(tags, "punto")):
                    yield tags, "area", shapely.make_valid(Polygon(pts)), tid
            elif el["type"] == "relation" and tags.get("type") in ("multipolygon", "boundary"):
                if not (classifica_tag(tags, "area") or classifica_tag(tags, "punto")):
                    continue
                esterni = _anelli(el.get("members") or [], "outer")
                interni = _anelli(el.get("members") or [], "inner")
                if not esterni:
                    continue
                g = unary_union(esterni)
                if interni:
                    g = g.difference(unary_union(interni))
                yield tags, "area", shapely.make_valid(g), tid
        except Exception as e:   # noqa: BLE001
            log.debug("elemento Overpass saltato: %s", e)


# ------------------------------------------------------------------------------------------------ archivi
def _scrivi_archivio_locale(percorso: Path, info: dict, elementi: Iterable) -> int:
    """Ripiego se `archivio.py` (agente E) non c'è: stesso formato del § 2, senza spezzare i poligoni."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(f".{percorso.name}.tmp{os.getpid()}")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.execute("CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)")
    db.execute("CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT)")
    db.execute("CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy)")
    n = 0
    for g, nome, tipo, attr in elementi:
        if g is None or g.is_empty:
            continue
        g = g if g.is_valid else shapely.make_valid(g)
        n += 1
        o, s, e, nn = g.bounds
        db.execute("INSERT INTO elementi VALUES (?,?,?,?,?)", (n, shapely.to_wkb(g), nome, tipo, json.dumps(attr or {}, ensure_ascii=False)))
        db.execute("INSERT INTO elementi_rt VALUES (?,?,?,?,?)", (n, o, e, s, nn))
    meta = {"versione_formato": "1", "data_costruzione": dt.date.today().isoformat(), **info, "n_elementi": n}
    db.executemany("INSERT OR REPLACE INTO info VALUES (?,?)", [(k, str(v)) for k, v in meta.items()])
    db.commit()
    db.close()
    os.replace(tmp, percorso)
    return n


def _cerca_locale(percorso: Path, bbox) -> list[tuple]:
    o, s, e, n = bbox
    db = sqlite3.connect(f"file:{percorso}?mode=ro&immutable=1", uri=True)
    try:
        righe = db.execute("SELECT x.wkb, x.nome, x.tipo, x.attributi FROM elementi_rt r JOIN elementi x ON x.id = r.id "
                           "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?", (e, o, n, s)).fetchall()
    finally:
        db.close()
    return [(shapely.from_wkb(w), nome, tipo, json.loads(a) if a else {}) for w, nome, tipo, a in righe]


def _archivio():
    """Funzioni comuni dell'agente E se ci sono, altrimenti i ripieghi locali."""
    try:
        from . import archivio as A
        return A.scrivi_archivio, A.cerca
    except ImportError:
        return _scrivi_archivio_locale, _cerca_locale


def costruisci_da_oggetti(oggetti: Iterable[tuple[dict, str, object, str]], dest: Path, fonte: str, url: str,
                          edizione: str, strati: Iterable[str] = STRATI) -> dict:
    """Scrive un archivio per strato. Le geometrie sono già in EPSG:4326."""
    scrivi, _ = _archivio()
    per_strato: dict[str, list] = {s: [] for s in strati}
    for tags, forma, g, oid in oggetti:
        forme = [forma] + (["punto"] if forma == "area" else [])
        visti = set()
        for f in forme:
            for sid, tipo in classifica_tag(tags, f):
                if sid in per_strato and (sid, tipo) not in visti:
                    visti.add((sid, tipo))
                    # il reticolo ha centinaia di migliaia di vie in Italia: in memoria come WKB (meno della metà)
                    per_strato[sid].append((shapely.to_wkb(g) if sid in COMPATTI else g, nome_osm(tags), tipo,
                                            attributi_osm(tags, oid)))
    if "autostrade" in per_strato:
        per_strato["autostrade"] = solo_aree_autostradali(per_strato["autostrade"])
    esito = {}
    for sid, els in per_strato.items():
        info = {"id": sid, "nome": NOMI[sid], "fonte": fonte, "url": url, "licenza": LICENZA,
                "attribuzione": ATTRIBUZIONE, "anno": edizione[:4], "edizione": edizione, "copertura": "nazionale"}
        if sid in COMPATTI:
            els = ((shapely.from_wkb(g) if isinstance(g, bytes) else g, n, t, a) for g, n, t, a in els)
        esito[sid] = scrivi(Path(dest) / f"{sid}.sqlite", info, els)
    leggimi = Path(dest) / "LEGGIMI_ODbL_infrastrutture.txt"
    leggimi.write_text(
        "Archivi " + ", ".join(f"{s}.sqlite" for s in STRATI) + "\n"
        f"Banca dati derivata da OpenStreetMap ({fonte}, edizione {edizione}).\n{ATTRIBUZIONE}\n"
        "Licenza: Open Database License 1.0 (https://opendatacommons.org/licenses/odbl/1-0/): chi la riusa deve citare la "
        "fonte e ridistribuire le versioni modificate con la stessa licenza.\n", encoding="utf-8")
    return esito


COMPATTI = {"reticolo_polizia_idraulica"}      # strati tenuti in memoria come WKB durante la costruzione
AREA_AUTOSTRADALE_M = 100.0     # un'area di servizio è «autostradale» solo se tocca (quasi) un'autostrada o uno svincolo


def solo_aree_autostradali(elementi: list[tuple], entro_m: float = AREA_AUTOSTRADALE_M) -> list[tuple]:
    """Toglie le aree di servizio (highway=services/rest_area) che non stanno lungo un'autostrada: in OSM lo stesso tag
    si usa anche per i distributori e le aree di sosta delle strade statali (prova del 01/12/2026 sulla Murgia: due
    «aree autostradali» sulla SS 96 ad Altamura, a 9 km dalla prima autostrada), e la lett. e dell'art. 11-bis c. 1 vale
    solo per i siti autostradali."""
    linee = [g for g, _n, tipo, _a in elementi if tipo != "area_autostradale" and g is not None and not g.is_empty]
    if not linee:
        return [e for e in elementi if e[2] != "area_autostradale"]
    albero = shapely.STRtree(linee)
    tenuti = []
    for e in elementi:
        if e[2] != "area_autostradale":
            tenuti.append(e)
            continue
        g_m = _in_metri(e[0])
        o, s_, est, n = _bbox_allargato(e[0], entro_m)
        vicine = [linee[int(i)] for i in albero.query(shapely.box(o, s_, est, n))]
        if any(g_m.distance(_in_metri(x)) <= entro_m for x in vicine):
            tenuti.append(e)
    return tenuti


def _scarica_file(url: str, dest: Path) -> Path:
    """Scarica in `.part` e rinomina; se il file c'è già con la stessa dimensione non lo riscarica."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            dim = int(r.headers.get("Content-Length") or 0)
    except OSError:
        dim = 0
    if dest.exists() and dim and dest.stat().st_size == dim:
        return dest
    part = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=600) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 22)
    os.replace(part, dest)
    return dest


def _senza_doppioni(flussi: Iterable[Iterator[tuple]]) -> Iterator[tuple]:
    """Oggetti di più estratti uno dopo l'altro, una volta sola per id OSM (le vie a cavallo dei confini regionali
    stanno in tutti e due gli estratti)."""
    visti: set[tuple[str, str]] = set()
    for flusso in flussi:
        for tags, forma, g, oid in flusso:
            if (oid, forma) in visti:
                continue
            visti.add((oid, forma))
            yield tags, forma, g, oid


def costruisci(dest: Path, pbf: Path | list | None = None, tmp: Path | None = None,
               strati: Iterable[str] | None = None) -> dict:
    """Archivi dall'estratto PBF (`pbf` o FV_VINCOLI_PBF; anche più estratti, es. regionali di openstreetmap.fr, letti
    uno dopo l'altro senza doppioni: nella variabile separati da «:»). I temporanei vanno in `tmp` e si cancellano.
    `strati`: solo questi archivi (18/12/2026, es. il solo reticolo_polizia_idraulica senza rifare gli altri)."""
    strati = tuple(strati or STRATI)
    ignoti = [x for x in strati if x not in STRATI]
    if ignoti:
        return {"errore": f"strati sconosciuti: {', '.join(ignoti)}"}
    if isinstance(pbf, (list, tuple)):
        pbfs = [Path(x) for x in pbf]
    else:
        pbfs = [Path(x) for x in str(pbf or os.environ.get("FV_VINCOLI_PBF") or "").split(":") if x]
    if not pbfs or not all(x.is_file() for x in pbfs):
        return {"errore": "estratto PBF non trovato: indica FV_VINCOLI_PBF o usa «scarica»"}
    tmp = Path(tmp or TEMPORANEI)
    ridotti = [tmp / f"infrastrutture_filtrato_{i}.osm.pbf" for i in range(len(pbfs))]
    # 20/12/2026: data letta prima del filtro (un estratto cancellato durante il filtro non ferma più la costruzione)
    edizione = dt.date.fromtimestamp(max(x.stat().st_mtime for x in pbfs)).isoformat()
    try:
        for x, r in zip(pbfs, ridotti):
            log.info("filtro %s → %s", x, r)
            filtra_pbf(x, r)
        fonte = ("OpenStreetMap, estratto Italia di Geofabrik" if len(pbfs) == 1 and "italy" in pbfs[0].name
                 else "OpenStreetMap, estratti " + ", ".join(x.name.split("-latest")[0] for x in pbfs))
        esito = costruisci_da_oggetti(_senza_doppioni(oggetti_pbf(r) for r in ridotti), Path(dest), fonte,
                                      URL_GEOFABRIK, edizione, strati)
    finally:
        for r in ridotti:
            r.unlink(missing_ok=True)
    return esito


def scarica(dest: Path, tieni_pbf: bool = False) -> dict:
    """Scarica l'estratto Italia di Geofabrik (~2 GB) nei temporanei, costruisce gli archivi e cancella l'estratto."""
    pbf = Path(os.environ.get("FV_VINCOLI_PBF") or "")
    if pbf.is_file():
        return costruisci(dest, pbf)
    pbf = TEMPORANEI / "italy-latest.osm.pbf"
    TEMPORANEI.mkdir(parents=True, exist_ok=True)
    with _uno_alla_volta(TEMPORANEI / "italy-latest.osm.pbf.blocco"):
        try:
            _scarica_file(URL_GEOFABRIK, pbf)
            return costruisci(dest, pbf)
        finally:
            if not tieni_pbf:
                pbf.unlink(missing_ok=True)


class GiaInCorso(RuntimeError):
    """Un altro «scarica» lavora già sulla stessa cartella dei temporanei."""


class _uno_alla_volta:
    """(20/12/2026) Blocco sul file: due «scarica» lanciati insieme sulla stessa cartella si cancellavano a vicenda
    l'estratto (19-20/12 sul server). Il secondo si ferma subito con un messaggio; il blocco cade da sé se il processo
    muore."""

    def __init__(self, percorso: Path):
        self.percorso = Path(percorso)
        self.f = None

    def __enter__(self):
        import fcntl
        self.f = open(self.percorso, "a+")
        try:
            fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.f.close()
            raise GiaInCorso(f"un altro scaricamento OpenStreetMap usa già {self.percorso.parent}: aspetta che finisca "
                             "o usa un'altra cartella con FV_VINCOLI_TMP") from None
        return self

    def __exit__(self, *_):
        import fcntl
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()
        self.percorso.unlink(missing_ok=True)
        return False


def costruisci_overpass(bbox, dest: Path, url: str = URL_OVERPASS, risposta: dict | None = None) -> dict:
    """Archivi di prova per un riquadro, da Overpass (o da una risposta già salvata)."""
    d = risposta if risposta is not None else scarica_overpass(bbox, url)
    ed = (d.get("osm3s") or {}).get("timestamp_osm_base", "")[:10] or dt.date.today().isoformat()
    return costruisci_da_oggetti(oggetti_overpass(d), Path(dest), f"OpenStreetMap, Overpass ({urllib.parse.urlparse(url).netloc})",
                                 url, ed)


# ------------------------------------------------------------------------------------------------ valutazione
_A_3035 = None


def _in_metri(g):
    global _A_3035
    if _A_3035 is None:
        from pyproj import Transformer
        _A_3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    import numpy as np

    def _t(c):
        x, y = _A_3035.transform(c[:, 0], c[:, 1])
        return np.column_stack([x, y])
    return shapely.transform(g, _t)


def _bbox_allargato(g, metri: float):
    o, s, e, n = g.bounds
    lat = (s + n) / 2
    dy = metri / 110_574.0
    dx = metri / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    return o - dx, s - dy, e + dx, n + dy


def miei_strati(percorso: Path | None = None) -> list[dict]:
    p = Path(percorso or REGISTRO)
    d = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return [s for s in d.get("strato", []) if s.get("modulo") == MODULO]


def combinazioni(percorso_regole: Path | None = None) -> dict[str, set]:
    """Per ogni strato, le coppie (distanza in m, tipi) che le regole chiedono: si calcolano come `fasce`."""
    p = Path(percorso_regole or REGOLE)
    d = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    out: dict[str, set] = {}
    for r in d.get("regola", []):
        c = r.get("condizione") or {}
        if not c.get("strato"):
            continue
        tipi = tuple(sorted(c["tipi"])) if c.get("tipi") else None
        m = 0.0 if c.get("dentro") else float(c.get("entro_m") or 0)
        out.setdefault(c["strato"], set()).add((m, tipi))
        if c.get("oltre_m"):
            out[c["strato"]].add((float(c["oltre_m"]), tipi))
    return out


def fasce(terreno, elementi: list[tuple], combinazioni_strato: Iterable[tuple]) -> list[dict]:
    """Quota del terreno entro ogni distanza (con i soli elementi dei tipi indicati) e distanza minima."""
    t_m = _in_metri(terreno)
    sup = t_m.area or 1.0
    geo = [(_in_metri(g), tipo) for g, _n, tipo, _a in elementi if g is not None and not g.is_empty]
    out = []
    for m, tipi in sorted(combinazioni_strato, key=lambda x: (x[0], x[1] or ())):
        sel = [g for g, tipo in geo if not tipi or tipo in tipi]
        if not sel:
            out.append({"m": m, "tipi": list(tipi) if tipi else None, "quota": 0.0, "distanza_m": None})
            continue
        u = shapely.union_all(sel)
        zona = u.buffer(m, quad_segs=16) if m > 0 else u
        q = float(t_m.intersection(zona).area) / sup if zona.intersects(t_m) else 0.0
        out.append({"m": m, "tipi": list(tipi) if tipi else None, "quota": round(min(1.0, q), 4),
                    "distanza_m": round(float(t_m.distance(u)), 1)})
    return out


def _esito_base(strato: dict, terreno, ctx: dict, elementi: list[tuple], info: dict) -> dict:
    """Esito § 4 (stessa logica di archivio.valuta_strato, per gli strati di questo modulo)."""
    vicino = float(strato.get("vicino_m") or 0)
    t_m = _in_metri(terreno)
    sup = t_m.area or 1.0
    per_nome, coperti, dmin = {}, [], None
    for g, nome, tipo, _a in elementi:
        g_m = _in_metri(g)
        d = float(t_m.distance(g_m))
        if d > max(vicino, 0.01):
            continue
        parte = t_m.intersection(g_m) if g_m.intersects(t_m) else None
        a = float(parte.area) if parte is not None and not parte.is_empty else 0.0
        if a > 0:
            coperti.append(parte)
        x = per_nome.setdefault((nome or "", tipo or ""), {"nome": nome or "", "tipo": tipo or "", "distanza_m": d, "area_m2": 0.0})
        x["distanza_m"] = min(x["distanza_m"], d)
        x["area_m2"] += a
        dmin = d if dmin is None else min(dmin, d)
    a = float(shapely.union_all(coperti).area) if coperti else 0.0
    esito = "nessuna" if dmin is None else ("interferenza" if dmin <= 0.01 else "vicino")
    return {"strato": strato["id"], "nome": strato.get("nome", strato["id"]), "gruppo": strato.get("gruppo"),
            "effetto": strato.get("effetto"), "esito": esito, "area_m2": round(a, 1), "quota": round(min(1.0, a / sup), 4),
            "distanza_m": None if dmin is None else round(dmin, 1),
            "elementi": [{**x, "distanza_m": round(x["distanza_m"], 1), "area_m2": round(x["area_m2"], 1)}
                         for x in sorted(per_nome.values(), key=lambda v: (v["distanza_m"], -v["area_m2"]))][:10],
            "norma": strato.get("norma", ""), "fonte": strato.get("fonte", ""), "licenza": strato.get("licenza", ""),
            "anno": info.get("anno") or info.get("edizione") or "", "nota": ""}


def valuta(terreno, ctx: dict, strati: list[dict] | None = None) -> list[dict]:
    """Esiti (§ 4) degli strati di questo modulo, con `fasce`: [{m, tipi, quota, distanza_m}] per le distanze delle
    regole delle aree idonee. Archivio mancante → «non_disponibile»."""
    _, cerca = _archivio()
    dati = Path(ctx.get("dati") or DATI)
    comb = combinazioni()
    out = []
    for s in (strati if strati is not None else miei_strati()):
        p = dati / f"{s['id']}.sqlite"
        if not p.exists():
            out.append({"strato": s["id"], "nome": s.get("nome", s["id"]), "gruppo": s.get("gruppo"),
                        "effetto": s.get("effetto"), "esito": "non_disponibile", "area_m2": 0.0, "quota": 0.0,
                        "distanza_m": None, "elementi": [], "norma": s.get("norma", ""), "fonte": s.get("fonte", ""),
                        "licenza": s.get("licenza", ""), "anno": "", "nota": "archivio non ancora preparato sul server"})
            continue
        try:
            db = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
            info = dict(db.execute("SELECT chiave, valore FROM info").fetchall())
            db.close()
            cs = comb.get(s["id"], set())
            raggio = max([float(s.get("vicino_m") or 0)] + [m for m, _t in cs]) + 10
            elementi = cerca(p, _bbox_allargato(terreno, raggio))
        except (sqlite3.Error, ValueError) as e:
            out.append({"strato": s["id"], "nome": s.get("nome", s["id"]), "gruppo": s.get("gruppo"), "effetto": s.get("effetto"),
                        "esito": "non_disponibile", "area_m2": 0.0, "quota": 0.0, "distanza_m": None, "elementi": [],
                        "norma": s.get("norma", ""), "fonte": s.get("fonte", ""), "licenza": s.get("licenza", ""),
                        "anno": "", "nota": f"archivio non leggibile ({e.__class__.__name__})"})
            continue
        if s["id"] in CON_FASCIA:
            out.append(esito_reticolo(s, terreno, ctx))
            continue
        e = _esito_base(s, terreno, ctx, elementi, info)
        e["fasce"] = fasce(terreno, elementi, cs)
        out.append(e)
    return out


# Strati di questo modulo valutati con la fascia del registro (archivio.valuta_strato: «fascia» e `_geom`), non con
# `_esito_base`, che guarda solo la distanza (18/12/2026: reticolo_polizia_idraulica).
CON_FASCIA = {"reticolo_polizia_idraulica"}
NOTA_RETICOLO = (
    "Fascia di 10 m per lato (R.D. 523/1904 art. 96 lett. f: distanza minima delle costruzioni e degli scavi; 4 m per "
    "piantagioni e movimenti di terra), misurata qui dal tracciato di OpenStreetMap, che è indicativo: la norma la misura "
    "dal piede dell'argine o dal ciglio della sponda, e la fascia vera dipende dal reticolo ufficiale (Regione, Consorzio "
    "di bonifica per i canali: R.D. 368/1904 art. 133) e dal sedime demaniale catastale; i regolamenti locali possono "
    "darne una diversa. Non sono considerati i tratti tombinati, che restano demaniali.")


def esito_reticolo(strato: dict, terreno, ctx: dict) -> dict:
    """Esito del reticolo per la polizia idraulica: fascia del registro (10 m) e nota sul tracciato indicativo."""
    from .archivio import valuta_strato
    e = valuta_strato(strato, terreno, ctx)
    if e.get("esito") in ("interferenza", "fascia", "vicino"):
        e["nota"] = (e.get("nota", "") + ". " if e.get("nota") else "") + NOTA_RETICOLO
    e.setdefault("fasce", [])
    return e


# ------------------------------------------------------------------------------------------------ riga di comando
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fv_vincoli.strati_infrastrutture", description=__doc__.split("\n")[0])
    s = p.add_subparsers(dest="comando", required=True)
    a = s.add_parser("scarica", help="estratto Geofabrik Italia → archivi")
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--tieni-pbf", action="store_true")
    b = s.add_parser("costruisci", help="da un PBF già scaricato")
    b.add_argument("--pbf", type=Path, nargs="+", required=True, help="uno o più estratti (es. regionali)")
    b.add_argument("--dest", type=Path, default=DATI)
    b.add_argument("--solo", nargs="+", default=None, help="solo questi archivi (es. reticolo_polizia_idraulica)")
    c = s.add_parser("overpass", help="riquadro di prova da Overpass")
    c.add_argument("--bbox", type=float, nargs=4, required=True, metavar=("OVEST", "SUD", "EST", "NORD"))
    c.add_argument("--dest", type=Path, required=True)
    c.add_argument("--url", default=URL_OVERPASS)
    x = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if x.comando == "scarica":
        try:
            r = scarica(x.dest, x.tieni_pbf)
        except GiaInCorso as e:
            r = {"errore": str(e)}
    elif x.comando == "costruisci":
        r = costruisci(x.dest, x.pbf, strati=x.solo)
    else:
        r = costruisci_overpass(tuple(x.bbox), x.dest, x.url)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 1 if isinstance(r, dict) and r.get("errore") else 0   # 20/12/2026: uscita 1 con un errore


if __name__ == "__main__":
    sys.exit(main())
