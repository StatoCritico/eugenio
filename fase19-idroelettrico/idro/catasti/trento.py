"""Provincia autonoma di Trento – Grandi derivazioni idroelettriche (GDI) e centrali del PUP.

Tre strati del GeoCatalogo SIAT, tutti **CC BY 4.0** (metadati CSW `p_TN:…`, letti il 20/12/2026), scaricati come zip
(GeoPackage o shapefile, EPSG:25832) da `siatservices.provincia.tn.it/idt/vector/` (il SIAT non li pubblica in WFS):

* «Grandi Derivazioni Idroelettriche – Impianti» (p_TN:7d4427f4…): 290 punti, 43 «Centrale», 204 «Opera di presa»,
  43 «Restituzione»; campi tipo, pratica (GDIxxYY; le prese hanno il sottocodice «-nDk»), descrizione, date;
* «Grandi Derivazioni Idroelettriche – condotte» (p_TN:d26f7ae1…): 416 linee (canali, condotte, gallerie) con la pratica;
* «P017_N_PUP – Centrali idroelettriche» del Piano urbanistico provinciale (p_TN:8dc87b77…): 39 centrali con, nel
  campo `note`, «Q_media=… | Q_max=… | kw_nom=… | Titolare=…» (portate in l/s, potenza nominale di concessione in kW).
  Il titolare (campo `descr` e parte «Titolare=» di `note`) **non si scarica**.

Lo strato «Derivazioni idriche attive» (CC0) **non** si usa: non ha l'uso, l'idroelettrico non si può filtrare e una
stima (restituzione + salto) non va negli archivi. Le GDI coprono solo le grandi derivazioni (> 3 MW nominali).

Scelte (contratto in `idro/catasti/__init__.py`):

* le centrali sono quelle dello strato GDI, nella loro posizione (`posizione="esatta"`); più centrali possono avere la
  stessa pratica (impianti in cascata e centraline sul rilascio del DMV, `dmv=True`);
* il P017 si fonde qui con la centrale GDI dello stesso nome (nome del P017 senza «_1», «_2_…» e senza la sigla di
  provincia fra parentesi, contenuto nel nome GDI o viceversa, entro 25 km; o nomi simili entro 2 km): sono la stessa
  centrale descritta da due strati della stessa Provincia. Più righe P017 sulla stessa centrale (es. CIMEGO_1 e
  CIMEGO_2: due concessioni nello stesso edificio) si **sommano** (`potenza_concessione_kw`, `q_media_m3s`, `qmax_m3s`
  solo se tutte le righe hanno Q_max > 0) e restano elencate in `concessioni_pup`. Le righe P017 senza centrale GDI
  (5 il 20/12/2026) restano centrali a sé, con la posizione del PUP;
* `potenza_mw` non c'è: il PUP dà solo la potenza nominale di concessione (`potenza_concessione_kw`);
* ogni opera di presa è una `presa`; il collegamento alla centrale (`collegato_a` verso «valle») si mette **solo quando
  è sicuro**, nell'ordine (`collegamento` dice quale regola):
    1. «unica centrale»: la pratica ha una sola centrale;
    2. «nome»: la descrizione della presa dice a quale centrale va, con «per», «impianto» o «centralina» davanti al
       nome (es. «per centralina DMV Malga Bissina», «impianto Chievo da scarico centrale Bussolengo» → Chievo,
       «dalla centrale La Rocca per S. Massenza» → S. Massenza), fra centrali DMV se la presa è per il DMV e fra le
       altre se no. Il solo nome di luogo non basta: «serbatoio Cimego» alimenta Storo, non Cimego;
    3. «dmv»: presa per il DMV e una sola centralina DMV nella pratica;
    4. «condotte»: le prese dello stesso gruppo «-nD» raggiungono, lungo le condotte della pratica (estremi agganciati
       entro 30 m, presa e centrale entro 300 m dalla rete), una sola centrale non DMV, la più vicina lungo la rete;
       tutto il gruppo va su quella. Se il gruppo ne raggiunge più d'una, nessun collegamento;
  le altre prese restano senza collegamento (meglio niente che un tratto sotteso sbagliato);
* ogni restituzione è un elemento `restituzione` collegato (verso «monte») alla centrale della pratica con lo stesso
  nome e dello stesso genere («Restituzione X» → centrale X, «Restituzione DMV X» → centralina «X (DMV)»), se no alla
  più vicina della pratica dello stesso genere (centralina DMV o no), se no alla più vicina;
* le condotte vanno sulla presa della stessa pratica più vicina al loro primo punto (`condotta`, `condotta_m`), come
  per Arpae (`impianti._condotte_arpae`).
"""
from __future__ import annotations

import datetime as dt
import heapq
import io
import json
import logging
import math
import re
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_trento"
NOME = "Provincia autonoma di Trento – Grandi derivazioni idroelettriche e centrali del PUP"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = ("Provincia autonoma di Trento – Servizio Gestione Risorse Idriche ed Energetiche e Piano urbanistico "
                "provinciale (GeoCatalogo SIAT): «Grandi Derivazioni Idroelettriche – Impianti», «Grandi Derivazioni "
                "Idroelettriche – condotte», «P017_N_PUP – Centrali idroelettriche», CC BY 4.0")
BASE = "https://siatservices.provincia.tn.it/idt/vector/p_TN_{}.zip"
STRATI = {
    "impianti": ("7d4427f4-7002-41ca-9da5-cf7890b7fd6f", ("classid", "tipo", "pratica", "descrizione", "dataagg",
                                                          "datafine")),
    "condotte": ("d26f7ae1-664a-478f-b2fb-2d2148cade1c", ("classid", "pratica", "dataagg", "datafine")),
    "pup": ("8dc87b77-bad3-4279-a58a-6cd1a18534f1", ("codice", "articolo", "note", "dataini", "datafine")),
}
URL = "https://siat.provincia.tn.it/geonetwork/srv/ita/catalog.search#/metadata/p_TN:7d4427f4-7002-41ca-9da5-cf7890b7fd6f"
TABELLE = {"impianti": "PAT GDI Impianti (p_TN:7d4427f4)", "pup": "PAT PUP P017 Centrali idroelettriche (p_TN:8dc87b77)"}
SNAP_M, AGGANCIO_M = 30.0, 300.0
# parole fra «per / impianto / centralina» e il nome della centrale nella descrizione di una presa
_RACCORDO = "centralina|centrale|dmv|dalla|dal|della|del|traversa|diga|di"



# ------------------------------------------------------------------------------------------------- scarico
def _valore(v):
    if v is None:
        return None
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if hasattr(v, "item"):                       # numpy → Python
        v = v.item()
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    s = v if isinstance(v, (int, float)) else str(v)
    return None if isinstance(s, str) and s in ("NaT", "nan", "") else s


def _senza_titolare(note) -> str | None:
    """Toglie «Titolare=…» dal campo note del P017 (il resto sono portate e potenza)."""
    s = I._testo(note)
    parti = [p.strip() for p in s.split("|") if p.strip() and not p.strip().lower().startswith("titolare")]
    return " | ".join(parti) or None


def _leggi_zip(dati: bytes, campi: tuple[str, ...]) -> dict:
    """GeoJSON (EPSG:4326, 7 decimali) del primo GeoPackage o shapefile dello zip, solo con i campi chiesti."""
    import pyogrio.raw
    import shapely
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(io.BytesIO(dati)) as z:
            z.extractall(tmp)
        files = sorted(Path(tmp).rglob("*.gpkg")) or sorted(Path(tmp).rglob("*.shp"))
        if not files:
            raise RuntimeError("Trento: nello zip non c'è né GeoPackage né shapefile")
        f = files[0]
        layer = None
        if f.suffix == ".gpkg":
            layer = next(n for n, g in pyogrio.list_layers(f) if g and n != "layer_styles")
        meta, _, geom, dati_campi = pyogrio.raw.read(f, layer=layer)
    crs = meta.get("crs") or "EPSG:25832"
    trasf = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    colonne = dict(zip(list(meta["fields"]), dati_campi))
    feats = []
    for i, wkb in enumerate(geom):
        if wkb is None:
            continue
        g = shapely.transform(shapely.from_wkb(wkb), lambda co: [trasf.transform(x, y) for x, y in co])
        g = shapely.set_precision(g, 1e-7)
        props = {k: _valore(colonne[k][i]) for k in campi if k in colonne}
        if "note" in props:
            props["note"] = _senza_titolare(props["note"])
        feats.append({"type": "Feature", "properties": props, "geometry": shapely.geometry.mapping(g)})
    return {"type": "FeatureCollection", "crs_originale": str(crs), "features": feats}


def scarica(dest: Path) -> Path:
    out = {"url": BASE.format("…"), "scaricato": dt.datetime.now().isoformat(timespec="seconds")}
    for nome, (uuid, campi) in STRATI.items():
        out[nome] = _leggi_zip(I._apri(BASE.format(uuid)), campi)
        log.info("trento: %s %d elementi", nome, len(out[nome]["features"]))
    if not out["impianti"]["features"]:
        raise RuntimeError("Trento: nessun impianto GDI nello zip")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return dest


# ------------------------------------------------------------------------------------------------- lettura
def _base(pratica) -> str:
    return I._pratica(pratica).split("-")[0]


def _nome_chiave(s: str) -> str:
    """Nome per i confronti: senza «(DMV)», sigle fra parentesi, «Restituzione», «DMV», suffissi «_1», «_2_…»."""
    s = re.sub(r"\(.*?\)", " ", I._testo(s))
    s = re.sub(r"_.*$", "", s)
    s = re.sub(r"(?i)\b(restituzione|dmv|traversa di)\b", " ", s)
    return I.norma(s)


def _compatto(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s)


def _stesso_nome(a: str, b: str) -> bool:
    ca, cb = _compatto(a), _compatto(b)
    return bool(ca and cb) and (ca in cb or cb in ca)


def _note(note) -> dict:
    v = {}
    for pezzo in I._testo(note).split("|"):
        k, _, x = pezzo.partition("=")
        if k.strip():
            v[k.strip().lower()] = I._num(x)
    return v


def _punto(f) -> tuple[float, float] | None:
    co = (f.get("geometry") or {}).get("coordinates") or []
    return (float(co[0]), float(co[1])) if len(co) >= 2 else None


def _linee(f) -> list[list[tuple[float, float]]]:
    g = f.get("geometry") or {}
    co = g.get("coordinates") or []
    parti = co if g.get("type") == "MultiLineString" else [co]
    return [[(float(p[0]), float(p[1])) for p in parte] for parte in parti if len(parte) >= 2]


class _Rete:
    """Grafo delle condotte di una pratica, in metri (EPSG:25832): estremi e vertici agganciati entro SNAP_M."""

    def __init__(self, linee_m: list[list[tuple[float, float]]]):
        self.nodi: list[tuple[float, float]] = []
        self.adj: dict[int, list[tuple[int, float]]] = defaultdict(list)
        for parte in linee_m:
            prec = self._nodo(parte[0])
            for p in parte[1:]:
                j = self._nodo(p)
                if j != prec:
                    d = math.dist(self.nodi[prec], self.nodi[j])
                    self.adj[prec].append((j, d))
                    self.adj[j].append((prec, d))
                prec = j

    def _nodo(self, p) -> int:
        for i, q in enumerate(self.nodi):
            if (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 <= SNAP_M ** 2:
                return i
        self.nodi.append((p[0], p[1]))
        return len(self.nodi) - 1

    def vicino(self, p) -> int | None:
        if not self.nodi:
            return None
        i = min(range(len(self.nodi)), key=lambda k: (self.nodi[k][0] - p[0]) ** 2 + (self.nodi[k][1] - p[1]) ** 2)
        return i if math.dist(self.nodi[i], p) <= AGGANCIO_M else None

    def prima(self, da: int, mete: dict[int, str]) -> str | None:
        """La meta più vicina lungo la rete (Dijkstra)."""
        dist, coda = {da: 0.0}, [(0.0, da)]
        while coda:
            d, u = heapq.heappop(coda)
            if d > dist[u]:
                continue
            if u in mete:
                return mete[u]
            for v, w in self.adj[u]:
                if d + w < dist.get(v, math.inf):
                    dist[v] = d + w
                    heapq.heappush(coda, (d + w, v))
        return None


def _collega_prese(prese: list[dict], centrali: list[dict], condotte: list[dict], a_metri) -> None:
    """Mette `collegato_a` e `collegamento` sulle prese (vedi le regole nel docstring del modulo)."""
    per_pratica_c, per_pratica_p = defaultdict(list), defaultdict(list)
    for c in centrali:
        per_pratica_c[c["attributi"]["pratica"]].append(c)
    for p in prese:
        per_pratica_p[p["attributi"]["pratica"]].append(p)
    linee = defaultdict(list)
    for f in condotte:
        for parte in _linee(f):
            linee[_base((f.get("properties") or {}).get("pratica"))].append([a_metri(*xy) for xy in parte])

    def lega(p, c, come):
        p["attributi"]["collegato_a"] = [{"verso": "valle", "id": c["id_fonte"]}]
        p["attributi"]["collegamento"] = come

    for pratica, pp in per_pratica_p.items():
        cc = per_pratica_c.get(pratica, [])
        if not cc:
            continue
        if len(cc) == 1:
            for p in pp:
                lega(p, cc[0], "unica centrale")
            continue
        restano = []
        for p in pp:
            testo = I.norma(p["nome"])
            p_dmv = bool(re.search(r"\bdmv\b", testo))
            nominate = []
            for c in cc:
                k = _nome_chiave(c["nome"])
                if not k or bool(c["attributi"].get("dmv")) != p_dmv:
                    continue
                m = re.search(rf"\b(?:per|impianto|centralina)\b(?:\s+(?:{_RACCORDO}))*\s+{re.escape(k)}\b", testo)
                if m:
                    nominate.append((m.start(), c))
            dmv = [c for c in cc if c["attributi"].get("dmv")]
            if nominate:
                lega(p, min(nominate, key=lambda x: x[0])[1], "nome")
            elif p_dmv and len(dmv) == 1:
                lega(p, dmv[0], "dmv")
            else:
                restano.append(p)
        if not restano or not linee.get(pratica):
            continue
        rete = _Rete(linee[pratica])
        mete = {}
        for c in cc:
            if not c["attributi"].get("dmv"):
                n = rete.vicino(a_metri(c["lon"], c["lat"]))
                if n is not None:
                    mete.setdefault(n, c["id_fonte"])
        gruppi = defaultdict(list)
        for p in restano:
            m = re.search(r"-(\d+)D", p["attributi"].get("codice_presa") or "")
            gruppi[m.group(1) if m else "?"].append(p)
        per_id = {c["id_fonte"]: c for c in cc}
        for g, membri in gruppi.items():
            trovate = set()
            for p in membri:
                n = rete.vicino(a_metri(p["lon"], p["lat"]))
                t = rete.prima(n, mete) if n is not None else None
                if t:
                    trovate.add(t)
            if g != "?" and len(trovate) == 1:
                c = per_id[trovate.pop()]
                for p in membri:
                    lega(p, c, "condotte")


def _fondi_pup(centrali: list[dict], pup: list[dict], a_metri) -> list[dict]:
    """Aggiunge alle centrali GDI potenza e portate del P017; restituisce le righe P017 senza centrale GDI."""
    per_centrale, sole = defaultdict(list), []
    for r in pup:
        k = _nome_chiave(r["codice"])
        pr = a_metri(r["lon"], r["lat"])
        migliore = None
        for c in centrali:
            d = math.dist(pr, a_metri(c["lon"], c["lat"]))
            kc = _nome_chiave(c["nome"])
            ok = (_stesso_nome(k, kc) and d <= 25_000) or (I.somiglianza(k, kc) >= 0.5 and d <= 2_000)
            if ok and (migliore is None or d < migliore[0]):
                migliore = (d, c)
        if migliore:
            per_centrale[migliore[1]["id_fonte"]].append(r)
        else:
            sole.append(r)
    for c in centrali:
        righe = per_centrale.get(c["id_fonte"])
        if not righe:
            continue
        a = c["attributi"]
        kw = [r["kw"] for r in righe if r["kw"]]
        qm = [r["q_media"] for r in righe if r["q_media"]]
        qx = [r["q_max"] for r in righe]
        a["potenza_concessione_kw"] = round(sum(kw), 1) if kw else None
        a["q_media_m3s"] = round(sum(qm), 3) if qm else None
        a["qmax_m3s"] = round(sum(qx), 3) if qx and all(qx) else None
        a["concessioni_pup"] = [{"codice": r["codice"], "potenza_concessione_kw": r["kw"], "q_media_m3s": r["q_media"],
                                 "qmax_m3s": r["q_max"]} for r in righe]
        a["tabella"] = f"{a['tabella']}; {TABELLE['pup']}"
        for k in [k for k, v in a.items() if v is None]:
            del a[k]
    return sole


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    in_metri = Transformer.from_crs("EPSG:4326", "EPSG:25832", always_xy=True)

    def a_metri(lon, lat):
        return in_metri.transform(lon, lat)

    centrali, prese, rest = [], [], []
    for f in (d.get("impianti") or {}).get("features") or []:
        p, xy = f.get("properties") or {}, _punto(f)
        if not xy or I._testo(p.get("datafine")):
            continue
        tipo = I.norma(p.get("tipo"))
        nome = re.sub(r"\s+", " ", I._testo(p.get("descrizione")))
        comuni = dict(pratica=_base(p.get("pratica")) or None, aggiornamento=I._testo(p.get("dataagg")) or None,
                      posizione="esatta", licenza=LICENZA, tabella=TABELLE["impianti"])
        idf = f"gdi-{I._testo(p.get('classid'))}"
        if tipo == "centrale":
            centrali.append(I._elemento(FONTE, idf, "centrale", *xy, nome, dmv=True if re.search(r"(?i)\bdmv\b", nome)
                                        else None, **comuni))
        elif tipo.startswith("opera di presa"):
            prese.append(I._elemento(FONTE, idf, "presa", *xy, nome, codice_presa=I._pratica(p.get("pratica")) or None,
                                     **comuni))
        elif tipo == "restituzione":
            rest.append(I._elemento(FONTE, idf, "restituzione", *xy, nome, **comuni))
    pup = []
    for f in (d.get("pup") or {}).get("features") or []:
        p, xy = f.get("properties") or {}, _punto(f)
        if not xy or I._testo(p.get("datafine")):
            continue
        n = _note(p.get("note"))
        kw, qm, qx = n.get("kw_nom"), n.get("q_media"), n.get("q_max")
        pup.append({"codice": I._testo(p.get("codice")), "lon": xy[0], "lat": xy[1], "kw": kw or None,
                    "q_media": round(qm / 1000.0, 3) if qm else None, "q_max": round(qx / 1000.0, 3) if qx else None,
                    "dataini": I._testo(p.get("dataini")) or None})
    sole = _fondi_pup(centrali, pup, a_metri)
    for r in sole:
        centrali.append(I._elemento(
            FONTE, f"pup-{_compatto(I.norma(r['codice']))}", "centrale", r["lon"], r["lat"], r["codice"],
            potenza_concessione_kw=r["kw"], q_media_m3s=r["q_media"], qmax_m3s=r["q_max"], codice_pup=r["codice"],
            aggiornamento=r["dataini"], posizione="esatta", licenza=LICENZA, tabella=TABELLE["pup"]))
    _collega_prese(prese, [c for c in centrali if c["attributi"].get("pratica")],
                   (d.get("condotte") or {}).get("features") or [], a_metri)
    per_pratica = defaultdict(list)
    for c in centrali:
        if c["attributi"].get("pratica"):
            per_pratica[c["attributi"]["pratica"]].append(c)
    for r in rest:
        cc = per_pratica.get(r["attributi"]["pratica"]) or []
        k = _nome_chiave(r["nome"])
        r_dmv = bool(re.search(r"(?i)\bdmv\b", r["nome"]))
        uguali = [c for c in cc if k and _nome_chiave(c["nome"]) == k and bool(c["attributi"].get("dmv")) == r_dmv]
        uguali = (uguali or [c for c in cc if bool(c["attributi"].get("dmv")) == r_dmv]
                  or [c for c in cc if k and _nome_chiave(c["nome"]) == k])
        pr = a_metri(r["lon"], r["lat"])
        c = min(uguali or cc, key=lambda c: math.dist(pr, a_metri(c["lon"], c["lat"])), default=None)
        if c:
            r["attributi"]["collegato_a"] = [{"verso": "monte", "id": c["id_fonte"]}]
    out = centrali + prese + rest
    # condotte sulle prese (stesso codice di pratica di base), come per Arpae
    condotte = [{"attributes": {"PROC": _base((f.get("properties") or {}).get("pratica"))},
                 "geometry": {"paths": [[list(xy) for xy in parte] for parte in _linee(f)]}}
                for f in (d.get("condotte") or {}).get("features") or []
                if not I._testo((f.get("properties") or {}).get("datafine"))]
    I._condotte_arpae(out, condotte, FONTE)
    log.info("trento: %s; prese collegate %s", dict(Counter(e["tipo"] for e in out)),
             dict(Counter(p["attributi"].get("collegamento", "nessuno") for p in prese)))
    return out
