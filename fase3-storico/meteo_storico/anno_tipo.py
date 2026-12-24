"""Anno tipo climatico orario generato dalle statistiche mensili (24/12/2026), per «Download anni tipo».

Stessa catena di calcolo descritta nel manuale teorico pubblico di Meteonorm 8.2 (parte II), riscritta da zero e con
**tutti i parametri stimati dai dati aperti del comune** (giornaliero ERA5 corretto verso ICON, fase 3): nessun dato,
nessuna tabella e nessun codice di Meteonorm. EuGEnio non è collegato a Meteotest.

  1. statistiche mensili del periodo scelto (statistiche);
  2. radiazione giornaliera: catena di Markov sull'indice di cielo sereno (Aguiar e altri 1988), matrici 10×10 stimate
     sui giorni veri del comune; il mese si rifà finché la media è entro l'1 %, poi si normalizza;
  3. radiazione oraria: profilo di cielo sereno (ESRA) più un processo AR(1) (Aguiar e Collares-Pereira 1992, nella forma
     di Meteonorm 8.2, eq. 7.6.8-7.6.11); media del giorno conservata;
  4. diffusa: BRL (Ridley e altri 2010) o Perez/DIRINT (1992, pvlib); piano inclinato: Perez, Hay-Davies, Reindl o isotropo;
  5. temperatura giornaliera: AR(1) legato al sereno, poi portata sulla distribuzione media dei giorni del mese; oraria:
     sale con la radiazione ricevuta dall'alba (Dumortier 2002), di notte scende fino alla minima del giorno dopo;
  6. umidità dal punto di rugiada all'alba; vento AR(1) su distribuzione di Weibull; nuvolosità da Kasten e Czeplak (1980);
  7. (25/12/2026) pioggia oraria: il totale di ogni giorno piovoso si divide nelle ore come in un giorno vero del comune con
     un totale simile (metodo dei frammenti); direzione del vento dalle frequenze di ERA5 per mese, ora e velocità, con la
     persistenza oraria vera (vento_direzione.npz, fatto da fase9-clima-storico/vento_direzione.py).

Tempi: ora solare del fuso UTC+1 tutto l'anno, 8.760 ore, ogni valore è la media dell'ora che FINISCE all'ora scritta.
Con lo stesso ingresso e lo stesso seme il risultato è sempre identico.
"""
from __future__ import annotations

import json
import math
import zlib
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

GIORNI = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
MESE = np.repeat(np.arange(12), GIORNI)                    # mese (0-11) di ognuno dei 365 giorni
INIZIO = np.r_[0, np.cumsum(GIORNI)]
ISC = 1366.0
ANNO_FILE = 2023                                            # anno non bisestile scritto nei file
SOTTO = 6                                                   # sottopassi per ora della geometria solare
Z10 = 1.2816                                                # 10° / 90° percentile della normale
PERIODI = {"5": 5, "10": 10, "tutto": 0}
ESTREMI_RAD = ("media", "mesi_p90", "mesi_p10", "anno_p90", "anno_p10")
ESTREMI_T = ("media", "mesi_freddi", "mesi_caldi", "anno_freddo", "anno_caldo", "inverno_freddo_estate_calda")
MODELLI = ("tipico", "sereno", "variabile")
DIFFUSA = ("brl", "perez")
INCLINATO = ("perez", "haydavies", "reindl", "isotropic")
SERENO = ("esra", "ineichen")
# profilo del vento secondo l'ambiente (ASHRAE Handbook - Fundamentals, cap. 24): esponente e strato limite
SITUAZIONI = {"aperto": (0.14, 270.0), "periferia": (0.22, 370.0), "citta": (0.33, 460.0), "mare_lago": (0.10, 210.0)}


class DatiInsufficienti(ValueError):
    pass


# -------------------------------------------------------------------------------------------------- scelte
@dataclass(frozen=True)
class Scelte:
    periodo: str = "10"                 # 5 | 10 | tutto (ultimi anni solari completi) | storico (1961-1990)
    scenario: str = ""                  # "" oppure ssp126 | ssp245 | ssp370 | ssp585
    decennio: int = 2050
    modello: str = "tipico"             # tipico | sereno | variabile (variazioni mensili)
    estremi_rad: str = "media"
    estremi_t: str = "media"
    ore_estreme: bool = False           # estremi orari dell'intero periodo invece di quelli medi annui
    seme: int = 1                       # 1-10
    diffusa: str = "brl"
    inclinato: str = "perez"
    cielo: str = "esra"
    situazione: str = "aperto"
    altitudine: float | None = None     # m; vuota = quota del punto meteo
    inclinazione: float = 0.0           # 0 orizzontale, 90 verticale
    azimut: float = 0.0                 # 0 Sud, 90 Ovest, -90 Est, 180 Nord (come Meteonorm e PVGIS)
    albedo: float | None = None         # None = automatico (neve)
    torbidita: tuple = ()               # 12 valori di Linke; vuota = stimata dai dati
    gh_mensile: tuple = ()              # 12 valori dell'utente, kWh/m² al mese
    t_mensile: tuple = ()               # 12 valori dell'utente, °C
    tempo: str = "legale"               # legale (UTC+1) | solare (tempo solare vero)


# -------------------------------------------------------------------------------------------------- sole
@dataclass
class Sole:
    """Geometria del sole: 365 × 24, media dell'ora (sottopassi di 10 minuti)."""
    lat: float
    lon: float
    tempo: str
    sin_h: np.ndarray                   # seno dell'altezza medio nell'ora (0 col sole sotto l'orizzonte)
    luce: np.ndarray                    # frazione dell'ora con il sole sopra l'orizzonte
    i0n: np.ndarray                     # radiazione extraterrestre normale, 365 × 1
    sub_h: np.ndarray                   # altezza (gradi) 365 × 24 × SOTTO
    sub_az: np.ndarray                  # azimut da nord in senso orario (gradi)

    @property
    def g0h(self) -> np.ndarray:
        return self.i0n * self.sin_h

    @property
    def h(self) -> np.ndarray:          # altezza rappresentativa dell'ora (gradi) nella parte con il sole
        return np.degrees(np.arcsin(np.clip(self.sin_h / np.maximum(self.luce, 1e-9), 0, 1)))


@lru_cache(maxsize=16)
def sole(lat: float, lon: float, tempo: str = "legale") -> Sole:
    n = np.arange(365)[:, None, None]
    ore = (np.arange(24)[None, :, None] + (np.arange(SOTTO)[None, None, :] + 0.5) / SOTTO)
    g = 2 * np.pi * n / 365                                                   # Spencer (1971)
    dec = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
           - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    eot = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g) - 0.014615 * np.cos(2 * g) - 0.04089 * np.sin(2 * g))
    ecc = (1.00011 + 0.034221 * np.cos(g) + 0.00128 * np.sin(g) + 0.000719 * np.cos(2 * g) + 0.000077 * np.sin(2 * g))
    ts = ore if tempo == "solare" else ore + (4 * (lon - 15.0) + eot) / 60
    w = np.radians(15 * (ts - 12)) + 0 * dec
    fi = math.radians(lat)
    sh = np.sin(fi) * np.sin(dec) + np.cos(fi) * np.cos(dec) * np.cos(w)
    az = np.degrees(np.arctan2(np.sin(w), np.cos(w) * np.sin(fi) - np.tan(dec) * np.cos(fi))) + 180
    su = sh > 0
    return Sole(lat, lon, tempo, np.where(su, sh, 0).mean(axis=2), su.mean(axis=2), (ISC * ecc)[:, :, 0],
                np.degrees(np.arcsin(np.clip(sh, -1, 1))), az % 360)


def sereno(s: Sole, tl: np.ndarray, quota: float, modello: str = "esra") -> tuple[np.ndarray, np.ndarray]:
    """(globale, diffusa) orizzontali a cielo sereno, W/m², 365 × 24. tl: torbidità di Linke dei 12 mesi (massa 2)."""
    TL = np.asarray(tl, float)[MESE][:, None]
    su = s.luce > 0
    sg = np.where(su, s.sin_h / np.maximum(s.luce, 1e-9), 0.1)
    sg = np.clip(sg, 1e-3, 1)
    g = np.degrees(np.arcsin(sg))
    if modello == "ineichen":                                                 # Ineichen e Perez (2002)
        am = 1 / (sg + 0.50572 * (g + 6.07995) ** -1.6364)
        f1, f2 = math.exp(-quota / 8000), math.exp(-quota / 1250)
        c1, c2 = 5.09e-5 * quota + 0.868, 3.92e-5 * quota + 0.0387
        G = c1 * s.i0n * sg * np.exp(-c2 * am * (f1 + f2 * (TL - 1)))
        B = (0.664 + 0.163 / f1) * s.i0n * np.exp(-0.09 * am * (TL - 1)) * sg
        D = np.clip(G - np.minimum(B, 0.95 * G), 0, None)
    else:                                                                     # ESRA (Rigollier e altri 2000)
        gr = g + np.degrees(0.061359 * (0.1594 + 1.123 * np.radians(g) + 0.065656 * np.radians(g) ** 2)
                            / (1 + 28.9344 * np.radians(g) + 277.3971 * np.radians(g) ** 2))
        m = math.exp(-quota / 8434.5) / (np.sin(np.radians(gr)) + 0.50572 * (gr + 6.07995) ** -1.6364)
        dr = np.where(m <= 20, 1 / (6.6296 + 1.7513 * m - 0.1202 * m ** 2 + 0.0065 * m ** 3 - 0.00013 * m ** 4),
                      1 / (10.4 + 0.718 * m))
        B = s.i0n * sg * np.exp(-0.8662 * TL * m * dr)
        trd = -1.5843e-2 + 3.0543e-2 * TL + 3.797e-4 * TL ** 2
        a0 = 2.6463e-1 - 6.1581e-2 * TL + 3.1408e-3 * TL ** 2
        a0 = np.where(a0 * trd < 2e-3, 2e-3 / trd, a0)
        a1 = 2.0402 + 1.8945e-2 * TL - 1.1161e-2 * TL ** 2
        a2 = -1.3025 + 3.9231e-2 * TL + 8.5079e-3 * TL ** 2
        D = np.clip(s.i0n * trd * (a0 + a1 * sg + a2 * sg ** 2), 0, None)
        G = B + D
    return G * s.luce, D * s.luce


# -------------------------------------------------------------------------------------------------- statistiche
@dataclass
class Statistiche:
    anni: tuple
    quota: float
    gh: np.ndarray                      # kWh/m² al giorno, media dei 12 mesi
    dh: np.ndarray                      # diffusa della fonte (solo confronto)
    gh_sd: np.ndarray                   # scarto tipo fra gli anni del mese
    gh_anno_sd: float                   # scarto tipo relativo del totale annuo
    t: np.ndarray
    t_sd: np.ndarray
    t_anno_sd: float
    t_ord: list                         # per mese: temperature giornaliere medie ordinate (statistiche d'ordine medie)
    t_max: np.ndarray                   # media delle massime giornaliere
    t_min: np.ndarray
    t_ass_max: np.ndarray               # estremo del mese, media degli anni
    t_ass_min: np.ndarray
    t_est_max: np.ndarray               # estremo del mese nell'intero periodo
    t_est_min: np.ndarray
    t_anno: tuple                       # (giorno più freddo, giorno più caldo) dell'anno, media degli anni
    dt: np.ndarray                      # 12 × 2 (coperto, sereno): differenza media da un giorno all'altro
    dt_sd: np.ndarray
    ur: np.ndarray
    vento: np.ndarray                   # m/s a 10 m
    pioggia: np.ndarray                 # mm al mese
    pioggia_gg: list                    # per mese: altezze dei giorni di pioggia (≥ 1 mm)
    giorni_pioggia: np.ndarray
    neve: np.ndarray                    # cm al mese
    tl: np.ndarray                      # torbidità di Linke stimata
    markov: list                        # per mese: matrice 10 × 10 delle probabilità di transizione
    kc: np.ndarray                      # indice di cielo sereno medio del mese
    vento_profilo: np.ndarray = field(default_factory=lambda: np.zeros((12, 24)))   # scarto relativo dalla media
    vento_k: np.ndarray = field(default_factory=lambda: np.full(12, 1.8))
    vento_ac: float = 0.90
    vento_da_ore: bool = False
    pioggia_ore: tuple | None = None    # giorni veri di pioggia dell'archivio orario: (mese, mm, quote delle 24 ore)
    direzione: tuple | None = None      # (ore 12 × 8 × 3 × 16, cambi orari 3 × 33)
    note: list = field(default_factory=list)


def anni_completi(g: pd.DataFrame) -> list[int]:
    a = pd.DatetimeIndex(pd.to_datetime(g["data"])).year
    ok = g[["t_media", "rad_globale_kwh_m2"]].notna().all(axis=1).to_numpy()
    n = pd.Series(ok).groupby(np.asarray(a)).sum()
    return [int(x) for x in n.index[n >= 355]]


def _torbidita(s: Sole, gd: np.ndarray, giorno: np.ndarray, mese: np.ndarray, quota: float, modello: str) -> np.ndarray:
    """Torbidità di ogni mese per cui il 95° percentile dei giorni veri (mese ± 1) è un giorno sereno."""
    out = np.zeros(12)
    griglia = np.arange(1.5, 8.01, 0.25)
    somme = np.stack([sereno(s, np.full(12, t), quota, modello)[0].sum(axis=1) / 1000 for t in griglia])
    for m in range(12):
        sel = np.isin(mese, [(m - 1) % 12, m, (m + 1) % 12])
        q = np.array([np.quantile(gd[sel] / x[giorno[sel]], 0.95) for x in somme])       # cresce con la torbidità
        out[m] = np.interp(1.0, q, griglia)
    return out


def _markov(kc: np.ndarray, mese: np.ndarray, consecutivi: np.ndarray) -> list:
    """Matrici di transizione dai giorni veri: mese ± 1, con un po' della distribuzione complessiva dove i casi sono pochi."""
    st = np.clip((kc * 10).astype(int), 0, 9)
    out = []
    for m in range(12):
        sel = np.isin(mese, [(m - 1) % 12, m, (m + 1) % 12])
        i = np.where(sel[1:] & consecutivi)[0]
        peso = np.where(mese[i + 1] == m, 2.0, 1.0)
        M = np.zeros((10, 10))
        np.add.at(M, (st[i], st[i + 1]), peso)
        marg = M.sum(axis=0) / max(M.sum(), 1)
        M += marg
        out.append(M / M.sum(axis=1, keepdims=True))
    return out


def statistiche(g: pd.DataFrame, lat: float, lon: float, quota: float, periodo: str = "10", cielo: str = "esra",
                orario: pd.DataFrame | None = None, anni: tuple | None = None) -> Statistiche:
    """g: giornaliero del comune (colonne di aggrega.giornaliero). orario: archivio orario (solo per il vento)."""
    tutti = anni_completi(g)
    if anni is None:
        n = PERIODI.get(periodo, 10)
        anni = tuple(tutti[-n:] if n else tutti)
    if len(anni) < 5:
        raise DatiInsufficienti("servono almeno 5 anni completi di dati giornalieri")
    d = g.assign(data=pd.to_datetime(g["data"])).sort_values("data")
    d = d[d.data.dt.year.isin(anni) & ~((d.data.dt.month == 2) & (d.data.dt.day == 29))]
    d = d[d.t_media.notna() & d.rad_globale_kwh_m2.notna()]
    mese, anno = d.data.dt.month.to_numpy() - 1, d.data.dt.year.to_numpy()
    giorno = INIZIO[mese] + d.data.dt.day.to_numpy() - 1
    v = {c: d[c].to_numpy(float) for c in ("t_media", "t_min", "t_max", "ur_media", "rad_globale_kwh_m2",
                                           "rad_diffusa_kwh_m2", "vento_medio_kmh", "pioggia_mm", "neve_cm")}
    T, G = v["t_media"], v["rad_globale_kwh_m2"]
    tab = pd.DataFrame({"m": mese, "a": anno, **v})
    pm = tab.groupby(["m", "a"])
    media = pm.mean()

    def per_mese(c):
        return media[c].groupby("m").mean().to_numpy()

    def sd(c):
        return media[c].groupby("m").std(ddof=1).to_numpy()

    s = sole(round(lat, 3), round(lon, 3))
    tl = _torbidita(s, G, giorno, mese, quota, cielo)
    gc = sereno(s, tl, quota, cielo)[0].sum(axis=1) / 1000
    kc = np.clip(G / gc[giorno], 0.03, 1.02)
    cons = np.diff(d.data.to_numpy()).astype("timedelta64[D]").astype(int) == 1
    dT, ser = np.diff(T), (kc[1:] > 0.5).astype(int)
    dt, dts = np.zeros((12, 2)), np.zeros((12, 2))
    for m in range(12):
        for c in (0, 1):
            x = dT[cons & (mese[1:] == m) & (ser == c)]
            x = x if len(x) >= 5 else dT[cons & (mese[1:] == m)]
            dt[m, c], dts[m, c] = x.mean(), x.std()
    q = np.arange(1, 32)
    t_ord, piog = [], []
    for m in range(12):
        n = GIORNI[m]
        x = np.stack([np.quantile(T[(mese == m) & (anno == a)], (q[:n] - 0.5) / n) for a in anni])
        t_ord.append(x.mean(axis=0))
        r = v["pioggia_mm"][mese == m]
        piog.append(np.sort(r[r >= 1]))
    ann = tab.groupby("a")
    gh_a = ann["rad_globale_kwh_m2"].sum()
    st = Statistiche(
        anni=tuple(int(a) for a in anni), quota=quota, gh=per_mese("rad_globale_kwh_m2"), dh=per_mese("rad_diffusa_kwh_m2"),
        gh_sd=sd("rad_globale_kwh_m2"), gh_anno_sd=float(gh_a.std(ddof=1) / gh_a.mean()), t=per_mese("t_media"),
        t_sd=sd("t_media"), t_anno_sd=float(ann["t_media"].mean().std(ddof=1)), t_ord=t_ord,
        t_max=per_mese("t_max"), t_min=per_mese("t_min"),
        t_ass_max=pm["t_max"].max().groupby("m").mean().to_numpy(), t_ass_min=pm["t_min"].min().groupby("m").mean().to_numpy(),
        t_est_max=tab.groupby("m")["t_max"].max().to_numpy(), t_est_min=tab.groupby("m")["t_min"].min().to_numpy(),
        t_anno=(float(ann["t_media"].min().mean()), float(ann["t_media"].max().mean())), dt=dt, dt_sd=dts,
        ur=per_mese("ur_media"), vento=per_mese("vento_medio_kmh") / 3.6,
        pioggia=np.nan_to_num(pm["pioggia_mm"].sum().groupby("m").mean().to_numpy()), pioggia_gg=piog,
        giorni_pioggia=tab.assign(w=tab.pioggia_mm >= 1).groupby(["m", "a"])["w"].sum().groupby("m").mean().to_numpy(),
        neve=np.nan_to_num(pm["neve_cm"].sum().groupby("m").mean().to_numpy()), tl=tl, markov=_markov(kc, mese, cons),
        kc=np.array([kc[mese == m].mean() for m in range(12)]))
    _vento_orario(st, orario)
    _pioggia_oraria(st, orario)
    st.direzione = rosa(lat, lon)
    return st


def _vento_orario(st: Statistiche, o: pd.DataFrame | None) -> None:
    """Ciclo del giorno, forma di Weibull e autocorrelazione del vento dall'archivio orario del comune (ICON), se c'è."""
    if o is not None and "wind_speed_10m" in o and o["wind_speed_10m"].notna().sum() > 8000:
        t = pd.DatetimeIndex(pd.to_datetime(o["time"], utc=True)) - pd.Timedelta(minutes=30) + pd.Timedelta(hours=1)
        x = o["wind_speed_10m"].to_numpy(float) / 3.6
        w = pd.DataFrame({"m": t.month - 1, "h": t.hour, "x": x}).dropna()
        p = w.groupby(["m", "h"]).x.mean().unstack()
        if p.shape == (12, 24):
            P = p.to_numpy()
            st.vento_profilo = P / P.mean(axis=1, keepdims=True) - 1
            c = w.groupby("m").x
            st.vento_k = np.clip((c.std() / c.mean()).to_numpy() ** -1.086, 1.1, 3.5)      # Justus (1978)
            ok = np.isfinite(x[1:]) & np.isfinite(x[:-1])
            st.vento_ac = float(np.clip(np.corrcoef(x[1:][ok], x[:-1][ok])[0, 1], 0.75, 0.99))
            st.vento_da_ore = True
            return
    st.vento_profilo = np.tile(0.25 * np.sin(2 * np.pi * (np.arange(24) + 0.5 - 9) / 24), (12, 1))
    st.note.append("Ciclo giornaliero e distribuzione del vento con valori generici: manca l'archivio orario del comune.")


def _pioggia_oraria(st: Statistiche, o: pd.DataFrame | None) -> None:
    """Come si distribuisce nelle 24 ore ogni giorno vero con almeno 1 mm (archivio orario del comune, ICON)."""
    if o is not None and "precipitation" in o:
        t = pd.DatetimeIndex(pd.to_datetime(o["time"], utc=True)) - pd.Timedelta(minutes=30) + pd.Timedelta(hours=1)
        d = pd.DataFrame({"d": t.normalize(), "h": t.hour, "p": o["precipitation"].to_numpy(float)}).dropna()
        g = d.pivot_table(index="d", columns="h", values="p", aggfunc="sum")
        if g.shape[1] == 24:
            g = g.dropna()
            x = np.where(g.to_numpy() < 0.05, 0, g.to_numpy())
            tot = x.sum(axis=1)
            ok = tot >= 1
            if ok.sum() >= 60:
                st.pioggia_ore = (pd.DatetimeIndex(g.index).month.to_numpy()[ok] - 1, tot[ok], x[ok] / tot[ok, None])
                return
    st.note.append("Ore di pioggia con una distribuzione generica: manca l'archivio orario del comune.")


@lru_cache(maxsize=1)
def _rose() -> dict:
    with np.load(Path(__file__).with_name("vento_direzione.npz")) as z:
        return {k: z[k] for k in z.files}


def rosa(lat: float, lon: float) -> tuple:
    """Frequenze della direzione nella cella ERA5 del punto (o nella più vicina con dati)."""
    z = _rose()
    c = z["celle"].astype(float)
    k = int(np.argmin((c[:, 0] * 0.25 - 90 - lat) ** 2 + ((c[:, 1] * 0.25 - 180 - lon) * math.cos(math.radians(lat))) ** 2))
    return z["ore"][k], z["passo"][k].astype(float)


# -------------------------------------------------------------------------------------------------- scenari
@lru_cache(maxsize=1)
def scenari() -> dict:
    return json.loads((Path(__file__).with_name("scenari_cmip6.json")).read_text(encoding="utf-8"))


def _sposta_t(st: Statistiche, dt: np.ndarray, d_freddo: float | None = None, d_caldo: float | None = None) -> Statistiche:
    """Temperature spostate di dt °C, mese per mese (anche distribuzioni ed estremi)."""
    dt = np.broadcast_to(np.asarray(dt, float), (12,))
    f, c = int(np.argmin(st.t)), int(np.argmax(st.t))
    return replace(st, t=st.t + dt, t_ord=[x + dt[m] for m, x in enumerate(st.t_ord)], t_max=st.t_max + dt, t_min=st.t_min + dt,
                   t_ass_max=st.t_ass_max + dt, t_ass_min=st.t_ass_min + dt, t_est_max=st.t_est_max + dt,
                   t_est_min=st.t_est_min + dt, t_anno=(st.t_anno[0] + dt[f], st.t_anno[1] + dt[c]))


def _scala_gh(st: Statistiche, f) -> Statistiche:
    return replace(st, gh=st.gh * f, dh=st.dh * f)


def prepara(st: Statistiche, c: Scelte, lat: float, storico: dict | None = None) -> tuple[Statistiche, list[str]]:
    """Applica alle statistiche le scelte dell'utente. storico: {'dt': 12, 'rg': 12} (1961-1990 meno periodo scelto)."""
    note = list(st.note)
    if c.torbidita:
        st = replace(st, tl=np.asarray(c.torbidita, float))
        note.append("Torbidità di Linke inserita dall'utente.")
    if c.periodo == "storico":
        if not storico:
            raise DatiInsufficienti("il clima 1961-1990 di questo comune non è disponibile")
        st = _scala_gh(_sposta_t(st, storico["dt"]), np.asarray(storico["rg"]))
        note.append("Periodo storico: statistiche recenti spostate della differenza fra il 1961-1990 e gli stessi anni recenti "
                    "nella serie ERA5 dal 1940 (temperatura e radiazione).")
    if c.scenario:
        v = scenari()["scenari"][c.scenario][str(c.decennio)]["MED" if lat < 45 else "WCE"]
        centro = np.mean(st.anni)                       # il riferimento degli scenari è il 2011-2030, centro 2020,5
        quota = np.clip((c.decennio + 0.5 - centro) / (c.decennio + 0.5 - 2020.5), 0.5, 1.5) if c.periodo != "storico" else 1.0
        st = replace(_sposta_t(st, np.asarray(v["dt"]) * quota), pioggia=st.pioggia * np.asarray(v["rp"]),
                     pioggia_gg=[x * r for x, r in zip(st.pioggia_gg, v["rp"])])
        note.append(f"Scenario {c.scenario.upper()} attorno al {c.decennio}: temperature e piogge cambiate con la mediana dei "
                    f"modelli CMIP6 per la regione IPCC {'Mediterraneo' if lat < 45 else 'Europa centro-occidentale'}; "
                    "radiazione, umidità relativa e vento restano quelli di oggi.")
    if c.altitudine is not None and abs(c.altitudine - st.quota) > 1:
        st = replace(_sposta_t(st, -0.0065 * (c.altitudine - st.quota)), quota=float(c.altitudine))
        note.append("Temperature riportate all'altitudine scelta con 6,5 °C ogni 1.000 m; la radiazione resta quella del punto meteo.")
    if c.gh_mensile:
        st = _scala_gh(st, np.asarray(c.gh_mensile, float) / GIORNI / st.gh)
        note.append("Radiazione globale mensile inserita dall'utente.")
    if c.t_mensile:
        st = _sposta_t(st, np.asarray(c.t_mensile, float) - st.t)
        note.append("Temperatura media mensile inserita dall'utente.")
    er, et = c.estremi_rad, c.estremi_t
    segno = -1 if er.endswith("p90") else 1
    if er.startswith("mesi"):
        st = _scala_gh(st, np.clip(1 + segno * Z10 * st.gh_sd / st.gh, 0.3, 1.6))
    elif er.startswith("anno"):
        st = _scala_gh(st, 1 + segno * Z10 * st.gh_anno_sd)
    if et in ("mesi_freddi", "mesi_caldi"):
        st = _sposta_t(st, (1 if et == "mesi_caldi" else -1) * Z10 * st.t_sd)
    elif et in ("anno_freddo", "anno_caldo"):
        st = _sposta_t(st, (1 if et == "anno_caldo" else -1) * Z10 * st.t_anno_sd)
    elif et == "inverno_freddo_estate_calda":
        est = np.isin(np.arange(12), range(3, 9))
        st = _sposta_t(st, np.where(est, 1, -1) * Z10 * st.t_sd)
    return st, note


# -------------------------------------------------------------------------------------------------- generazione
def _giorni_radiazione(st: Statistiche, gc: np.ndarray, rng) -> np.ndarray:
    """kWh/m² di ogni giorno: catena di Markov sull'indice di cielo sereno, media del mese conservata."""
    out, prima = np.zeros(365), None
    for m in range(12):
        idx = np.arange(INIZIO[m], INIZIO[m + 1])
        cum = np.c_[np.zeros(10), np.cumsum(st.markov[m], axis=1)]
        cum[:, -1] = 1
        lim, ob = 1.02 * gc[idx], st.gh[m] * GIORNI[m]
        ob = min(ob, 0.995 * lim.sum())
        migliore, scarto = None, np.inf
        for _ in range(400):
            k = st.kc[m] if prima is None else prima
            u, x = rng.random(len(idx)), np.empty(len(idx))
            for i in range(len(idx)):
                r = cum[min(int(k * 10), 9)]
                j = min(int(np.searchsorted(r, u[i], side="right")) - 1, 9)
                k = max((j + (u[i] - r[j]) / max(r[j + 1] - r[j], 1e-9)) / 10, 0.05)
                x[i] = k
            e = abs((x * gc[idx]).sum() / ob - 1)
            if e < scarto:
                migliore, scarto = x, e
            if e < 0.01:
                break
        y = migliore * gc[idx]
        for _ in range(30):                             # normalizzazione, senza superare il sereno
            y = np.minimum(y * ob / y.sum(), lim)
            if abs(y.sum() / ob - 1) < 1e-6:
                break
        out[idx], prima = y, float(np.clip(y[-1] / gc[idx[-1]], 0.03, 1))
    return out


def _ore_radiazione(gd: np.ndarray, gc: np.ndarray, s: Sole, rng) -> np.ndarray:
    """W/m² orari da ogni totale giornaliero: profilo di cielo sereno + AR(1) sull'indice di trasparenza."""
    out = np.zeros((365, 24))
    g0, basso = s.g0h, s.h < 10
    for d in range(365):
        su = np.where(g0[d] > 1)[0]
        ob = gd[d] * 1000
        if not len(su) or ob <= 0:
            continue
        kt = float(np.clip(ob / g0[d].sum(), 0.02, 0.9))
        prof = ob * gc[d, su] / gc[d, su].sum() / g0[d, su]
        fi = float(np.clip(0.148 + 2.356 * kt - 5.195 * kt ** 2 + 3.758 * kt ** 3, 0, 0.7))
        sig = 0.32 * math.exp(-50 * (kt - 0.4) ** 2) + 0.002
        r_sd, fi2 = sig * math.sqrt(1 - fi ** 2), min(2 * fi, 0.95)
        su_lim = np.minimum(1.1 * gc[d, su] / g0[d, su], np.where(basso[d, su], 0.8, 1.0))
        su_lim, giu = np.maximum(su_lim, prof * 1.001), 0.02
        migliore, scarto = None, np.inf
        for _ in range(25):
            r, y, a = rng.normal(0, r_sd, len(su)), np.empty(len(su)), 0.0
            for i in range(len(su)):
                a = fi2 * a + r[i]
                L = (su_lim[i] - prof[i]) if a > 0 else max(prof[i] - giu * prof[i], 1e-6)
                a = L * math.tanh(a / max(L, 1e-6))      # valori fuori dai limiti compressi, non tagliati
                y[i] = a
            x = (prof + y) * g0[d, su]
            e = abs(x.sum() / ob - 1)
            if e < scarto:
                migliore, scarto = x, e
            if e < 0.05:
                break
        x, tetto = migliore, su_lim * g0[d, su]
        for _ in range(30):
            x = np.minimum(x * ob / x.sum(), tetto)
            if abs(x.sum() / ob - 1) < 1e-6:
                break
        out[d, su] = x * ob / x.sum()
    return out


def diffusa_brl(gh: np.ndarray, s: Sole) -> np.ndarray:
    """Ridley, Boland e Lauret (2010): frazione diffusa logistica con cinque predittori."""
    g0 = s.g0h
    kt = np.where(g0 > 1, gh / np.maximum(g0, 1), 0)
    KT = (gh.sum(axis=1) / np.maximum(g0.sum(axis=1), 1))[:, None]
    piatto, su = kt.ravel(), (g0 > 1).ravel()
    pre, dopo = np.r_[0, piatto[:-1]], np.r_[piatto[1:], 0]
    sp, sd = np.r_[False, su[:-1]], np.r_[su[1:], False]
    psi = np.where(sp & sd, (pre + dopo) / 2, np.where(sp, pre, dopo)).reshape(kt.shape)
    ast = (np.arange(24) + 0.5)[None, :] + (0 if s.tempo == "solare" else (s.lon - 15) / 15)
    fr = 1 / (1 + np.exp(-5.38 + 6.63 * kt + 0.006 * ast - 0.007 * s.h + 1.75 * KT + 1.31 * psi))
    return np.where(g0 > 1, gh * fr, gh)


def diffusa_perez(gh: np.ndarray, s: Sole, quota: float, td: np.ndarray | None = None) -> np.ndarray:
    import pvlib
    t = pd.date_range(f"{ANNO_FILE}-01-01 00:30", periods=8760, freq="h", tz="Etc/GMT-1")
    z = pd.Series(90 - s.h.ravel(), t)
    dni = pvlib.irradiance.dirint(pd.Series(gh.ravel(), t), z, t, pressure=101325 * (1 - 2.25577e-5 * quota) ** 5.2559)
    b = np.nan_to_num(np.asarray(dni, float)).reshape(gh.shape) * s.sin_h
    return np.where(s.g0h > 1, np.clip(gh - b, 0.02 * gh, gh), gh)


def _giorni_temperatura(st: Statistiche, sereni: np.ndarray, rng) -> np.ndarray:
    """Temperatura media di ogni giorno: cammino AR(1), poi ordinata sulla distribuzione media dei giorni del mese."""
    x, t = np.zeros(365), st.t[11]
    z = rng.standard_normal(365)
    for d in range(365):
        m, c, c0 = MESE[d], int(sereni[d]), int(sereni[d - 1])
        t += (st.dt[m, c0] + st.dt[m, c]) / 2 + z[d] * (st.dt_sd[m, c0] + st.dt_sd[m, c]) / 2
        k = d - INIZIO[m]                                # richiamo verso la stagione: Meteonorm corregge a fine mese
        att = np.interp(d, INIZIO[:-1] + GIORNI / 2, st.t, period=365)
        t += 0.12 * (att - t)
        x[d] = t
        if k == GIORNI[m] - 1:
            t = float(np.clip(t, (st.t[m] + st.t[(m + 1) % 12]) / 2 - 4, (st.t[m] + st.t[(m + 1) % 12]) / 2 + 4))
    out, fr, ca = np.zeros(365), int(np.argmin(st.t)), int(np.argmax(st.t))
    for m in range(12):
        idx = np.arange(INIZIO[m], INIZIO[m + 1])
        o = np.sort(st.t_ord[m])
        if m == fr:
            o = np.r_[min(o[0], st.t_anno[0]), o[1:]]
        if m == ca:
            o = np.r_[o[:-1], max(o[-1], st.t_anno[1])]
        o = o + (st.t[m] - o.mean())
        out[idx[np.argsort(x[idx], kind="stable")]] = o
    return out


def _ore_temperatura(st: Statistiche, td: np.ndarray, gh: np.ndarray, s: Sole, c: Scelte) -> np.ndarray:
    gd = gh.sum(axis=1) / 1000
    dx = (st.t_max - st.t_min) / st.gh
    delta = np.clip(gd * dx[MESE], 0.8, None)
    tn, tx = td - delta / 2, td + delta / 2
    # estremi del mese: i valori più lontani dalla media si portano sull'estremo medio (o su quello dell'intero periodo)
    lo, hi = (st.t_est_min, st.t_est_max) if c.ore_estreme else (st.t_ass_min, st.t_ass_max)
    for m in range(12):
        i = np.arange(INIZIO[m], INIZIO[m + 1])
        for v, lim, verso in ((tn, lo[m], -1), (tx, hi[m], 1)):
            med, w = v[i].mean(), v[i] - v[i].mean()
            e = w.max() if verso > 0 else -w.min()
            f = np.clip(abs(lim - med) / max(e, 0.1), 0.5, 2.0)
            lato = w * verso > 0
            v[i] = np.where(lato, med + w * (1 + (f - 1) * np.abs(w) / max(e, 0.1)), v[i])
    if c.situazione == "citta":
        g0 = s.g0h.sum(axis=1) / 1000
        piu = np.where(gd / np.maximum(g0, 1e-6) > 0.4, 1.0, 0.0)              # isola di calore nelle notti serene
        tn, td = tn + piu, td + piu / 2
    tx = np.maximum(tx, tn + 0.5)
    ore = np.zeros((365, 24))
    alba = np.array([int(np.argmax(l > 0)) for l in s.luce])
    fine = np.array([23 - int(np.argmax(l[::-1] > 0)) for l in s.luce])
    for d in range(365):
        a, b = alba[d], fine[d]
        cum = np.cumsum(gh[d, a:b + 1])
        kx = cum / (ISC * np.cumsum(np.maximum(s.luce[d, a:b + 1], 0.2)))
        kx = np.maximum.accumulate(kx[::1]) if kx.argmax() < 3 else kx          # mattine molto irregolari
        im = int(np.argmax(kx))
        im = max(im, min(5, b - a))
        km = max(kx[im], 1e-6)
        pend = (tx[d] - tn[d]) / km
        T = np.empty(b - a + 1)
        T[:im + 1] = tn[d] + pend * np.minimum(kx[:im + 1], km)
        T[im:] = tx[d] - 1.7 * pend * np.maximum(km - kx[im:], 0)
        ore[d, a:b + 1] = np.maximum(T, min(tn[d], tn[(d + 1) % 365]))
    for d in range(365):                                                       # notte: dal tramonto all'alba dopo
        e = (d + 1) % 365
        n = (23 - fine[d]) + alba[e]
        if n <= 0:
            continue
        h = (np.arange(1, n + 1) + fine[d])                                    # 24 = prima ora del giorno dopo
        p = np.where(h < 24, 1.0, np.where(h < 24 + alba[e] * 2 / 3, 0.5, 0.33))
        q = np.cumsum(p) / (p.sum() + 0.33)
        ts, tm = ore[d, fine[d]], tn[e]
        v = ts + (tm - ts) * q
        ore[d, fine[d] + 1:] = v[:23 - fine[d]]
        ore[e, :alba[e]] = v[23 - fine[d]:]
    for _ in range(3):                                                         # media di ogni giorno senza gradini a mezzanotte
        e = td - ore.mean(axis=1)
        x = np.arange(8760)
        ore = ore + np.interp(x, np.arange(365) * 24 + 12, e, period=8760).reshape(365, 24)
    for m in range(12):
        i = slice(INIZIO[m], INIZIO[m + 1])
        ore[i] += td[i].mean() - ore[i].mean()
    return ore


MAGNUS = (17.625, 243.04)


def _es(t):
    return 6.1094 * np.exp(MAGNUS[0] * t / (MAGNUS[1] + t))


def _rugiada(t, ur):
    x = np.log(np.clip(ur, 1, 100) / 100) + MAGNUS[0] * t / (MAGNUS[1] + t)
    return MAGNUS[1] * x / (MAGNUS[0] - x)


def _pioggia(st: Statistiche, kc: np.ndarray, rng) -> np.ndarray:
    """mm al giorno: i giorni più coperti del mese, altezze dalla distribuzione vera."""
    out = np.zeros(365)
    for m in range(12):
        idx, n = np.arange(INIZIO[m], INIZIO[m + 1]), int(round(st.giorni_pioggia[m]))
        if n and len(st.pioggia_gg[m]):
            r = np.quantile(st.pioggia_gg[m], (np.arange(n) + 0.5) / n)
            out[idx[np.argsort(kc[idx])[:n]]] = rng.permutation(r * st.pioggia[m] / r.sum())
    return out


def _ore_pioggia(st: Statistiche, pio: np.ndarray, rng) -> np.ndarray:
    """mm all'ora: ogni giorno di pioggia prende le ore di un giorno vero (mese ± 1) con un totale simile."""
    out = np.zeros((365, 24))
    for d in np.where(pio > 0)[0]:
        m = MESE[d]
        if st.pioggia_ore is not None:
            pm, tot, quote = st.pioggia_ore
            i = np.where(np.isin(pm, [(m - 1) % 12, m, (m + 1) % 12]))[0]
            i = i if len(i) >= 5 else np.arange(len(tot))
            vicini = i[np.argsort(np.abs(np.log(tot[i] / pio[d])), kind="stable")[:8]]
            q = quote[rng.choice(vicini)]
        else:                                             # generico: un solo evento, più lungo se piove di più
            n = int(np.clip(round(2 + 1.6 * math.sqrt(pio[d])), 2, 24))
            q = np.zeros(24)
            a = int(rng.integers(0, 25 - n))
            q[a:a + n] = np.sin(np.pi * (np.arange(n) + 0.5) / n)
            q /= q.sum()
        out[d] = pio[d] * q
    return out


def _catena_direzione(p: np.ndarray, passo: np.ndarray, caso: np.ndarray) -> np.ndarray:
    P, passo, caso, out = p.tolist(), passo.tolist(), caso.tolist(), np.empty(len(p))
    x = float(np.argmax(p[0]) * 22.5)
    for i, q in enumerate(P):
        nuova = (x + passo[i]) % 360
        if caso[i] * q[int(x / 22.5 + 0.5) % 16] < q[int(nuova / 22.5 + 0.5) % 16]:
            x = nuova
        out[i] = x
    return out


def _direzione(st: Statistiche, ff: np.ndarray, rng) -> np.ndarray:
    """Gradi da cui soffia il vento (0-360]; 0 = calma (sotto 0,3 m/s). Catena di Metropolis: ogni ora il vento prova a girare
    di un angolo preso dai cambi veri della sua classe di velocità e lo fa secondo quanto sono frequenti le due direzioni in
    quel mese, a quell'ora e con quella velocità. A lungo andare le frequenze sono quelle di ERA5."""
    if st.direzione is None:
        return np.full((365, 24), np.nan)
    n, cambi = st.direzione
    f, cl = np.arange(24) // 3, np.zeros((365, 24), int)
    for m in range(12):
        i = slice(INIZIO[m], INIZIO[m + 1])
        for k in range(8):
            v = ff[i][:, f == k]
            cl[i, 3 * k:3 * k + 3] = np.searchsorted(np.quantile(v, [1 / 3, 2 / 3]), v)
    liv, c = np.linspace(0, 1, cambi.shape[1]), cl.ravel()
    p = n[np.repeat(MESE, 24), np.tile(f, 365), c] + 1.0          # frequenze dei settori in ogni ora
    stag = np.repeat((MESE + 1) % 12 // 3, 24)
    vera = np.stack([(p / p.sum(axis=1, keepdims=True))[stag == k].mean(axis=0) for k in range(4)])
    migliore, scarto = None, np.inf
    for _ in range(8):                                            # l'anno tipico è quello più vicino alle frequenze vere
        g = _catena_direzione(p, np.choose(c, [np.interp(rng.random(8760), liv, x) for x in cambi]) * rng.choice([-1.0, 1.0], 8760), rng.random(8760))
        st_ = (g / 22.5 + 0.5).astype(int) % 16
        gen = np.stack([np.bincount(st_[stag == k], minlength=16) / (stag == k).sum() for k in range(4)])
        e = np.abs(gen - vera).sum() + 4 * np.abs(gen.mean(axis=0) - vera.mean(axis=0)).sum()
        if e < scarto:
            migliore, scarto = g, e
    out = migliore.reshape(365, 24)
    out = np.round(out)
    out[out == 0] = 360
    return np.where(ff < 0.3, 0.0, out)


def _umidita(st: Statistiche, T: np.ndarray, kc: np.ndarray, pio: np.ndarray, s: Sole, rng, ore: np.ndarray) -> np.ndarray:
    alba = np.array([max(int(np.argmax(l > 0)), 1) for l in s.luce])
    prec = np.r_[pio[-1], pio[:-1]]
    corr = np.where(kc < 0.45, -5, 5) + np.where((pio >= 1) & (prec < 1), 6, 0) + np.where((pio >= 1) & (prec >= 1), 12, 0) \
        + np.where((pio < 1) & (prec < 1), -4, 0) + rng.normal(0, 8, 365)
    z, ar = rng.normal(0, 0.3, 8760), np.zeros(8760)
    for i in range(1, 8760):
        ar[i] = 0.9 * ar[i - 1] + z[i]
    t, x = T.ravel(), np.arange(8760)
    pa = np.arange(365) * 24 + alba
    base = np.clip(23 + 0.79 * st.ur, 30, 95)
    bagna = np.select([ore.ravel() > 5, ore.ravel() > 1, ore.ravel() > 0.05], [15, 10, 5], 0)      # l'aria è più umida mentre piove
    agg = np.zeros(12)
    for _ in range(25):                                                        # finché l'umidità media del mese torna
        u6 = np.clip((base + agg)[MESE] + corr, 5, 100)
        tdr = _rugiada(t[pa], u6)
        td = np.interp(x, pa, tdr, period=8760) - 0.2 * (t - np.repeat(t[pa], 24)) * (np.repeat(st.gh[MESE], 24) > 2.4) + ar
        ur = np.clip(100 * _es(np.minimum(td, t)) / _es(t) + bagna, 5, 100)
        e = st.ur - np.array([ur[INIZIO[m] * 24:INIZIO[m + 1] * 24].mean() for m in range(12)])
        if np.abs(e).max() < 0.3:
            break
        agg = np.clip(agg + e, -70, 70)
    e = np.repeat(e[MESE], 24)
    return np.clip(ur + e * np.where(ur < 90, 1.0, 0.3), 5, 100).reshape(365, 24)


def _fattore_vento(situazione: str) -> float:
    a, d = SITUAZIONI[situazione]
    return (270 / 10) ** 0.14 * (10 / d) ** a


def _vento(st: Statistiche, kc: np.ndarray, situazione: str, rng) -> np.ndarray:
    f = st.vento_ac
    z = rng.standard_normal(8760) * math.sqrt(1 - f * f)
    x = np.zeros(8760)
    x[0] = z[0]
    for i in range(1, 8760):
        x[i] = f * x[i - 1] + z[i]
    x, out = x.reshape(365, 24), np.zeros((365, 24))
    from scipy.special import gamma
    from scipy.stats import rankdata
    for m in range(12):
        i = slice(INIZIO[m], INIZIO[m + 1])
        cv = st.vento_k[m] ** (-1 / 1.086)
        y = x[i] + st.vento_profilo[m] / cv * np.where(kc[i] > 0.45, 1.3, 0.6)[:, None]
        p = (rankdata(y.ravel()) - 0.5) / y.size
        A = st.vento[m] / gamma(1 + 1 / st.vento_k[m])
        w = A * (-np.log(1 - p)) ** (1 / st.vento_k[m])
        out[i] = (w * st.vento[m] / w.mean()).reshape(y.shape)
    return out * _fattore_vento(situazione)


def _nuvole(gh: np.ndarray, gc: np.ndarray, s: Sole) -> np.ndarray:
    """Ottavi di cielo coperto da G/Gsereno = 1 − 0,75·(N/8)^3,4 (Kasten e Czeplak 1980); di notte interpolati."""
    ok = (s.h > 5) & (gc > 20)
    n = 8 * (np.clip(1 - gh / np.maximum(gc, 1), 0, 0.75) / 0.75) ** (1 / 3.4)
    x = np.arange(8760)
    return np.interp(x, x[ok.ravel()], n.ravel()[ok.ravel()], period=8760).reshape(365, 24)


def _albedo(st: Statistiche, td: np.ndarray, pio: np.ndarray, c: Scelte) -> np.ndarray:
    if c.albedo is not None:
        return np.full(365, float(c.albedo))
    out, neve = np.full(365, 0.2), 0.0
    for giro in range(2):                                                      # due giri: la neve di dicembre a gennaio
        for d in range(365):
            if pio[d] >= 1 and td[d] < 1 and st.neve[MESE[d]] > 0.5:
                neve = 1.0
            else:
                neve *= 0.93 if td[d] < 0 else max(0.0, 0.85 - 0.12 * td[d])
            out[d] = 0.2 + 0.5 * neve
    return out


def orizzonte_da(angoli) -> np.ndarray | None:
    """Angoli ugualmente spaziati da nord in senso orario → 360 valori (gradi)."""
    if angoli is None or not len(angoli):
        return None
    a = np.clip(np.asarray(angoli, float), 0, 89)
    return np.interp(np.arange(360), np.arange(len(a)) * 360 / len(a), a, period=360)


def _inclinato(gh, dh, s: Sole, c: Scelte, alb: np.ndarray, vista: np.ndarray, svf: float) -> np.ndarray:
    """W/m² sul piano dei moduli. vista: quota della radiazione diretta che passa sopra l'orizzonte."""
    import pvlib
    if c.inclinazione <= 0:
        return (gh - dh) * vista + dh * svf
    az = np.radians(s.sub_az)
    su = s.sub_h > 0
    p = np.maximum(su.sum(axis=2), 1)
    azm = np.degrees(np.arctan2((np.sin(az) * su).sum(axis=2) / p, (np.cos(az) * su).sum(axis=2) / p)) % 360
    z = (90 - s.h).ravel()
    dni = np.where(s.sin_h > 0.02, (gh - dh) / np.maximum(s.sin_h, 0.02), 0).ravel()
    dni = np.minimum(dni, np.repeat(s.i0n[:, 0], 24) * 0.85)
    i0 = np.repeat(s.i0n[:, 0], 24)
    am = pvlib.atmosphere.get_relative_airmass(np.minimum(z, 89.5))
    r = pvlib.irradiance.get_total_irradiance(c.inclinazione, (c.azimut + 180) % 360, z, azm.ravel(), dni, gh.ravel(), dh.ravel(),
                                              dni_extra=i0, airmass=am, albedo=np.repeat(alb, 24), model=c.inclinato)
    v = {k: np.nan_to_num(np.asarray(r[k], float)).reshape(365, 24) for k in ("poa_direct", "poa_sky_diffuse", "poa_ground_diffuse")}
    # il circumsolare (parte della diffusa oltre l'isotropa) si spegne con il sole dietro l'orizzonte
    iso = dh * (1 + math.cos(math.radians(c.inclinazione))) / 2
    dif = np.where(vista < 1, np.minimum(v["poa_sky_diffuse"], iso) + np.maximum(v["poa_sky_diffuse"] - iso, 0) * vista, v["poa_sky_diffuse"])
    tot = v["poa_direct"] * vista + dif * svf + v["poa_ground_diffuse"]
    return np.where(gh > 0, np.clip(tot, 0, None), 0)


def genera(st: Statistiche, lat: float, lon: float, c: Scelte = Scelte(), orizzonte=None, chiave: str = "") -> pd.DataFrame:
    """8.760 ore. Colonne: mese, giorno, ora (1-24, fine dell'ora), ghi, dhi, dni, gti (piano dei moduli, con l'orizzonte),
    direzione (gradi da Nord, 0 = calma), pioggia (mm nell'ora), ghi_orizz e dhi_orizz (orizzontale con l'orizzonte), t, td, ur, vento, pressione, nubi (ottavi), albedo, sereno, g0h, g0n, h_sole.
    `st` sono le statistiche già preparate (prepara). `chiave` (codice ISTAT) entra nel seme."""
    rng = np.random.default_rng([zlib.crc32(chiave.encode()), int(c.seme)])
    if c.modello == "variabile":                          # un anno possibile: ogni mese con lo scarto di un anno vero
        lim = np.clip(rng.standard_normal((2, 12)), -Z10, Z10)
        st = _scala_gh(_sposta_t(st, lim[0] * st.t_sd), np.clip(1 + lim[1] * st.gh_sd / st.gh, 0.4, 1.6))
    s = sole(round(lat, 3), round(lon, 3), c.tempo)
    gc, dc = sereno(s, st.tl, st.quota, c.cielo)
    gcd = gc.sum(axis=1) / 1000
    if c.modello == "sereno":
        gd, gh, dh = gcd, gc, dc
    else:
        gd = _giorni_radiazione(st, gcd, rng)
        gh = _ore_radiazione(gd, gc, s, rng)
        dh = diffusa_perez(gh, s, st.quota) if c.diffusa == "perez" else diffusa_brl(gh, s)
    kc = gd / gcd
    td = _giorni_temperatura(st, kc > 0.5, rng)
    st_t = st
    if c.modello == "sereno":                             # giorni tutti sereni: escursione dei giorni sereni
        st_t = replace(st, gh=np.array([gd[MESE == m].mean() for m in range(12)]),
                       t_max=st.t + (st.t_max - st.t_min) / 2 / np.maximum(st.kc, 0.3), t_min=st.t - (st.t_max - st.t_min) / 2 / np.maximum(st.kc, 0.3))
    T = _ore_temperatura(st_t, td, gh, s, c)
    pio = _pioggia(st, kc, rng) if c.modello != "sereno" else np.zeros(365)
    # sequenze a parte: sole, temperatura e velocità del vento restano quelle della prima versione (24/12/2026)
    altro = np.random.default_rng([zlib.crc32(chiave.encode()), int(c.seme), 2])
    pio_h = _ore_pioggia(st, pio, altro)
    ur = _umidita(st, T, kc, pio, s, rng, pio_h)
    ff = _vento(st, kc, c.situazione, rng)
    dire = _direzione(st, ff, altro)
    nub = _nuvole(gh, gc, s)
    alb = _albedo(st, td, pio, c)
    oz = orizzonte_da(orizzonte)
    if oz is None:
        vista, svf = np.ones((365, 24)), 1.0
    else:
        su = s.sub_h > 0
        sopra = s.sub_h > oz[np.round(s.sub_az).astype(int) % 360]
        peso = np.where(su, np.sin(np.radians(np.maximum(s.sub_h, 0))), 0)
        vista = np.where(peso.sum(axis=2) > 0, (peso * sopra).sum(axis=2) / np.maximum(peso.sum(axis=2), 1e-9), 1.0)
        svf = float(np.mean(np.cos(np.radians(oz)) ** 2))
    dni = np.where(s.sin_h > 0.02, (gh - dh) / np.maximum(s.sin_h, 0.02), 0)
    dni = np.minimum(dni, 0.85 * s.i0n)
    gti = _inclinato(gh, dh, s, c, alb, vista, svf)
    r = lambda a: np.asarray(a, float).ravel()            # noqa: E731
    return pd.DataFrame({
        "mese": np.repeat(MESE + 1, 24), "giorno": np.repeat(np.arange(365) - INIZIO[MESE] + 1, 24), "ora": np.tile(np.arange(1, 25), 365),
        "ghi": r(gh), "dhi": r(dh), "dni": r(dni), "gti": r(gti), "ghi_orizz": r((gh - dh) * vista + dh * svf), "dhi_orizz": r(dh * svf),
        "dni_orizz": r(dni * vista), "t": r(T), "td": _rugiada(r(T), r(ur)), "ur": r(ur), "vento": r(ff), "direzione": r(dire),
        "pioggia": r(pio_h),
        "pressione": 101325 * (1 - 2.25577e-5 * st.quota) ** 5.2559, "nubi": r(nub), "albedo": np.repeat(alb, 24),
        "sereno": r(gc), "g0h": r(s.g0h), "g0n": np.repeat(s.i0n[:, 0], 24) * (r(s.luce) > 0), "h_sole": r(s.h)})


# -------------------------------------------------------------------------------------------------- riepiloghi
def mensile(a: pd.DataFrame) -> pd.DataFrame:
    g = a.groupby("mese")
    k = g[["ghi", "dhi", "dni", "gti", "ghi_orizz"]].sum() / 1000
    gg = a.groupby(["mese", "giorno"]).t
    k["t"], k["t_min"], k["t_max"] = g.t.mean(), gg.min().groupby("mese").mean(), gg.max().groupby("mese").mean()
    k["t_ass_min"], k["t_ass_max"] = g.t.min(), g.t.max()
    k["td"], k["ur"], k["vento"] = g.td.mean(), g.ur.mean(), g.vento.mean()
    k["pioggia"], pg = g.pioggia.sum(), a.groupby(["mese", "giorno"]).pioggia.sum()
    k["giorni_pioggia"] = (pg >= 1).groupby("mese").sum()
    m = gg.mean()
    k["gg20"], k["gc24"] = (20 - m).clip(lower=0).groupby("mese").sum(), (m - 24).clip(lower=0).groupby("mese").sum()
    return k.reset_index()


def giornaliero(a: pd.DataFrame) -> pd.DataFrame:
    g = a.groupby(["mese", "giorno"], sort=False)
    k = g[["ghi", "dhi", "dni", "gti"]].sum() / 1000
    k["t"], k["t_min"], k["t_max"], k["ur"], k["vento"] = g.t.mean(), g.t.min(), g.t.max(), g.ur.mean(), g.vento.mean()
    k["pioggia"] = g.pioggia.sum()
    return k.reset_index()
