"""Città metropolitana di Milano – punti di presa a uso idroelettrico (20/12/2026).

Dataset «CITTA METROPOLITANA MILANO - Dati Pozzi, Piezometri e Punti di presa - con geometria» di dati.lombardia.it
(`m5zu-hgeh`, CC0 1.0, API Socrata): punti di presa «concessi» del SIPIUI di Regione Lombardia più i piezometri del SIF.
Il 20/12/2026: 35.376 righe, di cui 42 con `uso` «Idroelettrico(prev)» (tutte `tipo_punto` PPS, presa superficiale);
ogni punto vi compare **due volte** (stesso `id_punto`), quindi sono 21 punti di presa in 16 pratiche (`id_pratica`).

Campi usati: `id_punto`, `id_pratica`, `tipo_punto`, `uso`, `comune`, `istat_comu`, `lng`/`lat` (WGS84), `portata`
(l/s: l'unità non è dichiarata, ma è quella dei pozzi dello stesso dataset — media 10, massimo 800 — e dà portate da
canale credibili per le prese, da 0,2 a 89,7 m³/s). **Non si leggono** `foglio` e `mappale` (riferimenti catastali) né
`cod_pozzo` (a volte contiene lo stato della pratica al posto del codice): `scarica` non li chiede nemmeno.

Scelta per le centrali: il dataset non ha né la centrale né la restituzione né la potenza; per contare l'impianto nella
copertura si mette **una centrale per pratica al punto di presa** (`posizione` "presa": è la presa, non la centrale;
la centrale vera è a valle, di solito a poche centinaia di metri sullo stesso canale), alla presa con la portata
maggiore, con `q_media_m3s` = somma delle portate delle prese della pratica. Ogni punto di presa è anche un elemento
`presa` collegato a quella centrale.
"""
from __future__ import annotations

import json
import logging
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_milano"
NOME = "Città metropolitana di Milano – Punti di presa a uso idroelettrico (SIPIUI)"
LICENZA = "CC0 1.0"
ATTRIBUZIONE = ("Città metropolitana di Milano, «Dati Pozzi, Piezometri e Punti di presa – con geometria» "
                "(dati.lombardia.it, m5zu-hgeh; punti di presa del SIPIUI di Regione Lombardia), CC0 1.0")
SCHEDA = "https://www.dati.lombardia.it/d/m5zu-hgeh"
URL = "https://www.dati.lombardia.it/resource/m5zu-hgeh.json"
TABELLA = "dati.lombardia.it m5zu-hgeh"

CAMPI = ("id_punto", "id_pratica", "tipo_punto", "uso", "comune", "istat_comu", "lng", "lat", "portata")
# bbox larga della Città metropolitana di Milano (con le prese sull'Adda al confine con Bergamo)
BBOX = (8.6, 45.15, 9.65, 45.7)


def scarica(dest: Path) -> Path:
    q = urllib.parse.urlencode({"$select": ",".join(CAMPI), "$where": "upper(uso) like '%IDROELETTRIC%'",
                                "$order": "id_punto", "$limit": 50000})
    righe = json.loads(I._apri(f"{URL}?{q}").decode("utf-8"))
    if not isinstance(righe, list):
        raise RuntimeError(f"Milano: risposta inattesa dall'API Socrata: {str(righe)[:200]}")
    out = {"url": URL, "scheda": SCHEDA, "righe": righe}
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    log.info("cat_milano: %d righe idroelettriche", len(righe))
    return dest


def _comune(v) -> str | None:
    s = I._testo(v)
    return s.title() if s else None


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    righe = d.get("righe") if isinstance(d, dict) else d
    punti: dict[str, dict] = {}
    for r in righe or []:
        if "idroelettric" not in I.norma(r.get("uso")):
            continue
        lon, lat = I._num(r.get("lng")), I._num(r.get("lat"))
        idp = I._testo(r.get("id_punto"))
        if lon is None or lat is None or not idp:
            continue
        punti.setdefault(idp, dict(r, lon=lon, lat=lat))          # ogni punto è ripetuto due volte
    pratiche: dict[str, list] = defaultdict(list)
    for idp, r in sorted(punti.items()):
        pratiche[I._pratica(r.get("id_pratica")) or f"P{idp}"].append(r)
    out = []
    comuni = dict(licenza=LICENZA, tabella=TABELLA)
    for pratica, prese in pratiche.items():
        q = {I._testo(r.get("id_punto")): I._num(r.get("portata")) for r in prese}
        princ = max(prese, key=lambda r: q[I._testo(r.get("id_punto"))] or 0)
        comune = _comune(princ.get("comune")) or next((_comune(r.get("comune")) for r in prese if r.get("comune")), None)
        tot = sum(x for x in q.values() if x)
        idc = f"cen-{pratica}"
        out.append(I._elemento(
            FONTE, idc, "centrale", princ["lon"], princ["lat"],
            f"Derivazione {pratica}" + (f" – {comune}" if comune else ""),
            q_media_m3s=round(tot / 1000.0, 4) if tot else None, pratica=pratica, comune=comune,
            istat_comune=I._testo(princ.get("istat_comu")) or None, uso=I._testo(princ.get("uso")) or None,
            n_prese=len(prese), posizione="presa", **comuni))
        for r in prese:
            idp = I._testo(r.get("id_punto"))
            c = _comune(r.get("comune"))
            out.append(I._elemento(
                FONTE, f"pre-{idp}", "presa", r["lon"], r["lat"], f"Presa {pratica}" + (f" – {c}" if c else ""),
                collegato_a=[{"verso": "valle", "id": idc}], pratica=pratica, comune=c,
                istat_comune=I._testo(r.get("istat_comu")) or None,
                q_media_m3s=round(q[idp] / 1000.0, 4) if q[idp] else None,
                tipo_punto=I._testo(r.get("tipo_punto")) or None, posizione="esatta", **comuni))
    log.info("cat_milano: %s", dict(Counter(e["tipo"] for e in out)))
    return out
