"""Linea AT/AAT e stazione della rete di trasmissione nazionale (RTN) più vicine (18/12/2026, decisione di Paolo, opzione B).

Per un terreno (o un punto: terreni della CER, cabine primarie) cerca, **qualunque sia la distanza**:
  * la **linea AT/AAT** più vicina nell'archivio `linee_elettriche_at` (OpenStreetMap: `linea_at` 40–150 kV,
    `linea_aat` ≥ 220 kV, `cavo_at`), con tensione, nome (se c'è) e gestore;
  * la **stazione RTN** più vicina nell'archivio `stazioni_elettriche`, tipo `stazione_rtn` (≥ 220 kV o gestore Terna),
    con nome, tensione e gestore.
La distanza è in linea d'aria (EPSG:3035) dal bordo del terreno. Per restare veloce la ricerca va per raggi crescenti
(`RAGGI_KM`: 2, 10, 50, 150 km): al primo raggio con un elemento entro il raggio stesso ci si ferma (un elemento fuori
dal riquadro allargato di r è per forza più lontano di r).

È solo un'informazione: **non** cambia gli effetti degli strati (lo strato `linee_elettriche_at` resta «segnala» entro
100 m, `stazioni_elettriche` «informa» entro 1.000 m). Niente cavidotto stimato. Posizioni da OpenStreetMap (ODbL 1.0):
l'attribuzione accompagna ogni risposta (`attribuzione`), con le due diciture fisse `NOTA_DISTANZA` e `NOTA_CAPACITA`.
Legge gli archivi con sqlite3 + shapely + pyproj (va bene nell'api).
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from shapely import wkb as swkb
from shapely.geometry import Point
from shapely.ops import nearest_points

from .archivio import NOTA_MANCA, bbox_allargato, in_gradi, in_metri

RAGGI_KM = (2.0, 10.0, 50.0, 150.0)
ARCHIVIO_LINEE = "linee_elettriche_at"
ARCHIVIO_STAZIONI = "stazioni_elettriche"
TIPO_RTN = "stazione_rtn"
TIPI_LINEA = ("linea_at", "linea_aat", "cavo_at")
NOMI_TIPO = {"linea_at": "linea AT", "linea_aat": "linea AAT", "cavo_at": "cavo AT"}
NOTA_DISTANZA = "Distanza in linea d'aria; posizioni da OpenStreetMap (ODbL), indicative"
NOTA_CAPACITA = "Capacità di connessione: non ancora pubblicata da Terna"
ATTRIBUZIONE = "© contributori OpenStreetMap (ODbL 1.0), www.openstreetmap.org/copyright"
LICENZA = "ODbL 1.0"
URL_LICENZA = "https://www.openstreetmap.org/copyright"
GESTORE_IGNOTO = "non indicato in OpenStreetMap"


# ---------------------------------------------------------------------------------------------- testi
def tensioni_kv(voltage) -> list[int]:
    """Tensioni in kV dal tag voltage («380000;150000» → [380, 150]), dalla più alta, senza doppioni."""
    out = []
    for x in re.split(r"[;,\s]+", str(voltage or "")):
        if x.strip().isdigit() and int(x) >= 1000:
            k = int(x) // 1000
            if k not in out:
                out.append(k)
    return sorted(out, reverse=True)


def tensione_testo(voltage) -> str:
    kv = tensioni_kv(voltage)
    return "/".join(str(k) for k in kv) + " kV" if kv else ""


def gestore(attr: dict) -> str:
    return str((attr or {}).get("operator") or (attr or {}).get("owner") or "").strip() or GESTORE_IGNOTO


def km_testo(m) -> str:
    """Distanza per i testi (relazione, scheda): «850 m», «1,2 km», «12,3 km», «1.234 km»."""
    if m is None:
        return "–"
    m = float(m)
    if m < 1000:
        return f"{m:.0f} m"
    s = f"{m / 1000:,.1f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".") + " km"


# ---------------------------------------------------------------------------------------------- ricerca
def _apri(percorso: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{percorso}?mode=ro", uri=True)


def _candidati(db: sqlite3.Connection, bbox, tipi: tuple[str, ...]) -> list[tuple]:
    o, s, e, n = bbox
    q = ("SELECT x.wkb, x.nome, x.tipo, x.attributi FROM elementi_rt r JOIN elementi x ON x.id = r.id "
         "WHERE r.minx <= ? AND r.maxx >= ? AND r.miny <= ? AND r.maxy >= ?")
    par: list = [e, o, n, s]
    if tipi:
        q += f" AND x.tipo IN ({','.join('?' * len(tipi))})"
        par += list(tipi)
    return db.execute(q, par).fetchall()


def piu_vicino(db: sqlite3.Connection, geom, tipi: tuple[str, ...] = (), raggi_km=RAGGI_KM) -> dict | None:
    """Elemento più vicino a `geom` (shapely EPSG:4326) tra quelli dei `tipi`, per raggi crescenti:
    {nome, tipo, attributi, distanza_m, lon, lat (punto dell'elemento più vicino al terreno), raggio_km} o None."""
    g_m = in_metri(geom)
    for r in raggi_km:
        r_m = float(r) * 1000
        migliore = None
        for w, nome, tipo, a in _candidati(db, bbox_allargato(geom, r_m), tipi):
            try:
                x = swkb.loads(w)
            except Exception:   # noqa: BLE001 - un elemento rotto non ferma la ricerca
                continue
            if x is None or x.is_empty:
                continue
            x_m = in_metri(x)
            d = float(g_m.distance(x_m))
            if migliore is None or d < migliore[0]:
                migliore = (d, x_m, nome, tipo, a)
        # entro il raggio è sicuro (fuori dal riquadro allargato di r ogni elemento è più lontano di r); 2 % di margine
        # per il riquadro calcolato con la latitudine del centro
        if migliore is not None and migliore[0] <= r_m * 0.98:
            d, x_m, nome, tipo, a = migliore
            p = in_gradi(nearest_points(x_m, g_m)[0])
            return {"nome": nome or "", "tipo": tipo or "", "attributi": json.loads(a) if a else {},
                    "distanza_m": round(d), "lon": round(p.x, 6), "lat": round(p.y, 6), "raggio_km": r}
    return None


def _linea(x: dict) -> dict:
    a = x["attributi"]
    return {"tipo": x["tipo"], "tipo_testo": NOMI_TIPO.get(x["tipo"], x["tipo"]), "nome": x["nome"],
            "tensione": tensione_testo(a.get("voltage")), "tensioni_kv": tensioni_kv(a.get("voltage")),
            "gestore": gestore(a), "distanza_m": x["distanza_m"], "lon": x["lon"], "lat": x["lat"],
            "osm": a.get("osm", "")}


def _stazione(x: dict) -> dict:
    a = x["attributi"]
    return {"nome": x["nome"] or "senza nome in OpenStreetMap", "tensione": tensione_testo(a.get("voltage")),
            "tensioni_kv": tensioni_kv(a.get("voltage")), "gestore": gestore(a), "distanza_m": x["distanza_m"],
            "lon": x["lon"], "lat": x["lat"], "osm": a.get("osm", "")}


def _vuota(nota: str = "") -> dict:
    return {"disponibile": False, "linea": None, "stazione": None, "nota": nota, "nota_distanza": NOTA_DISTANZA,
            "nota_capacita": NOTA_CAPACITA, "attribuzione": ATTRIBUZIONE, "licenza": LICENZA, "url": URL_LICENZA,
            "raggio_max_km": max(RAGGI_KM)}


class Cercatore:
    """Ricerche ripetute (terreni della CER, cabine primarie) con gli archivi aperti una volta: usare con `with`."""

    def __init__(self, dati: Path | str | None):
        self.dati = Path(dati) if dati else None
        self.db_linee = self.db_stazioni = None
        if self.dati:
            for k, nome in (("db_linee", ARCHIVIO_LINEE), ("db_stazioni", ARCHIVIO_STAZIONI)):
                p = self.dati / f"{nome}.sqlite"
                if p.exists():
                    try:
                        setattr(self, k, _apri(p))
                    except sqlite3.Error:
                        setattr(self, k, None)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.chiudi()

    def chiudi(self) -> None:
        for db in (self.db_linee, self.db_stazioni):
            if db is not None:
                db.close()
        self.db_linee = self.db_stazioni = None

    @property
    def disponibile(self) -> bool:
        return self.db_linee is not None or self.db_stazioni is not None

    def vicine(self, geom, raggi_km=RAGGI_KM) -> dict:
        """Risposta completa per un terreno o un punto (shapely EPSG:4326)."""
        if not self.disponibile:
            return _vuota(f"linee AT e stazioni RTN: {NOTA_MANCA}")
        out = _vuota()
        out["disponibile"] = True
        mancano, note = [], []
        try:
            if self.db_linee is not None:
                x = piu_vicino(self.db_linee, geom, TIPI_LINEA, raggi_km)
                out["linea"] = _linea(x) if x else None
                if not x:
                    note.append(f"nessuna linea AT/AAT entro {max(raggi_km):g} km")
            else:
                mancano.append("linee AT")
            if self.db_stazioni is not None:
                x = piu_vicino(self.db_stazioni, geom, (TIPO_RTN,), raggi_km)
                out["stazione"] = _stazione(x) if x else None
                if not x:
                    note.append(f"nessuna stazione RTN entro {max(raggi_km):g} km")
            else:
                mancano.append("stazioni RTN")
        except sqlite3.Error as e:
            return _vuota(f"archivi della rete non leggibili ({e.__class__.__name__})")
        if mancano:
            note.append(f"archivio {' e '.join(mancano)}: {NOTA_MANCA}")
        out["nota"] = "; ".join(note)
        return out

    def stazione_punto(self, lon: float, lat: float, raggi_km=RAGGI_KM) -> dict | None:
        """Solo la stazione RTN più vicina a un punto (cabine primarie), None se non c'è o manca l'archivio."""
        if self.db_stazioni is None:
            return None
        x = piu_vicino(self.db_stazioni, Point(float(lon), float(lat)), (TIPO_RTN,), raggi_km)
        return _stazione(x) if x else None


def vicine(geom, dati: Path | str | None, raggi_km=RAGGI_KM) -> dict:
    """Linea AT/AAT e stazione RTN più vicine a `geom` (terreno o punto, shapely EPSG:4326). Chiavi: disponibile, linea
    ({tipo, tipo_testo, nome, tensione, tensioni_kv, gestore, distanza_m, lon, lat, osm} o None), stazione ({nome,
    tensione, tensioni_kv, gestore, distanza_m, lon, lat, osm} o None), nota, nota_distanza, nota_capacita,
    attribuzione, licenza, url, raggio_max_km."""
    with Cercatore(dati) as c:
        return c.vicine(geom, raggi_km)


def stazioni_rtn_punti(dati: Path | str | None, punti: list[tuple[float, float]]) -> list[dict | None]:
    """Stazione RTN più vicina a ciascun punto (lon, lat), tutte insieme (cabine primarie di tutta Italia: ~2.500 punti):
    le stazioni RTN si leggono e si proiettano una volta, poi un albero STR. None per ogni punto se l'archivio manca."""
    import shapely
    p = Path(dati or "") / f"{ARCHIVIO_STAZIONI}.sqlite"
    if not dati or not p.exists() or not punti:
        return [None] * len(punti)
    db = _apri(p)
    try:
        righe = db.execute("SELECT wkb, nome, tipo, attributi FROM elementi WHERE tipo = ?", (TIPO_RTN,)).fetchall()
    finally:
        db.close()
    el = []
    for w, nome, tipo, a in righe:
        try:
            g = swkb.loads(w)
        except Exception:   # noqa: BLE001
            continue
        if g is not None and not g.is_empty:
            el.append((in_metri(g), nome, tipo, json.loads(a) if a else {}))
    if not el:
        return [None] * len(punti)
    albero = shapely.STRtree([x[0] for x in el])
    out: list[dict | None] = []
    for lon, lat in punti:
        if lon is None or lat is None:
            out.append(None)
            continue
        q = in_metri(Point(float(lon), float(lat)))
        i, d = albero.query_nearest(q, return_distance=True, all_matches=False)
        if not len(i):
            out.append(None)
            continue
        g_m, nome, tipo, a = el[int(i[0])]
        c = in_gradi(nearest_points(g_m, q)[0])
        out.append(_stazione({"nome": nome or "", "tipo": tipo, "attributi": a, "distanza_m": round(float(d[0])),
                              "lon": round(c.x, 6), "lat": round(c.y, 6)}))
    return out


def campi_piatti(r: dict | None) -> dict:
    """Le due informazioni come campi semplici (righe di tabelle, CSV, terreni della CER): numeri in metri."""
    r = r or {}
    li, st = r.get("linea") or {}, r.get("stazione") or {}
    return {"linea_at_m": li.get("distanza_m"), "linea_at_tipo": li.get("tipo_testo") or "",
            "linea_at_tensione": li.get("tensione") or "", "linea_at_nome": li.get("nome") or "",
            "stazione_rtn_m": st.get("distanza_m"), "stazione_rtn_nome": st.get("nome") or "",
            "stazione_rtn_tensione": st.get("tensione") or "", "stazione_rtn_gestore": st.get("gestore") or ""}


def testo_linea(li: dict | None) -> str:
    if not li:
        return "non trovata"
    parti = [li.get("tipo_testo") or "linea AT"]
    if li.get("tensione"):
        parti.append(li["tensione"])
    t = " ".join(parti)
    if li.get("nome"):
        t += f" «{li['nome']}»"
    if li.get("gestore") and li["gestore"] != GESTORE_IGNOTO:
        t += f" ({li['gestore']})"
    return f"{t} a {km_testo(li.get('distanza_m'))}"


def testo_stazione(st: dict | None) -> str:
    if not st:
        return "non trovata"
    det = ", ".join(x for x in (st.get("tensione"), st.get("gestore")) if x)
    return f"{st.get('nome') or 'senza nome'}{f' ({det})' if det else ''} a {km_testo(st.get('distanza_m'))}"
