"""Prova dei tetti stimati su una cella vera, senza toccare i dati del sito (31/12/2026).

    docker compose run --rm --no-deps -e TETTI_STIMATI=true api python -m servizio.prova_tetti --cella 1187_4540

Copia le sagome della cella dal GeoPackage della provincia in una cartella temporanea, la misura come fa la coda (rilievo
dalla fonte, tessere dalla copia del proxy) e stampa esiti, tempi, memoria e quanti tetti cambiano. Il GeoPackage vero si
apre in sola lettura; le tessere nuove restano nella copia delle ortofoto, come quelle di una mappa."""
from __future__ import annotations

import argparse
import json
import logging
import resource
import sqlite3
import tempfile
import time
from collections import Counter
from pathlib import Path


def cella_in_prova(sorgente: Path, cella: str, dest: Path) -> int:
    """GeoPackage nuovo con le sole sagome della cella, senza misure."""
    from edifici3d import dbsn as DB
    vuoti = ("h_lidar", "quota_lidar", "pixel_lidar", "anno_volo", "fonte_lidar", "periodo_volo", "tetto")
    righe = [{k: v for k, v in e.items() if k not in vuoti} for e in DB.sagome(sorgente, [cella])]
    DB.scrivi_gpkg(dest, iter(righe), {**DB.leggi_info(sorgente), "prova": cella})
    return len(righe)


def tetti(file: Path) -> list[dict]:
    con = sqlite3.connect(file)
    try:
        return [json.loads(t) for (t,) in con.execute("SELECT tetto FROM edifici WHERE tetto IS NOT NULL")]
    finally:
        con.close()


def riassunto(l: list[dict]) -> dict:
    pezzi = [q for t in l for q in (t.get("pezzi") or [t])]
    st = [t for t in l if t.get("stimato")]
    fid = sorted(t["stimato"]["fiducia"] for t in st)
    falde = [f for q in pezzi if q.get("stima") for f in q["falde"] if f.get("pendenza_da")]
    return {"sagome con tetto": len(l), "sagome con falde stimate": len(st),
            "pezzi stimati": sum(t["stimato"]["pezzi"] for t in st), "falde stimate": len(falde),
            "falde con pendenza dal LiDAR": sum(f["pendenza_da"] == "LiDAR" for f in falde),
            "fiducia mediana": fid[len(fid) // 2] if fid else None,
            "pezzi piani con la nota": sum(bool(q.get("nota")) for q in pezzi),
            "anni della foto": dict(Counter(str(t["stimato"]["foto"]["anno"]) for t in st)),
            "falde per sagoma, massimo": max((len(t.get("falde") or []) for t in l), default=0)}


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--cella", required=True, help="cella di 0,01 gradi, per esempio 1187_4540 (Padova centro)")
    a.add_argument("--file", help="GeoPackage della provincia (di solito si trova da solo)")
    a.add_argument("--salva", help="cartella dove lasciare il GeoPackage di prova")
    a = a.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    from edifici3d import dbsn as DB, tetti_stimati as TS
    from . import config as C, edifici_osm as EO
    sorgente = Path(a.file) if a.file else next((p for p in sorted(C.CARTELLA_DBSN.glob("*.gpkg")) if DB.celle_con_edifici(p, [a.cella])), None)
    if sorgente is None:
        raise SystemExit(f"nessuna provincia preparata in {C.CARTELLA_DBSN} ha la cella {a.cella}")
    print(f"Tetti stimati: {'accesi' if TS.acceso() else 'SPENTI'}; provincia {sorgente.name}, cella {a.cella}")
    with tempfile.TemporaryDirectory(prefix="prova_tetti_") as td:
        cart = Path(a.salva) if a.salva else Path(td)
        cart.mkdir(parents=True, exist_ok=True)
        f = cart / f"prova_{a.cella}.gpkg"
        f.unlink(missing_ok=True)
        print("sagome:", cella_in_prova(sorgente, a.cella, f))
        t0 = time.time()
        r = DB.calcola_cella(f, a.cella, Path(td), foto=EO.foto_tetti())
        s = time.time() - t0
        print(json.dumps({"cella": r, **riassunto(tetti(f))}, ensure_ascii=False, indent=1))
        kb = [resource.getrusage(q).ru_maxrss / 1024 for q in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
        print(f"tempo {s:.0f} s (limite del guardiano {C.LIDAR_PST_LAVORO_MAX_S:.0f} s); memoria di picco {kb[0]:.0f} MB "
              f"e processo delle stime {kb[1]:.0f} MB")


if __name__ == "__main__":
    main()
