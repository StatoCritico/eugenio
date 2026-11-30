"""Altezze GHSL GHS-BUILT-H del JRC al posto dei 9 m fissi (30/11/2026, tappa 4, decisione D3 di Paolo).

Ultimo gradino prima dei 9 m nella catena delle altezze delle sagome DBSN, delle sagome regionali al volo e degli edifici
OSM al volo: misura (LiDAR o DB regionale) → OSM height / piani → mediana dei vicini misurati → **GHSL** → 9 m.

Il dato: **GHS-BUILT-H R2023A**, strato ANBH (*Average of the Net Building Height*: volume costruito diviso per la
superficie costruita della cella), anno di riferimento **2018**, celle di **100 m** nella proiezione Mollweide
(ESRI:54009), tessere di 1000 × 1000 km (10.000 × 10.000 pixel float32, nodata −1, 0 = nessun edificio). Stimato dal JRC
da AW3D30, SRTM30 e Sentinel-2 (2017–2018). Licenza **CC BY 4.0** (© Unione europea; file `copyright.txt` dell'archivio
del JRC). Non esiste una versione globale più recente né a 10 m dell'altezza (verificato il 30/11/2026: a 10 m ci sono
solo la superficie costruita GHS-BUILT-S e le classi GHS-BUILT-C; la R2025A è solo l'edizione artica).

È una **stima di quartiere**, non una misura dell'edificio: tutte le sagome della stessa cella di 100 m hanno la stessa
altezza. Per questo viene dopo i vicini misurati ed è dichiarata così in scheda, legenda e file.

Preparazione (una volta, immagine della fase 10):
  python -m edifici3d ghsl-scarica --uscita /dati/ghsl/ghs_built_h_italia.tif
  → le 4 tessere sull'Italia (R4_C19, R4_C20, R5_C19, R5_C20; ~87 MB di zip) in una cartella temporanea, ritaglio sul
    riquadro dell'Italia **senza ricampionare** (stessa griglia Mollweide del JRC), altezza in mezzi metri su un byte
    (0 = niente; 0,5–127 m), COG compresso; poi la cartella temporanea si cancella.
Campionamento (una volta per sagoma): `campiona_gpkg` scrive la colonna `h_ghsl` del GeoPackage DBSN (`ALTER TABLE`
se manca: vale anche per i file già fatti); comando `dbsn-ghsl`; `dbsn.prepara` lo fa da sé se il raster c'è.
Al volo (api): `altezze_da_ghsl` porta a GHSL le sagome ancora «fissa» (OSM, sagome regionali, DBSN senza `h_ghsl`).

Regola del valore: pixel del centro della sagoma; se lì il GHSL non vede edifici (0), media dei pixel con edifici dei
3 × 3 attorno (la sagoma è al bordo di un isolato); valore tenuto solo fra 2 e 80 m, altrimenti nulla (→ 9 m).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import math
import os
import shutil
import sqlite3
import struct
import tempfile
import time
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)

# ------------------------------------------------------------------------------------------------------------ costanti
VERSIONE = "GHS-BUILT-H R2023A (ANBH, 2018, 100 m)"
ANNO = 2018
RISOLUZIONE_M = 100
CRS = "ESRI:54009"                                           # Mollweide, la griglia del JRC
ORIGINE = (-18041000.0, 9000000.0)                           # angolo nord-ovest della tessera R1_C1
LATO_TESSERA = 1_000_000.0                                   # 1000 km = 10.000 pixel
URL_TESSERA = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_H_GLOBE_R2023A/"
               "GHS_BUILT_H_ANBH_E2018_GLOBE_R2023A_54009_100/V1-0/tiles/"
               "GHS_BUILT_H_ANBH_E2018_GLOBE_R2023A_54009_100_V1_0_{tessera}.zip")
SCHEDA = "https://human-settlement.emergency.copernicus.eu/ghs_buH2023.php"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = ("GHS-BUILT-H R2023A – © Unione europea, Joint Research Centre (CC BY 4.0); altezza media netta degli edifici "
                "per cella di 100 m (2018); ritagliata sull'Italia, arrotondata al mezzo metro e campionata per sagoma da EuGEnio")
CITAZIONE = ("Pesaresi, M.; Politis, P. (2023): GHS-BUILT-H R2023A - GHS building height, derived from AW3D30, SRTM30, and "
             "Sentinel2 composite (2018). European Commission, Joint Research Centre (JRC). "
             "PID: http://data.europa.eu/89h/85005901-3a49-48dd-9d19-6261354f56fe")
NOTA = "stima di quartiere (GHSL 100 m), non una misura dell'edificio"
ORIGINE_ALTEZZA = "ghsl"

ITALIA = (6.6, 35.4, 18.6, 47.1)                             # lon0, lat0, lon1, lat1 (come ITALIA di edifici_osm)
FILE_ITALIA = Path(os.environ.get("GHSL_FILE", "/dati/ghsl/ghs_built_h_italia.tif"))
H_MIN, H_MAX = 2.0, 80.0
SCALA = 0.5                                                  # un byte = mezzo metro (0 = niente, fino a 127 m)
COLONNA = "h_ghsl"


def tessere_per(riquadro: tuple[float, float, float, float] = ITALIA) -> list[str]:
    """Tessere del JRC (R<riga>_C<colonna>) che coprono il riquadro lon/lat (bordo campionato fitto)."""
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
    lon0, lat0, lon1, lat1 = riquadro
    out = set()
    for k in range(41):
        for q in range(41):
            x, y = t.transform(lon0 + (lon1 - lon0) * k / 40, lat0 + (lat1 - lat0) * q / 40)
            out.add((int((ORIGINE[1] - y) // LATO_TESSERA) + 1, int((x - ORIGINE[0]) // LATO_TESSERA) + 1))
    return [f"R{r}_C{c}" for r, c in sorted(out)]


def finestra_mollweide(riquadro: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Riquadro lon/lat → (x0, y0, x1, y1) in Mollweide, allineato alla griglia di 100 m del JRC."""
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
    x0, y0, x1, y1 = t.transform_bounds(*riquadro, densify_pts=81)
    a = lambda v, o, f: o + f((v - o) / RISOLUZIONE_M) * RISOLUZIONE_M   # noqa: E731
    return a(x0, ORIGINE[0], math.floor), a(y0, ORIGINE[1], math.floor), a(x1, ORIGINE[0], math.ceil), a(y1, ORIGINE[1], math.ceil)


# ------------------------------------------------------------------------------------------- preparazione del raster
def scarica_tessere(cartella: Path, tessere: list[str] | None = None) -> list[Path]:
    """Zip delle tessere in `cartella` (con ripresa), estratto solo il GeoTIFF; lo zip si cancella."""
    from .dbsn import _scarica
    out = []
    for t in tessere or tessere_per():
        zf = _scarica(URL_TESSERA.format(tessera=t), Path(cartella) / f"{t}.zip", timeout=900)
        with zipfile.ZipFile(zf) as z:
            tif = [m for m in z.infolist() if m.filename.lower().endswith(".tif") and "/" not in m.filename and ".." not in m.filename]
            if not tif:
                raise RuntimeError(f"nessun GeoTIFF nella tessera {t}")
            z.extract(tif[0], cartella)
            out.append(Path(cartella) / tif[0].filename)
        zf.unlink(missing_ok=True)
        log.info("GHSL: tessera %s scaricata", t)
    return out


def ritaglia(tifs: list[Path], uscita: Path, riquadro: tuple[float, float, float, float] = ITALIA) -> dict:
    """Tessere del JRC → un COG sul riquadro, stessa griglia (nessun ricampionamento), altezza in mezzi metri su un byte.
    Scritto in `<uscita>.nuovo` e poi rinominato (l'api può leggere il vecchio nel frattempo)."""
    import numpy as np
    import rasterio
    from rasterio.shutil import copy as rcopy
    from rasterio.transform import from_origin
    from rasterio.windows import from_bounds
    x0, y0, x1, y1 = finestra_mollweide(riquadro)
    w, hgt = round((x1 - x0) / RISOLUZIONE_M), round((y1 - y0) / RISOLUZIONE_M)
    tr = from_origin(x0, y1, RISOLUZIONE_M, RISOLUZIONE_M)
    dati = np.zeros((hgt, w), dtype="uint8")
    for f in tifs:
        with rasterio.open(f) as src:
            sx0, sy0, sx1, sy1 = src.bounds
            ix0, iy0, ix1, iy1 = max(x0, sx0), max(y0, sy0), min(x1, sx1), min(y1, sy1)
            if ix0 >= ix1 or iy0 >= iy1:
                continue
            a = src.read(1, window=from_bounds(ix0, iy0, ix1, iy1, src.transform).round_offsets().round_lengths())
            v = np.where(np.isfinite(a) & (a > 0), np.clip(np.rint(a / SCALA), 1, 254), 0).astype("uint8")
            r0, c0 = round((y1 - iy1) / RISOLUZIONE_M), round((ix0 - x0) / RISOLUZIONE_M)
            dati[r0:r0 + v.shape[0], c0:c0 + v.shape[1]] = v
    uscita = Path(uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="ghsl_", dir=uscita.parent))
    try:
        gt = tmp / "ghsl.tif"
        prof = {"driver": "GTiff", "width": w, "height": hgt, "count": 1, "dtype": "uint8", "crs": CRS, "transform": tr,
                "nodata": 0, "tiled": True, "blockxsize": 512, "blockysize": 512, "compress": "deflate"}
        with rasterio.open(gt, "w", **prof) as d:
            d.write(dati, 1)
            d.scales, d.offsets, d.units = (SCALA,), (0.0,), ("m",)
            d.update_tags(versione=VERSIONE, licenza=LICENZA, attribuzione=ATTRIBUZIONE, citazione=CITAZIONE, scheda=SCHEDA,
                          scala=f"valore × {SCALA} = altezza media netta degli edifici della cella (m); 0 = nessun edificio",
                          creato=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        nuovo = uscita.with_name(uscita.name + ".nuovo")
        rcopy(gt, nuovo, driver="COG", compress="ZSTD", level=19, predictor=2, blocksize=512, overviews="NONE")
        nuovo.replace(uscita)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"file": str(uscita), "mb": round(uscita.stat().st_size / 1e6, 1), "pixel": [w, hgt],
            "con_edifici": int((dati > 0).sum()), "versione": VERSIONE}


def prepara(uscita: Path = FILE_ITALIA, lavoro: Path = Path("/lavoro"), tessere: list[str] | None = None) -> dict:
    """Scarica le tessere sull'Italia, ritaglia il COG in `uscita` e cancella i temporanei."""
    t0 = time.time()
    Path(lavoro).mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="ghsl_tessere_", dir=lavoro))
    try:
        tifs = scarica_tessere(tmp, tessere)
        esito = ritaglia(tifs, uscita)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return dict(esito, secondi=round(time.time() - t0))


# ----------------------------------------------------------------------------------------------------- campionamento
class Campionatore:
    """Raster GHSL aperto una volta; `valori(lon, lat)` → altezze (m) o NaN, un valore per punto."""

    def __init__(self, file: Path = FILE_ITALIA):
        import rasterio
        from pyproj import Transformer
        self.file = Path(file)
        self.src = rasterio.open(self.file)
        self.scala = float((self.src.scales or (1.0,))[0] or 1.0)
        self.a_moll = Transformer.from_crs("EPSG:4326", self.src.crs, always_xy=True)

    def close(self):
        self.src.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def valori(self, lon, lat):
        import numpy as np
        from rasterio.windows import Window
        lon, lat = np.asarray(lon, dtype="float64"), np.asarray(lat, dtype="float64")
        out = np.full(lon.shape, np.nan)
        if not lon.size:
            return out
        x, y = self.a_moll.transform(lon, lat)
        t = self.src.transform                               # griglia senza rotazione (Mollweide del JRC)
        col = np.floor((np.asarray(x) - t.c) / t.a).astype("int64")
        row = np.floor((np.asarray(y) - t.f) / t.e).astype("int64")
        ok = (col >= 0) & (row >= 0) & (col < self.src.width) & (row < self.src.height)
        if not ok.any():
            return out
        c0, r0 = max(int(col[ok].min()) - 1, 0), max(int(row[ok].min()) - 1, 0)
        c1, r1 = min(int(col[ok].max()) + 2, self.src.width), min(int(row[ok].max()) + 2, self.src.height)
        a = self.src.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype("float64")
        nd = self.src.nodata
        a[(a <= 0) | ~np.isfinite(a) | ((a == nd) if nd is not None else False)] = 0
        # media dei pixel con edifici nei 3 × 3 attorno (somma e conteggio con le finestre spostate)
        p = np.pad(a, 1)
        somma = sum(p[1 + di:1 + di + a.shape[0], 1 + dj:1 + dj + a.shape[1]] for di in (-1, 0, 1) for dj in (-1, 0, 1))
        conta = sum((p[1 + di:1 + di + a.shape[0], 1 + dj:1 + dj + a.shape[1]] > 0) for di in (-1, 0, 1) for dj in (-1, 0, 1))
        intorno = np.where(conta > 0, somma / np.maximum(conta, 1), 0)
        rr, cc = row[ok] - r0, col[ok] - c0
        v = np.where(a[rr, cc] > 0, a[rr, cc], intorno[rr, cc]) * self.scala
        v[(v < H_MIN) | (v > H_MAX)] = np.nan
        out[ok] = v
        return out


def raster_disponibile(file: Path | None = None) -> Path | None:
    f = Path(file) if file else FILE_ITALIA
    return f if f.exists() and f.stat().st_size > 0 else None


# ------------------------------------------------------------------------------------- colonna h_ghsl del GeoPackage
def _centro_blob(b: bytes) -> tuple[float, float] | None:
    """Centro dell'inviluppo dall'intestazione del blob GeoPackage (senza leggere la geometria); None se manca."""
    flags = b[3]
    if (flags >> 1) & 0b111 == 0:
        return None
    minx, maxx, miny, maxy = struct.unpack("<4d" if flags & 1 else ">4d", b[8:40])
    return (minx + maxx) / 2, (miny + maxy) / 2


def aggiungi_colonna(con: sqlite3.Connection) -> bool:
    """`h_ghsl` nella tabella edifici, se manca (GeoPackage già fatti). True se l'ha aggiunta."""
    cols = {r[1] for r in con.execute("PRAGMA table_info(edifici)")}
    if COLONNA in cols:
        return False
    con.execute(f"ALTER TABLE edifici ADD COLUMN {COLONNA} REAL")
    return True


def campiona_gpkg(file: Path, raster: Path | None = None, lotto: int = 200_000) -> dict:
    """Una volta per sagoma: valore GHSL al centro della sagoma → colonna `h_ghsl` (nulla se fuori 2–80 m o senza
    edifici nel GHSL); nell'`info` la chiave `ghsl` con versione, conteggi e data."""
    import numpy as np
    from .dbsn import da_blob
    raster = raster_disponibile(raster)
    if raster is None:
        raise FileNotFoundError(f"raster GHSL assente: {FILE_ITALIA} (prima `edifici3d ghsl-scarica`)")
    t0 = time.time()
    con = sqlite3.connect(file, timeout=60)
    n = con_valore = 0
    try:
        aggiungi_colonna(con)
        con.commit()
        with Campionatore(raster) as cam:
            ultimo = -1
            while True:
                righe = con.execute("SELECT fid, geom FROM edifici WHERE fid > ? ORDER BY fid LIMIT ?", (ultimo, lotto)).fetchall()
                if not righe:
                    break
                ultimo = righe[-1][0]
                fid, lo, la = [], [], []
                for f, b in righe:
                    c = _centro_blob(b) if b else None
                    if c is None and b:
                        g, _ = da_blob(b)
                        p = g.representative_point()
                        c = (p.x, p.y)
                    if c is None:
                        continue
                    fid.append(f); lo.append(c[0]); la.append(c[1])
                v = cam.valori(np.array(lo), np.array(la))
                agg = [(None if not np.isfinite(h) else round(float(h), 1), f) for f, h in zip(fid, v)]
                con.executemany(f"UPDATE edifici SET {COLONNA} = ? WHERE fid = ?", agg)
                con.commit()
                n += len(agg)
                con_valore += sum(1 for h, _ in agg if h is not None)
        info = {"versione": VERSIONE, "licenza": LICENZA, "attribuzione": ATTRIBUZIONE, "scheda": SCHEDA, "edifici": n,
                "con_valore": con_valore, "quando": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        try:
            con.execute("INSERT OR REPLACE INTO info VALUES ('ghsl', ?)", (json.dumps(info, ensure_ascii=False),))
            con.commit()
        except sqlite3.Error:
            pass
    finally:
        con.close()
    return {"file": Path(file).name, "edifici": n, "con_valore": con_valore,
            "quota": round(con_valore / n, 3) if n else None, "secondi": round(time.time() - t0, 1)}


# --------------------------------------------------------------------------------------------------- al volo (api)
def proprieta(h: float) -> dict:
    """Proprietà di un corpo con l'altezza GHSL (arrotondata al mezzo metro)."""
    h = round(float(h) * 2) / 2
    return {"gronda": h, "altezza": h, "piani": max(1, round(h / 3)), "qualita": "stima", "origine_altezza": ORIGINE_ALTEZZA,
            "nota_altezza": NOTA,
            "fonte_altezza": f"{NOTA}: altezza media netta degli edifici della cella di 100 m del GHS-BUILT-H R2023A del JRC "
                             f"(2018, CC BY 4.0): {h:g} m"}


def altezze_da_ghsl(features: list[dict], campionatore: "Campionatore | None" = None) -> int:
    """Corpi ancora a 9 m fissi (origine «fissa») → altezza GHSL. Se il corpo porta `_h_ghsl` (valore già campionato nel
    GeoPackage DBSN, anche nullo) vale quello; altrimenti si campiona il raster, se c'è. La chiave `_h_ghsl` si toglie
    sempre. Modifica le feature sul posto; restituisce quante ne ha cambiate."""
    from .osm_campione import _centro
    da_campionare, n = [], 0
    for f in features:
        p = f.get("properties") or {}
        noto = "_h_ghsl" in p
        h = p.pop("_h_ghsl", None)
        if p.get("origine_altezza") != "fissa":
            continue
        if noto:
            if h is not None and H_MIN <= float(h) <= H_MAX:
                _applica(p, h)
                n += 1
            continue
        c = _centro(f.get("geometry"))
        if c is not None:
            da_campionare.append((p, c))
    if da_campionare and campionatore is not None:
        import numpy as np
        v = campionatore.valori(np.array([c[0] for _, c in da_campionare]), np.array([c[1] for _, c in da_campionare]))
        for (p, _), h in zip(da_campionare, v):
            if np.isfinite(h):
                _applica(p, float(h))
                n += 1
    return n


def _applica(p: dict, h: float) -> None:
    p.update(proprieta(h))
    p.pop("colmo", None)
    lic = str(p.get("licenza") or "")
    if lic and LICENZA not in lic:
        p["licenza"] = f"{lic}; altezza {LICENZA}"
