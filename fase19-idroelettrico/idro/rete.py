"""Rete di drenaggio della regione: archivio `rete_<regione>.sqlite` (contratto § 2.1, agente B, 18/12/2026).

Per ogni bacino HydroBASINS (livello 8) che tocca la regione, uno alla volta:

1. lettura del DTM sul riquadro del bacino più un margine (HR-DTM-5m del CNR-IRPI dal COG remoto con `/vsicurl/`, o un
   file locale); se la finestra è troppo grande per la memoria il passo raddoppia (5 → 10 → 20 m);
2. riempimento delle depressioni e direzioni D8 (`d8.py`, in C), con le zone piatte che scolano verso l'uscita;
3. apporto dei bacini a monte (`NEXT_DOWN` di HydroBASINS): l'area a monte di ogni bacino che scarica in questo
   (`UP_AREA`, o la somma delle `SUB_AREA` risalendo i `NEXT_DOWN`) entra nel pixel dove il suo corso d'acqua attraversa il
   confine; l'accumulo conta solo le celle del bacino più questi apporti, così nessuna area si conta due volte;
4. tratti dove l'area drenata è almeno `area_min_km2`, spezzati alle confluenze e ai punti d'ingresso;
5. profilo di ogni tratto reso **monotono** (minimo progressivo da monte: ponti, rilevati e rumore non fanno mai risalire
   la quota verso valle), nodi ogni `passo_nodi_m` con quota e area, **gradini netti** (≥ `gradino_min_m` oltre la
   pendenza di fondo in ≤ `gradino_max_lunghezza_m`) nella tabella `gradini`.

Ogni bacino finito si scrive subito nell'archivio di lavoro (`<lavoro>/rete_<regione>.lavoro.sqlite`), con la sua riga in
`bacini`: se il comando si ferma, rilanciato riparte dal primo bacino non fatto. Alla fine: collegamento dei tratti fra
bacini (l'uscita di un tratto si aggancia all'inizio del tratto a valle), ordine di Strahler, nomi e corpi idrici dal
reticolo regionale (facoltativo), indici R-tree, tabella `info`, copia con file temporaneo e `os.replace`.

Solo l'host costruisce l'archivio (rasterio, pyogrio, scipy); l'api lo legge con `salti.py` (sqlite3, numpy, shapely).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import math
import os
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from pyproj import CRS, Transformer
from shapely import wkb as swkb
from shapely.geometry import LineString, Point

from . import DATI, LAVORO, sezione
from . import d8

log = logging.getLogger(__name__)

VERSIONE_FORMATO = "1"
DTM_URL = os.environ.get("TERRENO_NAZIONALE_URL") or \
    "https://zenodo.org/records/24009736/files/HRDM5m_20261030_cog.tif?download=1"
FONTE_DTM = {
    "nome": "HR-DTM-5m del CNR-IRPI", "licenza": "CC BY 4.0",
    "attribuzione": ("HR-DTM-5m – M. Panza, M. Muto, I. Marchesini, M. Rossi, M. Alvioli, G. Iovine – CNR-IRPI (GEO-CNR), "
                     "versione 1.3, CC BY 4.0, https://doi.org/10.5281/zenodo.24009736"),
    "url": "https://zenodo.org/records/24009736"}
FONTE_BACINI = {
    "nome": "HydroBASINS livello 8 (Europa, v1c)", "licenza": "HydroSHEDS License Agreement (uso libero con attribuzione)",
    "attribuzione": ("Lehner, B., Grill G. (2013): Global river hydrography and network routing: baseline data and new "
                     "approaches to study the world's large river systems. Hydrological Processes, 27(15): 2171–2186. "
                     "Dati: HydroSHEDS, www.hydrosheds.org"),
    "url": "https://www.hydrosheds.org/products/hydrobasins"}
FONTE_RETICOLO_ER = {
    "nome": "Reticolo idrografico regionale come da D.Lgs. 152/99 – Regione Emilia-Romagna", "licenza": "CC BY 4.0",
    "attribuzione": "Regione Emilia-Romagna – Reticolo idrografico regionale (CC BY 4.0)",
    "url": ("https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/a5cf356f-0f3c-43f4-974a-5dd1c164c190/"
            "resource/1f511c17-bcfc-47bd-a118-12971257094b/download/idrografia.zip")}
FONTE_CORPI_IDRICI_ER = {
    "nome": "Corpi idrici superficiali individuati sulle aste fluviali – PdG 2021 – Regione Emilia-Romagna",
    "licenza": "CC BY 4.0", "attribuzione": "Regione Emilia-Romagna – Corpi idrici fluviali PdG 2021 (CC BY 4.0)",
    "url": "https://mappegis.regione.emilia-romagna.it/moka/ckan/PdG_Acque/PdG_2021/CI_fluviali_sintesi.gdb.zip"}
# riquadri (O, S, E, N) delle regioni note, usati se non si passa un confine
RIQUADRI = {"emilia-romagna": (9.19, 43.73, 12.76, 45.14)}
NOMI_REGIONI = {"emilia-romagna": "Emilia-Romagna"}
CAMPI_NOME = ("ETICHETTA", "NOME", "Asta_fluviale", "nome", "name", "NAME", "DENOMINAZ")
CAMPI_CORPO = ("thematicId", "COD_CI", "codice", "CODICE")

_A_3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
_DA_3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)

SCHEMA = """
CREATE TABLE IF NOT EXISTS info (chiave TEXT PRIMARY KEY, valore TEXT);
CREATE TABLE IF NOT EXISTS nodi (id INTEGER PRIMARY KEY, lon REAL, lat REAL, quota_m REAL, area_km2 REAL, tratto INTEGER,
                                 progressiva_m REAL);
CREATE TABLE IF NOT EXISTS tratti (id INTEGER PRIMARY KEY, wkb BLOB, valle INTEGER, ordine INTEGER, nome TEXT,
                                   corpo_idrico TEXT, bacino TEXT, area_monte_km2 REAL, area_valle_km2 REAL,
                                   lunghezza_m REAL, quota_monte_m REAL, quota_valle_m REAL, fonte_tracciato TEXT);
-- aggiunta dell'agente B al § 2.1 (18/12/2026): gradini netti del profilo (possibili salti esistenti, tipo A)
CREATE TABLE IF NOT EXISTS gradini (id INTEGER PRIMARY KEY, tratto INTEGER, lon REAL, lat REAL, progressiva_m REAL,
                                    salto_m REAL, eccesso_m REAL, lunghezza_m REAL, quota_monte_m REAL,
                                    quota_valle_m REAL);
-- bacini già elaborati (ripresa del comando) e passo del DTM usato per ognuno
CREATE TABLE IF NOT EXISTS bacini (hybas_id TEXT PRIMARY KEY, next_down TEXT, area_km2 REAL, apporto_km2 REAL,
                                   n_tratti INTEGER, risoluzione_m REAL, secondi REAL, data TEXT);
CREATE INDEX IF NOT EXISTS nodi_tratto ON nodi (tratto, progressiva_m);
CREATE INDEX IF NOT EXISTS gradini_tratto ON gradini (tratto);
"""


# ------------------------------------------------------------------------------------------------------ parametri
def parametri(**sovrascritti) -> dict:
    """Parametri della sezione [rete] di regole.toml, più quelli dei gradini da [salti], con i valori passati."""
    p = {"area_min_km2": 2.0, "passo_nodi_m": 100.0, "risoluzione_m": 5.0, "celle_max": 60_000_000, "margine_m": 1000.0,
         "raggio_ingresso_m": 300.0, "raggio_snap_m": 150.0, "quota_snap": 0.6, "raggio_collegamento_m": 150.0,
         "semplifica_m": 2.5, "gradino_min_m": 1.0, "gradino_max_lunghezza_m": 50.0, "gradino_finestra_fondo_m": 500.0}
    p.update(sezione("rete"))
    s = sezione("salti")
    for k in ("gradino_min_m", "gradino_max_lunghezza_m", "gradino_finestra_fondo_m"):
        if k in s:
            p[k] = s[k]
    p.update({k: v for k, v in sovrascritti.items() if v is not None})
    return p


# --------------------------------------------------------------------------------------------------- HydroBASINS
def leggi_bacini(file: Path, riquadro=None, confine=None) -> tuple[dict, list[dict]]:
    """(tutti, scelti). `tutti`: {hybas_id: {next_down, sub_area, up_area}} di tutto il file (senza geometrie);
    `scelti`: bacini che toccano il riquadro (O, S, E, N) o il confine (shapely EPSG:4326), con la geometria."""
    from pyogrio import raw
    meta, _fid, _g, campi = raw.read(str(file), read_geometry=False)
    nomi = list(meta["fields"])
    col = {n: campi[i] for i, n in enumerate(nomi)}
    tutti = {}
    for k in range(len(col["HYBAS_ID"])):
        hid = str(int(col["HYBAS_ID"][k]))
        tutti[hid] = {"next_down": str(int(col["NEXT_DOWN"][k])),
                      "sub_area": float(col["SUB_AREA"][k]) if "SUB_AREA" in col else 0.0,
                      "up_area": float(col["UP_AREA"][k]) if "UP_AREA" in col else 0.0}
    bbox = tuple(confine.bounds) if confine is not None else tuple(riquadro) if riquadro else None
    meta, _fid, geoms, campi = raw.read(str(file), bbox=bbox)
    nomi = list(meta["fields"])
    ids = campi[nomi.index("HYBAS_ID")]
    crs = meta.get("crs") or "EPSG:4326"
    t = None if CRS.from_user_input(crs).to_epsg() == 4326 else Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    scelti = []
    for hid, w in zip(ids, geoms):
        g = shapely.from_wkb(w)
        if t is not None:
            g = shapely.transform(g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))
        if not g.is_valid:
            g = shapely.make_valid(g)
        if confine is not None and not g.intersects(confine):
            continue
        scelti.append({"id": str(int(hid)), "geom": g, **tutti[str(int(hid))]})
    # prima i bacini più a monte (gli apporti non dipendono dall'ordine, ma così l'avanzamento si legge meglio)
    scelti.sort(key=lambda b: (b["up_area"] or b["sub_area"], b["id"]))
    return tutti, scelti


def aree_a_monte(tutti: dict) -> dict:
    """Area totale a monte (km²) di ogni bacino: UP_AREA, oppure somma delle SUB_AREA risalendo i NEXT_DOWN."""
    figli = defaultdict(list)
    for k, v in tutti.items():
        figli[v["next_down"]].append(k)
    out: dict = {}

    def somma(k):
        pila, ordine = [k], []
        while pila:
            x = pila.pop()
            ordine.append(x)
            pila.extend(f for f in figli.get(x, []) if f not in out)
        for x in reversed(ordine):
            if x not in out:
                out[x] = tutti[x]["sub_area"] + sum(out.get(f, 0.0) for f in figli.get(x, []))
        return out[k]

    for k, v in tutti.items():
        if v.get("up_area", 0) > 0:
            out.setdefault(k, v["up_area"])
    for k in tutti:
        if k not in out:
            somma(k)
    return out


def apporti(bacino_id: str, tutti: dict, aree: dict) -> list[tuple[str, float]]:
    """Bacini che scaricano direttamente in `bacino_id`, con la loro area totale a monte."""
    return [(k, aree[k]) for k, v in tutti.items() if v["next_down"] == bacino_id]


# --------------------------------------------------------------------------------------------------------- DTM
def opzioni_gdal() -> dict:
    """Opzioni di GDAL per /vsicurl/ come la fase 4 (`servizio.terreno.opzioni_gdal`)."""
    return {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
            "GDAL_HTTP_MULTIRANGE": "YES", "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES", "GDAL_HTTP_MAX_RETRY": "5",
            "GDAL_HTTP_RETRY_DELAY": "3", "GDAL_HTTP_TIMEOUT": "60", "CPL_VSIL_CURL_CACHE_SIZE": str(256 * 1024 * 1024),
            "GDAL_HTTP_USERAGENT": "EuGEnio (https://eugenio.statocritico.it)", "GDAL_CACHEMAX": "512"}


def percorso_dtm(dtm: str | Path | None) -> str:
    s = str(dtm or DTM_URL)
    return "/vsicurl/" + s if s.startswith(("http://", "https://")) else s


class LettoreDTM:
    """DTM aperto una volta (locale o remoto) e letto a finestre."""

    def __init__(self, dtm: str | Path | None = None):
        import rasterio
        self.percorso = percorso_dtm(dtm)
        if self.percorso.startswith("/vsicurl/"):
            for k, v in opzioni_gdal().items():
                os.environ.setdefault(k, v)
        self.ds = rasterio.open(self.percorso)
        self.crs = self.ds.crs
        self.passo_nativo = abs(self.ds.transform.a)
        self.a_crs = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        self.da_crs = Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True)
        self.a_3035 = Transformer.from_crs(self.crs, "EPSG:3035", always_xy=True)

    def chiudi(self):
        self.ds.close()

    def in_crs(self, g):
        return shapely.transform(g, lambda c: np.column_stack(self.a_crs.transform(c[:, 0], c[:, 1])))

    def finestra(self, limiti, passo: float):
        """(z float32 con NaN, trasformazione) sul riquadro (minx, miny, maxx, maxy) nel sistema del DTM, al passo dato."""
        from rasterio.enums import Resampling
        from rasterio.transform import from_origin
        from rasterio.windows import from_bounds
        x0, y0, x1, y1 = limiti
        passo = max(passo, self.passo_nativo)
        # allinea alla griglia del passo scelto
        x0, y0 = math.floor(x0 / passo) * passo, math.floor(y0 / passo) * passo
        x1, y1 = math.ceil(x1 / passo) * passo, math.ceil(y1 / passo) * passo
        nc, nr = int(round((x1 - x0) / passo)), int(round((y1 - y0) / passo))
        w = from_bounds(x0, y0, x1, y1, transform=self.ds.transform)
        dati = self.ds.read(1, window=w, out_shape=(nr, nc), boundless=True, masked=True,
                            resampling=Resampling.bilinear if passo > self.passo_nativo else Resampling.nearest)
        z = np.ma.filled(dati.astype(np.float32), np.nan)
        z[(z < -500) | (z > 9000)] = np.nan
        return z, from_origin(x0, y1, passo, passo)


# ------------------------------------------------------------------------------------------------ elaborazione
def passo_finestra(limiti, passo: float, celle_max: int) -> float:
    """Passo (m) con cui la finestra sta sotto `celle_max` celle: raddoppia finché serve."""
    x0, y0, x1, y1 = limiti
    while (x1 - x0) * (y1 - y0) / (passo * passo) > celle_max:
        passo *= 2
    return passo


def trova_gradini(s: np.ndarray, z: np.ndarray, minimo: float, lunghezza_max: float, fondo: float) -> list[dict]:
    """Gradini netti di un profilo monotono (s progressive crescenti, z non crescente): caduta in ≤ `lunghezza_max` che
    supera di almeno `minimo` la caduta della pendenza di fondo. La pendenza di fondo è quella media dei due tratti
    accanto (metà di `fondo` metri a monte e metà a valle, senza il gradino): regge anche i profili «a scalini» di un DTM
    più grossolano del passo di campionamento e non scambia per gradino un cambio di pendenza.
    Restituisce [{i, j, salto, eccesso}] senza sovrapposizioni, dal più netto."""
    n = len(s)
    if n < 2:
        return []
    j = np.searchsorted(s, s + lunghezza_max, side="right") - 1
    caduta = z - z[j]
    cand = []
    for i in np.flatnonzero(caduta >= minimo):
        jj = int(j[i])
        if jj <= i:
            continue
        a = int(np.searchsorted(s, s[i] - fondo / 2, side="left"))
        b = int(np.searchsorted(s, s[jj] + fondo / 2, side="right") - 1)
        lun_lati = float((s[i] - s[a]) + (s[b] - s[jj]))
        fondo_p = float((z[a] - z[i]) + (z[jj] - z[b])) / lun_lati if lun_lati > 0 else 0.0
        # gradino più corto possibile: si tolgono agli estremi i passi che non scendono più di 1,5 volte la pendenza di fondo
        fp = max(fondo_p, 0.0)
        ii = int(i)
        while ii + 1 < jj and z[ii] - z[ii + 1] <= 1.5 * fp * (s[ii + 1] - s[ii]) + 0.01:
            ii += 1
        while jj - 1 > ii and z[jj - 1] - z[jj] <= 1.5 * fp * (s[jj] - s[jj - 1]) + 0.01:
            jj -= 1
        lung = float(s[jj] - s[ii])
        ecc = float(z[ii] - z[jj]) - fp * lung
        if ecc >= minimo:
            cand.append((ecc, ii, jj, float(z[ii] - z[jj])))
    cand.sort(key=lambda x: -x[0])
    presi: list = []
    for ecc, i, jj, salto in cand:
        if all(jj <= a or i >= b for _e, a, b, _s in presi):
            presi.append((ecc, i, jj, salto))
    return [{"i": i, "j": jj, "salto": salto, "eccesso": ecc} for ecc, i, jj, salto in sorted(presi, key=lambda x: x[1])]


def _ingresso(d: np.ndarray, acc1: np.ndarray, dentro: np.ndarray, monte: np.ndarray, raggio_px: int) -> int | None:
    """Pixel del bacino dove entra il bacino a monte: cella del bacino che riceve dalla cella del bacino a monte con
    l'accumulo maggiore; se nessuna cella vi scorre, cella del bacino con l'accumulo maggiore entro `raggio_px`."""
    nr, nc = d.shape
    rr, cc = np.nonzero(monte & (d > 0))
    if len(rr):
        k = d[rr, cc].astype(np.int64)
        r2, c2 = rr + d8.DR[k], cc + d8.DC[k]
        ok = (r2 >= 0) & (c2 >= 0) & (r2 < nr) & (c2 < nc)
        rr, cc, r2, c2 = rr[ok], cc[ok], r2[ok], c2[ok]
        ok = dentro[r2, c2]
        if ok.any():
            m = int(np.argmax(np.where(ok, acc1[rr, cc], -1.0)))
            return int(r2[m] * nc + c2[m])
    if raggio_px <= 0 or not monte.any():
        return None
    from scipy import ndimage
    vicino = ndimage.binary_dilation(monte, iterations=raggio_px) & dentro
    if not vicino.any():
        return None
    return int(np.argmax(np.where(vicino, acc1, -1.0)))


def elabora_griglia(z: np.ndarray, trasf, crs, dentro: np.ndarray, monte: list[tuple[np.ndarray, float, str]],
                    par: dict) -> dict:
    """Cuore del calcolo su una griglia (prove con DTM sintetici).

    z: quote float32 (NaN = senza dato); trasf: trasformazione affine della griglia (rasterio/affine, senza rotazione);
    crs: sistema della griglia (metri); dentro: maschera del bacino; monte: [(maschera del bacino a monte, area km², id)].
    Restituisce {"tratti": [...], "gradini": [...], "apporto_km2", "ingressi": {id: (r, c)}, "dir", "acc"} con i tratti in
    ordine da monte a valle: {chiave, coord (lon, lat), nodi [...], valle (chiave o None), area_monte_km2, area_valle_km2,
    lunghezza_m, quota_monte_m, quota_valle_m, fine (lon, lat)}."""
    nr, nc = z.shape
    passo = abs(trasf.a)
    cella_km2 = abs(trasf.a * trasf.e) / 1e6
    riempito, d = d8.riempi_e_direzioni(z)
    valido = d >= 0
    # 1) accumulo di tutte le celle per trovare dove entrano i bacini a monte
    peso = valido.astype(np.float64) * cella_km2
    acc = d8.accumula(d, peso)
    ingressi = {}
    peso = (dentro & valido).astype(np.float64) * cella_km2
    raggio_px = int(round(float(par.get("raggio_ingresso_m", 300.0)) / passo))
    for maschera, area, hid in monte:
        i = _ingresso(d, acc, dentro & valido, maschera & valido, raggio_px)
        if i is None:
            log.warning("bacino a monte %s: punto d'ingresso non trovato (%.1f km² non aggiunti)", hid, area)
            continue
        peso.flat[i] += area
        ingressi[hid] = divmod(i, nc)
    # 2) accumulo del solo bacino più gli apporti
    acc = d8.accumula(d, peso)
    del peso
    amin = float(par["area_min_km2"])
    rete = (acc >= amin) & dentro & valido
    tratti, gradini = _traccia(z, riempito, d, acc, rete, trasf, crs, par, set(r * nc + c for r, c in ingressi.values()))
    return {"tratti": tratti, "gradini": gradini, "ingressi": ingressi, "dir": d, "acc": acc,
            "apporto_km2": sum(a for _m, a, h in monte if h in ingressi)}


def _traccia(z, riempito, d, acc, rete, trasf, crs, par, inizi_forzati: set) -> tuple[list, list]:
    nr, nc = z.shape
    idx = np.flatnonzero(rete.ravel())
    if not len(idx):
        return [], []
    r, c = np.divmod(idx, nc)
    k = d.ravel()[idx].astype(np.int64)
    r2, c2 = r + d8.DR[k], c + d8.DC[k]
    fuori = (k <= 0) | (r2 < 0) | (c2 < 0) | (r2 >= nr) | (c2 >= nc)
    valle_flat = np.where(fuori, -1, r2 * nc + c2)
    pos = np.searchsorted(idx, np.where(valle_flat >= 0, valle_flat, 0))
    pos = np.clip(pos, 0, len(idx) - 1)
    in_rete = (valle_flat >= 0) & (idx[pos] == valle_flat)
    valle_pos = np.where(in_rete, pos, -1)
    n_monte = np.bincount(valle_pos[valle_pos >= 0], minlength=len(idx))
    inizio = n_monte != 1
    if inizi_forzati:
        inizio |= np.isin(idx, np.fromiter(inizi_forzati, dtype=np.int64))
    # percorsi
    chiave_di = {}
    percorsi = []
    for p0 in np.flatnonzero(inizio):
        cam = [int(p0)]
        cur = int(p0)
        while True:
            nx = int(valle_pos[cur])
            if nx < 0 or inizio[nx]:
                break
            cam.append(nx)
            cur = nx
        chiave_di[int(p0)] = len(percorsi)
        percorsi.append(cam)
    a_4326 = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    a_3035 = Transformer.from_crs(crs, "EPSG:3035", always_xy=True)
    passo_n = float(par["passo_nodi_m"])
    semplifica = float(par.get("semplifica_m", 0) or 0)
    # ordine da monte a valle: area all'inizio crescente (l'accumulo cresce sempre verso valle)
    ordine = sorted(range(len(percorsi)), key=lambda t: acc.flat[idx[percorsi[t][0]]])
    fine_quota: dict = {}
    tratti_out = [None] * len(percorsi)
    gradini_out = []
    monte_di = defaultdict(list)
    for t, cam in enumerate(percorsi):
        nx = int(valle_pos[cam[-1]])
        if nx >= 0:
            monte_di[chiave_di[nx]].append(t)
    for t in ordine:
        cam = percorsi[t]
        flat = idx[cam]
        nx_flat = int(valle_flat[cam[-1]])
        if nx_flat >= 0 and d.flat[nx_flat] >= 0:
            flat_tutti = np.append(flat, nx_flat)
        else:
            flat_tutti = flat
        rr, cc = np.divmod(flat_tutti, nc)
        x = trasf.c + (cc + 0.5) * trasf.a
        y = trasf.f + (rr + 0.5) * trasf.e
        X, Y = a_3035.transform(x, y)
        s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(X), np.diff(Y)))])
        q = z.flat[flat_tutti].astype(np.float64)
        q = np.where(np.isnan(q), riempito.flat[flat_tutti], q)
        tetto = min((fine_quota[m] for m in monte_di.get(t, []) if m in fine_quota), default=np.inf)
        q[0] = min(q[0], tetto)
        q = np.minimum.accumulate(q)
        fine_quota[t] = float(q[-1])
        L = float(s[-1])
        lon, lat = a_4326.transform(x, y)
        # nodi ogni passo, da 0 a meno della lunghezza (il nodo alla confluenza è il primo del tratto a valle)
        sn = np.arange(0.0, L, passo_n) if L > 0 else np.array([0.0])
        ip = np.clip(np.searchsorted(s, sn, side="right") - 1, 0, len(flat) - 1)
        nodi = [{"lon": float(np.interp(v, s, lon)), "lat": float(np.interp(v, s, lat)), "quota_m": float(np.interp(v, s, q)),
                 "area_km2": float(acc.flat[flat[i]]), "progressiva_m": float(v)} for v, i in zip(sn, ip)]
        linea = LineString(np.column_stack([x, y]) if len(x) > 1 else [(x[0], y[0]), (x[0], y[0])])
        if semplifica > 0 and len(x) > 2:
            linea = linea.simplify(semplifica, preserve_topology=False)
        linea = shapely.transform(linea, lambda co: np.column_stack(a_4326.transform(co[:, 0], co[:, 1])))
        nx = int(valle_pos[cam[-1]])
        tratti_out[t] = {"chiave": t, "geom": linea, "nodi": nodi, "valle": chiave_di[nx] if nx >= 0 else None,
                         "area_monte_km2": float(acc.flat[flat[0]]), "area_valle_km2": float(acc.flat[flat[-1]]),
                         "lunghezza_m": L, "quota_monte_m": float(q[0]), "quota_valle_m": float(q[-1]),
                         "fine": (float(lon[-1]), float(lat[-1]))}
        for g in trova_gradini(s, q, float(par["gradino_min_m"]), float(par["gradino_max_lunghezza_m"]),
                               float(par["gradino_finestra_fondo_m"])):
            i, j = g["i"], g["j"]
            sm = (s[i] + s[j]) / 2
            gradini_out.append({"tratto": t, "lon": float(np.interp(sm, s, lon)), "lat": float(np.interp(sm, s, lat)),
                                "progressiva_m": float(sm), "salto_m": round(g["salto"], 2),
                                "eccesso_m": round(g["eccesso"], 2), "lunghezza_m": round(float(s[j] - s[i]), 1),
                                "quota_monte_m": float(q[i]), "quota_valle_m": float(q[j])})
    return [tratti_out[t] for t in ordine], gradini_out


def maschera_di(g, trasf, forma) -> np.ndarray:
    """Maschera booleana di una geometria (nel sistema della griglia)."""
    from rasterio import features
    if g is None or g.is_empty:
        return np.zeros(forma, dtype=bool)
    return features.rasterize([(g, 1)], out_shape=forma, transform=trasf, fill=0, dtype="uint8",
                              all_touched=False).astype(bool)


def elabora_bacino(bacino: dict, monte: list[tuple[dict, float]], dtm: LettoreDTM, par: dict) -> dict:
    """Un bacino: finestra del DTM, maschere del bacino e dei bacini a monte, `elabora_griglia`."""
    g = dtm.in_crs(bacino["geom"])
    m = float(par["margine_m"])
    x0, y0, x1, y1 = g.bounds
    limiti = (x0 - m, y0 - m, x1 + m, y1 + m)
    passo = passo_finestra(limiti, max(float(par["risoluzione_m"]), dtm.passo_nativo), int(par["celle_max"]))
    z, trasf = dtm.finestra(limiti, passo)
    dentro = maschera_di(g, trasf, z.shape)
    finestra = shapely.box(*limiti)
    maschere = []
    for b, area in monte:
        gb = dtm.in_crs(b["geom"]) if b.get("geom") is not None else None
        if gb is None or not gb.intersects(finestra):
            maschere.append((np.zeros(z.shape, dtype=bool), area, b["id"]))
        else:
            maschere.append((maschera_di(gb, trasf, z.shape) & ~dentro, area, b["id"]))
    r = elabora_griglia(z, trasf, dtm.crs, dentro, maschere, par)
    r["risoluzione_m"] = passo
    r["celle"] = int(z.size)
    return r


# ---------------------------------------------------------------------------------------------- archivio di lavoro
def _apri_lavoro(f: Path) -> sqlite3.Connection:
    f.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f)
    db.executescript(SCHEMA)
    return db


def togli_bacini(db: sqlite3.Connection, ids) -> int:
    """Toglie dall'archivio di lavoro i bacini `ids` con i loro tratti, nodi e gradini (si rifanno alla corsa dopo)."""
    ids = [str(i) for i in ids]
    with db:
        for hid in ids:
            db.execute("DELETE FROM gradini WHERE tratto IN (SELECT id FROM tratti WHERE bacino = ?)", (hid,))
            db.execute("DELETE FROM nodi WHERE tratto IN (SELECT id FROM tratti WHERE bacino = ?)", (hid,))
            db.execute("DELETE FROM tratti WHERE bacino = ?", (hid,))
            db.execute("DELETE FROM bacini WHERE hybas_id = ?", (hid,))
    return len(ids)


def scrivi_bacino(db: sqlite3.Connection, bacino: dict, r: dict, secondi: float) -> int:
    """Tratti, nodi e gradini di un bacino in una sola transazione con la riga in `bacini`."""
    with db:
        base = (db.execute("SELECT COALESCE(MAX(id), 0) FROM tratti").fetchone()[0])
        id_di = {t["chiave"]: base + 1 + i for i, t in enumerate(r["tratti"])}
        for t in r["tratti"]:
            tid = id_di[t["chiave"]]
            db.execute("INSERT INTO tratti (id, wkb, valle, ordine, nome, corpo_idrico, bacino, area_monte_km2, "
                       "area_valle_km2, lunghezza_m, quota_monte_m, quota_valle_m, fonte_tracciato) "
                       "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (tid, swkb.dumps(t["geom"]), id_di.get(t["valle"]) if t["valle"] is not None else None, None, None,
                        None, bacino["id"], round(t["area_monte_km2"], 4), round(t["area_valle_km2"], 4),
                        round(t["lunghezza_m"], 1), round(t["quota_monte_m"], 2), round(t["quota_valle_m"], 2), "dtm"))
            db.executemany("INSERT INTO nodi (lon, lat, quota_m, area_km2, tratto, progressiva_m) VALUES (?,?,?,?,?,?)",
                           [(round(n["lon"], 7), round(n["lat"], 7), round(n["quota_m"], 2), round(n["area_km2"], 4), tid,
                             round(n["progressiva_m"], 1)) for n in t["nodi"]])
        db.executemany("INSERT INTO gradini (tratto, lon, lat, progressiva_m, salto_m, eccesso_m, lunghezza_m, "
                       "quota_monte_m, quota_valle_m) VALUES (?,?,?,?,?,?,?,?,?)",
                       [(id_di[g["tratto"]], round(g["lon"], 7), round(g["lat"], 7), round(g["progressiva_m"], 1),
                         g["salto_m"], g["eccesso_m"], g["lunghezza_m"], round(g["quota_monte_m"], 2),
                         round(g["quota_valle_m"], 2)) for g in r["gradini"]])
        db.execute("INSERT OR REPLACE INTO bacini VALUES (?,?,?,?,?,?,?,?)",
                   (bacino["id"], bacino.get("next_down"), round(float(bacino.get("sub_area") or 0), 1),
                    round(float(r.get("apporto_km2") or 0), 1), len(r["tratti"]), r.get("risoluzione_m"), round(secondi, 1),
                    dt.datetime.now().isoformat(timespec="seconds")))
    return len(r["tratti"])


# --------------------------------------------------------------------------------------------------- rifinitura
def collega_bacini(db: sqlite3.Connection, raggio_m: float) -> int:
    """Tratti senza valle: il loro ultimo punto si aggancia all'inizio più vicino (entro `raggio_m`) di un altro tratto
    con area all'inizio non minore del 90 % della loro area alla fine. Restituisce i collegamenti fatti."""
    from scipy.spatial import cKDTree
    righe = db.execute("SELECT id, wkb, valle, area_monte_km2, area_valle_km2 FROM tratti").fetchall()
    if not righe:
        return 0
    ids = np.array([r[0] for r in righe])
    geoms = [swkb.loads(r[1]) for r in righe]
    inizio = np.array([g.coords[0] for g in geoms])
    fine = np.array([g.coords[-1] for g in geoms])
    xi, yi = _A_3035.transform(inizio[:, 0], inizio[:, 1])
    xf, yf = _A_3035.transform(fine[:, 0], fine[:, 1])
    albero = cKDTree(np.column_stack([xi, yi]))
    area_monte = np.array([r[3] for r in righe])
    fatti = 0
    with db:
        for k, r in enumerate(righe):
            if r[2] is not None:
                continue
            vicini = albero.query_ball_point([xf[k], yf[k]], raggio_m)
            meglio, dmin = None, None
            for v in vicini:
                if v == k or area_monte[v] < 0.9 * (r[4] or 0):
                    continue
                dd = math.hypot(xi[v] - xf[k], yi[v] - yf[k])
                if dmin is None or dd < dmin:
                    meglio, dmin = v, dd
            if meglio is not None:
                db.execute("UPDATE tratti SET valle = ? WHERE id = ?", (int(ids[meglio]), int(r[0])))
                fatti += 1
    return fatti


def ordine_strahler(db: sqlite3.Connection) -> None:
    """Ordine di Strahler sui tratti collegati (i tratti che ricevono un bacino a monte non costruito partono da 1)."""
    righe = db.execute("SELECT id, valle FROM tratti").fetchall()
    monte = defaultdict(list)
    entra = defaultdict(int)
    for i, v in righe:
        if v is not None:
            monte[v].append(i)
            entra[v] += 1
    ordine = {}
    pila = [i for i, _v in righe if entra[i] == 0]
    valle = dict(righe)
    while pila:
        i = pila.pop()
        o = [ordine[m] for m in monte.get(i, [])]
        if not o:
            ordine[i] = 1
        else:
            mx = max(o)
            ordine[i] = mx + 1 if o.count(mx) >= 2 else mx
        v = valle.get(i)
        if v is not None:
            entra[v] -= 1
            if entra[v] == 0:
                pila.append(v)
    with db:
        db.executemany("UPDATE tratti SET ordine = ? WHERE id = ?", [(o, i) for i, o in ordine.items()])


def leggi_linee(file: Path, campi_nome=CAMPI_NOME, campi_codice=CAMPI_CORPO) -> list[dict]:
    """Linee di un file vettoriale (reticolo regionale, corpi idrici) in EPSG:3035 con nome e codice."""
    from pyogrio import list_layers, raw
    strati = list_layers(str(file))
    strato = next((s[0] for s in strati if s[1] and "Line" in str(s[1])), strati[0][0])
    meta, _fid, geoms, campi = raw.read(str(file), layer=strato)
    nomi = list(meta["fields"])
    t = Transformer.from_crs(meta.get("crs") or "EPSG:4326", "EPSG:3035", always_xy=True)
    cn = next((nomi.index(c) for c in campi_nome if c in nomi), None)
    cc = next((nomi.index(c) for c in campi_codice if c in nomi), None)
    out = []
    for k, w in enumerate(geoms):
        if w is None:
            continue
        g = shapely.force_2d(shapely.from_wkb(w))
        g = shapely.transform(g, lambda co: np.column_stack(t.transform(co[:, 0], co[:, 1])))
        if g.geom_type == "MultiLineString":
            g = shapely.line_merge(g)
        nome = campi[cn][k] if cn is not None else None
        codice = campi[cc][k] if cc is not None else None
        out.append({"geom": g, "nome": (str(nome).strip() or None) if nome is not None else None,
                    "codice": (str(codice).strip() or None) if codice is not None else None})
    return out


def _in_3035(g):
    return shapely.transform(g, lambda co: np.column_stack(_A_3035.transform(co[:, 0], co[:, 1])))


def _in_4326(g):
    return shapely.transform(g, lambda co: np.column_stack(_DA_3035.transform(co[:, 0], co[:, 1])))


def aggancia(db: sqlite3.Connection, linee: list[dict], campo: str, raggio_m: float, quota: float,
             correggi: bool = False) -> int:
    """Nome (campo «nome») o corpo idrico (campo «corpo_idrico») dalla linea regionale più vicina: almeno `quota` dei
    punti del tratto (ogni 25 m) entro `raggio_m` dalla stessa linea. Con `correggi` il tracciato diventa la parte della
    linea regionale fra le proiezioni dei due estremi (se la distanza di Hausdorff resta entro 2 × raggio) e i nodi si
    spostano sulla nuova linea alla stessa frazione di lunghezza (le quote restano quelle del DTM)."""
    from shapely.ops import substring
    from shapely.strtree import STRtree
    linee = [x for x in linee if x["geom"] is not None and not x["geom"].is_empty]
    if not linee:
        return 0
    albero = STRtree([x["geom"] for x in linee])
    fatti = 0
    righe = db.execute("SELECT id, wkb, lunghezza_m FROM tratti").fetchall()
    with db:
        for tid, w, L in righe:
            g = _in_3035(swkb.loads(w))
            n = max(2, int(g.length // 25) + 1)
            punti = shapely.points([g.interpolate(f, normalized=True).coords[0] for f in np.linspace(0, 1, n)])
            vic, dist = albero.query_nearest(punti, max_distance=raggio_m, return_distance=True, all_matches=False)
            if not len(vic[1]):
                continue
            conti = np.bincount(vic[1], minlength=len(linee))
            best = int(np.argmax(conti))
            if conti[best] < quota * n:
                continue
            x = linee[best]
            valore = x["nome"] if campo == "nome" else (x["codice"] or None)
            if valore:
                db.execute(f"UPDATE tratti SET {campo} = ? WHERE id = ?", (valore, tid))
                fatti += 1
            if campo == "corpo_idrico" and x.get("nome"):
                db.execute("UPDATE tratti SET nome = COALESCE(nome, ?) WHERE id = ?", (x["nome"], tid))
            if correggi and x["geom"].geom_type == "LineString":
                a = x["geom"].project(Point(g.coords[0]))
                b = x["geom"].project(Point(g.coords[-1]))
                nuova = substring(x["geom"], a, b)
                if nuova.geom_type == "LineString" and nuova.length > 0 and nuova.hausdorff_distance(g) <= 2 * raggio_m:
                    db.execute("UPDATE tratti SET wkb = ?, fonte_tracciato = 'reticolo_regionale' WHERE id = ?",
                               (swkb.dumps(_in_4326(nuova)), tid))
                    for nid, s in db.execute("SELECT id, progressiva_m FROM nodi WHERE tratto = ?", (tid,)).fetchall():
                        p = _in_4326(nuova.interpolate(min(1.0, s / L) if L else 0.0, normalized=True))
                        db.execute("UPDATE nodi SET lon = ?, lat = ? WHERE id = ?", (round(p.x, 7), round(p.y, 7), nid))
    return fatti


def indici(db: sqlite3.Connection) -> None:
    """Indici R-tree dei tratti e dei nodi (ricreati da capo)."""
    with db:
        db.execute("DROP TABLE IF EXISTS tratti_rt")
        db.execute("DROP TABLE IF EXISTS nodi_rt")
        db.execute("CREATE VIRTUAL TABLE tratti_rt USING rtree(id, minx, maxx, miny, maxy)")
        db.execute("CREATE VIRTUAL TABLE nodi_rt USING rtree(id, minx, maxx, miny, maxy)")
        for tid, w in db.execute("SELECT id, wkb FROM tratti").fetchall():
            o, s, e, n = swkb.loads(w).bounds
            db.execute("INSERT INTO tratti_rt VALUES (?,?,?,?,?)", (tid, o, e, s, n))
        db.execute("INSERT INTO nodi_rt SELECT id, lon, lon, lat, lat FROM nodi")


def concludi(lavoro: Path, dest: Path, info: dict, par: dict, reticolo=None, corpi_idrici=None,
             correggi: bool = False) -> dict:
    """Rifinitura dell'archivio di lavoro e copia sicura in `dest`."""
    db = sqlite3.connect(lavoro)
    try:
        db.executescript(SCHEMA)
        with db:
            db.execute("UPDATE tratti SET valle = NULL WHERE valle IS NOT NULL AND bacino IS NOT NULL AND "
                       "valle NOT IN (SELECT id FROM tratti)")
        n_coll = collega_bacini(db, float(par["raggio_collegamento_m"]))
        ordine_strahler(db)
        n_nomi = n_ci = 0
        with db:
            db.execute("UPDATE tratti SET nome = NULL, corpo_idrico = NULL")
        if corpi_idrici:
            n_ci = aggancia(db, leggi_linee(Path(corpi_idrici)), "corpo_idrico", float(par["raggio_snap_m"]),
                            float(par["quota_snap"]))
        if reticolo:
            for f in ([reticolo] if isinstance(reticolo, (str, Path)) else reticolo):
                n_nomi += aggancia(db, leggi_linee(Path(f)), "nome", float(par["raggio_snap_m"]),
                                   float(par["quota_snap"]), correggi)
        indici(db)
        n = db.execute("SELECT COUNT(*) FROM tratti").fetchone()[0]
        nn = db.execute("SELECT COUNT(*) FROM nodi").fetchone()[0]
        ng = db.execute("SELECT COUNT(*) FROM gradini").fetchone()[0]
        nb = db.execute("SELECT COUNT(*) FROM bacini").fetchone()[0]
        km = db.execute("SELECT COALESCE(SUM(lunghezza_m), 0) / 1000 FROM tratti").fetchone()[0]
        passi = sorted({r[0] for r in db.execute("SELECT risoluzione_m FROM bacini") if r[0]})
        meta = {"versione_formato": VERSIONE_FORMATO, "data_costruzione": dt.date.today().isoformat(), **info,
                "n_elementi": n, "n_nodi": nn, "n_gradini": ng, "n_bacini": nb, "km_tratti": round(km, 1),
                "risoluzioni_m": json.dumps(passi), "parametri": json.dumps(par, ensure_ascii=False)}
        with db:
            db.execute("DELETE FROM info")
            db.executemany("INSERT INTO info VALUES (?,?)", [(k, str(v)) for k, v in meta.items()])
    finally:
        db.close()
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.tmp{os.getpid()}")
    tmp.unlink(missing_ok=True)
    src = sqlite3.connect(lavoro)
    try:
        src.execute("VACUUM INTO ?", (str(tmp),))
    finally:
        src.close()
    os.replace(tmp, dest)
    return {"archivio": str(dest), "tratti": n, "nodi": nn, "gradini": ng, "bacini": nb, "km": round(km, 1),
            "collegamenti": n_coll, "nomi": n_nomi, "corpi_idrici": n_ci, "mb": round(dest.stat().st_size / 1e6, 1)}


# ---------------------------------------------------------------------------------------------------- comando
def costruisci(regione: str, hydrobasins: Path, dtm=None, dest: Path | None = None, lavoro: Path | None = None,
               confine=None, confine_dove: str | None = None, riquadro=None, reticolo=None, corpi_idrici=None, correggi: bool = False,
               limite: int | None = None, solo: list[str] | None = None, par: dict | None = None,
               lettore: LettoreDTM | None = None, rifai_oltre: float | None = None) -> dict:
    """Costruisce (o riprende) l'archivio `rete_<regione>.sqlite`. `confine`: file vettoriale (con il filtro
    `confine_dove`, es. «COD_REG = 8» per i confini ISTAT) o geometria shapely 4326;
    senza confine il riquadro della regione (RIQUADRI) o `riquadro`. `limite`: al più tanti bacini in questa corsa
    (poi si ferma senza concludere); `solo`: solo questi HYBAS_ID."""
    par = par or parametri()
    regione = regione.lower()
    dest = Path(dest or DATI) / f"rete_{regione}.sqlite"
    f_lav = Path(lavoro or LAVORO) / f"rete_{regione}.lavoro.sqlite"
    if isinstance(confine, (str, Path)):
        confine = leggi_confine(Path(confine), confine_dove)
    if confine is None and riquadro is None:
        riquadro = RIQUADRI.get(regione)
    tutti, scelti = leggi_bacini(Path(hydrobasins), riquadro=riquadro, confine=confine)
    if solo:
        scelti = [b for b in scelti if b["id"] in set(solo)]
    aree = aree_a_monte(tutti)
    geom_di = {b["id"]: b["geom"] for b in scelti}
    db = _apri_lavoro(f_lav)
    rifatti = []
    if rifai_oltre is not None:
        # (19/12/2026) bacini fatti a un passo più largo (finestra oltre celle_max): si tolgono e si rifanno, di solito
        # con un celle_max più alto; gli altri restano come sono
        sel = {b["id"] for b in scelti}
        rifatti = [r[0] for r in db.execute("SELECT hybas_id FROM bacini WHERE risoluzione_m > ?", (float(rifai_oltre),))
                   if r[0] in sel]
        togli_bacini(db, rifatti)
        log.info("rete %s: %d bacini fatti a passo > %g m tolti per rifarli", regione, len(rifatti), float(rifai_oltre))
    fatti = {r[0] for r in db.execute("SELECT hybas_id FROM bacini")}
    da_fare = [b for b in scelti if b["id"] not in fatti]
    log.info("rete %s: %d bacini, %d già fatti, %d da fare", regione, len(scelti), len(scelti) - len(da_fare), len(da_fare))
    dtm_aperto = lettore or LettoreDTM(dtm)
    corsa = 0
    try:
        mancanti_geom = set()
        for b in da_fare:
            if limite is not None and corsa >= limite:
                break
            t0 = time.time()
            monte = []
            for hid, area in apporti(b["id"], tutti, aree):
                g = geom_di.get(hid)
                if g is None:
                    mancanti_geom.add(hid)
                    g = _geom_bacino(Path(hydrobasins), hid)
                    geom_di[hid] = g
                monte.append(({"id": hid, "geom": g}, area))
            r = elabora_bacino(b, monte, dtm_aperto, par)
            n = scrivi_bacino(db, b, r, time.time() - t0)
            corsa += 1
            log.info("bacino %s (%.0f km², apporto %.0f km², passo %.0f m, %d celle): %d tratti, %d gradini in %.0f s",
                     b["id"], b["sub_area"], r["apporto_km2"], r["risoluzione_m"], r["celle"], n, len(r["gradini"]),
                     time.time() - t0)
    finally:
        if lettore is None:
            dtm_aperto.chiudi()
    fatti = {r[0] for r in db.execute("SELECT hybas_id FROM bacini")}
    db.close()
    resto = [b["id"] for b in scelti if b["id"] not in fatti]
    out = {"regione": regione, "bacini": len(scelti), "fatti_ora": corsa, "saltati_gia_fatti": len(scelti) - len(da_fare),
           "mancano": len(resto), "lavoro": str(f_lav)}
    if rifai_oltre is not None:
        out["tolti_per_rifarli"] = len(rifatti)
    if resto:
        out["nota"] = "archivio non concluso: rilanciare lo stesso comando per continuare"
        return out
    info = {"id": f"rete_{regione}", "nome": f"Rete di drenaggio – {NOMI_REGIONI.get(regione, regione)}",
            "fonte": f"{FONTE_DTM['nome']}; {FONTE_BACINI['nome']}" + (f"; {FONTE_RETICOLO_ER['nome']}" if reticolo else ""),
            "url": f"{FONTE_DTM['url']} ; {FONTE_BACINI['url']}",
            "licenza": f"DTM {FONTE_DTM['licenza']}; bacini {FONTE_BACINI['licenza']}"
                       + ("; reticolo regionale CC BY 4.0" if reticolo or corpi_idrici else ""),
            "attribuzione": " — ".join([FONTE_DTM["attribuzione"], FONTE_BACINI["attribuzione"]]
                                       + ([FONTE_RETICOLO_ER["attribuzione"]] if reticolo else [])
                                       + ([FONTE_CORPI_IDRICI_ER["attribuzione"]] if corpi_idrici else [])),
            "edizione": "HR-DTM-5m v1.3; HydroBASINS v1c", "dtm": str(dtm or DTM_URL), "regione": NOMI_REGIONI.get(regione, regione)}
    out.update(concludi(f_lav, dest, info, par, reticolo=reticolo, corpi_idrici=corpi_idrici, correggi=correggi))
    return out


def _geom_bacino(file: Path, hid: str):
    """Geometria (4326) di un bacino fuori dalla scelta (bacino a monte fuori regione): serve solo la sua maschera vicino
    al confine, quindi si legge con un filtro sull'id."""
    from pyogrio import raw
    try:
        meta, _f, geoms, _c = raw.read(str(file), where=f"HYBAS_ID = {int(hid)}")
    except Exception:   # noqa: BLE001 - senza geometria l'ingresso si cerca solo vicino al confine
        return None
    if not len(geoms):
        return None
    g = shapely.from_wkb(geoms[0])
    crs = meta.get("crs") or "EPSG:4326"
    if CRS.from_user_input(crs).to_epsg() != 4326:
        t = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        g = shapely.transform(g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))
    return g if g.is_valid else shapely.make_valid(g)


def leggi_confine(file: Path, dove: str | None = None):
    """Unione delle geometrie di un file vettoriale (con il filtro OGR `dove`, es. «COD_REG = 8»), in EPSG:4326."""
    from pyogrio import raw
    meta, _f, geoms, _c = raw.read(str(file), where=dove)
    if not len(geoms):
        raise ValueError(f"nessuna geometria nel confine {file} con il filtro {dove!r}")
    g = shapely.union_all([shapely.from_wkb(w) for w in geoms if w is not None])
    crs = meta.get("crs") or "EPSG:4326"
    if CRS.from_user_input(crs).to_epsg() != 4326:
        t = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        g = shapely.transform(g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))
    return g if g.is_valid else shapely.make_valid(g)


# -------------------------------------------------------------------------------------------- riga di comando
def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("rete", help="costruisce o riprende l'archivio rete_<regione>.sqlite (sull'host)")
    p.add_argument("--regione", default="emilia-romagna")
    p.add_argument("--hydrobasins", required=True, help="hybas_eu_lev08_v1c.shp (scaricato a mano)")
    p.add_argument("--dtm", default=None, help="file locale o URL del DTM (predefinito: HR-DTM-5m su Zenodo)")
    p.add_argument("--confine", default=None, help="file vettoriale del confine della regione (facoltativo)")
    p.add_argument("--confine-dove", default=None, help="filtro del confine, es. \"COD_REG = 8\" (ISTAT, Emilia-Romagna)")
    p.add_argument("--riquadro", default=None, help="O,S,E,N in gradi (al posto del confine)")
    p.add_argument("--reticolo", action="append", default=None, help="reticolo regionale per i nomi (ripetibile)")
    p.add_argument("--corpi-idrici", default=None, help="corpi idrici fluviali (codice del corpo idrico)")
    p.add_argument("--correggi-tracciato", action="store_true", help="tracciato dal reticolo regionale dove combacia")
    p.add_argument("--dest", default=None, help=f"cartella dell'archivio (predefinita {DATI})")
    p.add_argument("--lavoro", default=None, help=f"cartella dell'archivio di lavoro (predefinita {LAVORO})")
    p.add_argument("--risoluzione", type=float, default=None, help="passo del DTM in m (5 o 10)")
    p.add_argument("--area-min", type=float, default=None, help="area minima dei tratti in km²")
    p.add_argument("--limite", type=int, default=None, help="al più tanti bacini in questa corsa")
    p.add_argument("--solo", action="append", default=None, help="solo questo HYBAS_ID (ripetibile)")
    p.add_argument("--celle-max", type=int, default=None, help="celle massime di una finestra (predefinito in regole.toml)")
    p.add_argument("--rifai-oltre", type=float, default=None,
                   help="toglie e rifà i bacini dell'archivio di lavoro fatti a passo più largo di tanti metri (es. 5)")
    p.set_defaults(funzione=_comando_rete)


def _comando_rete(a) -> dict:
    par = parametri(risoluzione_m=a.risoluzione, area_min_km2=a.area_min, celle_max=a.celle_max)
    rq = tuple(float(v) for v in a.riquadro.split(",")) if a.riquadro else None
    return costruisci(a.regione, Path(a.hydrobasins), dtm=a.dtm, dest=Path(a.dest) if a.dest else None,
                      lavoro=Path(a.lavoro) if a.lavoro else None, confine=a.confine, confine_dove=a.confine_dove, riquadro=rq, reticolo=a.reticolo,
                      corpi_idrici=a.corpi_idrici, correggi=a.correggi_tracciato, limite=a.limite, solo=a.solo, par=par,
                      rifai_oltre=a.rifai_oltre)
