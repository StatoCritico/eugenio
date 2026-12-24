"""Scrittura dell'anno tipo (anno_tipo.genera) nei formati dei programmi di simulazione (24/12/2026).

csv        orario, separatore «;» e virgola decimale (Excel italiano)     csv-en   orario, «,» e punto decimale
giorno     un valore al giorno                                          mese     dodici mesi e l'anno
epw        EnergyPlus / OpenStudio / DesignBuilder / Ladybug             tmy3     NREL TMY3 (SAM, TRNSYS, pvlib)
pvsyst     CSV orario «standard format» di PVsyst
Ogni file dice fonte, licenza e scelte. Nei formati fissi (epw, tmy3, pvsyst) la radiazione orizzontale tiene conto
dell'orizzonte scelto, come fa Meteonorm. Direzione del vento e pioggia oraria dal 25/12/2026.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from . import anno_tipo as A

SIGMA = 5.6697e-8
COL_ORE = [("mese", "mese", 0), ("giorno", "giorno", 0), ("ora", "ora (fine)", 0), ("ghi", "globale orizzontale W/m2", 0),
           ("dhi", "diffusa orizzontale W/m2", 0), ("dni", "diretta normale W/m2", 0), ("gti", "globale piano moduli W/m2", 0),
           ("t", "temperatura °C", 1), ("td", "punto di rugiada °C", 1), ("ur", "umidita relativa %", 0), ("vento", "vento m/s", 1),
           ("direzione", "direzione del vento ° da Nord (0 = calma)", 0), ("pioggia", "pioggia mm", 1), ("pressione", "pressione Pa", 0), ("nubi", "nuvolosita ottavi", 1), ("albedo", "albedo", 2),
           ("sereno", "globale a cielo sereno W/m2", 0), ("h_sole", "altezza del sole °", 1)]
COL_GIORNI = [("mese", "mese", 0), ("giorno", "giorno", 0), ("ghi", "globale orizzontale kWh/m2", 2), ("dhi", "diffusa orizzontale kWh/m2", 2),
              ("dni", "diretta normale kWh/m2", 2), ("gti", "globale piano moduli kWh/m2", 2), ("t", "temperatura media °C", 1),
              ("t_min", "minima °C", 1), ("t_max", "massima °C", 1), ("ur", "umidita relativa %", 0), ("vento", "vento m/s", 1),
              ("pioggia", "pioggia mm", 1)]
COL_MESI = [("mese", "mese", 0), ("ghi", "globale orizzontale kWh/m2", 1), ("dhi", "diffusa orizzontale kWh/m2", 1),
            ("dni", "diretta normale kWh/m2", 1), ("gti", "globale piano moduli kWh/m2", 1), ("t", "temperatura media °C", 1),
            ("t_min", "media delle minime °C", 1), ("t_max", "media delle massime °C", 1), ("t_ass_min", "minima assoluta °C", 1),
            ("t_ass_max", "massima assoluta °C", 1), ("ur", "umidita relativa %", 0), ("vento", "vento m/s", 1),
            ("pioggia", "pioggia mm", 0), ("giorni_pioggia", "giorni con almeno 1 mm", 0), ("gg20", "gradi giorno base 20 °C", 0), ("gc24", "gradi giorno estivi base 24 °C", 0)]
INGLESI = {"mese": "month", "giorno": "day", "ora": "hour_end", "t": "temp_air", "td": "temp_dew", "ur": "relative_humidity",
           "vento": "wind_speed", "direzione": "wind_direction", "pioggia": "precipitation", "pressione": "pressure", "nubi": "cloud_octas", "sereno": "ghi_clear", "h_sole": "sun_elevation"}


def _tabella(d: pd.DataFrame, colonne, sep: str, virgola: bool, intest) -> str:
    out = [sep.join(intest)]
    testo = {c: [f"{v:.{n}f}" for v in d[c].to_numpy(float) + 0.0] for c, _, n in colonne}
    righe = zip(*testo.values())
    out += [sep.join(r) for r in righe]
    t = "\n".join(out).replace("-0.0" + sep, "0.0" + sep)
    return t.replace(".", ",") if virgola else t


def _testa(righe: list[str]) -> str:
    return "\n".join("# " + r.replace("\n", " ") for r in righe) + "\n"


def csv(a: pd.DataFrame, info: dict, tipo: str = "csv") -> str:
    if tipo == "csv-en":
        return _testa(info["righe"]) + _tabella(a, COL_ORE, ",", False, [INGLESI.get(c, c) for c, _, _ in COL_ORE]) + "\n"
    d, col = {"csv": (a, COL_ORE), "giorno": (A.giornaliero(a), COL_GIORNI), "mese": (A.mensile(a), COL_MESI)}[tipo]
    return "\ufeff" + _testa(info["righe"]) + _tabella(d, col, ";", True, [n for _, n, _ in col]) + "\n"


def epw(a: pd.DataFrame, info: dict) -> str:
    nome = info["comune"].replace(",", " ")
    tk, n = a.t + 273.15, a.nubi.to_numpy() * 10 / 8                             # nuvolosità in decimi
    eps = (0.787 + 0.764 * np.log((a.td + 273.15) / 273)) * (1 + 0.0224 * n - 0.0035 * n ** 2 + 0.00028 * n ** 3)
    lw = eps * SIGMA * tk ** 4                                                    # Clark e Allen, come EnergyPlus
    dec = np.round(n).astype(int)
    o = io.StringIO()
    o.write(f"LOCATION,{nome},-,ITA,EuGEnio anno tipo generato,{info['istat']},{info['lat']:.3f},{info['lon']:.3f},1.0,{info['quota']:.1f}\n"
            "DESIGN CONDITIONS,0\nTYPICAL/EXTREME PERIODS,0\nGROUND TEMPERATURES,0\nHOLIDAYS/DAYLIGHT SAVINGS,No,0,0,0\n")
    r = [x.replace(",", ";") for x in info["righe"]]
    o.write(f"COMMENTS 1,{' | '.join(r)}\nCOMMENTS 2,Direzione del vento e pioggia oraria generate da ERA5 e ICON\n"
            "DATA PERIODS,1,1,Data,Sunday, 1/ 1,12/31\n")
    for m, g, h, t, td, ur, p, g0h, g0n, lww, ghi, dni, dhi, ff, dd, rr, c, alb in zip(
            a.mese, a.giorno, a.ora, a.t, a.td, a.ur, a.pressione, a.g0h, a.g0n, lw, a.ghi_orizz, a.dni_orizz, a.dhi_orizz, a.vento,
            a.direzione, a.pioggia, dec, a.albedo):
        o.write(f"{A.ANNO_FILE},{m},{g},{h},60,*,{t:.1f},{td:.1f},{ur:.0f},{p:.0f},{g0h:.0f},{g0n:.0f},{lww:.0f},{ghi:.0f},{dni:.0f},{dhi:.0f},"
                f"999999,999999,999999,9999,{dd:.0f},{ff:.1f},{c},{c},9999,99999,9,999999999,999,.999,999,99,{alb:.2f},{rr:.1f},1\n")
    return o.getvalue()


def _tmy3_colonne() -> list[str]:
    c = ["Date (MM/DD/YYYY)", "Time (HH:MM)", "ETR (W/m^2)", "ETRN (W/m^2)"]
    for n in ("GHI (W/m^2)", "DNI (W/m^2)", "DHI (W/m^2)", "GH illum (lx)", "DN illum (lx)", "DH illum (lx)", "Zenith lum (cd/m^2)"):
        b = n.split(" (")[0]
        c += [n, f"{b} source", f"{'Global illum' if b == 'GH illum' else b} uncert (%)"]
    for n in ("TotCld (tenths)", "OpqCld (tenths)", "Dry-bulb (C)", "Dew-point (C)", "RHum (%)", "Pressure (mbar)", "Wdir (degrees)",
              "Wspd (m/s)", "Hvis (m)", "CeilHgt (m)", "Pwat (cm)", "AOD (unitless)", "Alb (unitless)"):
        b = n.split(" (")[0]
        c += [n, f"{b} source", f"{b} uncert (code)"]
    return c + ["Lprecip depth (mm)", "Lprecip quantity (hr)", "Lprecip source", "Lprecip uncert (code)", "PresWth (METAR code)",
                "PresWth source", "PresWth uncert (code)"]


def tmy3(a: pd.DataFrame, info: dict) -> str:
    o = io.StringIO()
    o.write(f"{info['istat']},\"{info['comune'].upper()} (EuGEnio)\",IT,1.0,{info['lat']:.3f},{info['lon']:.3f},{info['quota']:.0f}\n"
            + ",".join(_tmy3_colonne()) + "\n")
    dec = np.round(a.nubi * 10 / 8).astype(int)
    for m, g, h, g0h, g0n, ghi, dni, dhi, n, t, td, ur, p, ff, dd, rr, alb in zip(
            a.mese, a.giorno, a.ora, a.g0h, a.g0n, a.ghi_orizz, a.dni_orizz, a.dhi_orizz, dec, a.t, a.td, a.ur, a.pressione, a.vento, a.direzione,
            a.pioggia, a.albedo):
        q = "E,9"
        v = [f"{m:02d}/{g:02d}/{A.ANNO_FILE}", f"{h:02d}:00", f"{g0h:.0f}", f"{g0n:.0f}"] + [f"{x:.0f},2,15" for x in (ghi, dni, dhi)] \
            + ["-9900,?,0"] * 4 + [f"{n},{q}", f"{n},{q}", f"{t:.1f},{q}", f"{td:.1f},{q}", f"{ur:.0f},{q}", f"{p / 100:.0f},{q}", f"{dd:.0f},{q}",
                                   f"{ff:.1f},{q}", "-9900,?,0", "-9900,?,0", "-9900,?,0", "-9900,?,0", f"{alb:.2f},{q}", f"{rr:.1f},1,{q}",
                                   "-9900,?,0"]
        o.write(",".join(v) + "\n")
    return o.getvalue()


def pvsyst(a: pd.DataFrame, info: dict) -> str:
    o = io.StringIO()
    o.write("#TMY hourly data,,,,,,,,\n#Standard format for importing hourly data in PVsyst,,,,,,,,\n"
            + "".join(f"#{r.replace(',', ';')},,,,,,,,\n" for r in info["righe"]).encode("ascii", "replace").decode()
            + f"#Site,{info['comune'].encode('ascii', 'replace').decode()},,,,,,,\n#Country,Italy,,,,,,,\n#Data Source,EuGEnio synthetic TMY,,,,,,,\n"
            "#Time step,Hour,,,,,,,\n"
            f"#Latitude,{info['lat']:.3f},,,,,,,\n#Longitude,{info['lon']:.3f},,,,,,,\n#Altitude,{info['quota']:.0f},,,,,,,\n#Time Zone,1,,,,,,,\n#,,,,,,,,\n"
            "Year,Month,Day,Hour,Minute,GHI,DHI,T_Amb,WindVel\n,,,,,W/m2,W/m2,deg.C,m/sec\n")
    for m, g, h, ghi, dhi, t, ff in zip(a.mese, a.giorno, a.ora, a.ghi_orizz, a.dhi_orizz, a.t, a.vento):
        o.write(f"{A.ANNO_FILE},{m},{g},{h - 1},30,{ghi:.0f},{dhi:.0f},{t:.1f},{ff:.1f}\n")       # etichetta: metà dell'ora
    return o.getvalue()


FORMATI = {"csv": ("csv", "text/csv"), "csv-en": ("csv", "text/csv"), "giorno": ("csv", "text/csv"), "mese": ("csv", "text/csv"),
           "epw": ("epw", "text/plain"), "tmy3": ("csv", "text/csv"), "pvsyst": ("csv", "text/csv")}


def scrivi(formato: str, a: pd.DataFrame, info: dict) -> bytes:
    if formato == "epw":
        t = epw(a, info)
    elif formato == "tmy3":
        t = tmy3(a, info)
    elif formato == "pvsyst":
        t = pvsyst(a, info)
    else:
        t = csv(a, info, formato)
    return t.encode("utf-8")
