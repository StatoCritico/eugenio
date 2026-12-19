"""Archivi degli strati `<id>.sqlite` (§ 2 del contratto) e valutazione generica di uno strato sul terreno (§ 4).

    CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)
    CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT)
    CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy)

Geometrie WKB in EPSG:4326 (lon, lat), riparate con `make_valid` e, se grandi, spezzate su una griglia di PASSO_GRIGLIA
gradi, così la ricerca per riquadro resta veloce. Scrittura sicura: file temporaneo nella stessa cartella e `os.replace`.
Aree e distanze in EPSG:3035 (ETRS89-LAEA). Solo sqlite3, shapely e pyproj: lo legge anche l'api.

Uso tipico in un modulo di gruppo:

    from .archivio import scrivi_archivio, valuta_strato
    scrivi_archivio(dest / "natura2000.sqlite", {"id": "natura2000", "fonte": "MASE", …}, ((g, nome, tipo, {…}) for …))
    def valuta(terreno, ctx):
        return [valuta_strato(s, terreno, ctx) for s in registro() if s["modulo"] == "strati_ambiente"]
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sqlite3
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely import wkb as swkb
from shapely.geometry import box

VERSIONE_FORMATO = "1"
PASSO_GRIGLIA = 0.05          # gradi: pezzi dei poligoni grandi
MAX_ELEMENTI_ESITO = 10       # elementi elencati in un esito (§ 4)
NOTA_MANCA = "archivio non ancora preparato sul server"

_A_3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
_DA_3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)


def _trasforma(t: Transformer, g):
    return shapely.transform(g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))


def in_metri(g):
    """Geometria EPSG:4326 → EPSG:3035 (metri)."""
    return _trasforma(_A_3035, g)


def in_gradi(g):
    """Geometria EPSG:3035 → EPSG:4326."""
    return _trasforma(_DA_3035, g)


def area_m2(g) -> float:
    return float(in_metri(g).area) if g is not None and not g.is_empty else 0.0


def ripara(g):
    """make_valid e solo le parti poligonali/lineari/puntuali coerenti (una GeometryCollection mista resta tale)."""
    if g is None or g.is_empty:
        return g
    return g if g.is_valid else shapely.make_valid(g)


def spezza(g, passo: float = PASSO_GRIGLIA) -> list:
    """Pezzi di g sulla griglia di `passo` gradi (solo se g è più grande di una cella); pezzi vuoti scartati."""
    if g is None or g.is_empty:
        return []
    o, s, e, n = g.bounds
    if e - o <= passo and n - s <= passo:
        return [g]
    out = []
    for i in range(math.floor(o / passo), math.ceil(e / passo)):
        for j in range(math.floor(s / passo), math.ceil(n / passo)):
            c = g.intersection(box(i * passo, j * passo, (i + 1) * passo, (j + 1) * passo))
            if not c.is_empty and (c.area > 0 or g.area == 0):
                out.append(c)
    return out


def _json_altro(x):
    """Valori non JSON negli attributi (date, Decimal, numpy…): date in ISO, numeri come numeri, il resto come testo."""
    if hasattr(x, "isoformat"):
        return x.isoformat()
    if hasattr(x, "item"):
        try:
            return x.item()
        except Exception:   # noqa: BLE001
            pass
    try:
        return float(x)
    except (TypeError, ValueError):
        return str(x)


def vero(v) -> bool:
    """Valore «sì» di un campo letto dal registro o dalla tabella info (true, 1, sì…)."""
    return v is True or str(v).strip().lower() in ("true", "1", "si", "sì", "yes")


def archivio_mostrabile(percorso: Path) -> bool:
    """False se la tabella info dell'archivio dice `mostrabile = false` (archivio costruito da un ripiego con licenza
    chiusa, anche se la fonte principale dello strato è aperta); True se non lo dice."""
    i = leggi_info(percorso)
    return vero(i.get("mostrabile", "true"))


def scrivi_archivio(percorso: Path, info: dict, elementi: Iterable, passo: float = PASSO_GRIGLIA) -> int:
    """Scrive l'archivio (sostituisce quello di prima solo alla fine). `elementi`: (geometria shapely EPSG:4326, nome, tipo,
    attributi dict). Restituisce il numero di elementi scritti (pezzi compresi)."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(f".{percorso.name}.tmp{os.getpid()}")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    try:
        db.execute("CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT)")
        db.execute("CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT)")
        db.execute("CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy)")
        n = 0
        for g, nome, tipo, attr in elementi:
            g = ripara(g)
            for pezzo in spezza(g, passo):
                n += 1
                o, s, e, nn = pezzo.bounds
                db.execute("INSERT INTO elementi VALUES (?,?,?,?,?)",
                           (n, swkb.dumps(pezzo), nome, tipo, json.dumps(attr or {}, ensure_ascii=False, default=_json_altro)))
                db.execute("INSERT INTO elementi_rt VALUES (?,?,?,?,?)", (n, o, e, s, nn))
        meta = {"versione_formato": VERSIONE_FORMATO, "data_costruzione": dt.date.today().isoformat(), **(info or {}),
                "n_elementi": n}
        db.executemany("INSERT OR REPLACE INTO info VALUES (?,?)", [(k, str(v)) for k, v in meta.items()])
        db.commit()
    except BaseException:
        db.close()
        tmp.unlink(missing_ok=True)
        raise
    db.close()
    os.replace(tmp, percorso)
    return n


def _connetti(percorso: Path) -> sqlite3.Connection:
    # immutable=1: quando l'host sostituisce l'archivio (os.replace) le letture già aperte finiscono sul file vecchio
    return sqlite3.connect(f"file:{Path(percorso)}?mode=ro&immutable=1", uri=True, check_same_thread=False)


def leggi_info(percorso: Path) -> dict:
    """Tabella info come dizionario ({} se l'archivio manca o non si legge)."""
    p = Path(percorso)
    if not p.exists():
        return {}
    try:
        db = _connetti(p)
        try:
            return dict(db.execute("SELECT chiave, valore FROM info").fetchall())
        finally:
            db.close()
    except sqlite3.Error:
        return {}


def cerca(percorso: Path, bbox_4326, limite: int | None = None) -> list[tuple]:
    """Elementi il cui riquadro tocca bbox (ovest, sud, est, nord): [(geom, nome, tipo, attributi)]."""
    o, s, e, n = bbox_4326
    db = _connetti(percorso)
    try:
        q = ("SELECT x.wkb, x.nome, x.tipo, x.attributi FROM elementi_rt r JOIN elementi x ON x.id = r.id "
             "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?")
        par: list = [e, o, n, s]
        if limite:
            q += " LIMIT ?"
            par.append(int(limite))
        righe = db.execute(q, par).fetchall()
    finally:
        db.close()
    return [(swkb.loads(w), nome, tipo, json.loads(a) if a else {}) for w, nome, tipo, a in righe]


def conta(percorso: Path, bbox_4326) -> int:
    o, s, e, n = bbox_4326
    db = _connetti(percorso)
    try:
        return db.execute("SELECT COUNT(*) FROM elementi_rt WHERE minx <= ? AND maxx >= ? AND miny <= ? AND maxy >= ?",
                          (e, o, n, s)).fetchone()[0]
    finally:
        db.close()


def bbox_allargato(g, metri: float) -> tuple[float, float, float, float]:
    """Riquadro di g allargato di `metri` (in gradi, con la latitudine del centro)."""
    o, s, e, n = g.bounds
    lat = (s + n) / 2
    dy = metri / 110_574.0
    dx = metri / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    return o - dx, s - dy, e + dx, n + dy


# ---------------------------------------------------------------------------------------------- valutazione generica
def esito_vuoto(strato: dict, esito: str, nota: str = "", info: dict | None = None) -> dict:
    info = info or {}
    return {"strato": strato["id"], "nome": strato.get("nome", strato["id"]), "gruppo": strato.get("gruppo"),
            "effetto": strato.get("effetto"), "esito": esito, "area_m2": 0.0, "quota": 0.0, "distanza_m": None,
            "elementi": [], "norma": strato.get("norma", ""), "fonte": strato.get("fonte", ""),
            "licenza": strato.get("licenza", ""), "anno": info.get("anno") or info.get("edizione") or "", "nota": nota}


def fasce_per_tipo(strato: dict) -> dict[str, float]:
    """(18/12/2026) Fasce di rispetto per tipo di elemento dal registro: `fasce_per_tipo = {autostrada = 60, …}`; una
    chiave «<archivio>:<tipo>» vale solo per gli elementi di quell'archivio (stesso tipo in due archivi, es. «svincolo»
    delle autostrade e delle strade di tipo B). Gli elementi di un tipo non elencato hanno la `fascia_m` dello strato."""
    d = strato.get("fasce_per_tipo") or {}
    if not isinstance(d, dict):
        raise ValueError(f"{strato.get('id')}: fasce_per_tipo deve essere una tabella tipo = metri")
    return {str(k): float(v) for k, v in d.items()}


def fascia_elemento(per_tipo: dict[str, float], archivio: str, tipo: str | None, predefinita: float) -> float:
    """Fascia di un elemento: «<archivio>:<tipo>», poi «<tipo>», poi la fascia dello strato."""
    t = tipo or ""
    if f"{archivio}:{t}" in per_tipo:
        return per_tipo[f"{archivio}:{t}"]
    return per_tipo.get(t, predefinita)


def valuta_strato(strato: dict, terreno, ctx: dict, geometria: bool = True, filtro=None) -> dict:
    """Esito (§ 4) di uno strato del registro sul terreno, dall'archivio `<dati>/<id>.sqlite`:
      * «interferenza» se un elemento si sovrappone al terreno; «fascia» se la sola fascia di rispetto (fascia_m) lo tocca;
        «vicino» se è entro vicino_m; altrimenti «nessuna»; «non_disponibile» se l'archivio manca o non si legge;
      * (18/12/2026) `fasce_per_tipo` nel registro: fascia diversa per tipo di elemento (vedi `fasce_per_tipo`), con
        la fascia di ogni elemento negli `elementi`; `archivi`: legge gli archivi di altri strati al posto di `<id>.sqlite`;
        `solo_tipi` / `senza_tipi`: tiene solo (o toglie) gli elementi di questi tipi (es. un livello di tutela in uno
        strato a sé, con un effetto diverso, senza un archivio nuovo);
      * area_m2 e quota: parte del terreno coperta (con la fascia); distanza_m: minima dal terreno (0 se si sovrappone);
      * elementi: al più MAX_ELEMENTI_ESITO, dal più vicino.
    Con `geometria=True` l'esito ha anche `_geom` (parte coperta, shapely EPSG:4326, mai nelle risposte: la usa
    l'analisi per la superficie utilizzabile). `filtro(nome, tipo, attributi) -> bool`, se c'è, tiene solo gli elementi che
    lo soddisfano (es. siti contaminati con il procedimento aperto, D14)."""
    dati = Path(ctx.get("dati") or "")
    # (18/12/2026) `archivi`: lo strato legge gli archivi di altri strati (es. le fasce del Codice della strada dagli
    # archivi IGM delle strade) invece del suo `<id>.sqlite`; basta che ce ne sia uno, i mancanti li dice la nota
    sorgenti = [str(x) for x in (strato.get("archivi") or [strato["id"]])]
    presenti = [x for x in sorgenti if (dati / f"{x}.sqlite").exists()]
    if not presenti:
        return esito_vuoto(strato, "non_disponibile", NOTA_MANCA)
    p = dati / f"{presenti[0]}.sqlite"
    info = leggi_info(p)
    fascia = float(strato.get("fascia_m") or 0)
    per_tipo = fasce_per_tipo(strato)
    vicino = max([float(strato.get("vicino_m") or 0), fascia] + list(per_tipo.values()))
    elementi = []
    try:
        for x in presenti:
            elementi += [(x, *el) for el in cerca(dati / f"{x}.sqlite", bbox_allargato(terreno, vicino + 10))]
    except sqlite3.Error as e:
        return esito_vuoto(strato, "non_disponibile", f"archivio non leggibile ({e.__class__.__name__})", info)
    t_m = in_metri(terreno)
    sup = t_m.area or 1.0
    per_nome: dict[tuple, dict] = {}
    coperti = []
    fasce_usate: dict[float, set] = {}
    dmin = None
    solo, senza = strato.get("solo_tipi"), strato.get("senza_tipi")
    for sorgente, g, nome, tipo, attr in elementi:
        if g is None or g.is_empty or (filtro is not None and not filtro(nome, tipo, attr)):
            continue
        if (solo and (tipo or "") not in solo) or (senza and (tipo or "") in senza):
            continue
        g_m = in_metri(g)
        d = float(t_m.distance(g_m))
        if vicino and d > vicino:
            continue
        if not vicino and d > 0:
            continue
        f_el = fascia_elemento(per_tipo, sorgente, tipo, fascia)
        zona = g_m.buffer(f_el) if f_el > 0 else g_m
        parte = t_m.intersection(zona) if zona.intersects(t_m) else None
        a = float(parte.area) if parte is not None and not parte.is_empty else 0.0
        if parte is not None and not parte.is_empty and a > 0:
            coperti.append(parte)
            if per_tipo and f_el > 0:
                fasce_usate.setdefault(f_el, set()).add(tipo or "")
        k = (nome or "", tipo or "")
        x = per_nome.setdefault(k, {"nome": nome or "", "tipo": tipo or "", "distanza_m": d, "area_m2": 0.0})
        if per_tipo:
            x["fascia_m"] = f_el
        x["distanza_m"] = min(x["distanza_m"], d)
        x["area_m2"] += a
        dmin = d if dmin is None else min(dmin, d)
    out = esito_vuoto(strato, "nessuna", "", info)
    if dmin is None:
        return out
    unione = shapely.union_all(coperti) if coperti else None
    a = float(unione.area) if unione is not None else 0.0
    if dmin <= 0.01:
        out["esito"] = "interferenza"
    elif a > 0:
        out["esito"] = "fascia"
    else:
        out["esito"] = "vicino"
    out["area_m2"] = round(a, 1)
    out["quota"] = round(min(1.0, a / sup), 4)
    out["distanza_m"] = round(dmin, 1)
    out["elementi"] = [{**x, "distanza_m": round(x["distanza_m"], 1), "area_m2": round(x["area_m2"], 1)}
                       for x in sorted(per_nome.values(), key=lambda v: (v["distanza_m"], -v["area_m2"]))][:MAX_ELEMENTI_ESITO]
    if fasce_usate and out["esito"] in ("fascia", "interferenza"):
        out["nota"] = "fascia di rispetto di " + ", ".join(
            f"{int(m)} m ({', '.join(sorted(t for t in tt if t)) or 'elementi'})" for m, tt in sorted(fasce_usate.items(), reverse=True))
    elif fascia and out["esito"] == "fascia":
        out["nota"] = f"fascia di rispetto di {int(fascia)} m"
    mancano = [x for x in sorgenti if x not in presenti]
    if mancano:
        out["nota"] = ((out.get("nota") or "") + f" Archivi non ancora pronti: {', '.join(mancano)}.").strip()
    if geometria and unione is not None and not unione.is_empty:
        out["_geom"] = in_gradi(unione)
    return out


def geojson_elementi(percorso: Path, bbox_4326, massimo: int = 5000, semplifica_gradi: float = 0.0) -> dict:
    """FeatureCollection degli elementi nel riquadro (per la mappa); `troppi: true` e nessun elemento oltre `massimo`."""
    if conta(percorso, bbox_4326) > massimo:
        return {"type": "FeatureCollection", "features": [], "troppi": True}
    feats = []
    for g, nome, tipo, _attr in cerca(percorso, bbox_4326):
        if semplifica_gradi:
            g = g.simplify(semplifica_gradi, preserve_topology=True)
        feats.append({"type": "Feature", "geometry": shapely.geometry.mapping(g), "properties": {"nome": nome, "tipo": tipo}})
    return {"type": "FeatureCollection", "features": feats}
