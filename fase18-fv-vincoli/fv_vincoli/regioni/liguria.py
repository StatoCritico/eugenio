"""Liguria (18/12/2026, agente nord-ovest): ricognizione dei beni paesaggistici per il piano paesaggistico in
elaborazione, PTCP (assetto insediativo), anagrafe dei siti da bonificare, SIN/SIR, reticolo idrografico regionale
(polizia idraulica), elettrodotti della Carta tecnica regionale e cartografie delle aree idonee della L.R. 12/2026.

Fonte unica: GeoServer della Regione Liguria (`https://geoservizi.regione.liguria.it/geoserver/M<mappa>/wfs`, una
cartella per mappa del Repertorio cartografico), WFS 1.0.0 in GeoJSON EPSG:4326, a pagine (`startIndex`: il server dà
al più 5.000 elementi per richiesta). Licenza **CC BY 4.0** letta il 18/12/2026 nel metadato di ogni mappa
(`https://srvcarto.regione.liguria.it/geoservices/REST/metadata/scheda_xml/<mappa>`, campo otherConstraints «Creative
Commons Attribuzione 4.0 Internazionale (CC BY 4.0)»; per le mappe 1237, 2255, 2542 anche nel catalogo RNDT).

| id                          | mappa:strato                                   | cosa                                                  | sostituisce |
|-----------------------------|------------------------------------------------|-------------------------------------------------------|-------------|
| lig_ppr_136                 | M2109: L7094, L7095, L7096                     | PPR (in elaborazione) – vincoli per decreto art. 136  | paesaggio_136 |
| lig_ppr_142_acque           | M2303: L8604, L8606, L8605, L9931              | analisi paesaggistiche: costa 300 m, laghi e fasce, fiumi vincolati 150 m | paesaggio_142_acque |
| lig_ppr_142_montagne        | M2303: L8608                                   | montagne oltre 1.200 m                                | paesaggio_142_montagne |
| lig_ppr_142_boschi          | M2303: L8610                                   | boschi (dall'uso del suolo)                           | paesaggio_142_boschi |
| lig_ppr_142_parchi          | M2303: L8609                                   | parchi e riserve                                      | – |
| lig_ptcp_conservazione      | M1461: L3712, regimi «CE»                       | PTCP 1990, assetto insediativo, regime di Conservazione (ANI-CE, IS-CE, NI-CE, ID-CE) | – |
| lig_ptcp_mantenimento       | M1461: L3712, «ANI MA» e «IS MA CPA»            | aree non insediate a regime di Mantenimento e corridoi paesistico-ambientali | – |
| lig_siti_contaminati        | M2255: L8849, L8852 (punti), L8855, L8853 (perimetri) | siti con superamento delle CSR o con progetto di bonifica approvato, non certificati (D14) | siti_bonifica |
| lig_sin                     | M2255: L9118, L9119                            | perimetri dei SIN e dei SIR                           | sin |
| lig_reticolo_polizia_idraulica | M2542: L9857, L10162, L9858                 | reticolo idrografico DGR 1280/2023 (anche ibrido e tombinato), fascia di 10 m | reticolo_polizia_idraulica |
| lig_ctr_elettrodotti        | M1237: L3204                                   | CTR 1:5000 2007–2013, tratte di linea elettrica (AT, ≥ 30 kV) | – |
| lig_aree_crisi_industriale  | M2727: L10713                                  | aree di crisi industriale complessa (L.R. 12/2026 art. 3 c. 1 lett. a n. 1.2) | – |
| lig_zls                     | M2675: L10500, L10501; M2749: L10868–L10873    | zone logistiche semplificate di Genova, Vado Ligure, La Spezia (n. 1.4) | – |
| lig_cave_esercizio          | M2156: L7709 (regime «Ca», non «inattive»)     | cave in esercizio del Piano delle attività estrattive (n. 1.3) | – |

Non scaricati (nessun dato aperto o licenza): vincolo idrogeologico (nessuna mappa nel Repertorio: Allegato 2, voce
`lig_vincolo_idrogeologico`), ZLS di Savona «fase 2» (M2678, in istruttoria: non vigente).

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.liguria
    python -m fv_vincoli.regioni.liguria scarica [--dest DIR] [--solo id …] [--bbox lon0 lat0 lon1 lat1]
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

from .. import DATI
from ..archivio import bbox_allargato, cerca
from . import client, costruisci_tutti, valuta as valuta_regione
from .piemonte import righe_geojson

log = logging.getLogger(__name__)
MODULO = "regioni.liguria"
REGIONE = "Liguria"
GEOSERVER = "https://geoservizi.regione.liguria.it/geoserver"
METADATO = "https://srvcarto.regione.liguria.it/geoservices/REST/metadata/scheda_xml"
PAGINA = 1000


def url_wfs(mappa: int) -> str:
    return f"{GEOSERVER}/M{mappa}/wfs"


# id → [(mappa, strato, tipo leggibile)]
FONTI = {
    "lig_ppr_136": [(2109, "L7094", "art. 136 – bellezza d'insieme"), (2109, "L7095", "art. 136 – bellezza individua"),
                    (2109, "L7096", "art. 136 – bellezza individua (punto)")],
    "lig_ppr_142_acque": [(2303, "L8604", "art. 142 c. 1 lett. a – territori costieri (300 m)"),
                          (2303, "L8606", "art. 142 c. 1 lett. b – lago"),
                          (2303, "L8605", "art. 142 c. 1 lett. b – fascia di 300 m dei laghi"),
                          (2303, "L9931", "art. 142 c. 1 lett. c – fascia di 150 m dei fiumi vincolati")],
    "lig_ppr_142_montagne": [(2303, "L8608", "art. 142 c. 1 lett. d – montagna oltre 1.200 m")],
    "lig_ppr_142_boschi": [(2303, "L8610", "art. 142 c. 1 lett. g – bosco (dall'uso del suolo)")],
    "lig_ppr_142_parchi": [(2303, "L8609", "art. 142 c. 1 lett. f – parco o riserva")],
    "lig_ptcp_conservazione": [(1461, "L3712", "PTCP – regime di Conservazione")],
    "lig_ptcp_mantenimento": [(1461, "L3712", "PTCP – regime di Mantenimento")],
    "lig_siti_contaminati": [(2255, "L8849", "sito con superamento delle CSR"), (2255, "L8852", "sito con progetto di bonifica"),
                             (2255, "L8855", "perimetro di sito con superamento delle CSR"),
                             (2255, "L8853", "perimetro di sito con progetto di bonifica")],
    "lig_sin": [(2255, "L9118", "SIN"), (2255, "L9119", "SIR")],
    "lig_reticolo_polizia_idraulica": [(2542, "L9857", "corso d'acqua"), (2542, "L10162", "corso d'acqua (tratto ibrido)"),
                                       (2542, "L9858", "corso d'acqua tombinato")],
    "lig_ctr_elettrodotti": [(1237, "L3204", "linea elettrica")],
    "lig_aree_crisi_industriale": [(2727, "L10713", "area di crisi industriale complessa")],
    "lig_zls": [(2675, "L10500", "ZLS Porto e retroporto di Genova"), (2675, "L10501", "ZLS Vado Ligure")]
               + [(2749, f"L{n}", "ZLS Porto e retroporto della Spezia") for n in range(10868, 10874)],
    "lig_cave_esercizio": [(2156, "L7709", "cava a cielo aperto in esercizio")],
}


# ---------------------------------------------------------------------------------------------- nomi e filtri
def _p(p: dict) -> dict:
    return {str(k).lower(): v for k, v in (p or {}).items()}


def _testo(v, n: int = 140) -> str:
    return " ".join(str(v or "").split())[:n]


def nome(sid: str, tipo: str, p: dict) -> str:
    q = _p(p)
    if sid == "lig_ppr_136":
        return f"{tipo}: {q.get('cod_vin') or ''} {_testo(q.get('ogg_vin'), 120)}".strip(": ")
    if sid in ("lig_ptcp_conservazione", "lig_ptcp_mantenimento"):
        return f"PTCP {q.get('comprn') or ''} – {_testo(q.get('descrizione'), 100)}"
    if sid == "lig_siti_contaminati":
        cod = q.get("numordineregionale") or q.get("anagrafe") or q.get("codice") or ""
        return f"{tipo}: {cod} {_testo(q.get('denominazionesito'), 100)}".strip()
    if sid == "lig_sin":
        return f"{tipo} {_testo(q.get('nome'))}".strip()
    if sid == "lig_reticolo_polizia_idraulica":
        return _testo(q.get("denominazione")) or f"{tipo} senza nome"
    if sid == "lig_ctr_elettrodotti":
        return f"{tipo}: {_testo(q.get('def_tipo'), 80)}".strip(": ")
    if sid == "lig_aree_crisi_industriale":
        return f"{tipo}: {_testo(q.get('nome_comune'))}"
    if sid == "lig_zls":
        return f"{tipo}" + (f": {_testo(q.get('name'))}" if q.get("name") else "")
    if sid == "lig_cave_esercizio":
        return f"{tipo}: {_testo(q.get('cava')) or _testo(q.get('localita'))} ({_testo(q.get('comune'))})"
    d = _testo(q.get("descr") or q.get("nome") or q.get("denominazione"), 100)
    return f"{tipo}" + (f": {d}" if d and not d.startswith(("lettera", "b)", "a)")) else "")


CAMPI = {"lig_ppr_136": ("cod_vin", "tipo_decreto", "data_decr", "doc_decreto"),
         "lig_ptcp_conservazione": ("comprn", "num_tav", "appr_zona", "data_agg"),
         "lig_ptcp_mantenimento": ("comprn", "num_tav", "appr_zona", "data_agg"),
         "lig_siti_contaminati": ("numordineregionale", "anagrafe", "comune", "descrtiposito", "tipoiter", "statoattivita", "matriceambientale"),
         "lig_reticolo_polizia_idraulica": ("id", "desc_liv_eidr", "desc_art_eidr", "cod_strhle"),
         "lig_ctr_elettrodotti": ("tensione", "def_posizione"),
         "lig_aree_crisi_industriale": ("atto_liguria", "atto_ministero", "codice_comune"),
         "lig_zls": ("normativa", "copertura_zls", "descriptio", "fase"),
         "lig_cave_esercizio": ("scheda_n", "regime_nor", "data_appr", "comune")}


def attributi(sid: str, p: dict) -> dict:
    q = _p(p)
    return {k: _testo(q[k], 200) for k in CAMPI.get(sid, ()) if q.get(k) not in (None, "", " ")}


def regime_ptcp(p: dict) -> str:
    return " ".join(str(_p(p).get("comprn") or "").upper().split())


def tieni(sid: str, strato: str, p: dict) -> bool:
    """Filtri per strato: regimi del PTCP, siti non certificati, cave non inattive."""
    q = _p(p)
    if sid == "lig_ptcp_conservazione":
        return bool(re.search(r"\bCE\b", regime_ptcp(p)))
    if sid == "lig_ptcp_mantenimento":
        r = regime_ptcp(p)
        return r == "ANI MA" or r.startswith("IS MA CPA")
    if sid == "lig_siti_contaminati" and strato in ("L8849", "L8852"):
        return str(q.get("sitocertificato") or "0").strip() in ("0", "", "None", "False", "false")
    if sid == "lig_cave_esercizio":
        return str(q.get("regime_nor") or "").strip().upper() == "CA" and "inattiv" not in str(q.get("norma") or "").lower()
    return True


# ---------------------------------------------------------------------------------------------- scarico (solo host)
def pagine(url: str, typename: str, c, bbox=None, pagina: int = PAGINA):
    """Feature del WFS a pagine (`maxFeatures` + `startIndex`). Il riquadro lon/lat porta il sistema in coda
    («…,EPSG:4326»): senza, il GeoServer della Liguria lo legge nel sistema dei dati (EPSG:3003) e non trova niente
    (prova del 18/12/2026); per questo non si usa `regioni.wfs_features_a_pagine`."""
    import time
    import httpx
    from ..scaricatori import geojson_wfs
    inizio = 0
    while True:
        extra = {"maxFeatures": str(pagina), "startIndex": str(inizio)}
        if bbox:
            extra["bbox"] = ",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4326"
        for tentativo in range(4):
            try:
                d = geojson_wfs(url, typename, c, extra=extra)
                break
            except (httpx.TransportError, httpx.HTTPStatusError, ValueError):
                if tentativo == 3:
                    raise
                time.sleep(5 * (tentativo + 1))
        fs = d.get("features") or []
        if not fs:
            return
        yield fs
        inizio += len(fs)
        tot = d.get("totalFeatures")
        if len(fs) < pagina or (isinstance(tot, int) and inizio >= tot):
            return


def righe_fonte(sid: str, c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(600)
    out, usati = [], []
    punti_aperti: set = set()
    for mappa, strato, tipo in FONTI[sid]:
        tn = f"M{mappa}:{strato}"
        usati.append(tn)
        for fs in pagine(url_wfs(mappa), tn, c, bbox):
            fs = [f for f in fs if tieni(sid, strato, f.get("properties") or {})]
            if sid == "lig_siti_contaminati":
                if strato in ("L8849", "L8852"):
                    punti_aperti.update(str(_p(f.get("properties")).get("numordineregionale") or "") for f in fs)
                else:   # perimetri: solo dei siti aperti fra i punti (i certificati hanno ancora il perimetro)
                    fs = [f for f in fs if str(_p(f.get("properties")).get("anagrafe") or "") in punti_aperti]
            out += righe_geojson(fs, tipo, nome=lambda p, t, sid=sid: nome(sid, t, p),
                                 attributi=lambda p, sid=sid: attributi(sid, p))
    if not out:
        raise RuntimeError(f"{sid}: nessun elemento")
    return out, {"edizione": "Regione Liguria, Repertorio cartografico (GeoServer)", "typenames": usati,
                 "metadato": f"{METADATO}/{FONTI[sid][0][0]}"}


def raccogli(c=None, bbox=None) -> dict:
    return {sid: (lambda sid=sid, **_k: righe_fonte(sid, c, bbox)) for sid in FONTI}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "lig_ppr_136": "Ricognizione dei vincoli per decreto preparata per il piano paesaggistico in elaborazione con il "
                   "Ministero: fa fede il decreto di vincolo.",
    "lig_ptcp_conservazione": "PTCP del 1990, assetto insediativo: nel regime di Conservazione le norme del piano non "
                              "ammettono nuovi interventi che alterino i caratteri dell'area; verificare con il Comune "
                              "e la Regione (eventuali varianti al PTCP).",
    "lig_ptcp_mantenimento": "PTCP del 1990, assetto insediativo: aree non insediate a regime di Mantenimento o corridoi "
                             "paesistico-ambientali; un impianto va verificato con le norme del piano.",
    "lig_siti_contaminati": "Anagrafe regionale dei siti da bonificare: siti con superamento delle CSR o con progetto "
                            "di bonifica approvato e non ancora certificati (perimetri amministrativi dove ci sono).",
    "lig_reticolo_polizia_idraulica": "Fascia di 10 m dall'asse del reticolo della DGR 1280/2023 (scala 1:10.000): la "
                                      "distanza vera si misura dal limite dell'alveo e il R.R. 3/2011 e i piani di "
                                      "bacino possono fissare fasce diverse; verificare con la Regione (polizia "
                                      "idraulica).",
    "lig_ctr_elettrodotti": "Tracciato della Carta tecnica regionale 2007–2013 con la DPA indicativa di 46 m: la DPA "
                            "vera la dà il gestore.",
    "lig_aree_crisi_industriale": "Perimetro dell'area di crisi industriale complessa: area idonea per la L.R. 12/2026 "
                                  "fuori dai beni vincolati; nelle zone agricole resta il divieto del FV a terra "
                                  "dell'art. 11-bis c. 2.",
    "lig_zls": "Zona logistica semplificata vigente (Autorità di sistema portuale): area idonea per la L.R. 12/2026.",
    "lig_cave_esercizio": "Cava in esercizio del Piano territoriale delle attività estrattive: idonea «compatibilmente "
                          "con i piani di coltivazione e di ripristino ambientale» (L.R. 12/2026).",
}


def valuta(terreno, ctx: dict) -> list[dict]:
    from .toscana import distanze_regole, fasce
    dati = Path(ctx.get("dati") or DATI)
    out = valuta_regione(MODULO, terreno, ctx)
    for e in out:
        sid = e.get("strato")
        if e.get("pertinente") is False or e.get("esito") == "non_disponibile":
            continue
        if sid == "lig_siti_contaminati":
            dist = sorted(set(distanze_regole(sid)) | {100.0, 150.0, 300.0, 500.0})
            try:
                el = cerca(dati / f"{sid}.sqlite", bbox_allargato(terreno, max(dist) + 10))
                e["fasce"] = fasce(terreno, el, dist)
            except Exception:   # noqa: BLE001
                log.exception("%s: fasce non calcolate", sid)
        if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(sid):
            e["nota"] = ((e.get("nota") or "") + " " + NOTE[sid]).strip()
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.liguria")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None, help="lon0 lat0 lon1 lat1 (prove su un'area piccola)")
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, x.bbox), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
