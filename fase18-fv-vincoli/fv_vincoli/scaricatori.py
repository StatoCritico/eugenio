"""Attrezzi comuni dell'agente B per scaricare e preparare gli strati (rischi, suolo): file, WFS, ArcGIS REST, lettura
dei vettoriali con pyogrio, riproiezione in EPSG:4326, pezzi su griglia, semplificazione.

Gira **solo sull'host** (venv della fase 18: httpx, pyogrio, shapely, pyproj, numpy): l'api non lo importa mai.
Scrittura degli archivi con `archivio.scrivi_archivio` (agente E, § 2 del contratto).
"""
from __future__ import annotations

import json
import logging
import math
import os
import shutil
import time
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np
import shapely
from pyproj import CRS, Transformer

log = logging.getLogger(__name__)

AGENTE = {"User-Agent": "EuGEnio (vincoli FV a terra; https://eugenio.statocritico.it)"}
GRANDE = 100_000              # vertici: oltre, riparazione e semplificazione si fanno sui pezzi
PASSO = 0.05                  # gradi: lato della griglia per spezzare i poligoni grandi (come archivio.PASSO_GRIGLIA)
ITALIA = (6.0, 35.0, 19.0, 47.5)


# ---------------------------------------------------------------------------------------------- rete
def contesto_ssl():
    """Radici di certifi più gli intermedi di `certificati/*.pem` (07/12/2026: il SIAT dell'Umbria non manda l'intermedio
    DigiCert; i browser lo scaricano da soli, httpx no). Il controllo dei certificati resta acceso. Se c'è
    `SSL_CERT_FILE` (proxy aziendale o del workspace) si aggiunge anche quello."""
    import os
    import ssl
    import certifi
    ctx = ssl.create_default_context(cafile=certifi.where())
    extra = os.environ.get("SSL_CERT_FILE")
    if extra and Path(extra).is_file():
        ctx.load_verify_locations(cafile=extra)
    for pem in sorted((Path(__file__).parent / "certificati").glob("*.pem")):
        ctx.load_verify_locations(cafile=str(pem))
    return ctx


def client(timeout: float = 120):
    import httpx
    return httpx.Client(timeout=httpx.Timeout(60, read=timeout), follow_redirects=True, headers=AGENTE, verify=contesto_ssl())


def scarica_file(url: str, dest: Path, c=None, tentativi: int = 3) -> int:
    """Scarica `url` in `dest` (prima in .part, poi rinomina). Se `dest` c'è già con la stessa dimensione dichiarata dal
    server non riscarica. Restituisce i byte del file."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    c = c or client(600)
    try:
        h = c.head(url)
        n = int(h.headers.get("content-length") or 0) if h.status_code == 200 else 0
    except Exception:              # noqa: BLE001 - HEAD non sempre ammesso: si scarica e basta
        n = 0
    if n and dest.exists() and dest.stat().st_size == n:
        log.info("già presente: %s (%d byte)", dest.name, n)
        return n
    part = dest.with_name(dest.name + ".part")
    for k in range(tentativi):
        try:
            with c.stream("GET", url) as r:
                r.raise_for_status()
                with open(part, "wb") as f:
                    for b in r.iter_bytes(1 << 20):
                        f.write(b)
            os.replace(part, dest)
            return dest.stat().st_size
        except Exception as e:     # noqa: BLE001
            log.warning("scarico di %s non riuscito (%s), tentativo %d", url, e, k + 1)
            time.sleep(5 * (k + 1))
    part.unlink(missing_ok=True)
    raise RuntimeError(f"scarico non riuscito: {url}")


def estrai_zip(zipf: Path, cartella: Path) -> Path:
    """Estrae lo zip in una cartella nuova e vuota (i file scaricati sono dati non fidati: niente percorsi assoluti né «..»)."""
    cartella = Path(cartella)
    if cartella.exists():
        shutil.rmtree(cartella)
    cartella.mkdir(parents=True)
    with zipfile.ZipFile(zipf) as z:
        for m in z.infolist():
            p = Path(m.filename)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError(f"percorso non ammesso nello zip: {m.filename}")
        z.extractall(cartella)
    return cartella


def geojson_wfs(url: str, typename: str, c=None, versione: str = "1.0.0", srs: str = "EPSG:4326",
                bbox: tuple | None = None, extra: dict | None = None) -> dict:
    """GetFeature di un WFS in GeoJSON (una richiesta). In WFS 1.0.0 l'EPSG:4326 è in ordine lon, lat."""
    c = c or client(600)
    p = {"service": "WFS", "version": versione, "request": "GetFeature", "typeName": typename,
         "outputFormat": "application/json", "srsName": srs}
    if bbox:
        p["bbox"] = ",".join(f"{v:.6f}" for v in bbox)
    p.update(extra or {})
    r = c.get(url, params=p)
    r.raise_for_status()
    return r.json()


def anelli_esri(rings: list) -> dict | None:
    """Anelli di un poligono Esri JSON (esterni in senso orario, buchi antiorari) → geometria GeoJSON (Multi)Polygon."""
    from shapely.geometry import Polygon, mapping
    esterni, buchi = [], []
    for r in rings or []:
        if len(r) < 4:
            continue
        p = Polygon([tuple(x[:2]) for x in r])
        # area con segno (formula del laccio): negativa = senso orario = anello esterno nell'Esri JSON
        xy = np.asarray([x[:2] for x in r], dtype=float)
        firmata = 0.5 * float(np.sum(xy[:-1, 0] * xy[1:, 1] - xy[1:, 0] * xy[:-1, 1]))
        (esterni if firmata < 0 else buchi).append(p)
    if not esterni:                 # orientamento non rispettato: tutti esterni
        esterni, buchi = buchi, []
    poli = []
    for e in esterni:
        dentro = [b for b in buchi if e.contains(b.representative_point())]
        poli.append(Polygon(e.exterior.coords, [b.exterior.coords for b in dentro]))
    if not poli:
        return None
    g = poli[0] if len(poli) == 1 else shapely.MultiPolygon(poli)
    return mapping(g)


def geojson_arcgis(layer_url: str, c=None, where: str = "1=1", blocco: int = 200, pausa: float = 0.3) -> list[dict]:
    """Tutte le feature di uno strato ArcGIS REST (MapServer/<n>) come feature GeoJSON in EPSG:4326. Funziona anche con
    i server vecchi (solo Esri JSON, senza paginazione): prima gli identificativi, poi le feature a blocchi."""
    c = c or client(300)
    r = c.get(f"{layer_url}/query", params={"where": where, "returnIdsOnly": "true", "f": "json"})
    r.raise_for_status()
    d = r.json()
    if "error" in d:
        raise RuntimeError(f"{layer_url}: {d['error']}")
    ids = sorted(d.get("objectIds") or [])

    def _blocco(lista: list) -> list[dict]:
        """(07/12/2026) Un blocco rifiutato si divide a metà e si riprova: il SIT della Puglia (siti contaminati) risponde
        400 «Unable to complete operation» con 200 poligoni e risponde con 20."""
        r = c.get(f"{layer_url}/query", params={"objectIds": ",".join(map(str, lista)), "outFields": "*",
                                                "outSR": 4326, "returnGeometry": "true", "f": "json"})
        try:
            r.raise_for_status()
            d = r.json()
            if "error" in d:
                raise RuntimeError(f"{layer_url}: {d['error']}")
        except Exception:   # noqa: BLE001
            if len(lista) > 1:
                m = len(lista) // 2
                return _blocco(lista[:m]) + _blocco(lista[m:])
            raise
        return d.get("features") or []

    out = []
    for k in range(0, len(ids), blocco):
        d = {"features": _blocco(ids[k:k + blocco])}
        for f in d.get("features") or []:
            g = f.get("geometry") or {}
            geo = anelli_esri(g["rings"]) if "rings" in g else None
            if geo is None and "x" in g and "y" in g and g["x"] is not None:     # punti (es. stabilimenti RIR, 04/12/2026)
                geo = {"type": "Point", "coordinates": [g["x"], g["y"]]}
            if geo:
                out.append({"type": "Feature", "geometry": geo, "properties": f.get("attributes") or {}})
        time.sleep(pausa)
    return out


# ---------------------------------------------------------------------------------------------- geometrie
def trasformatore(crs_da) -> Transformer | None:
    """Trasformatore verso EPSG:4326 (lon, lat); None se il sistema è già EPSG:4326."""
    crs = CRS.from_user_input(crs_da)
    if crs.equals(CRS.from_epsg(4326)):
        return None
    return Transformer.from_crs(crs, "EPSG:4326", always_xy=True)


def in_4326(geoms: np.ndarray, crs_da) -> np.ndarray:
    """Array di geometrie shapely da `crs_da` a EPSG:4326 (vettoriale, senza la terza dimensione)."""
    t = trasformatore(crs_da)
    geoms = shapely.force_2d(np.asarray(geoms, dtype=object))
    if t is None:
        return geoms

    def f(xy):
        x, y = t.transform(xy[:, 0], xy[:, 1])
        return np.column_stack([x, y])
    return shapely.transform(geoms, f)


def pezzi(g, passo: float = PASSO, _ripara: bool = True) -> list:
    """Poligono grande → pezzi sulla griglia di `passo` gradi. Taglio ricorsivo a metà lungo una linea della griglia
    (clip_by_rect): ogni livello lavora su pezzi più piccoli, così i poligoni enormi delle aree alluvionali (fino a 2,7
    milioni di vertici, migliaia di celle) costano O(n log n) e non O(n × celle). make_valid solo sui pezzi finali
    (sul poligono intero può richiedere minuti)."""
    if g is None or g.is_empty:
        return []
    o, s, e, n = g.bounds
    eps = 1e-9                                   # bordi sulle linee della griglia: niente celle in più per gli arrotondamenti
    i0, i1 = math.floor(o / passo + eps), math.ceil(e / passo - eps)
    j0, j1 = math.floor(s / passo + eps), math.ceil(n / passo - eps)
    if (i1 - i0 <= 1 and j1 - j0 <= 1) or (e - o <= passo and n - s <= passo):     # già piccolo: come archivio.spezza
        if _ripara and not g.is_valid:
            g = solo_poligoni(shapely.make_valid(g))
        return [g] if g is not None and not g.is_empty and g.area > 0 else []
    if i1 - i0 >= j1 - j0:
        k = (i0 + i1) // 2 * passo
        meta = [(o - 1, s - 1, k, n + 1), (k, s - 1, e + 1, n + 1)]
    else:
        k = (j0 + j1) // 2 * passo
        meta = [(o - 1, s - 1, e + 1, k), (o - 1, k, e + 1, n + 1)]
    out = []
    for r in meta:
        try:
            c = solo_poligoni(shapely.clip_by_rect(g, *r))
        except shapely.errors.GEOSException:
            # clip_by_rect di GEOS a volte crea da sé un anello di 3 punti su poligoni validi ma quasi degeneri
            # (04/12/2026, boschi dell'uso del suolo ER semplificati): si usa l'intersezione normale col rettangolo
            c = solo_poligoni(shapely.make_valid(g).intersection(shapely.box(*r)))
        if c is None or c.is_empty:
            continue
        out += pezzi(c, passo, _ripara) if c.bounds != g.bounds else pezzi_finali(c, _ripara)
    return out


def pezzi_finali(c, ripara: bool = True) -> list:
    if ripara and not c.is_valid:
        c = solo_poligoni(shapely.make_valid(c))
    return [c] if c is not None and not c.is_empty and c.area > 0 else []


def solo_poligoni(g):
    """Le sole parti poligonali di g (None se non ce ne sono)."""
    if g is None or g.is_empty:
        return None
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    parti = []
    for p in getattr(g, "geoms", []):
        if p.geom_type == "Polygon":
            parti.append(p)
        elif p.geom_type == "MultiPolygon":
            parti += list(p.geoms)
    # senza unione (costosa e fragile sulle geometrie non valide): i pezzi di make_valid non si sovrappongono
    return parti[0] if len(parti) == 1 else shapely.MultiPolygon(parti) if parti else None


def ripara_array(geoms: np.ndarray) -> np.ndarray:
    nv = ~shapely.is_valid(geoms)
    if nv.any():
        geoms = geoms.copy()
        geoms[nv] = shapely.make_valid(geoms[nv])
    return geoms


BLOCCO = 20000                # elementi per blocco della lettura vettoriale


def codifica_shapefile(percorso) -> str | None:
    """Codifica di uno shapefile dichiarata nel file `.cst` quando manca il `.cpg` (04/12/2026: l'IFFI di ISPRA ha
    `frane_poly_opendataPolygon.cst` = «ISO-8859-1», che GDAL non legge; senza, i nomi con «ö» fermavano la lettura con
    UnicodeDecodeError). None = decide GDAL (`.cpg` o LDID del DBF)."""
    p = Path(percorso)
    if p.suffix.lower() != ".shp" or p.with_suffix(".cpg").exists() or p.with_suffix(".CPG").exists():
        return None
    for cst in (p.with_suffix(".cst"), p.with_suffix(".CST")):
        if cst.exists():
            testo = cst.read_text(encoding="ascii", errors="ignore").strip()
            return testo or None
    return None


def colonne_senza_doppioni(percorso, layer=None) -> list[str] | None:
    """None se i nomi dei campi sono tutti diversi; altrimenti i campi tranne quelli ripetuti (20/12/2026).

    Gli shapefile tagliano i nomi a 10 caratteri e a volte due campi diventano uguali: nelle zone umide del PIT toscano
    (Lett_i_zone_umide) «AP_RAMSAR_» compare due volte e la lettura per nome del blocco Arrow si fermava con
    «KeyError: Field "AP_RAMSAR_" exists 2 times in schema». I campi ripetuti non si possono attribuire con certezza e
    nessuno strato li usa: si saltano, con un avviso nel registro."""
    from collections import Counter

    from pyogrio import read_info
    campi = [str(c) for c in read_info(percorso, layer=layer, encoding=codifica_shapefile(percorso)).get("fields", [])]
    doppi = {c for c, n in Counter(campi).items() if n > 1}
    if not doppi:
        return None
    log.warning("%s: campi con lo stesso nome saltati: %s", Path(str(percorso)).name, ", ".join(sorted(doppi)))
    return [c for c in campi if c not in doppi]


def _blocchi_vettoriali(percorso, layer, colonne, where, bbox, blocco: int) -> Iterator[tuple]:
    """(nomi dei campi, array di WKB, colonne) a blocchi, in **una sola passata** sul file.

    Tappa 1 (01/12/2026): prima si leggeva a pagine con `skip_features`, ma con un filtro (`where`) il FileGDB delle frane
    restituiva **sempre la prima pagina** (skip 0 e skip 140.000 danno gli stessi 20.000 elementi): l'archivio delle frane P4
    di tutta Italia aveva 8 copie degli stessi 20.000 poligoni e mancavano gli altri 128.294. Ora si usa il flusso Arrow
    di GDAL (pyogrio.raw.open_arrow), che legge una volta sola e rispetta filtri e riquadro; senza pyarrow si legge tutto
    in una volta (corretto, più memoria)."""
    from pyogrio import raw
    enc = codifica_shapefile(percorso)
    if colonne is None:
        colonne = colonne_senza_doppioni(percorso, layer)
    try:
        import pyarrow  # noqa: F401
        aperto = raw.open_arrow(percorso, layer=layer, columns=colonne, where=where, bbox=bbox, batch_size=blocco,
                                use_pyarrow=True, encoding=enc)
    except ImportError:
        aperto = None
    if aperto is None:
        meta, _fid, geom, campi = raw.read(percorso, layer=layer, columns=colonne, where=where, bbox=bbox, encoding=enc)
        if geom is not None and len(geom):
            yield list(meta["fields"]), np.asarray(geom, dtype=object), campi
        return
    with aperto as (meta, lettore):
        gcol = meta.get("geometry_name") or "wkb_geometry"
        for b in lettore:
            if b.num_rows == 0:
                continue
            nomi = [n for n in b.schema.names if n != gcol and n != meta.get("fid_column")
                    and (colonne is None or n in colonne)]   # GDAL scarta una sola copia di un campo ripetuto
            geom = np.asarray(b.column(gcol).to_pylist(), dtype=object)
            yield nomi, geom, [np.asarray(b.column(n).to_pylist(), dtype=object) for n in nomi]


def leggi_vettoriale(percorso, layer=None, colonne: list[str] | None = None, semplifica_m: float = 0.0,
                     where: str | None = None, bbox: tuple | None = None) -> Iterator[tuple]:
    """(geometria EPSG:4326, attributi) di un file vettoriale (shapefile, FileGDB, GeoPackage, GeoJSON) letto con pyogrio
    a blocchi di 20.000 elementi in una sola passata. `semplifica_m` semplifica nel sistema d'origine se è in metri (PAI
    1:10.000 → 1 m). `bbox` (nel sistema del file) limita la lettura (prove su un campione)."""
    from pyogrio import read_info
    info = read_info(percorso, layer=layer)
    crs = info.get("crs") or "EPSG:4326"
    metrico = CRS.from_user_input(crs).is_projected
    for nomi, geom, campi in _blocchi_vettoriali(percorso, layer, colonne, where, bbox, BLOCCO):
        g = shapely.from_wkb(geom)
        # le geometrie enormi (> GRANDE vertici) si riparano a pezzi dopo il taglio su griglia (pezzi()): make_valid e
        # simplify sul poligono intero costano minuti
        piccole = shapely.get_num_coordinates(g) <= GRANDE
        g[piccole] = ripara_array(g[piccole])
        if semplifica_m and metrico:
            g[piccole] = shapely.simplify(g[piccole], semplifica_m, preserve_topology=True)
        g = in_4326(g, crs)
        for k in range(len(g)):
            if g[k] is None or g[k].is_empty:
                continue
            yield g[k], {nomi[j]: _valore(campi[j][k]) for j in range(len(nomi))}


def _valore(v):
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if math.isnan(v) else float(v)
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v if isinstance(v, (str, int, float, bool)) else str(v)


def feature_in_geometrie(features: Iterable[dict]) -> Iterator[tuple]:
    """GeoJSON (EPSG:4326) → (geometria shapely riparata, proprietà)."""
    from shapely.geometry import shape
    for f in features:
        if not f.get("geometry"):
            continue
        try:
            g = shapely.force_2d(shape(f["geometry"]))
        except Exception:          # noqa: BLE001 - geometria rotta nel servizio: si salta
            continue
        if not g.is_valid:
            g = shapely.make_valid(g)
        g = solo_poligoni(g)
        if g is not None and not g.is_empty:
            yield g, dict(f.get("properties") or {})


def elementi_spezzati(righe: Iterable[tuple], passo: float = PASSO, semplifica_gradi: float = 0.0) -> Iterator[tuple]:
    """(geom, nome, tipo, attributi) → stessi elementi con i poligoni grandi già spezzati (scrivi_archivio non li rispezza).
    `semplifica_gradi` semplifica i pezzi dei poligoni enormi, che leggi_vettoriale non ha semplificato (1e-5° ≈ 1 m)."""
    for g, nome, tipo, attr in righe:
        if g is None or g.is_empty:
            continue
        if g.geom_type in ("Polygon", "MultiPolygon"):
            parti = pezzi(g, passo)
        elif g.geom_type == "GeometryCollection":
            parti = pezzi(solo_poligoni(g), passo) if solo_poligoni(g) is not None else []
        else:
            parti = [g]
        grande = semplifica_gradi and shapely.get_num_coordinates(g) > GRANDE
        for p in parti:
            if grande:
                p = shapely.simplify(p, semplifica_gradi, preserve_topology=True)
                if not p.is_valid:
                    p = solo_poligoni(shapely.make_valid(p))
                if p is None or p.is_empty:
                    continue
            yield p, nome, tipo, attr


def scheda(dest: Path, sid: str, info: dict) -> None:
    """<id>.json accanto a un archivio raster (stessi campi della tabella info degli archivi .sqlite)."""
    Path(dest, f"{sid}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
