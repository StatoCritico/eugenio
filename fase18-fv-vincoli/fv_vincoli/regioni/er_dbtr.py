"""DBTR dell'Emilia-Romagna interrogato dal vivo, punto per punto (tappa 3a, 01/12/2026).

Il Database topografico regionale (CC BY 4.0) ha strade con la classifica del Codice della strada, ferrovie, cimiteri,
aeroporti e linee elettriche aeree oltre 20 kV, ma si legge solo dal **WMS** (il WFS risponde 401, lo scarico chiede le
credenziali: ricerca ER_3). Il GetFeatureInfo dà gli attributi **senza geometria**. Per ogni strato, al momento
dell'analisi:

1. GetMap in EPSG:25832 del riquadro del terreno allargato (PNG trasparente, ~1 m per pixel, al più 2.000 pixel per lato);
2. i pixel disegnati diventano poligoni (`rasterio.features.shapes`): la geometria è quella del disegno, precisa al passo
   dell'immagine (le linee hanno lo spessore del tratto, 1–3 m);
3. per ogni pezzo (al più `MAX_PEZZI`, dal più vicino) un GetFeatureInfo su un suo pixel dà gli attributi (classifica
   della strada, tipo di area);
4. fascia di rispetto per pezzo, aree e distanze in EPSG:3035 come `archivio.valuta_strato`.

Limiti (detti nella nota di ogni esito): geometria ricavata dall'immagine; per le strade fascia dall'asse più mezza
carreggiata indicativa, senza il perimetro del centro abitato; le linee elettriche senza tensione (DPA prudente).
Tempo: una GetMap e qualche GetFeatureInfo per strato, i cinque strati in parallelo, ~2–6 s; copia in memoria per un'ora.
La funzione che fa le richieste (`RICHIEDI`) si può sostituire nelle prove (niente rete).
"""
from __future__ import annotations

import concurrent.futures as cf
import logging
import math
import time
from pathlib import Path
from io import BytesIO

import numpy as np
import shapely
from pyproj import Transformer

from ..archivio import MAX_ELEMENTI_ESITO, esito_vuoto, in_gradi, in_metri

log = logging.getLogger(__name__)

WMS = "https://servizigis.regione.emilia-romagna.it/wms/dbtr"
AGENTE = {"User-Agent": "EuGEnio (vincoli FV a terra; https://eugenio.statocritico.it)"}
MAX_PX = 2000
MAX_PEZZI = 12
TIMEOUT = 15.0
DURATA_COPIA = 3600.0
_A25832 = Transformer.from_crs("EPSG:4326", "EPSG:25832", always_xy=True)
_DA25832 = Transformer.from_crs("EPSG:25832", "EPSG:4326", always_xy=True)
_copia: dict = {}

# classifica funzionale (Cf_es) → (lettera, fascia fuori dai centri abitati in m, mezza carreggiata indicativa in m)
CLASSI_STRADE = {"1": ("A", 60, 12), "2": ("B", 40, 9), "3": ("C", 30, 5), "4": ("D", 20, 5), "5": ("E", 20, 4),
                 "6": ("F", 20, 3)}
FASCIA_VICINALE = 10
FASCIA_IGNOTA = 20            # classifica mancante (97/98, frequente sulle comunali): come F
# Decisione di Paolo, 02/12/2026 (D13): classifica mancante → 20 m sempre, ma è un **parametro dell'utente** (come margine e
# pendenza): ctx["fascia_strade_senza_classifica_m"]. Le fasce extraurbane valgono sempre (il perimetro dei centri abitati
# non è disponibile: nota nell'allegato 2 della relazione).
CTX_FASCIA_IGNOTA = "fascia_strade_senza_classifica_m"


def fascia_ignota(ctx: dict | None) -> float:
    """Fascia delle strade senza classifica scelta dall'utente (D13), predefinita FASCIA_IGNOTA, fra 0 e 100 m."""
    v = (ctx or {}).get(CTX_FASCIA_IGNOTA)
    try:
        return max(0.0, min(100.0, float(v))) if v is not None else float(FASCIA_IGNOTA)
    except (TypeError, ValueError):
        return float(FASCIA_IGNOTA)

STRATI = {
    "er_dbtr_elettrodotti": {"layers": ["TEA_Tratta_di_elettrodotto_aereo"], "raggio": 150, "m_px": 1.0,
                             "fascia": 46.0, "fascia_prudente": 68.0, "nome": "Linea elettrica aerea oltre 20 kV"},
    "er_dbtr_strade": {"layers": ["STR_PA_Strada_percorso_analitico"], "raggio": 120, "m_px": 1.0, "strade": True,
                       "nome": "Strada"},
    "er_dbtr_ferrovie": {"layers": ["SIR_Piattaforma_di_infrastruttura_di_trasporto_su_ferro"], "raggio": 130,
                         "m_px": 1.0, "fascia": 30.0, "nome": "Ferrovia"},
    "er_dbtr_cimiteri": {"layers": ["SUB_Area_ricreativa_o_servizio"], "raggio": 400, "m_px": 2.0, "fascia": 200.0,
                         "filtro": ("Ty_sub", "8"), "nome": "Area cimiteriale"},
    "er_dbtr_aeroporti": {"layers": ["ITS_AER_Area_a_servizio_aeroportuale"], "raggio": 5000, "m_px": 10.0,
                          "fascia": 0.0, "nome": "Area aeroportuale"},
    # 18/12/2026 (agente nazionale-reticolo): reticolo idrografico del DBTR, fascia di polizia idraulica di 10 m
    # (R.D. 523/1904 art. 96 lett. f). Dentro la regione sostituisce lo strato OSM reticolo_polizia_idraulica.
    "er_dbtr_idrografia": {"layers": ["FIU_Corso_di_acqua_naturale", "CAN_Canale", "AAI_Alveo"], "raggio": 80,
                           "m_px": 1.0, "fascia": 10.0, "nome": "Corso d'acqua", "idrografia": True},
}
# classi del DBTR (Ty_e) del reticolo idrografico
TIPI_IDROGRAFIA = {"FIU": "corso d'acqua naturale", "CAN": "canale", "AAI": "alveo"}
VUOTI_DBTR = {"", "NULL", "NON ASSEGNATO", "97", "98", "99"}


def nome_corso(a: dict) -> str:
    """«Fiume Montone», «Fossa Mavone», «Scolo Riolo» da Apposi + Nome del DBTR (vuoto se mancano)."""
    parti = [str(a.get(k) or "").strip() for k in ("Apposi", "Nome")]
    parti = [x for x in parti if x.upper() not in VUOTI_DBTR]
    return " ".join(parti).title()


def richiedi_http(params: dict) -> tuple[bytes, str]:
    import httpx
    r = httpx.get(WMS, params=params, timeout=TIMEOUT, headers=AGENTE, follow_redirects=True)
    r.raise_for_status()
    return r.content, r.headers.get("content-type", "")


RICHIEDI = richiedi_http


def _a25832(g):
    return shapely.transform(g, lambda c: np.column_stack(_A25832.transform(c[:, 0], c[:, 1])))


def _da25832(g):
    return shapely.transform(g, lambda c: np.column_stack(_DA25832.transform(c[:, 0], c[:, 1])))


def riquadro(terreno, raggio: float, m_px: float) -> tuple[tuple, int, int, float]:
    """(minx, miny, maxx, maxy) in EPSG:25832, larghezza e altezza in pixel, metri per pixel (aumentati se serve per
    restare entro MAX_PX)."""
    t = _a25832(terreno)
    o, s, e, n = t.bounds
    o, s, e, n = o - raggio, s - raggio, e + raggio, n + raggio
    m = max(m_px, (e - o) / MAX_PX, (n - s) / MAX_PX)
    w, h = max(1, math.ceil((e - o) / m)), max(1, math.ceil((n - s) / m))
    return (o, n - h * m, o + w * m, n), w, h, m


def maschera_png(dati: bytes) -> np.ndarray:
    """Pixel disegnati (alfa > 0) di un PNG RGBA (o non trasparente: pixel non bianchi)."""
    try:
        from PIL import Image
        im = Image.open(BytesIO(dati))
        a = np.asarray(im.convert("RGBA"))
        return a[:, :, 3] > 0
    except ImportError:
        from rasterio.io import MemoryFile
        with MemoryFile(dati) as mf, mf.open() as d:
            a = d.read()
        return a[3] > 0 if a.shape[0] == 4 else (a[:3].min(axis=0) < 250)


def pezzi(mask: np.ndarray, bbox: tuple, m: float) -> list:
    """Poligoni (EPSG:25832) dei gruppi di pixel disegnati, uniti se si toccano."""
    from rasterio import features
    from rasterio.transform import from_origin
    if not mask.any():
        return []
    tr = from_origin(bbox[0], bbox[3], m, m)
    poli = [shapely.geometry.shape(g) for g, v in features.shapes(mask.astype(np.uint8), mask=mask, transform=tr) if v]
    u = shapely.union_all([p.buffer(m * 0.51) for p in poli])         # pixel che si toccano in diagonale
    return [p.buffer(-m * 0.5) if p.buffer(-m * 0.5).area > 0 else p for p in getattr(u, "geoms", [u])]


def pixel(p, bbox: tuple, m: float, mask: np.ndarray) -> tuple[int, int] | None:
    """Un pixel disegnato dentro il pezzo p (per il GetFeatureInfo)."""
    for q in (p.representative_point(), p.centroid):
        i, j = int((q.x - bbox[0]) / m), int((bbox[3] - q.y) / m)
        if 0 <= j < mask.shape[0] and 0 <= i < mask.shape[1] and mask[j, i]:
            return i, j
    o, s, e, n = p.bounds
    i0, i1 = max(0, int((o - bbox[0]) / m)), min(mask.shape[1], int((e - bbox[0]) / m) + 1)
    j0, j1 = max(0, int((bbox[3] - n) / m)), min(mask.shape[0], int((bbox[3] - s) / m) + 1)
    jj, ii = np.nonzero(mask[j0:j1, i0:i1])
    return (int(ii[0] + i0), int(jj[0] + j0)) if len(ii) else None


def _base(layers: list[str], bbox: tuple, w: int, h: int) -> dict:
    return {"service": "WMS", "version": "1.3.0", "layers": ",".join(layers), "styles": "", "crs": "EPSG:25832",
            "bbox": ",".join(f"{v:.2f}" for v in bbox), "width": w, "height": h}


def attributi(layers: list[str], bbox: tuple, w: int, h: int, ij: tuple[int, int]) -> list[dict]:
    import json
    p = {**_base(layers, bbox, w, h), "request": "GetFeatureInfo", "query_layers": ",".join(layers),
         "info_format": "application/geojson", "feature_count": 5, "i": ij[0], "j": ij[1]}
    dati, _tipo = RICHIEDI(p)
    try:
        d = json.loads(dati.decode("utf-8", "replace"))
    except ValueError:
        return []
    return [f.get("properties") or {} for f in d.get("features") or []]


def fascia_strada(a: dict) -> tuple[str, float, float]:
    """(descrizione, fascia, mezza carreggiata) dalla classifica del DBTR (Cf_es; St_amm 9 = vicinale)."""
    cf = str(a.get("Cf_es") or "").strip()
    amm = str(a.get("St_amm") or "").strip()
    num = str(a.get("St_num") or "").strip() if amm in ("1", "2", "3", "4") else ""     # sigla solo per A, SS, SR, SP
    nome = " ".join(x for x in (str(a.get("St_nom") or "").strip(), num) if x and x != "Null").title()
    if cf in CLASSI_STRADE:
        let, f, mezza = CLASSI_STRADE[cf]
        return f"{nome or 'strada'} (tipo {let})", float(f), float(mezza)
    if amm == "9":
        return f"{nome or 'strada vicinale'} (vicinale)", float(FASCIA_VICINALE), 2.0
    return f"{nome or 'strada'} (classifica non assegnata)", float(FASCIA_IGNOTA), 3.0


def leggi_strato(sid: str, terreno) -> list[dict]:
    """Pezzi dello strato attorno al terreno: [{"geom" (EPSG:4326), "nome", "tipo", "fascia", "fascia_prudente"}]."""
    cfg = STRATI[sid]
    bbox, w, h, m = riquadro(terreno, cfg["raggio"], cfg["m_px"])
    chiave = (sid, tuple(round(v) for v in bbox))
    x = _copia.get(chiave)
    if x and time.time() - x[0] < DURATA_COPIA:
        return x[1]
    png, tipo = RICHIEDI({**_base(cfg["layers"], bbox, w, h), "request": "GetMap", "format": "image/png",
                          "transparent": "TRUE"})
    if "image" not in tipo and not png.startswith(b"\x89PNG"):
        raise RuntimeError(f"GetMap {sid}: risposta non PNG ({png[:120]!r})")
    mask = maschera_png(png)
    t25 = _a25832(terreno)
    ps = sorted(pezzi(mask, bbox, m), key=lambda p: p.distance(t25))[:MAX_PEZZI]
    out = []
    for p in ps:
        ij = pixel(p, bbox, m, mask)
        att = attributi(cfg["layers"], bbox, w, h, ij) if ij else []
        a = att[0] if att else {}
        if cfg.get("filtro"):
            k, v = cfg["filtro"]
            if not any(str(x.get(k, "")).strip() == v for x in att):
                continue
            a = next(x for x in att if str(x.get(k, "")).strip() == v)
        if cfg.get("idrografia"):
            # le scritte del WMS (nomi dei canali) sono pixel disegnati come le linee: un pezzo senza attributi è una
            # scritta, non un corso d'acqua (prova del 18/12/2026 a Rimini, «FOSSO ORIALE SARZANO»)
            if not att:
                continue
            tipo = TIPI_IDROGRAFIA.get(str(a.get("Ty_e") or "").strip(), cfg["nome"].lower())
            nm = nome_corso(a)
            out.append({"geom": _da25832(p), "nome": f"{cfg['nome']}: {nm}" if nm else f"{cfg['nome']} ({tipo})",
                        "tipo": tipo, "fascia": cfg["fascia"], "fascia_prudente": cfg["fascia"]})
            continue
        if cfg.get("strade"):
            nome, f, mezza = fascia_strada(a)
            out.append({"geom": _da25832(p.buffer(mezza)), "nome": nome, "tipo": nome.split("(")[-1].rstrip(")"),
                        "fascia": f, "fascia_prudente": f, "senza_classifica": nome.endswith("(classifica non assegnata)")})
        else:
            nm = str(a.get("Nm_sub") or a.get("Nome") or "").strip()
            nm = "" if nm.upper() in ("NON ASSEGNATO", "NULL") else nm
            tipo = str(a.get("D_ty_sub") or a.get("D_ty_its") or a.get("Ty_e") or cfg["nome"]).strip()
            out.append({"geom": _da25832(p), "nome": f"{cfg['nome']}{': ' + nm if nm else ''}", "tipo": tipo,
                        "fascia": cfg["fascia"], "fascia_prudente": cfg.get("fascia_prudente", cfg["fascia"])})
    _copia[chiave] = (time.time(), out)
    return out


def esito(strato: dict, terreno, elementi: list[dict], ctx: dict | None = None) -> dict:
    """Esito § 4 dai pezzi letti: «interferenza», «fascia», «vicino» (entro `vicino_m` del registro) o «nessuna»; `_geom`
    e `_geom_prudente` (parte del terreno nella fascia nelle due letture). Le strade senza classifica hanno la fascia scelta
    dall'utente (D13, `fascia_ignota(ctx)`)."""
    e = esito_vuoto(strato, "nessuna", "", {"anno": "DBTR"})
    fi = fascia_ignota(ctx)
    elementi = [{**x, "fascia": fi, "fascia_prudente": fi} if x.get("senza_classifica") else x for x in elementi]
    vicino = max(float(strato.get("vicino_m") or 0), max([x["fascia"] for x in elementi] + [0]))
    t = in_metri(terreno)
    sup = t.area or 1.0
    per, zone, zone_p, dmin = [], [], [], None
    for x in elementi:
        g = in_metri(x["geom"])
        d = float(g.distance(t))
        if d > vicino:
            continue
        dmin = d if dmin is None else min(dmin, d)
        z = g.buffer(x["fascia"]) if x["fascia"] else g
        zp = g.buffer(x["fascia_prudente"]) if x["fascia_prudente"] else g
        a = float(t.intersection(z).area) if z.intersects(t) else 0.0
        if a > 0:
            zone.append(t.intersection(z))
        if zp.intersects(t):
            zone_p.append(t.intersection(zp))
        per.append({"nome": x["nome"], "tipo": x["tipo"], "distanza_m": round(d, 1), "area_m2": round(a, 1),
                    "fascia_m": x["fascia"]})
    if dmin is None:
        return e
    u = shapely.union_all(zone) if zone else None
    up = shapely.union_all(zone_p) if zone_p else None
    a = float(u.area) if u is not None else 0.0
    e["esito"] = "interferenza" if dmin <= 0.5 else "fascia" if a > 0 else "vicino"
    e.update(area_m2=round(a, 1), quota=round(min(1.0, a / sup), 4), distanza_m=round(dmin, 1),
             elementi=sorted(per, key=lambda v: (v["distanza_m"], -v["area_m2"]))[:MAX_ELEMENTI_ESITO])
    if u is not None and not u.is_empty:
        e["_geom"] = in_gradi(u)
    if up is not None and not up.is_empty and (u is None or abs(up.area - u.area) > 1):
        e["_geom_prudente"] = in_gradi(up)
    ap = float(up.area) if up is not None else 0.0
    tocca = e["esito"] in ("interferenza", "fascia")
    e["letture"] = {k: {"effetto": eff, "esclusa_m2": round(ar, 1) if eff == "esclude" and tocca else 0.0,
                        "quota_esclusa": round(min(1.0, ar / sup), 4) if eff == "esclude" and tocca else 0.0}
                    for k, eff, ar in (("norma", strato.get("effetto"), a),
                                       ("prudente", strato.get("effetto_prudente") or strato.get("effetto"), ap))}
    return e


NOTE = {
    "er_dbtr_strade": ("Fasce di rispetto fuori dai centri abitati (D.P.R. 495/1992 art. 26) dalla classifica del DBTR, "
                       "misurate dall'asse più mezza carreggiata indicativa; dentro il centro abitato (delibera comunale) "
                       "sono minori. Geometria ricavata dall'immagine del WMS."),
    "er_dbtr_ferrovie": "Fascia di 30 m (D.P.R. 753/1980 art. 49) dal bordo della piattaforma ferroviaria del DBTR.",
    "er_dbtr_cimiteri": "Fascia di 200 m (R.D. 1265/1934 art. 338): il Comune può averla ridotta, verificare il piano.",
    "er_dbtr_elettrodotti": ("Linea aerea oltre 20 kV senza tensione nel DBTR: DPA indicativa di 46 m (lettura «prudente» "
                             "68 m). La fascia vera la dà il gestore; resta la servitù di elettrodotto."),
    "er_dbtr_aeroporti": "Entro 5 km da un'area aeroportuale: verificare le mappe di vincolo e i piani di rischio ENAC.",
    "er_dbtr_idrografia": ("Fascia di 10 m per lato (R.D. 523/1904 art. 96 lett. f: costruzioni e scavi; 4 m per piantagioni "
                           "e movimenti di terra) dal disegno del corso d'acqua o dell'alveo nel DBTR (CTR 1:5.000, "
                           "geometria dall'immagine del WMS, indicativa): la norma la misura dal piede dell'argine o dal "
                           "ciglio della sponda. La fascia vera dipende dal reticolo dell'Agenzia per la sicurezza "
                           "territoriale e la protezione civile o del Consorzio di bonifica (canali: R.D. 368/1904 art. "
                           "133) e dal sedime demaniale catastale. I tratti tombinati non sono nel disegno."),
}


# Linee DBTR senza tensione (04/12/2026, confronto AUSL: a Coriano una linea che CSI indica come MT aveva la DPA di
# 46 m). Si cerca la stessa linea negli archivi OSM della fase 18: una linea MT entro TOLLERANZA_OSM_M → DPA MT
# (7 m, prudente 11 m: Linee guida DPA di e-distribuzione, Allegato B); una linea AT → DPA invariata.
TOLLERANZA_OSM_M = 20.0
DPA_MT, DPA_MT_PRUDENTE = 7.0, 11.0


def tensione_da_osm(elementi: list[dict], ctx: dict | None) -> list[dict]:
    """Aggiunge a ogni pezzo di linea DBTR `osm` = «MT», «AT» o None e, per le MT, la DPA MT."""
    dati = Path((ctx or {}).get("dati") or "")
    archivi = {k: dati / f"linee_elettriche_{k.lower()}.sqlite" for k in ("MT", "AT")}
    if not elementi or not any(p.exists() for p in archivi.values()):
        return elementi
    from .. import strati_infrastrutture as SI
    _, cerca = SI._archivio()
    out = []
    for x in elementi:
        g = in_metri(x["geom"])
        trovate = {}
        for k, p in archivi.items():
            if not p.exists():
                continue
            o, s, e, n = x["geom"].bounds
            d = TOLLERANZA_OSM_M / 111000 * 1.5
            vicine = [in_metri(v["geom"] if isinstance(v, dict) else v[0]) for v in cerca(p, (o - d, s - d, e + d, n + d))]
            trovate[k] = any(g.distance(v) <= TOLLERANZA_OSM_M for v in vicine)
        if trovate.get("AT"):
            out.append({**x, "osm": "AT", "nome": f"{x['nome']} (alta tensione secondo OpenStreetMap)"})
        elif trovate.get("MT"):
            out.append({**x, "osm": "MT", "fascia": DPA_MT, "fascia_prudente": DPA_MT_PRUDENTE,
                        "nome": f"{x['nome']} (media tensione secondo OpenStreetMap)"})
        else:
            out.append({**x, "osm": None})
    return out


def valuta(terreno, ctx: dict, strati: list[dict]) -> list[dict]:
    """Un esito per strato (stesso ordine di `strati`), i cinque strati in parallelo; uno strato che non risponde dà
    «non_disponibile» con il motivo e non ferma gli altri."""
    def uno(s):
        if s["id"] not in STRATI:
            return esito_vuoto(s, "non_disponibile", "strato DBTR sconosciuto")
        try:
            el = leggi_strato(s["id"], terreno)
            if s["id"] == "er_dbtr_elettrodotti":
                el = tensione_da_osm(el, ctx)
            e = esito(s, terreno, el, ctx)
            e["nota"] = NOTE.get(s["id"], "")
            if s["id"] == "er_dbtr_elettrodotti" and e.get("elementi"):
                osm = {x.get("osm") for x in el}
                if "MT" in osm:
                    e["nota"] = ("Linea del DBTR senza tensione ritrovata in OpenStreetMap come media tensione: DPA "
                                 "indicativa 7 m (prudente 11 m, doppia terna; Linee guida DPA di e-distribuzione). "
                                 "La fascia vera la dà il gestore.")
                elif None in osm:
                    e["nota"] += (" In OpenStreetMap non c'è una linea corrispondente: può essere di media tensione "
                                  "(DPA 4–11 m) o non esistere più (il DBTR la prende dalla CTR 1:5.000 del 1977–1998); "
                                  "46 m è il caso peggiore.")
            if s["id"] == "er_dbtr_strade" and any(x.get("tipo") == "classifica non assegnata" for x in e.get("elementi") or []):
                m = f"{fascia_ignota(ctx):g}".replace(".", ",")
                e["nota"] += (f" Strade senza classifica: fascia di {m} m (parametro dell'utente, predefinito 20 m come "
                              "le strade di tipo F; decisione di Paolo, 02/12/2026, D13).")
            return e
        except Exception as ex:   # noqa: BLE001
            log.warning("DBTR %s: %s", s["id"], ex)
            return esito_vuoto(s, "non_disponibile", f"DBTR non raggiungibile ora ({ex.__class__.__name__}): riprovare")
    with cf.ThreadPoolExecutor(max_workers=min(5, len(strati) or 1)) as ex:
        return list(ex.map(uno, strati))
