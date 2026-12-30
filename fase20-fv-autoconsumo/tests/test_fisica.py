"""Verifica fisica: motore contro pvlib (catena di PVGIS ricostruita), contro PVGIS pubblicato, e coerenza con «Vincoli FV»."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

FASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FASE), str(FASE / "casi"), str(FASE.parent / "fase18-fv-vincoli")]
import genera  # noqa: E402
from fv import calcolo, motore  # noqa: E402

pvlib = pytest.importorskip("pvlib")
PIANI = [(0, 0), (30, 0), (10, 0), (10, -90), (20, 90), (45, -45), (90, 0), (30, 180)]
LAT, LON = 44.06, 12.57


@pytest.fixture(scope="module")
def meteo():
    s = genera.leggi_serie(["meteo"])
    cal = motore.Calendario(2026, ora_legale=False)
    t = pd.to_datetime(cal.jd - 2440587.5, unit="D", utc=True)
    return s["irradianza"], s["irradianza_diffusa"], s["temperatura"], cal, pd.DatetimeIndex(t)


def nostro(meteo, beta, az, gamma=-.37, noct=45):
    g, d, t, cal, _ = meteo
    alt, azs, ex = motore.sole(cal.jd, LAT, LON)
    poa, eff = motore.piano(g, np.minimum(d, g), alt, azs, ex, beta, az, .2)
    return poa, eff, motore.potenza_dc(eff, poa, t, gamma, noct) * .86, alt, azs


def test_sole(meteo):
    cal, t = meteo[3], meteo[4]
    alt, az, ex = motore.sole(cal.jd, LAT, LON)
    s = pvlib.solarposition.get_solarposition(t, LAT, LON, altitude=0)
    su = s.apparent_elevation.values > 1
    assert np.abs(alt - s.apparent_elevation.values)[su].max() < .03 and np.abs((az - s.azimuth.values + 180) % 360 - 180)[su].max() < .05
    assert np.abs(ex / pvlib.irradiance.get_extra_radiation(t).values - 1).max() < .005


@pytest.mark.parametrize("beta,az", PIANI)
def test_contro_pvlib(meteo, beta, az):
    """Con la stessa soglia sul sole basso (diretta a zero sotto 5°) trasposizione e vetro uguali a pvlib entro lo 0,1 % l'anno; energia entro
    l'1,5 %, sempre per difetto, dalla catena di PVGIS (Martin e Ruiz,
    Faiman a montaggio libero, Huld)."""
    g, d, t, cal, tt = meteo
    poa, eff, e, alt, azs = nostro(meteo, beta, az)
    s = pvlib.solarposition.get_solarposition(tt, LAT, LON, altitude=0)
    z, a = s.apparent_zenith.values, s.azimuth.values
    dni = np.where(z < 85, np.maximum(0, g - d) / np.maximum(np.cos(np.radians(z)), .03), 0).clip(0, 1200)
    c = pvlib.irradiance.perez(beta, az + 180, d, dni, pvlib.irradiance.get_extra_radiation(tt).values, z, a, pvlib.atmosphere.get_relative_airmass(np.minimum(z, 89.9)), return_components=True)
    c = {k: np.nan_to_num(np.asarray(v)) for k, v in c.items()}
    comp = lambda n: next(v for k, v in c.items() if k.endswith(n))       # noqa: E731
    su = (z < 90) & (g > 0)
    aoi = pvlib.irradiance.aoi(beta, az + 180, z, a)
    dire, rif = dni * np.maximum(0, np.cos(np.radians(aoi))), g * .2 * (1 - np.cos(np.radians(beta))) / 2
    P = (dire + comp("isotropic") + comp("circumsolar") + comp("horizon") + rif) * su
    kd = pvlib.iam.martin_ruiz_diffuse(beta, .16)
    E = ((dire + comp("circumsolar")) * np.nan_to_num(pvlib.iam.martin_ruiz(aoi, .16)) + (comp("isotropic") + comp("horizon")) * float(kd["sky"]) + rif * float(kd["ground"])) * su
    assert abs(poa.sum() / P.sum() - 1) < .001 and abs(eff.sum() / E.sum() - 1) < .001
    vento = 2.5                                                                                       # m/s a 10 m, valore tipico
    for gamma, noct, versione in ((-.37, 45, "pvgis5"), (-.29, 43, "pvgis6")):
        rif_e = np.nan_to_num(pvlib.pvarray.huld(np.maximum(E, 0) * 1.009, pvlib.temperature.faiman(P, t, vento, 26.9, 6.2), 1.0, cell_type="cSi", k_version=versione)).clip(0).sum() * .86
        nostra = nostro(meteo, beta, az, gamma, noct)[2].sum()
        assert -.015 < nostra / rif_e - 1 < .002, (gamma, nostra, rif_e)


def test_perdite_come_nei_rapporti_pvgis():
    """Rapporto energia/irradiazione di PVGIS 5 nelle prove del repository (1303,5 su 1667,4 kWh/m², perdite 14 %): 0,782; e la sola
    riflessione: −3,45 % a 5°, −2,7 % a 33-35° sud nei rapporti pubblicati per l'Italia."""
    s = genera.leggi_serie(["meteo"])
    v = {"anno": 2026, "riferimento_orario_meteo": "solare", "gamma": -.37, "noct": 45, "potenza_kwp": 1, "consumo_annuo": 1, "prezzo_f1": .1, "dc_ac": 1, "inclinazione": 30}
    r = calcolo.calcola(v, s, confronti=False)
    assert abs(r["pr"] - .782) < .012, r["pr"]


def test_vetro(meteo):
    for beta, atteso in ((5, 3.45), (34, 2.7)):
        poa, eff, *_ = nostro(meteo, beta, 0)
        assert abs(100 * (1 - eff.sum() / poa.sum()) - atteso) < .6, beta


def test_coerenza_con_vincoli_fv(meteo):
    """`sole.py` (giornaliero, coefficiente 0,98) e motore orario entro il 5 % sullo stesso anno."""
    sole = pytest.importorskip("fv_vincoli.sole")
    g, d, t, *_ = meteo
    G = lambda x: x.reshape(365, 24)       # noqa: E731
    tab = pd.DataFrame({"data": pd.date_range("2026-01-01", periods=365), "rad_globale_kwh_m2": G(g).sum(1) / 1000, "rad_diffusa_kwh_m2": G(d).sum(1) / 1000, "t_media": G(t).mean(1), "t_max": G(t).max(1)})
    r = sole.da_era5("", LAT, giornaliero=tab)
    e = nostro(meteo, 30, 0, 100 * sole.GAMMA, sole.NOCT)[2].sum()
    assert abs(r["kwh_kwp"] / e - 1) < .05, (r["kwh_kwp"], e)
