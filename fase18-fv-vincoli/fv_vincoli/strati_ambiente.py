"""Strati del gruppo «ambiente» della fase 18 e motore comune di scarico, costruzione e valutazione (agente A, 30/11/2026).

Richiesta di Paolo del 30/11/2026: primo controllo dei vincoli di un terreno per FV a terra o agrivoltaico in tutta
Italia. Qui si scaricano dai servizi pubblici, si convertono negli archivi `<id>.sqlite` del contratto (WKB EPSG:4326 +
R*Tree, `CONTRATTO.md` § 2) e si valutano sul terreno (`valuta(terreno, ctx)`, § 4) questi strati:

- `natura2000`   Rete Natura 2000 (SIC, ZSC, ZPS): EEA «Natura 2000 (vector) – version end 2024» (CC BY 4.0);
                 ripiego: WFS del Geoportale nazionale (MASE), licenza «solo fini non commerciali, vietata la
                 distribuzione» → archivio marcato `mostrabile = false`;
- `aree_protette` aree protette (parchi nazionali e regionali, riserve, altre aree EUAP): EEA «Nationally designated
                 areas» (CDDA/NatDA, CC BY 4.0), solo Italia; ripiego: parchi del SITAP del MiC (licenza non dichiarata);
- `iba`          Important Bird Areas (aggiornamento 2025) dal WFS del Geoportale nazionale (licenza non dichiarata);
- `ramsar`       zone umide di importanza internazionale (Ramsar) dal WFS del Geoportale nazionale (licenza non
                 dichiarata).

Il motore (classe `Fonte`, `scarica`, `costruisci`, `valuta_strati`) serve anche a `strati_paesaggio.py` (gruppi
«paesaggio» e «beni_culturali», dal SITAP del Ministero della cultura).

Effetti e norme stanno nel registro (`registro.toml`): qui solo come si prendono e si misurano i dati.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import shutil
import sqlite3
import time
import tomllib
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

log = logging.getLogger("fv_vincoli.strati_ambiente")

DATI = Path(os.environ.get("DATI", "/srv/energia/dati"))
CARTELLA = DATI / "fv_vincoli"                                       # archivi <id>.sqlite (contratto § 1)
LAVORO = Path(os.environ.get("FV_VINCOLI_TMP", "/srv/lavoro/fv_vincoli_tmp"))   # grezzi, cancellati alla fine
REGISTRO = Path(__file__).with_name("registro.toml")
UA = "EuGEnio (eugenio.statocritico.it) fv_vincoli"
ITALIA = (6.0, 35.0, 19.0, 47.5)                                      # lon_min, lat_min, lon_max, lat_max
PASSO_GRIGLIA = 0.05                                                  # gradi: pezzi dei poligoni grandi (§ 2)
SEMPLIFICA_GRADI = 0.00001                                            # ~1 m: tolleranza di semplificazione
EPSG_MISURE = 3035                                                    # ETRS89-LAEA per aree e distanze (§ 2)

SITAP_WFS = "https://sitap.cultura.gov.it/geoserver/wfs"
PCN_WFS = "http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/{mappa}.map"     # solo http: in https risponde 403
EEA_N2K = "https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natura2000_p_2024_v01_r00"
# NatDA: la versione di luglio 2026 ha sostituito quella di agosto 2025; l'indirizzo WebDAV della nuova non era
# leggibile da qui (30/11/2026): si prova prima la nuova (nome costruito come le precedenti), poi quella del 2025.
EEA_NATDA = ("https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natda-poly_p_2025-2026_v24_r00",
             "https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natda-poly_p_2024-2025_v23_r00")
OSM_TERRE = "https://osmdata.openstreetmap.de/download/land-polygons-split-4326.zip"


@dataclass(frozen=True)
class Fonte:
    """Una sorgente di elementi per uno strato (archivio).

    servizio: «geoserver» (WFS 2.0 GeoJSON a pagine, SITAP), «mapserver» (WFS 1.1 GML a pagine, Geoportale nazionale),
    «eea» (cartella WebDAV dell'EEA con GeoPackage o zip), «osm_costa» (fascia costiera ricostruita dalle terre emerse
    di OpenStreetMap), «file» (file locale già scaricato: per prove e per i dati messi a mano)."""
    strato: str
    servizio: str
    url: str | tuple
    layer: str = ""
    tipo: str = ""                  # tipo predefinito degli elementi (es. «art. 142 c. 1 c – fiumi 150 m»)
    regione: str = ""               # "" = nazionale
    ripiego: bool = False           # usata solo se le fonti principali dello strato non danno elementi
    seleziona: str = ""             # filtro sugli attributi: «campo~testo» (contiene) o «campo!~testo» (non contiene)
    licenza: str = ""               # se diversa da quella del registro (es. ripieghi): finisce in info
    mostrabile: bool | None = None  # se diversa dal registro (es. ripieghi con licenza chiusa)
    nota: str = ""
    filtra_sul_server: bool = True  # False: il servizio sbaglia il filtro per riquadro (parchi del SITAP), si filtra qui

    @property
    def codice(self) -> str:
        base = self.layer or (self.url if isinstance(self.url, str) else self.url[0])
        return re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{self.servizio}_{base}")[-120:]


# ------------------------------------------------------------------------------------------ fonti del gruppo ambiente
FONTI: tuple[Fonte, ...] = (
    Fonte("natura2000", "eea", EEA_N2K, tipo="Natura 2000", nota="EEA end 2024, solo siti italiani"),
    Fonte("natura2000", "mapserver", PCN_WFS.format(mappa="SIC_ZSC_ZPS"), "SP.SITIPROTETTI.SIC_ZSC_ZPS", "Natura 2000",
          ripiego=True, licenza="MASE: solo fini non commerciali, citando la fonte; vietate distribuzione e modifiche",
          mostrabile=False, nota="ripiego dal Geoportale nazionale (MASE), solo per le elaborazioni"),
    Fonte("aree_protette", "eea", EEA_NATDA, tipo="area protetta", nota="EEA NatDA, solo Italia"),
    Fonte("aree_protette", "geoserver", SITAP_WFS, "sitap_public:parchi_nazionali", "parco nazionale", ripiego=True,
          licenza="non dichiarata (SITAP, MiC)", mostrabile=False, filtra_sul_server=False),
    Fonte("aree_protette", "geoserver", SITAP_WFS, "sitap_public:parchi_regionali", "parco regionale", ripiego=True,
          licenza="non dichiarata (SITAP, MiC)", mostrabile=False, filtra_sul_server=False),
    Fonte("iba", "mapserver", PCN_WFS.format(mappa="IBA"), "IBA_2025", "IBA"),
    Fonte("ramsar", "mapserver", PCN_WFS.format(mappa="RAMSAR"), "RAMSAR", "zona umida Ramsar"),
)


# ------------------------------------------------------------------------------------------ registro
def registro(percorso: Path = REGISTRO) -> list[dict]:
    """Le tabelle `[[strato]]` del registro."""
    with open(percorso, "rb") as f:
        return tomllib.load(f).get("strato", [])


def strati_del_modulo(modulo: str, percorso: Path = REGISTRO) -> list[dict]:
    return [s for s in registro(percorso) if s.get("modulo") == modulo]


# ------------------------------------------------------------------------------------------ archivio (contratto § 2)
try:                                     # funzione comune scritta dall'agente E (fv_vincoli/archivio.py)
    from .archivio import cerca as _cerca_comune, scrivi_archivio as _scrivi_comune   # type: ignore
except Exception:                        # noqa: BLE001 - finché archivio.py non c'è, la versione qui sotto (stesso formato)
    _cerca_comune = _scrivi_comune = None


def scrivi_archivio(percorso: Path, info: dict, elementi: Iterable) -> int:
    """Scrive `<id>.sqlite` nel formato del contratto (§ 2) con scrittura sicura; restituisce quanti elementi."""
    if _scrivi_comune is not None:
        r = _scrivi_comune(percorso, info, elementi)
        if isinstance(r, int):
            return r
        with sqlite3.connect(percorso) as db:
            return db.execute("SELECT count(*) FROM elementi").fetchone()[0]
    import shapely
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(percorso.name + ".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript("""
        CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);
        CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT);
        CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy);""")
    n = 0
    for g, nome, tipo, attr in elementi:
        if g is None or g.is_empty:
            continue
        n += 1
        x0, y0, x1, y1 = g.bounds
        db.execute("INSERT INTO elementi VALUES (?,?,?,?,?)",
                   (n, shapely.to_wkb(g), nome, tipo, json.dumps(attr or {}, ensure_ascii=False, default=str)))
        db.execute("INSERT INTO elementi_rt VALUES (?,?,?,?,?)", (n, x0, x1, y0, y1))
    info = dict(info, n_elementi=n, versione_formato=1)
    info.setdefault("data_costruzione", time.strftime("%Y-%m-%d %H:%M"))
    db.executemany("INSERT INTO info VALUES (?,?)", [(k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                                                     for k, v in info.items()])
    db.commit()
    db.close()
    os.replace(tmp, percorso)
    return n


def cerca(percorso: Path, bbox: tuple[float, float, float, float]) -> list:
    """[(geom, nome, tipo, attributi)] degli elementi il cui riquadro tocca `bbox` (lon_min, lat_min, lon_max, lat_max)."""
    if _cerca_comune is not None:
        return _cerca_comune(percorso, bbox)
    import shapely
    x0, y0, x1, y1 = bbox
    with sqlite3.connect(f"file:{percorso}?mode=ro", uri=True) as db:
        righe = db.execute("SELECT e.wkb, e.nome, e.tipo, e.attributi FROM elementi_rt r JOIN elementi e ON e.id = r.id "
                           "WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ?", (x0, x1, y0, y1)).fetchall()
    return [(shapely.from_wkb(w), n, t, json.loads(a or "{}")) for w, n, t, a in righe]


def leggi_info(percorso: Path) -> dict:
    with sqlite3.connect(f"file:{percorso}?mode=ro", uri=True) as db:
        return dict(db.execute("SELECT chiave, valore FROM info").fetchall())


# ------------------------------------------------------------------------------------------ rete
def _get(url: str, timeout: int = 300):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout)          # noqa: S310 - indirizzi fissi dei servizi pubblici


def _leggi(url: str, tentativi: int = 5, pausa: float = 10.0) -> bytes:
    """GET con nuovi tentativi: il Geoportale nazionale risponde 403 a raffiche di richieste (limite dell'Akamai),
    il SITAP ogni tanto chiude la connessione."""
    import urllib.error
    ultimo: Exception | None = None
    for i in range(tentativi):
        try:
            with _get(url) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500 and e.code not in (403, 408, 429):   # errore della richiesta: inutile ripetere
                testo = e.read()[:1000].decode("utf-8", "replace")
                raise IOError(f"HTTP {e.code}: {re.sub(r'<[^>]+>', ' ', testo).strip()[:400]}") from e
            ultimo = e
            log.warning("tentativo %d/%d fallito per %s: %s", i + 1, tentativi, url[:160], e)
            time.sleep(pausa * (2 ** i))
        except Exception as e:                                    # noqa: BLE001
            ultimo = e
            log.warning("tentativo %d/%d fallito per %s: %s", i + 1, tentativi, url[:160], e)
            time.sleep(pausa * (2 ** i))
    raise IOError(f"{url[:160]}: {ultimo}")


def _scarica_file(url: str, dest: Path) -> int:
    tmp = dest.with_name(dest.name + ".part")
    with _get(url, 1800) as r, open(tmp, "wb") as out:
        while blocco := r.read(1 << 20):
            out.write(blocco)
    tmp.replace(dest)
    return dest.stat().st_size


def _con_parametri(url: str, **p) -> str:
    return url + ("&" if "?" in url else "?") + urllib.parse.urlencode(p, safe=":,")


ERRORI_PAGINE = ("natural order", "primary key", "subplan target list")


def scarica_geoserver(url: str, layer: str, cartella: Path, bbox=None, pagina: int = 5000, pausa: float = 0.5) -> int:
    """WFS 2.0 di GeoServer (SITAP) in pagine GeoJSON EPSG:4326 (`p00001.json` …). Restituisce gli elementi.
    Alcune viste del SITAP non hanno chiave primaria e rifiutano le pagine («Cannot do natural order without a primary
    key»): allora si chiede tutto per tessere di 1° senza pagine (`_geoserver_a_tessere`)."""
    try:
        return _geoserver_a_pagine(url, layer, cartella, bbox, pagina, pausa)
    except IOError as e:
        if not any(x in str(e) for x in ERRORI_PAGINE):
            raise
        log.info("%s: niente pagine (%s), scarico a tessere", layer, str(e)[:80])
        for p in cartella.glob("p*.json"):
            p.unlink()
        return _geoserver_a_tessere(url, layer, cartella, bbox, pausa)


def _geoserver_a_tessere(url: str, layer: str, cartella: Path, bbox=None, pausa: float = 0.5, passo: float = 1.0) -> int:
    """Una richiesta senza pagine per ogni tessera di `passo` gradi; gli elementi a cavallo di due tessere si tengono
    una volta sola (stesso `id` del GeoJSON)."""
    cartella.mkdir(parents=True, exist_ok=True)
    x0, y0, x1, y1 = bbox or ITALIA
    n, k, visti = 0, 0, set()
    x = x0
    while x < x1:
        y = y0
        while y < y1:
            t = (x, y, min(x + passo, x1), min(y + passo, y1))
            p = dict(service="WFS", version="2.0.0", request="GetFeature", typeNames=layer,
                     outputFormat="application/json", srsName="EPSG:4326",
                     bbox=f"{t[1]},{t[0]},{t[3]},{t[2]},urn:ogc:def:crs:EPSG::4326")
            d = json.loads(_leggi(_con_parametri(url, **p)))
            nuovi = [f for f in d.get("features") or [] if f.get("id") is None or f.get("id") not in visti]
            visti.update(f.get("id") for f in nuovi if f.get("id") is not None)
            if nuovi:
                k += 1
                d["features"] = nuovi
                (cartella / f"p{k:05d}.json").write_text(json.dumps(d), encoding="utf-8")
            n += len(nuovi)
            y += passo
            time.sleep(pausa)
        x += passo
    return n


def _geoserver_a_pagine(url: str, layer: str, cartella: Path, bbox=None, pagina: int = 5000, pausa: float = 0.5) -> int:
    cartella.mkdir(parents=True, exist_ok=True)
    n, inizio, k = 0, 0, 0
    while True:
        p = dict(service="WFS", version="2.0.0", request="GetFeature", typeNames=layer, outputFormat="application/json",
                 srsName="EPSG:4326", count=pagina, startIndex=inizio)
        if bbox:   # in WFS 2.0 con l'urn l'ordine è lat, lon
            p["bbox"] = f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]},urn:ogc:def:crs:EPSG::4326"
        dati = _leggi(_con_parametri(url, **p))
        try:
            d = json.loads(dati)
        except ValueError as e:
            raise IOError(f"{layer}: risposta non JSON ({dati[:200]!r})") from e
        m = len(d.get("features") or [])
        if m:
            k += 1
            (cartella / f"p{k:05d}.json").write_bytes(dati)
        n += m
        if m < pagina:
            return n
        inizio += pagina
        time.sleep(pausa)


def scarica_mapserver(url: str, layer: str, cartella: Path, bbox=None, pagina: int = 500, pausa: float = 3.0) -> int:
    """WFS 1.1 di MapServer (Geoportale nazionale) in pagine GML 3 (`p00001.gml` …): il servizio non fa il WFS 2.0
    né il GeoJSON. Coordinate in EPSG:4326 con l'urn (lat, lon: GDAL le gira da sé; `_raddrizza` controlla)."""
    cartella.mkdir(parents=True, exist_ok=True)
    n, inizio, k = 0, 0, 0
    while True:
        p = dict(service="WFS", version="1.1.0", request="GetFeature", typeName=layer, maxFeatures=pagina,
                 startIndex=inizio, srsName="urn:ogc:def:crs:EPSG::4326")
        if bbox:
            p["bbox"] = f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]},urn:ogc:def:crs:EPSG::4326"
        dati = _leggi(_con_parametri(url, **p))
        if b"ExceptionReport" in dati[:600] or b"<HTML" in dati[:200].upper():
            raise IOError(f"{layer}: errore del servizio ({dati[:300]!r})")
        m = dati.count(b"<gml:featureMember") + dati.count(b"<wfs:member")
        if m:
            k += 1
            (cartella / f"p{k:05d}.gml").write_bytes(dati)
        n += m
        if m < pagina:
            return n
        inizio += pagina
        time.sleep(pausa)


def _collegamenti(html: str, base: str) -> list[str]:
    out = []
    for h in re.findall(r'href="([^"]+)"', html):
        u = urllib.parse.urljoin(base.rstrip("/") + "/", h)
        if u.startswith(base.rstrip("/")) and u.rstrip("/") != base.rstrip("/"):
            out.append(u)
    return out


def scarica_eea(urls: str | tuple, cartella: Path) -> int:
    """Cartella WebDAV dell'EEA: scarica il GeoPackage (o lo zip che lo contiene); con più indirizzi usa il primo che
    risponde. Restituisce i byte scaricati."""
    cartella.mkdir(parents=True, exist_ok=True)
    errori = []
    for base in ([urls] if isinstance(urls, str) else list(urls)):
        try:
            html = _leggi(base.rstrip("/") + "/", tentativi=2, pausa=5).decode("utf-8", "replace")
        except IOError as e:
            errori.append(str(e))
            continue
        file = [u for u in _collegamenti(html, base) if re.search(r"\.(gpkg|zip)$", u, re.I)]
        sotto = [u for u in _collegamenti(html, base) if u.endswith("/") and not re.search(r"\.(gpkg|zip)$", u, re.I)]
        for s in sotto[:5]:                      # i file a volte stanno in una sottocartella (GPKG/, SHP/)
            try:
                h2 = _leggi(s, tentativi=2, pausa=5).decode("utf-8", "replace")
                file += [u for u in _collegamenti(h2, s) if re.search(r"\.(gpkg|zip)$", u, re.I)]
            except IOError:
                pass
        file.sort(key=lambda u: (not re.search(r"gpkg", u, re.I), "europe" in u.lower(), len(u)))
        if not file:
            errori.append(f"{base}: nessun .gpkg o .zip")
            continue
        nome = urllib.parse.unquote(file[0].rsplit("/", 1)[-1])
        n = _scarica_file(file[0], cartella / nome)
        (cartella / "fonte.txt").write_text(file[0], encoding="utf-8")
        log.info("EEA: %s, %.0f MB", file[0], n / 1e6)
        return n
    raise IOError("EEA: " + "; ".join(errori))


def scarica_osm_terre(cartella: Path, url: str = OSM_TERRE) -> int:
    cartella.mkdir(parents=True, exist_ok=True)
    return _scarica_file(url, cartella / url.rsplit("/", 1)[-1])


# ------------------------------------------------------------------------------------------ scarico di un gruppo
def scarica(fonti: Iterable[Fonte], lavoro: Path = LAVORO, bbox=None, strati: list[str] | None = None) -> dict:
    """Scarica i grezzi di ogni fonte in `lavoro/<strato>/<fonte>/`. Un servizio che non risponde non ferma gli
    altri: finisce in `errori`. Le fonti di ripiego si scaricano solo se le principali dello strato falliscono."""
    out: dict = {"cartella": str(lavoro), "fonti": {}, "errori": {}}
    fonti = [f for f in fonti if not strati or f.strato in strati]
    riuscite: set[str] = set()
    for f in sorted(fonti, key=lambda f: f.ripiego):
        if f.ripiego and f.strato in riuscite:
            continue
        dest = lavoro / f.strato / f.codice
        if dest.exists():
            shutil.rmtree(dest)
        try:
            if f.servizio == "geoserver":
                n = scarica_geoserver(f.url, f.layer, dest, bbox if f.filtra_sul_server else None)
            elif f.servizio == "mapserver":
                n = scarica_mapserver(f.url, f.layer, dest, bbox)
            elif f.servizio == "eea":
                n = scarica_eea(f.url, dest)
            elif f.servizio == "osm_costa":
                n = scarica_osm_terre(dest, f.url if isinstance(f.url, str) else f.url[0])
            elif f.servizio == "file":
                dest.mkdir(parents=True, exist_ok=True)
                for p in Path(f.url).parent.glob(Path(f.url).name):
                    shutil.copy(p, dest / p.name)
                n = len(list(dest.iterdir()))
            else:
                raise ValueError(f"servizio sconosciuto {f.servizio}")
            out["fonti"][f"{f.strato}/{f.codice}"] = n
            (dest / "fonte.json").write_text(json.dumps({"servizio": f.servizio, "url": f.url, "layer": f.layer,
                                                          "bbox": bbox, "scaricato": time.strftime("%Y-%m-%d %H:%M")}))
            if not f.ripiego:
                riuscite.add(f.strato)
            log.info("%s / %s: %s", f.strato, f.layer or f.servizio, n)
        except Exception as e:                                    # noqa: BLE001
            out["errori"][f"{f.strato}/{f.codice}"] = str(e)[:300]
            log.warning("%s / %s non scaricato: %s", f.strato, f.layer or f.servizio, e)
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
    return out


# ------------------------------------------------------------------------------------------ lettura dei grezzi
def _raddrizza(g):
    """Coordinate (lat, lon) lette come (lon, lat): in Italia lon 6–19 e lat 35–48 non si sovrappongono."""
    import shapely
    if g is None or g.is_empty:
        return g
    x0, y0, x1, y1 = g.bounds
    if x0 >= 30 and y1 <= 25:
        return shapely.transform(g, lambda c: c[:, ::-1])
    return g


def proietta(g, tr):
    """Geometria trasformata con un `pyproj.Transformer` (always_xy), vettoriale."""
    import numpy as np
    import shapely
    return shapely.transform(g, lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1])))


def _filtro(seleziona: str) -> Callable[[dict], bool]:
    if not seleziona:
        return lambda p: True
    neg = "!~" in seleziona
    campo, testo = seleziona.split("!~" if neg else "~", 1)
    t = testo.lower()
    return lambda p: (t in str(p.get(campo) or "").lower()) != neg


def leggi_grezzi(cartella: Path, bbox=None, dove: str | None = None):
    """(proprietà, shapely EPSG:4326) da tutti i file GeoJSON, GML, GeoPackage e shapefile (anche in zip) della
    cartella, con pyogrio (solo sull'host: l'api non ha GDAL)."""
    import geopandas  # noqa: F401  (pyogrio.read_dataframe lo richiede)
    import pyogrio
    os.environ.setdefault("OGR_GEOJSON_MAX_OBJ_SIZE", "0")     # boschi della Basilicata: un elemento da 130 MB
    import shapely
    from pyproj import CRS, Transformer
    file = sorted(p for p in cartella.rglob("*") if p.suffix.lower() in (".json", ".geojson", ".gml", ".gpkg", ".shp", ".zip")
                  and p.name != "fonte.json")
    for p in file:
        sorgenti = [str(p)]
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                interni = [n for n in z.namelist() if n.lower().endswith((".gpkg", ".shp"))]
            sorgenti = [f"/vsizip/{p}/{n}" for n in interni]
        for s in sorgenti:
            try:
                strati = [l[0] for l in pyogrio.list_layers(s)]
            except Exception as e:                                # noqa: BLE001
                log.warning("%s illeggibile: %s", s, e)
                continue
            for lay in strati:
                try:
                    meta = pyogrio.read_info(s, layer=lay)
                except Exception:                                 # noqa: BLE001
                    continue
                if not meta.get("geometry_type"):
                    continue
                crs = meta.get("crs")
                bb = None
                if bbox and crs and p.suffix.lower() != ".gml":   # GML del Geoportale: assi lat/lon, si filtra dopo
                    t = Transformer.from_crs(4326, CRS.from_user_input(crs), always_xy=True)
                    bb = t.transform_bounds(*bbox)
                cond = dove if dove and _ha_campi(meta, dove) else None
                try:
                    tab = pyogrio.read_dataframe(s, layer=lay, bbox=bb, where=cond, use_arrow=False)
                except Exception as e:                            # noqa: BLE001
                    log.warning("%s/%s non letto: %s", s, lay, e)
                    continue
                if tab is None or not len(tab):
                    continue
                if tab.crs is not None and not tab.crs.equals(CRS.from_epsg(4326)):
                    tab = tab.to_crs(4326)
                campi = [c for c in tab.columns if c != "geometry"]
                for riga, g in zip(tab[campi].itertuples(index=False, name=None), tab.geometry.values):
                    if g is None:
                        continue
                    yield dict(zip(campi, riga)), _raddrizza(shapely.force_2d(g))


def _ha_campi(meta: dict, dove: str) -> bool:
    campi = {str(c) for c in list(meta.get("fields", []))}
    usati = set(re.findall(r'"?([A-Za-z_][A-Za-z0-9_]*)"?\s*(?:=|LIKE|IN)', dove, re.I))
    return bool(usati) and usati <= campi


# ------------------------------------------------------------------------------------------ nomi e tipi leggibili
N2K_TIPO = {"A": "ZPS", "B": "SIC/ZSC", "C": "SIC/ZSC e ZPS"}
# codici italiani della banca dati CDDA/NatDA (designationType nazionale)
NATDA_TIPO = {"IT01": "parco nazionale", "IT02": "riserva naturale statale", "IT03": "parco naturale regionale",
              "IT04": "riserva naturale regionale", "IT05": "area marina protetta", "IT06": "altra area naturale protetta",
              "IT07": "parco sommerso", "IT08": "altra area protetta regionale", "IT09": "area protetta"}


def _primo(p: dict, *campi) -> str:
    low = {str(k).lower(): v for k, v in p.items()}
    for c in campi:
        v = low.get(c.lower())
        if v not in (None, "") and str(v).strip() and str(v).lower() != "nan":
            return str(v).strip()
    return ""


def nome_tipo(f: Fonte, p: dict) -> tuple[str, str]:
    """Nome e tipo leggibili per la relazione, secondo lo strato."""
    s = f.strato
    if s == "natura2000":
        cod = _primo(p, "SITECODE", "codice", "cod_sito")
        nome = _primo(p, "SITENAME", "denominazi", "denominazione", "nome")
        tipo = N2K_TIPO.get(_primo(p, "SITETYPE", "tipo_sito", "tipo").upper(), _primo(p, "tipo") or "Natura 2000")
        return f"{cod} {nome}".strip() or "sito Natura 2000", tipo
    if s == "aree_protette":
        nome = _primo(p, "siteName", "denominazione", "nome", "denominazi")
        cod = _primo(p, "cddaDesignationCode", "designationTypeCode", "designation", "euap")
        tipo = NATDA_TIPO.get(cod.upper(), f.tipo or cod or "area protetta") if f.servizio == "eea" else f.tipo
        euap = _primo(p, "euap", "siteCode", "cddaId")
        return (f"{nome} ({euap})" if euap and euap not in nome else nome) or "area protetta", tipo
    if s == "iba":
        return f"{_primo(p, 'codice')} {_primo(p, 'denominazi', 'nome')}".strip() or "IBA", "IBA"
    if s == "ramsar":
        return _primo(p, "nome_gu", "nome", "denominazi") or "zona Ramsar", "zona umida Ramsar"
    # strati del SITAP (paesaggio e beni culturali): campi diversi per servizio
    nome = _primo(p, "oggetto", "denominazi", "denominazione", "nome", "sito", "titolo", "nome_vinc", "descrizion",
                  "DENOMINAZI", "NOME")
    tipo = f.tipo
    if s.startswith("beni_culturali"):
        tb = _primo(p, "tipo_bene")
        cl = _primo(p, "classe")
        tipo = ", ".join(x for x in (cl, tb) if x) or tipo
        com = _primo(p, "comune")
        nome = f"{nome} ({com})" if nome and com else nome
    elif s == "aree_archeologiche":
        tipo = _primo(p, "tipo") or tipo
    elif s == "unesco":
        tipo = f"UNESCO – {_primo(p, 'tipo_area') or f.tipo}"
    elif s == "paesaggio_136":
        leg = _primo(p, "legge")
        dec = _primo(p, "data_decreto")[:10]
        cod = _primo(p, "codvin")
        nome = (f"{nome} (vincolo {cod}{', ' + dec if dec else ''})" if cod else nome)
        tipo = f"{tipo} – {leg}" if leg else tipo
    elif s == "paesaggio_142_montagne":
        q = _primo(p, "quota")
        nome = nome or (f"territorio oltre {q} m s.l.m." if q else "")
    if f.regione:
        tipo = f"{tipo} ({f.regione})"
    return (nome or f.tipo or s)[:200], tipo[:120]


# ------------------------------------------------------------------------------------------ costruzione degli archivi
def griglia(g, passo: float = PASSO_GRIGLIA):
    """Spezza un poligono (o una linea) più grande di una cella in pezzi di una griglia regolare in gradi (§ 2)."""
    import shapely
    import shapely.prepared
    x0, y0, x1, y1 = g.bounds
    if x1 - x0 <= passo and y1 - y0 <= passo:
        return [g]
    pezzi = []
    i0, i1 = math.floor(x0 / passo), math.floor(x1 / passo)
    j0, j1 = math.floor(y0 / passo), math.floor(y1 / passo)
    albero_g = shapely.prepared.prep(g)
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            cella = shapely.box(i * passo, j * passo, (i + 1) * passo, (j + 1) * passo)
            if not albero_g.intersects(cella):
                continue
            x = g.intersection(cella)
            x = _solo_dimensione(x, g)
            if x is not None and not x.is_empty:
                pezzi.append(x)
    return pezzi


def _solo_dimensione(x, originale):
    """Dopo un ritaglio tiene solo le parti della stessa dimensione dell'originale (niente linee dai poligoni)."""
    import shapely
    dim = shapely.get_dimensions(originale)
    if x.geom_type == "GeometryCollection":
        parti = [p for p in x.geoms if shapely.get_dimensions(p) == dim and not p.is_empty]
        if not parti:
            return None
        return shapely.union_all(parti) if len(parti) > 1 else parti[0]
    return x if shapely.get_dimensions(x) == dim else None


def ripara(g):
    import shapely
    if g is None or g.is_empty:
        return None
    if not g.is_valid:
        g = shapely.make_valid(g)
        if g.geom_type == "GeometryCollection":
            parti = [p for p in g.geoms if shapely.get_dimensions(p) == 2]
            g = shapely.union_all(parti) if parti else None
    if g is not None and shapely.get_dimensions(g) == 2 and SEMPLIFICA_GRADI:
        s = g.simplify(SEMPLIFICA_GRADI, preserve_topology=True)
        g = s if s.is_valid and not s.is_empty else g
    return g if g is not None and not g.is_empty else None


def elementi_fonte(f: Fonte, cartella: Path, bbox=None):
    """(geom, nome, tipo, attributi) già riparati e spezzati, dai grezzi di una fonte."""
    import shapely
    sel = _filtro(f.seleziona)
    dove = None
    if f.servizio == "eea":
        dove = ("MS = 'IT'" if f.strato == "natura2000" else "cddaCountryCode = 'ITA'")
    riquadro = shapely.box(*bbox) if bbox else None
    for p, g in leggi_grezzi(cartella, bbox, dove):
        if f.servizio == "eea" and not _italiano(f, p):
            continue
        if not sel(p):
            continue
        g = ripara(g)
        if g is None or (riquadro is not None and not g.intersects(riquadro)):
            continue
        nome, tipo = nome_tipo(f, p)
        attr = {k: v for k, v in p.items() if v is not None and str(v) != "nan" and not isinstance(v, (bytes, bytearray))}
        attr["fonte_servizio"] = f.layer or f.servizio
        if f.regione:
            attr["regione_fonte"] = f.regione
        for pezzo in griglia(g):
            if riquadro is None or pezzo.intersects(riquadro):     # nelle prove: solo i pezzi del riquadro
                yield pezzo, nome, tipo, attr


def _italiano(f: Fonte, p: dict) -> bool:
    """Filtro di riserva se il `where` non si è potuto applicare (campi con nomi diversi)."""
    if f.strato == "natura2000":
        v = _primo(p, "MS", "SITECODE")
        return v.upper().startswith("IT")
    v = _primo(p, "cddaCountryCode", "ISO3", "iso3", "countryCode", "parentISO", "PARENT_ISO")
    return v.upper() in ("ITA", "IT") if v else _primo(p, "cddaId", "siteCode").upper().startswith("IT")


def costruisci(fonti: Iterable[Fonte], strati_reg: list[dict], lavoro: Path = LAVORO, dest: Path = CARTELLA,
               bbox=None, strati: list[str] | None = None, costruttori: dict | None = None) -> dict:
    """Un archivio `<id>.sqlite` per ogni strato del registro che ha grezzi in `lavoro/<id>/`."""
    per_strato: dict[str, list[Fonte]] = {}
    for f in fonti:
        per_strato.setdefault(f.strato, []).append(f)
    out = {}
    for s in strati_reg:
        sid = s["id"]
        if strati and sid not in strati:
            continue
        ff = per_strato.get(sid, [])
        presenti = [f for f in ff if (lavoro / sid / f.codice).exists()]
        if not presenti:
            out[sid] = {"esito": "nessun grezzo", "cartella": str(lavoro / sid)}
            continue
        principali = [f for f in presenti if not f.ripiego]
        usate = principali or presenti
        t0 = time.time()

        def tutti():
            for f in usate:
                c = (costruttori or {}).get(f.servizio)
                gen = c(f, lavoro / sid / f.codice, bbox) if c else elementi_fonte(f, lavoro / sid / f.codice, bbox)
                yield from gen

        lic = {f.licenza for f in usate if f.licenza}
        mostra = [f.mostrabile for f in usate if f.mostrabile is not None]
        info = {"id": sid, "nome": s.get("nome", sid), "fonte": s.get("fonte", ""), "url": s.get("url", ""),
                "licenza": "; ".join(sorted(lic)) or s.get("licenza", ""), "attribuzione": s.get("attribuzione", ""),
                "anno": str(s.get("anno", "")), "edizione": s.get("edizione", ""),
                "copertura": s.get("copertura", "nazionale") if not bbox else f"riquadro {bbox}",
                "mostrabile": json.dumps(bool(s.get("mostrabile", True)) and all(mostra)),
                "fonti_usate": json.dumps([f.layer or (f.url if isinstance(f.url, str) else f.url[0]) for f in usate]),
                "ripiego": json.dumps(not principali)}
        n = scrivi_archivio(dest / f"{sid}.sqlite", info, tutti())
        out[sid] = {"elementi": n, "file": str(dest / f"{sid}.sqlite"),
                    "mb": round((dest / f"{sid}.sqlite").stat().st_size / 1e6, 2), "secondi": round(time.time() - t0, 1),
                    "ripiego": not principali}
        log.info("%s: %d elementi, %.1f MB", sid, n, out[sid]["mb"])
    return out


# ------------------------------------------------------------------------------------------ valutazione (§ 4)
def _cartella_archivi(ctx: dict) -> Path:
    d = Path(ctx.get("dati") or DATI)
    return d / "fv_vincoli" if (d / "fv_vincoli").is_dir() else d


def valuta_strato(terreno, s: dict, cartella: Path, tr=None) -> dict:
    """Esito di uno strato sul terreno (shapely EPSG:4326), nel formato del contratto (§ 4)."""
    import shapely
    from pyproj import Transformer
    tr = tr or Transformer.from_crs(4326, EPSG_MISURE, always_xy=True)
    base = {"strato": s["id"], "nome": s.get("nome", s["id"]), "gruppo": s.get("gruppo", ""), "effetto": s.get("effetto", ""),
            "esito": "non_disponibile", "area_m2": 0.0, "quota": 0.0, "distanza_m": None, "elementi": [],
            "norma": s.get("norma", ""), "fonte": s.get("fonte", ""), "licenza": s.get("licenza", ""),
            "anno": str(s.get("anno", "")), "nota": s.get("note", "")}
    percorso = cartella / f"{s['id']}.sqlite"
    if not percorso.exists():
        base["nota"] = "archivio non ancora preparato sul server"
        return base
    info = leggi_info(percorso)
    if info.get("licenza"):
        base["licenza"] = info["licenza"]
    if info.get("anno"):
        base["anno"] = info["anno"]
    fascia = float(s.get("fascia_m", 0) or 0)
    vicino = float(s.get("vicino_m", 0) or 0)
    raggio = max(fascia, vicino) + 50.0
    x0, y0, x1, y1 = terreno.bounds
    lat = (y0 + y1) / 2
    dy = raggio / 111_320.0
    dx = raggio / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    trovati = cerca(percorso, (x0 - dx, y0 - dy, x1 + dx, y1 + dy))
    T = proietta(terreno, tr)
    area_t = T.area or 1.0
    parti, per_nome = [], {}
    interf = False
    dmin = None
    for g, nome, tipo, attr in trovati:
        G = proietta(g, tr)
        d = T.distance(G)
        if d > raggio:
            continue
        dmin = d if dmin is None else min(dmin, d)
        copre = G.buffer(fascia) if fascia > 0 else G
        a = 0.0
        if shapely.get_dimensions(copre) == 2 and copre.intersects(T):
            x = copre.intersection(T)
            a = x.area
            if a > 0:
                parti.append(x)
        if d == 0:
            interf = True
        k = (nome or "", tipo or "")
        e = per_nome.setdefault(k, {"nome": nome or s.get("nome", ""), "tipo": tipo or "", "distanza_m": d, "area_m2": 0.0})
        e["distanza_m"] = min(e["distanza_m"], d)
        if d == 0 and shapely.get_dimensions(G) == 2:
            e["area_m2"] += G.intersection(T).area
    area = shapely.union_all(parti).area if parti else 0.0
    if interf:
        esito = "interferenza"
    elif area > 0:
        esito = "fascia"
    elif dmin is not None and dmin <= vicino:
        esito = "vicino"
    else:
        esito = "nessuna"
    elementi = sorted(per_nome.values(), key=lambda e: (e["distanza_m"], -e["area_m2"]))
    elementi = [dict(e, distanza_m=round(e["distanza_m"], 1), area_m2=round(e["area_m2"], 1)) for e in elementi
                if e["distanza_m"] <= max(vicino, fascia) or e["distanza_m"] == 0][:10]
    base.update(esito=esito, area_m2=round(area, 1), quota=round(min(1.0, area / area_t), 4),
                distanza_m=round(dmin, 1) if dmin is not None else None, elementi=elementi)
    if info.get("ripiego") == "true":
        base["nota"] = (base["nota"] + " " if base["nota"] else "") + "Archivio costruito dalla fonte di ripiego (" + \
            info.get("licenza", "") + ")."
    return base


def valuta_strati(terreno, ctx: dict, modulo: str, percorso_registro: Path = REGISTRO) -> list[dict]:
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, EPSG_MISURE, always_xy=True)
    cartella = _cartella_archivi(ctx)
    out = []
    for s in strati_del_modulo(modulo, percorso_registro):
        try:
            out.append(valuta_strato(terreno, s, cartella, tr))
        except Exception as e:                                    # noqa: BLE001 - un archivio rovinato non ferma l'analisi
            log.exception("valutazione di %s fallita", s.get("id"))
            out.append({"strato": s["id"], "nome": s.get("nome", ""), "gruppo": s.get("gruppo", ""),
                        "effetto": s.get("effetto", ""), "esito": "non_disponibile", "area_m2": 0.0, "quota": 0.0,
                        "distanza_m": None, "elementi": [], "norma": s.get("norma", ""), "fonte": s.get("fonte", ""),
                        "licenza": s.get("licenza", ""), "anno": str(s.get("anno", "")),
                        "nota": f"errore nella lettura dell'archivio ({type(e).__name__})"})
    return out


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti degli strati del gruppo «ambiente» (contratto § 4)."""
    return valuta_strati(terreno, ctx, "strati_ambiente")


# ------------------------------------------------------------------------------------------ comandi del gruppo
def comando_scarica(gruppo: str, bbox=None, lavoro: Path = LAVORO, strati=None) -> dict:
    from . import strati_paesaggio
    fonti = FONTI if gruppo == "ambiente" else strati_paesaggio.fonti_gruppo(gruppo)
    return scarica(fonti, lavoro, bbox, strati)


def comando_costruisci(gruppo: str, bbox=None, lavoro: Path = LAVORO, dest: Path = CARTELLA, strati=None,
                       pulisci: bool = False) -> dict:
    from . import strati_paesaggio
    if gruppo == "ambiente":
        fonti, modulo, costr = FONTI, "strati_ambiente", None
    else:
        fonti, modulo, costr = strati_paesaggio.fonti_gruppo(gruppo), "strati_paesaggio", strati_paesaggio.COSTRUTTORI
    reg = [s for s in strati_del_modulo(modulo) if s.get("gruppo") == gruppo]
    out = costruisci(fonti, reg, lavoro, dest, bbox, strati, costr)
    if pulisci:
        for s in reg:
            if out.get(s["id"], {}).get("elementi") is not None:
                shutil.rmtree(lavoro / s["id"], ignore_errors=True)
    return out
