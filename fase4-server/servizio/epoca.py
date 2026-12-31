"""Epoca di costruzione probabile dalla sezione di censimento ISTAT 2011 (31/12/2026), per le pagine di Edifici.

  GET /api/edifici/epoca?lat=&lon=   distribuzione per epoca degli edifici residenziali della sezione del punto e classe più numerosa.
                                     404 se il punto è fuori dalle sezioni, 503 se la tabella non è sul server.

Tabella `/dati/istat2011/epoca_sezioni.sqlite` (variabile EPOCA_SEZIONI), preparata con `python -m edifici3d epoca-istat` (fase 10).
È una proposta da confermare: per il singolo edificio non c'è un dato aperto."""
from __future__ import annotations

import math
import os
import sqlite3
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from . import config as C, protezione as P

router = APIRouter(prefix="/api/edifici")
CLASSI = {"E8": "prima del 1919", "E9": "1919–1945", "E10": "1946–1960", "E11": "1961–1970", "E12": "1971–1980", "E13": "1981–1990", "E14": "1991–2000",
          "E15": "2001–2005", "E16": "dopo il 2005"}
FONTE = "Fonte: ISTAT, Censimento 2011, dati per sezione di censimento (CC BY 4.0)"
MANCA = "i dati ISTAT sull'epoca degli edifici non sono ancora sul server: scegli l'epoca a mano"


def archivio() -> Path:
    return Path(os.environ.get("EPOCA_SEZIONI") or C.DATI / "istat2011" / "epoca_sezioni.sqlite")


def sezione(lat: float, lon: float, file: Path | None = None) -> dict | None:
    import shapely
    con = sqlite3.connect(f"file:{file or archivio()}?mode=ro&immutable=1", uri=True, timeout=10)
    try:
        righe = con.execute(f"SELECT s.sez, s.geom, {', '.join('s.' + c for c in CLASSI)} FROM indice i JOIN sezioni s ON s.id = i.id "
                            "WHERE i.x0 <= ? AND i.x1 >= ? AND i.y0 <= ? AND i.y1 >= ? ORDER BY s.sez", (lon, lon, lat, lat)).fetchall()
    finally:
        con.close()
    p = shapely.Point(lon, lat)
    for r in righe:
        if shapely.from_wkb(r[1]).covers(p):
            n = dict(zip(CLASSI, r[2:]))
            tot = sum(n.values())
            scelta = max(n, key=lambda k: n[k]) if tot else None          # a pari merito la più vecchia
            return {"sezione": r[0], "edifici": tot, "classi": [{"id": k, "nome": CLASSI[k], "edifici": n[k], "quota": round(n[k] / tot, 3) if tot else 0} for k in CLASSI],
                    "probabile": scelta, "quota": round(n[scelta] / tot, 3) if scelta else None, "fonte": FONTE,
                    "nota": "Edifici residenziali della sezione di censimento nel 2011: è una proposta da confermare, non un dato dell'edificio."}
    return None


@router.get("/epoca")
def epoca(request: Request, lat: float, lon: float):
    P.limita(request, "dati")
    if not (math.isfinite(lat) and math.isfinite(lon) and 35 <= lat <= 48 and 6 <= lon <= 19):
        raise HTTPException(422, "lat e lon devono stare in Italia")
    if not archivio().exists():
        raise HTTPException(503, MANCA)
    r = sezione(lat, lon)
    if r is None:
        raise HTTPException(404, "nessuna sezione di censimento in questo punto: scegli l'epoca a mano")
    return r
