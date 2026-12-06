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

Il motore (classe `Fonte`, `scarica_fonti`, `costruisci_fonti`, `valuta_strati`) serve anche a `strati_paesaggio.py`
(gruppi «paesaggio» e «beni_culturali», dal SITAP del Ministero della cultura).

Effetti e norme stanno nel registro (`registro.toml`): qui solo come si prendono e si misurano i dati. Oltre al § 4 del
contratto ogni esito ha `effetto_prudente` e `letture` (le due letture «norma» e «prudente» del piano del 30/11, decisione
V1 aperta), `fasce` (quota del terreno entro ogni distanza delle regole, proposta dell'agente C) e `mostrabile`.

Licenze: le geometrie degli elementi non escono mai dalla valutazione (solo nomi, tipi, distanze, aree); l'unica funzione
che le restituisce, `elementi_mostrabili`, rifiuta gli strati non mostrabili (PermissionError).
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
# archivi <id>.sqlite (contratto § 1); FV_VINCOLI_DATI come nel pacchetto dell'agente E
CARTELLA = Path(os.environ.get("FV_VINCOLI_DATI") or (DATI / "fv_vincoli"))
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


RE_RESTITUITI = re.compile(rb'"numberReturned"\s*:\s*(\d+)')


def _numero_elementi(dati: bytes, layer: str) -> int:
    """Elementi di una pagina GeoJSON di GeoServer senza leggerla tutta (06/12/2026: i boschi della Basilicata hanno un
    elemento da 130 MB e `json.loads` della pagina portava il server fuori memoria, «Killed» al passo W10).
    GeoServer scrive `numberReturned` in fondo; se manca, si legge il JSON come prima."""
    if not dati.lstrip()[:1] == b"{":
        raise IOError(f"{layer}: risposta non JSON ({dati[:200]!r})")
    m = RE_RESTITUITI.search(dati[-4096:]) or (RE_RESTITUITI.search(dati[:4096]) if len(dati) > 4096 else None)
    if m:
        return int(m.group(1))
    try:
        d = json.loads(dati)
    except ValueError as e:
        raise IOError(f"{layer}: risposta non JSON ({dati[:200]!r})") from e
    return len(d.get("features") or [])


def _geoserver_a_pagine(url: str, layer: str, cartella: Path, bbox=None, pagina: int = 5000, pausa: float = 0.5) -> int:
    cartella.mkdir(parents=True, exist_ok=True)
    n, inizio, k = 0, 0, 0
    while True:
        p = dict(service="WFS", version="2.0.0", request="GetFeature", typeNames=layer, outputFormat="application/json",
                 srsName="EPSG:4326", count=pagina, startIndex=inizio)
        if bbox:   # in WFS 2.0 con l'urn l'ordine è lat, lon
            p["bbox"] = f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]},urn:ogc:def:crs:EPSG::4326"
        dati = _leggi(_con_parametri(url, **p))
        m = _numero_elementi(dati, layer)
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


# ------------------------------------------------------------------------------------------ verifica dei nomi (tappa 2)
# Tappa 2 (01/12/2026): i nomi degli strati del SITAP e del Geoportale nazionale vengono da una sessione del 30/11 e dal
# workspace i due servizi non rispondono (SITAP e EEA: connessione chiusa; MASE: «Access Denied» dell'Akamai). Prima
# della costruzione completa, sull'host: `verifica` legge i GetCapabilities, dice quali nomi mancano e propone il nome
# più simile; le correzioni sicure finiscono in `<lavoro>/correzioni_nomi.json` e scarico e costruzione le applicano da
# sé (senza cambiare il codice). Le correzioni dubbie restano «da decidere» nell'uscita: si mettono a mano nel file.
ZONE = {                                                   # riquadri di prova (lon0, lat0, lon1, lat1), ~20 km attorno
    "murgia": (16.21, 40.62, 16.69, 40.98),                # 40,80 N 16,45 E (Altamura–Gravina, il caso del webinar)
    "rimini": (12.32, 43.88, 12.81, 44.24),                # Rimini, 44,06 N 12,57 E (Emilia-Romagna, fase 17)
}
CORREZIONI = "correzioni_nomi.json"
SOGLIA_SICURA = 0.92                                       # somiglianza minima per una correzione automatica


def nomi_capabilities(xml: bytes) -> list[str]:
    """Nomi dei FeatureType di un GetCapabilities WFS (1.0, 1.1, 2.0; GeoServer e MapServer)."""
    import xml.etree.ElementTree as ET
    try:
        radice = ET.fromstring(xml)
    except ET.ParseError as e:
        raise IOError(f"GetCapabilities non leggibile: {xml[:200]!r}") from e
    out = []
    for ft in radice.iter():
        if ft.tag.rsplit("}", 1)[-1] != "FeatureType":
            continue
        for c in ft:
            if c.tag.rsplit("}", 1)[-1] == "Name" and (c.text or "").strip():
                out.append(c.text.strip())
                break
    return out


def leggi_correzioni(lavoro: Path = LAVORO) -> dict:
    """{nome vecchio: nome giusto} da `<lavoro>/correzioni_nomi.json` (vuoto se il file non c'è o è rovinato)."""
    p = Path(lavoro) / CORREZIONI
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in (d.get("correzioni", d) or {}).items() if isinstance(v, str) and v}
    except (OSError, ValueError, AttributeError):
        return {}


def corretta(f: Fonte, correzioni: dict) -> Fonte:
    """La fonte con il nome dello strato corretto, se c'è una correzione per il suo `layer`."""
    import dataclasses
    nuovo = correzioni.get(f.layer) if f.layer else None
    return dataclasses.replace(f, layer=nuovo) if nuovo and nuovo != f.layer else f


def _url_capabilities(f: Fonte) -> str:
    v = "2.0.0" if f.servizio == "geoserver" else "1.1.0"
    return _con_parametri(f.url if isinstance(f.url, str) else f.url[0], service="WFS", version=v,
                          request="GetCapabilities")


def _simili(nome: str, nomi: list[str]) -> list[tuple[str, float]]:
    """Nomi più simili (somiglianza 0–1), confrontando anche senza lo spazio di lavoro («sitap_ws:» …) e senza
    maiuscole."""
    import difflib
    breve = lambda n: n.split(":", 1)[-1].lower()                     # noqa: E731
    out = []
    for n in nomi:
        r = max(difflib.SequenceMatcher(None, nome.lower(), n.lower()).ratio(),
                difflib.SequenceMatcher(None, breve(nome), breve(n)).ratio())
        if n.lower() == nome.lower() or breve(n) == breve(nome):
            r = 1.0
        out.append((n, round(r, 3)))
    return sorted((x for x in out if x[1] >= 0.6), key=lambda x: -x[1])[:3]


def verifica_nomi(fonti: Iterable[Fonte], lavoro: Path = LAVORO, leggi: Callable[[str], bytes] | None = None,
                  scrivi: bool = True, pausa: float = 2.0) -> dict:
    """Confronta i `layer` delle fonti WFS con i GetCapabilities dei servizi (uno per servizio, con pausa tra l'uno e
    l'altro). Per ogni nome: «ok», «corretto» (un solo nome molto simile: correzione automatica) o «da decidere» (nessun
    nome simile o più candidati). Con `scrivi` le correzioni sicure si aggiungono a `<lavoro>/correzioni_nomi.json`."""
    leggi = leggi or (lambda u: _leggi(u, tentativi=3, pausa=5.0))
    per_url: dict[str, list[Fonte]] = {}
    for f in fonti:
        if f.servizio in ("geoserver", "mapserver") and f.layer:
            per_url.setdefault(_url_capabilities(f), []).append(f)
    out: dict = {"servizi": {}, "ok": [], "corretti": {}, "da_decidere": {}, "errori": {}}
    for k, (url, ff) in enumerate(per_url.items()):
        if k:
            time.sleep(pausa)
        try:
            nomi = nomi_capabilities(leggi(url))
        except Exception as e:                                       # noqa: BLE001 - un servizio fermo non ferma gli altri
            out["errori"][url] = str(e)[:300]
            continue
        out["servizi"][url] = len(nomi)
        insieme = set(nomi)
        for f in ff:
            if f.layer in insieme:
                out["ok"].append(f.layer)
                continue
            simili = _simili(f.layer, nomi)
            uguali = [n for n, r in simili if r >= 1.0]           # stesso nome con altre maiuscole o altro workspace
            sicuri = uguali if len(uguali) == 1 else [n for n, r in simili if r >= SOGLIA_SICURA]
            if len(sicuri) == 1:
                out["corretti"][f.layer] = sicuri[0]
            else:
                out["da_decidere"][f.layer] = [{"nome": n, "somiglianza": r} for n, r in simili]
    if scrivi and out["corretti"]:
        Path(lavoro).mkdir(parents=True, exist_ok=True)
        tutte = {**leggi_correzioni(lavoro), **out["corretti"]}
        (Path(lavoro) / CORREZIONI).write_text(json.dumps({"correzioni": tutte, "aggiornato": time.strftime("%Y-%m-%d %H:%M")},
                                                          ensure_ascii=False, indent=1), encoding="utf-8")
        out["file_correzioni"] = str(Path(lavoro) / CORREZIONI)
    return out


# ------------------------------------------------------------------------------------------ scarico di un gruppo
def scarica_fonti(fonti: Iterable[Fonte], lavoro: Path = LAVORO, bbox=None, strati: list[str] | None = None) -> dict:
    """Scarica i grezzi di ogni fonte in `lavoro/<strato>/<fonte>/`. Un servizio che non risponde non ferma gli
    altri: finisce in `errori`. Le fonti di ripiego si scaricano solo se le principali dello strato falliscono.
    I nomi degli strati si correggono con `<lavoro>/correzioni_nomi.json`, se c'è (comando `verifica`)."""
    out: dict = {"cartella": str(lavoro), "fonti": {}, "errori": {}}
    corr = leggi_correzioni(lavoro)
    fonti = [corretta(f, corr) for f in fonti if not strati or f.strato in strati]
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
        attr = _attributi_json(p)
        attr["fonte_servizio"] = f.layer or f.servizio
        if f.regione:
            attr["regione_fonte"] = f.regione
        for pezzo in griglia(g):
            if riquadro is None or pezzo.intersects(riquadro):     # nelle prove: solo i pezzi del riquadro
                yield pezzo, nome, tipo, attr


def _attributi_json(p: dict) -> dict:
    """Attributi pronti per JSON con qualunque `scrivi_archivio` (anche quello dell'agente E, senza `default=str`): date
    e numeri di numpy/pandas diventano testo o numeri semplici; vuoti, NaN e binari si tolgono."""
    out = {}
    for k, v in p.items():
        if v is None or isinstance(v, (bytes, bytearray)) or str(v) in ("nan", "NaT", "None"):
            continue
        if isinstance(v, (bool, int, float, str)):
            out[str(k)] = v
        elif hasattr(v, "item") and not hasattr(v, "isoformat"):       # numeri di numpy
            try:
                out[str(k)] = v.item()
            except (ValueError, TypeError):
                out[str(k)] = str(v)
        elif hasattr(v, "isoformat"):                                   # date, Timestamp
            out[str(k)] = v.isoformat()
        else:
            out[str(k)] = str(v)
    return out


def _italiano(f: Fonte, p: dict) -> bool:
    """Filtro di riserva se il `where` non si è potuto applicare (campi con nomi diversi)."""
    if f.strato == "natura2000":
        v = _primo(p, "MS", "SITECODE")
        return v.upper().startswith("IT")
    v = _primo(p, "cddaCountryCode", "ISO3", "iso3", "countryCode", "parentISO", "PARENT_ISO")
    return v.upper() in ("ITA", "IT") if v else _primo(p, "cddaId", "siteCode").upper().startswith("IT")


def costruisci_fonti(fonti: Iterable[Fonte], strati_reg: list[dict], lavoro: Path = LAVORO, dest: Path = CARTELLA,
               bbox=None, strati: list[str] | None = None, costruttori: dict | None = None) -> dict:
    """Un archivio `<id>.sqlite` per ogni strato del registro che ha grezzi in `lavoro/<id>/`."""
    per_strato: dict[str, list[Fonte]] = {}
    corr = leggi_correzioni(lavoro)
    for f in (corretta(x, corr) for x in fonti):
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
NOTA_MANCA = "archivio non ancora preparato sul server"
PIENA = 0.999                       # quota oltre la quale il terreno è «tutto» entro una fascia (come idonee.py)
LETTURE = ("norma", "prudente")     # decisione V1 aperta: si calcolano entrambe, sceglie chi usa l'esito
REGOLE = Path(__file__).with_name("regole_idonee.toml")               # dell'agente C: se c'è, se ne leggono le distanze


def _cartella_archivi(ctx: dict) -> Path:
    d = Path(ctx.get("dati") or CARTELLA)
    return d / "fv_vincoli" if (d / "fv_vincoli").is_dir() else d


def _vero(v) -> bool:
    return v is True or str(v).strip().lower() in ("true", "1", "sì", "si", "yes")


def _corrisponde(sid: str, gruppo: str, nomi) -> bool:
    """Un id del registro corrisponde a un elenco di ruoli di regole_idonee.toml (id esatti, «prefisso*», «gruppo:x»)."""
    for n in nomi or []:
        n = str(n)
        if n == sid or (n.endswith("*") and sid.startswith(n[:-1])) or (n.startswith("gruppo:") and gruppo == n[7:]):
            return True
    return False


def distanze_regole(s: dict, percorso: Path = REGOLE) -> set[float]:
    """Distanze (m) che le regole delle aree idonee chiedono per lo strato `s` (per `strato` o per `ruolo`, anche con
    `vincolo_beni_m` per i beni tutelati). Vuoto se il file dell'agente C non c'è ancora o non si legge."""
    try:
        with open(percorso, "rb") as f:
            d = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return set()
    ruoli = d.get("ruoli", {})
    sid, gruppo = s["id"], s.get("gruppo", "")
    out: set[float] = set()
    for r in d.get("regola", []):
        c = r.get("condizione") or {}
        if c.get("tipi"):
            continue                                  # i tipi degli strati di questo modulo non hanno regole proprie
        mio = c.get("strato") == sid or (c.get("ruolo") and _corrisponde(sid, gruppo, ruoli.get(c["ruolo"], [c["ruolo"]])))
        if mio:
            out.add(0.0 if c.get("dentro") else float(c.get("entro_m") or 0))
            if c.get("oltre_m"):
                out.add(float(c["oltre_m"]))
        if r.get("vincolo_beni_m") and _corrisponde(sid, gruppo, ruoli.get("beni_tutelati", [])):
            out.add(float(r["vincolo_beni_m"]))
    return out


def distanze_fasce(s: dict, percorso_regole: Path = REGOLE) -> list[float]:
    """Distanze delle `fasce` di uno strato: 0 (sovrapposizione), la fascia di rispetto, «vicino», `fasce_m` del
    registro e le distanze delle regole delle aree idonee."""
    d = {0.0, float(s.get("fascia_m", 0) or 0), float(s.get("vicino_m", 0) or 0)}
    d |= {float(x) for x in s.get("fasce_m", []) or []}
    d |= distanze_regole(s, percorso_regole)
    return sorted(x for x in d if x >= 0)


def effetti(s: dict) -> dict:
    """Effetto nelle due letture: «norma» (campo `effetto`, quello del contratto) e «prudente» (`effetto_prudente`,
    uguale a `effetto` se manca)."""
    e = s.get("effetto", "")
    return {"norma": e, "prudente": s.get("effetto_prudente") or e}


def _letture(s: dict, esito: str, area: float, quota: float) -> dict:
    """Per ogni lettura: effetto e parte del terreno esclusa (solo se l'effetto è «esclude» e c'è sovrapposizione)."""
    out = {}
    for k, eff in effetti(s).items():
        tocca = esito in ("interferenza", "fascia")
        out[k] = {"effetto": eff, "esclusa_m2": round(area, 1) if eff == "esclude" and tocca else 0.0,
                  "quota_esclusa": round(quota, 4) if eff == "esclude" and tocca else 0.0}
    return out


def esito_vuoto(s: dict, esito: str = "non_disponibile", nota: str = "") -> dict:
    """Esito senza misure (archivio mancante o illeggibile): mai «nessuna», così la relazione non lo prende per «nessun
    vincolo»."""
    return {"strato": s["id"], "nome": s.get("nome", s["id"]), "gruppo": s.get("gruppo", ""),
            "effetto": s.get("effetto", ""), "effetto_prudente": effetti(s)["prudente"],
            "letture": _letture(s, esito, 0.0, 0.0), "esito": esito, "area_m2": 0.0, "quota": 0.0, "distanza_m": None,
            "elementi": [], "fasce": [], "norma": s.get("norma", ""), "fonte": s.get("fonte", ""),
            "licenza": s.get("licenza", ""), "anno": str(s.get("anno", "")), "mostrabile": bool(s.get("mostrabile")),
            "nota": nota or s.get("note", "")}


def _bbox_metri(g, metri: float) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = g.bounds
    lat = (y0 + y1) / 2
    dy = metri / 110_574.0
    dx = metri / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    return x0 - dx, y0 - dy, x1 + dx, y1 + dy


def calcola_fasce(T, geometrie: list, distanze: list[float]) -> list[dict]:
    """Quota del terreno T (EPSG:3035) entro ciascuna distanza dagli elementi (EPSG:3035): formato di `idonee.py`
    dell'agente C, `{"m", "tipi", "quota", "area_m2", "distanza_m", "tutto"}`.

    Per ogni distanza m gli elementi si ritagliano al riquadro di T allargato di m (un punto di T entro m da un elemento
    ha il punto più vicino dell'elemento dentro quel riquadro: il ritaglio non cambia il risultato) e solo dopo si
    allargano: i boschi grandi non costano più dei piccoli."""
    import shapely
    sup = T.area or 1.0
    vivi = [(g, float(T.distance(g))) for g in geometrie if g is not None and not g.is_empty]
    dmin = round(min(d for _, d in vivi), 1) if vivi else None
    out = []
    for m in distanze:
        f = {"m": m, "tipi": None, "quota": 0.0, "area_m2": 0.0, "distanza_m": dmin, "tutto": False}
        sel = [g for g, d in vivi if d <= m]
        if sel:
            x0, y0, x1, y1 = T.bounds
            riq = shapely.box(x0 - m - 1, y0 - m - 1, x1 + m + 1, y1 + m + 1)
            u = shapely.union_all([g.intersection(riq) for g in sel])
            zona = u.buffer(m, quad_segs=16) if m > 0 else u
            if shapely.get_dimensions(zona) == 2 and zona.intersects(T):
                a = float(T.intersection(zona).area)
                q = min(1.0, a / sup)
                f.update(quota=round(q, 4), area_m2=round(a, 1), tutto=q >= PIENA)
        out.append(f)
    return out


def valuta_strato(terreno, s: dict, cartella: Path, tr=None, geometria: bool = True,
                  percorso_regole: Path = REGOLE) -> dict:
    """Esito di uno strato sul terreno (shapely EPSG:4326), nel formato del contratto (§ 4), più:

    - `effetto_prudente` e `letture` = {"norma": {...}, "prudente": {...}} (effetto e parte esclusa in ciascuna lettura:
      decisione V1 aperta, nessuna scelta qui);
    - `fasce` = [{"m", "tipi", "quota", "area_m2", "distanza_m", "tutto"}] per le distanze del registro e delle regole
      (proposta dell'agente C: così le aree idonee sanno se il terreno è TUTTO entro una fascia);
    - `mostrabile` (registro E archivio: un archivio fatto dal ripiego con licenza chiusa non è mostrabile);
    - con `geometria=True` la chiave privata `_geom` (parte del terreno coperta, EPSG:4326) che l'analisi usa per la
      superficie utilizzabile e **toglie** prima di rispondere, come vuole `analisi.py` dell'agente E.

    Mai geometrie degli elementi dello strato: solo nomi, tipi, distanze e aree."""
    import shapely
    from pyproj import Transformer
    tr = tr or Transformer.from_crs(4326, EPSG_MISURE, always_xy=True)
    percorso = cartella / f"{s['id']}.sqlite"
    if not percorso.exists():
        return esito_vuoto(s, "non_disponibile", NOTA_MANCA)
    info = leggi_info(percorso)
    base = esito_vuoto(s, "nessuna", s.get("note", ""))
    if info.get("licenza"):
        base["licenza"] = info["licenza"]
    if info.get("anno"):
        base["anno"] = info["anno"]
    if "mostrabile" in info:
        base["mostrabile"] = bool(s.get("mostrabile")) and _vero(info["mostrabile"])
    fascia = float(s.get("fascia_m", 0) or 0)
    vicino = float(s.get("vicino_m", 0) or 0)
    distanze = distanze_fasce(s, percorso_regole)
    raggio = max([fascia, vicino] + distanze) + 50.0
    trovati = cerca(percorso, _bbox_metri(terreno, raggio))
    T = proietta(terreno, tr)
    area_t = T.area or 1.0
    parti, per_nome, vicine = [], {}, []
    interf = False
    dmin = None
    for g, nome, tipo, attr in trovati:
        if g is None or g.is_empty:
            continue
        G = proietta(g, tr)
        d = T.distance(G)
        if d > raggio:
            continue
        vicine.append(G)
        dmin = d if dmin is None else min(dmin, d)
        copre = G.buffer(fascia) if fascia > 0 else G
        if shapely.get_dimensions(copre) == 2 and copre.intersects(T):
            x = copre.intersection(T)
            if x.area > 0:
                parti.append(x)
        if d == 0:
            interf = True
        k = (nome or "", tipo or "")
        e = per_nome.setdefault(k, {"nome": nome or s.get("nome", ""), "tipo": tipo or "", "distanza_m": d, "area_m2": 0.0})
        e["distanza_m"] = min(e["distanza_m"], d)
        if d == 0 and shapely.get_dimensions(G) == 2:
            e["area_m2"] += G.intersection(T).area
    unione = shapely.union_all(parti) if parti else None
    area = unione.area if unione is not None else 0.0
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
    quota = min(1.0, area / area_t)
    base.update(esito=esito, area_m2=round(area, 1), quota=round(quota, 4),
                distanza_m=round(dmin, 1) if dmin is not None else None, elementi=elementi,
                letture=_letture(s, esito, area, quota), fasce=calcola_fasce(T, vicine, distanze))
    if _vero(info.get("ripiego")):
        base["nota"] = (base["nota"] + " " if base["nota"] else "") + "Archivio costruito dalla fonte di ripiego (" + \
            info.get("licenza", "") + ")."
    if esito == "fascia" and fascia:
        base["nota"] = (base["nota"] + " " if base["nota"] else "") + f"Fascia di rispetto di {int(fascia)} m."
    if geometria and unione is not None and not unione.is_empty:
        from pyproj import Transformer as _T
        base["_geom"] = proietta(unione, _T.from_crs(EPSG_MISURE, 4326, always_xy=True))
    return base


def valuta_strati(terreno, ctx: dict, modulo: str, percorso_registro: Path = REGISTRO,
                  percorso_regole: Path = REGOLE) -> list[dict]:
    """Esiti degli strati del registro che appartengono a `modulo`. `ctx["geometrie_interne"] = False` toglie anche la
    chiave privata `_geom`."""
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, EPSG_MISURE, always_xy=True)
    cartella = _cartella_archivi(ctx)
    geometria = ctx.get("geometrie_interne", True) is not False
    out = []
    for s in strati_del_modulo(modulo, percorso_registro):
        try:
            out.append(valuta_strato(terreno, s, cartella, tr, geometria, percorso_regole))
        except Exception as e:                                    # noqa: BLE001 - un archivio rovinato non ferma l'analisi
            log.exception("valutazione di %s fallita", s.get("id"))
            out.append(esito_vuoto(s, "non_disponibile", f"errore nella lettura dell'archivio ({type(e).__name__})"))
    return out


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti degli strati del gruppo «ambiente» (contratto § 4)."""
    return valuta_strati(terreno, ctx, "strati_ambiente")


def esiti_pubblici(esiti: list[dict]) -> list[dict]:
    """Esiti senza le chiavi private (`_geom`…): quello che può andare in una risposta, in un file o nel PDF."""
    return [{k: v for k, v in e.items() if not str(k).startswith("_")} for e in esiti]


# ------------------------------------------------------------------------------------------ licenze: cosa si può mostrare
def mostrabile(sid: str, ctx: dict | None = None, percorso_registro: Path = REGISTRO) -> bool:
    """True solo se lo strato è `mostrabile` nel registro E nell'archivio (un archivio costruito da un ripiego con licenza
    chiusa resta non mostrabile anche se la fonte principale è aperta). Strato sconosciuto o archivio mancante: False."""
    s = next((x for x in registro(percorso_registro) if x.get("id") == sid), None)
    if s is None or not _vero(s.get("mostrabile")):
        return False
    p = _cartella_archivi(ctx or {}) / f"{sid}.sqlite"
    if not p.exists():
        return False
    return _vero(leggi_info(p).get("mostrabile", "true"))


def elementi_mostrabili(sid: str, bbox, ctx: dict | None = None, massimo: int = 5000,
                        percorso_registro: Path = REGISTRO) -> dict:
    """GeoJSON degli elementi di uno strato nel riquadro, per la mappa (`GET /api/fv-vincoli/strati`). È l'unica funzione
    di questi moduli che restituisce geometrie degli elementi: **PermissionError** se lo strato non è mostrabile
    (licenza non dichiarata o restrittiva: SITAP, Vincoli in Rete, IBA, Ramsar, ripiego MASE)."""
    if not mostrabile(sid, ctx, percorso_registro):
        raise PermissionError(f"strato {sid} non mostrabile: licenza non dichiarata o restrittiva, solo elaborazioni")
    import shapely
    feats = []
    for g, nome, tipo, _a in cerca(_cartella_archivi(ctx or {}) / f"{sid}.sqlite", tuple(bbox)):
        if len(feats) >= massimo:
            return {"type": "FeatureCollection", "features": [], "troppi": True}
        feats.append({"type": "Feature", "geometry": shapely.geometry.mapping(g), "properties": {"nome": nome, "tipo": tipo}})
    return {"type": "FeatureCollection", "features": feats}


# ------------------------------------------------------------------------------------------ comandi del gruppo
def comando_scarica(gruppo: str, bbox=None, lavoro: Path = LAVORO, strati=None) -> dict:
    from . import strati_paesaggio
    fonti = FONTI if gruppo == "ambiente" else strati_paesaggio.fonti_gruppo(gruppo)
    return scarica_fonti(fonti, lavoro, bbox, strati)


def comando_costruisci(gruppo: str, bbox=None, lavoro: Path = LAVORO, dest: Path = CARTELLA, strati=None,
                       pulisci: bool = False) -> dict:
    from . import strati_paesaggio
    if gruppo == "ambiente":
        fonti, modulo, costr = FONTI, "strati_ambiente", None
    else:
        fonti, modulo, costr = strati_paesaggio.fonti_gruppo(gruppo), "strati_paesaggio", strati_paesaggio.COSTRUTTORI
    reg = [s for s in strati_del_modulo(modulo) if s.get("gruppo") == gruppo]
    out = costruisci_fonti(fonti, reg, lavoro, dest, bbox, strati, costr)
    if pulisci:
        for s in reg:
            if out.get(s["id"], {}).get("elementi") is not None:
                shutil.rmtree(lavoro / s["id"], ignore_errors=True)
    return out


# Interfaccia chiamata da `python -m fv_vincoli scarica|costruisci` dell'agente E: `modulo.scarica(dest)` e
# `modulo.costruisci(dest)`, con `dest` = cartella degli archivi. I grezzi vanno sempre in LAVORO.
def scarica(dest: Path | None = None, *, bbox=None, lavoro: Path = LAVORO, strati=None) -> dict:
    """Scarica i grezzi del gruppo «ambiente» (dest non serve: c'è per l'interfaccia comune)."""
    return {"ambiente": comando_scarica("ambiente", bbox, lavoro, strati)}


def costruisci(dest: Path | None = None, *, bbox=None, lavoro: Path = LAVORO, strati=None, pulisci: bool = False) -> dict:
    """Costruisce gli archivi del gruppo «ambiente» in `dest` (predefinita CARTELLA)."""
    return {"ambiente": comando_costruisci("ambiente", bbox, lavoro, Path(dest or CARTELLA), strati, pulisci)}


GRUPPI = ("ambiente", "paesaggio", "beni_culturali")


def main(argv: list[str] | None = None) -> int:
    """`python -m fv_vincoli.strati_ambiente scarica|costruisci --gruppo …` (anche `python -m fv_vincoli …`)."""
    import argparse
    import sys
    p = argparse.ArgumentParser(prog="fv_vincoli", description="Vincoli per FV a terra (fase 18): ambiente, paesaggio, "
                                                               "beni culturali")
    sp = p.add_subparsers(dest="comando", required=True)
    for nome, aiuto in (("scarica", "scarica i grezzi dai servizi pubblici"),
                        ("costruisci", "costruisce gli archivi <id>.sqlite"),
                        ("verifica", "confronta i nomi degli strati con i GetCapabilities (SITAP, MASE)")):
        c = sp.add_parser(nome, help=aiuto)
        c.add_argument("--gruppo", choices=GRUPPI, required=True, action="append",
                       help="si può ripetere: --gruppo ambiente --gruppo paesaggio")
        c.add_argument("--bbox", type=float, nargs=4, metavar=("LON0", "LAT0", "LON1", "LAT1"), default=None,
                       help="solo un riquadro (prove); senza, tutta Italia")
        c.add_argument("--zona", choices=sorted(ZONE), default=None,
                       help="riquadro di prova già pronto (~20 km): " + ", ".join(f"{k} {v}" for k, v in ZONE.items()))
        c.add_argument("--strati", nargs="*", default=None, help="solo questi id del registro")
        c.add_argument("--lavoro", type=Path, default=LAVORO, help=f"grezzi (predefinita {LAVORO})")
        if nome == "costruisci":
            c.add_argument("--dest", type=Path, default=CARTELLA, help=f"archivi (predefinita {CARTELLA})")
            c.add_argument("--pulisci", action="store_true", help="cancella i grezzi degli strati costruiti")
        if nome == "verifica":
            c.add_argument("--non-scrivere", action="store_true", help=f"non aggiornare {CORREZIONI}")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    bbox = tuple(a.bbox) if a.bbox else (ZONE[a.zona] if a.zona else None)
    out = {}
    if a.comando == "verifica":
        from . import strati_paesaggio
        fonti = [f for g in a.gruppo for f in (FONTI if g == "ambiente" else strati_paesaggio.fonti_gruppo(g))
                 if not a.strati or f.strato in a.strati]
        r = verifica_nomi(fonti, a.lavoro, scrivi=not a.non_scrivere)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["errori"] and not r["servizi"] else 0
    for g in a.gruppo:
        if a.comando == "scarica":
            out[g] = comando_scarica(g, bbox, a.lavoro, a.strati)
        else:
            out[g] = comando_costruisci(g, bbox, a.lavoro, a.dest, a.strati, a.pulisci)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    errori = sum(len(v.get("errori", {})) for v in out.values() if isinstance(v, dict))
    sys.stdout.flush()
    return 1 if errori and a.comando == "scarica" and not any(v.get("fonti") for v in out.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
