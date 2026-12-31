"""Altezze per sagoma da fonti nazionali nuove (31/12/2026).

Registro `fonti/altezze_italia.toml` (URL, licenze, prove). Due modi:
- **wfs**: un riquadro alla volta, altezza misurata (gronda) per sagoma: Edificato MASE 2003;
- **microsoft**: file per quadkey di zoom 9, altezza **stimata** da un modello, bassa di circa un quarto: si moltiplica per
  `fattore` e resta sempre «stima».

`altezze(sagome, corpi, f)` dà a ogni sagoma l'altezza media dei corpi pesata sull'area, se la coprono per almeno metà.
Le fonti «in_attesa» si leggono solo con `forza=True` (prove a mano). **MASE 2003 è attiva** (Paolo, 31/12/2026): il comando
`dbsn-mase` scrive la colonna `h_mase` nelle sagome DBSN dei 103 capoluoghi e `con_mase`, chiamata da
`dbsn.proprieta_altezza`, la usa **solo** dove mancano altezza regionale e LiDAR (anche dopo: se il LiDAR arriva, vince lui).
Non si usa dove il LiDAR ha visto la sagoma senza trovarci un edificio: il rilievo è posteriore al 2003. Microsoft resta spenta.

Catena: DB regionale → LiDAR → **MASE 2003** (solo
capoluoghi senza le prime due) → OSM height / piani → vicini misurati → (Microsoft × fattore, spenta) → GHSL → 9 m. Microsoft starebbe
dopo i vicini perché fuori dall'Emilia-Romagna sbaglia di più (31/12/2026: MAE 4,1–5,6 m contro 3,4–5,0); contro GHSL non è provato.

  python -m edifici3d.altezze_italia --fonte mase_edificato_2003 --riquadro 14.655 41.555 14.665 41.562 --forza
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import tomllib
from pathlib import Path

REGISTRO = Path(__file__).resolve().parents[1] / "fonti" / "altezze_italia.toml"
MODI, STATI = ("wfs", "microsoft"), ("attiva", "in_attesa")
CAMPI = ("id", "stato", "modo", "qualita", "nome", "riquadro", "licenza", "attribuzione", "scheda", "url", "crs")
USER_AGENT = "EuGEnio (https://eugenio.statocritico.it)"
H_MIN, H_MAX = 2.0, 150.0
COPERTURA = 0.5                      # quota della sagoma coperta dai corpi, come altezze_regionali.SOGLIA_COPERTURA
LATO_MAX = 0.05                      # gradi per richiesta WFS: pezzi piccoli, servizi pubblici
MAX_MB = 80


def carica(file: Path | None = None) -> dict[str, dict]:
    voci = {}
    for v in tomllib.loads(Path(file or REGISTRO).read_text(encoding="utf-8")).get("fonte", []):
        manca = [c for c in CAMPI if c not in v]
        if manca:
            raise ValueError(f"fonte {v.get('id')} senza {', '.join(manca)}")
        if v["stato"] not in STATI or v["modo"] not in MODI:
            raise ValueError(f"fonte {v['id']}: stato o modo non previsto")
        if v["id"] in voci:
            raise ValueError(f"id ripetuto {v['id']}")
        voci[v["id"]] = v
    return voci


def _accesa(f: dict, forza: bool) -> None:
    if f["stato"] != "attiva" and not forza:
        raise RuntimeError(f"fonte {f['id']} in attesa: non si usa finché non è attiva")


def _numero(v) -> float | None:
    try:
        x = float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _scarica(url: str, dest: Path, client=None) -> Path:
    import httpx
    c = client or httpx.Client(timeout=180, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    try:
        with c.stream("GET", url) as r:
            r.raise_for_status()
            peso = 0
            with open(dest, "wb") as h:
                for b in r.iter_bytes(1 << 20):
                    peso += len(b)
                    if peso > MAX_MB * 1e6:
                        raise RuntimeError("file troppo grande")
                    h.write(b)
    finally:
        if client is None:
            c.close()
    return dest


# ------------------------------------------------------------------------------------------------------------ WFS
def url_wfs(f: dict, riquadro) -> str:
    """URL GetFeature per un riquadro WGS84 (lon0, lat0, lon1, lat1), nel sistema della fonte."""
    x0, y0, x1, y1 = riquadro
    if x1 - x0 > LATO_MAX + 1e-9 or y1 - y0 > LATO_MAX + 1e-9:
        raise ValueError(f"riquadro oltre {LATO_MAX}°: va diviso in pezzi")
    if f["crs"] != "EPSG:4326":
        from pyproj import Transformer
        x0, y0, x1, y1 = Transformer.from_crs("EPSG:4326", f["crs"], always_xy=True).transform_bounds(x0, y0, x1, y1)
    return f["url"].format(x0=round(x0, 6), y0=round(y0, 6), x1=round(x1, 6), y1=round(y1, 6))


def leggi_wfs(file: Path, f: dict) -> list[dict]:
    """GML della fonte → [{geom (WGS84, lon lat), h, extra}]; scarta le righe senza altezza fra H_MIN e H_MAX."""
    import numpy as np
    import shapely
    from pyogrio.raw import read
    testa = Path(file).read_bytes()[:3000]
    if b"FeatureCollection" not in testa:
        raise RuntimeError(f"{f['id']}: il WFS non ha risposto con una FeatureCollection")
    meta, _, geo, colonne = read(file)
    campi = {str(n): c for n, c in zip(meta["fields"], colonne)}
    if f["campo_altezza"] not in campi:
        if geo is None or not len(geo):
            return []
        raise RuntimeError(f"{f['id']}: manca il campo {f['campo_altezza']}")
    g = shapely.from_wkb(geo)
    if f.get("assi_invertiti") and _lat_prima(g, f["riquadro"]):
        g = shapely.transform(g, lambda a: a[:, ::-1])
    if f["crs"] != "EPSG:4326":
        from pyproj import Transformer
        t = Transformer.from_crs(f["crs"], "EPSG:4326", always_xy=True)
        g = shapely.transform(g, lambda a: np.column_stack(t.transform(a[:, 0], a[:, 1])))
    out = []
    for i, x in enumerate(g):
        h = _numero(campi[f["campo_altezza"]][i])
        if x is None or x.is_empty or h is None or not H_MIN <= h <= H_MAX:
            continue
        out.append({"geom": x, "h": h, "extra": {c: campi[c][i] for c in f.get("campi_extra", []) if c in campi}})
    return out


def _lat_prima(g, riquadro) -> bool:
    """GDAL a volte gira gli assi da sé: in Italia la longitudine è sotto 19 e la latitudine sopra 35."""
    p = next((x for x in g if x is not None and not x.is_empty), None)
    return p is not None and p.bounds[0] > riquadro[2]


# ------------------------------------------------------------------------------------------------------ Microsoft
def quadkey(lon: float, lat: float, zoom: int) -> str:
    n = 2 ** zoom
    x = min(n - 1, max(0, int((lon + 180) / 360 * n)))
    s = math.sin(math.radians(lat))
    y = min(n - 1, max(0, int((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n)))
    return "".join(str((x >> i & 1) + 2 * (y >> i & 1)) for i in range(zoom - 1, -1, -1))


def quadkey_riquadro(riquadro, zoom: int) -> list[str]:
    x0, y0, x1, y1 = riquadro
    k = 2 + math.ceil(max(x1 - x0, y1 - y0) / (180 / 2 ** zoom))      # passo sotto il lato della tessera (latitudini italiane)
    return sorted({quadkey(x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * j / k, zoom) for i in range(k + 1) for j in range(k + 1)})


def tessere_microsoft(indice: Path, f: dict, riquadro) -> list[str]:
    """URL dei file del paese che toccano il riquadro (indice `dataset-links.csv`)."""
    chiavi = set(quadkey_riquadro(riquadro, f["zoom"]))
    with open(indice, encoding="utf-8", newline="") as h:
        return [r["Url"] for r in csv.DictReader(h) if r["Location"] == f["paese"] and r["QuadKey"] in chiavi]


def leggi_microsoft(file: Path, riquadro=None) -> list[dict]:
    """GeoJSON per riga (gz) → [{geom, h}] con l'altezza **originale**; senza altezza (`null`, prima −1) la riga si scarta."""
    from shapely.geometry import box, shape
    b = box(*riquadro) if riquadro else None
    out = []
    with gzip.open(file, "rt", encoding="utf-8") as h:
        for riga in h:
            if not riga.strip():
                continue
            d = json.loads(riga)
            v = _numero((d.get("properties") or {}).get("height"))
            if v is None or v <= 0:
                continue
            g = shape(d["geometry"])
            if b is None or g.intersects(b):
                out.append({"geom": g, "h": v, "extra": {}})
    return out


# ------------------------------------------------------------------------------------------------- sagome e altezze
def altezze(sagome: list, corpi: list[dict], f: dict) -> dict[int, dict]:
    """{indice della sagoma: proprietà dell'altezza}. Sagome WGS84. Media dei corpi pesata sull'area sovrapposta, se coprono
    almeno `COPERTURA` della sagoma; per le stime si applica `fattore`. Fuori 2–150 m nessun valore."""
    import shapely
    from pyproj import Transformer
    if not sagome or not corpi:
        return {}
    t = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    import numpy as np
    metri = lambda g: shapely.make_valid(shapely.transform(g, lambda a: np.column_stack(t.transform(a[:, 0], a[:, 1]))))  # noqa: E731
    s, c = metri(np.array(sagome, dtype=object)), metri(np.array([x["geom"] for x in corpi], dtype=object))
    i, j = shapely.STRtree(c).query(s, predicate="intersects")
    aree = shapely.area(shapely.intersection(s[i], c[j]))
    k = float(f.get("fattore", 1.0))
    out = {}
    for n in np.unique(i):
        sel = (i == n) & (aree > 0.01)
        a = aree[sel]
        area = s[n].area
        if not area or min(a.sum(), area) / area < COPERTURA:
            continue
        h = k * float(sum(corpi[q]["h"] * w for q, w in zip(j[sel], a)) / a.sum())
        if H_MIN <= h <= H_MAX:
            out[int(n)] = proprieta(h, f, int(sel.sum()))
    return out


def proprieta(h: float, f: dict, corpi: int = 1) -> dict:
    stima = f["qualita"] == "stima"
    h = round(h * 2) / 2 if stima else round(h, 1)
    anno = f.get("anno")
    testo = f"{h:g}".replace(".", ",")
    nota = (f"stima da un modello, corretta × {f.get('fattore', 1):g}: non una misura" if stima
            else f"gronda{f', {anno}' if anno else ''}")
    return {"gronda": h, "altezza": h, "origine_altezza": f["id"],
            "qualita": "stima" if stima else f"misurata{f' ({anno})' if anno else ''}", "anno_altezza": anno,
            "fonte_altezza": f"{f['nome']}: {testo} m ({nota})", "licenza_altezza": f["licenza"],
            "attribuzione_altezza": f["attribuzione"], "corpi": corpi}


def corpi_riquadro(f: dict, riquadro, cartella: Path, client=None, forza: bool = False) -> list[dict]:
    """Scarica nella cartella temporanea e legge i corpi della fonte nel riquadro WGS84."""
    _accesa(f, forza)
    cartella = Path(cartella)
    if f["modo"] == "wfs":
        return leggi_wfs(_scarica(url_wfs(f, riquadro), cartella / f"{f['id']}.gml", client), f)
    indice = _scarica(f["url"], cartella / "dataset-links.csv", client)
    out = []
    for n, u in enumerate(tessere_microsoft(indice, f, riquadro)):
        p = _scarica(u, cartella / f"ms_{n}.csv.gz", client)
        out += leggi_microsoft(p, riquadro)
        p.unlink(missing_ok=True)
    return out


# ------------------------------------------------------------------- MASE 2003 nelle sagome DBSN (31/12/2026)
MASE = "mase_edificato_2003"
ORIGINE_MASE = "mase_2003"
LATO_RICHIESTA = 0.025               # gradi: Milano centro, 10.213 edifici, 16 MB, 53 s
MAX_PEZZI = 80
AREA_MINIMA_LIDAR = 10.0             # m² di pixel validi, come dbsn.PIXEL_MIN a 1 m
_voce_mase: dict | None = None


def voce_mase() -> dict | None:
    """Voce del registro, letta una volta; None se spenta o se il registro manca (allora la colonna si ignora)."""
    global _voce_mase
    if _voce_mase is None:
        try:
            _voce_mase = carica()[MASE]
        except (OSError, KeyError, ValueError):
            return None
    return _voce_mase if _voce_mase["stato"] == "attiva" else None


def con_mase(e: dict, p: dict) -> dict:
    """`p` (proprietà di `dbsn.proprieta_altezza`) + altezza del 2003, solo se non c'è già un'altezza misurata."""
    f = voce_mase()
    h = _numero(e.get("h_mase"))
    if f is None or h is None or not H_MIN <= h <= H_MAX or "origine_altezza" in p:
        return p
    if e.get("pixel_lidar") and _area_pixel(e) >= AREA_MINIMA_LIDAR and e.get("h_lidar") is None:
        return p                                   # il LiDAR, più recente, ha visto la sagoma e non c'era un edificio
    testo = f"{h:g}".replace(".", ",")
    anno = f["anno"]
    return {**p, "gronda": h, "altezza": h, "piani": max(1, round(h / 3)), "origine_altezza": ORIGINE_MASE, "anno_altezza": anno,
            "qualita": f"misurata nel {anno} o prima (edificato dei capoluoghi del Ministero)",
            "fonte_altezza": f"Edificato dei capoluoghi del MASE, dato del {anno}: gronda {testo} m. "
                             f"Attenzione: l'edificio può essere cambiato dopo il {anno}",
            "licenza_altezza": f["licenza"], "attribuzione_altezza": f["attribuzione"]}


def _area_pixel(e: dict) -> float:
    try:
        from .lidar_momento import fonte
        r = float(fonte(e.get("fonte_lidar") or "pst").get("risoluzione") or 1.0)
    except Exception:   # noqa: BLE001 - registro o fonte assente: come il PST, 1 m
        r = 1.0
    return float(e["pixel_lidar"]) * r * r


def corpi_pezzo(f: dict, riquadro, cartella: Path, client=None, pausa: float = 1.0) -> list[dict]:
    """Corpi MASE di un pezzo di 0,05°, in quadrati di LATO_RICHIESTA, senza doppioni sui bordi (`id_edifici`)."""
    import time
    x0, y0, x1, y1 = riquadro
    n, visti, out = max(1, round((x1 - x0) / LATO_RICHIESTA)), set(), []
    for i in range(n):
        for j in range(n):
            q = (x0 + i * (x1 - x0) / n, y0 + j * (y1 - y0) / n, x0 + (i + 1) * (x1 - x0) / n, y0 + (j + 1) * (y1 - y0) / n)
            for c in corpi_riquadro(f, q, cartella, client):
                k = c["extra"].get("id_edifici") or c["geom"].wkb
                if k not in visti:
                    visti.add(k)
                    out.append(c)
            time.sleep(pausa)
    return out


def elabora_capoluogo(file: Path, sigla: str, lavoro: Path, client=None, pausa: float = 1.0, max_pezzi: int = MAX_PEZZI) -> dict:
    """Colonna `h_mase` nel GeoPackage DBSN della provincia: pezzi di 0,05° dal centro del capoluogo in fuori, finché ci sono
    edifici del MASE. Stesso abbinamento e stesse regole di plausibilità delle altezze regionali. Se un pezzo non risponde
    si segna l'errore e le sue sagome restano com'erano."""
    import shutil
    import sqlite3
    import tempfile
    from . import altezze_regionali as AR
    from . import dbsn as DB
    f = carica()[MASE]
    _accesa(f, False)
    centro = next(((x, y) for s, x, y in f["capoluoghi"] if s == sigla), None)
    if centro is None:
        raise ValueError(f"{sigla}: nessun capoluogo nell'edificato del MASE")
    con = sqlite3.connect(file, timeout=60)
    try:
        if "h_mase" not in DB._colonne(con, "edifici"):
            con.execute("ALTER TABLE edifici ADD COLUMN h_mase REAL")
            con.commit()
    finally:
        con.close()
    tutti = AR.pezzi(file)
    inizio = (math.floor(centro[0] / AR.PEZZO + 1e-9), math.floor(centro[1] / AR.PEZZO + 1e-9))
    coda, visti = [inizio], {inizio}
    tot = {"sigla": sigla, "pezzi": 0, "corpi": 0, "sagome": 0, "con_altezza": 0, "scartate": 0, "errori": []}
    tmp = Path(tempfile.mkdtemp(prefix=f"mase_{sigla}_", dir=lavoro))
    try:
        while coda and tot["pezzi"] < max_pezzi:
            i, j = coda.pop(0)
            pz = f"{i}_{j}"
            try:
                corpi = corpi_pezzo(f, AR.riquadro_pezzo(pz), tmp, client, pausa)
            except Exception as x:   # noqa: BLE001 - servizio giù su un pezzo: si va avanti
                tot["errori"].append({"pezzo": pz, "errore": f"{type(x).__name__}: {x}"[:200]})
                continue
            tot["pezzi"] += 1
            if not corpi:
                continue
            tot["corpi"] += len(corpi)
            coda += [v for v in ((i + a, j + b) for a in (-1, 0, 1) for b in (-1, 0, 1)) if v not in visti]
            visti.update(coda)
            eds = DB.sagome(file, tutti.get(pz, []))
            if not eds:
                continue
            sm = AR._metrici(eds)
            g = AR._metrici([{"geom": c["geom"]} for c in corpi])
            esiti = AR.abbina(sm, [{"geom": x, "h": c["h"], "base": None, "suolo": True} for x, c in zip(g, corpi) if x is not None])
            scarti = AR.scarta(sm, esiti)
            righe = [(esiti[k]["gronda"] if k in esiti and k not in scarti else None, e["fid"]) for k, e in enumerate(eds)]
            con = sqlite3.connect(file, timeout=60)
            try:
                con.executemany("UPDATE edifici SET h_mase = ? WHERE fid = ?", righe)
                con.commit()
            finally:
                con.close()
            tot["sagome"] += len(eds)
            tot["con_altezza"] += sum(h is not None for h, _ in righe)
            tot["scartate"] += sum(1 for k in esiti if k in scarti)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if coda:
        tot["errori"].append({"pezzo": None, "errore": f"fermato a {max_pezzi} pezzi, ne restano {len(coda)}"})
    con = sqlite3.connect(file, timeout=60)
    try:
        con.execute("INSERT OR REPLACE INTO info VALUES ('altezze_mase_2003', ?)", (json.dumps(
            {k: f[k] for k in ("nome", "anno", "licenza", "attribuzione", "scheda")} | {k: tot[k] for k in ("pezzi", "corpi", "con_altezza")},
            ensure_ascii=False),))
        con.commit()
    finally:
        con.close()
    return tot


def main(argv=None) -> int:
    import statistics
    import tempfile
    a = argparse.ArgumentParser(description="prova di lettura di una fonte di altezze su un riquadro")
    a.add_argument("--fonte", required=True)
    a.add_argument("--riquadro", nargs=4, type=float, required=True, metavar=("LON0", "LAT0", "LON1", "LAT1"))
    a.add_argument("--forza", action="store_true", help="legge anche una fonte in attesa (solo prova, non scrive niente)")
    o = a.parse_args(argv)
    f = carica()[o.fonte]
    with tempfile.TemporaryDirectory() as t:
        c = corpi_riquadro(f, o.riquadro, Path(t), forza=o.forza)
    h = [x["h"] for x in c]
    print(json.dumps({"fonte": f["id"], "stato": f["stato"], "corpi": len(c), "mediana": round(statistics.median(h), 1) if h else None,
                      "massimo": round(max(h), 1) if h else None, "licenza": f["licenza"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
