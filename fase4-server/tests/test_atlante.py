"""Prove di «Atlante meteo dettagliato» (servizio/atlante.py, 06/12/2026) su una cartella dati sintetica.

  cd fase4-server && python -m pytest tests/test_atlante.py -q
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

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from servizio import atlante as A, config as C  # noqa: E402

COMUNI = [("033032", "Piacenza", "PC", "08", 45.05, 9.69), ("037006", "Bologna", "BO", "08", 44.49, 11.34),
          ("040012", "Forlì", "FC", "08", 44.22, 12.04), ("048017", "Firenze", "FI", "09", 43.77, 11.25)]
ULTIMO = dt.date(2026, 11, 30)
OGGI = dt.date(2026, 12, 6)


def _giornaliero() -> pd.DataFrame:
    date = pd.date_range("2015-01-01", ULTIMO, freq="D")
    parti = []
    for k, (istat, *_ ) in enumerate(COMUNI):
        doy = date.dayofyear.to_numpy()
        t = 13 + 11 * np.sin(2 * np.pi * (doy - 110) / 365.25) + k
        d = pd.DataFrame({"istat": istat, "data": date.date, "t_media": t, "t_min": t - 5, "t_max": t + 6,
                          "ur_media": 70.0, "rad_globale_kwh_m2": 3.0, "rad_diffusa_kwh_m2": 1.2,
                          "vento_medio_kmh": 8.0 + k, "nuvolosita_media": 50.0, "pioggia_mm": 2.0, "neve_cm": 0.0})
        if istat == "040012":   # Forlì: tutto il 2025 senza dati
            d = d[(date < "2025-01-01") | (date > "2025-12-31")]
        d["gg20"] = (20 - d.t_media).clip(lower=0)
        d["gc24"] = (d.t_media - 24).clip(lower=0)
        parti.append(d)
    g = pd.concat(parti, ignore_index=True)
    for c in g.columns[2:]:
        g[c] = g[c].astype("float32")
    return g


def _previsioni() -> pd.DataFrame:
    # solo Bologna: 4 giorni interi da oggi a 5 °C costanti, pioggia 1 mm/ora
    t = pd.date_range(pd.Timestamp(OGGI, tz=A.ROMA).tz_convert("UTC"), periods=24 * 4, freq="h")
    return pd.DataFrame({"istat": "037006", "time": t, "temperature_2m": np.float32(5), "relative_humidity_2m": np.float32(80),
                         "shortwave_radiation": np.float32(0), "diffuse_radiation": np.float32(0),
                         "wind_speed_10m": np.float32(3), "cloud_cover": np.float32(90), "precipitation": np.float32(1),
                         "snowfall": np.float32(0), "peso_icon2i": np.float32(1)})


@pytest.fixture(scope="module")
def cliente(tmp_path_factory):
    d = tmp_path_factory.mktemp("dati")
    cm = pd.DataFrame(COMUNI, columns=["istat", "nome", "provincia", "regione_cod", "lat", "lon"])
    cm["regione"], cm["capoluogo"] = "", True
    cm.to_parquet(d / "comuni.parquet", index=False)
    _giornaliero().to_parquet(d / "giornaliero.parquet", index=False, row_group_size=4000)
    (d / "previsioni").mkdir()
    _previsioni().to_parquet(d / "previsioni" / "ultima.parquet", index=False)
    mp = pytest.MonkeyPatch()
    mp.setattr(C, "DATI", d)
    mp.setattr(C, "REGIONI", [])
    mp.setattr(C, "SOLO_COMUNI", [])
    mp.setattr(C, "PIOGGIA_MISURATA", False)                  # numeri fissi: test_pioggia.py prova la correzione
    mp.setattr(A, "oggi", lambda: OGGI)
    A._risultati.clear()
    app = FastAPI()
    app.include_router(A.router)
    yield TestClient(app)
    mp.undo()


def _v(cliente, **q):
    q.setdefault("calcolo", "media")
    return cliente.get("/api/atlante/valori", params=q)


def test_catalogo_e_punti(cliente):
    c = cliente.get("/api/atlante/catalogo").json()
    assert c["primo"] == "2015-01-01" and c["ultimo_storico"] == ULTIMO.isoformat() and c["oggi"] == OGGI.isoformat()
    assert {g["id"] for g in c["grandezze"]} >= {"t_media", "pioggia_mm", "gg20", "vento_medio_kmh"}
    per = {g["id"]: g["calcoli"] for g in c["grandezze"]}
    assert per["t_media"] == ["media", "massimo", "minimo", "p95", "p99"] and "totale" in per["pioggia_mm"]
    assert c["periodi"]["anno"]["massimo"] == 11 and c["periodi"]["mese"]["massimo"] == 143
    assert c["periodi"]["settimana"]["massimo"] == (dt.date(2026, 11, 30) - dt.date(2015, 1, 5)).days // 7
    p = cliente.get("/api/atlante/punti").json()
    assert p["firma"] == c["firma"] and [r[0] for r in p["punti"]] == sorted(x[0] for x in COMUNI)
    assert p["punti"][1][1] == "Bologna" and p["punti"][1][3] == 44.49


def test_periodi_di_calendario():
    assert A.periodo("mese", 1, OGGI)[:2] == (dt.date(2026, 11, 1), dt.date(2026, 11, 30))
    assert A.periodo("mese", 11, OGGI)[2] == "gennaio 2026"
    assert A.periodo("anno", 1, OGGI) == (dt.date(2025, 1, 1), dt.date(2025, 12, 31), "2025")
    lun, dom, et = A.periodo("settimana", 0, OGGI)                  # 06/12/2026 è domenica
    assert (lun, dom) == (dt.date(2026, 11, 30), dt.date(2026, 12, 6)) and et.startswith("settimana 49")


def test_viste_e_calcoli(cliente):
    r = _v(cliente, variabile="vento_medio_kmh", periodo="anno", da=1, a=3).json()
    assert [x["etichetta"] for x in r["viste"]] == ["2023", "2024", "2025"]      # in ordine di tempo
    ult = r["viste"][-1]
    assert ult["giorni"] == 365 and ult["giorni_misurati"] == 365 and ult["giorni_clima"] == 0
    assert ult["valori"] == [8.0, 9.0, None, 11.0]          # Forlì senza dati nel 2025 → nessun valore
    assert r["viste"][0]["valori"][2] == 10.0 and r["min"] == 8.0 and r["max"] == 11.0
    tot = _v(cliente, variabile="pioggia_mm", calcolo="totale", periodo="mese", da=11, a=11).json()["viste"][0]
    assert tot["etichetta"] == "gennaio 2026" and tot["valori"] == [62.0] * 4
    med = _v(cliente, variabile="pioggia_mm", calcolo="media", periodo="mese", da=11, a=11).json()
    assert med["unita"] == "mm al giorno" and med["viste"][0]["valori"][0] == 2.0
    # picchi e percentili sulla temperatura del 2024 (sinusoide 13 ± 11 + k)
    mx = _v(cliente, variabile="t_media", calcolo="massimo", periodo="anno", da=2, a=2).json()["viste"][0]["valori"][0]
    mn = _v(cliente, variabile="t_media", calcolo="minimo", periodo="anno", da=2, a=2).json()["viste"][0]["valori"][0]
    p95 = _v(cliente, variabile="t_media", calcolo="p95", periodo="anno", da=2, a=2).json()["viste"][0]["valori"][0]
    p99 = _v(cliente, variabile="t_media", calcolo="p99", periodo="anno", da=2, a=2).json()["viste"][0]["valori"][0]
    assert mx == pytest.approx(24, abs=0.1) and mn == pytest.approx(2, abs=0.1) and mn < p95 < p99 <= mx
    date = pd.date_range("2024-01-01", "2024-12-31")
    t = 13 + 11 * np.sin(2 * np.pi * (date.dayofyear.to_numpy() - 110) / 365.25)
    assert p95 == pytest.approx(float(np.percentile(t, 95)), abs=0.06)


def test_vista_in_corso_previsione_e_clima(cliente):
    r = _v(cliente, variabile="pioggia_mm", calcolo="totale", periodo="settimana", da=0, a=0).json()["viste"][0]
    # settimana 30/11–06/12: 30/11 misurato, 1–5/12 clima medio, 6/12 previsione per Bologna (clima per gli altri)
    assert r["giorni_misurati"] == 1 and r["giorni_previsti"] == 1 and r["giorni_clima"] == 6
    assert r["valori"][1] == pytest.approx(2 + 5 * 2 + 24, abs=0.5)
    m = _v(cliente, variabile="t_media", calcolo="media", periodo="mese", da=0, a=0).json()["viste"][0]
    assert m["giorni"] == 31 and m["giorni_misurati"] == 0 and m["giorni_previsti"] >= 1
    atteso = 13 + 11 * np.sin(2 * np.pi * (350 - 110) / 365.25)
    assert m["valori"][0] == pytest.approx(atteso, abs=1.0)


def test_errori(cliente):
    assert _v(cliente, variabile="PUN", periodo="mese", da=1, a=1).status_code == 422
    assert _v(cliente, variabile="t_media", calcolo="totale", periodo="mese", da=1, a=1).status_code == 422
    assert _v(cliente, variabile="t_media", periodo="decennio", da=1, a=1).status_code == 422
    assert _v(cliente, variabile="t_media", periodo="mese", da=1, a=70).status_code == 422
    assert _v(cliente, variabile="t_media", periodo="anno", da=40, a=50).status_code == 422
    r = _v(cliente, variabile="t_media", periodo="anno", da=12, a=5).json()        # invertiti e oltre il primo anno
    assert r["da"] == 5 and r["a"] == 11 and r["viste"][0]["etichetta"] == "2015"


def test_catalogo_ultimo_aggiornamento_completo(cliente):
    """(08/12/2026, Paolo) i valori predefiniti si fermano sull'ultimo periodo con i dati completi: qui lo storico di
    tutti i punti arriva al 30/11, quindi dicembre (in corso) no e novembre sì."""
    cat = cliente.get("/api/atlante/catalogo").json()
    assert cat["completo_fino"] == ULTIMO.isoformat()
    assert cat["periodi"]["mese"]["ultimo_completo"] == 1
    assert cat["periodi"]["settimana"]["ultimo_completo"] == 1
    assert cat["periodi"]["anno"]["ultimo_completo"] == 1
    # con lo storico completo solo fino a metà ottobre: settembre è l'ultimo mese intero
    assert A.ultimo_completo("mese", dt.date(2026, 10, 15), OGGI, 100) == 3
    assert A.ultimo_completo("settimana", dt.date(2026, 11, 29), OGGI, 100) == 1
    assert A.ultimo_completo("anno", dt.date(2026, 10, 15), OGGI, 100) == 1
    assert A.ultimo_completo("mese", None, OGGI, 100) == 1
