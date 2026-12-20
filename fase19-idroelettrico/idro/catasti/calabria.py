"""Regione Calabria – «Derivazioni Superficiali» (20/12/2026).

Dataset del catalogo regionale `dati.regione.calabria.it/catalogo/derivazioni-superficiali` (ripreso su dati.gov.it),
GeoJSON in CRS84. Il 20/12/2026: 121 punti, di cui 37 a uso idroelettrico (31 «Idroelettrico» + 6 «IDROELETTRICO») e
2 a «Forza motrice» (una pratica di Lamezia Terme, presa e restituzione); il contratto dei catasti conta la forza
motrice come uso idroelettrico, quindi si tengono anche quei 2 (39 punti, 24 pratiche). Copertura parziale: soprattutto
le pratiche di Catanzaro, poi Crotone e Cosenza, decreti 2013–2020; manca Reggio Calabria.

Licenza: la scheda del CKAN regionale dice «CC-BY-4.0», quella di dati.gov.it «Pubblico dominio»; si usa CC BY 4.0, la
più prudente (si attribuisce la fonte).

Campi usati: `DISCIPLINA` (codice della pratica: lega presa, restituzione e coclee), `CONCESSION` (decreto e data),
`COMUNE`, `TIPO` («Opera di presa», «Restituzione», «Coclea», «SUPERFICIALE» = punto di presa), `QUOTA` (m s.l.m., testo),
`USO`, `PORTATA_CO` (l/s: con la quota di presa e di restituzione dà la potenza dichiarata, per esempio Platania
58 l/s × 70,3 m → 40 kW contro 38,56 kW), `POTENZA` (kW, testo con separatori misti: «2.327,74», «1902,85», «248.44»),
`ID`. **Non si leggono** `INTESTAZIO` (titolare, spesso persona fisica), `FOGLIO` e `PARTICELLA` (riferimenti catastali):
`scarica` li toglie già dal file salvato.

Elementi:
* per ogni pratica con presa (e restituzione) una **centrale**: alla restituzione se c'è (`posizione` "restituzione"),
  altrimenti al punto di presa (`posizione` "presa"); `potenza_concessione_kw` da `POTENZA` (potenza nominale di
  concessione: non è la potenza installata, quindi niente `potenza_mw`, come per Arpae), `salto_m` = quota di presa −
  quota di restituzione, `q_media_m3s` da `PORTATA_CO` (portata media di concessione in l/s);
* una **presa** per ogni punto di presa, collegata alla centrale (`collegato_a` verso valle); le restituzioni in più
  come elementi `restituzione` collegati alla centrale;
* ogni **coclea** (vite idrodinamica: presa, macchina e restituzione nello stesso punto) è una centrale a sé con
  `posizione` "esatta" e la sua potenza: la pratica KR51/2019 ha tre coclee con potenze e quote diverse.
"""
from __future__ import annotations

import json
import logging
import re
from collections import Counter, defaultdict
from pathlib import Path

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_calabria"
NOME = "Regione Calabria – Derivazioni superficiali (uso idroelettrico)"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = ("Regione Calabria, «Derivazioni Superficiali» (dati.regione.calabria.it), CC BY 4.0 "
                "(su dati.gov.it la scheda indica «Pubblico dominio»; si attribuisce comunque la fonte)")
SCHEDA = "https://dati.regione.calabria.it/catalogo/derivazioni-superficiali"
URL = ("https://dati.regione.calabria.it/opendata/dataset/aa983880-68be-4c0e-bdb7-2644dbb8d1c1/resource/"
       "a4fcf2ec-e2ba-42a4-a0e5-2b87818c43e0/download/derivazioni_superficiali.geojson")
TABELLA = "Regione Calabria derivazioni_superficiali"

# campi tenuti nel file salvato: niente titolare (INTESTAZIO) né foglio e particella catastali
CAMPI = ("ID", "DISCIPLINA", "CONCESSION", "COMUNE", "TIPO", "QUOTA", "USO", "PORTATA_CO", "POTENZA", "VOLUME_CON")
# bbox larga della Calabria (lon_min, lat_min, lon_max, lat_max)
BBOX = (15.5, 37.85, 17.3, 40.2)


def numero(v) -> float | None:
    """Numero da un testo italiano o inglese: «2.327,74» → 2327.74, «1902,85» → 1902.85, «248.44» → 248.44,
    «999.00» → 999.0, «892» → 892.0, «1.500» → 1500.0 (punto seguito da gruppi di tre cifre = migliaia, tranne «0.xxx»).
    Con punto e virgola insieme il separatore decimale è l'ultimo dei due."""
    if v is None or isinstance(v, (int, float)):
        return I._num(v)
    s = re.sub(r"\s+", "", str(v)).replace("'", "")
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if s.count(",") == 1 else s.replace(",", "")
    elif re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+", s):
        s = s.replace(".", "")
    return I._num(s)


def portata_m3s(q_ls, kw=None) -> float | None:
    """`PORTATA_CO` (l/s) in m³/s. Si scarta se con la potenza dichiarata darebbe un salto sotto 1/3 di metro
    (9,81·Q·1 m > 3·kW): è un errore del dato (Tarsia, pratica 112/2019: 115.900 l/s per 248 kW)."""
    q = numero(q_ls)
    if not q or q <= 0:
        return None
    q = q / 1000.0
    if kw and 9.81 * q > 3 * kw:
        return None
    return round(q, 4)


def idroelettrico(uso) -> bool:
    u = I.norma(uso)
    return "idroelettric" in u or "forza motrice" in u


def scarica(dest: Path) -> Path:
    """Scarica il GeoJSON regionale e salva solo i punti a uso idroelettrico, con i soli campi di `CAMPI`."""
    d = json.loads(I._apri(URL).decode("utf-8"))
    tutte = d.get("features") or []
    if not tutte:
        raise RuntimeError("Calabria: nessun punto nel GeoJSON delle derivazioni superficiali")
    feat = [{"type": "Feature", "geometry": f.get("geometry"),
             "properties": {k: (f.get("properties") or {}).get(k) for k in CAMPI}}
            for f in tutte if idroelettrico((f.get("properties") or {}).get("USO"))]
    out = {"type": "FeatureCollection", "url": URL, "scheda": SCHEDA, "crs": d.get("crs"),
           "punti_totali": len(tutte), "features": feat}
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    log.info("cat_calabria: %d punti idroelettrici su %d", len(feat), len(tutte))
    return dest


def _ruolo(tipo) -> str:
    t = I.norma(tipo)
    if "restituz" in t:
        return "restituzione"
    if "coclea" in t:
        return "coclea"
    return "presa"                                      # «Opera di presa», «SUPERFICIALE»


def _comune(v) -> str | None:
    s = I._testo(v)
    return s.title() if s else None


def _id(p) -> str:
    x = I._num(p.get("ID"))
    return str(int(x)) if x is not None and x == int(x) else I._testo(p.get("ID"))


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    pratiche: dict[str, list] = defaultdict(list)
    for f in d.get("features") or []:
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        co = g.get("coordinates") or []
        if g.get("type") != "Point" or len(co) < 2 or not idroelettrico(p.get("USO")):
            continue
        pratica = I._pratica(p.get("DISCIPLINA")) or f"ID{_id(p)}"
        pratiche[pratica].append((p, float(co[0]), float(co[1])))
    out = []
    comuni = dict(licenza=LICENZA, tabella=TABELLA)
    for pratica, punti in pratiche.items():
        ruoli = defaultdict(list)
        for x in punti:
            ruoli[_ruolo(x[0].get("TIPO"))].append(x)
        for p, lon, lat in ruoli["coclea"]:
            kw = numero(p.get("POTENZA"))
            q = portata_m3s(p.get("PORTATA_CO"), kw)
            out.append(I._elemento(
                FONTE, f"coc-{_id(p)}", "centrale", lon, lat, f"Coclea {pratica} – {_comune(p.get('COMUNE')) or ''}".strip(" –"),
                potenza_concessione_kw=kw, q_media_m3s=q,
                quota_m=numero(p.get("QUOTA")), pratica=pratica, atto=I._testo(p.get("CONCESSION")) or None,
                comune=_comune(p.get("COMUNE")), uso=I._testo(p.get("USO")).lower() or None,
                turbina="coclea", posizione="esatta", **comuni))
        prese, rest = ruoli["presa"], ruoli["restituzione"]
        if not prese and not rest:
            continue
        base = (rest or prese)[0]
        p0, lon0, lat0 = base
        rif = (prese or rest)[0][0]
        kw = next((numero(x[0].get("POTENZA")) for x in punti if numero(x[0].get("POTENZA"))), None)
        q = next((portata_m3s(x[0].get("PORTATA_CO"), kw) for x in prese + rest
                  if portata_m3s(x[0].get("PORTATA_CO"), kw)), None)
        quote_p = [numero(x[0].get("QUOTA")) for x in prese if numero(x[0].get("QUOTA")) is not None]
        quote_r = [numero(x[0].get("QUOTA")) for x in rest if numero(x[0].get("QUOTA")) is not None]
        salto = round(max(quote_p) - min(quote_r), 2) if quote_p and quote_r and max(quote_p) > min(quote_r) else None
        comune = _comune(rif.get("COMUNE")) or _comune(p0.get("COMUNE"))
        idc = f"cen-{pratica}"
        out.append(I._elemento(
            FONTE, idc, "centrale", lon0, lat0, f"Derivazione {pratica}" + (f" – {comune}" if comune else ""),
            potenza_concessione_kw=kw, salto_m=salto, q_media_m3s=q,
            quota_m=numero(p0.get("QUOTA")), pratica=pratica, atto=I._testo(rif.get("CONCESSION")) or None,
            comune=comune, uso=I._testo(rif.get("USO")).lower() or None,
            posizione="restituzione" if rest else "presa", **comuni))
        collega = [{"verso": "valle", "id": idc}]
        for p, lon, lat in prese:
            out.append(I._elemento(
                FONTE, f"pre-{_id(p)}", "presa", lon, lat, f"Presa {pratica}" + (f" – {_comune(p.get('COMUNE'))}" if _comune(p.get("COMUNE")) else ""),
                collegato_a=collega, pratica=pratica, quota_m=numero(p.get("QUOTA")), comune=_comune(p.get("COMUNE")),
                q_media_m3s=portata_m3s(p.get("PORTATA_CO"), kw),
                posizione="esatta", **comuni))
        for p, lon, lat in rest[1:]:
            out.append(I._elemento(
                FONTE, f"res-{_id(p)}", "restituzione", lon, lat, f"Restituzione {pratica}",
                collegato_a=[{"verso": "monte", "id": idc}], pratica=pratica, quota_m=numero(p.get("QUOTA")),
                comune=_comune(p.get("COMUNE")), posizione="esatta", **comuni))
    log.info("cat_calabria: %s", dict(Counter(e["tipo"] for e in out)))
    return out
