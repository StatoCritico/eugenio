"""EUBUCCO v0.2 → altezze del DBTR dell'Emilia-Romagna per tutta la regione, senza estrazioni comune per comune (31/12/2026).

Il file pubblico `nuts_id=ITH5/ITH5.parquet` (345 MB, accesso anonimo, **ODbL 1.0**) contiene 1.856.353 unità volumetriche
del DBTR (`height_source = gov-italy-emilia-romagna`): il progetto EUBUCCO le ha prese dal Geoportale nel settembre 2021
(tabella `input-datasets-metadata.xlsx`: strato `V_UVL_GPG`, `ID_E`, `H_UVL`). Una riga è un **corpo** (UVL), con lo stesso
`ID_E` dell'estrazione regionale; mancano B_UVL, H_GRONDA, H_COLMO, EDI_ID_E, foglio e destinazione d'uso. Nell'edizione
2021 H_UVL è sempre un'altezza (le quote assolute viste a Rimini sono aggiornamenti del 2025-26), quindi le regole di
`uvl.altezze` sulle quote non servono (e senza B_UVL non si potrebbero applicare).

**Altezze gonfiate** (31/12/2026): le H_UVL dichiarate «da DTM DSM 2008» in alcune zone sono altezze con uno scarto costante
di 5–9 m (Calderara: garage di 9–10 m; +6,0 m sul 90° percentile del LiDAR PST, 1 m di scarto medio una volta tolto). `plausibilita.py`
non le vede: guarda la snellezza di un corpo, non una zona intera. `segna_dubbi` scrive il motivo nella colonna `dubbio` e `volumi`
salta quei corpi: la sagoma resta senza altezza regionale e passa al LiDAR, a OSM, ai vicini (D2). Niente correzione:
lo scarto cambia da una zona all'altra. Comuni e soglie in `fonti/eubucco.toml`, tabella `controllo` della regione.

Le regioni, le fonti ammesse, gli anni e lo stato stanno in `fonti/eubucco.toml` (solo l'Emilia-Romagna è attiva): `fonte`
legge la voce e rifiuta le fonti non governative, quelle escluse per licenza (Abruzzo, CC BY-NC) e quelle in attesa.

`scarica` prende il file con ripresa, `converti` ne tira fuori solo i corpi regionali in un SQLite con indice spaziale (EPSG:32632),
`volumi` legge un riquadro. Serve a `altezze_regionali.elabora_provincia` (regione `emilia_romagna`): le altezze diventano
colonne delle sagome DBSN, tutte e due ODbL. Le righe `estimated`, `msft` e `osm` **non si usano**: sono stime o altre fonti.
`pyarrow` serve solo a `converti` (nei requisiti della fase 10).
"""
from __future__ import annotations

import logging
import sqlite3
import tomllib
from collections import Counter
from pathlib import Path

log = logging.getLogger(__name__)

REGISTRO = Path(__file__).resolve().parent.parent / "fonti" / "eubucco.toml"
CRS_ORIGINE, CRS_USCITA = "EPSG:3035", "EPSG:32632"


def fonte(regione: str, file: Path | None = None, anche_in_attesa: bool = False) -> dict:
    """Voce di una regione del registro, con url e licenza già composti; ValueError se non si può usare."""
    d = tomllib.loads(Path(file or REGISTRO).read_text(encoding="utf-8"))
    f = d.get("regione", {}).get(regione)
    if f is None:
        raise ValueError(f"EUBUCCO: regione non prevista: {regione} ({', '.join(d.get('regione', {}))})")
    hs = f["height_source"]
    if not hs.startswith("gov-") or hs in d.get("escluse", []):
        raise ValueError(f"EUBUCCO: fonte non ammessa: {hs}")
    if f["stato"] != "attiva" and not anche_in_attesa:
        raise ValueError(f"EUBUCCO {regione}: in attesa ({f.get('motivo', 'senza motivo')})")
    return {**f, "regione": regione, "versione": d["versione"], "licenza": d["licenza"], "scheda": d["scheda"],
            "url": d["url"].format(versione=d["versione"], nuts2=f["nuts2"])}


def nome_sqlite(regione: str) -> str:
    return f"eubucco_{regione}.sqlite"


_SCHEMA = """
CREATE TABLE corpi (n INTEGER PRIMARY KEY, id TEXT NOT NULL, h REAL NOT NULL, istat TEXT, geom BLOB NOT NULL, dubbio TEXT);
CREATE VIRTUAL TABLE corpi_rtree USING rtree(n, x0, x1, y0, y1);
CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);
"""


def scarica(dest: Path, url: str) -> Path:
    """File parquet della regione, con ripresa; se c'è già intero non fa nulla (il server risponde 416)."""
    from .dbsn import _scarica
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    return _scarica(url, dest)


def converti(parquet: Path, dest: Path, f: dict, lotto: int = 50_000) -> dict:
    """Parquet EUBUCCO → SQLite dei soli corpi con l'altezza regionale; scrive in `<dest>.nuovo` e poi rinomina."""
    import numpy as np
    import shapely
    from pyproj import Transformer
    try:
        import pyarrow.dataset as ds
    except ImportError as e:
        raise RuntimeError("serve pyarrow per leggere il parquet: python -m pip install pyarrow") from e
    dest = Path(dest)
    tmp = dest.with_name(dest.name + ".nuovo")
    tmp.unlink(missing_ok=True)
    tr = Transformer.from_crs(CRS_ORIGINE, CRS_USCITA, always_xy=True)
    con = sqlite3.connect(tmp)
    con.executescript(_SCHEMA)
    n, scarti = 0, Counter()
    col = ["height_source_ids", "height", "city_id", "geometry"]
    for b in ds.dataset(str(parquet)).to_batches(columns=col, filter=ds.field("height_source") == f["height_source"], batch_size=lotto):
        if not b.num_rows:
            continue
        h = np.array([float(x) if x is not None else 0.0 for x in b.column("height").to_pylist()])
        g = shapely.force_2d(shapely.from_wkb(b.column("geometry").to_pylist()))
        g = shapely.transform(g, lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1])))
        rq = shapely.bounds(g)
        wkb = shapely.to_wkb(g)
        righe, indici = [], []
        for k, (ids, istat) in enumerate(zip(b.column("height_source_ids").to_pylist(), b.column("city_id").to_pylist())):
            if h[k] <= 0:
                scarti["senza altezza"] += 1
                continue
            if g[k] is None or g[k].is_empty:
                scarti["senza geometria"] += 1
                continue
            n += 1
            righe.append((n, (ids or [""])[0], round(h[k], 1), str(istat or "").removeprefix("IT"), wkb[k]))
            indici.append((n, rq[k][0], rq[k][2], rq[k][1], rq[k][3]))
        con.executemany("INSERT INTO corpi (n, id, h, istat, geom) VALUES (?,?,?,?,?)", righe)
        con.executemany("INSERT INTO corpi_rtree VALUES (?,?,?,?,?)", indici)
    if not n:
        con.close()
        tmp.unlink(missing_ok=True)
        raise ValueError(f"{parquet}: nessun corpo con height_source = {f['height_source']}")
    con.executemany("INSERT INTO info VALUES (?,?)", [
        ("regione", f["regione"]), ("height_source", f["height_source"]), ("versione", f["versione"]), ("url", f["url"]),
        ("licenza", f["licenza"]), ("anno", str(f["anno"])), ("corpi", str(n)), ("crs", CRS_USCITA)])
    dubbi = segna_dubbi(con, f)
    con.close()
    tmp.replace(dest)
    return {"corpi": n, "scarti": dict(scarti), "dubbi": dubbi, "mb": round(dest.stat().st_size / 1e6, 1)}


def dubbi(h, istat, x, y, area, controllo: dict) -> list[str | None]:
    """Motivo per cui l'altezza di un corpo non è affidabile, o None. Due regole: i comuni elencati nel registro (scarto misurato),
    e le maglie dove anche i corpi più bassi sono alti: percentile `percentile` delle altezze dei corpi fra `area_min` e `area_max`
    m², nella maglia allargata di `margine_m`, da `soglia` m in su (con almeno `minimo` corpi)."""
    import numpy as np
    h, x, y, area = (np.asarray(v, float) for v in (h, x, y, area))
    comuni = set(controllo.get("comuni", ()))
    out: list[str | None] = ["comune con altezze regionali troppo alte (scarto di zona)" if i in comuni else None for i in istat]
    lato, margine = float(controllo["maglia_m"]), float(controllo["margine_m"])
    k = np.flatnonzero((area >= controllo["area_min"]) & (area < controllo["area_max"]))
    k = k[np.argsort(x[k], kind="stable")]
    xo = x[k]
    maglie: dict[tuple[int, int], list[int]] = {}
    for n, c in enumerate(zip((x // lato).astype(int).tolist(), (y // lato).astype(int).tolist())):
        maglie.setdefault(c, []).append(n)
    for (i, j), dentro in maglie.items():
        q = k[np.searchsorted(xo, i * lato - margine):np.searchsorted(xo, (i + 1) * lato + margine)]
        q = q[(y[q] >= j * lato - margine) & (y[q] < (j + 1) * lato + margine)]
        if len(q) < controllo["minimo"]:
            continue
        p = float(np.percentile(h[q], controllo["percentile"]))
        if p >= controllo["soglia"]:
            for n in dentro:
                out[n] = out[n] or f"zona con altezze gonfiate (corpi bassi a {p:.1f} m)"
    return out


def segna_dubbi(con: sqlite3.Connection, f: dict) -> dict:
    """Riscrive la colonna `dubbio` di tutti i corpi con la tabella `controllo` del registro (senza tabella: nessun dubbio)."""
    import shapely
    if "dubbio" not in {r[1] for r in con.execute("PRAGMA table_info(corpi)")}:
        con.execute("ALTER TABLE corpi ADD COLUMN dubbio TEXT")
    con.execute("UPDATE corpi SET dubbio = NULL")
    conta: Counter = Counter()
    if f.get("controllo"):
        righe = con.execute("SELECT c.n, c.h, c.istat, (x0 + x1) / 2, (y0 + y1) / 2, c.geom FROM corpi c "
                            "JOIN corpi_rtree r ON r.n = c.n").fetchall()
        n, h, istat, x, y, geom = zip(*righe)
        d = dubbi(h, istat, x, y, shapely.area(shapely.from_wkb(list(geom))), f["controllo"])
        con.executemany("UPDATE corpi SET dubbio = ? WHERE n = ?", [(m, k) for k, m in zip(n, d) if m])
        conta.update(m.split(" ")[0] for m in d if m)
    con.execute("INSERT OR REPLACE INTO info VALUES ('dubbi', ?)", (str(sum(conta.values())),))
    con.commit()
    return dict(conta)


def apri(file: Path) -> sqlite3.Connection:
    file = Path(file)
    if not file.exists():
        raise FileNotFoundError(f"{file} non c'è: prima `python -m edifici3d eubucco --regione … --uscita {file.parent}`")
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    if "dubbio" not in {r[1] for r in con.execute("PRAGMA table_info(corpi)")}:
        con.close()
        raise ValueError(f"{file}: fatto prima del controllo delle altezze gonfiate; rifarlo con `python -m edifici3d eubucco`")
    return con


def volumi(con: sqlite3.Connection, riquadro_wgs, anno: int | None, margine: float = 100.0) -> list[dict]:
    """Corpi non dubbi che toccano il riquadro WGS84 (+ margine in m), nella forma che vuole `altezze_regionali.abbina`."""
    import shapely
    from pyproj import Transformer
    x0, y0, x1, y1 = Transformer.from_crs("EPSG:4326", CRS_USCITA, always_xy=True).transform_bounds(*riquadro_wgs)
    out = []
    for i, h, b in con.execute(
            "SELECT c.id, c.h, c.geom FROM corpi_rtree r JOIN corpi c ON c.n = r.n WHERE r.x0 <= ? AND r.x1 >= ? "
            "AND r.y0 <= ? AND r.y1 >= ? AND c.dubbio IS NULL", (x1 + margine, x0 - margine, y1 + margine, y0 - margine)):
        g = shapely.from_wkb(bytes(b))
        if not g.is_valid:
            g = g.buffer(0)
        if not g.is_empty:
            out.append({"geom": g, "h": h, "base": None, "id": i, "suolo": True, "anno": anno, "anno_da_data": False})
    return out
