"""Friuli-Venezia Giulia (18/12/2026, agente veneto-fvg): Piano paesaggistico regionale (PPR-FVG, D.P.Reg. 0111/Pres del
24/04/2018, efficace dal 10/05/2018) e reticolo idrografico dal geoserver della Regione (IRDAT):
http://serviziogc.regione.fvg.it/geoserver/ows (WFS 1.0.0; l'indirizzo https non rispondeva dal workspace il 18/12/2026,
quello http sì: si prova prima https, poi http).

Licenza letta nei metadati RNDT della Regione (catalogo https://geodati.gov.it, identificativi r_friuve:…), il 18/12/2026:
quasi tutti gli strati del PPR dicono solo «Dato pubblico» (nessuna licenza nominata); tre dichiarano
https://creativecommons.org/licenses/by/4.0 (zone di interesse archeologico, fascia della battigia marittima, cavità
naturali art. 136). Il D.P.Reg. 0174/Pres/2008 art. 5 rimanda alla «licenza standard» della Regione senza nominarla e la
pagina della Regione sui dati cartografici parla di IODL 2.0 «salvo giustificati motivi» (D.G.R. 2626/2014). Decisione
di Paolo del 18/12/2026: gli strati del PPR con «Dato pubblico» sono mostrabili come IODL 2.0 (`mostrabile = true`,
attribuzione «Regione autonoma Friuli Venezia Giulia – …»; nota nell'Allegato 2, voce `fvg_licenza_ppr`). Il reticolo
(`fvg_reticolo`, metadato senza «Dato pubblico» né licenza) resta solo per le elaborazioni.

| id                        | typeName (PPR salvo indicazione)                                               | sostituisce |
|---------------------------|--------------------------------------------------------------------------------|-------------|
| fvg_ppr_136               | v_paesaggi_delimitazione_art_136, v_cavita_naturali_art_136 (punti)            | paesaggio_136 |
| fvg_ppr_142_acque         | v_fascia_rispetto_battigia_marittima, v_fascia_rispetto_battigia_lagunare,      | paesaggio_142_acque |
|                           | v_laghi_aree_tutelate, v_corsi_acqua_aree_tutelate                              |             |
| fvg_ppr_142_montagne      | v_montagne_oltre_1600_m, v_ghiacciai, v_circhi_glaciali (linee)                 | paesaggio_142_montagne |
| fvg_ppr_142_boschi        | v_territori_coperti_da_foreste_e_boschi                                         | paesaggio_142_boschi |
| fvg_ppr_142_umide         | v_aree_umide (zone Ramsar)                                                      | paesaggio_142_umide |
| fvg_ppr_142_usi_civici    | v_usi_civici                                                                    | paesaggio_142_usi_civici |
| fvg_ppr_142_archeo        | v_zone_interesse_archeologico (CC BY 4.0, mostrabile)                          | paesaggio_142_archeo |
| fvg_reticolo              | IDROGRAF:COM_V_GIS_P_CORSI_ACQUA (corsi d'acqua, 7.800 linee)                  | reticolo_polizia_idraulica |

Vincolo idrogeologico e aree percorse dal fuoco del FVG sono già negli strati nazionali (`strati_rischi`). Non trovati
come dati aperti: siti contaminati e bonifiche, elettrodotti della CTRN (nel geoserver solo una copia di OpenInfraMap),
cartografia delle aree idonee della L.R. 2/2025 (lo strato CER:AUTOSTRADE_AREE_IDONEE è la fascia statale delle
autostrade, già calcolata da EuGEnio). Voci nell'Allegato 2.

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.friuli_venezia_giulia
    python -m fv_vincoli.regioni.friuli_venezia_giulia scarica [--dest DIR] [--solo fvg_reticolo …] [--bbox …]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from functools import partial
from pathlib import Path

from .. import DATI
from . import client, costruisci_tutti, valuta as valuta_regione
from .veneto import geometrie, pagine, testo

log = logging.getLogger(__name__)
MODULO = "regioni.friuli_venezia_giulia"
REGIONE = "Friuli-Venezia Giulia"
GEOSERVER = ("https://serviziogc.regione.fvg.it/geoserver/ows", "http://serviziogc.regione.fvg.it/geoserver/ows")
ORDINA = {"IDROGRAF:COM_V_GIS_P_CORSI_ACQUA": "CODICE_FVG"}   # campo per `sortBy` (per gli strati del PPR: «id»)
TOLLERANZA_GRADI = 5e-6     # ~0,5 m, come la Basilicata: i boschi del PPR sono 18.600 poligoni


def _nome_136(p):
    return testo(p.get("denominazione_breve") or p.get("denominazione") or p.get("nome")) or "bene art. 136"


def _nome_comune(etichetta):
    return lambda p: testo(etichetta, "–", p.get("comune")) if p.get("comune") else etichetta


# id → [(typeName, tipo, nome(p) o testo, campi da tenere)]
FONTI = {
    "fvg_ppr_136": [("PPR:v_paesaggi_delimitazione_art_136", "art_136", _nome_136, ("id_vp", "provvedimenti")),
                    ("PPR:v_cavita_naturali_art_136", "cavita_art_136", lambda p: testo("cavità naturale", p.get("nome")),
                     ("comune", "decreto"))],
    "fvg_ppr_142_acque": [("PPR:v_fascia_rispetto_battigia_marittima", "costa_142a", "fascia di 300 m dalla battigia marittima", ()),
                          ("PPR:v_fascia_rispetto_battigia_lagunare", "laguna_142a", "fascia di 300 m dalla battigia lagunare", ()),
                          ("PPR:v_laghi_aree_tutelate", "lago_142b", "fascia di 300 m dai laghi", ("id_lago",)),
                          ("PPR:v_corsi_acqua_aree_tutelate", "fiume_142c", _nome_comune("fascia di 150 m dei corsi d'acqua"),
                           ("comune",))],
    "fvg_ppr_142_montagne": [("PPR:v_montagne_oltre_1600_m", "montagna_142d", _nome_comune("territori oltre 1.600 m"), ("comune",)),
                             ("PPR:v_ghiacciai", "ghiacciaio_142e", lambda p: testo("ghiacciaio", p.get("nome")), ()),
                             ("PPR:v_circhi_glaciali", "circo_glaciale_142e", lambda p: testo(p.get("nome")) or "circo glaciale", ())],
    "fvg_ppr_142_boschi": [("PPR:v_territori_coperti_da_foreste_e_boschi", "bosco_142g",
                            lambda p: testo("bosco", p.get("nome_cat")), ("nome_cat",))],
    "fvg_ppr_142_umide": [("PPR:v_aree_umide", "zona_umida_142i", lambda p: testo(p.get("nome_ap1")) or "zona umida", ("atto_ist",))],
    "fvg_ppr_142_usi_civici": [("PPR:v_usi_civici", "uso_civico_142h",
                                lambda p: testo("uso civico", p.get("titolare_diritto")), ("ubicazione",))],
    "fvg_ppr_142_archeo": [("PPR:v_zone_interesse_archeologico", "archeo_142m",
                            lambda p: testo(p.get("comune"), p.get("toponimo"), p.get("ogtd")) or "zona di interesse archeologico",
                            ("comune", "id_area", "cronologia"))],
    "fvg_reticolo": [("IDROGRAF:COM_V_GIS_P_CORSI_ACQUA", "reticolo",
                      lambda p: testo(p.get("NATURA"), p.get("NOME") or p.get("NOME_CTR") or p.get("NOME_RD")) or "corso d'acqua",
                      ("CODICE_FVG", "CARATTERISTICA", "CORSO_ACQUA_PRINCIPALE"))],
}


def righe(features, tipo: str, nome, campi=()) -> list[tuple]:
    out = []
    for g, p in geometrie(features):
        if g.geom_type in ("Polygon", "MultiPolygon"):
            g = g.simplify(TOLLERANZA_GRADI, preserve_topology=True)
        n = nome(p) if callable(nome) else nome
        out.append((g, n, tipo, {k.lower(): p[k] for k in campi if p.get(k) not in (None, "")}))
    return out


def geoserver(c) -> str:
    """Primo indirizzo del geoserver che risponde (https, poi http)."""
    for u in GEOSERVER:
        try:
            r = c.get(u, params={"service": "WFS", "version": "1.0.0", "request": "GetCapabilities"}, timeout=30)
            if r.status_code == 200:
                return u
        except Exception:   # noqa: BLE001
            continue
    raise RuntimeError("geoserver della Regione FVG non raggiungibile (https e http)")


def righe_fonte(sid: str, c=None, bbox=None, url: str | None = None) -> tuple[list, dict]:
    c = c or client(600)
    url = url or geoserver(c)
    out = []
    for tn, tipo, nome, campi in FONTI[sid]:
        # le viste del geoserver non hanno chiave primaria: senza `sortBy` la seconda pagina dà un'eccezione
        for fs in pagine(url, tn, c, bbox, pagina=500, ordina=ORDINA.get(tn, "id")):
            out += righe(fs, tipo, nome, campi)
    return out, {"typenames": [x[0] for x in FONTI[sid]], "edizione": "PPR-FVG (IRDAT, geoserver della Regione)"}


def raccogli(c=None, bbox=None) -> dict:
    c = c or client(600)
    stato: dict = {}

    def uno(sid, **_k):
        if "url" not in stato:
            stato["url"] = geoserver(c)
        return righe_fonte(sid, c, bbox, stato["url"])
    return {sid: partial(uno, sid) for sid in FONTI}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.friuli_venezia_giulia")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, x.bbox), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
