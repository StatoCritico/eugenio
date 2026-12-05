"""Impianti fotovoltaici a terra già realizzati in Italia → DUE archivi separati (§ 2 e § 7 del contratto; decisione di
Paolo del 30/11/2026): `impianti_fv_osm.sqlite` (OpenStreetMap, ODbL) e `impianti_fv_tzsam.sqlite` (TZ-SAM, CC BY-NC 4.0),
mai uniti in un file. L'unione senza doppioni si fa al momento della domanda (`doppioni`, usata da `cumulo.py`).

Fonti (ricerca e licenze in `../ricerche/D_impianti_cumulo.md`):

  * **OpenStreetMap** (ODbL 1.0, © OpenStreetMap contributors): aree `power=plant` con `plant:source=solar` (o
    `plant:method=photovoltaic`) e aree `power=generator` con `generator:source=solar` (o `generator:method=photovoltaic`),
    dall'estratto Italia di Geofabrik (https://download.geofabrik.de/europe/italy-latest.osm.pbf, ~2 GB) o dagli estratti
    regionali di https://download.openstreetmap.fr/extracts/europe/italy/ (letti uno dopo l'altro, stesso risultato).
  * **ISPRA, carta dei cambiamenti del consumo di suolo** (facoltativo nell'archivio OSM, `--ispra-cambi`, serve rasterio):
    pixel di 10 m passati nell'ultimo anno alla classe 125 «fotovoltaico a terra ad alta densità» (codici 2125 e xxx125),
    per gli impianti più recenti (CC BY 4.0, la stessa carta della fase 16).
  * **TransitionZero Solar Asset Mapper (TZ-SAM)** (archivio a parte, `costruisci-tzsam`): poligoni da Sentinel-2 +
    apprendimento automatico, capacità stimata (`capacity_mw`) e finestra di costruzione. Licenza **CC BY-NC 4.0** (non
    commerciale): attribuzione, nota NC e menzione delle modifiche (MODIFICHE_TZSAM) in ogni uso.

Costruzione di ciascun archivio (EPSG:3035):
  1. i `power=generator` (spesso le singole file di pannelli) che stanno per più di metà dentro un `power=plant` si
     scartano (c'è già il recinto); gli altri si raggruppano per vicinanza (chiusura di CHIUSURA_M metri);
  2. poligoni della stessa fonte che si sovrappongono per almeno SOVRAPPOSIZIONE (30 %) dell'area del più piccolo sono lo
     stesso impianto (unione-ricerca); nell'archivio OSM i poligoni ISPRA confermano o aggiungono impianti;
  3. restano gli impianti di almeno SOGLIA_M2 (2.000 m² ≈ 0,1 MWp): sotto ci sono quasi solo tetti e pensiline; si
     scartano anche le aree OSM con `location=roof|rooftop`, `generator:place=roof` o `building=*` e (seconda lettura del
     file, `togli_tetti`) quelle coperte per più di metà da edifici OSM;
  4. i poligoni TZ-SAM si erodono di EROSIONE_TZSAM_M (10 m, alone del pixel Sentinel-2).

Potenza stimata = superficie (ha) × densità per epoca (DENSITA_MWP_HA: 0,45 MWp/ha entro il 2017, 0,65 dal 2018, 0,50 se
l'anno non si sa), calibrata sulle potenze per provincia di Terna e su TZ-SAM (vedi `calibra`, `confronta_province` e la
ricerca). La potenza dichiarata in OSM (rara) e la capacità TZ-SAM originale restano negli attributi (`mwp_osm`,
`mwp_tzsam`). Nell'unione al volo un impianto OSM senza anno prende l'epoca dal poligono TZ-SAM che lo ricopre
(`epoca_da_tzsam`; verifica sull'anagrafe FER della Puglia in ricerche/D_brindisi_densita.md).

Uso (sull'host, venv della fase 18 con pyosmium, shapely, pyproj, pyogrio; rasterio solo per --ispra-cambi):

    python -m fv_vincoli.impianti_fv scarica --cartella /srv/lavoro/fv_vincoli_tmp [--tzsam-zenodo]
    python -m fv_vincoli.impianti_fv costruisci --osm /srv/lavoro/fv_vincoli_tmp/italy-latest.osm.pbf \\
            [--ispra-cambi …/consumo_suolo_2024-2025.tif] [--uscita …/fv_vincoli/impianti_fv_osm.sqlite]
    python -m fv_vincoli.impianti_fv costruisci-tzsam --tzsam …/analysis_polygons.gpkg --edizione "Q1 2026" \\
            [--uscita …/fv_vincoli/impianti_fv_tzsam.sqlite]
    python -m fv_vincoli.impianti_fv calibra --osm … [--tzsam …]            # stampa i rapporti MWp/ha
    python -m fv_vincoli.impianti_fv province --dati /srv/energia/dati/fv_vincoli --anno 2025 --csv /srv/lavoro/…/province.csv
            # controllo interno di completezza contro la potenza FV di Terna per provincia (CSV fuori dal repository)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import sqlite3
import statistics
import time
from collections import defaultdict
from pathlib import Path

import shapely
from pyproj import Transformer
from shapely import wkb as swkb
from shapely.strtree import STRtree

log = logging.getLogger("fv_vincoli.impianti_fv")

ID = "impianti_fv"              # nome comune dello strato (registro); gli archivi sono due, separati:
ID_OSM = "impianti_fv_osm"      # OpenStreetMap (ODbL) [+ ISPRA, CC BY 4.0]
ID_TZSAM = "impianti_fv_tzsam"  # TZ-SAM (CC BY-NC 4.0)
SOGLIA_M2 = 2000.0          # superficie minima di un impianto a terra (sotto: tetti, pensiline, piccoli impianti)
CHIUSURA_M = 10.0           # raggruppamento delle file di pannelli (`power=generator`) senza recinto
SOVRAPPOSIZIONE = 0.30      # quota dell'area del più piccolo oltre la quale due poligoni sono lo stesso impianto
# MWp per ettaro di superficie dell'impianto (recinto o sagoma), per epoca di costruzione; calibrati il 30/11/2026 sulle
# potenze FV per provincia di Terna (2025, tetti compresi) in Puglia, Basilicata e Lazio, su TZ-SAM (mediana 0,545 MW/ha,
# stima globale) e sui valori tipici (Conto Energia 2010-2013: moduli 230-250 Wp, ~2,2 ha/MWp; dal 2018 moduli
# 400-600 Wp, 1,4-1,6 ha/MWp); vedi la ricerca D_impianti_cumulo.md. Nei tag OSM la potenza c'è quasi mai (6 su 1.821).
DENSITA_MWP_HA = {"entro_2017": 0.45, "dal_2018": 0.65, "ignota": 0.50}
# i poligoni di TZ-SAM (Sentinel-2, pixel di 10 m) hanno un alone di circa un pixel: in Puglia sono in mediana 1,28 volte
# il recinto OSM dello stesso impianto; con un'erosione di 10 m il rapporto torna 1,01 (919 coppie, 30/11/2026)
EROSIONE_TZSAM_M = 10.0
ITALIA_BBOX = (6.5, 35.4, 18.6, 47.1)       # lon/lat: riquadro per il ritaglio grezzo di TZ-SAM
MARGINE_CONFINE_M = 2000.0                  # impianti fuori dai comuni ISTAT generalizzati ma entro 2 km: italiani

URL_GEOFABRIK = "https://download.geofabrik.de/europe/italy-latest.osm.pbf"
URL_OSM_FR = "https://download.openstreetmap.fr/extracts/europe/italy/"
URL_OSM_FR_ITALIA = "https://download.openstreetmap.fr/extracts/europe/italy-latest.osm.pbf"
URL_TZSAM = "https://zenodo.org/api/records/11368204/versions/latest"
PAGINA_TZSAM = "https://www.transitionzero.org/products/solar-asset-mapper"
AGENTE = {"User-Agent": "EuGEnio (https://eugenio.statocritico.it) - impianti FV a terra"}
MAPPA = Path(__file__).resolve().parents[2] / "fase5-sito" / "sito" / "dati" / "mappa"

ATTRIBUZIONE_OSM = "© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)"
ATTRIBUZIONE_TZSAM = "TransitionZero Solar Asset Mapper, TransitionZero, {edizione} release (CC BY-NC 4.0)"
MODIFICHE_TZSAM = ("dati modificati da EuGEnio: ritaglio sull'Italia, poligoni erosi di 10 m, comune ISTAT aggiunto, "
                   "potenza ristimata dalla superficie, impianti già in OpenStreetMap esclusi dai conteggi")
NOTA_TZSAM = "include dati TZ-SAM, CC BY-NC 4.0 (solo uso non commerciale)"
ATTRIBUZIONE_ISPRA = "ISPRA/SNPA, carta nazionale del consumo di suolo, cambiamenti {periodo} (CC BY 4.0)"

_A3035 = Transformer.from_crs(4326, 3035, always_xy=True)
_A4326 = Transformer.from_crs(3035, 4326, always_xy=True)


def in_metri(g):
    """Geometria lon/lat → EPSG:3035 (vettoriale, veloce)."""
    return shapely.transform(g, lambda xy: _vett(_A3035, xy))


def in_gradi(g):
    return shapely.transform(g, lambda xy: _vett(_A4326, xy))


def _vett(t: Transformer, xy):
    import numpy as np
    x, y = t.transform(xy[:, 0], xy[:, 1])
    return np.column_stack([x, y])


def ripara(g):
    """make_valid e solo le parti poligonali (le linee che make_valid può lasciare non servono)."""
    if g is None or g.is_empty:
        return None
    if not g.is_valid:
        g = shapely.make_valid(g)
    if g.geom_type == "GeometryCollection":
        parti = [p for p in g.geoms if p.geom_type in ("Polygon", "MultiPolygon")]
        g = shapely.union_all(parti) if parti else None
    return g if g is not None and not g.is_empty else None


# ------------------------------------------------------------------------------------------------- potenza e date
RE_POTENZA = re.compile(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(gw|mw|kw|w)p?\s*$", re.I)


def potenza_mw(v) -> float | None:
    """Tag OSM di potenza → MW: «1 MW», «998 kW», «1,5 MWp», «0.99MW». Senza unità o «yes» → None (ambigui)."""
    if v is None:
        return None
    m = RE_POTENZA.match(str(v))
    if not m:
        return None
    x = float(m.group(1).replace(",", "."))
    return x * {"gw": 1000.0, "mw": 1.0, "kw": 0.001, "w": 1e-6}[m.group(2).lower()]


def anno(v) -> int | None:
    """Primo anno plausibile (1990–2100) in un testo: «2011-06», «~2010», «2023-02-15T…»."""
    m = re.search(r"(19[89]\d|20\d\d)", str(v or ""))
    return int(m.group(1)) if m else None


def densita(anno_costruzione: int | None) -> float:
    """MWp/ha per l'epoca: entro il 2017 (Conto Energia, quasi tutti gli impianti a terra esistenti), dal 2018, ignota."""
    if anno_costruzione is None:
        return DENSITA_MWP_HA["ignota"]
    return DENSITA_MWP_HA["entro_2017" if anno_costruzione <= 2017 else "dal_2018"]


def mwp_stimati(area_m2: float, anno_costruzione: int | None = None) -> float:
    return round(area_m2 / 10000.0 * densita(anno_costruzione), 3)


# ------------------------------------------------------------------------------------------------- lettura OSM
def _tetto(tg: dict) -> bool:
    loc = (tg.get("location") or "").lower()
    if any(x in loc for x in ("roof", "rooftop")):
        return True
    if (tg.get("generator:place") or "").lower() in ("roof", "rooftop"):
        return True
    b = (tg.get("building") or "").lower()
    return bool(b) and b != "no"


def _solare(tg: dict) -> str | None:
    p = tg.get("power")
    if p == "plant" and (tg.get("plant:source") == "solar" or tg.get("plant:method") == "photovoltaic"):
        return "plant"
    if p == "generator" and (tg.get("generator:source") == "solar" or tg.get("generator:method") == "photovoltaic"):
        return "generator"
    return None


def leggi_osm(pbf: Path) -> list[dict]:
    """Aree FV di un file .osm.pbf → candidati {geom (3035), fonte, tipo, rif, nome, mw, anno, tetto}."""
    import osmium
    wkbf = osmium.geom.WKBFactory()
    out = []
    t0 = time.monotonic()
    fp = (osmium.FileProcessor(str(pbf)).with_areas(osmium.filter.KeyFilter("power"))
          .with_filter(osmium.filter.KeyFilter("power")))
    for o in fp:
        if not o.is_area():
            continue
        tg = dict(o.tags)
        tipo = _solare(tg)
        if not tipo:
            continue
        try:
            g = ripara(swkb.loads(wkbf.create_multipolygon(o), hex=True))
        except Exception:   # noqa: BLE001  (anelli non chiusi, relazioni incomplete ai bordi dell'estratto)
            continue
        if g is None:
            continue
        rif = ("w" if o.from_way() else "r") + str(o.orig_id())
        mw = potenza_mw(tg.get(f"{tipo}:output:electricity"))
        out.append({"geom": in_metri(g), "fonte": "osm", "tipo": tipo, "rif": rif, "nome": tg.get("name") or "",
                    "operatore": tg.get("operator") or "", "mw": mw, "anno": anno(tg.get("start_date")),
                    "tetto": _tetto(tg)})
    log.info("OSM %s: %d aree FV in %.0f s", Path(pbf).name, len(out), time.monotonic() - t0)
    return out


def raggruppa_generatori(cand: list[dict]) -> list[dict]:
    """Toglie i tetti, scarta i generatori dentro un recinto `power=plant` e raggruppa gli altri per vicinanza."""
    cand = [c for c in cand if not c["tetto"]]
    piante = [c for c in cand if c["tipo"] == "plant"]
    gen = [c for c in cand if c["tipo"] == "generator"]
    albero = STRtree([p["geom"] for p in piante]) if piante else None
    liberi = []
    for c in gen:
        a = c["geom"].area
        dentro = 0.0
        if albero is not None and a > 0:
            for i in albero.query(c["geom"]):
                dentro += c["geom"].intersection(piante[int(i)]["geom"]).area
        if a > 0 and dentro / a > 0.5:
            continue
        liberi.append(c)
    gruppi = []
    if liberi:
        uniti = shapely.union_all([c["geom"].buffer(CHIUSURA_M, 4) for c in liberi])
        parti = list(uniti.geoms) if hasattr(uniti, "geoms") else [uniti]
        albero_g = STRtree([c["geom"] for c in liberi])
        for parte in parti:
            membri = [liberi[int(i)] for i in albero_g.query(parte, predicate="intersects")]
            if not membri:
                continue
            g = ripara(parte.buffer(-CHIUSURA_M, 4)) or shapely.union_all([m["geom"] for m in membri])
            mw = [m["mw"] for m in membri if m["mw"]]
            anni = [m["anno"] for m in membri if m["anno"]]
            gruppi.append({"geom": g, "fonte": "osm", "tipo": "generator", "rif": ",".join(m["rif"] for m in membri[:20])
                           + ("…" if len(membri) > 20 else ""), "nome": next((m["nome"] for m in membri if m["nome"]), ""),
                           "operatore": next((m["operatore"] for m in membri if m["operatore"]), ""),
                           "mw": round(sum(mw), 4) if len(mw) == len(membri) else None,
                           "anno": min(anni) if anni else None, "tetto": False, "n_generatori": len(membri)})
    return piante + gruppi


def togli_tetti(cand: list[dict], pbf: Path, quota: float = 0.5) -> list[dict]:
    """Seconda lettura del file OSM: scarta i candidati coperti per più di `quota` da edifici (`building=*`): pannelli
    disegnati sopra un capannone senza `location=roof` (nel Lazio 13 gruppi di generatori su 62, 7,6 ha). Si leggono
    solo gli edifici che toccano un candidato (R*Tree), ~30 s per regione."""
    import osmium
    if not cand:
        return cand
    albero = STRtree([in_gradi(c["geom"]) for c in cand])
    coperto = [0.0] * len(cand)
    wkbf = osmium.geom.WKBFactory()
    fp = (osmium.FileProcessor(str(pbf)).with_areas(osmium.filter.KeyFilter("building"))
          .with_filter(osmium.filter.KeyFilter("building")))
    for o in fp:
        if not o.is_area() or o.tags.get("building") == "no":
            continue
        try:
            b = swkb.loads(wkbf.create_multipolygon(o), hex=True)
        except Exception:   # noqa: BLE001
            continue
        idx = albero.query(b, predicate="intersects")
        if len(idx):
            bm = in_metri(b)
            for i in idx:
                coperto[int(i)] += cand[int(i)]["geom"].intersection(bm).area
    out = [c for c, a in zip(cand, coperto) if a <= quota * c["geom"].area]
    log.info("OSM %s: %d candidati su edifici scartati", Path(pbf).name, len(cand) - len(out))
    return out


# ------------------------------------------------------------------------------------------------- TZ-SAM e ISPRA
def leggi_tzsam(gpkg: Path, bbox=ITALIA_BBOX) -> list[dict]:
    """Poligoni di TZ-SAM (analysis_polygons) nel riquadro dell'Italia; il ritaglio fine lo fanno i comuni."""
    import pyogrio
    df = pyogrio.read_dataframe(str(gpkg), bbox=bbox)
    col = {c.lower(): c for c in df.columns}
    out = []
    for _, r in df.iterrows():
        g = ripara(r.geometry)
        if g is None:
            continue
        g = ripara(in_metri(g).buffer(-EROSIONE_TZSAM_M, 4))
        if g is None:
            continue
        cap = r.get(col.get("capacity_mw", ""), None)
        prima, dopo = r.get(col.get("constructed_before", ""), None), r.get(col.get("constructed_after", ""), None)
        out.append({"geom": g, "fonte": "tzsam", "tipo": "tzsam", "rif": str(r.get(col.get("cluster_id", ""), "")),
                    "nome": "", "operatore": "", "mw": float(cap) if cap is not None and cap == cap else None,
                    "anno": anno(prima), "anno_dopo": anno(dopo), "tetto": False})
    log.info("TZ-SAM %s: %d poligoni nel riquadro Italia", Path(gpkg).name, len(out))
    return out


def leggi_ispra_cambi(tif: Path, classe: int = 125) -> list[dict]:
    """Pixel della carta dei cambiamenti ISPRA passati alla classe 125 (FV a terra) → poligoni (uno per gruppo contiguo).
    Codici: 2125 = da non consumato a FV; a 6 cifre xxx125 = da un'altra classe consumata (es. 122125 cantiere → FV)."""
    import numpy as np
    import rasterio
    from rasterio import features
    from rasterio.warp import transform_geom
    out = []
    with rasterio.open(tif) as src:
        for _, fin in src.block_windows(1):
            a = src.read(1, window=fin)
            m = (a == 2000 + classe) | ((a >= 100000) & (a % 1000 == classe))
            if not m.any():
                continue
            tr = src.window_transform(fin)
            for geo, _v in features.shapes(np.ones(a.shape, dtype="uint8"), mask=m, transform=tr):
                g = shapely.geometry.shape(transform_geom(src.crs, "EPSG:3035", geo))
                out.append({"geom": g, "fonte": "ispra", "tipo": "ispra", "rif": "", "nome": "", "operatore": "",
                            "mw": None, "anno": None, "tetto": False})
    # i pezzi tagliati dai blocchi del raster si riuniscono
    if out:
        uniti = shapely.union_all([c["geom"].buffer(1) for c in out]).buffer(-1)
        parti = list(uniti.geoms) if hasattr(uniti, "geoms") else [uniti]
        out = [{"geom": p, "fonte": "ispra", "tipo": "ispra", "rif": str(int(round(p.area / 100))), "nome": "",
                "operatore": "", "mw": None, "anno": None, "tetto": False} for p in parti if not p.is_empty]
    log.info("ISPRA %s: %d aree passate a FV a terra", Path(tif).name, len(out))
    return out


# ------------------------------------------------------------------------------------------------- unione
def _gruppi(cand: list[dict]) -> list[list[dict]]:
    """Unione-ricerca: due candidati stanno insieme se l'intersezione è ≥ SOVRAPPOSIZIONE dell'area del più piccolo."""
    n = len(cand)
    padre = list(range(n))

    def radice(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    if n:
        albero = STRtree([c["geom"] for c in cand])
        a, b = albero.query([c["geom"] for c in cand], predicate="intersects")
        for i, j in zip(a.tolist(), b.tolist()):
            if i >= j:
                continue
            gi, gj = cand[i]["geom"], cand[j]["geom"]
            if gi.intersection(gj).area >= SOVRAPPOSIZIONE * min(gi.area, gj.area):
                ri, rj = radice(i), radice(j)
                if ri != rj:
                    padre[rj] = ri
    gruppi = defaultdict(list)
    for i in range(n):
        gruppi[radice(i)].append(cand[i])
    return list(gruppi.values())


def _nuovo(membri: list[dict], fonte: str, geom=None, quota_mw: float = 1.0) -> dict | None:
    g = geom if geom is not None else ripara(shapely.union_all([m["geom"] for m in membri]))
    if g is None:
        return None
    mw = [m["mw"] for m in membri if m["mw"]]
    anni = [m["anno"] for m in membri if m["anno"]]
    dopo = [m.get("anno_dopo") for m in membri if m.get("anno_dopo")]
    imp = {"geom": g, "fonti": {fonte}, "nome": next((m["nome"] for m in membri if m["nome"]), ""),
           "operatore": next((m["operatore"] for m in membri if m["operatore"]), ""),
           "rif": {fonte: [m["rif"] for m in membri][:20]}, "mwp_osm": None, "mwp_tzsam": None,
           "anno": None, "anno_fonte": None, "costruito_dopo": max(dopo) if dopo else None}
    if fonte == "osm":
        imp["mwp_osm"] = round(sum(mw), 3) if mw and len(mw) == len(membri) else None
        if anni:
            imp["anno"], imp["anno_fonte"] = min(anni), "osm start_date"
    elif fonte == "tzsam":
        imp["mwp_tzsam"] = round(sum(mw) * quota_mw, 3) if mw else None
        if anni:
            imp["anno"], imp["anno_fonte"] = min(anni), "tzsam constructed_before"
    return imp


def unisci(cand: list[dict], soglia_m2: float = SOGLIA_M2) -> list[dict]:
    """Candidati di tutte le fonti → impianti senza doppioni.

    Le geometrie di OpenStreetMap (recinti e file di pannelli disegnati a mano) hanno la precedenza: i candidati OSM si
    uniscono fra loro per sovrapposizione e danno gli impianti. Poi, fonte per fonte (TZ-SAM, poi ISPRA), ogni gruppo di
    poligoni della fonte: se tocca impianti già trovati (intersezione ≥ SOVRAPPOSIZIONE dell'area del più piccolo) li
    conferma (la fonte va in `fonti`, la capacità TZ-SAM si divide per quota d'intersezione); la parte che resta fuori
    diventa un impianto nuovo se è almeno SOVRAPPOSIZIONE della sua area e ≥ soglia; se non tocca nulla è un impianto
    nuovo. Così un poligono TZ-SAM che raggruppa più impianti vicini («cluster») non li fonde in uno solo."""
    cand = [c for c in cand if c["geom"] is not None and not c["geom"].is_empty and c["geom"].area > 0]
    impianti = [i for i in (_nuovo(g, "osm") for g in _gruppi([c for c in cand if c["fonte"] == "osm"])) if i]
    for fonte in ("tzsam", "ispra"):
        nuovi = []
        albero = STRtree([i["geom"] for i in impianti]) if impianti else None
        for gr in _gruppi([c for c in cand if c["fonte"] == fonte]):
            gs = ripara(shapely.union_all([m["geom"] for m in gr]))
            if gs is None:
                continue
            tocchi = []
            if albero is not None:
                for k in albero.query(gs, predicate="intersects"):
                    imp = impianti[int(k)]
                    inter = imp["geom"].intersection(gs).area
                    if inter >= SOVRAPPOSIZIONE * min(imp["geom"].area, gs.area):
                        tocchi.append((imp, inter))
            if not tocchi:
                i = _nuovo(gr, fonte, gs)
                if i:
                    nuovi.append(i)
                continue
            mw = sum(m["mw"] for m in gr if m["mw"])
            somma = sum(x[1] for x in tocchi)
            resto = ripara(gs.difference(shapely.union_all([x[0]["geom"] for x in tocchi])))
            quota_resto = resto.area / gs.area if resto is not None else 0.0
            if not (quota_resto >= SOVRAPPOSIZIONE and resto.area >= soglia_m2):
                resto, quota_resto = None, 0.0          # margini: la capacità va tutta agli impianti toccati
            for imp, inter in tocchi:
                imp["fonti"].add(fonte)
                imp["rif"].setdefault(fonte, []).extend(m["rif"] for m in gr[:5])
                if fonte == "tzsam" and mw:
                    imp["mwp_tzsam"] = round((imp["mwp_tzsam"] or 0) + mw * (1 - quota_resto) * inter / somma, 3)
                if imp["anno"] is None and fonte == "tzsam":
                    anni = [m["anno"] for m in gr if m["anno"]]
                    if anni:
                        imp["anno"], imp["anno_fonte"] = min(anni), "tzsam constructed_before"
            if resto is not None:
                i = _nuovo(gr, fonte, resto, quota_mw=quota_resto)
                if i:
                    nuovi.append(i)
        impianti += nuovi
    out = []
    for imp in impianti:
        area = imp["geom"].area
        if area < soglia_m2:
            continue
        # epoca: l'anno noto; senza anno, un impianto che TZ-SAM ha visto nelle prime immagini è «entro il 2017»
        imp.update({"area_m2": round(area, 1), "mwp_stimati": mwp_stimati(area, imp["anno"]),
                    "densita_mwp_ha": densita(imp["anno"]), "fonti": sorted(imp["fonti"])})
        if imp["fonti"] == ["ispra"]:
            imp["nota"] = "solo ISPRA: nuovo FV a terra nell'ultimo anno della carta dei cambiamenti"
        out.append(imp)
    out.sort(key=lambda x: -x["area_m2"])
    return out


# ------------------------------------------------------------------------------------------------- comuni (ISTAT)
def comuni_mappa(mappa: Path = MAPPA) -> list[dict]:
    """Comuni dei file di mappa del sito (ISTAT 1/1/2026 generalizzati, percorsi SVG in UTM 32N scalato, come in
    fase16-suolo/suolo/mappa.py) → [{istat, nome, prov, prov_nome, regione, regione_nome, geom (4326)}]."""
    S, AX, AY = 0.0010012596459353985, -313.67365575107954, 5226.851664605516
    utm = Transformer.from_crs(32632, 4326, always_xy=True)
    italia = json.loads((Path(mappa) / "italia.json").read_text(encoding="utf-8"))
    nomi_reg = {r["cod"]: r["nome"] for r in italia["regioni"]}
    out = []
    for cod in sorted(nomi_reg):
        f = Path(mappa) / f"{cod}.json"
        if not re.fullmatch(r"\d\d", cod) or not f.exists():
            continue
        m = json.loads(f.read_text(encoding="utf-8"))
        prov = {p["sigla"]: p["nome"] for p in m.get("province", [])}
        for c in m.get("comuni", []):
            g = None
            for parte in c["d"].split("M"):
                pts = [tuple(map(float, q.split(","))) for q in parte.replace("Z", "").split("L") if "," in q]
                if len(pts) < 3:
                    continue
                xs, ys = zip(*[((x - AX) / S, (AY - y) / S) for x, y in pts])
                lon, lat = utm.transform(xs, ys)
                p = shapely.Polygon(list(zip(lon, lat)))
                p = p if p.is_valid else p.buffer(0)
                g = p if g is None else g.symmetric_difference(p)
            if g is not None and not g.is_empty:
                out.append({"istat": c["istat"], "nome": c["nome"], "prov": c["prov"], "prov_nome": prov.get(c["prov"], ""),
                            "regione": cod, "regione_nome": nomi_reg[cod], "geom": g})
    return out


class Comuni:
    """Ricerca del comune che contiene un punto (lon, lat), con il più vicino entro MARGINE_CONFINE_M (coste)."""

    def __init__(self, comuni: list[dict]):
        self.c = comuni
        self.albero = STRtree([c["geom"] for c in comuni])

    def trova(self, lon: float, lat: float) -> dict | None:
        p = shapely.Point(lon, lat)
        for i in self.albero.query(p, predicate="intersects"):
            return self.c[int(i)]
        i = self.albero.nearest(p)
        if i is None:
            return None
        c = self.c[int(i)]
        d = in_metri(shapely.Point(lon, lat)).distance(in_metri(c["geom"]))
        return c if d <= MARGINE_CONFINE_M else None


# ------------------------------------------------------------------------------------------------- scrittura
def _scrivi(percorso: Path, info: dict, elementi) -> int:
    """Archivio § 2 del contratto, senza spezzare i poligoni (un impianto = una riga, così il radar conta giusto: gli
    impianti a terra misurano al più pochi km). Scrittura sicura: temporaneo nella stessa cartella e os.replace."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(percorso.name + f".tmp{os.getpid()}")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    try:
        con.executescript("""
            CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);
            CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT);
            CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy);""")
        n = 0
        for g, nome, tipo, attr in elementi:
            n += 1
            x0, y0, x1, y1 = g.bounds
            con.execute("INSERT INTO elementi VALUES (?,?,?,?,?)",
                        (n, swkb.dumps(g), nome, tipo, json.dumps(attr, ensure_ascii=False, separators=(",", ":"))))
            con.execute("INSERT INTO elementi_rt VALUES (?,?,?,?,?)", (n, x0, x1, y0, y1))
        info = {**info, "n_elementi": str(n), "versione_formato": "1",
                "data_costruzione": dt.datetime.now().isoformat(timespec="seconds")}
        con.executemany("INSERT INTO info VALUES (?,?)", [(k, str(v)) for k, v in info.items()])
        con.commit()
    finally:
        con.close()
    os.replace(tmp, percorso)
    return n


def _scrivi_impianti(impianti: list[dict], uscita: Path, info: dict, mappa: Path) -> dict:
    """Impianti (EPSG:3035) → archivio § 2 con comune, provincia e regione; quelli fuori Italia si scartano."""
    com = Comuni(comuni_mappa(mappa))
    elementi, fuori = [], 0
    for imp in impianti:
        g4 = in_gradi(imp["geom"])
        pt = g4.representative_point()
        c = com.trova(pt.x, pt.y)
        if c is None:
            fuori += 1
            continue
        attr = {k: v for k, v in imp.items() if k != "geom" and v not in (None, "", [], {})}
        attr.update({"comune_istat": c["istat"], "comune": c["nome"], "prov": c["prov"], "regione": c["regione_nome"],
                     "lon": round(pt.x, 6), "lat": round(pt.y, 6)})
        nome = imp["nome"] or f"Impianto FV a terra ({c['nome']})"
        elementi.append((g4, nome, "fv_terra", attr))
    info = {"anno": str(dt.date.today().year), "copertura": "nazionale", "soglia_m2": str(SOGLIA_M2),
            "densita_mwp_ha": json.dumps(DENSITA_MWP_HA), "sovrapposizione": str(SOVRAPPOSIZIONE), **info}
    try:     # archivio.py dell'agente E, se c'è (passo enorme: niente pezzi); altrimenti la scrittura locale, identica
        from .archivio import scrivi_archivio
        n = scrivi_archivio(Path(uscita), info, elementi, passo=1e9)
    except ImportError:
        n = _scrivi(Path(uscita), info, elementi)
    tot = {"archivio": str(uscita), "impianti": n, "fuori_italia": fuori,
           "ha": round(sum(e[3]["area_m2"] for e in elementi) / 1e4, 1),
           "mwp": round(sum(e[3]["mwp_stimati"] for e in elementi), 1),
           "per_fonte": dict(sorted(_conta_fonti(elementi).items()))}
    log.info("%s: %s", info["id"], tot)
    return tot


def costruisci_osm(osm: list[Path], uscita: Path, ispra: Path | None = None, mappa: Path = MAPPA,
                   periodo_ispra: str = "", senza_edifici: bool = False) -> dict:
    """Archivio `impianti_fv_osm.sqlite`: OpenStreetMap (ODbL) e, a richiesta, la carta ISPRA dei cambiamenti (CC BY 4.0,
    compatibile: entra in una banca dati ODbL con la sua attribuzione). Mostrabile con l'attribuzione ODbL."""
    cand = []
    for f in osm:
        c = [x for x in raggruppa_generatori(leggi_osm(Path(f))) if x["geom"].area >= SOGLIA_M2 / 2]
        cand += c if senza_edifici else togli_tetti(c, Path(f))
    if ispra:
        cand += leggi_ispra_cambi(Path(ispra))
    attrib = [ATTRIBUZIONE_OSM] + ([ATTRIBUZIONE_ISPRA.format(periodo=periodo_ispra or "?")] if ispra else [])
    info = {"id": ID_OSM, "nome": "Impianti fotovoltaici a terra esistenti (OpenStreetMap)",
            "fonte": "OpenStreetMap" + (" + ISPRA" if ispra else ""), "url": URL_GEOFABRIK,
            "licenza": "ODbL 1.0" + (" (con dati ISPRA CC BY 4.0)" if ispra else ""), "attribuzione": " — ".join(attrib),
            "edizione": dt.date.today().isoformat() + (f", ISPRA {periodo_ispra}" if ispra else ""),
            "mostrabile": "true"}
    return _scrivi_impianti(unisci(cand), uscita, info, mappa)


def costruisci_tzsam(tzsam: Path, uscita: Path, edizione: str = "", mappa: Path = MAPPA) -> dict:
    """Archivio `impianti_fv_tzsam.sqlite`: SOLO TZ-SAM (CC BY-NC 4.0), mai unito a OSM in un file (decisione di Paolo
    del 30/11/2026): l'unione senza doppioni si fa al momento della domanda (cumulo.py). Modifiche ai dati, da dichiarare
    come chiedono le condizioni d'uso: ritaglio Italia, erosione di 10 m, comune ISTAT, potenza ristimata dalla superficie
    (la capacità TZ-SAM originale resta in `mwp_tzsam`)."""
    info = {"id": ID_TZSAM, "nome": "Impianti fotovoltaici a terra esistenti (TZ-SAM)", "fonte": "TransitionZero TZ-SAM",
            "url": URL_TZSAM, "licenza": "CC BY-NC 4.0", "attribuzione": ATTRIBUZIONE_TZSAM.format(edizione=edizione or "?"),
            "modifiche": MODIFICHE_TZSAM, "edizione": edizione or "?", "mostrabile": "true",
            "nota": NOTA_TZSAM}
    return _scrivi_impianti(unisci(leggi_tzsam(Path(tzsam))), uscita, info, mappa)


def _conta_fonti(elementi) -> dict:
    c = defaultdict(int)
    for e in elementi:
        c["+".join(e[3]["fonti"])] += 1
    return c


# ------------------------------------------------------------------------------------------------- calibrazione
def calibra(osm: list[Path], tzsam: Path | None = None) -> dict:
    """Rapporti MWp/ha: OSM (potenza dichiarata / superficie del recinto) e TZ-SAM (capacity_mw / superficie)."""
    cand = []
    for f in osm:
        cand += raggruppa_generatori(leggi_osm(Path(f)))
    r_osm = [c["mw"] / (c["geom"].area / 1e4) for c in cand
             if c["tipo"] == "plant" and c["mw"] and c["geom"].area >= SOGLIA_M2 and 0.05 < c["mw"] < 1000]
    out = {"osm": _statistiche(r_osm)}
    per_eta = defaultdict(list)
    for c in cand:
        if c["tipo"] == "plant" and c["mw"] and c["geom"].area >= SOGLIA_M2 and c["anno"]:
            per_eta["fino al 2013" if c["anno"] <= 2013 else "dal 2014"].append(c["mw"] / (c["geom"].area / 1e4))
    out["osm_per_anno"] = {k: _statistiche(v) for k, v in per_eta.items()}
    if tzsam:
        tz = leggi_tzsam(Path(tzsam))
        out["tzsam"] = _statistiche([c["mw"] / (c["geom"].area / 1e4) for c in tz if c["mw"] and c["geom"].area >= SOGLIA_M2])
    return out


def _statistiche(v: list[float]) -> dict:
    v = [x for x in v if 0.05 <= x <= 3.0]       # fuori: errori di unità o recinti sbagliati
    if not v:
        return {"n": 0}
    q = statistics.quantiles(v, n=4) if len(v) > 1 else [v[0]] * 3
    return {"n": len(v), "mediana": round(statistics.median(v), 3), "q1": round(q[0], 3), "q3": round(q[2], 3),
            "media": round(statistics.fmean(v), 3)}


# ------------------------------------------------------------------------------------------------- completezza
URL_DC = "https://dati.terna.it/api/sitecore/dati/downloadcenter/recordsv2"


def potenza_terna_province(anno: int) -> dict:
    """{(regione, provincia) minuscole: MW} della potenza efficiente lorda FV per provincia (Download Center di Terna,
    «CapacityRenewableSources», tetti compresi). Solo per il controllo interno: non si pubblica."""
    import urllib.request
    corpo = json.dumps({"filterDataset": "CapacityRenewableSources", "filterYear": str(anno), "orderByColumn": "Anno",
                        "orderByDir": "desc", "pageIndex": "0", "pageSize": "50000", "db": "dati"}).encode()
    req = urllib.request.Request(URL_DC, data=corpo, headers={"Content-Type": "application/json", **AGENTE})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.load(r)
    col = list(d["Columns"])
    out = {}
    for riga in d["Data"]:
        x = dict(zip(col, riga))
        if x.get("Fonti") == "Fotovoltaico" and x.get("Tipo capacità") == "Lorda":
            out[(_norm(x["Regione"]), _norm(x["Provincia"]))] = float(x["Potenza efficiente (MW)"])
    return out


def _norm(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).strip()


def doppioni(osm_geoms: list, tz_geoms: list) -> list[bool]:
    """Per ogni poligono TZ-SAM (EPSG:3035): True se è già un impianto OSM, cioè se l'intersezione con un impianto OSM è
    ≥ SOVRAPPOSIZIONE dell'area del più piccolo o se gli impianti OSM ne coprono ≥ SOVRAPPOSIZIONE dell'area. L'unione
    dei due archivi si fa così, al momento della domanda; vale l'impianto OSM (area e potenza)."""
    if not osm_geoms or not tz_geoms:
        return [False] * len(tz_geoms)
    albero = STRtree(osm_geoms)
    out = []
    for g in tz_geoms:
        coperta, dop = 0.0, False
        for i in albero.query(g, predicate="intersects"):
            o = osm_geoms[int(i)]
            inter = o.intersection(g).area
            coperta += inter
            if inter >= SOVRAPPOSIZIONE * min(o.area, g.area):
                dop = True
                break
        out.append(dop or (g.area > 0 and coperta >= SOVRAPPOSIZIONE * g.area))
    return out


def epoca_da_tzsam(osm_geoms: list, tz_geoms: list, tz_anni: list) -> list[int | None]:
    """Per ogni impianto OSM (EPSG:3035): l'anno più vecchio dei poligoni TZ-SAM che lo ricoprono (intersezione ≥
    SOVRAPPOSIZIONE dell'area del più piccolo, lo stesso criterio di `doppioni`), None se nessuno. Serve a dare l'epoca
    agli impianti OSM senza `start_date` (quasi tutti) al momento dell'unione: TZ-SAM segna «constructed_before» il
    trimestre in cui l'impianto compare nelle immagini, 2017 per quelli già visibili nelle prime. Senza questo tutti gli
    impianti OSM prendevano la densità «anno ignoto» (0,50), anche dove erano del Conto Energia (0,45): in provincia di
    Brindisi la stima scende del 9 % (ricerca D_brindisi_densita.md, 02/12/2026)."""
    out: list[int | None] = [None] * len(osm_geoms)
    validi = [(g, a) for g, a in zip(tz_geoms, tz_anni) if a]
    if not osm_geoms or not validi:
        return out
    albero = STRtree([g for g, _ in validi])
    for k, o in enumerate(osm_geoms):
        anni = []
        for i in albero.query(o, predicate="intersects"):
            g, a = validi[int(i)]
            if o.intersection(g).area >= SOVRAPPOSIZIONE * min(o.area, g.area):
                anni.append(int(a))
        out[k] = min(anni) if anni else None
    return out


def leggi_archivio(percorso: Path, bbox=None) -> list[tuple]:
    """[(id, geom 4326, nome, attributi)] di un archivio impianti, tutto o nel riquadro lon/lat."""
    con = sqlite3.connect(f"file:{percorso}?mode=ro", uri=True)
    try:
        if bbox is None:
            righe = con.execute("SELECT id, wkb, nome, attributi FROM elementi").fetchall()
        else:
            x0, y0, x1, y1 = bbox
            righe = con.execute(
                "SELECT e.id, e.wkb, e.nome, e.attributi FROM elementi e JOIN elementi_rt r ON e.id = r.id "
                "WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ?", (x0, x1, y0, y1)).fetchall()
    finally:
        con.close()
    geoms = shapely.from_wkb([r[1] for r in righe]) if righe else []
    return [(r[0], g, r[2], json.loads(r[3] or "{}")) for r, g in zip(righe, geoms)]


def confronta_province(dati: Path, anno: int, csv_uscita: Path, mappa: Path = MAPPA) -> list[dict]:
    """MWp stimati a terra per provincia (OSM + solo TZ-SAM, unione al volo) contro la potenza FV di Terna (tetti
    compresi): CSV fuori dal repository, uso interno. Il rapporto atteso è la quota a terra della provincia."""
    import csv
    osm = leggi_archivio(Path(dati) / f"{ID_OSM}.sqlite") if (Path(dati) / f"{ID_OSM}.sqlite").exists() else []
    tz = leggi_archivio(Path(dati) / f"{ID_TZSAM}.sqlite") if (Path(dati) / f"{ID_TZSAM}.sqlite").exists() else []
    osm_m, tz_m = [in_metri(x[1]) for x in osm], [in_metri(x[1]) for x in tz]
    dop = doppioni(osm_m, tz_m)
    epoca = epoca_da_tzsam(osm_m, tz_m, [x[3].get("anno") for x in tz])
    somme: dict = defaultdict(lambda: {"n_osm": 0, "mwp_osm": 0.0, "n_tzsam": 0, "mwp_tzsam_solo": 0.0, "ha": 0.0,
                                       "n_osm_epoca_tzsam": 0})
    for (_, _, _, a), e in zip(osm, epoca):
        s = somme[(a.get("regione"), a.get("prov"))]
        s["n_osm"] += 1
        if a.get("anno") is None and e is not None:     # epoca dal poligono TZ-SAM dello stesso impianto
            s["mwp_osm"] += mwp_stimati(a["area_m2"], e)
            s["n_osm_epoca_tzsam"] += 1
        else:
            s["mwp_osm"] += a["mwp_stimati"]
        s["ha"] += a["area_m2"] / 1e4
    for (_, _, _, a), d in zip(tz, dop):
        if d:
            continue
        s = somme[(a.get("regione"), a.get("prov"))]
        s["n_tzsam"] += 1
        s["mwp_tzsam_solo"] += a["mwp_stimati"]
        s["ha"] += a["area_m2"] / 1e4
    nomi = {}
    italia = json.loads((Path(mappa) / "italia.json").read_text(encoding="utf-8"))
    for r in italia["regioni"]:
        f = Path(mappa) / f"{r['cod']}.json"
        if f.exists():
            for p in json.loads(f.read_text(encoding="utf-8")).get("province", []):
                nomi[p["sigla"]] = p["nome"]
    terna = potenza_terna_province(anno)
    righe = []
    for (reg, sigla), s in sorted(somme.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        nome = nomi.get(sigla, sigla)
        t = terna.get((_norm(reg), _norm(nome)))
        if t is None:     # nomi diversi (Bolzano/Bozen, Forlì-Cesena…, province sarde): stesso inizio
            t = next((v for (rr, pp), v in terna.items() if rr == _norm(reg) and pp[:6] == _norm(nome)[:6]), None)
        tot = s["mwp_osm"] + s["mwp_tzsam_solo"]
        righe.append({"regione": reg, "provincia": nome, "sigla": sigla, **{k: round(v, 1) for k, v in s.items()},
                      "mwp_totale": round(tot, 1), f"terna_{anno}_mw": t, "rapporto": round(tot / t, 3) if t else None})
    csv_uscita = Path(csv_uscita)
    csv_uscita.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_uscita, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(righe[0]) if righe else ["regione"], delimiter=";")
        w.writeheader()
        w.writerows(righe)
    return righe


# ------------------------------------------------------------------------------------------------- scarico
def scarica(cartella: Path, tzsam_zenodo: bool = False) -> dict:
    """Estratto OSM Italia (Geofabrik) e, a richiesta, l'ultima versione di TZ-SAM su Zenodo (analysis_polygons.gpkg).
    Le edizioni trimestrali più recenti di TZ-SAM si ottengono col modulo di TransitionZero (registrazione): metterle a
    mano in `cartella` e passarle a `costruisci --tzsam`."""
    import httpx
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    out = {}
    with httpx.Client(timeout=httpx.Timeout(60, read=600), follow_redirects=True, headers=AGENTE) as c:
        dest = cartella / "italy-latest.osm.pbf"
        for url in (URL_GEOFABRIK, URL_OSM_FR_ITALIA):      # Geofabrik, poi lo specchio di openstreetmap.fr
            try:
                out["osm"] = str(_scarica_file(c, url, dest))
                out["osm_url"] = url
                break
            except Exception as e:     # noqa: BLE001
                log.warning("estratto OSM da %s non scaricato: %s", url, e)
        else:
            raise RuntimeError("estratto OSM Italia non scaricato")
        if tzsam_zenodo:
            rec = c.get(URL_TZSAM).json()
            f = next(f for f in rec["files"] if f["key"].endswith("analysis_polygons.gpkg"))
            out["tzsam"] = str(_scarica_file(c, f["links"]["self"], cartella / f["key"]))
            out["tzsam_licenza"] = (rec["metadata"].get("license") or {}).get("id")
            out["tzsam_edizione"] = f["key"].split("_")[0]
    return out


def _scarica_file(c, url: str, dest: Path) -> Path:
    tmp = dest.with_name(dest.name + ".part")
    with c.stream("GET", url) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for blocco in r.iter_bytes(1 << 20):
                f.write(blocco)
    os.replace(tmp, dest)
    return dest


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m fv_vincoli.impianti_fv", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    dati = Path(os.environ.get("FV_VINCOLI_DATI", "/srv/energia/dati/fv_vincoli"))
    s = sub.add_parser("scarica")
    s.add_argument("--cartella", type=Path, default=Path(os.environ.get("FV_VINCOLI_TMP", "/srv/lavoro/fv_vincoli_tmp")))
    s.add_argument("--tzsam-zenodo", action="store_true")
    c = sub.add_parser("province", help="controllo interno: MWp stimati per provincia contro Terna (CSV fuori dal repo)")
    c.add_argument("--dati", type=Path, default=dati, help="cartella con impianti_fv_osm.sqlite e impianti_fv_tzsam.sqlite")
    c.add_argument("--anno", type=int, default=dt.date.today().year - 1)
    c.add_argument("--csv", type=Path, required=True)
    o = sub.add_parser("costruisci", help="archivio OpenStreetMap (ODbL) [+ ISPRA]")
    o.add_argument("--osm", type=Path, nargs="+", required=True)
    o.add_argument("--ispra-cambi", type=Path)
    o.add_argument("--periodo-ispra", default="")
    o.add_argument("--mappa", type=Path, default=MAPPA)
    o.add_argument("--senza-edifici", action="store_true", help="non rilegge gli edifici OSM (più veloce)")
    o.add_argument("--uscita", type=Path, default=dati / f"{ID_OSM}.sqlite")
    t = sub.add_parser("costruisci-tzsam", help="archivio TZ-SAM (CC BY-NC 4.0), separato")
    t.add_argument("--tzsam", type=Path, required=True)
    t.add_argument("--edizione", default="", help="es. «Q1 2026» o «May 2024»")
    t.add_argument("--mappa", type=Path, default=MAPPA)
    t.add_argument("--uscita", type=Path, default=dati / f"{ID_TZSAM}.sqlite")
    k = sub.add_parser("calibra")
    k.add_argument("--osm", type=Path, nargs="+", required=True)
    k.add_argument("--tzsam", type=Path)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.cmd == "scarica":
        r = scarica(a.cartella, a.tzsam_zenodo)
    elif a.cmd == "province":
        righe = confronta_province(a.dati, a.anno, a.csv)
        r = f"{len(righe)} province in {a.csv}"
    elif a.cmd == "costruisci":
        r = costruisci_osm(a.osm, a.uscita, a.ispra_cambi, a.mappa, a.periodo_ispra, a.senza_edifici)
    elif a.cmd == "costruisci-tzsam":
        r = costruisci_tzsam(a.tzsam, a.uscita, a.edizione, a.mappa)
    else:
        r = calibra(a.osm, a.tzsam)
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
