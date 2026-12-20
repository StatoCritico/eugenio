"""Rinnovabili › «Opportunità idroelettriche» (fase 19, 18/12/2026; contratto in `fase19-idroelettrico/CONTRATTO.md`, § 5).

Il motore è il pacchetto della fase 19 (`idro.scouting.analizza` e `idro.approfondisci`, copiato nell'immagine in /app/idro
come `fv_vincoli` per la fase 18). Se manca, le rotte rispondono 503 «motore non installato». Qui ci sono le rotte, i
limiti, l'area dello scouting, la rete elettrica (controllo H10), l'economia facoltativa e gli strati della mappa.

Decisioni di Paolo del 18/12/2026:
  * area dello scouting **al massimo un comune**: un comune scelto per nome o codice ISTAT (confine ISTAT generalizzato
    mandato dal browser, CC BY 4.0), oppure l'area convenzionale di una **cabina primaria**, un **tratto di fiume** (linea
    disegnata allargata di `fascia_m` da una parte e dall'altra) o un **poligono** disegnato, fino a `area_max_km2`
    (300 km², da `regole.toml` del motore, sezione [scouting]);
  * **al massimo 10 scouting all'ora per IP** (limite «idro_valutazioni», `IDRO_ORA` in config.py, come
    «fv_vincoli_valutazioni»): approfondimenti e relazioni della stessa analisi non contano di nuovo; verifica anti-robot
    (Turnstile, gettone di sessione) su scouting, approfondimento e relazione;
  * **cabina primaria come area**: il browser legge il poligono dell'area GSE dal servizio del GSE (come fv_cer.js) e lo
    manda nel corpo solo per il calcolo; il server non lo salva, non lo mette in copia e non lo rimanda: nella risposta,
    nella relazione e nei file c'è **solo il codice COD_AC** con «© GSE S.p.A. – CC BY-NC-SA 3.0 IT»;
  * **economia** facoltativa: costo €/kW e ricavo €/MWh dell'utente; ricavo predefinito dalle tariffe FER X
    (`idro_fer_x.toml`, DM 18/06/2026) solo dove c'è un valore verificabile; nessun prezzo GME;
  * letture «norma» e «prudente» (predefinita), parametri tecnici modificabili con i predefiniti di `regole.toml`;
  * AMBER solo elaborazioni: mai punti AMBER negli strati.

Rotte (limite per IP «idro»; le rotte pesanti contano di più):
  GET  /api/idro/info                     motore, archivi presenti, copertura per regione, parametri predefiniti, FER X
  POST /api/idro/scouting                 {"area": {...}, "parametri": {...}, "economia": {...}} → § 3 del contratto
  POST /api/idro/approfondisci            {"alternativa": {...}, "parametri", "economia"} → § 4
  POST /api/idro/relazione?formato=pdf|docx   corpo dello scouting più "alternativa_id" → relazione (idro_relazione.py)
  GET  /api/idro/strati?id=&bbox=         GeoJSON degli strati mostrabili: rete, impianti (CC BY), impianti_osm (ODbL, a
                                          parte), sottesi
  GET  /api/idro/siti                     (20/12/2026) tutte le centrali in Italia per la pagina «Siti idroelettrici»:
                                          potenza (installata o di concessione), tipologia, regione, comune della fonte
"""
from __future__ import annotations

import hashlib
import inspect
import json
import logging
import math
import re
import sqlite3
import time
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import config as C, protezione as P

try:                                  # pacchetto della fase 19 (/app/idro nell'immagine)
    import idro as IDRO
except ImportError:                   # pragma: no cover - immagine senza la fase 19
    IDRO = None
try:                                  # motore dello scouting (agente E)
    from idro import scouting as IS
except ImportError:                   # pragma: no cover
    IS = None
try:                                  # approfondimento (agente E)
    from idro import approfondisci as IA
except ImportError:                   # pragma: no cover
    IA = None

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/idro")

LIMITE = "idro"
VALUTAZIONI = "idro_valutazioni"
PESI = {"scouting": 5, "approfondisci": 2, "relazione": 10, "strati": 1}
VERSIONE = 1
AREA_MAX_KM2 = 300.0                  # ripiego se regole.toml non ha [scouting].area_max_km2
FASCIA_FIUME_M = 500.0
STRATI_GRADI2 = 0.25
STRATI_MAX = 6000
CORPO_MAX = 3_000_000
RE_COD_AC = re.compile(r"^[A-Za-z0-9_-]{3,20}$")
ATTRIBUZIONE_GSE = "© GSE S.p.A. – CC BY-NC-SA 3.0 IT"
NOTA_GSE = "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE"
AVVERTENZA = ("Scouting preliminare e indicativo: salti, portate e potenze sono stimati da modelli e dati aperti (DTM, EFAS), "
              "non da misure. Non sostituisce il rilievo, le misure di portata, il parere dell'Autorità di distretto, la "
              "concessione di derivazione né il giudizio di un professionista.")
# parametri tecnici: valori di ripiego (Paolo 18/12/2026: H_min 5 m, P_min 50 kW, η 0,80, 120 giorni, 15 %, L_max 2 km)
PREDEFINITI = {"H_min_m": 5.0, "P_min_kw": 50.0, "rendimento": 0.80, "giorni_progetto": 120, "minimo_tecnico": 0.15,
               "L_max_m": 2000.0, "lettura": "prudente"}
NOMI_PARAMETRI = {"H_min_m": "salto minimo (m)", "P_min_kw": "potenza minima (kW)", "rendimento": "rendimento complessivo η",
                  "giorni_progetto": "portata di progetto: superata per … giorni l'anno",
                  "minimo_tecnico": "minimo tecnico della turbina (frazione della portata di progetto)",
                  "L_max_m": "lunghezza massima della derivazione (m)", "lettura": "lettura"}
TIPI = {"A": "salto esistente (traversa, briglia)", "B": "derivazione ad acqua fluente", "C": "salto su canale",
        "D": "acquedotto", "E": "rifacimento di un impianto", "F": "mulino"}
# licenze e fonti mostrate in pagina e nella relazione (oltre a quelle che dà il motore)
LICENZE = [
    {"id": "efas", "testo": "Portate: EFAS v5, Copernicus Emergency Management Service – «Contains modified Copernicus "
                            "Emergency Management Service information» (licenza CEMS-FLOODS)",
     "url": "https://ewds.climate.copernicus.eu/licences/cems-floods"},
    {"id": "hr_dtm", "testo": "Quote: HR-DTM-5m – Panza, Muto, Marchesini, Rossi, Alvioli, Iovine, CNR-IRPI, CC BY 4.0",
     "url": "https://doi.org/10.5281/zenodo.24009736"},
    {"id": "hydrobasins", "testo": "Bacini: HydroBASINS – Lehner e Grill (2013), HydroSHEDS (uso libero con citazione)",
     "url": "https://www.hydrosheds.org/products/hydrobasins"},
    {"id": "jrc", "testo": "Impianti: JRC Hydro-power plants database, European Commission – Joint Research Centre, CC BY 4.0",
     "url": "https://github.com/energy-modelling-toolkit/hydro-power-database"},
    {"id": "gem", "testo": "Impianti: Global Energy Monitor, Global Hydropower Tracker, CC BY 4.0",
     "url": "https://globalenergymonitor.org/projects/global-hydropower-tracker/"},
    {"id": "iarhp", "testo": "Impianti alpini: IAR-HP – Galletti, Zarghami Dastjerdi, Majone (2025), ESSD 17, CC BY 4.0",
     "url": "https://doi.org/10.5281/zenodo.14040971"},
    {"id": "polimi", "testo": "Impianti programmabili: Italian Hydropower Programmable Plants Database v2, Politecnico di "
                              "Milano, CC BY 4.0", "url": "https://doi.org/10.5281/zenodo.14006948"},
    {"id": "rse", "testo": "Impianti in Italia: RSE S.p.A., Atlante Integrato, impianti idroelettrici (dati al 31/12/2024), "
                           "CC BY 4.0", "url": "https://atlanteintegrato.rse-web.it/"},
    {"id": "arpae_er", "testo": "Impianti, derivazioni e condotte dell'Emilia-Romagna: Arpae Emilia-Romagna – "
                                "Osservatorio energia, CC BY 4.0 (titolari non riportati)",
     "url": "https://servizi-gis.arpae.it/server/rest/services/Geoportal/ENERGIAImpianti/MapServer"},
    {"id": "catasti", "testo": "Derivazioni idroelettriche dai catasti regionali: Provincia autonoma di Bolzano (CC0 1.0), "
                               "Provincia autonoma di Trento, Regione Liguria, Regione Piemonte (SIRI), Regione Toscana "
                               "(BDSRI), Regione Calabria (CC BY 4.0), Regione del Veneto, Regione autonoma Friuli "
                               "Venezia Giulia (IODL 2.0), Città metropolitana di Milano (CC0 1.0); titolari non riportati",
     "url": "https://eugenio.statocritico.it/sitografia.html"},
    {"id": "osm", "testo": "Centrali, sbarramenti e mulini: © contributori OpenStreetMap, ODbL 1.0 (archivio a parte)",
     "url": "https://www.openstreetmap.org/copyright"},
    {"id": "terna", "testo": "Copertura degli impianti per regione: Fonte: Terna S.p.A., Dati statistici 2025 (solo "
                             "elaborazioni, numeri grezzi non mostrati)", "url": "https://www.terna.it/"},
    {"id": "amber", "testo": "Sbarramenti esistenti: AMBER Barrier Atlas (solo elaborazioni: salti calcolati, nessun punto "
                             "mostrato né scaricabile)", "url": "https://amber.international/european-barrier-atlas/"},
    {"id": "gse", "testo": "Aree convenzionali delle cabine primarie: " + ATTRIBUZIONE_GSE + ", lette dal browser; nei "
                           "file solo il codice COD_AC",
     "url": "https://www.gse.it/servizi-per-te/autoconsumo/mappa-interattiva-delle-cabine-primarie"},
    {"id": "cabine", "testo": "Cabine primarie: posizioni © contributori OpenStreetMap (ODbL 1.0); saturazione e inversione "
                              "di flusso: e-distribuzione S.p.A. (dati pubblici citati come fonte)",
     "url": "https://www.e-distribuzione.it/a-chi-ci-rivolgiamo/produttori/aree-critiche.html"},
    {"id": "istat", "testo": "Confini dei comuni: ISTAT, unità amministrative a fini statistici (generalizzati), CC BY 4.0",
     "url": "https://www.istat.it/"},
]


# ---------------------------------------------------------------------------------------------- motore e regole
def archivi() -> Path:
    return Path(getattr(C, "CARTELLA_IDRO", None) or (C.DATI / "idro"))


def _pronto() -> None:
    if IS is None or not hasattr(IS, "analizza"):
        raise HTTPException(503, "Motore delle opportunità idroelettriche non installato su questo server.")


def regole() -> dict:
    if IDRO is None:
        return {}
    try:
        return IDRO.regole()
    except Exception:   # noqa: BLE001 - regole illeggibili: valgono i ripieghi
        log.exception("idro: regole.toml non leggibile")
        return {}


def predefiniti() -> dict:
    """Parametri tecnici predefiniti dalle regole del motore (sezioni [salti], [energia], [scouting]), con i ripieghi."""
    r = regole()
    s, e, sc = r.get("salti") or {}, r.get("energia") or {}, r.get("scouting") or {}
    out = dict(PREDEFINITI)
    for k, sez in (("H_min_m", s), ("L_max_m", s), ("rendimento", e), ("giorni_progetto", e), ("minimo_tecnico", e),
                   ("P_min_kw", sc), ("H_min_m", sc), ("L_max_m", sc), ("lettura", sc)):
        if k in sez:
            out[k] = sez[k]
    if "lettura_predefinita" in sc:
        out["lettura"] = sc["lettura_predefinita"]
    return out


def area_max_km2() -> float:
    return float((regole().get("scouting") or {}).get("area_max_km2") or AREA_MAX_KM2)


@lru_cache(maxsize=1)
def fer_x() -> dict:
    f = Path(__file__).with_name("idro_fer_x.toml")
    try:
        return tomllib.loads(f.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {"classi": [], "classe": []}


def ricavo_fer_x(potenza_kw: float | None) -> dict:
    """{valore (€/MWh o None), classe, accesso, nota, fonti} della tariffa di riferimento FER X per la potenza."""
    t = fer_x()
    p = float(potenza_kw or 0)
    for c in t.get("classe") or []:
        if float(c.get("da_kw", 0)) < p <= float(c.get("a_kw", 1e12)) or (p == 0 and float(c.get("da_kw", 0)) == 0):
            v = c.get("ricavo_eur_mwh")
            v = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
            return {"valore": v, "classe": c.get("id"), "accesso": c.get("accesso"),
                    "nota": c.get("nota") or (t.get("nota") if v is not None else "inserisci il tuo valore"),
                    "fonti": list(c.get("fonti") or [])}
    return {"valore": None, "classe": None, "accesso": None, "nota": "inserisci il tuo valore", "fonti": []}


# ---------------------------------------------------------------------------------------------- geometria
_TRASF: dict = {}


def _trasforma(g, verso: str):
    import numpy as np
    import shapely
    from pyproj import Transformer
    if verso not in _TRASF:
        a, b = ("EPSG:4326", "EPSG:3035") if verso == "m" else ("EPSG:3035", "EPSG:4326")
        _TRASF[verso] = Transformer.from_crs(a, b, always_xy=True)
    t = _TRASF[verso]
    return shapely.transform(g, lambda xy: np.column_stack(t.transform(xy[:, 0], xy[:, 1])))


def km2(g) -> float:
    return float(_trasforma(g, "m").area) / 1e6 if g is not None and not g.is_empty else 0.0


def _dist_m(lon1, lat1, lon2, lat2) -> float:
    r = math.pi / 180
    a = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 2 * 6371000 * math.asin(min(1.0, math.sqrt(a)))


def _forma(gj: dict | None, tipi: tuple[str, ...]):
    from shapely.geometry import shape
    from shapely.ops import unary_union
    if not isinstance(gj, dict):
        raise HTTPException(422, "Geometria mancante.")
    try:
        if gj.get("type") == "FeatureCollection":
            g = unary_union([shape(f["geometry"]) for f in (gj.get("features") or [])[:200]])
        elif gj.get("type") == "Feature":
            g = shape(gj["geometry"])
        else:
            g = shape(gj)
    except Exception:   # noqa: BLE001
        raise HTTPException(422, "Geometria non valida: serve GeoJSON in lon/lat.") from None
    if g.is_empty or g.geom_type not in tipi:
        raise HTTPException(422, f"Geometria non valida: serve {' o '.join(tipi)}.")
    if not g.is_valid:
        from shapely.validation import make_valid
        g = make_valid(g)
        if g.geom_type == "GeometryCollection":
            g = unary_union([x for x in g.geoms if x.geom_type in ("Polygon", "MultiPolygon")])
    o, s, e, n = g.bounds
    if not (6 < o and e < 19 and 35 < s and n < 48):
        raise HTTPException(422, "L'area è fuori dall'Italia.")
    return g


# ---------------------------------------------------------------------------------------------- comuni
def trova_comune(q: str) -> dict:
    """Comune per codice ISTAT (6 cifre) o nome (anche «Nome (PR)»), dall'elenco dei comuni del server."""
    from . import fv_vincoli as F
    q = str(q or "").strip()
    if not q:
        raise HTTPException(422, "Indica il comune.")
    cm = F.comuni()
    if re.fullmatch(r"\d{5,6}", q):
        r = [c for c in cm if c["istat"] == q.zfill(6)]
    else:
        m = re.fullmatch(r"(.+?)\s*\(([A-Za-z]{2})\)", q)
        nome, prov = (m.group(1), m.group(2).upper()) if m else (q, None)
        r = [c for c in cm if F._piano(c["nome"]) == F._piano(nome) and (not prov or str(c["provincia"] or "").upper() == prov)]
    if not r:
        raise HTTPException(404, f"Comune «{q}» non trovato: scrivi il nome come nell'elenco ISTAT o il codice ISTAT.")
    if len(r) > 1:
        scelte = ", ".join(f"{c['nome']} ({c['provincia']}, ISTAT {c['istat']})" for c in r[:6])
        raise HTTPException(422, f"Più comuni con questo nome: {scelte}. Indica il codice ISTAT o la provincia.")
    return dict(r[0])


# ---------------------------------------------------------------------------------------------- richiesta
class AreaIn(BaseModel):
    """Area dello scouting. `geometria`: confine del comune (ISTAT, dal browser), poligono dell'area GSE della cabina (dal
    browser, solo per il calcolo: mai salvato né rimandato) o poligono disegnato; `linea` per il tratto di fiume."""
    model_config = ConfigDict(extra="forbid")
    tipo: Literal["comune", "cabina", "fiume", "poligono"]
    comune: str | None = Field(None, max_length=80)
    cod_ac: str | None = Field(None, max_length=20)
    nome: str | None = Field(None, max_length=120)
    geometria: dict | None = None
    linea: dict | None = None
    fascia_m: float = Field(FASCIA_FIUME_M, ge=50, le=3000)

    @field_validator("cod_ac")
    @classmethod
    def _codice(cls, v):
        if v and not RE_COD_AC.fullmatch(v):
            raise ValueError("codice dell'area GSE non valido")
        return v or None


class ParametriIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lettura: Literal["norma", "prudente"] | None = None
    H_min_m: float | None = Field(None, ge=1, le=1000)
    P_min_kw: float | None = Field(None, ge=1, le=100_000)
    rendimento: float | None = Field(None, ge=0.4, le=0.95)
    giorni_progetto: int | None = Field(None, ge=10, le=365)
    minimo_tecnico: float | None = Field(None, ge=0.0, le=0.6)
    L_max_m: float | None = Field(None, ge=100, le=10_000)


class EconomiaIn(BaseModel):
    """Riquadro facoltativo «Valori economici (tuoi)»: nessun valore = niente economia; ricavo vuoto = FER X se c'è."""
    model_config = ConfigDict(extra="forbid")
    costo_eur_kw: float | None = Field(None, ge=0, le=100_000)
    ricavo_eur_mwh: float | None = Field(None, ge=0, le=2_000)


class Scouting(BaseModel):
    model_config = ConfigDict(extra="forbid")
    area: AreaIn
    parametri: ParametriIn = Field(default_factory=ParametriIn)
    economia: EconomiaIn | None = None
    alternativa_id: str | None = Field(None, max_length=120)     # solo per la relazione: l'alternativa da approfondire


class Approfondisci(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alternativa: dict
    parametri: ParametriIn = Field(default_factory=ParametriIn)
    economia: EconomiaIn | None = None


def _errori(e: ValidationError) -> str:
    from . import report
    return report.errori_in_italiano(e)


async def _corpo(request: Request, modello):
    corpo = await request.body()
    if len(corpo) > CORPO_MAX:
        raise HTTPException(413, "Richiesta troppo grande.")
    try:
        return modello.model_validate_json(corpo)
    except ValidationError as e:
        raise HTTPException(422, _errori(e)) from None


def parametri_usati(p: ParametriIn) -> dict:
    d = predefiniti()
    for k, v in p.model_dump().items():
        if v is not None:
            d[k] = v
    return d


def area_da(a: AreaIn) -> tuple[object, dict]:
    """(geometria shapely 4326, descrizione senza geometria) dell'area dello scouting; HTTPException se manca o è troppo
    grande. La descrizione non contiene mai il poligono dell'area GSE: solo il codice."""
    from shapely.geometry import Point
    massimo = area_max_km2()
    desc: dict = {"tipo": a.tipo}
    if a.tipo == "comune":
        c = trova_comune(a.comune or a.nome or "")
        desc.update(nome=c["nome"], istat=c["istat"], provincia=c.get("provincia"), regione=c.get("regione") or "",
                    attribuzione="Confine: ISTAT (CC BY 4.0), generalizzato")
        if a.geometria is None:
            raise HTTPException(422, "Manca il confine del comune: ricarica la pagina e riprova.")
        g = _forma(a.geometria, ("Polygon", "MultiPolygon"))
        if c.get("lon") is not None and c.get("lat") is not None and not g.buffer(0.02).contains(Point(c["lon"], c["lat"])):
            raise HTTPException(422, f"Il confine mandato non è quello del comune di {c['nome']}.")
        # un comune intero va sempre bene (decisione: «al massimo un comune»), anche se più grande dell'area massima
    elif a.tipo == "cabina":
        if not a.cod_ac:
            raise HTTPException(422, "Indica il codice dell'area convenzionale (COD_AC) della cabina primaria.")
        if a.geometria is None:
            raise HTTPException(422, "Manca il poligono dell'area GSE: la pagina lo legge dal servizio del GSE; riprova.")
        g = _forma(a.geometria, ("Polygon", "MultiPolygon"))
        desc.update(cod_ac=a.cod_ac, nome=f"area convenzionale {a.cod_ac}", attribuzione=ATTRIBUZIONE_GSE, nota=NOTA_GSE)
    elif a.tipo == "fiume":
        linea = _forma(a.linea, ("LineString", "MultiLineString"))
        g = _trasforma(_trasforma(linea, "m").buffer(a.fascia_m, cap_style="round"), "g")
        desc.update(nome=(a.nome or "tratto di fiume disegnato")[:120], fascia_m=a.fascia_m,
                    lunghezza_m=round(float(_trasforma(linea, "m").length)))
    else:
        g = _forma(a.geometria, ("Polygon", "MultiPolygon"))
        desc.update(nome=(a.nome or "poligono disegnato")[:120])
    k = km2(g)
    desc["km2"] = round(k, 2)
    if a.tipo != "comune" and k > massimo:
        raise HTTPException(400, f"Area troppo grande: {k:,.0f} km²; al massimo {massimo:,.0f} km² (circa un comune). "
                                 "Scegli un comune o disegna un'area più piccola.".replace(",", "."))
    if k <= 0:
        raise HTTPException(422, "L'area è vuota.")
    return g, desc


# ---------------------------------------------------------------------------------------------- valutazioni all'ora
def impronta(r: Scouting) -> str:
    """Impronta dello scouting senza lettura, economia e alternativa: rivedere, approfondire o scaricare la relazione della
    stessa analisi non conta di nuovo."""
    d = r.model_dump(mode="json", exclude={"economia": True, "alternativa_id": True, "parametri": {"lettura"}})
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def _valutazioni():
    from . import fv_vincoli as F
    global valutazioni
    if valutazioni is None:
        valutazioni = F.Valutazioni()
    return valutazioni


valutazioni = None


def conta_valutazioni(request: Request, r: Scouting) -> bool:
    """429 se lo scouting è nuovo e le valutazioni dell'ora sono finite; True se l'ha contato."""
    ip = P.chiave_ip(request)
    v = _valutazioni()
    nuove = v.nuove(ip, [impronta(r)])
    if nuove:
        P.limita(request, VALUTAZIONI, len(nuove))
        v.segna(ip, nuove)
    return bool(nuove)


def intestazione_valutazioni(request: Request) -> dict[str, str]:
    n, finestra = P.soglia(VALUTAZIONI)
    usate = P.limiti.usate(P.chiave_ip(request), VALUTAZIONI, finestra)
    return {"X-EuGEnio-Valutazioni": f"{max(0, n - usate)}/{n}",
            "Access-Control-Expose-Headers": "X-EuGEnio-Valutazioni, Retry-After, X-EuGEnio-Limite"}


# ---------------------------------------------------------------------------------------------- rete elettrica (H10)
def funzione_rete():
    """Funzione (lon, lat) → cabina primaria più vicina con saturazione e inversione di flusso (dati letti una volta), o
    None se la tabella di raccordo non c'è. Stesse fonti di fv_vincoli.rete_vicina: posizioni OpenStreetMap (ODbL), area
    GSE solo come codice, saturazione e inversione di e-distribuzione."""
    try:
        from . import rete
        per_cp, altre = rete.raccordo()
    except Exception:   # noqa: BLE001
        return None
    voci = [r for r in list(per_cp.values()) + list(altre) if r.get("lat") is not None and r.get("lon") is not None]
    if not voci:
        return None
    sat, inv = {}, {}
    try:
        db = rete.connetti(scrittura=False)
        try:
            sat = rete.stato_saturazione(db)["cabine"]
            inv = rete._inversioni_attuali(db) if hasattr(rete, "_inversioni_attuali") else {}
        finally:
            db.close()
    except Exception:   # noqa: BLE001 - senza saturazione restano posizioni e codici
        pass

    def cabina(lon: float, lat: float) -> dict:
        r = min(voci, key=lambda x: _dist_m(lon, lat, x["lon"], x["lat"]))
        cod = r.get("cod_cp_ed") or ""
        s = sat.get(cod) or {}
        i = rete._campi_inversione(inv.get(cod)) if cod and hasattr(rete, "_campi_inversione") else {}
        return {"disponibile": True, "nome": r.get("nome_cp_ed") or r.get("osm_nome") or "", "codice_cp": cod,
                "area_gse": r.get("cod_ac") or "", "gestore": r.get("gestore") or "",
                "distanza_m": round(_dist_m(lon, lat, r["lon"], r["lat"])), "livello": s.get("livello"),
                "lon": round(float(r["lon"]), 6), "lat": round(float(r["lat"]), 6),
                "data_saturazione": s.get("data"), "inversione": i.get("inversione"),
                "inversione_letta": i.get("inversione_letta", False), "anno_inversione": i.get("anno_inversione"),
                "fonte": "posizioni © contributori OpenStreetMap (ODbL 1.0); saturazione e inversione: e-distribuzione S.p.A."}
    return cabina


def esito_h10(cab: dict | None) -> dict:
    """Controllo H10 (rete elettrica) dalla cabina primaria più vicina."""
    if not cab:
        return {"id": "H10", "esito": "non_disponibile", "motivo": "posizioni delle cabine primarie non ancora sul server",
                "fonte": "EuGEnio – rete elettrica"}
    nome = cab.get("nome") or cab.get("codice_cp") or "senza nome"
    km = (cab.get("distanza_m") or 0) / 1000
    parti = [f"cabina primaria {nome} a {km:.1f} km".replace(".", ",")]
    esito = "ok"
    liv = cab.get("livello")
    if liv in ("ROSSO", "ARANCIONE"):
        esito = "segnala"
        parti.append(f"saturazione {liv.lower()}")
    elif liv == "GIALLO":
        esito = "segnala"
        parti.append("saturazione gialla")
    elif liv is None:
        parti.append("saturazione non nota")
    if cab.get("inversione"):
        esito = "segnala"
        parti.append(f"inversione di flusso in almeno il {cab['inversione']} delle ore")
    if km > 10:
        esito = "segnala"
        parti.append("cabina lontana: connessione da verificare con il gestore")
    if liv is None and not cab.get("inversione") and esito == "ok":
        esito = "segnala"
    return {"id": "H10", "esito": esito, "motivo": "; ".join(parti), "fonte": cab.get("fonte") or ""}


def completa_rete(out: dict, cabina) -> None:
    """Per ogni alternativa: campo `rete` (cabina più vicina alla restituzione) e H10 se il motore non l'ha dato."""
    cache: dict = {}
    for a in out.get("alternative") or []:
        punto = a.get("restituzione") or a.get("presa")
        cab = None
        if cabina and isinstance(punto, (list, tuple)) and len(punto) >= 2:
            k = (round(float(punto[0]), 3), round(float(punto[1]), 3))
            if k not in cache:
                try:
                    cache[k] = cabina(float(punto[0]), float(punto[1]))
                except Exception:   # noqa: BLE001
                    cache[k] = None
            cab = cache[k]
        if cab and not a.get("rete"):
            a["rete"] = {k: cab.get(k) for k in ("nome", "codice_cp", "area_gse", "gestore", "distanza_m", "livello",
                                                   "inversione", "anno_inversione", "lon", "lat")}
        cs = a.setdefault("controlli", [])
        h = next((c for c in cs if c.get("id") == "H10"), None)
        if h is None:
            cs.append(esito_h10(cab))
        elif h.get("esito") == "non_disponibile" and cab:
            h.update(esito_h10(cab))


# ---------------------------------------------------------------------------------------------- economia
def calcola_economia(a: dict, e: EconomiaIn | None) -> dict | None:
    """Economia semplice di un'alternativa con i valori dell'utente (o la tariffa FER X dove c'è). Mai prezzi GME."""
    if e is None:
        return None
    p, en = float(a.get("potenza_kw") or 0), float(a.get("energia_mwh") or 0)
    fx = ricavo_fer_x(p)
    if e.ricavo_eur_mwh is not None:
        ricavo, fonte = float(e.ricavo_eur_mwh), "valore inserito dall'utente"
    elif fx["valore"] is not None:
        ricavo, fonte = fx["valore"], "tariffa di riferimento FER X (DM 18/06/2026), da verificare con il GSE"
    else:
        ricavo, fonte = None, "inserisci il tuo valore (" + (fx["nota"] or "nessuna tariffa di riferimento") + ")"
    out = {"costo_eur_kw": e.costo_eur_kw, "ricavo_eur_mwh": ricavo, "fonte_ricavo": fonte,
           "fonte_costo": "valore inserito dall'utente" if e.costo_eur_kw is not None else "non inserito",
           "fer_x": {"classe": fx["classe"], "accesso": fx["accesso"], "nota": fx["nota"]}}
    out["investimento_eur"] = round(e.costo_eur_kw * p) if e.costo_eur_kw is not None else None
    out["ricavo_eur_anno"] = round(ricavo * en) if ricavo is not None else None
    if out["investimento_eur"] and out["ricavo_eur_anno"]:
        out["anni_ritorno_semplice"] = round(out["investimento_eur"] / out["ricavo_eur_anno"], 1)
    else:
        out["anni_ritorno_semplice"] = None
    # nomi del motore (contratto § 3)
    out.update(ricavo_annuo_eur=out["ricavo_eur_anno"], ritorno_anni=out["anni_ritorno_semplice"],
               nota="valori inseriti dall'utente" if fonte.startswith("valore inserito") and e.costo_eur_kw is not None
               else f"costo: {out['fonte_costo']}; ricavo: {fonte}")
    return out


# ---------------------------------------------------------------------------------------------- scouting
CHIAVI_VIETATE = ("geometria", "poligono", "area_geojson", "area_gse_geometria")


def _togli_geometrie_area(x, poligono_testo: str | None):
    """Toglie dalla risposta ogni copia dell'area mandata dal browser (poligono GSE: mai rimandato)."""
    if isinstance(x, dict):
        for k in list(x):
            if k in CHIAVI_VIETATE:
                del x[k]
            else:
                _togli_geometrie_area(x[k], poligono_testo)
    elif isinstance(x, list):
        for v in x:
            _togli_geometrie_area(v, poligono_testo)


def _chiama(f, *args, **kw):
    """Chiama f passando solo le parole chiave che accetta (il motore può non conoscere `rete`)."""
    try:
        sig = inspect.signature(f)
        if not any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values()):
            kw = {k: v for k, v in kw.items() if k in sig.parameters}
    except (TypeError, ValueError):
        pass
    return f(*args, **kw)


def rete_elettrica(cabina):
    """Funzione H10 per il motore, nella forma di `fv_vincoli.rete_vicina` (contratto § 3): {disponibile, piu_vicina, fonti}."""
    if cabina is None:
        return None

    def f(lon: float, lat: float) -> dict:
        try:
            c = cabina(lon, lat)
        except Exception:   # noqa: BLE001
            return {"disponibile": False, "nota": "cabine primarie non lette"}
        return {"disponibile": True, "piu_vicina": c, "fonti": [c.get("fonte") or ""]}
    return f


def dati_fv() -> Path | None:
    """Archivi della fase 18 (vincoli H5–H7, strade H11) per il motore."""
    try:
        from . import fv_vincoli as F
        return F.cartella()
    except Exception:   # noqa: BLE001
        return None


def parametri_motore(r: Scouting, par: dict, desc: dict) -> dict:
    out = dict(par)
    out.update(tipo_area=r.area.tipo, nome_area=desc.get("nome"))
    if desc.get("cod_ac"):
        out["cod_ac"] = desc["cod_ac"]
    if desc.get("regione"):
        out["regione"] = desc["regione"]
    if r.economia is not None:      # nel motore solo i valori dell'utente; il ricavo FER X lo aggiunge calcola_economia
        out.update(costo_eur_kw=r.economia.costo_eur_kw, ricavo_eur_mwh=r.economia.ricavo_eur_mwh)
    return out


def _errore_motore(e: Exception):
    if IS is not None and isinstance(e, getattr(IS, "AreaNonAmmessa", ())):
        raise HTTPException(400, str(e)[:300]) from None
    if isinstance(e, ValueError):
        raise HTTPException(422, str(e)[:300]) from None


def esegui(r: Scouting) -> dict:
    """Scouting completo (sincrono: va in un thread). Il poligono dell'area resta solo in memoria per questa chiamata."""
    from shapely.geometry import mapping
    _pronto()
    g, desc = area_da(r.area)
    par = parametri_usati(r.parametri)
    cabina = funzione_rete()
    try:
        out = _chiama(IS.analizza, mapping(g), parametri_motore(r, par, desc), archivi(), dati_fv=dati_fv(),
                      rete_elettrica=rete_elettrica(cabina))
    except HTTPException:
        raise
    except Exception as e:
        _errore_motore(e)
        log.exception("idro: scouting non riuscito")
        raise HTTPException(500, "Scouting non riuscito: riprova o scegli un'altra area.") from None
    out = dict(out or {})
    _togli_geometrie_area(out, None)
    out.setdefault("versione", VERSIONE)
    out.setdefault("alternative", [])
    out["parametri"] = {**par, **(out.get("parametri") or {})}
    out["parametri"]["lettura"] = par["lettura"]
    for k in ("tipo_area", "nome_area", "cod_ac", "costo_eur_kw", "ricavo_eur_mwh"):
        out["parametri"].pop(k, None)
    out["area"] = {**{k: v for k, v in (out.get("area") or {}).items() if k in ("tipo", "km2", "nome", "cod_ac")}, **desc}
    out.setdefault("area_km2", desc["km2"])
    if not out.get("regione") and desc.get("regione"):
        out["regione"] = desc["regione"]
    completa_rete(out, cabina)
    for a in out["alternative"]:
        a.setdefault("tipo_nome", TIPI.get(str(a.get("tipo")), ""))
        a.pop("economia", None)
        ec = calcola_economia(a, r.economia)
        if ec:
            a["economia"] = ec
    out["economia_attiva"] = r.economia is not None
    out["avvertenza"] = AVVERTENZA
    lic = list(out.get("licenze") or [])
    visti = {json.dumps(x, sort_keys=True, ensure_ascii=False) if isinstance(x, dict) else str(x) for x in lic}
    for x in LICENZE:
        if x["id"] == "gse" and r.area.tipo != "cabina":
            continue
        k = json.dumps(x, sort_keys=True, ensure_ascii=False)
        if k not in visti:
            lic.append(x)
    out["licenze"] = lic
    if r.area.tipo == "cabina":
        out["nota_area_gse"] = f"{NOTA_GSE}; {ATTRIBUZIONE_GSE}"
    return out


def trova_alternativa(esito: dict, aid: str | None) -> dict | None:
    if not aid:
        return None
    return next((a for a in esito.get("alternative") or [] if str(a.get("id")) == aid), None)


def esegui_approfondimento(alternativa: dict, p: ParametriIn, e: EconomiaIn | None = None) -> dict:
    if IA is None or not hasattr(IA, "approfondisci"):
        raise HTTPException(503, "Approfondimento non installato su questo server.")
    par = parametri_usati(p)
    if e is not None:
        par.update(costo_eur_kw=e.costo_eur_kw, ricavo_eur_mwh=e.ricavo_eur_mwh)
    try:
        out = _chiama(IA.approfondisci, alternativa, dict(par), archivi(), dati_fv=dati_fv(),
                      rete_elettrica=rete_elettrica(funzione_rete()))
    except HTTPException:
        raise
    except Exception as ex:
        _errore_motore(ex)
        log.exception("idro: approfondimento non riuscito")
        raise HTTPException(500, "Approfondimento non riuscito: riprova.") from None
    out = dict(out or {})
    _togli_geometrie_area(out, None)
    out.setdefault("id", alternativa.get("id"))
    out["parametri"] = {**par, **(out.get("parametri") or {})}
    rivalutata = out.get("alternativa") if isinstance(out.get("alternativa"), dict) else {}
    base = {**alternativa, **{k: v for k, v in rivalutata.items() if k in ("potenza_kw", "energia_mwh")},
            **{k: v for k, v in out.items() if k in ("potenza_kw", "energia_mwh")}}
    if isinstance(rivalutata, dict):
        rivalutata.pop("economia", None)
    ec = calcola_economia(base, e)
    if ec:
        out["economia"] = ec
        if rivalutata:
            rivalutata["economia"] = ec
    return out


# ---------------------------------------------------------------------------------------------- rotte
@router.get("/info")
def info(request: Request):
    d = archivi()
    presenti = []
    if d.exists():
        for f in sorted(d.glob("*.sqlite")):
            i = _info_sqlite(f)
            presenti.append({"file": f.name, "nome": i.get("nome", ""), "licenza": i.get("licenza", ""),
                             "data": i.get("data_costruzione", ""), "n_elementi": i.get("n_elementi", "")})
    cop = None
    try:
        from idro import impianti as II
        cop = II.copertura(d)
    except Exception:   # noqa: BLE001 - motore o archivio mancanti
        cop = None
    t = fer_x()
    return {"disponibile": IS is not None and hasattr(IS, "analizza"),
            "approfondimento": IA is not None and hasattr(IA, "approfondisci"),
            "versione": VERSIONE, "archivi": presenti, "copertura": cop or [],
            "parametri": predefiniti(), "nomi_parametri": NOMI_PARAMETRI, "area_max_km2": area_max_km2(),
            "valutazioni_ora": P.soglia(VALUTAZIONI)[0], "tipi": TIPI, "letture": ["prudente", "norma"],
            "fer_x": {"fonte": t.get("fonte"), "data_verifica": t.get("data_verifica"), "classi": t.get("classe") or []},
            "licenze": LICENZE, "avvertenza": AVVERTENZA,
            "strati": [{"id": k, **{kk: v for kk, v in s.items() if kk != "file"}} for k, s in STRATI.items()]}


def _info_sqlite(f: Path) -> dict:
    try:
        con = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        try:
            return dict(con.execute("SELECT chiave, valore FROM info").fetchall())
        finally:
            con.close()
    except sqlite3.Error:
        return {}


@router.post("/scouting")
async def scouting(request: Request, response: Response):
    P.limita(request, LIMITE, PESI["scouting"])
    P.richiedi_sessione(request)
    r = await _corpo(request, Scouting)
    _pronto()
    conta_valutazioni(request, r)
    response.headers.update(intestazione_valutazioni(request))
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(esegui, r)


@router.post("/approfondisci")
async def approfondisci(request: Request):
    P.limita(request, LIMITE, PESI["approfondisci"])
    P.richiedi_sessione(request)
    r = await _corpo(request, Approfondisci)
    if len(json.dumps(r.alternativa)) > 300_000:
        raise HTTPException(413, "Alternativa troppo grande.")
    return await run_in_threadpool(esegui_approfondimento, r.alternativa, r.parametri, r.economia)


@router.post("/relazione")
async def relazione(request: Request, formato: str = "pdf"):
    if formato not in ("pdf", "docx"):
        raise HTTPException(400, "La relazione si scarica in PDF o in Word (.docx).")
    P.limita(request, LIMITE, PESI["relazione"])
    P.richiedi_sessione(request)
    r = await _corpo(request, Scouting)
    _pronto()
    conta_valutazioni(request, r)            # lo scouting già fatto nell'ora non si conta di nuovo
    esito = await run_in_threadpool(esegui, r)     # numeri rifatti sul server, mai quelli del browser
    alt, appro = trova_alternativa(esito, r.alternativa_id), None
    if r.alternativa_id and alt is None:
        raise HTTPException(404, "Alternativa non trovata nello scouting: rifai l'analisi.")
    if alt is not None and IA is not None:
        try:
            appro = await run_in_threadpool(esegui_approfondimento, alt, r.parametri, r.economia)
        except HTTPException as e:
            appro = {"errore": str(e.detail)[:300]}
        if isinstance((appro or {}).get("alternativa"), dict) and appro["alternativa"].get("id") == alt.get("id"):
            alt = {**alt, **appro["alternativa"]}
    from . import idro_relazione as RZ
    contenuto = await run_in_threadpool(RZ.file, esito, alt, appro, formato)
    nome = RZ.nome_file(esito, formato)
    return Response(contenuto, media_type=RZ.FORMATI[formato], headers={
        "Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff", **intestazione_valutazioni(request)})


# ---------------------------------------------------------------------------------------------- strati della mappa
STRATI = {
    "rete": {"nome": "Rete dei fiumi (EuGEnio dal DTM)", "licenza": "CC BY 4.0",
             "attribuzione": "Rete di drenaggio: elaborazione EuGEnio da HR-DTM-5m (CNR-IRPI, CC BY 4.0) e HydroBASINS"},
    "impianti": {"nome": "Impianti esistenti (JRC, GEM, IAR-HP, PoliMi, RSE, Arpae ER, catasti regionali)",
                 "licenza": "CC BY 4.0", "file": "impianti.sqlite",
                 "attribuzione": "JRC Hydro-power plants database, Global Energy Monitor, IAR-HP, PoliMi, RSE, Arpae "
                                 "Emilia-Romagna (CC BY 4.0); catasti delle derivazioni di Bolzano (CC0 1.0), Trento, "
                                 "Liguria, Piemonte, Toscana, Calabria (CC BY 4.0), Veneto e Friuli Venezia Giulia "
                                 "(IODL 2.0), Città metropolitana di Milano (CC0 1.0)"},
    "impianti_osm": {"nome": "Impianti, sbarramenti e mulini (OpenStreetMap)", "licenza": "ODbL 1.0",
                     "file": "impianti_osm.sqlite", "attribuzione": "© contributori OpenStreetMap (ODbL 1.0)"},
    "canali_osm": {"nome": "Canali (OpenStreetMap)", "licenza": "ODbL 1.0", "file": "canali_osm.sqlite",
                   "attribuzione": "© contributori OpenStreetMap (ODbL 1.0)"},
    "sottesi": {"nome": "Tratti sottesi dagli impianti esistenti", "licenza": "CC BY 4.0",
                "attribuzione": "Elaborazione EuGEnio da rete dei fiumi e impianti CC BY 4.0"},
}


def _bbox(bbox: str) -> tuple[float, float, float, float]:
    try:
        o, s, e, n = (float(x) for x in bbox.split(","))
    except ValueError:
        raise HTTPException(400, "bbox: ovest,sud,est,nord in gradi") from None
    if not (o < e and s < n) or (e - o) * (n - s) > STRATI_GRADI2:
        raise HTTPException(400, f"Riquadro non valido o più grande di {STRATI_GRADI2} gradi²: avvicinati.")
    return o, s, e, n


def _vietato(props: dict) -> bool:
    """Elementi che non si mostrano mai: AMBER e Terna (solo elaborazioni)."""
    t = json.dumps(props, ensure_ascii=False).lower()
    return "amber" in str(props.get("fonte", "")).lower() or "amber" in str(props.get("fonti", "")).lower() \
        or "terna" in str(props.get("fonte", "")).lower() or '"mostrabile": false' in t


def strato_rete(bb) -> dict:
    from shapely import wkb
    from shapely.geometry import mapping
    feats = []
    for f in sorted(archivi().glob("rete_*.sqlite")):
        try:
            con = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        except sqlite3.Error:
            continue
        try:
            righe = con.execute(
                "SELECT t.id, t.wkb, t.nome, t.area_monte_km2, t.area_valle_km2, t.ordine, t.lunghezza_m FROM tratti t "
                "JOIN tratti_rt r ON r.id = t.id WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ? "
                "LIMIT ?", (bb[0], bb[2], bb[1], bb[3], STRATI_MAX + 1)).fetchall()
        except sqlite3.Error:
            righe = []
        finally:
            con.close()
        if len(righe) > STRATI_MAX:
            return {"type": "FeatureCollection", "features": [], "troppi": True}
        for i, b, nome, am, av, o, l in righe:
            try:
                g = wkb.loads(b)
            except Exception:   # noqa: BLE001
                continue
            feats.append({"type": "Feature", "geometry": mapping(g), "properties": {
                "id": i, "nome": nome or "", "area_km2": round(float(av or am or 0), 1), "ordine": o,
                "lunghezza_m": round(float(l or 0))}})
    return {"type": "FeatureCollection", "features": feats}


CAMPI_IMPIANTI = ("fonte", "fonti", "potenza_mw", "salto_m", "tipo_impianto", "posizione", "stato", "licenza")


def strato_impianti(id_: str, bb) -> dict:
    from fv_vincoli import archivio as FR
    f = archivi() / STRATI[id_]["file"]
    if not f.exists():
        return {"type": "FeatureCollection", "features": [], "disponibile": False}
    if not FR.archivio_mostrabile(f):
        raise HTTPException(403, "La licenza di questo archivio non permette di mostrarne gli elementi: si usa solo per l'analisi.")
    if FR.conta(f, bb) > STRATI_MAX:
        return {"type": "FeatureCollection", "features": [], "troppi": True}
    from shapely.geometry import mapping
    feats = []
    for g, nome, tipo, attr in FR.cerca(f, bb):
        attr = attr if isinstance(attr, dict) else {}
        if _vietato(attr):
            continue
        if id_ != "impianti" and attr.get("doppione_di"):    # i doppioni si mostrano una volta sola (strato CC BY)
            continue
        feats.append({"type": "Feature", "geometry": mapping(g), "properties": {
            "nome": nome or "", "tipo": tipo or "", **{k: attr.get(k) for k in CAMPI_IMPIANTI if attr.get(k) not in (None, "")}}})
    return {"type": "FeatureCollection", "features": feats}


def strato_sottesi(bb) -> dict:
    try:
        from idro import impianti as II
    except ImportError:
        return {"type": "FeatureCollection", "features": [], "disponibile": False}
    reti = sorted(archivi().glob("rete_*.sqlite"))
    if not reti or not (archivi() / "impianti.sqlite").exists():
        return {"type": "FeatureCollection", "features": [], "disponibile": False}
    feats = []
    for rf in reti:
        try:
            for s in II.sottesi(archivi(), rf, bb):
                if s.get("tracciato"):
                    # (19/12) `impianto` è la chiave (testo), non un dizionario: prima ogni tratto finiva nell'eccezione
                    if _vietato(s):
                        continue
                    feats.append({"type": "Feature", "geometry": s["tracciato"], "properties": {
                        "stato": s.get("stato"), "condotta": s.get("stato") == "condotta",
                        "impianto": s.get("nome") or str(s.get("impianto") or ""),
                        "salto_m": s.get("salto_m"), "lunghezza_m": s.get("lunghezza_m")}})
        except Exception:   # noqa: BLE001
            log.exception("idro: tratti sottesi non calcolati")
    return {"type": "FeatureCollection", "features": feats[:STRATI_MAX]}


@router.get("/strati")
def strati(request: Request, id: str, bbox: str):
    P.limita(request, LIMITE, PESI["strati"])
    if id not in STRATI:          # AMBER (amber.sqlite, mostrabile = false) e Terna non sono mai strati: solo elaborazioni
        raise HTTPException(404, "Strato sconosciuto.")
    bb = _bbox(bbox)
    try:
        if id == "rete":
            gj = strato_rete(bb)
        elif id == "sottesi":
            gj = strato_sottesi(bb)
        else:
            gj = strato_impianti(id, bb)
    except sqlite3.Error:
        raise HTTPException(503, "Archivio dello strato non leggibile.") from None
    s = STRATI[id]
    return {**gj, "disponibile": gj.get("disponibile", True), "strato": id, "nome": s["nome"], "licenza": s["licenza"],
            "attribuzione": s["attribuzione"]}


# ---------------------------------------------------------------------------------------------- mappa dei siti
# Rinnovabili › «Siti idroelettrici» (idro-siti.html, 20/12/2026, richiesta di Paolo): tutte le centrali dell'unione degli
# archivi degli impianti esistenti (CC BY e OpenStreetMap senza doppioni), in una risposta sola e compatta, per la mappa
# nazionale con lo slider della potenza e la ricerca con la tabella. Solo `tipo = centrale` (non prese, restituzioni,
# sbarramenti, mulini né dismessi), solo in Italia (le righe JRC dei paesi confinanti restano fuori), mai AMBER né Terna,
# mai titolari (gli archivi non li hanno). Il comune è quello della fonte: la pagina lo ricalcola dai confini ISTAT.
TIPOLOGIE = {"fluente": "Acqua fluente", "bacino": "A bacino (serbatoio)", "pompaggio": "Pompaggio", "nd": "Non indicata"}
_TIPOLOGIA_CODICI = {"HROR": "fluente", "HDAM": "bacino", "HPHS": "pompaggio"}
_TIPOLOGIA_PAROLE = (("pompag", "pompaggio"), ("pump", "pompaggio"), ("fluent", "fluente"), ("run", "fluente"),
                     ("serbato", "bacino"), ("bacino", "bacino"), ("invaso", "bacino"), ("storage", "bacino"),
                     ("reservoir", "bacino"))
NOMI_FONTI = {"arpae_er": "Arpae Emilia-Romagna", "rse": "RSE", "jrc": "JRC", "gem": "Global Energy Monitor",
              "iarhp": "IAR-HP", "polimi": "PoliMi", "atlaimpianti": "GSE Atlaimpianti", "osm": "OpenStreetMap",
              "cat_bolzano": "Catasto Bolzano", "cat_trento": "Catasto Trento", "cat_liguria": "Catasto Liguria",
              "cat_piemonte": "Catasto Piemonte", "cat_fvg": "Catasto FVG", "cat_vda": "Catasto Valle d'Aosta",
              "cat_milano": "Catasto Città metropolitana di Milano", "cat_calabria": "Catasto Calabria",
              "cat_basilicata": "Catasto Basilicata", "cat_toscana": "Catasto Toscana", "cat_veneto": "Catasto Veneto"}
COLONNE_SITI = ("id", "nome", "lon", "lat", "regione", "comune", "potenza_kw", "potenza_da", "tipologia", "salto_m",
                "fonte", "n_fonti", "stato", "posizione", "licenza")


def tipologia(a: dict) -> str:
    """fluente / bacino / pompaggio / nd dal tipo dell'impianto (HROR, HDAM, HPHS) o dalla tipologia scritta dalla fonte."""
    t = str(a.get("tipo_impianto") or "").strip().upper()
    if t in _TIPOLOGIA_CODICI:
        return _TIPOLOGIA_CODICI[t]
    testo = " ".join(str(a.get(k) or "") for k in ("tipologia_arpae", "tecnologia", "tipologia")).lower()
    for parola, cod in _TIPOLOGIA_PAROLE:
        if parola in testo:
            return cod
    return "nd"


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def potenza_sito(a: dict) -> tuple[float | None, str]:
    """(kW, origine): la potenza installata (potenza_mw) se c'è, altrimenti la potenza nominale di concessione."""
    mw = _num(a.get("potenza_mw"))
    if mw is not None and mw > 0:
        return round(mw * 1000.0, 1), "installata"
    kw = _num(a.get("potenza_concessione_kw"))
    if kw is not None and kw > 0:
        return round(kw, 1), "concessione"
    return None, ""


def _righe_siti(f: Path, prefisso: str, licenza_archivio: str) -> list[list]:
    if not f.exists():
        return []
    from shapely import wkb
    con = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
    try:
        info = dict(con.execute("SELECT chiave, valore FROM info").fetchall())
        if str(info.get("mostrabile", "true")).lower() in ("false", "0", "no"):
            return []
        righe = con.execute("SELECT id, wkb, nome, attributi FROM elementi WHERE tipo = 'centrale'").fetchall()
    finally:
        con.close()
    out = []
    for i, b, nome, attr in righe:
        try:
            a = json.loads(attr or "{}")
            g = wkb.loads(b)
        except Exception:   # noqa: BLE001 - riga rovinata: si salta
            continue
        if not isinstance(a, dict) or _vietato(a) or a.get("doppione_di"):
            continue
        if str(a.get("paese") or "IT").upper() not in ("IT", "ITA", "ITALIA"):
            continue
        if g.geom_type != "Point":
            g = g.representative_point()
        kw, da = potenza_sito(a)
        fonti = a.get("fonti") if isinstance(a.get("fonti"), list) else [a.get("chiave") or a.get("fonte")]
        out.append([f"{prefisso}{i}", nome or "", round(g.x, 5), round(g.y, 5), a.get("regione") or "",
                    str(a.get("comune") or "").strip(), kw, da, tipologia(a), _num(a.get("salto_m")),
                    str(a.get("fonte") or ""), len([x for x in fonti if x]) or 1, str(a.get("stato") or ""),
                    str(a.get("posizione") or ""), a.get("licenza") or licenza_archivio])
    return out


@lru_cache(maxsize=2)
def _siti(firma: tuple) -> dict:
    d = archivi()
    righe = _righe_siti(d / "impianti.sqlite", "c", "CC BY 4.0") + _righe_siti(d / "impianti_osm.sqlite", "o", "ODbL 1.0")
    potenze = [r[6] for r in righe if r[6]]
    edizioni = {}
    for nome in ("impianti.sqlite", "impianti_osm.sqlite"):
        i = _info_sqlite(d / nome) if (d / nome).exists() else {}
        if i:
            edizioni[nome] = i.get("edizione") or i.get("data_costruzione") or ""
    return {"colonne": list(COLONNE_SITI), "righe": righe, "n": len(righe),
            "potenza_kw": {"min": min(potenze) if potenze else None, "max": max(potenze) if potenze else None},
            "tipologie": TIPOLOGIE, "fonti": NOMI_FONTI, "edizioni": edizioni,
            "attribuzione": {"impianti": STRATI["impianti"]["attribuzione"], "osm": STRATI["impianti_osm"]["attribuzione"]},
            "nota": ("Centrali idroelettriche dall'unione degli archivi di EuGEnio (doppioni fra le fonti fusi). Potenza: "
                     "installata dove la fonte la dà, altrimenti potenza nominale di concessione (catasti, Arpae). La "
                     "copertura cambia da regione a regione: mancano soprattutto i piccoli impianti dove i catasti delle "
                     "derivazioni non sono pubblicati.")}


def siti_idroelettrici() -> dict:
    d = archivi()
    firma = tuple((n, (d / n).stat().st_mtime if (d / n).exists() else 0) for n in ("impianti.sqlite", "impianti_osm.sqlite"))
    return _siti(firma)


@router.get("/siti")
def siti(request: Request, response: Response):
    """Tutte le centrali idroelettriche (colonne in `colonne`, una lista per sito in `righe`)."""
    P.limita(request, LIMITE, PESI["strati"])
    try:
        out = siti_idroelettrici()
    except sqlite3.Error:
        raise HTTPException(503, "Archivio degli impianti non leggibile.") from None
    response.headers["Cache-Control"] = "public, max-age=3600"
    return {**out, "disponibile": bool(out["n"])}


def ora_locale() -> float:   # per le prove
    return time.time()
