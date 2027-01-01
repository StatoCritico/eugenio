"""Dove il LiDAR del PST c'è davvero: filtro delle altezze regionali del Piemonte (31/12/2026, decisione di Paolo).

Le altezze del BDTRE (`un_vol_av`, DSM − DTM dell'Arpa) valgono **solo nelle celle di 0,01° rilevate dal PST**. A Torino, dove
il riquadro manca, stanno in mediana 6 m sotto la gronda negli edifici da 8 m in su; dove c'è, coincidono (`fonti/torino.toml`).
Le celle stanno in `fonti/pst_celle_piemonte.json` (quadro di unione del MASE): si leggono senza rete.

Aggancio previsto per il lettore EUBUCCO: `dubbi_senza_pst` restituisce, come `eubucco.dubbi`, un motivo o None per corpo, da
scrivere nella colonna `dubbio`; `eubucco.volumi` salta quei corpi e la sagoma passa al LiDAR, al 2003, a OSM, ai vicini.
Vale il punto dato di ogni corpo (il centro). Fuori dal rettangolo del file la risposta è un errore, non «senza LiDAR».
"""
from __future__ import annotations

import json
import math
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "fonti" / "pst_celle_piemonte.json"
MOTIVO = "altezza regionale senza rilievo LiDAR del PST"


@lru_cache(maxsize=4)
def _carica(file: Path) -> tuple[tuple, dict[int, tuple[list[int], list[int]]]]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    return tuple(d["riquadro"]), {int(j): ([a for a, _ in t], [b for _, b in t]) for j, t in d["righe"].items()}


def rilevata(lon: float, lat: float, file: Path = FILE) -> bool:
    """La cella di 0,01° del punto WGS84 ha un riquadro PST rilevato? ValueError fuori dal rettangolo del file."""
    rq, righe = _carica(file)
    if not (rq[0] <= lon < rq[2] and rq[1] <= lat < rq[3]):
        raise ValueError(f"punto {lon:.4f}, {lat:.4f} fuori dalle celle PST di {Path(file).name}")
    i, j = math.floor(lon * 100 + 1e-9), math.floor(lat * 100 + 1e-9)
    da, a = righe.get(j, ([], []))
    k = bisect_right(da, i) - 1
    return k >= 0 and i <= a[k]


def dubbi_senza_pst(x, y, crs: str = "EPSG:32632", file: Path = FILE) -> list[str | None]:
    """Motivo per ogni punto (centri dei corpi nel sistema `crs`) senza rilievo PST, None dove c'è."""
    from pyproj import Transformer
    if not len(x):
        return []
    lon, lat = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(list(x), list(y))
    return [None if rilevata(a, b, file) else MOTIVO for a, b in zip(lon, lat)]
