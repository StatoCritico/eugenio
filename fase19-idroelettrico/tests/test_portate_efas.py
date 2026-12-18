"""Prove di idro.efas e idro.riveratlas (agente C, 18/12/2026) con dati sintetici: NetCDF finti generati qui, nessuna
rete e nessuna chiave EWDS."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

netCDF4 = pytest.importorskip("netCDF4")

from idro import efas  # noqa: E402
from idro.portate import GIORNI_DURATA, regole  # noqa: E402

LAT = 45.0 + np.arange(3) / 60.0
LON = 10.0 + np.arange(4) / 60.0
# area a monte in m² (5 km² resta fuori dalla soglia di 10 km²)
AREA_M2 = np.array([[5e6, 20e6, 30e6, 40e6],
                    [5e6, 50e6, 60e6, 70e6],
                    [5e6, 80e6, 90e6, 100e6]])


def _scrivi_statico(percorso: Path):
    with netCDF4.Dataset(percorso, "w") as ds:
        ds.createDimension("valid_time", 1)
        ds.createDimension("latitude", len(LAT))
        ds.createDimension("longitude", len(LON))
        ds.createVariable("latitude", "f8", ("latitude",))[:] = LAT
        ds.createVariable("longitude", "f8", ("longitude",))[:] = LON
        t = ds.createVariable("valid_time", "i8", ("valid_time",))
        t.units = "seconds since 1970-01-01"
        t[:] = [0]
        v = ds.createVariable("uparea", "f4", ("valid_time", "latitude", "longitude"))
        v.units = "m2"
        v[:] = AREA_M2[None]


def _scrivi_anno(percorso: Path, anno: int, mesi: list[int], fattore: np.ndarray):
    """Portata a 6 ore: nel giorno i dell'anno (1…n) vale i × fattore(cella), uguale nelle 4 ore."""
    inizio = dt.datetime(anno, 1, 1)
    tempi, valori = [], []
    g = inizio
    while g.year == anno:
        if g.month in mesi:
            i = (g - inizio).days + 1
            for h in (0, 6, 12, 18):
                tempi.append(int((g + dt.timedelta(hours=h) - dt.datetime(1970, 1, 1)).total_seconds()))
                valori.append(i * fattore)
        g += dt.timedelta(days=1)
    with netCDF4.Dataset(percorso, "w") as ds:
        ds.createDimension("valid_time", len(tempi))
        ds.createDimension("latitude", len(LAT))
        ds.createDimension("longitude", len(LON))
        ds.createVariable("latitude", "f8", ("latitude",))[:] = LAT
        ds.createVariable("longitude", "f8", ("longitude",))[:] = LON
        t = ds.createVariable("valid_time", "i8", ("valid_time",))
        t.units = "seconds since 1970-01-01"
        t[:] = tempi
        v = ds.createVariable("dis06", "f4", ("valid_time", "latitude", "longitude"), fill_value=-9999.0)
        v.units = "m3 s-1"
        v[:] = np.stack(valori)


FATTORE = AREA_M2 / 1e7          # cella con 100 km² → fattore 10


class ClientFinto:
    """Al posto di cdsapi: scrive i NetCDF sintetici e ricorda le richieste."""

    def __init__(self):
        self.richieste = []

    def retrieve(self, dataset, richiesta, destinazione):
        self.richieste.append((dataset, richiesta))
        if "upstream" in richiesta["variable"][0]:
            _scrivi_statico(Path(destinazione))
        else:
            _scrivi_anno(Path(destinazione), int(richiesta["hyear"][0]), [int(m) for m in richiesta["hmonth"]], FATTORE)


def test_richieste_nomi_verificati():
    p = regole()["portate"]
    (nome, r), = efas.richieste_anno(p, 2001)
    assert nome == "efas_2001.nc"
    assert r["system_version"] == ["version_5_0"] and r["variable"] == ["river_discharge_in_the_last_6_hours"]
    assert r["hyear"] == ["2001"] and len(r["hmonth"]) == 12 and r["time"] == ["00:00", "06:00", "12:00", "18:00"]
    assert r["area"] == [47.1, 6.6, 35.5, 18.6] and r["data_format"] == "netcdf"
    assert len(efas.richieste_anno({**p, "richiesta_per_mese": True}, 2001)) == 12
    statica = efas.richiesta_statica(p)
    assert statica["variable"] == ["upstream_area"]                 # nome del form.json di EWDS (18/12/2026)
    assert not {"hyear", "hmonth", "hday", "time"} & set(statica)   # i dati ausiliari non hanno tempo (constraints.json)


def test_riassunto_percentili_anno_normale_e_bisestile():
    for n in (365, 366):
        giorni = np.arange(np.datetime64("1993-01-01") if n == 365 else np.datetime64("1996-01-01"),
                           (np.datetime64("1994-01-01") if n == 365 else np.datetime64("1997-01-01")))
        assert len(giorni) == n
        q = np.arange(1, n + 1, dtype="f4")[:, None] * np.array([1.0, 2.0], dtype="f4")
        r = efas.riassunto_anno(giorni, q)
        d = dict(zip(GIORNI_DURATA, r["durata"][:, 0]))
        # superata per d giorni = valore di rango ⌈d·n/365⌉ nella serie decrescente
        assert d[10] == n - int(np.ceil(10 * n / 365)) + 1
        assert d[365] == 1.0                     # la minima
        assert d[180] == n - int(np.ceil(180 * n / 365)) + 1
        assert np.allclose(r["durata"][:, 1], 2 * r["durata"][:, 0])
        assert r["somma"][0] == pytest.approx(n * (n + 1) / 2)
        assert r["somme_m"][0, 0] / r["conti_m"][0, 0] == pytest.approx(16.0)   # gennaio: giorni 1…31


def test_valori_mancanti_restano_fuori():
    giorni = np.arange(np.datetime64("1993-01-01"), np.datetime64("1994-01-01"))
    q = np.arange(1, 366, dtype="f4")[:, None].repeat(2, axis=1)
    q[:100, 1] = np.nan
    r = efas.riassunto_anno(giorni, q)
    assert r["giorni_con_dato"].tolist() == [365, 265]
    u = efas.unisci_anni([r])
    assert np.isnan(u["durata"][0, 1])            # meno di 300 giorni: niente curva
    assert u["q_media"][1] == pytest.approx(np.arange(101, 366).mean())


def test_costruisci_con_ripresa_e_pulizia(tmp_path):
    r = regole()
    tmp, dati = tmp_path / "tmp", tmp_path / "dati"
    c = ClientFinto()
    # prima passata interrotta dopo il 1993 (conserva i temporanei come se il processo si fosse fermato)
    celle = efas.prepara_celle(c, r["portate"], tmp.mkdir(parents=True) or tmp)
    assert len(celle["area"]) == 9                       # 3 celle sotto i 10 km² escluse
    efas.elabora_anno(c, r["portate"], tmp, 1993, celle)
    assert not (tmp / "efas_1993.nc").exists()           # NetCDF cancellato subito dopo il riassunto
    assert efas.anni_fatti(tmp) == [1993]
    n_prima = len(c.richieste)
    dest = efas.costruisci([1993, 1994], tmp, dati, client=c, r=r)
    assert len(c.richieste) == n_prima + 1               # ripresa: solo il 1994 riscaricato, statico già fatto
    assert not tmp.exists()                              # temporanei cancellati
    db = sqlite3.connect(dest)
    info = dict(db.execute("SELECT chiave, valore FROM info"))
    assert info["anni"] == "1993-1994" and info["n_elementi"] == "9" and "Copernicus" in info["attribuzione"]
    righe = db.execute("SELECT lon, lat, area_ups_km2, q_media, durata, mensili, anni FROM celle "
                       "ORDER BY area_ups_km2").fetchall()
    assert db.execute("SELECT COUNT(*) FROM celle_rt").fetchone()[0] == 9
    db.close()
    lon, lat, area, qm, dur, men, anni = righe[-1]
    assert (lon, lat, area) == (pytest.approx(LON[3]), pytest.approx(LAT[2]), pytest.approx(100.0))
    assert qm == pytest.approx(183 * 10, rel=1e-3)       # media di 1…365 per fattore 10
    dur, men = json.loads(dur), json.loads(men)
    assert len(dur) == 37 and dur[0] == pytest.approx(3560) and dur[-1] == pytest.approx(10)
    assert men[0] == pytest.approx(160) and men[11] == pytest.approx((335 + 365) / 2 * 10)
    assert anni == "1993-1994"


class ClientZip(ClientFinto):
    """Come ClientFinto, ma consegna uno zip: l'anno in due NetCDF (gennaio–giugno e luglio–dicembre), lo statico
    in un NetCDF solo; è quello che fa EWDS quando la richiesta produce più file."""

    def retrieve(self, dataset, richiesta, destinazione):
        import zipfile
        self.richieste.append((dataset, richiesta))
        d = Path(destinazione)
        with zipfile.ZipFile(d, "w") as z:
            if "upstream" in richiesta["variable"][0]:
                f = d.with_name("statico_dentro.nc")
                _scrivi_statico(f)
                z.write(f, "data_stream-efas_upstream.nc")
                f.unlink()
            else:
                anno = int(richiesta["hyear"][0])
                for i, mesi in enumerate((range(1, 7), range(7, 13))):
                    f = d.with_name(f"parte{i}.nc")
                    _scrivi_anno(f, anno, list(mesi), FATTORE)
                    z.write(f, f"data_{i}.nc")
                    f.unlink()


def test_consegna_in_zip_come_un_file_solo(tmp_path):
    r = regole()
    risultati = []
    for client, nome in ((ClientFinto(), "uno"), (ClientZip(), "zip")):
        tmp = tmp_path / nome
        tmp.mkdir()
        celle = efas.prepara_celle(client, r["portate"], tmp)
        efas.elabora_anno(client, r["portate"], tmp, 1993, celle)
        assert not list(tmp.glob("efas_1993*"))          # NetCDF dell'anno ed estratti cancellati dopo il riassunto
        with np.load(tmp / "anno_1993.npz") as z:
            risultati.append({k: z[k] for k in z.files})
    for k in risultati[0]:
        np.testing.assert_allclose(risultati[0][k], risultati[1][k])


def test_celle_su_griglia_diversa_errore():
    with pytest.raises(ValueError):
        efas._indici(LAT, np.array([45.5]))


def test_riveratlas_tratti():
    from shapely.geometry import LineString
    from idro import riveratlas
    tratti = [(LineString([(10.0, 44.5), (10.1, 44.4)]),
               {"HYRIV_ID": 2_001, "UPLAND_SKM": 120.0, "dis_m3_pyr": 2.5, "dis_m3_pmn": 0.3, "dis_m3_pmx": 6.0}),
              (LineString([(10.2, 44.5), (10.3, 44.4)]), {"HYRIV_ID": 2_002, "UPLAND_SKM": 50.0, "dis_m3_pyr": None})]
    celle = list(riveratlas.celle_da_tratti(tratti))
    assert len(celle) == 1
    c = celle[0]
    assert (c["lon"], c["lat"]) == (10.1, 44.4)          # punto di chiusura = ultimo vertice
    assert c["durata"] is None and c["mensili"] is None and c["extra"]["q_max_mensile"] == 6.0


def test_riveratlas_da_file(tmp_path):
    """Lettura con pyogrio di un piccolo GeoJSON con i campi di RiverATLAS e scrittura dell'archivio."""
    pytest.importorskip("geopandas")
    from idro import riveratlas
    f = tmp_path / "riveratlas.geojson"
    f.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[10.0, 44.5], [10.1, 44.4]]},
         "properties": {"HYRIV_ID": 1, "UPLAND_SKM": 120.0, "dis_m3_pyr": 2.5, "dis_m3_pmn": 0.3, "dis_m3_pmx": 6.0}},
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[30.0, 10.0], [30.1, 10.1]]},
         "properties": {"HYRIV_ID": 2, "UPLAND_SKM": 900.0, "dis_m3_pyr": 9.0, "dis_m3_pmn": 1.0, "dis_m3_pmx": 20.0}},
    ]}), encoding="utf-8")
    dest = riveratlas.costruisci(f, tmp_path / "dati")
    db = sqlite3.connect(dest)
    righe = db.execute("SELECT lon, lat, area_ups_km2, q_media, durata, mensili, extra FROM celle").fetchall()
    info = dict(db.execute("SELECT chiave, valore FROM info"))
    db.close()
    assert len(righe) == 1                                 # il tratto fuori dall'Italia resta fuori
    assert righe[0][:6] == (10.1, 44.4, 120.0, 2.5, None, None)
    assert json.loads(righe[0][6])["q_min_mensile"] == 0.3 and info["licenza"] == "CC BY 4.0"
