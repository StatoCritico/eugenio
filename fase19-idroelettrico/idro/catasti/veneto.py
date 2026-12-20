"""Regione del Veneto – «Centrale idroelettrica autorizzata. PTRC 2020» (`rv:c1103015338_centraleidroaut`).

Unico strato aperto del Veneto sugli impianti idroelettrici (il Veneto non pubblica le derivazioni): 17 centrali di
potenza superiore a 10 MW, elemento puntuale della tavola 3 del PTRC 2020, digitalizzato dalla Direzione Pianificazione
territoriale dai dati di Enel Green Power. Metadato idt2 `r_veneto:c1103015338_CentraleIdroAut.shp` (dateStamp
2020-08-01): useLimitation «IODL 2.0», otherConstraints http://publications.europa.eu/resource/authority/licence/IODL_2_0
(verificato il 20/12/2026). La IODL 2.0 permette di mostrare e ridistribuire con l'attribuzione.

Campi: `impianto` (nome), `potenza mw`, `link` (scheda sul sito del gestore: **non** si tiene, identifica il
concessionario). Niente prese né restituzioni: solo centrali, con `potenza_mw` (potenza efficiente dichiarata dalla
tavola del PTRC) e posizione «esatta». Coordinate chieste al servizio in EPSG:4326 (8 decimali; i dati sono in
EPSG:3003).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
import urllib.parse
from pathlib import Path

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_veneto"
NOME = "Regione del Veneto – Centrali idroelettriche autorizzate (PTRC 2020)"
LICENZA = "IODL 2.0"
ATTRIBUZIONE = ("Regione del Veneto – Direzione Pianificazione territoriale: «Centrale idroelettrica autorizzata. "
                "PTRC 2020» (Infrastruttura dati territoriali del Veneto), IODL 2.0")
URL = "https://idt2-geoserver.regione.veneto.it/geoserver/wfs"
STRATO = "rv:c1103015338_centraleidroaut"
TABELLA = "Veneto PTRC 2020 c1103015338_centraleidroaut"


def _url() -> str:
    # niente propertyName: il campo «potenza mw» ha uno spazio e il GeoServer lo rifiuta; i campi sono solo tre
    q = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": STRATO,
         "outputFormat": "application/json", "srsName": "EPSG:4326"}
    return f"{URL}?{urllib.parse.urlencode(q)}"


def scarica(dest: Path) -> Path:
    """17 elementi: nessuna paginazione serve (il servizio non ha un limite sotto le migliaia)."""
    d = json.loads(I._apri(_url()).decode("utf-8"))
    if not d.get("features"):
        raise RuntimeError("Veneto: nessuna centrale nella risposta del WFS")
    for f in d["features"]:                        # la scheda del gestore non serve e non si tiene
        (f.get("properties") or {}).pop("link", None)
    d["url"] = URL
    d["scaricato"] = dt.datetime.now().isoformat(timespec="seconds")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    log.info("veneto: %d centrali scaricate", len(d["features"]))
    return dest


def _nome(v) -> str:
    """«'Arsie'''» (apostrofi raddoppiati nel dato) → «Arsie»."""
    return re.sub(r"\s+", " ", I._testo(v).replace("'", " ")).strip()


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    crs = ((d.get("crs") or {}).get("properties") or {}).get("name") or "EPSG:4326"
    trasf = None
    if not crs.endswith((":4326", "::4326", "CRS84")):
        from pyproj import Transformer
        epsg = re.search(r"(\d{4,5})$", crs)
        trasf = Transformer.from_crs(f"EPSG:{epsg.group(1) if epsg else 3003}", "EPSG:4326", always_xy=True)
    out = []
    for f in d.get("features") or []:
        p, co = f.get("properties") or {}, (f.get("geometry") or {}).get("coordinates") or []
        if len(co) < 2:
            continue
        lon, lat = trasf.transform(float(co[0]), float(co[1])) if trasf else (float(co[0]), float(co[1]))
        idf = I._testo(f.get("id")).rsplit(".", 1)[-1] or _nome(p.get("impianto"))
        out.append(I._elemento(FONTE, idf, "centrale", lon, lat, _nome(p.get("impianto")),
                               potenza_mw=I._num(p.get("potenza mw")) or None, posizione="esatta", licenza=LICENZA,
                               tabella=TABELLA))
    log.info("veneto: %d centrali", len(out))
    return out
