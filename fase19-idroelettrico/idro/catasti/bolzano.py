"""Provincia autonoma di Bolzano – Derivazioni d'acqua (`p_bz-Hydrology:WaterDerivations`), solo uso idroelettrico.

Strato WFS dell'Agenzia provinciale per l'ambiente (Ufficio gestione risorse idriche), licenza CC0 1.0 (metadato del
geocatalogo civis.bz.it e scheda https://data.civis.bz.it/dataset/derivazioni). Il 20/12/2026, con
`DER_USE_I = 'idroelettrico'`: 1.948 punti, 1.043 prese (DER_TYPE P) e 905 restituzioni (R), 941 pratiche (PLA_CODE).
Le 164 pratiche a uso «forza motrice» non si prendono (possono essere vecchi impianti meccanici).

Campi letti: tipo di punto (P/R e testo), corpo idrico (WB_TYPE, WB_CODE, WB_NAME_I), DER_AMOUNT, BASIN_AREA, PLA_CODE,
DOCUMENT (estremi del decreto, es. «D/210/0»), comune. **Non** si scaricano comune catastale e particella (CAD_*):
sono riferimenti catastali. Lo strato non ha titolari, potenza, portate né stato della concessione.

Attenzione: `DER_AMOUNT`, contro il nome, **non è una portata ma la quota del punto (m s.l.m.)** (verificato il
19/12/2026 con le mediane per comune: Bolzano 241 m, Curon Venosta 1.880 m); va in `quota_m`. `BASIN_AREA` è l'area
del bacino sotteso dal punto, in km² secondo l'ordine di grandezza dei valori (l'unità non è dichiarata nei metadati):
va in `bacino_km2` (sulla presa, e sulla centrale e sulla restituzione quando il punto di restituzione lo ha).

Scelte (contratto in `idro/catasti/__init__.py`):

* una **centrale** per pratica, alla **restituzione** (`posizione="restituzione"`); se la pratica ha più restituzioni,
  quella più **bassa** (DER_AMOUNT minore: la più a valle, dove di solito sta l'ultima centrale), a parità o senza quota
  quella con DER_NR minore; le altre restituzioni diventano elementi `restituzione` collegati alla centrale
  (`collegato_a` verso «monte»);
* pratiche senza restituzione (48 il 20/12): la centrale va al **baricentro** delle prese (`posizione="baricentro"`;
  con una sola presa coincide con la presa);
* ogni presa è un elemento `presa` con `collegato_a=[{"verso": "valle", "id": <centrale>}]`;
* `salto_m` della centrale = quota della presa più alta − quota della restituzione scelta, solo se positivo: è il salto
  lordo dalle quote del catasto (`salto_da` lo dice), non quello di concessione;
* coordinate chieste in EPSG:25832 (al centimetro) e riproiettate qui: in EPSG:4326 il servizio le tronca a 4 decimali
  (~10 m).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_bolzano"
NOME = "Provincia autonoma di Bolzano – Derivazioni d'acqua (uso idroelettrico)"
LICENZA = "CC0 1.0"
ATTRIBUZIONE = ("Provincia autonoma di Bolzano – Alto Adige, Agenzia provinciale per l'ambiente e la tutela del clima: "
                "«Derivazioni / Ableitungen» (p_bz-Hydrology:WaterDerivations), CC0 1.0")
URL = "https://geoservices1.civis.bz.it/geoserver/p_bz-Hydrology/ows"
STRATO = "p_bz-Hydrology:WaterDerivations"
CAMPI = ("DER_NR", "DER_TYPE", "DER_TEXT_I", "WB_TYPE", "WB_CODE", "WB_NAME_I", "DER_AMOUNT", "BASIN_AREA", "PLA_CODE",
         "DER_USE_I", "DOCUMENT", "MUN_NAME_I", "SHAPE")
FILTRO = "DER_USE_I='idroelettrico'"
CRS = "EPSG:25832"
PAGINA = 1000
TABELLA = "p_bz-Hydrology:WaterDerivations"


def _url(inizio: int, pagina: int = PAGINA) -> str:
    q = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": STRATO,
         "outputFormat": "application/json", "srsName": CRS, "propertyName": ",".join(CAMPI), "CQL_FILTER": FILTRO,
         "sortBy": "DER_NR", "count": pagina, "startIndex": inizio}
    return f"{URL}?{urllib.parse.urlencode(q)}"


def scarica(dest: Path, pagina: int = PAGINA) -> Path:
    """Tutti i punti a uso idroelettrico (filtro lato server), a pagine di `pagina`, in un FeatureCollection solo."""
    feat, crs, inizio, attesi = [], None, 0, None
    while True:
        d = json.loads(I._apri(_url(inizio, pagina)).decode("utf-8"))
        if "features" not in d:
            raise RuntimeError(f"Bolzano: risposta del WFS senza elementi: {str(d)[:300]}")
        feat += d["features"]
        crs = crs or d.get("crs")
        attesi = d.get("numberMatched", attesi)
        n = len(d["features"])
        if n < pagina or (isinstance(attesi, int) and len(feat) >= attesi):
            break
        inizio += n
    if not feat:
        raise RuntimeError("Bolzano: nessuna derivazione idroelettrica nella risposta del WFS")
    out = {"type": "FeatureCollection", "crs": crs, "numberMatched": attesi, "features": feat, "url": URL,
           "filtro": FILTRO, "scaricato": dt.datetime.now().isoformat(timespec="seconds")}
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    log.info("bolzano: %d punti scaricati", len(feat))
    return dest


def _comune(v) -> str | None:
    s = I._testo(v)
    return s.title() if s else None


def _corpo(p: dict) -> dict:
    """Corpo idrico nei campi giusti: corso d'acqua → `fiume`, sorgente → `sorgente`, lago/invaso → `lago`."""
    nome, tipo = I._testo(p.get("WB_NAME_I")), I._testo(p.get("WB_TYPE")).upper()
    chiave = {"ACCO": "fiume", "SORG": "sorgente", "ACST": "lago", "IDRO": "lago"}.get(tipo, "corpo_idrico_nome")
    return {chiave: nome or None, "codice_corso_acqua": I._testo(p.get("WB_CODE")) or None}


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    crs = ((d.get("crs") or {}).get("properties") or {}).get("name") or CRS
    epsg = re.search(r"(\d{4,5})$", crs)
    trasf = Transformer.from_crs(f"EPSG:{epsg.group(1) if epsg else 25832}", "EPSG:4326", always_xy=True)
    pratiche: dict[str, list[dict]] = defaultdict(list)
    for f in d.get("features") or []:
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        if I._testo(p.get("DER_USE_I")).lower() not in ("", "idroelettrico"):
            continue
        co = g.get("coordinates") or []
        pratica = I._pratica(p.get("PLA_CODE"))
        if len(co) < 2 or not pratica:
            continue
        lon, lat = trasf.transform(float(co[0]), float(co[1]))
        pratiche[pratica].append({"p": p, "lon": lon, "lat": lat, "nr": I._num(p.get("DER_NR")) or 0.0,
                                  "quota": I._num(p.get("DER_AMOUNT")), "tipo": I._testo(p.get("DER_TYPE")).upper()})
    out = []
    for pratica, punti in sorted(pratiche.items()):
        prese = sorted((x for x in punti if x["tipo"] == "P"), key=lambda x: x["nr"])
        rest = sorted((x for x in punti if x["tipo"] == "R"),
                      key=lambda x: (x["quota"] is None, x["quota"] if x["quota"] is not None else 0.0, x["nr"]))
        if not prese and not rest:
            continue
        idc = f"c-{pratica}"
        documenti = sorted({I._testo(x["p"].get("DOCUMENT")) for x in punti} - {""})
        prima = (prese or rest)[0]
        corpo = _corpo(prima["p"])
        nome_corpo = next((v for k, v in corpo.items() if k != "codice_corso_acqua" and v), "")
        if rest:
            c = rest[0]
            lon, lat, pos, quota = c["lon"], c["lat"], "restituzione", c["quota"]
            comune, bacino = _comune(c["p"].get("MUN_NAME_I")), I._num(c["p"].get("BASIN_AREA")) or None
        else:
            lon = sum(x["lon"] for x in prese) / len(prese)
            lat = sum(x["lat"] for x in prese) / len(prese)
            pos, quota, comune = "baricentro", None, _comune(prima["p"].get("MUN_NAME_I"))
            bacino = None
        quote_prese = [x["quota"] for x in prese if x["quota"] is not None]
        salto = round(max(quote_prese) - quota, 2) if quote_prese and quota is not None else None
        out.append(I._elemento(
            FONTE, idc, "centrale", lon, lat, " – ".join(x for x in (nome_corpo, comune) if x) or f"derivazione {pratica}",
            pratica=pratica, documento="; ".join(documenti) or None, comune=comune, quota_m=quota, bacino_km2=bacino,
            salto_m=salto if salto and salto > 0 else None,
            salto_da="quote del catasto (presa più alta − restituzione)" if salto and salto > 0 else None,
            n_prese=len(prese), n_restituzioni=len(rest), posizione=pos, licenza=LICENZA, tabella=TABELLA,
            **{k: v for k, v in corpo.items()}))
        for x in prese:
            p = x["p"]
            corpo_p = _corpo(p)
            nome_p = next((v for k, v in corpo_p.items() if k != "codice_corso_acqua" and v), "")
            out.append(I._elemento(
                FONTE, f"p-{int(x['nr'])}", "presa", x["lon"], x["lat"], f"Presa {nome_p}".strip(),
                collegato_a=[{"verso": "valle", "id": idc}], pratica=pratica,
                documento=I._testo(p.get("DOCUMENT")) or None, tipo_punto=I._testo(p.get("DER_TEXT_I")) or None,
                quota_m=x["quota"], bacino_km2=I._num(p.get("BASIN_AREA")) or None,
                comune=_comune(p.get("MUN_NAME_I")), posizione="esatta", licenza=LICENZA, tabella=TABELLA, **corpo_p))
        for x in rest[1:]:
            p = x["p"]
            corpo_r = _corpo(p)
            nome_r = next((v for k, v in corpo_r.items() if k != "codice_corso_acqua" and v), "")
            out.append(I._elemento(
                FONTE, f"r-{int(x['nr'])}", "restituzione", x["lon"], x["lat"], f"Restituzione {nome_r}".strip(),
                collegato_a=[{"verso": "monte", "id": idc}], pratica=pratica,
                documento=I._testo(p.get("DOCUMENT")) or None, tipo_punto=I._testo(p.get("DER_TEXT_I")) or None,
                quota_m=x["quota"], bacino_km2=I._num(p.get("BASIN_AREA")) or None, comune=_comune(p.get("MUN_NAME_I")),
                posizione="esatta", licenza=LICENZA, tabella=TABELLA, **corpo_r))
    log.info("bolzano: %s", dict(Counter(e["tipo"] for e in out)))
    return out
