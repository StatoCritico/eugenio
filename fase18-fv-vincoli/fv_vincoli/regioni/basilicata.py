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

Aree percorse dal fuoco: adattatore dell'agente B (`strati_rischi.righe_incendi_basilicata`, strato
`incendi_regionali`). PAI dell'AdB Basilicata (ora Distretto dell'Appennino meridionale) e vincolo idrogeologico: nessun
servizio WFS trovato nel catalogo (vedi la ricerca): restano la mosaicatura ISPRA e «non disponibile».
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .. import DATI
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
}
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


def raccogli(c=None, bbox=None) -> dict:
    caps: dict = {}
    return {sid: (lambda sid=sid, **_k: righe_fonte(sid, c, bbox, caps)) for sid in FONTI}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx)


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
