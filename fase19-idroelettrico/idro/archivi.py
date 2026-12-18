"""Archivi semplici nel formato della fase 18 (`info` + `elementi` + `elementi_rt`, geometrie WKB EPSG:4326), usati dai
moduli dell'agente E (corpi idrici, AMBER, canali). Stesso schema di `fase18-fv-vincoli/fv_vincoli/archivio.py` e di
`idro/impianti.py`: qui solo scrittura sicura (file temporaneo e `os.replace`) e ricerca per riquadro, con sqlite3 +
shapely (va bene anche nell'api).

    CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)
    CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT)
    CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy)
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sqlite3
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely import wkb as swkb

VERSIONE_FORMATO = "1"
_A_3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
_DA_3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)


def in_metri(g):
    """Geometria EPSG:4326 → EPSG:3035."""
    return shapely.transform(g, lambda c: np.column_stack(_A_3035.transform(c[:, 0], c[:, 1])))


def in_gradi(g):
    """Geometria EPSG:3035 → EPSG:4326."""
    return shapely.transform(g, lambda c: np.column_stack(_DA_3035.transform(c[:, 0], c[:, 1])))


def allarga(bbox, metri: float):
    """Riquadro (O, S, E, N) allargato di `metri`."""
    o, s, e, n = bbox
    lat = (s + n) / 2
    dy = metri / 110_574.0
    dx = metri / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    return o - dx, s - dy, e + dx, n + dy


def _json_altro(x):
    if hasattr(x, "isoformat"):
        return x.isoformat()
    if hasattr(x, "item"):
        return x.item()
    return str(x)


def scrivi(percorso: Path, info: dict, elementi: Iterable[tuple]) -> int:
    """Scrive l'archivio (sostituito solo alla fine). `elementi`: (geometria shapely 4326, nome, tipo, attributi)."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(f".{percorso.name}.tmp{os.getpid()}")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    try:
        db.execute("CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)")
        db.execute("CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT)")
        db.execute("CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy)")
        n = 0
        for g, nome, tipo, attr in elementi:
            if g is None or g.is_empty:
                continue
            if not g.is_valid:
                g = shapely.make_valid(g)
            n += 1
            o, s, e, nn = g.bounds
            db.execute("INSERT INTO elementi VALUES (?,?,?,?,?)",
                       (n, swkb.dumps(g), nome, tipo, json.dumps(attr or {}, ensure_ascii=False, default=_json_altro)))
            db.execute("INSERT INTO elementi_rt VALUES (?,?,?,?,?)", (n, o, e, s, nn))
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


def _connetti(p: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{Path(p)}?mode=ro&immutable=1", uri=True, check_same_thread=False)


def leggi_info(percorso: Path) -> dict:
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


def cerca(percorso: Path, bbox) -> list[dict]:
    """Elementi il cui riquadro tocca bbox (O, S, E, N): [{id, geom, nome, tipo, **attributi}] ([] se l'archivio manca)."""
    p = Path(percorso)
    if not p.exists():
        return []
    o, s, e, n = bbox
    db = _connetti(p)
    try:
        righe = db.execute("SELECT x.id, x.wkb, x.nome, x.tipo, x.attributi FROM elementi_rt r JOIN elementi x ON x.id = r.id "
                           "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?", (e, o, n, s)).fetchall()
    finally:
        db.close()
    return [{**json.loads(a or "{}"), "id": i, "geom": swkb.loads(w), "nome": nome or "", "tipo": tipo or ""}
            for i, w, nome, tipo, a in righe]


def tutti(percorso: Path) -> list[dict]:
    return cerca(percorso, (-180.0, -90.0, 180.0, 90.0))
