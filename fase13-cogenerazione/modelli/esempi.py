"""File d'esempio INVENTATI per la pagina del cogeneratore: scrive in `fase5-sito/sito/esempi/` cinque CSV coerenti fra loro
(stesso anno, stesso edificio di fantasia con attività continua). Nessun dato misurato e nessun prezzo di borsa: le curve
sono formule con un po' di rumore a seme fisso, i prezzi sono sole formule.

    python3 esempi.py
"""
from __future__ import annotations

import datetime as dt
import math
import random
from pathlib import Path

ESEMPI = Path(__file__).resolve().parents[2] / "fase5-sito" / "sito" / "esempi"
ANNO = 2025
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
FESTE = {(1, 1), (1, 6), (4, 21), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}      # 21/04: Pasquetta 2025
GIORNI = [dt.date(ANNO, 1, 1) + dt.timedelta(g) for g in range(365)]
MARZO, OTTOBRE = dt.date(2025, 3, 30), dt.date(2025, 10, 26)


def tipo(d: dt.date) -> int:
    return 2 if d.weekday() == 6 or (d.month, d.day) in FESTE else 1 if d.weekday() == 5 else 0


def fascia(d: dt.date, h: int) -> int:
    t = tipo(d)
    return 2 if t == 2 or h < 7 or h >= 23 else 1 if t == 1 or not 8 <= h < 19 else 0


def temperatura(d: dt.date, caso: random.Random) -> float:
    return 14.0 - 10.5 * math.cos(2 * math.pi * (d.timetuple().tm_yday - 20) / 365) + caso.gauss(0, 1.8)


def potenza(d: dt.date, ora: float, t: float) -> float:
    """kW: base continua, attività diurna minore nei festivi, raffrescamento quando fa caldo."""
    giorno = max(0.0, math.sin(math.pi * (ora - 6) / 15)) if 6 <= ora <= 21 else 0.0
    return 430 + (300, 210, 160)[tipo(d)] * giorno + 16 * max(0.0, t - 19) * (0.5 + 0.5 * giorno)


def costruisci() -> dict[str, str]:
    caso = random.Random(20251)
    temp = {d: temperatura(d, caso) for d in GIORNI}
    orari = [f"{i // 4:02d}:{i % 4 * 15:02d}-{(i + 1) // 4 % 24:02d}:{(i + 1) % 4 * 15:02d}" for i in range(96)]
    curva = ["# DATI INVENTATI: energia prelevata in ogni quarto d'ora (kWh) da un edificio di fantasia, anno 2025", "Giorno;" + ";".join(orari)]
    mesi, gas_mesi = [[0, 0, 0] for _ in MESI], [0] * 12
    gas = ["# DATI INVENTATI: gas del giorno di un edificio di fantasia, anno 2025", "data;Smc"]
    for d in GIORNI:
        def riga(da: int, a: int, salta: range = range(0)) -> None:
            v = [round(potenza(d, i / 4, temp[d]) / 4 * caso.uniform(0.97, 1.03)) if da <= i < a and i not in salta else 0 for i in range(96)]
            for i, x in enumerate(v):
                mesi[d.month - 1][fascia(d, i // 4)] += x
            curva.append(f"{d:%d/%m/%Y};" + ";".join(map(str, v)))
        if d == OTTOBRE:                                  # come nel portale: due righe, prima l'ora legale poi quella solare
            riga(0, 12), riga(8, 96)
        elif d == MARZO:                                  # l'ora fra le 2 e le 3 non esiste
            riga(0, 96, salta=range(8, 12))
        else:
            riga(0, 96)
        acceso = (10, 15) <= (d.month, d.day) or (d.month, d.day) <= (4, 15)
        g = round((900 + (165 * max(0.0, 19 - temp[d]) if acceso else 0)) * (1, 0.96, 0.93)[tipo(d)] * caso.uniform(0.96, 1.04))
        gas_mesi[d.month - 1] += g
        gas.append(f"{d:%d/%m/%Y};{g}")
    bollette = ["# DATI INVENTATI: bollette di un edificio di fantasia, anno 2025. F1, F2 e F3 in kWh, gas in Smc", "mese;F1;F2;F3;gas_Smc"]
    bollette += [f"{m} {ANNO};{a};{b};{c};{g}" for m, (a, b, c), g in zip(MESI, mesi, gas_mesi)]

    zonale = ["# DATI INVENTATI: prezzi orari di fantasia per provare la lettura. Non sono prezzi di mercato", "data;ora;prezzo €/MWh"]
    prezzo_gas = ["# DATI INVENTATI: prezzi del gas di fantasia per provare la lettura. Non sono prezzi di mercato", "data;prezzo gas €/MWh"]
    for n, d in enumerate(GIORNI):
        stagione = math.cos(2 * math.pi * n / 365)
        ore = [h for h in range(24) if not (d == MARZO and h == 2)]
        if d == OTTOBRE:
            ore.insert(3, 2)
        for k, h in enumerate(ore, 1):
            p = 100 + 15 * stagione + 20 * math.cos(2 * math.pi * (h - 20) / 12) - (0, 5, 12)[tipo(d)]
            zonale.append(f"{d:%d/%m/%Y};{k};{p:.0f}")
        prezzo_gas.append(f"{d:%d/%m/%Y};{f'{40 + 5 * stagione:.1f}'.replace('.', ',')}")
    return {"chp_curva_quartidora_dati_inventati.csv": curva, "chp_gas_giornaliero_dati_inventati.csv": gas,
            "chp_bollette_mensili_dati_inventati.csv": bollette, "chp_prezzi_orari_dati_inventati.csv": zonale,
            "chp_prezzi_gas_dati_inventati.csv": prezzo_gas}


if __name__ == "__main__":
    for nome, righe in costruisci().items():
        (ESEMPI / nome).write_text("\n".join(righe) + "\n", encoding="utf-8")
        print(nome, (ESEMPI / nome).stat().st_size, "byte")
