#!/usr/bin/env python3
"""Direzione del vento di ERA5 per «Download anni tipo» (25/12/2026): da dove soffia, cella per cella.

Per ogni cella ERA5 (0,25°, circa 28 km) che contiene un comune: quante ore il vento a 10 m viene da ognuno di 16 settori,
per mese, fascia di 3 ore (ora solare UTC+1) e classe di velocità (terzi del mese e della fascia); più i cambi di direzione da
un'ora all'altra (33 quantili per ogni classe di velocità: di solito piccoli, ogni tanto grandi). Legge u e v dai file .om di Open-Meteo su S3, come la fase 3.

  curl -o comuni.json https://eugenio.statocritico.it/api/comuni
  python vento_direzione.py comuni.json ../fase3-storico/meteo_storico/vento_direzione.npz --dal 2016 --al 2025
Fonte: ERA5, Copernicus Climate Change Service, via Open-Meteo.com, CC BY 4.0.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fase3-storico"))
from meteo_storico import s3  # noqa: E402

SETTORI, FASCE, CLASSI = 16, 8, 3
LIVELLI = np.linspace(0, 1, 33)


def direzione(u, v):
    """Gradi da cui soffia il vento, 0 = Nord, in senso orario."""
    return (np.degrees(np.arctan2(-u, -v))) % 360


def conta(gradi, vel, mese, ora):
    """(ore × settore [12, 8, 3, 16], cambi [3, 33] in gradi, senza segno) di una cella."""
    n = np.zeros((12, FASCE, CLASSI, SETTORI), np.uint16)
    cl = np.zeros(len(vel), int)
    f = ora // 3
    for m in range(12):
        for k in range(FASCE):
            i = np.where((mese == m) & (f == k))[0]
            cl[i] = np.searchsorted(np.quantile(vel[i], [1 / 3, 2 / 3]), vel[i])
    st = (np.floor(gradi / 360 * SETTORI + 0.5) % SETTORI).astype(int)          # settore 0 centrato sul Nord
    np.add.at(n, (mese, f, cl, st), 1)
    salto = np.abs((np.diff(gradi) + 180) % 360 - 180)
    return n, np.stack([np.quantile(salto[cl[1:] == c], LIVELLI) for c in range(CLASSI)])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("comuni"), p.add_argument("uscita")
    p.add_argument("--dal", type=int, default=2016), p.add_argument("--al", type=int, default=2025)
    a = p.parse_args()
    ij = sorted({tuple(int(x) for x in s3._vicina("era5", c["lat"], c["lon"])) for c in json.loads(Path(a.comuni).read_text())})
    celle, fs = np.array(ij), s3.FSBlocchi()
    ore = lambda y: int((dt.datetime(y, 1, 1) - s3.EPOCA).total_seconds() // 3600)          # noqa: E731
    U, V = [], []
    for y in range(a.dal, a.al + 1):
        for var, dest in (("wind_u_component_10m", U), ("wind_v_component_10m", V)):
            dest.append(s3.leggi(fs, "era5", var, celle, ore(y), ore(y + 1)).astype(np.float32))
        print(y, len(celle), "celle", flush=True)
    U, V = np.concatenate(U, axis=1), np.concatenate(V, axis=1)
    t = np.datetime64(f"{a.dal}-01-01T00") + np.arange(U.shape[1]).astype("timedelta64[h]") + np.timedelta64(1, "h")
    mese = t.astype("datetime64[M]").astype(int) % 12
    ora = (t - t.astype("datetime64[D]")).astype(int)
    N, passo = np.zeros((len(celle), 12, FASCE, CLASSI, SETTORI), np.uint16), np.zeros((len(celle), CLASSI, len(LIVELLI)), np.float32)
    for k in range(len(celle)):
        ok = np.isfinite(U[k]) & np.isfinite(V[k])
        N[k], passo[k] = conta(direzione(U[k][ok], V[k][ok]), np.hypot(U[k], V[k])[ok], mese[ok], ora[ok])
    np.savez_compressed(a.uscita, celle=celle.astype(np.int16), ore=N, passo=passo, anni=np.array([a.dal, a.al]))
    print("ore per cella", N[0].sum(), "cambi mediani", np.median(passo[:, :, 16], axis=0).round(1))


if __name__ == "__main__":
    main()
