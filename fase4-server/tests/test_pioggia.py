"""Prove di «pioggia e neve misurate» (meteo_storico/pioggia.py e servizio/pioggia.py, 25/12/2026).

  cd fase4-server && python -m pytest tests/test_pioggia.py -q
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

from meteo_storico import pioggia as P  # noqa: E402
from servizio import atlante as A, config as C, meteo, pioggia as W, storici  # noqa: E402

BOLOGNA, PALERMO, CAGLIARI, IGNOTO = "037006", "082053", "092009", "999999"
F_PA = 0.6                       # la fase 3 toglie il 40 % della pioggia a Palermo


def test_fattori_di_tutti_i_comuni():
    pos, lat, k = P._tabella()
    assert len(pos) == 7896 and k.shape == (7896, 12) and np.isfinite(k).all() and (k > 0).all()
    assert 0.8 < np.median(k) < 1.0
    for istat in (BOLOGNA, PALERMO, CAGLIARI):
        m = P.moltiplicatori(istat)
        assert m.shape == (12,) and (m > 0.3).all() and (m < 2.5).all()
    assert P.moltiplicatori(IGNOTO) is None


def test_pesi_a_sud_a_nord_e_passaggio():
    assert [float(x) for x in P.pesi(38)] == [0.75, 0.0]
    assert [float(x) for x in P.pesi(45.5)] == [0.5, 0.5]
    a, b = P.pesi(44.0)
    assert float(a) == pytest.approx(0.625) and float(b) == pytest.approx(0.25)


def test_a_sud_il_fattore_icon_si_toglie_del_tutto():
    f = np.full(12, F_PA)
    assert P.moltiplicatori(PALERMO, f) * F_PA == pytest.approx(P.moltiplicatori(PALERMO))
    # a nord ne resta metà (in logaritmo): Milano
    assert P.moltiplicatori("015146", f) * F_PA == pytest.approx(P.moltiplicatori("015146") * np.sqrt(F_PA))


def test_neve_dalla_temperatura():
    assert P.neve([10, 10, 10, 10], [-5, 0, 1.5, 3]) == pytest.approx([8.5, 8.5, 4.25, 0])


@pytest.fixture
def dati(tmp_path, monkeypatch):
    g = []
    date = pd.date_range("2024-01-01", "2024-12-31", freq="D")
    for istat, t in ((BOLOGNA, 1.5), (PALERMO, 15.0), (IGNOTO, -3.0)):
        g.append(pd.DataFrame({"istat": istat, "data": date.date, "t_media": np.float32(t), "t_min": np.float32(t), "t_max": np.float32(t),
                               "pioggia_mm": np.float32(2), "neve_cm": np.float32(7), "gg20": np.float32(1)}))
    pd.concat(g).sort_values(["istat", "data"]).to_parquet(tmp_path / "giornaliero.parquet", index=False)
    r = [{"istat": i, "sorgente": s, "variabile": v, "tipo": "mul", "mese": m, "ora": -1, "valore": x, "n": 100.0}
         for i, s, v, x in ((PALERMO, "era5", "precipitation", F_PA), (PALERMO, "ifs", "precipitation", 3.0),
                            (PALERMO, "era5", "snowfall", 2.0), (BOLOGNA, "era5", "precipitation", 1.0)) for m in range(1, 13)]
    pd.DataFrame(r).to_parquet(tmp_path / "parametri_correzione.parquet", index=False)
    pd.DataFrame({"istat": [BOLOGNA, PALERMO, IGNOTO], "nome": ["Bologna", "Palermo", "X"], "provincia": ["BO", "PA", "X"],
                  "regione_cod": ["08", "19", "00"], "lat": [44.5, 38.1, 40.0], "lon": [11.3, 13.3, 15.0]}).to_parquet(tmp_path / "comuni.parquet")
    monkeypatch.setattr(C, "DATI", tmp_path)
    monkeypatch.setattr(C, "REGIONI", [])
    monkeypatch.setattr(C, "SOLO_COMUNI", [])
    monkeypatch.setattr(C, "PIOGGIA_MISURATA", True)
    return tmp_path


def test_si_legge_solo_il_fattore_della_pioggia_storica(dati):
    x = W._icon()
    assert list(x) == [PALERMO] and x[PALERMO] == pytest.approx(np.full(12, F_PA))


def test_mostrata_corretta_e_modello_invariato(dati):
    att = 2 * P.moltiplicatori(PALERMO, np.full(12, F_PA))
    s = W.storico(PALERMO)
    assert s.pioggia_mm.iloc[0] == pytest.approx(att[0], rel=1e-5) and s.pioggia_mm.iloc[-1] == pytest.approx(att[11], rel=1e-5)
    assert (s.neve_cm == 0).all()                                     # 15 °C: niente neve
    b = W.storico(BOLOGNA)
    assert b.neve_cm.to_numpy() == pytest.approx(b.pioggia_mm.to_numpy() * 0.425, rel=1e-5)
    # il modello dei consumi legge la serie di prima
    assert (meteo.storico_giornaliero(PALERMO).pioggia_mm == 2).all() and (meteo.storico_giornaliero(PALERMO).neve_cm == 7).all()


def test_comune_senza_fattore_resta_com_e(dati):
    s = W.storico(IGNOTO)
    assert (s.pioggia_mm == 2).all() and (s.neve_cm == 7).all()


def test_dati_storici_e_atlante_danno_gli_stessi_numeri(dati):
    da, a = dt.date(2024, 1, 1), dt.date(2024, 12, 31)
    for col in ("pioggia_mm", "neve_cm"):
        df = storici._leggi_giornaliero([BOLOGNA, PALERMO, IGNOTO], [col], da, a)
        assert list(df.columns) == ["istat", "data", col]             # le colonne in più lette per la neve non escono
        t1 = df.groupby("istat")[col].sum()
        acc = {}
        for nomi, idx, _, v in A._blocchi(col, da, a):
            for i, n in enumerate(nomi):
                acc[n] = acc.get(n, 0) + v[idx == i].sum()
        for istat in (BOLOGNA, PALERMO, IGNOTO):
            assert acc[istat] == pytest.approx(t1[istat], rel=1e-4)
            assert W.storico(istat)[col].sum() == pytest.approx(t1[istat], rel=1e-4)


def test_altre_colonne_non_toccate(dati):
    df = storici._leggi_giornaliero([PALERMO], ["t_media", "gg20"], dt.date(2024, 1, 1), dt.date(2024, 1, 31))
    assert list(df.columns) == ["istat", "data", "t_media", "gg20"] and (df.gg20 == 1).all()


def test_interruttore(dati, monkeypatch):
    monkeypatch.setattr(C, "PIOGGIA_MISURATA", False)
    assert (W.storico(PALERMO).pioggia_mm == 2).all()
    assert (storici._leggi_giornaliero([PALERMO], ["neve_cm"], dt.date(2024, 1, 1), dt.date(2024, 1, 31)).neve_cm == 7).all()
