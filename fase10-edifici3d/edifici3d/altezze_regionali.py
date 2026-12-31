"""Altezze dai DB topografici regionali come colonne del GeoPackage DBSN (tappa 2 del piano delle altezze, 30/11/2026).

Le sagome del DBSN (`dbsn.py`, ODbL 1.0) non hanno altezze. Dove la Regione pubblica un DB topografico con l'altezza per
corpo (prima regione: **Lombardia**, DBGT classe 020101 «Unità volumetrica», `UN_VOL_AV`, CC BY 4.0) l'altezza si
attacca alla sagoma DBSN una volta per provincia, con il comando

    python -m edifici3d dbsn-altezze --regione lombardia [--province LO,CR] --lavoro /lavoro --uscita /dati/dbsn

Colonne aggiunte alla tabella `edifici` con `ALTER TABLE` (idempotente: i GeoPackage già fatti restano validi e l'api li
legge anche senza): `h_regionale` (gronda, m), `colmo_regionale` (m, solo se più alto della gronda), `quota_regionale`
(m s.l.m. della base), `fonte_regionale` (fonte del DB, chiave per l'attribuzione), `anno_regionale`, `licenza_regionale`
(«CC BY 4.0 (Regione Lombardia)»), `corpi_regionali` (quanti corpi regionali). Tabella `pezzi_regionali` per riprendere
un lavoro interrotto; voce `altezze_regionali` nella tabella `info`.

Passi per provincia:
1. pezzi di 0,05° (5 × 5 celle del PST) con almeno una sagoma DBSN;
2. per ogni pezzo, unità volumetriche dal servizio della Regione a pagine (`regionali.scarica_campione`, riquadro del
   pezzo più 100 m) in un GeoJSON temporaneo in `--lavoro`, letto con l'adattatore della regione (`regionali.corpi`) e
   cancellato subito;
3. abbinamento (`abbina`, in metri, UTM 32N): per ogni sagoma DBSN i corpi regionali che le stanno dentro per almeno metà
   della loro area più quello con la sovrapposizione più grande; la sagoma è abbinata se questi corpi coprono almeno il
   50 % della sagoma, oppure se il corpo migliore ha IoU ≥ 0,5. Gronda = media delle altezze dei corpi al suolo pesata
   sull'area sovrapposta; colmo = sommità più alta fra tutti i corpi (sporgenze e porzioni sovrapposte comprese, mai i
   sotterranei); quota = media pesata delle basi dei corpi al suolo;
4. scarti con `plausibilita.giudica` (stessa regola del DBTR: snellezza, oltre 150 m, torrini) e altezze sotto 1,5 m:
   l'altezza non si scrive (resta la fonte, per dire che il pezzo è fatto) e la sagoma passa al LiDAR, a OSM, ai vicini;
5. anno della misura: data del dato regionale (`DATA_INI` del DBGT, «inizio validità») se c'è, altrimenti l'anno
   dell'edizione dichiarato in `fonti/regioni.toml` (`anno_edizione`).

**D2 (decisione di Paolo del 30/11/2026, modificata nel pomeriggio):** dove la sagoma ha un'altezza valida del DB regionale
(`h_regionale` fra `H_MIN_REG` e `H_MAX_REG`, gli scarti di `plausibilita.py` non si scrivono) **vale quella** (gronda),
qualunque sia l'anno del LiDAR; il LiDAR (`pst_lidar`, `lidar_regionale`) vale solo dove la regione non dà un'altezza
valida o la sagoma non è abbinata (`con_misura_regionale`, chiamata da `dbsn.proprieta_altezza`). La scheda riporta
sempre anche l'altra misura (`altra_misura: {origine, altezza, anno}`). Licenza del corpo: «ODbL 1.0; altezza CC BY 4.0
(Regione Lombardia)».
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import math
import shutil
import sqlite3
import time
import tomllib
from collections import Counter
from pathlib import Path

log = logging.getLogger(__name__)

QUI = Path(__file__).resolve().parent.parent

# regioni con un DB topografico con le altezze per corpo, lette con gli adattatori di `regionali.py`
REGIONI = {
    "lombardia": {
        "nome": "Lombardia", "ente": "Regione Lombardia", "zona": "lombardia", "adattatore": "lombardia_dbgt",
        # uguali a quelli dell'adattatore (prova in tests/test_altezze_regionali.py): l'immagine dell'api non ha
        # regionali.py né gli adattatori, solo questo modulo
        "fonte": "DBGT Lombardia – Unità volumetrica (020101)",
        "attribuzione": "Regione Lombardia – DBGT, Unità volumetrica (CC BY 4.0)",
        "campo_data": "DATA_INI", "porzioni_escluse": ("08",), "porzioni_suolo": ("01",),
        "province": ["BG", "BS", "CO", "CR", "LC", "LO", "MB", "MI", "MN", "PV", "SO", "VA"],
    },
    # (31/12/2026) tutta la regione da un file solo: UVL del DBTR edizione 2021 dentro EUBUCCO v0.2 (edifici3d/eubucco.py).
    # Il file è una banca dati ODbL, come le sagome DBSN: la licenza dell'altezza è ODbL, non la CC BY del DBTR.
    "emilia_romagna": {
        "nome": "Emilia-Romagna", "ente": "Regione Emilia-Romagna", "archivio": "eubucco",
        "fonte": "DBTR Emilia-Romagna – UVL 2021 (da EUBUCCO v0.2)",
        "attribuzione": "Regione Emilia-Romagna – DBTR, Unità volumetrica, edizione 2021 (CC BY), da EUBUCCO v0.2 (ODbL 1.0)",
        "province": ["BO", "FC", "FE", "MO", "PC", "PR", "RA", "RE", "RN"],
    },
}
COLONNE = (("h_regionale", "REAL"), ("colmo_regionale", "REAL"), ("quota_regionale", "REAL"), ("fonte_regionale", "TEXT"),
           ("anno_regionale", "INTEGER"), ("licenza_regionale", "TEXT"), ("corpi_regionali", "INTEGER"))
CRS_METRICO = "EPSG:32632"
PEZZO = 0.05                 # gradi: 5 × 5 celle del PST
MARGINE_M = 100.0
SOGLIA_DENTRO = 0.5          # un corpo «sta dentro» la sagoma se almeno metà della sua area è nella sagoma
SOGLIA_COPERTURA = 0.5       # la sagoma è abbinata se i corpi ne coprono almeno metà ...
SOGLIA_IOU = 0.5             # ... o se il corpo migliore ha IoU ≥ 0,5
H_MIN_REG = 1.5
H_MAX_REG = 150.0            # oltre: non valida (stesso limite di plausibilita.py)
ORIGINI_LIDAR = ("pst_lidar", "lidar_regionale", "pnrr_lidar")


# ----------------------------------------------------------------------------------------------- colonne e tabelle
def aggiungi_colonne(file: Path) -> list[str]:
    """Aggiunge le colonne regionali e la tabella dei pezzi se mancano; restituisce le colonne aggiunte."""
    con = sqlite3.connect(file, timeout=60)
    try:
        ci = {r[1] for r in con.execute("PRAGMA table_info(edifici)")}
        nuove = [(n, t) for n, t in COLONNE if n not in ci]
        for n, t in nuove:
            con.execute(f"ALTER TABLE edifici ADD COLUMN {n} {t}")
        con.execute("CREATE TABLE IF NOT EXISTS pezzi_regionali (pezzo TEXT PRIMARY KEY, regione TEXT, stato TEXT NOT NULL, "
                    "volumi INTEGER, sagome INTEGER, abbinate INTEGER, con_altezza INTEGER, scartate INTEGER, secondi REAL, "
                    "quando TEXT)")
        con.commit()
        return [n for n, _ in nuove]
    finally:
        con.close()


def anno_edizione(regione: str, file_toml: Path | None = None) -> int | None:
    """`anno_edizione` della fonte «edifici» della regione in fonti/regioni.toml."""
    nome = REGIONI[regione]["nome"]
    d = tomllib.loads(Path(file_toml or QUI / "fonti" / "regioni.toml").read_text(encoding="utf-8"))
    for r in d.get("regione", []):
        if r.get("nome") == nome:
            for f in r.get("fonte", []):
                if f.get("tema") == "edifici" and f.get("anno_edizione"):
                    return int(f["anno_edizione"])
    return None


def anno_da_data(v) -> int | None:
    """Data del dato regionale → anno: millisecondi (ArcGIS), «AAAA-MM-GG…» o «AAAAMMGG»."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if not math.isfinite(v):
            return None
        if 1800 <= v <= 2100:
            return int(v)
        try:
            return dt.datetime.fromtimestamp(v / 1000, dt.timezone.utc).year
        except (OverflowError, OSError, ValueError):
            return None
    s = str(v).strip()
    if s[:4].isdigit() and 1800 <= int(s[:4]) <= 2100:
        return int(s[:4])
    return None


# ----------------------------------------------------------------------------------------------- abbinamento
def abbina(sagome: list, corpi: list[dict]) -> dict[int, dict]:
    """sagome: geometrie shapely in metri; corpi: dict con geom (metri), h (m sopra la base), base (m s.l.m. o None),
    porzione, anno. Restituisce {indice della sagoma: {gronda, colmo, quota, anno, corpi, copertura, iou}} per le sagome
    abbinate (regole in testa al modulo)."""
    from shapely import STRtree, unary_union
    if not sagome or not corpi:
        return {}
    geoms = [c["geom"] for c in corpi]
    albero = STRtree(geoms)
    out = {}
    for i, s in enumerate(sagome):
        if s is None or s.is_empty or s.area <= 0:
            continue
        a_s = s.area
        inter = []
        for j in albero.query(s, predicate="intersects"):
            try:
                a = s.intersection(geoms[j]).area
            except Exception:   # noqa: BLE001 - geometria regionale rovinata
                continue
            if a > 0.01:
                inter.append((int(j), a))
        if not inter:
            continue
        best, a_best = max(inter, key=lambda x: x[1])
        iou = a_best / (a_s + geoms[best].area - a_best)
        scelti = {j: a for j, a in inter if a >= SOGLIA_DENTRO * geoms[j].area}
        scelti[best] = a_best
        copertura = unary_union([geoms[j] for j in scelti]).intersection(s).area / a_s if len(scelti) > 1 else a_best / a_s
        if copertura < SOGLIA_COPERTURA and iou < SOGLIA_IOU:
            continue
        suolo = {j: a for j, a in scelti.items() if corpi[j].get("suolo", True)} or scelti
        peso = sum(suolo.values())
        gronda = sum(corpi[j]["h"] * a for j, a in suolo.items()) / peso
        basi = [(corpi[j]["base"], a) for j, a in suolo.items() if corpi[j].get("base") is not None]
        quota = sum(b * a for b, a in basi) / sum(a for _, a in basi) if basi else None
        cime = [max(corpi[j]["h"] for j in scelti)]
        if quota is not None:
            cime += [corpi[j]["base"] + corpi[j]["h"] - quota for j in scelti if corpi[j].get("base") is not None]
        colmo = max(cime)
        anno = corpi[max(scelti, key=lambda j: scelti[j])].get("anno")
        out[i] = {"gronda": round(gronda, 1), "colmo": round(colmo, 1) if colmo - gronda >= 0.5 else None,
                  "quota": round(quota, 1) if quota is not None else None, "anno": anno, "corpi": len(scelti),
                  "copertura": round(min(copertura, 1.0), 3), "iou": round(iou, 3)}
    return out


def scarta(sagome: list, esiti: dict[int, dict]) -> dict[int, str]:
    """Altezze non plausibili (regola di `plausibilita.py`, sagome in metri) o troppo basse → {indice: motivo}."""
    from . import plausibilita as PL
    el, idx = [], []
    for i, s in enumerate(sagome):
        if s is None or s.is_empty:
            continue
        g = max(s.geoms, key=lambda x: x.area) if s.geom_type == "MultiPolygon" else s
        if g.geom_type != "Polygon":
            continue
        e = esiti.get(i)
        el.append({"anello": list(g.exterior.coords)[:-1], "area": g.area, "gronda": e["gronda"] if e else None,
                   "destinazione": None, "tipo": None, "uso": None})
        idx.append(i)
    out = {idx[k]: f"altezza non plausibile ({PL.testo_metri(v['scartata'])} m)" for k, v in PL.giudica(el).items()}
    for i, e in esiti.items():
        if i not in out and e["gronda"] < H_MIN_REG:
            out[i] = f"altezza sotto {PL.testo_metri(H_MIN_REG)} m ({PL.testo_metri(e['gronda'])} m)"
    return out


# ----------------------------------------------------------------------------------------------- pezzi e lettura
def pezzi(file: Path) -> dict[str, list[str]]:
    """{pezzo: [celle]} per le celle con sagome DBSN; il pezzo è l'angolo sud-ovest × 20 («188_901» = 9,40° E 45,05° N)."""
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        celle = [r[0] for r in con.execute("SELECT DISTINCT cella FROM edifici")]
    finally:
        con.close()
    out: dict[str, list[str]] = {}
    passo = round(PEZZO / 0.01)
    for c in celle:
        i, j = (int(x) for x in c.split("_"))
        out.setdefault(f"{i // passo}_{j // passo}", []).append(c)
    return dict(sorted(out.items()))


def riquadro_pezzo(pezzo: str) -> tuple[float, float, float, float]:
    i, j = (int(x) for x in pezzo.split("_"))
    return i * PEZZO, j * PEZZO, (i + 1) * PEZZO, (j + 1) * PEZZO


def corpi_regionali(righe, regione: str, anno_ed: int | None) -> tuple[list[dict], Counter]:
    """Righe (proprietà, geometria WGS84 con z) del servizio → corpi in metri per `abbina`, con l'adattatore della
    regione. Restituisce anche il conteggio degli scarti."""
    from . import regionali as R
    cfg = REGIONI[regione]
    a = R.ADATTATORI[cfg["adattatore"]]
    scarti = Counter()
    tenute, date = [], {}
    for p, g in righe:
        p = R.nomi_completi(p)
        if str(p.get("UN_VOL_POR") or "").strip() in cfg["porzioni_escluse"]:
            scarti["sotterranei"] += 1
            continue
        tenute.append((p, g))
        date[str(p.get("CLASSID") or p.get("OBJECTID"))] = p.get(cfg["campo_data"])
    cs, res = R.corpi(tenute, a, CRS_METRICO, "EPSG:4326")
    scarti.update(res["scarti"])
    out = []
    for c in cs:
        g = c.sagoma if c.sagoma.is_valid else c.sagoma.buffer(0)
        if g.is_empty:
            continue
        anno = anno_da_data(date.get(c.id))
        out.append({"geom": g, "h": float(c.gronda), "base": c.quota_terreno, "id": c.id,
                    "porzione": (c.extra or {}).get("porzione"),
                    "suolo": str((c.extra or {}).get("porzione") or "01").strip() in cfg["porzioni_suolo"],
                    "anno": anno or anno_ed, "anno_da_data": anno is not None})
    return out, scarti


def _metrici(eds: list[dict]) -> list:
    from pyproj import Transformer
    from shapely.ops import transform
    tr = Transformer.from_crs("EPSG:4326", CRS_METRICO, always_xy=True).transform
    out = []
    for e in eds:
        try:
            g = transform(tr, e["geom"])
            out.append(g if g.is_valid else g.buffer(0))
        except Exception:   # noqa: BLE001
            out.append(None)
    return out


def scarica_pezzo(fonte: dict, riquadro_wgs, dest: Path, client=None, pausa: float = 0.5) -> list:
    """Unità volumetriche che toccano il pezzo (+ MARGINE_M), a pagine, nel GeoJSON temporaneo `dest`; restituisce le righe
    (proprietà, geometria) e cancella il file."""
    from pyproj import Transformer
    from shapely.geometry import shape
    from . import regionali as R
    crs = fonte.get("crs_servizio", "EPSG:4326")
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    xs, ys = tr.transform([riquadro_wgs[0], riquadro_wgs[2], riquadro_wgs[0], riquadro_wgs[2]],
                          [riquadro_wgs[1], riquadro_wgs[1], riquadro_wgs[3], riquadro_wgs[3]])
    rq = (min(xs) - MARGINE_M, min(ys) - MARGINE_M, max(xs) + MARGINE_M, max(ys) + MARGINE_M)
    try:
        R.scarica_campione(fonte, rq, dest, max_oggetti=10 ** 7, pagina=int(fonte.get("pagina", 2000)), client=client,
                           pausa=pausa)
        fc = json.loads(Path(dest).read_text(encoding="utf-8"))
    finally:
        Path(dest).unlink(missing_ok=True)
    visti, righe = set(), []
    for f in fc.get("features", []):
        k = f.get("id") or (f.get("properties") or {}).get("OBJECTID")
        if k is not None and k in visti:
            continue
        visti.add(k)
        righe.append((f.get("properties") or {}, shape(f["geometry"]) if f.get("geometry") else None))
    return righe


# ----------------------------------------------------------------------------------------------- provincia
def scrivi_pezzo(file: Path, eds: list[dict], esiti: dict[int, dict], scarti: dict[int, str], fonte: str, licenza: str,
                 pezzo: str, regione: str, volumi: int, secondi: float) -> dict:
    righe = []
    for i, e in enumerate(eds):
        x = esiti.get(i)
        if x is None:
            righe.append((None, None, None, None, None, None, None, e["fid"]))
        elif i in scarti:
            righe.append((None, None, x["quota"], fonte, x["anno"], licenza, x["corpi"], e["fid"]))
        else:
            righe.append((x["gronda"], x["colmo"], x["quota"], fonte, x["anno"], licenza, x["corpi"], e["fid"]))
    riga = {"stato": "fatto", "volumi": volumi, "sagome": len(eds), "abbinate": len(esiti),
            "con_altezza": sum(1 for i in esiti if i not in scarti), "scartate": len(scarti), "secondi": round(secondi, 1)}
    con = sqlite3.connect(file, timeout=60)
    try:
        con.executemany("UPDATE edifici SET h_regionale = ?, colmo_regionale = ?, quota_regionale = ?, fonte_regionale = ?, "
                        "anno_regionale = ?, licenza_regionale = ?, corpi_regionali = ? WHERE fid = ?", righe)
        con.execute("INSERT OR REPLACE INTO pezzi_regionali VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (pezzo, regione, riga["stato"], volumi, len(eds), riga["abbinate"], riga["con_altezza"], len(scarti),
                     riga["secondi"], dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
        con.commit()
    finally:
        con.close()
    return riga


def elabora_provincia(file: Path, regione: str, lavoro: Path, client=None, rifai: bool = False,
                      solo_pezzi: list[str] | None = None, pausa: float = 0.5, archivio: Path | None = None) -> dict:
    """Altezze regionali per tutte le sagome di un GeoPackage DBSN; i pezzi già fatti si saltano (salvo `rifai`).
    `archivio`: SQLite dei corpi per le regioni che non si leggono dal servizio (Emilia-Romagna, `eubucco.py`)."""
    from . import dbsn as DB
    cfg = REGIONI[regione]
    corpi_locali = None
    if cfg.get("archivio") == "eubucco":
        from . import eubucco as EU
        if archivio is None:
            raise ValueError(f"{cfg['nome']}: serve l'archivio dei corpi ({EU.nome_sqlite(regione)})")
        fonte_cfg = EU.fonte(regione)              # licenza, anno e stato da fonti/eubucco.toml
        corpi_locali = EU.apri(archivio)
        if dict(corpi_locali.execute("SELECT chiave, valore FROM info")).get("height_source") != fonte_cfg["height_source"]:
            raise ValueError(f"{archivio}: non contiene i corpi di {fonte_cfg['height_source']}")
        licenza, anno_ed = fonte_cfg["licenza"], fonte_cfg["anno"]
    else:
        from . import fonti as F
        from . import regionali as R
        fonte_cfg = F.carica_zona(cfg["zona"])["fonti"]["edifici"]
        licenza = f"{R.ADATTATORI[cfg['adattatore']].licenza} ({cfg['ente']})"
        anno_ed = anno_edizione(regione)
    file = Path(file)
    t0 = time.time()
    aggiunte = aggiungi_colonne(file)
    peso0 = file.stat().st_size
    con = sqlite3.connect(file, timeout=60)
    try:
        fatti = {r[0] for r in con.execute("SELECT pezzo FROM pezzi_regionali WHERE stato = 'fatto'")}
    finally:
        con.close()
    tmp = Path(lavoro) / f"regionali_{file.stem}"
    tmp.mkdir(parents=True, exist_ok=True)
    tot = Counter()
    errori = []
    tutti = pezzi(file)
    try:
        for pz, celle in tutti.items():
            if solo_pezzi and pz not in solo_pezzi:
                continue
            if pz in fatti and not rifai:
                tot["pezzi_saltati"] += 1
                continue
            t1 = time.time()
            rq = riquadro_pezzo(pz)
            try:
                if corpi_locali is not None:
                    cs, sc = EU.volumi(corpi_locali, rq, anno_ed, MARGINE_M), Counter()
                    volumi = len(cs)
                else:
                    righe = scarica_pezzo(fonte_cfg, rq, tmp / f"{pz}.geojson", client, pausa)
                    volumi = len(righe)
            except Exception as e:   # noqa: BLE001 - servizio giù: si segna e si va avanti
                errori.append({"pezzo": pz, "errore": str(e)[:300]})
                log.warning("altezze regionali %s %s: %s", file.stem, pz, e)
                continue
            if corpi_locali is None:
                cs, sc = corpi_regionali(righe, regione, anno_ed)
            eds = DB.sagome(file, celle)
            sm = _metrici(eds)
            esiti = abbina(sm, cs)
            scarti = scarta(sm, esiti)
            r = scrivi_pezzo(file, eds, esiti, scarti, cfg["fonte"], licenza, pz, regione, volumi, time.time() - t1)
            tot.update({"pezzi": 1, "volumi": volumi, "corpi": len(cs), "sagome": r["sagome"], "abbinate": r["abbinate"],
                        "con_altezza": r["con_altezza"], "scartate": r["scartate"],
                        "anni_da_data": sum(1 for c in cs if c["anno_da_data"])})
            tot.update({f"scarti_lettura: {k}": v for k, v in sc.items()})
            log.info("altezze regionali %s %s: %s", file.stem, pz, r)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if corpi_locali is not None:
            corpi_locali.close()
    con = sqlite3.connect(file, timeout=60)
    try:
        n, con_h, abb, anni = con.execute(
            "SELECT COUNT(*), SUM(h_regionale IS NOT NULL), SUM(fonte_regionale IS NOT NULL), "
            "GROUP_CONCAT(DISTINCT anno_regionale) FROM edifici").fetchone()
        fatti_ora = con.execute("SELECT COUNT(*) FROM pezzi_regionali WHERE stato = 'fatto'").fetchone()[0]
        voce = {"regione": regione, "fonte": cfg["fonte"], "licenza": licenza, "attribuzione": cfg["attribuzione"],
                "scheda": fonte_cfg.get("scheda"), "anno_edizione": anno_ed, "pezzi_fatti": fatti_ora, "pezzi": len(tutti),
                "abbinate": abb or 0, "con_altezza": con_h or 0,
                "anni": sorted(int(x) for x in str(anni or "").split(",") if x.strip().isdigit()),
                "aggiornato": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        con.execute("INSERT OR REPLACE INTO info VALUES ('altezze_regionali', ?)", (json.dumps(voce, ensure_ascii=False),))
        con.commit()
        if tot["pezzi"]:
            con.execute("VACUUM")         # le righe riscritte lasciano pagine sparse: a Lodi 23,6 → 20,9 MB
    finally:
        con.close()
    return {"sigla": file.stem, "edifici": n, **dict(tot), "abbinate_totali": abb or 0, "con_altezza_totali": con_h or 0,
            "colonne_aggiunte": aggiunte, "errori": errori, "pezzi_totali": len(tutti), "pezzi_fatti": fatti_ora,
            "peso_aggiunto_mb": round((file.stat().st_size - peso0) / 1e6, 2), "secondi": round(time.time() - t0)}


# ----------------------------------------------------------------------------------------------- D2 nella scheda
# Da qui in giù solo la libreria standard: queste funzioni girano anche nell'immagine dell'api (fase 4).
def attribuzione(fonte: str | None) -> str | None:
    """Attribuzione della regione che ha questa `fonte` (es. «Regione Lombardia – DBGT, Unità volumetrica (CC BY 4.0)»)."""
    return next((r["attribuzione"] for r in REGIONI.values() if r["fonte"] == fonte), None)


def testo_metri(x: float) -> str:
    """Come plausibilita.testo_metri: 9.45 → «9,5», 12 → «12»."""
    v = math.floor(x * 10 + 0.5) / 10
    return (str(int(v)) if v == int(v) else f"{v:.1f}").replace(".", ",")


def proprieta_regionale(e: dict) -> dict:
    """Proprietà dell'altezza regionale di una sagoma DBSN (vuote se non c'è)."""
    if e.get("h_regionale") is None:
        return {}
    h, anno = float(e["h_regionale"]), e.get("anno_regionale")
    colmo = float(e["colmo_regionale"]) if e.get("colmo_regionale") is not None else None
    n = e.get("corpi_regionali") or 1
    fonte = e.get("fonte_regionale") or "DB topografico regionale"
    testo = (f"{fonte}{f' ({anno})' if anno else ''}: "
             + (f"gronda {testo_metri(h)} m pesata sull'area di {n} corpi, colmo {testo_metri(colmo)} m (corpo più alto)"
                if n > 1 and colmo else f"altezza {testo_metri(h)} m" + (f" su {n} corpi" if n > 1 else "")))
    p = {"gronda": h, "altezza": h, "piani": max(1, round(h / 3)), "origine_altezza": "regionale",
         "qualita": f"misurata (DB topografico regionale{f', {anno}' if anno else ''})", "anno_regionale": anno,
         "fonte_altezza": testo, "licenza_altezza": e.get("licenza_regionale"),
         "attribuzione_altezza": attribuzione(e.get("fonte_regionale"))}
    if colmo:
        p["colmo"] = colmo
    return p


def con_misura_regionale(e: dict, p: dict) -> dict:
    """D2 (30/11/2026 pomeriggio): `p` (proprietà da `dbsn.proprieta_altezza`, con l'eventuale misura LiDAR) + altezza
    regionale → dove l'altezza regionale è valida vale quella (gronda) e il LiDAR va in `altra_misura`; altrimenti resta
    il LiDAR, con l'altezza regionale (se c'è) in `altra_misura`."""
    reg = proprieta_regionale(e)
    if not reg:
        return p
    lidar = p.get("origine_altezza") in ORIGINI_LIDAR
    if regionale_valida(reg["gronda"]):
        if not lidar:
            return {**p, **reg}
        altra = {"origine": p["origine_altezza"], "altezza": p.get("gronda"), "anno": p.get("anno_volo")}
        if p.get("periodo_volo") and p["periodo_volo"] != str(p.get("anno_volo")):   # 07/12/2026: «2010–2016»
            altra["periodo"] = p["periodo_volo"]
        return {**{k: v for k, v in p.items() if k not in ("anno_volo", "periodo_volo")}, **reg, "altra_misura": altra}
    if not lidar:
        return p                        # altezza regionale non valida e nessun LiDAR: OSM, vicini, GHSL, 9 m
    return {**p, "altra_misura": {"origine": "regionale", "altezza": reg["gronda"], "anno": reg.get("anno_regionale"),
                                  "licenza": reg["licenza_altezza"], "attribuzione": reg["attribuzione_altezza"]}}


def regionale_valida(h) -> bool:
    """Altezza regionale usabile come altezza della sagoma (D2): numero finito fra H_MIN_REG e H_MAX_REG."""
    try:
        h = float(h)
    except (TypeError, ValueError):
        return False
    return math.isfinite(h) and H_MIN_REG <= h <= H_MAX_REG
