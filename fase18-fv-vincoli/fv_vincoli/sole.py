"""Gruppo «sole» (agente B, 30/11/2026): terreno (quota, pendenza, esposizione) e producibilità attesa.

Niente dati nuovi: si riusa quello che il server ha già (fase 4, `servizio/`):
  * **quote** dal DTM con `servizio.terreno.quote_punti(punti, ripiego=True)`, cioè lo stesso ordine delle tessere 3D:
    DTM regionali del server → HR-DTM-5m nazionale del CNR-IRPI letto a distanza da Zenodo → Copernicus DEM 90 m.
    Qui solo la griglia di punti sul terreno e il calcolo di pendenza ed esposizione (nessuna logica dei DTM ripetuta);
  * **producibilità** (10/12/2026, richiesta di Paolo) dai dati meteo **già sul server**: storico giornaliero del comune
    (`servizio.meteo.storico_giornaliero`, ERA5 corretto verso ICON, dal 2015; lo aggiorna anche ERA5 su S3), media degli
    **ultimi 10 anni completi**, impianto fisso a terra con moduli a **30° verso sud**, perdite di sistema 14 %,
    coefficiente di temperatura −0,29 %/°C, NOCT 43 °C (modulo medio di oggi, dal 30/12/2026) e, dal 26/12/2026, vetro, spettro e poco sole come PVGIS
    (`COEFF_VETRO_POCO_SOLE`): gli stessi parametri della producibilità della fase 17 (CER –
    Sviluppo impianti FV, `cer_fv_calcolo.produzionePerKwp`, che usa il clima del server e non PVGIS). Radiazione sul piano
    dei moduli dai valori giornalieri di globale e diffusa con il modello isotropo di Liu e Jordan e il rapporto della
    diretta di Klein (1977), albedo 0,2 (`da_era5`, `piano_giornaliero`). Stima indicativa: non sostituisce un calcolo
    di producibilità;
  * **ripieghi** se lo storico del comune non c'è: PVGIS (JRC) tramite `servizio.pvgis.pvcalc` (copia su disco, ritmo per
    tutto il sito; impianto fisso con angoli ottimali, perdite 14 %, orizzonte del DEM di PVGIS e, se c'è, quello lontano di
    EuGEnio, `servizio.orizzonte.calcola`), poi la radiazione globale orizzontale annua dell'archivio orario del comune
    (`servizio.meteo.storico_orario`) × 0,87 kWh/kWp per kWh/m², dichiarati nel risultato;
  * **fasce di pendenza** (10/12/2026): ripartizione della superficie in fasce 0–5, 5–10, 10–15, 15–20 e oltre 20 % (con
    in più i confini delle soglie scelte dall'utente), quota e pendenza media (`fasce_pendenza`, `pendenza`).

Funzioni per l'analisi (agente E):
  * `producibilita(terreno, ctx) -> dict` l'oggetto «sole» del § 5: kwh_kwp, mwh_anno alla potenza di riferimento,
    mensili, inclinazione e orientamento, perdite, anni, metodo, fonte, nota, e «terreno» (quota, pendenza, esposizione);
  * `pendenza(terreno, ctx) -> dict` quota e pendenza media e superficie per fasce di pendenza (chiave «pendenza» della
    risposta dell'analisi), con la parte oltre la soglia di ciascuna lettura;
  * `valuta(terreno, ctx) -> list[dict]` esiti degli strati «pendenza_forte» (informa: statistiche), «pendenza_area_utile»
    (esclude: la parte oltre la soglia, con la geometria `_geom` delle celle ripide, così l'analisi la toglie dall'area
    utile; soglia dal registro, `soglia_pct`, o da ctx["soglia_pendenza_pct"]) ed «esposizione_nord» (segnala).

Nell'immagine dell'api `servizio` è importabile; sull'host (riga di comando) senza fastapi il DTM e PVGIS del server non
ci sono: il terreno risulta «non disponibile» e PVGIS si chiama direttamente (senza copia su disco).
"""
from __future__ import annotations

import logging
import math
import threading
from collections import OrderedDict

import numpy as np
import shapely

from . import registro
from .archivio import esito_vuoto, in_gradi, in_metri
from .strati_rischi import letture

log = logging.getLogger(__name__)
MODULO = "sole"

SOGLIA_PENDENZA = 20.0        # % : oltre si segnala (strutture e movimenti di terreno più onerosi; da confermare)
PENDENZA_ESPOSIZIONE = 5.0    # % : sotto questa pendenza l'esposizione non conta (terreno pianeggiante)
NORD = (315.0, 45.0)          # esposizione «a nord»: da NO a NE (versante che guarda a nord)
QUOTA_SEGNALA = 0.05          # sotto il 5 % del terreno (celle sparse, bordi) pendenza ed esposizione non si segnalano
PUNTI_MAX = 2500              # punti della griglia sul terreno (letture del DTM)
PASSO_MIN_M = 5.0             # passo del DTM nazionale
PERDITE = 14.0
# (26/12/2026) perdite come PVGIS in tutto il sito: oltre al 14 % di sistema contano la riflessione del vetro, lo spettro e il
# poco sole. fv_motore.js le calcola ora per ora; qui, su valori giornalieri, un coefficiente equivalente: rapporto tra
# la produzione oraria con e senza queste perdite a 30° sud. Con i moduli precedenti andava da 0,962 (Bologna, Rimini) a 0,970
# (Palermo), anni 2024 e 2025, cioè 0,965; i moduli di oggi perdono meno con poco sole: rapporto 1,015 a parità di meteo
# (30/12/2026, da 1,015 a lat 45,5° a 1,017 a 38°), quindi 0,98.
# Prova di coerenza con il motore: fase20-fv-autoconsumo/tests/test_fisica.py
COEFF_VETRO_POCO_SOLE = 0.98
KWH_KWP_PER_KWH_M2 = 0.90
# producibilità dallo storico del server (10/12/2026): parametri dichiarati, gli stessi della fase 17 (cer_fv_calcolo.js)
INCLINAZIONE = 30.0           # gradi sull'orizzontale
ORIENTAMENTO = 180.0          # gradi da nord (180 = sud)
GAMMA = -0.0029               # coefficiente di temperatura della potenza, 1/°C
NOCT = 43.0                   # °C
ALBEDO = 0.2
ANNI_MEDIA = 10               # media degli ultimi 10 anni completi dello storico
GIORNI_ANNO_PIENO = 360       # un anno vale se ha almeno 360 giorni con la radiazione
NOTA_STIMA = "Stima indicativa, non sostituisce un calcolo di producibilità."
FONTE_ERA5 = ("Elaborazione EuGEnio su dati Open-Meteo.com (ERA5/Copernicus corretto verso ICON), CC BY 4.0: storico "
              "giornaliero del comune")
# fasce di pendenza (10/12/2026, richiesta di Paolo): confini fissi; si aggiungono quelli delle soglie scelte
FASCE_PENDENZA = (5.0, 10.0, 15.0, 20.0)
PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc"
FONTE_PVGIS = ("PVGIS © Unione europea, Joint Research Centre (JRC) – Photovoltaic Geographical Information System; "
               "riuso con citazione (decisione 2011/833/UE)")

_copia: OrderedDict = OrderedDict()
_blocco = threading.Lock()


# ---------------------------------------------------------------------------------------------- aggancio al server
def _servizio(nome: str):
    """Modulo `servizio.<nome>` della fase 4 se importabile (nell'api), altrimenti None."""
    try:
        import importlib
        return importlib.import_module(f"servizio.{nome}")
    except Exception:              # noqa: BLE001 - sull'host senza fastapi o senza servizio
        return None


def quote_server(punti: list[tuple[float, float]], fonti: list) -> list[float | None]:
    T = _servizio("terreno")
    if T is None:
        raise RuntimeError("DTM del server non raggiungibile da qui (servizio.terreno non importabile)")
    return T.quote_punti(punti, ripiego=True, fonti=fonti)


# ---------------------------------------------------------------------------------------------- terreno
def griglia(terreno, punti_max: int = PUNTI_MAX, passo_min: float = PASSO_MIN_M):
    """Griglia regolare in EPSG:3035 sul riquadro del terreno (con un passo di margine): (xs, ys, passo, dentro, lonlat).
    Righe da sud a nord, colonne da ovest a est. `dentro`: maschera dei punti nel terreno."""
    t = in_metri(terreno)
    a = max(t.area, 1.0)
    passo = max(passo_min, math.sqrt(a / punti_max))
    o, s, e, n = t.bounds
    xs = np.arange(o - passo / 2, e + passo, passo)
    ys = np.arange(s - passo / 2, n + passo, passo)
    # riquadri molto allungati: il riquadro può avere più punti del terreno, si allarga il passo finché si sta nel limite
    while len(xs) * len(ys) > 4 * punti_max:
        passo *= 1.25
        xs = np.arange(o - passo / 2, e + passo, passo)
        ys = np.arange(s - passo / 2, n + passo, passo)
    X, Y = np.meshgrid(xs, ys)
    dentro = shapely.contains_xy(t, X, Y)
    if not dentro.any():                         # terreno più stretto del passo: il punto più vicino al centro
        c = t.representative_point()
        i, j = int(np.argmin(np.abs(ys - c.y))), int(np.argmin(np.abs(xs - c.x)))
        dentro[i, j] = True
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    lon, lat = tr.transform(X.ravel(), Y.ravel())
    return xs, ys, passo, dentro, list(zip(lon.tolist(), lat.tolist()))


def pendenza_esposizione(z: np.ndarray, passo: float) -> tuple[np.ndarray, np.ndarray]:
    """Pendenza (%) ed esposizione (gradi da nord in senso orario, direzione verso cui scende il versante) da una griglia
    di quote con righe da sud a nord. Differenze centrali (np.gradient): NaN dove manca una quota vicina."""
    dzdy, dzdx = np.gradient(z, passo)
    pend = np.hypot(dzdx, dzdy) * 100.0
    espo = (np.degrees(np.arctan2(-dzdx, -dzdy)) + 360.0) % 360.0
    return pend, espo


def analisi_terreno(terreno, quote=None, soglia: float = SOGLIA_PENDENZA, altre_soglie=()) -> dict:
    """Quota, pendenza ed esposizione del terreno. `quote(punti, fonti)` → quote in m (None dove manca); predefinita
    quella del server (servizio.terreno). Superfici stimate dalla quota di punti della griglia × superficie.
    `per_soglia`: {soglia: {"quota", "area_m2", "_geom"}} per `soglia` e `altre_soglie` (una sola lettura del DTM)."""
    quote = quote or quote_server
    xs, ys, passo, dentro, punti = griglia(terreno)
    fonti: list = []
    try:
        q = quote(punti, fonti)
    except Exception as e:          # noqa: BLE001
        return {"disponibile": False, "nota": f"quote del terreno non lette: {e}"[:200]}
    z = np.array([np.nan if v is None else float(v) for v in q], dtype="float64").reshape(len(ys), len(xs))
    pend, espo = pendenza_esposizione(z, passo)
    m = dentro & np.isfinite(z)
    mp = dentro & np.isfinite(pend)
    if not m.any():
        return {"disponibile": False, "nota": "nessuna quota del DTM sul terreno"}
    sup = float(in_metri(terreno).area)
    n = int(mp.sum()) or 1
    p = pend[mp]
    e = espo[mp]
    nord = ((e >= NORD[0]) | (e < NORD[1])) & (p > PENDENZA_ESPOSIZIONE)
    ripido = p > soglia
    zz = z[m]
    fonte = "dtm" if "dtm" in fonti else "copernicus" if "copernicus" in fonti else ""
    out = {
        "disponibile": True, "punti": int(m.sum()), "passo_m": round(passo, 1),
        "quota_min_m": round(float(zz.min()), 1), "quota_media_m": round(float(zz.mean()), 1),
        "quota_max_m": round(float(zz.max()), 1),
        "pendenza_media_pct": round(float(p.mean()), 1) if p.size else None,
        "pendenza_p90_pct": round(float(np.percentile(p, 90)), 1) if p.size else None,
        "soglia_pendenza_pct": soglia,
        "quota_pendenza_oltre": round(float(ripido.sum()) / n, 4),
        "area_pendenza_oltre_m2": round(sup * float(ripido.sum()) / n, 1),
        "quota_esposta_nord": round(float(nord.sum()) / n, 4),
        "area_esposta_nord_m2": round(sup * float(nord.sum()) / n, 1),
        "quota_nord_ripida": round(float((nord & ripido).sum()) / n, 4),
        "esposizione_prevalente": _prevalente(e[p > PENDENZA_ESPOSIZIONE]),
        "fonte_quote": fonte,
        "nota": ("Pendenze dal DTM a 5 m (regionale o HR-DTM-5m CNR-IRPI) su una griglia di " f"{round(passo)} m."
                 if fonte == "dtm" else
                 "Pendenze indicative dal Copernicus DEM a 90 m: il DTM a 5 m non era disponibile per questo terreno."),
    }
    # parti ripide (per la mappa e per l'analisi): celle della griglia sopra la soglia, unite
    t_m = in_metri(terreno)
    out["per_soglia"] = {}
    for sg in dict.fromkeys([float(soglia), *map(float, altre_soglie)]):
        rip = p > sg
        celle = [shapely.box(xs[j] - passo / 2, ys[i] - passo / 2, xs[j] + passo / 2, ys[i] + passo / 2)
                 for i, j in zip(*np.nonzero(mp & (pend > sg)))]
        out["per_soglia"][sg] = {"quota": round(float(rip.sum()) / n, 4), "area_m2": round(sup * float(rip.sum()) / n, 1),
                                 "_geom": in_gradi(shapely.union_all(celle).intersection(t_m)) if celle else None}
    if out["per_soglia"][float(soglia)]["_geom"] is not None:
        out["_geom_ripida"] = out["per_soglia"][float(soglia)]["_geom"]
    # fasce di pendenza (10/12/2026): pendenze dei punti della griglia, per ripartire la superficie con qualunque confine
    # senza rileggere il DTM (chiavi private: non escono dall'analisi)
    out["_pendenze"] = p.astype("float32")
    out["_superficie_m2"] = sup
    out["fasce_pendenza"] = fasce_pendenza(p, sup, (float(soglia), *map(float, altre_soglie)))
    return out


def confini_fasce(soglie=()) -> list[float]:
    """Confini delle fasce di pendenza (%): 5, 10, 15, 20 e le soglie scelte (comprese tra 0 e 100, escluse)."""
    return sorted({*FASCE_PENDENZA, *(round(float(x), 2) for x in soglie if x is not None and 0 < float(x) < 100)})


def _pct(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def fasce_pendenza(pendenze, superficie_m2: float, soglie=()) -> list[dict]:
    """Superficie del terreno per fasce di pendenza: [{da, a, etichetta, quota, area_m2, ettari}], da 0 alla prima
    soglia, …, oltre l'ultima (a = None). Una fascia (da, a] comprende le pendenze maggiori di `da` fino ad `a` compreso,
    come la parte ripida (`pendenza > soglia`): la somma delle fasce oltre una soglia è la parte oltre quella soglia."""
    p = np.asarray(pendenze, dtype="float64")
    p = p[np.isfinite(p)]
    n = p.size or 1
    c = confini_fasce(soglie)
    out = []
    for lo, hi in zip([0.0, *c], [*c, None]):
        sopra = (p >= lo) if lo == 0 else (p > lo)
        m = sopra if hi is None else sopra & (p <= hi)
        q = float(m.sum()) / n if p.size else 0.0
        et = f"oltre {_pct(lo)} %" if hi is None else f"{_pct(lo)}–{_pct(hi)} %"
        out.append({"da": lo, "a": hi, "etichetta": et, "quota": round(q, 4), "area_m2": round(superficie_m2 * q, 1),
                    "ettari": round(superficie_m2 * q / 10000, 4)})
    return out


SETTORI = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]


def _prevalente(e: np.ndarray) -> str | None:
    if e.size == 0:
        return "pianeggiante"
    k = np.bincount(((e + 22.5) // 45).astype(int) % 8, minlength=8)
    return SETTORI[int(k.argmax())]


def terreno_in_copia(terreno, quote=None, soglia: float = SOGLIA_PENDENZA, altre_soglie=()) -> dict:
    """analisi_terreno con una piccola copia in memoria (valuta e producibilita la chiedono entrambe)."""
    k = (terreno.wkb, float(soglia), tuple(float(x) for x in altre_soglie))
    with _blocco:
        if k in _copia:
            _copia.move_to_end(k)
            return _copia[k]
    r = analisi_terreno(terreno, quote, soglia, altre_soglie)
    with _blocco:
        _copia[k] = r
        while len(_copia) > 32:
            _copia.popitem(last=False)
    return r


# ---------------------------------------------------------------------------------------------- producibilità
def parametri_pvgis(lat: float, lon: float, orizzonte: list[float] | None = None) -> dict:
    p = {"lat": round(lat, 4), "lon": round(lon, 4), "peakpower": 1, "loss": PERDITE, "optimalangles": 1,
         "mountingplace": "free", "outputformat": "json", "usehorizon": 1}
    if orizzonte:
        p["userhorizon"] = ",".join(f"{x:g}" for x in orizzonte)
    return p


def _pvcalc(p: dict, tentativi: int = 2, pausa_s: float = 2.0) -> dict:
    """PVGIS con la copia su disco e il ritmo del server (servizio.pvgis); sull'host, chiamata diretta. Un secondo
    tentativo dopo un errore di rete (tappa 1, 01/12/2026: un «connection reset» isolato di PVGIS faceva cadere la
    producibilità sulla stima per latitudine)."""
    import time

    import httpx
    P = _servizio("pvgis")
    for i in range(tentativi):
        try:
            if P is not None:
                return P.pvcalc(p)
            with httpx.Client(timeout=40, headers={"User-Agent": "EuGEnio/1.0 (+https://eugenio.statocritico.it)"}) as c:
                r = c.get(PVGIS_URL, params=p)
            r.raise_for_status()
            return r.json()
        except httpx.TransportError:
            if i + 1 >= tentativi:
                raise
            log.info("sole: PVGIS non ha risposto, nuovo tentativo tra %g s", pausa_s)
            time.sleep(pausa_s)
    raise RuntimeError("PVGIS: nessun tentativo")


def _orizzonte(lat: float, lon: float) -> list[float] | None:
    O, P = _servizio("orizzonte"), _servizio("pvgis")
    if O is None or P is None:
        return None
    try:
        return P.riduci_orizzonte(O.calcola(lat, lon, h=1.0, direzioni=72)["angoli"])
    except Exception as e:          # noqa: BLE001 - DEM non raggiungibile: si usa l'orizzonte di PVGIS
        log.info("sole: orizzonte EuGEnio non calcolato (%s)", e)
        return None


def da_pvgis(d: dict) -> dict:
    o = d.get("outputs", {})
    tot = (o.get("totals") or {}).get("fixed", {})
    ms = ((d.get("inputs") or {}).get("mounting_system") or {}).get("fixed", {})
    md = (d.get("inputs") or {}).get("meteo_data", {})
    az = (ms.get("azimuth") or {}).get("value")
    return {"kwh_kwp": round(float(tot["E_y"]), 1),
            "kwh_kwp_mensili": [round(float(m.get("E_m", 0)), 1) for m in (o.get("monthly") or {}).get("fixed", [])],
            "irradiazione_piano_kwh_m2": tot.get("H(i)_y"), "perdite_totali_pct": tot.get("l_total"),
            "variabilita_annua_kwh_kwp": tot.get("SD_y"),
            "inclinazione": (ms.get("slope") or {}).get("value"),
            "orientamento": None if az is None else round((float(az) + 180) % 360, 1),   # gradi da nord, 180 = sud
            "banca_dati": md.get("radiation_db"), "anni": [md.get("year_min"), md.get("year_max")],
            "orizzonte": md.get("horizon_db")}


def da_clima(istat: str) -> dict | None:
    """Ripiego: radiazione globale orizzontale media annua dell'archivio orario del comune (servizio.meteo)."""
    M = _servizio("meteo")
    if M is None or not istat:
        return None
    o = M.storico_orario(istat)
    if o is None or len(o) == 0 or "shortwave_radiation" not in o:
        return None
    o = o.dropna(subset=["shortwave_radiation"])
    anni = o["time"].dt.year
    pieni = [a for a, n in anni.value_counts().items() if n >= 8700]
    if not pieni:
        return None
    ghi = float(o[anni.isin(pieni)]["shortwave_radiation"].sum()) / 1000.0 / len(pieni)     # kWh/m² medi all'anno
    return {"kwh_kwp": round(ghi * KWH_KWP_PER_KWH_M2 * COEFF_VETRO_POCO_SOLE, 1), "ghi_kwh_m2": round(ghi, 1), "anni": [min(pieni), max(pieni)],
            "metodo": f"stima dalla radiazione globale orizzontale del comune × {KWH_KWP_PER_KWH_M2 * COEFF_VETRO_POCO_SOLE:.2f} (PVGIS non "
                      "disponibile)", "fonte": "Elaborazione EuGEnio su dati Open-Meteo.com (ERA5/ICON), CC BY 4.0"}


# ---------------------------------------------------------------------------------------------- producibilità dallo storico
def declinazione(giorno: np.ndarray) -> np.ndarray:
    """Declinazione solare (radianti) del giorno dell'anno (Cooper, 1969)."""
    return np.radians(23.45 * np.sin(np.radians(360.0 * (284 + giorno) / 365.0)))


def piano_giornaliero(h: np.ndarray, hd: np.ndarray | None, giorno: np.ndarray, lat: float,
                      inclinazione: float = INCLINAZIONE, albedo: float = ALBEDO) -> tuple[np.ndarray, np.ndarray]:
    """Radiazione giornaliera sul piano dei moduli rivolti a sud (kWh/m²) dalla globale `h` e dalla diffusa `hd`
    orizzontali del giorno: modello isotropo di Liu e Jordan con il rapporto giornaliero della diretta di Klein (1977)
    (Duffie e Beckman, Solar Engineering of Thermal Processes, § 2.19). Senza la diffusa, la frazione diffusa giornaliera
    di Erbs (1982) dall'indice di serenità. Restituisce (radiazione sul piano, ore di sole astronomiche)."""
    phi, beta = math.radians(lat), math.radians(inclinazione)
    d = declinazione(giorno)
    ws = np.arccos(np.clip(-math.tan(phi) * np.tan(d), -1, 1))
    ws2 = np.minimum(ws, np.arccos(np.clip(-math.tan(phi - beta) * np.tan(d), -1, 1)))
    num = math.cos(phi - beta) * np.cos(d) * np.sin(ws2) + ws2 * math.sin(phi - beta) * np.sin(d)
    den = math.cos(phi) * np.cos(d) * np.sin(ws) + ws * math.sin(phi) * np.sin(d)
    rb = np.where(den > 1e-6, num / np.where(den > 1e-6, den, 1), 0.0).clip(0, None)
    h = np.asarray(h, dtype="float64")
    if hd is None or np.all(~np.isfinite(hd)):
        h0 = 24 / math.pi * 1.367 * (1 + 0.033 * np.cos(np.radians(360 * giorno / 365))) * den     # kWh/m² fuori atmosfera
        kt = np.where(h0 > 0, h / np.where(h0 > 0, h0, 1), 0).clip(0, 1)
        fd = np.where(kt < 0.715, 1 - 0.2727 * kt + 2.4495 * kt ** 2 - 11.9514 * kt ** 3 + 9.3879 * kt ** 4, 0.143)
        hd = h * fd
    hd = np.minimum(np.nan_to_num(np.asarray(hd, dtype="float64"), nan=0.0), h).clip(0, None)
    ht = (h - hd) * rb + hd * (1 + math.cos(beta)) / 2 + h * albedo * (1 - math.cos(beta)) / 2
    return ht.clip(0, None), 2 * np.degrees(ws) / 15.0


def da_era5(istat: str, lat: float, anni: int = ANNI_MEDIA, giornaliero=None) -> dict | None:
    """Producibilità specifica (kWh/kWp all'anno) dallo storico giornaliero del comune sul server: media degli ultimi
    `anni` anni completi, moduli fissi a 30° verso sud, perdite 14 %, correzione per la temperatura delle celle (NOCT) con
    la temperatura media delle ore di luce stimata da media e massima del giorno. None se lo storico non c'è.
    `giornaliero`: DataFrame (data, rad_globale_kwh_m2, rad_diffusa_kwh_m2, t_media, t_max) per le prove."""
    import pandas as pd
    g = giornaliero
    if g is None:
        M = _servizio("meteo")
        if M is None or not istat:
            return None
        try:
            g = M.storico_giornaliero(str(istat))
        except (FileNotFoundError, KeyError, ValueError, OSError):
            return None
    if g is None or len(g) == 0 or "rad_globale_kwh_m2" not in g:
        return None
    g = g.dropna(subset=["rad_globale_kwh_m2"]).copy()
    t = pd.to_datetime(g["data"])
    g["_anno"], g["_giorno"], g["_mese"] = t.dt.year.values, t.dt.day_of_year.values, t.dt.month.values
    conta = g.groupby("_anno").size()
    pieni = sorted(int(a) for a, n in conta.items() if n >= GIORNI_ANNO_PIENO)[-anni:]
    if not pieni:
        return None
    g = g[g["_anno"].isin(pieni)]
    h = g["rad_globale_kwh_m2"].to_numpy("float64")
    hd = g["rad_diffusa_kwh_m2"].to_numpy("float64") if "rad_diffusa_kwh_m2" in g else None
    ht, ore = piano_giornaliero(h, hd, g["_giorno"].to_numpy("float64"), lat)
    tm = g["t_media"].to_numpy("float64") if "t_media" in g else np.full(len(g), 15.0)
    tx = g["t_max"].to_numpy("float64") if "t_max" in g else tm
    ta = np.where(np.isfinite(tx), (np.nan_to_num(tm, nan=15.0) + tx) / 2, np.nan_to_num(tm, nan=15.0))
    g_media = np.where(ore > 0, ht * 1000 / np.where(ore > 0, ore, 1), 0.0)          # W/m² medi sul piano, ore di luce
    tc = ta + g_media * (NOCT - 20) / 800
    e = ht * (1 + GAMMA * (tc - 25)) * (1 - PERDITE / 100) * COEFF_VETRO_POCO_SOLE
    g["_e"], g["_h"], g["_ht"] = e.clip(0, None), h, ht
    per_anno = g.groupby("_anno").agg(e=("_e", "sum"), h=("_h", "sum"), ht=("_ht", "sum"), n=("_e", "size"))
    # anni con qualche giorno mancante: riportati a 365 giorni (la media dei giorni con dato × 365)
    fatt = 365.0 / per_anno["n"]
    kwh = per_anno["e"] * fatt
    mesi = g.groupby(["_anno", "_mese"])["_e"].sum().groupby("_mese").mean()
    return {"kwh_kwp": round(float(kwh.mean()), 1),
            "kwh_kwp_mensili": [round(float(mesi.get(m, 0.0)), 1) for m in range(1, 13)],
            "kwh_kwp_annui": {str(a): round(float(v), 1) for a, v in kwh.items()},
            "variabilita_annua_kwh_kwp": round(float(kwh.std(ddof=0)), 1) if len(kwh) > 1 else None,
            "ghi_kwh_m2": round(float((per_anno["h"] * fatt).mean()), 1),
            "irradiazione_piano_kwh_m2": round(float((per_anno["ht"] * fatt).mean()), 1),
            "inclinazione": INCLINAZIONE, "orientamento": ORIENTAMENTO, "perdite_pct": PERDITE,
            "anni": [min(pieni), max(pieni)], "n_anni": len(pieni),
            "banca_dati": "ERA5 corretto verso ICON (storico giornaliero del comune sul server)",
            "metodo": (f"storico meteo del comune sul server (ERA5), media di {len(pieni)} "
                       f"{'anno' if len(pieni) == 1 else 'anni'} ({min(pieni)}–{max(pieni)}); impianto fisso a terra, moduli "
                       f"a {INCLINAZIONE:g}° verso sud, perdite di sistema {PERDITE:g} %, temperatura delle celle con NOCT "
                       f"{NOCT:g} °C e −{abs(GAMMA) * 100:.2f}".replace(".", ",") + " %/°C, riflessione del vetro, spettro e poco sole "
                       f"come PVGIS (coefficiente {str(COEFF_VETRO_POCO_SOLE).replace('.', ',')}); "
                       "piano dei moduli con il modello isotropo di Liu e Jordan su valori giornalieri"),
            "fonte": FONTE_ERA5, "fonti": [{"testo": FONTE_ERA5, "licenza": "CC BY 4.0"}]}


def producibilita(terreno, ctx: dict, pvcalc=None, orizzonte=None, clima=None, quote=None, era5=None) -> dict | None:
    """Oggetto «sole» del § 5. Prima lo storico giornaliero del comune sul server (ERA5, ultimi 10 anni: `da_era5`), poi
    PVGIS, poi la radiazione oraria del comune; None se nessuno risponde (l'analisi usa allora la stima per latitudine).
    Sempre con la nota «stima indicativa, non sostituisce un calcolo di producibilità»."""
    c = terreno.representative_point() if not ctx.get("centroide") else shapely.Point(*ctx["centroide"])
    lat, lon = c.y, c.x
    potenza = float(ctx.get("potenza_kwp") or 0)
    pvcalc = pvcalc or _pvcalc
    orizzonte = orizzonte if orizzonte is not None else _orizzonte
    out: dict | None = None
    try:
        out = (era5 or da_era5)(ctx.get("comune_istat") or "", lat)
    except Exception as e:          # noqa: BLE001 - storico illeggibile: si passa a PVGIS
        log.warning("sole: storico del comune non letto (%s)", e)
        out = None
    if not out or not out.get("kwh_kwp"):
        out = None
        try:
            oz = orizzonte(lat, lon) if callable(orizzonte) else orizzonte
            d = pvcalc(parametri_pvgis(lat, lon, oz))
            out = {**da_pvgis(d), "metodo": "PVGIS (lo storico meteo del comune non è sul server), impianto fisso a terra "
                                            f"con inclinazione e orientamento ottimali, perdite {PERDITE:g} %"
                                            + (", orizzonte lontano di EuGEnio" if oz else ""),
                   "perdite_pct": PERDITE, "fonte": FONTE_PVGIS,
                   "fonti": [{"testo": FONTE_PVGIS, "licenza": "riuso con citazione"}]}
        except Exception as e:          # noqa: BLE001 - PVGIS giù o troppo richiesto: ripiego sul clima del comune
            log.warning("sole: PVGIS non disponibile (%s)", e)
            try:
                out = (clima or da_clima)(ctx.get("comune_istat") or "")
            except Exception as e2:     # noqa: BLE001
                log.warning("sole: clima del comune non letto (%s)", e2)
                out = None
    if not out or not out.get("kwh_kwp"):
        return None
    out["potenza_riferimento_kwp"] = potenza
    out["mwh_anno"] = round(potenza * out["kwh_kwp"] / 1000, 1)
    out.setdefault("nota", NOTA_STIMA)
    sn, sp = soglie_pendenza(ctx)
    t = terreno_in_copia(terreno, quote, sn, (sp,))
    out["terreno"] = {k: v for k, v in t.items() if not k.startswith("_") and k != "per_soglia"}
    return out


# ---------------------------------------------------------------------------------------------- esiti
def miei_strati(strati: list[dict] | None = None) -> list[dict]:
    return [s for s in (strati if strati is not None else registro()) if s["modulo"] == MODULO]


SOGLIA_PRUDENTE = 15.0       # % : lettura «prudente» (decisione del 30/11, 21:31)


def soglie_pendenza(ctx: dict | None = None, strati: list[dict] | None = None) -> tuple[float, float]:
    """(soglia «norma», soglia «prudente») in %: ctx["soglia_pendenza_pct"] se c'è (scelta dell'utente, vale per tutte e
    due le letture), altrimenti `soglia_pct` e `soglia_pct_prudente` dello strato pendenza_area_utile nel registro
    (20 % e 15 %)."""
    def num(v, d):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return d
        return v if 0 < v < 1000 else d
    v = (ctx or {}).get("soglia_pendenza_pct")
    if v is not None and num(v, None) is not None:
        return num(v, SOGLIA_PENDENZA), num(v, SOGLIA_PENDENZA)
    s = next((x for x in miei_strati(strati) if x["id"] == "pendenza_area_utile"), {})
    return num(s.get("soglia_pct"), SOGLIA_PENDENZA), num(s.get("soglia_pct_prudente"), SOGLIA_PRUDENTE)


def soglia_pendenza(ctx: dict | None = None, strati: list[dict] | None = None) -> float:
    """Soglia della lettura «norma» (vedi soglie_pendenza)."""
    return soglie_pendenza(ctx, strati)[0]


def pendenza(terreno, ctx: dict, quote=None, strati: list[dict] | None = None) -> dict:
    """Quota e pendenza del terreno con la superficie per fasce di pendenza (10/12/2026, richiesta di Paolo): chiave
    «pendenza» della risposta dell'analisi, per la pagina e la relazione. Stessa lettura del DTM degli esiti di pendenza
    (copia in memoria). Le fasce hanno i confini 5, 10, 15, 20 % e quelli delle soglie scelte, così la parte oltre la soglia
    di ciascuna lettura è una somma di fasce (`oltre_norma`, `oltre_prudente`, `oltre_lettura`)."""
    sn, sp = soglie_pendenza(ctx, strati)
    t = terreno_in_copia(terreno, quote, sn, (sp,))
    s = next((x for x in miei_strati(strati) if x["id"] == "pendenza_area_utile"), {})
    att = s.get("attribuzione") or "HR-DTM-5m – CNR-IRPI (CC BY 4.0); DTM regionali; Copernicus DEM GLO-90"
    base = {"fonte": s.get("fonte") or "DTM del server", "licenza": s.get("licenza") or "CC BY 4.0", "attribuzione": att}
    if not t.get("disponibile"):
        return {"disponibile": False, "nota": t.get("nota") or "quote del terreno non disponibili", **base}
    lettura = ctx.get("lettura") or "prudente"
    # soglie mostrate: quelle scelte dall'utente (ctx dell'analisi) se ci sono, altrimenti quelle applicate dal calcolo
    un = float(ctx.get("soglia_pendenza_pct") or ctx.get("soglia_pendenza_norma_pct") or sn)
    up = float(ctx.get("soglia_pendenza_pct") or ctx.get("soglia_pendenza_prudente_pct") or sp)
    sl = un if lettura == "norma" else up
    p = t.get("_pendenze")
    sup = float(t.get("_superficie_m2") or 0)
    fasce = fasce_pendenza(p, sup, (un, up)) if p is not None else list(t.get("fasce_pendenza") or [])
    for f in fasce:
        f["oltre_norma"] = f["da"] >= un
        f["oltre_prudente"] = f["da"] >= up
        f["oltre_lettura"] = f["da"] >= sl

    def somma(chiave):
        return round(sum(f["area_m2"] for f in fasce if f[chiave]), 1), round(sum(f["quota"] for f in fasce if f[chiave]), 4)
    an, qn = somma("oltre_norma")
    ap, qp = somma("oltre_prudente")
    return {"disponibile": True, **base, "quota_media_m": t.get("quota_media_m"), "quota_min_m": t.get("quota_min_m"),
            "quota_max_m": t.get("quota_max_m"), "pendenza_media_pct": t.get("pendenza_media_pct"),
            "pendenza_p90_pct": t.get("pendenza_p90_pct"), "esposizione_prevalente": t.get("esposizione_prevalente"),
            "superficie_m2": round(sup, 1), "fasce": fasce, "lettura": lettura,
            "soglia_norma_pct": un, "soglia_prudente_pct": up, "soglia_lettura_pct": sl,
            "oltre_norma_m2": an, "oltre_norma_quota": qn, "oltre_prudente_m2": ap, "oltre_prudente_quota": qp,
            "oltre_lettura_m2": an if lettura == "norma" else ap, "oltre_lettura_quota": qn if lettura == "norma" else qp,
            "passo_m": t.get("passo_m"), "punti": t.get("punti"), "fonte_quote": t.get("fonte_quote"),
            "nota": (t.get("nota") or "") + " Superfici per fascia stimate dalla quota di punti della griglia."}


def valuta(terreno, ctx: dict, quote=None) -> list[dict]:
    """Esiti (§ 4) «pendenza_forte» (informa: pendenza media, 90° percentile, quota oltre la soglia),
    «pendenza_area_utile» (esclude: parte del terreno oltre la soglia, con `_geom` per l'area utile) ed
    «esposizione_nord» (segnala: quota esposta da NO a NE con pendenza > 5 %). Con `effetto_prudente` dal registro."""
    sn, sp = soglie_pendenza(ctx)
    t = terreno_in_copia(terreno, quote, sn, (sp,))
    out = []
    for s in miei_strati():
        if not t.get("disponibile"):
            out.append(letture(esito_vuoto(s, "non_disponibile", t.get("nota", "")), s))
            continue
        e = esito_vuoto(s, "nessuna", t.get("nota", ""), {"anno": ""})
        sg = f"{t['soglia_pendenza_pct']:g}"
        geom = None
        if s["id"] == "pendenza_forte":
            q, a = t["quota_pendenza_oltre"], t["area_pendenza_oltre_m2"]
            testo = (f"pendenza media {t['pendenza_media_pct']} %, 90° percentile {t['pendenza_p90_pct']} %; "
                     f"oltre il {sg} %: {round(100 * q)} % del terreno")
            el = [{"nome": f"Pendenza oltre il {sg} %", "tipo": "pendenza", "distanza_m": 0.0, "area_m2": a}]
        elif s["id"] == "pendenza_area_utile":
            n_, p_ = t["per_soglia"][sn], t["per_soglia"][sp]
            q, a = n_["quota"], n_["area_m2"]
            testo = (f"parte con pendenza oltre il {sn:g} % (lettura «norma»): {round(100 * q)} % del terreno "
                     f"({round(a)} m²); oltre il {sp:g} % (lettura «prudente»): {round(100 * p_['quota'])} % "
                     f"({round(p_['area_m2'])} m²); tolta dall'area utile (criterio tecnico)")
            el = [{"nome": f"Pendenza oltre il {sn:g} %", "tipo": "pendenza", "distanza_m": 0.0, "area_m2": a}]
            geom = n_["_geom"]
            e["letture"] = {"norma": {"effetto": s["effetto"], "soglia_pct": sn, "esclusa_m2": a, "quota_esclusa": q},
                            "prudente": {"effetto": s.get("effetto_prudente") or s["effetto"], "soglia_pct": sp,
                                         "esclusa_m2": p_["area_m2"], "quota_esclusa": p_["quota"]}}
            if p_["_geom"] is not None and not p_["_geom"].is_empty:
                e["_geom_prudente"] = p_["_geom"]           # proposta per l'analisi (E): area utile «prudente»
            if p_["quota"] > 0 and q == 0:                   # ripido solo per la lettura «prudente»
                e.update(esito="interferenza", distanza_m=0.0, quota=0.0, area_m2=0.0, elementi=[
                    {"nome": f"Pendenza oltre il {sp:g} %", "tipo": "pendenza", "distanza_m": 0.0,
                     "area_m2": p_["area_m2"]}])
        elif s["id"] == "esposizione_nord":
            q, a = t["quota_esposta_nord"], t["area_esposta_nord_m2"]
            testo = (f"esposizione prevalente {t['esposizione_prevalente']}; versanti esposti a nord (NO–NE, pendenza "
                     f"> {PENDENZA_ESPOSIZIONE:g} %): {round(100 * q)} % del terreno, di cui ripidi "
                     f"{round(100 * t['quota_nord_ripida'])} %")
            el = [{"nome": "Versanti esposti a nord", "tipo": "esposizione", "distanza_m": 0.0, "area_m2": a}]
        else:
            continue
        e["nota"] = f"{testo}. {t.get('nota', '')}".strip()
        # l'area da togliere conta anche se piccola; le statistiche e l'esposizione si segnalano oltre QUOTA_SEGNALA
        if (q > 0 and s["id"] == "pendenza_area_utile") or q >= QUOTA_SEGNALA:
            e.update(esito="interferenza", quota=q, area_m2=a, distanza_m=0.0, elementi=el)
            if geom is not None and not geom.is_empty:
                e["_geom"] = geom
        out.append(letture(e, s))
    return out
