"""Esempio sintetico del file pubblico: meteo e consumi inventati con una formula, uguali a ogni generazione. Nessun dato reale."""
from __future__ import annotations

import math
from datetime import date, timedelta

ANNO, LAT, LON = 2025, 44.06, 12.57


def _caso(seme: int):
    x = seme
    while True:
        x = (1103515245 * x + 12345) % 2147483648
        yield x / 2147483648


def meteo() -> dict[str, list[float]]:
    """GHI, DHI (W/m²) e temperatura (°C) in ora solare UTC+1, media dell'ora che comincia."""
    caso, g, d, t = _caso(20261226), [], [], []
    sereno, nube, anomalia = 0.7, 0.0, 0.0
    for n in range(365):
        gamma = 2 * math.pi * n / 365
        decl = 0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma) - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
        estate = 0.5 - 0.5 * math.cos(2 * math.pi * (n + 10) / 365)
        nube = 0.45 * nube + 0.55 * next(caso)               # giorni simili ai precedenti
        kt = min(1.0, max(0.12, 1.12 - (1.02 - 0.5 * estate) * nube))
        anomalia = 0.7 * anomalia + 2.6 * (next(caso) - 0.5)
        media = 13.8 - 10.4 * math.cos(2 * math.pi * (n - 20) / 365) + anomalia
        for h in range(24):
            w = math.radians(15 * (h + 0.5 + (LON - 15) / 15 - 12))
            cz = math.sin(math.radians(LAT)) * math.sin(decl) + math.cos(math.radians(LAT)) * math.cos(decl) * math.cos(w)
            soffio = min(1.0, max(0.1, kt * (0.9 + 0.2 * next(caso)))) if kt < 0.9 else kt
            ghi = 1098 * cz * math.exp(-0.057 / cz) * soffio if cz > 0.03 else 0.0
            k = ghi / (1361 * cz) if cz > 0.03 else 0.0
            fd = 1 - 0.09 * k if k <= 0.22 else (0.9511 - 0.1604 * k + 4.388 * k**2 - 16.638 * k**3 + 12.336 * k**4 if k <= 0.8 else 0.165)
            g.append(round(ghi, 1))
            d.append(round(ghi * fd, 1))
            t.append(round(media + (3 + 2.5 * estate) * math.cos(2 * math.pi * (h - 14.5) / 24), 1))
    return {"irradianza": g, "irradianza_diffusa": d, "temperatura": t}


def consumi() -> list[float]:
    """Una scuola superiore con uffici, immaginaria: giorni feriali, sere ridotte, agosto quasi chiuso."""
    caso, v = _caso(7), []
    mese_k = [1.15, 1.12, 1.0, 0.9, 0.95, 1.05, 0.95, 0.45, 0.95, 1.0, 1.1, 1.1]
    feriale = [9, 9, 9, 9, 9, 10, 18, 42, 62, 68, 70, 70, 66, 62, 60, 56, 48, 38, 28, 20, 14, 11, 10, 9]
    for n in range(365):
        g = date(ANNO, 1, 1) + timedelta(days=n)
        for h in range(24):
            b = feriale[h] if g.weekday() < 5 else (0.45 * feriale[h] + 6 if g.weekday() == 5 else 10)
            v.append(round(b * mese_k[g.month - 1] * (0.94 + 0.12 * next(caso)), 2))
    return v


VALORI = {"potenza_kwp": 100, "inclinazione": 20, "azimut": -15, "modo_consumi": "curva", "profilo_f": "scuola", "tipo_soggetto": "ente_pubblico", "capacita": 60, "prezzo_f1": 0.21,
          "prezzo_f2": 0.2, "prezzo_f3": 0.17, "prezzo_zonale": 90, "riferimento_orario_meteo": "solare", "fonte_meteo": "file", "area_copertura": 700, "potenza_impegnata": 90}
FONTE_METEO = "Esempio sintetico: dati meteo inventati, da sostituire"
TESTO = "I valori scritti ora sono un ESEMPIO INVENTATO (meteo, consumi e prezzi): sostituiscili con i tuoi."


def serie() -> dict[str, list[float]]:
    return {**meteo(), "curva_consumi": consumi()}


if __name__ == "__main__":
    s = serie()
    print({k: (len(v), round(sum(v) / 1000, 1), min(v), max(v)) for k, v in s.items()})
