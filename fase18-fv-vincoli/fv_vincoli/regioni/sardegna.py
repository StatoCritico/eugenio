"""Sardegna (18/12/2026, agente isole-sud): beni paesaggistici del PPR, usi civici, vincolo idrogeologico, reticolo
idrografico del PAI (con le fasce di prima salvaguardia dell'art. 30-ter) ed elettrodotti del DBGT dal Geoportale della
Regione Autonoma della Sardegna (GeoServer https://webgis2.regione.sardegna.it/geoserver/dbu/ows, WFS 1.0.0).

Licenza: **CC BY 4.0**. Le note legali del Geoportale (https://www.sardegnageoportale.it/documentazione/notelegali/,
lette il 18/12/2026) pubblicano con CC BY 4.0 i dati di proprietà della Regione il cui metadato dice «Nessuna limitazione
d'uso»; i metadati di ognuno degli strati usati qui (catalogo https://webgis2.regione.sardegna.it/geonetwork, campo
`legalConstraints`, letti il 18/12/2026) dichiarano https://creativecommons.org/licenses/by/4.0. Attribuzione:
«Regione Autonoma della Sardegna – Geoportale (CC BY 4.0)».

| id                          | typeName (workspace «dbu»)                                                    | sostituisce |
|-----------------------------|-------------------------------------------------------------------------------|-------------|
| sar_ppr_136                 | aree_vincolate_ex_art136                                                      | paesaggio_136 |
| sar_ppr_142_acque           | art142_territ_cost_300m_indic, art142_territ_cont_laghi_indic, art142_fascia_150m_fiumi_indic | paesaggio_142_acque |
| sar_ppr_142_montagne        | art142_mont_oltre_1200m_indic                                                 | paesaggio_142_montagne |
| sar_ppr_142_umide           | art142_zone_umide_dpr_448_76_indic                                            | paesaggio_142_umide |
| sar_ppr_142_vulcani         | art142_vulcani_indic                                                          | paesaggio_142_vulcani |
| sar_ppr_142_archeo          | art142_zone_int_arch_indic                                                    | paesaggio_142_archeo |
| sar_usi_civici              | usi_civici_regionali (particelle degli inventari ARGEA, dati indicativi)     | paesaggio_142_usi_civici |
| sar_ppr_143_beni            | benipaesaggisticiexart143_plg, benipaesaggisticiexart143_pts (PPR 2006)       | – |
| sar_vincolo_idrogeologico   | vincolo_idrogeologico_sardegna_rdl_3267_1923 (CFVA)                           | vincolo_idrogeologico |
| sar_reticolo                | elemento_idrico_strahler (reticolo del PAI, ordine di Strahler)               | reticolo_polizia_idraulica |
| sar_pai_fascia_30ter        | idem, fascia `fascia_str` per parte (NTA PAI art. 30-ter)                     | – |
| sar_elettrodotti            | dbgt_10k_22_v05_07_tratto_rete_elettrica (DBGT 10k 2022, con la tensione)     | – |

I boschi (art. 142 lett. g) non sono nel WFS: resta lo strato nazionale. La cartografia della L.R. 20/2024 sulle aree
idonee e non idonee (catalogo: «FER_TOTALE_AREE_IDONEE», «FER_TOTALE_AREE_NON_IDONEE», CC BY 4.0) non è pubblicata nel WFS
e il pacchetto del catalogo (`scaricocartografiaETL/areeTutela/FER/LR_20_del_051224.zip`) rispondeva 404 il 18/12/2026:
nessun archivio, voce nell'Allegato 2. I siti inquinati del PPR 2006 (10 perimetri senza stato del procedimento) non
bastano per la D14 (solo procedimenti aperti): voce nell'Allegato 2.

Gli strati sono in EPSG:3003 o 7791: il WFS li riproietta in EPSG:4326 (`srsName`) e il riquadro delle prove si passa
con il suo sistema (`bbox=…,EPSG:4326`). Paginazione con `maxFeatures` + `startIndex` (GeoServer).

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.sardegna [--dest DIR]
    python -m fv_vincoli.regioni.sardegna scarica [--dest DIR] [--solo sar_ppr_136 …] [--bbox lon_min lat_min lon_max lat_max]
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
from . import client, costruisci_tutti, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.sardegna"
REGIONE = "Sardegna"
WFS = "https://webgis2.regione.sardegna.it/geoserver/dbu/ows"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = "Regione Autonoma della Sardegna – Geoportale (CC BY 4.0)"

# id → ([typeName], tipo leggibile)
FONTI = {
    "sar_ppr_136": (["dbu:aree_vincolate_ex_art136"], "art. 136 – notevole interesse pubblico"),
    "sar_ppr_142_acque": (["dbu:art142_territ_cost_300m_indic", "dbu:art142_territ_cont_laghi_indic",
                           "dbu:art142_fascia_150m_fiumi_indic"], "art. 142 c. 1 lett. a, b, c – costa, laghi, fiumi"),
    "sar_ppr_142_montagne": (["dbu:art142_mont_oltre_1200m_indic"], "art. 142 c. 1 lett. d – montagne oltre 1.200 m"),
    "sar_ppr_142_umide": (["dbu:art142_zone_umide_dpr_448_76_indic"], "art. 142 c. 1 lett. i – zone umide"),
    "sar_ppr_142_vulcani": (["dbu:art142_vulcani_indic"], "art. 142 c. 1 lett. l – vulcani"),
    "sar_ppr_142_archeo": (["dbu:art142_zone_int_arch_indic"], "art. 142 c. 1 lett. m – zone di interesse archeologico"),
    "sar_usi_civici": (["dbu:usi_civici_regionali"], "art. 142 c. 1 lett. h – zone gravate da usi civici"),
    "sar_ppr_143_beni": (["dbu:benipaesaggisticiexart143_plg", "dbu:benipaesaggisticiexart143_pts"],
                         "art. 143 – beni paesaggistici storico-culturali del PPR"),
    "sar_vincolo_idrogeologico": (["dbu:vincolo_idrogeologico_sardegna_rdl_3267_1923"],
                                  "vincolo idrogeologico (R.D.L. 3267/1923)"),
    "sar_reticolo": (["dbu:elemento_idrico_strahler"], "corso d'acqua del reticolo del PAI"),
    "sar_pai_fascia_30ter": (["dbu:elemento_idrico_strahler"], "fascia di prima salvaguardia (PAI art. 30-ter)"),
    "sar_elettrodotti": (["dbu:dbgt_10k_22_v05_07_tratto_rete_elettrica"], "elettrodotto (DBGT 10k 2022)"),
}
PUNTI_AMMESSI = {"sar_ppr_143_beni"}
LINEE_AMMESSE = {"sar_reticolo", "sar_elettrodotti"}
CAMPI_NOME = ("nome_decr", "nome", "denominazi", "sottocateg", "tipobcdesc", "com_int", "comune", "tipo")
CAMPI_ATTR = ("cod_sitap", "atto", "verbale", "stato", "link", "codiceppr", "tipobcdesc", "sottotipbc", "cronologia",
              "com_int", "foglio", "map_def", "comune", "normativa", "determinaz", "vigente_da", "n_strahler",
              "fascia_str", "sub_bacino", "voltaggio", "tipo")
PASSO_LINEE = 0.02


# ---------------------------------------------------------------------------------------------- lettura del GeoJSON
def _forma(gj: dict):
    import shapely
    from shapely.geometry import shape
    try:
        g = shapely.force_2d(shape(gj))
    except Exception:   # noqa: BLE001
        return None
    if g.is_empty:
        return None
    if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_valid:
        from ..scaricatori import solo_poligoni
        g = solo_poligoni(shapely.make_valid(g))
    return g if g is not None and not g.is_empty else None


def nome_elemento(p: dict, tipo: str) -> str:
    for k in CAMPI_NOME:
        v = p.get(k)
        if isinstance(v, str) and v.strip():
            return f"{tipo}: {' '.join(v.split())[:120]}"
    return tipo


def attributi(p: dict) -> dict:
    return {k: p[k] for k in CAMPI_ATTR if p.get(k) not in (None, "", " ") and isinstance(p[k], (str, int, float))}


def spezza_linee(g, passo: float = PASSO_LINEE) -> list:
    from .sicilia import spezza_linee as sp
    return sp(g, passo)


def righe_fonte(sid: str, features: list[dict]) -> list[tuple]:
    """Righe (geom, nome, tipo, attributi) di uno strato dalle feature GeoJSON (EPSG:4326) del WFS."""
    _tn, tipo = FONTI[sid]
    out = []
    for f in features:
        g = _forma(f.get("geometry") or {}) if f.get("geometry") else None
        if g is None:
            continue
        p = dict(f.get("properties") or {})
        p.pop("bbox", None)
        poli = g.geom_type in ("Polygon", "MultiPolygon")
        punto = g.geom_type in ("Point", "MultiPoint")
        linea = g.geom_type in ("LineString", "MultiLineString")
        if sid == "sar_pai_fascia_30ter":
            if not linea:
                continue
            try:
                largh = float(p.get("fascia_str") or 0)
            except (TypeError, ValueError):
                largh = 0.0
            if largh <= 0:
                continue
            from ..archivio import in_gradi, in_metri
            zona = in_gradi(in_metri(g).buffer(largh, quad_segs=4))
            n = f"{tipo}: {largh:g} m per parte" + (f" – {p['nome']}" if isinstance(p.get("nome"), str) and p["nome"].strip() else "")
            out.append((zona, n, f"fascia di {largh:g} m", attributi(p)))
            continue
        if not (poli or (punto and sid in PUNTI_AMMESSI) or (linea and sid in LINEE_AMMESSE)):
            continue
        nome = nome_elemento(p, tipo)
        if sid == "sar_elettrodotti" and p.get("voltaggio"):
            nome = f"{nome} – {p['voltaggio']} kV"
        parti = spezza_linee(g) if linea else [g]
        for parte in parti:
            out.append((parte, nome, tipo, attributi(p)))
    return out


def wfs_pagine(typename: str, c=None, bbox: tuple | None = None, pagina: int = 1000, url: str = WFS):
    """Feature GeoJSON (EPSG:4326) di un typeName a pagine (`maxFeatures` + `startIndex`); con il riquadro lon/lat solo
    quelle che lo toccano. Generatore di elenchi di feature."""
    c = c or client(600)
    p = {"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": typename,
         "outputFormat": "application/json", "srsName": "EPSG:4326", "maxFeatures": str(pagina)}
    if bbox:
        p["bbox"] = ",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4326"
    inizio = 0
    while True:
        for tentativo in range(4):
            try:
                r = c.get(url, params={**p, "startIndex": str(inizio)})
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


def _righe(sid: str, c=None, bbox=None) -> tuple:
    """Righe di uno strato come flusso (reticolo: 229.290 tratti, fasce dell'art. 30-ter: altrettanti poligoni; in un
    elenco non starebbero in memoria sul server)."""
    from .sicilia import flusso
    c = c or client(600)
    typenames, _tipo = FONTI[sid]

    def righe():
        for tn in typenames:
            pagina = 200 if sid in ("sar_usi_civici", "sar_vincolo_idrogeologico") else 1000
            for fs in wfs_pagine(tn, c, bbox, pagina=pagina):
                yield from righe_fonte(sid, fs)
    return flusso(righe(), sid), {"typenames": typenames, "edizione": "Geoportale della Sardegna (WFS dbu)"}


def raccogli(c=None, bbox=None) -> dict:
    return {sid: (lambda sid=sid, **_k: _righe(sid, c, bbox)) for sid in FONTI}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "sar_reticolo": "Reticolo idrografico del PAI della Sardegna (ordine di Strahler): la fascia di 10 m del R.D. "
                    "523/1904 vale per le acque pubbliche; demanialità e fascia esatta vanno chieste al Servizio del "
                    "Genio civile competente.",
    "sar_pai_fascia_30ter": "NTA del PAI della Sardegna, art. 30-ter: lungo i corsi d'acqua senza studi di dettaglio, "
                            "fascia di prima salvaguardia per parte secondo l'ordine di Strahler, con la disciplina "
                            "delle aree a pericolosità idraulica molto elevata (Hi4) finché lo studio di compatibilità "
                            "idraulica non la ridefinisce.",
    "sar_ppr_143_beni": "Beni paesaggistici storico-culturali del PPR 2006 (art. 143): attorno ai beni il PPR chiede "
                        "una fascia di tutela finché il piano urbanistico comunale non è adeguato (NTA del PPR, artt. "
                        "48–49): verificare con il Comune e l'Ufficio tutela del paesaggio.",
    "sar_usi_civici": "Particelle gravate da usi civici dagli inventari ARGEA (dati indicativi): verificare con il "
                      "Comune e l'Agenzia ARGEA.",
    "sar_elettrodotti": "Elettrodotto del DBGT 10k 2022: distanza di prima approssimazione (DPA) e servitù da chiedere al "
                        "gestore della linea.",
}


NOTA_ATTENZIONE = ("La Regione indica alcune fasce dei fiumi come «area di attenzione» (non «area tutelata»): "
                   "iscrizione negli elenchi delle acque pubbliche o esclusioni dell'art. 142 c. 2 da verificare con "
                   "l'Ufficio tutela del paesaggio.")


def _note(e: dict, s: dict) -> dict:
    if e.get("esito") not in ("interferenza", "fascia", "vicino"):
        return e
    testo = NOTE.get(s["id"], "")
    if any("ATTENZIONE" in str(x.get("nome") or "").upper() for x in e.get("elementi") or []):
        testo = (testo + " " + NOTA_ATTENZIONE).strip()
    if testo:
        e["nota"] = ((e.get("nota") or "") + " " + testo).strip()
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx, note=_note)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.sardegna")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, tuple(x.bbox) if x.bbox else None), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
