"""Puglia (tappa 3b, 01/12/2026): strati dal SIT Puglia (ArcGIS REST https://webapps.sit.puglia.it/arcgis/rest/services)
e dal portale dei dati aperti (dati.puglia.it). Ricerca, licenze e prove: ../../ricerche/T3b_basilicata_puglia_umbria.md.

| id                          | fonte                                                         | licenza          | mostrabile |
|-----------------------------|---------------------------------------------------------------|------------------|------------|
| pug_pptr_bp_136             | PPTR, beni paesaggistici art. 136 (ultimo aggiornamento DGR)   | IODL 2.0         | sì         |
| pug_pptr_bp_142             | PPTR, beni paesaggistici art. 142                              | IODL 2.0         | sì         |
| pug_pptr_ucp                | PPTR, ulteriori contesti paesaggistici (art. 143 c. 1 lett. e) | IODL 2.0         | sì         |
| pug_pptr_vincolo_idrogeologico | PPTR, UCP «Vincolo idrogeologico»                           | IODL 2.0         | sì         |
| pug_rr24_non_idonee         | R.R. 24/2010, aree non idonee FER (senza il PAI)               | non dichiarata   | no         |
| pug_pai_alluvioni_ap/mp/bp  | PAI (UoM Puglia e Bradano) nel servizio FERAreeNonIdonee       | non dichiarata   | no         |
| pug_pai_rischio             | idem, aree a rischio R1–R4                                     | non dichiarata   | no         |
| pug_sin                     | SIT, perimetri dei SIN in Puglia                               | non dichiarata   | no         |
| pug_impianti_fer_2122       | Censimento impianti FER (DGR 2122/2012): FV, eolico, biomasse  | non dichiarata   | no (solo numeri) |
| pug_incendi_eventi          | dati.puglia.it, incendi di bosco, macchia e canneti 2017–2024 (punti) | CC BY 4.0 | sì    |

Uso sull'host:
    python -m fv_vincoli.regioni.puglia scarica [--dest DIR] [--solo id …] [--bbox lon0 lat0 lon1 lat1]
    python -m fv_vincoli scarica --modulo regioni.puglia
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import sys
from pathlib import Path

from .. import DATI
from ..archivio import bbox_allargato, cerca, in_metri
from . import (arcgis_features, arcgis_strati, client, costruisci_tutti, righe_da_feature, valuta as valuta_regione)

log = logging.getLogger(__name__)
MODULO = "regioni.puglia"
REGIONE = "Puglia"

SIT = "https://webapps.sit.puglia.it/arcgis/rest/services"
PPTR = f"{SIT}/Operationals/PPTR_APPROVATO/MapServer"
FER_NON_IDONEE = f"{SIT}/Operationals/FERAreeNonIdonee/MapServer"
IMPIANTI_2122 = f"{SIT}/Operationals/ImpiantiFERDGR2122/MapServer"
SIN = f"{SIT}/Operationals/SIN/MapServer/0"
INCENDI_CSV = ("https://dati.puglia.it/ckan/dataset/0f421c6e-0249-4e0e-b8a6-572a409a0458/resource/"
               "be366946-997e-41a9-a8b6-c953f237c677/download/dataset-incendi-vito-martella.csv")

# nomi degli strati dentro il gruppo «PPTR aggiornato alla DGR …» più recente (prova del 01/12/2026: DGR 1155/2026)
BP_136 = {"Immobili e aree di notevole interesse pubblico"}
BP_142 = {"Territori costieri": "art. 142 c. 1 lett. a – territori costieri",
          "Aree contermini ai laghi": "art. 142 c. 1 lett. b – territori contermini ai laghi",
          "Fiumi e torrenti, acque pubbliche": "art. 142 c. 1 lett. c – fiumi, torrenti, acque pubbliche",
          "Boschi": "art. 142 c. 1 lett. g – boschi",
          "Zone umide Ramsar": "art. 142 c. 1 lett. i – zone umide Ramsar",
          "Parchi e riserve": "art. 142 c. 1 lett. f – parchi e riserve",
          "Zone gravate da usi civici validate": "art. 142 c. 1 lett. h – usi civici (validate)",
          "Zone gravate da usi civici": "art. 142 c. 1 lett. h – usi civici",
          "Zone di interesse archeologico": "art. 142 c. 1 lett. m – zone di interesse archeologico"}
VINCOLO = {"Vincolo idrogeologico"}
NON_UCP = {"Figure", "Ambiti", "Luoghi panoramici", "Strade a valenza paesaggistica", "Strade panoramiche"}
# R.R. 24/2010: strati del servizio FERAreeNonIdonee; il PAI (gruppo «P.A.I.») sta in strati a parte
PAI_GRUPPO = "P.A.I."
PAI_AP = [(22, "PERICOLOSI = 'AP'", "PAI Puglia – alta pericolosità idraulica (AP, Tr 30 anni)"),
          (31, "1=1", "PAI Bradano – fascia di pertinenza fluviale Tr 30 anni")]
PAI_MP = [(22, "PERICOLOSI = 'MP'", "PAI Puglia – media pericolosità idraulica (MP, Tr 200 anni)"),
          (32, "1=1", "PAI Bradano – fascia di pertinenza fluviale Tr 200 anni")]
PAI_BP = [(22, "PERICOLOSI = 'BP'", "PAI Puglia – bassa pericolosità idraulica (BP, Tr 500 anni)"),
          (33, "1=1", "PAI Bradano – fascia di pertinenza fluviale Tr 500 anni")]
PAI_RISCHIO = [(24, "1=1", "PAI Puglia"), (34, "RISCHIO LIKE 'R%'", "PAI Bradano")]
IMPIANTI = {2: "fotovoltaico", 1: "eolico", 0: "biomasse"}


# ---------------------------------------------------------------------------------------------- PPTR
def gruppo_pptr_recente(strati: list[dict]) -> tuple[str, list[dict]]:
    """(nome del gruppo, strati foglia) del gruppo «PPTR aggiornato alla DGR …» con l'id più basso (il servizio elenca
    per primo l'aggiornamento più recente). Le foglie sono gli strati senza sotto-strati del gruppo, a ogni livello."""
    per_id = {s["id"]: s for s in strati}
    gruppi = [s for s in strati if str(s.get("name", "")).startswith("PPTR aggiornato") and s.get("subLayerIds")]
    if not gruppi:
        raise RuntimeError("PPTR: nessun gruppo «PPTR aggiornato alla DGR …» nel servizio")
    g = min(gruppi, key=lambda s: s["id"])
    foglie, coda = [], list(g["subLayerIds"])
    while coda:
        s = per_id.get(coda.pop(0))
        if s is None:
            continue
        if s.get("subLayerIds"):
            coda = list(s["subLayerIds"]) + coda
        else:
            foglie.append(s)
    return g["name"], foglie


def _nome_pptr(p: dict, strato: str) -> str:
    for k in ("DENOMINAZI", "DENOMINAZ", "OGGETTO__1", "OGGETTO_VI", "DENOM_TRAT", "NOME_GU", "NOME", "TOPONIMO",
              "LOCALITA", "TIPOLOGIA"):
        v = p.get(k)
        if v and str(v).strip() not in ("", " "):
            return f"{strato}: {str(v).strip()[:120]}"
    com = p.get("NOME_COM") or p.get("NOME_COMUN") or p.get("COMUNE")
    return f"{strato}{' (' + str(com).strip() + ')' if com else ''}"


def righe_pptr(scelta: str, c=None, bbox=None, strati_servizio: list[dict] | None = None) -> tuple[list, dict]:
    """Righe di una parte del PPTR: «bp_136», «bp_142», «ucp», «vincolo»."""
    c = c or client()
    strati_servizio = strati_servizio if strati_servizio is not None else arcgis_strati(PPTR, c)
    gruppo, foglie = gruppo_pptr_recente(strati_servizio)
    out, usati = [], []
    for s in foglie:
        n = s["name"].strip()
        if scelta == "bp_136" and n in BP_136:
            tipo = "art. 136 – immobili e aree di notevole interesse pubblico"
        elif scelta == "bp_142" and n in BP_142:
            tipo = BP_142[n]
        elif scelta == "vincolo" and n in VINCOLO:
            tipo = "vincolo idrogeologico (UCP del PPTR)"
        elif scelta == "ucp" and n not in BP_136 and n not in BP_142 and n not in VINCOLO and n not in NON_UCP:
            tipo = f"UCP – {n.replace(' (poligoni)', '')}"
        else:
            continue
        f = arcgis_features(f"{PPTR}/{s['id']}", c, bbox=bbox)
        out += righe_da_feature(f, lambda p, n=n: _nome_pptr(p, n), tipo,
                                lambda p: {"comune": p.get("NOME_COM") or p.get("NOME_COMUN") or p.get("COMUNE"),
                                           "norma": (str(p.get("NORMA") or "").strip() or None),
                                           "codice": p.get("CODICE") or p.get("COD_SITAP")})
        usati.append(f"{s['id']} {n}")
    return out, {"edizione": gruppo, "strati_fonte": usati}


# ---------------------------------------------------------------------------------------------- R.R. 24/2010 e PAI
def righe_rr24(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client()
    strati = arcgis_strati(FER_NON_IDONEE, c)
    per_id = {s["id"]: s for s in strati}

    def nel_pai(s):
        while s is not None:
            if str(s.get("name", "")).strip() == PAI_GRUPPO:
                return True
            s = per_id.get(s.get("parentLayerId"))
        return False
    out, usati, errori = [], [], []
    for s in strati:
        if s.get("subLayerIds") or nel_pai(s) or (s.get("type") and s["type"] != "Feature Layer"):
            continue                                   # gruppi, PAI (strati a parte) e strati raster (zone dei coni)
        n = s["name"].strip()
        try:
            f = arcgis_features(f"{FER_NON_IDONEE}/{s['id']}", c, bbox=bbox)
        except RuntimeError as e:                      # uno strato che non risponde non ferma gli altri
            log.warning("R.R. 24/2010, strato %s non letto: %s", s["id"], e)
            errori.append(f"{s['id']} {n}")
            continue
        out += righe_da_feature(f, lambda p, n=n: f"Area non idonea R.R. 24/2010 – {n}"
                                + (f": {str(p.get('OGGETTO_VI')).strip()[:100]}" if p.get("OGGETTO_VI") else ""),
                                n, lambda p: {"codice": p.get("CODICE")})
        usati.append(f"{s['id']} {n}")
    return out, {"strati_fonte": usati, "strati_non_letti": errori or None,
                 "edizione": "R.R. 30/12/2010 n. 24 (cartografia del SIT)"}


def righe_pai(elenco, c=None, bbox=None, classe=None) -> tuple[list, dict]:
    c = c or client()
    out = []
    for lid, where, testo in elenco:
        f = arcgis_features(f"{FER_NON_IDONEE}/{lid}", c, where=where, bbox=bbox)
        out += righe_da_feature(
            f, lambda p, t=testo: t + (f" – {p.get('RISCHIO')}" if p.get("RISCHIO") and classe is None else ""),
            (lambda p: str(p.get("RISCHIO") or p.get("PERICOLOSI") or "")) if classe is None else classe,
            lambda p: {"data": p.get("DATA"), "bacino": p.get("BACINO")})
    return out, {"valore": "PAI dell'Autorità di bacino distrettuale dell'Appennino meridionale (copia del SIT Puglia)"}


# ---------------------------------------------------------------------------------------------- SIN, impianti, incendi
def righe_sin(c=None, bbox=None) -> tuple[list, dict]:
    f = arcgis_features(SIN, c or client(), bbox=bbox)
    return righe_da_feature(f, lambda p: f"SIN {str(p.get('SITO') or '').strip()}", "SIN",
                            lambda p: {"codice": p.get("DGC_CODICE")}), {}


def _stato(p: dict) -> str:
    """Stato dell'impianto in tre classi: realizzato, autorizzato (non ancora realizzato), in_iter; altro (annullato,
    decaduto, rinuncia) → "decaduto"."""
    si = str(p.get("STATO_IMPIANTO") or "").upper()
    im = str(p.get("IMPATTO") or "").upper()
    sp = str(p.get("STATO_PRATICA_AUTORIZZAZIONE") or "").upper()
    if si == "REALIZZATO" or im == "REALIZZATO":
        return "realizzato"
    if si == "CANTIERIZZATO" or im == "CANTIERIZZATO":
        return "autorizzato"
    if sp in ("ANNULLATO", "DECADUTO", "RINUNCIA") or im in ("ANNULLATO", "DECADUTO"):
        return "decaduto"
    if sp in ("AUTORIZZATO", "CONCLUSO") or im in ("AUTORIZZATO", "VALUTAZIONE AMBIENTALE CONCLUSA"):
        return "autorizzato"
    if sp == "IN VALUTAZIONE":
        return "in_iter"
    return "non_noto"


def righe_impianti(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client()
    out = []
    for lid, fonte in IMPIANTI.items():
        f = arcgis_features(f"{IMPIANTI_2122}/{lid}", c, bbox=bbox)
        out += righe_da_feature(
            f, lambda p, fo=fonte: f"Impianto {fo} ({_stato(p).replace('_', ' ')}) – {p.get('ID_AUTOR') or ''}".strip(" –"),
            fonte, lambda p: {"stato": _stato(p), "id_autor": p.get("ID_AUTOR"),
                              "tipo_autorizzazione": p.get("TIPO_AUTORIZZAZIONE"),
                              "stato_pratica": p.get("STATO_PRATICA_AUTORIZZAZIONE"),
                              "stato_impianto": p.get("STATO_IMPIANTO"), "impatto": p.get("IMPATTO")})
    return out, {"nota": "solo elaborazioni: numeri e superfici per fascia, mai le geometrie (licenza non dichiarata)"}


def righe_incendi(testo: str | None = None, c=None, bbox=None) -> tuple[list, dict]:
    """Punti degli incendi (CSV con DATA;COMUNE;LOCALITA';LAT;LONG;TIPOLOGIA;CODICE COL;PROV;ANNO)."""
    from shapely.geometry import Point
    if testo is None:
        r = (c or client()).get(INCENDI_CSV)
        r.raise_for_status()
        testo = r.content.decode("utf-8-sig", errors="replace")
    out = []
    for row in csv.DictReader(io.StringIO(testo.lstrip("﻿")), delimiter=";"):
        try:
            lat, lon = float(str(row.get("LAT")).replace(",", ".")), float(str(row.get("LONG")).replace(",", "."))
        except (TypeError, ValueError):
            continue
        if not (39.5 < lat < 42.5 and 14.5 < lon < 19.0):
            continue
        if bbox and not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
            continue
        tip = (row.get("TIPOLOGIA") or "").strip()
        out.append((Point(lon, lat), f"Incendio {tip.lower() or 'di vegetazione'} del {row.get('DATA', '')} – "
                                     f"{row.get('COMUNE', '')} {row.get("LOCALITA'") or ''}".strip(),
                    str(row.get("ANNO") or "")[:4], {"data": row.get("DATA"), "comune": row.get("COMUNE"),
                                                     "tipologia": tip}))
    return out, {"periodo": "2017–2024", "nota": "punti di innesco/località, non i perimetri"}


def raccogli(c=None, bbox=None) -> dict:
    cache = {}

    def pptr(scelta):
        def f(**_k):
            if "strati" not in cache:
                cache["strati"] = arcgis_strati(PPTR, c)
            return righe_pptr(scelta, c, bbox, cache["strati"])
        return f
    return {
        "pug_pptr_bp_136": pptr("bp_136"), "pug_pptr_bp_142": pptr("bp_142"), "pug_pptr_ucp": pptr("ucp"),
        "pug_pptr_vincolo_idrogeologico": pptr("vincolo"),
        "pug_rr24_non_idonee": lambda **_k: righe_rr24(c, bbox),
        "pug_pai_alluvioni_ap": lambda **_k: righe_pai(PAI_AP, c, bbox, "AP"),
        "pug_pai_alluvioni_mp": lambda **_k: righe_pai(PAI_MP, c, bbox, "MP"),
        "pug_pai_alluvioni_bp": lambda **_k: righe_pai(PAI_BP, c, bbox, "BP"),
        "pug_pai_rischio": lambda **_k: righe_pai(PAI_RISCHIO, c, bbox),
        "pug_sin": lambda **_k: righe_sin(c, bbox),
        "pug_impianti_fer_2122": lambda **_k: righe_impianti(c, bbox),
        "pug_incendi_eventi": lambda **_k: righe_incendi(None, c, bbox),
    }


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    """Scarica e costruisce gli archivi (non servono file temporanei: i servizi danno GeoJSON/Esri JSON)."""
    c = client()
    return costruisci_tutti(MODULO, raccogli(c, bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "pug_pptr_ucp": ("Ulteriori contesti del PPTR (art. 143 c. 1 lett. e D.Lgs. 42/2004): valgono le misure di "
                     "salvaguardia e utilizzazione delle NTA del PPTR (artt. 40–85) e l'accertamento di compatibilità "
                     "paesaggistica (art. 91); per alcuni contesti le NTA dichiarano non ammissibili gli impianti FER."),
    "pug_rr24_non_idonee": ("Aree non idonee del R.R. 24/2010: indicano un'elevata probabilità di esito negativo, non un "
                            "divieto (Corte cost. 156/2026; l'art. 11-bis D.Lgs. 190/2024 non prevede più aree non "
                            "idonee statali). La L.R. 26/2026 non le richiama."),
    "pug_incendi_eventi": ("Punti degli incendi di bosco, macchia e canneti 2017–2024 (Regione Puglia, CC BY 4.0), non "
                           "i perimetri: verificare il catasto comunale delle aree percorse dal fuoco (L. 353/2000 "
                           "art. 10)."),
}


def _note(e: dict, s: dict) -> dict:
    if s["id"] in NOTE and e.get("esito") in ("interferenza", "fascia", "vicino"):
        e["nota"] = ((e.get("nota") or "") + " " + NOTE[s["id"]]).strip()
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx, _note)


def impianti_autorizzati(terreno, ctx: dict, fasce_km=(1, 3, 5, 10, 20)) -> dict:
    """Numeri degli impianti del Censimento FER (DGR 2122/2012) per fascia (cumulativa, distanza minima dal terreno) e
    per stato (realizzato, autorizzato, in_iter, non_noto; i decaduti si contano a parte), con le superfici in ettari.
    Per la tappa 4 (cumulo): solo numeri, mai geometrie (licenza non dichiarata)."""
    import shapely
    p = Path(ctx.get("dati") or DATI) / "pug_impianti_fer_2122.sqlite"
    fasce = sorted(float(f) for f in fasce_km)
    vuoto = {"disponibile": False, "fasce_km": fasce, "fasce": [],
             "fonte": "Regione Puglia – Censimento impianti FER (DGR 2122/2012)"}
    if not p.exists():
        return {**vuoto, "nota": "archivio non ancora preparato sul server"}
    t_m = in_metri(terreno)
    per_imp: dict = {}
    for g, _n, tipo, a in cerca(p, bbox_allargato(terreno, max(fasce) * 1000 + 10)):
        k = (tipo, a.get("id_autor") or id(g))
        x = per_imp.setdefault(k, {"tipo": tipo, "stato": a.get("stato", "non_noto"), "geom": []})
        x["geom"].append(in_metri(g))
    righe = []
    for x in per_imp.values():
        u = shapely.union_all(x["geom"])
        righe.append((x["tipo"], x["stato"], float(t_m.distance(u)) / 1000, float(u.area) / 10000))
    out = []
    for f in fasce:
        dentro = [r for r in righe if r[2] <= f]
        voce = {"km": f, "per_stato": {}}
        for tipo in ("fotovoltaico", "eolico", "biomasse"):
            for st in ("realizzato", "autorizzato", "in_iter", "non_noto", "decaduto"):
                rr = [r for r in dentro if r[0] == tipo and r[1] == st]
                if rr:
                    voce["per_stato"].setdefault(tipo, {})[st] = {"n": len(rr), "ha": round(sum(r[3] for r in rr), 2)}
        out.append(voce)
    return {**vuoto, "disponibile": True, "fasce": out,
            "nota": "impianti del censimento regionale (in esercizio, autorizzati, in iter); decaduti a parte"}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.puglia")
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
