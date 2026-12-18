"""Lazio (18/12/2026, agente `centro`): PTPR (beni paesaggistici della Tavola B), acque pubbliche per la fascia di
polizia idraulica, elettrodotti della carta tecnica (DBGT).

Fonte unica: GeoNode/GeoServer del Geoportale della Regione Lazio, https://geoportale.regione.lazio.it/geoserver/ows
(WFS, 254 strati il 18/12/2026). Licenza: nei metadati GeoNode di ogni strato «license: not_specified» con il vincolo
d'uso «Unico vincolo: nominare la fonte del dato» e l'attribuzione «Regione Lazio» (letti dall'API
`/api/v2/datasets?filter{alternate}=geonode:<strato>`). Decisione di Paolo del 18/12/2026: il vincolo d'uso basta, gli
strati sono `mostrabile = true` con l'attribuzione «Regione Lazio – Geoportale regionale, …» (licenza nel registro:
«unico vincolo d'uso citare la fonte»).

Coordinate: il GeoServer arrotonda le uscite a 4 decimali; in EPSG:4326 sono ~10 m, troppo per una fascia di 10 m. Si
chiede EPSG:25833 (0,1 mm) e si trasforma qui.

| id                        | strati WFS (geonode:…)                                                   | sostituisce |
|---------------------------|--------------------------------------------------------------------------|-------------|
| lzo_ptpr_136              | ex_1497_ab, ptpr_tavola_b_ex_1497_cd_…, aree_tutela_dm_…                  | paesaggio_136 |
| lzo_ptpr_142_acque        | costa_mare, costa_laghi, acque_pubbliche_rispetto_ok                     | paesaggio_142_acque |
| lzo_ptpr_142_montagne     | altimetria_1200                                                          | paesaggio_142_montagne |
| lzo_ptpr_142_boschi       | boschi                                                                   | paesaggio_142_boschi |
| lzo_ptpr_142_usi_civici   | usi_civici                                                               | paesaggio_142_usi_civici |
| lzo_ptpr_142_umide        | zone_umide                                                               | paesaggio_142_umide |
| lzo_ptpr_142_archeo       | aree_archeologiche, decreti_archeologici, rispetto_punti_archeologici, rispetto_linee_archeologiche | paesaggio_142_archeo |
| lzo_ptpr_134c             | beni identitari tipizzati (art. 134 c. 1 lett. c): centri storici e fascia di 150 m, borghi, beni rurali e fascia, punti e linee archeologiche tipizzate (fasce), geomorfologici tipizzati e fascia, canali delle bonifiche, agro identitario | – |
| lzo_acque_pubbliche       | acque_pubbliche0 (linee delle acque pubbliche della Tavola B, R.D. 1775/1933) | `reticolo_polizia_idraulica` dopo l'unione |
| lzo_dbgt_elettrodotti     | web_070301_tr_ele_l (DBGT 2014, «Tratto di linea della rete elettrica», 451.678 tratti, senza tensione) | – |

Non trovati (Allegato 2): cartografia delle aree idonee (nessuna legge regionale approvata il 18/12/2026), vincolo
idrogeologico, anagrafe dei siti contaminati.

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.lazio
    python -m fv_vincoli.regioni.lazio scarica [--dest DIR] [--solo lzo_ptpr_136 …] [--bbox lon_min lat_min lon_max lat_max]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import httpx

from .. import DATI
from . import client, costruisci_tutti, scegli, valuta as valuta_regione, wfs_typenames

log = logging.getLogger(__name__)
MODULO = "regioni.lazio"
REGIONE = "Lazio"
WFS = "https://geoportale.regione.lazio.it/geoserver/ows"
SRS = "EPSG:25833"

# id → [(typeName del GetCapabilities del 18/12/2026, parole chiave di ripiego nel titolo, tipo leggibile)]
FONTI = {
    "lzo_ptpr_136": [
        ("geonode:ex_1497_ab", ["Tavola B", "1497 ab"], "art. 136 c. 1 lett. a, b – beni singoli (ex L. 1497/1939)"),
        ("geonode:ptpr_tavola_b_ex_1497_cd_468ef73f428b4e868f9cac53359eee08cc922", ["ex_1497_cd"],
         "art. 136 c. 1 lett. c, d – complessi e bellezze panoramiche (ex L. 1497/1939)"),
        ("geonode:aree_tutela_dm_fd22c2897b182a1944d55df59668c635", ["aree_tutela_dm"],
         "art. 136 – dichiarazioni di notevole interesse pubblico (D.M.)")],
    "lzo_ptpr_142_acque": [
        ("geonode:costa_mare", ["Tavola B", "Costa mare"], "art. 142 c. 1 lett. a – costa del mare (300 m)"),
        ("geonode:costa_laghi", ["Tavola B", "Costa laghi"], "art. 142 c. 1 lett. b – costa dei laghi (300 m)"),
        ("geonode:acque_pubbliche_rispetto_ok", ["Acque pubbliche rispetto"],
         "art. 142 c. 1 lett. c – fasce di 150 m dalle acque pubbliche")],
    "lzo_ptpr_142_montagne": [("geonode:altimetria_1200", ["Altimetria 1200"],
                               "art. 142 c. 1 lett. d – montagne oltre 1.200 m")],
    "lzo_ptpr_142_boschi": [("geonode:boschi", ["Tavola B", "Boschi"], "art. 142 c. 1 lett. g – boschi")],
    "lzo_ptpr_142_usi_civici": [("geonode:usi_civici", ["Tavola B", "Usi civici"],
                                 "art. 142 c. 1 lett. h – usi civici (accertati)")],
    "lzo_ptpr_142_umide": [("geonode:zone_umide", ["Tavola B", "Zone umide"], "art. 142 c. 1 lett. i – zone umide")],
    "lzo_ptpr_142_archeo": [
        ("geonode:aree_archeologiche", ["Tavola B", "Aree archeologiche"], "art. 142 c. 1 lett. m – aree archeologiche"),
        ("geonode:decreti_archeologici", ["Decreti archeologici"], "art. 142 c. 1 lett. m – aree con decreto"),
        ("geonode:rispetto_punti_archeologici", ["Rispetto punti archeologici"],
         "art. 142 c. 1 lett. m – fascia dei punti archeologici"),
        ("geonode:rispetto_linee_archeologiche", ["Rispetto linee archeologiche"],
         "art. 142 c. 1 lett. m – fascia delle linee archeologiche")],
    "lzo_ptpr_134c": [
        ("geonode:centri_storici", ["Centri storici"], "art. 134 c. 1 lett. c – insediamenti urbani storici"),
        ("geonode:centri_storici_rispetto_150", ["Centri storici rispetto 150"],
         "art. 134 c. 1 lett. c – fascia di 150 m dai centri storici"),
        ("geonode:borghi_identitari", ["Borghi identitari"], "art. 134 c. 1 lett. c – borghi dell'architettura rurale"),
        ("geonode:rurali_identitari", ["Rurali identitari"], "art. 134 c. 1 lett. c – beni singoli dell'architettura rurale"),
        ("geonode:rispetto_rurali", ["Rispetto rurali"], "art. 134 c. 1 lett. c – fascia dei beni rurali"),
        ("geonode:rispetto_punti_archeologici_tipizzati", ["punti archeologici tipizzati"],
         "art. 134 c. 1 lett. c – fascia dei beni puntuali archeologici tipizzati"),
        ("geonode:rispetto_linee_archeologiche_tipizzate", ["linee archeologiche tipizzate"],
         "art. 134 c. 1 lett. c – fascia dei beni lineari archeologici tipizzati"),
        ("geonode:geomorfologici_tipizzati", ["Geomorfologici tipizzati"],
         "art. 134 c. 1 lett. c – beni geomorfologici e carsici"),
        ("geonode:rispetto_geomorfologia", ["Rispetto geomorfologia"], "art. 134 c. 1 lett. c – fascia dei beni geomorfologici"),
        ("geonode:canali_bonifiche", ["Canali bonifiche"], "art. 134 c. 1 lett. c – canali delle bonifiche agrarie"),
        ("geonode:agro_identitario", ["Agro identitario"], "art. 134 c. 1 lett. c – agro romano identitario")],
    "lzo_acque_pubbliche": [("geonode:acque_pubbliche0", ["Tavola B", "Acque pubbliche"],
                             "acqua pubblica (Tavola B del PTPR, elenchi del R.D. 1775/1933)")],
    "lzo_dbgt_elettrodotti": [("geonode:web_070301_tr_ele_l", ["rete elettrica"],
                               "linea elettrica (carta tecnica DBGT 2014)")],
}
LINEE = {"lzo_acque_pubbliche", "lzo_dbgt_elettrodotti"}
PAGINA = {"lzo_dbgt_elettrodotti": 10000, "lzo_ptpr_142_boschi": 1000}
CAMPI_NOME = ("nome", "nome_zona", "nome_area", "comune", "comuni", "annotazion", "vincolo", "tipo", "tematismo")
CAMPI_ATTR = ("id_rl", "cod_vinc", "id_mbac", "codvincolo", "disp_tipo", "tipo_disp", "vigenti", "comune", "nome",
              "bufferdist", "buff_dist", "tr_ele_pos")
SEMPLIFICA_M = 0.5            # boschi e acque: vertici fitti; 0,5 m in EPSG:25833 è molto sotto la scala 1:10.000


def _nome(p: dict, tipo: str) -> str:
    pl = {str(k).lower(): v for k, v in p.items()}
    for k in CAMPI_NOME:
        v = pl.get(k)
        if v not in (None, "", " "):
            return f"{tipo}: {' '.join(str(v).split())[:120]}"
    return tipo


def _attributi(p: dict) -> dict:
    pl = {str(k).lower(): v for k, v in p.items()}
    return {k: pl[k] for k in CAMPI_ATTR if pl.get(k) not in (None, "") and isinstance(pl[k], (str, int, float))}


def righe_da_pagina(features: list[dict], tipo: str, nome_wfs: str, linee: bool = False,
                    semplifica_m: float = 0.0) -> list[tuple]:
    """Feature GeoJSON in EPSG:25833 → (geom 4326, nome, tipo, attributi). Poligoni (o linee con `linee=True`)."""
    import shapely
    from shapely.geometry import shape
    from ..scaricatori import in_4326, ripara_array, solo_poligoni
    geoms, props = [], []
    for f in features:
        if not f.get("geometry"):
            continue
        try:
            g = shapely.force_2d(shape(f["geometry"]))
        except Exception:   # noqa: BLE001
            continue
        if g.is_empty:
            continue
        if linee and g.geom_type not in ("LineString", "MultiLineString"):
            continue
        if not linee and g.geom_type not in ("Polygon", "MultiPolygon"):
            continue
        geoms.append(g)
        props.append(f.get("properties") or {})
    if not geoms:
        return []
    import numpy as np
    arr = np.asarray(geoms, dtype=object)
    if not linee:
        arr = ripara_array(arr)
    if semplifica_m:
        arr = shapely.simplify(arr, semplifica_m, preserve_topology=True)
    arr = in_4326(arr, SRS)
    out = []
    for g, p in zip(arr, props):
        if not linee:
            g = solo_poligoni(g)
        if g is None or g.is_empty:
            continue
        out.append((g, _nome(p, tipo), nome_wfs.split(":")[-1], _attributi(p)))
    return out


def pagine_wfs(typename: str, c, bbox=None, pagina: int = 2000):
    """Feature di uno strato a pagine (`maxFeatures` + `startIndex`, come `regioni.wfs_features_a_pagine`), in
    EPSG:25833; `bbox` in lon/lat. Il conteggio finale si confronta con `totalFeatures` nell'uscita del comando."""
    inizio = 0
    while True:
        p = {"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": typename,
             "outputFormat": "application/json", "srsName": SRS, "maxFeatures": str(pagina), "startIndex": str(inizio)}
        if bbox:
            p["bbox"] = ",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4326"
        for tentativo in range(4):
            try:
                r = c.get(WFS, params=p)
                r.raise_for_status()
                d = r.json()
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


def righe_fonte(sid: str, c=None, bbox=None, capabilities: list | None = None) -> tuple[list, dict]:
    c = c or client(600)
    caps = capabilities if capabilities is not None else wfs_typenames(WFS, c)
    out, usati, mancanti = [], [], []
    for nome, parole, tipo in FONTI[sid]:
        scelti = scegli(caps, [nome], parole)[:1]
        if not scelti:
            mancanti.append(nome)
            continue
        usati.append(scelti[0])
        sempl = SEMPLIFICA_M if sid in ("lzo_ptpr_142_boschi", "lzo_ptpr_142_acque") else 0.0
        for fs in pagine_wfs(scelti[0], c, bbox, PAGINA.get(sid, 2000)):
            out += righe_da_pagina(fs, tipo, scelti[0], linee=sid in LINEE, semplifica_m=sempl)
    if not usati:
        raise RuntimeError(f"{sid}: nessuno strato trovato nel GetCapabilities ({len(caps)} strati)")
    if mancanti:
        log.warning("%s: strati non trovati: %s", sid, ", ".join(mancanti))
    return out, {"typenames": usati, "mancanti": mancanti or None, "edizione": "Geoportale Regione Lazio (GeoNode)"}


def raccogli(c=None, bbox=None) -> dict:
    stato: dict = {}

    def caps():
        if "caps" not in stato:
            stato["caps"] = wfs_typenames(WFS, c)
        return stato["caps"]

    return {sid: (lambda sid=sid, **_k: righe_fonte(sid, c, bbox, caps())) for sid in FONTI}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica

NOTE = {
    "lzo_ptpr_142_usi_civici": "Usi civici accertati nella Tavola B del PTPR: carta incompleta, serve il certificato del "
                               "Comune o del Commissario per gli usi civici.",
    "lzo_acque_pubbliche": "Acque pubbliche della Tavola B del PTPR (elenchi del R.D. 1775/1933): la fascia di 10 m si "
                           "misura dal ciglio della sponda o dal piede dell'argine; decide l'Area regionale competente "
                           "per il demanio idrico (o il Consorzio di bonifica per i canali).",
    "lzo_dbgt_elettrodotti": "Linee elettriche della carta tecnica regionale 2014 (DBGT), senza tensione né proprietario: "
                             "distanze di prima approssimazione (DPA) da chiedere al gestore della rete.",
}


def valuta(terreno, ctx: dict) -> list[dict]:
    out = valuta_regione(MODULO, terreno, ctx)
    for e in out:
        if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(e.get("strato")):
            e["nota"] = ((e.get("nota") or "") + " " + NOTE[e["strato"]]).strip()
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.lazio")
    a.add_argument("comando", choices=("scarica", "costruisci", "capabilities"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if x.comando == "capabilities":
        caps = wfs_typenames(WFS, client(120))
        out = {sid: [scegli(caps, [n], p)[:1] for n, p, _t in f] for sid, f in FONTI.items()}
    else:
        out = scarica(x.dest, x.solo, x.bbox)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
