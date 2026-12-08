"""Dati meteo sul server: previsioni (ICON-2I + IFS) e aggiornamento giornaliero dello storico.

Riferimento comune di "clima": ICON seamless. Lo storico ERA5 e le previsioni ICON-2I / IFS sono
riportati a questo riferimento con i parametri stimati nella fase 3 (parametri_correzione.parquet),
così il modello vede passato e futuro con le stesse caratteristiche.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from meteo_storico import VARIABILI, aggrega
from meteo_storico.aggrega import giornaliero
from meteo_storico.correzione import applica
from meteo_storico.limiti import Limitatore
from meteo_storico.scarica import FONTI, client, richiesta

from . import config as C

log = logging.getLogger(__name__)
_blocco = threading.Lock()
URL_PREVISIONI = "https://api.open-meteo.com/v1/forecast"


# ---------------------------------------------------------------------------------------------- utilità
def _salva(df: pd.DataFrame, p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    df.to_parquet(tmp, index=False, compression="zstd")
    tmp.replace(p)


def comuni(aggiornati: bool = False) -> pd.DataFrame:
    """Comuni serviti dal sito (REGIONI, vuoto = tutta Italia; SOLO_COMUNI per le prove). Con `aggiornati=True` solo
    quelli di cui il worker aggiorna ogni giorno previsioni e storico (REGIONI_AGGIORNATE, vuoto = tutti i serviti):
    gli altri restano consultabili con l'archivio com'è (04/11/2026)."""
    df = pd.read_parquet(C.DATI / "comuni.parquet")
    if C.SOLO_COMUNI:
        return df[df.istat.isin(C.SOLO_COMUNI)]
    if C.REGIONI:
        df = df[df.regione_cod.isin(C.REGIONI)]
    if aggiornati and C.REGIONI_AGGIORNATE:
        df = df[df.regione_cod.isin(C.REGIONI_AGGIORNATE)]
    return df


def comuni_storico() -> pd.DataFrame:
    """Comuni dello storico di ogni giorno: quelli aggiornati più (14/11/2026, STORICO_CAPOLUOGHI_ITALIA) i capoluoghi di
    provincia di tutte le regioni, circa 110 punti in più, per gli indicatori regionali della newsletter mensile."""
    cm = comuni(aggiornati=True)
    if not C.STORICO_CAPOLUOGHI_ITALIA or C.SOLO_COMUNI:
        return cm
    tutti = pd.read_parquet(C.DATI / "comuni.parquet")
    if "capoluogo" not in tutti:
        return cm
    from .notiziario import CO_CAPOLUOGHI
    cap = tutti[tutti.capoluogo.fillna(False).astype(bool) | tutti.istat.astype(str).isin(CO_CAPOLUOGHI)]
    return pd.concat([cm, cap[~cap.istat.isin(cm.istat)]], ignore_index=True)


@lru_cache(maxsize=1)
def _parametri(mtime: float) -> pd.DataFrame:
    p = C.DATI / "parametri_correzione.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


def parametri(istat: str, sorgente: str) -> pd.DataFrame | None:
    p = C.DATI / "parametri_correzione.parquet"
    if not p.exists():
        return None
    par = _parametri(p.stat().st_mtime)
    sel = par[(par.istat == istat) & (par.sorgente == sorgente)]
    return sel if len(sel) else None


def _url(fonte_storica: str | None) -> str:
    if C.OPEN_METEO_LOCALE:
        return C.OPEN_METEO_LOCALE.rstrip("/") + (FONTI[fonte_storica]["percorso_locale"] if fonte_storica else "/v1/forecast")
    return FONTI[fonte_storica]["url"] if fonte_storica else URL_PREVISIONI


def _lim() -> Limitatore:
    return Limitatore(C.DATI / "stato_api.json", illimitato=bool(C.OPEN_METEO_LOCALE))


def _a_blocchi(df: pd.DataFrame, n: int = 50):
    for i in range(0, len(df), n):
        yield df.iloc[i:i + n]


# ---------------------------------------------------------------------------------------------- previsioni
def miscela(breve: pd.DataFrame | None, lungo: pd.DataFrame | None, emissione: pd.Timestamp) -> pd.DataFrame:
    """ICON-2I fino a 48 h, transizione lineare 48→72 h, poi IFS. Colonne: time, variabili, peso_icon2i."""
    tempi = [pd.DatetimeIndex(d.time) for d in (breve, lungo) if d is not None and len(d)]
    if not tempi:
        return pd.DataFrame(columns=["time", *VARIABILI, "peso_icon2i"])
    idx = tempi[0]
    for t in tempi[1:]:
        idx = idx.union(t)
    b = breve.set_index("time").reindex(idx) if breve is not None and len(breve) else None
    l = lungo.set_index("time").reindex(idx) if lungo is not None and len(lungo) else None
    ore = (idx - emissione) / pd.Timedelta(hours=1)
    w = np.clip((C.MISCELA_A_H - ore) / (C.MISCELA_A_H - C.MISCELA_DA_H), 0, 1).to_numpy(dtype="float64")
    out = pd.DataFrame(index=idx)
    pesi = np.zeros(len(idx))
    for v in VARIABILI:
        xb = b[v].to_numpy(dtype="float64") if b is not None else np.full(len(idx), np.nan)
        xl = l[v].to_numpy(dtype="float64") if l is not None else np.full(len(idx), np.nan)
        wb = np.where(np.isnan(xb), 0.0, np.where(np.isnan(xl), 1.0, w))
        out[v] = (np.nan_to_num(xb) * wb + np.nan_to_num(xl) * (1 - wb)).astype("float32")
        out.loc[np.isnan(xb) & np.isnan(xl), v] = np.nan
        if v == "temperature_2m":
            pesi = wb
    out["peso_icon2i"] = pesi.astype("float32")
    out.index.name = "time"
    return out.reset_index()


def aggiorna_previsioni() -> Path:
    cm = comuni(aggiornati=True)
    http, lim = client(), _lim()
    emissione = pd.Timestamp.now(tz="UTC").floor("D")
    parti = []
    for blocco in _a_blocchi(cm):
        brevi = richiesta(http, lim, _url(None), blocco, C.MODELLO_BREVE, forecast_days=4)
        lunghi = richiesta(http, lim, _url(None), blocco, C.MODELLO_LUNGO, forecast_days=C.GIORNI_PREVISIONE)
        for r, b, l in zip(blocco.itertuples(), brevi, lunghi):
            pb, pl = parametri(r.istat, "icon2i"), parametri(r.istat, "ifs")
            if pb is not None and len(b):
                b = applica(b, pb)
            if pl is not None and len(l):
                l = applica(l, pl)
            m = miscela(b, l, emissione)
            m.insert(0, "istat", r.istat)
            parti.append(m)
    df = pd.concat(parti, ignore_index=True)
    p = C.DATI / "previsioni" / "ultima.parquet"
    with _blocco:
        _salva(df, p)
        (p.with_suffix(".json")).write_text(json.dumps({
            "emissione": emissione.isoformat(), "aggiornato": pd.Timestamp.now(tz="UTC").isoformat(),
            "comuni": int(df.istat.nunique()), "fino_a": df.time.max().isoformat(),
            "modelli": {"0-48h": C.MODELLO_BREVE, "48-72h": "miscela lineare", "72h+": C.MODELLO_LUNGO}}))
    log.info("Previsioni aggiornate: %d comuni, fino a %s", df.istat.nunique(), df.time.max())
    return p


@lru_cache(maxsize=2)
def _previsioni(mtime: float) -> pd.DataFrame:
    return pd.read_parquet(C.DATI / "previsioni" / "ultima.parquet")


def previsioni(istat: str) -> pd.DataFrame:
    p = C.DATI / "previsioni" / "ultima.parquet"
    if not p.exists():
        return pd.DataFrame(columns=["time", *VARIABILI, "peso_icon2i"])
    d = _previsioni(p.stat().st_mtime)
    return d[d.istat == istat].drop(columns="istat").reset_index(drop=True)


# ---------------------------------------------------------------------------------------------- storico
def aggiorna_storico(giorni: int = 15) -> None:
    """Aggiunge gli ultimi giorni: ICON storico (orario) ed ERA5 corretto (giornaliero)."""
    cm = comuni_storico()
    http, lim = client(), _lim()
    oggi = dt.datetime.now(dt.timezone.utc).date()
    # ICON seamless storico → orario/<istat>.parquet
    ini, fin = oggi - dt.timedelta(days=5), oggi - dt.timedelta(days=1)
    for blocco in _a_blocchi(cm):
        for r, df in zip(blocco.itertuples(), richiesta(http, lim, _url("icon"), blocco, "icon_seamless",
                                                          inizio=ini, fine=fin)):
            p = C.DATI / "orario" / f"{r.istat}.parquet"
            vecchio = pd.read_parquet(p) if p.exists() else None
            nuovo = pd.concat([vecchio, df]) if vecchio is not None else df
            _salva(nuovo.drop_duplicates("time", keep="last").sort_values("time"), p)
    # ERA5 → correzione → giornaliero.parquet
    ini, fin = oggi - dt.timedelta(days=giorni), oggi - dt.timedelta(days=FONTI["era5"]["ritardo_giorni"])
    nuovi = []
    for blocco in _a_blocchi(cm):
        for r, df in zip(blocco.itertuples(), richiesta(http, lim, _url("era5"), blocco, "era5_seamless",
                                                          inizio=ini, fine=fin)):
            par = parametri(r.istat, "era5")
            g = giornaliero(applica(df, par) if par is not None else df)
            g.insert(0, "istat", r.istat)
            nuovi.append(g)
    if nuovi:
        aggiorna_giornaliero(C.DATI / "giornaliero.parquet", pd.concat(nuovi, ignore_index=True))
    log.info("Storico aggiornato: %d comuni (%s)", len(cm), lim.riepilogo())


def _a_data(x) -> dt.date | None:
    if x is None:
        return None
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    try:
        t = pd.Timestamp(x)
        return None if pd.isna(t) else t.date()
    except Exception:
        return None


@lru_cache(maxsize=2)
def _ultimi_giorni(p: str, mtime: float) -> dict:
    import pyarrow.parquet as pq
    f = pq.ParquetFile(p)
    out: dict[str, dt.date] = {}
    for rg in range(f.metadata.num_row_groups):
        t = f.read_row_group(rg, columns=["istat", "data"])
        g = t.group_by("istat").aggregate([("data", "max")])
        for k, d in zip(g.column("istat").to_pylist(), g.column("data_max").to_pylist()):
            d = _a_data(d)
            k = str(k)
            if d is not None and (k not in out or d > out[k]):
                out[k] = d
    return out


def ultimi_giorni() -> dict:
    """(08/12/2026) Per ogni comune l'ultimo giorno del giornaliero (un row group alla volta; tenuto finché il file non
    cambia). Vuoto se l'archivio non c'è."""
    p = C.DATI / "giornaliero.parquet"
    if not p.exists():
        return {}
    return _ultimi_giorni(str(p), p.stat().st_mtime)


def aggiorna_storico_s3(giorni_max: int | None = None, fs=None, per_gruppo: int = 400) -> dict:
    """(08/12/2026, Atlante meteo dettagliato) Storico giornaliero dei comuni serviti che l'API non aggiorna ogni giorno
    (fuori da REGIONI_AGGIORNATE e dai capoluoghi): ERA5-Seamless letto dai file .om di Open-Meteo su S3 (stesse serie e
    regole dell'API, meteo_storico.s3), stessa correzione per comune dell'archivio (parametri «era5»), stessi giorni
    (aggrega.giornaliero), dal giorno dopo l'ultimo presente fino all'ultimo giorno intero di ERA5 su S3 (~5 giorni fa),
    al più `giorni_max` giorni indietro. Celle dei comuni da CARTELLA_PSICRO/celle.parquet (le stesse dell'archivio
    psicrometrico) o calcolate e tenute in DATI/s3/celle_s3.parquet."""
    from meteo_storico import s3
    giorni_max = giorni_max or C.STORICO_S3_GIORNI_MAX
    tutti = comuni()
    resto = tutti[~tutti.istat.isin(set(comuni_storico().istat))]
    if resto.empty:
        return {"saltato": "tutti i comuni sono aggiornati dall'API"}
    fs = fs or s3.FSBlocchi()
    fine = s3.fine_dati(fs, "era5")
    fine_t = s3.EPOCA + dt.timedelta(hours=int(fine))
    al = (fine_t - dt.timedelta(hours=22)).date()           # ultimo giorno italiano con le ore fino alle 23 locali
    ultimi = ultimi_giorni()
    resto = resto.assign(dopo=resto.istat.map(lambda k: ultimi.get(str(k))))
    resto = resto[resto.dopo.isna() | (resto.dopo.map(lambda d: d is not None and d < al))]
    if resto.empty:
        return {"comuni": 0, "al": al.isoformat(), "nota": "già aggiornati"}
    minimo = al - dt.timedelta(days=giorni_max - 1)
    dal = max(minimo, min((d + dt.timedelta(days=1) for d in resto.dopo if d is not None), default=minimo))
    # ore UTC che coprono i giorni italiani [dal, al]
    h0 = s3._ora(dt.datetime.combine(dal, dt.time()) - dt.timedelta(hours=2))
    h1 = min(int(fine) + 1, s3._ora(dt.datetime.combine(al, dt.time(23))) + 1)
    pc = C.CARTELLA_PSICRO / "celle.parquet"
    col = ["istat", "lat", "lon", "quota", "era5_land_i", "era5_land_j", "era5_land_h", "era5_i", "era5_j", "era5_h"]
    c = pd.read_parquet(pc) if pc.exists() else None
    if c is None or not set(col) <= set(c.columns) or not resto.istat.isin(c.istat).all():
        c = s3.celle(fs, resto[["istat", "lat", "lon"]], C.DATI / "s3")
    c = c[c.istat.isin(resto.istat)][col].sort_values(["lat", "lon"]).reset_index(drop=True)
    dopo = dict(zip(resto.istat, resto.dopo))
    pp = C.DATI / "parametri_correzione.parquet"
    par = _parametri(pp.stat().st_mtime) if pp.exists() else pd.DataFrame()
    par = {k: g for k, g in par[par.sorgente == "era5"].groupby("istat")} if len(par) else {}
    tempi = pd.date_range(s3.EPOCA + dt.timedelta(hours=h0), periods=h1 - h0, freq="h", tz="UTC")
    nuovi = []
    for k in range(0, len(c), per_gruppo):
        gr = c.iloc[k:k + per_gruppo].reset_index(drop=True)
        dati = s3.era5(fs, gr, h0, h1)
        for i, r in enumerate(gr.itertuples()):
            df = pd.DataFrame({"time": tempi, **{v: dati[v][i].astype("float64") for v in VARIABILI}})
            p = par.get(r.istat)
            g = giornaliero(applica(df, p) if p is not None else df)
            ultimo = dopo.get(r.istat)
            g = g[(g.data >= dal) & (g.data <= al) & ((g.data > ultimo) if ultimo is not None and not pd.isna(ultimo) else True)]
            if len(g):
                g.insert(0, "istat", r.istat)
                nuovi.append(g)
        log.info("Storico da S3: %d/%d comuni", min(k + per_gruppo, len(c)), len(c))
    righe = aggiorna_giornaliero(C.DATI / "giornaliero.parquet", pd.concat(nuovi, ignore_index=True)) if nuovi else 0
    esito = {"comuni": int(len(c)), "dal": dal.isoformat(), "al": al.isoformat(), "righe": int(sum(len(x) for x in nuovi)),
             "scritte": int(righe)}
    log.info("Storico da S3: %s", esito)
    return esito


def aggiorna_giornaliero(p: Path, nuovi: pd.DataFrame) -> int:
    """Righe nuove (istat, data, variabili) nel giornaliero, un blocco di comuni alla volta (meteo_storico.aggrega):
    il file nazionale (~34 milioni di righe) non si carica mai tutto. Scrittura atomica: l'api legge il file vecchio
    finché il nuovo non è pronto."""
    with _blocco:
        n = aggrega.aggiorna_a_blocchi(p, nuovi)
    _giornaliero_comune.cache_clear()
    return n


@lru_cache(maxsize=4)
def _indice(p: str, mtime: float) -> tuple:
    """Estremi (primo e ultimo comune) di ogni row group del giornaliero: si legge solo il blocco del comune."""
    return tuple(aggrega.info_giornaliero(Path(p))["estremi"])


@lru_cache(maxsize=64)
def _giornaliero_comune(istat: str, mtime: float) -> pd.DataFrame:
    p = C.DATI / "giornaliero.parquet"
    d = aggrega.leggi_comune(p, istat, list(_indice(str(p), mtime)))
    return d.drop(columns="istat").sort_values("data").reset_index(drop=True)


def storico_giornaliero(istat: str) -> pd.DataFrame:
    """Giornaliero di un comune (senza la colonna istat). FileNotFoundError se l'archivio non c'è."""
    p = C.DATI / "giornaliero.parquet"
    return _giornaliero_comune(str(istat), p.stat().st_mtime).copy()


def storico_orario(istat: str) -> pd.DataFrame:
    p = C.DATI / "orario" / f"{istat}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame(columns=["time", *VARIABILI])
