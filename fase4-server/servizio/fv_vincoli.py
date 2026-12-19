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

Rotte (limite per IP «fv_vincoli»; le rotte pesanti contano di più). In più, decisione di Paolo del 01/12/2026: al più
**10 valutazioni all'ora** per IP (limite «fv_vincoli_valutazioni»). Una valutazione è un terreno con i suoi parametri
analizzato da /analisi; la relazione PDF e il confronto non la contano di nuovo se la stessa analisi è già stata fatta
nell'ora (vedi `Valutazioni`). Le risposte dicono quante ne restano (X-EuGEnio-Valutazioni: «rimaste/limite»).
  GET  /api/fv-vincoli/info                       strati del registro, archivi presenti sul server, versione
  GET  /api/fv-vincoli/norme?regione=&scadenze=   registro normativo FER (18/12/2026): estremi, stato, scadenze, link
  GET  /api/fv-vincoli/particella?comune=&sezione=&foglio=&particella=    GeoJSON (Feature) della particella
  GET  /api/fv-vincoli/particella/punto?lon=&lat=  particella che contiene il punto
  POST /api/fv-vincoli/analisi                    {"particelle": [{comune, sezione, foglio, particella}…] | "geometria":
                                                  GeoJSON, "potenza_kwp", "cer", "agrivoltaico", "fasce_km" (distanze del
                                                  cumulo scelte dall'utente, al più 50 km), "lettura" (norma | prudente),
                                                  "margine_m", "pezzo_min_m2", "area_gse" (solo il codice, letto dal
                                                  browser)} → § 5 del contratto

                                                  "effetti_utente" ({id strato o gruppo: esclude | condiziona | segnala},
                                                  riquadro «Personalizza», tappa 5: mai sotto il minimo di legge, D17,
                                                  scelte ignorate o ridotte con l'avviso in «avvisi_scelte»),
                                                  "fascia_strade_senza_classifica_m" (20 m, D13)
  POST /api/fv-vincoli/relazione?formato=pdf|docx stesso corpo → relazione di fattibilità (PDF o Word dal 08/12/2026, report.py); con
                                                  "confronto" (al più 4 corpi di altre analisi della sessione) e
                                                  "confronto_fascia_km" anche l'appendice «Confronto» (le analisi si
                                                  rifanno sul server: nel PDF solo numeri calcolati qui)
  GET  /api/fv-vincoli/strati?id=&bbox=           GeoJSON degli elementi di uno strato «mostrabile» nel riquadro (anche
                                                  gli impianti FV esistenti, OSM e TZ-SAM come strati distinti)
  POST /api/fv-vincoli/impianti-gem               {"terreno": GeoJSON, "fasce_km"} → punti degli altri impianti da fonti
                                                  rinnovabili di Global Energy Monitor (CC BY 4.0) nel cerchio della
                                                  fascia più lontana: eolico, idroelettrico, bioenergia, geotermia, FV in
                                                  progetto da 20 MW in su (06/12/2026)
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

import httpx
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import config as C, protezione as P

try:                                  # pacchetto della fase 18 (/app/fv_vincoli nell'immagine)
    import fv_vincoli as FV
    from fv_vincoli import analisi as FA, archivio as FR, intorno as FI, particelle as FP
except ImportError:                   # pragma: no cover - immagine senza la fase 18
    FV = FA = FR = FI = FP = None

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/fv-vincoli")

VALUTAZIONI = "fv_vincoli_valutazioni"


class Valutazioni:
    """Analisi già contate per IP nell'ultima ora (01/12/2026, «al massimo 10 valutazioni all'ora»): la relazione PDF e il
    confronto rifanno analisi già fatte dalla pagina, e quelle non si contano due volte. Chiave: IP + impronta del corpo
    dell'analisi senza la lettura (norma/prudente cambia solo la presentazione). In memoria: dopo un riavvio, o con più
    processi, al più una valutazione si conta di nuovo."""

    def __init__(self, finestra: float = 3600, massimo: int = 50_000):
        self.finestra, self.massimo = finestra, massimo
        self._viste: OrderedDict[str, float] = OrderedDict()
        self._blocco = threading.Lock()

    @staticmethod
    def impronta(r: "Analisi") -> str:
        import hashlib
        d = r.model_dump(mode="json", exclude={"lettura", "confronto", "confronto_fascia_km"})
        import json as _j
        return hashlib.sha256(_j.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]

    def _pulisci(self, ora: float) -> None:
        while self._viste and (ora - next(iter(self._viste.values())) > self.finestra or len(self._viste) > self.massimo):
            self._viste.popitem(last=False)

    def nuove(self, ip: str, impronte: list[str], ora: float | None = None) -> list[str]:
        """Impronte non ancora contate nell'ora per l'IP (senza doppioni)."""
        ora = time.time() if ora is None else ora
        with self._blocco:
            self._pulisci(ora)
            return [x for x in dict.fromkeys(impronte) if f"{ip}|{x}" not in self._viste]

    def azzera(self) -> None:
        with self._blocco:
            self._viste.clear()

    def segna(self, ip: str, impronte: list[str], ora: float | None = None) -> None:
        ora = time.time() if ora is None else ora
        with self._blocco:
            for x in impronte:
                k = f"{ip}|{x}"
                self._viste.pop(k, None)
                self._viste[k] = ora
            self._pulisci(ora)


valutazioni = Valutazioni()


def conta_valutazioni(request: Request, corpi: list) -> list[str]:
    """429 se le analisi nuove superano le valutazioni rimaste nell'ora; altrimenti le conta e le restituisce. Le analisi
    già contate nell'ora (stesso corpo) non si contano di nuovo. Se poi l'analisi fallisce resta contata: evita giri a
    vuoto a chi prova corpi sbagliati."""
    ip = P.chiave_ip(request)
    nuove = valutazioni.nuove(ip, [Valutazioni.impronta(c) for c in corpi])
    if nuove:
        P.limita(request, VALUTAZIONI, len(nuove))
        valutazioni.segna(ip, nuove)
    return nuove


def intestazione_valutazioni(request: Request) -> dict[str, str]:
    n, finestra = P.soglia(VALUTAZIONI)
    usate = P.limiti.usate(P.chiave_ip(request), VALUTAZIONI, finestra)
    return {"X-EuGEnio-Valutazioni": f"{max(0, n - usate)}/{n}",
            "Access-Control-Expose-Headers": "X-EuGEnio-Valutazioni, Retry-After, X-EuGEnio-Limite"}


PESI = {"particella": 1, "punto": 1, "analisi": 5, "relazione": 10, "strati": 1, "confronto": 5}   # confronto: per analisi
RE_ID_EFFETTO = re.compile(r"^[a-z0-9_]{1,40}$")
CONFRONTO_ALTRE = 4                   # analisi in più nell'appendice «Confronto» (5 in tutto con quella della relazione)
MAX_PARTICELLE = 20
MAX_HA = 2000                         # superficie massima del terreno (20 km²)
MAX_LATO_GRADI = 0.25
STRATI_GRADI2 = 0.25
STRATI_GRADI2_CUMULO = 2.5            # impianti FV esistenti: tutto il cerchio della fascia più lontana (50 km) in una volta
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


LENTO = ("il servizio della cartografia catastale dell'Agenzia delle Entrate non risponde in questo momento (oltre "
         "{s:.0f} secondi di attesa): riprova tra qualche minuto, oppure indica il terreno con i dati catastali")
PAUSA_LENTO_S = 60.0
_lento_fino = 0.0


def wfs(parametri: dict) -> str | None:
    """Testo XML del WFS con il tetto orario del sito e al più 4 chiamate insieme (gli stessi della ricerca di un luogo);
    None se il tetto è pieno o il turno non arriva; "" se la fonte risponde male (si ritenta una volta)."""
    from . import luogo
    fogli = parametri.get("TYPENAMES") == "CP:CadastralZoning"
    chiave = "&".join(f"{k}={v}" for k, v in sorted(parametri.items()))
    if fogli and (v := _da_copia(_copia_fogli, chiave)) is not None:
        return v
    # (10/12/2026, 12:03: decine di «read operation timed out» di fila) dopo una chiamata scaduta non si ritenta e per
    # PAUSA_LENTO_S non si chiama: prima ogni pagina si ritentava 4 volte da 20 s, i 4 turni restavano occupati e il clic
    # dopo riceveva «occupata o tetto orario raggiunto», che non era vero
    global _lento_fino
    if time.time() < _lento_fino:
        raise RuntimeError(LENTO.format(s=C.LUOGO_TIMEOUT_S))
    if not P.tetto_globale("catasto_wfs", C.CATASTO_WFS_TETTO_ORA):
        log.warning("fv_vincoli: tetto orario del WFS catastale raggiunto (%d chiamate nell'ultima ora)",
                    P.usate_globali("catasto_wfs"))
        return None
    if not luogo._turni["wfs"].acquire(timeout=C.LUOGO_ATTESA_S):
        # (10/12/2026) prima nessuna riga: «occupata» al primo clic del giorno non si distingueva dal tetto pieno
        log.warning("fv_vincoli: WFS catastale occupato: nessun turno libero in %.0f s (4 chiamate in corso; usate "
                    "nell'ora: %d)", C.LUOGO_ATTESA_S, P.usate_globali("catasto_wfs"))
        return None
    t0 = time.time()
    try:
        testo = scarica_wfs(parametri)
    except httpx.TimeoutException as e:
        _lento_fino = time.time() + PAUSA_LENTO_S
        log.warning("fv_vincoli: WFS catastale scaduto (%s, %.1f s): niente chiamate per %.0f s", e,
                    time.time() - t0, PAUSA_LENTO_S)
        raise RuntimeError(LENTO.format(s=C.LUOGO_TIMEOUT_S)) from None
    except Exception as e:   # noqa: BLE001 - la fonte a volte risponde «Richiesta non valida»
        log.info("fv_vincoli: WFS catastale: %s (%.1f s)", e, time.time() - t0)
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


def cabine_vicine(lon: float, lat: float, n: int = 12) -> list[dict]:
    """Le n cabine primarie più vicine al punto dalla tabella di raccordo (rete.py), come elenco {lon, lat, nome, codice_cp,
    area_gse (solo il codice), gestore} per `cumulo.cumulo` dell'agente D (ctx["cabine"]); [] se non ci sono."""
    try:
        from . import rete
        per_cp, altre = rete.raccordo()
    except Exception:   # noqa: BLE001 - senza raccordo niente cabina, l'analisi va avanti
        return []
    voci = [r for r in list(per_cp.values()) + list(altre) if r.get("lat") is not None and r.get("lon") is not None]
    voci.sort(key=lambda r: _dist_m(lon, lat, r["lon"], r["lat"]))
    return [{"lon": r["lon"], "lat": r["lat"], "nome": r.get("nome_cp_ed") or r.get("osm_nome") or "",
             "codice_cp": r.get("cod_cp_ed") or "", "area_gse": r.get("cod_ac") or "", "gestore": r.get("gestore") or ""}
            for r in voci[:n]]


def rete_vicina(terreno, ctx: dict) -> dict:
    """Cabine primarie più vicine al terreno (tabella di raccordo di rete.py: posizioni OpenStreetMap ODbL, codice dell'area
    del GSE solo come codice, gestore) con il livello di saturazione di e-distribuzione, se c'è; criticità del comune."""
    from . import rete
    from shapely.geometry import Point
    per_cp, altre = rete.raccordo()
    lon, lat = ctx["centroide"]
    voci = [r for r in list(per_cp.values()) + list(altre) if r.get("lat") is not None and r.get("lon") is not None]
    if not voci:
        return {"disponibile": False, "nota": "posizioni delle cabine primarie non ancora sul server"}
    voci.sort(key=lambda r: _dist_m(lon, lat, r["lon"], r["lat"]))
    t_m = FR.in_metri(terreno)
    bordo = {id(r): float(t_m.distance(FR.in_metri(Point(r["lon"], r["lat"])))) for r in voci[:12]}
    voci = sorted(voci[:12], key=lambda r: bordo[id(r)])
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
                    "distanza_m": round(bordo[id(r)]), "lon": r["lon"], "lat": r["lat"],
                    "livello": s.get("livello"), "trasformatori": s.get("trasf"), "data_saturazione": s.get("data")})
    out = {"disponibile": True, "cabine": cab, "piu_vicina": cab[0] if cab else None, "nota_area_gse": NOTA_GSE,
           "metodo": "distanza in linea d'aria dal bordo del terreno alla posizione della cabina (OpenStreetMap)",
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


class ConsumoIn(BaseModel):
    """(04/12/2026) Punto di consumo della CER: indirizzo trovato e codice dell'area GSE letti dal browser."""
    model_config = ConfigDict(extra="forbid")
    indirizzo: str = Field("", max_length=200)
    area_gse: str | None = Field(None, max_length=20, pattern=r"^[A-Za-z0-9_-]{3,20}$")
    nota: str = Field("", max_length=200)


def confronto_consumo(area_terreno: str | None, c: ConsumoIn | dict | None) -> dict | None:
    """«Stessa cabina primaria?»: {indirizzo, area_gse, stessa (True/False/None), testo}."""
    if not c:
        return None
    c = c.model_dump() if hasattr(c, "model_dump") else dict(c)
    ac = c.get("area_gse")
    stessa = (ac == area_terreno) if (ac and area_terreno) else None
    if stessa is True:
        testo = f"stessa area convenzionale del terreno ({ac}): stessa cabina primaria"
    elif stessa is False:
        testo = (f"area convenzionale {ac}, diversa da quella del terreno ({area_terreno}): l'utenza non può condividere "
                 "l'energia di questo impianto nella CER")
    else:
        testo = "confronto non possibile: " + (c.get("nota") or ("area del terreno non letta" if ac else "area del punto non letta"))
    return {"indirizzo": c.get("indirizzo") or "", "area_gse": ac, "stessa": stessa, "testo": testo + f" ({NOTA_GSE})"}


class Analisi(BaseModel):
    model_config = ConfigDict(extra="forbid")
    particelle: list[ParticellaIn] = Field(default_factory=list, max_length=MAX_PARTICELLE)
    geometria: dict | None = None
    potenza_kwp: float = Field(gt=0, le=500_000)
    cer: bool = False
    agrivoltaico: bool = False
    fasce_km: list[float] | None = Field(None, max_length=8)
    raggio_cumulo_km: float | None = Field(None, ge=1, le=50)     # vecchia forma: fasce predefinite fino al raggio
    lettura: Literal["norma", "prudente"] = "prudente"             # V1: la sceglie l'utente, predefinita «prudente»
    margine_m: float = Field(5, ge=0, le=100)
    pezzo_min_m2: float | None = Field(None, ge=0, le=1_000_000)  # None: dalla potenza (analisi.pezzo_minimo, V7)
    soglia_pendenza_pct: float | None = Field(None, ge=1, le=100)  # forma vecchia: una soglia per tutte e due le letture
    pendenza_norma_pct: float | None = Field(None, ge=1, le=100)     # None: 20 % (Paolo 30/11 ore 21:31 e 21:38)
    pendenza_prudente_pct: float | None = Field(None, ge=1, le=100)  # None: 15 %
    sin_idonei: bool = True                                         # «Considera i SIN aree idonee» (predefinita sì)
    area_gse: str | None = Field(None, max_length=20)
    consumo: ConsumoIn | None = None                                 # (04/12/2026) punto di consumo della CER
    # tappa 5: effetti scelti dall'utente per gruppo o strato (applicati dopo la lettura, mai sotto il minimo di legge: D17)
    effetti_utente: dict[str, Literal["esclude", "condiziona", "segnala"]] | None = Field(None, max_length=80)
    # D13 (decisione di Paolo, 02/12/2026): fascia delle strade senza classifica del DBTR, None = 20 m
    fascia_strade_senza_classifica_m: float | None = Field(None, ge=0, le=100)

    @field_validator("effetti_utente")
    @classmethod
    def _effetti(cls, v):
        if v and any(not RE_ID_EFFETTO.fullmatch(k) for k in v):
            raise ValueError("nome di strato o di gruppo non valido negli effetti scelti")
        return v or None

    @field_validator("fasce_km")
    @classmethod
    def _fasce(cls, v):
        if v is None:
            return v
        if any(not (0.1 <= x <= 50) for x in v):
            raise ValueError("le fasce del cumulo vanno da 0,1 a 50 km")
        return v

    @field_validator("area_gse")
    @classmethod
    def _codice(cls, v):
        if v and not RE_AREA_GSE.fullmatch(v):
            raise ValueError("codice dell'area GSE non valido")
        return v or None


class Richiesta(Analisi):
    """Corpo di /analisi e /relazione: un'analisi, più (solo per la relazione) le altre analisi da confrontare."""
    confronto: list[Analisi] | None = Field(None, max_length=CONFRONTO_ALTRE)
    confronto_fascia_km: float | None = Field(None, ge=0.1, le=50)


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


def shapely_union(gs: list):
    from shapely.ops import unary_union
    return unary_union(gs)


def esegui(r: Analisi) -> dict:
    """Analisi completa (sincrona: va in un thread)."""
    _pronto()
    t, trovate, comune = terreno_da(r)
    if comune is None:
        comune = comune_vicino(t.centroid.x, t.centroid.y)
    parti = [{"riferimento": x["riferimento"], "geometria": x["geometria"], "comune": x["comune"]["nome"],
              **{k: x["parti"].get(k) or "" for k in ("sezione", "foglio", "particella")}} for x in trovate]
    if r.geometria and parti:
        resto = t.difference(FR.ripara(shapely_union([p["geometria"] for p in parti])))
        if FR.area_m2(resto) > 1:
            parti.append({"riferimento": "disegnato", "geometria": resto, "comune": "", "sezione": "", "foglio": "", "particella": ""})
    if r.effetti_utente:                  # strati o gruppi sconosciuti, effetti non cambiabili: 422 prima di cercare altro
        try:
            FA.effetti_validi(r.effetti_utente, FV.registro())
        except ValueError as e:
            raise HTTPException(422, f"Scelte dell'analista non valide: {e}.") from None
    out = FA.analizza(t, r.potenza_kwp, r.cer, r.agrivoltaico, cartella(), raggio_cumulo_km=r.raggio_cumulo_km,
                      fasce_km=r.fasce_km, lettura=r.lettura, margine_m=r.margine_m, pezzo_min_m2=r.pezzo_min_m2,
                      comune_istat=(comune or {}).get("istat", ""), regione=(comune or {}).get("regione", ""),
                      rete=rete_vicina, particelle=parti or None, soglia_pendenza_pct=r.soglia_pendenza_pct,
                      pendenza_norma_pct=r.pendenza_norma_pct, pendenza_prudente_pct=r.pendenza_prudente_pct,
                      sin_idonei=r.sin_idonei, cabine=cabine_vicine(t.centroid.x, t.centroid.y),
                      effetti_utente=r.effetti_utente,
                      fascia_strade_senza_classifica_m=r.fascia_strade_senza_classifica_m)
    # «Cosa c'è intorno?»: distanza dalla cabina primaria più vicina anche tra i numeri del cumulo (decisione delle 20:00)
    cp = (out.get("rete") or {}).get("piu_vicina")
    if cp and isinstance(out.get("cumulo"), dict):        # con la saturazione di e-distribuzione, se c'è
        out["cumulo"]["cabina_primaria"] = {**(out["cumulo"].get("cabina_primaria") or {}),
                                            **{k: cp.get(k) for k in ("nome", "codice_cp", "gestore", "distanza_m", "livello",
                                                                      "area_gse")}}
        out["cumulo"]["cabina_primaria"].pop("lon", None)
        out["cumulo"]["cabina_primaria"].pop("lat", None)
    out["particelle"] = [{"riferimento": x["riferimento"], **{k: x["parti"].get(k) for k in ("sezione", "foglio", "particella")},
                          "comune": x["comune"]["nome"], "istat": x["comune"]["istat"], "area_m2": round(FR.area_m2(x["geometria"]), 1),
                          "origine": x["origine"]} for x in trovate]
    out["comune"] = {k: (comune or {}).get(k) for k in ("istat", "nome", "provincia", "regione")} if comune else None
    out["area_gse"] = r.area_gse
    if r.area_gse:
        out["nota_area_gse"] = NOTA_GSE
    out["consumo"] = confronto_consumo(r.area_gse, r.consumo) if r.cer else None
    out["gruppi"] = FA.riassunto_gruppi(out["esiti"], r.lettura)
    out["gruppi_letture"] = {l: FA.riassunto_gruppi(out["esiti"], l) for l in FA.LETTURE}
    out["avvertenza"] = AVVERTENZA
    # tappa 5: proprietà del GeoJSON dell'area utile e risposte brevi, ora con le particelle e la cabina del server
    out["proprieta_area_utile"] = FA.proprieta_area_utile(out)
    out["risposte"] = {l: FA.risposte_domande(out, l) for l in FA.LETTURE}
    # D9 (decisione di Paolo, 02/12/2026): allegati ricomposti con il comune e le particelle del server
    if hasattr(FA, "calcola_allegati"):
        out["allegati"] = FA.calcola_allegati(out, FV.registro())
    # tappa 2, «solo elaborazioni»: ultimo controllo dopo le aggiunte del server (nessuna geometria fuori dal terreno o
    # sotto chiavi non previste; gli strati con mostrabile = false entrano solo nel retino unico della parte esclusa)
    try:
        from fv_vincoli import avvisi as FAV
        FAV.solo_elaborazioni(out, t)
    except ImportError:   # pragma: no cover - pacchetto della fase 18 più vecchio
        pass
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
        # 18/12/2026: uno strato senza archivio proprio (campo `archivi`, es. igm_fasce_stradali) è pronto se ci sono
        # gli archivi che legge
        arch = [d / f"{x}.sqlite" for x in (FV.archivi_strato(s) if hasattr(FV, "archivi_strato") else [s["id"]])]
        f = next((x for x in arch if x.exists()), arch[0])
        i = FR.leggi_info(f) if f.exists() else {}
        out.append({k: s.get(k) for k in ("id", "nome", "gruppo", "effetto", "effetto_prudente", "norma", "fascia_m", "vicino_m",
                                           "fonte", "url", "licenza", "attribuzione", "copertura", "mostrabile")}
                   | {"pronto": f.exists(), "anno": i.get("anno") or i.get("edizione") or "", "data": i.get("data_costruzione", ""),
                      "personalizzabile": FA.personalizzabile(FA.esito_registro(s), s),
                      # D17: origine dell'effetto (legge | decisione), minimo di legge e lucchetto
                      "origine_effetto": FV.legge(s)["origine"], "effetto_legge": FV.legge(s)["effetto"],
                      "norma_legge": FV.legge(s)["norma"], "bloccato": FA.bloccato(s)})
    return {"disponibile": True, "versione": FV.VERSIONE, "strati": out, "gruppi": FV.NOMI_GRUPPI,
            "moduli": {n: FV.modulo(n) is not None for n in FV.moduli(strati) + ["idonee", "cumulo", "sole"]},
            "limite_cer_kwp": FA.LIMITE_CER_KWP, "ha_mwp": FA.HA_MWP, "margine_m": FA.MARGINE_M,
            "pezzo_min_assoluto": FA.PEZZO_MIN_ASSOLUTO, "pezzo_min_quota": FA.PEZZO_QUOTA, "pezzo_min_regola": FA.REGOLA_PEZZO,
            "pendenza_pct": FA.PENDENZA_PCT, "sin_idonei": FA.SIN_IDONEI, "letture": list(FA.LETTURE),
            "fascia_strade_senza_classifica_m": FA.FASCIA_STRADE_SENZA_CLASSIFICA_M,
            "lettura_predefinita": FA.LETTURA_PREDEFINITA, "fasce_km": list(FI.FASCE_KM),
            "fasce_max_km": FI.FASCE_MAX_KM, "fasce_max_n": FI.FASCE_MAX_N,
            "cumulo": [{k: a.get(k) for k in ("id", "nome", "sigla", "licenza", "attribuzione", "url", "nota", "mostrabile")}
                       | {"pronto": (d / f"{a['id']}.sqlite").exists()} for a in FI.archivi(strati).values()],
            "verifiche_non_fatte": [dict(v) for v in FA.VERIFICHE_NON_FATTE],
            "domande": [{**x, "gruppi": list(x["gruppi"])} for x in FA.DOMANDE], "avvertenza": AVVERTENZA,
            # tappa 5: «Personalizza» (effetti ammessi; D17: mai sotto il minimo di legge) e confronto tra analisi
            "effetti_utente": list(FA.EFFETTI_UTENTE), "alias_strati": {k: list(v) for k, v in FA.ALIAS_STRATI.items()},
            "confronto_max": FA.CONFRONTO_MAX, "licenza_area_utile": FA.LICENZA_AREA_UTILE}


@router.get("/norme")
def norme(regione: str = "", scadenze: bool = False):
    """Registro normativo FER (18/12/2026, opzione A): estremi, stato, prossima scadenza e link ufficiali degli atti della
    regione e nazionali (fv_vincoli/norme.toml), senza interpretazioni; con `scadenze=true` anche l'elenco di tutte le
    scadenze note. Dati statici e brevi: nessun limite di frequenza oltre a quello generale."""
    try:
        from fv_vincoli import norme as FN
    except ImportError:               # pragma: no cover - fase 18 senza registro normativo
        return {"disponibile": False}
    out = {"disponibile": True, **FN.per_allegato(regione[:60])}
    if scadenze:
        out["scadenze"] = FN.scadenze()
    return out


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
    try:                              # così l'analisi che segue (dati catastali) non richiama il WFS
        k = (p["belfiore"], FP.norm_sezione(p.get("sezione") or ""), FP.norm_foglio(p["foglio"]), FP.norm_particella(p["particella"]))
        _in_copia(_copia_particelle, k, (x["riferimento"], x["geometria"], "wfs"))
    except (KeyError, ValueError):
        pass
    return _feature(x)


@router.post("/analisi")
async def analisi(request: Request, response: Response):
    P.limita(request, "fv_vincoli", PESI["analisi"])
    r = await _richiesta(request)
    conta_valutazioni(request, [r])
    response.headers.update(intestazione_valutazioni(request))
    return await run_in_threadpool(esegui, r)


@router.post("/relazione")
async def relazione(request: Request, formato: str = "pdf"):
    if formato not in ("pdf", "docx"):
        raise HTTPException(400, "La relazione si scarica in PDF o in Word (.docx).")
    P.limita(request, "fv_vincoli", PESI["relazione"])
    r = await _richiesta(request)
    if r.confronto:                       # ogni analisi in più pesa come un'analisi
        P.limita(request, "fv_vincoli", PESI["confronto"] * len(r.confronto))
    # al più 10 valutazioni all'ora: la relazione e il confronto contano solo le analisi non ancora fatte nell'ora
    conta_valutazioni(request, [r, *(r.confronto or [])])
    esito = await run_in_threadpool(esegui, r)
    confronto = None
    if r.confronto:                       # appendice «Confronto»: le altre analisi si rifanno qui (mai numeri del browser)
        confronto = [FA.riga_confronto(esito, r.lettura, r.confronto_fascia_km)]
        for x in r.confronto:
            try:
                e = await run_in_threadpool(esegui, x)
                confronto.append(FA.riga_confronto(e, r.lettura, r.confronto_fascia_km))
            except HTTPException as ex:
                confronto.append({"terreno": "; ".join(f"{p.comune} fg. {p.foglio} part. {p.particella}" for p in x.particelle)
                                  or "terreno disegnato", "errore": str(ex.detail)[:200]})
    from . import fv_vincoli_relazione as RZ
    mappa = await RZ.mappa(esito)
    contenuto = await run_in_threadpool(RZ.file, esito, mappa, confronto, formato)
    nome = RZ.nome_file(esito, formato)
    return Response(contenuto, media_type=RZ.FORMATI[formato], headers={
        "Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        **intestazione_valutazioni(request)})


class ImpiantiIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    terreno: dict
    fonte: Literal["osm", "tzsam"]
    fasce_km: list[float] | None = Field(None, max_length=8)


@router.post("/impianti")
async def impianti(request: Request):
    """Impianti FV esistenti di una fonte (OSM o TZ-SAM, strati distinti) nel cerchio della fascia più lontana attorno al
    terreno dell'analisi: `cumulo.strato_mappa` dell'agente D (TZ-SAM con nota NC e modifiche ai dati), o lettura diretta."""
    P.limita(request, "fv_vincoli", PESI["strati"])
    _pronto()
    corpo = await request.body()
    if len(corpo) > 2_000_000:
        raise HTTPException(413, "Richiesta troppo grande.")
    try:
        r = ImpiantiIn.model_validate_json(corpo)
    except ValidationError as e:
        raise HTTPException(422, _errori(e)) from None
    t = terreno_da(Richiesta(geometria=r.terreno, potenza_kwp=1))[0]
    try:
        fasce = FI.fasce_valide(r.fasce_km)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    ctx = {"dati": cartella(), "centroide": (t.centroid.x, t.centroid.y), "superficie_m2": FR.area_m2(t)}
    reg = FV.registro()
    a = FI.archivi(reg)[f"impianti_fv_{r.fonte}"]
    if not a.get("mostrabile") or ((cartella() / f"{a['id']}.sqlite").exists() and not FR.archivio_mostrabile(cartella() / f"{a['id']}.sqlite")):
        raise HTTPException(403, "La licenza di questo strato non permette di mostrarne le geometrie.")
    fc = await run_in_threadpool(FI.impianti_mappa, t, ctx, fasce, r.fonte, reg, STRATI_MAX)
    return FA.senza_private(fc)


class ImpiantiGemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    terreno: dict
    fasce_km: list[float] | None = Field(None, max_length=8)


@router.post("/impianti-gem")
async def impianti_gem(request: Request):
    """Altri impianti da fonti rinnovabili di Global Energy Monitor (punti, CC BY 4.0) nel cerchio della fascia più lontana
    attorno al terreno: gli stessi che entrano nei numeri dell'analisi (posizioni «segnaposto», annullati, dismessi e FV in
    esercizio esclusi). Strato a cerchi della pagina (06/12/2026)."""
    P.limita(request, "fv_vincoli", PESI["strati"])
    _pronto()
    corpo = await request.body()
    if len(corpo) > 2_000_000:
        raise HTTPException(413, "Richiesta troppo grande.")
    try:
        r = ImpiantiGemIn.model_validate_json(corpo)
    except ValidationError as e:
        raise HTTPException(422, _errori(e)) from None
    t = terreno_da(Richiesta(geometria=r.terreno, potenza_kwp=1))[0]
    try:
        fasce = FI.fasce_valide(r.fasce_km)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    from fv_vincoli import gem as FG
    f = cartella() / f"{FG.ID}.sqlite"
    if f.exists() and not FR.archivio_mostrabile(f):
        raise HTTPException(403, "La licenza di questo strato non permette di mostrarne le geometrie.")
    return await run_in_threadpool(FG.strato_mappa, t, {"dati": cartella()}, fasce, STRATI_MAX)


@router.get("/strati")
def strati(request: Request, id: str, bbox: str):
    P.limita(request, "fv_vincoli", PESI["strati"])
    _pronto()
    reg = FV.registro()
    s = next((x for x in reg if x["id"] == id), None) or FI.archivi(reg).get(id)
    if s is None:
        raise HTTPException(404, "Strato sconosciuto.")
    cumulo = id in FI.ARCHIVI
    if not s.get("mostrabile") or str(s.get("mostrabile")).lower() == "false":
        raise HTTPException(403, "La licenza di questo strato non permette di mostrarne le geometrie: si usa solo per l'analisi.")
    try:
        o, s_, e, n = (float(x) for x in bbox.split(","))
    except ValueError:
        raise HTTPException(400, "bbox: ovest,sud,est,nord in gradi") from None
    massimo = STRATI_GRADI2_CUMULO if cumulo else STRATI_GRADI2
    if not (o < e and s_ < n) or (e - o) * (n - s_) > massimo:
        raise HTTPException(400, f"Riquadro non valido o più grande di {massimo} gradi²: avvicinati.")
    f = cartella() / f"{id}.sqlite"
    if not f.exists():
        return {"type": "FeatureCollection", "features": [], "disponibile": False}
    # il registro non basta: un archivio costruito da un ripiego con licenza chiusa (es. Natura 2000 dal MASE) lo dice nella
    # sua tabella info (`mostrabile = false`); il modulo del gruppo può avere un controllo suo (`mostrabile(id, ctx)`)
    controllo = getattr(FV.modulo(s.get("modulo") or ""), "mostrabile", None) if s.get("modulo") else None
    ok = FR.archivio_mostrabile(f)
    if ok and callable(controllo):
        try:
            ok = bool(controllo(id, {"dati": cartella()}))
        except Exception:   # noqa: BLE001 - nel dubbio non si mostra
            ok = False
    if not ok:
        raise HTTPException(403, "L'archivio di questo strato viene da una fonte con licenza chiusa: si usa solo per l'analisi.")
    try:
        gj = FR.geojson_elementi(f, (o, s_, e, n), STRATI_MAX, semplifica_gradi=0.00002)
    except sqlite3.Error:
        raise HTTPException(503, "Archivio dello strato non leggibile.") from None
    out = {**gj, "disponibile": True, "strato": id, "nome": s["nome"],
           "attribuzione": s.get("attribuzione") or f"{s['fonte']} ({s['licenza']})", "licenza": s["licenza"],
           "nota": s.get("nota", "") if cumulo else ""}
    if cumulo and "NC" in str(s.get("licenza")):       # TZ-SAM (CC BY-NC 4.0): attribuzione e menzione delle modifiche
        out["modifiche"] = FR.leggi_info(f).get("modifiche") or s.get("modifiche", "")
    return out
