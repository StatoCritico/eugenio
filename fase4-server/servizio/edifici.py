"""Clima per le analisi degli edifici (fase 10, Fase A): firma energetica e producibilità fotovoltaica.

Rotte (limiti delle rotte dei dati, nessun dato di mercato):
  GET /api/edifici/gradi-giorno/{istat}?dal=AAAA-MM&al=AAAA-MM
      gradi giorno mensili reali (base 20 °C e 24 °C estivi) e temperatura media del comune, dall'archivio meteo
      giornaliero (ERA5 corretto verso ICON, fase 3). **Non** usa i gradi giorno Arpae della fase 2 (personali).
  GET /api/edifici/clima-orario/{istat}?anno=AAAA
      anno orario (UTC) di radiazione globale e diffusa orizzontale, temperatura e vento dall'archivio orario del comune
      (ICON storico, fase 3), per la producibilità FV nel browser. (26/12/2026) Solo anni solari chiusi e completi
      (almeno il 98 % delle ore nell'anno e l'80 % in ogni mese), sempre su una griglia piena da 1/1 00:00 UTC: il
      browser ricava l'ora dalla posizione, quindi un'ora assente è `null` e non sposta le altre. I buchi fino a 3 ore
      sono interpolati. `ore_mancanti` conta le ore rimaste senza radiazione. Se l'anno chiesto non è disponibile si
      usa l'ultimo completo e lo dicono `anno_disponibile` (false) e `avviso`.
Entrambe rispondono 503 con un messaggio chiaro finché l'archivio meteo non è sul server (come la Legge 10).
"""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
from fastapi import APIRouter, HTTPException, Request

from . import meteo, protezione as P

router = APIRouter(prefix="/api/edifici")
FONTE = "Elaborazione EuGEnio su dati Open-Meteo.com (ERA5/Copernicus corretto verso ICON), CC BY 4.0"
FONTE_ORARIA = "Elaborazione EuGEnio su dati Open-Meteo.com (serie oraria ICON storica del DWD), CC BY 4.0"
COPERTURA_ANNO, COPERTURA_MESE, BUCO_MASSIMO = 0.98, 0.80, 3        # quote delle ore con la radiazione; ore da interpolare
VARIABILI_ORARIE = ("shortwave_radiation", "diffuse_radiation", "temperature_2m", "wind_speed_10m", "relative_humidity_2m")
MANCA = "i dati meteo del comune non sono ancora sul server: arriveranno nei prossimi giorni"


def _comune(istat: str) -> str:
    try:
        cm = meteo.comuni()
    except FileNotFoundError:
        raise HTTPException(503, MANCA)
    if istat not in set(cm.istat):
        raise HTTPException(404, f"Comune {istat} non disponibile")
    return str(cm.set_index("istat").at[istat, "nome"])


def gradi_giorno_mensili(g: pd.DataFrame, dal: str | None = None, al: str | None = None) -> list[dict]:
    """Dal giornaliero (data, t_media, gg20, gc24) ai mesi: somma dei gradi giorno, media della temperatura, giorni."""
    if g.empty:
        return []
    d = g.copy()
    d["mese"] = pd.to_datetime(d["data"]).dt.strftime("%Y-%m")
    if dal:
        d = d[d.mese >= dal]
    if al:
        d = d[d.mese <= al]
    m = d.groupby("mese").agg(gg20=("gg20", "sum"), gc24=("gc24", "sum"), t_media=("t_media", "mean"),
                              giorni=("t_media", "count"))
    return [{"mese": k, "gg20": round(float(r.gg20), 1), "gc24": round(float(r.gc24), 1),
             "t_media": round(float(r.t_media), 2), "giorni": int(r.giorni)} for k, r in m.iterrows()]


def _griglia(o: pd.DataFrame) -> pd.DataFrame:
    """Serie oraria su tutte le ore degli anni presenti (indice UTC), con i soli buchi fino a BUCO_MASSIMO ore interpolati."""
    t = pd.DatetimeIndex(pd.to_datetime(o["time"], utc=True))
    d = o[[c for c in VARIABILI_ORARIE if c in o]].astype(float).set_axis(t, axis=0)
    d = d[~d.index.duplicated(keep="last")].sort_index()
    d = d.reindex(pd.date_range(f"{t.min().year}-01-01", f"{t.max().year}-12-31 23:00", freq="h", tz="UTC", name="time"))
    for c in d:
        vuoto = d[c].isna()
        lunghezza = vuoto.groupby((vuoto != vuoto.shift()).cumsum()).transform("size")
        pieno = d[c].interpolate(limit_area="inside")
        d[c] = d[c].where(~(vuoto & (lunghezza <= BUCO_MASSIMO)), pieno)
    return d


def anni_completi(d: pd.DataFrame, oggi: datetime | None = None) -> list[int]:
    """Anni solari chiusi con la radiazione in almeno il 98 % delle ore dell'anno e l'80 % di quelle di ogni mese."""
    if "shortwave_radiation" not in d:
        return []
    anno_in_corso = (oggi or datetime.now(timezone.utc)).year
    ok = d["shortwave_radiation"].notna()
    anno, mese = ok.groupby(d.index.year).mean(), ok.groupby([d.index.year, d.index.month]).mean()
    return [int(a) for a in anno.index if a < anno_in_corso and anno[a] >= COPERTURA_ANNO and mese[a].min() >= COPERTURA_MESE]


def anno_orario(o: pd.DataFrame, anno: int | None, oggi: datetime | None = None) -> tuple[int, pd.DataFrame, list[int]]:
    """Griglia oraria piena dell'anno chiesto, se completo, o dell'ultimo completo; e l'elenco degli anni completi."""
    if o.empty:
        raise ValueError("vuoto")
    d = _griglia(o)
    completi = anni_completi(d, oggi)
    if not completi:
        raise ValueError("nessun anno completo")
    scelto = anno if anno in completi else completi[-1]
    return scelto, d[d.index.year == scelto].reset_index(), completi


@router.get("/gradi-giorno/{istat}")
def gradi_giorno(request: Request, istat: str, dal: str | None = None, al: str | None = None):
    P.limita(request, "dati")
    nome = _comune(istat)
    try:
        g = meteo.storico_giornaliero(istat)
    except FileNotFoundError:
        raise HTTPException(503, MANCA)
    return {"istat": istat, "comune": nome, "mesi": gradi_giorno_mensili(g, dal, al), "fonte": FONTE,
            "nota": "Gradi giorno dal clima reale del comune (base 20 °C; estivi base 24 °C): non sono i valori di legge."}


@router.get("/clima-orario/{istat}")
def clima_orario(request: Request, istat: str, anno: int | None = None):
    P.limita(request, "dati")
    nome = _comune(istat)
    o = meteo.storico_orario(istat)
    try:
        scelto, d, completi = anno_orario(o, anno)
    except ValueError:
        raise HTTPException(503, MANCA)
    num = lambda c: [None if pd.isna(x) else round(float(x), 1) for x in d[c]] if c in d else []
    trovato = anno is None or anno == scelto
    return {"istat": istat, "comune": nome, "anno": scelto, "anno_chiesto": anno, "anno_disponibile": trovato,
            "anni_disponibili": completi, "inizio": d.time.iloc[0].isoformat(), "passo_ore": 1,
            "ore_mancanti": int(d["shortwave_radiation"].isna().sum()),
            "avviso": None if trovato else f"Il {anno} non è disponibile o non è completo per questo comune: i dati sono del {scelto}.",
            "ghi": num("shortwave_radiation"), "dhi": num("diffuse_radiation"), "t": num("temperature_2m"), "ur": num("relative_humidity_2m"),
            "vento": num("wind_speed_10m"), "fonte": FONTE_ORARIA,
            "nota": "W/m², media dell'ora precedente (UTC); temperatura in °C, vento in km/h a 10 m. Una voce per ogni ora "
                    "dell'anno da 1/1 00:00 UTC; null = dato mancante. I buchi fino a 3 ore sono interpolati."}
