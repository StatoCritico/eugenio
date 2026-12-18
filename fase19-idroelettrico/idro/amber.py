"""AMBER Barrier Atlas: **solo elaborazioni** (decisione di Paolo del 18/12/2026, domanda 4 di 10; come Econnextion di
Terna nella fase 18). Agente E, 18/12/2026.

L'Atlas (AMBER Consortium 2020, «The AMBER Barrier Atlas. A Pan-European database of artificial instream barriers»,
versione 1.0 del 29/06/2020, https://amber.international/european-barrier-atlas/, circa 630.000 sbarramenti) è
«copyright-protected» (così lo cita l'EEA) e non ha una licenza aperta. Quindi:

* il file si **scarica a mano sull'host** dalla pagina dell'Atlas (oggi gestito dalla Blue Rivers Foundation) e si legge
  con `python -m idro amber --sorgente …`: l'archivio `amber.sqlite` ha `mostrabile = false` e non va mai nel repository;
* lo scouting lo usa solo per **riconoscere i salti veri** fra i gradini del DTM e fra le traverse di OpenStreetMap e
  per **l'altezza** del salto esistente (tipo A); nella risposta e nella relazione compare **solo l'esito** (es.
  «traversa censita, 3,2 m, fonte AMBER»), **mai** coordinate, geometrie, identificativi o schede AMBER;
* uno sbarramento AMBER che non coincide con un gradino o con una traversa OSM non crea un'alternativa (si conta soltanto
  negli avvisi).

Formato del file: la pagina dell'Atlas non si è potuta aprire dal workspace di Claude (18/12/2026, richiesta non
autorizzata in tempo). I nomi dei campi vengono dal servizio dell'EEA che pubblica l'Atlas («amber_data»: `guid`,
`basin_name`, `db_name`, `label_atla`, `country`, `zhyd`, `outlet`, `h_class`, `height`, `type`, `cc`) e dalla copia
dell'IGB di Berlino (`guid`, `type`, `height_cla`, `country`, `latitude_s`, `longitude_`): il lettore cerca le colonne
con le liste di nomi candidati di `[amber.colonne]` in `regole.toml` (CSV, GPKG, SHP, GeoJSON, zip) e, se non trova id o
coordinate, si ferma e stampa le colonne trovate. **Da controllare sul file vero.**
"""
from __future__ import annotations

import csv
import io
import json
import logging
import zipfile
from pathlib import Path

from shapely.geometry import Point

from . import DATI, sezione
from .archivi import allarga, cerca, in_metri, leggi_info, scrivi

log = logging.getLogger(__name__)

ID = "amber"
NOME = "AMBER Barrier Atlas v1.0 (AMBER Consortium, 2020)"
URL = "https://amber.international/european-barrier-atlas/"
LICENZA = "protetto da diritto d'autore, nessuna licenza aperta: solo elaborazioni"
ATTRIBUZIONE = ("AMBER Consortium (2020). The AMBER Barrier Atlas. A Pan-European database of artificial instream "
                "barriers. Version 1.0 June 29th 2020. https://amber.international/european-barrier-atlas/")
# tipi dell'Atlas → nomi italiani (dam, weir, sluice, culvert, ford, ramp/bed sill, other, unknown)
TIPI = {"dam": "diga", "weir": "traversa", "sluice": "chiusa", "culvert": "tombino", "ford": "guado",
        "ramp": "rampa o briglia", "bed sill": "rampa o briglia", "ramp/bed sill": "rampa o briglia",
        "other": "altro sbarramento", "unknown": "sbarramento di tipo ignoto"}
COLONNE = {"id": ["guid", "GUID", "barrier_id", "id", "ID"],
           "tipo": ["type", "Type", "TYPE", "barrier_type", "LabelAtlas", "label_atla"],
           "altezza": ["height", "Height", "HEIGHT", "height_m"],
           "classe_altezza": ["h_class", "height_cla", "height_class", "HeightClass"],
           "lon": ["longitude", "Longitude", "lon", "LON", "Longitude_WGS84", "longitude_", "X", "x"],
           "lat": ["latitude", "Latitude", "lat", "LAT", "Latitude_WGS84", "latitude_s", "Y", "y"],
           "paese": ["cc", "country", "Country", "COUNTRY"]}
ITALIA = ("it", "ita", "italy", "italia")
ITALIA_BBOX = (6.6, 35.4, 18.6, 47.1)


def parametri(**sovrascritti) -> dict:
    p = {"raggio_conferma_m": 60.0, "tipi_salto": ["dam", "weir", "sluice", "ramp", "bed sill", "ramp/bed sill", "other"],
         "colonne": {}}
    p.update(sezione("amber"))
    p.update({k: v for k, v in sovrascritti.items() if v is not None})
    return p


def tipo_normale(v) -> str:
    t = str(v or "").strip().lower()
    return t if t in TIPI else ("ramp" if "ramp" in t or "sill" in t else (t or "unknown"))


def _num(v) -> float | None:
    try:
        x = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return x if x == x and x > 0 else None      # 0 nell'Atlas = altezza non nota


def _righe(sorgente: Path) -> list[dict]:
    s = Path(sorgente)
    suf = s.suffix.lower()
    if suf == ".csv":
        testo = s.read_text(encoding="utf-8-sig", errors="replace")
        dial = csv.Sniffer().sniff(testo[:5000], delimiters=",;\t")
        return list(csv.DictReader(io.StringIO(testo), dialect=dial))
    if suf in (".geojson", ".json"):
        d = json.loads(s.read_text(encoding="utf-8"))
        out = []
        for f in d["features"]:
            p = dict(f.get("properties") or {})
            if f.get("geometry") and f["geometry"]["type"] == "Point":
                p.setdefault("longitude", f["geometry"]["coordinates"][0])
                p.setdefault("latitude", f["geometry"]["coordinates"][1])
            out.append(p)
        return out
    if suf == ".zip":
        with zipfile.ZipFile(s) as z:
            csvs = [n for n in z.namelist() if n.lower().endswith(".csv")]
            if csvs:
                testo = z.read(csvs[0]).decode("utf-8-sig", errors="replace")
                dial = csv.Sniffer().sniff(testo[:5000], delimiters=",;\t")
                return list(csv.DictReader(io.StringIO(testo), dialect=dial))
        percorso = f"/vsizip/{s}"
    else:
        percorso = str(s)
    import pyogrio  # noqa: PLC0415 - solo sull'host
    df = pyogrio.read_dataframe(percorso, bbox=ITALIA_BBOX)
    if df.crs is not None and df.crs.to_epsg() != 4326:
        df = df.to_crs(4326)
    out = []
    for _, r in df.iterrows():
        p = {k: r[k] for k in df.columns if k != "geometry"}
        if r.geometry is not None and r.geometry.geom_type == "Point":
            p.setdefault("longitude", r.geometry.x)
            p.setdefault("latitude", r.geometry.y)
        out.append(p)
    return out


def _colonna(chiavi, candidati):
    low = {k.lower(): k for k in chiavi}
    for c in candidati:
        if c in chiavi:
            return c
        if c.lower() in low:
            return low[c.lower()]
    return None


def leggi(sorgente: Path, par: dict | None = None) -> list[dict]:
    """Sbarramenti italiani (paese IT o, senza paese, dentro il riquadro dell'Italia): [{id, tipo, altezza_m,
    classe_altezza, lon, lat}]. ValueError con le colonne trovate se mancano id o coordinate."""
    par = par or parametri()
    righe = _righe(Path(sorgente))
    if not righe:
        return []
    cand = {k: (par.get("colonne") or {}).get(k, v) for k, v in COLONNE.items()}
    k = {x: _colonna(list(righe[0]), c) for x, c in cand.items()}
    if not (k["lon"] and k["lat"]):
        raise ValueError(f"AMBER: coordinate non trovate fra le colonne {list(righe[0])}: aggiungere i nomi in "
                         "[amber.colonne] di regole.toml")
    o, s, e, n = ITALIA_BBOX
    out = []
    for i, r in enumerate(righe):
        try:
            lon, lat = float(str(r[k["lon"]]).replace(",", ".")), float(str(r[k["lat"]]).replace(",", "."))
        except (TypeError, ValueError):
            continue
        paese = str(r.get(k["paese"]) or "").strip().lower() if k["paese"] else ""
        if paese and paese not in ITALIA:
            continue
        if not paese and not (o <= lon <= e and s <= lat <= n):
            continue
        out.append({"id": str(r.get(k["id"]) if k["id"] else i), "tipo": tipo_normale(r.get(k["tipo"]) if k["tipo"] else ""),
                    "altezza_m": _num(r.get(k["altezza"])) if k["altezza"] else None,
                    "classe_altezza": str(r.get(k["classe_altezza"]) or "") if k["classe_altezza"] else "",
                    "lon": lon, "lat": lat})
    return out


def costruisci(sorgente: Path, dest: Path | None = None) -> dict:
    """Scrive `amber.sqlite` (punti; `mostrabile = false`). Solo sull'host, mai nel repository."""
    el = leggi(Path(sorgente))
    dest = Path(dest or DATI) / f"{ID}.sqlite"
    n = scrivi(dest, {"id": ID, "nome": NOME, "fonte": "AMBER Consortium", "url": URL, "licenza": LICENZA,
                      "attribuzione": ATTRIBUZIONE, "mostrabile": "false", "edizione": "1.0 (29/06/2020)"},
               ((Point(x["lon"], x["lat"]), "", x["tipo"], {"altezza_m": x["altezza_m"], "classe_altezza": x["classe_altezza"],
                                                             "guid": x["id"]}) for x in el))
    log.info("scritto %s: %d sbarramenti italiani", dest, n)
    return {"archivio": str(dest), "sbarramenti": n, "con_altezza": sum(1 for x in el if x["altezza_m"])}


def _archivio(archivio: Path | None) -> Path:
    a = Path(archivio or DATI)
    return a if a.suffix == ".sqlite" else a / f"{ID}.sqlite"


def disponibile(archivio: Path | None) -> bool:
    return _archivio(archivio).exists()


def vicini(archivio: Path | None, bbox) -> list[dict]:
    """USO INTERNO (mai nelle risposte): sbarramenti nel riquadro, {tipo, altezza_m, lon, lat}."""
    return [{"tipo": x["tipo"], "altezza_m": x.get("altezza_m"), "classe_altezza": x.get("classe_altezza", ""),
             "lon": x["geom"].x, "lat": x["geom"].y} for x in cerca(_archivio(archivio), bbox)]


def conferma(sbarramenti: list[dict], lon: float, lat: float, raggio_m: float | None = None,
             par: dict | None = None) -> dict | None:
    """Sbarramento AMBER «da salto» (diga, traversa, chiusa, rampa…) entro `raggio_m` dal punto, già letto con `vicini`.
    Risposta **senza coordinate**: {tipo, tipo_it, altezza_m, distanza_m, esito, fonte}; None se non c'è."""
    par = par or parametri()
    r = float(raggio_m if raggio_m is not None else par["raggio_conferma_m"])
    tipi = set(par["tipi_salto"])
    p = in_metri(Point(lon, lat))
    meglio = None
    for b in sbarramenti:
        if b["tipo"] not in tipi:
            continue
        d = float(p.distance(in_metri(Point(b["lon"], b["lat"]))))
        if d <= r and (meglio is None or d < meglio[0]):
            meglio = (d, b)
    if meglio is None:
        return None
    d, b = meglio
    return {"tipo": b["tipo"], "tipo_it": TIPI.get(b["tipo"], b["tipo"]), "altezza_m": b.get("altezza_m"),
            "distanza_m": round(d), "esito": esito_testo(b), "fonte": "AMBER"}


def esito_testo(b: dict) -> str:
    """«traversa censita, 3,2 m, fonte AMBER» (o senza altezza)."""
    h = b.get("altezza_m")
    alt = f", {h:.1f} m".replace(".", ",") if h else ""
    return f"{TIPI.get(b['tipo'], b['tipo'])} censita{alt}, fonte AMBER"


def info(archivio: Path | None) -> dict:
    return leggi_info(_archivio(archivio))


def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("amber", help="amber.sqlite dal file dell'AMBER Barrier Atlas scaricato a mano (solo elaborazioni)")
    p.add_argument("--sorgente", required=True, help="CSV, GPKG, SHP, GeoJSON o zip dell'Atlas")
    p.add_argument("--dest", default=None)
    p.set_defaults(funzione=lambda a: costruisci(Path(a.sorgente), a.dest))


__all__ = ["leggi", "costruisci", "vicini", "conferma", "esito_testo", "disponibile", "allarga"]
