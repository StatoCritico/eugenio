"""Impianti e derivazioni esistenti (agente D, 18/12/2026; § 2.3 del contratto).

Decisione di Paolo del 18/12/2026 (domanda 1 di 10): **unione di tutte le fonti**, compresi impianti dismessi e mulini di
OpenStreetMap; doppioni fusi per distanza e potenza; **copertura per regione** confrontata con il numero di impianti
idroelettrici di Terna; sotto `copertura_min` (70 %) un tratto senza impianti noti è «da verificare», non «libero».

Fonti (voci in `fonti.toml`):
  * **JRC Hydro-power plants database** (CC BY 4.0), CSV su GitHub a commit fisso (JRC_COMMIT): righe IT e dei paesi
    confinanti (CH, AT, FR, SI) entro `distanza_confine_km` dall'Italia; `dam_height_m` = salto nominale; le righe
    italiane a 0 MW («Contributo …») sono opere idrauliche, non centrali;
  * **GEM** (Global Hydropower Tracker, CC BY 4.0) dall'archivio della fase 18 (`gem_impianti.sqlite`, tipo «idro») o
    dai file Excel di GEM (lettore della fase 18);
  * **OpenStreetMap** (ODbL 1.0) da Overpass: centrali, generatori, dighe e traverse, mulini, impianti dismessi;
  * **IAR-HP** (Galletti et al., ESSD 2025, CC BY 4.0): serbatoi, prese e centrali collegati monte–valle;
  * **Italian Hydropower Programmable Plants Database v2** (Politecnico di Milano, CC BY 4.0);
  * **GSE Atlaimpianti**: lettore predisposto e spento («in attesa»: il servizio oggi non risponde).

IAR-HP e PoliMi: struttura controllata sui file veri il 18/12/2026. IAR-HP ha un lettore dedicato per IAR-HP.xlsx
(nodi del foglio «IAR-HP» uniti per ID_NODE ai fogli PLT_data, ITK_data, RES_data, Q_MEF, Q_RULE); PoliMi passa dal
lettore configurabile (liste di nomi in `regole.toml`), che si ferma e stampa le colonne trovate se mancano id o
coordinate. Nei tratti sottesi le prese si risalgono in catena (presa → presa → centrale) fino alla centrale precedente.

Due archivi, come la fase 18 separa OpenStreetMap (ODbL) dalle fonti CC BY:
  * `impianti.sqlite`      JRC, GEM, IAR-HP, PoliMi fusi (CC BY 4.0, mostrabile), più la tabella `copertura`;
  * `impianti_osm.sqlite`  OpenStreetMap (ODbL 1.0, mostrabile con «© contributori OpenStreetMap»); gli oggetti che sono
    doppioni di un impianto dell'altro archivio (o di un altro oggetto OSM) hanno `doppione_di` = sua `chiave`.
L'unione senza doppioni si fa alla lettura (`vicini`). Nella copertura si contano le centrali dell'unione.

Per lo scouting: `vicini(archivio, bbox)`, `copertura(archivio, regione)`, `esito_tratto(...)` e
`tratto_sotteso(rete, impianto)` / `sottesi(archivio, rete, bbox)` (tratti di fiume già derivati: con la presa vera di
IAR-HP «sotteso», con la presa stimata dalla quota «sotteso stimato»).
"""
from __future__ import annotations

import csv
import datetime as dt
import difflib
import io
import json
import logging
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from fnmatch import fnmatch
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely import wkb as swkb
from shapely.geometry import Point, mapping

from . import CARTELLA, DATI, LAVORO, sezione

log = logging.getLogger(__name__)

_A_3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)

ID = "impianti"
ID_OSM = "impianti_osm"
VERSIONE_FORMATO = "1"
TIPI = ("centrale", "presa", "restituzione", "serbatoio", "opera_idraulica", "sbarramento", "mulino", "dismesso")

JRC_REPO = "https://github.com/energy-modelling-toolkit/hydro-power-database"
JRC_COMMIT = "3e8a8378289679073208b39825a99de5ab8b05f5"      # 18/12/2026 (HEAD di master)
JRC_URL = (f"https://raw.githubusercontent.com/energy-modelling-toolkit/hydro-power-database/{JRC_COMMIT}"
           "/data/jrc-hydro-power-plant-database.csv")
PAESI_CONFINANTI = ("CH", "AT", "FR", "SI")
OVERPASS = ("https://ovp.dresel.systems/api/interpreter", "https://overpass-api.de/api/interpreter")
UA = "EuGEnio-fase19/1.0 (+https://eugenio.statocritico.it)"
TERNA_CSV = CARTELLA / "terna_impianti_idro_2025.csv"

LICENZA_CC = "CC BY 4.0"
LICENZA_OSM = "ODbL 1.0"
ATTRIBUZIONI = {
    "jrc": f"JRC Hydro-power plants database, European Commission – Joint Research Centre, CC BY 4.0 ({JRC_REPO}, "
           f"commit {JRC_COMMIT[:7]})",
    "gem": "Global Energy Monitor, Global Hydropower Tracker, CC BY 4.0",
    "osm": "© contributori OpenStreetMap, ODbL 1.0 (https://www.openstreetmap.org/copyright)",
    "iarhp": "Galletti, A., Zarghami Dastjerdi, S., Majone, B. (2025): Comprehensive inventory of large hydropower "
             "systems in the Italian Alpine Region (IAR-HP), Earth Syst. Sci. Data 17, 3353–3373, "
             "doi:10.5194/essd-17-3353-2025; dati doi:10.5281/zenodo.14040971, CC BY 4.0",
    "polimi": "Italian Hydropower Programmable Plants Database v2, Politecnico di Milano, doi:10.5281/zenodo.14006948, "
              "CC BY 4.0",
    "atlaimpianti": "GSE S.p.A., Atlaimpianti (riproduzione ammessa citando la fonte)",
    "rse": "Elaborazione di Ricerca sul Sistema Energetico – RSE S.p.A., Atlante Integrato, «Localizzazione degli "
           "impianti idroelettrici» (dati al 31/12/2024), CC BY 4.0 (https://atlanteintegrato.rse-web.it)",
    "arpae_er": "Arpae Emilia-Romagna – Osservatorio energia, «ENERGIA: Impianti idroelettrici» (impianti, derivazioni e condotte, "
                "servizio ENERGIAImpianti di servizi-gis.arpae.it), CC BY 4.0",
}
MODIFICHE = ("dati modificati da EuGEnio: tipi tradotti, posizioni approssimate segnate, doppioni fra le fonti fusi "
             "(distanza ≤ raggio_fusione_m e potenza entro la tolleranza, o nomi simili), regione aggiunta dalla posizione")

REGIONI = ("Piemonte", "Valle d'Aosta", "Lombardia", "Trentino-Alto Adige", "Veneto", "Friuli-Venezia Giulia", "Liguria",
           "Emilia-Romagna", "Toscana", "Umbria", "Marche", "Lazio", "Abruzzo", "Molise", "Campania", "Puglia",
           "Basilicata", "Calabria", "Sicilia", "Sardegna")


# ------------------------------------------------------------------------------------------------- parametri
def parametri(**sovrascritti) -> dict:
    """Sezione [impianti] di regole.toml (con i valori predefiniti)."""
    p = {"raggio_fusione_m": 1000.0, "tolleranza_potenza": 0.20, "somiglianza_nomi": 0.6,
         "raggio_senza_potenza_m": 150.0, "raggio_fusione_nomi_m": 10000.0, "somiglianza_nomi_lontani": 0.9,
         "raggio_generatore_m": 500.0, "distanza_confine_km": 20.0,
         "copertura_min": 0.70, "risalita_max_m": 15000.0, "raggio_aggancio_m": 500.0, "decimali_approssimata": 2,
         "priorita": ["arpae_er", "cat_bolzano", "cat_trento", "cat_liguria", "cat_piemonte", "cat_fvg", "cat_vda", "cat_milano", "cat_calabria", "cat_basilicata", "cat_toscana", "cat_veneto", "iarhp", "polimi", "rse", "jrc", "gem", "osm"], "parole_vuote": [],
         "iarhp": {}, "polimi": {}, "atlaimpianti": {"attivo": False}}
    p.update(sezione("impianti"))
    p.update({k: v for k, v in sovrascritti.items() if v is not None})
    return p


# ------------------------------------------------------------------------------------------------- utilità
def _num(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        x = float(v)
    else:
        s = str(v).strip().replace(" ", "")
        if not s or s.lower() in ("nan", "none", "null", "-", "na", "n/a"):
            return None
        if "," in s and "." not in s:
            s = s.replace(",", ".")
        try:
            x = float(s)
        except ValueError:
            return None
    return x if math.isfinite(x) else None


def _testo(v) -> str:
    s = "" if v is None else str(v).strip()
    return "" if s.lower() in ("nan", "none", "null") else s


def norma(s) -> str:
    """Minuscole, senza accenti e punteggiatura (per confrontare nomi e colonne)."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


PAROLE_VUOTE = {"centrale", "centrali", "idroelettrica", "idroelettrico", "idrolettrica", "impianto", "impianti", "di",
                "del", "della", "dello", "dei", "delle", "d", "da", "la", "il", "lo", "le", "ex", "hpp", "power", "plant",
                "station", "hydro", "hydroelectric", "hydropower", "kraftwerk", "kw", "wasserkraftwerk", "he", "up",
                "cen", "ug", "enel", "1", "2", "3", "4", "i", "ii", "iii", "e", "and", "of", "the", "mini", "micro"}


def _parole(nome: str, extra: Iterable[str] = ()) -> set[str]:
    vuote = PAROLE_VUOTE | {norma(x) for x in extra}
    return {w for w in norma(nome).split() if w not in vuote and len(w) > 1}


def somiglianza(a: str, b: str, extra: Iterable[str] = ()) -> float:
    """0–1: nomi uguali a meno delle parole generiche («centrale», «idroelettrica», …), una parte dell'altro, o simili
    lettera per lettera."""
    pa, pb = _parole(a, extra), _parole(b, extra)
    if not pa or not pb:
        return 0.0
    if pa <= pb or pb <= pa:
        return 1.0
    jac = len(pa & pb) / len(pa | pb)
    seq = difflib.SequenceMatcher(None, " ".join(sorted(pa)), " ".join(sorted(pb))).ratio()
    return max(jac, seq)


def _decimali(s: str) -> int:
    s = str(s).strip()
    if "e" in s.lower():
        return 9
    return len(s.split(".")[1].rstrip("0")) if "." in s else 0


def _xy(lon, lat):
    return _A_3035.transform(lon, lat)


def _potenza_osm(v) -> float | None:
    """«330 MW», «500 kW», «1,5 MW», «yes» → MW (None se non è un numero)."""
    s = _testo(v).lower().replace(",", ".")
    m = re.match(r"^\s*([0-9]*\.?[0-9]+)\s*(gw|mw|kw|w)?\b", s)
    if not m:
        return None
    x = float(m.group(1))
    u = m.group(2) or "mw"
    return x * {"gw": 1000.0, "mw": 1.0, "kw": 0.001, "w": 1e-6}[u]


TIPO_IMPIANTO = {"hror": "HROR", "hdam": "HDAM", "hphs": "HPHS", "run of river": "HROR", "run-of-river": "HROR",
                 "water-storage": "HDAM", "water storage": "HDAM", "conventional storage": "HDAM", "storage": "HDAM",
                 "reservoir": "HDAM", "water-pumped-storage": "HPHS", "pumped storage": "HPHS", "pumped-storage": "HPHS",
                 "run-of-the-river": "HROR", "fluente": "HROR", "bacino": "HDAM", "serbatoio": "HDAM",
                 "pompaggio": "HPHS", "pumping": "HPHS"}


def tipo_impianto(v) -> str | None:
    s = _testo(v).lower()
    if not s:
        return None
    if s in TIPO_IMPIANTO:
        return TIPO_IMPIANTO[s]
    for k, x in TIPO_IMPIANTO.items():
        if k in s:
            return x
    return None


def _elemento(fonte: str, id_fonte: str, tipo: str, lon: float, lat: float, nome: str = "", **attr) -> dict:
    a = {k: v for k, v in attr.items() if v not in (None, "", [], {})}
    return {"fonte": fonte, "id_fonte": str(id_fonte), "chiave": f"{fonte}:{id_fonte}", "tipo": tipo,
            "lon": float(lon), "lat": float(lat), "nome": nome or "", "attributi": a}


# ------------------------------------------------------------------------------------------------- regioni
def _chiave_regione(s: str) -> str:
    n = norma(str(s).split("/")[0])
    n = n.replace(" ", "")
    alias = {"valledaosta": "valledaosta", "valledaoste": "valledaosta", "trentinoaltoadige": "trentinoaltoadige",
             "trentinoaltoadigesudtirol": "trentinoaltoadige", "bolzano": "trentinoaltoadige",
             "provinciaautonomabolzano": "trentinoaltoadige", "trento": "trentinoaltoadige",
             "provinciaautonomatrento": "trentinoaltoadige", "friuliveneziagiulia": "friuliveneziagiulia",
             "emiliaromagna": "emiliaromagna"}
    return alias.get(n, n)


_CANONICHE = {_chiave_regione(r): r for r in REGIONI}


def nome_regione(s) -> str | None:
    """Nome canonico della regione (ISTAT «Valle d'Aosta/Vallée d'Aoste», Terna «Emilia Romagna», «Bolzano» → …)."""
    return _CANONICHE.get(_chiave_regione(s or ""))


def leggi_regioni(file: Path, campo: str | None = None) -> list[tuple[str, object]]:
    """[(nome canonico, poligono EPSG:4326)] da un file di confini regionali (GeoJSON letto con json; altri formati con
    pyogrio, riproiettati). `campo`: colonna del nome (predefinito: DEN_REG, DEN_REGIONE, regione, nome, name)."""
    file = Path(file)
    righe: list[tuple[dict, object]] = []
    if file.suffix.lower() in (".geojson", ".json"):
        d = json.loads(file.read_text(encoding="utf-8"))
        for f in d.get("features", []):
            righe.append((f.get("properties") or {}, shapely.geometry.shape(f["geometry"])))
    else:
        import pyogrio
        meta, _fid, geoms, campi = pyogrio.raw.read(file)
        crs = meta.get("crs") or "EPSG:4326"
        t = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        nomi = list(meta["fields"])
        for i, w in enumerate(geoms):
            g = swkb.loads(bytes(w))
            g = shapely.transform(g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))
            righe.append(({n: campi[j][i] for j, n in enumerate(nomi)}, g))
    out = []
    for prop, g in righe:
        k = campo or next((c for c in ("DEN_REG", "DEN_REGIONE", "regione", "nome", "name", "NOME") if c in prop), None)
        nome = nome_regione(prop.get(k)) if k else None
        if nome is None:
            log.warning("regione non riconosciuta: %s", prop.get(k) if k else prop)
            continue
        out.append((nome, shapely.make_valid(g)))
    unite: dict[str, list] = defaultdict(list)
    for n, g in out:
        unite[n].append(g)
    return [(n, shapely.union_all(gg)) for n, gg in unite.items()]


class Regioni:
    """Regione di un punto (STRtree) e distanza dal confine italiano."""

    def __init__(self, regioni: list[tuple[str, object]]):
        self.nomi = [n for n, _ in regioni]
        self.geom = [g for _, g in regioni]
        self.albero = shapely.STRtree(self.geom) if self.geom else None
        self._italia_m = None

    def trova(self, lon: float, lat: float) -> str | None:
        if self.albero is None:
            return None
        p = Point(lon, lat)
        for i in self.albero.query(p, predicate="intersects"):
            return self.nomi[int(i)]
        return None

    def distanza_italia_m(self, lon: float, lat: float) -> float | None:
        if not self.geom:
            return None
        if self._italia_m is None:
            it = shapely.union_all(self.geom).simplify(0.005)
            self._italia_m = shapely.transform(it, lambda c: np.column_stack(_A_3035.transform(c[:, 0], c[:, 1])))
            shapely.prepare(self._italia_m)
        x, y = _xy(lon, lat)
        return float(self._italia_m.distance(Point(x, y)))


# ------------------------------------------------------------------------------------------------- Arpae ER
# (19/12/2026) Osservatorio energia di Arpae Emilia-Romagna: strato «Impianti idroelettrici» del servizio ArcGIS REST
# ENERGIAImpianti (6 = impianti, 7 = condotte, 8 = derivazioni), stesso contenuto del dataset «ENERGIA: Impianti
# idroelettrici» del catalogo regionale (CC BY 4.0). Il 19/12/2026: 240 impianti (235 attivi, anni fino al 2025,
# 162,9 MW di potenza nominale di concessione) e 281 derivazioni. Non si tengono TITOLARE degli impianti né NOME delle
# derivazioni (spesso il nome del titolare, anche ditte individuali): il nome dell'elemento è l'impianto o la località.
ARPAE_ER_URL = "https://servizi-gis.arpae.it/server/rest/services/Geoportal/ENERGIAImpianti/MapServer"
ARPAE_ER_STRATI = {"impianti": 6, "derivazioni": 8, "condotte": 7}
# (19/12) Strato 7 «Condotte» (254 linee, 253 con il codice pratica): il percorso dell'acqua dalla presa alla centrale.
# Si tiene sulla presa della stessa pratica (`condotta`: coordinate semplificate a ~5 m, `condotta_m`); il campo NOME
# (titolare) non si tiene.
CONDOTTA_TOLLERANZA_GRADI = 0.00005


def scarica_arpae_er(dest: Path, url: str = ARPAE_ER_URL) -> Path:
    """Scarica gli strati impianti e derivazioni (risposte JSON di ArcGIS in EPSG:4326) in un file solo."""
    out = {"url": url, "scaricato": dt.datetime.now().isoformat(timespec="seconds")}
    for nome, sid in ARPAE_ER_STRATI.items():
        feat, offset = [], 0
        while True:
            q = urllib.parse.urlencode({"where": "1=1", "outFields": "*", "outSR": 4326, "returnGeometry": "true",
                                        "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": 1000,
                                        "f": "json"})
            req = urllib.request.Request(f"{url}/{sid}/query?{q}", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.loads(r.read().decode("utf-8"))
            if "error" in d:
                raise RuntimeError(f"Arpae {nome}: {d['error']}")
            feat += d.get("features") or []
            if not d.get("exceededTransferLimit"):
                break
            offset += len(d.get("features") or [])
        out[nome] = {"geometryType": d.get("geometryType"), "features": feat}
        log.info("arpae_er: %s %d elementi", nome, len(feat))
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return dest


def _pratica(v) -> str:
    return re.sub(r"\s+", "", _testo(v)).upper()


def leggi_arpae_er(file: Path) -> list[dict]:
    """Centrali (strato impianti) e prese (strato derivazioni) di Arpae; la presa si collega alla centrale con lo
    stesso codice pratica (SISTEB = PROC)."""
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    out, per_pratica = [], {}
    for f in (d.get("impianti") or {}).get("features") or []:
        a, g = f.get("attributes") or {}, f.get("geometry") or {}
        lon, lat = _num(g.get("x")) or _num(a.get("LONG_WGS84")), _num(g.get("y")) or _num(a.get("LAT_WGS84"))
        if lon is None or lat is None:
            continue
        idf = f"imp-{a.get('OBJECTID')}"
        pratica = _pratica(a.get("SISTEB"))
        if pratica:
            per_pratica.setdefault(pratica, idf)
        p_inst, p_nom = _num(a.get("P_INST")), _num(a.get("P_NOM"))
        prod = _num(a.get("PRODUCIB"))
        stato = _testo(a.get("STATO")).lower() or None
        out.append(_elemento(
            "arpae_er", idf, "centrale", lon, lat, _testo(a.get("IMPIANTO")) or _testo(a.get("LOCALITA")),
            potenza_mw=(p_inst / 1000.0) if p_inst else None, potenza_concessione_kw=p_nom,
            salto_m=_num(a.get("H_NOM")), q_media_m3s=_num(a.get("Q_MED")), qmax_m3s=_num(a.get("Q_MAX")),
            producibilita_gwh=round(prod / 1e6, 4) if prod else None, quota_m=_num(a.get("QUOTA")),
            fiume=_testo(a.get("CORSI_ACQU")) or None, bacino=_testo(a.get("BACINO")) or None,
            comune=_testo(a.get("COMUNE")).title() or None, stato=stato,
            anno=int(_num(a.get("ANNO"))) if _num(a.get("ANNO")) else None,
            pratica=pratica or None, id_gse=_testo(a.get("ID_GSE")) or None, codice_oe=_testo(a.get("COD_OE")) or None,
            tipologia_arpae=_testo(a.get("TIPOL")) or None, posizione="esatta", licenza=LICENZA_CC,
            tabella="Arpae ENERGIAImpianti:6"))
    for f in (d.get("derivazioni") or {}).get("features") or []:
        a, g = f.get("attributes") or {}, f.get("geometry") or {}
        lon, lat = _num(g.get("x")), _num(g.get("y"))
        if lon is None or lat is None:
            continue
        pratica = _pratica(a.get("PROC"))
        centrale = per_pratica.get(pratica)
        scad = _num(a.get("SCADENZA"))
        corpo = _testo(a.get("CIS"))
        out.append(_elemento(
            "arpae_er", f"der-{a.get('OBJECTID')}", "presa", lon, lat,
            " – ".join(x for x in (_testo(a.get("LOCALITA")), corpo) if x) or "derivazione idroelettrica",
            collegato_a=[{"verso": "valle", "id": centrale}] if centrale else None, pratica=pratica or None,
            corpo_idrico=corpo if corpo.startswith("IT") else None, fiume=None if corpo.startswith("IT") else (corpo or None),
            bacino=_testo(a.get("BACINO")) or None, comune=_testo(a.get("COMUNE")).title() or None,
            stato_concessione=_testo(a.get("STATO")).lower() or None,
            scadenza=dt.datetime.fromtimestamp(scad / 1000, dt.timezone.utc).date().isoformat() if scad else None,
            posizione="esatta", licenza=LICENZA_CC, tabella="Arpae ENERGIAImpianti:8"))
    _condotte_arpae(out, (d.get("condotte") or {}).get("features") or [])
    log.info("arpae_er: %s", dict(Counter(e["tipo"] for e in out)))
    return out


def _lunghezza_m(coords) -> float:
    """Lunghezza in metri di una linea [lon, lat] (approssimazione locale, errore trascurabile su qualche km)."""
    tot = 0.0
    for (x1, y1), (x2, y2) in zip(coords, coords[1:]):
        k = math.cos(math.radians((y1 + y2) / 2))
        tot += math.hypot((x2 - x1) * k, y2 - y1) * 111_195.0
    return tot


def _condotte_arpae(elementi: list[dict], condotte: list[dict], fonte: str = "arpae_er") -> int:
    """Mette ogni condotta (strato 7) sulla presa con lo stesso codice pratica: se la pratica ha più prese, su quella più
    vicina all'inizio della condotta. Le condotte di una pratica si sommano in `condotta_m`; `condotta` è una
    MultiLineString semplificata. Restituisce quante condotte sono state agganciate."""
    prese = defaultdict(list)
    for e in elementi:
        if e["tipo"] == "presa" and e["attributi"].get("pratica"):
            prese[e["attributi"]["pratica"]].append(e)
    n = 0
    for f in condotte:
        a, g = f.get("attributes") or {}, f.get("geometry") or {}
        cand = prese.get(_pratica(a.get("PROC")))
        parti = [[(float(x), float(y)) for x, y, *_ in path] for path in g.get("paths") or [] if len(path) >= 2]
        if not cand or not parti:
            continue
        x0, y0 = parti[0][0]
        p = min(cand, key=lambda e: (e["lon"] - x0) ** 2 + (e["lat"] - y0) ** 2)
        at = p["attributi"]
        for parte in parti:
            ls = shapely.LineString(parte).simplify(CONDOTTA_TOLLERANZA_GRADI)
            at.setdefault("condotta", []).append([[round(x, 6), round(y, 6)] for x, y in ls.coords])
            at["condotta_m"] = round(at.get("condotta_m", 0.0) + _lunghezza_m(parte), 1)
        if _testo(a.get("STATO")):
            at.setdefault("stato_condotta", _testo(a.get("STATO")).lower())
        n += 1
    log.info("%s: %d condotte agganciate su %d", fonte, n, len(condotte))
    return n


# ------------------------------------------------------------------------------------------------- RSE
# (19/12/2026) Atlante Integrato di RSE: strato WFS «impianti_idroelettrici_2024» (1.263 impianti in tutta Italia, 505
# sotto 1 MW, soprattutto Piemonte e Lombardia; CC BY 4.0 dalla scheda dei metadati var_id=306). Coordinate in EPSG:32632.
# Non si tiene il concessionario.
RSE_WFS = ("https://gis3.rse-web.it/geoserver/new_atlante_integrato/wfs?service=WFS&version=2.0.0&request=GetFeature"
           "&typeNames=new_atlante_integrato:impianti_idroelettrici_2024&outputFormat=application/json")


def _intermedio_aia(host: str, porta: int = 443) -> str | None:
    """Certificato intermedio (PEM) indicato dal campo «Authority Information Access» del certificato del sito. Serve per
    i server che non mandano la catena completa: i browser la completano da soli, Python no (20/12/2026: gis3.rse-web.it
    dal server di EuGEnio dà «unable to get local issuer certificate»)."""
    import ssl
    pem = ssl.get_server_certificate((host, porta), timeout=30)
    with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as f:
        f.write(pem)
    try:
        info = ssl._ssl._test_decode_cert(f.name)          # noqa: SLF001 (CPython: legge il PEM senza verificarlo)
    finally:
        os.unlink(f.name)
    for u in info.get("caIssuers") or ():
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60) as r:
                der = r.read()
        except OSError:
            continue
        if der.startswith(b"-----BEGIN"):
            return der.decode("ascii")
        return ssl.DER_cert_to_PEM_cert(der)
    return None


def _apri(url: str, timeout: int = 180) -> bytes:
    """GET con la verifica dei certificati sempre accesa; se la catena del server è incompleta, la si completa con
    l'intermedio del campo AIA (mai senza verifica)."""
    import ssl
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.URLError as e:
        if not isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
            raise
        u = urllib.parse.urlsplit(url)
        inter = _intermedio_aia(u.hostname, u.port or 443)
        if not inter:
            raise
        log.info("%s: catena dei certificati incompleta, completata con l'intermedio indicato dal sito", u.hostname)
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(cadata=inter)
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return r.read()


def scarica_rse(dest: Path, url: str = RSE_WFS) -> Path:
    dati = _apri(url)
    d = json.loads(dati.decode("utf-8"))
    if not d.get("features"):
        raise RuntimeError("RSE: nessun impianto nella risposta del WFS")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(dati)
    log.info("rse: %d impianti scaricati", len(d["features"]))
    return dest


def leggi_rse(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    crs = ((d.get("crs") or {}).get("properties") or {}).get("name") or "EPSG:32632"
    epsg = re.search(r"(\d{4,5})$", crs)
    trasf = Transformer.from_crs(f"EPSG:{epsg.group(1) if epsg else 32632}", "EPSG:4326", always_xy=True)
    out = []
    for f in d.get("features") or []:
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        co = g.get("coordinates") or []
        if len(co) < 2:
            continue
        lon, lat = trasf.transform(float(co[0]), float(co[1]))
        mw, q, h = _num(p.get("pot_eff_mw")), _num(p.get("port_m3_s")), _num(p.get("salto_m"))
        prod, anno = _num(p.get("pmanat_gwh")), _num(p.get("anno_costr"))
        tipo_imp = _testo(p.get("tipo_impia")).lower()
        out.append(_elemento(
            "rse", _testo(p.get("pkuid")) or _testo(f.get("id")), "centrale", lon, lat, _testo(p.get("denom_imp")),
            potenza_mw=mw if mw else None, salto_m=h if h else None, qmax_m3s=q if q else None,
            producibilita_gwh=prod if prod else None, anno=int(anno) if anno else None,
            tipo_impianto={"serbatoio": "HDAM", "bacino": "HDAM", "fluente": "HROR", "pompaggio": "HPHS"}.get(tipo_imp),
            tipologia_rse=tipo_imp or None, turbina=_testo(p.get("tipo_macch")) or None, fiume=_testo(p.get("asta")) or None,
            comune=_testo(p.get("comune")) or None, posizione="esatta", licenza=LICENZA_CC,
            tabella="RSE impianti_idroelettrici_2024"))
    log.info("rse: %d impianti", len(out))
    return out


# ------------------------------------------------------------------------------------------------- JRC
def scarica_jrc(dest: Path, url: str = JRC_URL) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        dest.write_bytes(r.read())
    return dest


def leggi_jrc(file: Path, regioni: Regioni | None = None, par: dict | None = None) -> list[dict]:
    """Righe del CSV JRC: IT, più CH/AT/FR/SI entro `distanza_confine_km` dall'Italia (servono i confini regionali;
    senza, le righe estere si scartano). 0 MW in Italia → `opera_idraulica`; `dam_height_m` → `salto_m`."""
    par = par or parametri()
    dmax = float(par["distanza_confine_km"]) * 1000.0
    ndec = int(par["decimali_approssimata"])
    with open(file, newline="", encoding="utf-8-sig") as f:
        righe = list(csv.DictReader(f))
    tenute = []
    for r in righe:
        cc = _testo(r.get("country_code")).upper()
        lat, lon = _num(r.get("lat")), _num(r.get("lon"))
        if lat is None or lon is None:
            continue
        if cc == "IT":
            tenute.append(r)
        elif cc in PAESI_CONFINANTI and regioni is not None and regioni.geom:
            d = regioni.distanza_italia_m(lon, lat)
            if d is not None and d <= dmax:
                r["_distanza_italia_m"] = round(d)
                tenute.append(r)
    condivise = Counter((r["country_code"], _testo(r["lat"]), _testo(r["lon"])) for r in tenute)
    out = []
    for r in tenute:
        lat, lon = float(_num(r["lat"])), float(_num(r["lon"]))
        mw = _num(r.get("installed_capacity_MW"))
        cc = r["country_code"].upper()
        if condivise[(r["country_code"], _testo(r["lat"]), _testo(r["lon"]))] > 1:
            pos = "approssimata (coordinate condivise)"
        elif min(_decimali(r["lat"]), _decimali(r["lon"])) <= ndec:
            pos = "approssimata"
        else:
            pos = "esatta"
        tipo = "opera_idraulica" if cc == "IT" and (mw or 0) == 0 else "centrale"
        out.append(_elemento(
            "jrc", r["id"], tipo, lon, lat, _testo(r.get("name")),
            potenza_mw=mw if (mw or 0) > 0 else None, pompaggio_mw=_num(r.get("pumping_MW")),
            salto_m=_num(r.get("dam_height_m")), volume_mm3=_num(r.get("volume_Mm3")),
            accumulo_mwh=_num(r.get("storage_capacity_MWh")), producibilita_gwh=_num(r.get("avg_annual_generation_GWh")),
            tipo_impianto=tipo_impianto(r.get("type")), paese=cc, posizione=pos, licenza=LICENZA_CC,
            distanza_italia_m=r.get("_distanza_italia_m"),
            nota=("contributo di un'asta a un impianto (0 MW): opera idraulica, non centrale"
                  if tipo == "opera_idraulica" else None)))
    log.info("JRC: %d righe tenute (%s)", len(out), dict(Counter(e["attributi"]["paese"] for e in out)))
    return out


# ------------------------------------------------------------------------------------------------- GEM
_GEM_STATI_CENTRALE = ("esercizio", "costruzione", "fermo")


def _gem_elementi(righe: list[dict]) -> list[dict]:
    """Righe GEM (già normalizzate dalla fase 18) → elementi; fasi/unità dello stesso progetto e stato unite (MW
    sommati); annunciati, in pre-costruzione, sospesi e annullati fuori (non esistono sul fiume)."""
    gruppi: dict[tuple, list[dict]] = defaultdict(list)
    for r in righe:
        st = r.get("stato") or "sconosciuto"
        if st == "dismesso":
            tipo = "dismesso"
        elif st in _GEM_STATI_CENTRALE:
            tipo = "centrale"
        else:
            continue
        k = (r.get("gem_luogo") or r.get("progetto") or r.get("nome") or f"{r['lon']},{r['lat']}", tipo)
        gruppi[k].append({**r, "_tipo": tipo})
    out = []
    for (luogo, tipo), rr in gruppi.items():
        r0 = rr[0]
        mw = sum(float(x.get("mw") or 0) for x in rr) or None
        prec = r0.get("precisione") or "approssimata"
        out.append(_elemento(
            "gem", r0.get("gem_id") or luogo, tipo, r0["lon"], r0["lat"], r0.get("progetto") or r0.get("nome") or "",
            potenza_mw=mw, tipo_impianto=tipo_impianto(r0.get("tecnologia")), stato=r0.get("stato"),
            anno=r0.get("anno"), posizione="esatta" if prec == "esatta" else "approssimata",
            segnaposto=True if prec == "segnaposto" else None, gem_luogo=r0.get("gem_luogo"), unita=len(rr),
            licenza=LICENZA_CC))
    return out


def leggi_gem_archivio(percorso: Path) -> tuple[list[dict], dict]:
    """Righe idroelettriche dall'archivio della fase 18 `gem_impianti.sqlite` (tipo «idro»)."""
    db = sqlite3.connect(f"file:{Path(percorso)}?mode=ro", uri=True)
    try:
        info = dict(db.execute("SELECT chiave, valore FROM info").fetchall())
        righe = []
        for w, nome, a in db.execute("SELECT wkb, nome, attributi FROM elementi WHERE tipo = 'idro'"):
            g = swkb.loads(w)
            at = json.loads(a or "{}")
            righe.append({**at, "nome": nome, "lon": g.x, "lat": g.y})
    finally:
        db.close()
    return _gem_elementi(righe), info


def leggi_gem_xlsx(sorgente: Path) -> tuple[list[dict], dict]:
    """Ripiego: tracker idroelettrico di GEM dai file Excel (lettore della fase 18, serve openpyxl)."""
    radice = Path(__file__).resolve().parents[2] / "fase18-fv-vincoli"
    if str(radice) not in sys.path:
        sys.path.insert(0, str(radice))
    from fv_vincoli import gem   # noqa: E402 - modulo della fase 18
    trovati = gem.file_tracker(Path(sorgente))
    if "idro" not in trovati:
        raise FileNotFoundError(f"nessun Global Hydropower Tracker in {sorgente}")
    nome_file, f = trovati["idro"]
    righe, ed = gem.leggi_tracker("idro", nome_file, f)
    gem.segna_segnaposto(righe)
    for r in righe:
        r["progetto"] = r.get("nome")
    return _gem_elementi(righe), {"edizione": ed, "attribuzione": f"Global Energy Monitor, Global Hydropower Tracker, {ed}"}


# ------------------------------------------------------------------------------------------------- OpenStreetMap
FILTRI_OSM = (
    'nwr["power"="plant"]["plant:source"="hydro"]',
    'nwr["power"="generator"]["generator:source"="hydro"]',
    'nwr["waterway"~"^(dam|weir)$"]',
    'nwr["man_made"="watermill"]',
    'nwr["disused:power"~"^(plant|generator)$"]',
    'nwr["abandoned:power"~"^(plant|generator)$"]',
    'nwr["disused:man_made"="watermill"]',
    'nwr["abandoned:man_made"="watermill"]',
    'nwr["ruins:man_made"="watermill"]',
)
ITALIA_BBOX = (6.6, 35.4, 18.6, 47.1)


def query_overpass(bbox=None, timeout: int = 600) -> str:
    """Query Overpass (punti e centri delle aree, `out center tags`): nel riquadro (O, S, E, N) o in tutta Italia."""
    if bbox is None:
        filtro = "(area.it)"
        testa = 'area["ISO3166-1"="IT"]["admin_level"="2"]->.it;'
    else:
        o, s, e, n = bbox
        filtro = f"({s},{o},{n},{e})"
        testa = ""
    return f"[out:json][timeout:{timeout}];{testa}({''.join(f + filtro + ';' for f in FILTRI_OSM)});out center tags;"


def scarica_osm(dest: Path, bbox=None, url: str | None = None, tasselli_gradi: float = 0.0) -> dict:
    """Scarica la risposta Overpass e la salva in `dest` (JSON). Prova le istanze in ordine; con `tasselli_gradi` > 0
    (o se la query su tutta Italia fallisce) divide il riquadro in tasselli e unisce gli elementi senza ripetizioni."""
    urls = [url] if url else list(OVERPASS)

    def una(q: str) -> dict:
        errore = None
        for u in urls:
            try:
                req = urllib.request.Request(u, data=urllib.parse.urlencode({"data": q}).encode(),
                                             headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=900) as r:
                    d = json.loads(r.read().decode("utf-8"))
                if d.get("remark") and "error" in d["remark"].lower():
                    raise RuntimeError(d["remark"])
                return d
            except Exception as e:   # noqa: BLE001 - si prova l'istanza successiva
                errore = e
                log.warning("Overpass %s: %s", u, e)
        raise RuntimeError(f"Overpass non ha risposto: {errore}")

    if not tasselli_gradi:
        try:
            d = una(query_overpass(bbox))
            Path(dest).write_text(json.dumps(d), encoding="utf-8")
            return {"elementi": len(d.get("elements", [])), "file": str(dest)}
        except RuntimeError:
            log.warning("query unica fallita: provo a tasselli di 2°")
            tasselli_gradi = 2.0
    o, s, e, n = bbox or ITALIA_BBOX
    visti: dict = {}
    base = None
    x = o
    while x < e:
        y = s
        while y < n:
            t = (x, y, min(x + tasselli_gradi, e), min(y + tasselli_gradi, n))
            d = una(query_overpass(t, timeout=300))
            base = base or {k: v for k, v in d.items() if k != "elements"}
            for el in d.get("elements", []):
                visti[(el["type"], el["id"])] = el
            log.info("tassello %s: %d elementi (in tutto %d)", t, len(d.get("elements", [])), len(visti))
            time.sleep(2)
            y += tasselli_gradi
        x += tasselli_gradi
    d = {**(base or {}), "elements": list(visti.values())}
    Path(dest).write_text(json.dumps(d), encoding="utf-8")
    return {"elementi": len(visti), "file": str(dest), "tasselli": True}


def _idro(tags: dict) -> bool:
    return any(v == "hydro" for k, v in tags.items() if k.endswith("source")) or "idroelettric" in norma(
        tags.get("name", "")).replace(" ", "")


def classifica_osm(tags: dict) -> tuple[str, dict] | None:
    """(tipo, attributi) di un oggetto OSM, o None se non è idroelettrico."""
    if tags.get("power") == "plant" and tags.get("plant:source") == "hydro":
        dism = tags.get("disused") == "yes" or tags.get("abandoned") == "yes"
        return ("dismesso" if dism else "centrale"), {"oggetto": "plant",
                                                       "potenza_mw": _potenza_osm(tags.get("plant:output:electricity")),
                                                       "tipo_impianto": tipo_impianto(tags.get("plant:method"))}
    if tags.get("power") == "generator" and tags.get("generator:source") == "hydro":
        dism = tags.get("disused") == "yes" or tags.get("abandoned") == "yes"
        return ("dismesso" if dism else "centrale"), {
            "oggetto": "generator", "potenza_mw": _potenza_osm(tags.get("generator:output:electricity")),
            "tipo_impianto": tipo_impianto(tags.get("generator:method") or tags.get("generator:type"))}
    for pre in ("disused:", "abandoned:"):
        if tags.get(pre + "power") in ("plant", "generator") and _idro(tags):
            return "dismesso", {"oggetto": tags[pre + "power"], "stato": pre.rstrip(":")}
    if tags.get("waterway") in ("dam", "weir"):
        return "sbarramento", {"oggetto": tags["waterway"], "altezza_m": _num(tags.get("height"))}
    if tags.get("man_made") == "watermill":
        return "mulino", {"oggetto": "watermill", "stato": "dismesso" if tags.get("disused") == "yes" else None}
    for pre in ("disused:", "abandoned:", "ruins:"):
        if tags.get(pre + "man_made") == "watermill":
            return "mulino", {"oggetto": "watermill", "stato": "dismesso"}
    return None


def leggi_osm(risposta: dict | Path, par: dict | None = None) -> list[dict]:
    """Elementi da una risposta Overpass (`out center tags`). I generatori entro `raggio_generatore_m` da una centrale
    OSM (power=plant) si tolgono: sono parti della stessa centrale."""
    par = par or parametri()
    if not isinstance(risposta, dict):
        risposta = json.loads(Path(risposta).read_text(encoding="utf-8"))
    out = []
    for el in risposta.get("elements", []):
        tags = el.get("tags") or {}
        c = classifica_osm(tags)
        if c is None:
            continue
        if el["type"] == "node":
            lon, lat = el.get("lon"), el.get("lat")
        else:
            cc = el.get("center") or {}
            lon, lat = cc.get("lon"), cc.get("lat")
        if lon is None or lat is None:
            continue
        tipo, a = c
        tid = {"node": "n", "way": "w", "relation": "r"}[el["type"]] + str(el["id"])
        out.append(_elemento("osm", tid, tipo, lon, lat, tags.get("name", ""), **a, operatore=tags.get("operator"),
                             posizione="esatta", licenza=LICENZA_OSM))
    centrali = [e for e in out if e["tipo"] == "centrale" and e["attributi"].get("oggetto") == "plant"]
    if centrali:
        xy = np.array([_xy(e["lon"], e["lat"]) for e in centrali])
        r = float(par["raggio_generatore_m"])
        tenuti = []
        for e in out:
            if e["tipo"] == "centrale" and e["attributi"].get("oggetto") == "generator":
                x, y = _xy(e["lon"], e["lat"])
                d = np.hypot(xy[:, 0] - x, xy[:, 1] - y)
                k = int(np.argmin(d))
                if d[k] <= r:
                    e["attributi"]["doppione_di"] = centrali[k]["chiave"]
            tenuti.append(e)
        out = tenuti
    log.info("OSM: %s", dict(Counter(e["tipo"] for e in out)))
    return out


# ------------------------------------------------------------------------------------------- tabelle (IAR-HP, PoliMi)
def _tabelle(sorgente: Path) -> Iterator[tuple[str, list[str], list[list], str | None, list | None]]:
    """(nome del file/foglio, colonne, righe, crs, geometrie WKB o None) da file CSV, XLSX, GeoJSON, SHP, GPKG, cartelle
    e zip."""
    sorgente = Path(sorgente)
    if sorgente.is_dir():
        for p in sorted(sorgente.rglob("*")):
            if p.is_file() and not p.name.startswith((".", "~$")):
                yield from _tabelle(p)
        return
    suf = sorgente.suffix.lower()
    if suf == ".zip":
        tmp = Path(tempfile.mkdtemp(prefix="idro_zip_", dir=LAVORO if LAVORO.exists() else None))
        try:
            with zipfile.ZipFile(sorgente) as z:
                z.extractall(tmp)
            yield from _tabelle(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    elif suf in (".csv", ".txt", ".tsv"):
        grezzo = sorgente.read_bytes()
        try:
            testo = grezzo.decode("utf-8-sig")
        except UnicodeDecodeError:
            testo = grezzo.decode("latin-1")
        try:
            dial = csv.Sniffer().sniff(testo[:5000], delimiters=",;\t")
        except csv.Error:
            dial = csv.excel
        righe = list(csv.reader(io.StringIO(testo), dial))
        if righe:
            yield sorgente.name, [str(x) for x in righe[0]], righe[1:], None, None
    elif suf in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(sorgente, read_only=True, data_only=True)
        try:
            for ws in wb.worksheets:
                it = ws.iter_rows(values_only=True)
                testa = None
                for r in it:
                    if r and sum(1 for v in r if v not in (None, "")) >= 2:
                        testa = [str(v or "") for v in r]
                        break
                if testa:
                    righe = [list(r) for r in it if r and any(v not in (None, "") for v in r)]
                    yield f"{sorgente.name}:{ws.title}", testa, righe, None, None
        finally:
            wb.close()
    elif suf in (".geojson", ".json", ".shp", ".gpkg"):
        import pyogrio
        meta, _fid, geoms, campi = pyogrio.raw.read(sorgente)
        nomi = list(meta["fields"])
        righe = [[campi[j][i] for j in range(len(nomi))] for i in range(len(geoms))]
        yield sorgente.name, nomi, righe, meta.get("crs"), list(geoms)


def _trova_colonna(colonne: list[str], candidati: Iterable[str]) -> int | None:
    n = [norma(c) for c in colonne]
    for c in candidati:
        k = norma(c)
        if k in n:
            return n.index(k)
    return None


def _tipo_da(valore, mappa: dict) -> str | None:
    s = norma(valore)
    if not s:
        return None
    for tipo, parole in mappa.items():
        for p in parole:
            if s == norma(p):
                return tipo
    for tipo, parole in mappa.items():
        for p in parole:
            if len(norma(p)) > 3 and norma(p) in s:
                return tipo
    return None


def leggi_tabellare(fonte: str, sorgente: Path, conf: dict, licenza: str = LICENZA_CC) -> list[dict]:
    """Lettore configurabile (IAR-HP, PoliMi): colonne cercate con le liste di nomi di `conf["colonne"]`, tipo dalla
    colonna «tipo» (`conf["tipi"]`), dal nome del file (`conf["file_tipo"]`) o `conf["tipo_predefinito"]`. Coordinate in
    `conf["crs"]` (predefinito EPSG:4326; se sembrano metri, `conf["crs_metri"]`). ValueError con le colonne trovate se
    mancano id o coordinate in tutte le tabelle."""
    col = conf.get("colonne") or {}
    tipi = conf.get("tipi") or {}
    file_tipo = conf.get("file_tipo") or {}
    predef = conf.get("tipo_predefinito") or "centrale"
    out: list[dict] = []
    viste = []
    for nome, colonne, righe, crs, geoms in _tabelle(sorgente):
        c = {k: _trova_colonna(colonne, v if isinstance(v, list) else [v]) for k, v in col.items()}
        ha_xy = (c.get("lon") is not None and c.get("lat") is not None) or geoms is not None
        viste.append({"tabella": nome, "colonne": colonne[:60], "trovate": {k: colonne[i] for k, i in c.items()
                                                                          if i is not None}})
        if not ha_xy:
            continue
        tipo_file = next((t for t, mm in file_tipo.items() for m in mm if fnmatch(nome.lower(), m.lower())), None)
        crs_f = crs or conf.get("crs") or "EPSG:4326"
        trasf: dict[str, Transformer] = {}

        def v(r, k):
            i = c.get(k)
            return r[i] if i is not None and i < len(r) else None

        for k, r in enumerate(righe):
            if geoms is not None and geoms[k] is not None:
                g = swkb.loads(bytes(geoms[k]))
                p = g if g.geom_type == "Point" else g.representative_point()
                x, y = p.x, p.y
            else:
                x, y = _num(v(r, "lon")), _num(v(r, "lat"))
            if x is None or y is None:
                continue
            crs_r = crs_f
            if crs_r == "EPSG:4326" and (abs(x) > 180 or abs(y) > 90):
                crs_r = conf.get("crs_metri") or "EPSG:32632"
            if crs_r != "EPSG:4326":
                if crs_r not in trasf:
                    trasf[crs_r] = Transformer.from_crs(crs_r, "EPSG:4326", always_xy=True)
                x, y = trasf[crs_r].transform(x, y)
            tipo = _tipo_da(v(r, "tipo"), tipi) or tipo_file or predef
            idf = _testo(v(r, "id")) or f"{nome}#{k + 1}"
            if isinstance(v(r, "id"), float) and float(v(r, "id")).is_integer():
                idf = str(int(v(r, "id")))
            pot = _num(v(r, "potenza_mw"))
            if pot is None and _num(v(r, "potenza_kw")) is not None:
                pot = _num(v(r, "potenza_kw")) / 1000.0
            legami = []
            for kk in ("valle", "monte"):
                val = _testo(v(r, kk))
                for pezzo in re.split(r"[;,|]\s*", val) if val else []:
                    if pezzo:
                        legami.append({"verso": kk, "id": pezzo.split(".")[0] if re.fullmatch(r"\d+\.0", pezzo) else pezzo})
            out.append(_elemento(
                fonte, idf, tipo, x, y, _testo(v(r, "nome")), potenza_mw=pot, salto_m=_num(v(r, "salto_m")),
                qmax_m3s=_num(v(r, "qmax")), dmv_m3s=_num(v(r, "dmv")), volume_mm3=_num(v(r, "volume_mm3")),
                quota_m=_num(v(r, "quota_m")), tipo_impianto=tipo_impianto(v(r, "tipo_impianto")),
                collegato_a=legami or None, sistema=_testo(v(r, "sistema")) or None, tabella=nome,
                posizione="esatta", licenza=licenza))
    if not out:
        raise ValueError(f"{fonte}: nessuna riga con id e coordinate in {sorgente}. Tabelle e colonne trovate: "
                         + json.dumps(viste, ensure_ascii=False)[:4000]
                         + f". Aggiornare la mappa delle colonne in regole.toml [impianti.{fonte}].")
    # id ripetuti fra tabelle di tipo diverso (es. serbatoio 1 e centrale 1): si distinguono con il tipo
    ripetuti = {k for k, n in Counter(e["id_fonte"] for e in out).items() if n > 1}
    for e in out:
        if e["id_fonte"] in ripetuti:
            e["attributi"]["id_originale"] = e["id_fonte"]
            e["id_fonte"] = f"{e['tipo']}:{e['id_fonte']}"
            e["chiave"] = f"{fonte}:{e['id_fonte']}"
    log.info("%s: %d elementi (%s)", fonte, len(out), dict(Counter(e["tipo"] for e in out)))
    return out


def _fogli_xlsx(percorso: Path) -> dict[str, tuple[list[str], list[list]]]:
    """{nome del foglio: (intestazione, righe)}; intestazione = prima riga con almeno due valori."""
    from openpyxl import load_workbook
    out = {}
    wb = load_workbook(percorso, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            testa = None
            for r in it:
                if r and sum(1 for v in r if v not in (None, "")) >= 2:
                    testa = [str(v or "").strip() for v in r]
                    break
            if testa:
                out[ws.title] = (testa, [list(r) for r in it if r and any(v not in (None, "") for v in r)])
    finally:
        wb.close()
    return out


def _file_iarhp(sorgente: Path, conf: dict) -> Path | None:
    """Il file Excel di IAR-HP (`conf["file"]`, predefinito «IAR-HP.xlsx») nella cartella o il file stesso."""
    sorgente = Path(sorgente)
    nome = norma(conf.get("file") or "IAR-HP.xlsx")
    if sorgente.is_file():
        return sorgente if sorgente.suffix.lower() == ".xlsx" and norma(sorgente.name) == nome else None
    return next((f for f in sorted(sorgente.rglob("*.xlsx")) if norma(f.name) == nome), None)


def _per_nodo(fogli: dict, foglio: str) -> dict[str, dict]:
    """{ID_NODE: {colonna normalizzata: valore}} di un foglio (vuoto se manca)."""
    testa, righe = fogli.get(foglio, ([], []))
    chiavi = [norma(c) for c in testa]
    if "id node" not in chiavi:
        return {}
    i = chiavi.index("id node")
    out = {}
    for r in righe:
        if i < len(r) and _num(r[i]) is not None:
            out[str(int(_num(r[i])))] = {k: (r[j] if j < len(r) else None) for j, k in enumerate(chiavi) if k}
    return out


def _leggi_iarhp_xlsx(f: Path, conf: dict, licenza: str = LICENZA_CC) -> list[dict]:
    """IAR-HP.xlsx (struttura controllata sul file vero, Zenodo record 15056372, 18/12/2026): foglio «IAR-HP» con
    tutti i nodi (ID_NODE, X_Coord/Y_Coord in EPSG:32632, Z_Coord, Name, Type R/I/P…, Basin, Province, Region,
    ID_DOWN1 verso valle, ID_UP1/ID_UP2 verso monte); «PLT_data» (centrali: H, W_inst (MW), Subtype, PSH); «ITK_data»
    (prese: Q_MAX [m^3s^-1]); «RES_data» (serbatoi: H_maxreg, H_minreg, Q_AVG, curva quota–volume h1/v1…); «Q_MEF»
    (deflusso minimo mensile per nodo). I fogli per tipo ripetono i nodi del primo: qui si uniscono per ID_NODE."""
    fogli = _fogli_xlsx(f)
    nodi = _per_nodo(fogli, conf.get("foglio_nodi") or "IAR-HP")
    if not nodi:
        raise ValueError(f"iarhp: foglio «IAR-HP» con ID_NODE non trovato in {f.name}; fogli: {list(fogli)}")
    plt, itk, res = _per_nodo(fogli, "PLT_data"), _per_nodo(fogli, "ITK_data"), _per_nodo(fogli, "RES_data")
    mef, qrule = _per_nodo(fogli, "Q_MEF"), _per_nodo(fogli, "Q_RULE")
    lettere = conf.get("lettere") or {"R": "serbatoio", "I": "presa", "P": "centrale"}
    trasf = Transformer.from_crs(conf.get("crs_metri") or "EPSG:32632", "EPSG:4326", always_xy=True)
    mesi = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
    out, ignoti = [], Counter()
    for idn, n in nodi.items():
        x, y = _num(n.get("x coord")), _num(n.get("y coord"))
        if x is None or y is None:
            continue
        lon, lat = trasf.transform(x, y)
        lettera = _testo(n.get("type")).upper()
        tipo = lettere.get(lettera)
        if tipo is None:
            ignoti[lettera] += 1
            tipo = "opera_idraulica"
        legami = [{"verso": "valle", "id": str(int(_num(n[k])))} for k in ("id down1", "id down2")
                  if _num(n.get(k)) is not None]
        legami += [{"verso": "monte", "id": str(int(_num(n[k])))} for k in ("id up1", "id up2", "id up3")
                   if _num(n.get(k)) is not None]
        p, i, r = plt.get(idn, {}), itk.get(idn, {}), res.get(idn, {})
        m = [_num(mef.get(idn, {}).get(k)) for k in mesi]
        m = [v for v in m if v is not None]
        volumi = [_num(v) for k, v in r.items() if re.fullmatch(r"v\d+", k) and _num(v) is not None]
        psh = _testo(p.get("psh")).upper() == "YES"
        out.append(_elemento(
            "iarhp", idn, tipo, lon, lat, _testo(n.get("name")),
            potenza_mw=_num(p.get("w inst mw")), salto_m=_num(p.get("h")), qmax_m3s=_num(i.get("q max m 3s 1")),
            dmv_m3s=min(m) if m else None, dmv_mensile_m3s=[round(v, 5) for v in m] if len(m) == 12 else None,
            volume_mm3=max(volumi) if volumi else None, quota_m=_num(n.get("z coord")) or _num(r.get("h maxreg")),
            q_media_m3s=_num(qrule.get(idn, {}).get("q avg")) or _num(r.get("q avg")),
            tipo_impianto="HPHS" if psh else ("HDAM" if tipo == "serbatoio" else None),
            collegato_a=legami or None, sistema=_testo(n.get("basin")) or None, bacino=_testo(n.get("basin")) or None,
            regione_iarhp=_testo(n.get("region")) or None, tabella=f"{f.name}:IAR-HP", posizione="esatta",
            licenza=licenza))
    if ignoti:
        log.warning("iarhp: lettere di tipo non riconosciute %s, lette come «opera_idraulica»", dict(ignoti))
    log.info("iarhp: %d nodi (%s)", len(out), dict(Counter(e["tipo"] for e in out)))
    return out


def leggi_iarhp(sorgente: Path, par: dict | None = None) -> list[dict]:
    """IAR-HP (Zenodo 10.5281/zenodo.14040971): nodi serbatoio/presa/centrale collegati monte–valle. Con il file vero
    `IAR-HP.xlsx` (nella cartella o indicato) il lettore dedicato; altrimenti il lettore configurabile (tabelle CSV)."""
    par = par or parametri()
    conf = par.get("iarhp") or {}
    f = _file_iarhp(sorgente, conf)
    if f is not None:
        return _leggi_iarhp_xlsx(f, conf)
    return leggi_tabellare("iarhp", sorgente, conf)


def leggi_polimi(sorgente: Path, par: dict | None = None) -> list[dict]:
    """Italian Hydropower Programmable Plants Database v2 (Zenodo 10.5281/zenodo.14006948, un XLSX)."""
    par = par or parametri()
    return leggi_tabellare("polimi", sorgente, par.get("polimi") or {})


def leggi_atlaimpianti(sorgente: Path | None = None, par: dict | None = None) -> list[dict]:
    """GSE Atlaimpianti: **in attesa**. Il servizio oggi non risponde e il formato dei dati non si conosce: nessun
    lettore inventato. Quando torna: vedere il README (§ «Impianti esistenti», Atlaimpianti)."""
    par = par or parametri()
    if not (par.get("atlaimpianti") or {}).get("attivo"):
        raise RuntimeError("Atlaimpianti in attesa: lettore spento ([impianti.atlaimpianti] attivo = false)")
    raise NotImplementedError("lettore di Atlaimpianti da scrivere sul formato vero quando il servizio torna")


# ------------------------------------------------------------------------------------------------- fusione
def _compatibili(e: dict, g: dict, d: float, par: dict) -> bool:
    # (20/12/2026) due centrali della stessa fonte con pratiche diverse sono due concessioni, mai lo stesso impianto
    # (catasti regionali: «Derivazione 04/CZ_2016 – Cerva» e «05/CZ_2016 – Cerva» si fondevano per il nome)
    pr = e["attributi"].get("pratica")
    if pr and any(m["fonte"] == e["fonte"] and m["attributi"].get("pratica") not in (None, pr) for m in g.get("membri", ())):
        return False
    pe = e["attributi"].get("potenza_mw")
    pg = g["potenza_mw"]
    extra = par.get("parole_vuote") or ()
    potenze_ok = abs(pe - pg) <= float(par["tolleranza_potenza"]) * max(pe, pg) if pe and pg else None
    if d > float(par["raggio_fusione_m"]):
        # oltre il raggio: solo con lo stesso nome e (se ci sono entrambe) la stessa potenza: le coordinate del JRC sono
        # a volte a chilometri dalla centrale vera (Suviana 5,4 km, Le Piane 7,1 km da OpenStreetMap)
        sim = max((somiglianza(e["nome"], n, extra) for n in g["nomi"] if n), default=0.0)
        return sim >= float(par["somiglianza_nomi_lontani"]) and potenze_ok is not False
    if potenze_ok is not None:
        return potenze_ok
    if d <= float(par["raggio_senza_potenza_m"]):
        return True
    return any(somiglianza(e["nome"], n, extra) >= float(par["somiglianza_nomi"]) for n in g["nomi"] if n)


def fondi(elementi: list[dict], par: dict | None = None) -> list[dict]:
    """Gruppi di elementi che sono lo stesso impianto. Solo le centrali si fondono: stesso tipo, distanza ≤
    `raggio_fusione_m` e potenza entro ±`tolleranza_potenza` (o, se una delle due non ha la potenza, nomi simili o
    distanza ≤ `raggio_senza_potenza_m`); oltre `raggio_fusione_m` e fino a `raggio_fusione_nomi_m` solo con nomi quasi
    uguali (≥ `somiglianza_nomi_lontani`) e potenze compatibili se ci sono. Le fonti si visitano in ordine di
    `priorita` (IAR-HP > PoliMi > JRC > GEM > OSM): il primo membro di un gruppo è il principale. Gli oggetti OSM già segnati come parte di un'altra centrale OSM
    (`doppione_di`) restano gruppi a sé con il segno. Restituisce [{"membri": [...], "chiave": …}]."""
    par = par or parametri()
    prio = {f: i for i, f in enumerate(par["priorita"])}
    raggio = max(float(par["raggio_fusione_m"]), float(par["raggio_fusione_nomi_m"]))
    gruppi: list[dict] = []
    griglia: dict[tuple, list[int]] = defaultdict(list)

    def cella(x, y):
        return int(x // raggio), int(y // raggio)

    ordine = sorted(elementi, key=lambda e: (prio.get(e["fonte"], 99), -(e["attributi"].get("potenza_mw") or 0),
                                             e["chiave"]))
    for e in ordine:
        x, y = _xy(e["lon"], e["lat"])
        if e["tipo"] != "centrale" or e["attributi"].get("doppione_di"):
            gruppi.append({"membri": [e], "x": x, "y": y, "potenza_mw": e["attributi"].get("potenza_mw"),
                           "nomi": [e["nome"]], "tipo": e["tipo"]})
            continue
        cx, cy = cella(x, y)
        meglio = None
        for i in range(cx - 1, cx + 2):
            for j in range(cy - 1, cy + 2):
                for gi in griglia.get((i, j), []):
                    g = gruppi[gi]
                    d = math.hypot(g["x"] - x, g["y"] - y)
                    if d <= raggio and _compatibili(e, g, d, par) and (meglio is None or d < meglio[0]):
                        meglio = (d, gi)
        if meglio is None:
            gruppi.append({"membri": [e], "x": x, "y": y, "potenza_mw": e["attributi"].get("potenza_mw"),
                           "nomi": [e["nome"]], "tipo": "centrale"})
            griglia[cella(x, y)].append(len(gruppi) - 1)
        else:
            g = gruppi[meglio[1]]
            g["membri"].append(e)
            e["attributi"]["distanza_fusione_m"] = round(meglio[0], 1)
            g["nomi"].append(e["nome"])
            if not g["potenza_mw"] and e["attributi"].get("potenza_mw"):
                g["potenza_mw"] = e["attributi"]["potenza_mw"]
    for g in gruppi:
        g["chiave"] = g["membri"][0]["chiave"]
    return gruppi


CAMPI_FUSI = ("potenza_mw", "salto_m", "tipo_impianto", "qmax_m3s", "dmv_m3s", "volume_mm3", "pompaggio_mw",
              "accumulo_mwh", "producibilita_gwh", "quota_m", "collegato_a", "stato", "anno", "sistema", "operatore")


def elemento_fuso(membri: list[dict]) -> dict:
    """Un elemento dai membri di un gruppo (già in ordine di priorità): ogni campo dalla prima fonte che lo ha; posizione
    dalla prima fonte con posizione esatta."""
    m0 = membri[0]
    pos = next((m for m in membri if m["attributi"].get("posizione") == "esatta"), m0)
    a: dict = {"fonte": m0["fonte"], "id_fonte": m0["id_fonte"], "chiave": m0["chiave"],
               "fonti": [m["chiave"] for m in membri], "posizione": pos["attributi"].get("posizione", "esatta"),
               "posizione_da": pos["chiave"]}
    for k in CAMPI_FUSI:
        for m in membri:
            v = m["attributi"].get(k)
            if v not in (None, "", []):
                a[k] = v
                if m is not m0:
                    a.setdefault("campi_da", {})[k] = m["chiave"]
                break
    for k, v in m0["attributi"].items():
        a.setdefault(k, v)
    a["licenza"] = "; ".join(sorted({m["attributi"].get("licenza", "") for m in membri} - {""}))
    nome = next((m["nome"] for m in membri if m["nome"]), "")
    return {"tipo": m0["tipo"], "nome": nome, "lon": pos["lon"], "lat": pos["lat"], "attributi": a}


# ------------------------------------------------------------------------------------------------- archivi
def _scrivi(percorso: Path, info: dict, elementi: Iterable[dict], copertura_righe: list[dict] | None = None) -> int:
    """Archivio del § 2.3 (formato della fase 18: info, elementi, elementi_rt) più `copertura`, con file temporaneo e
    os.replace."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(f".{percorso.name}.tmp{os.getpid()}")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    try:
        db.execute("CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)")
        db.execute("CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT)")
        db.execute("CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy)")
        db.execute("CREATE TABLE copertura (regione TEXT PRIMARY KEY, localizzati INTEGER, terna INTEGER, quota REAL)")
        n = 0
        for e in elementi:
            n += 1
            g = Point(e["lon"], e["lat"])
            db.execute("INSERT INTO elementi VALUES (?,?,?,?,?)",
                       (n, swkb.dumps(g), e["nome"], e["tipo"], json.dumps(e["attributi"], ensure_ascii=False, default=str)))
            db.execute("INSERT INTO elementi_rt VALUES (?,?,?,?,?)", (n, g.x, g.x, g.y, g.y))
        for c in copertura_righe or []:
            db.execute("INSERT INTO copertura VALUES (?,?,?,?)", (c["regione"], c["localizzati"], c["terna"], c["quota"]))
        meta = {"versione_formato": VERSIONE_FORMATO, "data_costruzione": dt.date.today().isoformat(), **info,
                "n_elementi": n}
        db.executemany("INSERT OR REPLACE INTO info VALUES (?,?)",
                       [(k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)) for k, v in meta.items()])
        db.commit()
    except BaseException:
        db.close()
        tmp.unlink(missing_ok=True)
        raise
    db.close()
    os.replace(tmp, percorso)
    return n


def leggi_terna(file: Path | None = None) -> dict[str, int]:
    """{regione canonica: numero di impianti idroelettrici} dal CSV di Terna (righe con «#» = commenti). Bolzano e Trento
    si sommano nel Trentino-Alto Adige. {} se il file ha solo l'intestazione."""
    f = Path(file or TERNA_CSV)
    if not f.exists():
        return {}
    righe = [r for r in f.read_text(encoding="utf-8").splitlines() if r.strip() and not r.lstrip().startswith("#")]
    out: dict[str, int] = defaultdict(int)
    for r in csv.DictReader(righe):
        nome = nome_regione(r.get("regione"))
        n = _num(r.get("impianti_idro"))
        if nome and n is not None:
            out[nome] += int(n)
    return dict(out)


def calcola_copertura(centrali_per_regione: dict[str, int], terna: dict[str, int]) -> list[dict]:
    out = []
    for r in REGIONI:
        loc = int(centrali_per_regione.get(r, 0))
        t = terna.get(r)
        out.append({"regione": r, "localizzati": loc, "terna": t,
                    "quota": round(loc / t, 4) if t else None})
    return out


def costruisci(dest: Path | None = None, jrc: Path | str | None = None, gem_archivio: Path | None = None,
               gem_xlsx: Path | None = None, osm: Path | dict | None = None, iarhp: Path | None = None,
               polimi: Path | None = None, regioni: Path | list | None = None, campo_regione: str | None = None,
               terna: Path | None = None, par: dict | None = None, arpae_er: Path | str | None = None,
               rse: Path | str | None = None, catasti: dict[str, str] | None = None) -> dict:
    """Costruisce `impianti.sqlite` (CC BY) e `impianti_osm.sqlite` (ODbL) in `dest` dalle fonti date (ognuna
    facoltativa). `jrc`: file CSV o "scarica" (commit fisso JRC_COMMIT). `osm`: risposta Overpass salvata (file JSON
    o dizionario). `regioni`: file dei confini (o lista già letta) per la regione, la copertura e i paesi confinanti."""
    par = par or parametri()
    dest = Path(dest or DATI)
    fonti_usate: dict[str, dict] = {}
    attribuzioni = dict(ATTRIBUZIONI)
    reg = Regioni(regioni if isinstance(regioni, list) else (leggi_regioni(regioni, campo_regione) if regioni else []))
    if not reg.geom:
        log.warning("senza confini regionali: niente regione, niente copertura e niente righe JRC dei paesi confinanti")
    elementi: list[dict] = []
    if arpae_er:
        f = Path(arpae_er) if str(arpae_er) != "scarica" else scarica_arpae_er(LAVORO / "arpae_er_idroelettrico.json")
        e = leggi_arpae_er(f)
        elementi += e
        fonti_usate["arpae_er"] = {"righe": len(e), "file": str(f), "url": ARPAE_ER_URL}
    if rse:
        f = Path(rse) if str(rse) != "scarica" else scarica_rse(LAVORO / "rse_impianti_idroelettrici_2024.json")
        e = leggi_rse(f)
        elementi += e
        fonti_usate["rse"] = {"righe": len(e), "file": str(f), "url": RSE_WFS}
    if catasti:
        from . import catasti as C
        e, usate, attr = C.leggi_tutti(catasti, LAVORO)
        elementi += e
        fonti_usate.update(usate)
        attribuzioni.update(attr)
    if jrc:
        f = Path(jrc) if str(jrc) != "scarica" else scarica_jrc(LAVORO / "jrc-hydro-power-plant-database.csv")
        e = leggi_jrc(f, reg, par)
        elementi += e
        fonti_usate["jrc"] = {"righe": len(e), "commit": JRC_COMMIT, "file": str(f)}
    if gem_archivio and Path(gem_archivio).exists():
        e, info = leggi_gem_archivio(Path(gem_archivio))
        elementi += e
        fonti_usate["gem"] = {"righe": len(e), "edizione": info.get("edizione", ""), "file": str(gem_archivio)}
        attribuzioni["gem"] = (info.get("attribuzione") or "").split("; dati modificati")[0] or ATTRIBUZIONI["gem"]
    elif gem_xlsx:
        e, info = leggi_gem_xlsx(Path(gem_xlsx))
        elementi += e
        fonti_usate["gem"] = {"righe": len(e), "edizione": info.get("edizione", ""), "file": str(gem_xlsx)}
    if iarhp:
        e = leggi_iarhp(Path(iarhp), par)
        elementi += e
        fonti_usate["iarhp"] = {"righe": len(e), "file": str(iarhp)}
    if polimi:
        e = leggi_polimi(Path(polimi), par)
        elementi += e
        fonti_usate["polimi"] = {"righe": len(e), "file": str(polimi)}
    elementi_osm: list[dict] = []
    if osm is not None:
        risposta = osm if isinstance(osm, dict) else json.loads(Path(osm).read_text(encoding="utf-8"))
        elementi_osm = leggi_osm(risposta, par)
        fonti_usate["osm"] = {"righe": len(elementi_osm),
                              "data_dati": (risposta.get("osm3s") or {}).get("timestamp_osm_base", "")}
    gruppi = fondi(elementi + elementi_osm, par)
    # elementi dell'archivio CC BY: i gruppi con almeno una fonte non OSM, fusi SOLO dai membri non OSM
    cc: list[dict] = []
    osm_out: list[dict] = []
    centrali_regione: Counter = Counter()
    for g in gruppi:
        non_osm = [m for m in g["membri"] if m["fonte"] != "osm"]
        osm_m = [m for m in g["membri"] if m["fonte"] == "osm"]
        chiave = g["chiave"]
        if non_osm:
            f = elemento_fuso(non_osm)
            if osm_m:
                f["attributi"]["osm"] = [m["id_fonte"] for m in osm_m]
            lontani = [m for m in g["membri"][1:] if (m["attributi"].get("distanza_fusione_m") or 0)
                       > float(par["raggio_fusione_m"])]
            if lontani:
                # stesso impianto per nome e potenza, ma posizioni lontane: la posizione non è sicura
                f["attributi"]["posizione"] = "approssimata (fonti distanti)"
                f["attributi"]["distanza_fonti_m"] = max(m["attributi"]["distanza_fusione_m"] for m in lontani)
            r = reg.trova(f["lon"], f["lat"])
            if r:
                f["attributi"]["regione"] = r
            cc.append(f)
            reg_g = r
        else:
            reg_g = None
        for k, m in enumerate(osm_m):
            a = dict(m["attributi"])
            if non_osm or k > 0:
                a["doppione_di"] = chiave
            r = reg.trova(m["lon"], m["lat"])
            if r:
                a["regione"] = r
            a["chiave"] = m["chiave"]
            a["fonte"] = "osm"
            a["id_fonte"] = m["id_fonte"]
            osm_out.append({"tipo": m["tipo"], "nome": m["nome"], "lon": m["lon"], "lat": m["lat"], "attributi": a})
            if not non_osm and k == 0 and not a.get("doppione_di"):
                reg_g = r
        if g["tipo"] == "centrale" and reg_g and not g["membri"][0]["attributi"].get("doppione_di"):
            centrali_regione[reg_g] += 1
    terna_n = leggi_terna(terna)
    cop = calcola_copertura(centrali_regione, terna_n) if reg.geom else []
    oggi = dt.date.today().isoformat()
    attrib_cc = "; ".join(attribuzioni[f] for f in ("arpae_er", *sorted(k for k in fonti_usate if k.startswith("cat_")),
                                                     "rse", "jrc", "gem", "iarhp", "polimi") if f in fonti_usate)
    info = {"id": ID, "nome": "Impianti e derivazioni idroelettriche esistenti (fonti CC BY 4.0, CC0 1.0, IODL 2.0)",
            "fonte": ", ".join(f for f in fonti_usate if f != "osm"), "licenza": LICENZA_CC,
            "attribuzione": attrib_cc + "; " + MODIFICHE, "mostrabile": "true", "edizione": oggi,
            "fonti": fonti_usate, "parametri": {k: v for k, v in par.items() if not isinstance(v, dict)},
            "conteggi": dict(Counter(e["tipo"] for e in cc)),
            "terna": ("Fonte: Terna S.p.A., Dati statistici 2025 – Impianti di generazione (solo elaborazioni)"
                      if terna_n else "numeri di Terna non caricati: copertura non calcolata"),
            "copertura_min": par["copertura_min"], "url": JRC_REPO}
    n_cc = _scrivi(dest / f"{ID}.sqlite", info, cc, cop)
    n_osm = 0
    if osm is not None:
        info_osm = {"id": ID_OSM, "nome": "Impianti idroelettrici, sbarramenti e mulini – OpenStreetMap",
                    "fonte": "OpenStreetMap (Overpass)", "licenza": LICENZA_OSM, "attribuzione": ATTRIBUZIONI["osm"],
                    "mostrabile": "true", "edizione": fonti_usate["osm"]["data_dati"] or oggi,
                    "conteggi": dict(Counter(e["tipo"] for e in osm_out)),
                    "doppioni": sum(1 for e in osm_out if e["attributi"].get("doppione_di")),
                    "url": "https://www.openstreetmap.org/copyright"}
        n_osm = _scrivi(dest / f"{ID_OSM}.sqlite", info_osm, osm_out)
    return {"archivi": {ID: n_cc, ID_OSM: n_osm}, "fonti": fonti_usate,
            "conteggi": {"cc_by": dict(Counter(e["tipo"] for e in cc)), "osm": dict(Counter(e["tipo"] for e in osm_out))},
            "fusi": sum(1 for g in gruppi if len(g["membri"]) > 1),
            "osm_doppioni": sum(1 for e in osm_out if e["attributi"].get("doppione_di")),
            "copertura": cop, "dest": str(dest)}


# ------------------------------------------------------------------------------------------------- lettura (api)
def _connetti(p: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{Path(p)}?mode=ro&immutable=1", uri=True, check_same_thread=False)


def _percorsi(archivio: Path) -> tuple[Path, Path]:
    a = Path(archivio)
    if a.is_dir():
        return a / f"{ID}.sqlite", a / f"{ID_OSM}.sqlite"
    return a, a.with_name(f"{ID_OSM}.sqlite")


def _cerca(p: Path, bbox) -> list[dict]:
    if not p.exists():
        return []
    o, s, e, n = bbox
    db = _connetti(p)
    try:
        lic = dict(db.execute("SELECT chiave, valore FROM info").fetchall()).get("licenza", "")
        righe = db.execute("SELECT x.id, x.wkb, x.nome, x.tipo, x.attributi FROM elementi_rt r JOIN elementi x "
                           "ON x.id = r.id WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?",
                           (e, o, n, s)).fetchall()
    finally:
        db.close()
    out = []
    for i, w, nome, tipo, a in righe:
        g = swkb.loads(w)
        at = json.loads(a or "{}")
        out.append({**at, "id": i, "nome": nome or "", "tipo": tipo, "lon": g.x, "lat": g.y,
                    "licenza": at.get("licenza") or lic, "archivio": p.stem})
    return out


def vicini(archivio: Path, bbox, tipi: Iterable[str] | None = None, osm: bool = True) -> list[dict]:
    """Impianti dell'unione (CC BY + OSM senza doppioni) nel riquadro (O, S, E, N). `archivio`: `impianti.sqlite` o la
    cartella degli archivi. Ogni elemento: chiave, nome, tipo, lon, lat, fonte, fonti, potenza_mw, salto_m, posizione,
    licenza, archivio, … ([] se gli archivi mancano)."""
    p_cc, p_osm = _percorsi(archivio)
    out = _cerca(p_cc, bbox)
    if osm:
        out += [x for x in _cerca(p_osm, bbox) if not x.get("doppione_di")]
    if tipi is not None:
        tt = set(tipi)
        out = [x for x in out if x["tipo"] in tt]
    return out


def copertura(archivio: Path, regione: str | None = None) -> dict | list[dict] | None:
    """Righe della tabella `copertura` (tutte, o quella della regione; None se manca), con `sufficiente` (quota ≥
    copertura_min) e `copertura_min`."""
    p_cc, _ = _percorsi(archivio)
    if not p_cc.exists():
        return None if regione else []
    soglia = float(parametri()["copertura_min"])
    db = _connetti(p_cc)
    try:
        righe = db.execute("SELECT regione, localizzati, terna, quota FROM copertura").fetchall()
    finally:
        db.close()
    out = [{"regione": r, "localizzati": l, "terna": t, "quota": q, "copertura_min": soglia,
            "sufficiente": q is not None and q >= soglia} for r, l, t, q in righe]
    if regione is None:
        return out
    nome = nome_regione(regione)
    return next((x for x in out if x["regione"] == nome), None)


def esito_tratto(archivio: Path, regione: str | None, impianti_noti: bool) -> dict:
    """Stato di un tratto per lo scouting: «sfruttato» se ci sono impianti noti; senza impianti noti «libero» solo se la
    copertura della regione è almeno `copertura_min`, altrimenti «da verificare» (decisione del 18/12/2026)."""
    c = copertura(archivio, regione) if regione else None
    q = c.get("quota") if c else None
    soglia = float(parametri()["copertura_min"])
    if impianti_noti:
        return {"stato": "sfruttato", "copertura": q, "motivo": "impianti o derivazioni esistenti nel tratto"}
    if q is not None and q >= soglia:
        return {"stato": "libero", "copertura": q,
                "motivo": f"nessun impianto noto; copertura della regione {q:.0%} ≥ {soglia:.0%}"}
    if q is None:
        motivo = "nessun impianto noto; copertura della regione non disponibile"
    else:
        motivo = f"nessun impianto noto, ma la copertura della regione è {q:.0%} < {soglia:.0%}"
    return {"stato": "da verificare", "copertura": q, "motivo": motivo}


# ------------------------------------------------------------------------------------------ tratti sottesi
def _aggancia(rete, lon: float, lat: float, raggio_m: float):
    from .salti import _vicino
    return _vicino(rete, lon, lat, raggio_m)


def _risali(rete, tid: int, s: float, quota_obiettivo: float, d_max: float):
    """Risale l'asta principale (affluente con più area) dal punto (tid, s) fino alla prima quota ≥ obiettivo o a
    d_max. Restituisce (tratto, progressiva, distanza, raggiunta, intervalli da monte a valle)."""
    from .salti import _monte_principale
    pezzi = []          # (tratto, s_da, s_a) in ordine di risalita
    dist = 0.0
    t, s_fine = tid, s
    while True:
        ns = [n for n in (rete.per_tratto.get(t) or []) if n["progressiva_m"] < s_fine - 1e-6]
        for n in reversed(ns):
            d = dist + (s_fine - n["progressiva_m"])
            if d > d_max:
                s_lim = s_fine - (d_max - dist)
                pezzi.append((t, s_lim, s_fine))
                return t, s_lim, d_max, False, list(reversed(pezzi))
            if n["quota_m"] >= quota_obiettivo:
                pezzi.append((t, n["progressiva_m"], s_fine))
                return t, n["progressiva_m"], d, True, list(reversed(pezzi))
        if dist + s_fine > d_max:
            pezzi.append((t, s_fine - (d_max - dist), s_fine))
            return t, s_fine - (d_max - dist), d_max, False, list(reversed(pezzi))
        pezzi.append((t, 0.0, s_fine))
        dist += s_fine
        m = _monte_principale(rete, t)
        if m is None:
            return t, 0.0, dist, False, list(reversed(pezzi))
        t = m
        s_fine = float(rete.tratti[t]["lunghezza_m"] or 0)


def tratto_sotteso(rete, impianto: dict, presa: dict | None = None, par: dict | None = None) -> dict | None:
    """Tratto di fiume sotteso da una centrale. `rete`: `salti.Rete` o percorso dell'archivio della rete.

    * con `presa` ({lon, lat}, es. il nodo presa di IAR-HP collegato alla centrale): dal punto della presa verso valle
      fino alla centrale se è a valle sulla rete (stato «sotteso»); se la centrale sta su un altro corso d'acqua
      (derivazione fra bacini) il tratto va dalla presa verso valle fino alla quota della centrale (al più
      `risalita_max_m`), stato «sotteso (restituzione fuori asta)»;
    * senza presa e con `salto_m`: **presa stimata** risalendo l'asta principale dalla centrale fino alla quota
      centrale + salto, entro `risalita_max_m` (15 km): stato «sotteso stimato» (o «sotteso stimato (presa non
      raggiunta)» se a 15 km la quota non basta: si segna comunque il tratto risalito).
    None se la centrale (o la presa) non si aggancia alla rete entro `raggio_aggancio_m` o se manca il salto."""
    from . import salti
    par = par or parametri()
    if not isinstance(rete, salti.Rete):
        m = float(par["risalita_max_m"])
        rete = salti.leggi_rete(Path(rete), (impianto["lon"], impianto["lat"], impianto["lon"], impianto["lat"]),
                                margine_m=m + 1000)
    r = float(par["raggio_aggancio_m"])
    dmax = float(par["risalita_max_m"])
    c = _aggancia(rete, impianto["lon"], impianto["lat"], r)
    base = {"impianto": impianto.get("chiave") or impianto.get("id_fonte") or impianto.get("id"),
            "nome": impianto.get("nome", ""), "fonte": impianto.get("fonte")}
    if presa is not None:
        p = _aggancia(rete, presa["lon"], presa["lat"], r)
        if p is None:
            return None
        tp, sp = p
        zc = None
        if c is not None:
            tc, sc = c
            iv = salti._intervalli(rete, tp, sp, tc, sc) if _a_valle(rete, tp, sp, tc, sc, dmax * 4) else None
            if iv:
                return {**base, "stato": "sotteso", "presa": _punto(rete, tp, sp), "restituzione": _punto(rete, tc, sc),
                        "tracciato": mapping(rete.tracciato(iv)), "lunghezza_m": round(sum(b - a for _, a, b in iv), 1),
                        "salto_m": _salto(rete, tp, sp, tc, sc), "intervalli": iv}
            zc = rete.quota_a(tc, sc)
        zp = rete.quota_a(tp, sp)
        iv, fine = _scendi(rete, tp, sp, zc if zc is not None else -1e9, dmax)
        return {**base, "stato": "sotteso (restituzione fuori asta)", "presa": _punto(rete, tp, sp),
                "restituzione": _punto(rete, *fine), "tracciato": mapping(rete.tracciato(iv)),
                "lunghezza_m": round(sum(b - a for _, a, b in iv), 1),
                "salto_m": round(zp - (rete.quota_a(*fine) or zp), 2), "intervalli": iv}
    h = impianto.get("salto_m")
    if c is None or not h:
        return None
    tc, sc = c
    zc = rete.quota_a(tc, sc)
    tp, sp, d, raggiunta, iv = _risali(rete, tc, sc, zc + float(h), dmax)
    if not iv or d <= 0:
        return None
    return {**base, "stato": "sotteso stimato" if raggiunta else "sotteso stimato (presa non raggiunta)",
            "presa": _punto(rete, tp, sp), "restituzione": _punto(rete, tc, sc),
            "tracciato": mapping(rete.tracciato(iv)), "lunghezza_m": round(d, 1),
            "salto_m": round((rete.quota_a(tp, sp) or zc) - zc, 2), "salto_nominale_m": h, "intervalli": iv}


def _punto(rete, t, s):
    x, y = rete.punto_a(t, s)
    return [round(x, 6), round(y, 6)]


def _salto(rete, t1, s1, t2, s2):
    z1, z2 = rete.quota_a(t1, s1), rete.quota_a(t2, s2)
    return round(z1 - z2, 2) if z1 is not None and z2 is not None else None


def _a_valle(rete, t1, s1, t2, s2, d_max) -> bool:
    if t1 == t2:
        return s2 >= s1
    t = rete.tratti[t1].get("valle")
    dist = float(rete.tratti[t1]["lunghezza_m"] or 0) - s1
    visti = {t1}
    while t is not None and t in rete.tratti and t not in visti and dist <= d_max:
        if t == t2:
            return True
        visti.add(t)
        dist += float(rete.tratti[t]["lunghezza_m"] or 0)
        t = rete.tratti[t].get("valle")
    return False


def _scendi(rete, t, s, quota_fine: float, d_max: float):
    """Intervalli dal punto verso valle fino alla prima quota ≤ quota_fine o a d_max; (intervalli, (tratto, s) finale)."""
    iv = []
    dist = 0.0
    s0 = s
    visti = set()
    while t in rete.tratti and t not in visti:
        visti.add(t)
        L = float(rete.tratti[t]["lunghezza_m"] or 0)
        for n in rete.per_tratto.get(t) or []:
            if n["progressiva_m"] <= s0:
                continue
            d = dist + n["progressiva_m"] - s0
            if d > d_max or n["quota_m"] <= quota_fine:
                fine = min(n["progressiva_m"], s0 + (d_max - dist))
                iv.append((t, s0, fine))
                return iv, (t, fine)
        iv.append((t, s0, L))
        dist += L - s0
        v = rete.tratti[t].get("valle")
        if v is None or v not in rete.tratti or dist >= d_max:
            return iv, (t, L)
        t, s0 = v, 0.0
    return iv, (t, s0)


def _prese_a_monte(centrale: dict, tutti: list[dict], per_id: dict, passi_max: int = 30) -> list[dict]:
    """Prese e serbatoi che alimentano la centrale, risalendo i collegamenti della stessa fonte (IAR-HP: catene presa →
    presa → centrale, ID_UP/ID_DOWN) attraverso prese, serbatoi e opere idrauliche; la risalita si ferma alle altre
    centrali (il loro schema è un altro impianto)."""
    fonte = centrale.get("fonte")
    a_monte: dict[str, set] = {}             # id → id dei nodi a monte, dai legami nei due versi
    for y in tutti:
        if y.get("fonte") != fonte:
            continue
        iy = str(y.get("id_originale") or y.get("id_fonte"))
        for leg in y.get("collegato_a") or []:
            altro = str(leg.get("id"))
            if leg.get("verso") == "monte":
                a_monte.setdefault(iy, set()).add(altro)
            elif leg.get("verso") == "valle":
                a_monte.setdefault(altro, set()).add(iy)
    prese, visti = [], set()
    coda = [(str(centrale.get("id_originale") or centrale.get("id_fonte")), 0)]
    while coda:
        nodo, passi = coda.pop(0)
        if passi >= passi_max:
            continue
        for su in sorted(a_monte.get(nodo, ())):
            if su in visti:
                continue
            visti.add(su)
            y = per_id.get((fonte, su))
            if y is None or y is centrale or y["tipo"] == "centrale":
                continue
            if y["tipo"] in ("presa", "serbatoio"):
                prese.append(y)
            coda.append((su, passi + 1))
    return prese


def sottesi(archivio: Path, rete, bbox, par: dict | None = None) -> list[dict]:
    """Tratti sottesi dalle centrali nel riquadro: con le prese collegate (IAR-HP, `collegato_a`) «sotteso», con il salto
    nominale (JRC, PoliMi) e senza presa «sotteso stimato». `rete`: `salti.Rete` o percorso dell'archivio della rete
    (letta sul riquadro allargato di `risalita_max_m`)."""
    from . import salti
    par = par or parametri()
    m = float(par["risalita_max_m"])
    if not isinstance(rete, salti.Rete):
        rete = salti.leggi_rete(Path(rete), bbox, margine_m=m + 1000)
    tutti = vicini(archivio, salti.allarga(bbox, m))
    per_id: dict[tuple, dict] = {}
    for x in tutti:
        per_id[(x.get("fonte"), str(x.get("id_fonte")))] = x
        if x.get("id_originale"):
            per_id.setdefault((x.get("fonte"), str(x["id_originale"])), x)
    o, s, e, n = bbox
    out = []
    for x in tutti:
        if x["tipo"] != "centrale" or not (o <= x["lon"] <= e and s <= x["lat"] <= n):
            continue
        prese = _prese_a_monte(x, tutti, per_id)
        if prese:
            for y in prese:
                r = tratto_sotteso(rete, x, presa=y, par=par)
                if r:
                    r["presa_da"] = y.get("chiave")
                    out.append(r)
                if y.get("condotta"):
                    out.append({"impianto": x.get("chiave"), "nome": x.get("nome", ""), "fonte": y.get("fonte"),
                                "stato": "condotta", "presa_da": y.get("chiave"), "lunghezza_m": y.get("condotta_m"),
                                "tracciato": {"type": "MultiLineString", "coordinates": y["condotta"]}})
        else:
            r = tratto_sotteso(rete, x, par=par)
            if r:
                out.append(r)
    for r in out:
        r.pop("intervalli", None)
    return out


# ------------------------------------------------------------------------------------------------- riga di comando
def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("impianti", help="costruisce impianti.sqlite (CC BY) e impianti_osm.sqlite (ODbL)")
    p.add_argument("--dest", default=None, help=f"cartella degli archivi (predefinita {DATI})")
    p.add_argument("--jrc", default=None, help="CSV del JRC, oppure «scarica» (commit fisso)")
    p.add_argument("--arpae-er", default=None, help="impianti e derivazioni idroelettriche di Arpae: JSON di "
                   "«scarica_arpae_er», oppure «scarica» (servizio ENERGIAImpianti)")
    p.add_argument("--catasti", default=None, help="catasti regionali delle derivazioni (idro/catasti): «tutti», "
                   "un elenco «bolzano,liguria» o «nome=file.json»")
    p.add_argument("--rse", default=None, help="impianti idroelettrici dell'Atlante Integrato RSE: JSON del WFS, oppure "
                   "«scarica»")
    p.add_argument("--gem-archivio", default=None, help="gem_impianti.sqlite della fase 18")
    p.add_argument("--gem-xlsx", default=None, help="ripiego: zip o cartella dei tracker GEM")
    p.add_argument("--osm", default=None, help="risposta Overpass salvata da «impianti-osm»")
    p.add_argument("--iarhp", default=None, help="file, cartella o zip di IAR-HP (Zenodo 14040971)")
    p.add_argument("--polimi", default=None, help="XLSX del database PoliMi (Zenodo 14006948)")
    p.add_argument("--regioni", default=None, help="confini regionali (es. Reg01012026_g_WGS84.shp)")
    p.add_argument("--campo-regione", default=None, help="colonna del nome della regione (predefinito DEN_REG)")
    p.add_argument("--terna", default=None, help=f"CSV dei numeri di Terna (predefinito {TERNA_CSV.name})")
    p.set_defaults(funzione=_comando_costruisci)
    p = sub.add_parser("impianti-osm", help="scarica da Overpass gli oggetti idroelettrici di OSM in un file JSON")
    p.add_argument("--uscita", required=True)
    p.add_argument("--riquadro", default=None, help="O,S,E,N (predefinito: tutta Italia)")
    p.add_argument("--overpass", default=None, help="istanza di Overpass (predefinite: " + ", ".join(OVERPASS) + ")")
    p.add_argument("--tasselli", type=float, default=0.0, help="tasselli di N gradi invece di una query sola")
    p.set_defaults(funzione=_comando_osm)
    p = sub.add_parser("impianti-copertura", help="copertura per regione (impianti localizzati / Terna)")
    p.add_argument("--archivio", default=None)
    p.set_defaults(funzione=lambda a: copertura(Path(a.archivio or DATI / f"{ID}.sqlite")))
    p = sub.add_parser("impianti-vicini", help="impianti dell'unione in un riquadro (e tratti sottesi con --rete)")
    p.add_argument("--archivio", default=None)
    p.add_argument("--riquadro", required=True, help="O,S,E,N")
    p.add_argument("--rete", default=None, help="rete_<regione>.sqlite: aggiunge i tratti sottesi")
    p.set_defaults(funzione=_comando_vicini)


def _comando_costruisci(a) -> dict:
    return costruisci(dest=Path(a.dest) if a.dest else None, jrc=a.jrc, gem_archivio=a.gem_archivio,
                      gem_xlsx=a.gem_xlsx, osm=Path(a.osm) if a.osm else None, iarhp=a.iarhp, polimi=a.polimi,
                      regioni=Path(a.regioni) if a.regioni else None, campo_regione=a.campo_regione,
                      terna=Path(a.terna) if a.terna else None, arpae_er=a.arpae_er, rse=a.rse,
                      catasti=_catasti_scelti(a.catasti))


def _catasti_scelti(testo):
    from . import catasti as C
    return C.scelta(testo)


def _comando_osm(a) -> dict:
    bbox = tuple(float(v) for v in a.riquadro.split(",")) if a.riquadro else None
    return scarica_osm(Path(a.uscita), bbox, a.overpass, a.tasselli)


def _comando_vicini(a) -> dict:
    arch = Path(a.archivio or DATI / f"{ID}.sqlite")
    bbox = tuple(float(v) for v in a.riquadro.split(","))
    out = {"impianti": vicini(arch, bbox)}
    if a.rete:
        out["sottesi"] = sottesi(arch, Path(a.rete), bbox)
    return out
