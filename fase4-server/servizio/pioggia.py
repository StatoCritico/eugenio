"""Pioggia e neve riportate ai valori misurati in tutto ciò che si mostra o si scarica (25/12/2026).

`giornaliero.parquet` resta com'è (ERA5 × fattore verso ICON): lo usa il modello dei consumi, che deve vedere passato e
previsioni con lo stesso «clima». Atlante meteo, Dati storici, /api/meteo «lungo» e anni tipo passano di qui: la pioggia si
moltiplica per i fattori di meteo_storico/pioggia.py e la neve si ricalcola. Con PIOGGIA_MISURATA=false torna tutto com'era.
"""
from __future__ import annotations

import logging
from functools import lru_cache

import numpy as np
import pandas as pd
import pyarrow.dataset as ds

from meteo_storico import pioggia as P

from . import config as C, meteo

log = logging.getLogger(__name__)
COLONNE = ("pioggia_mm", "neve_cm")


@lru_cache(maxsize=1)
def _fattori_icon(percorso: str, mtime: float) -> dict[str, np.ndarray]:
    """istat → 12 fattori mensili ERA5 → ICON della pioggia già applicati all'archivio (solo quelli diversi da 1). Il file
    ha milioni di righe: si legge a pezzi e si tengono solo quelle della pioggia."""
    d = ds.dataset(percorso, format="parquet")
    f = (ds.field("variabile") == "precipitation") & (ds.field("sorgente") == "era5")
    t = d.to_table(columns=["istat", "mese", "valore"], filter=f).to_pandas()
    out: dict[str, np.ndarray] = {}
    for istat, g in t.groupby("istat", observed=True):
        v = np.ones(12)
        v[g.mese.to_numpy(int) - 1] = g.valore.to_numpy(float)
        if (v != 1).any():
            out[str(istat)] = v
    return out


def _icon() -> dict[str, np.ndarray]:
    p = C.DATI / "parametri_correzione.parquet"
    return _fattori_icon(str(p), p.stat().st_mtime) if p.exists() else {}


def tabella(codici) -> np.ndarray:
    """Moltiplicatori [comuni × 12] della pioggia salvata; 1 dove non c'è correzione."""
    out = np.ones((len(codici), 12))
    if not C.PIOGGIA_MISURATA:
        return out
    icon = _icon()
    for i, k in enumerate(codici):
        m = P.moltiplicatori(str(k), icon.get(str(k)))
        if m is not None:
            out[i] = m
    return out


def _corretto(k) -> bool:
    return P.moltiplicatori(str(k)) is not None


def correggi(df: pd.DataFrame, istat: str | None = None) -> pd.DataFrame:
    """Copia di un giornaliero (colonna `data`, e `istat` se non dato) con `pioggia_mm` e `neve_cm` riportate ai valori
    misurati. Per la neve servono anche `pioggia_mm` e `t_media`: senza, la neve resta com'è."""
    if not C.PIOGGIA_MISURATA or df.empty or not any(c in df for c in COLONNE):
        return df
    out = df.copy()
    mese = pd.DatetimeIndex(pd.to_datetime(out["data"])).month.to_numpy() - 1
    if istat is not None:
        codici, idx = [str(istat)], np.zeros(len(out), int)
    else:
        idx, codici = pd.factorize(out["istat"].astype(str))
    if "pioggia_mm" in out:
        p = out["pioggia_mm"].to_numpy(float) * tabella(codici)[idx, mese]
        out["pioggia_mm"] = p.astype("float32")
        if "neve_cm" in out and "t_media" in out:
            ok = np.array([_corretto(k) for k in codici])[idx]
            out["neve_cm"] = np.where(ok, P.neve(p, out["t_media"].to_numpy(float)), out["neve_cm"].to_numpy(float)).astype("float32")
    return out


def storico(istat: str) -> pd.DataFrame:
    """Giornaliero di un comune come `meteo.storico_giornaliero`, con pioggia e neve riportate ai valori misurati."""
    return correggi(meteo.storico_giornaliero(istat), istat)


def servono(colonne) -> list[str]:
    """Le colonne da leggere dal parquet per poter correggere quelle chieste."""
    c = list(colonne)
    if C.PIOGGIA_MISURATA and "neve_cm" in c:
        c += [x for x in ("pioggia_mm", "t_media") if x not in c]
    return c
