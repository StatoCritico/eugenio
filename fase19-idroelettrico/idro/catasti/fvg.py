"""Friuli Venezia Giulia – Catasto regionale delle utilizzazioni d'acqua (20/12/2026).

Catasto previsto dall'art. 35 della L.R. 11/2015, pubblicato su IRDAT (decreto 2459/AMB del 28/12/2015; esclusi gli usi
acquedottistici). Servizio WFS del GeoServer regionale, workspace IDROGRAF, GeoJSON in EPSG:6708 (RDN2008 / UTM 33N).
Verificato il 20/12/2026 dal browser dell'app di Paolo (dal workspace i server della Regione non rispondono), filtro CQL
`USO LIKE '%Idroelettric%'`:

| strato                                   | elementi idroelettrici                                            |
|------------------------------------------|-------------------------------------------------------------------|
| IDR_GIS_IMPIANTI                         | 498, di cui 446 «Centrale idroelettrica» (385 esistenti, 47 in     |
|                                          | progetto, 8 in realizzazione, 5 rinunciate); il resto vasche,     |
|                                          | pozzi piezometrici, pompaggi                                      |
| IDR_GIS_PRESE_SUPERFICIALI               | 281 (una a uso misto irriguo e idroelettrico)                      |
| IDR_GIS_RESTITUZIONI_SUPERFICIALI        | 247                                                               |
| IDR_GIS_NODI                             | 185 (45 «Presa da canale», 31 «Restituzione in canale»)            |

Campi usati: `N_PRATICA` (es. «PN/IPD/3333/1»: 285 pratiche per 446 centrali; i consorzi di bonifica hanno pratiche con
decine di centrali sui canali, es. UD/IGD/24/14 con 75), `N_OPERA_PRATICA` (numero dell'opera nella pratica: nelle
pratiche con più centrali presa, centrale e restituzione dello stesso salto hanno lo stesso numero, es. UD/IPD/6460/1),
`CODICE_SISTEMA_DERIVATORIO`, `CODICE_OPERA` (id dell'opera), `TIPO_OPERA`, `NOME` (nome dell'opera: «Centrale di
Torlano»), `STATO_OPERA`, `DATA_SCADENZA_CONCESSIONE` (gg/mm/aaaa), `POTENZA_CONCESSIONE` (kW nominali di concessione:
PN/IPD/3472/1 450 l/s × 3,85 m → 17 kW contro 16,99), `SALTO_IMPIANTO`, `SALTO_CONCESSIONE`, `QUOTA_PRELIEVO`,
`QUOTA_RESTITUZIONE`, `PELO_MORTO_SUP/INF`, `VOLUME_INVASO`; su prese e restituzioni `PORTATA_MEDIA`/`PORTATA_MASSIMA`
(l/s: 5,20 moduli → 520), `COMUNE`, `CORSO_ACQUA` (scritto senza spazio: «TorrenteCellina»), `LOCALITA`.
Negli strati non ci sono titolari né codici fiscali. **Non si leggono** `DESCRIZIONE` (testo libero: a volte riporta
foglio e mappale catastali o il nome di società) e `DECRETO_CONCESSIONE`: `scarica` non li chiede nemmeno.

Elementi:
* una **centrale** per ogni «Centrale idroelettrica» dello strato impianti, alla sua posizione (`posizione` "esatta"),
  con `potenza_concessione_kw` (nominale di concessione: niente `potenza_mw`, come per Arpae), `salto_m`, portate
  (somma delle prese collegate), `pratica`, `stato`, `scadenza`, `comune` e `fiume` dalla restituzione o dalla presa;
* una **presa** per ogni presa superficiale e per ogni nodo «Presa da canale» (`tipo_presa` "da canale"), collegata
  verso valle alla centrale della stessa pratica (con più centrali: quella con lo stesso `N_OPERA_PRATICA`, altrimenti
  la più vicina; senza centrali nella pratica: una centrale dello stesso sistema derivatorio);
* una **restituzione** per ogni restituzione superficiale e nodo «Restituzione in canale», collegata alla centrale;
* le pratiche con prese o restituzioni ma senza centrale nello strato impianti hanno una centrale **stimata**
  (`centrale_stimata`), alla restituzione se c'è (`posizione` "restituzione"), altrimenti alla presa ("presa").

Licenza **IODL 2.0** (20/12/2026, come per il PPR del FVG: decisione di Paolo del 18/12 «FVG PPR mostrabile come IODL
2.0 (D.G.R. 2626/2014)»). Il metadato del dataset (IRDAT 1313, RNDT r_friuve:m5883-cc-i1313) dice useLimitation «Non
indicato» e «Dato pubblico – Nessun vincolo all'accesso pubblico»; la pagina del catalogo IRDAT dichiara come licenza
«standard» della Regione la **IODL 2.0** (art. 4 c. 4 L.R. 7/2014, DGR 2626/2014); dati.gov.it, che raccoglie i
metadati da RNDT, mostra gli strati fratelli (prese, restituzioni, rete di adduzione) con CC BY 4.0. Conferma da
chiedere comunque a irdat@regione.fvg.it.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import math
import re
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_fvg"
NOME = "Regione autonoma Friuli Venezia Giulia – Catasto regionale delle utilizzazioni d'acqua (uso idroelettrico)"
LICENZA = "IODL 2.0"
ATTRIBUZIONE = ("Regione autonoma Friuli Venezia Giulia, Catasto regionale delle utilizzazioni d'acqua (IRDAT, servizio "
                "WFS IDROGRAF), IODL 2.0 (licenza standard dei dati della Regione, D.G.R. 2626/2014)")
URL = "https://serviziogc.regione.fvg.it/geoserver/IDROGRAF/wfs"
SCHEDA = "https://irdat.regione.fvg.it/consultatore-dati-ambientali-territoriali/detail/irdat/dataset/1313"
FILTRO = "USO LIKE '%Idroelettric%'"
PAGINA = 1000
CRS_PREDEFINITO = 6708          # RDN2008 / UTM zone 33N (N-E)
# bbox larga del Friuli Venezia Giulia (lon_min, lat_min, lon_max, lat_max)
BBOX = (12.3, 45.55, 13.95, 46.7)

_COMUNI = ("OBJECTID", "CODICE_OPERA", "NOME", "STATO_OPERA", "N_PRATICA", "N_OPERA_PRATICA",
           "CODICE_SISTEMA_DERIVATORIO", "DATA_SCADENZA_CONCESSIONE", "USO", "USO_SPECIFICO")
_PUNTI = ("LOCALITA", "COMUNE", "CORSO_ACQUA", "PORTATA_MEDIA", "PORTATA_MASSIMA")
# strato → (typeName, campi chiesti al WFS: mai DESCRIZIONE né DECRETO_CONCESSIONE)
STRATI = {
    "impianti": ("IDROGRAF:IDR_GIS_IMPIANTI", _COMUNI + (
        "TIPO_OPERA", "POTENZA_CONCESSIONE", "SALTO_IMPIANTO", "SALTO_CONCESSIONE", "QUOTA_PRELIEVO",
        "QUOTA_RESTITUZIONE", "PELO_MORTO_SUP", "PELO_MORTO_INF", "PORTATA_MEDIA_FUNZIONAMENTO",
        "PORTATA_MASSIMA_FUNZIONAMENTO", "VOLUME_INVASO")),
    "prese": ("IDROGRAF:IDR_GIS_PRESE_SUPERFICIALI", _COMUNI + _PUNTI),
    "restituzioni": ("IDROGRAF:IDR_GIS_RESTITUZIONI_SUPERFICIALI", _COMUNI + _PUNTI),
    "nodi": ("IDROGRAF:IDR_GIS_NODI", _COMUNI + ("TIPO_OPERA", "COMUNE", "PORTATA_MEDIA", "PORTATA_MASSIMA")),
}
TABELLE = {k: f"IRDAT {v[0]}" for k, v in STRATI.items()}


def _url(type_name: str, campi, inizio: int) -> str:
    q = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": type_name,
         "outputFormat": "application/json", "propertyName": ",".join(tuple(campi) + ("SHAPE",)),
         "cql_filter": FILTRO, "sortBy": "OBJECTID", "count": PAGINA, "startIndex": inizio}
    return f"{URL}?{urllib.parse.urlencode(q)}"


def scarica(dest: Path) -> Path:
    """Scarica i quattro strati filtrati all'uso idroelettrico, a pagine da `PAGINA`, in un file JSON solo."""
    out = {"url": URL, "scheda": SCHEDA, "filtro": FILTRO,
           "scaricato": dt.datetime.now().isoformat(timespec="seconds")}
    for nome, (tipo, campi) in STRATI.items():
        feat, crs, totale = [], None, None
        while True:
            d = json.loads(I._apri(_url(tipo, campi, len(feat))).decode("utf-8"))
            pagina = d.get("features") or []
            feat += pagina
            crs = crs or d.get("crs")
            totale = d.get("numberMatched", totale)
            if len(pagina) < PAGINA or (isinstance(totale, int) and len(feat) >= totale):
                break
        out[nome] = {"crs": crs, "numberMatched": totale, "features": feat}
        log.info("cat_fvg: %s %d elementi", nome, len(feat))
    if not out["impianti"]["features"]:
        raise RuntimeError("FVG: nessun impianto idroelettrico nella risposta del WFS")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return dest


# ------------------------------------------------------------------------------------------------- lettura
def _trasformatore(strato: dict) -> Transformer:
    nome = ((strato.get("crs") or {}).get("properties") or {}).get("name") or ""
    m = re.search(r"(\d{4,5})$", nome)
    return Transformer.from_crs(f"EPSG:{m.group(1) if m else CRS_PREDEFINITO}", "EPSG:4326", always_xy=True)


def _punti(d: dict, nome: str):
    strato = d.get(nome) or {}
    tr = _trasformatore(strato)
    for f in strato.get("features") or []:
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        co = g.get("coordinates") or []
        if g.get("type") == "MultiPoint" and co:
            co = co[0]
        if len(co) < 2 or "idroelettric" not in I.norma(p.get("USO")):
            continue
        lon, lat = tr.transform(float(co[0]), float(co[1]))
        if math.isfinite(lon) and math.isfinite(lat):
            yield p, lon, lat


def _positivo(v) -> float | None:
    x = I._num(v)
    return x if x and x > 0 else None


def _m3s(v) -> float | None:
    x = _positivo(v)
    return round(x / 1000.0, 4) if x else None


def fiume(v) -> str | None:
    """«TorrenteCellina» → «Torrente Cellina», «RoggiaDestra di Spilimbergo» → «Roggia Destra di Spilimbergo»."""
    s = I._testo(v)
    return re.sub(r"(?<=[a-zàèéìòù])(?=[A-Z])", " ", s) or None


def _data(v) -> str | None:
    s = I._testo(v)
    try:
        return dt.datetime.strptime(s, "%d/%m/%Y").date().isoformat() if s else None
    except ValueError:
        return None


def _id(p: dict) -> str:
    x = I._num(p.get("CODICE_OPERA"))
    if x is None:
        x = I._num(p.get("OBJECTID"))
    return str(int(x)) if x is not None else ""


def _salto(p: dict) -> float | None:
    for v in (p.get("SALTO_IMPIANTO"), p.get("SALTO_CONCESSIONE")):
        if _positivo(v):
            return round(_positivo(v), 2)
    for a, b in (("QUOTA_PRELIEVO", "QUOTA_RESTITUZIONE"), ("PELO_MORTO_SUP", "PELO_MORTO_INF")):
        qa, qb = I._num(p.get(a)), I._num(p.get(b))
        if qa is not None and qb is not None and qa > qb:
            return round(qa - qb, 2)
    return None


def _stato(p: dict) -> str | None:
    return I._testo(p.get("STATO_OPERA")).lower() or None


def _comune(v) -> str | None:
    return I._testo(v) or None


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    comuni = dict(licenza=LICENZA)

    # centrali vere
    centrali = []                                   # (idc, pratica, sistema, n_opera, lon, lat, attributi)
    for p, lon, lat in _punti(d, "impianti"):
        if "centrale" not in I.norma(p.get("TIPO_OPERA")):
            continue
        centrali.append({"id": f"cen-{_id(p)}", "pratica": I._pratica(p.get("N_PRATICA")),
                         "sistema": I._testo(p.get("CODICE_SISTEMA_DERIVATORIO")),
                         "opera": I._num(p.get("N_OPERA_PRATICA")), "lon": lon, "lat": lat, "p": p})
    per_pratica, per_sistema = defaultdict(list), defaultdict(list)
    for c in centrali:
        if c["pratica"]:
            per_pratica[c["pratica"]].append(c)
        if c["sistema"]:
            per_sistema[c["sistema"]].append(c)

    def centrale_per(p: dict, lon: float, lat: float) -> dict | None:
        cand = per_pratica.get(I._pratica(p.get("N_PRATICA"))) or per_sistema.get(
            I._testo(p.get("CODICE_SISTEMA_DERIVATORIO"))) or []
        if len(cand) <= 1:
            return cand[0] if cand else None
        n = I._num(p.get("N_OPERA_PRATICA"))
        stessa = [c for c in cand if n is not None and c["opera"] == n]
        if len(stessa) == 1:
            return stessa[0]
        k = math.cos(math.radians(lat))
        return min(stessa or cand, key=lambda c: ((c["lon"] - lon) * k) ** 2 + (c["lat"] - lat) ** 2)

    # prese e restituzioni (strati dedicati + nodi dei canali)
    opere = []                                      # (ruolo, strato, p, lon, lat, da_canale)
    for p, lon, lat in _punti(d, "prese"):
        opere.append(("presa", "prese", p, lon, lat, False))
    for p, lon, lat in _punti(d, "restituzioni"):
        opere.append(("restituzione", "restituzioni", p, lon, lat, False))
    for p, lon, lat in _punti(d, "nodi"):
        t = I.norma(p.get("TIPO_OPERA"))
        if t.startswith("presa"):
            opere.append(("presa", "nodi", p, lon, lat, True))
        elif t.startswith("restituzione"):
            opere.append(("restituzione", "nodi", p, lon, lat, True))

    # pratiche senza centrale: centrale stimata alla restituzione o alla presa
    orfane = defaultdict(list)
    collegate = []
    for o in opere:
        c = centrale_per(o[2], o[3], o[4])
        if c is None:
            orfane[I._pratica(o[2].get("N_PRATICA")) or f"opera-{_id(o[2])}"].append(o)
        else:
            collegate.append((o, c))
    for pratica, lista in orfane.items():
        rest = [o for o in lista if o[0] == "restituzione"]
        base = (rest or lista)[0]
        p0 = base[2]
        c = {"id": f"cen-p-{pratica}", "pratica": pratica, "sistema": I._testo(p0.get("CODICE_SISTEMA_DERIVATORIO")),
             "opera": None, "lon": base[3], "lat": base[4], "p": {}, "stimata": True,
             "posizione": "restituzione" if rest else "presa"}
        centrali.append(c)
        collegate += [(o, c) for o in lista]

    per_centrale = defaultdict(list)
    for o, c in collegate:
        per_centrale[c["id"]].append(o)

    out = []
    for c in centrali:
        p, mie = c["p"], per_centrale.get(c["id"], [])
        prese = [o for o in mie if o[0] == "presa"]
        rest = [o for o in mie if o[0] == "restituzione"]
        rif = (rest or prese or [None])[0]
        rp = rif[2] if rif else {}
        qm = [_m3s(o[2].get("PORTATA_MEDIA")) for o in prese if o[1] == "prese"]
        qx = [_m3s(o[2].get("PORTATA_MASSIMA")) for o in prese if o[1] == "prese"]
        q_media = _m3s(p.get("PORTATA_MEDIA_FUNZIONAMENTO")) or (round(sum(qm), 4) if qm and all(qm) else None)
        q_max = _m3s(p.get("PORTATA_MASSIMA_FUNZIONAMENTO")) or (round(sum(qx), 4) if qx and all(qx) else None)
        pratica = c["pratica"] or None
        com = _comune(rp.get("COMUNE"))
        nome = I._testo(p.get("NOME")) or (f"Derivazione {pratica}" if c.get("stimata") else f"Centrale {pratica}")
        if com and not I._testo(p.get("NOME")):
            nome += f" – {com}"
        out.append(I._elemento(
            FONTE, c["id"], "centrale", c["lon"], c["lat"], nome,
            potenza_concessione_kw=_positivo(p.get("POTENZA_CONCESSIONE")), salto_m=_salto(p),
            q_media_m3s=q_media, qmax_m3s=q_max, volume_invaso_m3=_positivo(p.get("VOLUME_INVASO")),
            pratica=pratica, sistema_derivatorio=c["sistema"] or None,
            stato=_stato(p) or _stato(rp), scadenza=_data(p.get("DATA_SCADENZA_CONCESSIONE") or rp.get(
                "DATA_SCADENZA_CONCESSIONE")),
            fiume=fiume(rp.get("CORSO_ACQUA")), comune=com,
            centrale_stimata=True if c.get("stimata") else None, posizione=c.get("posizione", "esatta"),
            tabella=TABELLE["impianti"] if not c.get("stimata") else TABELLE[rif[1]], **comuni))
        for ruolo, strato, q, lon, lat, canale in mie:
            pr = I._pratica(q.get("N_PRATICA")) or None
            fi = fiume(q.get("CORSO_ACQUA"))
            if ruolo == "presa":
                nome_o = I._testo(q.get("NOME")) or ("Presa" + (f" – {fi}" if fi else f" {pr or ''}")).strip()
                collega = [{"verso": "valle", "id": c["id"]}]
                prefisso = "nod" if canale else "pre"
            else:
                nome_o = I._testo(q.get("NOME")) or ("Restituzione" + (f" – {fi}" if fi else f" {pr or ''}")).strip()
                collega = [{"verso": "monte", "id": c["id"]}]
                prefisso = "nod" if canale else "res"
            out.append(I._elemento(
                FONTE, f"{prefisso}-{_id(q)}", ruolo, lon, lat, nome_o,
                collegato_a=collega, pratica=pr, sistema_derivatorio=I._testo(q.get("CODICE_SISTEMA_DERIVATORIO")) or None,
                q_media_m3s=_m3s(q.get("PORTATA_MEDIA")), qmax_m3s=_m3s(q.get("PORTATA_MASSIMA")),
                fiume=fi, comune=_comune(q.get("COMUNE")), localita=I._testo(q.get("LOCALITA")) or None,
                stato=_stato(q), scadenza=_data(q.get("DATA_SCADENZA_CONCESSIONE")),
                tipo_presa="da canale" if canale and ruolo == "presa" else None,
                posizione="esatta", tabella=TABELLE[strato], **comuni))
    log.info("cat_fvg: %s", dict(Counter(e["tipo"] for e in out)))
    return out
