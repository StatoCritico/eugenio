"""Strati regionali dell'Emilia-Romagna (tappa 3a della fase 18, 01/12/2026).

Fonti trovate il 30/11/2026 (`ricerche/ER_1_*.md`, `ER_2_*.md`, `ER_3_*.md`), tutte **CC BY 4.0** (o «cc-by» del catalogo
regionale): gli strati hanno `copertura = "Emilia-Romagna"` e, dove c'è un dato nazionale dello stesso tema,
`sostituisce = ["<id nazionale>"]`. Dentro la regione vale il regionale, fuori il nazionale: lo decide
`regioni.applica` (convenzione della tappa 3, `regioni/__init__.py`). Gli strati sono nel registro sotto il commento
«tappa 3a: Emilia-Romagna» (id con il prefisso `er_`).

| gruppo        | strati                                                                                   | fonte                    |
|---------------|------------------------------------------------------------------------------------------|--------------------------|
| paesaggio     | er_paesaggio_136, _142_acque, _montagne, _parchi, _boschi, _usi_civici, _umide, _archeo   | PTPR adeguato (DGR 1018/2026), catalogo RER e WFS Patrimonio culturale |
| paesaggio     | er_tutele_ptpr (mosaico PTPR/PTCP), er_alberi_monumentali, er_geositi                     | catalogo RER             |
| beni culturali| er_beni_archeologici (tutela diretta e indiretta)                                        | WFS Patrimonio culturale |
| rischi        | er_alluvioni_p1..p3 (PGRA vigente), er_alluvioni_pgra3_p1..p3 (III ciclo, in salvaguardia), er_rischio_alluvioni (R1–R4), er_frane_p1..p4 (variante PAI 2025), er_ps267_z1 e _z2 (PS267 per zona), er_fasce_pai_a..c | Autorità di bacino del Po (GeoNode) |
| rischi        | er_frane_inventario (1:10.000), er_frane_2023, er_incendi (2003–2025), er_microzonazione (WebMS), er_siti_contaminati, er_rir | Regione, DPC/CNR-IGAG, ARPAE |
| suolo, idonee, cumulo | er_uso_suolo_agricolo, er_uso_suolo_bosco, er_cave, er_discariche, er_impianti_fv (uso del suolo 2023), er_capacita_uso, er_colture (iCOLT) | Regione, ARPAE |
| idonee, rete, rischi | er_dbtr_strade, _ferrovie, _cimiteri, _aeroporti, _elettrodotti, _idrografia (DBTR via WMS, **dal vivo**: `er_dbtr.py`) | DBTR regionale |

Archivi ausiliari (non nel registro): `er_comuni.sqlite` (330 Comuni con la presenza di usi civici: serve anche a dire se
un terreno è in Emilia-Romagna quando la regione non è nel contesto), `er_uom.sqlite` (Unità di gestione del distretto del
Po: copertura della variante PAI 2025), `er_ms_comuni.sqlite` (stato degli studi di microzonazione per Comune).

Riuso della fase 17: gli zip del PTPR che `fase17-cer-fv/cer_fv/vincoli.py` scarica già in `DATI/vincoli/` (stessi
pacchetti del catalogo) si leggono da lì se ci sono, senza riscaricarli e senza toccare la fase 17; gli indirizzi dei
pacchetti si chiedono al catalogo con `cer_fv.vincoli.url_zip` (o con la copia qui sotto se la fase 17 non c'è).

Uso (sull'host, venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.emilia_romagna [--dest DIR]
    python -m fv_vincoli.regioni.emilia_romagna scarica [--solo er_incendi …] [--bbox O S E N] [--tieni] [--dest DIR] [--tmp DIR]
    python -m fv_vincoli.regioni.emilia_romagna costruisci [--solo …] [--bbox …]      (dai file già nella cartella temporanea)
    python -m fv_vincoli.regioni.emilia_romagna ripartisci-ps267 [--dest DIR]   (dal vecchio er_ps267.sqlite, senza rete)

`valuta(terreno, ctx)` (api: solo sqlite3, shapely, pyproj; httpx per il DBTR dal vivo) usa `archivio.valuta_strato` e
aggiunge le regole proprie: usi civici in tre casi, copertura della variante PAI, anni e scadenze degli incendi, Comuni
senza microzonazione, classi della capacità d'uso, fasce dei siti contaminati e delle cave, valore legale del dato.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import logging
import math
import os
import re
import shutil
import sys
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

import shapely
from shapely.geometry import Point, box

from .. import DATI, QUI, TEMPORANEI, registro
from ..archivio import NOTA_MANCA, area_m2, bbox_allargato, cerca, esito_vuoto, leggi_info, scrivi_archivio, valuta_strato

log = logging.getLogger(__name__)
MODULO = "regioni.emilia_romagna"
REGIONE = "Emilia-Romagna"
BBOX_ER = (9.19, 43.72, 12.76, 45.14)                     # lon/lat, con un piccolo margine
PROVINCE_ER = ("033", "034", "035", "036", "037", "038", "039", "040", "099")
PROVINCE_PO = ("033", "034", "035", "036")                # Piacenza, Parma, Reggio Emilia, Modena (UoM Po, in gran parte)
UOM_VARIANTE = {"ITI021": "Reno", "ITR081": "Fiumi Romagnoli", "ITI01319": "Marecchia-Conca"}
UOM_NOMI = {**UOM_VARIANTE, "ITN008": "Po", "ITI026": "Fissero-Tartaro-Canalbianco"}
ANNI_INCENDI = 15
ANNO_INCENDI_REGIONALI = 2025                             # ultimo anno pubblicato (file annuale del 13/04/2026)

CATALOGO = "https://datacatalog.regione.emilia-romagna.it/catalogCTA/api/3/action/"
MAPPEGIS = "https://mappegis.regione.emilia-romagna.it/moka/ckan"
ADBPO_WFS = "https://webgis.adbpo.it/geoserver/ows"
WEBMS_WFS = "http://150.146.31.58/geoserver/ms_cle/ows"   # solo http (CNR-IGAG per il DPC)
PC_WFS = "https://www.patrimonioculturale-er.it/wfs"
USO_SUOLO_WFS = "https://servizigis.regione.emilia-romagna.it/wfs/uso_del_suolo"
USO_SUOLO_STRATO = "portale_uso_del_suolo:_023_uso_suolo_ed2025"
ARPAE_REST = "https://servizi-gis.arpae.it/server/rest/services/Geoportal"
URL_USI_CIVICI_COMUNI = f"{MAPPEGIS}/ADEGUAMENTO_PTPR/USICIVICI/pres_usi_civici_comuni.zip"
URL_INCENDI = f"{MAPPEGIS}/foreste/AreePercorseDalFuoco.zip"
URL_INCENDI_ANNO = ("https://ambiente.regione.emilia-romagna.it/it/parchi-natura2000/foreste/gli-incendi-boschivi/"
                    "il-catasto-regionale-delle-aree-percorse-dal-fuoco/shape-incendi/incendi_rer{anno}_dati_ccfor.zip/@@download/file")
URL_FRANE_INVENTARIO = f"{MAPPEGIS}/fenomeni_franosi/Inventario_fenomeni_franosi_Depositi_di_versante.zip"
URL_FRANE_2023 = f"{MAPPEGIS}/fenomeni_franosi/Frane_maggio_2023_agg_nov25.zip"
URL_GEOSITI = f"{MAPPEGIS}/patrimonio_geologico/Geositi_catasto_aree.zip"
URL_CAPACITA = f"{MAPPEGIS}/suolo/Capacita_uso_suoli.zip"
URL_COLTURE = "https://servizi-gis.arpae.it/geovistasl/documenti/dwn/SUOLO/COLT{anno}_E32.zip"
URL_SITI = ("https://rernitdatahub.blob.core.windows.net/open-datahub/DS-681/"
            "Elenco%20dei%20siti%20contaminati%20della%20Regione%20Emilia-Romagna.csv")
URL_DISCARICHE = "https://servizi-gis.arpae.it/geovistasl/documenti/dwn/RIFIUTI/Discariche_{aa}_E32.zip"

# pacchetti del catalogo del PTPR adeguato (gli stessi di fase17-cer-fv/cer_fv/vincoli.py, codice = nome dello zip là)
PTPR = {
    "art136": ("copertura-vettoriale-dei-vincoli-articolo-136-del-dlgs-42-2004-1496228620081-664", ("AS_P_IMM_PL", "AS_P_IMM_PT")),
    "costa": ("aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620144-6772", ("AS_COS_PL",)),
    "laghi": ("aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620141-6746", ("AS_TCL_PL",)),
    "fiumi": ("aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620137-6746", ("AS_P_FRF_pl", "AS_P_CAC_pl")),
    "boschi": ("aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620142-6746", ("AS_FBO_PL",)),
    "archeologia": ("aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620145-6772", ("AS_ZIA_PL",)),
    "usi_civici": ("aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620148-6772", ("AS_P_USC_PL", "AS_USC_PT")),
}
# strati del WFS del Patrimonio culturale (GML 2, EPSG:4326; fase 17: beni_archeologici.gml, zone_umide.gml)
PC_STRATI = {"beni_archeologici": "ba_v_vincoli_pl", "zone_umide": "rer_bp_zoneumide_pl", "montagna": "rer_bp_montagna_pl",
             "circhi": "rer_bp_circhiglaciali_pl", "parchi": "rer_parchi_riserve_pl", "alberi": "am_v_alberi_pt"}
# mosaico PTPR/PTCP: articoli di er_tutele_ptpr (art. 28 e i «sistemi» degli artt. 9–12 a parte: coprono quasi tutta la pianura o
# la collina e non dicono niente di specifico per un impianto)
PTPR_ARTICOLI = ("13", "15", "17", "18", "19", "20", "21a", "21b1", "21b2", "21c", "21d", "22", "23", "25")
# decisione di Paolo, 02/12/2026 (D15): sistemi (artt. 9–12) e corpi idrici (art. 28) «segnala» con l'invito a controllare
# PTCP/PUG (strato er_tutele_ptpr_sistemi); abitati da consolidare (art. 29) condiziona / esclude (er_tutele_ptpr_29)
PTPR_SISTEMI = ("9", "10", "11", "12", "28")
PTPR_ART29 = ("29",)
NOTA_SISTEMI_PTPR = ("Sistemi o corpi idrici del PTPR (artt. 9–12, 28): nessun divieto specifico per il FV nel PTPR; "
                     "controllare le norme del PTCP/PTAV e del PUG del Comune (decisione di Paolo, 02/12/2026, D15).")
# mosaico PTPR/PTCP (er_tutele_ptpr): legge, minimo «condiziona», perimetro indicativo (decisione di Paolo, 02/12/2026, DG)
NOTA_MOSAICO_PTPR = ("Perimetro del mosaico PTPR/PTCP indicativo (cartografia ricognitiva): da verificare sulle tavole del "
                     "PTCP (o PTAV) e del PUG del Comune.")
# uso del suolo 2023 (CLC a 4 livelli: COD_1 2 = agricolo; COD_2 31-32 = boschi e arbusteti)
SIGLE_CAVE = ("Qa", "Qi", "Qq")
SIGLE_DISCARICHE = ("Qu",)
SIGLE_FV = ("Ro",)
NOMI_AGRICOLI = {21: "seminativi", 22: "colture permanenti", 23: "prati stabili", 24: "zone agricole eterogenee"}
NOMI_BOSCO = {31: "boschi", 32: "arbusteti e vegetazione in evoluzione"}
CAPACITA_ALTA = ("I", "II")

# Siti contaminati (decisione di Paolo, 02/12/2026, D14): contano solo i procedimenti aperti (potenzialmente contaminato,
# contaminato, attivata la bonifica, da monitorare, monitoraggio della bonifica); fuori i chiusi (non contaminato,
# certificato, bonificato). Uno stato non riconosciuto conta (prudenza) e la nota lo dice.
SITI_CHIUSI = re.compile(r"non\s+contaminat|certificat|bonificat[oa]", re.I)


def sito_aperto(nome, tipo, attributi=None) -> bool:
    """Vero se il procedimento del sito è aperto (D14): lo stato è in `attributi["stato"]` o nel `tipo` dell'archivio."""
    stato = str((attributi or {}).get("stato") or tipo or "")
    return not SITI_CHIUSI.search(stato)


NOTA_PTPR = ("Ricognizione dei beni paesaggistici assunta con DGR 1018/2026 (adeguamento del PTPR con il MiC): efficacia "
             "giuridica solo dopo l'adozione; il vincolo per legge (art. 142) esiste comunque. Le zone escluse dall'art. "
             "142 c. 2 sono di competenza comunale e non sono nella carta.")
NOTA_SALVAGUARDIA = ("Mappe adottate, non approvate, con misure temporanee di salvaguardia: si mostrano accanto al vigente.")
NOTA_FUORI_UOM = ("fuori dalle Unità di gestione della variante PAI 2025 (Reno, Fiumi Romagnoli, Marecchia-Conca): nel "
                  "bacino del Po il dissesto vigente è quello dei PTCP; vale la mosaicatura nazionale")


# ---------------------------------------------------------------------------------------------- registro e utilità
def miei_strati(strati: list[dict] | None = None) -> list[dict]:
    return [s for s in (strati if strati is not None else registro()) if s.get("modulo") == MODULO]


def _strato(sid: str) -> dict:
    for s in miei_strati():
        if s["id"] == sid:
            return s
    raise KeyError(sid)


def _info(s: dict, **extra) -> dict:
    """Tabella info di un archivio (§ 2) con i campi del registro e quelli della tappa 3a."""
    return {"id": s["id"], "nome": s["nome"], "fonte": s["fonte"], "url": s.get("url", ""), "licenza": s["licenza"],
            "attribuzione": s.get("attribuzione", ""), "copertura": REGIONE, "regioni": json.dumps([REGIONE]),
            "mostrabile": "true" if s.get("mostrabile") else "false", "valore_legale": s.get("valore_legale", ""), "regione": REGIONE,
            **{k: v for k, v in extra.items() if v is not None}}


def _norm(t) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in t if ch.isalpha())


def _txt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and math.isnan(v):
        return ""
    return str(v).strip()


def dentro_bbox(g, bbox) -> bool:
    return bbox is None or g.intersects(box(*bbox))


# ---------------------------------------------------------------------------------------------- rete (solo host)
def _client(timeout: float = 300):
    from ..scaricatori import client
    return client(timeout)


def _scarica(url: str, dest: Path, c=None) -> Path:
    from ..scaricatori import scarica_file
    scarica_file(url, dest, c)
    return dest


def url_pacchetto(pacchetto: str, c=None) -> str:
    """Indirizzo dello zip dello shapefile di un pacchetto del catalogo regionale (come `cer_fv.vincoli.url_zip`)."""
    f17 = _fase17()
    if f17 is not None and hasattr(f17, "url_zip"):
        try:
            return f17.url_zip(pacchetto)
        except Exception:   # noqa: BLE001 - si riprova con httpx
            log.info("url_zip della fase 17 non riuscita per %s: riprovo", pacchetto)
    c = c or _client(120)
    r = c.get(CATALOGO + "package_show", params={"id": pacchetto})
    r.raise_for_status()
    rr = [x for x in r.json()["result"]["resources"] if (x.get("format") or "").upper() in ("SHP", "ZIP")]
    rr.sort(key=lambda x: "datacatalog" not in (x.get("url") or ""))
    if not rr:
        raise IOError(f"{pacchetto}: nessuno shapefile nel catalogo")
    return rr[0]["url"]


def _fase17():
    """Il modulo `cer_fv.vincoli` della fase 17 se il repository lo ha accanto (solo per riusarne indirizzi e file)."""
    try:
        from cer_fv import vincoli as V   # type: ignore
        return V
    except ImportError:
        pass
    radice = QUI.parents[1] / "fase17-cer-fv"
    if (radice / "cer_fv" / "vincoli.py").exists():
        sys.path.insert(0, str(radice))
        try:
            from cer_fv import vincoli as V   # type: ignore
            return V
        except Exception:   # noqa: BLE001
            return None
        finally:
            if sys.path and sys.path[0] == str(radice):
                sys.path.pop(0)
    return None


def cartella_fase17() -> Path:
    """`DATI/vincoli` della fase 17 (zip del PTPR e GML del Patrimonio culturale già scaricati)."""
    return Path(os.environ.get("DATI", "/srv/energia/dati")) / "vincoli"


def zip_ptpr(codice: str, tmp: Path, c=None) -> Path:
    """Zip del PTPR: quello della fase 17 se c'è (`DATI/vincoli/<codice>.zip`), altrimenti scaricato in tmp."""
    f = cartella_fase17() / f"{codice}.zip"
    if f.exists() and f.stat().st_size > 0:
        return f
    d = Path(tmp) / f"ptpr_{codice}.zip"
    if d.exists() and d.stat().st_size > 0:
        return d
    return _scarica(url_pacchetto(PTPR[codice][0], c), d, c)


def gml_pc(nome: str, tmp: Path, c=None, bbox=None) -> Path:
    """GML di uno strato del WFS del Patrimonio culturale (quello della fase 17 se c'è)."""
    f = cartella_fase17() / f"{nome}.gml"
    if bbox is None and f.exists() and f.stat().st_size > 0:
        return f
    d = Path(tmp) / f"pc_{nome}.gml"
    if d.exists() and d.stat().st_size > 0:
        return d
    url = f"{PC_WFS}?SERVICE=WFS&VERSION=1.0.0&REQUEST=GetFeature&TYPENAME={PC_STRATI[nome]}"
    if bbox:
        url += "&BBOX=" + ",".join(f"{v:.5f}" for v in bbox)
    return _scarica(url, d, c)


# ---------------------------------------------------------------------------------------------- lettura dei file
def leggi(percorso, layer=None, where: str | None = None, bbox=None) -> Iterator[tuple]:
    """(geometria EPSG:4326, attributi) di un vettoriale (anche `/vsizip/…`), con `scaricatori.leggi_vettoriale` (pyogrio).
    `bbox` in lon/lat: si filtra dopo la lettura (i file regionali sono in UTM)."""
    from ..scaricatori import leggi_vettoriale
    for g, a in leggi_vettoriale(str(percorso), layer=layer, where=where, semplifica_m=0.5):
        if dentro_bbox(g, bbox):
            yield g, a


def shp_in_zip(zipf: Path, nome: str) -> str | None:
    """Percorso `/vsizip/` dello shapefile `nome` (senza estensione, maiuscole o minuscole) dentro lo zip."""
    import zipfile
    with zipfile.ZipFile(zipf) as z:
        for n in z.namelist():
            p = Path(n)
            if ".." in p.parts or p.is_absolute():
                raise ValueError(f"percorso non ammesso nello zip: {n}")
            if p.suffix.lower() == ".shp" and p.stem.upper() == nome.upper():
                return f"/vsizip/{zipf}/{n}"
    return None


def tutti_shp(zipf: Path) -> list[str]:
    import zipfile
    with zipfile.ZipFile(zipf) as z:
        out = []
        for n in z.namelist():
            p = Path(n)
            if ".." in p.parts or p.is_absolute():
                raise ValueError(f"percorso non ammesso nello zip: {n}")
            if p.suffix.lower() == ".shp":
                out.append(f"/vsizip/{zipf}/{n}")
        return out


def geojson_geoserver(url: str, typename: str, c=None, bbox=None, cql: str | None = None, pagina: int = 5000,
                      pausa: float = 0.2) -> Iterator[dict]:
    """Feature GeoJSON (EPSG:4326, lon/lat) di uno strato GeoServer, a pagine (WFS 2.0, count/startIndex)."""
    c = c or _client(600)
    inizio = 0
    while True:
        p = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": typename,
             "outputFormat": "application/json", "srsName": "EPSG:4326", "count": pagina, "startIndex": inizio}
        if cql:                       # GeoServer non accetta insieme CQL_FILTER e bbox: il riquadro si filtra dopo
            p["CQL_FILTER"] = cql
        elif bbox:
            p["bbox"] = ",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4326"
        for k in range(4):
            try:
                r = c.get(url, params=p)
                if r.status_code == 400 and "natural order" in r.text and inizio == 0:
                    # strato senza chiave primaria (es. fasce PAI Po): niente pagine, una richiesta sola
                    p.pop("count"), p.pop("startIndex")
                    r = c.get(url, params=p)
                    r.raise_for_status()
                    yield from r.json().get("features") or []
                    return
                r.raise_for_status()
                d = r.json()
                break
            except Exception as e:   # noqa: BLE001
                if k == 3:
                    raise
                log.warning("%s %s: %s, riprovo", typename, inizio, e)
                time.sleep(5 * (k + 1))
        f = d.get("features") or []
        yield from f
        if len(f) < pagina:
            return
        inizio += pagina
        time.sleep(pausa)


def capabilities_adbpo(c=None) -> list[str]:
    """Nomi degli strati del GeoServer dell'AdBPo (senza il prefisso `geonode:`)."""
    c = c or _client(300)
    r = c.get(ADBPO_WFS, params={"service": "WFS", "request": "GetCapabilities", "version": "2.0.0"})
    r.raise_for_status()
    return sorted({m.split(":", 1)[-1] for m in re.findall(r"<(?:wfs:)?Name>([^<]+)</(?:wfs:)?Name>", r.text)})


def strati_pgra(nomi: list[str], classe: str, ciclo: str) -> list[str]:
    """Strati del PGRA per classe: `vigente` → <uom>_p{1,2,3}_<ambito>_vigente; `pda2025` → <uom>_{l,m,h}_<ambito>_pda2025.
    Solo le Unità di gestione che toccano l'Emilia-Romagna."""
    uom = "(itn008|iti021|itr081|iti01319|iti026)"
    lettera = {"p3": "h", "p2": "m", "p1": "l"}[classe]
    rx = (re.compile(rf"^{uom}_p{classe[-1]}_[a-z]+_vigente$") if ciclo == "vigente"
          else re.compile(rf"^{uom}_{lettera}_[a-z]+_pda2025$"))
    return [n for n in nomi if rx.match(n)]


def righe_geojson(features: Iterable[dict], punti: bool = False) -> Iterator[tuple]:
    """(geometria shapely riparata, proprietà) dalle feature GeoJSON; `punti` tiene anche punti e linee."""
    from shapely.geometry import shape
    from ..scaricatori import solo_poligoni
    for f in features:
        if not f.get("geometry"):
            continue
        try:
            g = shapely.force_2d(shape(f["geometry"]))
        except Exception:   # noqa: BLE001
            continue
        if not g.is_valid:
            g = shapely.make_valid(g)
        if not punti:
            g = solo_poligoni(g)
        if g is not None and not g.is_empty:
            yield g, dict(f.get("properties") or {})


# ---------------------------------------------------------------------------------------------- costruttori
# Ogni costruttore: (tmp, c, bbox) -> iterabile di (geometria EPSG:4326, nome, tipo, attributi). `bbox` (lon/lat) limita
# la costruzione a un riquadro (prove); None = tutta la regione.
def _da_ptpr(codici_shp: list[tuple[str, str]], nome: str, tipo, tmp, c, bbox) -> Iterator[tuple]:
    for codice, shp in codici_shp:
        z = zip_ptpr(codice, tmp, c)
        p = shp_in_zip(z, shp)
        if p is None:
            log.warning("%s: nello zip manca %s.shp (la Regione ha cambiato i nomi?)", z.name, shp)
            continue
        for g, a in leggi(p, bbox=bbox):
            if _txt(a.get("escluso")).upper() == "E":           # tratti di fiume esclusi dal vincolo
                continue
            titolo = next((_txt(a.get(k)) for k in ("TITOLO", "denom", "NOME_USU", "NOME", "nome", "DENOM") if _txt(a.get(k))), "")
            yield g, (f"{nome}: {titolo}" if titolo else nome)[:200], tipo(shp, a) if callable(tipo) else tipo, \
                {k: a.get(k) for k in ("ID_IMM", "LETT", "LINK", "id_cac", "denom", "TIPO_ACC", "TIPO_ACC_D", "COD_ARC",
                                       "DOC_PERIM", "ID_USC", "NOME_USC") if a.get(k) not in (None, "")}


def _da_pc(nomi: list[str], nome: str, tipo, tmp, c, bbox, punti: bool = False) -> Iterator[tuple]:
    for n in nomi:
        f = gml_pc(n, tmp, c)
        for g, a in leggi(f, bbox=bbox):
            if not punti and g.geom_type not in ("Polygon", "MultiPolygon"):
                continue
            titolo = next((_txt(a.get(k)) for k in ("denominazione", "nome", "denom", "titolo", "specie", "nome_area",
                                                    "NOME", "DENOMINAZIONE") if _txt(a.get(k))), "")
            yield g, (f"{nome}: {titolo}" if titolo else nome)[:200], tipo(a) if callable(tipo) else tipo, \
                {k: v for k, v in a.items() if k.lower() in ("tutela", "vincolo", "comune", "specie", "link", "codice",
                                                            "provincia", "tipo", "lett") and v not in (None, "")}


def c_paesaggio_136(tmp, c, bbox):
    return _da_ptpr([("art136", "AS_P_IMM_PL"), ("art136", "AS_P_IMM_PT")], "Art. 136",
                    lambda shp, a: f"art. 136 lett. {_txt(a.get('LETT'))}" if _txt(a.get("LETT")) else "art. 136", tmp, c, bbox)


def c_paesaggio_142_acque(tmp, c, bbox):
    tipi = {"AS_COS_PL": "art. 142 c. 1 a – costa (300 m)", "AS_TCL_PL": "art. 142 c. 1 b – laghi (300 m)",
            "AS_P_FRF_pl": "art. 142 c. 1 c – fiumi, fascia di 150 m", "AS_P_CAC_pl": "art. 142 c. 1 c – corso d'acqua"}
    nomi = {"AS_COS_PL": "Territori costieri", "AS_TCL_PL": "Territori contermini ai laghi",
            "AS_P_FRF_pl": "Fascia di 150 m dei corsi d'acqua", "AS_P_CAC_pl": "Corso d'acqua pubblico"}
    for codice, shp in (("costa", "AS_COS_PL"), ("laghi", "AS_TCL_PL"), ("fiumi", "AS_P_FRF_pl"), ("fiumi", "AS_P_CAC_pl")):
        yield from _da_ptpr([(codice, shp)], nomi[shp], tipi[shp], tmp, c, bbox)


def c_paesaggio_142_boschi(tmp, c, bbox):
    return _da_ptpr([("boschi", "AS_FBO_PL")], "Bosco", "art. 142 c. 1 g – boschi", tmp, c, bbox)


def c_paesaggio_142_archeo(tmp, c, bbox):
    return _da_ptpr([("archeologia", "AS_ZIA_PL")], "Zona di interesse archeologico", "art. 142 c. 1 m", tmp, c, bbox)


def c_paesaggio_142_usi_civici(tmp, c, bbox):
    def tipo(shp, a):
        if shp.upper().endswith("_PT"):
            return "incerto: " + (_txt(a.get("TIPO_ACC_D")) or "esistenza o consistenza da accertare")
        return "accertato"
    return _da_ptpr([("usi_civici", "AS_P_USC_PL"), ("usi_civici", "AS_USC_PT")], "Uso civico", tipo, tmp, c, bbox)


def c_paesaggio_142_umide(tmp, c, bbox):
    return _da_pc(["zone_umide"], "Zona umida", "art. 142 c. 1 i", tmp, c, bbox)


def c_paesaggio_142_montagne(tmp, c, bbox):
    yield from _da_pc(["montagna"], "Montagna oltre 1.200 m", "art. 142 c. 1 d", tmp, c, bbox)
    yield from _da_pc(["circhi"], "Circo glaciale", "art. 142 c. 1 e", tmp, c, bbox)


def c_paesaggio_142_parchi(tmp, c, bbox):
    return _da_pc(["parchi"], "Parco o riserva (vincolo paesaggistico)", "art. 142 c. 1 f", tmp, c, bbox)


URL_N2000_ER = "https://servizigis.regione.emilia-romagna.it/wfs/areeprotette_natura2000"
STRATI_N2000_ER = ("Siti_regionali", "SIC_ZPS_regionali")     # nome nuovo (dal 12/2026) e vecchio dello stesso strato


def c_natura2000(tmp, c, bbox):
    """Siti della Rete Natura 2000 dell'Emilia-Romagna (SIC, ZSC, ZPS) dal WFS regionale, CC BY 4.0 (04/12/2026): dentro
    la regione sostituisce lo strato nazionale (EEA/MASE), che il 04/12 non rispondeva (EEA 503, WFS del MASE in errore).
    La Regione ha rinominato lo strato: si prova il nome nuovo e poi il vecchio (un nome sconosciuto dà 200 con XML)."""
    c = c or _client(300)
    for nome in STRATI_N2000_ER:
        r = c.get(URL_N2000_ER, params={"service": "WFS", "version": "2.0.0", "request": "GetFeature",
                                        "typeNames": f"portale_areeprotette_natura2000:{nome}",
                                        "outputFormat": "GEOJSON", "srsName": "EPSG:4326"})
        r.raise_for_status()
        if r.content.lstrip()[:1] == b"{":
            break
    else:
        raise RuntimeError(f"Natura 2000 ER: nessuno strato tra {STRATI_N2000_ER}")
    for g, a in righe_geojson(r.json().get("features") or []):
        if dentro_bbox(g, bbox):
            tip = _txt(a.get("Tipologia")) or "Natura 2000"
            yield g, f"{tip} {_txt(a.get('Codice_sito'))} {_txt(a.get('Nome_sito'))}".strip()[:200], tip, \
                {"codice": _txt(a.get("Codice_sito")), "link": _txt(a.get("Link_al_sito_Web"))}


def c_alberi_monumentali(tmp, c, bbox):
    return _da_pc(["alberi"], "Albero monumentale", "albero monumentale", tmp, c, bbox, punti=True)


def c_beni_archeologici(tmp, c, bbox):
    def tipo(a):
        t = _txt(a.get("tutela") or a.get("TUTELA"))
        return f"tutela {t.lower()}" if t else "bene archeologico tutelato"
    return _da_pc(["beni_archeologici"], "Bene archeologico", tipo, tmp, c, bbox)


def c_geositi(tmp, c, bbox):
    z = _scarica(URL_GEOSITI, Path(tmp) / "geositi.zip", c)
    for p in tutti_shp(z):
        for g, a in leggi(p, bbox=bbox):
            nome = next((_txt(a.get(k)) for k in ("NOME", "Nome", "DENOMINAZ", "NOME_GEOS", "TOPONIMO") if _txt(a.get(k))), "")
            yield g, f"Geosito: {nome}" if nome else "Geosito", _txt(a.get("RILEVANZA") or a.get("TIPO") or "geosito"), {}


def c_tutele_ptpr(tmp, c, bbox, articoli=PTPR_ARTICOLI):
    c = c or _client(300)
    r = c.get(CATALOGO + "package_search", params={"q": "PTCP art", "rows": 100})
    r.raise_for_status()
    for p in r.json()["result"]["results"]:
        m = re.match(r"ptcp-art(\d+[a-z0-9]*)-", p.get("name", ""))
        if not m or m.group(1) not in articoli:
            continue
        urls = [x["url"] for x in p.get("resources", []) if (x.get("format") or "").upper() in ("SHP", "ZIP")]
        if not urls:
            continue
        art = m.group(1)
        titolo = re.sub(r"^PTPR/PTCP\s*-\s*", "", p.get("title", "")).strip()
        z = _scarica(urls[0], Path(tmp) / f"ptcp_{art}_{Path(urls[0]).name}", c)
        for shp in tutti_shp(z):
            for g, _a in leggi(shp, bbox=bbox):
                if g.geom_type not in ("Polygon", "MultiPolygon"):
                    continue
                yield g, f"PTPR/PTCP {titolo}"[:200], f"art. {art}", {"articolo": art}


def _adbpo(typenames: list[str], tmp, c, bbox, nome, tipo) -> Iterator[tuple]:
    bb = bbox or BBOX_ER
    for t in typenames:
        n = 0
        for g, a in righe_geojson(geojson_geoserver(ADBPO_WFS, f"geonode:{t}", c, bb)):
            n += 1
            yield g, nome(a) if callable(nome) else nome, tipo(a) if callable(tipo) else tipo, \
                {k: a.get(k) for k in ("uom", "ambito", "tr", "nomeelidr", "returnperiod", "legenda", "riskclass", "stato",
                                       "nome_tipo", "pai_leg", "origine", "articolo", "fascia", "nomeidro", "sigla") if a.get(k) not in (None, "")} | {"strato_adbpo": t}
        log.info("AdBPo %s: %d elementi", t, n)


def _c_pgra(classe: str, ciclo: str):
    def f(tmp, c, bbox):
        c = c or _client(600)
        nomi = strati_pgra(capabilities_adbpo(c), classe, ciclo)
        etich = "PGRA vigente" if ciclo == "vigente" else "PGRA III ciclo (in salvaguardia)"
        return _adbpo(nomi, tmp, c, bbox,
                      lambda a: f"{etich}: {_txt(a.get('nomeelidr')) or 'area allagabile'}"[:200],
                      lambda a: f"{classe.upper()} {_txt(a.get('uom')) or ''} {_txt(a.get('ambito')) or ''}".strip())
    return f


def c_rischio_alluvioni(tmp, c, bbox):
    return _adbpo(["aaa02_f_itb2018_classrisk"], tmp, c, bbox,
                  lambda a: f"Rischio di alluvione {_txt(a.get('riskclass'))} ({_txt(a.get('rcdescript'))})",
                  lambda a: _txt(a.get("riskclass")) or "R?")


def _c_frane(classe: str):
    def f(tmp, c, bbox):
        c = c or _client(600)
        for g, nome, tipo, a in _adbpo(["dissesto_versante_20260127"], tmp, c, bbox,
                                       lambda a: _txt(a.get("nome_tipo")) or "Dissesto di versante",
                                       lambda a: (_txt(a.get("pai_leg")) or f"P{_txt(a.get('p'))}").upper()):
            if tipo == classe.upper():
                yield g, nome, tipo, a
    return f


# PS267 diviso per zona (decisione di Paolo, 02/12/2026, DB): campo `pai_leg` dell'AdBPo, valori letti il 01/12/2026
# «PS267 Zona 1» e «PS267 Zona 2» (ricerche/ER_2_rischi_incendi_sismica.md). Zona 1 inedificabile: esclude per legge
# (bloccata); zona 2: esclude per decisione, minimo di legge «condiziona» (studio di compatibilità). Un valore che non
# dice «zona 2» va nella zona 1 (prudenza: il PAI Po ha anche «Zona I» e «Zona B-Pr» per le esondazioni, assenti oggi).
PS267_VECCHIO = "er_ps267"              # id del 01/12/2026 (un solo archivio): alias di --solo e fonte di ripartisci_ps267
PS267_ZONE = {"1": "er_ps267_z1", "2": "er_ps267_z2"}


def zona_ps267(pai_leg) -> str:
    """«1» o «2» dal campo `pai_leg` («PS267 Zona 2» → «2»); «1» se la zona non si riconosce (prudenza)."""
    v = _txt(pai_leg).lower()
    return "2" if re.search(r"zona\s*(2|ii)\b", v) else "1"


def _c_ps267(zona: str):
    def f(tmp, c, bbox):
        for g, nome, tipo, a in _adbpo(["ps267_20260127"], tmp, c, bbox,
                                       lambda a: f"{_txt(a.get('pai_leg')) or 'PS267'} ({_txt(a.get('origine'))})",
                                       lambda a: _txt(a.get("pai_leg")) or "PS267"):
            if zona_ps267(a.get("pai_leg") or tipo) == zona:
                yield g, nome, tipo, a
    return f


def ripartisci_ps267(dest: Path = DATI, sorgente: Path | None = None) -> dict:
    """Costruisce `er_ps267_z1` e `er_ps267_z2` dal vecchio archivio unico `er_ps267.sqlite` (01/12/2026), senza rete:
    stessi elementi, divisi con `zona_ps267` sul campo `pai_leg` degli attributi (o sul tipo). Il vecchio archivio resta
    (si può cancellare a mano)."""
    import sqlite3
    from shapely import wkb as _wkb
    dest = Path(dest)
    p = Path(sorgente) if sorgente else dest / f"{PS267_VECCHIO}.sqlite"
    if not p.exists():
        raise FileNotFoundError(f"manca {p}: usare «scarica --solo er_ps267_z1 er_ps267_z2»")
    con = sqlite3.connect(p)
    try:
        info = dict(con.execute("SELECT chiave, valore FROM info").fetchall())
        righe = [(_wkb.loads(w), n, t, json.loads(a or "{}"))
                 for w, n, t, a in con.execute("SELECT wkb, nome, tipo, attributi FROM elementi")]
    finally:
        con.close()
    esito = {}
    for z, sid in PS267_ZONE.items():
        s = _strato(sid)
        rr = [r for r in righe if zona_ps267(r[3].get("pai_leg") or r[2]) == z]
        esito[sid] = scrivi_archivio(dest / f"{sid}.sqlite", _info(
            s, edizione=info.get("edizione") or info.get("data_costruzione"), riquadro=info.get("riquadro"),
            nota=s.get("note", "")[:500], ripartito_da=f"{p.name} del {info.get('data_costruzione', '?')}"), rr)
    return esito


def _c_fascia(f: str):
    def fn(tmp, c, bbox):
        return _adbpo([f"paipo_fascia{f}_dis_fiume_vigente"], tmp, c, bbox,
                      lambda a: f"Fascia {f.upper()} del PAI Po: {_txt(a.get('nomeidro'))}", f"fascia {f.upper()}")
    return fn


# Fasce fluviali del progetto di variante PAI 2025 (Reno, Bacini romagnoli, Marecchia-Conca), GeoPackage dell'AdBPo in
# EPSG:3035 senza licenza dichiarata: solo elaborazioni (aggiunta di Paolo del 02/12/2026, ore 11:45). Uno scarico per i tre
# strati (il file resta nella cartella temporanea finché non si cancella).
URL_FASCE_VARIANTE = ("https://www.adbpo.it/PAI/PAI_PROG_VARIANTE_2026/Tavole_delle_fasce_fluviali_PAI/"
                      "PAI_Po_FasceFluviali.gpkg")
STRATI_FASCE_VARIANTE = {"a": "PAIPo_FasciaA_dis_fiume", "b": "PAIPo_FasciaB_dis_fiume", "c": "PAIPo_FasciaC_dis_fiume"}


def _c_fascia_variante(f: str, gpkg: Path | None = None):
    def fn(tmp, c, bbox):
        g = gpkg or _scarica(URL_FASCE_VARIANTE, Path(tmp) / "PAI_Po_FasceFluviali.gpkg", c)
        for geom, a in leggi(g, layer=STRATI_FASCE_VARIANTE[f], bbox=bbox):
            if geom.geom_type not in ("Polygon", "MultiPolygon"):
                continue
            yield (geom, f"Fascia {f.upper()} (variante PAI 2025): {_txt(a.get('NOMEIDRO'))}"[:200],
                   f"fascia {f.upper()} variante", {"codidro": _txt(a.get("CODIDRO")), "piano": _txt(a.get("PIANO"))})
    return fn


def c_uom(tmp, c, bbox):
    return _adbpo(["zzz02_vf_uom"], tmp, c, None, lambda a: _txt(a.get("descrizione")), lambda a: _txt(a.get("sigla")))


def c_frane_inventario(tmp, c, bbox):
    z = _scarica(URL_FRANE_INVENTARIO, Path(tmp) / "frane_inventario.zip", c)
    for p in tutti_shp(z):
        for g, a in leggi(p, bbox=bbox):
            sigla = _txt(a.get("SIGLA")).lower()
            if not sigla.startswith(("a1", "a2")):
                continue
            stato = "attiva" if sigla.startswith("a1") else "quiescente"
            yield g, (_txt(a.get("LEGENDA")) or f"Frana {stato}")[:200], f"frana {stato}", {"sigla": sigla}


def c_frane_2023(tmp, c, bbox):
    z = _scarica(URL_FRANE_2023, Path(tmp) / "frane_2023.zip", c)
    for p in tutti_shp(z):
        for g, a in leggi(p, bbox=bbox):
            yield g, f"Frana del maggio 2023: {_txt(a.get('D_TIPO')) or _txt(a.get('TIPOLOGIA'))}"[:200], \
                _txt(a.get("N_TIPO")) or "frana 2023", {"area_m2": a.get("SHAPE_AREA")}


def righe_incendi(percorsi: list[str], bbox=None, oggi: dt.date | None = None) -> Iterator[tuple]:
    """Solo BOSCO e PASCOLO degli ultimi 15 anni (L. 353/2000 art. 10 c. 1); `tipo` = anno (come gli incendi dell'agente B)."""
    oggi = oggi or dt.date.today()
    visti = set()
    for p in percorsi:
        for g, a in leggi(p, bbox=bbox):
            uds = _txt(a.get("MACRO_UDS")).upper()
            try:
                anno = int(str(a.get("ANNO_RIF") or "")[:4])
            except ValueError:
                continue
            if uds not in ("BOSCO", "PASCOLO") or anno + ANNI_INCENDI < oggi.year:
                continue
            k = (_txt(a.get("INC_ID")), uds, round(g.centroid.x, 5), round(g.centroid.y, 5))
            if k in visti:                      # il cumulato e il file annuale si possono sovrapporre
                continue
            visti.add(k)
            yield g, f"Incendio del {_txt(a.get('DATA_INC'))[:10] or anno} – {_txt(a.get('LOCALITA'))} ({_txt(a.get('NOME_COM')).title()}): {uds.lower()}"[:200], \
                str(anno), {"anno": anno, "soprassuolo": uds.lower(), "comune_istat": _txt(a.get("COM")), "data": _txt(a.get("DATA_INC"))[:10]}


def c_incendi(tmp, c, bbox):
    tmp = Path(tmp)
    percorsi = tutti_shp(_scarica(URL_INCENDI, tmp / "incendi_cumulato.zip", c))
    for anno in range(ANNO_INCENDI_REGIONALI, dt.date.today().year + 1):
        try:
            percorsi += tutti_shp(_scarica(URL_INCENDI_ANNO.format(anno=anno), tmp / f"incendi_{anno}.zip", c))
        except Exception as e:   # noqa: BLE001 - l'anno non c'è ancora
            log.info("incendi %s: %s", anno, e)
    return righe_incendi(percorsi, bbox)


def _webms(strato: str, c, bbox) -> Iterator[dict]:
    """Strato del WebMS per l'Emilia-Romagna (filtro sulle province) o per un riquadro (prove)."""
    if strato == "Stato_attuazione":
        yield from geojson_geoserver(WEBMS_WFS, f"ms_cle:{strato}", c, None, "cod_reg=8")
    elif bbox:
        yield from geojson_geoserver(WEBMS_WFS, f"ms_cle:{strato}", c, bbox)
    else:
        cql = "cod_prov IN (" + ",".join(f"'{p}'" for p in PROVINCE_ER) + ")"
        yield from geojson_geoserver(WEBMS_WFS, f"ms_cle:{strato}", c, None, cql)


TIPI_INSTABILITA = {"30": "instabilità di versante", "3050": "liquefazione", "3060": "faglia attiva e capace",
                    "3070": "cedimenti differenziali", "3080": "cedimenti differenziali", "3090": "sovrapposizione di instabilità"}


def tipo_instabilita(a: dict) -> str:
    t = _txt(a.get("tipo_i_parziale")) or _txt(a.get("tipo_i"))[:4]
    return TIPI_INSTABILITA.get(t) or (TIPI_INSTABILITA["30"] if t.startswith(("301", "302", "303", "304")) else f"instabilità ({t})")


def c_microzonazione(tmp, c, bbox):
    c = c or _client(600)
    for liv in (3, 2, 1):
        for g, a in righe_geojson(_webms(f"Instab_Livello_{liv}", c, bbox)):
            if not dentro_bbox(g, bbox):
                continue
            yield g, f"Microzonazione livello {liv}: zona di {'attenzione' if liv == 1 else 'suscettibilità' if liv == 2 else 'rispetto'} per {tipo_instabilita(a)}", \
                tipo_instabilita(a), {"livello": liv, "comune_istat": _txt(a.get("procom_rif")), "tipo_i": _txt(a.get("tipo_i"))}


def c_ms_comuni(tmp, c, bbox):
    c = c or _client(600)
    for g, a in righe_geojson(_webms("Stato_attuazione", c, None)):
        yield g, _txt(a.get("comune")), _txt(a.get("livello_ms")), {"istat": _txt(a.get("pro_com")).zfill(6), "cle": _txt(a.get("cle"))}


def righe_siti(csv_path: Path, bbox=None) -> Iterator[tuple]:
    """Punti dell'anagrafe dei siti contaminati (CSV `;`, coordinate ETRS89 UTM 32N)."""
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:25832", "EPSG:4326", always_xy=True)
    with open(csv_path, encoding="utf-8-sig", errors="replace", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            try:
                x, y = float(r["ETRS89_32N_LON"]), float(r["ETRS89_32N_LAT"])
            except (KeyError, ValueError, TypeError):
                continue
            lon, lat = t.transform(x, y)
            g = Point(lon, lat)
            if not dentro_bbox(g, bbox):
                continue
            yield g, f"{_txt(r.get('DENOMINAZIONE'))} ({_txt(r.get('COMUNE')).title()})"[:200], _txt(r.get("STATO")).lower() or "sito", \
                {"codice": _txt(r.get("CODICE_REGIONALE")), "stato": _txt(r.get("STATO")), "ente": _txt(r.get("ENTE_RESPONSABILE_PROCEDIMENTO"))}


def c_siti_contaminati(tmp, c, bbox):
    return righe_siti(_scarica(URL_SITI, Path(tmp) / "siti_contaminati.csv", c), bbox)


def c_rir(tmp, c, bbox):
    """Perimetri degli stabilimenti RIR (strato 1). Il 04/12/2026 il servizio dava i perimetri senza geometria (solo
    attributi): allora si usano le posizioni dello strato 0 (punti), con la stessa distanza «vicino» di 500 m."""
    from ..scaricatori import geojson_arcgis
    righe = list(righe_geojson(geojson_arcgis(f"{ARPAE_REST}/RIRImpianti/MapServer/1", c)))
    nota = ""
    if not righe:
        log.warning("er_rir: nessun perimetro con geometria, uso le posizioni (strato 0)")
        righe = list(righe_geojson(geojson_arcgis(f"{ARPAE_REST}/RIRImpianti/MapServer/0", c), punti=True))
        nota = " – posizione (perimetro non disponibile)"
    for g, a in righe:
        if dentro_bbox(g, bbox):
            yield g, f"Stabilimento RIR: {_txt(a.get('NOME'))} ({_txt(a.get('COMUNE')).title()}){nota}"[:200], \
                f"soglia {_txt(a.get('SOGLIA'))}".strip(), {"tipologia": _txt(a.get("TIPOLOGIA")), "soglia": _txt(a.get("SOGLIA"))}


# ---- uso del suolo 2023: un solo scarico a tessere (il WFS non fa le pagine), cinque strati
def tessere_uso_suolo(tmp: Path, c=None, bbox=None, lato_m: float = 10000) -> list[Path]:
    """Scarica il WFS dell'uso del suolo 2023 a tessere di `lato_m` (EPSG:25832) nella cartella tmp/uso_suolo (riprende
    da dove si era fermato: le tessere già scaricate restano). Restituisce i file GML."""
    from pyproj import Transformer
    cart = Path(tmp) / "uso_suolo"
    cart.mkdir(parents=True, exist_ok=True)
    t = Transformer.from_crs("EPSG:4326", "EPSG:25832", always_xy=True)
    o, s, e, n = bbox or BBOX_ER
    xs, ys = t.transform([o, e, o, e], [s, s, n, n])
    x0, x1 = math.floor(min(xs) / lato_m) * lato_m, math.ceil(max(xs) / lato_m) * lato_m
    y0, y1 = math.floor(min(ys) / lato_m) * lato_m, math.ceil(max(ys) / lato_m) * lato_m
    if bbox:                                  # prove: un riquadro solo, esatto
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        lato_m = max(x1 - x0, y1 - y0) + 1
    c = c or _client(600)
    out: list[Path] = []
    x = x0
    while x < x1:
        y = y0
        while y < y1:
            out += _tessera_uso_suolo(cart, c, x, y, lato_m)
            y += lato_m
        x += lato_m
    return out


# Il WFS dell'uso del suolo restituisce al massimo 30.000 poligoni per richiesta, senza dire che ne mancano
# (numberMatched="unknown"): una tessera piena si divide in quattro e si riscarica (04/12/2026: nel riquadro di prova
# Rimini-Ravenna un'unica tessera di 75 km dava 0 cave e 0 impianti FV e l'uso agricolo a metà)
USO_SUOLO_MAX = 30000
USO_SUOLO_LATO_MIN = 500.0


def _restituiti(f: Path) -> int | None:
    import re
    with open(f, "rb") as h:
        m = re.search(rb'numberReturned="(\d+)"', h.read(4096))
    return int(m.group(1)) if m else None


def _tessera_uso_suolo(cart: Path, c, x: float, y: float, lato: float) -> list[Path]:
    f = cart / f"t_{int(x)}_{int(y)}_{int(lato)}.gml"
    if not f.exists():
        p = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": USO_SUOLO_STRATO,
             "srsName": "urn:ogc:def:crs:EPSG::25832",
             "bbox": f"{x:.1f},{y:.1f},{x + lato:.1f},{y + lato:.1f},urn:ogc:def:crs:EPSG::25832"}
        for k in range(4):
            try:
                r = c.get(USO_SUOLO_WFS, params=p)
                r.raise_for_status()
                part = f.with_suffix(".part")
                part.write_bytes(r.content)
                os.replace(part, f)
                break
            except Exception as ex:   # noqa: BLE001
                if k == 3:
                    raise
                log.warning("uso del suolo %s: %s, riprovo", f.name, ex)
                time.sleep(5 * (k + 1))
    n = _restituiti(f)
    if n is not None and n >= USO_SUOLO_MAX and lato / 2 >= USO_SUOLO_LATO_MIN:
        log.info("uso del suolo %s: %d poligoni (tetto del servizio), divido in quattro", f.name, n)
        f.unlink()
        f.with_suffix(".gfs").unlink(missing_ok=True)
        m = lato / 2
        return [t for dx in (0, m) for dy in (0, m) for t in _tessera_uso_suolo(cart, c, x + dx, y + dy, m)]
    if n is not None and n >= USO_SUOLO_MAX:
        log.warning("uso del suolo %s: ancora %d poligoni a %.0f m di lato, possibile troncamento", f.name, n, lato)
    return [f] if f.stat().st_size > 2000 else []


def righe_uso_suolo(gml: list[Path], scelta, bbox=None) -> Iterator[tuple]:
    """(geometria, attributi) dei poligoni dell'uso del suolo che `scelta(attributi)` tiene, senza doppioni tra le
    tessere (stesso OBJECTID)."""
    visti = set()
    for f in gml:
        try:
            for g, a in leggi(f, bbox=bbox):
                oid = a.get("OBJECTID")
                if oid in visti or not scelta(a):
                    continue
                visti.add(oid)
                yield g, a
        except Exception as e:   # noqa: BLE001 - tessera vuota o GML senza elementi
            log.info("uso del suolo %s: %s", f.name, e)


def dissolvi(righe: Iterable[tuple], chiave, passo: float = 0.05) -> Iterator[tuple]:
    """Unisce i poligoni per cella della griglia di `passo` gradi e per `chiave(attributi)`: archivi piccoli e veloci per
    gli strati che servono solo come quota del terreno (uso agricolo, boschi)."""
    from ..archivio import spezza
    celle: dict = {}
    for g, a in righe:
        k = chiave(a)
        for p in spezza(g, passo):
            c = p.representative_point()
            celle.setdefault((math.floor(c.x / passo), math.floor(c.y / passo), k), []).append(p)
    for (_i, _j, k), gs in celle.items():
        u = shapely.union_all(gs)
        u = u.simplify(2e-6, preserve_topology=True)
        if not u.is_valid:                       # la semplificazione può lasciare anelli degeneri (04/12/2026)
            u = shapely.make_valid(u)
            u = shapely.union_all([p for p in getattr(u, "geoms", [u]) if p.geom_type in ("Polygon", "MultiPolygon")]) \
                if u.geom_type == "GeometryCollection" else u
        if not u.is_empty:
            yield u, k


def _cod(a, k) -> int:
    try:
        return int(a.get(k) or 0)
    except (TypeError, ValueError):
        return 0


def c_uso_suolo_agricolo(tmp, c, bbox, gml=None):
    gml = gml if gml is not None else tessere_uso_suolo(tmp, c, bbox)
    righe = righe_uso_suolo(gml, lambda a: _cod(a, "COD_1") == 2, bbox)
    for g, k in dissolvi(righe, lambda a: _cod(a, "COD_1") * 10 + _cod(a, "COD_2")):
        yield g, f"Uso agricolo: {NOMI_AGRICOLI.get(k, 'agricolo')}", NOMI_AGRICOLI.get(k, "agricolo"), {"cod_2": k}


def c_uso_suolo_bosco(tmp, c, bbox, gml=None):
    gml = gml if gml is not None else tessere_uso_suolo(tmp, c, bbox)
    righe = righe_uso_suolo(gml, lambda a: _cod(a, "COD_1") == 3 and _cod(a, "COD_2") in (1, 2), bbox)
    for g, k in dissolvi(righe, lambda a: _cod(a, "COD_1") * 10 + _cod(a, "COD_2")):
        yield g, f"Uso forestale: {NOMI_BOSCO.get(k, 'bosco')}", NOMI_BOSCO.get(k, "bosco"), {"cod_2": k}


def _sigle(sigle):
    def f(tmp, c, bbox, gml=None):
        gml = gml if gml is not None else tessere_uso_suolo(tmp, c, bbox)
        for g, a in righe_uso_suolo(gml, lambda a: _txt(a.get("SIGLA")) in sigle, bbox):
            yield g, f"{_txt(a.get('DESCR'))} (uso del suolo 2023)"[:200], _txt(a.get("SIGLA")), \
                {"sigla": _txt(a.get("SIGLA")), "cod_tot": a.get("COD_TOT"), "ettari": a.get("HECTARES")}
    return f


c_cave = _sigle(SIGLE_CAVE)


def c_impianti_fv(tmp, c, bbox, gml=None):
    """Poligoni Ro «Impianti fotovoltaici» con gli attributi degli archivi del cumulo (impianti_fv.py dell'agente D):
    area, potenza stimata (0,50 MWp/ha: anno non noto, comunque entro il 2023), anno «≤2023», fonte."""
    from pyproj import Transformer  # noqa: F401 - stesso venv
    for g, nome, tipo, a in _sigle(SIGLE_FV)(tmp, c, bbox, gml):
        m2 = area_m2(g)
        if m2 < 2000:                       # come il cumulo: sotto ~0,1 MWp quasi solo tetti e pensiline
            continue
        cc = g.representative_point()
        yield g, "Impianto fotovoltaico (uso del suolo 2023)", "impianto_fv", \
            {**a, "area_m2": round(m2, 1), "mwp_stimati": round(m2 / 1e4 * 0.50, 3), "densita_mwp_ha": 0.50, "anno": None,
             "anno_fonte": "≤2023 (ortofoto AGEA 2023)", "fonti": ["uso_suolo_er_2023"], "lon": round(cc.x, 6), "lat": round(cc.y, 6)}


def c_discariche(tmp, c, bbox, gml=None):
    yield from _sigle(SIGLE_DISCARICHE)(tmp, c, bbox, gml)
    c = c or _client(300)
    for aa in range(dt.date.today().year - 2000, 15, -1):        # ultima serie annuale pubblicata (es. 24)
        try:
            if c.head(URL_DISCARICHE.format(aa=aa)).status_code != 200:
                continue
            z = _scarica(URL_DISCARICHE.format(aa=aa), Path(tmp) / f"discariche_{aa}.zip", c)
            shp = tutti_shp(z)
        except Exception:   # noqa: BLE001
            continue
        for p in shp:
            for g, a in leggi(p, bbox=bbox):
                yield g, f"Discarica: {_txt(a.get('NOME'))} ({_txt(a.get('COMUNE')).title()})"[:200], \
                    f"discarica {_txt(a.get('TIPOLOGIA')).lower()}".strip(), {"stato": _txt(a.get("STATO")), "anno": 2000 + aa}
        break


def c_capacita_uso(tmp, c, bbox):
    z = _scarica(URL_CAPACITA, Path(tmp) / "capacita_uso.zip", c)
    for p in tutti_shp(z):
        for g, a in leggi(p, bbox=bbox):
            cl = _txt(a.get("Classe") or a.get("CLASSE") or a.get("classe"))
            lim = _txt(a.get("Limitazioni") or a.get("LIMITAZION") or a.get("limitazioni"))
            yield g, f"Capacità d'uso classe {cl}" + (f" ({lim})" if lim else ""), cl or "?", {"limitazioni": lim}


def c_colture(tmp, c, bbox):
    anno = dt.date.today().year
    for a_ in (anno, anno - 1, anno - 2):
        try:
            z = _scarica(URL_COLTURE.format(anno=a_), Path(tmp) / f"colture_{a_}.zip", c)
            shp = tutti_shp(z)
        except Exception:   # noqa: BLE001
            continue
        for p in shp:
            for g, a in leggi(p, bbox=bbox):
                cl = next((_txt(a.get(k)) for k in ("NOME", "DESCR", "CLASSE", "Classe", "DESC_CLASS", "COLTURA", "descr") if _txt(a.get(k))), "")
                yield g, f"Colture {a_}: {cl}"[:200], cl or "coltura", {"anno": a_}
        return


def c_comuni(tmp, c, bbox):
    z = _scarica(URL_USI_CIVICI_COMUNI, Path(tmp) / "usi_civici_comuni.zip", c)
    for p in tutti_shp(z):
        for g, a in leggi(p):
            yield g, _txt(a.get("NOME_C")).title(), "usi civici: " + (_txt(a.get("USC_PRESEN")).lower() or "?"), \
                {"istat": _txt(a.get("ISTAT")).zfill(6), "usi_civici": _txt(a.get("USC_PRESEN")).upper()}


COSTRUTTORI = {
    "er_paesaggio_136": c_paesaggio_136, "er_paesaggio_142_acque": c_paesaggio_142_acque,
    "er_paesaggio_142_montagne": c_paesaggio_142_montagne, "er_paesaggio_142_parchi": c_paesaggio_142_parchi,
    "er_natura2000": c_natura2000,
    "er_paesaggio_142_boschi": c_paesaggio_142_boschi, "er_paesaggio_142_usi_civici": c_paesaggio_142_usi_civici,
    "er_paesaggio_142_umide": c_paesaggio_142_umide, "er_paesaggio_142_archeo": c_paesaggio_142_archeo,
    "er_tutele_ptpr": c_tutele_ptpr, "er_alberi_monumentali": c_alberi_monumentali, "er_geositi": c_geositi,
    "er_tutele_ptpr_sistemi": lambda tmp, c, bbox: c_tutele_ptpr(tmp, c, bbox, PTPR_SISTEMI),
    "er_tutele_ptpr_29": lambda tmp, c, bbox: c_tutele_ptpr(tmp, c, bbox, PTPR_ART29),
    "er_beni_archeologici": c_beni_archeologici,
    **{f"er_alluvioni_{k}": _c_pgra(k, "vigente") for k in ("p1", "p2", "p3")},
    **{f"er_alluvioni_pgra3_{k}": _c_pgra(k, "pda2025") for k in ("p1", "p2", "p3")},
    "er_rischio_alluvioni": c_rischio_alluvioni, **{f"er_frane_{k}": _c_frane(k) for k in ("p1", "p2", "p3", "p4")},
    **{sid: _c_ps267(z) for z, sid in PS267_ZONE.items()}, **{f"er_fasce_pai_{f}": _c_fascia(f) for f in "abc"},
    **{f"er_fasce_pai_var_{f}": _c_fascia_variante(f) for f in "abc"},
    "er_frane_inventario": c_frane_inventario, "er_frane_2023": c_frane_2023, "er_incendi": c_incendi,
    "er_microzonazione": c_microzonazione, "er_siti_contaminati": c_siti_contaminati, "er_rir": c_rir,
    "er_uso_suolo_agricolo": c_uso_suolo_agricolo, "er_uso_suolo_bosco": c_uso_suolo_bosco, "er_cave": c_cave,
    "er_discariche": c_discariche, "er_impianti_fv": c_impianti_fv, "er_capacita_uso": c_capacita_uso,
    "er_colture": c_colture,
}
USO_SUOLO = ("er_uso_suolo_agricolo", "er_uso_suolo_bosco", "er_cave", "er_discariche", "er_impianti_fv")
AUSILIARI = {"er_comuni": (c_comuni, "Comuni dell'Emilia-Romagna con la presenza di usi civici", URL_USI_CIVICI_COMUNI),
             "er_uom": (c_uom, "Unità di gestione del distretto del Po (AdBPo)", ADBPO_WFS),
             "er_ms_comuni": (c_ms_comuni, "Stato degli studi di microzonazione sismica per Comune (WebMS)", WEBMS_WFS)}
DBTR = ("er_dbtr_elettrodotti", "er_dbtr_strade", "er_dbtr_ferrovie", "er_dbtr_cimiteri", "er_dbtr_aeroporti",
        "er_dbtr_idrografia")


def costruisci_strato(sid: str, dest: Path, tmp: Path, c=None, bbox=None, gml=None) -> int:
    """Scrive `<dest>/<sid>.sqlite` (formato § 2) dal suo costruttore; restituisce il numero di elementi scritti."""
    from ..scaricatori import elementi_spezzati
    dest, tmp = Path(dest), Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    if sid in AUSILIARI:
        f, nome, url = AUSILIARI[sid]
        righe = f(tmp, c, bbox)
        info = {"id": sid, "nome": nome, "fonte": nome, "url": url, "licenza": "CC BY 4.0", "copertura": REGIONE,
                "mostrabile": "false", "ausiliario": "true"}
    else:
        s = _strato(sid)
        f = COSTRUTTORI[sid]
        righe = f(tmp, c, bbox, gml) if sid in USO_SUOLO else f(tmp, c, bbox)
        info = _info(s, edizione=dt.date.today().isoformat(), riquadro=json.dumps(bbox) if bbox else None,
                     nota=s.get("note", "")[:500])
    n = scrivi_archivio(dest / f"{sid}.sqlite", info, elementi_spezzati(righe))
    log.info("%s: %d elementi", sid, n)
    return n


def _scelti(solo) -> list[str]:
    tutti = list(AUSILIARI) + [s["id"] for s in miei_strati() if s["id"] not in DBTR]
    if not solo:
        return tutti
    if PS267_VECCHIO in solo:            # id del 01/12/2026: ora sono due archivi (DB)
        solo = [x for x in solo if x != PS267_VECCHIO] + [x for x in PS267_ZONE.values() if x not in solo]
    out = [x for x in tutti if x in solo or any(x.startswith(p.rstrip("*")) for p in solo if p.endswith("*"))]
    ignoti = [x for x in solo if x not in tutti and not x.endswith("*")]
    if ignoti:
        raise ValueError(f"strati sconosciuti: {', '.join(ignoti)}")
    return out


def costruisci(dest: Path = DATI, solo: list[str] | None = None, tmp: Path | None = None, bbox=None,
               c=None) -> dict:
    """Costruisce gli archivi scelti (tutti se `solo` è vuoto): un errore su uno strato non ferma gli altri. Le tessere
    dell'uso del suolo si scaricano una volta sola per i cinque strati che ne derivano."""
    tmp = Path(tmp or TEMPORANEI / "er")
    esito: dict = {}
    gml = None
    for sid in _scelti(solo):
        t0 = time.time()
        try:
            if sid in USO_SUOLO and gml is None:
                gml = tessere_uso_suolo(tmp, c, bbox)
            esito[sid] = {"elementi": costruisci_strato(sid, dest, tmp, c, bbox, gml if sid in USO_SUOLO else None),
                          "secondi": round(time.time() - t0, 1)}
        except Exception as e:   # noqa: BLE001
            log.exception("emilia_romagna: %s non costruito", sid)
            esito[sid] = {"errore": f"{e.__class__.__name__}: {e}"[:300]}
    return esito


def scarica(dest: Path = DATI, solo: list[str] | None = None, tieni: bool = False, tmp: Path | None = None,
            bbox=None) -> dict:
    """Scarica e costruisce (interfaccia `scarica(dest)` di `python -m fv_vincoli scarica`); poi cancella i temporanei,
    salvo `tieni`."""
    tmp = Path(tmp or TEMPORANEI / "er")
    esito = costruisci(dest, solo, tmp, bbox, _client(900))
    if not tieni:
        shutil.rmtree(tmp, ignore_errors=True)
    return esito


# ---------------------------------------------------------------------------------------------- valutazione
def _dati(ctx: dict) -> Path:
    d = Path(ctx.get("dati") or DATI)
    if not (d / "er_comuni.sqlite").exists() and (d / "fv_vincoli").is_dir():
        d = d / "fv_vincoli"
    return d


def comune_er(terreno, dati: Path) -> dict | None:
    """Comune dell'Emilia-Romagna che contiene il centro del terreno (archivio ausiliario `er_comuni`), o None."""
    p = Path(dati) / "er_comuni.sqlite"
    if not p.exists():
        return None
    c = terreno.representative_point()
    for g, nome, tipo, a in cerca(p, (c.x, c.y, c.x, c.y)):
        if g.covers(c):
            return {"nome": nome, **a}
    return None


def copre(terreno, ctx: dict) -> bool | None:
    """Il terreno è in Emilia-Romagna? (per `analisi.dentro_copertura` quando la regione non è nel contesto): dal codice
    ISTAT del Comune, poi dai confini dei Comuni dell'archivio `er_comuni`; None se non si sa."""
    istat = _txt(ctx.get("comune_istat"))
    if istat:
        return istat.zfill(6)[:3] in PROVINCE_ER
    if comune_er(terreno, _dati(ctx)) is not None:
        return True
    return False if (Path(_dati(ctx)) / "er_comuni.sqlite").exists() else None


def in_regione(terreno, ctx: dict) -> bool:
    reg = _norm(ctx.get("regione"))
    if reg:
        return reg == _norm(REGIONE)
    return bool(copre(terreno, ctx))


def uom(terreno, dati: Path, ctx: dict) -> str | None:
    """Sigla dell'Unità di gestione (ITN008 Po, ITI021 Reno, …) dal centro del terreno; ripiego sulla provincia."""
    p = Path(dati) / "er_uom.sqlite"
    c = terreno.representative_point()
    if p.exists():
        for g, _n, tipo, _a in cerca(p, (c.x, c.y, c.x, c.y)):
            if g.covers(c):
                return tipo
    istat = _txt(ctx.get("comune_istat")).zfill(6) if ctx.get("comune_istat") else ""
    if istat[:3] in PROVINCE_PO:
        return "ITN008"
    if istat[:3] in PROVINCE_ER:
        return "ITI021?"            # Bologna, Ferrara, Romagna: quasi tutto nelle UoM della variante
    return None


def _letture(e: dict, s: dict) -> dict:
    from ..strati_rischi import letture
    e = letture(e, s)
    e["copertura"] = REGIONE
    e["regione"] = REGIONE
    if s.get("valore_legale"):
        e["valore_legale"] = s["valore_legale"]
    e["mostrabile"] = bool(s.get("mostrabile"))
    return e


def _aggiungi(e: dict, testo: str) -> None:
    e["nota"] = (f"{e.get('nota') or ''} {testo}").strip()


def _usi_civici(e: dict, s: dict, terreno, dati: Path) -> dict:
    """Tre casi (ricerca ER_1 § 3.3): dentro un'area accertata → interferenza; Comune con usi civici o punto incerto
    vicino → uso civico possibile, da chiedere; Comune senza usi civici censiti → nessuno."""
    com = comune_er(terreno, dati)
    incerti = [x for x in e.get("elementi") or [] if str(x.get("tipo", "")).startswith("incerto")]
    accertati = [x for x in e.get("elementi") or [] if x.get("tipo") == "accertato" and (x.get("distanza_m") or 0) <= 0.01]
    if accertati:
        _aggiungi(e, "Terreno in un'area gravata da uso civico accertata dalla ricognizione regionale: i beni di uso "
                     "civico sono inalienabili e con destinazione agro-silvo-pastorale (L. 168/2017); serve il "
                     "mutamento di destinazione o la sclassificazione, oltre all'autorizzazione paesaggistica.")
        return e
    pres = (com or {}).get("usi_civici")
    if incerti or pres == "SI":
        e["esito"] = "vicino" if e["esito"] in ("nessuna", "vicino") else e["esito"]
        e["possibile"] = True
        motivi = []
        if pres == "SI":
            motivi.append(f"nel Comune di {com.get('nome')} la ricognizione regionale censisce usi civici")
        if incerti:
            motivi.append(f"caso incerto a {round(min(x.get('distanza_m') or 0 for x in incerti))} m ({incerti[0]['tipo'][9:]})")
        _aggiungi(e, "Uso civico possibile: " + "; ".join(motivi) + ". Chiedere al Comune o all'ufficio usi civici "
                     "della Regione.")
        if e.get("distanza_m") is None:
            e["distanza_m"] = 0.0
    elif pres == "NO":
        _aggiungi(e, f"Nessun uso civico censito nel Comune di {com.get('nome')} (ricognizione regionale, 330 Comuni).")
    else:
        _aggiungi(e, "Presenza di usi civici nel Comune non verificata (archivio dei Comuni non disponibile).")
    return e


def _microzonazione(e: dict, terreno, dati: Path) -> dict:
    p = Path(dati) / "er_ms_comuni.sqlite"
    c = terreno.representative_point()
    liv = None
    if p.exists():
        for g, nome, tipo, _a in cerca(p, (c.x, c.y, c.x, c.y)):
            if g.covers(c):
                liv = (nome, tipo)
                break
    if e["esito"] == "nessuna" and liv and liv[1].lower().startswith("assente"):
        return {**e, "esito": "non_disponibile", "nota": f"Comune di {liv[0]} senza studio di microzonazione sismica (WebMS)."}
    if e["esito"] in ("interferenza", "fascia"):
        tipi = sorted({x.get("tipo") for x in e.get("elementi") or [] if x.get("tipo")})
        _aggiungi(e, f"Zone instabili: {', '.join(tipi)}. Non è un divieto: lo studio va considerato nella progettazione "
                     "(NTC 2018) e nel piano comunale.")
    elif liv:
        _aggiungi(e, f"Nessuna zona instabile; studio di livello {liv[1].replace('_', ' e ')} nel Comune di {liv[0]}.")
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti degli strati dell'Emilia-Romagna (§ 4). Fuori dalla regione: «non_disponibile» con il motivo (l'analisi li
    toglie: campo `regione`). Il DBTR si interroga dal vivo (`er_dbtr.valuta`), se non è spento con
    `ctx["dbtr_dal_vivo"] = False` o `FV_VINCOLI_DBTR=0`."""
    dati = _dati(ctx)
    ctx = {**ctx, "dati": dati}
    strati = miei_strati()
    if not in_regione(terreno, ctx):
        return [esito_vuoto(s, "non_disponibile", "terreno fuori dall'Emilia-Romagna") for s in strati]
    out = []
    dbtr = [s for s in strati if s["id"] in DBTR]
    for s in strati:
        if s["id"] in DBTR:
            continue
        sid = s["id"]
        try:
            e = valuta_strato(s, terreno, ctx, filtro=sito_aperto if sid == "er_siti_contaminati" else None)
        except Exception as ex:   # noqa: BLE001
            log.exception("emilia_romagna: %s non valutato", sid)
            e = esito_vuoto(s, "non_disponibile", f"valutazione non riuscita ({ex.__class__.__name__})")
        if e["esito"] == "non_disponibile":
            out.append(_letture(e, s))
            continue
        tocca = e["esito"] in ("interferenza", "fascia", "vicino")
        if sid.startswith("er_paesaggio_"):
            if sid == "er_paesaggio_142_usi_civici":
                e = _usi_civici(e, s, terreno, dati)
            _aggiungi(e, NOTA_PTPR)
        elif sid == "er_tutele_ptpr_sistemi" and tocca:
            _aggiungi(e, NOTA_SISTEMI_PTPR)
        elif sid == "er_tutele_ptpr" and tocca:
            _aggiungi(e, NOTA_MOSAICO_PTPR)
        elif sid == "er_uso_suolo_bosco" and tocca:
            from ..strati_suolo import NOTA_BOSCO
            _aggiungi(e, NOTA_BOSCO)
        elif sid in PS267_ZONE.values() and tocca:
            art = sorted({f"{x.get('nome', '')}" for x in e.get("elementi") or [] if x.get("nome")})
            _aggiungi(e, ("Zona 1: inedificabile, esclusione di legge." if sid.endswith("z1") else
                          "Zona 2: esclusa per decisione (D11); per legge ammessa solo con lo studio di compatibilità "
                          "approvato dall'Autorità di bacino.") + (f" Aree: {', '.join(art)}."[:300] if art else ""))
        elif sid.startswith("er_frane_p"):
            u = uom(terreno, dati, ctx)
            if u == "ITN008":
                e = esito_vuoto(s, "non_disponibile", NOTA_FUORI_UOM, leggi_info(dati / f"{sid}.sqlite"))
            else:
                if tocca:
                    _aggiungi(e, "Stati: " + ", ".join(sorted({x.get("nome", "") for x in e.get("elementi") or []}))[:300] + ".")
                _aggiungi(e, "Progetto di variante al PAI 2025, in salvaguardia (Delibera CIP AdBPo 13/2025).")
        elif sid.startswith("er_fasce_pai_var_") and tocca:
            _aggiungi(e, "Progetto di variante PAI 2025, in salvaguardia; dato solo per elaborazioni (licenza non "
                         "dichiarata). Con le fasce vigenti vale la più severa.")
        elif sid.startswith("er_alluvioni_pgra3"):
            _aggiungi(e, NOTA_SALVAGUARDIA)
        elif sid.startswith("er_alluvioni_p") and tocca:
            classi = sorted({x.get("tipo") for x in e.get("elementi") or [] if x.get("tipo")})
            _aggiungi(e, f"Ambiti: {', '.join(classi)}. Valore legale: PGRA e PAI dell'Autorità di bacino del Po.")
        elif sid == "er_incendi":
            from ..strati_rischi import _nota_incendi_regionali
            e = _nota_incendi_regionali(e)
            _aggiungi(e, "Verificare il catasto comunale delle aree percorse dal fuoco (valore legale).")
        elif sid == "er_microzonazione":
            e = _microzonazione(e, terreno, dati)
        elif sid in ("er_siti_contaminati", "er_cave"):
            from ..strati_rischi import fasce_archivio
            try:
                e["fasce"] = fasce_archivio(s, terreno, dati, sito_aperto if sid == "er_siti_contaminati" else None)
            except Exception as ex:   # noqa: BLE001
                _aggiungi(e, f"Fasce non calcolate ({ex.__class__.__name__}).")
            if sid == "er_siti_contaminati" and tocca:
                stati = sorted({x.get("tipo") for x in e.get("elementi") or [] if x.get("tipo")})
                _aggiungi(e, f"Siti dell'anagrafe regionale con il procedimento aperto ({', '.join(stati)}; i siti non "
                             "contaminati, certificati o bonificati non contano: decisione di Paolo, 02/12/2026, D14): "
                             "per le aree idonee «da verificare»; "
                             "un sito potenzialmente contaminato non è necessariamente un'area da bonificare. Solo il "
                             "punto del sito: il perimetro va chiesto al Comune o ad ARPAE.")
            if sid == "er_cave" and tocca:
                _aggiungi(e, "Area estrattiva rilevata nel 2023: idonea solo se cessata o non più sfruttabile.")
        elif sid == "er_capacita_uso" and tocca:
            cl = sorted({x.get("tipo") for x in e.get("elementi") or [] if x.get("tipo") and x.get("area_m2")})
            alta = [k for k in cl if k.split("/")[0].strip() in CAPACITA_ALTA]
            _aggiungi(e, f"Classi: {', '.join(cl)}." + (" Suoli di alta capacità agricola (classi I–II)." if alta else ""))
        elif sid == "er_colture" and tocca:
            cl = sorted({x.get("tipo") for x in e.get("elementi") or [] if x.get("tipo") and x.get("area_m2")})
            pregio = [k for k in cl if re.search(r"frutt|vign|vite|oliv", k, re.I)]
            _aggiungi(e, f"Colture rilevate: {', '.join(cl)}." + (" Frutteti o vigneti: possibile coltura di pregio, "
                                                                 "verificare le colture certificate (L.R. 5/2026 art. 10 c. 9)." if pregio else ""))
        out.append(_letture(e, s))
    if dbtr:
        out += _valuta_dbtr(terreno, ctx, dbtr)
    return out


def _valuta_dbtr(terreno, ctx: dict, strati: list[dict]) -> list[dict]:
    spento = ctx.get("dbtr_dal_vivo") is False or os.environ.get("FV_VINCOLI_DBTR", "1") == "0"
    if spento:
        return [_letture(esito_vuoto(s, "non_disponibile", "DBTR dal vivo spento in questa installazione"), s) for s in strati]
    try:
        from .er_dbtr import valuta as vd
        return [_letture(e, s) for e, s in zip(vd(terreno, ctx, strati), strati)]
    except Exception as ex:   # noqa: BLE001
        log.exception("emilia_romagna: DBTR non interrogato")
        return [_letture(esito_vuoto(s, "non_disponibile", f"DBTR non raggiungibile ({ex.__class__.__name__})"), s)
                for s in strati]


# ---------------------------------------------------------------------------------------------- cumulo (proposta)
def impianti_er(terreno, ctx: dict, raggio_m: float) -> list[dict]:
    """Impianti FV a terra dell'archivio `er_impianti_fv` entro `raggio_m` dal terreno, nello stesso formato degli
    impianti di `cumulo._impianti` (agente D), con `fonte = "er"`. Proposta: terza fonte del cumulo (CC BY 4.0)."""
    from ..archivio import in_metri
    p = _dati(ctx) / "er_impianti_fv.sqlite"
    if not p.exists():
        return []
    t = in_metri(terreno)
    out = []
    for g, nome, _tipo, a in cerca(p, bbox_allargato(terreno, raggio_m)):
        gm = in_metri(g)
        d = float(gm.distance(t))
        if d <= raggio_m:
            out.append({"fonte": "er", "nome": nome, "distanza_m": round(d), "superficie_m2": round(float(a.get("area_m2") or gm.area)),
                        "mwp_stimati": float(a.get("mwp_stimati") or 0), "anno": a.get("anno_fonte"), "_g": gm, "_g4": g})
    return out


def aggiungi_al_cumulo(risultato: dict, terreno, ctx: dict, soglia: float = 0.30) -> dict:
    """Aggiunge ai numeri del cumulo (formato di `intorno.cumulo_fasce`: `fasce` con `km`, `n`, `ettari`, `mwp_stimati`)
    gli impianti dell'uso del suolo regionale 2023 che **non** sono già contati da OSM o TZ-SAM (sovrapposizione ≥ 30 %
    dell'area del più piccolo, come `impianti_fv.doppioni`): `n_er` per fascia e somme aggiornate, licenza «CC BY 4.0».
    Non cambia niente se l'archivio regionale manca o il terreno è fuori regione. Proposta d'interfaccia: vedi README."""
    if not isinstance(risultato, dict) or not risultato.get("fasce") or not in_regione(terreno, ctx):
        return risultato
    from ..archivio import in_metri
    fasce = [float(f.get("km") or 0) for f in risultato["fasce"]]
    er = impianti_er(terreno, ctx, max(fasce) * 1000)
    if not er:
        return risultato
    altri = []
    for aid in ("impianti_fv_osm", "impianti_fv_tzsam"):
        p = _dati(ctx) / f"{aid}.sqlite"
        if p.exists():
            altri += [in_metri(g) for g, *_ in cerca(p, bbox_allargato(terreno, max(fasce) * 1000))]
    albero = shapely.STRtree(altri) if altri else None
    nuovi = []
    for x in er:
        dop = False
        if albero is not None:
            for i in albero.query(x["_g"], predicate="intersects"):
                inter = x["_g"].intersection(altri[i]).area
                if inter >= soglia * min(x["_g"].area, altri[i].area):
                    dop = True
                    break
        if not dop:
            nuovi.append(x)
    out = {**risultato, "fasce": []}
    for f in risultato["fasce"]:
        dentro = [x for x in nuovi if x["distanza_m"] <= float(f.get("km") or 0) * 1000]
        out["fasce"].append({**f, "n_er": len(dentro), "n": int(f.get("n") or 0) + len(dentro),
                             "ettari": round(float(f.get("ettari") or 0) + sum(x["superficie_m2"] for x in dentro) / 1e4, 2),
                             "mwp_stimati": round(float(f.get("mwp_stimati") or 0) + sum(x["mwp_stimati"] for x in dentro), 2)})
    s = _strato("er_impianti_fv")
    out["fonti"] = list(risultato.get("fonti") or []) + [{"testo": s["attribuzione"], "licenza": s["licenza"], "url": s["url"]}]
    out["nota_er"] = (f"Comprende {len(nuovi)} impianti dell'uso del suolo regionale 2023 (CC BY 4.0) non presenti in "
                      "OpenStreetMap né in TZ-SAM; gli impianti costruiti dopo il 2023 vengono solo da OSM e TZ-SAM.")
    return out


# ---------------------------------------------------------------------------------------------- riga di comando
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fv_vincoli.regioni.emilia_romagna", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    for nome in ("scarica", "costruisci"):
        x = sub.add_parser(nome)
        x.add_argument("--solo", nargs="*", default=None, help="id degli strati (anche er_alluvioni_* ) o ausiliari")
        x.add_argument("--dest", type=Path, default=DATI)
        x.add_argument("--tmp", type=Path, default=None)
        x.add_argument("--bbox", type=float, nargs=4, default=None, metavar=("O", "S", "E", "N"))
        if nome == "scarica":
            x.add_argument("--tieni", action="store_true", help="non cancellare i file temporanei")
    sub.add_parser("elenco")
    x = sub.add_parser("ripartisci-ps267", help="er_ps267_z1 e _z2 dal vecchio er_ps267.sqlite, senza rete (DB)")
    x.add_argument("--dest", type=Path, default=DATI)
    x.add_argument("--sorgente", type=Path, default=None)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.comando == "elenco":
        print(json.dumps({"strati": [s["id"] for s in miei_strati()], "ausiliari": list(AUSILIARI), "dal_vivo": list(DBTR)},
                         ensure_ascii=False, indent=1))
        return 0
    if a.comando == "ripartisci-ps267":
        print(json.dumps(ripartisci_ps267(a.dest, a.sorgente), ensure_ascii=False, indent=1))
        return 0
    if a.comando == "scarica":
        r = scarica(a.dest, a.solo, a.tieni, a.tmp, tuple(a.bbox) if a.bbox else None)
    else:
        r = costruisci(a.dest, a.solo, a.tmp, tuple(a.bbox) if a.bbox else None, _client(900))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if not any("errore" in v for v in r.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
