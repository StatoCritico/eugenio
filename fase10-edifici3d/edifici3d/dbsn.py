"""Sagome del DBSN dell'IGM con le altezze del LiDAR PST del MASE (30/11/2026, decisione di Paolo).

Livello della cascata delle fonti delle pagine 3D dopo gli archivi dei comuni e prima delle sagome regionali al volo e
del ripiego OpenStreetMap (`documenti/CATENA_SAGOME_2026-11-30.md`, D1 del piano delle altezze). Prima fase (30/11):
Calabria, Puglia, Sicilia, Basilicata, Molise; tappa 1 (30/11): tutte le 107 province, ciascuna con l'edizione letta
dalla pagina dei download dell'IGM. Le sagome vengono dal **Database di Sintesi Nazionale** dell'Istituto
Geografico Militare (strato `edifc`, ODbL 1.0, al Sud per il 98–99 % dai DB topografici regionali), preparate una volta
per provincia in un **GeoPackage** (`<sigla>.gpkg` in /dati/dbsn, uno per provincia, ~300–400 byte per edificio). Il
DBSN non ha altezze (`edifc_at` vuoto, verificato il 30/11/2026 su 741.630 edifici): le altezze si misurano dal **LiDAR
del PST** (DSM First − DTM a 1 m, CC BY 4.0, voli 2008–2014) **sul momento**, cella per cella (0,01°, la griglia del
quadro d'unione del MASE), quando una pagina chiede la zona: i due raster si scaricano in una cartella temporanea, si
calcolano altezza e quota del terreno di ogni sagoma, si scrivono nel GeoPackage e i raster si cancellano subito.

Il GeoPackage si scrive e si legge con `sqlite3` e `shapely` (niente GDAL): lo legge anche l'immagine dell'api. Tabelle:
  edifici(fid, geom, edi_uso, edi_ty, fonte_dbsn, cella, area, quota_dbsn, h_lidar, quota_lidar, pixel_lidar, anno_volo)
  (07/12/2026: anche edifici.periodo_volo, testo «2010–2016» con tutte le date di volo della cella PST; `anno_volo` è
  l'anno più recente, per i confronti)
  celle_lidar(cella, stato, tavola, data_volo, anno, edifici, con_altezza, quando)   – stato: fatto, non_disponibile, errore
  (tappa 3, 30/11/2026: colonne aggiunte con ALTER TABLE al primo calcolo, `aggiorna_schema`: edifici.fonte_lidar = id
  della fonte del registro `fonti/lidar_momento.toml`; celle_lidar.fonte e celle_lidar.fonti_provate)
  info(chiave, valore)
più le tabelle obbligatorie del formato (gpkg_spatial_ref_sys, gpkg_contents, gpkg_geometry_columns): si apre in QGIS.

Regole delle altezze (pst_lidar): 90° percentile di DSM − DTM sui pixel della sagoma rientrata di 1 m, almeno
`PIXEL_MIN` pixel validi in tutti e due i raster, valore fra 2 e 80 m; altrimenti nessuna altezza LiDAR (edificio
probabilmente posteriore al volo, o zona senza dati) e si passa alle altezze di OpenStreetMap, ai vicini e ai 9 m.
Quota del terreno: mediana del DTM sotto la sagoma; senza LiDAR la quota Z del DBSN quando non è zero.
Dalla tappa 3 (30/11/2026) la stessa misura vale per le fonti LiDAR regionali del registro (`edifici3d/lidar_momento.py`:
Bolzano DSM/DTM 0,5 m per WCS, Trento LiDAR PAT 2014/2018 a tessere ASCII), provate prima del PST perché più recenti:
origine `lidar_regionale`, con anno e attribuzione della fonte; a 0,5 m servono 40 pixel (stessi 10 m²).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import math
import re
import sqlite3
import struct
import tempfile
import time
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)

# ------------------------------------------------------------------------------------------------------------ costanti
DATA_DBSN = "2025-07-28"
URL_DBSN = "https://igmi.esercito.difesa.it/porta-magna/data/dbsn/{sigla}_dbsn_{data}.zip"
SCHEDA_DBSN = "https://www.igmi.org/it/dbsn-database-di-sintesi-nazionale"
LICENZA_DBSN = "ODbL 1.0"
ATTRIBUZIONE_DBSN = "DBSN – Istituto Geografico Militare (ODbL 1.0)"

QU_PST = ("https://gis.platform.sim.mase.gov.it/portalgis/rest/services/Hosted/Grigliato_lidar/FeatureServer/2/query")
DOWNLOAD_PST = "https://sim.mase.gov.it/core/api/esri/api/v1/downloads"
SCHEDA_PST = "https://sim.mase.gov.it/pst/"
LICENZA_PST = "CC BY 4.0"
ATTRIBUZIONE_PST = "LiDAR del Piano Straordinario di Telerilevamento – Ministero dell'Ambiente e della Sicurezza Energetica (CC BY 4.0)"
USER_AGENT = "EuGEnio (https://eugenio.statocritico.it)"

CELLA = 0.01                      # griglia 1x1 del quadro d'unione del PST (0,01° ≈ 1 km)
PIXEL_MIN = 10
H_MIN, H_MAX = 2.0, 80.0
RIENTRO_M = 1.0
MAX_ZIP_MB = 60                   # un riquadro 1x1 pesa ~4 MB (GeoTIFF float32 1000 × 1000)

PROVINCE = {                      # tutte le province d'Italia (tappa 1, 30/11/2026): 107 sigle DBSN, San Marino escluso
    "piemonte": ["AL", "AT", "BI", "CN", "NO", "TO", "VB", "VC"],
    "valle_d_aosta": ["AO"],
    "lombardia": ["BG", "BS", "CO", "CR", "LC", "LO", "MB", "MI", "MN", "PV", "SO", "VA"],
    "bolzano": ["BZ"],
    "trento": ["TN"],
    "veneto": ["BL", "PD", "RO", "TV", "VE", "VI", "VR"],
    "friuli_venezia_giulia": ["GO", "PN", "TS", "UD"],
    "liguria": ["GE", "IM", "SP", "SV"],
    "emilia_romagna": ["BO", "FC", "FE", "MO", "PC", "PR", "RA", "RE", "RN"],
    "toscana": ["AR", "FI", "GR", "LI", "LU", "MS", "PI", "PO", "PT", "SI"],
    "umbria": ["PG", "TR"],
    "marche": ["AN", "AP", "FM", "MC", "PU"],
    "lazio": ["FR", "LT", "RI", "RM", "VT"],
    "abruzzo": ["AQ", "CH", "PE", "TE"],
    "molise": ["CB", "IS"],
    "campania": ["AV", "BN", "CE", "NA", "SA"],
    "puglia": ["BA", "BT", "BR", "FG", "LE", "TA"],
    "basilicata": ["MT", "PZ"],
    "calabria": ["CS", "CZ", "KR", "RC", "VV"],
    "sicilia": ["AG", "CL", "CT", "EN", "ME", "PA", "RG", "SR", "TP"],
    "sardegna": ["CA", "NU", "OR", "SS", "SU"],   # sigle del DBSN (province del 2016, Sud Sardegna = SU)
}
ALIAS_REGIONI = {"trentino_alto_adige": ["bolzano", "trento"], "valle_aosta": ["valle_d_aosta"],
                 "emilia": ["emilia_romagna"], "friuli": ["friuli_venezia_giulia"]}

# Edizioni del DBSN per provincia: si leggono dalla pagina dei download dell'IGM (collegamenti
# porta-magna/data/dbsn/<SIGLA>_dbsn_<data>.zip). Se la pagina non risponde vale la tabella nota (30/11/2026).
PAGINA_DOWNLOAD = "https://igmi.esercito.difesa.it/en/?p=1386958"
DATE_NOTE = {s: ("2025-09-02" if s in ("FR", "LT", "RI", "RM", "VT") else DATA_DBSN)
             for ps in PROVINCE.values() for s in ps}
_COLLEGAMENTO = re.compile(r"porta-magna/data/dbsn/([A-Za-z_]+)_dbsn_(\d{4}-\d{2}-\d{2})\.zip")
SIGLA = re.compile(r"^[A-Z]{2}$")
# colonne aggiunte dopo la preparazione con ALTER TABLE (anche ai GeoPackage già fatti): `sagome` le legge solo se ci
# sono. Tappa 3: fonte_lidar (aggiorna_schema, lidar_momento.py); tappa 4: h_ghsl (ghsl.py); tappa 2: altezze del DB
# regionale (altezze_regionali.py). Una sola tupla per tutte.
COLONNE_FACOLTATIVE = ("fonte_lidar", "h_ghsl", "h_regionale", "colmo_regionale", "quota_regionale", "fonte_regionale", "anno_regionale",
                       "licenza_regionale", "corpi_regionali", "periodo_volo", "tetto",   # tetto: tetti_dsm.py
                       "sez_istat", "piani_stima", "interpiano_stima",   # (10/12/2026) piani.py, comando dbsn-piani
                       "h_mase")   # (31/12/2026) altezze_italia.py, comando dbsn-mase


def nome_cella(lon: float, lat: float) -> str:
    """Cella di 0,01° del punto, nella numerazione della griglia del PST (angolo sud-ovest × 100)."""
    return f"{math.floor(lon * 100 + 1e-9)}_{math.floor(lat * 100 + 1e-9)}"


def centro_cella(cella: str) -> tuple[float, float]:
    i, j = (int(x) for x in cella.split("_"))
    return (i + 0.5) * CELLA, (j + 0.5) * CELLA


def celle_attorno(lon: float, lat: float, raggio_m: float) -> list[str]:
    dlon, dlat = raggio_m / (111320 * math.cos(math.radians(lat))), raggio_m / 110574
    return [f"{i}_{j}" for i in range(math.floor((lon - dlon) * 100), math.floor((lon + dlon) * 100) + 1)
            for j in range(math.floor((lat - dlat) * 100), math.floor((lat + dlat) * 100) + 1)]


def _anni_data(data: str | None) -> list[int]:
    """Anni delle date AAMMGG del campo `data` del quadro d'unione del PST, anche più date separate da « - »
    («100327 - 100328 - 160620» → [2010, 2016])."""
    return sorted({2000 + int(m.group(1)) for m in re.finditer(r"(?<!\d)(\d{2})\d{4}(?!\d)", str(data or ""))})


def anno_volo(data: str | None) -> int | None:
    """Anno del volo per i confronti: il più recente delle date (07/12/2026, decisione di Paolo; prima era la prima data).
    «080213 - 080610» → 2008; «100327 - 100328 - 160620» → 2016."""
    anni = _anni_data(data)
    return anni[-1] if anni else None


def periodo_volo(data: str | None) -> str | None:
    """Anni del volo da mostrare (07/12/2026): tutte le date, come intervallo. «100327 - 100328 - 160620» → «2010–2016»;
    «080213 - 080610» → «2008»."""
    anni = _anni_data(data)
    if not anni:
        return None
    return str(anni[0]) if anni[0] == anni[-1] else f"{anni[0]}–{anni[-1]}"


def testo_volo(periodo: str | None) -> str:
    """«volo 2012» o «voli 2010–2016»."""
    return f"{'voli' if '–' in str(periodo) else 'volo'} {periodo}"


# ------------------------------------------------------------------------------------------- GeoPackage senza GDAL
_ENVELOPE = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}


def gpkg_blob(geom) -> bytes:
    """Geometria shapely (WGS84, 2D) → blob GeoPackage (intestazione GP con l'inviluppo XY e WKB little-endian)."""
    import shapely
    minx, miny, maxx, maxy = geom.bounds
    return (b"GP" + bytes([0, 0b00000011]) + struct.pack("<i", 4326) + struct.pack("<4d", minx, maxx, miny, maxy)
            + shapely.to_wkb(geom, byte_order=1, output_dimension=2))


def da_blob(b: bytes):
    """Blob GeoPackage → (geometria shapely, (minx, maxx, miny, maxy) o None)."""
    import shapely
    flags = b[3]
    n = _ENVELOPE.get((flags >> 1) & 0b111, 0)
    env = struct.unpack("<4d" if flags & 1 else ">4d", b[8:40]) if n >= 32 else None
    return shapely.from_wkb(bytes(b[8 + n:])), env


_SCHEMA = """
PRAGMA application_id = 1196444487;
PRAGMA user_version = 10300;
CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER PRIMARY KEY, organization TEXT NOT NULL,
  organization_coordsys_id INTEGER NOT NULL, definition TEXT NOT NULL, description TEXT);
INSERT INTO gpkg_spatial_ref_sys VALUES ('Undefined cartesian SRS', -1, 'NONE', -1, 'undefined', NULL),
  ('Undefined geographic SRS', 0, 'NONE', 0, 'undefined', NULL),
  ('WGS 84 geodetic', 4326, 'EPSG', 4326, 'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],AXIS["Latitude",NORTH],AXIS["Longitude",EAST],AUTHORITY["EPSG","4326"]]', NULL);
CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL, identifier TEXT UNIQUE,
  description TEXT DEFAULT '', last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE, srs_id INTEGER);
CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT NULL, geometry_type_name TEXT NOT NULL,
  srs_id INTEGER NOT NULL, z TINYINT NOT NULL, m TINYINT NOT NULL, CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name));
CREATE TABLE edifici (fid INTEGER PRIMARY KEY, geom BLOB, edi_uso TEXT, edi_ty TEXT, fonte_dbsn TEXT, cella TEXT NOT NULL,
  area REAL, quota_dbsn REAL, h_lidar REAL, quota_lidar REAL, pixel_lidar INTEGER, anno_volo INTEGER);
CREATE TABLE celle_lidar (cella TEXT PRIMARY KEY, stato TEXT NOT NULL, tavola TEXT, data_volo TEXT, anno INTEGER,
  edifici INTEGER, con_altezza INTEGER, quando TEXT);
CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);
INSERT INTO gpkg_geometry_columns VALUES ('edifici', 'geom', 'GEOMETRY', 4326, 0, 0);
"""


def scrivi_gpkg(file: Path, righe, info: dict) -> dict:
    """righe: iterabile di dict (geom shapely WGS84, edi_uso, edi_ty, fonte_dbsn, area, quota_dbsn) → GeoPackage nuovo,
    scritto in `<file>.nuovo` e poi rinominato (l'api può leggere il vecchio nel frattempo)."""
    file = Path(file)
    tmp = file.with_name(file.name + ".nuovo")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript(_SCHEMA)
    n, rq = 0, [math.inf, math.inf, -math.inf, -math.inf]
    lotto = []
    for r in righe:
        g = r["geom"]
        if g is None or g.is_empty:
            continue
        p = g.representative_point()
        x0, y0, x1, y1 = g.bounds
        rq = [min(rq[0], x0), min(rq[1], y0), max(rq[2], x1), max(rq[3], y1)]
        lotto.append((gpkg_blob(g), r.get("edi_uso"), r.get("edi_ty"), r.get("fonte_dbsn"), nome_cella(p.x, p.y),
                      r.get("area"), r.get("quota_dbsn")))
        n += 1
        if len(lotto) >= 20000:
            con.executemany("INSERT INTO edifici (geom, edi_uso, edi_ty, fonte_dbsn, cella, area, quota_dbsn) VALUES (?,?,?,?,?,?,?)", lotto)
            lotto = []
    if lotto:
        con.executemany("INSERT INTO edifici (geom, edi_uso, edi_ty, fonte_dbsn, cella, area, quota_dbsn) VALUES (?,?,?,?,?,?,?)", lotto)
    con.execute("CREATE INDEX edifici_cella ON edifici (cella)")
    if n:
        con.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier, description, min_x, min_y, max_x, max_y, srs_id) "
                    "VALUES ('edifici', 'features', 'edifici', ?, ?, ?, ?, ?, 4326)",
                    (f"{ATTRIBUZIONE_DBSN}; altezze {ATTRIBUZIONE_PST}", *rq))
    info = dict(info, edifici=n, riquadro=[round(v, 6) for v in rq] if n else None,
                creato=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    con.executemany("INSERT INTO info VALUES (?, ?)", [(k, json.dumps(v, ensure_ascii=False)) for k, v in info.items()])
    con.commit()
    con.close()
    tmp.replace(file)
    return info


def leggi_info(file: Path) -> dict:
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        return {k: json.loads(v) for k, v in con.execute("SELECT chiave, valore FROM info")}
    finally:
        con.close()


def sagome(file: Path, celle: list[str], riquadro: tuple[float, float, float, float] | None = None) -> list[dict]:
    """Sagome delle celle (e dentro il riquadro lon0, lat0, lon1, lat1, se c'è) come dict con la geometria shapely."""
    if not celle:
        return []
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        out = []
        # colonne aggiunte dopo la preparazione (fonte LiDAR, GHSL, altezze regionali, 30/11/2026): si leggono se ci sono
        presenti = {r[1] for r in con.execute("PRAGMA table_info(edifici)")}
        nomi = ["fid", "geom", "edi_uso", "edi_ty", "fonte_dbsn", "cella", "area", "quota_dbsn", "h_lidar", "quota_lidar",
                "pixel_lidar", "anno_volo"] + [c for c in COLONNE_FACOLTATIVE if c in presenti]
        for i in range(0, len(celle), 200):
            parte = celle[i:i + 200]
            q = f"SELECT {', '.join(nomi)} FROM edifici WHERE cella IN ({','.join('?' * len(parte))})"
            for row in con.execute(q, parte):
                g, env = da_blob(row[1])
                if riquadro and env and (env[1] < riquadro[0] or env[0] > riquadro[2] or env[3] < riquadro[1] or env[2] > riquadro[3]):
                    continue
                r = dict(zip(nomi, (row[0], g) + tuple(row[2:])))
                r.setdefault("fonte_lidar", None)          # tappa 3: file di prima, righe PST (h_ghsl invece manca se non c'è)
                r.setdefault("periodo_volo", None)
                out.append(r)
        _periodo_dalle_celle(con, out)
        return out
    finally:
        con.close()


def _periodo_dalle_celle(con, eds: list[dict]) -> None:
    """(07/12/2026) Righe PST misurate prima di `periodo_volo` (o di GeoPackage senza la colonna): anni del volo dal campo
    `data_volo` di `celle_lidar`, quando la cella è stata misurata dal solo PST (allora `data_volo` è quella del PST);
    `anno_volo` diventa l'anno più recente, come per le celle nuove. Nel file non si scrive niente."""
    manca = {e["cella"] for e in eds if e.get("periodo_volo") is None and e.get("anno_volo") is not None
             and (e.get("fonte_lidar") or "pst") == "pst"}
    if not manca:
        return
    solo_pst = " AND (fonte IS NULL OR fonte = 'pst')" if "fonte" in _colonne(con, "celle_lidar") else ""   # prima: solo PST
    q = (f"SELECT cella, data_volo FROM celle_lidar WHERE data_volo IS NOT NULL{solo_pst} "
         f"AND cella IN ({','.join('?' * len(manca))})")
    date = dict(con.execute(q, sorted(manca)).fetchall())
    for e in eds:
        d = date.get(e["cella"])
        if (d and periodo_volo(d) and e.get("periodo_volo") is None and e.get("anno_volo") is not None
                and (e.get("fonte_lidar") or "pst") == "pst"):
            e["periodo_volo"], e["anno_volo"] = periodo_volo(d), anno_volo(d)


def stato_celle(file: Path, celle: list[str]) -> dict[str, dict]:
    """{cella: riga di celle_lidar} per le celle già calcolate (o senza LiDAR)."""
    if not celle:
        return {}
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        col = set(_colonne(con, "celle_lidar"))
        nuove = {"fonte", "fonti_provate"} <= col   # tappa 3
        tetti = "tetti" in col                       # forma dei tetti (10/12/2026)
        q = (f"SELECT cella, stato, anno, quando, {'fonte, fonti_provate' if nuove else 'NULL, NULL'}, "
             f"{'tetti' if tetti else 'NULL'} FROM celle_lidar WHERE cella IN ({','.join('?' * len(celle))})")
        return {c: {"stato": s, "anno": a, "quando": w, "fonte": f, "fonti_provate": p, "tetti": t}
                for c, s, a, w, f, p, t in con.execute(q, celle)}
    finally:
        con.close()


def celle_con_edifici(file: Path, celle: list[str]) -> set[str]:
    if not celle:
        return set()
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        q = f"SELECT DISTINCT cella FROM edifici WHERE cella IN ({','.join('?' * len(celle))})"
        return {r[0] for r in con.execute(q, celle)}
    finally:
        con.close()


def archivi(cartella: Path) -> list[dict]:
    """Voci di <cartella>/indice.json (scritto da `prepara`): sigla, file, riquadro, edifici, data."""
    try:
        d = json.loads((Path(cartella) / "indice.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for v in d.get("province", []):
        r, s = v.get("riquadro"), str(v.get("sigla", ""))
        if SIGLA.match(s) and isinstance(r, list) and len(r) == 4 and (Path(cartella) / f"{s}.gpkg").exists():
            out.append(dict(v, file=Path(cartella) / f"{s}.gpkg"))
    return out


def scrivi_indice(cartella: Path) -> dict:
    cartella = Path(cartella)
    voci = []
    for f in sorted(cartella.glob("*.gpkg")):
        if not SIGLA.match(f.stem):
            continue
        try:
            i = leggi_info(f)
        except sqlite3.Error:
            continue
        voci.append({"sigla": f.stem, "regione": i.get("regione"), "riquadro": i.get("riquadro"), "edifici": i.get("edifici"),
                     "data_dbsn": i.get("data_dbsn"), "data_da": i.get("data_da"), "creato": i.get("creato")})
    d = {"fonte": ATTRIBUZIONE_DBSN, "scheda": SCHEDA_DBSN, "licenza": LICENZA_DBSN, "altezze": ATTRIBUZIONE_PST,
         "scheda_altezze": SCHEDA_PST, "province": voci}
    tmp = cartella / "indice.json.nuovo"
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(cartella / "indice.json")
    return d


# ------------------------------------------------------------------------------------- preparazione (immagine fase 10)
def regione_di(sigla: str) -> str | None:
    return next((r for r, ps in PROVINCE.items() if sigla in ps), None)


def sigle_delle_regioni(regioni: str) -> list[str]:
    """«tutte» o nomi separati da virgola (Emilia-Romagna, valle d'aosta, trentino_alto_adige…) → sigle, nell'ordine.
    ValueError per un nome che non c'è."""
    out = []
    for r in (x.strip() for x in regioni.split(",") if x.strip()):
        k = re.sub(r"[^a-z]+", "_", r.lower()).strip("_")
        if k == "tutte":
            out += [s for ps in PROVINCE.values() for s in ps]
            continue
        chiavi = ALIAS_REGIONI.get(k, [k])
        for c in chiavi:
            if c not in PROVINCE:
                raise ValueError(f"regione non prevista: {r} (tutte, {', '.join(PROVINCE)})")
            out += PROVINCE[c]
    return list(dict.fromkeys(out))


def date_da_pagina(testo: str) -> dict[str, str]:
    """{sigla: data} dai collegamenti agli zip delle province nella pagina dei download dell'IGM. Solo sigle di due
    lettere (gli zip regionali come «Lazio» e San Marino «SMR» si scartano); se una sigla compare con più date vale la
    più recente."""
    out: dict[str, str] = {}
    for s, d in _COLLEGAMENTO.findall(testo or ""):
        if SIGLA.match(s) and d > out.get(s, ""):
            out[s] = d
    return out


def date_province(url: str = PAGINA_DOWNLOAD, client=None, tentativi: int = 3) -> tuple[dict[str, str], str]:
    """(date per sigla, da dove vengono: «pagina IGM» o «tabella nota»). La pagina dell'IGM a volte chiude la connessione
    al primo colpo: tre tentativi, poi la tabella nota con un avviso nel registro. Le sigle che la pagina non elenca
    prendono la data della tabella."""
    import httpx
    c = client or httpx.Client(timeout=90, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    errore = "nessun collegamento agli zip delle province"
    try:
        for k in range(tentativi):
            try:
                r = c.get(url)
                r.raise_for_status()
                d = date_da_pagina(r.text)
                if d:
                    mancano = [s for s in DATE_NOTE if s not in d]
                    if mancano:
                        log.warning("DBSN: la pagina dell'IGM non elenca %s: uso la tabella nota", ",".join(mancano))
                    return {**DATE_NOTE, **d}, "pagina IGM"
                errore = "nessun collegamento agli zip delle province"
            except httpx.HTTPError as e:
                errore = str(e) or type(e).__name__
            if k + 1 < tentativi:
                time.sleep(5)
    finally:
        if client is None:
            c.close()
    log.warning("DBSN: pagina dei download dell'IGM non letta (%s): uso le date note (Lazio 2025-09-02, altre %s)",
                errore, DATA_DBSN)
    return dict(DATE_NOTE), "tabella nota"


def gia_pronta(uscita: Path, sigla: str, data: str) -> bool:
    """La provincia ha già il GeoPackage della stessa edizione (data in `info`) con almeno un edificio."""
    f = Path(uscita) / f"{sigla}.gpkg"
    if not f.exists():
        return False
    try:
        i = leggi_info(f)
    except (sqlite3.Error, ValueError):
        return False
    return i.get("data_dbsn") == data and bool(i.get("edifici"))


def _scarica(url: str, dest: Path, timeout: float = 1800) -> Path:
    """Scaricamento con ripresa (l'IGM va a ~1 MB/s); tre tentativi."""
    import httpx
    for tentativo in range(3):
        fatto = dest.stat().st_size if dest.exists() else 0
        h = {"User-Agent": USER_AGENT, **({"Range": f"bytes={fatto}-"} if fatto else {})}
        try:
            with httpx.stream("GET", url, headers=h, timeout=timeout, follow_redirects=True) as r:
                if r.status_code == 416:
                    return dest
                r.raise_for_status()
                with open(dest, "ab" if fatto and r.status_code == 206 else "wb") as f:
                    for b in r.iter_bytes(1 << 20):
                        f.write(b)
            return dest
        except httpx.HTTPError as e:
            log.warning("DBSN: scaricamento interrotto (%s), tentativo %d", e, tentativo + 1)
            time.sleep(5)
    raise RuntimeError(f"scaricamento non riuscito: {url}")


def righe_gdb(gdb: Path):
    """Strato `edifc` del geodatabase DBSN (EPSG:7794, Z) → righe WGS84 2D con uso, tipo, fonte, area e quota Z.
    Letto con `pyogrio.raw.read` (WKB e colonne in numpy): l'immagine della fase 10 non ha geopandas né pyarrow
    (correzione del 30/11/2026, prima prova sul server)."""
    import numpy as np
    import shapely
    from pyogrio.raw import read
    from pyproj import Transformer
    meta, _fid, geom, campi = read(gdb, layer="edifc", columns=["edifc_uso", "edifc_ty", "meta_ist"])
    nomi = list(meta["fields"])
    col = {n: campi[i] for i, n in enumerate(nomi)}
    crs = meta.get("crs") or "EPSG:7794"
    a_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    usi, tipi, fonti = col.get("edifc_uso"), col.get("edifc_ty"), col.get("meta_ist")
    for k, wkb in enumerate(geom):
        if wkb is None:
            continue
        g = shapely.from_wkb(wkb)
        if g is None or g.is_empty:
            continue
        z = shapely.get_coordinates(g, include_z=True)[:, 2]
        z = z[np.isfinite(z)]
        quota = round(float(np.median(z)), 1) if len(z) and np.abs(z).max() > 0.01 else None
        g2 = shapely.force_2d(g)
        if not g2.is_valid:
            g2 = shapely.make_valid(g2)
        area = float(g2.area)
        if area < 4:
            continue
        gw = shapely.transform(g2, lambda xy: np.column_stack(a_wgs.transform(xy[:, 0], xy[:, 1])))
        v = lambda c: None if c is None or c[k] is None else str(c[k])   # noqa: E731
        yield {"geom": gw, "edi_uso": v(usi), "edi_ty": v(tipi), "fonte_dbsn": v(fonti), "area": round(area, 1),
               "quota_dbsn": quota}


def estrai_gdb(zf: Path, dest: Path) -> Path:
    """Estrae dallo zip dell'IGM solo la cartella `<nome>.gdb` in `dest` e la restituisce.

    Quasi tutti gli zip hanno la cartella `.gdb` al primo livello; alcuni (Forlì-Cesena, 30/11/2026) la hanno dentro
    altre cartelle, anche due volte (`D:/FC_dbsn_2025-07-28/…` e `FC_dbsn_2025-07-28/…`): si prende la prima, si toglie
    tutto quello che sta prima del nome `.gdb` e si scartano percorsi con `..`."""
    dest = Path(dest)
    scelta = None
    with zipfile.ZipFile(zf) as z:
        for m in z.infolist():
            if m.is_dir():
                continue
            parti = [p for p in m.filename.replace("\\", "/").split("/") if p]
            i = next((k for k, p in enumerate(parti) if p.lower().endswith(".gdb")), None)
            if i is None or ".." in parti[i:] or len(parti) == i + 1:
                continue
            radice = "/".join(parti[:i + 1])
            if scelta is None:
                scelta = radice
            if radice != scelta:              # seconda copia della stessa cartella: si ignora
                continue
            uscita = dest.joinpath(*parti[i:])
            uscita.parent.mkdir(parents=True, exist_ok=True)
            with z.open(m) as sorgente, open(uscita, "wb") as f:
                while blocco := sorgente.read(1 << 20):
                    f.write(blocco)
    if scelta is None:
        raise RuntimeError(f"nello zip {Path(zf).name} non c'è una cartella .gdb")
    return dest / scelta.split("/")[-1]


def prepara(sigla: str, lavoro: Path, uscita: Path, data: str | None = None, tieni_zip: bool = False,
            data_da: str = "") -> dict:
    """Una provincia: zip del DBSN in `lavoro` → strato `edifc` → <uscita>/<sigla>.gpkg; poi la cartella temporanea si
    cancella (anche se qualcosa va storto). `data`: edizione dello zip (senza: tabella nota); `data_da`: da dove viene
    la data (pagina IGM, tabella nota, --data), scritto in `info`."""
    import shutil
    sigla = sigla.upper()
    if not SIGLA.match(sigla):
        raise ValueError(f"sigla non valida: {sigla}")
    if not data:
        data, data_da = DATE_NOTE.get(sigla, DATA_DBSN), data_da or "tabella nota"
    lavoro, uscita = Path(lavoro), Path(uscita)
    uscita.mkdir(parents=True, exist_ok=True)
    tmp = lavoro / f"dbsn_{sigla}"
    tmp.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        zf = _scarica(URL_DBSN.format(sigla=sigla, data=data), tmp / f"{sigla}.zip")
        peso_zip = zf.stat().st_size
        estrai_gdb(zf, tmp)
        if not tieni_zip:
            zf.unlink(missing_ok=True)
        gdb = next(tmp.glob("*.gdb"))
        info = scrivi_gpkg(uscita / f"{sigla}.gpkg", righe_gdb(gdb),
                           {"sigla": sigla, "regione": regione_di(sigla), "data_dbsn": data,
                            "data_da": data_da or None, "zip": URL_DBSN.format(sigla=sigla, data=data),
                            "fonte": ATTRIBUZIONE_DBSN, "licenza": LICENZA_DBSN, "scheda": SCHEDA_DBSN,
                            "altezze": ATTRIBUZIONE_PST})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    try:                              # (tappa 4) altezza GHSL per sagoma, se il raster è sul server (/dati/ghsl)
        from . import ghsl as GH
        if GH.raster_disponibile():
            info["ghsl"] = GH.campiona_gpkg(uscita / f"{sigla}.gpkg")
    except Exception as e:   # noqa: BLE001 - senza GHSL restano i 9 m; si rifà con `dbsn-ghsl`
        log.warning("DBSN %s: GHSL non campionato (%s)", sigla, e)
    scrivi_indice(uscita)
    peso = (uscita / f"{sigla}.gpkg").stat().st_size
    return {"sigla": sigla, "data_dbsn": data, "edifici": info["edifici"], "gpkg_mb": round(peso / 1e6, 1),
            "zip_mb": round(peso_zip / 1e6, 1), "secondi": round(time.time() - t0),
            **({"ghsl_con_valore": info["ghsl"]["con_valore"]} if info.get("ghsl") else {})}


# ------------------------------------------------------------------------------------------- LiDAR PST sul momento
def riquadro_pst(lon: float, lat: float, client=None) -> dict | None:
    """Riquadro 1x1 del quadro d'unione che contiene il punto, se il LiDAR c'è (campo `contratto` compilato)."""
    import httpx
    q = {"geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
         "where": "contratto <> '' AND contratto IS NOT NULL AND contratto <> ' '",
         "outFields": "fid,tavola,regione,contratto,data", "returnGeometry": "false", "f": "json"}
    c = client or httpx
    r = c.get(QU_PST, params=q, timeout=60, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    fs = r.json().get("features") or []
    return fs[0]["attributes"] if fs else None


def url_pubblico(url: str) -> str:
    """URL della notifica (rete interna del MASE) → URL pubblico del file, come fa il carrello del sito del MASE."""
    from urllib.parse import urlparse
    u = urlparse(url)
    if url.startswith(DOWNLOAD_PST.split("/api/v1")[0]):
        return url
    path = u.path[len("/core/api/esri"):] if u.path.startswith("/core/api/esri/") else u.path
    return f"{DOWNLOAD_PST.split('/api/v1')[0]}{path}" + (f"?{u.query}" if u.query else "")


def scarica_pst(rq: dict, layer: str, cartella: Path, client=None, attesa_s: float = 180) -> Path:
    """Un prodotto (`dtm_1x1`, `dsm_first_1x1`) di un riquadro: richiesta, notifica (SSE), file; restituisce il TIFF."""
    import httpx
    c = client or httpx.Client(timeout=attesa_s, headers={"User-Agent": USER_AGENT})
    try:
        corpo = {"canale": "PST2", "prodotto": "LIDAR_2014", "layer": layer, "metadataList": [],
                 "tileList": [{"fid": str(rq["fid"]), "tavola": rq["tavola"], "regione": rq.get("regione") or "",
                               "contratto": rq.get("contratto") or ""}]}
        r = c.post(DOWNLOAD_PST, json=corpo)
        r.raise_for_status()
        d = r.json()
        if d.get("reason") != "OK" or not d.get("idSessione"):
            raise RuntimeError(f"richiesta rifiutata: {d.get('reason')}")
        sid = d["idSessione"]
        url = None
        with c.stream("GET", f"{DOWNLOAD_PST}/{sid}/events", timeout=attesa_s) as s:
            for riga in s.iter_lines():
                if riga.startswith("data:") and len(riga) > 6:
                    try:
                        n = json.loads(riga[5:].strip())
                    except ValueError:
                        continue
                    if n.get("url"):
                        url = url_pubblico(n["url"])
                        break
                if riga.startswith("event: end"):
                    break
        if not url:
            raise RuntimeError("nessun file nella notifica")
        zf = cartella / f"{layer}.zip"
        with c.stream("GET", url, timeout=attesa_s) as s:
            s.raise_for_status()
            peso = 0
            with open(zf, "wb") as f:
                for b in s.iter_bytes(1 << 20):
                    peso += len(b)
                    if peso > MAX_ZIP_MB * 1e6:
                        raise RuntimeError("file troppo grande")
                    f.write(b)
        try:
            c.post(f"{DOWNLOAD_PST}/{sid}/ack")
        except httpx.HTTPError:
            pass
        with zipfile.ZipFile(zf) as z:
            tif = [m for m in z.infolist() if m.filename.lower().endswith((".tif", ".tiff"))
                   and "/" not in m.filename.strip("/") and m.file_size < MAX_ZIP_MB * 1e6]
            if not tif:
                raise RuntimeError("nessun GeoTIFF nello zip")
            dest = cartella / f"{layer}.tif"
            with z.open(tif[0]) as src, open(dest, "wb") as out:
                out.write(src.read())
        zf.unlink(missing_ok=True)
        return dest
    finally:
        if client is None:
            c.close()


def misura(dtm: Path, dsm: Path, edifici: list[dict], crs: str | None = None) -> dict[int, dict]:
    """{fid: {h, quota, pixel}} dalle sagome (geom WGS84) e dai due raster allineati (nodata −9999).

    Raster in gradi (PST, EPSG:4326): la sagoma si rientra in UTM e torna in gradi. Raster in metri (fonti regionali,
    tappa 3, p. es. EPSG:25832; `crs` per gli ASCII senza sistema): la sagoma si porta nel sistema del raster e si rientra
    lì. Pixel minimi a parità di superficie (`lidar_momento.pixel_minimi`): 10 m², cioè 10 pixel a 1 m e 40 a 0,5 m."""
    import numpy as np
    import rasterio
    from rasterio.features import rasterize
    from pyproj import CRS, Transformer
    from shapely.ops import transform
    from .lidar_momento import pixel_minimi
    if not edifici:
        return {}
    with rasterio.open(dtm) as a, rasterio.open(dsm) as b:
        if a.shape != b.shape or a.transform != b.transform:
            raise RuntimeError("DTM e DSM non allineati")
        za, zb = a.read(1).astype("float64"), b.read(1).astype("float64")
        nda, ndb, tr, forma = a.nodata, b.nodata, a.transform, a.shape
        crs_r = crs or (a.crs.to_string() if a.crs else "EPSG:4326")
    valido = np.isfinite(za) & np.isfinite(zb)
    if nda is not None:
        valido &= za != nda
    if ndb is not None:
        valido &= zb != ndb
    valido &= (za > -100) & (zb > -100)
    in_gradi = CRS.from_user_input(crs_r).is_geographic
    if in_gradi:
        lon0 = edifici[0]["geom"].representative_point().x
        zona = 32 if lon0 < 12 else 33
        avanti = Transformer.from_crs("EPSG:4326", f"EPSG:{32600 + zona}", always_xy=True).transform
        indietro = Transformer.from_crs(f"EPSG:{32600 + zona}", "EPSG:4326", always_xy=True).transform
        minimo = PIXEL_MIN
    else:
        avanti = Transformer.from_crs("EPSG:4326", crs_r, always_xy=True).transform
        indietro = None
        minimo = pixel_minimi(abs(tr.a * tr.e), PIXEL_MIN)
    forme = []
    for k, e in enumerate(edifici):
        try:
            g = transform(avanti, e["geom"]).buffer(-RIENTRO_M)
            if indietro is not None:
                g = transform(indietro, g)
        except Exception:   # noqa: BLE001
            continue
        if not g.is_empty:
            forme.append((g, k + 1))
    if not forme:
        return {}
    lab = rasterize(forme, out_shape=forma, transform=tr, fill=0, dtype="int32")
    sel = (lab > 0) & valido
    ids, h, q = lab[sel], (zb - za)[sel], za[sel]
    ordine = np.argsort(ids, kind="stable")
    ids, h, q = ids[ordine], h[ordine], q[ordine]
    out = {}
    if not len(ids):
        return out
    tagli = np.flatnonzero(np.diff(ids)) + 1
    for gi, gh, gq in zip(np.split(ids, tagli), np.split(h, tagli), np.split(q, tagli)):
        e = edifici[int(gi[0]) - 1]
        n = len(gh)
        hh = float(np.percentile(gh, 90)) if n >= minimo else None
        out[e["fid"]] = {"pixel": n, "quota": round(float(np.median(gq)), 1), "coperta": n >= minimo,
                         "h": round(hh * 2) / 2 if hh is not None and H_MIN <= hh <= H_MAX else None}
    return out


def _colonne(con, tabella: str) -> list[str]:
    return [r[1] for r in con.execute(f"PRAGMA table_info({tabella})")]


def aggiorna_schema(file: Path) -> None:
    """Colonne della tappa 3 (30/11/2026) nei GeoPackage già preparati: `edifici.fonte_lidar`, `celle_lidar.fonte` e
    `celle_lidar.fonti_provate`; dal 07/12/2026 `edifici.periodo_volo` (anni del volo PST come testo, «2010–2016»).
    Idempotente (si aggiunge solo quello che manca)."""
    con = sqlite3.connect(file, timeout=60)
    try:
        for tab, col in (("edifici", "fonte_lidar"), ("celle_lidar", "fonte"), ("celle_lidar", "fonti_provate"),
                         ("edifici", "periodo_volo"), ("edifici", "tetto"), ("celle_lidar", "tetti")):
            if col not in _colonne(con, tab):
                try:
                    con.execute(f"ALTER TABLE {tab} ADD COLUMN {col} TEXT")
                except sqlite3.OperationalError as e:            # un'altra richiesta l'ha appena aggiunta
                    if "duplicate column" not in str(e):
                        raise
        con.commit()
    finally:
        con.close()


def _leggi_pst(cella: str, edifici: list[dict], cartella: Path, client=None) -> dict:
    """Modo `pst_api`: riquadro 1x1 del PST che contiene il centro della cella, DTM e DSM First (EPSG:4326)."""
    lon, lat = centro_cella(cella)
    try:
        rq = riquadro_pst(lon, lat, client)
    except Exception as e:   # noqa: BLE001
        raise RuntimeError(f"quadro d'unione del PST non raggiungibile: {e}") from e
    if not rq:
        return {}
    t0 = time.time()
    dtm = scarica_pst(rq, "dtm_1x1", cartella, client)
    dsm = scarica_pst(rq, "dsm_first_1x1", cartella, client)
    return {"dtm": dtm, "dsm": dsm, "crs": None, "tavola": rq.get("tavola"), "data_volo": rq.get("data"),
            "anno": anno_volo(rq.get("data")), "periodo": periodo_volo(rq.get("data")), "mb": round((dtm.stat().st_size + dsm.stat().st_size) / 1e6, 1),
            "secondi": round(time.time() - t0, 1), "file": 2}


def _scadenza_stime() -> float:
    """Istante (time.monotonic) entro cui i tetti stimati della cella devono essere finiti: il tempo del guardiano della coda
    dell'api (LIDAR_PST_LAVORO_MAX_S, 900 s) meno il margine del TOML, contato dall'inizio della cella (scaricamenti compresi)."""
    import os
    from .tetti_ortofoto import regole
    try:
        margine = float(regole()["stimati"]["margine_guardiano"])
        massimo = float(os.environ.get("LIDAR_PST_LAVORO_MAX_S", "900"))
    except (KeyError, ValueError, OSError):
        margine, massimo = 120.0, 900.0
    return time.monotonic() + max(30.0, massimo - margine)


def calcola_cella(file: Path, cella: str, cartella_tmp: Path, client=None, fonti: list[dict] | None = None, foto=None) -> dict:
    """LiDAR sul momento per una cella del GeoPackage (tappa 3: fonti del registro `fonti/lidar_momento.toml`).

    Le fonti attive che toccano la cella si provano in ordine di priorità (la più recente prima); ogni fonte misura solo
    le sagome che le precedenti non coprono (meno di 10 m² di pixel validi). Per ogni fonte: raster della sola porzione
    utile in una cartella temporanea, misura, cartella cancellata. Altezza, quota, pixel, anno e `fonte_lidar` nel
    GeoPackage; in `celle_lidar` la fonte (o le fonti) usate e quelle provate. Restituisce la riga di celle_lidar (con
    `mb` e `secondi`). (31/12/2026) `foto` = tessere dell'ortofoto per i tetti stimati (`tetti_stimati.innesta`), entro il tempo
    del guardiano della coda (LIDAR_PST_LAVORO_MAX_S) meno un margine."""
    import shutil
    from . import lidar_momento as LM
    from . import tetti_dsm as TD
    quando = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    aggiorna_schema(file)
    eds = sagome(file, [cella])
    prec = _riga_cella(file, cella)
    gia: set[str] = set()
    if fonti is None:
        fonti = LM.fonti_per_cella(cella)
        # (10/12/2026 sera) cella già fatta che torna in coda solo per fonti nuove di priorità più bassa (es. IRIDE dopo il
        # PST): si provano solo quelle, sulle sagome ancora senza altezza; le misure già fatte restano. Una fonte nuova
        # più prioritaria invece rifà tutto (la più recente vince).
        # (10/12/2026, forma dei tetti) una cella misurata senza la forma dei tetti, o con una versione vecchia delle regole,
        # si rifà tutta una volta
        if prec and prec.get("stato") == "fatto" and prec.get("fonti_provate") and prec.get("tetti") == TD.versione():
            gia = set(filter(None, prec["fonti_provate"].split(",")))
            nuove = [f for f in fonti if f["id"] not in gia]
            vecchie = [f["priorita"] for f in fonti if f["id"] in gia]
            if nuove and vecchie and min(f["priorita"] for f in nuove) > max(vecchie):
                fonti = nuove
            else:
                gia = set()
    restano = list(eds) if not gia else [e for e in eds if e.get("h_lidar") is None]
    risultati: dict[int, tuple[dict, dict, dict]] = {}       # fid → (misura, fonte, meta)
    tetti: dict[int, dict] = {}                              # fid → forma del tetto (tetti_dsm), dalla fonte che la copre
    provate, usate, errori, mb, t0 = [], [], [], 0.0, time.time()
    stimati: dict = {}
    fine = _scadenza_stime() if foto is not None else None
    meta_principale: dict = {}
    for f in fonti:
        if not restano and eds:
            provate.append(f["id"])                         # niente da misurare: la fonte conta come vista
            continue
        tmp = Path(tempfile.mkdtemp(prefix=f"lidar_{f['id']}_{cella}_", dir=cartella_tmp))
        try:
            if f["modo"] == "pst_api":
                meta = _leggi_pst(cella, restano, tmp, client)
            else:
                meta = LM.LETTORI[f["modo"]](f, restano, tmp, client, LM.riquadro_cella(cella))
            provate.append(f["id"])
            if not meta:
                continue
            mb += meta.get("mb") or 0
            m = misura(meta["dtm"], meta["dsm"], restano, meta.get("crs"))
            try:                                             # forma dei tetti sugli stessi raster (nessun download in più)
                fm = TD.forme(meta["dtm"], meta["dsm"], restano, meta.get("crs"), m, tecnica=f.get("tecnica"),
                              fonte=f["id"], anno=meta.get("anno") or f.get("anno"), foto=foto, scadenza=fine, conteggi=stimati)
            except Exception as e:   # noqa: BLE001 - la forma è un di più: l'altezza resta
                log.warning("tetti %s cella %s: %s", f["id"], cella, e)
                fm = {}
        except Exception as e:   # noqa: BLE001 - rete o servizio giù: si passa alla fonte successiva
            errori.append(f"{f['id']}: {e}")
            log.warning("LiDAR %s cella %s: %s", f["id"], cella, e)
            continue
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        anno = meta.get("anno") or f.get("anno")
        coperte = 0
        for e in restano:
            v = m.get(e["fid"])
            if v is None:
                continue
            vecchio = risultati.get(e["fid"])
            if v["coperta"] or vecchio is None:
                risultati[e["fid"]] = (v, f, dict(meta, anno=anno))
            if e["fid"] in fm and (v["coperta"] or e["fid"] not in tetti):
                tetti[e["fid"]] = fm[e["fid"]]
            coperte += bool(v["coperta"])
        if coperte:
            usate.append(f["id"])
            meta_principale = meta_principale or dict(meta, anno=anno)
        restano = [e for e in restano if not (risultati.get(e["fid"]) and risultati[e["fid"]][0]["coperta"])]
    if tetti:
        con = sqlite3.connect(file, timeout=60)
        try:
            con.executemany("UPDATE edifici SET tetto = ? WHERE fid = ?", [(TD.in_json(t), fid) for fid, t in tetti.items()])
            con.commit()
        finally:
            con.close()
    if gia:                                               # calcolo solo delle fonti nuove: la cella resta «fatto»
        con = sqlite3.connect(file, timeout=60)
        try:
            con.executemany("UPDATE edifici SET h_lidar = ?, quota_lidar = ?, pixel_lidar = ?, anno_volo = ?, fonte_lidar = ?, "
                            "periodo_volo = ? WHERE fid = ?",
                            [(v["h"], v["quota"], v["pixel"], meta.get("anno"), f["id"], meta.get("periodo"), fid)
                             for fid, (v, f, meta) in risultati.items() if v["coperta"] and v["h"] is not None])
            con.commit()
        finally:
            con.close()
        nuove_h = {fid for fid, (v, _f, _m) in risultati.items() if v["coperta"] and v["h"] is not None}
        prima_h = {e["fid"] for e in eds if e.get("h_lidar") is not None}
        ok = [x for x in provate if not any(err.startswith(f"{x}:") for err in errori)]   # una fonte in errore si riprova
        anni = sorted({a for a in [prec.get("anno")] + [m.get("anno") for v, _f, m in risultati.values() if v["coperta"]] if a})
        riga = {"stato": "fatto", "quando": quando, "tavola": prec.get("tavola"), "data_volo": prec.get("data_volo"),
                "anno": anni[-1] if anni else None, "edifici": len(eds), "con_altezza": len(prima_h | nuove_h),
                "fonte": ",".join(dict.fromkeys(list(filter(None, (prec.get("fonte") or "").split(","))) + usate)),
                "fonti_provate": ",".join(dict.fromkeys(list(filter(None, prec["fonti_provate"].split(","))) + ok)),
                "mb": round(mb, 1), "secondi": round(time.time() - t0, 1), "solo_fonti_nuove": True, "tetti": TD.versione()}
        if errori:
            riga["errori"] = errori
        _segna(file, cella, riga)
        return riga
    if errori and not usate:
        _segna(file, cella, {"stato": "errore", "quando": quando, "edifici": len(eds), "fonti_provate": ",".join(provate)})
        raise RuntimeError(f"LiDAR della cella {cella} non calcolato: {'; '.join(errori)}")
    if not usate and not risultati:
        riga = {"stato": "non_disponibile", "quando": quando, "edifici": len(eds), "con_altezza": 0,
                "fonti_provate": ",".join(provate), "tetti": TD.versione()}
        _segna(file, cella, riga)
        return riga
    con = sqlite3.connect(file, timeout=60)
    try:
        con.executemany("UPDATE edifici SET h_lidar = ?, quota_lidar = ?, pixel_lidar = ?, anno_volo = ?, fonte_lidar = ?, "
                        "periodo_volo = ? WHERE fid = ?",
                        [(v["h"] if v["coperta"] else None, v["quota"], v["pixel"], meta.get("anno"), f["id"], meta.get("periodo"), fid)
                         for fid, (v, f, meta) in risultati.items()])
        con.commit()
    finally:
        con.close()
    anni = sorted({meta.get("anno") for _v, _f, meta in risultati.values() if meta.get("anno")})
    riga = {"stato": "fatto", "quando": quando, "tavola": meta_principale.get("tavola"),
            "data_volo": meta_principale.get("data_volo"), "anno": anni[-1] if anni else None,
            "edifici": len(eds), "con_altezza": sum(1 for v, _f, _m in risultati.values() if v["h"] is not None and v["coperta"]),
            "fonte": ",".join(usate), "fonti_provate": ",".join(provate), "mb": round(mb, 1),
            "secondi": round(time.time() - t0, 1), "tetti": TD.versione(), "con_tetto": len(tetti)}
    if stimati:
        riga["stimati"] = stimati                            # solo nel registro dell'api
    if errori:
        riga["errori"] = errori
    _segna(file, cella, riga)
    return riga


def togli_fonte(file: Path, fonte_id: str) -> dict:
    """(10/12/2026) Toglie dal GeoPackage le misure di una fonte del registro (es. `iride_hrdem` se la licenza viene
    negata): altezza, quota, pixel e anno delle sagome con `fonte_lidar` = fonte tornano vuoti, e le celle in cui la
    fonte è stata usata o provata si cancellano da `celle_lidar`, così l'api le ricalcola con le fonti rimaste (dopo aver
    messo la fonte «in_attesa» nel registro). Dal 16/12/2026 si svuotano anche le forme dei tetti (`edifici.tetto`)
    misurate da quella fonte. Restituisce {sagome, tetti, celle}."""
    if not fonte_id or fonte_id == "pst":
        raise ValueError("indicare una fonte del registro diversa dal PST")
    aggiorna_schema(file)
    con = sqlite3.connect(file, timeout=60)
    try:
        n = con.execute("UPDATE edifici SET h_lidar = NULL, quota_lidar = NULL, pixel_lidar = NULL, anno_volo = NULL, "
                        "periodo_volo = NULL, fonte_lidar = NULL WHERE fonte_lidar = ?", (fonte_id,)).rowcount
        tetti = []
        for fid, js in con.execute("SELECT fid, tetto FROM edifici WHERE tetto IS NOT NULL").fetchall():
            try:
                f_t = (json.loads(js) or {}).get("fonte")
            except (TypeError, ValueError):
                f_t = None
            if f_t == fonte_id:
                tetti.append(fid)
        con.executemany("UPDATE edifici SET tetto = NULL WHERE fid = ?", [(x,) for x in tetti])
        celle = [r[0] for r in con.execute("SELECT cella, fonte, fonti_provate FROM celle_lidar").fetchall()
                 if fonte_id in (r[1] or "").split(",") or fonte_id in (r[2] or "").split(",")]
        con.executemany("DELETE FROM celle_lidar WHERE cella = ?", [(c,) for c in celle])
        con.commit()
    finally:
        con.close()
    return {"sagome": n, "tetti": len(tetti), "celle": len(celle)}


def _riga_cella(file: Path, cella: str) -> dict:
    """Riga di celle_lidar della cella (tutte le colonne), {} se non c'è."""
    con = sqlite3.connect(file, timeout=60)
    con.row_factory = sqlite3.Row
    try:
        r = con.execute("SELECT * FROM celle_lidar WHERE cella = ?", (cella,)).fetchone()
        return dict(r) if r else {}
    finally:
        con.close()


def _segna(file: Path, cella: str, riga: dict) -> None:
    aggiorna_schema(file)
    con = sqlite3.connect(file, timeout=60)
    try:
        con.execute("INSERT OR REPLACE INTO celle_lidar (cella, stato, tavola, data_volo, anno, edifici, con_altezza, quando, "
                    "fonte, fonti_provate, tetti) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (cella, riga["stato"], riga.get("tavola"), riga.get("data_volo"), riga.get("anno"), riga.get("edifici"),
                     riga.get("con_altezza"), riga["quando"], riga.get("fonte"), riga.get("fonti_provate"), riga.get("tetti")))
        con.commit()
    finally:
        con.close()


# ------------------------------------------------------------------------------------------- dalla riga al corpo
def _m(v: float) -> str:
    return f"{float(v):g}".replace(".", ",")


def proprieta_altezza(e: dict) -> dict:
    """Proprietà di altezza e quota di una sagoma DBSN dal GeoPackage (solo quello che c'è: LiDAR, altezza regionale e
    quota)."""
    p = {}
    fl = e.get("fonte_lidar") or "pst"                   # tappa 3: righe senza fonte = PST (scritte prima)
    from .lidar_momento import spenta
    if spenta(fl):                                       # (16/12/2026) fonte spenta nel registro (IRIDE): misura ignorata
        e = dict(e, h_lidar=None, quota_lidar=None, pixel_lidar=None, anno_volo=None, periodo_volo=None, fonte_lidar=None)
        fl = "pst"
    if e.get("h_lidar") is not None or e.get("quota_lidar") is not None:
        from .lidar_momento import fonte as voce
        v = voce(fl)
    if e.get("h_lidar") is not None:
        h, anno = float(e["h_lidar"]), e.get("anno_volo")
        if fl == "pst":
            # (07/12/2026) celle con più date di volo: si mostrano tutte, come intervallo («voli 2010–2016»)
            per = e.get("periodo_volo") or (str(anno) if anno else None)
            p.update(gronda=h, altezza=h, piani=max(1, round(h / 3)), origine_altezza="pst_lidar",
                     qualita=f"misurata (LiDAR PST{f', {testo_volo(per)}' if per else ''})", anno_volo=anno,
                     **({"periodo_volo": per} if per else {}),
                     fonte_altezza=f"LiDAR PST del MASE{f' ({testo_volo(per)})' if per else ''}: 90° percentile di DSM − DTM su "
                                   f"{e.get('pixel_lidar')} pixel ({h:g} m)")
        else:
            from .lidar_momento import testo_anno
            nome, ta = v.get("nome_breve") or v["nome"], testo_anno(v, anno)   # Bolzano: «2013 (data della scheda)»
            p.update(gronda=h, altezza=h, piani=max(1, round(h / 3)), origine_altezza="lidar_regionale",
                     qualita=f"misurata ({nome}{(f', {ta}' if v.get('anno_da_scheda') else f', volo {ta}') if anno else ''})",
                     anno_volo=anno,
                     fonte_altezza=f"{nome}{f' ({ta})' if anno else ''}, {_m(v['risoluzione'])} m: 90° percentile di DSM − DTM "
                                   f"su {e.get('pixel_lidar')} pixel ({h:g} m)")
        p.update(fonte_lidar=fl, licenza_altezza=v["licenza"], attribuzione_altezza=v["attribuzione"])
    if e.get("quota_lidar") is not None:
        p.update(quota_terreno=float(e["quota_lidar"]),
                 fonte_quota="DTM LiDAR PST 1 m" if fl == "pst" else f"DTM {v.get('nome_breve') or v['nome']} {_m(v['risoluzione'])} m")
    elif e.get("quota_regionale") is not None:
        p.update(quota_terreno=float(e["quota_regionale"]), fonte_quota="quota della base nel DB topografico regionale")
    elif e.get("quota_dbsn") is not None:
        p.update(quota_terreno=float(e["quota_dbsn"]), fonte_quota="quota della sagoma DBSN")
    if e.get("h_regionale") is not None:          # D2 (30/11/2026 pomeriggio): vale l'altezza regionale valida, poi il LiDAR
        from .altezze_regionali import con_misura_regionale
        p = con_misura_regionale(e, p)
    if e.get("h_mase") is not None and "origine_altezza" not in p:   # (31/12/2026) dopo DB regionale e LiDAR, prima di OSM
        from .altezze_italia import con_mase
        p = con_mase(e, p)
    if e.get("tetto"):                            # (10/12/2026) forma del tetto dal DSM (tetti_dsm.py)
        import json
        try:
            t = json.loads(e["tetto"])
        except (TypeError, ValueError):
            t = None
        if t and spenta(t.get("fonte")):                 # (16/12/2026) forma misurata da una fonte spenta (IRIDE)
            t = None
        if t and (t.get("stimato") or t.get("nota")):    # (31/12/2026) falde stimate da ortofoto e LiDAR
            from . import tetti_stimati as TS
            if TS.acceso():
                t.pop("senza_stima", None)
            else:
                t = TS.spegni(t)
        if t:
            p["tetto"] = t
            # muri fino alla gronda misurata quando l'altezza è quella del rilievo (il 90° percentile sta vicino al colmo);
            # con l'altezza del DB regionale (D2) la gronda resta quella regionale e la pagina sposta le falde
            if p.get("origine_altezza") in ("pst_lidar", "lidar_regionale") and t.get("gronda") is not None:
                p["gronda"] = t["gronda"]
                if t.get("colmo") is not None and t["colmo"] > t["gronda"]:
                    p["colmo"] = t["colmo"]
    return p


def altezze_da_vicini_lidar(features: list[dict], raggio: float = 200.0, minimo: int = 3) -> int:
    """Sagome ancora a 9 m fissi → mediana dei vicini misurati (LiDAR o DB topografico regionale) entro `raggio` m (origine
    `lidar_vicini`)."""
    from .osm_campione import _centro
    con = []
    for f in features:
        p = f.get("properties") or {}
        if p.get("origine_altezza") in ("pst_lidar", "lidar_regionale", "regionale"):   # anche le altezze regionali (30/11)
            c = _centro(f.get("geometry"))
            if c is not None:
                con.append((c[0], c[1], float(p["gronda"])))
    if not con:
        return 0
    lat0 = sum(v[1] for v in con) / len(con)
    kx, ky = 111320.0 * math.cos(math.radians(lat0)), 110574.0
    n = 0
    for f in features:
        p = f.get("properties") or {}
        if p.get("origine_altezza") != "fissa":
            continue
        c = _centro(f.get("geometry"))
        if c is None:
            continue
        hs = sorted(h for lo, la, h in con if ((lo - c[0]) * kx) ** 2 + ((la - c[1]) * ky) ** 2 <= raggio * raggio)
        if len(hs) < minimo:
            continue
        m = hs[len(hs) // 2] if len(hs) % 2 else (hs[len(hs) // 2 - 1] + hs[len(hs) // 2]) / 2
        h = round(m * 2) / 2
        p.update(gronda=h, altezza=h, piani=max(1, round(h / 3)), qualita="stima", origine_altezza="lidar_vicini",
                 fonte_altezza=f"stima: mediana dei vicini misurati dal LiDAR o dal DB regionale ({len(hs)} entro {raggio:g} m: {h:g} m)")
        n += 1
    return n
