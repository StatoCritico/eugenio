"""Infrastrutture da fonte ufficiale: DataBase di Sintesi Nazionale dell'IGM (fase 18, L7, agente «infrastrutture»,
18/12/2026).

Fonte: Istituto Geografico Militare, DBSN (DataBase di Sintesi Nazionale), aggiornamento del 27/06/2025, tutte le
province; «resa disponibile con Licenza Open Data Commons Open Database License (ODbL) ver. 1.0» (condizioni di servizio
lette il 18/12/2026 su https://igmi.esercito.difesa.it/servizi/database-di-sintesi-nazionale/). Scarico per provincia
(GDB, ~18,6 GB in tutto, 107 file) e WFS «dbsn-simplex» con gli stessi campi e codici (prove e riquadri piccoli; i filtri
per attributo del WFS non funzionano: risposta «FLTApplyFilterToLayer() failed» del 18/12/2026).

Strati (un archivio `<id>.sqlite` ciascuno, formato del § 2 del contratto), che **sostituiscono** gli omonimi di
OpenStreetMap del modulo `strati_infrastrutture` quando l'archivio c'è (campo `sostituisce` del registro senza
`regione`: `regioni.applica`), con gli stessi tipi, così le regole delle aree idonee restano quelle:

  igm_autostrade          TR_STR classifica funzionale 01 (autostrada, tipo A del Codice della strada): «autostrada»
                          (sigla A…), «raccordo» (RA…), «altra_autostrada», «svincolo» (tipo 04 rampa/svincolo);
                          SV_STR tipo 01 «area_autostradale» (solo se lungo un'autostrada)        sostituisce autostrade
  igm_strade_principali   TR_STR classifica 02 (extraurbana principale, tipo B: carreggiate separate con almeno due
                          corsie, cioè «superstrada» nel senso della L.R. Piemonte 15/2026), «svincolo»; classifica 03
                          «extraurbana_secondaria» (tipo C, per la fascia di 30 m)        sostituisce strade_principali
  igm_ferrovie            EL_FER «linea» (in esercizio), «linea_dismessa» (in disuso), «linea_in_costruzione»;
                          SV_FER «area_ferroviaria» (stazioni e impianti)                          sostituisce ferrovie
  igm_aeroporti           SV_AER tipo 01 «aeroporto» (uso civile, commerciale, turistico o con codice IATA),
                          «militare» (uso 05), «aviosuperficie» (tipo 02 o aeroporto privato), «idroscalo», «eliporto»
                                                                                                  sostituisce aeroporti

Fonte ufficiale (regola V4 invariata): l'IGM è l'organo cartografico dello Stato, quindi il registro dichiara
`fonte_ufficiale = true` e la licenza ODbL da sola non rende lo strato «non ufficiale» (`idonee.fonte_strato`). Però
il DBSN integra anche elementi presi da OpenStreetMap (metadato di istanza `meta_ist` 03, 21, 23): se un elemento di
origine OpenStreetMap sta entro le distanze delle regole, la fonte dell'esito lo dice e il criterio torna «da confermare».

Fasce del Codice della strada (D.P.R. 495/1992 art. 26 c. 2, fuori dai centri abitati): 60 m autostrade, 40 m
extraurbane principali, 30 m extraurbane secondarie. Decisione di Paolo del 18/12/2026: strato di vincolo
`igm_fasce_stradali` («condiziona» per decisione in tutta Italia, minimo di legge «condiziona»), senza archivio suo: legge
`igm_autostrade` e `igm_strade_principali` (campo `archivi` del registro) con la fascia per tipo (`fasce_per_tipo`,
`archivio.valuta_strato`). In Emilia-Romagna lo sostituisce `er_dbtr_strade` (esclude per decisione, DC). La classifica
viene dal DBSN, il perimetro del centro abitato no (delibera comunale, art. 4 del Codice): fasce misurate dall'asse.

Sull'host (venv della fase 18 con pyogrio/geopandas):
    python -m fv_vincoli scarica --modulo strati_infrastrutture_igm --dest /srv/energia/dati/fv_vincoli
    python -m fv_vincoli.strati_infrastrutture_igm scarica [--province RN,FC] --dest /srv/energia/dati/fv_vincoli
    python -m fv_vincoli.strati_infrastrutture_igm costruisci --zip /percorso/RN_dbsn_2025-07-28.zip … --dest DIR
    python -m fv_vincoli.strati_infrastrutture_igm wfs --bbox 12.50 44.00 12.65 44.08 --dest /tmp/prova
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import pickle
import re
import shutil
import sqlite3
import sys
import tomllib
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

import shapely

from . import strati_infrastrutture as OSM

log = logging.getLogger(__name__)

QUI = Path(__file__).resolve().parent
REGISTRO = QUI / "registro.toml"
MODULO = "strati_infrastrutture_igm"
URL_PAGINA = "https://igmi.esercito.difesa.it/servizi/database-di-sintesi-nazionale/"
URL_DOWNLOAD = "https://igmi.esercito.difesa.it/servizi/database-di-sintesi-nazionale/database-di-sintesi-nazionale-download/"
URL_WFS = "https://igmi.esercito.difesa.it/porta-magna/wfs/dbsn-simplex"
RE_ZIP = re.compile(r"https://igmi\.esercito\.difesa\.it/porta-magna/data/dbsn/([A-Z]{2})_dbsn_(\d{4}-\d{2}-\d{2})\.zip")
FONTE = "Istituto Geografico Militare – DataBase di Sintesi Nazionale (DBSN)"
LICENZA = "ODbL 1.0"
ATTRIBUZIONE = "© Istituto Geografico Militare – DBSN (ODbL 1.0), igmi.esercito.difesa.it"
DATI = OSM.DATI
TEMPORANEI = OSM.TEMPORANEI

STRATI = ("igm_autostrade", "igm_strade_principali", "igm_ferrovie", "igm_aeroporti")
NOMI = {"igm_autostrade": "Autostrade (IGM, DBSN)",
        "igm_strade_principali": "Strade extraurbane principali e secondarie (IGM, DBSN)",
        "igm_ferrovie": "Ferrovie e aree ferroviarie (IGM, DBSN)",
        "igm_aeroporti": "Aeroporti e aviosuperfici (IGM, DBSN)"}
# classi del DBSN lette (nome nel GDB e nel WFS «dbsn-simplex») e campi tenuti
CLASSI = {"tr_str": ("tr_str_cf", "tr_str_ty", "tr_str_sta", "tr_str_nom", "tr_str_ped", "tr_str_sed", "meta_ist"),
          "sv_str": ("sv_str_ty", "sv_str_nom", "meta_ist"),
          "el_fer": ("el_fer_sta", "el_fer_ty", "el_fer_nom", "el_fer_nbi", "meta_ist"),
          "sv_fer": ("sv_fer_fun", "sv_fer_nom", "meta_ist"),
          "sv_aer": ("sv_aer_ty", "sv_aer_uso", "sv_aer_nom", "sv_aer_iko", "sv_aer_iat", "meta_ist")}

# metadato di istanza (specifiche DBSN, dominio Meta_ist): origine della geometria
ORIGINE = {"01": "IGM", "0101": "EuroGeographics", "02": "ortofoto AGEA", "03": "OpenStreetMap",
           "04": "database regionale", "05": "pubblica amministrazione", "0501": "Corine", "0502": "ISPRA",
           "0503": "ISTAT", "0504": "Agenzia delle Entrate 2017", "06": "Comitato Glaciologico Italiano",
           "07": "open data dal web", "20": "IGM, ISTAT, Agenzia delle Entrate",
           "21": "OpenStreetMap, Agenzia delle Entrate", "22": "IGM, database regionali, ISTAT",
           "23": "ortofoto AGEA, OpenStreetMap"}
ORIGINE_OSM = {"03", "21", "23"}
CDS = {"01": "A", "02": "B", "03": "C", "04": "D", "05": "E", "06": "F"}
_RE_A = re.compile(r"^A\s?\d", re.I)
_RE_RA = re.compile(r"^RA\s?\d", re.I)
_AMMINISTRATIVA = (("RA", "raccordo autostradale"), ("A", "autostrada"), ("NSA", "nuova strada ANAS"), ("SS", "statale"),
                   ("SR", "regionale"), ("SP", "provinciale"), ("SC", "comunale"))


# ------------------------------------------------------------------------------------------------ classificazione
def _c(v) -> str:
    """Codice come stringa senza spazi («01»); None, NaN e «UNK» → ""."""
    if v is None:
        return ""
    s = str(v).strip()
    return "" if s.lower() in ("nan", "none", "unk", "(sconosciuto)") else s


def nome_dbsn(v) -> str:
    """«A14_Autostrada Adriatica» → «A14 Autostrada Adriatica»; «UNK» → ""."""
    s = _c(v)
    return re.sub(r"^([A-Z]{1,3}\s?\d+[a-z]*(?:\s?dir|\s?bis)?)_", r"\1 ", s)[:160]


def amministrativa(nome: str) -> str:
    """Classifica amministrativa dalla sigla del nome (A…, RA…, SS…, SR…, SP…), "" se non c'è."""
    for sigla, testo in _AMMINISTRATIVA:
        if re.match(rf"^{sigla}\s?\d", nome or ""):
            return testo
    return ""


def origine(p: dict) -> str:
    return ORIGINE.get(_c(p.get("meta_ist")), _c(p.get("meta_ist")) or "non indicata")


def da_osm(p: dict) -> bool:
    return _c(p.get("meta_ist")) in ORIGINE_OSM


def classifica(classe: str, p: dict) -> list[tuple[str, str]]:
    """(strato, tipo) di un oggetto del DBSN dalla classe («tr_str», «sv_aer»…) e dai codici degli attributi."""
    if classe == "tr_str":
        cf, ty, sta = _c(p.get("tr_str_cf")), _c(p.get("tr_str_ty")), _c(p.get("tr_str_sta"))
        if sta in ("02", "03") or ty == "02":          # in costruzione, in disuso, tratti pedonali
            return []
        nome = nome_dbsn(p.get("tr_str_nom"))
        if cf == "01":
            if ty == "04":
                return [("igm_autostrade", "svincolo")]
            return [("igm_autostrade", "autostrada" if _RE_A.match(nome) else "raccordo" if _RE_RA.match(nome)
                     else "altra_autostrada")]
        if cf == "02":
            return [("igm_strade_principali", "svincolo" if ty == "04" else "superstrada")]
        if cf == "03":
            return [("igm_strade_principali", "extraurbana_secondaria")]
        return []
    if classe == "sv_str":
        return [("igm_autostrade", "area_autostradale")] if _c(p.get("sv_str_ty")) == "01" else []
    if classe == "el_fer":
        sta = _c(p.get("el_fer_sta"))
        return [("igm_ferrovie", {"01": "linea", "03": "linea_dismessa", "02": "linea_in_costruzione"}.get(sta, "linea"))]
    if classe == "sv_fer":
        return [("igm_ferrovie", "area_ferroviaria")]
    if classe == "sv_aer":
        ty, uso, iat = _c(p.get("sv_aer_ty")), _c(p.get("sv_aer_uso")), _c(p.get("sv_aer_iat"))
        if ty == "01" or (not ty and iat):
            if uso == "05":
                return [("igm_aeroporti", "militare")]
            if uso == "06" and not iat:
                return [("igm_aeroporti", "aviosuperficie")]
            return [("igm_aeroporti", "aeroporto")]
        return [("igm_aeroporti", {"02": "aviosuperficie", "03": "idroscalo", "05": "eliporto"}.get(ty, "altro"))]
    return []


def attributi(classe: str, p: dict) -> dict:
    a = {"dbsn": str(p.get("globalid") or p.get("classid") or "").strip("{}"), "origine": origine(p)}
    if classe == "tr_str":
        nome = nome_dbsn(p.get("tr_str_nom"))
        a.update({"classifica_cds": CDS.get(_c(p.get("tr_str_cf")), ""), "classifica_amministrativa": amministrativa(nome),
                  "pedaggio": "sì" if _c(p.get("tr_str_ped")) == "01" else ""})
    elif classe == "el_fer":
        a.update({"binari": _c(p.get("el_fer_nbi")), "alta_velocita": _c(p.get("el_fer_ty")) == "01"})
    elif classe == "sv_aer":
        a.update({"icao": _c(p.get("sv_aer_iko")), "iata": _c(p.get("sv_aer_iat")),
                  "uso": {"01": "pubblico/civile", "02": "commerciale", "04": "turistico", "05": "militare",
                          "06": "privato"}.get(_c(p.get("sv_aer_uso")), "")})
    return {k: v for k, v in a.items() if v not in ("", None)}


def nome_oggetto(classe: str, p: dict) -> str:
    return nome_dbsn(p.get(f"{classe}_nom"))


# ------------------------------------------------------------------------------------------------ lettura
def _2d(g):
    return shapely.force_2d(g) if g is not None and shapely.has_z(g) else g


def oggetti_gdb(gdb: Path) -> Iterator[tuple[str, dict, object]]:
    """(classe, attributi, geometria 4326) dalle classi utili di un GDB provinciale del DBSN (solo sull'host: pyogrio)."""
    import pyogrio
    presenti = {x[0] for x in pyogrio.list_layers(str(gdb))}
    for classe, campi in CLASSI.items():
        if classe not in presenti:
            log.warning("%s: classe %s assente", gdb.name, classe)
            continue
        info = pyogrio.read_info(str(gdb), layer=classe)
        cols = [c for c in (*campi, "globalid", "classid") if c in list(info["fields"])]
        df = pyogrio.read_dataframe(str(gdb), layer=classe, columns=cols)
        if df.crs is not None and df.crs.to_epsg() not in (4326, 4258):
            df = df.to_crs(4326)
        for p, g in zip(df.drop(columns="geometry").to_dict("records"), df.geometry):
            if g is None or g.is_empty or not classifica(classe, p):
                continue
            yield classe, p, _2d(g)


def oggetti_geojson(classe: str, d: dict) -> Iterator[tuple[str, dict, object]]:
    """(classe, attributi, geometria) da una risposta GeoJSON del WFS «dbsn-simplex» (EPSG:4258 ≈ 4326, lon/lat)."""
    from shapely.geometry import shape
    for f in d.get("features") or []:
        if not f.get("geometry"):
            continue
        p = f.get("properties") or {}
        if not classifica(classe, p):
            continue
        yield classe, p, _2d(shape(f["geometry"]))


def scarica_wfs(bbox, classi: Iterable[str] = tuple(CLASSI), url: str = URL_WFS, blocco: int = 1000,
                massimo: int = 50_000) -> dict[str, dict]:
    """Risposte GeoJSON del WFS per un riquadro (ovest, sud, est, nord), a pagine di `blocco` (startIndex)."""
    import httpx
    o, s, e, n = bbox
    out = {}
    with httpx.Client(timeout=300, headers={"User-Agent": OSM.UA}) as c:
        for classe in classi:
            feats, start = [], 0
            while start < massimo:
                r = c.get(url, params={"service": "WFS", "version": "2.0.0", "request": "GetFeature",
                                       "typeNames": f"dbsn:{classe}", "bbox": f"{s},{o},{n},{e},urn:ogc:def:crs:EPSG::4258",
                                       "outputFormat": "application/vnd.geo+json", "count": blocco, "startIndex": start})
                r.raise_for_status()
                pag = r.json().get("features") or []
                feats += pag
                if len(pag) < blocco:
                    break
                start += blocco
            out[classe] = {"type": "FeatureCollection", "features": feats}
    return out


# ------------------------------------------------------------------------------------------------ archivi
SEMPLIFICA_GRADI = 0.00001     # ~1 m: le linee del DBSN (scala 1:5.000) dimezzano i vertici senza spostarsi


def _rileggi(f: Path) -> Iterator[tuple]:
    with open(f, "rb") as fh:
        while True:
            try:
                w, nome, tipo, a = pickle.load(fh)
            except EOFError:
                return
            yield shapely.from_wkb(w), nome, tipo, a


def costruisci_da_oggetti(oggetti: Iterable[tuple[str, dict, object]], dest: Path, edizione: str,
                          fonte: str = FONTE, url: str = URL_PAGINA, tmp: Path | None = None) -> dict:
    """Un archivio per strato (geometrie già in EPSG:4326), senza doppioni (globalid). Gli elementi passano da un file
    temporaneo per strato (memoria costante anche con tutta Italia, ~800.000 tratti stradali)."""
    from .archivio import scrivi_archivio
    cart = Path(tmp or TEMPORANEI) / f"igm_dbsn_{os.getpid()}"
    cart.mkdir(parents=True, exist_ok=True)
    file = {s: open(cart / f"{s}.pkl", "wb") for s in STRATI}
    conta = dict.fromkeys(STRATI, 0)
    da_osm = dict.fromkeys(STRATI, 0)
    visti: set[str] = set()
    try:
        for classe, p, g in oggetti:
            gid = str(p.get("globalid") or p.get("classid") or "")
            if gid and gid in visti:
                continue
            if gid:
                visti.add(gid)
            if g.geom_type in ("LineString", "MultiLineString"):
                g = shapely.simplify(g, SEMPLIFICA_GRADI)
            w = shapely.to_wkb(g)
            for sid, tipo in classifica(classe, p):
                a = attributi(classe, p)
                pickle.dump((w, nome_oggetto(classe, p), tipo, a), file[sid], protocol=pickle.HIGHEST_PROTOCOL)
                conta[sid] += 1
                da_osm[sid] += "OpenStreetMap" in (a.get("origine") or "")
        for fh in file.values():
            fh.close()
        esito = {}
        for sid in STRATI:
            els: Iterable = _rileggi(cart / f"{sid}.pkl")
            if sid == "igm_autostrade":            # le aree di servizio valgono solo lungo un'autostrada
                els = OSM.solo_aree_autostradali(list(els))
            info = {"id": sid, "nome": NOMI[sid], "fonte": fonte, "url": url, "licenza": LICENZA,
                    "attribuzione": ATTRIBUZIONE, "anno": edizione[:4], "edizione": edizione, "copertura": "nazionale",
                    "mostrabile": "true", "n_da_osm": da_osm[sid]}
            esito[sid] = scrivi_archivio(Path(dest) / f"{sid}.sqlite", info, els)
    finally:
        for fh in file.values():
            fh.close()
        shutil.rmtree(cart, ignore_errors=True)
    (Path(dest) / "LEGGIMI_ODbL_igm_dbsn.txt").write_text(
        "Archivi " + ", ".join(f"{s}.sqlite" for s in STRATI) + "\n"
        f"Banca dati derivata dal DBSN dell'Istituto Geografico Militare (edizione {edizione}, {url}).\n{ATTRIBUZIONE}\n"
        "Licenza: Open Database License 1.0 (https://opendatacommons.org/licenses/odbl/1-0/): chi la riusa deve citare la "
        "fonte e ridistribuire le versioni modificate con la stessa licenza.\n", encoding="utf-8")
    return esito


def costruisci_wfs(bbox, dest: Path, risposte: dict[str, dict] | None = None) -> dict:
    """Archivi di prova per un riquadro, dal WFS (o da risposte già salvate: {classe: GeoJSON})."""
    r = risposte if risposte is not None else scarica_wfs(bbox)
    ogg = (x for classe, d in r.items() for x in oggetti_geojson(classe, d))
    import tempfile
    with tempfile.TemporaryDirectory(prefix="igm_dbsn_") as tmp:
        return costruisci_da_oggetti(ogg, Path(dest), dt.date.today().isoformat(), f"{FONTE}, WFS", URL_WFS,
                                     tmp=Path(tmp))


def elenco_province(html: str | None = None) -> list[tuple[str, str, str]]:
    """[(sigla, data, url)] degli zip provinciali della pagina di download (la più recente per provincia)."""
    if html is None:
        import httpx
        html = httpx.get(URL_DOWNLOAD, timeout=120, follow_redirects=True, headers={"User-Agent": OSM.UA}).text
    ultimo: dict[str, tuple[str, str]] = {}
    for m in RE_ZIP.finditer(html):
        sigla, data = m.group(1), m.group(2)
        if sigla not in ultimo or data > ultimo[sigla][0]:
            ultimo[sigla] = (data, m.group(0))
    return sorted((s, d, u) for s, (d, u) in ultimo.items())


def _gdb_da_zip(z: Path, cartella: Path) -> Path:
    with zipfile.ZipFile(z) as zz:
        zz.extractall(cartella)
    gdb = next((p for p in cartella.rglob("*.gdb") if p.is_dir()), None)
    if gdb is None:
        raise RuntimeError(f"{z.name}: nessun .gdb nello zip")
    return gdb


def _oggetti_zip(zips: Iterable[Path], tmp: Path) -> Iterator[tuple[str, dict, object]]:
    for z in zips:
        cart = tmp / f"dbsn_{Path(z).stem}"
        shutil.rmtree(cart, ignore_errors=True)
        try:
            yield from oggetti_gdb(_gdb_da_zip(Path(z), cart))
        finally:
            shutil.rmtree(cart, ignore_errors=True)


def costruisci(dest: Path, zips: list | None = None, tmp: Path | None = None) -> dict:
    """Archivi da zip provinciali già scaricati (`zips` o FV_VINCOLI_DBSN_ZIP, percorsi separati da «:»)."""
    zips = [Path(x) for x in (zips or str(os.environ.get("FV_VINCOLI_DBSN_ZIP") or "").split(":")) if str(x)]
    if not zips or not all(x.is_file() for x in zips):
        return {"errore": "zip del DBSN non trovati: indica FV_VINCOLI_DBSN_ZIP o usa «scarica»"}
    tmp = Path(tmp or TEMPORANEI)
    tmp.mkdir(parents=True, exist_ok=True)
    date = sorted(m.group(1) for x in zips for m in [re.search(r"(\d{4}-\d{2}-\d{2})", x.name)] if m)
    ed = date[-1] if date else dt.date.fromtimestamp(max(x.stat().st_mtime for x in zips)).isoformat()
    return costruisci_da_oggetti(_oggetti_zip(zips, tmp), Path(dest), ed, tmp=tmp)


def scarica(dest: Path, province: Iterable[str] | None = None, tmp: Path | None = None) -> dict:
    """Scarica gli zip provinciali uno alla volta (~18,6 GB in tutto), legge le classi utili e cancella ogni zip subito
    dopo; alla fine scrive i quattro archivi. `province`: sigle (es. ["RN", "FC"]) per una prova; anche
    FV_VINCOLI_DBSN_PROVINCE=RN,FC."""
    tmp = Path(tmp or TEMPORANEI)
    tmp.mkdir(parents=True, exist_ok=True)
    scelte = {x.strip().upper() for x in (province or str(os.environ.get("FV_VINCOLI_DBSN_PROVINCE") or "").split(","))
              if x and x.strip()}
    elenco = [x for x in elenco_province() if not scelte or x[0] in scelte]
    if not elenco:
        return {"errore": "nessuno zip provinciale trovato nella pagina di download dell'IGM"}

    def _flusso() -> Iterator[tuple[str, dict, object]]:
        for sigla, _data, url in elenco:
            z = tmp / Path(url).name
            log.info("DBSN %s: %s", sigla, url)
            try:
                OSM._scarica_file(url, z)
                yield from _oggetti_zip([z], tmp)
            finally:
                z.unlink(missing_ok=True)
    return costruisci_da_oggetti(_flusso(), Path(dest), max(d for _s, d, _u in elenco), tmp=tmp)


# ------------------------------------------------------------------------------------------------ valutazione
def miei_strati(percorso: Path | None = None) -> list[dict]:
    p = Path(percorso or REGISTRO)
    d = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return [s for s in d.get("strato", []) if s.get("modulo") == MODULO]


def combinazioni_strato(s: dict, comb: dict | None = None) -> set:
    """Coppie (distanza, tipi) delle regole per lo strato E per gli strati OSM che sostituisce: le regole esistenti
    (`strato = "autostrade"`…) leggono le `fasce` dell'esito IGM che prende il loro posto."""
    comb = comb if comb is not None else OSM.combinazioni()
    out = set(comb.get(s["id"], set()))
    for x in s.get("sostituisce") or []:
        out |= comb.get(x, set())
    return out


def _vuoto(s: dict, nota: str) -> dict:
    return {"strato": s["id"], "nome": s.get("nome", s["id"]), "gruppo": s.get("gruppo"), "effetto": s.get("effetto"),
            "esito": "non_disponibile", "area_m2": 0.0, "quota": 0.0, "distanza_m": None, "elementi": [],
            "norma": s.get("norma", ""), "fonte": s.get("fonte", ""), "licenza": s.get("licenza", ""), "anno": "",
            "nota": nota}


def valuta(terreno, ctx: dict, strati: list[dict] | None = None) -> list[dict]:
    """Esiti (§ 4) con `fasce` come il modulo di OpenStreetMap. Se tra gli elementi entro la distanza più lunga delle
    regole ce n'è uno che il DBSN ha preso da OpenStreetMap, la fonte dell'esito lo dice (criterio «da confermare»)."""
    from .archivio import cerca, valuta_strato
    dati = Path(ctx.get("dati") or DATI)
    comb = OSM.combinazioni()
    out = []
    for s in (strati if strati is not None else miei_strati()):
        if s.get("archivi"):        # 18/12/2026: igm_fasce_stradali legge gli archivi delle strade (fasce per tipo)
            e = valuta_strato(s, terreno, {**ctx, "dati": dati})
            e["effetto_prudente"] = s.get("effetto_prudente") or s.get("effetto")
            e["mostrabile"] = bool(s.get("mostrabile", True))
            if e.get("esito") in ("interferenza", "fascia", "vicino") and s.get("valore_legale"):
                e["nota"] = ((e.get("nota") or "").rstrip(" .") + ". " + s["valore_legale"]).lstrip(". ")
            out.append(e)
            continue
        p = dati / f"{s['id']}.sqlite"
        if not p.exists():
            out.append(_vuoto(s, "archivio non ancora preparato sul server"))
            continue
        cs = combinazioni_strato(s, comb)
        raggio = max([float(s.get("vicino_m") or 0)] + [m for m, _t in cs]) + 10
        try:
            db = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
            info = dict(db.execute("SELECT chiave, valore FROM info").fetchall())
            db.close()
            elementi = cerca(p, OSM._bbox_allargato(terreno, raggio))
        except (sqlite3.Error, ValueError) as ex:
            out.append(_vuoto(s, f"archivio non leggibile ({ex.__class__.__name__})"))
            continue
        e = OSM._esito_base(s, terreno, ctx, elementi, info)
        e["fasce"] = OSM.fasce(terreno, elementi, cs)
        e["mostrabile"] = bool(s.get("mostrabile", True))
        portata = max([m for m, _t in cs] or [0.0])
        t_m = OSM._in_metri(terreno)
        osm = sorted({n or t for g, n, t, a in elementi if "OpenStreetMap" in (a.get("origine") or "")
                      and float(t_m.distance(OSM._in_metri(g))) <= portata + 0.01})
        if osm:
            e["fonte"] = f"{s.get('fonte', FONTE)}; elementi integrati da OpenStreetMap"
            e["nota"] = ("Alcuni elementi vicini il DBSN li ha presi da OpenStreetMap (" + ", ".join(osm[:3])
                         + "): per questi la fonte non è ufficiale.")
        out.append(e)
    return out


# ------------------------------------------------------------------------------------------------ riga di comando
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fv_vincoli.strati_infrastrutture_igm", description=__doc__.split("\n")[0])
    s = p.add_subparsers(dest="comando", required=True)
    a = s.add_parser("scarica", help="zip provinciali dell'IGM → archivi (uno zip alla volta, poi cancellato)")
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--province", default="", help="sigle separate da virgole, per una prova (es. RN,FC)")
    b = s.add_parser("costruisci", help="da zip provinciali già scaricati")
    b.add_argument("--zip", type=Path, nargs="+", required=True)
    b.add_argument("--dest", type=Path, default=DATI)
    c = s.add_parser("wfs", help="riquadro di prova dal WFS dbsn-simplex")
    c.add_argument("--bbox", type=float, nargs=4, required=True, metavar=("OVEST", "SUD", "EST", "NORD"))
    c.add_argument("--dest", type=Path, required=True)
    x = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if x.comando == "scarica":
        r = scarica(x.dest, [v for v in x.province.split(",") if v])
    elif x.comando == "costruisci":
        r = costruisci(x.dest, x.zip)
    else:
        r = costruisci_wfs(tuple(x.bbox), x.dest)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
