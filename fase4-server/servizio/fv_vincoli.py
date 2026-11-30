"""Fotovoltaico › «Valutazione vincoli per fotovoltaico a terra» (fase 18, 30/11/2026; contratto in
`fase18-fv-vincoli/CONTRATTO.md`, § 8).

Il terreno si indica con i **dati catastali** (comune per nome, codice ISTAT o codice catastale Belfiore; sezione, foglio,
particella; più particelle insieme, unite) o con un **punto sulla mappa** (la particella che lo contiene). Geometria:
  1. parquet delle particelle della fase 7 (`immobili_pa_<anno>_particelle.parquet`, nella cartella degli immobili delle
     PA), se c'è sul server e contiene la particella (solo le particelle con beni pubblici);
  2. altrimenti il **WFS catastale dell'Agenzia delle Entrate** dal vivo (CC BY 4.0, la stessa fonte della ricerca di un
     luogo, `luogo.py`): fogli attorno al punto del comune, poi particelle del foglio (`fv_vincoli.particelle`). Stessi
     tetti della ricerca di un luogo (CATASTO_WFS_TETTO_ORA per tutto il sito, al più 4 chiamate insieme); copia in
     memoria dei riquadri dei fogli e delle particelle trovate.

L'analisi è quella del pacchetto della fase 18 (`fv_vincoli.analisi.analizza`, copiato nell'immagine in /app/fv_vincoli);
qui si aggiunge la **rete**: cabina primaria più vicina dalla tabella di raccordo (`rete.py`: posizioni OpenStreetMap ODbL,
codice dell'area GSE **solo come codice**) e saturazione di e-distribuzione, se c'è.

Rotte (limite per IP «fv_vincoli»; le rotte pesanti contano di più):
  GET  /api/fv-vincoli/info                       strati del registro, archivi presenti sul server, versione
  GET  /api/fv-vincoli/particella?comune=&sezione=&foglio=&particella=    GeoJSON (Feature) della particella
  GET  /api/fv-vincoli/particella/punto?lon=&lat=  particella che contiene il punto
  POST /api/fv-vincoli/analisi                    {"particelle": [{comune, sezione, foglio, particella}…] | "geometria":
                                                  GeoJSON, "potenza_kwp", "cer", "agrivoltaico", "raggio_cumulo_km",
                                                  "area_gse" (solo il codice, letto dal browser)} → § 5 del contratto
  POST /api/fv-vincoli/relazione?formato=pdf      stesso corpo → relazione di fattibilità (PDF, report.py)
  GET  /api/fv-vincoli/strati?id=&bbox=           GeoJSON degli elementi di uno strato «mostrabile» nel riquadro
"""
from __future__ import annotations

import csv
import io
import logging
import math
import re
import sqlite3
import threading
import time
import unicodedata
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import config as C, protezione as P

try:                                  # pacchetto della fase 18 (/app/fv_vincoli nell'immagine)
    import fv_vincoli as FV
    from fv_vincoli import analisi as FA, archivio as FR, particelle as FP
except ImportError:                   # pragma: no cover - immagine senza la fase 18
    FV = FA = FR = FP = None

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/fv-vincoli")

PESI = {"particella": 1, "punto": 1, "analisi": 5, "relazione": 10, "strati": 1}
MAX_PARTICELLE = 20
MAX_HA = 2000                         # superficie massima del terreno (20 km²)
MAX_LATO_GRADI = 0.25
STRATI_GRADI2 = 0.25
STRATI_MAX = 6000
AVVERTENZA = ("Primo controllo indicativo, non sostituisce il certificato di destinazione urbanistica, la consultazione "
              "degli strumenti di pianificazione e il parere degli enti.")
NOTA_GSE = "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE"
RE_AREA_GSE = re.compile(r"^[A-Za-z0-9_-]{3,20}$")
RE_BELFIORE = re.compile(r"^[A-Z]\d{3}$")
COPIA_MAX = 300


def cartella() -> Path:
    return Path(getattr(C, "CARTELLA_FV_VINCOLI", None) or (C.DATI / "fv_vincoli"))


def _pronto() -> None:
    if FV is None:
        raise HTTPException(503, "Valutazione dei vincoli non installata su questo server.")


# ---------------------------------------------------------------------------------------------- comuni
def _piano(t) -> str:
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().lower()).strip()


@lru_cache(maxsize=2)
def _comuni_file(percorso: str, mtime: float) -> list[dict]:
    import pyarrow.parquet as pq
    t = pq.read_table(percorso).to_pydict()
    n = len(t.get("istat") or [])
    col = lambda k: t.get(k) or [None] * n  # noqa: E731
    return [{"istat": str(i).zfill(6), "nome": nm, "belfiore": (str(b).upper() if b else ""), "provincia": pv,
             "regione": rg or "", "lat": la, "lon": lo}
            for i, nm, b, pv, rg, la, lo in zip(col("istat"), col("nome"), col("belfiore"), col("provincia"),
                                               col("regione"), col("lat"), col("lon")) if i]


def comuni() -> list[dict]:
    p = C.DATI / "comuni.parquet"
    try:
        return _comuni_file(str(p), p.stat().st_mtime)
    except OSError:
        raise HTTPException(503, "Elenco dei comuni non disponibile sul server.") from None


def trova_comune(q: str) -> dict:
    """Comune per codice ISTAT (6 cifre), codice catastale (Belfiore, es. H294) o nome (anche «Nome (PR)»)."""
    q = str(q or "").strip()
    if not q:
        raise HTTPException(422, "Indica il comune.")
    cm = comuni()
    if re.fullmatch(r"\d{5,6}", q):
        r = [c for c in cm if c["istat"] == q.zfill(6)]
    elif RE_BELFIORE.fullmatch(q.upper()):
        r = [c for c in cm if c["belfiore"] == q.upper()]
    else:
        m = re.fullmatch(r"(.+?)\s*\(([A-Za-z]{2})\)", q)
        nome, prov = (m.group(1), m.group(2).upper()) if m else (q, None)
        r = [c for c in cm if _piano(c["nome"]) == _piano(nome) and (not prov or str(c["provincia"] or "").upper() == prov)]
    if not r:
        raise HTTPException(404, f"Comune «{q}» non trovato: scrivi il nome come nell'elenco ISTAT, il codice ISTAT o il codice catastale.")
    if len(r) > 1:
        scelte = ", ".join(f"{c['nome']} ({c['provincia']}, ISTAT {c['istat']})" for c in r[:6])
        raise HTTPException(422, f"Più comuni con questo nome: {scelte}. Indica il codice ISTAT o la provincia.")
    c = dict(r[0])
    if not c["belfiore"]:
        c["belfiore"] = _belfiore_istat().get(c["istat"], "")
    if not c["belfiore"]:
        raise HTTPException(503, "Codice catastale del comune non disponibile sul server.")
    return c


def comune_vicino(lon: float, lat: float) -> dict | None:
    """Comune col punto (meteo, baricentro degli edifici) più vicino: per un terreno disegnato o scelto col punto."""
    best, d = None, math.inf
    k = math.cos(math.radians(lat))
    for c in comuni():
        if c["lat"] is None or c["lon"] is None:
            continue
        e = ((c["lon"] - lon) * k) ** 2 + (c["lat"] - lat) ** 2
        if e < d:
            best, d = c, e
    return best


@lru_cache(maxsize=1)
def _belfiore_istat() -> dict:
    """ISTAT → Belfiore dall'elenco dei comuni dell'ISTAT già scaricato dalla fase 17 (se il comuni.parquet non li ha)."""
    for f in (C.DATI / "cer_fv" / "comuni_istat.csv", C.DATI / "clima_lavoro" / "comuni_istat.csv"):
        if f.exists():
            out = {}
            for i, r in enumerate(csv.reader(io.StringIO(f.read_bytes().decode("latin-1")), delimiter=";")):
                if i and len(r) > 19 and r[4].strip().isdigit():
                    out[r[4].strip().zfill(6)] = r[19].strip().upper()
            return out
    return {}


# ---------------------------------------------------------------------------------------------- WFS catastale
def scarica_wfs(parametri: dict) -> str:
    """Una chiamata al WFS (la stessa di luogo.py; sostituibile nelle prove)."""
    from . import luogo
    return luogo._scarica_wfs(parametri)


_copia_fogli: OrderedDict = OrderedDict()
_copia_particelle: OrderedDict = OrderedDict()
_blocco_copia = threading.Lock()


def _in_copia(c: OrderedDict, k, v, massimo: int = COPIA_MAX) -> None:
    with _blocco_copia:
        c[k] = (time.time(), v)
        c.move_to_end(k)
        while len(c) > massimo:
            c.popitem(last=False)


def _da_copia(c: OrderedDict, k):
    with _blocco_copia:
        v = c.get(k)
        if v and time.time() - v[0] < C.LUOGO_COPIA_ORE * 3600:
            c.move_to_end(k)
            return v[1]
    return None


def wfs(parametri: dict) -> str | None:
    """Testo XML del WFS con il tetto orario del sito e al più 4 chiamate insieme (gli stessi della ricerca di un luogo);
    None se il tetto è pieno o il turno non arriva; "" se la fonte risponde male (si ritenta una volta)."""
    from . import luogo
    fogli = parametri.get("TYPENAMES") == "CP:CadastralZoning"
    chiave = "&".join(f"{k}={v}" for k, v in sorted(parametri.items()))
    if fogli and (v := _da_copia(_copia_fogli, chiave)) is not None:
        return v
    if not P.tetto_globale("catasto_wfs", C.CATASTO_WFS_TETTO_ORA):
        log.warning("fv_vincoli: tetto orario del WFS catastale raggiunto")
        return None
    if not luogo._turni["wfs"].acquire(timeout=C.LUOGO_ATTESA_S):
        return None
    try:
        testo = scarica_wfs(parametri)
    except Exception as e:   # noqa: BLE001 - la fonte a volte risponde «Richiesta non valida»
        log.info("fv_vincoli: WFS catastale: %s", e)
        return ""
    finally:
        luogo._turni["wfs"].release()
    if fogli and FP.risposta_valida(testo):
        _in_copia(_copia_fogli, chiave, testo, 64)
    return testo


def particelle_parquet() -> list[Path]:
    d = Path(getattr(C, "CARTELLA_IMMOBILI_PA", None) or (C.DATI / "immobili_pa"))
    return sorted(d.glob("immobili_pa_*_particelle.parquet"), reverse=True)


def da_parquet(belfiore: str, sezione: str, foglio4: str, particella: str):
    """(riferimento, geometria) dal parquet delle particelle della fase 7, o None."""
    fs = particelle_parquet()
    if not fs:
        return None
    try:
        import pyarrow.parquet as pq
        import shapely
        filtri = [("comune_cod", "=", belfiore), ("foglio", "=", foglio4), ("particella", "=", particella)]
        if sezione:
            filtri.append(("sezione", "=", sezione))
        t = pq.read_table(fs[0], columns=["ref_ade", "sezione", "geometry"], filters=filtri).to_pydict()
    except Exception as e:   # noqa: BLE001 - parquet di un'altra versione: si passa al WFS
        log.warning("fv_vincoli: parquet delle particelle non letto (%s)", e)
        return None
    if not t["ref_ade"]:
        return None
    if len(set(t["sezione"])) > 1:
        raise HTTPException(422, f"La particella {particella} c'è in più sezioni ({', '.join(sorted(s or '_' for s in set(t['sezione'])))}): indica la sezione.")
    return t["ref_ade"][0], shapely.from_wkb(t["geometry"][0])


def trova_particella(comune: str, sezione: str, foglio: str, particella: str) -> dict:
    """{riferimento, geometria, parti, comune, fonte, origine} della particella dai dati catastali."""
    _pronto()
    c = trova_comune(comune)
    try:
        sez, f4, par = FP.norm_sezione(sezione), FP.norm_foglio(foglio), FP.norm_particella(particella)
    except ValueError as e:
        raise HTTPException(422, str(e)[:1].upper() + str(e)[1:] + ".") from None
    k = (c["belfiore"], sez, f4, par)
    if (v := _da_copia(_copia_particelle, k)) is not None:
        rif, g, origine = v
    elif (r := da_parquet(*k)) is not None:
        rif, g = r
        origine = "parquet"
    else:
        if c["lat"] is None or c["lon"] is None:
            raise HTTPException(503, "Punto del comune non disponibile: scegli il terreno sulla mappa.")
        try:
            fogli = FP.cerca_fogli(wfs, c["belfiore"], sez, f4, (c["lon"], c["lat"]))
            rif, g = FP.particella_nei_fogli(wfs, fogli, par)
        except FP.NonTrovata as e:
            raise HTTPException(404, str(e)[:1].upper() + str(e)[1:] + ".") from None
        except ValueError as e:
            raise HTTPException(422, str(e)[:1].upper() + str(e)[1:] + ".") from None
        except RuntimeError as e:
            raise HTTPException(503, str(e)[:1].upper() + str(e)[1:] + ".", headers={"Retry-After": "60"}) from None
        origine = "wfs"
    _in_copia(_copia_particelle, k, (rif, g, origine))
    return {"riferimento": rif, "geometria": g, "parti": FP.scomponi(rif), "comune": c, "fonte": FP.ATTRIBUZIONE,
            "origine": origine}


def _feature(p: dict) -> dict:
    from shapely.geometry import mapping
    c = p.get("comune") or {}
    g = p["geometria"]
    return {"type": "Feature", "geometry": mapping(g), "properties": {
        "riferimento": p["riferimento"], **{k: p["parti"].get(k) for k in ("belfiore", "sezione", "foglio", "particella")},
        "comune": c.get("nome"), "istat": c.get("istat"), "provincia": c.get("provincia"), "regione": c.get("regione"),
        "area_m2": round(FR.area_m2(g), 1), "riquadro": [round(x, 7) for x in g.bounds], "fonte": p["fonte"],
        "origine": p.get("origine", "wfs")}}


# ---------------------------------------------------------------------------------------------- rete
def _dist_m(lon1, lat1, lon2, lat2) -> float:
    r = math.pi / 180
    a = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 2 * 6371000 * math.asin(min(1.0, math.sqrt(a)))


def rete_vicina(terreno, ctx: dict) -> dict:
    """Cabine primarie più vicine al terreno (tabella di raccordo di rete.py: posizioni OpenStreetMap ODbL, codice dell'area
    del GSE solo come codice, gestore) con il livello di saturazione di e-distribuzione, se c'è; criticità del comune."""
    from . import rete
    per_cp, altre = rete.raccordo()
    lon, lat = ctx["centroide"]
    voci = [r for r in list(per_cp.values()) + list(altre) if r.get("lat") is not None and r.get("lon") is not None]
    if not voci:
        return {"disponibile": False, "nota": "posizioni delle cabine primarie non ancora sul server"}
    voci.sort(key=lambda r: _dist_m(lon, lat, r["lon"], r["lat"]))
    sat = {}
    try:
        db = rete.connetti(scrittura=False)
        try:
            sat = rete.stato_saturazione(db)["cabine"]
        finally:
            db.close()
    except Exception:   # noqa: BLE001 - senza saturazione si danno solo le posizioni
        sat = {}
    cab = []
    for r in voci[:3]:
        s = sat.get(r.get("cod_cp_ed") or "") or {}
        cab.append({"nome": r.get("nome_cp_ed") or r.get("osm_nome") or "", "codice_cp": r.get("cod_cp_ed") or "",
                    "area_gse": r.get("cod_ac") or "", "gestore": r.get("gestore") or "",
                    "distanza_m": round(_dist_m(lon, lat, r["lon"], r["lat"])), "lon": r["lon"], "lat": r["lat"],
                    "livello": s.get("livello"), "trasformatori": s.get("trasf"), "data_saturazione": s.get("data")})
    out = {"disponibile": True, "cabine": cab, "nota_area_gse": NOTA_GSE,
           "fonti": [rete.LICENZE["posizioni_cabine"]["attribuzione"] + " (" + rete.LICENZE["posizioni_cabine"]["licenza"] + ")",
                     rete.LICENZE["codici_gse"]["attribuzione"] + " (solo i codici)", rete.FONTE_ED]}
    if ctx.get("comune_istat"):
        try:
            cc = rete.cabine_comune(ctx["comune_istat"])
            out["criticita_comune"] = {"livello": cc["criticita"].get("livello"), "quota": cc["criticita"].get("quota"),
                                       "data": cc.get("data_saturazione"), "concessionario": cc.get("concessionario")}
        except Exception:   # noqa: BLE001
            pass
    return out


# ---------------------------------------------------------------------------------------------- richiesta
class ParticellaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    comune: str = Field(min_length=1, max_length=80)
    sezione: str = Field("", max_length=2)
    foglio: str = Field(min_length=1, max_length=6)
    particella: str = Field(min_length=1, max_length=10)


class Richiesta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    particelle: list[ParticellaIn] = Field(default_factory=list, max_length=MAX_PARTICELLE)
    geometria: dict | None = None
    potenza_kwp: float = Field(gt=0, le=500_000)
    cer: bool = False
    agrivoltaico: bool = False
    raggio_cumulo_km: float = Field(30, ge=1, le=50)
    area_gse: str | None = Field(None, max_length=20)

    @field_validator("area_gse")
    @classmethod
    def _codice(cls, v):
        if v and not RE_AREA_GSE.fullmatch(v):
            raise ValueError("codice dell'area GSE non valido")
        return v or None


def _errori(e: ValidationError) -> str:
    from . import report
    return report.errori_in_italiano(e)


def terreno_da(r: Richiesta) -> tuple[object, list[dict], dict | None]:
    """(geometria unita, particelle trovate, comune) dalla richiesta; HTTPException se manca o è troppo grande."""
    from shapely.geometry import shape
    from shapely.ops import unary_union
    trovate, pezzi = [], []
    for p in r.particelle:
        x = trova_particella(p.comune, p.sezione, p.foglio, p.particella)
        trovate.append(x)
        pezzi.append(x["geometria"])
    if r.geometria:
        try:
            g = r.geometria.get("geometry") if r.geometria.get("type") == "Feature" else r.geometria
            if r.geometria.get("type") == "FeatureCollection":
                pezzi += [shape(f["geometry"]) for f in r.geometria.get("features", [])[:MAX_PARTICELLE]]
            else:
                pezzi.append(shape(g))
        except Exception:   # noqa: BLE001
            raise HTTPException(422, "Geometria non valida: serve un poligono GeoJSON in lon/lat.") from None
    if not pezzi:
        raise HTTPException(422, "Indica il terreno: dati catastali di almeno una particella o un poligono.")
    t = FR.ripara(unary_union(pezzi))
    if t.geom_type == "GeometryCollection":
        t = FP.multipoligono(t)
    if t.is_empty or t.geom_type not in ("Polygon", "MultiPolygon"):
        raise HTTPException(422, "Il terreno deve essere un poligono.")
    o, s, e, n = t.bounds
    if not (6 < o and e < 19 and 35 < s and n < 48):
        raise HTTPException(422, "Il terreno è fuori dall'Italia.")
    if e - o > MAX_LATO_GRADI or n - s > MAX_LATO_GRADI or FR.area_m2(t) > MAX_HA * 10000:
        raise HTTPException(422, f"Terreno troppo grande: al massimo {MAX_HA} ettari e 25 km di lato.")
    comune = trovate[0]["comune"] if trovate else None
    return t, trovate, comune


def esegui(r: Richiesta) -> dict:
    """Analisi completa (sincrona: va in un thread)."""
    _pronto()
    t, trovate, comune = terreno_da(r)
    if comune is None:
        comune = comune_vicino(t.centroid.x, t.centroid.y)
    out = FA.analizza(t, r.potenza_kwp, r.cer, r.agrivoltaico, cartella(), raggio_cumulo_km=r.raggio_cumulo_km,
                      comune_istat=(comune or {}).get("istat", ""), regione=(comune or {}).get("regione", ""),
                      rete=rete_vicina)
    out["particelle"] = [{"riferimento": x["riferimento"], **{k: x["parti"].get(k) for k in ("sezione", "foglio", "particella")},
                          "comune": x["comune"]["nome"], "istat": x["comune"]["istat"], "area_m2": round(FR.area_m2(x["geometria"]), 1),
                          "origine": x["origine"]} for x in trovate]
    out["comune"] = {k: (comune or {}).get(k) for k in ("istat", "nome", "provincia", "regione")} if comune else None
    out["area_gse"] = r.area_gse
    if r.area_gse:
        out["nota_area_gse"] = NOTA_GSE
    out["gruppi"] = FA.riassunto_gruppi(out["esiti"])
    out["avvertenza"] = AVVERTENZA
    return out


async def _richiesta(request: Request) -> Richiesta:
    corpo = await request.body()
    if len(corpo) > 2_000_000:
        raise HTTPException(413, "Richiesta troppo grande.")
    try:
        return Richiesta.model_validate_json(corpo)
    except ValidationError as e:
        raise HTTPException(422, _errori(e)) from None


# ---------------------------------------------------------------------------------------------- rotte
@router.get("/info")
def info(request: Request):
    if FV is None:
        return {"disponibile": False}
    strati = FV.registro()
    d = cartella()
    out = []
    for s in strati:
        f = d / f"{s['id']}.sqlite"
        i = FR.leggi_info(f) if f.exists() else {}
        out.append({k: s.get(k) for k in ("id", "nome", "gruppo", "effetto", "norma", "fascia_m", "vicino_m", "fonte",
                                           "url", "licenza", "attribuzione", "copertura", "mostrabile")}
                   | {"pronto": f.exists(), "anno": i.get("anno") or i.get("edizione") or "", "data": i.get("data_costruzione", "")})
    return {"disponibile": True, "versione": FV.VERSIONE, "strati": out, "gruppi": FV.NOMI_GRUPPI,
            "moduli": {n: FV.modulo(n) is not None for n in FV.moduli(strati) + ["idonee", "cumulo", "sole"]},
            "limite_cer_kwp": FA.LIMITE_CER_KWP, "ha_mwp": FA.HA_MWP, "margine_m": FA.MARGINE_M, "avvertenza": AVVERTENZA}


@router.get("/particella")
def particella(request: Request, comune: str, foglio: str, particella: str, sezione: str = ""):
    P.limita(request, "fv_vincoli", PESI["particella"])
    return _feature(trova_particella(comune, sezione, foglio, particella))


@router.get("/particella/punto")
def particella_punto(request: Request, lon: float, lat: float):
    P.limita(request, "fv_vincoli", PESI["punto"])
    _pronto()
    if not (6 < lon < 19 and 35 < lat < 48):
        raise HTTPException(422, "Punto fuori dall'Italia.")
    try:
        x = FP.particella_nel_punto(wfs, lon, lat)
    except RuntimeError as e:
        raise HTTPException(503, str(e)[:1].upper() + str(e)[1:] + ".", headers={"Retry-After": "60"}) from None
    if x is None:
        raise HTTPException(404, "Nessuna particella in questo punto (strada, acqua o fuori dalla cartografia catastale).")
    p = x["parti"]
    c = next((c for c in comuni() if c["belfiore"] == p.get("belfiore")), None) or comune_vicino(lon, lat)
    x["comune"] = c
    x["origine"] = "wfs"
    return _feature(x)


@router.post("/analisi")
async def analisi(request: Request):
    P.limita(request, "fv_vincoli", PESI["analisi"])
    r = await _richiesta(request)
    return await run_in_threadpool(esegui, r)


@router.post("/relazione")
async def relazione(request: Request, formato: str = "pdf"):
    if formato != "pdf":
        raise HTTPException(400, "La relazione si scarica in PDF.")
    P.limita(request, "fv_vincoli", PESI["relazione"])
    r = await _richiesta(request)
    esito = await run_in_threadpool(esegui, r)
    from . import fv_vincoli_relazione as RZ
    mappa = await RZ.mappa(esito)
    contenuto = await run_in_threadpool(RZ.pdf, esito, mappa)
    nome = RZ.nome_file(esito)
    return Response(contenuto, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/strati")
def strati(request: Request, id: str, bbox: str):
    P.limita(request, "fv_vincoli", PESI["strati"])
    _pronto()
    s = next((x for x in FV.registro() if x["id"] == id), None)
    if s is None:
        raise HTTPException(404, "Strato sconosciuto.")
    if not s.get("mostrabile"):
        raise HTTPException(403, "La licenza di questo strato non permette di mostrarne le geometrie: si usa solo per l'analisi.")
    try:
        o, s_, e, n = (float(x) for x in bbox.split(","))
    except ValueError:
        raise HTTPException(400, "bbox: ovest,sud,est,nord in gradi") from None
    if not (o < e and s_ < n) or (e - o) * (n - s_) > STRATI_GRADI2:
        raise HTTPException(400, f"Riquadro non valido o più grande di {STRATI_GRADI2} gradi²: avvicinati.")
    f = cartella() / f"{id}.sqlite"
    if not f.exists():
        return {"type": "FeatureCollection", "features": [], "disponibile": False}
    try:
        gj = FR.geojson_elementi(f, (o, s_, e, n), STRATI_MAX, semplifica_gradi=0.00002)
    except sqlite3.Error:
        raise HTTPException(503, "Archivio dello strato non leggibile.") from None
    return {**gj, "disponibile": True, "strato": id, "nome": s["nome"],
            "attribuzione": s.get("attribuzione") or f"{s['fonte']} ({s['licenza']})", "licenza": s["licenza"]}
