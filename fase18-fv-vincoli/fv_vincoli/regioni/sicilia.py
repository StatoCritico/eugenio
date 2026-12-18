"""Sicilia (18/12/2026, agente isole-sud): piani paesaggistici d'ambito, regie trazzere, reticolo e elettrodotti della
Carta tecnica regionale dal SITR della Regione Siciliana (ArcGIS Server https://map.sitr.regione.sicilia.it/gis/rest/services).

Licenza: **CC BY 4.0** per tutti i dati «presenti, pubblicati e scaricabili» dal portale SITR (pagina «Licenza d'uso»,
https://www.sitr.regione.sicilia.it/licenza-duso/, nota 1752 del 02/02/2021 dell'Area 2 interdipartimentale; letta il
18/12/2026). Attribuzione: «Regione Siciliana – SITR (CC BY 4.0)».

| id                          | fonte (servizi MapServer del SITR)                                          | sostituisce |
|-----------------------------|------------------------------------------------------------------------------|-------------|
| sic_ppr_136                 | piani_paesaggistici/<ambito>_beni_paesaggistici: «aree tutelate – art.136»   | paesaggio_136 |
| sic_ppr_142_acque           | idem, art. 142 lett. a, b, c (costa, laghi, fiumi)                          | paesaggio_142_acque |
| sic_ppr_142_montagne        | idem, lett. d                                                                | paesaggio_142_montagne |
| sic_ppr_142_boschi          | idem, lett. g                                                                | paesaggio_142_boschi |
| sic_ppr_142_umide           | idem, lett. i                                                                | paesaggio_142_umide |
| sic_ppr_142_vulcani         | idem, lett. l                                                                | paesaggio_142_vulcani |
| sic_ppr_142_archeo          | idem, lett. m                                                                | paesaggio_142_archeo |
| sic_ppr_aree_piano          | idem, «aree tutelate – art.134, lett. c» (ulteriori aree tutelate dal piano) | – |
| sic_ppr_beni_archeologici   | idem, «Vincoli archeologici art.10»                                         | – (si somma a Vincoli in Rete) |
| sic_beni_paesaggistici_altri| beni_culturali/beni_paesaggistici: beni del Codice dove non c'è un piano     | – |
|                             | vigente o adottato (Enna, Palermo, Messina ambito 8), senza la categoria     |   |
| sic_ppr_regimi_normativi    | piani_paesaggistici/<ambito>_regimi_normativi: livelli di tutela 1–3 (4 = recupero) | – |
| sic_ppr_livello_3           | nessun archivio: legge sic_ppr_regimi_normativi, solo il livello 3 (18/12/2026)    | – |
| sic_regie_trazzere          | piani_paesaggistici/<ambito>_componenti_paesaggio: regie trazzere e viabilità storica (solo le trazzere) | – |
| sic_reticolo_ctr            | ctr_10000/ctr_2013_dbtrs: «Acque – Corsi d'acqua» (C001, C002), CTR 2012-2013 | reticolo_polizia_idraulica |
| sic_elettrodotti_ctr        | ctr_10000/ctr_2013_dbtrs: «Prod.-Trasp. energia – Reti distribuzione», solo D008 «Elettrodotto» | – |

Ambiti letti (stato dei piani nell'Allegato 1, `allegati.toml`): Agrigento, Caltanissetta, Catania, Messina ambito 9,
Ragusa, Siracusa, Trapani ambito 1 e ambiti 2–3, Egadi, Pelagie. Il piano di Enna è in concertazione e quello di Palermo
è stato ritirato: lì (e a Messina ambito 8) valgono i beni del Codice dello strato `beni_culturali/beni_paesaggistici`,
che il SITR stesso indica «da utilizzare per individuare aree tutelate negli ambiti non coperti da piano paesaggistico
vigente». I nomi degli strati cambiano da un ambito all'altro: si scelgono per parole (art. 136, lett. a…m).

Regie trazzere: demanio regionale (art. 32 dello Statuto), larghezza legale minima 37,68 m (18 canne e 2 palmi), circa
11.000 km in origine, in parte alienati (oltre 25.000 atti di liquidazione). Le carte dei piani hanno l'asse: la fascia
del registro (18,84 m per parte) ricostruisce la larghezza legale. Le linee «trazzera» della viabilità storica non sono
tutte regie trazzere demaniali: va chiesto al Servizio 5 «Demanio trazzerale e usi civici» del Dipartimento dello
sviluppo rurale e territoriale.

Il SITR risponde con l'Esri JSON (anche righe con caratteri Latin-1 non UTF-8: si decodificano con sostituzione) e con la
paginazione (`resultOffset`): niente GDAL.

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.sicilia [--dest DIR]
    python -m fv_vincoli.regioni.sicilia scarica [--dest DIR] [--solo sic_ppr_136 …] [--bbox lon_min lat_min lon_max lat_max]
    python -m fv_vincoli.regioni.sicilia strati      (elenco degli strati dei servizi, per controllo)
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path

from .. import DATI
from . import client, costruisci_tutti, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.sicilia"
REGIONE = "Sicilia"
SITR = "https://map.sitr.regione.sicilia.it/gis/rest/services"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = "Regione Siciliana – SITR (CC BY 4.0)"

# sigla dell'ambito nel SITR → (nome leggibile, stato del piano: Allegato 1 di allegati.toml, verificato il 02/12/2026)
PIANI = {
    "ag": ("Agrigento", "approvato (D.A. 64/GAB del 30/09/2021)"),
    "cl": ("Caltanissetta", "approvato (D.A. 1858/2015)"),
    "ct": ("Catania", "adottato, in salvaguardia (D.A. 31/GAB del 03/10/2018)"),
    "me_ambito9": ("Messina, ambito 9", "adottato, in salvaguardia (D.A. 90 del 03/10/2019)"),
    "rg": ("Ragusa", "approvato (D.A. 32/GAB del 03/10/2018)"),
    "sr": ("Siracusa", "approvato (D.A. 5040 del 20/10/2017)"),
    "tp_ambito1": ("Trapani, ambito 1", "approvato (D.A. 2286 del 20/09/2010)"),
    "tp_ambiti23": ("Trapani, ambiti 2 e 3", "approvato (D.A. 18/GAB del 01/04/2026)"),
    "egadi": ("Isole Egadi", "in concertazione (ricognizione del SITR)"),
    "pelagie": ("Isole Pelagie", "in concertazione (ricognizione del SITR)"),
}
# solo per le regie trazzere: il piano di Enna (in concertazione) ha lo strato delle regie trazzere
PIANI_TRAZZERE = {**PIANI, "en": ("Enna", "in concertazione (ricognizione del SITR)")}

LETTERE = {"a": "sic_ppr_142_acque", "b": "sic_ppr_142_acque", "c": "sic_ppr_142_acque", "d": "sic_ppr_142_montagne",
           "g": "sic_ppr_142_boschi", "i": "sic_ppr_142_umide", "l": "sic_ppr_142_vulcani", "m": "sic_ppr_142_archeo"}
TIPI = {"sic_ppr_136": "art. 136 – notevole interesse pubblico",
        "sic_ppr_142_acque": "art. 142 c. 1 lett. a, b, c – costa, laghi, fiumi",
        "sic_ppr_142_montagne": "art. 142 c. 1 lett. d – montagne oltre 1.200 m",
        "sic_ppr_142_boschi": "art. 142 c. 1 lett. g – boschi",
        "sic_ppr_142_umide": "art. 142 c. 1 lett. i – zone umide",
        "sic_ppr_142_vulcani": "art. 142 c. 1 lett. l – vulcani",
        "sic_ppr_142_archeo": "art. 142 c. 1 lett. m – zone di interesse archeologico",
        "sic_ppr_aree_piano": "art. 134 c. 1 lett. c – aree tutelate dal piano paesaggistico",
        "sic_ppr_beni_archeologici": "art. 10 – beni archeologici vincolati"}
# trazzere nelle righe della viabilità storica: «Trazzera», «Regia trazzera n. …», «R.T. n. …», fonte «Ufficio tecnico
# speciale per le trazzere», campo TRAZZERA
RX_TRAZZERA = re.compile(r"(?i)trazzer|\bR\.\s?T\.\s?n|\bregi[ae]\s+trazz")
CAMPI_NOME = ("NOME", "DENOMINAZI", "DENOM_ST", "DENOM", "NOME_AREA", "NOME_CONTE", "TOPONIMO", "COMUNE", "nome",
              "denominazi", "tipo", "TIPO")
PASSO_LINEE = 0.02          # gradi (~2 km): le linee lunghe si spezzano perché la ricerca per riquadro resti veloce


# ---------------------------------------------------------------------------------------------- lettura dell'Esri JSON
def decodifica(contenuto: bytes) -> dict:
    """JSON del SITR: UTF-8, ma alcune righe (viabilità storica di Catania, «Paternç») hanno byte Latin-1."""
    try:
        return json.loads(contenuto.decode("utf-8"))
    except UnicodeDecodeError:
        return json.loads(contenuto.decode("utf-8", errors="replace"))


def geometria_esri(g: dict):
    """Geometria Esri JSON (già in EPSG:4326) → shapely: anelli → (Multi)Polygon, percorsi → (Multi)LineString,
    x/y → Point. None se vuota o non leggibile."""
    import shapely
    from shapely.geometry import shape
    from ..scaricatori import anelli_esri
    if not g:
        return None
    try:
        if g.get("rings"):
            gj = anelli_esri(g["rings"])
            out = shape(gj) if gj else None
        elif g.get("paths"):
            linee = [shapely.LineString([tuple(p[:2]) for p in path]) for path in g["paths"] if len(path) >= 2]
            out = linee[0] if len(linee) == 1 else (shapely.MultiLineString(linee) if linee else None)
        elif "x" in g and "y" in g and g["x"] is not None:
            out = shapely.Point(g["x"], g["y"])
        else:
            out = None
    except Exception:   # noqa: BLE001 - geometria rotta: si salta
        return None
    if out is None or out.is_empty:
        return None
    if out.geom_type in ("Polygon", "MultiPolygon") and not out.is_valid:
        from ..scaricatori import solo_poligoni
        out = solo_poligoni(shapely.make_valid(out))
    return out if out is not None and not out.is_empty else None


def feature_esri(d: dict) -> list[tuple]:
    """(geometria shapely, attributi) delle feature di una risposta `query` del SITR."""
    out = []
    for f in d.get("features") or []:
        g = geometria_esri(f.get("geometry") or {})
        if g is not None:
            out.append((g, dict(f.get("attributes") or {})))
    return out


def spezza_linee(g, passo: float = PASSO_LINEE) -> list:
    """Una (Multi)LineString lunga in pezzi di al più `passo` gradi; poligoni e punti restano interi."""
    from shapely.ops import substring
    if g.geom_type == "MultiLineString":
        return [p for parte in g.geoms for p in spezza_linee(parte, passo)]
    if g.geom_type != "LineString" or g.length <= passo:
        return [g]
    n = int(g.length // passo) + 1
    passo_n = g.length / n
    return [s for k in range(n) if not (s := substring(g, k * passo_n, (k + 1) * passo_n)).is_empty]


def query_pagine(layer_url: str, c=None, where: str = "1=1", bbox: tuple | None = None, pagina: int = 500,
                 pausa: float = 0.2, tentativi: int = 4):
    """Feature di uno strato MapServer del SITR a pagine (`resultOffset`), in EPSG:4326; con il riquadro lon/lat solo
    quelle che lo toccano. Una pagina alla volta (generatore di elenchi di (geometria, attributi))."""
    c = c or client(300)
    p = {"where": where, "outFields": "*", "returnGeometry": "true", "outSR": 4326, "f": "json",
         "resultRecordCount": pagina}
    if bbox:
        p.update({"geometry": ",".join(f"{v:.6f}" for v in bbox), "geometryType": "esriGeometryEnvelope",
                  "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"})
    inizio = 0
    while True:
        err = None
        for k in range(tentativi):
            try:
                r = c.get(f"{layer_url}/query", params={**p, "resultOffset": inizio})
                r.raise_for_status()
                d = decodifica(r.content)
                if "error" in d:
                    raise RuntimeError(f"{layer_url}: {d['error']}")
                break
            except Exception as e:   # noqa: BLE001
                err = e
                time.sleep(2 * (k + 1))
        else:
            raise RuntimeError(f"{layer_url} non risponde: {err}")
        fs = d.get("features") or []
        if not fs:
            return
        yield feature_esri(d)
        inizio += len(fs)
        if not d.get("exceededTransferLimit"):
            return
        if pausa:
            time.sleep(pausa)


def flusso(gen, sid: str):
    """Le righe come flusso (gli strati grandi non stanno in memoria: reticolo, regimi normativi), ma con un errore
    subito se non c'è nessun elemento, come per gli elenchi (`costruisci_strato` non lo vede in un generatore)."""
    import itertools
    it = iter(gen)
    primo = next(it, None)
    if primo is None:
        raise RuntimeError(f"{sid}: nessun elemento")
    return itertools.chain([primo], it)


def strati_servizio(servizio: str, c=None) -> list[dict]:
    """Strati di un MapServer del SITR: [{"id", "name", "geometryType"}]."""
    c = c or client(120)
    r = c.get(f"{SITR}/{servizio}/MapServer", params={"f": "json"})
    r.raise_for_status()
    return decodifica(r.content).get("layers") or []


# ---------------------------------------------------------------------------------------------- classificazione
def classifica_bene(nome_strato: str) -> str | None:
    """Id dello strato di EuGEnio per un sottostrato «beni paesaggistici» di un piano (dal nome, che cambia da un ambito
    all'altro: «aree fiumi 150m.- art.142, lett. c, D.lgs.42/04», «aree tutelate - art.134 lett. c  D.lgs.42-04», …)."""
    n = " ".join(str(nome_strato or "").lower().split())
    if re.search(r"art\.?\s*136", n):
        return "sic_ppr_136"
    if re.search(r"art\.?\s*134", n) and re.search(r"lett\.?\s*c\b", n):
        return "sic_ppr_aree_piano"
    if re.search(r"art\.?\s*10\b", n) and "archeolog" in n:
        return "sic_ppr_beni_archeologici"
    m = re.search(r"142[,\s]*lett\.?\s*([a-m])\b", n)
    if m:
        return LETTERE.get(m.group(1))          # lett. f (parchi e riserve) → None: valgono le aree protette
    return None


def nome_elemento(a: dict, tipo: str) -> str:
    for k in CAMPI_NOME:
        v = a.get(k)
        if isinstance(v, str) and v.strip():
            return f"{tipo}: {' '.join(v.split())[:120]}"
    return tipo


def attributi_bene(a: dict, ambito: str) -> dict:
    nome, stato = PIANI.get(ambito, (ambito, ""))
    out = {"ambito": nome, "piano": stato}
    for k in ("COMUNE", "NOME", "DATA_DECRE", "DATA_GURS", "V_PUB", "provincia", "categoria"):
        v = a.get(k)
        if v not in (None, "", " "):
            out[k.lower()] = v if isinstance(v, (str, int, float)) else str(v)
    return out


def e_trazzera(nome_strato: str, a: dict) -> bool:
    """Una riga della viabilità storica è una trazzera? Strati «regie trazzere» interi; altrimenti dai valori (o da un
    campo «TRAZZERA» valorizzato)."""
    if "trazzer" in str(nome_strato or "").lower():
        return True
    for k, v in a.items():
        if "trazzer" in str(k).lower() and v not in (None, "", " ", 0):
            return True
        if isinstance(v, str) and RX_TRAZZERA.search(v):
            return True
    return False


def livello_tutela(a: dict) -> int | None:
    """Livello di tutela dei regimi normativi (1–3; 4 = aree di recupero), dai campi che cambiano da un ambito all'altro
    (LIV_TUTELA, L_TUTELA, LIV_TUT, grado, REGI_NORM, regime_nor)."""
    for k in ("LIV_TUTELA", "L_TUTELA", "LIV_TUT", "grado", "GRADO", "REGI_NORM", "regime_nor", "CAT_TUTELA"):
        v = a.get(k)
        if v in (None, "", " "):
            continue
        m = re.search(r"([1-4])", str(v))
        if m:
            return int(m.group(1))
    return None


# ---------------------------------------------------------------------------------------------- raccolta (solo host)
def _righe_beni(sid: str, c=None, bbox=None, cache: dict | None = None) -> tuple[list, dict]:
    c = c or client(300)
    cache = cache if cache is not None else {}
    righe, letti = [], []
    for amb in PIANI:
        servizio = f"piani_paesaggistici/{amb}_beni_paesaggistici"
        if servizio not in cache:
            try:
                cache[servizio] = strati_servizio(servizio, c)
            except Exception as e:   # noqa: BLE001 - un ambito che non risponde non ferma gli altri
                log.warning("%s: %s", servizio, e)
                cache[servizio] = []
        for st in cache[servizio]:
            if classifica_bene(st.get("name")) != sid:
                continue
            letti.append(f"{servizio}/{st['id']}")
            for pagina in query_pagine(f"{SITR}/{servizio}/MapServer/{st['id']}", c, bbox=bbox, pagina=200):
                for g, a in pagina:
                    if g.geom_type not in ("Polygon", "MultiPolygon"):
                        continue
                    righe.append((g, nome_elemento(a, f"{TIPI[sid]} ({PIANI[amb][0]})"), TIPI[sid], attributi_bene(a, amb)))
    if not letti:
        raise RuntimeError(f"{sid}: nessun sottostrato trovato nei servizi dei piani")
    return righe, {"strati_sitr": letti, "edizione": "SITR, piani paesaggistici d'ambito"}


def _righe_altri(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(300)
    tipo = "beni paesaggistici del D.Lgs. 42/2004 (senza piano vigente)"
    righe = []
    for pagina in query_pagine(f"{SITR}/beni_culturali/beni_paesaggistici/MapServer/0", c, bbox=bbox, pagina=200):
        for g, a in pagina:
            if g.geom_type in ("Polygon", "MultiPolygon"):
                prov = str(a.get("provincia") or "").strip()
                righe.append((g, f"{tipo}{' – ' + prov if prov else ''}", tipo, {"provincia": prov}))
    return righe, {"edizione": "SITR, beni_culturali/beni_paesaggistici (Enna, Palermo, Messina ambito 8)"}


def _righe_regimi(c=None, bbox=None) -> tuple:
    c = c or client(300)
    letti = []
    servizi = []
    for amb in PIANI:
        servizio = f"piani_paesaggistici/{amb}_regimi_normativi"
        try:
            strati = strati_servizio(servizio, c)
        except Exception as e:   # noqa: BLE001
            log.warning("%s: %s", servizio, e)
            continue
        for st in strati:
            n = str(st.get("name") or "").lower()
            if not ("regim" in n or "indirizzi e direttive" in n):
                continue
            letti.append(f"{servizio}/{st['id']}")
            servizi.append((amb, f"{SITR}/{servizio}/MapServer/{st['id']}"))
    if not letti:
        raise RuntimeError("sic_ppr_regimi_normativi: nessuno strato dei regimi normativi")

    def righe():
        for amb, url in servizi:
            for pagina in query_pagine(url, c, bbox=bbox, pagina=200):
                for g, a in pagina:
                    if g.geom_type not in ("Polygon", "MultiPolygon"):
                        continue
                    liv = livello_tutela(a)
                    if liv is None:
                        continue
                    pl = next((str(a[k]).strip() for k in ("PL", "Paesaggio", "AMBITO_1") if a.get(k) not in (None, "", " ")), "")
                    ctx = next((str(a[k]).strip() for k in ("CONTESTO", "CONTESTO_1", "CONTEST", "Cod_Cont", "denominazi")
                                if a.get(k) not in (None, "", " ")), "")
                    tipo = "aree di recupero" if liv == 4 else f"livello di tutela {liv}"
                    nome = f"{PIANI[amb][0]}: " + ", ".join(x for x in (f"paesaggio locale {pl}" if pl else "",
                                                                       f"contesto {ctx}" if ctx else "", tipo) if x)
                    yield g, nome, tipo, {"ambito": PIANI[amb][0], "piano": PIANI[amb][1], "livello": liv}
    return flusso(righe(), "sic_ppr_regimi_normativi"), {"strati_sitr": letti,
                                                       "edizione": "SITR, regimi normativi dei piani paesaggistici d'ambito"}


def _righe_trazzere(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(300)
    righe, letti = [], []
    for amb in PIANI_TRAZZERE:
        servizio = f"piani_paesaggistici/{amb}_componenti_paesaggio"
        try:
            strati = strati_servizio(servizio, c)
        except Exception as e:   # noqa: BLE001
            log.warning("%s: %s", servizio, e)
            continue
        for st in strati:
            n = str(st.get("name") or "").lower()
            if not re.search(r"trazzer|viabilit|percors", n) or "panoram" in n:
                continue
            letti.append(f"{servizio}/{st['id']}")
            for pagina in query_pagine(f"{SITR}/{servizio}/MapServer/{st['id']}", c, bbox=bbox, pagina=1000):
                for g, a in pagina:
                    if g.geom_type not in ("LineString", "MultiLineString") or not e_trazzera(st.get("name"), a):
                        continue
                    nome = nome_elemento(a, "trazzera")
                    if nome == "trazzera":
                        nome = f"trazzera ({PIANI_TRAZZERE[amb][0]})"
                    for pezzo in spezza_linee(g):
                        righe.append((pezzo, nome, "regia trazzera", {"ambito": PIANI_TRAZZERE[amb][0],
                                                                      "strato_piano": st.get("name")}))
    if not letti:
        raise RuntimeError("sic_regie_trazzere: nessuno strato della viabilità storica")
    return righe, {"strati_sitr": letti, "larghezza_legale_m": 37.68,
                   "edizione": "SITR, componenti del paesaggio dei piani d'ambito (viabilità storica e regie trazzere)"}


def _strato_ctr(parole: tuple[str, ...], c=None) -> int:
    for st in strati_servizio("ctr_10000/ctr_2013_dbtrs", c):
        n = str(st.get("name") or "").lower()
        if all(p in n for p in parole):
            return int(st["id"])
    raise RuntimeError(f"CTR 2012-2013: nessuno strato con {parole}")


def _righe_reticolo(c=None, bbox=None) -> tuple:
    c = c or client(300)
    n = _strato_ctr(("acque", "corsi d"), c)

    def righe():                     # ~187.000 linee: flusso, non elenco
        for pagina in query_pagine(f"{SITR}/ctr_10000/ctr_2013_dbtrs/MapServer/{n}", c,
                                   where="CODICE IN ('C001','C002')", bbox=bbox, pagina=1000):
            for g, a in pagina:
                if g.geom_type not in ("LineString", "MultiLineString"):
                    continue
                tipo = str(a.get("DESCRIZION") or "corso d'acqua").strip()
                for pezzo in spezza_linee(g):
                    yield pezzo, tipo, tipo, {"codice": a.get("CODICE"), "foglio": a.get("FOGLIO")}
    return flusso(righe(), "sic_reticolo_ctr"), {"strato_ctr": n, "filtro": "CODICE IN ('C001','C002')", "edizione": "CTR 1:10.000 2012-2013"}


def _righe_elettrodotti(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(300)
    n = _strato_ctr(("energia", "reti"), c)
    righe = []
    for pagina in query_pagine(f"{SITR}/ctr_10000/ctr_2013_dbtrs/MapServer/{n}", c, where="CODICE = 'D008'",
                               bbox=bbox, pagina=1000):
        for g, a in pagina:
            if g.geom_type in ("LineString", "MultiLineString"):
                for pezzo in spezza_linee(g):
                    righe.append((pezzo, "elettrodotto (CTR 2012-2013)", "elettrodotto", {"foglio": a.get("FOGLIO")}))
    return righe, {"strato_ctr": n, "filtro": "CODICE = 'D008'", "edizione": "CTR 1:10.000 2012-2013 (senza tensione)"}


def raccogli(c=None, bbox=None) -> dict:
    cache: dict = {}
    out = {sid: (lambda sid=sid, **_k: _righe_beni(sid, c, bbox, cache)) for sid in TIPI}
    out.update({"sic_beni_paesaggistici_altri": lambda **_k: _righe_altri(c, bbox),
                "sic_ppr_regimi_normativi": lambda **_k: _righe_regimi(c, bbox),
                "sic_regie_trazzere": lambda **_k: _righe_trazzere(c, bbox),
                "sic_reticolo_ctr": lambda **_k: _righe_reticolo(c, bbox),
                "sic_elettrodotti_ctr": lambda **_k: _righe_elettrodotti(c, bbox)})
    return out


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(300), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "sic_regie_trazzere": "Regie trazzere: demanio regionale (art. 32 dello Statuto), larghezza legale minima 37,68 m "
                          "dall'asse della carta del piano paesaggistico. Molti tratti sono stati alienati o legittimati e "
                          "alcune «trazzere» della viabilità storica non sono demaniali: chiedere al Servizio 5 «Demanio "
                          "trazzerale e usi civici» della Regione se il tratto è demaniale e se serve una concessione "
                          "(anche per cavidotti ed elettrodotti).",
    "sic_reticolo_ctr": "Corsi d'acqua della Carta tecnica regionale 2012-2013: la fascia di 10 m del R.D. 523/1904 vale "
                        "per le acque pubbliche; se il corso d'acqua è demaniale va chiesto all'Ufficio del Genio civile.",
    "sic_elettrodotti_ctr": "Elettrodotto della CTR 2012-2013, senza tensione: distanza di prima approssimazione (DPA) e "
                            "servitù da chiedere al gestore della linea.",
    "sic_beni_paesaggistici_altri": "Beni del Codice dove il piano paesaggistico non è vigente né adottato (Enna, Palermo, "
                                    "Messina ambito 8): la carta non dice la categoria (art. 136 o 142).",
}


def _nota_regimi(e: dict) -> str:
    livelli = set()
    for x in e.get("elementi") or []:
        m = re.search(r"livello di tutela (\d)", str(x.get("tipo") or ""))
        if m:
            livelli.add(int(m.group(1)))
    if 3 in livelli:            # strato sic_ppr_livello_3 (esclude per legge, decisione di Paolo del 18/12/2026)
        return ("Livello di tutela 3: le norme dei piani paesaggistici siciliani vi escludono di regola le nuove "
                "costruzioni e gli impianti a terra (esclude per legge); leggere l'articolo del paesaggio locale per le "
                "eccezioni (norme modificate dal D.A. 25/GAB del 10/06/2026).")
    if livelli:
        return ("Livelli di tutela 1–2: interventi ammessi con l'autorizzazione paesaggistica e le prescrizioni del "
                "paesaggio locale (norme modificate dal D.A. 25/GAB del 10/06/2026).")
    return ""


def _note(e: dict, s: dict) -> dict:
    if e.get("esito") not in ("interferenza", "fascia", "vicino"):
        return e
    testo = _nota_regimi(e) if s["id"] in ("sic_ppr_regimi_normativi", "sic_ppr_livello_3") else NOTE.get(s["id"], "")
    if testo:
        e["nota"] = ((e.get("nota") or "") + " " + testo).strip()
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx, note=_note)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.sicilia")
    a.add_argument("comando", choices=("scarica", "costruisci", "strati"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if x.comando == "strati":
        c = client(120)
        out = {}
        for amb in PIANI_TRAZZERE:
            for tema in ("beni_paesaggistici", "componenti_paesaggio", "regimi_normativi"):
                srv = f"piani_paesaggistici/{amb}_{tema}"
                try:
                    out[srv] = [(s["id"], s["name"], classifica_bene(s["name"]) if tema == "beni_paesaggistici" else "")
                                for s in strati_servizio(srv, c)]
                except Exception as e:   # noqa: BLE001
                    out[srv] = f"errore: {e}"
    else:
        out = scarica(x.dest, x.solo, tuple(x.bbox) if x.bbox else None)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
