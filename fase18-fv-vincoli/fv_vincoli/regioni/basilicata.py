"""Basilicata (tappa 3b, 01/12/2026): Piano paesaggistico regionale (PPR) e altri strati della RSDI
(geoserver https://rsdi.regione.basilicata.it/rbgeoserver2016, WFS). Metadati letti nel catalogo RNDT (geodati.gov.it):
licenza **IODL 2.0** per tutti gli strati del PPR. Ricerca: ../../ricerche/T3b_basilicata_puglia_umbria.md.

La RSDI non risponde dal workspace (503/timeout del 30/11 e del 01/12/2026): gli adattatori leggono prima il
GetCapabilities del workspace e scelgono i typeName dall'elenco (nomi dei servizi del catalogo) o, se il nome è cambiato,
per parole chiave; da provare sul server (procedura in AGGIORNAMENTO_2026-12-04.md, parte B, gruppo B4).

| id                         | typeName (workspace «ppr» salvo indicazione)                                    | sostituisce |
|----------------------------|---------------------------------------------------------------------------------|-------------|
| bas_ppr_136                | beni_paesaggistici_136, beni_parchi_rimembranza_art136                          | paesaggio_136 |
| bas_ppr_142_acque          | beni_paesaggistici_art_142a_buffer, _142b_buffer, beni_paesaggistici_142c_buffer | paesaggio_142_acque |
| bas_ppr_142_montagne       | beni_paesaggistici_142d_montagne                                                | paesaggio_142_montagne |
| bas_ppr_142_boschi         | beni_paesaggistici_art142_g                                                     | paesaggio_142_boschi |
| bas_ppr_142_umide          | beni_paesaggistici_art142_i                                                     | paesaggio_142_umide |
| bas_ppr_142_vulcani        | beni_paesaggistici_art142_l_vulcani                                             | paesaggio_142_vulcani |
| bas_ppr_142_archeo         | beni_paesaggistici_art142m_ope_legis                                            | paesaggio_142_archeo |
| bas_ppr_beni_culturali     | beni_monumentali_art_10, beni_interesse_archeologico_art_10, beni_archeologici_tratturi_art10, beni_parchi_rimembranza_art10 | (si somma a Vincoli in Rete) |
| bas_ppr_143                | beni_paesaggistici_art_143_geositi, beni_paesaggistici_art143_alberi_monumentali | – |
| bas_sin                    | workspace «sin_tito»: perimetro del SIN di Tito (08/12/2026; Val Basento dall'ISPRA) | sin |
| bas_capacita_uso_suoli     | workspace «carte_suolo»: carta della capacità d'uso dei suoli (se c'è)           | – |
| bas_vincolo_idrogeologico  | workspace «vincolo_idrogeologico»: vincolo_idrogeologico meno aree_escluse_vincolo (18/12/2026) | vincolo_idrogeologico |
| bas_siti_bonifica          | workspace «sin_tito»: sito_di_interesse_regionale (SIR di Tito, 18/12/2026)      | siti_bonifica |

Aree percorse dal fuoco: adattatore dell'agente B (`strati_rischi.righe_incendi_basilicata`, strato
`incendi_regionali`). PAI dell'AdB Basilicata (ora Distretto dell'Appennino meridionale): nessun servizio WFS trovato
nel catalogo (vedi la ricerca): resta la mosaicatura ISPRA. Vincolo idrogeologico (18/12/2026): il WFS della RSDI ha ora il
workspace «vincolo_idrogeologico» (572 poligoni per Comune, zona I/II, e 358 «aree escluse»), senza scheda di metadati né
licenza dichiarata: solo elaborazioni (`mostrabile = false`). Il vincolo si costruisce togliendo le aree escluse.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .. import DATI
from ..scaricatori import geojson_wfs
from . import client, costruisci_tutti, righe_da_feature, scegli, valuta as valuta_regione, wfs_features, wfs_features_a_pagine, wfs_typenames

log = logging.getLogger(__name__)
MODULO = "regioni.basilicata"
REGIONE = "Basilicata"
RSDI = "https://rsdi.regione.basilicata.it/rbgeoserver2016"
PPR_WFS = f"{RSDI}/ppr/ows"

# id → (url del WFS, [typeName del catalogo], [parole chiave di ripiego], tipo leggibile)
FONTI = {
    "bas_ppr_136": (PPR_WFS, ["ppr:beni_paesaggistici_136", "ppr:beni_parchi_rimembranza_art136"], ["136"],
                    "art. 136 – immobili e aree di notevole interesse pubblico"),
    "bas_ppr_142_acque": (PPR_WFS, ["ppr:beni_paesaggistici_art_142a_buffer", "ppr:beni_paesaggistici_art_142b_buffer",
                                    "ppr:beni_paesaggistici_142c_buffer"], ["142", "buffer"],
                          "art. 142 c. 1 lett. a, b, c – coste, laghi, fiumi (fasce)"),
    "bas_ppr_142_montagne": (PPR_WFS, ["ppr:beni_paesaggistici_142d_montagne"], ["142", "montagne"],
                             "art. 142 c. 1 lett. d – montagne oltre 1.200 m"),
    "bas_ppr_142_boschi": (PPR_WFS, ["ppr:beni_paesaggistici_art142_g"], ["142", "g"], "art. 142 c. 1 lett. g – boschi"),
    "bas_ppr_142_umide": (PPR_WFS, ["ppr:beni_paesaggistici_art142_i"], ["142", "i"], "art. 142 c. 1 lett. i – zone umide"),
    "bas_ppr_142_vulcani": (PPR_WFS, ["ppr:beni_paesaggistici_art142_l_vulcani"], ["vulcani"],
                            "art. 142 c. 1 lett. l – vulcani"),
    "bas_ppr_142_archeo": (PPR_WFS, ["ppr:beni_paesaggistici_art142m_ope_legis"], ["142m"],
                           "art. 142 c. 1 lett. m – zone di interesse archeologico"),
    "bas_ppr_beni_culturali": (PPR_WFS, ["ppr:beni_monumentali_art_10", "ppr:beni_interesse_archeologico_art_10",
                                         "ppr:beni_archeologici_tratturi_art10", "ppr:beni_parchi_rimembranza_art10"],
                               ["art", "10"], "art. 10 – beni culturali (monumentali, archeologici, tratturi)"),
    "bas_ppr_143": (PPR_WFS, ["ppr:beni_paesaggistici_art_143_geositi", "ppr:beni_paesaggistici_art143_alberi_monumentali"],
                    ["143"], "art. 143 – ulteriori contesti (geositi, alberi monumentali)"),
    # (08/12/2026) il workspace «sin» della RSDI è vuoto: il SIN di Tito è ora in «sin_tito» (perimetro del SIN; le aree
    # «svincolate», già restituite agli usi, non si prendono più); quello della Val Basento non è più nel WFS regionale e
    # resta coperto dallo strato nazionale dell'ISPRA (`sin`)
    "bas_sin": (f"{RSDI}/sin_tito/ows", ["sin_tito:sito_di_interesse_nazionale"], ["sito_di_interesse_nazionale"],
                "SIN di Tito"),
    "bas_capacita_uso_suoli": (f"{RSDI}/carte_suolo/ows", [], ["capacit"], "capacità d'uso dei suoli"),
    # 18/12/2026 (agente nazionale-reticolo): lacune L5 e L8 della Basilicata
    "bas_vincolo_idrogeologico": (f"{RSDI}/vincolo_idrogeologico/ows", ["vincolo_idrogeologico:vincolo_idrogeologico"],
                                  ["vincolo", "idrogeologico"], "vincolo idrogeologico (R.D.L. 3267/1923)"),
    "bas_siti_bonifica": (f"{RSDI}/sin_tito/ows", ["sin_tito:sito_di_interesse_regionale"], ["interesse_regionale"],
                          "sito di interesse regionale da bonificare (Tito)"),
}
ESCLUSE_VINCOLO = "vincolo_idrogeologico:aree_escluse_vincolo"
CAMPI_NOME = ("denominazi", "denominaz", "denominazione", "nome", "oggetto", "descrizion", "descr", "tipo", "classe",
              "lcc", "comune")


def _nome(p: dict, tipo: str) -> str:
    pl = {str(k).lower(): v for k, v in p.items()}
    for k in CAMPI_NOME:
        v = pl.get(k)
        if v not in (None, "", " "):
            return f"{tipo}: {str(v).strip()[:120]}"
    return tipo


def righe_fonte(sid: str, c=None, bbox=None, capabilities: dict | None = None) -> tuple[list, dict]:
    """Righe di uno strato dal WFS della RSDI (typeName scelti dal GetCapabilities)."""
    url, nomi, parole, tipo = FONTI[sid]
    c = c or client(600)
    caps = capabilities if capabilities is not None else {}
    if url not in caps:
        caps[url] = wfs_typenames(url, c)
    scelti = scegli(caps[url], nomi, parole)
    if not scelti:
        raise RuntimeError(f"{sid}: nessun typeName trovato in {url} ({len(caps[url])} nel GetCapabilities)")
    out = []
    for tn in scelti:
        for f in wfs_features_a_pagine(url, tn, c, bbox, pagina=10):   # a pagine: i boschi interi esaurivano la memoria (fino a 2,5 MB per feature)
            out += _semplifica(righe_da_feature(f, lambda p, t=tipo: _nome(p, t), tn.split(":")[-1],
                                    lambda p: {str(k).lower(): v for k, v in p.items()
                                               if str(k).lower() in CAMPI_NOME and isinstance(v, (str, int, float))}))
    return out, {"typenames": scelti, "edizione": "RSDI Basilicata"}


# (07/12/2026) i boschi del PPR della Basilicata hanno 68 milioni di vertici (3,6 GB in memoria, processo ucciso sul
# server): ogni geometria si semplifica di 0,000005° (~0,5 m), che toglie ~3/4 dei vertici e cambia l'area dello 0,004 %
# (prova su 10 boschi veri). Molto sotto gli scarti della cartografia regionale e del catasto (1–5 m).
TOLLERANZA_GRADI = 5e-6


def _semplifica(righe: list) -> list:
    return [(g.simplify(TOLLERANZA_GRADI, preserve_topology=True), *resto) for g, *resto in righe]


def _nome_vincolo(p: dict) -> str:
    pl = {str(k).lower(): v for k, v in p.items()}
    comune = str(pl.get("comune") or "").strip()
    zona = str(pl.get("zona") or "").strip()
    return "vincolo idrogeologico" + (f": {comune}" if comune else "") + (f" (zona {zona})" if zona else "")


def togli_escluse(righe: list, escluse: list) -> list:
    """Righe del vincolo senza le aree escluse (stesso WFS): differenza poligono per poligono, con l'indice spaziale."""
    import shapely
    if not escluse:
        return righe
    geo = [g for g, *_ in escluse]
    albero = shapely.STRtree(geo)
    out = []
    for g, *resto in righe:
        vicine = [geo[int(i)] for i in albero.query(g)]
        if vicine:
            g = shapely.make_valid(g.difference(shapely.union_all(vicine)))
            g = shapely.MultiPolygon([x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon"]) \
                if g.geom_type == "GeometryCollection" else g
        if not g.is_empty and g.area > 0:
            out.append((g, *resto))
    return out


def righe_vincolo(c=None, bbox=None, capabilities: dict | None = None) -> tuple[list, dict]:
    """Vincolo idrogeologico della RSDI (per Comune, zona I/II) meno le «aree escluse dal vincolo» dello stesso WFS."""
    url, nomi, parole, _tipo = FONTI["bas_vincolo_idrogeologico"]
    c = c or client(600)
    caps = capabilities if capabilities is not None else {}
    if url not in caps:
        caps[url] = wfs_typenames(url, c)
    scelti = scegli(caps[url], nomi, parole)
    if not scelti:
        raise RuntimeError(f"bas_vincolo_idrogeologico: nessun typeName in {url}")
    attr = lambda p: {str(k).lower(): v for k, v in p.items() if str(k).lower() in ("comune", "provincia", "zona", "sottozona")
                      and isinstance(v, (str, int, float))}
    # una richiesta per strato (18/12/2026: tutto il vincolo sono 13 MB di GeoJSON): le pagine con startIndex non vanno
    # perché la tabella non ha chiave primaria («Cannot do natural order without a primary key»); il riquadro delle prove
    # va con la sigla del sistema, altrimenti GeoServer lo legge nel sistema nativo (EPSG:25833) e non trova niente
    extra = {"bbox": ",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4326"} if bbox else None
    righe = _semplifica(righe_da_feature(geojson_wfs(url, scelti[0], c, extra=extra).get("features") or [],
                                         _nome_vincolo, lambda p: f"zona {p.get('zona') or '?'}", attr))
    esc = scegli(caps[url], [ESCLUSE_VINCOLO], ["escluse"])
    escluse = _semplifica(righe_da_feature(geojson_wfs(url, esc[0], c, extra=extra).get("features") or [],
                                           "area esclusa", "esclusa", attr)) if esc else []
    return togli_escluse(righe, escluse), {"typenames": scelti + esc[:1], "edizione": "RSDI Basilicata",
                                           "aree_escluse": len(escluse)}


def raccogli(c=None, bbox=None) -> dict:
    caps: dict = {}
    out = {sid: (lambda sid=sid, **_k: righe_fonte(sid, c, bbox, caps)) for sid in FONTI}
    out["bas_vincolo_idrogeologico"] = lambda **_k: righe_vincolo(c, bbox, caps)
    return out


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica


NOTE = {
    "bas_vincolo_idrogeologico": ("Perimetro del vincolo idrogeologico della RSDI (digitalizzazione regionale, senza licenza "
                                  "dichiarata: solo elaborazioni). Per i lavori che muovono terreno serve l'autorizzazione "
                                  "o il nulla osta dell'Ufficio foreste e tutela del territorio della Regione."),
    "bas_siti_bonifica": ("Sito di interesse regionale da bonificare (RSDI, Tito): per le aree idonee «da verificare», come "
                          "i siti delle anagrafi regionali; perimetro e stato del procedimento vanno chiesti alla Regione "
                          "e all'ARPAB."),
}


def _note(e: dict, s: dict) -> dict:
    if e.get("esito") in ("interferenza", "fascia", "vicino") and s["id"] in NOTE:
        e["nota"] = ((e.get("nota") or "") + " " + NOTE[s["id"]]).strip()
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx, _note)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.basilicata")
    a.add_argument("comando", choices=("scarica", "costruisci", "capabilities"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if x.comando == "capabilities":
        c = client(120)
        out = {}
        for url in sorted({f[0] for f in FONTI.values()}):
            try:
                out[url] = wfs_typenames(url, c)
            except Exception as e:   # noqa: BLE001
                out[url] = f"errore: {e}"
    else:
        out = scarica(x.dest, x.solo, x.bbox)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
