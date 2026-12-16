"""Registro delle fonti LiDAR «sul momento» e lettori regionali (fase 10, tappa 3 del piano delle altezze, 30/11/2026).

`fonti/lidar_momento.toml` elenca per ogni fonte area (riquadro WGS84), licenza, attribuzione, risoluzione, anno del volo,
modo di scaricare, priorità (la più recente vince) e stato (`attiva` / `in_attesa`). `dbsn.calcola_cella` chiede qui le
fonti attive che toccano la cella (`fonti_per_cella`) e, per quelle regionali, i due raster della sola porzione utile:

- `scarica_wcs` (Bolzano): GetCoverage WCS 2.0.1 sul riquadro della cella nel sistema della fonte, ritagliato
  all'estensione del servizio; DSM e DTM escono sulla stessa griglia (stessa origine del servizio).
- `scarica_tessere` (Trento; anche `url_tavola`): quadro d'unione WFS → solo le tessere che toccano le sagome della
  cella → ASCII Grid scaricati uno alla volta → mosaico di DSM e DTM sul riquadro delle sagome (stessa griglia per i
  due) → tessere cancellate subito.
- `scarica_stac` (IRIDE dell'ASI, 10/12/2026): ricerca STAC delle tessere DSM e DTM che toccano le sagome (servizio
  Discover, chiave nell'intestazione `x-api-key`) → lettura del **solo riquadro delle sagome** dai GeoTIFF remoti con
  richieste parziali HTTP (`/vsicurl/` sul servizio Sign, niente tessere intere sul disco) → mosaico di DSM e DTM sulla
  stessa griglia. La chiave sta solo nell'ambiente (`chiave_env`, sul server nel `.env`): senza chiave la fonte non si
  usa (`fonti_per_cella` la salta, le celle non la contano come provata).

Il chiamante cancella la cartella temporanea con i due GeoTIFF dopo la misura (nessun raster resta sul server).
Solo libreria standard in testa (tomllib, math): rasterio, pyproj, shapely e httpx si importano dentro le funzioni,
come in `dbsn.py` (lo usa anche l'immagine dell'api).
"""
from __future__ import annotations

import logging
import math
import os
import time
import tomllib
from pathlib import Path

log = logging.getLogger(__name__)

REGISTRO = Path(__file__).resolve().parents[1] / "fonti" / "lidar_momento.toml"
MODI = ("pst_api", "wcs", "tessere_ascii", "url_tavola", "stac_cog")
MODI_ATTESA = MODI + ("da_definire",)
STATI = ("attiva", "in_attesa")
CAMPI = ("id", "stato", "priorita", "nome", "area", "riquadro", "licenza", "attribuzione", "scheda", "risoluzione", "modo")
USER_AGENT = "EuGEnio (https://eugenio.statocritico.it)"
MARGINE_M = 3.0                   # m attorno alle sagome (o alla cella) nei ritagli: il rientro è di 1 m, i raster bastano
NODATA = -9999.0
_cache: dict = {}


# ------------------------------------------------------------------------------------------------------------ registro
def carica(file: Path | None = None) -> list[dict]:
    """Voci del registro, controllate e ordinate per priorità (numero più basso prima). Errore chiaro se una voce è
    incompleta: il registro si legge all'avvio dell'api e a ogni cella (copia in memoria finché il file non cambia)."""
    f = Path(file or REGISTRO)
    try:
        chiave = (str(f), f.stat().st_mtime_ns)
    except OSError:
        log.warning("registro LiDAR %s mancante: solo il PST", f)
        return [dict(PST_PREDEFINITA)]
    if chiave in _cache:
        return _cache[chiave]
    voci = tomllib.loads(f.read_text(encoding="utf-8")).get("fonte", [])
    visti = set()
    for v in voci:
        manca = [c for c in CAMPI if c not in v]
        if manca:
            raise ValueError(f"{f.name}: fonte {v.get('id')} senza {', '.join(manca)}")
        if v["id"] in visti:
            raise ValueError(f"{f.name}: id ripetuto {v['id']}")
        visti.add(v["id"])
        if v["stato"] not in STATI:
            raise ValueError(f"{f.name}: fonte {v['id']}: stato «{v['stato']}» (attiva o in_attesa)")
        if v["modo"] not in (MODI if v["stato"] == "attiva" else MODI_ATTESA):
            raise ValueError(f"{f.name}: fonte {v['id']}: modo «{v['modo']}» non previsto")
        if v["stato"] == "attiva" and v["modo"] == "stac_cog":
            for c in ("discover", "collezione_dsm", "collezione_dtm", "chiave_env"):
                if not v.get(c):
                    raise ValueError(f"{f.name}: fonte attiva {v['id']} senza {c}")
        elif v["stato"] == "attiva" and v["modo"] != "pst_api":
            for c in ("crs", "url_dsm", "url_dtm"):
                if not v.get(c):
                    raise ValueError(f"{f.name}: fonte attiva {v['id']} senza {c}")
            if v["modo"] in ("tessere_ascii", "url_tavola") and not (v.get("quadro_wfs") and v.get("quadro_strato")):
                raise ValueError(f"{f.name}: fonte attiva {v['id']} senza quadro d'unione WFS")
    voci.sort(key=lambda v: (v["priorita"], -(v.get("anno") or 0)))
    _cache.clear()
    _cache[chiave] = voci
    return voci


PST_PREDEFINITA = {"id": "pst", "stato": "attiva", "priorita": 90, "nome": "LiDAR del Piano Straordinario di Telerilevamento del MASE",
                   "nome_breve": "LiDAR PST del MASE", "area": "Italia", "riquadro": [6.6, 35.4, 18.6, 47.1],
                   "licenza": "CC BY 4.0", "scheda": "https://sim.mase.gov.it/pst/", "risoluzione": 1.0, "modo": "pst_api",
                   "attribuzione": "LiDAR del Piano Straordinario di Telerilevamento – Ministero dell'Ambiente e della "
                                   "Sicurezza Energetica (CC BY 4.0)"}


def fonte(id_: str | None, registro: list[dict] | None = None) -> dict:
    """Voce del registro per id (anche in attesa); senza id o sconosciuta: il PST (righe scritte prima della tappa 3)."""
    for v in registro if registro is not None else carica():
        if v["id"] == (id_ or "pst"):
            return v
    return dict(PST_PREDEFINITA, id=id_ or "pst") if (id_ or "pst") == "pst" else dict(PST_PREDEFINITA, id=id_, nome=id_, nome_breve=id_)


def testo_anno(v: dict, anno) -> str:
    """Anno da mostrare per una misura della fonte `v`: «2013 (data della scheda)» se l'anno del registro è la data della
    scheda RNDT (`anno_da_scheda`, Bolzano), altrimenti l'anno com'è."""
    if not anno:
        return ""
    return f"{anno} (data della scheda)" if v.get("anno_da_scheda") else str(anno)


def tetti_orari(cella: str, registro: list[dict] | None = None) -> list[tuple[str, int]]:
    """Tetti orari separati (`celle_ora`) delle fonti attive che coprono la cella: [(id, celle all'ora)] (Trento 15)."""
    return [(v["id"], int(v["celle_ora"])) for v in fonti_per_cella(cella, registro) if v.get("celle_ora")]


def riquadro_cella(cella: str, passo: float = 0.01) -> tuple[float, float, float, float]:
    i, j = (int(x) for x in cella.split("_"))
    return i * passo, j * passo, (i + 1) * passo, (j + 1) * passo


def chiave(v: dict) -> str:
    """Chiave d'accesso della fonte letta dall'ambiente (`chiave_env`, IRIDE: IRIDE_API_KEY nel `.env`); "" se manca.
    Mai scritta nel registro, nei registri dell'api o nei messaggi."""
    return os.environ.get(v.get("chiave_env") or "", "").strip() if v.get("chiave_env") else ""


def utilizzabile(v: dict) -> bool:
    """Fonte attiva e, se chiede una chiave, con la chiave presente nell'ambiente."""
    return v["stato"] == "attiva" and (not v.get("chiave_env") or bool(chiave(v)))


def spenta(id_: str | None, registro: list[dict] | None = None) -> bool:
    """(16/12/2026, IRIDE spenta da Paolo) Vero se la fonte è nel registro ma non «attiva»: le sue misure già scritte nei
    GeoPackage (altezze e forme dei tetti) non si servono più, anche prima che `dbsn-togli-fonte` le cancelli. Il PST e le
    righe senza fonte (scritte prima della tappa 3) non sono mai spente."""
    if not id_ or id_ == "pst":
        return False
    for v in registro if registro is not None else carica():
        if v["id"] == id_:
            return v["stato"] != "attiva"
    return False


def fonti_per_cella(cella: str, registro: list[dict] | None = None) -> list[dict]:
    """Fonti attive (e con la chiave, se serve) il cui riquadro tocca la cella, in ordine di priorità."""
    x0, y0, x1, y1 = riquadro_cella(cella)
    out = []
    for v in registro if registro is not None else carica():
        if not utilizzabile(v):
            continue
        a0, b0, a1, b1 = v["riquadro"]
        if a1 < x0 or a0 > x1 or b1 < y0 or b0 > y1:
            continue
        out.append(v)
    return out


def pixel_minimi(area_pixel_m2: float, base: int = 10) -> int:
    """Pixel minimi per una misura valida a parità di superficie: 10 pixel da 1 m² = 10 m² → 40 pixel a 0,5 m,
    250 a 0,2 m. Mai meno di `base` (raster più grossolani: si resta a 10 pixel)."""
    if not area_pixel_m2 or area_pixel_m2 <= 0:
        return base
    return max(base, math.ceil(base / area_pixel_m2 - 1e-9))


# ------------------------------------------------------------------------------------------------------ geometrie
def _riquadro_crs(bbox_wgs, crs: str, margine: float = MARGINE_M):
    """Riquadro WGS84 (lon0, lat0, lon1, lat1) → riquadro nel sistema della fonte, con un margine in metri."""
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    x0, y0, x1, y1 = bbox_wgs
    xs, ys = t.transform([x0, x1, x0, x1, (x0 + x1) / 2, (x0 + x1) / 2], [y0, y0, y1, y1, y0, y1])
    return min(xs) - margine, min(ys) - margine, max(xs) + margine, max(ys) + margine


def _taglia(r, estensione):
    if not estensione:
        return r
    x0, y0, x1, y1 = max(r[0], estensione[0]), max(r[1], estensione[1]), min(r[2], estensione[2]), min(r[3], estensione[3])
    return (x0, y0, x1, y1) if x0 < x1 and y0 < y1 else None


def _aggancia(r, passo: float):
    """Riquadro allargato a multipli del passo (richieste ripetibili, stessa griglia per DSM e DTM)."""
    return (math.floor(r[0] / passo) * passo, math.floor(r[1] / passo) * passo,
            math.ceil(r[2] / passo) * passo, math.ceil(r[3] / passo) * passo)


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def riquadro_sagome(edifici: list[dict], crs: str, margine: float = MARGINE_M):
    """Riquadro delle sagome (geom WGS84) nel sistema della fonte, con margine."""
    import shapely
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    xy = shapely.get_coordinates([e["geom"] for e in edifici])
    xs, ys = t.transform(xy[:, 0], xy[:, 1])
    return float(min(xs)) - margine, float(min(ys)) - margine, float(max(xs)) + margine, float(max(ys)) + margine


# ------------------------------------------------------------------------------------------------------ scaricamento
def _client(client):
    import httpx
    return client or httpx.Client(timeout=httpx.Timeout(30, read=300), follow_redirects=True,
                                  headers={"User-Agent": USER_AGENT})


def _scarica(c, url: str, dest: Path, max_mb: float) -> int:
    peso = 0
    with c.stream("GET", url) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for b in r.iter_bytes(1 << 20):
                peso += len(b)
                if peso > max_mb * 1e6:
                    raise RuntimeError(f"file oltre {max_mb:g} MB: {url.split('?')[0]}")
                f.write(b)
    return peso


def scarica_wcs(f: dict, edifici: list[dict], cartella: Path, client=None, bbox_cella=None) -> dict:
    """DSM e DTM della fonte WCS sul riquadro delle sagome (o della cella) → {dsm, dtm, crs, mb, secondi}."""
    t0 = time.time()
    r = riquadro_sagome(edifici, f["crs"]) if edifici else _riquadro_crs(bbox_cella, f["crs"])
    r = _taglia(_aggancia(r, float(f["risoluzione"])), f.get("estensione"))
    if r is None:
        return {}
    celle = (r[2] - r[0]) * (r[3] - r[1]) / float(f["risoluzione"]) ** 2
    if celle * 4 / 1e6 > float(f.get("max_mb", 80)):
        raise RuntimeError(f"{f['id']}: ritaglio di {celle * 4 / 1e6:.0f} MB oltre il limite di {f.get('max_mb', 80)} MB")
    c = _client(client)
    try:
        out, mb = {}, 0
        for prod in ("dtm", "dsm"):
            dest = Path(cartella) / f"{prod}.tif"
            url = f[f"url_{prod}"].format(x0=_fmt(r[0]), y0=_fmt(r[1]), x1=_fmt(r[2]), y1=_fmt(r[3]))
            mb += _scarica(c, url, dest, float(f.get("max_mb", 80)) * 1.2)
            with open(dest, "rb") as h:
                if h.read(4) not in (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"):
                    raise RuntimeError(f"{f['id']}: il WCS non ha risposto con un GeoTIFF ({prod})")
            out[prod] = dest
    finally:
        if client is None:
            c.close()
    return dict(out, crs=f["crs"], mb=round(mb / 1e6, 1), secondi=round(time.time() - t0, 1), riquadro=r, file=2)


def tessere(f: dict, riquadro, client=None) -> list[dict]:
    """Tessere del quadro d'unione WFS che toccano il riquadro (nel sistema `quadro_crs`): [{nome, dsm, dtm, geom}]."""
    from urllib.parse import urlencode
    from shapely.geometry import shape
    q = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": f["quadro_strato"],
         "outputFormat": "application/json", "count": 500,
         "bbox": ",".join(_fmt(v) for v in riquadro) + f",{f.get('quadro_crs', f['crs'])}"}
    c = _client(client)
    try:
        r = c.get(f"{f['quadro_wfs']}?{urlencode(q)}")
        r.raise_for_status()
        fs = r.json().get("features") or []
    finally:
        if client is None:
            c.close()
    out = []
    for x in fs:
        p = x.get("properties") or {}
        try:
            out.append({"nome": str(p.get(f.get("campo_nome", "nome"))), "dsm": f["url_dsm"].format(**p),
                        "dtm": f["url_dtm"].format(**p), "geom": shape(x["geometry"]) if x.get("geometry") else None})
        except (KeyError, IndexError) as e:
            log.warning("%s: tessera senza il campo %s", f["id"], e)
    return out


def _percorso_raster(p: Path) -> str:
    """Uno zip con dentro un raster (.asc/.tif) si apre con /vsizip/ (come `altezze_dsm.percorso_raster`)."""
    if str(p).lower().endswith(".zip"):
        import zipfile
        with zipfile.ZipFile(p) as z:
            dentro = [n for n in z.namelist() if n.lower().endswith((".asc", ".tif", ".tiff")) and ".." not in n]
        if not dentro:
            raise RuntimeError(f"{Path(p).name}: nessun raster nello zip")
        return f"/vsizip/{Path(p).resolve()}/{dentro[0]}"
    return str(p)


def _mosaico(file: list[Path], dest: Path, crs: str, riquadro, passo: float) -> Path:
    """Tessere (ASCII, GeoTIFF o zip con un raster) → un GeoTIFF float32 sul riquadro, griglia agganciata al passo."""
    import rasterio
    from rasterio.merge import merge
    srcs = [rasterio.open(_percorso_raster(p)) for p in file]
    try:
        a, tr = merge(srcs, bounds=riquadro, res=passo, nodata=NODATA, dtype="float32")
    finally:
        for s in srcs:
            s.close()
    prof = {"driver": "GTiff", "width": a.shape[2], "height": a.shape[1], "count": 1, "dtype": "float32", "crs": crs,
            "transform": tr, "nodata": NODATA}
    with rasterio.open(dest, "w", **prof) as d:
        d.write(a[:1].astype("float32"))
    return dest


def scarica_tessere(f: dict, edifici: list[dict], cartella: Path, client=None, bbox_cella=None) -> dict:
    """Tessere ASCII della fonte che toccano le sagome → mosaico di DSM e DTM sul riquadro delle sagome; tessere
    cancellate una volta unite. {dsm, dtm, crs, mb, secondi, file} o {} se la fonte non ha tessere qui."""
    import shapely
    from pyproj import Transformer
    from shapely.ops import transform
    t0 = time.time()
    crs_q = f.get("quadro_crs", f["crs"])
    r = riquadro_sagome(edifici, crs_q) if edifici else _riquadro_crs(bbox_cella, crs_q)
    ts = tessere(f, r, client)
    if edifici and ts and all(t["geom"] is not None for t in ts):        # solo le tessere che toccano una sagoma
        avanti = Transformer.from_crs("EPSG:4326", crs_q, always_xy=True).transform
        albero = shapely.STRtree([transform(avanti, e["geom"]) for e in edifici])
        ts = [t for t in ts if len(albero.query(t["geom"], predicate="intersects"))]
    if not ts:
        return {}
    if len(ts) > int(f.get("max_tessere", 24)):
        raise RuntimeError(f"{f['id']}: {len(ts)} tessere per una cella (limite {f.get('max_tessere', 24)})")
    rf = riquadro_sagome(edifici, f["crs"]) if edifici else _riquadro_crs(bbox_cella, f["crs"])
    rf = _aggancia(rf, float(f["risoluzione"]))
    c = _client(client)
    out, mb = {}, 0
    try:
        for prod in ("dtm", "dsm"):
            file = []
            try:
                for t in ts:
                    u = t[prod]
                    est = next((e for e in (".zip", ".asc", ".tif", ".tiff") if u.split("?")[0].lower().endswith(e)), ".asc")
                    d = Path(cartella) / f"{prod}_{len(file):03d}{est}"
                    mb += _scarica(c, u, d, float(f.get("max_mb_file", 20)))
                    file.append(d)
                out[prod] = _mosaico(file, Path(cartella) / f"{prod}.tif", f["crs"], rf, float(f["risoluzione"]))
            finally:
                for d in file:                                    # tessere cancellate appena unite
                    d.unlink(missing_ok=True)
    finally:
        if client is None:
            c.close()
    return dict(out, crs=f["crs"], mb=round(mb / 1e6, 1), secondi=round(time.time() - t0, 1), riquadro=rf, file=2 * len(ts),
                tavola=",".join(t["nome"] for t in ts[:6]) + ("…" if len(ts) > 6 else ""))


# ---------------------------------------------------------------------------------------- STAC con COG (IRIDE)
def _riquadro_wgs(edifici: list[dict], bbox_cella, margine_gradi: float = 0.0001):
    """Riquadro WGS84 delle sagome (o la cella) con ~10 m di margine: è quello chiesto al servizio Discover."""
    if edifici:
        import shapely
        xy = shapely.get_coordinates([e["geom"] for e in edifici])
        return (float(xy[:, 0].min()) - margine_gradi, float(xy[:, 1].min()) - margine_gradi,
                float(xy[:, 0].max()) + margine_gradi, float(xy[:, 1].max()) + margine_gradi)
    return tuple(bbox_cella)


def cerca_stac(f: dict, collezione: str, bbox_wgs, client=None) -> list[dict]:
    """Tessere (item STAC) della collezione che toccano il riquadro WGS84: GET {discover}/search con `x-api-key`.
    Segue i collegamenti `next` fino a `max_tessere` (oltre: errore, come per le tessere ASCII)."""
    from urllib.parse import urlencode
    limite = int(f.get("max_tessere", 12))
    url = f"{f['discover'].rstrip('/')}/search?" + urlencode(
        {"collections": collezione, "bbox": ",".join(f"{v:.6f}" for v in bbox_wgs), "limit": min(100, limite + 1)})
    c = _client(client)
    out = []
    try:
        for _ in range(10):
            r = c.get(url, headers={"x-api-key": chiave(f), "Accept": "application/geo+json, application/json"})
            if r.status_code in (401, 403):
                raise RuntimeError(f"{f['id']}: il servizio Discover rifiuta la chiave ({r.status_code})")
            r.raise_for_status()
            d = r.json()
            out += [x for x in d.get("features") or [] if x.get("collection", collezione) == collezione]
            if len(out) > limite:
                raise RuntimeError(f"{f['id']}: {len(out)} tessere {collezione} per una cella (limite {limite})")
            succ = next((l for l in d.get("links") or [] if l.get("rel") == "next" and l.get("href")), None)
            if not succ or str(succ.get("method", "GET")).upper() != "GET":   # paginazione via POST: non serve qui
                break
            url = succ["href"]
    finally:
        if client is None:
            c.close()
    return out


def href_asset(f: dict, item: dict) -> str:
    """URL https del raster di una tessera: alternate https dell'asset (servizio Sign), altrimenti l'href se è https,
    altrimenti costruito come {sign}/datalake/collections/{collezione}/items/{id}/assets/{asset} (documentazione IRIDE)."""
    nome = f.get("asset", "data")
    a = (item.get("assets") or {}).get(nome) or {}
    alt = ((a.get("alternate") or {}).get("https") or {}).get("href")
    if alt:
        return alt
    if str(a.get("href", "")).startswith("https://"):
        return a["href"]
    if not f.get("sign"):
        raise RuntimeError(f"{f['id']}: tessera {item.get('id')} senza l'asset {nome} in https")
    return f"{f['sign'].rstrip('/')}/datalake/collections/{item.get('collection')}/items/{item.get('id')}/assets/{nome}"


def anno_item(item: dict) -> int | None:
    """Anno del dato della tessera: `datetime`, altrimenti `start_datetime` (IRIDE S3-HRDEM: 2020–2022)."""
    p = item.get("properties") or {}
    for k in ("datetime", "start_datetime", "end_datetime"):
        v = p.get(k)
        if isinstance(v, str) and len(v) >= 4 and v[:4].isdigit():
            return int(v[:4])
    return None


def percorso_remoto(href: str) -> str:
    """Percorso GDAL del raster remoto (letto a pezzi con richieste Range). Le prove lo sostituiscono con file locali."""
    return f"/vsicurl/{href}"


def ambiente_gdal(f: dict) -> dict:
    """Opzioni GDAL della documentazione IRIDE per il servizio Sign (esempio «range requests»): chiave in ogni richiesta,
    niente HEAD né ricerca di file accanto, un pezzo per richiesta. L'URL non ha estensione: nessun filtro sulle estensioni."""
    # (10/12/2026 sera) i GeoTIFF S3-HRDEM sono NON compressi e a strisce di una riga (6.870 × 5.941 float32, ~163 MB):
    # con i pezzi da 16 KB di GDAL un riquadro di ~1.100 righe costava migliaia di richieste (Padova: 6,5 minuti). Pezzi
    # da 8 MB, richieste consecutive unite e copia in memoria: il riquadro arriva in pochi pezzi.
    return {"GDAL_HTTP_HEADERS": f"x-api-key: {chiave(f)}", "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
            "CPL_VSIL_CURL_USE_HEAD": "NO", "GDAL_HTTP_MULTIRANGE": "SINGLE_GET", "GDAL_HTTP_TIMEOUT": "120",
            "GDAL_HTTP_MAX_RETRY": "2", "GDAL_HTTP_RETRY_DELAY": "3", "GDAL_HTTP_USERAGENT": USER_AGENT,
            "CPL_VSIL_CURL_CHUNK_SIZE": str(8 << 20), "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
            "CPL_VSIL_CURL_CACHE_SIZE": str(256 << 20), "VSI_CACHE": "TRUE", "VSI_CACHE_SIZE": str(64 << 20),
            "GDAL_CACHEMAX": 256}


def _mosaico_remoto(hrefs: list[str], dest: Path, crs: str | None, riquadro, passo: float):
    """Raster remoti → un GeoTIFF float32 sul riquadro (nel sistema `crs`, griglia agganciata al passo), leggendo solo i
    pezzi utili. Il sistema è quello del primo raster se `crs` è None; un raster in un altro fuso (RDN2008 UTM 32/33 al
    confine dei 12° E) si riproietta al volo. Restituisce (percorso, crs)."""
    import rasterio
    from rasterio.merge import merge
    from rasterio.vrt import WarpedVRT
    srcs, vrts = [rasterio.open(percorso_remoto(h)) for h in hrefs], []
    try:
        crs = crs or srcs[0].crs.to_string()
        usa = []
        for s in srcs:
            if s.crs and s.crs.to_string() != crs:
                v = WarpedVRT(s, crs=crs, resampling=rasterio.enums.Resampling.bilinear,
                              nodata=s.nodata if s.nodata is not None else NODATA)
                vrts.append(v)
                usa.append(v)
            else:
                usa.append(s)
        a, tr = merge(usa, bounds=riquadro, res=passo, nodata=NODATA, dtype="float32")
    finally:
        for v in vrts:
            v.close()
        for s in srcs:
            s.close()
    prof = {"driver": "GTiff", "width": a.shape[2], "height": a.shape[1], "count": 1, "dtype": "float32", "crs": crs,
            "transform": tr, "nodata": NODATA}
    with rasterio.open(dest, "w", **prof) as d:
        d.write(a[:1].astype("float32"))
    return dest, crs


def scarica_stac(f: dict, edifici: list[dict], cartella: Path, client=None, bbox_cella=None) -> dict:
    """DSM e DTM di una fonte STAC con GeoTIFF remoti (IRIDE S3-HRDEM) sul riquadro delle sagome → {dsm, dtm, crs, mb,
    secondi, file, tavola, anno}, o {} se la fonte non ha tessere qui o manca la chiave. Sul disco solo i due ritagli."""
    import rasterio
    if not chiave(f):
        return {}
    t0 = time.time()
    bw = _riquadro_wgs(edifici, bbox_cella)
    ts = {p: cerca_stac(f, f[f"collezione_{p}"], bw, client) for p in ("dtm", "dsm")}
    if not ts["dtm"] or not ts["dsm"]:
        return {}
    passo = float(f["risoluzione"])
    out, crs = {}, f.get("crs") or None
    env = ambiente_gdal(f)
    if crs is None:                               # il primo DTM fissa il sistema; DSM e DTM escono sulla stessa griglia
        with rasterio.Env(**env), rasterio.open(percorso_remoto(href_asset(f, ts["dtm"][0]))) as s0:
            crs = s0.crs.to_string()
    r = riquadro_sagome(edifici, crs) if edifici else _riquadro_crs(bbox_cella, crs)
    r = _aggancia(r, passo)
    celle = (r[2] - r[0]) * (r[3] - r[1]) / passo ** 2
    if celle * 4 / 1e6 > float(f.get("max_mb", 40)):
        raise RuntimeError(f"{f['id']}: ritaglio di {celle * 4 / 1e6:.0f} MB oltre il limite di {f.get('max_mb', 40)} MB")

    def leggi(prod):                              # rasterio.Env vale per il filo: ognuno apre il suo
        with rasterio.Env(**env):
            return _mosaico_remoto([href_asset(f, x) for x in ts[prod]], Path(cartella) / f"{prod}.tif", crs, r, passo)[0]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as ex:     # (10/12/2026 sera) DSM e DTM insieme
        fut = {prod: ex.submit(leggi, prod) for prod in ("dtm", "dsm")}
        out = {prod: x.result() for prod, x in fut.items()}
    anni = sorted({a for a in (anno_item(x) for x in ts["dsm"]) if a})
    mb = sum(Path(out[p]).stat().st_size for p in ("dtm", "dsm")) / 1e6
    return dict(out, crs=crs, mb=round(mb, 1), secondi=round(time.time() - t0, 1), riquadro=r,
                file=len(ts["dtm"]) + len(ts["dsm"]), anno=anni[-1] if anni else f.get("anno"),
                tavola=",".join(str(x.get("id")) for x in ts["dsm"][:6]) + ("…" if len(ts["dsm"]) > 6 else ""))


LETTORI = {"wcs": scarica_wcs, "tessere_ascii": scarica_tessere, "url_tavola": scarica_tessere, "stac_cog": scarica_stac}
