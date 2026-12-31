"""EUBUCCO → altezze del DBTR 2021 nelle sagome DBSN dell'Emilia-Romagna (31/12/2026), senza rete, dati sintetici."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("shapely")
pytest.importorskip("pyproj")
from pyproj import Transformer  # noqa: E402
from shapely import to_wkb  # noqa: E402
from shapely.geometry import box  # noqa: E402
from shapely.ops import transform  # noqa: E402

from edifici3d import altezze_regionali as AR, dbsn as DB, eubucco as EU  # noqa: E402

GOV = EU.fonte("emilia_romagna")["height_source"]
E0, N0 = 742000, 4900000            # Forlì, EPSG:32632
WGS = Transformer.from_crs("EPSG:32632", "EPSG:4326", always_xy=True).transform
LAEA = Transformer.from_crs("EPSG:32632", "EPSG:3035", always_xy=True).transform


def _b(x, y, a, b):
    return box(E0 + x, N0 + y, E0 + x + a, N0 + y + b)


# pyarrow si carica solo in un processo a parte: in questo occuperebbe tanto spazio di indirizzi da far fallire i lettori
# DXF e IFC, che girano in un figlio con il tetto di 2 GB (test_fase_c, test_importa_parita)
_CONVERTI = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import pyarrow as pa, pyarrow.parquet as pq
from edifici3d import eubucco as EU
righe, d = json.loads(sys.argv[2]), Path(sys.argv[3])
pq.write_table(pa.table({"height_source_ids": [[r[0]] for r in righe], "height": [r[1] for r in righe], "height_source": [r[2] for r in righe],
                         "city_id": ["IT040012"] * len(righe), "geometry": [bytes.fromhex(r[3]) for r in righe]}), d / "p.parquet")
print(json.dumps(EU.converti(d / "p.parquet", d / "er.sqlite", EU.fonte("emilia_romagna"))))
"""


@pytest.fixture
def corpi(tmp_path):
    if importlib.util.find_spec("pyarrow") is None:
        pytest.skip("pyarrow non c'è")
    righe = [("a", 6.0, GOV, _b(0, 0, 10, 10)), ("b", 9.0, GOV, _b(10, 0, 10, 10)),
             ("c", 12.0, "estimated", _b(100, 0, 10, 10)), ("d", 0.0, GOV, _b(200, 0, 10, 10))]
    righe = [(a, h, s, to_wkb(transform(LAEA, g)).hex()) for a, h, s, g in righe]
    p = subprocess.run([sys.executable, "-c", _CONVERTI, str(Path(__file__).resolve().parents[1]), json.dumps(righe), str(tmp_path)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    r = json.loads(p.stdout)
    assert r["corpi"] == 2 and r["scarti"] == {"senza altezza": 1}
    return tmp_path / "er.sqlite"


def test_provincia_intera(tmp_path, corpi):
    f = tmp_path / "FC.gpkg"
    sag = [_b(0, 0, 20, 10), _b(100, 0, 10, 10), _b(200, 0, 10, 10)]
    DB.scrivi_gpkg(f, [{"geom": transform(WGS, g), "area": g.area} for g in sag], {"sigla": "FC"})
    r = AR.elabora_provincia(f, "emilia_romagna", tmp_path / "lav", archivio=corpi)
    assert r["errori"] == [] and r["edifici"] == 3 and r["con_altezza_totali"] == 1
    h, colmo, anno, lic, fonte = sqlite3.connect(f).execute(
        "SELECT h_regionale, colmo_regionale, anno_regionale, licenza_regionale, fonte_regionale FROM edifici WHERE fid = 1").fetchone()
    assert h == pytest.approx(7.5) and colmo == 9.0 and anno == 2021 and lic.startswith("ODbL 1.0")
    assert "EUBUCCO" in AR.attribuzione(fonte) and "Regione Emilia-Romagna" in AR.attribuzione(fonte)
    # ripresa: i pezzi già fatti si saltano
    assert AR.elabora_provincia(f, "emilia_romagna", tmp_path / "lav", archivio=corpi)["pezzi_saltati"] == r["pezzi"]


def test_zona_gonfiata_scartata():
    """Maglia dove anche i garage sono a 9 m: tutta scartata; maglia normale e centro storico alto con corpi bassi: tenuti."""
    c = EU.fonte("emilia_romagna")["controllo"]
    n = 40
    x = [500_100 + 10 * i for i in range(n)] + [510_100 + 10 * i for i in range(n)] + [520_100 + 10 * i for i in range(n)]
    h = [9 + i % 7 for i in range(n)] + [3 + i % 7 for i in range(n)] + [3 if i % 5 == 0 else 18 for i in range(n)]
    d = EU.dubbi(h, ["039010"] * 3 * n, x, [4_900_100] * 3 * n, [100] * 3 * n, c)
    assert all(m and m.startswith("zona") for m in d[:n]) and d[n:] == [None] * 2 * n
    # sotto il numero minimo di corpi la regola di zona tace; quella dei comuni no
    assert EU.dubbi([12.0], ["039010"], [5e5], [49e5], [100], c) == [None]
    assert EU.dubbi([12.0], ["037009"], [5e5], [49e5], [100], c)[0].startswith("comune con altezze regionali troppo alte")


def test_dubbi_senza_altezza(tmp_path, corpi):
    """Un corpo di Calderara nell'archivio non dà altezza: la sagoma resta libera per LiDAR, OSM e vicini."""
    c = sqlite3.connect(corpi)
    c.execute("UPDATE corpi SET istat = '037009'")
    assert EU.segna_dubbi(c, EU.fonte("emilia_romagna")) == {"comune": 2}
    c.close()
    f = tmp_path / "BO.gpkg"
    g = _b(0, 0, 20, 10)
    DB.scrivi_gpkg(f, [{"geom": transform(WGS, g), "area": g.area}], {"sigla": "BO"})
    assert AR.elabora_provincia(f, "emilia_romagna", tmp_path / "lav", archivio=corpi)["con_altezza_totali"] == 0
    assert sqlite3.connect(f).execute("SELECT h_regionale, fonte_regionale FROM edifici").fetchone() == (None, None)
    # un archivio senza il controllo si rifiuta
    c = sqlite3.connect(corpi)
    c.execute("ALTER TABLE corpi DROP COLUMN dubbio")
    c.close()
    with pytest.raises(ValueError, match="rifarlo"):
        EU.apri(corpi)


def test_senza_archivio(tmp_path):
    with pytest.raises(ValueError, match="serve l'archivio"):
        AR.elabora_provincia(tmp_path / "x.gpkg", "emilia_romagna", tmp_path)
    with pytest.raises(FileNotFoundError, match="edifici3d eubucco"):
        EU.apri(tmp_path / "manca.sqlite")


def test_registro(tmp_path):
    f = EU.fonte("emilia_romagna")
    assert f["url"].endswith("nuts_id%3DITH5/ITH5.parquet") and f["anno"] == 2021 and f["licenza"].startswith("ODbL")
    import tomllib
    d = tomllib.loads(EU.REGISTRO.read_text(encoding="utf-8"))
    assert [k for k, v in d["regione"].items() if v["stato"] == "attiva"] == ["emilia_romagna"]
    for k in d["regione"]:
        assert EU.fonte(k, anche_in_attesa=True)["height_source"].startswith("gov-italy-")
        if k != "emilia_romagna":
            with pytest.raises(ValueError, match="in attesa"):
                EU.fonte(k)
    t = EU.REGISTRO.read_text(encoding="utf-8")
    for vietata in ("estimated", "msft", "gov-italy-abruzzo"):
        (tmp_path / "x.toml").write_text(t.replace('height_source = "gov-italy-emilia-romagna"', f'height_source = "{vietata}"'), encoding="utf-8")
        with pytest.raises(ValueError, match="non ammessa"):
            EU.fonte("emilia_romagna", tmp_path / "x.toml", anche_in_attesa=True)


def test_archivio_di_un_altra_regione(tmp_path, corpi):
    c = sqlite3.connect(corpi)
    c.execute("UPDATE info SET valore = 'gov-italy-lazio' WHERE chiave = 'height_source'")
    c.commit()
    c.close()
    with pytest.raises(ValueError, match="non contiene"):
        AR.elabora_provincia(tmp_path / "x.gpkg", "emilia_romagna", tmp_path, archivio=corpi)
