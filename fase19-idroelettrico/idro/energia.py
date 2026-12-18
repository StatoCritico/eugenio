"""Potenza ed energia di una derivazione dalla curva di durata (§ 3 del contratto, agente C, 18/12/2026).

Dati: curva di durata naturale (37 valori: portata superata per 10, 20, …, 360, 365 giorni), deflusso ecologico (12 valori
mensili o uno solo), salto netto H (m), rendimento η, minimo tecnico, giorni di progetto.

- portata disponibile nel giorno d: Q_disp(d) = Q_nat(d) − DE (DE = media dei 12 valori mensili: la curva di durata non
  sa in che mese cade un giorno), mai negativa;
- Q_progetto = Q_disp superata per `giorni_progetto` giorni (predefinito 120), se non è data;
- portata turbinata nel giorno d: 0 se Q_disp(d) < minimo tecnico (15 % di Q_progetto), altrimenti min(Q_disp, Q_progetto);
- potenza installata P = η · 9,81 · Q_progetto · H (kW, Q in m³/s, H in m);
- energia annua E = Σ_d η · 9,81 · Q_turb(d) · H · 24 h (giorni 1…365, curva interpolata linearmente fra i 37 punti;
  per i giorni 1–9 vale la portata dei 10 giorni);
- potenza nominale di concessione = 9,81 · Q_media_derivata · H, senza η (R.D. 1775/1933), con
  Q_media_derivata = Σ_d Q_turb(d) / 365;
- ore equivalenti = E / P;
- producibilità mensile approssimata: l'energia annua divisa fra i mesi in proporzione alla portata utile media di
  ciascun mese, min(max(Q_mese − DE_mese, 0), Q_progetto), con le medie mensili naturali (se mancano: in parti uguali).

Nessun prezzo e nessun ricavo (dati GME solo per uso interno).
"""
from __future__ import annotations

import numpy as np

from .portate import GIORNI_DURATA, regole

GIORNI_MESE = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def curva_giornaliera(durata: list[float]) -> np.ndarray:
    """Portata superata per 1, 2, …, 365 giorni, interpolata fra i 37 punti della curva."""
    if durata is None or len(durata) != len(GIORNI_DURATA):
        raise ValueError(f"servono {len(GIORNI_DURATA)} valori della curva di durata")
    return np.interp(np.arange(1, 366), GIORNI_DURATA, np.asarray(durata, dtype="f8"))


def _de_medio(de) -> tuple[float, list[float]]:
    if de is None:
        return 0.0, [0.0] * 12
    if isinstance(de, dict):
        de = de.get("mensile", de.get("annuo", 0.0))
    if isinstance(de, (int, float)):
        return float(de), [float(de)] * 12
    m = [float(x) for x in de]
    if len(m) != 12:
        raise ValueError("il deflusso ecologico mensile ha 12 valori")
    return sum(v * g for v, g in zip(m, GIORNI_MESE)) / 365.0, m


def energia(durata: list[float], de, salto_m: float, *, mensili: list[float] | None = None,
            q_progetto: float | None = None, r: dict | None = None, **parametri) -> dict:
    """Potenza, energia e producibilità di una derivazione (vedi il commento del modulo).
    `parametri` sostituisce i valori di [energia] in regole_portate.toml (rendimento, giorni_progetto, minimo_tecnico)."""
    p = {**(r or regole())["energia"], **{k: v for k, v in parametri.items() if v is not None}}
    eta, g = float(p["rendimento"]), float(p["g"])
    q_nat = curva_giornaliera(durata)
    de_medio, de_mesi = _de_medio(de)
    q_disp = np.clip(q_nat - de_medio, 0.0, None)
    if q_progetto is None:
        q_progetto = float(np.interp(p["giorni_progetto"], np.arange(1, 366), q_disp))
    q_min = float(p["minimo_tecnico"]) * q_progetto
    q_turb = np.where(q_disp < q_min, 0.0, np.minimum(q_disp, q_progetto)) if q_progetto > 0 else np.zeros(365)
    h = float(salto_m)
    p_kw = eta * g * q_progetto * h
    e_mwh = float(np.sum(eta * g * q_turb * h * 24.0) / 1000.0)
    q_der = float(q_turb.sum() / 365.0)
    # producibilità mensile approssimata
    if mensili is not None and len(mensili) == 12:
        utile = [min(max(float(q) - d, 0.0), q_progetto) * gg for q, d, gg in zip(mensili, de_mesi, GIORNI_MESE)]
    else:
        utile = list(GIORNI_MESE)
    tot = sum(utile)
    mensile = [e_mwh * u / tot if tot > 0 else 0.0 for u in utile]
    return {"q_progetto": q_progetto, "q_minimo_tecnico": q_min, "q_media_derivata": q_der,
            "de_medio": de_medio, "potenza_kw": p_kw, "potenza_concessione_kw": g * q_der * h,
            "energia_mwh": e_mwh, "ore_equivalenti": (e_mwh * 1000.0 / p_kw) if p_kw > 0 else 0.0,
            "giorni_funzionamento": int(np.sum(q_turb > 0)), "mensile_mwh": mensile,
            "parametri": {"rendimento": eta, "giorni_progetto": p["giorni_progetto"],
                          "minimo_tecnico": p["minimo_tecnico"], "salto_m": h},
            "metodo_mensile": "ripartizione dell'energia annua per portata utile media del mese (approssimata)"}
