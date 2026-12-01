"""Gruppo «sole» (agente B, 30/11/2026): terreno (quota, pendenza, esposizione) e producibilità attesa.

Niente dati nuovi: si riusa quello che il server ha già (fase 4, `servizio/`):
  * **quote** dal DTM con `servizio.terreno.quote_punti(punti, ripiego=True)`, cioè lo stesso ordine delle tessere 3D:
    DTM regionali del server → HR-DTM-5m nazionale del CNR-IRPI letto a distanza da Zenodo → Copernicus DEM 90 m.
    Qui solo la griglia di punti sul terreno e il calcolo di pendenza ed esposizione (nessuna logica dei DTM ripetuta);
  * **producibilità** con PVGIS (JRC) tramite `servizio.pvgis.pvcalc` (copia su disco, ritmo per tutto il sito):
    impianto fisso a terra con inclinazione e orientamento ottimali, perdite 14 %, orizzonte del DEM di PVGIS e, se c'è,
    l'orizzonte lontano di EuGEnio (`servizio.orizzonte.calcola`, Copernicus DEM 90 m, fino a 25 km);
  * **ripiego** se PVGIS non risponde: radiazione globale orizzontale annua dell'archivio orario del comune (ERA5/ICON,
    `servizio.meteo.storico_orario`) × 0,90 kWh/kWp per kWh/m² (rapporto tipico PVGIS in Italia per un impianto fisso
    ottimale: guadagno del piano inclinato ~1,15 × rendimento complessivo ~0,78), dichiarato nel risultato.

Funzioni per l'analisi (agente E):
  * `producibilita(terreno, ctx) -> dict` l'oggetto «sole» del § 5: kwh_kwp, mwh_anno alla potenza di riferimento,
    mensili, angoli ottimali, metodo, fonte, e «terreno» (quota, pendenza, esposizione);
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
KWH_KWP_PER_KWH_M2 = 0.90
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
    return {"kwh_kwp": round(ghi * KWH_KWP_PER_KWH_M2, 1), "ghi_kwh_m2": round(ghi, 1), "anni": [min(pieni), max(pieni)],
            "metodo": f"stima dalla radiazione globale orizzontale del comune × {KWH_KWP_PER_KWH_M2} (PVGIS non "
                      "disponibile)", "fonte": "Elaborazione EuGEnio su dati Open-Meteo.com (ERA5/ICON), CC BY 4.0"}


def producibilita(terreno, ctx: dict, pvcalc=None, orizzonte=None, clima=None, quote=None) -> dict | None:
    """Oggetto «sole» del § 5. None se né PVGIS né il clima del comune rispondono (l'analisi usa allora la sua stima)."""
    c = terreno.representative_point() if not ctx.get("centroide") else shapely.Point(*ctx["centroide"])
    lat, lon = c.y, c.x
    potenza = float(ctx.get("potenza_kwp") or 0)
    pvcalc = pvcalc or _pvcalc
    orizzonte = orizzonte if orizzonte is not None else _orizzonte
    out: dict | None = None
    try:
        oz = orizzonte(lat, lon) if callable(orizzonte) else orizzonte
        d = pvcalc(parametri_pvgis(lat, lon, oz))
        out = {**da_pvgis(d), "metodo": "PVGIS, impianto fisso a terra con inclinazione e orientamento ottimali, "
                                        f"perdite {PERDITE:g} %" + (", orizzonte lontano di EuGEnio" if oz else ""),
               "fonte": FONTE_PVGIS, "fonti": [{"testo": FONTE_PVGIS, "licenza": "riuso con citazione"}]}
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
