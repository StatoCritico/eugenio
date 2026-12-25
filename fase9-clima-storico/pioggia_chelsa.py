#!/usr/bin/env python3
"""Fattori CHELSA / ERA5 della pioggia per ogni comune e mese (25/12/2026) → fase3-storico/meteo_storico/pioggia_chelsa.npz.

  curl -o comuni.json https://eugenio.statocritico.it/api/comuni
  python pioggia_chelsa.py comuni.json ../fase3-storico/meteo_storico/pioggia_chelsa.npz --lavoro /tmp/chelsa

Per ogni mese del 2010–2018 legge da CHELSA V2.1 solo il riquadro dell'Italia (rasterio, ~5 minuti in tutto) e prende la media
dei 3×3 punti da 1 km attorno al punto meteo del comune; da ERA5 (file .om di Open-Meteo su S3) la pioggia della cella. Il fattore
è il rapporto delle somme, lisciato sul mese prima e dopo (¼, ½, ¼). Dal 2019 CHELSA mensile non è completo.
Da rifare solo se cambia l'elenco dei comuni o esce una nuova versione di CHELSA. Serve `pip install rasterio`.
Fonti: CHELSA V2.1, Karger et al. 2017 (doi 10.1038/sdata.2017.122), WSL/EnviDat, CC0 1.0. ERA5, Copernicus Climate Change
Service, via Open-Meteo.com, CC BY 4.0.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fase3-storico"))
from meteo_storico import s3  # noqa: E402

URL = "/vsicurl/https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/monthly/pr/CHELSA_pr_{m:02d}_{y}_V.2.1.tif"
RIQUADRO = (6.0, 35.0, 19.0, 47.5)
ANNI = range(2010, 2019)


def liscia(x):
    """¼, ½, ¼ sul mese prima, il mese e il mese dopo (ultimo asse, circolare)."""
    return 0.25 * np.roll(x, 1, -1) + 0.5 * x + 0.25 * np.roll(x, -1, -1)


def chelsa(lavoro: Path, lat, lon) -> np.ndarray:
    """mm per comune e mese, somma degli anni."""
    import rasterio
    from rasterio.windows import from_bounds
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="2")
    lavoro.mkdir(parents=True, exist_ok=True)

    def uno(ym):
        y, m = ym
        f = lavoro / f"ch_{y}_{m:02d}.npz"
        if f.exists():
            with np.load(f) as z:
                x, tr = z["x"], z["t"]
        else:
            with rasterio.open(URL.format(y=y, m=m)) as r:
                w = from_bounds(*RIQUADRO, r.transform).round_offsets().round_lengths()
                x, tr = r.read(1, window=w), np.array(tuple(r.window_transform(w))[:6])
            np.savez(f, x=x, t=tr)
        i, j = ((tr[5] - lat) / -tr[4]).astype(int), ((lon - tr[2]) / tr[0]).astype(int)
        v = np.stack([x[i + a, j + b] for a in (-1, 0, 1) for b in (-1, 0, 1)]).astype(float)
        v[v < 0] = np.nan
        return m, np.nanmean(v, 0) / 100.0                      # centesimi di mm → mm

    out = np.zeros((len(lat), 12))
    with ThreadPoolExecutor(8) as ex:
        for m, v in ex.map(uno, [(y, m) for y in ANNI for m in range(1, 13)]):
            out[:, m - 1] += v
    return out


def era5(lat, lon) -> np.ndarray:
    fs = s3.FSBlocchi()
    c = np.array([s3._vicina("era5", a, b) for a, b in zip(lat, lon)])
    u, inv = np.unique(c, axis=0, return_inverse=True)
    out = np.zeros((len(u), 12))
    for y in ANNI:
        h0, h1 = s3._ora(dt.datetime(y, 1, 1)), s3._ora(dt.datetime(y + 1, 1, 1))
        x = np.nan_to_num(s3.leggi(fs, "era5", "precipitation", u, h0, h1))
        mese = (np.datetime64(f"{y}-01-01T00", "h") + np.arange(h1 - h0)).astype("datetime64[M]").astype(int) % 12
        for m in range(12):
            out[:, m] += x[:, mese == m].sum(1)
        print(y, "ERA5", flush=True)
    return out[inv.reshape(-1)]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("comuni", type=Path)
    p.add_argument("uscita", type=Path)
    p.add_argument("--lavoro", type=Path, default=Path("chelsa_lavoro"))
    a = p.parse_args()
    cm = json.loads(a.comuni.read_text(encoding="utf-8"))
    cm = sorted(cm["comuni"] if isinstance(cm, dict) else cm, key=lambda r: str(r["istat"]))
    lat, lon = (np.array([float(r[k]) for r in cm]) for k in ("lat", "lon"))
    k = liscia(chelsa(a.lavoro, lat, lon)) / liscia(era5(lat, lon))
    if not np.isfinite(k).all():
        raise SystemExit(f"{int((~np.isfinite(k)).any(1).sum())} comuni senza valore")
    np.savez_compressed(a.uscita, istat=np.array([str(r["istat"]) for r in cm], dtype="U6"), lat=lat.astype("float32"),
                        k=np.round(np.clip(k, 0.05, 30) * 1000).astype("uint16"))
    print(f"{len(cm)} comuni, fattore annuo mediano {np.median(k.mean(1)):.2f}, {a.uscita.stat().st_size / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
