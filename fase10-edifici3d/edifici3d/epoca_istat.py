"""Epoca di costruzione per sezione di censimento ISTAT 2011 (31/12/2026, decisione di Paolo G3): tabella con i confini, letta
dalla rotta `/api/edifici/epoca` per proporre l'epoca più probabile a chi non la conosce.

Per l'edificio non esiste un dato aperto: si dà la **distribuzione** degli edifici residenziali della sezione (E8–E16) e la
classe più numerosa, che l'utente conferma o cambia. Fonte: «Fonte: ISTAT, Censimento 2011, dati per sezione di censimento»
(CC BY 4.0).

    python -m edifici3d epoca-istat [--istat /dati/istat2011/sezioni_istat_2011.sqlite] [--confini /dati/istat2011/confini]
                                    [--uscita /dati/istat2011/epoca_sezioni.sqlite]

Legge i file della fase 7 (`python -m territorio istat-sezioni-2011 --confini`), una regione alla volta. Uscita: SQLite con
`sezioni(id, sez, E8 … E16, geom)` (WKB in EPSG:4326, semplificato a circa 3 m), l'indice spaziale `indice` (rtree) e `info`.
Le sezioni senza edifici residenziali restano, con tutti zeri: il punto si riconosce e la risposta dice che manca il dato.
"""
from __future__ import annotations

import datetime as dt
import logging
import sqlite3
from pathlib import Path

log = logging.getLogger(__name__)
CLASSI = [f"E{i}" for i in range(8, 17)]
ITALIA = (6.0, 35.0, 19.0, 47.5)
TOLLERANZA = 0.00003
ATTRIBUZIONE = "Fonte: ISTAT, Censimento 2011, dati per sezione di censimento"


def prepara(istat: Path, confini: Path, uscita: Path) -> dict:
    import numpy as np
    import shapely

    from .piani import leggi_confini
    zips = [f for f in sorted(Path(confini).glob("*")) if f.suffix.lower() in (".zip", ".shp")]
    if not zips:
        raise FileNotFoundError(f"nessun confine delle sezioni in {confini}")
    con = sqlite3.connect(f"file:{istat}?mode=ro", uri=True)
    try:
        dati = {f"{int(r[0]):013d}": [int(x or 0) for x in r[1:]] for r in con.execute(f"SELECT sez, {', '.join(CLASSI)} FROM sezioni_istat_2011")}
    finally:
        con.close()
    uscita = Path(uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    tmp = uscita.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    out = sqlite3.connect(tmp)
    n = con_dati = 0
    try:
        out.execute(f"CREATE TABLE sezioni (id INTEGER PRIMARY KEY, sez TEXT NOT NULL, {', '.join(c + ' INTEGER' for c in CLASSI)}, geom BLOB NOT NULL)")
        out.execute("CREATE VIRTUAL TABLE indice USING rtree(id, x0, x1, y0, y1)")
        out.execute("CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)")
        for f in zips:                                       # una regione alla volta: poca memoria
            codici, geoms = leggi_confini(confini, ITALIA, solo=f)
            if not geoms:
                continue
            g = shapely.simplify(np.array(geoms, dtype=object), TOLLERANZA, preserve_topology=True)
            b, w = shapely.bounds(g), shapely.to_wkb(g)
            for i, c in enumerate(codici):
                n += 1
                v = dati.get(c, [0] * len(CLASSI))
                con_dati += any(v)
                out.execute(f"INSERT INTO sezioni VALUES (?, ?, {', '.join('?' * len(CLASSI))}, ?)", (n, c, *v, w[i]))
                out.execute("INSERT INTO indice VALUES (?, ?, ?, ?, ?)", (n, b[i][0], b[i][2], b[i][1], b[i][3]))
            out.commit()
            log.info("%s: %d sezioni", f.name, len(codici))
        out.executemany("INSERT INTO info VALUES (?, ?)", [("fonte", ATTRIBUZIONE), ("licenza", "CC BY 4.0"),
                                                           ("creato", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))])
        out.commit()
    finally:
        out.close()
    if not n:
        tmp.unlink(missing_ok=True)
        raise ValueError("nessuna sezione letta dai confini")
    tmp.replace(uscita)
    return {"sezioni": n, "con_edifici_residenziali": con_dati, "regioni": len(zips), "MB": round(uscita.stat().st_size / 1e6, 1), "file": str(uscita)}
