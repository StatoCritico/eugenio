"""Piemonte (18/12/2026, agente nord-ovest): beni paesaggistici del Piano paesaggistico regionale (Ppr, Tavola P2),
anagrafe dei siti contaminati (ASCO) e reticolo idrografico della BDTRE per la fascia di polizia idraulica.

Fonti (tutte Regione Piemonte, licenza **CC BY 4.0** letta nei metadati RNDT del geoportale, catalogo CSW
https://www.geoportale.piemonte.it/geonetwork/srv/ita/csw, il 18/12/2026):

| id                              | fonte                                                                     | sostituisce |
|---------------------------------|---------------------------------------------------------------------------|-------------|
| pie_ppr_136                     | Ppr tav. P2: beni ex L. 1497/1939 (poligoni, linee, punti), DD.MM. 1/8/1985, artt. 138–141 (agg. 2026), alberi monumentali | paesaggio_136 |
| pie_ppr_142_acque               | Ppr tav. P2: lett. b laghi e fasce lacuali (agg. 2026), lett. c fasce fluviali (agg. 2026) | paesaggio_142_acque |
| pie_ppr_142_montagne            | Ppr tav. P2: lett. d montagna, lett. e ghiacciai (punti) e circhi glaciali | paesaggio_142_montagne |
| pie_ppr_142_parchi              | Ppr tav. P2: lett. f parchi, riserve e territori di protezione esterna     | – |
| pie_ppr_142_boschi              | Ppr tav. P2/P4: lett. g territori coperti da boschi                       | paesaggio_142_boschi |
| pie_ppr_142_usi_civici          | Ppr tav. P2: lett. h usi civici (punti indicativi, come quelli del SITAP) | paesaggio_142_usi_civici |
| pie_ppr_142_archeo              | Ppr tav. P2: lett. m zone di interesse archeologico                       | paesaggio_142_archeo |
| pie_siti_contaminati            | ASCO, Anagrafe regionale dei siti contaminati: solo procedimenti ATTIVI (come la D14), punti | siti_bonifica |
| pie_reticolo_polizia_idraulica  | BDTRE, Elemento idrico (EL_IDR) naturale, fascia di 10 m (R.D. 523/1904 art. 96 lett. f) | reticolo_polizia_idraulica |

Gli zip della tav. P2 stanno su www.datigeo-piem-download.it (un file per bene); parchi, usi civici e alberi monumentali
solo nel servizio ArcGIS REST dell'ARPA che pubblica la tav. P2 (`PPR_Tavola_P2/MapServer`, Map,Query,Data: gli zip
corrispondenti non sono più sul server di scarico). Il Ppr è approvato con il Ministero (D.C.R. 233-35836 del 03/10/2017,
art. 143 del Codice): valore «ufficiale». Ulteriori contesti (art. 143 c. 1 lett. e) cartografati come tali il Ppr non
ne ha: le componenti della tav. P4 (direttive e prescrizioni degli artt. 13–40 delle NdA) non si leggono qui.

Il vincolo idrogeologico del Piemonte resta nello strato nazionale `vincolo_idrogeologico` (strati_rischi, zip
`Vinc_idro_10k_2016.zip`): controllato il 18/12/2026, l'edizione 2016 1:10.000 è ancora l'ultima (metadato aggiornato il
03/09/2026), stessa licenza CC BY 4.0.

Elettrodotti: la BDTRE ha il «Tratto di linea della rete elettrica» (TR_ELE), ma il metadato del dato dice «Condizioni
sconosciute» e le linee AT sono prodotte da Terna (campo ente_prod): non si scaricano (Allegato 2, voce
`pie_elettrodotti`). Restano le linee di OpenStreetMap (`linee_elettriche_at`).

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.piemonte
    python -m fv_vincoli.regioni.piemonte scarica [--dest DIR] [--tmp DIR] [--solo id …] [--bbox lon0 lat0 lon1 lat1]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

from .. import DATI, TEMPORANEI
from ..archivio import bbox_allargato, cerca
from . import _get_json, client, costruisci_tutti, strati_modulo, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.piemonte"
REGIONE = "Piemonte"

DATIGEO = "https://www.datigeo-piem-download.it/direct/Geoportale/RegionePiemonte"
P2_REST = "https://webgis.arpa.piemonte.it/server/rest/services/pianificazione/PPR_Tavola_P2/MapServer"
ASCO_ZIP = f"{DATIGEO}/Ambiente/ASCO_Anagrafe_Siti_Contaminati.zip"
BDTRE_IDRO = "https://geoservices.csi.it/ms/wfs/taims/rp-01/taimswfs/bdtre_idro"
# riquadro del Piemonte in EPSG:32632 (WGS84/UTM 32N, il sistema della BDTRE) e passo delle tessere del WFS
RIQUADRO_32632 = (310000.0, 4875000.0, 520000.0, 5150000.0)
TESSERA_M = 10000.0
MASSIMO_WFS = 1000                  # il MapServer della BDTRE restituisce al più 1.000 elementi per richiesta

# id → elenco di fonti: ("zip", percorso sotto DATIGEO, tipo leggibile) | ("rest", n. dello strato di P2_REST, tipo)
FONTI = {
    "pie_ppr_136": [("zip", "PPR/Bene_ex_L_1497_39_poligoni.zip", "art. 136 – bene ex L. 1497/1939"),
                    ("zip", "PPR/Bene_ex_L_1497_39_linee.zip", "art. 136 – bene ex L. 1497/1939 (linea)"),
                    ("zip", "PPR/Bene_ex_L_1497_39_punti.zip", "art. 136 – bene ex L. 1497/1939 (punto)"),
                    ("zip", "PPR/Bene_ex_DDMM_1_8_1985.zip", "art. 136 – bene ex DD.MM. 1/8/1985 (galassini)"),
                    ("zip", "PPR/Bene_ex_Dlgs_42_2004_artt_138-141.zip", "art. 136 – bene dichiarato (artt. 138–141)"),
                    ("rest", 21, "art. 136 – albero monumentale")],
    "pie_ppr_142_acque": [("zip", "PPR/laghiP2.zip", "art. 142 c. 1 lett. b – lago"),
                          ("zip", "PPR/Lettera_b_fasce_laghi.zip", "art. 142 c. 1 lett. b – fascia di 300 m dei laghi"),
                          ("zip", "PPR/Lettera_c_fasce_fluviali.zip", "art. 142 c. 1 lett. c – fascia di 150 m dei corsi d'acqua")],
    "pie_ppr_142_montagne": [("zip", "PPR/lettera_d_montagna.zip", "art. 142 c. 1 lett. d – montagna oltre 1.600/1.200 m"),
                             ("zip", "PPR/Lettera_e_ghiacciai.zip", "art. 142 c. 1 lett. e – ghiacciaio (punto)"),
                             ("zip", "PPR/Lettera_e_circhi_glaciali.zip", "art. 142 c. 1 lett. e – circo glaciale")],
    "pie_ppr_142_parchi": [("rest", 8, "art. 142 c. 1 lett. f – parco, riserva o territorio di protezione esterna")],
    "pie_ppr_142_boschi": [("zip", "PPR/Territori_prevalente_copertura_boscata.zip", "art. 142 c. 1 lett. g – bosco")],
    "pie_ppr_142_usi_civici": [("rest", 10, "art. 142 c. 1 lett. h – usi civici (punto indicativo)")],
    "pie_ppr_142_archeo": [("zip", "PPR/Lettera_m_zone_archeologiche.zip", "art. 142 c. 1 lett. m – zona di interesse archeologico")],
}
# campi da cui prendere il nome dell'elemento (minuscoli; il primo che c'è)
CAMPI_NOME = ("rubrica", "toponimo", "nome", "oggetto_", "comune", "categoria", "cont", "codice")
CAMPI_ATTR = ("cont", "codice_min", "provvedime", "provved", "codice", "comune", "tipo", "numero", "nda", "nome_ente",
              "d_tipol", "sigla_prov", "categoria")
# semplificazione dei boschi nel sistema d'origine (m): la carta forestale è 1:10.000, 1 m non si vede
SEMPLIFICA_BOSCHI_M = 1.0


# ---------------------------------------------------------------------------------------------- attrezzi comuni
def nome_elemento(p: dict, tipo: str) -> str:
    pl = {str(k).lower(): v for k, v in (p or {}).items()}
    for k in CAMPI_NOME:
        v = pl.get(k)
        if v not in (None, "", " "):
            return f"{tipo}: {' '.join(str(v).split())[:140]}"
    return tipo


def attributi_elemento(p: dict) -> dict:
    pl = {str(k).lower(): v for k, v in (p or {}).items()}
    return {k: pl[k] for k in CAMPI_ATTR if pl.get(k) not in (None, "", " ") and isinstance(pl[k], (str, int, float))}


def geometria_esri(g: dict) -> dict | None:
    """Geometria Esri JSON (già in EPSG:4326) → GeoJSON: poligoni (anelli), linee (paths), punti e multipunti."""
    from ..scaricatori import anelli_esri
    if not g:
        return None
    if "rings" in g:
        return anelli_esri(g["rings"])
    if "paths" in g:
        ps = [[tuple(x[:2]) for x in p] for p in g["paths"] if len(p) >= 2]
        if not ps:
            return None
        return {"type": "LineString", "coordinates": ps[0]} if len(ps) == 1 else {"type": "MultiLineString", "coordinates": ps}
    if "points" in g:
        pt = [tuple(x[:2]) for x in g["points"]]
        if not pt:
            return None
        return {"type": "Point", "coordinates": pt[0]} if len(pt) == 1 else {"type": "MultiPoint", "coordinates": pt}
    if "x" in g and "y" in g and g["x"] is not None:
        return {"type": "Point", "coordinates": (g["x"], g["y"])}
    return None


def arcgis_geojson(layer_url: str, c=None, bbox: tuple | None = None, blocco: int = 100, pausa: float = 0.2) -> list[dict]:
    """Feature GeoJSON (EPSG:4326) di uno strato ArcGIS REST di qualunque geometria (`regioni.arcgis_features` tiene solo
    poligoni e punti semplici; qui servono anche multipunti e linee): prima gli identificativi (col riquadro lon/lat se
    c'è), poi le feature a blocchi; un blocco rifiutato si divide a metà."""
    c = c or client(300)
    p = {"where": "1=1", "returnIdsOnly": "true", "f": "json"}
    if bbox:
        p.update({"geometry": ",".join(f"{v:.6f}" for v in bbox), "geometryType": "esriGeometryEnvelope",
                  "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"})
    ids = sorted(_get_json(c, f"{layer_url}/query", p).get("objectIds") or [])
    q = {"outFields": "*", "outSR": 4326, "returnGeometry": "true", "f": "json"}

    def _pezzo(lista: list) -> list:
        try:
            return _get_json(c, f"{layer_url}/query", {**q, "objectIds": ",".join(map(str, lista))}, tentativi=2).get("features") or []
        except RuntimeError:
            if len(lista) <= 1:
                raise
            m = len(lista) // 2
            return _pezzo(lista[:m]) + _pezzo(lista[m:])

    out = []
    for k in range(0, len(ids), blocco):
        for f in _pezzo(ids[k:k + blocco]):
            geo = geometria_esri(f.get("geometry") or {})
            if geo:
                out.append({"type": "Feature", "geometry": geo, "properties": f.get("attributes") or {}})
        if pausa:
            time.sleep(pausa)
    return out


def righe_geojson(features: list[dict], tipo: str, nome=nome_elemento, attributi=attributi_elemento) -> list[tuple]:
    """(geom, nome, tipo, attributi) da feature GeoJSON in EPSG:4326, **di ogni geometria** (poligoni riparati, linee e
    punti come sono): `regioni.righe_da_feature` tiene solo i poligoni o solo i punti."""
    import shapely
    from shapely.geometry import shape
    out = []
    for f in features:
        if not f.get("geometry"):
            continue
        try:
            g = shapely.force_2d(shape(f["geometry"]))
        except Exception:   # noqa: BLE001 - geometria rotta nel servizio: si salta
            continue
        if g.is_empty:
            continue
        if not g.is_valid:
            g = shapely.make_valid(g)
        p = dict(f.get("properties") or {})
        out.append((g, nome(p, tipo), tipo, attributi(p)))
    return out


def shp_da_zip(zipf: Path, cartella: Path) -> list[Path]:
    """Estrae lo zip (dati non fidati: `scaricatori.estrai_zip`) e rende uguali i nomi dei file di ogni shapefile: lo
    zip degli artt. 138–141 ha `.shp` minuscolo e `.dbf`/`.prj` con le maiuscole, e su Linux pyogrio non legge gli
    attributi né il sistema di riferimento (prova del 18/12/2026)."""
    from ..scaricatori import estrai_zip
    estrai_zip(zipf, cartella)
    out = []
    for shp in sorted(Path(cartella).rglob("*")):
        if shp.suffix.lower() != ".shp":
            continue
        for f in shp.parent.iterdir():
            if f != shp and f.stem.lower() == shp.stem.lower() and f.stem != shp.stem:
                f.rename(shp.parent / f"{shp.stem}{f.suffix.lower()}")
        out.append(shp)
    if not out:
        raise RuntimeError(f"{zipf.name}: nessuno shapefile nello zip")
    return out


def righe_zip(percorso: str, tipo: str, tmp: Path, c=None, bbox=None, semplifica_m: float = 0.0) -> list[tuple]:
    """Righe di uno zip della tav. P2 (shapefile in EPSG:32632 o 3044, riproiettato in EPSG:4326 da leggi_vettoriale)."""
    from ..scaricatori import leggi_vettoriale, scarica_file
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    zipf = tmp / Path(percorso).name
    scarica_file(f"{DATIGEO}/{percorso}", zipf, c)
    out = []
    for shp in shp_da_zip(zipf, tmp / ("x_" + zipf.stem)):
        bb = _bbox_nel_file(shp, bbox) if bbox else None
        try:
            righe = [(g, nome_elemento(a, tipo), tipo, attributi_elemento(a))
                     for g, a in leggi_vettoriale(shp, semplifica_m=semplifica_m, bbox=bb)]
        except UnicodeDecodeError:
            # zip vecchi senza .cpg con il .dbf in Latin-1 (ghiacciai, 18/12/2026): si dichiara la codifica e si rilegge
            shp.with_suffix(".cpg").write_text("ISO-8859-1", encoding="ascii")
            righe = [(g, nome_elemento(a, tipo), tipo, attributi_elemento(a))
                     for g, a in leggi_vettoriale(shp, semplifica_m=semplifica_m, bbox=bb)]
        out += righe
    return out


def _bbox_nel_file(shp: Path, bbox):
    """Riquadro lon/lat → riquadro nel sistema dello shapefile (per le prove su un'area piccola)."""
    from pyogrio import read_info
    from pyproj import Transformer
    crs = read_info(shp).get("crs")
    if not crs:
        return None
    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    xs, ys = t.transform([bbox[0], bbox[2], bbox[0], bbox[2]], [bbox[1], bbox[1], bbox[3], bbox[3]])
    return (min(xs), min(ys), max(xs), max(ys))


def righe_fonte(sid: str, tmp: Path, c=None, bbox=None) -> tuple[list, dict]:
    out, usate = [], []
    for tipo_f, rif, tipo in FONTI[sid]:
        if tipo_f == "zip":
            out += righe_zip(rif, tipo, tmp, c, bbox, SEMPLIFICA_BOSCHI_M if sid == "pie_ppr_142_boschi" else 0.0)
            usate.append(f"{DATIGEO}/{rif}")
        else:
            out += righe_geojson(arcgis_geojson(f"{P2_REST}/{rif}", c, bbox), tipo)
            usate.append(f"{P2_REST}/{rif}")
    if not out:
        raise RuntimeError(f"{sid}: nessun elemento")
    return out, {"edizione": "Ppr Piemonte, tav. P2 (aggiornamenti 2021–2026)", "fonti": usate}


# ---------------------------------------------------------------------------------------------- ASCO (siti contaminati)
def attivo_asco(a: dict) -> bool:
    """Procedimento aperto nell'ASCO: STATO_PROC (shapefile) o STATO_PROCEDIMENTO (CSV) = «ATTIVO» (D14: i CONCLUSI no)."""
    for k, v in (a or {}).items():
        if str(k).upper().startswith("STATO_PROC"):
            return str(v or "").strip().upper() == "ATTIVO"
    return False


def righe_asco_da_attributi(elementi) -> tuple[list, int]:
    """(righe dei procedimenti attivi, totale) da coppie (geometria EPSG:4326, attributi) dello shapefile ASCO."""
    out, tutti = [], 0
    for g, a in elementi:
        tutti += 1
        if g is None or g.is_empty or not attivo_asco(a):
            continue
        cod = str(a.get("CODICE_REG") or a.get("CODICE REGIONALE") or "").strip()
        comune = " ".join(str(a.get("COMUNE") or "").split()).title()
        out.append((g, f"{cod} {comune}".strip() or "sito contaminato", "sito_contaminato_attivo",
                    {k: v for k, v in {"codice": cod, "codice_provinciale": a.get("CODICE_PRO"), "comune": comune,
                                       "provincia": a.get("PROV"), "interventi": str(a.get("INTERVENTI") or "")[:160],
                                       "cause": str(a.get("CAUSE") or "")[:160]}.items() if v}))
    return out, tutti


def righe_asco(tmp: Path, c=None, bbox=None) -> tuple[list, dict]:
    from ..scaricatori import leggi_vettoriale, scarica_file
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    zipf = tmp / "ASCO_Anagrafe_Siti_Contaminati.zip"
    scarica_file(ASCO_ZIP, zipf, c)
    shp = shp_da_zip(zipf, tmp / "x_asco")[0]
    out, tutti = righe_asco_da_attributi(leggi_vettoriale(shp, bbox=_bbox_nel_file(shp, bbox) if bbox else None))
    if not out:
        raise RuntimeError("ASCO: nessun procedimento attivo con coordinate")
    return out, {"edizione": "ASCO, anagrafe regionale dei siti contaminati", "punti_totali": tutti,
                 "punti_attivi": len(out), "nota_geometria": "punti del procedimento (senza perimetro), solo ATTIVI"}


# ---------------------------------------------------------------------------------------------- BDTRE: reticolo idrografico
def elemento_idrico_ok(p: dict) -> bool:
    """Tratti del reticolo naturale (el_idr_art «naturale»), esclusi i tratti «fittizio» e «virtuale» (collegamenti
    nei laghi e nelle confluenze): sono le acque della fascia di polizia idraulica (R.D. 523/1904 art. 96 lett. f). I
    canali artificiali hanno regole loro."""
    return (str(p.get("el_idr_art") or "").strip().lower() == "naturale"
            and str(p.get("el_idr_ty") or "").strip().lower() not in ("fittizio", "virtuale"))


def nome_elemento_idrico(p: dict, _tipo: str = "") -> str:
    n = " ".join(str(p.get("nome") or "").split())
    return n if n and n.upper() not in ("S.N.", "SN", "N.D.") else "corso d'acqua senza nome (BDTRE)"


def attributi_elemento_idrico(p: dict) -> dict:
    return {k: p[k] for k in ("uuid", "norm_tipo", "el_idr_liv", "fk_ap", "ordine") if p.get(k) not in (None, "", "N.D.")}


def tessere(riquadro=RIQUADRO_32632, passo: float = TESSERA_M):
    x0, y0, x1, y1 = riquadro
    x = x0
    while x < x1:
        y = y0
        while y < y1:
            yield (x, y, min(x + passo, x1), min(y + passo, y1))
            y += passo
        x += passo


def _wfs_bdtre(c, typename: str, bb: tuple) -> list[dict]:
    p = {"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": typename,
         "bbox": ",".join(f"{v:.1f}" for v in bb) + ",EPSG:32632", "outputFormat": "geojson"}
    for k in range(4):
        try:
            r = c.get(BDTRE_IDRO, params=p)
            r.raise_for_status()
            return r.json().get("features") or []
        except Exception:   # noqa: BLE001 - il servizio a volte chiude la connessione: si riprova
            if k == 3:
                raise
            time.sleep(3 * (k + 1))
    return []


def features_tessera(c, typename: str, bb: tuple, profondita: int = 0) -> list[dict]:
    """Feature di una tessera; se il servizio ne dà il massimo (1.000) la tessera si divide in quattro."""
    fs = _wfs_bdtre(c, typename, bb)
    if len(fs) < MASSIMO_WFS or profondita >= 6:
        return fs
    x0, y0, x1, y1 = bb
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    out = []
    for q in ((x0, y0, xm, ym), (xm, y0, x1, ym), (x0, ym, xm, y1), (xm, ym, x1, y1)):
        out += features_tessera(c, typename, q, profondita + 1)
    return out


def righe_reticolo_da_features(features: list[dict], visti: set | None = None) -> list[tuple]:
    """Righe EPSG:4326 dai tratti in EPSG:32632 della BDTRE (senza doppioni fra le tessere, per uuid)."""
    import numpy as np
    import shapely
    from pyproj import Transformer
    from shapely.geometry import shape
    t = Transformer.from_crs("EPSG:32632", "EPSG:4326", always_xy=True)

    def _in_4326(xy):
        return np.column_stack(t.transform(xy[:, 0], xy[:, 1]))

    visti = visti if visti is not None else set()
    out = []
    for f in features:
        p = f.get("properties") or {}
        u = p.get("uuid") or f.get("id")
        if u in visti or not elemento_idrico_ok(p) or not f.get("geometry"):
            continue
        visti.add(u)
        try:
            g = shapely.transform(shapely.force_2d(shape(f["geometry"])), _in_4326)
        except Exception:   # noqa: BLE001
            continue
        if not g.is_empty:
            out.append((g, nome_elemento_idrico(p), "corso_d_acqua_naturale", attributi_elemento_idrico(p)))
    return out


def righe_reticolo(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(300)
    riquadro = RIQUADRO_32632
    if bbox:
        from pyproj import Transformer
        t = Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
        xs, ys = t.transform([bbox[0], bbox[2]], [bbox[1], bbox[3]])
        riquadro = (min(xs), min(ys), max(xs), max(ys))
    visti: set = set()
    out = []
    for bb in tessere(riquadro):
        out += righe_reticolo_da_features(features_tessera(c, "el_idr", bb), visti)
    if not out:
        raise RuntimeError("BDTRE: nessun tratto del reticolo naturale")
    return out, {"edizione": "BDTRE Piemonte, Elemento idrico (EL_IDR), tratti naturali", "tratti": len(out)}


# ---------------------------------------------------------------------------------------------- scarico (solo host)
def raccogli(tmp: Path, c=None, bbox=None) -> dict:
    r = {sid: (lambda sid=sid, **_k: righe_fonte(sid, tmp, c, bbox)) for sid in FONTI}
    r["pie_siti_contaminati"] = lambda **_k: righe_asco(tmp, c, bbox)
    r["pie_reticolo_polizia_idraulica"] = lambda **_k: righe_reticolo(c, bbox)
    return r


def scarica(dest: Path = DATI, solo: list[str] | None = None, tmp: Path | None = None, bbox=None) -> dict:
    tmp = Path(tmp or TEMPORANEI) / "piemonte"
    tmp.mkdir(parents=True, exist_ok=True)
    return costruisci_tutti(MODULO, raccogli(tmp, client(600), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "pie_siti_contaminati": "Procedimenti ATTIVI dell'anagrafe regionale ASCO come PUNTI: il perimetro del sito e la "
                            "distanza di 100 m della L.R. 15/2026 art. 4 c. 1 lett. b vanno verificati con il Comune o "
                            "con la Regione.",
    "pie_reticolo_polizia_idraulica": "Fascia di 10 m dall'asse dei corsi d'acqua naturali della BDTRE (scala 1:10.000): "
                                      "la distanza vera si misura dal ciglio di sponda o dal piede dell'argine e i "
                                      "regolamenti comunali possono fissarne altre; verificare con il Settore tecnico "
                                      "regionale (polizia idraulica) e l'AIPo sui corsi d'acqua di sua competenza.",
    "pie_ppr_142_usi_civici": "Punti indicativi del Ppr (uno per toponimo): l'assenza non prova che il terreno sia "
                              "libero da usi civici; serve l'attestazione del Comune.",
}


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti con le note; per i siti contaminati anche `fasce` (100 m della L.R. 15/2026, regola pie_4b_asco_100)."""
    from .toscana import distanze_regole, fasce
    dati = Path(ctx.get("dati") or DATI)
    out = valuta_regione(MODULO, terreno, ctx)
    for e in out:
        sid = e.get("strato")
        if e.get("pertinente") is False or e.get("esito") == "non_disponibile":
            continue
        if sid == "pie_siti_contaminati":
            dist = sorted(set(distanze_regole(sid)) | {100.0, 150.0, 300.0, 500.0})
            try:
                el = cerca(dati / f"{sid}.sqlite", bbox_allargato(terreno, max(dist) + 10))
                e["fasce"] = fasce(terreno, el, dist)
            except Exception:   # noqa: BLE001 - senza fasce la regola ripiega sulla distanza minima
                log.exception("%s: fasce non calcolate", sid)
        if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(sid):
            e["nota"] = ((e.get("nota") or "") + " " + NOTE[sid]).strip()
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.piemonte")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--tmp", type=Path, default=None)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None, help="lon0 lat0 lon1 lat1 (prove su un'area piccola)")
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, x.tmp, x.bbox), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
