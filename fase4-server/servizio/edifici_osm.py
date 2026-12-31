"""Ripiego OpenStreetMap per Modelli 3D (decisione di Paolo del 07/11/2026).

Dove il punto cade fuori da ogni archivio di qualità (DBTR: fuori dall'Emilia-Romagna e nei comuni ER non ancora
preparati) la pagina chiede qui gli edifici OSM intorno al punto e li usa come corpi: scelta dell'edificio, «Genera il
3D», ombre e report funzionano come con l'archivio. Dove c'è il DBTR vale il DBTR e OSM non si mescola (lo decide la
pagina, che conosce gli archivi e i confini ISTAT dei comuni preparati).

Rotta:
  GET /api/edifici/osm?lon=…&lat=…
      → FeatureCollection WGS84 dei corpi (stesse proprietà delle celle di contesto degli archivi: id, edificio, gronda,
        altezza, fonte della sagoma e dell'altezza, licenza «ODbL 1.0», qualità), con licenza, attribuzione, centro e
        raggio della richiesta, quanti corpi hanno l'altezza stimata.

Regole:
  * lettore e regole di `fase10-edifici3d/edifici3d/osm_campione.py` (way chiuse, multipoligoni con i cortili e way
    aperte, altezza `height` → `building:levels` × 3,5 m → **stima** dichiarata di 9 m), copiato nell'immagine dell'api;
  * client Overpass di `strati.py` (istanza principale e di riserva dello strato «osm_edifici», User-Agent del servizio);
  * il punto si arrotonda a una **cella di 0,002°** (~200 m): una sola query piccola (raggio 400 m attorno al centro della
    cella) serve tutti i punti della cella, copiata su disco (DATI/edifici_osm/) per EDIFICI_OSM_GIORNI giorni; a Overpass
    va il centro della cella, non il punto esatto dell'utente;
  * **una chiamata alla volta** per tutto il sito, almeno un secondo tra due chiamate (niente raffiche), attesa del turno
    al massimo EDIFICI_OSM_ATTESA_S secondi, poi 503; tetto EDIFICI_OSM_TETTO_ORA chiamate all'ora per tutto il sito;
  * limite per indirizzo «edifici_osm» (EDIFICI_OSM_ORA all'ora, solo le richieste che chiamano davvero Overpass o il
    WFS regionale: dal 09/11/2026 le celle già in copia contano in «edifici_osm_copia», EDIFICI_OSM_COPIA_ORA) e **verifica
    anti-robot** (Turnstile, gettone di sessione) come patrimonio e geocodifica: la rotta consuma le quote di Overpass;
  * EDIFICI_OSM=false nel .env la spegne (404 con il motivo, la pagina lo dice);
  * **altezze** (decisione di Paolo del 07/11/2026): ai corpi senza `height` né `building:levels` si dà la **mediana dei
    corpi DBTR vicini** (entro 200 m, almeno 3, letti dalle celle di contesto degli archivi del server elencati in
    `archivi.json`, CARTELLA_EDIFICI_INTERNA), altrove la stima fissa di 9 m; sempre «stima», con l'origine per corpo
    (`origine_altezza`: osm_height, osm_piani, dbtr_vicini, fissa) e i conteggi in `altezze`. Calcolata a ogni risposta
    (non nella copia su disco): un comune preparato dopo vale subito anche per le celle già copiate.
Licenza dei dati: © OpenStreetMap contributors, ODbL 1.0; la copia su disco è un database derivato ODbL, separato dagli
archivi CC BY.

**Sagome regionali al volo** (08/11/2026, decisione di Paolo): dove la Regione pubblica le sagome degli edifici aperte e
senza altezze con un WFS (`fase10-edifici3d/fonti/sagome_regionali.toml` e
`sagome_regionali.d/`: oggi Veneto (IODL 2.0), Sardegna (CC BY 4.0, WFS) e Campania (CC BY 4.0, ArcGIS REST)) la stessa rotta
risponde con le **sagome della Regione** e l'**altezza dell'edificio OSM che si sovrappone di più** (height, poi piani × 3
m), altrimenti la mediana dei corpi DBTR vicini o dei vicini con l'altezza OSM, altrimenti 9 m, sempre dichiarata per
corpo (`edifici3d/sagome_regionali.py`); gli edifici OSM senza sagoma regionale restano come corpi OSM. Il WFS riceve il
riquadro di 800 m attorno al centro della cella (non il punto dell'utente), nel sistema nativo della Regione (EPSG:6876
per il Veneto: in EPSG:4326 il filtro non trova nulla). Stessa verifica anti-robot e stessi limiti per IP; una chiamata
alla volta ai WFS, almeno un secondo tra due, tetto EDIFICI_REGIONALI_TETTO_ORA all'ora; copia su disco delle sagome
(DATI/edifici_regionali/<regione>/, EDIFICI_OSM_GIORNI giorni). Le quote dei corpi si leggono dal DTM del server
(`terreno.quote_punti`: in Veneto il DTM 5 m da voli LiDAR, se è sul server; dal 09/11/2026 b, dove non c'è un DTM
regionale, il Copernicus DEM 90 m delle tessere del terreno, anche per gli edifici OSM), così la vista 3D ha il terreno. Se il WFS
non risponde o non trova sagome resta il ripiego OSM, con l'avviso. EDIFICI_REGIONALI=false le spegne.

**Sagome del DBSN con le altezze LiDAR** (30/11/2026, decisione di Paolo; `documenti/CATENA_SAGOME_2026-11-30.md`): nelle
province preparate con `edifici3d dbsn` (GeoPackage in CARTELLA_DBSN, letti con sqlite3) la rotta dà le **sagome del DBSN
dell'IGM** (ODbL 1.0) e gli edifici OSM non si aggiungono. **D1** (tappa 1, 30/11/2026): il DBSN viene **prima** delle
sagome regionali al volo; Veneto, Sardegna e Campania le danno solo dove la provincia DBSN non è preparata o il suo
GeoPackage non si legge (e in quel caso la cella non chiede nulla al WFS regionale). Altezze: LiDAR
PST del MASE già misurato (`pst_lidar`, CC BY 4.0, anno del volo) → edificio OSM sovrapposto (height, piani) → mediana dei
vicini LiDAR (`lidar_vicini`), DBTR o OSM → 9 m. Le celle di 0,01° della zona non ancora misurate vanno in una **coda in
sottofondo** (una alla volta, tetto LIDAR_PST_TETTO_ORA all'ora; le fonti del registro con `celle_ora` hanno in più un
tetto loro, Trento 15 celle all'ora): DTM e DSM del riquadro si scaricano in
CARTELLA_DBSN/_tmp, altezze e quote si scrivono nel GeoPackage e i raster si cancellano; la risposta lo dice in `lidar`
(`in_arrivo`, senza copia nel browser) e la pagina richiede la zona dopo `riprova_s` secondi. Quote: DTM LiDAR, poi la
quota Z del DBSN, poi quelle del server. EDIFICI_DBSN=false spegne le sagome DBSN, LIDAR_PST=false le misure.
(tappa 3, 30/11/2026) La coda usa il registro `fonti/lidar_momento.toml` della fase 10: `calcola_cella` prova le fonti
attive che coprono la cella, la più recente prima (Trento LiDAR PAT 2014/2018 e Bolzano DSM/DTM 0,5 m, poi il PST), anche
dove il PST non c'è; le altezze regionali hanno origine `lidar_regionale` con anno, licenza e attribuzione della fonte, e
`lidar.fonti` dice quali fonti sono state usate nella zona. Una cella già calcolata torna in coda (dopo
LIDAR_PST_RIPROVA_ORE) se nel registro si accende una fonte che la copre e che non era stata provata. Stesso tetto orario.

**Altezze GHSL al posto dei 9 m** (30/11/2026, tappa 4, decisione D3 di Paolo; `edifici3d/ghsl.py`): dopo i vicini misurati
e prima dei 9 m fissi, i corpi ancora «fissa» prendono l'altezza media netta degli edifici della cella di 100 m del
**GHS-BUILT-H R2023A** del JRC (2018, CC BY 4.0), origine `ghsl`, con la nota «stima di quartiere (GHSL 100 m), non una
misura dell'edificio» nella fonte dell'altezza e in `ghsl` della risposta. Sagome DBSN: valore già campionato nel
GeoPackage (colonna `h_ghsl`, `edifici3d dbsn-ghsl`); sagome regionali, edifici OSM e GeoPackage senza la colonna: dal
raster del server (GHSL_FILE, /dati/ghsl, ~7 MB), se c'è. Valori fuori 2–80 m o nulli → 9 m. GHSL=false lo spegne.

**Piani di ogni corpo** (10/12/2026, decisione di Paolo; `edifici3d/piani.py`, `fonti/piani.toml`): dopo tutte le altezze
`con_piani` mette in ogni corpo `piani` = {n, interpiano, piano_terra, fonte, motivo} (OSM building:levels → stima dalla
gronda, LiDAR p90 − 1,5 m; nelle sagome DBSN con `dbsn-piani` il confronto con ISTAT 2011 è solo un controllo, con
`sez_istat` e `piani_istat` nella risposta).

**OSM in sottofondo nelle province DBSN** (01/12/2026, prove di Paolo): senza la copia OSM della cella la rotta risponde
subito con le sagome DBSN (senza prendere il turno di Overpass) e mette la cella in una coda in sottofondo (un filo, al più
OSM_CODA_MAX celle, stesso turno, pausa, tetto e copia); la risposta lo dice in `osm` (`in_arrivo`, `riprova_s`) con
Cache-Control no-store e la richiesta dopo ha le altezze OSM. Fuori dalle province DBSN tutto come prima.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import threading
import time
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from . import config as C, protezione as P, strati as S

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/edifici")

try:                                    # lettore della fase 10 (nell'immagine: /app/edifici3d/osm_campione.py)
    from edifici3d import osm_campione as OC
except ImportError as e:                # pragma: no cover - immagine senza shapely/pyproj
    OC = None
    log.warning("edifici3d.osm_campione non disponibile: %s", e)
try:                                    # sagome regionali al volo (08/11/2026)
    from edifici3d import sagome_regionali as SR
except ImportError as e:                # pragma: no cover
    SR = None
    log.warning("edifici3d.sagome_regionali non disponibile: %s", e)
try:                                    # sagome DBSN con le altezze LiDAR PST (30/11/2026)
    from edifici3d import dbsn as DB
except ImportError as e:                # pragma: no cover
    DB = None
    log.warning("edifici3d.dbsn non disponibile: %s", e)
try:                                    # altezze GHSL al posto dei 9 m (30/11/2026, tappa 4)
    from edifici3d import ghsl as GH
except ImportError as e:                # pragma: no cover
    GH = None
    log.warning("edifici3d.ghsl non disponibile: %s", e)
try:                                    # registro delle fonti LiDAR sul momento (tappa 3, 30/11/2026)
    from edifici3d import lidar_momento as LM
except ImportError as e:                # pragma: no cover
    LM = None
    log.warning("edifici3d.lidar_momento non disponibile: %s", e)

try:                                    # (10/12/2026) piani stimati per corpo (regole in /app/fonti/piani.toml)
    from edifici3d import piani as PI
except ImportError as e:                # pragma: no cover
    PI = None
    log.warning("edifici3d.piani non disponibile: %s", e)

CELLA = 0.002
ITALIA = (6.6, 35.4, 18.6, 47.1)
SCHEDA = "https://www.openstreetmap.org/copyright"
NOTA = ("Ripiego: qui non c'è ancora un archivio di qualità (DBTR). Sagome da OpenStreetMap, completezza variabile; "
        "altezze dal tag height o dai piani (building:levels × 3,5 m), altrove stimate (mediana dei corpi DBTR entro 200 m "
        "dove ci sono, altrimenti 9 m) e dichiarate come stima.")
MAX_MB = 500                            # tetto della copia su disco

_turno = threading.Lock()
_ultima = [0.0]                         # monotonic dell'ultima chiamata a Overpass
_scritte = [0]


def cella(lon: float, lat: float) -> tuple[float, float, str]:
    """Centro della cella di 0,002° che contiene il punto e nome del file della copia."""
    i, j = round(lon / CELLA), round(lat / CELLA)
    return round(i * CELLA, 6), round(j * CELLA, 6), f"{j}_{i}"


def _copia(nome: str) -> Path:
    return C.DATI / "edifici_osm" / f"{nome}.json"


def leggi_copia(nome: str) -> dict | None:
    f = _copia(nome)
    try:
        if f.exists() and time.time() - f.stat().st_mtime < C.EDIFICI_OSM_GIORNI * 86400:
            return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return None


def scrivi_copia(nome: str, d: dict) -> None:
    f = _copia(nome)
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(f)
        _scritte[0] += 1
        if _scritte[0] % 20 == 1:
            pulisci()
    except OSError as e:
        log.warning("Edifici OSM: copia non scritta (%s)", e)


def pulisci() -> int:
    """Toglie le copie scadute e, oltre MAX_MB, le più vecchie. Restituisce quante ne ha tolte."""
    cartella = C.DATI / "edifici_osm"
    if not cartella.exists():
        return 0
    tolti, file = 0, []
    limite = time.time() - C.EDIFICI_OSM_GIORNI * 86400
    for f in cartella.glob("*.json"):
        try:
            st = f.stat()
        except OSError:
            continue
        if st.st_mtime < limite:
            f.unlink(missing_ok=True); tolti += 1
        else:
            file.append((st.st_mtime, st.st_size, f))
    totale = sum(x[1] for x in file)
    for _, peso, f in sorted(file):
        if totale <= MAX_MB * 1e6:
            break
        f.unlink(missing_ok=True); tolti += 1; totale -= peso
    return tolti


def chiedi(lon: float, lat: float) -> dict:
    """Una query a Overpass per la cella (lon, lat già arrotondati), letta con le regole di osm_campione."""
    urls = C.EDIFICI_OSM_URL or S.istanze_overpass()
    try:
        r = S.chiedi_overpass(urls, OC.query_punto(lon, lat), "xml", timeout=C.EDIFICI_OSM_TIMEOUT_S, nome="Edifici OSM")
    except httpx.HTTPError as e:
        log.warning("Edifici OSM: Overpass non raggiungibile (%s)", e)
        raise HTTPException(502, "OpenStreetMap (API Overpass) non risponde: riprova tra qualche minuto.")
    if r.status_code in (429, 504):
        raise HTTPException(503, "OpenStreetMap (API Overpass) è molto richiesto in questo momento: riprova tra qualche minuto.",
                            headers={"Retry-After": "60"})
    if r.status_code != 200 or "xml" not in r.headers.get("content-type", ""):
        log.warning("Edifici OSM: risposta %s %s", r.status_code, r.headers.get("content-type", ""))
        raise HTTPException(502, "OpenStreetMap (API Overpass) ha risposto con un errore: riprova tra qualche minuto.")
    errore = OC.errore_overpass(r.content)
    if errore:
        log.warning("Edifici OSM: %s", errore)
        raise HTTPException(502, "OpenStreetMap (API Overpass) non ha completato la richiesta: riprova tra qualche minuto.")
    try:
        return OC.corpi_al_volo(r.content, lon, lat)
    except Exception as e:   # noqa: BLE001 - XML illeggibile
        log.warning("Edifici OSM: risposta non leggibile (%s)", e)
        raise HTTPException(502, "OpenStreetMap (API Overpass) ha risposto con dati non leggibili.")


# ---------------------------------------------------------------------------------------------- altezze dai vicini DBTR
_archivi_cache: dict = {"mtime": None, "archivi": []}
_celle_cache: dict[str, list] = {}
MAX_CELLE = 64


def archivi_dbtr() -> list[tuple[Path, list, float]]:
    """(cartella dei prodotti, riquadro, cella) degli archivi elencati in archivi.json (riletti quando cambia il file)."""
    radice = C.CARTELLA_EDIFICI_INTERNA
    f = radice / "archivi.json"
    try:
        mt = f.stat().st_mtime
    except OSError:
        return []
    if _archivi_cache["mtime"] == mt:
        return _archivi_cache["archivi"]
    out = []
    try:
        voci = json.loads(f.read_text(encoding="utf-8")).get("archivi", [])
    except (OSError, ValueError):
        voci = []
    for v in voci[:200]:
        base = str((v or {}).get("base", ""))
        if not base.startswith("/edifici3d/") or ".." in base:
            continue
        cartella = radice / base[len("/edifici3d/"):].strip("/")
        try:
            ind = json.loads((cartella / "indice.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        r = ind.get("riquadro")
        if ind.get("sintetico") or not (isinstance(r, list) and len(r) == 4):
            continue
        out.append((cartella, [float(x) for x in r], float(ind.get("cella") or 0.01)))
    _archivi_cache.update(mtime=mt, archivi=out)
    return out


def _cella_dbtr(cartella: Path, nome: str) -> list:
    k = f"{cartella}|{nome}"
    if k not in _celle_cache:
        punti = []
        try:
            d = json.loads((cartella / "contesto" / f"{nome}.json").read_text(encoding="utf-8"))
            for f in d.get("features", []):
                g = OC.altezza_dbtr_valida(f.get("properties") or {})
                c = OC._centro(f.get("geometry")) if g is not None else None
                if c is not None:
                    punti.append((c[0], c[1], g))
        except (OSError, ValueError):
            pass
        while len(_celle_cache) >= MAX_CELLE:
            _celle_cache.pop(next(iter(_celle_cache)))
        _celle_cache[k] = punti
    return _celle_cache[k]


def vicini_dbtr(lon: float, lat: float, raggio_m: float) -> list[tuple[float, float, float]]:
    """Corpi DBTR (lon, lat, gronda) degli archivi del server entro ~raggio_m dal punto (celle di contesto)."""
    import math
    dlon, dlat = raggio_m / (111320 * math.cos(math.radians(lat))), raggio_m / 110574
    out = []
    for cartella, r, c in archivi_dbtr():
        if lon + dlon < r[0] or lon - dlon > r[2] or lat + dlat < r[1] or lat - dlat > r[3]:
            continue
        for i in range(math.floor((lon - dlon) / c), math.floor((lon + dlon) / c) + 1):
            for j in range(math.floor((lat - dlat) / c), math.floor((lat + dlat) / c) + 1):
                out.extend(_cella_dbtr(cartella, f"{i}_{j}"))
    return out


def con_altezze_vicine(d: dict) -> dict:
    """Copia della risposta con le altezze fisse portate alla mediana dei corpi DBTR vicini, dove ci sono."""
    d = json.loads(json.dumps(d))
    for f in d.get("features", []):                    # copie scritte prima del 07/11/2026 sera: senza l'origine
        f.setdefault("properties", {})["origine_altezza"] = OC.origine_altezza(f["properties"])
    try:
        lo, la = d.get("centro") or (None, None)
        if lo is not None and d.get("features"):
            OC.altezze_da_vicini(d["features"], vicini_dbtr(lo, la, OC.RAGGIO_VOLO + OC.RAGGIO_VICINI + 50))
    except Exception as e:   # noqa: BLE001 - archivi illeggibili: restano i 9 m
        log.warning("Edifici OSM: altezze dai vicini DBTR non calcolate (%s)", e)
    OC.conta_altezze(d)
    return d


# ---------------------------------------------------------------------------------------------- sagome regionali al volo
_turno_reg = threading.Lock()
_ultima_reg = [0.0]
NOTA_REGIONALI = ("Sagome dalla {regione} ({licenza}), altezze da OpenStreetMap dove ci sono (edificio OSM sovrapposto: "
                  "height o piani × 3,5 m), altrimenti stimate (mediana dei corpi DBTR vicini o dei vicini con l'altezza OSM, "
                  "altrimenti 9 m); gli edifici OSM senza sagoma regionale restano da OpenStreetMap.")


def _copia_reg(regione: str, nome: str) -> Path:
    return C.DATI / "edifici_regionali" / regione / f"{nome}.json"


def _copia_reg_valida(fonte_id: str, nome: str) -> bool:
    f = _copia_reg(fonte_id, nome)
    try:
        return f.exists() and time.time() - f.stat().st_mtime < C.EDIFICI_OSM_GIORNI * 86400
    except OSError:
        return False


def dbsn_nel_punto(lo: float, la: float) -> bool:
    """Il punto è nel riquadro di una provincia DBSN preparata (D1: lì il WFS regionale non si chiama)?"""
    if not C.EDIFICI_DBSN or DB is None:
        return False
    try:
        return any(v["riquadro"][0] <= lo <= v["riquadro"][2] and v["riquadro"][1] <= la <= v["riquadro"][3]
                   for v in DB.archivi(C.CARTELLA_DBSN))
    except Exception:   # noqa: BLE001
        return False


def regionali_in_copia(lo: float, la: float, nome: str) -> bool:
    """La cella non chiede nulla al WFS regionale (fuori dalle regioni con le sagome al volo, dentro una provincia DBSN
    preparata, o sagome già in copia)?"""
    if not C.EDIFICI_REGIONALI or SR is None:
        return True
    if dbsn_nel_punto(lo, la):
        return True
    try:
        fonte = SR.fonte_nel_punto(lo, la)
    except Exception:   # noqa: BLE001
        return True
    return not fonte or _copia_reg_valida(fonte["id"], nome)


def sagome_wfs(fonte: dict, lo: float, la: float, nome: str) -> dict | None:
    """Sagome del WFS regionale per la cella (copia su disco o una chiamata, una alla volta); None se non risponde."""
    f = _copia_reg(fonte["id"], nome)
    try:
        if f.exists() and time.time() - f.stat().st_mtime < C.EDIFICI_OSM_GIORNI * 86400:
            return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if not _turno_reg.acquire(timeout=C.EDIFICI_OSM_ATTESA_S):
        return None
    try:
        if not P.tetto_globale("wfs_regionali", C.EDIFICI_REGIONALI_TETTO_ORA):
            log.warning("Sagome regionali: tetto orario raggiunto")
            return None
        attesa = 1.0 - (time.monotonic() - _ultima_reg[0])
        if attesa > 0:
            time.sleep(attesa)
        try:
            r = httpx.get(SR.url_wfs(fonte, lo, la, OC.RAGGIO_VOLO), timeout=C.EDIFICI_REGIONALI_TIMEOUT_S,
                          headers={"User-Agent": "EuGEnio (https://eugenio.statocritico.it)"})
        finally:
            _ultima_reg[0] = time.monotonic()
        if r.status_code != 200 or "json" not in r.headers.get("content-type", ""):
            log.warning("Sagome regionali %s: risposta %s %s", fonte["id"], r.status_code, r.headers.get("content-type", ""))
            return None
        dati = r.json()
        tenuti = SR.campi_tenuti(fonte)          # campi del catalogo nazionale più il campo dell'uso della fonte (08/11/2026)
        w = {"features": [{"id": x.get("id"), "geometry": x.get("geometry"),
                           "properties": {k: v for k, v in (x.get("properties") or {}).items() if k in tenuti}}
                          for x in dati.get("features", []) if x.get("geometry")],
             "data": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(w, separators=(",", ":")), encoding="utf-8")
            tmp.replace(f)
        except OSError as e:
            log.warning("Sagome regionali: copia non scritta (%s)", e)
        return w
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Sagome regionali %s: WFS non raggiungibile (%s)", fonte["id"], e)
        return None
    finally:
        _turno_reg.release()


def con_quote(d: dict) -> dict:
    """quota_terreno dei corpi dal DTM del server (centro del corpo), dove c'è; (09/11/2026 b) altrimenti dal Copernicus DEM
    90 m, lo stesso delle tessere del terreno: senza quote la pagina spegneva il terreno (Susegana «piatta» senza il DTM
    del Veneto). Vale per le sagome regionali e per gli edifici OSM. In `quote_fonte` le fonti usate."""
    if not C.TERRENO_ATTIVO:
        return d
    try:
        from . import terreno as TR
        fs = d.get("features", [])
        centri = [OC._centro(f.get("geometry")) for f in fs]
        fonti: list[str] = []
        q = TR.quote_punti([c for c in centri if c is not None], ripiego=True, fonti=fonti)
        d["quote_fonte"] = "+".join(fonti) or None
        it = iter(q)
        n = 0
        for f, c in zip(fs, centri):
            v = next(it) if c is not None else None
            if v is not None:
                f["properties"]["quota_terreno"] = v
                n += 1
        d["quote_dtm"] = n
    except Exception as e:   # noqa: BLE001 - senza DTM: corpi senza quota (vista piatta)
        log.warning("Sagome regionali: quote non lette (%s)", e)
    return d


def con_sagome_regionali(d: dict, nome: str) -> dict:
    """Risposta OSM (già con le altezze dai vicini DBTR) → sagome regionali con le altezze OSM, se la cella è in una
    regione con le sagome al volo e il WFS risponde; altrimenti la risposta OSM com'è (con l'avviso se il WFS tace)."""
    if not C.EDIFICI_REGIONALI or SR is None:
        return d
    lo, la = d.get("centro") or (None, None)
    fonte = SR.fonte_nel_punto(lo, la) if lo is not None else None
    if not fonte:
        return d
    w = sagome_wfs(fonte, lo, la, nome)
    if w is None:
        d["avviso_sagome"] = f"Il servizio delle sagome della {fonte.get('ente', fonte['regione'])} non ha risposto: edifici da OpenStreetMap."
        return d
    if not w.get("features"):
        return d                                       # fuori dalla regione (riquadro largo) o zona senza edifici
    r = SR.unisci(w, fonte, d, lo, la)
    try:
        OC.altezze_da_vicini(r["features"], vicini_dbtr(lo, la, OC.RAGGIO_VOLO + OC.RAGGIO_VICINI + 50))
    except Exception as e:   # noqa: BLE001
        log.warning("Sagome regionali: vicini DBTR non letti (%s)", e)
    SR.altezze_da_vicini_osm(r["features"])
    OC.conta_altezze(r)
    for k in ("centro", "raggio", "cella"):
        r[k] = d.get(k)
    r.update({"scheda": fonte["scheda"], "fonte": f"{fonte['nome']} ({'servizio ArcGIS' if fonte.get('servizio_tipo') == 'arcgis' else 'WFS'} della Regione) e OpenStreetMap (API Overpass)",
              "nota": NOTA_REGIONALI.format(regione=fonte.get("ente", fonte["regione"]), licenza=fonte["licenza"]),
              "data": w.get("data"), "data_osm": d.get("data")})
    return con_quote(r)


# ---------------------------------------------------------------------------- sagome DBSN e LiDAR PST sul momento
FONTE_DBSN = {"id": "dbsn", "regione": "DBSN", "ente": "DBSN dell'Istituto Geografico Militare",
              "nome": "DBSN – Istituto Geografico Militare", "crs": "EPSG:4326", "crs_risposta": "EPSG:4326",
              "osm_extra": False}
NOTA_DBSN = ("Sagome dal DBSN dell'Istituto Geografico Militare (ODbL 1.0); altezze misurate dal LiDAR più recente che copre "
             "la zona (Provincia autonoma di Trento 2014/2018 e di Bolzano 0,5 m, poi il PST del MASE, CC BY 4.0, voli 2008–2014) "
             "dove c'è, altrimenti dall'edificio OpenStreetMap sovrapposto (height o piani × 3,5 m) "
             "o stimate (mediana dei vicini, altrimenti 9 m), sempre dichiarate per corpo con la fonte e l'anno.")
NOTA_DBSN_REGIONALI = ("Sagome dal DBSN dell'Istituto Geografico Militare (ODbL 1.0); altezze dal DB topografico della "
                       "Regione (altezza di gronda delle unità volumetriche, CC BY 4.0) dove c'è; altrove misurate dal LiDAR "
                       "più recente che copre la zona (CC BY 4.0 o CC0 1.0); la scheda mostra anche l'altra misura; "
                       "altrimenti dall'edificio OpenStreetMap sovrapposto (height o piani × 3,5 m) o stimate (mediana dei "
                       "vicini, GHSL, altrimenti 9 m), sempre dichiarate per corpo.")
TESTO_MASE = ("Nei capoluoghi, dove mancano sia il DB regionale sia il LiDAR, altezza di gronda dell'edificato del Ministero "
              "dell'Ambiente: dato del 2003, l'edificio può essere cambiato.")
_coda_lidar: list[tuple[Path, str]] = []
_in_coda: set[tuple[str, str]] = set()
_coda_cv = threading.Condition()
_lavoratore = [None]
# (11/12/2026) protezione della coda: cella in lavoro e da quando, generazione del filo (un filo bloccato e poi sostituito,
# se un giorno si sblocca, esce senza toccare la coda), celle bloccate da non riprovare subito
_in_lavoro: dict = {}
_generazione = [0]
_bloccate: dict[tuple[str, str], float] = {}
_guardiano = [None]


def foto_tetti():
    """(31/12/2026) Funzione che dà le tessere dell'ortofoto per i tetti stimati (`ortofoto.tessere_zona`), o None se i tetti
    stimati sono spenti (TETTI_STIMATI nel .env, o il TOML) o il modulo manca."""
    try:
        from edifici3d import tetti_stimati as TS
        from edifici3d.tetti_ortofoto import regole
        if not TS.acceso():
            return None
        from . import ortofoto as OF
        ids = list(regole().get("fonti_ammesse") or [])
        return lambda riquadro, secondi: OF.tessere_zona(riquadro, secondi, ids)
    except Exception as e:   # noqa: BLE001 - senza foto: restano i tetti del rilievo
        log.warning("tetti stimati: ortofoto non disponibile (%s)", e)
        return None


def _lavora_lidar(gen: int = 0) -> None:                # pragma: no cover - filo in sottofondo (provato con calcola_cella)
    while True:
        with _coda_cv:
            while not _coda_lidar and gen == _generazione[0]:
                _coda_cv.wait(60)
            if gen != _generazione[0]:
                return                                   # sostituito dal guardiano: esce senza prendere altre celle
            file, cella = _coda_lidar.pop(0)
            _in_lavoro.update(file=file, cella=cella, dal=time.time(), gen=gen)
        try:
            pieno = tetto_lidar_pieno(cella)
            if not pieno:
                tmp = C.CARTELLA_DBSN / "_tmp"
                tmp.mkdir(parents=True, exist_ok=True)
                r = DB.calcola_cella(file, cella, tmp, foto=foto_tetti())
                log.info("LiDAR %s %s: %s", file.stem, cella, r)
            else:
                log.warning("LiDAR: tetto orario raggiunto (%s), cella %s rimandata", pieno, cella)
        except Exception as e:   # noqa: BLE001
            log.warning("LiDAR PST: %s", e)
        finally:
            with _coda_cv:
                if gen == _generazione[0]:
                    _in_coda.discard((str(file), cella))
                    _in_lavoro.clear()
            time.sleep(2)


def controlla_coda_lidar(adesso: float | None = None) -> str:
    """Protezione della coda (11/12/2026): se la cella in lavoro dura più di LIDAR_PST_LAVORO_MAX_S il filo è considerato
    bloccato (un download che non risponde, un lucchetto mai rilasciato). Un filo Python non si può fermare: si lascia
    dov'è, la sua generazione scade e un filo nuovo riprende la coda; la cella bloccata si riprova dopo
    LIDAR_PST_RIPROVA_ORE. Restituisce la cella sbloccata ('' se tutto va). Chiamata dal guardiano ogni minuto e da
    accoda_lidar."""
    adesso = time.time() if adesso is None else adesso
    with _coda_cv:
        if not _in_lavoro or adesso - _in_lavoro["dal"] <= C.LIDAR_PST_LAVORO_MAX_S:
            vivo = _lavoratore[0] is not None and _lavoratore[0].is_alive()
            if _coda_lidar and not vivo:                 # filo morto con celle in attesa: si riparte
                _avvia_lavoratore()
            return ""
        file, cella, dal = _in_lavoro["file"], _in_lavoro["cella"], _in_lavoro["dal"]
        k = (str(file), cella)
        _bloccate[k] = adesso
        _in_coda.discard(k)
        _in_lavoro.clear()
        _generazione[0] += 1
        _avvia_lavoratore()
        _coda_cv.notify_all()
    log.warning("LiDAR %s %s: bloccata da %d s, coda ripartita con un filo nuovo (cella riprovata dopo %g ore)",
                Path(file).stem, cella, int(adesso - dal), C.LIDAR_PST_RIPROVA_ORE)
    return cella


def _avvia_lavoratore() -> None:
    """Filo della coda della generazione corrente (da chiamare con _coda_cv preso) e guardiano che lo controlla."""
    _lavoratore[0] = threading.Thread(target=_lavora_lidar, args=(_generazione[0],), name="lidar-pst", daemon=True)
    _lavoratore[0].start()
    if _guardiano[0] is None or not _guardiano[0].is_alive():
        _guardiano[0] = threading.Thread(target=_guarda_coda, name="lidar-guardiano", daemon=True)
        _guardiano[0].start()


def _guarda_coda() -> None:                              # pragma: no cover - filo in sottofondo (provato con controlla_coda_lidar)
    while True:
        time.sleep(60)
        try:
            controlla_coda_lidar()
        except Exception as e:   # noqa: BLE001
            log.warning("guardiano della coda LiDAR: %s", e)


def tetti_lidar(cella: str) -> list[tuple[str, int]]:
    """Tetti orari che una cella consuma: quello di tutte le misure (LIDAR_PST_TETTO_ORA) e quelli separati delle fonti
    del registro che la coprono (`celle_ora`, 30/11/2026: Trento `tn_2014` 15 celle all'ora, ~110 MB per cella)."""
    tetti = [("lidar_pst", C.LIDAR_PST_TETTO_ORA)]
    if LM is not None:
        try:
            tetti += [(f"lidar_{i}", n) for i, n in LM.tetti_orari(cella)]
        except Exception as e:   # noqa: BLE001 - registro illeggibile: resta il tetto di tutte le misure
            log.warning("registro LiDAR: %s", e)
    return tetti


def tetto_lidar_pieno(cella: str) -> str:
    """'' se la cella si può misurare ora (e allora conta in tutti i suoi tetti), altrimenti il nome del tetto pieno."""
    tetti = tetti_lidar(cella)
    for tipo, tetto in tetti:
        if P.usate_globali(tipo) + 1 > max(0, int(tetto)):
            return tipo
    for tipo, tetto in tetti:
        P.tetto_globale(tipo, tetto)
    return ""


def fonti_nuove(cella: str, s: dict) -> list[str]:
    """(tappa 3) Fonti attive del registro LiDAR che coprono la cella e non sono state provate nell'ultimo calcolo
    (`celle_lidar.fonti_provate`): una fonte accesa dopo rimette la cella in coda. Le celle calcolate prima della tappa 3
    (senza `fonti_provate`) hanno provato solo il PST."""
    if LM is None:
        return []
    provate = set(filter(None, str(s.get("fonti_provate") or "pst").split(",")))
    try:
        nuove = [v["id"] for v in LM.fonti_per_cella(cella) if v["id"] not in provate]
        # (10/12/2026) cella misurata senza la forma dei tetti (o con regole vecchie): torna in coda una volta
        if s.get("stato") == "fatto" and "tetti" in s and s.get("tetti") != _versione_tetti():
            nuove.append("forma dei tetti")
        return nuove
    except Exception as e:   # noqa: BLE001 - registro illeggibile: si resta su quello che c'è
        log.warning("registro LiDAR: %s", e)
        return []


def _versione_tetti() -> str | None:
    try:
        from edifici3d.tetti_dsm import versione
        return versione()
    except Exception:   # noqa: BLE001 - fase 10 vecchia: nessuna forma dei tetti
        return None


def accoda_lidar(file: Path, celle: list[str]) -> int:
    """Mette in coda le celle (con edifici) non ancora misurate o da riprovare; restituisce quante sono in attesa."""
    if not C.LIDAR_PST or DB is None or not celle:
        return 0
    controlla_coda_lidar()
    stato = DB.stato_celle(file, celle)
    adesso = time.time()
    da_fare = []
    for c in DB.celle_con_edifici(file, celle):
        kb = (str(file), c)
        if kb in _bloccate and adesso - _bloccate[kb] < C.LIDAR_PST_RIPROVA_ORE * 3600:
            continue                                     # bloccata di recente: si riprova più tardi
        s = stato.get(c)
        if s and s["stato"] in ("fatto", "non_disponibile") and not fonti_nuove(c, s):
            continue
        nuove = fonti_nuove(c, s) if s else []
        # (10/12/2026 sera, prova di Paolo a Padova) la forma dei tetti non è un errore da riprovare più tardi: una cella
        # misurata senza la forma torna in coda subito, anche se calcolata da meno di LIDAR_PST_RIPROVA_ORE (le celle di
        # Padova, rifatte per IRIDE il 10/12, sarebbero rimaste coi tetti piani fino al giorno dopo)
        if s and s["stato"] != "errore" and nuove == ["forma dei tetti"]:
            da_fare.append(c)
            continue
        if s and (s["stato"] == "errore" or nuove):
            try:
                quando = dt.datetime.strptime(s["quando"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp()
            except (TypeError, ValueError):
                quando = 0
            if adesso - quando < C.LIDAR_PST_RIPROVA_ORE * 3600:
                continue
        da_fare.append(c)
    if not da_fare:
        return 0
    with _coda_cv:
        for c in da_fare:
            k = (str(file), c)
            if k not in _in_coda and len(_coda_lidar) < C.LIDAR_PST_CODA_MAX:
                _in_coda.add(k)
                _coda_lidar.append((file, c))
        n = sum(1 for c in da_fare if (str(file), c) in _in_coda)
        if _lavoratore[0] is None or not _lavoratore[0].is_alive():
            _avvia_lavoratore()
        _coda_cv.notify_all()
    return n


def con_sagome_dbsn(d: dict) -> dict:
    """Risposta OSM (con le altezze dai vicini DBTR) → sagome DBSN della zona con le altezze LiDAR, OSM e stimate, se la
    zona è in una provincia preparata; altrimenti la risposta com'è."""
    if not C.EDIFICI_DBSN or DB is None or SR is None:
        return d
    lo, la = d.get("centro") or (None, None)
    if lo is None:
        return d
    import math
    r = OC.RAGGIO_VOLO
    dlon, dlat = r / (111320 * math.cos(math.radians(la))), r / 110574
    riq = (lo - dlon, la - dlat, lo + dlon, la + dlat)
    voci = [v for v in DB.archivi(C.CARTELLA_DBSN)
            if not (v["riquadro"][2] < riq[0] or v["riquadro"][0] > riq[2] or v["riquadro"][3] < riq[1] or v["riquadro"][1] > riq[3])]
    if not voci:
        return d
    celle = DB.celle_attorno(lo, la, r)
    righe, per_id, in_arrivo, stati = [], {}, 0, {}
    controllo = []                                      # (31/12/2026) controllo ISTAT dei piani, per provincia (dbsn-piani)
    for v in voci:
        try:
            eds = DB.sagome(v["file"], celle, riq)
        except Exception as e:   # noqa: BLE001 - GeoPackage illeggibile: si resta su OSM
            log.warning("DBSN %s: sagome non lette (%s)", v["sigla"], e)
            continue
        if not eds:
            continue
        try:
            stati.update(DB.stato_celle(v["file"], celle))
            in_arrivo += accoda_lidar(v["file"], celle)
        except Exception as e:   # noqa: BLE001
            log.warning("DBSN %s: coda LiDAR (%s)", v["sigla"], e)
        try:
            k = DB.leggi_info(v["file"]).get("piani_istat") or {}
            if k.get("sezioni_controllate") and PI is not None and k.get("versione") == PI.regole()["versione"]:
                controllo.append({"sigla": v["sigla"], "controllate": int(k["sezioni_controllate"]), "vicine": int(k["sezioni_vicine_istat"])})
        except Exception as e:   # noqa: BLE001
            log.warning("DBSN %s: controllo ISTAT non letto (%s)", v["sigla"], e)
        for e in eds:
            rid = f"{v['sigla']}-{e['fid']}"
            per_id[f"dbsn_{rid}"] = e
            righe.append({"type": "Feature", "id": rid, "geometry": e["geom"].__geo_interface__,
                          "properties": {"edi_uso": e["edi_uso"], "edi_ty": e["edi_ty"]}})
    if not righe:
        return d
    fonte = dict(FONTE_DBSN, licenza=DB.LICENZA_DBSN, attribuzione=DB.ATTRIBUZIONE_DBSN, scheda=DB.SCHEDA_DBSN)
    u = SR.unisci({"features": righe}, fonte, d, lo, la)
    misurate, regionali, attr_reg, lic_reg, usate, altre_lidar = 0, 0, {}, {}, {}, 0
    mase, attr_mase = 0, None
    periodi: dict[str, set] = {}       # (07/12/2026) anni dei voli come testo per fonte: «2010–2016» per le celle con più date

    def usata(e, extra):
        fl = extra.get("fonte_lidar") or "pst"
        usate.setdefault(fl, set()).add(e.get("anno_volo"))
        per = extra.get("periodo_volo") or (extra.get("altra_misura") or {}).get("periodo") or e.get("anno_volo")
        if per:
            periodi.setdefault(fl, set()).add(str(per))
    for f in u["features"]:
        p = f["properties"]
        e = per_id.get(p.get("id"))
        if e is None:
            continue
        extra = DB.proprieta_altezza(e)
        if extra.get("origine_altezza") in ("pst_lidar", "lidar_regionale"):
            misurate += 1
            p["licenza"] = f"{DB.LICENZA_DBSN}; altezza {extra.get('licenza_altezza') or DB.LICENZA_PST}"
            p.pop("osm_id", None)
            usata(e, extra)
        elif extra.get("origine_altezza") == "regionale":             # D2 (30/11/2026): DB topografico regionale
            regionali += 1
            p["licenza"] = f"{DB.LICENZA_DBSN}; altezza {extra.get('licenza_altezza') or 'CC BY 4.0'}"
            p.pop("osm_id", None)
            if (extra.get("altra_misura") or {}).get("origine") in ("pst_lidar", "lidar_regionale"):
                altre_lidar += 1                     # D2 (pomeriggio): LiDAR misurato ma mostrato come altra misura
                usata(e, extra)
        elif extra.get("origine_altezza") == "mase_2003":             # (31/12/2026) ripiego dei capoluoghi, dato del 2003
            mase += 1
            attr_mase = extra["attribuzione_altezza"]
            p["licenza"] = f"{DB.LICENZA_DBSN}; altezza {extra['licenza_altezza']}"
            p.pop("osm_id", None)
        if e.get("h_regionale") is not None:                          # misura regionale scelta o mostrata come altra
            reg = extra if extra.get("origine_altezza") == "regionale" else {
                "attribuzione_altezza": (extra.get("altra_misura") or {}).get("attribuzione")}
            if reg.get("attribuzione_altezza"):
                attr_reg[reg["attribuzione_altezza"]] = True
            if e.get("licenza_regionale"):
                lic_reg[e["licenza_regionale"]] = True
        p.update(extra)
        p["fonte_sagoma_dbsn"] = e.get("fonte_dbsn")
        if e.get("sez_istat"):                           # (10/12/2026) dbsn-piani: sezione ISTAT 2011 e interpiano (usato solo a calibrazione accesa)
            p["sez_istat"] = e["sez_istat"]
            if e.get("interpiano_stima") is not None:
                p["_interpiano_istat"] = e["interpiano_stima"]
        if "h_ghsl" in e:                                # tappa 4: valore GHSL già campionato (si usa in con_altezze_ghsl)
            p["_h_ghsl"] = e["h_ghsl"]
    DB.altezze_da_vicini_lidar(u["features"])
    try:
        OC.altezze_da_vicini(u["features"], vicini_dbtr(lo, la, OC.RAGGIO_VOLO + OC.RAGGIO_VICINI + 50))
    except Exception as e:   # noqa: BLE001
        log.warning("DBSN: vicini DBTR non letti (%s)", e)
    SR.altezze_da_vicini_osm(u["features"])
    OC.conta_altezze(u)
    for k in ("centro", "raggio", "cella"):
        u[k] = d.get(k)
    anni = sorted({s["anno"] for s in stati.values() if s.get("anno")})
    # (tappa 3) fonti LiDAR usate nella zona, dal registro: nome, licenza, attribuzione, scheda, anni dei voli
    fonti_lidar = []
    previste = []                                        # nessuna misura ancora: la prima fonte che coprirà ogni cella
    if not usate and LM is not None:
        try:
            previste = list(dict.fromkeys(v[0]["id"] for v in (LM.fonti_per_cella(c) for c in celle) if v))
        except Exception as e:   # noqa: BLE001
            log.warning("registro LiDAR: %s", e)
    for fid in sorted(usate or previste, key=lambda x: (LM.fonte(x).get("priorita", 99) if LM is not None else 0, x)) or ["pst"]:
        v = LM.fonte(fid) if LM is not None else {"id": "pst", "nome_breve": "LiDAR PST del MASE", "licenza": DB.LICENZA_PST,
                                                    "attribuzione": DB.ATTRIBUZIONE_PST, "scheda": DB.SCHEDA_PST}
        fonti_lidar.append({"id": v["id"], "nome": v.get("nome_breve") or v.get("nome"), "licenza": v["licenza"],
                            "attribuzione": v["attribuzione"], "scheda": v["scheda"], "risoluzione": v.get("risoluzione"),
                            "anni": sorted(a for a in usate.get(fid, ()) if a), "periodi": sorted(periodi.get(fid, ())),
                            **({"anno_da_scheda": True} if v.get("anno_da_scheda") else {})})   # Bolzano: anno = scheda RNDT
    attr_lidar = "; ".join(x["attribuzione"] for x in fonti_lidar)
    lic_lidar = "; ".join(dict.fromkeys(x["licenza"] for x in fonti_lidar))
    nomi_lidar = " e ".join(x["nome"] for x in fonti_lidar)
    u["sagome"].update(testo=(f"Sagome dal DBSN dell'Istituto Geografico Militare (ODbL 1.0), altezze misurate dal {nomi_lidar} "
                              f"({lic_lidar}) dove c'è, altrimenti da OpenStreetMap o stimate."),
                       servizio="GeoPackage del server, preparato dal DBSN", altezze_lidar=misurate,
                       altre_misure_lidar=altre_lidar,
                       attribuzione_altezze=attr_lidar, scheda_altezze=fonti_lidar[0]["scheda"],
                       licenze_altezze=list(dict.fromkeys(x["licenza"] for x in fonti_lidar)))
    if attr_reg:                                                     # altezze dei DB topografici regionali (30/11/2026)
        u["sagome"].update(testo=("Sagome dal DBSN dell'Istituto Geografico Militare (ODbL 1.0), altezze dal DB topografico "
                                  f"della Regione ({', '.join(lic_reg) or 'CC BY 4.0'}, altezza di gronda) dove c'è, altrove dal "
                                  f"{nomi_lidar} ({lic_lidar}); altrimenti da OpenStreetMap o stimate."),
                           altezze_regionali=regionali, attribuzione_altezze_regionali=list(attr_reg),
                           licenze_altezze_regionali=list(lic_reg))
    if controllo:
        u["_controllo_istat"] = controllo
    stato_lidar = ("in_arrivo" if in_arrivo else "spento" if not C.LIDAR_PST else "fatto" if misurate or altre_lidar
                   else "non_disponibile")
    u["lidar"] = {"stato": stato_lidar,
                  "celle_in_arrivo": in_arrivo, "anni_volo": anni, "misurate": misurate,
                  "attribuzione": attr_lidar, "scheda": fonti_lidar[0]["scheda"], "licenza": lic_lidar,
                  "nome": nomi_lidar, "fonti": fonti_lidar}
    if in_arrivo:
        u["lidar"]["riprova_s"] = 45 + 40 * min(in_arrivo, 6)
    u.update({"licenza": f"{DB.LICENZA_DBSN} (sagome); {lic_lidar} (altezze LiDAR); ODbL 1.0 (altezze OSM)",
              "attribuzione": f"{DB.ATTRIBUZIONE_DBSN}; altezze: {attr_lidar}; altre altezze © OpenStreetMap contributors (ODbL 1.0)",
              "scheda": DB.SCHEDA_DBSN, "fonte": f"DBSN dell'Istituto Geografico Militare, {nomi_lidar} e OpenStreetMap (API Overpass)",
              "nota": NOTA_DBSN, "data": d.get("data"), "data_osm": d.get("data")})
    if attr_reg:
        u.update({"licenza": f"{DB.LICENZA_DBSN} (sagome); {'; '.join(lic_reg) or 'CC BY 4.0'} (altezze regionali); "
                             f"{lic_lidar} (altezze LiDAR); ODbL 1.0 (altezze OSM)",
                  "attribuzione": f"{DB.ATTRIBUZIONE_DBSN}; altezze: {'; '.join(attr_reg)}; {attr_lidar}; "
                                  "altre altezze © OpenStreetMap contributors (ODbL 1.0)",
                  "fonte": f"DBSN dell'Istituto Geografico Militare, DB topografico regionale, {nomi_lidar} e "
                           "OpenStreetMap (API Overpass)", "nota": NOTA_DBSN_REGIONALI})
    if mase:                                             # (31/12/2026) altezze del 2003: anno e avviso sempre in vista
        u["sagome"].update(testo=f"{u['sagome']['testo']} {TESTO_MASE}", altezze_mase_2003=mase, attribuzione_altezze_mase=attr_mase)
        u.update(attribuzione=f"{u['attribuzione']}; altezze del 2003: {attr_mase}", nota=f"{u['nota']} {TESTO_MASE}",
                 fonte=f"{u['fonte']}, Edificato dei capoluoghi del MASE (2003)", licenza=f"{u['licenza']}; CC BY 4.0 (altezze MASE 2003)")
    u = con_quote(u)
    for f in u["features"]:                              # quota LiDAR o DBSN prima di quella del server
        e = per_id.get(f["properties"].get("id"))
        if e is not None:
            q = DB.proprieta_altezza(e)
            if "quota_terreno" in q:
                f["properties"]["quota_terreno"] = q["quota_terreno"]
                f["properties"]["fonte_quota"] = q["fonte_quota"]
    return u


# ---------------------------------------------------------------------------- altezze GHSL al posto dei 9 m (tappa 4)
_ghsl: dict = {"mtime": None, "cam": None}
_ghsl_turno = threading.Lock()                           # rasterio: un dataset non si legge da più fili insieme


def _campionatore_ghsl():
    """Raster GHSL del server aperto una volta (riaperto se il file cambia); None se manca."""
    try:
        mt = C.GHSL_FILE.stat().st_mtime
    except OSError:
        return None
    if _ghsl["mtime"] != mt:
        if _ghsl["cam"] is not None:
            _ghsl["cam"].close()
        _ghsl.update(mtime=mt, cam=GH.Campionatore(C.GHSL_FILE))
    return _ghsl["cam"]


def con_altezze_ghsl(d: dict) -> dict:
    """Corpi ancora a 9 m fissi → altezza GHSL (valore del GeoPackage DBSN o raster del server), dopo tutti i vicini.
    Toglie sempre la chiave interna `_h_ghsl`."""
    fs = d.get("features") or []
    if not C.GHSL or GH is None:
        for f in fs:
            (f.get("properties") or {}).pop("_h_ghsl", None)
        return d
    with _ghsl_turno:
        try:
            cam = _campionatore_ghsl()
        except Exception as e:   # noqa: BLE001 - raster illeggibile: valgono solo i valori del GeoPackage
            log.warning("GHSL: raster non aperto (%s)", e)
            cam = None
        try:
            n = GH.altezze_da_ghsl(fs, cam)
        except Exception as e:   # noqa: BLE001 - restano i 9 m
            log.warning("GHSL: altezze non calcolate (%s)", e)
            for f in fs:
                (f.get("properties") or {}).pop("_h_ghsl", None)
            n = 0
    if n:
        OC.conta_altezze(d)
        d["ghsl"] = {"corpi": n, "nota": GH.NOTA, "versione": GH.VERSIONE, "anno": GH.ANNO, "licenza": GH.LICENZA,
                     "attribuzione": GH.ATTRIBUZIONE, "scheda": GH.SCHEDA}
        if d.get("attribuzione"):
            d["attribuzione"] = f"{d['attribuzione']}; altezze stimate di quartiere: {GH.ATTRIBUZIONE}"
        if d.get("licenza") and GH.LICENZA not in str(d["licenza"]):
            d["licenza"] = f"{d['licenza']}; {GH.LICENZA} (altezze GHSL)"
        if d.get("nota"):
            d["nota"] = f"{d['nota']} Dove non c'è altro, altezza GHSL: {GH.NOTA}."
    return d


# --------------------------------------------- OSM in sottofondo nelle province DBSN (01/12/2026, prove di Paolo)
# Nelle province DBSN preparate OSM serve solo per le altezze di riserva (osm_height, osm_piani): la rotta risponde subito
# con le sagome DBSN e chiede Overpass in un filo a parte (stesso turno, stessa pausa di un secondo, stesso tetto orario,
# stessa copia su disco), così la richiesta dopo trova la copia e le altezze OSM entrano.
OSM_RIPROVA_S = 12                      # la pagina richiede la cella dopo questi secondi
OSM_RIPROVA_PIENA_S = 60                # coda piena: la pagina riprova più tardi (e la cella entra in coda allora)
OSM_CODA_MAX = 20                       # celle al massimo in attesa di Overpass in sottofondo (non intasare Overpass)
OSM_PAUSA_ERRORE_S = 300                # dopo un errore di Overpass la cella non si richiede in sottofondo per 5 minuti
_osm_coda: list[tuple[float, float, str]] = []
_osm_in_coda: set[str] = set()          # celle in coda o in lavorazione
_osm_errori: dict[str, float] = {}
_osm_cv = threading.Condition()
_osm_lavoratore = [None]


def _risposta_vuota(lo: float, la: float) -> dict:
    """Risposta OSM senza edifici (per costruire subito la risposta DBSN mentre Overpass lavora)."""
    return {"type": "FeatureCollection", "features": [], "corpi": 0, "licenza": "ODbL 1.0", "centro": [lo, la],
            "raggio": OC.RAGGIO_VOLO, "cella": CELLA, "scheda": SCHEDA, "nota": NOTA, "fonte": "OpenStreetMap, tramite l'API Overpass",
            "data": None}


def scarica_cella(lo: float, la: float, nome: str, attesa_turno: float | None = None) -> dict:
    """Una chiamata a Overpass per la cella, con il turno unico, la pausa di un secondo e il tetto orario del sito; scrive
    la copia su disco. HTTPException se il turno non arriva, il tetto è pieno o Overpass sbaglia."""
    if not _turno.acquire(timeout=C.EDIFICI_OSM_ATTESA_S if attesa_turno is None else attesa_turno):
        raise HTTPException(503, "OpenStreetMap è molto richiesto in questo momento: riprova tra poco.",
                            headers={"Retry-After": "10"})
    try:
        d = leggi_copia(nome)                           # un'altra richiesta della stessa cella può averla appena scritta
        if d is not None:
            return d
        if not P.tetto_globale("overpass", C.EDIFICI_OSM_TETTO_ORA):
            raise HTTPException(503, "Gli edifici OpenStreetMap hanno esaurito la quota di quest'ora per tutti gli "
                                     "utenti del sito: riprova più tardi.", headers={"Retry-After": "600"})
        attesa = 1.0 - (time.monotonic() - _ultima[0])
        if attesa > 0:
            time.sleep(attesa)
        try:
            d = chiedi(lo, la)
        finally:
            _ultima[0] = time.monotonic()
        d.update({"centro": [lo, la], "raggio": OC.RAGGIO_VOLO, "cella": CELLA, "scheda": SCHEDA, "nota": NOTA,
                  "fonte": "OpenStreetMap, tramite l'API Overpass",
                  "data": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
        scrivi_copia(nome, d)
        return d
    finally:
        _turno.release()


def _osm_sottofondo(lo: float, la: float, nome: str) -> None:
    """Una cella della coda: Overpass con il turno comune (le risposte DBSN non prendono mai il turno)."""
    try:
        scarica_cella(lo, la, nome, attesa_turno=max(C.EDIFICI_OSM_ATTESA_S, 2 * C.EDIFICI_OSM_TIMEOUT_S + 5))
    except HTTPException as e:
        log.warning("Edifici OSM in sottofondo, cella %s: %s", nome, e.detail)
        _osm_errori[nome] = time.monotonic()
    except Exception as e:   # noqa: BLE001 - il filo non deve morire in silenzio
        log.warning("Edifici OSM in sottofondo, cella %s: %s", nome, e)
        _osm_errori[nome] = time.monotonic()


def _lavora_osm() -> None:
    """Filo unico della coda OSM: una cella alla volta, nell'ordine di arrivo."""
    while True:
        with _osm_cv:
            while not _osm_coda:
                _osm_cv.wait()
            lo, la, nome = _osm_coda.pop(0)
        try:
            _osm_sottofondo(lo, la, nome)
        finally:
            with _osm_cv:
                _osm_in_coda.discard(nome)


def avvia_osm(lo: float, la: float, nome: str) -> str:
    """Mette la cella nella coda OSM in sottofondo (una volta sola, al più OSM_CODA_MAX celle): «in_arrivo»; «rimandato» se
    la coda è piena; «non_disponibile» se l'ultima prova è fallita da meno di OSM_PAUSA_ERRORE_S secondi."""
    with _osm_cv:
        if nome in _osm_in_coda:
            return "in_arrivo"
        t0 = _osm_errori.get(nome)
        if t0 is not None and time.monotonic() - t0 < OSM_PAUSA_ERRORE_S:
            return "non_disponibile"
        if len(_osm_coda) >= OSM_CODA_MAX:
            return "rimandato"
        _osm_errori.pop(nome, None)
        _osm_coda.append((lo, la, nome)); _osm_in_coda.add(nome)
        if _osm_lavoratore[0] is None or not _osm_lavoratore[0].is_alive():
            _osm_lavoratore[0] = threading.Thread(target=_lavora_osm, name="osm-sottofondo", daemon=True)
            _osm_lavoratore[0].start()
        _osm_cv.notify()
    return "in_arrivo"


def con_piani(d: dict) -> dict:
    """(10/12/2026) Piani di ogni corpo, dopo tutte le altezze: `piani` diventa {n, interpiano, piano_terra, fonte, motivo}
    (edifici3d/piani.py: utente → OSM building:levels → stima dalla gronda; nelle sagome DBSN con `dbsn-piani` l'interpiano
    adattato alla sezione ISTAT 2011 solo con `[calibrazione] attiva`; spenta, `piani_istat` è un controllo). Toglie sempre la chiave interna `_interpiano_istat`. La pagina, senza questo
    oggetto (archivi dei comuni), calcola lo stesso con `pianiCorpo` di edifici_calcoli.js."""
    fs = d.get("features") or []
    istat = 0
    for f in fs:
        p = f.get("properties")
        if p is None:
            continue
        ips = p.pop("_interpiano_istat", None)
        if PI is None or isinstance(p.get("piani"), dict):
            continue
        try:
            e = PI.piani_corpo(p, interpiano_sezione=ips)
        except Exception as x:   # noqa: BLE001 - un corpo strano non ferma la risposta: la pagina stima da sé
            log.warning("piani del corpo %s: %s", p.get("id"), x)
            continue
        p["piani"] = {"n": e["piani"], "interpiano": e["interpiano"], "piano_terra": e["piano_terra"], "fonte": e["fonte"],
                      "motivo": e["motivo"]}
        if e["fonte"] and "ISTAT" in e["fonte"]:
            istat += 1
    controllo = d.pop("_controllo_istat", None)
    if controllo and PI is not None and not PI.calibrazione_attiva():       # (31/12/2026) confronto mostrato, non correzione
        k = PI.regole()["calibrazione"]
        d["piani_istat"] = {"ruolo": "controllo", "province": ", ".join(x["sigla"] for x in controllo),
                            "sezioni_controllate": sum(x["controllate"] for x in controllo),
                            "sezioni_vicine": sum(x["vicine"] for x in controllo),
                            "attribuzione": k["attribuzione"], "licenza": "CC BY 4.0",
                            "nota": "confronto dei piani stimati con la distribuzione ISTAT 2011 (E17–E20): non cambia la stima"}
    if istat and PI is not None:
        k = PI.regole()["calibrazione"]
        d["piani_istat"] = {"corpi": istat, "attribuzione": k["attribuzione"], "licenza": "CC BY 4.0",
                            "nota": f"{k['fonte']} 2011 (distribuzione dei piani degli edifici residenziali, E17–E20)"}
        if d.get("attribuzione") and "ISTAT" not in d["attribuzione"]:
            d["attribuzione"] = f"{d['attribuzione']}; piani: {k['attribuzione']}"
    return d


def _rispondi(risposta: dict) -> JSONResponse:
    risposta = con_altezze_ghsl(risposta)                # tappa 4: GHSL dopo i vicini, prima dei 9 m
    risposta = con_piani(risposta)                       # (10/12/2026) piani dopo tutte le altezze
    if "quote_dtm" not in risposta:
        risposta = con_quote(risposta)                  # 09/11/2026 b: anche gli edifici OSM alla quota del terreno
    s = risposta.get("sagome") or {}
    lic = "; ".join(dict.fromkeys([s["licenza"]] + list(s.get("licenze_altezze_regionali") or [])
                                  + (list(s.get("licenze_altezze") or [DB.LICENZA_PST])
                                     if s.get("altezze_lidar") or s.get("altre_misure_lidar") else [])
                                  + ["ODbL 1.0"])) \
        if s.get("licenza") else "ODbL 1.0"
    if risposta.get("ghsl") and GH is not None and GH.LICENZA not in lic:
        lic = f"{lic}; {GH.LICENZA}"
    in_arrivo = ((risposta.get("lidar") or {}).get("stato") == "in_arrivo"
                 or (risposta.get("osm") or {}).get("stato") == "in_arrivo")
    # (10/12/2026 sera) con le sagome DBSN 5 minuti, non un'ora: una zona riaperta deve arrivare al server, che la rimette
    # in coda se nel registro c'è una fonte nuova (IRIDE: Padova restava sulla copia del browser)
    cache = "no-store" if in_arrivo else ("private, max-age=300" if s.get("licenza") else "private, max-age=3600")
    return JSONResponse(risposta, headers={"Cache-Control": cache, "X-Licenza": intestazione_latin1(lic)})


def intestazione_latin1(testo: str) -> str:
    """(10/12/2026 sera) Le intestazioni HTTP accettano solo latin-1: la licenza IRIDE («Licenza d'uso IRIDE dell'ASI –
    prodotto derivato») col trattino lungo faceva rispondere 500 a ogni zona con altezze IRIDE. Trattini e virgolette
    tipografiche diventano ASCII, il resto fuori da latin-1 diventa «?». Il testo completo resta nel JSON."""
    t = (testo or "").translate({0x2013: "-", 0x2014: "-", 0x2019: "'", 0x2018: "'", 0x201C: '"', 0x201D: '"', 0x2026: "..."})
    return t.encode("latin-1", "replace").decode("latin-1")


@router.get("/osm")
def edifici_osm(request: Request, lon: float = Query(...), lat: float = Query(...)):
    if not C.EDIFICI_OSM:
        raise HTTPException(404, "Il ripiego OpenStreetMap degli edifici è spento su questo server.")
    if OC is None:
        raise HTTPException(503, "Il lettore degli edifici OpenStreetMap non è installato su questo server.")
    if not (ITALIA[0] <= lon <= ITALIA[2] and ITALIA[1] <= lat <= ITALIA[3]):
        raise HTTPException(400, "Punto fuori dall'Italia.")
    P.richiedi_sessione(request)
    lo, la, nome = cella(lon, lat)
    d = leggi_copia(nome)
    # (09/11/2026) la copia non consuma il limite di Overpass: conta solo nel tetto alto «edifici_osm_copia»
    P.limita(request, "edifici_osm_copia" if d is not None and regionali_in_copia(lo, la, nome) else "edifici_osm")
    if d is None and C.EDIFICI_DBSN and DB is not None:
        # (01/12/2026) provincia DBSN: sagome subito, OSM (solo altezze di riserva) in sottofondo. con_sagome_dbsn guarda i
        # riquadri delle province preparate attorno alla cella (400 m): fuori risponde subito senza sagome e si va avanti
        prova = con_sagome_dbsn(con_altezze_vicine(_risposta_vuota(lo, la)))
        if prova.get("sagome"):
            stato_osm = avvia_osm(lo, la, nome)
            d = leggi_copia(nome)                       # Overpass già arrivato (o filo eseguito subito nelle prove)
            if d is None:
                attesa = stato_osm != "non_disponibile"   # «rimandato» (coda piena): per la pagina è in arrivo, più tardi
                prova["osm"] = {"stato": "in_arrivo" if attesa else stato_osm,
                                **({"riprova_s": OSM_RIPROVA_S if stato_osm == "in_arrivo" else OSM_RIPROVA_PIENA_S} if attesa else {}),
                                **({"coda_piena": True} if stato_osm == "rimandato" else {}),
                                "nota": ("Le altezze di riserva da OpenStreetMap (height, piani) per questa zona sono in arrivo: "
                                         "intanto altezze misurate o stimate." if attesa else
                                         "OpenStreetMap (API Overpass) non ha risposto: altezze misurate o stimate, senza quelle OSM.")}
                return _rispondi(prova)
    if d is None:
        d = scarica_cella(lo, la, nome)
    base = con_altezze_vicine(d)
    risposta = con_sagome_dbsn(base)                    # D1 (30/11/2026, tappa 1): il DBSN prima delle sagome regionali
    if not risposta.get("sagome"):
        risposta = con_sagome_regionali(base, nome)     # al volo solo dove la provincia DBSN manca o non si legge
    return _rispondi(risposta)
