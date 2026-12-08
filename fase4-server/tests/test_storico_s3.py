"""Storico giornaliero da S3 dei comuni che l'API non aggiorna ogni giorno (servizio/meteo.aggiorna_storico_s3,
08/12/2026, Atlante meteo dettagliato), con il bucket finto.

  cd fase4-server && python -m pytest tests/test_storico_s3.py -q
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RADICE = Path(__file__).resolve().parents[2]
for p in (RADICE / "fase4-server", RADICE / "fase3-storico"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from meteo_storico import s3  # noqa: E402
from servizio import config as C, meteo  # noqa: E402

COMUNI = [("037006", "Bologna", "08", 44.49, 11.34), ("048017", "Firenze", "09", 43.77, 11.25),
          ("052032", "Siena", "09", 43.32, 11.33)]


@pytest.fixture
def dati(tmp_path, monkeypatch):
    cm = pd.DataFrame(COMUNI, columns=["istat", "nome", "regione_cod", "lat", "lon"])
    cm["capoluogo"] = False
    cm.to_parquet(tmp_path / "comuni.parquet", index=False)
    righe = []
    for istat, fino in (("037006", "2026-12-05"), ("048017", "2026-11-30"), ("052032", "2026-11-20")):
        for d in pd.date_range("2026-11-01", fino).date:
            righe.append({"istat": istat, "data": d, "t_media": 1.0, "t_min": 0.0, "t_max": 2.0, "ur_media": 80.0,
                          "rad_globale_kwh_m2": 1.0, "rad_diffusa_kwh_m2": 0.5, "vento_medio_kmh": 5.0,
                          "nuvolosita_media": 50.0, "pioggia_mm": 0.0, "neve_cm": 0.0, "gg20": 19.0, "gc24": 0.0})
    g = pd.DataFrame(righe)
    for c in g.columns[2:]:
        g[c] = g[c].astype("float32")
    g.to_parquet(tmp_path / "giornaliero.parquet", index=False)
    psicro = tmp_path / "psicro"
    psicro.mkdir()
    pd.DataFrame({"istat": cm.istat, "lat": cm.lat, "lon": cm.lon, "quota": 50.0, "era5_land_i": 1, "era5_land_j": 1,
                  "era5_land_h": 50.0, "era5_i": 1, "era5_j": 1, "era5_h": 50.0}).to_parquet(psicro / "celle.parquet")
    monkeypatch.setattr(C, "DATI", tmp_path)
    monkeypatch.setattr(C, "CARTELLA_PSICRO", psicro)
    monkeypatch.setattr(C, "REGIONI", [])
    monkeypatch.setattr(C, "SOLO_COMUNI", [])
    monkeypatch.setattr(C, "REGIONI_AGGIORNATE", ["08"])
    monkeypatch.setattr(C, "STORICO_CAPOLUOGHI_ITALIA", False)
    fine = s3._ora(dt.datetime(2026, 12, 3, 23))           # ERA5 su S3 fino al 03/12 alle 23 UTC
    chiesti = []

    def era5(fs, c, h0, h1):
        chiesti.append((list(c.istat), h0, h1))
        n = (len(c), h1 - h0)
        return {"temperature_2m": np.full(n, 7.0), "relative_humidity_2m": np.full(n, 60.0),
                "shortwave_radiation": np.full(n, 100.0), "diffuse_radiation": np.full(n, 40.0),
                "wind_speed_10m": np.full(n, 10.0), "cloud_cover": np.full(n, 30.0), "precipitation": np.full(n, 0.1),
                "snowfall": np.zeros(n)}
    monkeypatch.setattr(s3, "fine_dati", lambda fs, dom: fine)
    monkeypatch.setattr(s3, "era5", era5)
    meteo._ultimi_giorni.cache_clear()
    return tmp_path, chiesti


def test_solo_i_comuni_non_aggiornati_dal_giorno_dopo_l_ultimo(dati):
    d, chiesti = dati
    esito = meteo.aggiorna_storico_s3(fs=object())
    assert esito["dal"] == "2026-11-21" and esito["al"] == "2026-12-03" and esito["comuni"] == 2
    assert sorted(chiesti[0][0]) == ["048017", "052032"]                    # Bologna (ER) resta all'API
    g = pd.read_parquet(d / "giornaliero.parquet")
    fi = g[g.istat == "048017"].set_index("data")
    assert pd.Timestamp(fi.index.max()).date() == dt.date(2026, 12, 3)
    assert float(fi.loc[dt.date(2026, 12, 2), "t_media"]) == pytest.approx(7.0)
    assert float(fi.loc[dt.date(2026, 11, 25), "t_media"]) == pytest.approx(1.0)  # i giorni già presenti restano
    si = g[g.istat == "052032"]
    assert len(si) == 33                                                    # 01/11 → 03/12
    bo = g[g.istat == "037006"]
    assert pd.Timestamp(bo.data.max()).date() == dt.date(2026, 12, 5) and float(bo.t_media.max()) == 1.0
    meteo._ultimi_giorni.cache_clear()
    assert meteo.ultimi_giorni()["052032"] == dt.date(2026, 12, 3)
    # già in pari: niente da leggere
    chiesti.clear()
    assert meteo.aggiorna_storico_s3(fs=object())["comuni"] == 0 and not chiesti


def test_al_piu_giorni_max_indietro(dati):
    _, chiesti = dati
    esito = meteo.aggiorna_storico_s3(fs=object(), giorni_max=5)
    assert esito["dal"] == "2026-11-29" and esito["al"] == "2026-12-03"
