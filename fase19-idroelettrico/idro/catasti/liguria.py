"""Regione Liguria – «Derivazioni Idriche» (strato M1916), uso idroelettrico (20/12/2026).

Scheda RNDT `r_liguri:D.1916` (aggiornamento «dinamico» a cura degli uffici territoriali Difesa del Suolo), licenza
CC BY 4.0. WFS GeoServer con GeoJSON e filtri CQL, al massimo 5.000 elementi per richiesta (si pagina con `startIndex`):

* `M1916:L6303` grandi derivazioni (181 punti; 33 idroelettrici, 8 pratiche: dentro ci sono anche le restituzioni e gli
  sbocchi delle gronde, riconoscibili da `restituzione` = SI, portate negative o dal nome);
* `M1916:L6304` piccole derivazioni (12.796 punti; 296 idroelettrici + 2 con «IDROELETTRICO» negli `altri_usi`);
* `M1916:L6305` restituzioni (254 punti; 190 idroelettriche + 2).

Il filtro lato server è `tipo_uso LIKE 'IDRO%' OR altri_usi LIKE '%IDROELETTRICO%'` (il contratto conta la forza motrice
e anche l'uso idroelettrico secondario). Il 20/12/2026: 33 + 298 + 192 punti, 254 pratiche (+1 di prova).

Campi (unità dedotte, la scheda non le dice): `portata_max`/`portata_media` in l/s (negative sulle restituzioni),
`potenza_media` in kW = potenza nominale media di concessione (Lago Lavezze 1.306 l/s, 3.190 kW; piccole: mediana ~50 kW),
`descrizione_stato_prat` (IN ESERCIZIO / NON IN ESERCIZIO / IN ISTRUTTORIA), `inizio_concessione`,
`scadenza_concessione`. Molti punti hanno portata o potenza = 0: non compilate, si lasciano vuote.

**Non si scaricano** `concessionari` (nomi di persone fisiche), `rif_catastali_punto`, `oggetto` (testo libero che a
volte nomina il richiedente: «… – Richiedente Ditta …», nomi e cognomi), `nome_comune_conc`, `desc_localita_conc`,
`altra_localita`: `scarica` chiede al server solo i campi di `CAMPI`.

Elementi:
* per ogni pratica una **centrale** alla restituzione (`posizione` "restituzione"; con più restituzioni quella con la
  portata più grande in valore assoluto) o, se la pratica non ne ha, al punto di presa con la potenza più alta
  (`posizione` "derivazione"); `potenza_concessione_kw` = somma dei valori distinti > 0 dei punti della pratica (di solito
  uno solo; la grande SV32 di Millesimo ha quattro salti con potenze diverse), niente `potenza_mw` (è potenza di
  concessione, non installata, come per Arpae e Calabria); `q_media_m3s`/`qmax_m3s` dalla presa principale;
* una **presa** per punto di presa, collegata alla centrale (`collegato_a` verso valle);
* le restituzioni in più come elementi `restituzione` collegati alla centrale (verso monte);
* gli «sbocchi» delle gronde (canali di gronda che versano nel lago di Giacopiane) come `opera_idraulica` collegata;
* si scartano i punti di prova del gestionale («prova presa», «prova restituzione», pratica GDE0001).
Il salto non c'è nel catasto.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_liguria"
NOME = "Regione Liguria – Derivazioni idriche (uso idroelettrico)"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = ("Regione Liguria, «Derivazioni Idriche» (Geoportale regionale, strato M1916: grandi e piccole "
                "derivazioni, restituzioni), CC BY 4.0")
SCHEDA = "https://srvcarto.regione.liguria.it/geoservices/apps/viewer/pages/apps/download/index.html?id=1916"
URL = "https://geoservizi.regione.liguria.it/geoserver/M1916/ows"
STRATI = {"L6303": "grandi derivazioni", "L6304": "piccole derivazioni", "L6305": "restituzioni"}
FILTRO = "tipo_uso LIKE 'IDRO%' OR altri_usi LIKE '%IDROELETTRICO%'"
PAGINA = 5000                       # massimo del server per richiesta
# campi chiesti al server: niente concessionari, riferimenti catastali, oggetto e località della concessione
CAMPI = ("id", "codice_pratica", "id_punto", "denominazione", "tipo_presa", "tipo_uso", "altri_usi",
         "nome_comune_punto", "desc_bacino_punto", "desc_corso_acqua_punto", "portata_max", "portata_media",
         "potenza_media", "volume_der_anno", "restituzione", "descrizione_stato_prat", "inizio_concessione",
         "scadenza_concessione")
GEOMETRIA = "wkb_geometry"
VIETATI = ("concessionari", "rif_catastali_punto", "oggetto", "nome_comune_conc", "desc_localita_conc", "altra_localita")
# riquadro largo della Liguria (lon_min, lat_min, lon_max, lat_max)
BBOX = (7.4, 43.7, 10.15, 44.7)

_RESTITUZIONE = re.compile(r"(?i)restituz|\brest\b|^rsvd|[-_ ]r$|\dr$|[-_]r\b")
_SBOCCO = re.compile(r"(?i)\bsbocco\b")
_PROVA = re.compile(r"(?i)^prova\b")


def _url(strato: str, inizio: int) -> str:
    q = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": f"M1916:{strato}",
         "outputFormat": "application/json", "CQL_FILTER": FILTRO, "propertyName": ",".join(CAMPI + (GEOMETRIA,)),
         "sortBy": "id", "count": str(PAGINA), "startIndex": str(inizio)}
    return URL + "?" + urllib.parse.urlencode(q)


def _pagina(url: str, tentativi: int = 4) -> dict:
    for t in range(tentativi):
        try:
            return json.loads(I._apri(url, timeout=300).decode("utf-8"))
        except Exception as e:                          # noqa: BLE001 (rete instabile: si riprova la pagina)
            if t == tentativi - 1:
                raise
            log.warning("cat_liguria: pagina non letta (%s), riprovo", e)
            time.sleep(5 * (t + 1))
    raise AssertionError("irraggiungibile")


def scarica(dest: Path) -> Path:
    """Scarica i tre strati filtrati all'uso idroelettrico, a pagine di 5.000, solo con i campi di `CAMPI`."""
    out = {"url": URL, "scheda": SCHEDA, "filtro": FILTRO, "strati": {}}
    for strato in STRATI:
        feat, crs, attesi = [], None, None
        while True:
            d = _pagina(_url(strato, len(feat)))
            crs = crs or d.get("crs")
            attesi = d.get("numberMatched", d.get("totalFeatures")) if attesi is None else attesi
            nuove = d.get("features") or []
            for f in nuove:
                p = f.get("properties") or {}
                feat.append({"type": "Feature", "geometry": f.get("geometry"),
                             "properties": {k: p.get(k) for k in CAMPI}})
            if len(nuove) < PAGINA:
                break
        if isinstance(attesi, int) and attesi != len(feat):
            raise RuntimeError(f"Liguria {strato}: {len(feat)} punti scaricati su {attesi}")
        out["strati"][strato] = {"type": "FeatureCollection", "crs": crs, "features": feat}
        log.info("cat_liguria: %s (%s) %d punti", strato, STRATI[strato], len(feat))
    if not any(s["features"] for s in out["strati"].values()):
        raise RuntimeError("Liguria: nessuna derivazione idroelettrica nel WFS")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return dest


def _trasformatore(crs) -> Transformer:
    nome = ((crs or {}).get("properties") or {}).get("name") or "EPSG:3003"
    m = re.search(r"(\d{4,5})$", nome)
    epsg = m.group(1) if m else "3003"
    return Transformer.from_crs("EPSG:4326" if epsg in ("4326", "84") else f"EPSG:{epsg}", "EPSG:4326", always_xy=True)


def _positivo(v) -> float | None:
    x = I._num(v)
    return abs(x) if x else None


def _ruolo(strato: str, p: dict) -> str:
    nome = I._testo(p.get("denominazione"))
    if _SBOCCO.search(nome):
        return "sbocco"
    if strato == "L6305":
        return "restituzione"
    if (I._testo(p.get("restituzione")).upper() == "SI" or (I._num(p.get("portata_media")) or 0) < 0
            or (I._num(p.get("portata_max")) or 0) < 0 or _RESTITUZIONE.search(nome)):
        return "restituzione"
    return "presa"


def _comune(v) -> str | None:
    s = I._testo(v)
    return s.title() if s and s not in ("-", "--") else None


def _fiume(p: dict) -> str | None:
    s = I._testo(p.get("desc_corso_acqua_punto"))
    return s if s and s not in ("-", "--") else None


def _data(v) -> str | None:
    s = I._testo(v)
    return s[:10] if s else None


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    pratiche: dict[str, list] = defaultdict(list)
    for strato, fc in (d.get("strati") or {}).items():
        t = _trasformatore(fc.get("crs"))
        for f in fc.get("features") or []:
            p, g = f.get("properties") or {}, f.get("geometry") or {}
            co = g.get("coordinates") or []
            if g.get("type") != "Point" or len(co) < 2:
                continue
            if _PROVA.match(I._testo(p.get("denominazione"))):
                continue                                # record di prova del gestionale («prova presa»)
            lon, lat = t.transform(float(co[0]), float(co[1]))
            pid = I._num(p.get("id"))
            p = {k: v for k, v in p.items() if k not in VIETATI}
            pratica = I._pratica(p.get("codice_pratica")) or f"PUNTO{int(pid or 0)}"
            pratiche[pratica].append({"p": p, "lon": lon, "lat": lat, "strato": strato,
                                      "id": str(int(pid)) if pid is not None else f"{strato}-{len(pratiche[pratica])}",
                                      "ruolo": _ruolo(strato, p)})
    out = []
    for pratica, punti in pratiche.items():
        prese = [x for x in punti if x["ruolo"] == "presa"]
        rest = sorted((x for x in punti if x["ruolo"] == "restituzione"),
                      key=lambda x: -(_positivo(x["p"].get("portata_media")) or _positivo(x["p"].get("portata_max")) or 0))
        sbocchi = [x for x in punti if x["ruolo"] == "sbocco"]
        prese_ord = sorted(prese, key=lambda x: -((I._num(x["p"].get("potenza_media")) or 0) * 1e6
                                                   + (_positivo(x["p"].get("portata_media")) or 0)))
        base = rest[0] if rest else (prese_ord[0] if prese_ord else None)
        if base is None:
            continue
        rif = prese_ord[0] if prese_ord else base
        pr = rif["p"]
        kw = sum({round(v, 3) for v in (I._num(x["p"].get("potenza_media")) for x in punti) if v and v > 0}) or None
        grande = any(x["strato"] == "L6303" for x in punti)
        stato = I._testo(pr.get("descrizione_stato_prat")).lower() or None
        # fiume: quello della presa principale (il corso d'acqua derivato); comune: quello del punto della centrale
        fiume = _fiume(pr) or _fiume(base["p"])
        comune = _comune(base["p"].get("nome_comune_punto")) or _comune(pr.get("nome_comune_punto"))
        idc = f"cen-{pratica}"
        comuni = dict(pratica=pratica, licenza=LICENZA)
        out.append(I._elemento(
            FONTE, idc, "centrale", base["lon"], base["lat"],
            f"Derivazione idroelettrica {pratica}" + (f" – {fiume}" if fiume else "") + (f" ({comune})" if comune else ""),
            potenza_concessione_kw=round(kw, 2) if kw else None,
            q_media_m3s=round(_positivo(pr.get("portata_media")) / 1000.0, 4) if _positivo(pr.get("portata_media")) else None,
            qmax_m3s=round(_positivo(pr.get("portata_max")) / 1000.0, 4) if _positivo(pr.get("portata_max")) else None,
            fiume=fiume, bacino=I._testo(pr.get("desc_bacino_punto")) or None, comune=comune,
            stato=stato, tipo_derivazione="grande" if grande else "piccola",
            inizio_concessione=_data(pr.get("inizio_concessione")), scadenza=_data(pr.get("scadenza_concessione")),
            uso=I._testo(pr.get("tipo_uso")).lower() or None, n_prese=len(prese) or None,
            posizione="restituzione" if rest else "derivazione", tabella=f"Regione Liguria M1916:{base['strato']}",
            **comuni))
        valle, monte = [{"verso": "valle", "id": idc}], [{"verso": "monte", "id": idc}]
        for x in prese:
            p = x["p"]
            q, qmax, kwp = _positivo(p.get("portata_media")), _positivo(p.get("portata_max")), I._num(p.get("potenza_media"))
            out.append(I._elemento(
                FONTE, f"pre-{x['id']}", "presa", x["lon"], x["lat"],
                I._testo(p.get("denominazione")) or f"Presa {pratica}",
                collegato_a=valle, q_media_m3s=round(q / 1000.0, 4) if q else None,
                qmax_m3s=round(qmax / 1000.0, 4) if qmax else None,
                potenza_concessione_kw=kwp if kwp and kwp > 0 else None, fiume=_fiume(p),
                bacino=I._testo(p.get("desc_bacino_punto")) or None, comune=_comune(p.get("nome_comune_punto")),
                tipo_presa=I._testo(p.get("tipo_presa")).lower() or None,
                stato_concessione=I._testo(p.get("descrizione_stato_prat")).lower() or None,
                scadenza=_data(p.get("scadenza_concessione")), fittizia=True if "fittizi" in I.norma(p.get("denominazione")) else None,
                posizione="esatta", tabella=f"Regione Liguria M1916:{x['strato']}", **comuni))
        for x in rest[1:]:
            p = x["p"]
            out.append(I._elemento(
                FONTE, f"res-{x['id']}", "restituzione", x["lon"], x["lat"],
                I._testo(p.get("denominazione")) or f"Restituzione {pratica}", collegato_a=monte,
                fiume=_fiume(p), comune=_comune(p.get("nome_comune_punto")),
                fittizia=True if "fittizi" in I.norma(p.get("denominazione")) else None,
                posizione="esatta", tabella=f"Regione Liguria M1916:{x['strato']}", **comuni))
        for x in sbocchi:
            p = x["p"]
            out.append(I._elemento(
                FONTE, f"opi-{x['id']}", "opera_idraulica", x["lon"], x["lat"],
                I._testo(p.get("denominazione")) or f"Sbocco {pratica}", collegato_a=valle, fiume=_fiume(p),
                comune=_comune(p.get("nome_comune_punto")), opera="sbocco di gronda",
                posizione="esatta", tabella=f"Regione Liguria M1916:{x['strato']}", **comuni))
    log.info("cat_liguria: %s", dict(Counter(e["tipo"] for e in out)))
    return out
