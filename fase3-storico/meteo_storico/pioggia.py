"""Pioggia e neve riportate ai valori misurati (25/12/2026), comune per comune.

Perché: `correzione.py` porta ERA5 verso ICON, che serve al modello dei consumi (passato e previsioni con lo stesso «clima»)
ma non dice quanta pioggia cade davvero: al Centro-Sud ICON-EU ne dà troppo poca. Qui il riferimento è **CHELSA V2.1** (1 km,
pluviometri GPCC e rilievo), disponibile per tutti i comuni, Appennino e Sardegna compresi.

Pioggia:  ERA5 × K^a × F^b
  K = CHELSA / ERA5 del comune, mese per mese, 2010–2018 (limitato a 0,4–2,5), da `pioggia_chelsa.npz`;
  F = fattore mensile ERA5 → ICON del comune (parametri_correzione.parquet; 1 dove la fase 3 non corregge);
  a, b: a sud di 43,5° N 0,75 e 0 (ICON non entra), a nord di 44,5° N 0,5 e 0,5, in mezzo passaggio graduale.
Il giornaliero salvato è già ERA5 × F: si moltiplica quindi per K^a × F^(b−1), alla lettura. L'archivio non cambia.

Neve fresca: pioggia corretta × quota di neve × 0,85 cm/mm. La quota di neve viene dalla temperatura media del giorno, che è alla
quota del comune: tutta neve fino a 0 °C, metà a 1,5 °C, niente da 3 °C. Quella di ERA5 vale per la quota media di una cella di
28 km e nelle valli e in Appennino sbaglia molto.

Verifiche: README della fase 3, «Pioggia e neve misurate». Fattori: fase9-clima-storico/pioggia_chelsa.py.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

FILE = Path(__file__).with_name("pioggia_chelsa.npz")
LIMITI_K = (0.4, 2.5)
LAT_SUD, LAT_NORD = 43.5, 44.5
A_SUD, A_NORD, B_NORD = 0.75, 0.5, 0.5
CM_PER_MM = 0.85
T_META, T_AMPIEZZA = 1.5, 1.5            # °C: metà neve a 1,5; tutta neve a 0, tutta pioggia a 3
FONTE = ("CHELSA V2.1 (Karger et al., WSL/EnviDat, CC0)")


def pesi(lat) -> tuple[np.ndarray, np.ndarray]:
    """Esponenti (a, b) di K e F alla latitudine data."""
    w = np.clip((np.asarray(lat, float) - LAT_SUD) / (LAT_NORD - LAT_SUD), 0, 1)
    return A_SUD + (A_NORD - A_SUD) * w, B_NORD * w


@lru_cache(maxsize=1)
def _tabella() -> tuple[dict, np.ndarray, np.ndarray]:
    with np.load(FILE) as z:
        return ({str(k): i for i, k in enumerate(z["istat"])}, z["lat"].astype(float), z["k"].astype(float) / 1000.0)


def moltiplicatori(istat: str, f_icon=None) -> np.ndarray | None:
    """I 12 numeri (gennaio … dicembre) per cui moltiplicare la pioggia salvata (ERA5 × F). `f_icon`: i 12 fattori F già
    applicati (None = nessuno). None se il comune non è nella tabella: la pioggia resta com'è."""
    pos, lat, k = _tabella()
    i = pos.get(str(istat))
    if i is None:
        return None
    a, b = pesi(lat[i])
    f = np.ones(12) if f_icon is None else np.asarray(f_icon, float)
    f = np.where(np.isfinite(f) & (f > 0), f, 1.0)
    return np.clip(k[i], *LIMITI_K) ** a * f ** (b - 1.0)


def neve(pioggia_mm, t_media) -> np.ndarray:
    """Neve fresca (cm) del giorno dalla precipitazione corretta e dalla temperatura media alla quota del comune."""
    quota = np.clip((T_META + T_AMPIEZZA - np.asarray(t_media, float)) / (2 * T_AMPIEZZA), 0, 1)
    return np.asarray(pioggia_mm, float) * quota * CM_PER_MM
