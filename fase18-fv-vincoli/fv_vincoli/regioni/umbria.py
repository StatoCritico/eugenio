"""Umbria (tappa 3b, 01/12/2026): cartografia regionale delle aree idonee e delle zone di accelerazione.

Fonte: WebGIS «Impianti a Fonti Rinnovabili – Aree di Accelerazione e Aree Idonee» (https://siat.regione.umbria.it/webgisimpfer,
online dal 01/06/2026), redatto «ai fini ricognitivi» per l'art. 3 c. 4 della L.R. Umbria 16/10/2025 n. 7 (mod. L.R. 4/2026).
Le zone di accelerazione vengono dal PRIZAT preadottato (DGR 473/2026), non ancora adottato in via definitiva.

Stato al 01/12/2026 (ricerca: ../../ricerche/T3b_basilicata_puglia_umbria.md):
  * i server della Regione Umbria (siat, umbriageo, dati.regione.umbria.it) non rispondono dal workspace: servizio e
    licenza dei dati del WebGIS NON verificati. Nel registro: licenza «da verificare», `mostrabile = false`;
  * L.R. 7/2025 impugnata (ric. 48/2025: artt. 1 c. 2, 3 c. 1 lett. y e All. A, 4 c. 1, 5 c. 1; ric. 11/2026 sulla
    L.R. 4/2026); udienza pubblica del 17/11/2026, sentenza non ancora depositata al 01/12/2026;
  * cartografia ricognitiva + criteri che dipendono da destinazione urbanistica o titolarità → al più
    «idonea_da_confermare» (regola `umb_cartografia_idonee` in regole_idonee.toml), mai «idonea».

L'adattatore legge un servizio ArcGIS REST (MapServer) o WFS indicato sul server (variabile FV_UMBRIA_URL o --url) e
sceglie gli strati per parole chiave nel nome («idone», «accelera»):
    python -m fv_vincoli.regioni.umbria strati --url https://siat.regione.umbria.it/arcgis/rest/services/…/MapServer
    python -m fv_vincoli.regioni.umbria scarica --url …  [--tipo arcgis|wfs]
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from .. import DATI
from . import (arcgis_features, arcgis_strati, client, costruisci_tutti, norm, righe_da_feature, scegli,
               valuta as valuta_regione, wfs_features, wfs_typenames)

log = logging.getLogger(__name__)
MODULO = "regioni.umbria"
REGIONE = "Umbria"
PAROLE = {"umb_aree_idonee": ["idone"], "umb_zone_accelerazione": ["accelera"]}
ESCLUDI = ("nonidone",)          # «aree non idonee» non sono aree idonee
TIPO = {"umb_aree_idonee": "area idonea (cartografia ricognitiva L.R. 7/2025 art. 3)",
        "umb_zone_accelerazione": "zona di accelerazione terrestre (PRIZAT preadottato, DGR 473/2026)"}


def _gruppo(s: dict) -> bool:
    """Gruppo di strati: «Group Layer» in `/layers`, o `subLayerIds` presente (anche vuoto: i gruppi ancora senza dati
    del WebGIS umbro, es. «Art. 3 c.1 lett. h)», hanno `[]`)."""
    if s.get("type"):
        return s["type"] == "Group Layer"
    return s.get("subLayerIds") is not None


def _padre(s: dict):
    """Id del gruppo che contiene lo strato: `parentLayerId` nell'elenco del servizio (`?f=json`), `parentLayer: {id}`
    in `/layers` (07/12/2026: il primo scarico sul server non trovava niente perché cercava solo `parentLayerId`)."""
    if "parentLayerId" in s:
        return s.get("parentLayerId")
    return (s.get("parentLayer") or {}).get("id", -1)


def _percorso(s: dict, per_id: dict) -> list[str]:
    """Nome dello strato e dei gruppi che lo contengono, dal più vicino al più lontano."""
    nomi, visti = [], set()
    while s is not None and s.get("id") not in visti:
        visti.add(s.get("id"))
        nomi.append(str(s.get("name") or ""))
        s = per_id.get(_padre(s))
    return nomi


def _scelti_arcgis(strati: list[dict], parole: list[str]) -> list[dict]:
    """Strati con i dati (non i gruppi) il cui nome **o quello di un gruppo che li contiene** ha le parole chiave.
    (07/12/2026) Nel WebGIS umbro (public/WEBGIS_IMPFER_ETRS89_UTM33N) «idone» e «accelera» stanno solo nei gruppi
    («Aree idonee di cui all'art.11 bis…», «Aree di accelerazione…»); gli strati si chiamano «Aree industriali – ZAT»,
    «Aree Siti Contaminati»… Se c'è un gruppo principale del fotovoltaico si prendono solo i suoi strati (eolico,
    biometano e altri impianti hanno gruppi propri); i doppioni a punti («Centroidi», «Rappresentazione puntuale»)
    restano fuori quando c'è la versione areale."""
    per_id = {s.get("id"): s for s in strati}
    fv = [s for s in strati if _gruppo(s) and _padre(s) in (None, -1) and "fotovolta" in norm(s.get("name"))]
    out = []
    for s in strati:
        if _gruppo(s):
            continue
        percorso = _percorso(s, per_id)
        if fv and norm(percorso[-1]) != norm(fv[0].get("name")):
            continue
        testo = norm(" ".join(percorso))
        if not all(norm(p) in testo for p in parole) or any(x in testo for x in ESCLUDI):
            continue
        if s.get("geometryType") == "esriGeometryPoint" or any(x in norm(s.get("name")) for x in ("centroid", "puntual")):
            continue
        out.append(s)
    return out


def _strati_servizio(url: str, c) -> list[dict]:
    """`/layers` (con geometryType e type), altrimenti l'elenco del servizio."""
    try:
        r = c.get(f"{url.rstrip('/')}/layers", params={"f": "json"})
        r.raise_for_status()
        ll = r.json().get("layers")
        if ll:
            return ll
    except Exception:   # noqa: BLE001
        pass
    return arcgis_strati(url, c)


def _nome(p: dict, tipo: str) -> str:
    pl = {str(k).lower(): v for k, v in p.items()}
    for k in ("lettera", "categoria", "tipologia", "descrizion", "descrizione", "fonte", "tipo", "nome"):
        if pl.get(k) not in (None, "", " "):
            return f"{tipo}: {str(pl[k]).strip()[:120]}"
    return tipo


def righe(sid: str, url: str, tipo_servizio: str = "arcgis", c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(600)
    out, usati = [], []
    if tipo_servizio == "wfs":
        tn = [n for n in scegli(wfs_typenames(url, c), [], PAROLE[sid]) if not any(x in norm(n) for x in ESCLUDI)]
        for n in tn:
            out += righe_da_feature(wfs_features(url, n, c, bbox), lambda p: _nome(p, TIPO[sid]), n.split(":")[-1],
                                    lambda p: {str(k).lower(): v for k, v in p.items() if isinstance(v, (str, int, float))})
            usati.append(n)
    else:
        for s in _scelti_arcgis(_strati_servizio(url, c), PAROLE[sid]):
            f = arcgis_features(f"{url}/{s['id']}", c, bbox=bbox)
            out += righe_da_feature(f, lambda p: _nome(p, TIPO[sid]), s["name"],
                                    lambda p: {str(k).lower(): v for k, v in p.items() if isinstance(v, (str, int, float))})
            usati.append(f"{s['id']} {s['name']}")
    if not usati:
        raise RuntimeError(f"{sid}: nessuno strato con {PAROLE[sid]} nel servizio {url}")
    return out, {"strati_fonte": usati, "servizio": url,
                 "valore": "cartografia ricognitiva (L.R. Umbria 7/2025 art. 3 c. 4)"}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None, url: str | None = None,
            tipo: str = "arcgis") -> dict:
    url = url or os.environ.get("FV_UMBRIA_URL")
    if not url:
        return {"regioni.umbria": "servizio non indicato: FV_UMBRIA_URL o --url (vedi la procedura della tappa 3b)"}
    c = client(600)
    racc = {sid: (lambda sid=sid, **_k: righe(sid, url, tipo, c, bbox)) for sid in PAROLE}
    return costruisci_tutti(MODULO, racc, Path(dest), solo)


costruisci = scarica


NOTA = ("Cartografia regionale «ai fini ricognitivi» (L.R. Umbria 7/2025 art. 3 c. 4; L.R. impugnata, giudizio della "
        "Corte costituzionale pendente): l'idoneità va confermata con il certificato di destinazione urbanistica e la "
        "titolarità dell'area.")


def _note(e: dict, s: dict) -> dict:
    if e.get("esito") in ("interferenza", "fascia", "vicino"):
        e["nota"] = ((e.get("nota") or "") + " " + (NOTA if s["id"] == "umb_aree_idonee" else
                     "Zona di accelerazione del PRIZAT preadottato (DGR 473/2026): non ancora in vigore.")).strip()
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx, _note)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.umbria")
    a.add_argument("comando", choices=("scarica", "costruisci", "strati"))
    a.add_argument("--url", default=os.environ.get("FV_UMBRIA_URL"))
    a.add_argument("--tipo", choices=("arcgis", "wfs"), default="arcgis")
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if x.comando == "strati":
        if not x.url:
            raise SystemExit("serve --url")
        c = client(120)
        out = wfs_typenames(x.url, c) if x.tipo == "wfs" else [(s["id"], s["name"]) for s in arcgis_strati(x.url, c)]
    else:
        out = scarica(x.dest, x.solo, x.bbox, x.url, x.tipo)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
