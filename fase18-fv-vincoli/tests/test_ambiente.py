"""Prove degli strati ambiente, paesaggio e beni culturali della fase 18 (agente A, 30/11/2026).

Solo campioni SINTETICI in tests/campioni/ (forme e attributi che imitano SITAP, Geoportale nazionale ed EEA) e
nessuna rete: le chiamate ai servizi sono sostituite da funzioni finte.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

shapely = pytest.importorskip("shapely")
pyproj = pytest.importorskip("pyproj")
pytest.importorskip("pyogrio")
pytest.importorskip("geopandas")
from shapely.geometry import Point, box  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fv_vincoli import strati_ambiente as A, strati_paesaggio as P  # noqa: E402

CAMPIONI = Path(__file__).with_name("campioni")
EFFETTI = {"esclude", "condiziona", "segnala", "idonea", "informa"}
GRUPPI = {"ambiente", "paesaggio", "beni_culturali"}
CAMPI = ("id", "nome", "gruppo", "effetto", "norma", "fascia_m", "vicino_m", "fonte", "url", "licenza", "attribuzione",
         "copertura", "mostrabile", "modulo")


def _metti(lavoro: Path, f: A.Fonte, *file: str) -> None:
    """Simula lo scarico: copia i campioni nella cartella dei grezzi della fonte."""
    d = lavoro / f.strato / f.codice
    d.mkdir(parents=True, exist_ok=True)
    for n in file:
        shutil.copy(CAMPIONI / n, d / n)


def _metri(lon, lat, dx_m=0.0, dy_m=0.0):
    """Punto spostato di dx_m verso est e dy_m verso nord."""
    import math
    return lon + dx_m / (111_320 * math.cos(math.radians(lat))), lat + dy_m / 111_320


def _quadrato(lon, lat, lato_m=100.0):
    x1, y1 = _metri(lon, lat, lato_m, lato_m)
    return box(lon, lat, x1, y1)


# ------------------------------------------------------------------------------------------------ registro
def test_registro_completo_e_coerente():
    reg = [s for s in A.registro() if s.get("modulo") in ("strati_ambiente", "strati_paesaggio")]
    ids = [s["id"] for s in reg]
    assert len(ids) == len(set(ids)) >= 16
    fonti = list(A.FONTI) + P.FONTI_PAESAGGIO + P.FONTI_BENI
    for s in reg:
        for c in CAMPI:
            assert c in s, (s["id"], c)
        assert s["effetto"] in EFFETTI and s["gruppo"] in GRUPPI
        assert s["norma"] and s["url"].startswith("http")
        assert any(f.strato == s["id"] for f in fonti), s["id"]
        # licenza non dichiarata → mai mostrabile (contratto § 3)
        if "non dichiarata" in s["licenza"]:
            assert s["mostrabile"] is False, s["id"]
    for f in fonti:
        assert f.strato in ids


def test_fonti_sitap_non_mostrabili():
    for f in P.FONTI_PAESAGGIO + P.FONTI_BENI:
        if f.servizio == "geoserver":
            assert f.mostrabile is False and "non dichiarata" in f.licenza


# ------------------------------------------------------------------------------------------------ scarico (finto)
def test_scarica_geoserver_a_pagine(tmp_path, monkeypatch):
    chiamate = []
    pagine = [{"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": None, "properties": {"i": i}}
                                                         for i in range(n)]} for n in (3, 3, 1)]

    def finto(url, **k):
        chiamate.append(url)
        return json.dumps(pagine[len(chiamate) - 1]).encode()
    monkeypatch.setattr(A, "_leggi", finto)
    n = A.scarica_geoserver(A.SITAP_WFS, "sitap_ws:prova", tmp_path, bbox=(16.3, 40.6, 16.8, 41.0), pagina=3)
    assert n == 7 and len(chiamate) == 3
    assert "startIndex=3" in chiamate[1] and "bbox=40.6,16.3,41.0,16.8" in chiamate[0]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["p00001.json", "p00002.json", "p00003.json"]


def test_scarica_geoserver_senza_chiave_primaria_a_tessere(tmp_path, monkeypatch):
    chiamate = []
    f1 = {"type": "Feature", "id": "v.1", "geometry": None, "properties": {}}
    f2 = {"type": "Feature", "id": "v.2", "geometry": None, "properties": {}}

    def finto(url, **k):
        chiamate.append(url)
        if "startIndex" in url:
            raise IOError("HTTP 400: Cannot do natural order without a primary key")
        return json.dumps({"type": "FeatureCollection", "features": [f1, f2] if len(chiamate) == 2 else [f1]}).encode()
    monkeypatch.setattr(A, "_leggi", finto)
    n = A.scarica_geoserver(A.SITAP_WFS, "sitap_public:parchi_nazionali", tmp_path, bbox=(16.0, 40.0, 18.0, 41.0))
    assert len(chiamate) == 3 and n == 2                     # 2 tessere di 1°, il doppione v.1 si toglie


def test_scarica_mapserver_errore_del_servizio(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "_leggi", lambda url, **k: b"<HTML><HEAD><TITLE>Access Denied</TITLE>")
    with pytest.raises(IOError):
        A.scarica_mapserver("http://esempio.invalid/ogc", "X", tmp_path)


def test_scarica_ripiego_solo_se_la_principale_fallisce(tmp_path, monkeypatch):
    usate = []

    def eea(url, dest):
        usate.append("eea")
        raise IOError("non raggiungibile")

    def ms(url, layer, dest, bbox=None):
        usate.append("pcn")
        dest.mkdir(parents=True, exist_ok=True)
        return 1
    monkeypatch.setattr(A, "scarica_eea", eea)
    monkeypatch.setattr(A, "scarica_mapserver", ms)
    out = A.scarica([f for f in A.FONTI if f.strato == "natura2000"], tmp_path)
    assert usate == ["eea", "pcn"] and out["errori"] and any(v == 1 for v in out["fonti"].values())


def test_collegamenti_webdav():
    html = '<a href="/webdav/x/">su</a><a href="Natura2000_end2024.gpkg">g</a><a href="SHP/">shp</a>'
    base = "https://sdi.eea.europa.eu/webdav/x"
    c = A._collegamenti(html, base)
    assert "https://sdi.eea.europa.eu/webdav/x/Natura2000_end2024.gpkg" in c and base + "/SHP/" in c


# ------------------------------------------------------------------------------------------------ costruzione
def _costruisci(tmp_path, gruppo, fonti_file, strati):
    lavoro, dest = tmp_path / "lavoro", tmp_path / "dati" / "fv_vincoli"
    for f, file in fonti_file:
        _metti(lavoro, f, *file)
    out = A.comando_costruisci(gruppo, None, lavoro, dest, strati)
    return dest, out


def test_archivio_nel_formato_del_contratto(tmp_path):
    f136 = next(f for f in P.FONTI_PAESAGGIO if f.layer == "sitap_public:wms_sitap_v1497_pol")
    dest, out = _costruisci(tmp_path, "paesaggio", [(f136, ["sitap_136.json"])], ["paesaggio_136"])
    p = dest / "paesaggio_136.sqlite"
    assert out["paesaggio_136"]["elementi"] == 1          # l'elemento senza geometria si salta
    with sqlite3.connect(p) as db:
        tab = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
        assert {"info", "elementi", "elementi_rt"} <= tab
        info = dict(db.execute("SELECT chiave, valore FROM info"))
        wkb, nome, tipo, attr = db.execute("SELECT wkb, nome, tipo, attributi FROM elementi").fetchone()
        rt = db.execute("SELECT minx, maxx, miny, maxy FROM elementi_rt").fetchone()
    for k in ("id", "nome", "fonte", "url", "licenza", "attribuzione", "anno", "copertura", "data_costruzione",
              "n_elementi", "versione_formato"):
        assert k in info, k
    assert info["versione_formato"] == "1" and info["mostrabile"] == "false"
    g = shapely.from_wkb(wkb)
    assert g.is_valid and 16.49 < g.centroid.x < 16.52 and 40.79 < g.centroid.y < 40.82
    assert rt[0] == pytest.approx(16.50, abs=1e-4) and rt[3] == pytest.approx(40.81, abs=1e-4)
    assert "999001" in nome and "art. 136" in tipo and json.loads(attr)["legge"] == "L. 1497/39"


def test_gml_del_geoportale_lat_lon_raddrizzato(tmp_path):
    f = next(f for f in A.FONTI if f.strato == "ramsar")
    dest, out = _costruisci(tmp_path, "ambiente", [(f, ["pcn_ramsar.gml"])], ["ramsar"])
    (g, nome, tipo, attr), = A.cerca(dest / "ramsar.sqlite", (16.3, 40.6, 16.5, 40.8))
    x0, y0, x1, y1 = g.bounds
    assert (x0, y0, x1, y1) == pytest.approx((16.40, 40.70, 16.42, 40.715), abs=1e-5)
    assert "PALUDE DI PROVA" in nome and tipo == "zona umida Ramsar"


def test_eea_solo_italia_e_tipo(tmp_path):
    import geopandas as gpd
    f = next(f for f in A.FONTI if f.strato == "natura2000" and f.servizio == "eea")
    d = tmp_path / "lavoro" / "natura2000" / f.codice
    d.mkdir(parents=True)
    gdf = gpd.read_file(CAMPIONI / "eea_natura2000.geojson").to_crs(3035)    # come il file dell'EEA, in EPSG:3035
    gdf.to_file(d / "Natura2000_end2024.gpkg", layer="NaturaSite_polygon", driver="GPKG")
    out = A.comando_costruisci("ambiente", None, tmp_path / "lavoro", tmp_path / "dati", ["natura2000"])
    assert out["natura2000"]["elementi"] == 1 and out["natura2000"]["ripiego"] is False
    (g, nome, tipo, attr), = A.cerca(tmp_path / "dati" / "natura2000.sqlite", (0, 30, 20, 50))
    assert nome == "IT9999901 Murgia di prova" and tipo == "SIC/ZSC e ZPS"
    info = A.leggi_info(tmp_path / "dati" / "natura2000.sqlite")
    assert info["mostrabile"] == "true" and info["licenza"] == "CC BY 4.0"


def test_beni_culturali_divisi_per_classe(tmp_path):
    fv = next(f for f in P.FONTI_BENI if f.strato == "beni_culturali_vincolati" and f.layer == P.VIR)
    fs = next(f for f in P.FONTI_BENI if f.strato == "beni_culturali_schedati")
    dest, out = _costruisci(tmp_path, "beni_culturali", [(fv, ["vir_beni.json"]), (fs, ["vir_beni.json"])],
                            ["beni_culturali_vincolati", "beni_culturali_schedati"])
    assert out["beni_culturali_vincolati"]["elementi"] == 2 and out["beni_culturali_schedati"]["elementi"] == 1
    nomi = {n for _, n, _, _ in A.cerca(dest / "beni_culturali_schedati.sqlite", (16, 40, 17, 41))}
    assert nomi == {"CHIESA DI PROVA (Comune di prova)"}


def test_griglia_spezza_e_conserva_area():
    g = box(16.0, 40.0, 16.17, 40.12)
    pezzi = A.griglia(g)
    assert len(pezzi) == 4 * 3
    assert sum(p.area for p in pezzi) == pytest.approx(g.area, rel=1e-9)
    assert all(p.bounds[2] - p.bounds[0] <= A.PASSO_GRIGLIA + 1e-9 for p in pezzi)


def test_fascia_costiera_300_m(tmp_path):
    from pyproj import Transformer
    terre = [box(12.40, 43.95, 12.60, 44.15)]                # costa diritta a lon 12.60, mare a est
    riq = (12.50, 44.00, 12.70, 44.10)
    pezzi = list(P.fascia_costiera(terre, riq))
    f = shapely.union_all(pezzi)
    tr = Transformer.from_crs(4326, 3035, always_xy=True)
    F = A.proietta(f, tr)
    lunghezza = A.proietta(shapely.LineString([(12.60, 44.00), (12.60, 44.10)]), tr).length
    assert F.area / lunghezza == pytest.approx(300, rel=0.03)  # larghezza media ~300 m
    assert f.contains(Point(_metri(12.60, 44.05, -150)))       # 150 m dentro terra: in fascia
    assert not f.intersects(Point(_metri(12.60, 44.05, -450)))  # 450 m dentro terra: fuori
    assert not f.intersects(Point(_metri(12.60, 44.05, +100)))  # in mare: fuori


def test_costa_da_osm_nell_archivio(tmp_path):
    fc = next(f for f in P.FONTI_PAESAGGIO if f.servizio == "osm_costa")
    dest, out = _costruisci(tmp_path, "paesaggio", [(fc, ["terre.geojson"])], ["paesaggio_142_acque"])
    # senza bbox la costa si cerca in tutta Italia: con i campioni la terra sintetica è una sola
    assert out["paesaggio_142_acque"]["elementi"] > 0
    el = A.cerca(dest / "paesaggio_142_acque.sqlite", (12.55, 44.0, 12.65, 44.1))
    assert el and all("costa 300 m" in t for _, _, t, _ in el)


# ------------------------------------------------------------------------------------------------ valutazione
@pytest.fixture()
def dati(tmp_path):
    f136 = next(f for f in P.FONTI_PAESAGGIO if f.layer == "sitap_public:wms_sitap_v1497_pol")
    fv = next(f for f in P.FONTI_BENI if f.strato == "beni_culturali_vincolati" and f.layer == P.VIR)
    _costruisci(tmp_path, "paesaggio", [(f136, ["sitap_136.json"])], ["paesaggio_136"])
    _costruisci(tmp_path, "beni_culturali", [(fv, ["vir_beni.json"])], ["beni_culturali_vincolati"])
    return tmp_path / "dati"


def _ctx(dati):
    return {"dati": dati, "potenza_kwp": 900.0, "cer": True, "agrivoltaico": False, "comune_istat": "072004",
            "regione": "Puglia", "centroide": (16.5, 40.8), "superficie_m2": 10_000.0}


def _esito(esiti, sid):
    return next(e for e in esiti if e["strato"] == sid)


def test_valuta_interferenza_con_area_e_quota(dati):
    t = _quadrato(*_metri(16.51, 40.805, -50), 100)          # metà dentro l'area dell'art. 136
    e = _esito(P.valuta(t, _ctx(dati)), "paesaggio_136")
    assert e["esito"] == "interferenza" and e["distanza_m"] == 0
    assert e["quota"] == pytest.approx(0.5, abs=0.03) and e["area_m2"] == pytest.approx(5000, rel=0.05)
    assert e["elementi"][0]["distanza_m"] == 0 and e["effetto"] == "condiziona"
    for k in ("strato", "nome", "gruppo", "effetto", "esito", "area_m2", "quota", "distanza_m", "elementi", "norma",
              "fonte", "licenza", "anno", "nota"):
        assert k in e


def test_valuta_vicino_e_nessuna(dati):
    vicino = _quadrato(*_metri(16.51, 40.80, 300), 50)       # 300 m a est dell'area (vicino_m = 500)
    lontano = _quadrato(*_metri(16.51, 40.80, 2000), 50)
    e1 = _esito(P.valuta(vicino, _ctx(dati)), "paesaggio_136")
    e2 = _esito(P.valuta(lontano, _ctx(dati)), "paesaggio_136")
    assert e1["esito"] == "vicino" and 280 < e1["distanza_m"] < 320 and e1["area_m2"] == 0
    assert e2["esito"] == "nessuna" and e2["elementi"] == []


def test_valuta_bene_puntuale_vicino(dati):
    t = _quadrato(*_metri(16.52, 40.80, 200), 50)            # 200 m dalla masseria dichiarata
    e = _esito(P.valuta(t, _ctx(dati)), "beni_culturali_vincolati")
    assert e["esito"] == "vicino" and e["elementi"][0]["nome"].startswith("MASSERIA DI PROVA")


def test_valuta_archivio_mancante(dati):
    esiti = A.valuta(_quadrato(16.5, 40.8), _ctx(dati))
    assert {e["strato"] for e in esiti} == {"natura2000", "aree_protette", "iba", "ramsar"}
    for e in esiti:
        assert e["esito"] == "non_disponibile" and "non ancora preparato" in e["nota"]


def test_valuta_con_fascia(tmp_path, dati, monkeypatch):
    """Uno strato con fascia_m > 0 dà «fascia» quando il terreno tocca solo la fascia."""
    reg = A.registro()
    for s in reg:
        if s["id"] == "paesaggio_136":
            s["fascia_m"] = 200
    monkeypatch.setattr(A, "strati_del_modulo", lambda modulo, p=None: [s for s in reg if s.get("modulo") == modulo])
    t = _quadrato(*_metri(16.51, 40.805, 100), 200)          # da 100 a 300 m dall'area
    e = _esito(P.valuta(t, _ctx(dati)), "paesaggio_136")
    assert e["esito"] == "fascia" and e["quota"] == pytest.approx(0.5, abs=0.05)
