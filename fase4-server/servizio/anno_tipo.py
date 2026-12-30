"""Clima e meteo › «Download anni tipo» (24/12/2026, richiesta di Paolo): anno tipo orario di ogni comune, da scaricare liberamente.

Rotte (limiti delle rotte dei dati più ANNO_TIPO_ORA calcoli per IP all'ora; un calcolo già in copia non conta):
  GET /api/anno-tipo/{istat}?…                 riepilogo: mesi generati e di partenza, giorni, note, fonte e licenza
  GET /api/anno-tipo/{istat}/file?formato=…    il file (csv, csv-en, giorno, mese, epw, tmy3, pvsyst); con serie=10anni uno zip
  GET /api/anno-tipo/{istat}/ore?…             (26/12/2026) JSON con le 8.760 ore di GHI, DHI, temperatura, umidità relativa e vento, per «Calcolo FV
                                               in autoconsumo» e il Trattamento aria (UR dal 30/12/2026): stesse scelte e stessi limiti (vale come il file)
Scelte (nella query, le stesse di Meteonorm dove i dati aperti bastano): vedi `scelte()`. Il calcolo è in
meteo_storico/anno_tipo.py (fase 3); i parametri vengono dal giornaliero del comune (ERA5 corretto verso ICON). Nessun dato
né tabella di Meteonorm. Stesse scelte e stesso seme = stesso file.
"""
from __future__ import annotations

import io
import logging
import math
import threading
import zipfile
from dataclasses import asdict, replace
from functools import lru_cache

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from meteo_storico import anno_tipo as A, anno_tipo_file as F

from . import config as C, meteo, orizzonte as O, pioggia, protezione as P, psicro

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/anno-tipo")
LICENZA = "CC BY 4.0"
FONTE = ("EuGEnio (eugenio.statocritico.it), anno tipo generato da dati Open-Meteo.com (ERA5/ERA5-Land, Copernicus Climate Change "
         "Service; ICON, DWD)")
FONTE_SSP = "Scenari: CMIP6, Atlante IPCC-WGI (Iturbide e altri 2021, doi:10.5281/zenodo.3691645), CC BY 4.0"
AVVISO = "Anno sintetico, non misurato: per la relazione ex Legge 10 valgono UNI 10349 e DPR 412/93."
MANCA = "i dati meteo di questo comune non sono ancora sul server: riprova nei prossimi giorni"
_uno = threading.Semaphore(2)


def _numeri(testo: str, n: int, nome: str, lo: float, hi: float) -> tuple:
    if not testo.strip():
        return ()
    try:
        v = tuple(float(x) for x in testo.replace(";", ",").split(","))
    except ValueError:
        raise HTTPException(422, f"{nome}: servono {n} numeri separati da virgola (decimali col punto)")
    if len(v) != n or not all(math.isfinite(x) and lo <= x <= hi for x in v):
        raise HTTPException(422, f"{nome}: servono {n} numeri fra {lo:g} e {hi:g}")
    return v


def _orizzonte_utente(testo: str) -> tuple:
    """«0:5,90:12.5,…» (azimut da nord in senso orario : altezza in gradi) → 72 angoli."""
    if not testo.strip():
        return ()
    try:
        p = sorted((float(a) % 360, float(h)) for a, h in (x.split(":") for x in testo.replace(";", ",").split(",")))
    except ValueError:
        raise HTTPException(422, "orizzonte: scrivi coppie azimut:altezza separate da virgola, per esempio 90:12,180:5")
    if len(p) > 360 or not all(math.isfinite(a) and 0 <= h <= 89 for a, h in p):
        raise HTTPException(422, "orizzonte: altezze fra 0 e 89 gradi, al massimo 360 punti")
    return tuple(np.round(np.interp(np.arange(72) * 5, [a for a, _ in p], [h for _, h in p], period=360), 2).tolist())


def scelte(q) -> tuple[A.Scelte, dict]:
    """(Scelte, altre) dalla query; 422 con il motivo se un valore non va."""
    def uno(nome, valori, base):
        v = q.get(nome, base) or base
        if v not in valori:
            raise HTTPException(422, f"{nome}: uno fra {', '.join(x for x in valori if x)}")
        return v

    def num(nome, lo, hi, base):
        t = (q.get(nome) or "").strip()
        if not t:
            return base
        try:
            v = float(t)
        except ValueError:
            v = math.nan
        if not lo <= v <= hi:
            raise HTTPException(422, f"{nome}: un numero fra {lo:g} e {hi:g}")
        return v

    dec, seme = num("decennio", 2030, 2090, 2050), num("seme", 1, 10, 1)
    if dec % 10 or seme % 1:
        raise HTTPException(422, "decennio: 2030, 2040 … 2090; seme: un intero da 1 a 10")
    serie = uno("serie", (*A.MODELLI, "10anni"), "tipico")
    c = A.Scelte(
        periodo=uno("periodo", (*A.PERIODI, "storico"), "10"), scenario=uno("scenario", ("", *A.scenari()["scenari"]), ""),
        decennio=int(dec), modello="variabile" if serie == "10anni" else serie, estremi_rad=uno("estremi_rad", A.ESTREMI_RAD, "media"),
        estremi_t=uno("estremi_t", A.ESTREMI_T, "media"), ore_estreme=q.get("ore_estreme") in ("1", "true"), seme=int(seme),
        diffusa=uno("diffusa", A.DIFFUSA, "brl"), inclinato=uno("inclinato", A.INCLINATO, "perez"), cielo=uno("cielo", A.SERENO, "esra"),
        situazione=uno("situazione", tuple(A.SITUAZIONI), "aperto"), altitudine=num("altitudine", -10, 4500, None),
        inclinazione=num("inclinazione", 0, 90, 0.0), azimut=num("azimut", -180, 180, 0.0), albedo=num("albedo", 0, 0.95, None),
        torbidita=_numeri(q.get("torbidita", ""), 12, "torbidita", 1, 10), gh_mensile=_numeri(q.get("gh", ""), 12, "gh", 1, 400),
        t_mensile=_numeri(q.get("t", ""), 12, "t", -40, 45), tempo=uno("tempo", ("legale", "solare"), "legale"))
    if c.scenario and c.periodo == "storico":
        raise HTTPException(422, "scegli il periodo storico oppure uno scenario futuro, non tutti e due")
    if (c.gh_mensile or c.t_mensile) and (c.scenario or c.periodo == "storico"):
        raise HTTPException(422, "con i valori mensili inseriti da te non si scelgono periodo storico né scenario")
    return c, {"serie": serie, "terreno": q.get("terreno") in ("1", "true"), "orizzonte": _orizzonte_utente(q.get("orizzonte", ""))}


# ---------------------------------------------------------------------------------------------- dati del comune
def _comune(istat: str) -> dict:
    try:
        cm = meteo.comuni()
    except FileNotFoundError:
        raise HTTPException(503, MANCA)
    r = cm[cm.istat.astype(str) == istat]
    if r.empty:
        raise HTTPException(404, f"Comune {istat} non disponibile")
    r = r.iloc[0]
    q, _ = psicro.quota(istat)
    return {"istat": istat, "comune": str(r["nome"]), "lat": float(r["lat"]), "lon": float(r["lon"]), "quota": float(q or 0.0),
            "regione": str(r["regione_cod"]) if "regione_cod" in r else None}


@lru_cache(maxsize=64)
def _statistiche(istat: str, lat: float, lon: float, quota: float, periodo: str, cielo: str, chiave: tuple) -> A.Statistiche:
    g = pioggia.storico(istat)                  # pioggia e neve riportate ai valori misurati (25/12/2026)
    try:
        ore = pd.read_parquet(C.DATI / "orario" / f"{istat}.parquet", columns=["time", "wind_speed_10m", "precipitation"])
    except Exception:  # noqa: BLE001 – senza l'orario vento e ore di pioggia usano valori generici, e le note lo dicono
        ore = None
    return A.statistiche(g, lat, lon, quota, periodo if periodo in A.PERIODI else "10", cielo, ore)


def _storico(info: dict, anni: tuple) -> dict | None:
    """1961-1990 meno gli anni recenti nella serie ERA5 dal 1940 (fase 9, file del sito): °C e rapporto della radiazione."""
    from .notiziario import _clima_1940
    k = _clima_1940(info["istat"], None)
    if k is None:
        return None
    m = k[1]
    try:
        def media(c, da, a):
            v = np.array([np.nan if x is None else x for x in m[c]], float).reshape(-1, 12) / m["scala"][c]
            i = [y - m["da"] for y in range(da, a + 1) if m["da"] <= y <= m["a"]]
            return np.nanmean(v[i], axis=0) if len(i) >= 5 else np.full(12, np.nan)
        rec = (min(anni), max(anni))
        dt, rg = media("t_media", 1961, 1990) - media("t_media", *rec), media("h_glob", 1961, 1990) / media("h_glob", *rec)
    except (KeyError, ValueError, TypeError, IndexError):
        return None
    return {"dt": dt, "rg": rg} if np.isfinite(dt).all() and np.isfinite(rg).all() else None


def _angoli(request: Request, info: dict, altre: dict) -> tuple:
    a = altre["orizzonte"]
    if altre["terreno"]:
        t = O.orizzonte(request, info["lat"], info["lon"])["angoli"]
        a = tuple(max(x, y) for x, y in zip(t, a)) if a else tuple(t)
    return a


@lru_cache(maxsize=24)
def _anno(info_k: tuple, c: A.Scelte, angoli: tuple, chiave: tuple) -> tuple[pd.DataFrame, A.Statistiche, A.Statistiche, tuple]:
    info = dict(info_k)
    st0 = _statistiche(info["istat"], info["lat"], info["lon"], info["quota"], c.periodo, c.cielo, chiave)
    st, note = A.prepara(st0, c, info["lat"], _storico(info, st0.anni) if c.periodo == "storico" else None)
    with _uno:
        return A.genera(st, info["lat"], info["lon"], c, angoli or None, info["istat"]), st0, st, tuple(note)


_visti: dict = {}


def _calcola(request: Request, istat: str, semi: tuple | None = None):
    P.limita(request, "dati")
    c, altre = scelte(request.query_params)
    info = _comune(istat)
    try:
        mt = (C.DATI / "giornaliero.parquet").stat().st_mtime
    except OSError:
        raise HTTPException(503, MANCA)
    angoli = _angoli(request, info, altre)
    k, chiave = tuple(info.items()), (int(mt) // 86400,)
    firma = (k, replace(c, seme=0), angoli, chiave)
    if firma not in _visti:                                 # riepilogo e file delle stesse scelte contano una volta
        P.limita(request, "anno_tipo")
        if len(_visti) > 500:
            _visti.clear()
        _visti[firma] = True
    try:
        r = [_anno(k, replace(c, seme=s), angoli, chiave) for s in (semi or (c.seme,))]
    except A.DatiInsufficienti as e:
        raise HTTPException(503, str(e))
    except FileNotFoundError:
        raise HTTPException(503, MANCA)
    return info, c, altre, angoli, r


NOMI = {"tipico": "anno tipico", "sereno": "cielo sereno tutto l'anno", "variabile": "anno con variazioni mensili", "10anni": "10 anni diversi"}
NOMI_ESTREMI = {
    "mesi_p90": "ogni mese P90 (poco sole)", "mesi_p10": "ogni mese P10 (molto sole)", "anno_p90": "anno P90 (poco sole)",
    "anno_p10": "anno P10 (molto sole)", "mesi_freddi": "ogni mese freddo (1 su 10)", "mesi_caldi": "ogni mese caldo (1 su 10)",
    "anno_freddo": "anno freddo (1 su 10)", "anno_caldo": "anno caldo (1 su 10)",
    "inverno_freddo_estate_calda": "ottobre-marzo freddo e aprile-settembre caldo"}


def _righe(info: dict, c: A.Scelte, altre: dict, angoli: tuple, st: A.Statistiche, seme: int) -> list[str]:
    base = f"statistiche {st.anni[0]}-{st.anni[-1]}" + (", riportate al 1961-1990" if c.periodo == "storico" else "")
    r = [f"{FONTE}. Licenza {LICENZA}: citare «Fonte: EuGEnio - eugenio.statocritico.it»", AVVISO,
         f"{info['comune']} (ISTAT {info['istat']}), lat {info['lat']:.3f} lon {info['lon']:.3f}, {st.quota:.0f} m; {base}; {NOMI[altre['serie']]}; seme {seme}"]
    x = [NOMI_ESTREMI[v] for v in (c.estremi_rad, c.estremi_t) if v in NOMI_ESTREMI]
    if c.scenario:
        x.append(f"scenario {c.scenario.upper()} attorno al {c.decennio}")
        r.append(FONTE_SSP)
    x += [f"piano dei moduli: inclinazione {c.inclinazione:g}°, azimut {c.azimut:g}° (0 = Sud, 90 = Ovest)",
          f"diffusa {'Perez/DIRINT' if c.diffusa == 'perez' else 'BRL'}, piano inclinato {c.inclinato}, cielo sereno {c.cielo}",
          "con orizzonte" if angoli else "senza orizzonte",
          "tempo solare vero" if c.tempo == "solare" else "ora solare UTC+1 tutto l'anno; ogni valore è la media dell'ora che finisce all'ora scritta"]
    return r + ["; ".join(x)]


def _settori(a: pd.DataFrame) -> list[float]:
    """% delle ore con vento da ognuna delle 8 direzioni (N, NE, E … NO), calme escluse."""
    d = a.direzione[a.direzione > 0].to_numpy()
    n = np.bincount((np.floor(d / 45 + 0.5) % 8).astype(int), minlength=8)
    return [round(float(x), 1) for x in 100 * n / max(n.sum(), 1)]


@router.get("/{istat}")
def riepilogo(request: Request, istat: str):
    info, c, altre, angoli, r = _calcola(request, istat)
    a, st0, st, note = r[0]
    m, g = A.mensile(a), A.giornaliero(a)
    lista = lambda v, n=1: [None if not math.isfinite(float(x)) else round(float(x), n) for x in v]     # noqa: E731
    col = ("ghi", "dhi", "dni", "gti", "t", "t_min", "t_max", "t_ass_min", "t_ass_max", "ur", "vento", "pioggia", "giorni_pioggia", "gg20", "gc24")
    note = list(note)
    if altre["serie"] == "10anni":
        note.append("Qui si vede il primo dei 10 anni: il file li contiene tutti in uno zip.")
    return {"istat": istat, "comune": info["comune"], "lat": round(info["lat"], 3), "lon": round(info["lon"], 3), "quota_m": round(st.quota),
            "anni": [st0.anni[0], st0.anni[-1]], "scelte": asdict(c),
            "mensile": {k: lista(m[k], 2 if k == "vento" else 1) for k in col},
            "partenza": {"ghi": lista(st0.gh * A.GIORNI), "dhi": lista(st0.dh * A.GIORNI), "t": lista(st0.t), "ur": lista(st0.ur),
                         "torbidita": lista(st.tl, 2), "scarto_ghi_annuo_pct": round(100 * st0.gh_anno_sd, 1), "scarto_t_annuo": round(st0.t_anno_sd, 2)},
            "anno": {**{k: round(float(m[k].sum()), 0) for k in ("ghi", "dhi", "dni", "gti", "pioggia", "giorni_pioggia", "gg20", "gc24")}, "t": round(float(a.t.mean()), 1),
                     "t_min": round(float(a.t.min()), 1), "t_max": round(float(a.t.max()), 1)},
            "vento_da": _settori(a), "giorni": {k: lista(g[k], 2 if k in ("ghi", "gti") else 1) for k in ("ghi", "gti", "t", "t_min", "t_max")},
            "orizzonte": list(angoli), "note": note, "avviso": AVVISO, "fonte": FONTE + (". " + FONTE_SSP if c.scenario else ""), "licenza": LICENZA}


@router.get("/{istat}/ore")
def ore(request: Request, istat: str):
    """8.760 ore per il calcolo nel browser: l'indice 0 è l'ora 0-1 del 1° gennaio in ora solare italiana (UTC+1) tutto l'anno,
    ogni valore è la media di quell'ora. Con l'orizzonte (terreno=1 o scritto) la radiazione ne tiene già conto."""
    c, altre = scelte(request.query_params)
    if altre["serie"] == "10anni" or c.tempo == "solare":
        raise HTTPException(422, "per le ore serve un anno solo, in ora solare italiana")
    info, c, altre, angoli, r = _calcola(request, istat)
    a, st0, st, note = r[0]
    suff = "_orizz" if angoli else ""
    lista = lambda v, n: [round(float(x), n) for x in v]     # noqa: E731
    return {"istat": istat, "comune": info["comune"], "lat": round(info["lat"], 5), "lon": round(info["lon"], 5), "quota_m": round(st.quota),
            "anni": [st0.anni[0], st0.anni[-1]], "anno": "tipo", "periodo": f"{st0.anni[0]}-{st0.anni[-1]}", "inizio": "2025-01-01T00:00:00+01:00", "passo_ore": 1,
            "riferimento": "inizio", "tempo": "solare", "con_orizzonte": bool(angoli),
            "ghi": lista(a["ghi" + suff], 1), "dhi": lista(a["dhi" + suff], 1), "t": lista(a.t, 1), "ur": lista(a.ur, 0), "vento": lista(a.vento * 3.6, 1),
            "scarto_ghi_annuo_pct": round(100 * st0.gh_anno_sd, 1), "estremi_rad": c.estremi_rad, "scenario": c.scenario, "decennio": c.decennio if c.scenario else None,
            "nota": "W/m², media dell'ora che comincia all'istante scritto (UTC+1 tutto l'anno); temperatura in °C, umidità relativa in %, vento in km/h a 10 m.",
            "note": list(note), "avviso": AVVISO, "fonte": FONTE + (". " + FONTE_SSP if c.scenario else ""), "licenza": LICENZA}


@router.get("/{istat}/file")
def scarica(request: Request, istat: str, formato: str = "csv"):
    if formato not in F.FORMATI:
        raise HTTPException(422, f"formato: uno fra {', '.join(F.FORMATI)}")
    dieci = request.query_params.get("serie") == "10anni"
    info, c, altre, angoli, r = _calcola(request, istat, tuple(range(1, 11)) if dieci else None)
    est, mime = F.FORMATI[formato]
    pulito = "".join(x if x.isascii() and x.isalnum() else "-" for x in info["comune"]).strip("-") or istat
    nome = f"EuGEnio_anno-tipo_{pulito}_{istat}" + ("" if formato == est else f"_{formato}") + (f"_{c.scenario}-{c.decennio}" if c.scenario else "") \
        + ("_1961-1990" if c.periodo == "storico" else "")

    def corpo(x, seme):
        a, _, st, _ = x
        return F.scrivi(formato, a, {**info, "quota": st.quota, "righe": _righe(info, c, altre, angoli, st, seme)})

    if dieci:
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            for i, x in enumerate(r, 1):
                z.writestr(f"{nome}_{i:02d}.{est}", corpo(x, i))
        dati, mime, est, nome = b.getvalue(), "application/zip", "zip", nome + "_10-anni"
    else:
        dati = corpo(r[0], c.seme)
    return Response(dati, media_type=mime + ("" if est == "zip" else "; charset=utf-8"),
                    headers={"Content-Disposition": f'attachment; filename="{nome}.{est}"', "X-Licenza": LICENZA})
