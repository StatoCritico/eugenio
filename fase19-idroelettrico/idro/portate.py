"""Portate nei nodi della rete (§ 2.2 del contratto, agente C, 18/12/2026).

Archivi delle portate (`portate_efas.sqlite`, `portate_riveratlas.sqlite`), tutti con lo stesso schema:

    CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)
    CREATE TABLE celle (id INTEGER PRIMARY KEY, lon REAL, lat REAL, area_ups_km2 REAL,
                        q_media REAL, durata TEXT, mensili TEXT, anni TEXT, extra TEXT)
    CREATE VIRTUAL TABLE celle_rt USING rtree(id, minx, maxx, miny, maxy)

- `durata`: JSON con la portata (m³/s) superata per 10, 20, …, 360, 365 giorni (37 valori), `null` se non stimabile;
- `mensili`: JSON con le 12 medie mensili (gennaio→dicembre), `null` se la fonte non le ha;
- `extra`: JSON facoltativo (colonna in più rispetto al contratto: RiverATLAS vi mette la minima e la massima mensile).

`q_nodo(lon, lat, area_km2, archivi)` aggancia il nodo alla cella EFAS con l'area a monte più simile entro
`raggio_aggancio_km` e scala per area (Q_nodo = Q_cella × area_nodo / area_cella); se non trova una cella adatta usa
RiverATLAS. `correggi(q, stazione)` applica il fattore di una stazione di misura (`stazioni_correzione.csv`).

Solo sqlite3, numpy e pyproj: lo legge anche l'api.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import sqlite3
import tomllib
from collections.abc import Iterable
from pathlib import Path

from pyproj import Transformer

QUI = Path(__file__).resolve().parent
REGOLE = QUI / "regole.toml"        # sezioni [portate], [deflusso_ecologico], [energia]
STAZIONI = QUI / "stazioni_correzione.csv"
# cartella degli archivi: sul server /srv/energia/dati/idro (nel container /dati/idro); temporanei cancellati alla fine
DATI = Path(os.environ.get("IDRO_DATI") or (Path(os.environ.get("DATI", "/srv/energia/dati")) / "idro"))
TEMPORANEI = Path(os.environ.get("IDRO_TMP", "/srv/lavoro/idro_tmp"))

VERSIONE_FORMATO = "1"
GIORNI_DURATA = tuple(list(range(10, 361, 10)) + [365])     # 37 valori
NOMI_ARCHIVI = {"efas": "portate_efas.sqlite", "riveratlas": "portate_riveratlas.sqlite"}
COLONNE_STAZIONI = ("codice", "nome", "lon", "lat", "area_km2", "q_media_misurata", "periodo", "fonte", "licenza")

_A_3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
_cache: dict = {}


def regole(percorso: Path | None = None) -> dict:
    """Contenuto di `regole.toml` (letto una volta sola; sezioni [portate], [deflusso_ecologico], [energia])."""
    p = Path(percorso or REGOLE)
    if p not in _cache:
        _cache[p] = tomllib.loads(p.read_text(encoding="utf-8"))
    return _cache[p]


def in_metri(lon: float, lat: float) -> tuple[float, float]:
    """Punto EPSG:4326 → EPSG:3035 (metri)."""
    x, y = _A_3035.transform(lon, lat)
    return float(x), float(y)


def distanza_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    x1, y1 = in_metri(lon1, lat1)
    x2, y2 = in_metri(lon2, lat2)
    return math.hypot(x2 - x1, y2 - y1)


# --------------------------------------------------------------------------------------------------- archivi (§ 2.2)

def scrivi_celle(percorso: Path, info: dict, celle: Iterable[dict]) -> int:
    """Scrive l'archivio delle portate (sostituisce quello di prima solo alla fine, con `os.replace`).
    `celle`: dizionari con lon, lat, area_ups_km2, q_media, durata (37 o None), mensili (12 o None), anni, extra."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(f".{percorso.name}.tmp{os.getpid()}")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    try:
        db.execute("CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)")
        db.execute("CREATE TABLE celle (id INTEGER PRIMARY KEY, lon REAL, lat REAL, area_ups_km2 REAL, q_media REAL, "
                   "durata TEXT, mensili TEXT, anni TEXT, extra TEXT)")
        db.execute("CREATE VIRTUAL TABLE celle_rt USING rtree(id, minx, maxx, miny, maxy)")
        n = 0
        for c in celle:
            n += 1
            dur = c.get("durata")
            men = c.get("mensili")
            if dur is not None and len(dur) != len(GIORNI_DURATA):
                raise ValueError(f"curva di durata con {len(dur)} valori invece di {len(GIORNI_DURATA)}")
            if men is not None and len(men) != 12:
                raise ValueError(f"{len(men)} medie mensili invece di 12")
            lon, lat = float(c["lon"]), float(c["lat"])
            db.execute("INSERT INTO celle VALUES (?,?,?,?,?,?,?,?,?)",
                       (n, lon, lat, float(c["area_ups_km2"]), float(c["q_media"]),
                        None if dur is None else json.dumps([_r(v) for v in dur]),
                        None if men is None else json.dumps([_r(v) for v in men]),
                        c.get("anni"), json.dumps(c["extra"]) if c.get("extra") else None))
            db.execute("INSERT INTO celle_rt VALUES (?,?,?,?,?)", (n, lon, lon, lat, lat))
        meta = {"versione_formato": VERSIONE_FORMATO, "data_costruzione": dt.date.today().isoformat(), **(info or {}),
                "n_elementi": n}
        db.executemany("INSERT OR REPLACE INTO info VALUES (?,?)", [(k, str(v)) for k, v in meta.items()])
        db.commit()
    except BaseException:
        db.close()
        tmp.unlink(missing_ok=True)
        raise
    db.close()
    os.replace(tmp, percorso)
    return n


def _r(v) -> float | None:
    """Arrotonda a 4 cifre significative (le portate del modello non valgono di più): archivi più piccoli."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    v = float(v)
    return 0.0 if v == 0 else float(f"{v:.4g}")


def _connetti(percorso: Path) -> sqlite3.Connection:
    # immutable=1: quando l'host sostituisce l'archivio (os.replace) le letture già aperte finiscono sul file vecchio
    return sqlite3.connect(f"file:{Path(percorso)}?mode=ro&immutable=1", uri=True, check_same_thread=False)


def leggi_info(percorso: Path) -> dict:
    """Tabella info come dizionario ({} se l'archivio manca o non si legge)."""
    p = Path(percorso)
    if not p.exists():
        return {}
    try:
        db = _connetti(p)
        try:
            return dict(db.execute("SELECT chiave, valore FROM info").fetchall())
        finally:
            db.close()
    except sqlite3.Error:
        return {}


def celle_vicine(percorso: Path, lon: float, lat: float, raggio_km: float) -> list[dict]:
    """Celle dell'archivio entro `raggio_km` dal punto, con la distanza in metri (EPSG:3035), dalla più vicina."""
    dy = raggio_km * 1000 / 110_574.0
    dx = raggio_km * 1000 / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    db = _connetti(percorso)
    try:
        righe = db.execute(
            "SELECT c.id, c.lon, c.lat, c.area_ups_km2, c.q_media, c.durata, c.mensili, c.anni, c.extra "
            "FROM celle_rt r JOIN celle c ON c.id = r.id "
            "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?",
            (lon + dx, lon - dx, lat + dy, lat - dy)).fetchall()
    finally:
        db.close()
    out = []
    for i, x, y, a, q, dur, men, anni, extra in righe:
        d = distanza_m(lon, lat, x, y)
        if d <= raggio_km * 1000:
            out.append({"id": i, "lon": x, "lat": y, "area_ups_km2": a, "q_media": q,
                        "durata": json.loads(dur) if dur else None, "mensili": json.loads(men) if men else None,
                        "anni": anni, "extra": json.loads(extra) if extra else None, "distanza_m": d})
    return sorted(out, key=lambda c: c["distanza_m"])


# ------------------------------------------------------------------------------------------------ portata nel nodo

def _archivi(archivi) -> dict[str, Path]:
    """Accetta la cartella degli archivi o un dizionario {"efas": percorso, "riveratlas": percorso}."""
    if isinstance(archivi, dict):
        return {k: Path(v) for k, v in archivi.items() if v}
    base = Path(archivi or DATI)
    return {k: base / v for k, v in NOMI_ARCHIVI.items()}


def _scarto(a_cella: float, a_nodo: float) -> float:
    """Distanza fra due aree in scala logaritmica (0 = uguali; ln 2 = una doppia dell'altra)."""
    return abs(math.log(max(a_cella, 1e-9) / max(a_nodo, 1e-9)))


def _scala(cella: dict, area_km2: float, fonte: str, file: Path) -> dict:
    f = area_km2 / cella["area_ups_km2"]
    return {"q_media": cella["q_media"] * f,
            "durata": None if cella["durata"] is None else [None if v is None else v * f for v in cella["durata"]],
            "mensili": None if cella["mensili"] is None else [None if v is None else v * f for v in cella["mensili"]],
            "fonte": fonte, "anni": cella.get("anni"), "fattore_area": f,
            "cella": {"id": cella["id"], "lon": cella["lon"], "lat": cella["lat"],
                      "area_ups_km2": cella["area_ups_km2"], "distanza_m": round(cella["distanza_m"], 1),
                      "archivio": file.name},
            "extra": cella.get("extra"), "avvisi": []}


def _migliore(file: Path, lon: float, lat: float, area_km2: float, raggio_km: float):
    """Cella con l'area a monte più simile entro il raggio (a parità, la più vicina)."""
    if not file.exists():
        return None
    celle = [c for c in celle_vicine(file, lon, lat, raggio_km) if c["area_ups_km2"] and c["area_ups_km2"] > 0]
    if not celle:
        return None
    return min(celle, key=lambda c: (round(_scarto(c["area_ups_km2"], area_km2), 6), c["distanza_m"]))


def q_nodo(lon: float, lat: float, area_km2: float, archivi=None, r: dict | None = None) -> dict | None:
    """Portata nel nodo (lon, lat) con area drenata `area_km2`.

    Risposta: {"q_media", "durata" (37 o None), "mensili" (12 o None), "fonte" ("efas" | "riveratlas"), "cella",
    "fattore_area", "anni", "avvisi"}; None se nessun archivio ha una cella vicina."""
    p = (r or regole())["portate"]
    file = _archivi(archivi)
    lim = math.log(p["rapporto_area_max"])
    avvisi: list[str] = []
    scelta = None
    fe = file.get("efas")
    c = _migliore(fe, lon, lat, area_km2, p["raggio_aggancio_km"]) if fe else None
    if c is not None and _scarto(c["area_ups_km2"], area_km2) <= lim:
        scelta = _scala(c, area_km2, "efas", fe)
    else:
        if fe is None or not fe.exists():
            avvisi.append("archivio EFAS non ancora preparato sul server: uso RiverATLAS")
        elif c is None:
            avvisi.append(f"nessuna cella EFAS entro {p['raggio_aggancio_km']:g} km: uso RiverATLAS")
        else:
            avvisi.append(f"la cella EFAS più simile ha area a monte {c['area_ups_km2']:.0f} km² contro "
                          f"{area_km2:.0f} km² del nodo: uso RiverATLAS")
        fr = file.get("riveratlas")
        t = _migliore(fr, lon, lat, area_km2, p["raggio_riveratlas_km"]) if fr else None
        if t is not None and _scarto(t["area_ups_km2"], area_km2) <= lim:
            scelta = _scala(t, area_km2, "riveratlas", fr)
            scelta["avvisi"].append("portata da RiverATLAS (modello WaterGAP, medie 1971–2000): solo la media annua, "
                                    "senza medie mensili né curva di durata")
        elif c is not None or t is not None:
            # nessun aggancio buono: si usa il meno lontano per area, dichiarandolo
            m = min((x for x in (c, t) if x is not None), key=lambda x: _scarto(x["area_ups_km2"], area_km2))
            fonte = "efas" if m is c else "riveratlas"
            scelta = _scala(m, area_km2, fonte, fe if m is c else fr)
            scelta["avvisi"].append(f"aggancio incerto: area della cella {m['area_ups_km2']:.0f} km² lontana da "
                                    f"quella del nodo ({area_km2:.0f} km²), portata da verificare")
    if scelta is None and fe is not None and fe.exists() and float(p.get("raggio_esteso_km", 0)) > p["raggio_aggancio_km"]:
        e = _migliore(fe, lon, lat, area_km2, float(p["raggio_esteso_km"]))
        if e is not None:
            scelta = _scala(e, area_km2, "efas", fe)
            scelta["avvisi"].append(f"nessuna cella EFAS entro {p['raggio_aggancio_km']:g} km e nessun tratto RiverATLAS: "
                                    f"portata scalata per area dalla cella a {e['distanza_m'] / 1000:.1f} km "
                                    f"({e['area_ups_km2']:.0f} km² a monte), aggancio incerto, da verificare")
    if scelta is None:
        return None
    scelta["avvisi"] = avvisi + scelta["avvisi"]
    if area_km2 < p["soglia_affidabile_km2"]:
        scelta["avvisi"].append(f"bacino piccolo ({area_km2:.1f} km² < {p['soglia_affidabile_km2']:g} km²): la portata "
                                "del modello è poco affidabile, serve una misura o uno studio idrologico")
    return scelta


# ------------------------------------------------------------------------------------- correzione con le stazioni

def leggi_stazioni(percorso: Path | None = None) -> list[dict]:
    """Stazioni di `stazioni_correzione.csv` (solo le righe con i numeri compilati)."""
    p = Path(percorso or STAZIONI)
    if not p.exists():
        return []
    out = []
    with p.open(encoding="utf-8", newline="") as f:
        for riga in csv.DictReader(f):
            try:
                s = dict(riga)
                for k in ("lon", "lat", "area_km2", "q_media_misurata"):
                    s[k] = float(str(riga[k]).replace(",", "."))
            except (KeyError, TypeError, ValueError):
                continue
            out.append(s)
    return out


def fattore_stazione(stazione: dict, archivi=None, r: dict | None = None) -> dict:
    """Aggiunge alla stazione `q_modello` (q_nodo alla stazione) e `fattore` = q_media_misurata / q_modello."""
    q = q_nodo(stazione["lon"], stazione["lat"], stazione["area_km2"], archivi, r)
    s = dict(stazione)
    if q and q["q_media"] > 0:
        s["q_modello"] = q["q_media"]
        s["fonte_modello"] = q["fonte"]
        s["fattore"] = stazione["q_media_misurata"] / q["q_media"]
    return s


def stazione_vicina(lon: float, lat: float, area_km2: float, stazioni: list[dict], r: dict | None = None):
    """Stazione con fattore più adatta al nodo: entro `raggio_stazione_km` e con area simile (la più simile).
    Che sia sulla stessa asta non si può sapere qui: lo dice l'avviso di `correggi`."""
    p = (r or regole())["portate"]
    lim = math.log(p["rapporto_area_stazione_max"])
    buone = [s for s in stazioni if s.get("fattore") and _scarto(s["area_km2"], area_km2) <= lim
             and distanza_m(lon, lat, s["lon"], s["lat"]) <= p["raggio_stazione_km"] * 1000]
    return min(buone, key=lambda s: _scarto(s["area_km2"], area_km2)) if buone else None


def correggi(q: dict, stazione: dict | None, r: dict | None = None) -> dict:
    """Portata `q` (risposta di q_nodo) moltiplicata per il fattore della stazione (portata misurata / modello)."""
    if not q or not stazione or not stazione.get("fattore"):
        return q
    p = (r or regole())["portate"]
    f = float(stazione["fattore"])
    out = dict(q)
    out["q_media"] = q["q_media"] * f
    out["durata"] = None if q.get("durata") is None else [None if v is None else v * f for v in q["durata"]]
    out["mensili"] = None if q.get("mensili") is None else [None if v is None else v * f for v in q["mensili"]]
    out["correzione"] = {"stazione": stazione.get("codice"), "nome": stazione.get("nome"), "fattore": f,
                         "periodo": stazione.get("periodo"), "fonte": stazione.get("fonte"),
                         "licenza": stazione.get("licenza")}
    out["avvisi"] = list(q.get("avvisi", [])) + [
        f"portata corretta con la stazione {stazione.get('nome') or stazione.get('codice')} (fattore {f:.2f}): "
        "verificare che sia sulla stessa asta"]
    if not p["fattore_min"] <= f <= p["fattore_max"]:
        out["avvisi"].append(f"fattore della stazione {f:.2f} fuori da [{p['fattore_min']:g}, {p['fattore_max']:g}]: "
                             "modello e misura molto diversi")
    return out
