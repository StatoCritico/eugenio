"""Clima e meteo › «Atlante meteo dettagliato» (atlante-meteo.html, 06/12/2026, richiesta di Paolo): mappa a colori di una grandezza
meteo su un periodo scelto, con tutti i punti meteo del server (uno per comune, nel baricentro degli edifici).

Rotte:
  GET /api/atlante/catalogo     grandezze, calcoli, tipi di periodo con quanti se ne possono chiedere all'indietro
  GET /api/atlante/punti        punti meteo serviti: [istat, nome, provincia, lat, lon] e la loro «firma»
  GET /api/atlante/valori?variabile=t_media&calcolo=media&periodo=mese&da=1&a=12
                                una «vista» per periodo (settimana, mese o anno di calendario), da `da` ad `a` periodi
                                indietro (0 = quello in corso), in ordine di tempo; per ogni vista un valore per punto,
                                nello stesso ordine di /punti, e i giorni misurati, previsti e di clima medio

Periodi (06/12/2026, seconda richiesta di Paolo): settimana da lunedì a domenica, mese e anno di calendario, contati
all'indietro da oggi (0 = in corso, 1 = il precedente…); al più MAX_VISTE viste per richiesta. Calcoli sui valori
giornalieri del periodo: **media**, **picco massimo**, **picco minimo**, **confidenza 95 % e 99 %** (percentile: valore
non superato nel 95 % / 99 % dei giorni del periodo) e, per le grandezze che si sommano (pioggia, neve, radiazione, gradi
giorno), il **totale** del periodo.

Da dove arrivano i giorni del periodo, comune per comune:
  * fino all'ultimo giorno dello storico: `giornaliero.parquet` (ERA5 corretto verso ICON, dal 2015), come Dati climatici;
  * dopo: la previsione giornaliera del sito (`previsioni/ultima.parquet`, ICON-2I → IFS, giorni con almeno 20 ore), dove
    c'è (solo i comuni aggiornati ogni giorno, REGIONI_AGGIORNATE);
  * altrimenti il **clima medio** del giorno: media dello stesso giorno dell'anno negli ultimi 10 anni dello storico, con
    una media mobile di 7 giorni. I giorni previsti e di clima medio si dichiarano nella risposta e nella pagina.

Un punto ha un valore in una vista solo se ha almeno l'80 % dei giorni del periodo; il totale è la media dei giorni con
dato × i giorni del periodo, così un buco non abbassa la somma.

Dati: Open-Meteo.com (CC BY 4.0), ERA5 (Copernicus C3S, ECMWF), DWD ICON, Arpae ICON-2I, ECMWF IFS; elaborazioni EuGEnio
(CC BY 4.0). Nessun dato di mercato. Il calcolo pesante (lettura del giornaliero) passa uno alla volta (semaforo) e i
risultati restano in memoria finché i file non cambiano.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import threading
from collections import OrderedDict
import logging
from dataclasses import dataclass
from functools import lru_cache
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from . import config as C, pioggia, protezione as P, storici

log = logging.getLogger(__name__)

ROMA = ZoneInfo("Europe/Rome")
COPERTURA_MIN = 0.8          # quota minima di giorni con dato perché un punto abbia un valore
ANNI_CLIMA = 10              # anni dello storico per il clima medio dei giorni futuri
MAX_RISULTATI = 48           # risultati in memoria


@dataclass(frozen=True)
class Grandezza:
    id: str                  # colonna di giornaliero.parquet
    nome: str
    unita: str
    agg: str                 # mean | min | max | sum
    dec: int
    gruppo: str


GRANDEZZE = [
    Grandezza("t_media", "Temperatura media", "°C", "mean", 1, "Temperature"),
    Grandezza("t_min", "Temperatura minima", "°C", "min", 1, "Temperature"),
    Grandezza("t_max", "Temperatura massima", "°C", "max", 1, "Temperature"),
    Grandezza("ur_media", "Umidità relativa media", "%", "mean", 0, "Umidità"),
    Grandezza("rad_globale_kwh_m2", "Radiazione solare globale orizzontale", "kWh/m²", "sum", 1, "Radiazione"),
    Grandezza("rad_diffusa_kwh_m2", "Radiazione solare diffusa orizzontale", "kWh/m²", "sum", 1, "Radiazione"),
    Grandezza("vento_medio_kmh", "Velocità media del vento a 10 m", "km/h", "mean", 1, "Vento"),
    Grandezza("nuvolosita_media", "Nuvolosità media", "%", "mean", 0, "Nuvolosità"),
    Grandezza("pioggia_mm", "Precipitazione (pioggia e neve fusa)", "mm", "sum", 0, "Precipitazioni"),
    Grandezza("neve_cm", "Neve fresca", "cm", "sum", 0, "Precipitazioni"),
    Grandezza("gg20", "Gradi giorno di riscaldamento (base 20 °C)", "°C·giorno", "sum", 0, "Gradi giorno"),
    Grandezza("gc24", "Gradi giorno di raffrescamento (base 24 °C)", "°C·giorno", "sum", 0, "Gradi giorno"),
]
PER_ID = {g.id: g for g in GRANDEZZE}
FONTE = ("Weather data by Open-Meteo.com (CC BY 4.0). ERA5: Copernicus Climate Change Service (C3S), ECMWF. ICON: "
         "Deutscher Wetterdienst (DWD); previsioni Arpae ICON-2I ed ECMWF IFS. Pioggia dello storico: CHELSA V2.1 "
         "(WSL, CC0). Correzione ERA5 → ICON, clima medio ed elaborazioni: EuGEnio (Stato Critico), CC BY 4.0.")


MAX_VISTE = 60
CALCOLI = {"media": "media giornaliera", "massimo": "picco massimo", "minimo": "picco minimo",
           "p95": "confidenza 95 % (non superato nel 95 % dei giorni)", "p99": "confidenza 99 % (non superato nel 99 % dei giorni)",
           "totale": "totale del periodo"}
TIPI = ("settimana", "mese", "anno")
MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre")


def calcoli_di(g: Grandezza) -> list[str]:
    return [c for c in CALCOLI if c != "totale" or g.agg == "sum"]


def unita_calcolo(g: Grandezza, calcolo: str) -> str:
    if g.agg == "sum" and calcolo != "totale":
        return "°C" if g.id in ("gg20", "gc24") else f"{g.unita} al giorno"
    return g.unita


def periodo(tipo: str, k: int, rif: dt.date) -> tuple[dt.date, dt.date, str]:
    """k periodi prima di quello che contiene `rif` (0 = in corso): primo e ultimo giorno ed etichetta."""
    if tipo == "settimana":
        lun = rif - dt.timedelta(days=rif.weekday()) - dt.timedelta(weeks=k)
        dom = lun + dt.timedelta(days=6)
        n = lun.isocalendar()[1]
        return lun, dom, f"settimana {n} ({lun:%d/%m} – {dom:%d/%m/%Y})"
    if tipo == "mese":
        m = rif.year * 12 + rif.month - 1 - k
        a, mm = divmod(m, 12)
        inizio = dt.date(a, mm + 1, 1)
        fine = (dt.date(a + (mm + 1) // 12, (mm + 1) % 12 + 1, 1) - dt.timedelta(days=1))
        return inizio, fine, f"{MESI[mm]} {a}"
    a = rif.year - k
    return dt.date(a, 1, 1), dt.date(a, 12, 31), str(a)


def massimo_indietro(tipo: str, primo: dt.date, rif: dt.date) -> int:
    """Il k più grande il cui periodo comincia dal primo giorno dello storico in poi."""
    if tipo == "anno":
        return rif.year - primo.year - (0 if (primo.month, primo.day) == (1, 1) else 1)
    if tipo == "mese":
        return (rif.year * 12 + rif.month) - (primo.year * 12 + primo.month) - (0 if primo.day == 1 else 1)
    lun = rif - dt.timedelta(days=rif.weekday())
    return max(0, (lun - primo).days // 7)


# ---------------------------------------------------------------------------------------------- file
def _p_prev():
    return C.DATI / "previsioni" / "ultima.parquet"


def _mt(p) -> float:
    return storici._mtime(p)


def _a_data(x) -> dt.date | None:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    try:
        return pd.Timestamp(x).date()
    except Exception:
        return None


@lru_cache(maxsize=4)
def _estremi_storico(mtime: float) -> tuple[dt.date | None, dt.date | None]:
    p = storici._p_giornaliero()
    if not p.exists():
        return None, None
    a, b = storici._estremi(p, "data")
    return _a_data(a), _a_data(b)


def estremi_storico() -> tuple[dt.date | None, dt.date | None]:
    return _estremi_storico(_mt(storici._p_giornaliero()))


@lru_cache(maxsize=2)
def _punti(mtime: float, regioni: tuple, solo: tuple) -> tuple[pd.DataFrame, str]:
    cm = storici.comuni()
    cm = cm[pd.to_numeric(cm.get("lat"), errors="coerce").notna() & pd.to_numeric(cm.get("lon"), errors="coerce").notna()] \
        if {"lat", "lon"} <= set(cm.columns) else cm.iloc[0:0]
    cm = cm.sort_values("istat").reset_index(drop=True)
    firma = hashlib.sha1(",".join(cm.istat).encode()).hexdigest()[:12]
    return cm, firma


def punti() -> tuple[pd.DataFrame, str]:
    p = C.DATI / "comuni.parquet"
    return _punti(_mt(p) or _mt(C.DATI / "comuni.json"), tuple(C.REGIONI), tuple(C.SOLO_COMUNI))


def oggi() -> dt.date:
    return dt.datetime.now(ROMA).date()


QUOTA_COMPLETA = 0.95        # (08/12/2026) «dati completi» = almeno il 95 % dei punti con lo storico fino a quel giorno


def completo_fino(cm: pd.DataFrame) -> dt.date | None:
    """(08/12/2026, Paolo: valori predefiniti fermi sull'ultimo aggiornamento completo) L'ultimo giorno che almeno il
    95 % dei punti meteo ha nello storico (i comuni aggiornati da S3 arrivano a ~5 giorni fa, quelli dell'API a ieri)."""
    from . import meteo
    try:
        ult = meteo.ultimi_giorni()
    except Exception:
        log.exception("Atlante: ultimi giorni dello storico non letti")
        return None
    if not ult or cm.empty:
        return None
    d = sorted((ult.get(str(k)) or dt.date(1900, 1, 1)) for k in cm.istat)
    x = d[int(len(d) * (1 - QUOTA_COMPLETA))]
    return None if x.year == 1900 else x


def ultimo_completo(tipo: str, fino: dt.date | None, rif: dt.date, massimo: int) -> int:
    """Il k più piccolo il cui periodo finisce entro `fino` (1 se non si sa: il periodo prima di quello in corso)."""
    if fino is None:
        return min(1, massimo)
    k = 0
    while k < massimo and periodo(tipo, k, rif)[1] > fino:
        k += 1
    return k


def catalogo() -> dict:
    primo, ultimo = estremi_storico()
    cm, firma = punti()
    o = oggi()
    fino = completo_fino(cm)
    mx = {t: massimo_indietro(t, primo, o) if primo else 0 for t in TIPI}
    return {
        "grandezze": [{"id": g.id, "nome": g.nome, "unita": g.unita, "aggregazione": g.agg, "gruppo": g.gruppo,
                       "decimali": g.dec, "calcoli": calcoli_di(g)} for g in GRANDEZZE],
        "calcoli": [{"id": k, "nome": v} for k, v in CALCOLI.items()],
        "periodi": {t: {"massimo": mx[t], "ultimo_completo": ultimo_completo(t, fino, o, mx[t])} for t in TIPI},
        "completo_fino": fino.isoformat() if fino else None,
        "max_viste": MAX_VISTE,
        "primo": primo.isoformat() if primo else None,
        "ultimo_storico": ultimo.isoformat() if ultimo else None,
        "oggi": o.isoformat(),
        "punti": int(len(cm)), "firma": firma,
        "fonte": FONTE, "licenza": "CC BY 4.0",
        "regole": {"copertura_minima": COPERTURA_MIN, "anni_clima": ANNI_CLIMA},
    }


# ---------------------------------------------------------------------------------------------- lettura
def _blocchi(colonna: str, dal: dt.date, al: dt.date):
    """Lo storico dei giorni [dal, al] un row group alla volta (100 comuni: giornaliero a blocchi, README della fase 4),
    per non tenere in memoria milioni di righe: (codici, indice del codice per riga, giorni dal 1970, valori)."""
    f = pq.ParquetFile(storici._p_giornaliero(), read_dictionary=["istat"])
    g0 = (dal - dt.date(1970, 1, 1)).days
    g1 = (al - dt.date(1970, 1, 1)).days
    i_data = f.schema_arrow.get_field_index("data")
    for rg in range(f.metadata.num_row_groups):
        st = f.metadata.row_group(rg).column(i_data).statistics
        if st is not None and st.has_min_max:
            lo, hi = _a_data(st.min), _a_data(st.max)
            if lo and hi and (hi < dal or lo > al):
                continue
        t = f.read_row_group(rg, columns=["istat", "data", *pioggia.servono([colonna])])
        d = t.column("data").combine_chunks()
        if pa.types.is_date(d.type):
            giorni = d.cast(pa.date32()).cast(pa.int32()).to_numpy(zero_copy_only=False)
        else:
            x = pd.to_datetime(d.to_pandas())
            if getattr(x.dt, "tz", None) is not None:
                x = x.dt.tz_convert(ROMA).dt.tz_localize(None)
            giorni = (x.dt.normalize() - pd.Timestamp("1970-01-01")).dt.days.to_numpy()
        ist = t.column("istat").combine_chunks()
        if not pa.types.is_dictionary(ist.type):
            ist = ist.dictionary_encode()
        idx = ist.indices.to_numpy(zero_copy_only=False)
        v = t.column(colonna).to_numpy().astype("float64")
        if colonna in pioggia.COLONNE and C.PIOGGIA_MISURATA:         # valori riportati a quelli misurati (25/12/2026)
            codici = [str(x) for x in ist.dictionary.to_pylist()]
            mese = giorni.astype("datetime64[D]").astype("datetime64[M]").astype(int) % 12
            p = t.column("pioggia_mm").to_numpy().astype("float64") * pioggia.tabella(codici)[idx, mese]
            if colonna == "pioggia_mm":
                v = p
            else:
                con = np.array([pioggia._corretto(k) for k in codici])[idx]
                v = np.where(con, pioggia.P.neve(p, t.column("t_media").to_numpy().astype("float64")), v)
        ok = (giorni >= g0) & (giorni <= g1) & np.isfinite(v)
        if not ok.any():
            continue
        yield [str(x) for x in ist.dictionary.to_pylist()], idx[ok], giorni[ok], v[ok]


def _giorno_anno(d: pd.Series | pd.DatetimeIndex) -> np.ndarray:
    """1–366 come in un anno bisestile (il 29/2 ha il suo posto e il 1/3 è sempre 61)."""
    d = pd.DatetimeIndex(d)
    doy = d.dayofyear.to_numpy()
    return doy + ((~d.is_leap_year) & (d.month > 2)).astype(int)


@lru_cache(maxsize=4)
def _clima(colonna: str, mtime: float) -> tuple[list[str], np.ndarray]:
    """Clima medio dello storico: per comune e giorno dell'anno (1–366), media degli ultimi ANNI_CLIMA anni, poi media
    mobile circolare di 7 giorni. Matrice [comuni × 367] (colonna 0 vuota)."""
    _, ultimo = estremi_storico()
    if ultimo is None:
        return [], np.zeros((0, 367), dtype="float32")
    dal = dt.date(ultimo.year - ANNI_CLIMA, ultimo.month, min(ultimo.day, 28)) + dt.timedelta(days=1)
    acc: dict[str, list[np.ndarray]] = {}       # codice → [somme, conteggi] per giorno dell'anno (un comune può stare
    for nomi, idx, giorni, v in _blocchi(colonna, dal, ultimo):   # in più row group nei file non «a blocchi»)
        ga = _giorno_anno(pd.to_datetime(giorni, unit="D"))
        k = idx * 367 + ga
        s_ = np.bincount(k, weights=v, minlength=len(nomi) * 367).reshape(len(nomi), 367)
        n_ = np.bincount(k, minlength=len(nomi) * 367).reshape(len(nomi), 367)
        for i in np.flatnonzero(n_.sum(axis=1) > 0):
            if nomi[i] in acc:
                acc[nomi[i]][0] += s_[i]
                acc[nomi[i]][1] += n_[i]
            else:
                acc[nomi[i]] = [s_[i].copy(), n_[i].astype("float64")]
    if not acc:
        return [], np.zeros((0, 367), dtype="float32")
    codici = sorted(acc)
    S = np.vstack([acc[c][0] for c in codici])
    N = np.vstack([acc[c][1] for c in codici])
    with np.errstate(invalid="ignore", divide="ignore"):
        a = np.where(N > 0, S / np.maximum(N, 1), np.nan)[:, 1:]
    # media mobile circolare su 7 giorni, ignorando i vuoti
    ok = np.isfinite(a)
    v = np.where(ok, a, 0.0)
    somma = np.zeros_like(v)
    n = np.zeros_like(v)
    for k in range(-3, 4):
        somma += np.roll(v, k, axis=1)
        n += np.roll(ok, k, axis=1)
    out = np.full((a.shape[0], 367), np.nan, dtype="float32")
    with np.errstate(invalid="ignore", divide="ignore"):
        out[:, 1:] = np.where(n > 0, somma / np.maximum(n, 1), np.nan)
    return codici, out


@lru_cache(maxsize=2)
def _previsioni_giornaliere(mtime: float) -> pd.DataFrame:
    """Previsione del sito in giorni (stesse regole del giornaliero: almeno 20 ore): istat, data, colonne."""
    p = _p_prev()
    if not p.exists():
        return pd.DataFrame(columns=["istat", "data"])
    from meteo_storico.aggrega import giornaliero
    df = pd.read_parquet(p)
    if df.empty or "istat" not in df:
        return pd.DataFrame(columns=["istat", "data"])
    parti = []
    for istat, g in df.groupby("istat"):
        try:
            d = giornaliero(g.drop(columns=[c for c in ("istat", "peso_icon2i") if c in g]).reset_index(drop=True))
        except Exception:
            continue
        d.insert(0, "istat", str(istat))
        parti.append(d)
    if not parti:
        return pd.DataFrame(columns=["istat", "data"])
    out = pd.concat(parti, ignore_index=True)
    out["data"] = pd.to_datetime(out["data"])
    return out


# ---------------------------------------------------------------------------------------------- calcolo
_semaforo = threading.Semaphore(1)
_risultati: "OrderedDict[tuple, dict]" = OrderedDict()
_blocco = threading.Lock()


def _controlla(variabile: str, calcolo: str, tipo: str, da: int, a: int) -> tuple[Grandezza, int, int]:
    g = PER_ID.get(variabile)
    if g is None:
        raise HTTPException(422, "grandezza sconosciuta")
    if calcolo not in calcoli_di(g):
        raise HTTPException(422, "calcolo non disponibile per questa grandezza")
    if tipo not in TIPI:
        raise HTTPException(422, "periodo: settimana, mese o anno")
    primo, _ = estremi_storico()
    if primo is None:
        raise HTTPException(503, "archivio meteo non disponibile sul server")
    mx = massimo_indietro(tipo, primo, oggi())
    da, a = sorted((max(0, int(da)), max(0, int(a))))
    if da > mx:
        raise HTTPException(422, f"al più {mx} periodi indietro")
    a = min(a, mx)
    if a - da + 1 > MAX_VISTE:
        raise HTTPException(422, f"al più {MAX_VISTE} periodi per volta")
    return g, da, a


def valori(variabile: str, calcolo: str, tipo: str, da: int, a: int) -> dict:
    g, da, a = _controlla(variabile, calcolo, tipo, da, a)
    chiave = (g.id, calcolo, tipo, da, a, oggi(), _mt(storici._p_giornaliero()), _mt(_p_prev()), punti()[1])
    with _blocco:
        if chiave in _risultati:
            _risultati.move_to_end(chiave)
            return _risultati[chiave]
    with _semaforo:
        with _blocco:
            if chiave in _risultati:
                return _risultati[chiave]
        r = _calcola(g, calcolo, tipo, da, a)
    with _blocco:
        _risultati[chiave] = r
        while len(_risultati) > MAX_RISULTATI:
            _risultati.popitem(last=False)
    return r


def _futuro(g: Grandezza, date: pd.DatetimeIndex, pos: dict, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Giorni dopo lo storico: previsione del sito dove c'è, altrimenti clima medio. Matrice [punti × giorni] e
    maschera dei valori presi dalla previsione."""
    mat = np.full((n, len(date)), np.nan)
    da_prev = np.zeros((n, len(date)), dtype=bool)
    prev = _previsioni_giornaliere(_mt(_p_prev()))
    if not prev.empty and g.id in prev:
        p = prev[(prev.data >= date[0]) & (prev.data <= date[-1])]
        if not p.empty:
            i = p.istat.map(pos)
            j = ((p.data - date[0]).dt.days).to_numpy()
            ok = i.notna().to_numpy() & np.isfinite(p[g.id].to_numpy(dtype="float64"))
            ii, jj = i.to_numpy()[ok].astype(int), j[ok]
            mat[ii, jj] = p[g.id].to_numpy(dtype="float64")[ok]
            da_prev[ii, jj] = True
    cod_clima, cl = _clima(g.id, _mt(storici._p_giornaliero()))
    if len(cod_clima):
        righe = np.array([pos.get(c, -1) for c in cod_clima])
        ok = righe >= 0
        valori_cl = np.full((n, len(date)), np.nan)
        valori_cl[righe[ok]] = cl[ok][:, _giorno_anno(date)]
        mat = np.where(np.isfinite(mat), mat, valori_cl)
    return mat, da_prev


def _calcola(g: Grandezza, calcolo: str, tipo: str, da: int, a: int) -> dict:
    cm, firma = punti()
    codici = list(cm.istat)
    pos = {c: i for i, c in enumerate(codici)}
    n = len(codici)
    o = oggi()
    viste = [periodo(tipo, k, o) for k in range(a, da - 1, -1)]          # in ordine di tempo
    F = len(viste)
    d0, d1 = viste[0][0], viste[-1][1]
    giorno = np.full((d1 - d0).days + 1, -1, dtype=np.int32)          # giorno → vista
    for f, (x, y, _) in enumerate(viste):
        giorno[(x - d0).days:(y - d0).days + 1] = f
    g0 = (d0 - dt.date(1970, 1, 1)).days
    NF = n * F
    conta = np.zeros(NF)
    somma = np.zeros(NF)
    minimo = np.full(NF, np.inf)
    massimo = np.full(NF, -np.inf)
    perc = np.full(NF, np.nan)
    q = {"p95": 0.95, "p99": 0.99}.get(calcolo)

    def accumula(r: np.ndarray, f: np.ndarray, v: np.ndarray) -> None:
        if not len(v):
            return
        k = r.astype(np.int64) * F + f
        conta[:] += np.bincount(k, minlength=NF)
        somma[:] += np.bincount(k, weights=v, minlength=NF)
        np.minimum.at(minimo, k, v)
        np.maximum.at(massimo, k, v)
        if q is not None:
            # un solo ordinamento su chiave e valore insieme (più veloce di lexsort): chiave × ampiezza + valore
            vmin = float(v.min())
            amp = float(v.max()) - vmin + 1.0
            ordine = np.argsort(k * amp + (v - vmin), kind="quicksort")
            ks, vs = k[ordine], v[ordine]
            u, inizio, quanti = np.unique(ks, return_index=True, return_counts=True)
            p_ = inizio + q * (quanti - 1)
            lo = np.floor(p_).astype(np.int64)
            hi = np.minimum(lo + 1, inizio + quanti - 1)
            perc[u] = vs[lo] + (vs[hi] - vs[lo]) * (p_ - lo)

    # giorni dopo lo storico (previsione o clima medio): aggiunti ai valori misurati dello stesso punto, così i percentili
    # vedono tutti i giorni del periodo
    _, ultimo = estremi_storico()
    inizio_fut = max(d0, ultimo + dt.timedelta(days=1)) if ultimo else d0
    fut = None
    if inizio_fut <= d1:
        date_fut = pd.date_range(inizio_fut, d1, freq="D")
        mat, da_prev = _futuro(g, date_fut, pos, n)
        f_fut = giorno[np.array([(d.date() - d0).days for d in date_fut])]
        fut = (mat, f_fut)
    fatti = np.zeros(n, dtype=bool)

    def con_futuro(righe: np.ndarray):
        if fut is None:
            return np.empty(0, np.int64), np.empty(0, np.int64), np.empty(0)
        mat, f_fut = fut
        rr = righe[~fatti[righe]]
        fatti[rr] = True
        blocco = mat[rr]
        ok = np.isfinite(blocco)
        ii, jj = np.nonzero(ok)
        return rr[ii], f_fut[jj], blocco[ok]

    if ultimo is not None and d0 <= ultimo:
        for nomi, idx, giorni, v in _blocchi(g.id, d0, min(d1, ultimo)):
            mappa = np.array([pos.get(c, -1) for c in nomi])
            r = mappa[idx]
            f = giorno[giorni - g0]
            ok = (r >= 0) & (f >= 0)
            r, f, v = r[ok], f[ok], v[ok]
            rf, ff, vf = con_futuro(np.unique(r))
            accumula(np.concatenate([r, rf]), np.concatenate([f, ff]).astype(np.int64), np.concatenate([v, vf]))
    if fut is not None:
        rf, ff, vf = con_futuro(np.arange(n))
        accumula(rf, ff.astype(np.int64), vf)

    # una vista per periodo
    with np.errstate(invalid="ignore", divide="ignore"):
        media = somma / conta
    if calcolo == "media":
        v = media
    elif calcolo == "massimo":
        v = massimo
    elif calcolo == "minimo":
        v = minimo
    elif calcolo == "totale":
        v = media * np.tile([(y - x).days + 1 for x, y, _ in viste], n)
    else:
        v = perc
    giorni_vista = np.tile([(y - x).days + 1 for x, y, _ in viste], n)
    v = np.where((conta >= COPERTURA_MIN * giorni_vista) & np.isfinite(v), np.round(v, g.dec), np.nan).reshape(n, F)
    uscita = []
    for f, (x, y, et) in enumerate(viste):
        col = v[:, f]
        ok = col[np.isfinite(col)]
        mis = max(0, (min(y, ultimo) - x).days + 1) if ultimo and x <= ultimo else 0
        prev_g = clima_g = 0
        if fut is not None:
            sel = fut[1] == f
            if sel.any():
                dp = da_prev[:, sel] if n else np.zeros((0, int(sel.sum())), bool)
                prev_g = int(dp.any(axis=0).sum())
                clima_g = int((~dp.all(axis=0)).sum()) if n else int(sel.sum())
        uscita.append({"etichetta": et, "dal": x.isoformat(), "al": y.isoformat(), "giorni": (y - x).days + 1,
                       "giorni_misurati": mis, "giorni_previsti": prev_g, "giorni_clima": clima_g,
                       "con_valore": int(ok.size),
                       "min": float(ok.min()) if ok.size else None, "max": float(ok.max()) if ok.size else None,
                       "valori": [None if not np.isfinite(t) else float(t) for t in col]})
    tutti = v[np.isfinite(v)]
    return {
        "variabile": g.id, "nome": g.nome, "calcolo": calcolo, "nome_calcolo": CALCOLI[calcolo],
        "unita": unita_calcolo(g, calcolo), "decimali": g.dec, "periodo": tipo, "da": da, "a": a,
        "firma": firma, "punti": n, "viste": uscita,
        "min": float(tutti.min()) if tutti.size else None, "max": float(tutti.max()) if tutti.size else None,
        "ultimo_storico": ultimo.isoformat() if ultimo else None,
        "fonte": FONTE, "licenza": "CC BY 4.0",
    }


# ---------------------------------------------------------------------------------------------- rotte
router = APIRouter(prefix="/api/atlante", tags=["atlante meteo dettagliato"])


def _risposta(dati, max_age: int) -> JSONResponse:
    return JSONResponse(dati, headers={"Cache-Control": f"public, max-age={max_age}"})


@router.get("/catalogo")
def rotta_catalogo(request: Request):
    P.limita(request, "atlante")
    return _risposta(catalogo(), 600)


@router.get("/punti")
def rotta_punti(request: Request):
    P.limita(request, "atlante")
    cm, firma = punti()
    righe = [[r.istat, r.nome, str(getattr(r, "provincia", "") or ""), round(float(r.lat), 5), round(float(r.lon), 5)]
             for r in cm.itertuples()]
    return _risposta({"firma": firma, "colonne": ["istat", "nome", "provincia", "lat", "lon"], "punti": righe}, 3600)


@router.get("/valori")
async def rotta_valori(request: Request, variabile: str = Query(...), calcolo: str = Query("media"),
                       periodo: str = Query("mese"), da: int = Query(1, ge=0), a: int = Query(1, ge=0)):
    P.limita(request, "atlante")
    r = await run_in_threadpool(valori, variabile, calcolo, periodo, da, a)
    return _risposta(r, 1800)
