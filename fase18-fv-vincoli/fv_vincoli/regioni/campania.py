"""Campania (18/12/2026, agente sud-adriatico): strati regionali aperti del Geoportale della Regione Campania.

Fonte: Geoportale della Regione Campania (SIT, UOS SIT/Iter), server ArcGIS `geomaps.regione.campania.it`, indicato
nella pagina «Servizi WMS» del Geoportale (https://sit.regione.campania.it/servizi-wms). Licenza: le note legali del
Geoportale (https://sit.regione.campania.it/note-legali, lette il 18/12/2026) dicono che tutti i contenuti, «testi,
immagini, dati», ove non diversamente specificato, sono del SIT della Regione Campania e sono messi a disposizione con
licenza **CC BY 4.0**; nessuno dei tre servizi qui sotto specifica altro. La pagina dei servizi avverte che le carte
tematiche «potrebbero non essere aggiornate» e sono «ad uso studio non probatorio»: valore ricognitivo.

| id                               | servizio (strato)                                               | effetto           | sostituisce |
|----------------------------------|-----------------------------------------------------------------|-------------------|-------------|
| cam_vincolo_idrogeologico        | server/SIT/Cartografia_Tematica/MapServer/17 (139 poligoni)      | condiziona        | vincolo_idrogeologico |
| cam_reticolo_polizia_idraulica   | server/SIT/Cartografia_Tematica/MapServer/13 (26.010 linee)      | esclude, fascia 10 m (R.D. 523/1904) | reticolo_polizia_idraulica |
| cam_ctr_elettrodotti             | federated/Amministrativo/CTR2020/MapServer/3, `tipo` 25130000 «linea elettrica aerea nuda» e 25130200 «elettrodotti con pali» (~9.900 linee) | segnala | – |

Non presi (vedi la sezione del README e l'Allegato 2): piano paesaggistico (cartella `PPR` del server federato: «Token
Required»), PTR 2008 (sit2.regione.campania.it non risponde), anagrafe e censimento dei siti contaminati (cartella
`ARPAC`: «Token Required»; tabelle solo in PDF), strati «Campania vincoli» su ArcGIS Online (account di Terna, non fonte
regionale: dati di Terna solo per elaborazioni), indici per Comune (vincoli dei PUC, usi civici, cave: solo collegamenti
a documenti, non geometrie).

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.campania [--dest DIR]
    python -m fv_vincoli.regioni.campania scarica [--dest DIR] [--solo cam_…] [--bbox O S E N]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .. import DATI
from . import _get_json, client, costruisci_tutti, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.campania"
REGIONE = "Campania"
SERVER = "https://geomaps.regione.campania.it/server/rest/services"
FEDERATO = "https://geomaps.regione.campania.it/federated/rest/services"
TEMATICA = f"{SERVER}/SIT/Cartografia_Tematica/MapServer"
CTR = f"{FEDERATO}/Amministrativo/CTR2020/MapServer"
TIPI_ELETTRODOTTI = {"25130000": "linea_elettrica_aerea", "25130200": "elettrodotto_con_pali"}

# id → (url dello strato, where, blocco di identificativi per richiesta)
# blocco piccolo per il vincolo idrogeologico: un solo poligono arriva a 255.000 vertici (10 MB di risposta)
FONTI = {
    "cam_vincolo_idrogeologico": (f"{TEMATICA}/17", "1=1", 2),
    "cam_reticolo_polizia_idraulica": (f"{TEMATICA}/13", "1=1", 200),
    "cam_ctr_elettrodotti": (f"{CTR}/3", "tipo IN (" + ",".join(f"'{t}'" for t in TIPI_ELETTRODOTTI) + ")", 200),
}
PASSO_LINEE = 0.05          # le linee lunghe si tagliano sulla griglia di 0,05° (come i poligoni dell'archivio)


# ---------------------------------------------------------------------------------------------- geometrie Esri
def geometria_esri(g: dict):
    """Geometria Esri JSON (anelli, percorsi o punto, già in EPSG:4326) → shapely, o None."""
    from shapely.geometry import LineString, MultiLineString, Point, shape
    from ..scaricatori import anelli_esri
    if not g:
        return None
    if "rings" in g:
        geo = anelli_esri(g["rings"])
        return shape(geo) if geo else None
    if "paths" in g:
        linee = [LineString(p) for p in g["paths"] if len(p) >= 2]
        if not linee:
            return None
        return linee[0] if len(linee) == 1 else MultiLineString(linee)
    if "x" in g and "y" in g and g["x"] is not None:
        return Point(g["x"], g["y"])
    return None


def spezza_linea(g, passo: float = PASSO_LINEE) -> list:
    """Una linea lunga in pezzi dentro le celle della griglia di `passo` gradi (così la ricerca per riquadro resta veloce)."""
    import math
    from shapely.geometry import box
    if g is None or g.is_empty:
        return []
    x0, y0, x1, y1 = g.bounds
    if x1 - x0 <= passo and y1 - y0 <= passo:
        return [g]
    out = []
    for i in range(math.floor(x0 / passo), math.floor(x1 / passo) + 1):
        for j in range(math.floor(y0 / passo), math.floor(y1 / passo) + 1):
            cella = box(i * passo, j * passo, (i + 1) * passo, (j + 1) * passo)
            if not g.intersects(cella):
                continue
            p = g.intersection(cella)
            parti = getattr(p, "geoms", [p])
            out += [x for x in parti if x.geom_type in ("LineString", "MultiLineString") and x.length > 0]
    return out or [g]


# ---------------------------------------------------------------------------------------------- scarico (solo host)
def feature_arcgis(layer_url: str, c=None, where: str = "1=1", bbox: tuple | None = None, blocco: int = 200) -> list[tuple]:
    """[(geometria shapely EPSG:4326, attributi)] di uno strato ArcGIS REST: prima gli identificativi (con il riquadro
    lon/lat se c'è), poi le feature a blocchi di `blocco` identificativi; un blocco rifiutato si divide a metà (come
    `regioni.arcgis_features`, che però non legge le linee)."""
    c = c or client(600)
    p = {"where": where, "returnIdsOnly": "true", "f": "json"}
    if bbox:
        p.update({"geometry": ",".join(f"{v:.6f}" for v in bbox), "geometryType": "esriGeometryEnvelope",
                  "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"})
    ids = sorted(_get_json(c, f"{layer_url}/query", p).get("objectIds") or [])
    q = {"outFields": "*", "outSR": 4326, "returnGeometry": "true", "f": "json"}

    def _blocco(lista: list) -> list[dict]:
        try:
            return _get_json(c, f"{layer_url}/query", {**q, "objectIds": ",".join(map(str, lista))},
                             tentativi=2).get("features") or []
        except RuntimeError:
            if len(lista) > 1:
                m = len(lista) // 2
                return _blocco(lista[:m]) + _blocco(lista[m:])
            raise

    out = []
    for k in range(0, len(ids), blocco):
        for f in _blocco(ids[k:k + blocco]):
            g = geometria_esri(f.get("geometry") or {})
            if g is not None and not g.is_empty:
                out.append((g, f.get("attributes") or {}))
    return out


def _testo(v) -> str:
    return " ".join(str(v or "").split())


def righe_vincolo(feature: list[tuple]) -> list[tuple]:
    from ..archivio import ripara
    out = []
    for g, a in feature:
        g = ripara(g)
        if g is None or g.is_empty:
            continue
        out.append((g, "Vincolo idrogeologico (R.D.L. 3267/1923)", "vincolo_idrogeologico",
                    {"objectid": a.get("OBJECTID")}))
    return out


def righe_reticolo(feature: list[tuple]) -> list[tuple]:
    out = []
    for g, a in feature:
        etichetta, codice = _testo(a.get("ETICHETTA")), _testo(a.get("NOME"))
        nome = etichetta or (f"corso d'acqua {codice}" if codice else "corso d'acqua")
        for pezzo in spezza_linea(g):
            out.append((pezzo, nome, "corso_d_acqua", {"codice": codice} if codice else {}))
    return out


def righe_elettrodotti(feature: list[tuple]) -> list[tuple]:
    out = []
    for g, a in feature:
        t = str(a.get("tipo") or "")
        if t not in TIPI_ELETTRODOTTI:
            continue
        nome = _testo(a.get("descr")) or "linea elettrica aerea"
        for pezzo in spezza_linea(g):
            out.append((pezzo, nome[:1].upper() + nome[1:], TIPI_ELETTRODOTTI[t], {"codice_ctr": t}))
    return out


RIGHE = {"cam_vincolo_idrogeologico": righe_vincolo, "cam_reticolo_polizia_idraulica": righe_reticolo,
         "cam_ctr_elettrodotti": righe_elettrodotti}
EDIZIONE = {"cam_vincolo_idrogeologico": "Geoportale Regione Campania, Cartografia tematica (strato 17)",
            "cam_reticolo_polizia_idraulica": "Geoportale Regione Campania, Cartografia tematica (strato 13)",
            "cam_ctr_elettrodotti": "Carta tecnica regionale CTR 2020, 1:5.000 (DBGT), linee"}


def righe_fonte(sid: str, c=None, bbox=None) -> tuple[list, dict]:
    url, where, blocco = FONTI[sid]
    righe = RIGHE[sid](feature_arcgis(url, c, where, bbox, blocco))
    if not righe:
        raise RuntimeError(f"{sid}: nessun elemento da {url}")
    return righe, {"edizione": EDIZIONE[sid], "servizio": url, "filtro": where}


def raccogli(c=None, bbox=None) -> dict:
    return {sid: (lambda sid=sid, **_k: righe_fonte(sid, c, bbox)) for sid in FONTI}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "cam_vincolo_idrogeologico": "Perimetro del Geoportale della Regione Campania («uso studio non probatorio»): fa fede "
                                 "la cartografia del vincolo presso il Comune o l'ufficio forestale.",
    "cam_reticolo_polizia_idraulica": "Fascia di 10 m misurata dall'asse del corso d'acqua del reticolo regionale: per il "
                                      "R.D. 523/1904 (art. 96 lett. f) si misura dal ciglio della sponda o dal piede "
                                      "dell'argine, quindi può essere più larga; il tracciato va verificato in loco.",
    "cam_ctr_elettrodotti": "Tracciato dalla carta tecnica regionale (CTR 2020), senza la tensione: la distanza di prima "
                            "approssimazione (DPA) e la servitù le dà il gestore della linea.",
}


def _note(e: dict, s: dict) -> dict:
    if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(s["id"]):
        e["nota"] = ((e.get("nota") or "") + " " + NOTE[s["id"]]).strip()
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx, note=_note)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.campania")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None, metavar=("O", "S", "E", "N"))
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, x.bbox), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
