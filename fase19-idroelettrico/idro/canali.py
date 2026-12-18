"""Canali irrigui e di bonifica con salti e chiuse (tipo C dello scouting; agente E, 18/12/2026).

Fonte: OpenStreetMap (ODbL 1.0) da Overpass: `waterway=canal` (lista in `[canali] waterway` di `regole.toml`) e, sui
canali o entro 20 m, `waterway=weir|dam|lock_gate|sluice_gate|waterfall` e `lock=yes`. Archivio a parte
`canali_osm.sqlite` (formato della fase 18, come `impianti_osm.sqlite`): linee dei canali (tipo «canale») e punti dei
salti (tipo «traversa», «diga», «chiusa», «paratoia», «salto»; le vie diventano il loro punto centrale), con il nome del
canale più vicino (`canale`), l'altezza se OSM la dà (`height`, `ele` no) e l'id OSM.

I canali non sono nella rete di drenaggio e non hanno portate EFAS: per il tipo C il motore dà posizione, canale, salto
(se c'è il tag `height`) e il regime (PAS fino a 250 kW, D.Lgs. 190/2024 all. B lett. i-quater per gli impianti
dell'art. 166 del D.Lgs. 152/2006 e lett. i-ter su canali esistenti senza aumento di portata); portata ed energia
restano «non disponibili» finché il gestore del canale (Consorzio di bonifica) non dà i dati.

    python -m idro canali-osm --uscita /srv/lavoro/idro_tmp/fonti/canali_osm.json [--riquadro O,S,E,N]
    python -m idro canali --osm /srv/lavoro/idro_tmp/fonti/canali_osm.json [--dest …]
"""
from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely.geometry import LineString, Point

from . import DATI, sezione
from .archivi import allarga, cerca, in_metri, scrivi

log = logging.getLogger(__name__)

ID = "canali_osm"
OVERPASS = ("https://ovp.dresel.systems/api/interpreter", "https://overpass-api.de/api/interpreter")
UA = "EuGEnio-fase19/1.0 (+https://eugenio.statocritico.it)"
SALTI = {"weir": "traversa", "dam": "diga", "lock_gate": "chiusa", "sluice_gate": "paratoia", "waterfall": "salto"}
ATTRIBUZIONE = "© contributori OpenStreetMap (ODbL 1.0)"
ER_BBOX = (9.19, 43.73, 12.76, 45.14)


def parametri(**sovrascritti) -> dict:
    p = {"waterway": ["canal"], "raggio_canale_m": 30.0, "tasselli_gradi": 0.5}
    p.update(sezione("canali"))
    p.update({k: v for k, v in sovrascritti.items() if v is not None})
    return p


def query(bbox, par: dict | None = None, timeout: int = 600) -> str:
    """Query Overpass (sud, ovest, nord, est come vuole Overpass) per canali e salti nel riquadro (O, S, E, N)."""
    par = par or parametri()
    o, s, e, n = bbox
    ww = "|".join(par["waterway"])
    return (f'[out:json][timeout:{timeout}];way["waterway"~"^({ww})$"]({s},{o},{n},{e})->.c;'
            '(.c;node(w.c)["waterway"~"^(weir|dam|lock_gate|sluice_gate|waterfall)$"];node(w.c)["lock"="yes"];'
            'way(around.c:20)["waterway"~"^(weir|dam)$"];node(around.c:20)["waterway"~"^(weir|dam)$"];);'
            'out tags geom qt;')


def scarica(dest: Path, bbox=ER_BBOX, par: dict | None = None) -> dict:
    """Scarica a tasselli (`tasselli_gradi`) e salva una sola risposta Overpass unita in `dest` (JSON)."""
    par = par or parametri()
    passo = float(par["tasselli_gradi"])
    o, s, e, n = bbox
    visti, elementi = set(), []
    y = s
    while y < n:
        x = o
        while x < e:
            q = query((x, y, min(x + passo, e), min(y + passo, n)), par)
            for k, url in enumerate(OVERPASS):
                try:
                    req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                                 headers={"User-Agent": UA})
                    with urllib.request.urlopen(req, timeout=900) as r:
                        d = json.loads(r.read())
                    break
                except Exception as ex:   # noqa: BLE001 - si prova il servizio successivo
                    log.warning("Overpass %s: %s", url, ex)
                    if k == len(OVERPASS) - 1:
                        raise
                    time.sleep(10)
            for el in d.get("elements", []):
                if (el["type"], el["id"]) not in visti:
                    visti.add((el["type"], el["id"]))
                    elementi.append(el)
            x += passo
        y += passo
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    Path(dest).write_text(json.dumps({"elements": elementi}), encoding="utf-8")
    return {"uscita": str(dest), "elementi": len(elementi)}


def _geom(el):
    if el["type"] == "node":
        return Point(el["lon"], el["lat"])
    pts = [(p["lon"], p["lat"]) for p in el.get("geometry") or []]
    if len(pts) < 2:
        return Point(pts[0]) if pts else None
    return LineString(pts)


def _altezza(tags: dict) -> float | None:
    try:
        v = float(str(tags.get("height", "")).replace(",", ".").replace("m", "").strip())
    except ValueError:
        return None
    return v if v > 0 else None


def leggi_osm(risposta: dict | Path, par: dict | None = None) -> list[tuple]:
    """Elementi per l'archivio: (geometria, nome, tipo, attributi)."""
    par = par or parametri()
    d = json.loads(Path(risposta).read_text(encoding="utf-8")) if not isinstance(risposta, dict) else risposta
    canali, salti = [], []
    for el in d.get("elements", []):
        t = el.get("tags") or {}
        g = _geom(el)
        if g is None:
            continue
        ww = t.get("waterway")
        if ww in par["waterway"] and el["type"] == "way":
            canali.append((g, t.get("name", ""), "canale", {"osm": f"{el['type'][0]}{el['id']}", "waterway": ww,
                                                           "operatore": t.get("operator", "")}))
        elif ww in SALTI or t.get("lock") == "yes":
            tipo = SALTI.get(ww, "chiusa")
            salti.append((g.centroid if g.geom_type != "Point" else g, t.get("name", ""), tipo,
                          {"osm": f"{el['type'][0]}{el['id']}", "waterway": ww or "", "altezza_m": _altezza(t)}))
    # nome del canale più vicino per ogni salto
    cm = [(in_metri(g), nome) for g, nome, _t, _a in canali]
    r = float(par["raggio_canale_m"])
    for g, _nome, _tipo, a in salti:
        p = in_metri(g)
        vicini = sorted(((c.distance(p), nome) for c, nome in cm), key=lambda x: x[0])
        vicini = [v for v in vicini if v[0] <= r]
        a["canale"] = next((nome for _d, nome in vicini if nome), "canale senza nome") if vicini else ""
    return canali + [s for s in salti if s[3]["canale"]]


def costruisci(osm: Path, dest: Path | None = None) -> dict:
    el = leggi_osm(Path(osm))
    dest = Path(dest or DATI) / f"{ID}.sqlite"
    n = scrivi(dest, {"id": ID, "nome": "Canali e salti (OpenStreetMap)", "fonte": "OpenStreetMap",
                      "url": "https://www.openstreetmap.org/copyright", "licenza": "ODbL 1.0",
                      "attribuzione": ATTRIBUZIONE, "mostrabile": "true"}, el)
    return {"archivio": str(dest), "elementi": n, "salti": sum(1 for x in el if x[2] != "canale")}


def _archivio(archivio: Path | None) -> Path:
    a = Path(archivio or DATI)
    return a if a.suffix == ".sqlite" else a / f"{ID}.sqlite"


def salti_nel(archivio: Path | None, area) -> list[dict]:
    """Salti sui canali dentro l'area (shapely 4326): [{osm, nome, tipo, canale, altezza_m, lon, lat}]."""
    out = []
    for x in cerca(_archivio(archivio), area.bounds):
        if x["tipo"] == "canale" or not area.covers(x["geom"]):
            continue
        out.append({"osm": x.get("osm"), "nome": x["nome"], "tipo": x["tipo"], "canale": x.get("canale", ""),
                    "altezza_m": x.get("altezza_m"), "lon": x["geom"].x, "lat": x["geom"].y})
    return out


def disponibile(archivio: Path | None) -> bool:
    return _archivio(archivio).exists()


def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("canali-osm", help="scarica da Overpass canali e salti (tipo C)")
    p.add_argument("--uscita", required=True)
    p.add_argument("--riquadro", default=",".join(map(str, ER_BBOX)), help="O,S,E,N (predefinito l'Emilia-Romagna)")
    p.set_defaults(funzione=lambda a: scarica(Path(a.uscita), tuple(float(v) for v in a.riquadro.split(","))))
    p = sub.add_parser("canali", help="canali_osm.sqlite dalla risposta di canali-osm")
    p.add_argument("--osm", required=True)
    p.add_argument("--dest", default=None)
    p.set_defaults(funzione=lambda a: costruisci(Path(a.osm), a.dest))


__all__ = ["query", "scarica", "leggi_osm", "costruisci", "salti_nel", "allarga"]
