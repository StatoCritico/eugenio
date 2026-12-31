"""Sagome del DBSN con le altezze LiDAR nella rotta /api/edifici/osm (30/11/2026, servizio/edifici_osm.py): GeoPackage di
prova in Calabria, Overpass simulato, nessuna rete. Nelle province preparate la rotta dà le sagome DBSN (ODbL) e non
aggiunge gli edifici OSM; altezze LiDAR già misurate (`pst_lidar`, CC BY 4.0) → edificio OSM sovrapposto → vicini LiDAR
→ 9 m; quote LiDAR o DBSN prima di quelle del server; celle non misurate in coda (`lidar.stato = in_arrivo`, nessuna copia
nel browser); EDIFICI_DBSN=false → solo OSM.
"""
from __future__ import annotations

import copy
import json
import sqlite3
import sys
from pathlib import Path

import httpx
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fase10-edifici3d"))
pytest.importorskip("pyproj")

from servizio import config as C, edifici_osm as EO, protezione as P, strati as S, terreno as T   # noqa: E402
from edifici3d import dbsn as DB   # noqa: E402
from shapely.geometry import box   # noqa: E402

LON, LAT = 16.5945, 38.9055            # Catanzaro
KX, KY = 111320 * np.cos(np.radians(LAT)), 110574


def _q(dx, dy, lato=20.0):
    x, y = LON + dx / KX, LAT + dy / KY
    return box(x, y, x + lato / KX, y + lato / KY)


def _xml():
    """w1 sopra la sagoma 0 (height 20: vince il LiDAR), w4 sopra la sagoma 4 (3 piani), w9 lontano (non si aggiunge)."""
    nodi, vie, k = [], [], 1
    def via(i, dx, dy, w, h, tag):
        nonlocal k
        refs = []
        for px, py in [(dx, dy), (dx + w, dy), (dx + w, dy + h), (dx, dy + h)]:
            nodi.append(f'<node id="{k}" lat="{LAT + py / KY:.7f}" lon="{LON + px / KX:.7f}"/>'); refs.append(k); k += 1
        nd = "".join(f'<nd ref="{r}"/>' for r in refs + refs[:1])
        vie.append(f'<way id="{i}">{nd}<tag k="building" v="yes"/>{tag}</way>')
    via(1, 1, 1, 18, 18, '<tag k="height" v="20"/>')
    via(4, 91, 1, 18, 18, '<tag k="building:levels" v="3"/>')
    via(9, 150, -150, 10, 10, '<tag k="building:levels" v="4"/>')
    return ('<?xml version="1.0" encoding="UTF-8"?><osm version="0.6">' + "".join(nodi) + "".join(vie) + "</osm>").encode()


def osm_subito(monkeypatch):
    """(01/12/2026) Nelle province DBSN Overpass va in sottofondo: qui il filo gira subito, così la prima risposta ha già le
    altezze OSM (le prove del sottofondo vero sono in fondo al file)."""
    EO._osm_coda.clear(); EO._osm_in_coda.clear(); EO._osm_errori.clear()

    def subito(lo, la, nome):
        EO._osm_sottofondo(lo, la, nome)
        return "in_arrivo"
    monkeypatch.setattr(EO, "avvia_osm", subito)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATI", tmp_path)
    monkeypatch.setattr(C, "CARTELLA_EDIFICI_INTERNA", tmp_path / "edifici")
    monkeypatch.setattr(C, "CARTELLA_TERRENO", tmp_path / "terreno")
    monkeypatch.setattr(C, "CARTELLA_DBSN", tmp_path / "dbsn")
    monkeypatch.setattr(T, "_dtm_cache", None)
    monkeypatch.setattr(T, "quote_copernicus", lambda punti: [64.0] * len(punti))
    EO._archivi_cache.update(mtime=None, archivi=[]); EO._celle_cache.clear()
    for k, v in {"EDIFICI_OSM": True, "EDIFICI_REGIONALI": True, "EDIFICI_DBSN": True, "LIDAR_PST": True, "EDIFICI_OSM_URL": [],
                 "TURNSTILE_SITEKEY": "", "TURNSTILE_SECRET": ""}.items():
        monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(EO.time, "sleep", lambda s: None)
    monkeypatch.setattr(EO, "_lavora_lidar", lambda *a: None); monkeypatch.setattr(EO, "_guarda_coda", lambda: None)          # niente filo vero: si guarda solo la coda
    EO._coda_lidar.clear(); EO._in_coda.clear(); EO._lavoratore[0] = None
    osm_subito(monkeypatch)
    P.limiti.clear()
    xml = _xml()
    monkeypatch.setattr(S, "_scarica", lambda url, dati=None, timeout=None: httpx.Response(200, content=xml, headers={"content-type": "application/osm3s+xml"}))
    monkeypatch.setattr(S, "istanze_overpass", lambda: ["https://principale/api/interpreter"])
    (tmp_path / "dbsn").mkdir()
    righe = [{"geom": _q(30 * k, 0), "edi_uso": "08" if k == 2 else "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 400.0,
              "quota_dbsn": 310.0} for k in range(6)]
    f = tmp_path / "dbsn" / "CZ.gpkg"
    DB.scrivi_gpkg(f, righe, {"sigla": "CZ", "regione": "calabria", "data_dbsn": DB.DATA_DBSN})
    DB.scrivi_indice(tmp_path / "dbsn")
    app = FastAPI()
    app.include_router(EO.router)
    yield TestClient(app), f
    P.limiti.clear()
    EO._coda_lidar.clear(); EO._in_coda.clear(); EO._lavoratore[0] = None


def _misura(f, altezze: dict[int, float | None], tetti: bool = True):
    """Come calcola_cella: altezze e quote nel GeoPackage, cella «fatto» (con la versione delle regole dei tetti, salvo
    `tetti` falso: cella misurata prima della forma dei tetti del 10/12/2026)."""
    from edifici3d import tetti_dsm as TD
    DB.aggiorna_schema(f)
    con = sqlite3.connect(f)
    for fid, h in altezze.items():
        con.execute("UPDATE edifici SET h_lidar = ?, quota_lidar = 300, pixel_lidar = 250, anno_volo = 2012 WHERE fid = ?", (h, fid))
    for (c,) in con.execute("SELECT DISTINCT cella FROM edifici").fetchall():
        con.execute("INSERT INTO celle_lidar (cella, stato, anno, quando, tetti) VALUES (?, 'fatto', 2012, '2026-11-30T08:00:00Z', ?)",
                    (c, TD.versione() if tetti else None))
    con.commit(); con.close()


def test_cella_senza_forma_dei_tetti_torna_in_coda(client, monkeypatch):
    """(10/12/2026) Una cella misurata prima della forma dei tetti torna in coda una volta; con la forma no."""
    c, f = client
    _misura(f, {1: 12.0}, tetti=False)
    monkeypatch.setattr(C, "LIDAR_PST_RIPROVA_ORE", 10 ** 6)          # anche se calcolata da poco: subito (prova a Padova)
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert d["lidar"]["stato"] == "in_arrivo" and EO._coda_lidar
    assert EO.fonti_nuove("1659_3890", {"stato": "fatto", "fonti_provate": "pst", "tetti": None}) == ["forma dei tetti"]


def test_tetto_nelle_proprieta(client):
    """La forma del tetto (colonna `tetto`) arriva alla pagina come proprietà `tetto`; con l'altezza del rilievo la gronda
    diventa quella misurata."""
    import json
    c, f = client
    _misura(f, {1: 12.0})
    t = {"forma": "capanna", "gronda": 9.0, "colmo": 12.5, "pendenza": 30.0, "azimut": 180.0, "qualita": "buona",
         "falde": [{"anello": [[LON, LAT, 9.0], [LON + 1e-4, LAT, 9.0], [LON, LAT + 1e-4, 12.5], [LON, LAT, 9.0]],
                    "pendenza": 30.0, "orientamento": 180.0}], "fonte": "pst", "anno": 2012}
    con = sqlite3.connect(f)
    con.execute("UPDATE edifici SET tetto = ? WHERE fid = 1", (json.dumps(t),))
    con.commit(); con.close()
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    p = next(x["properties"] for x in d["features"] if x["properties"].get("tetto"))
    assert p["tetto"]["forma"] == "capanna" and p["gronda"] == 9.0 and p["colmo"] == 12.5


def test_sagome_dbsn_con_altezze_lidar(client):
    c, f = client
    _misura(f, {1: 12.0, 2: 14.0, 3: 10.0})            # fid 1–3 = sagome 0–2; 4 con OSM, 5 e 6 senza
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert r.headers["x-licenza"] == "ODbL 1.0; CC BY 4.0" and r.headers["cache-control"].startswith("private")
    s = d["sagome"]
    assert s["regione"] == "DBSN" and s["licenza"] == "ODbL 1.0" and s["corpi"] == 6 and s["osm_aggiunti"] == 0
    assert s["altezze_lidar"] == 3 and "LiDAR" in s["testo"]
    fs = {f["properties"]["id"]: f["properties"] for f in d["features"]}
    assert set(fs) == {f"dbsn_CZ-{i}" for i in range(1, 7)}                         # nessun edificio OSM aggiunto
    a = fs["dbsn_CZ-1"]
    assert a["origine_altezza"] == "pst_lidar" and a["gronda"] == 12.0 and "volo 2012" in a["fonte_altezza"]   # LiDAR prima di OSM
    assert a["licenza"] == "ODbL 1.0; altezza CC BY 4.0" and a["quota_terreno"] == 300 and a["fonte_quota"].startswith("DTM LiDAR")
    assert fs["dbsn_CZ-4"]["origine_altezza"] == "osm_piani" and fs["dbsn_CZ-4"]["gronda"] == 10.5      # 3 piani × 3,5 m
    assert fs["dbsn_CZ-5"]["origine_altezza"] == "lidar_vicini"                     # mediana dei tre misurati entro 200 m
    assert fs["dbsn_CZ-3"]["uso"] == "capannone"
    assert d["lidar"]["stato"] == "fatto" and d["lidar"]["anni_volo"] == [2012] and d["lidar"]["licenza"] == "CC BY 4.0"
    assert d["lidar"]["fonti"][0]["anni"] == [2012] and d["lidar"]["fonti"][0]["periodi"] == ["2012"]
    assert d["altezze"]["pst_lidar"] == 3 if "pst_lidar" in d.get("altezze", {}) else True
    assert not EO._coda_lidar                                                         # niente da misurare


def test_celle_non_misurate_in_coda(client):
    c, f = client
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    d = r.json()
    assert d["lidar"]["stato"] == "in_arrivo" and d["lidar"]["celle_in_arrivo"] >= 1 and d["lidar"]["riprova_s"] > 0
    assert [x["id"] for x in d["lidar"]["fonti"]] == ["pst"]                      # (tappa 3) in Calabria solo il PST
    assert r.headers["cache-control"] == "no-store"
    assert EO._coda_lidar and EO._coda_lidar[0][0] == f
    fs = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    assert fs["dbsn_CZ-1"]["origine_altezza"] == "osm_height" and fs["dbsn_CZ-1"]["gronda"] == 20   # intanto OSM
    assert fs["dbsn_CZ-2"]["quota_terreno"] == 310.0 and fs["dbsn_CZ-2"]["fonte_quota"] == "quota della sagoma DBSN"
    n = len(EO._coda_lidar)
    c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")                                    # nessun doppione in coda
    assert len(EO._coda_lidar) == n


def test_cella_senza_lidar_e_spegnimenti(client, monkeypatch):
    c, f = client
    con = sqlite3.connect(f)
    for (cel,) in con.execute("SELECT DISTINCT cella FROM edifici").fetchall():
        con.execute("INSERT INTO celle_lidar (cella, stato, quando) VALUES (?, 'non_disponibile', '2026-11-30T08:00:00Z')", (cel,))
    con.commit(); con.close()
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert d["lidar"]["stato"] == "non_disponibile" and not EO._coda_lidar and d["sagome"]["regione"] == "DBSN"
    monkeypatch.setattr(C, "EDIFICI_DBSN", False)
    d = c.get(f"/api/edifici/osm?lon={LON + 0.0006}&lat={LAT}").json()
    assert "sagome" not in d and {x["properties"]["id"] for x in d["features"]} == {"w1", "w4", "w9"}


def test_fuori_dalle_province_preparate(client):
    c, _ = client
    d = c.get("/api/edifici/osm?lon=12.565&lat=44.058").json()                        # Rimini: nessun GeoPackage
    assert "sagome" not in d and "lidar" not in d


# ------------------------------------------------------------------------------ D1 (tappa 1, 30/11/2026): DBSN prima delle sagome regionali
PADOVA = (11.8768, 45.4064)
SUSEGANA = (12.246, 45.850)                    # provincia di Treviso: nessun GeoPackage DBSN nella prova


def _q_in(lon, lat, dx, dy, lato=20.0):
    kx = 111320 * np.cos(np.radians(lat))
    x, y = lon + dx / kx, lat + dy / 110574
    return box(x, y, x + lato / kx, y + lato / 110574)


def _wfs_veneto(lon, lat):
    """Tre sagome della Regione del Veneto (EPSG:6876, MultiPolygon con z = 0 come il WFS vero) attorno al punto."""
    from pyproj import Transformer
    x0, y0 = Transformer.from_crs("EPSG:4326", "EPSG:6876", always_xy=True).transform(lon, lat)
    def q(dx):
        return [[[[x0 + dx, y0, 0], [x0 + dx + 15, y0, 0], [x0 + dx + 15, y0 + 10, 0], [x0 + dx, y0 + 10, 0], [x0 + dx, y0, 0]]]]
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "id": f"edifici_veneto_feb2022.{i}",
            "geometry": {"type": "MultiPolygon", "coordinates": q(30 * i)}, "properties": {"edi_ty": "01", "edi_uso": "01"}}
            for i in range(3)]}


@pytest.fixture()
def veneto(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATI", tmp_path)
    monkeypatch.setattr(C, "CARTELLA_EDIFICI_INTERNA", tmp_path / "edifici")
    monkeypatch.setattr(C, "CARTELLA_TERRENO", tmp_path / "terreno")
    monkeypatch.setattr(C, "CARTELLA_DBSN", tmp_path / "dbsn")
    monkeypatch.setattr(T, "_dtm_cache", None)
    monkeypatch.setattr(T, "quote_copernicus", lambda punti: [20.0] * len(punti))
    EO._archivi_cache.update(mtime=None, archivi=[]); EO._celle_cache.clear()
    for k, v in {"EDIFICI_OSM": True, "EDIFICI_REGIONALI": True, "EDIFICI_DBSN": True, "LIDAR_PST": True, "EDIFICI_OSM_URL": [],
                 "TURNSTILE_SITEKEY": "", "TURNSTILE_SECRET": ""}.items():
        monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(EO.time, "sleep", lambda s: None)
    monkeypatch.setattr(EO, "_lavora_lidar", lambda *a: None); monkeypatch.setattr(EO, "_guarda_coda", lambda: None)
    EO._coda_lidar.clear(); EO._in_coda.clear(); EO._lavoratore[0] = None
    osm_subito(monkeypatch)
    P.limiti.clear()
    vuoto = b'<?xml version="1.0" encoding="UTF-8"?><osm version="0.6"></osm>'
    monkeypatch.setattr(S, "_scarica", lambda url, dati=None, timeout=None: httpx.Response(200, content=vuoto, headers={"content-type": "application/osm3s+xml"}))
    monkeypatch.setattr(S, "istanze_overpass", lambda: ["https://principale/api/interpreter"])
    wfs = []

    def finto_get(url, timeout=None, headers=None):              # WFS del Veneto: risponde con le sagome attorno al punto chiesto
        wfs.append(url)
        lo, la = SUSEGANA if len(wfs) and "bbox=" in url and float(url.split("bbox=")[1].split(",")[1]) > 5.06e6 else PADOVA
        return httpx.Response(200, json=_wfs_veneto(lo, la), headers={"content-type": "application/json"})
    monkeypatch.setattr(EO.httpx, "get", finto_get)
    (tmp_path / "dbsn").mkdir()
    f = tmp_path / "dbsn" / "PD.gpkg"
    DB.scrivi_gpkg(f, [{"geom": _q_in(*PADOVA, 30 * k, 0), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "05", "area": 400.0,
                        "quota_dbsn": None} for k in range(4)],
                   {"sigla": "PD", "regione": "veneto", "data_dbsn": "2025-07-28", "data_da": "pagina IGM"})
    DB.scrivi_indice(tmp_path / "dbsn")
    app = FastAPI()
    app.include_router(EO.router)
    yield TestClient(app), wfs, f
    P.limiti.clear()
    EO._coda_lidar.clear(); EO._in_coda.clear(); EO._lavoratore[0] = None


def test_d1_padova_dbsn_prima_delle_sagome_venete(veneto):
    c, wfs, _ = veneto
    assert EO.regionali_in_copia(*PADOVA, "x")                        # dentro una provincia DBSN il WFS non si conta
    d = c.get(f"/api/edifici/osm?lon={PADOVA[0]}&lat={PADOVA[1]}").json()
    assert d["sagome"]["regione"] == "DBSN" and wfs == []                                    # il WFS del Veneto non si chiama
    assert {f["properties"]["id"] for f in d["features"]} == {f"dbsn_PD-{i}" for i in range(1, 5)}
    assert d["lidar"]["stato"] == "in_arrivo" and DB.archivi(C.CARTELLA_DBSN)[0]["data_dbsn"] == "2025-07-28"


def test_d1_sagome_venete_fuori_dal_dbsn(veneto):
    c, wfs, _ = veneto
    assert not EO.regionali_in_copia(*SUSEGANA, "y")
    d = c.get(f"/api/edifici/osm?lon={SUSEGANA[0]}&lat={SUSEGANA[1]}").json()
    assert d["sagome"]["regione"] == "Veneto" and len(wfs) == 1 and "lidar" not in d
    assert {f["properties"]["id"] for f in d["features"]} == {"veneto_0", "veneto_1", "veneto_2"}


def test_d1_dbsn_illeggibile_sagome_venete(veneto):
    """Il GeoPackage della provincia c'è nell'indice ma non si legge (file rovinato): la rotta passa alle sagome venete."""
    c, wfs, f = veneto
    f.write_bytes(b"non sono un GeoPackage")
    d = c.get(f"/api/edifici/osm?lon={PADOVA[0]}&lat={PADOVA[1]}").json()
    assert d["sagome"]["regione"] == "Veneto" and len(wfs) == 1


def test_d1_dbsn_spento_sagome_venete(veneto, monkeypatch):
    c, wfs, _ = veneto
    monkeypatch.setattr(C, "EDIFICI_DBSN", False)
    d = c.get(f"/api/edifici/osm?lon={PADOVA[0]}&lat={PADOVA[1]}").json()
    assert d["sagome"]["regione"] == "Veneto" and len(wfs) == 1


def test_altezze_regionali_d2(client):
    """Tappa 2 (30/11/2026): colonne regionali nel GeoPackage (DBGT Lombardia, CC BY 4.0). D2 modificata (pomeriggio): dove
    c'è un'altezza regionale valida vale quella, anche se il LiDAR è più recente (regionale 2008 + LiDAR 2012 → regionale);
    la scheda riporta l'altra misura; licenza del corpo «ODbL 1.0; altezza CC BY 4.0 (Regione …)»."""
    from edifici3d import altezze_regionali as AR
    c, f = client
    _misura(f, {1: 12.0, 2: 14.0})                      # LiDAR 2012 sulle sagome 0 e 1
    AR.aggiungi_colonne(f)
    con = sqlite3.connect(f)
    reg = AR.REGIONI["lombardia"]
    for fid, h, anno in ((1, 10.5, 2015), (2, 13.0, 2008), (3, 7.5, 2008)):
        con.execute("UPDATE edifici SET h_regionale = ?, quota_regionale = 305, fonte_regionale = ?, anno_regionale = ?, "
                    "licenza_regionale = 'CC BY 4.0 (Regione Lombardia)', corpi_regionali = 1 WHERE fid = ?",
                    (h, reg["fonte"], anno, fid))
    con.commit(); con.close()
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    d = r.json()
    fs = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    a, b, s3 = fs["dbsn_CZ-1"], fs["dbsn_CZ-2"], fs["dbsn_CZ-3"]
    assert a["origine_altezza"] == "regionale" and a["gronda"] == 10.5 and a["anno_regionale"] == 2015
    assert a["altra_misura"] == {"origine": "pst_lidar", "altezza": 12.0, "anno": 2012}
    assert a["licenza"] == "ODbL 1.0; altezza CC BY 4.0 (Regione Lombardia)" and "osm_id" not in a
    assert a["attribuzione_altezza"] == reg["attribuzione"] and a["quota_terreno"] == 300               # quota LiDAR prima
    assert b["origine_altezza"] == "regionale" and b["gronda"] == 13.0 and b["anno_regionale"] == 2008   # anche se 2012 > 2008
    assert b["altra_misura"] == {"origine": "pst_lidar", "altezza": 14.0, "anno": 2012}
    assert s3["origine_altezza"] == "regionale" and s3["quota_terreno"] == 305 and "altra_misura" not in s3
    s = d["sagome"]
    assert s["altezze_regionali"] == 3 and s["altezze_lidar"] == 0 and s["altre_misure_lidar"] == 2 and "Regione" in s["testo"]
    assert d["lidar"]["stato"] == "fatto" and "gronda" in s["testo"]
    assert s["attribuzione_altezze_regionali"] == [reg["attribuzione"]]
    assert reg["attribuzione"] in d["attribuzione"] and "CC BY 4.0 (Regione Lombardia)" in d["licenza"]
    assert r.headers["x-licenza"] == "ODbL 1.0; CC BY 4.0 (Regione Lombardia); CC BY 4.0"


def test_sagome_dbsn_con_piu_date_di_volo(client):
    """07/12/2026: cella PST con più date di volo («100327 - 100328 - 160620»), misurata prima della colonna
    `periodo_volo`: nella scheda «voli 2010–2016», `anno_volo` = 2016, `lidar.fonti[].periodi` = ["2010–2016"]."""
    c, f = client
    _misura(f, {1: 12.0, 2: 14.0, 3: 10.0})
    con = sqlite3.connect(f)
    con.execute("UPDATE edifici SET anno_volo = 2010")
    con.execute("UPDATE celle_lidar SET data_volo = '100327 - 100328 - 160620', anno = 2010")
    con.commit(); con.close()
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    a = {x["properties"]["id"]: x["properties"] for x in d["features"]}["dbsn_CZ-1"]
    assert a["origine_altezza"] == "pst_lidar" and a["anno_volo"] == 2016 and a["periodo_volo"] == "2010–2016"
    assert a["qualita"] == "misurata (LiDAR PST, voli 2010–2016)" and "(voli 2010–2016)" in a["fonte_altezza"]
    assert d["lidar"]["fonti"][0]["periodi"] == ["2010–2016"] and d["lidar"]["fonti"][0]["anni"] == [2016]


def test_altezze_lidar_regionale(client):
    """(tappa 3) Sagome misurate da una fonte regionale del registro (`fonte_lidar` = tn_2014): origine `lidar_regionale`,
    licenza e attribuzione della Provincia di Trento, `lidar.fonti` con le fonti usate; le altre restano PST. (Il
    GeoPackage di prova è in Calabria: qui conta solo l'etichetta scritta da calcola_cella.)"""
    c, f = client
    _misura(f, {1: 12.0, 2: 14.0, 3: 10.0})
    DB.aggiorna_schema(f)
    con = sqlite3.connect(f)
    con.execute("UPDATE edifici SET fonte_lidar = 'tn_2014', anno_volo = 2014 WHERE fid IN (1, 2)")
    con.execute("UPDATE edifici SET fonte_lidar = 'pst' WHERE fid = 3")
    con.execute("UPDATE celle_lidar SET fonte = 'tn_2014,pst', fonti_provate = 'pst'")
    con.commit(); con.close()
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    d = r.json()
    fs = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    a = fs["dbsn_CZ-1"]
    assert a["origine_altezza"] == "lidar_regionale" and a["gronda"] == 12.0 and a["anno_volo"] == 2014
    assert a["licenza"] == "ODbL 1.0; altezza CC BY 4.0" and "Trento" in a["fonte_altezza"] and "2014" in a["fonte_altezza"]
    assert "Trento" in a["fonte_quota"] and a["fonte_lidar"] == "tn_2014"
    assert fs["dbsn_CZ-3"]["origine_altezza"] == "pst_lidar"
    assert fs["dbsn_CZ-5"]["origine_altezza"] == "lidar_vicini"                     # vicini: anche le misure regionali
    L = d["lidar"]
    assert L["stato"] == "fatto" and L["misurate"] == 3 and [x["id"] for x in L["fonti"]] == ["tn_2014", "pst"]
    assert L["fonti"][0]["anni"] == [2014] and "Provincia autonoma di Trento" in L["attribuzione"] and "Telerilevamento" in L["attribuzione"]
    assert "Trento" in d["sagome"]["testo"] and "Trento" in d["attribuzione"]
    assert r.headers["x-licenza"] == "ODbL 1.0; CC BY 4.0"


def test_fonte_nuova_rimette_in_coda(client, monkeypatch):
    """(tappa 3) Una cella calcolata col solo PST torna in coda se nel registro si accende una fonte che la copre (dopo
    LIDAR_PST_RIPROVA_ORE dal calcolo); una cella che ha già provato tutte le fonti no."""
    c, f = client
    _misura(f, {1: 12.0})                                       # celle «fatto» il 30/11 alle 8, senza fonti_provate (= pst)
    monkeypatch.setattr(C, "LIDAR_PST_RIPROVA_ORE", 0)
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert d["lidar"]["stato"] == "fatto" and not EO._coda_lidar         # nel registro vero qui c'è solo il PST
    nuova = {"id": "calabria_2025", "stato": "attiva", "priorita": 1}
    monkeypatch.setattr(EO.LM, "fonti_per_cella", lambda cella, registro=None: [nuova, {"id": "pst"}])
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert d["lidar"]["stato"] == "in_arrivo" and EO._coda_lidar
    assert d["lidar"]["fonti"][0]["id"] == "pst"                       # misure già fatte col PST: si dice quelle
    assert EO.fonti_nuove("1659_3890", {"fonti_provate": "calabria_2025,pst"}) == []
    monkeypatch.setattr(C, "LIDAR_PST_RIPROVA_ORE", 10 ** 6)             # calcolata da poco: si aspetta
    EO._coda_lidar.clear(); EO._in_coda.clear()
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert not EO._coda_lidar


def test_in_arrivo_con_la_fonte_prevista(client, monkeypatch):
    """(tappa 3) Celle in coda dove la prima fonte del registro è regionale: `lidar.fonti` e `nome` dicono quella (la pagina
    scrive «Le altezze misurate dal LiDAR della Provincia autonoma di Bolzano … in calcolo»), non il PST."""
    c, _ = client
    monkeypatch.setattr(EO.LM, "fonti_per_cella", lambda cella, registro=None: [EO.LM.fonte("bz_05"), EO.LM.fonte("pst")])
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert d["lidar"]["stato"] == "in_arrivo" and [x["id"] for x in d["lidar"]["fonti"]] == ["bz_05"]
    assert "Bolzano" in d["lidar"]["nome"] and d["lidar"]["licenza"] == "CC0 1.0"


def test_tetto_orario_separato_di_trento(monkeypatch):
    """(30/11/2026, decisione di Paolo) Le celle coperte dal LiDAR di Trento (`tn_2014`, ~110 MB per cella) hanno un tetto
    orario loro di 15 celle (`celle_ora` del registro), oltre a quello di tutte le misure; le altre celle restano al tetto
    di oggi (LIDAR_PST_TETTO_ORA)."""
    P.limiti.clear()
    monkeypatch.setattr(C, "LIDAR_PST_TETTO_ORA", 60)
    rovereto, cosenza = DB.nome_cella(11.0425, 45.8905), DB.nome_cella(16.25, 39.3)
    assert EO.tetti_lidar(rovereto) == [("lidar_pst", 60), ("lidar_tn_2014", 15)]
    assert EO.tetti_lidar(cosenza) == [("lidar_pst", 60)]
    assert [EO.tetto_lidar_pieno(rovereto) for _ in range(16)] == [""] * 15 + ["lidar_tn_2014"]
    assert P.usate_globali("lidar_tn_2014") == 15 and P.usate_globali("lidar_pst") == 15     # la sedicesima non conta
    assert all(EO.tetto_lidar_pieno(cosenza) == "" for _ in range(45))                        # fuori Trento: fino a 60
    assert EO.tetto_lidar_pieno(cosenza) == "lidar_pst" and EO.tetto_lidar_pieno(rovereto) == "lidar_pst"
    P.limiti.clear()


# ------------------------------------------------- (01/12/2026) OSM in sottofondo nelle province DBSN (prove di Paolo)
import threading   # noqa: E402
import time   # noqa: E402


@pytest.fixture()
def lento(client, monkeypatch):
    """Overpass simulato lento (fermo finché la prova non lo libera) e coda OSM vera."""
    monkeypatch.setattr(EO, "avvia_osm", ORIGINALE_AVVIA)
    via, chiamate = threading.Event(), []
    xml = _xml()

    def scarica(url, dati=None, timeout=None):
        chiamate.append(url)
        via.wait(20)
        return httpx.Response(200, content=xml, headers={"content-type": "application/osm3s+xml"})
    monkeypatch.setattr(S, "_scarica", scarica)
    yield client, via, chiamate
    via.set()
    _aspetta_coda()


def _aspetta_coda(s=10.0):
    t = time.monotonic()
    while (EO._osm_coda or EO._osm_in_coda) and time.monotonic() - t < s:
        time.sleep(0.02)


ORIGINALE_AVVIA = EO.avvia_osm


def test_dbsn_risponde_senza_aspettare_overpass(lento):
    (c, f), via, chiamate = lento
    t = time.monotonic()
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    assert time.monotonic() - t < 3 and r.status_code == 200, r.text                 # Overpass è ancora fermo
    d = r.json()
    assert d["sagome"]["regione"] == "DBSN" and len(d["features"]) == 6
    assert d["osm"]["stato"] == "in_arrivo" and d["osm"]["riprova_s"] > 0 and r.headers["cache-control"] == "no-store"
    p = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    assert p["dbsn_CZ-1"]["origine_altezza"] != "osm_height"                          # niente OSM per ora
    r2 = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")                               # stessa cella: niente doppioni
    assert r2.json()["osm"]["stato"] == "in_arrivo" and len(EO._osm_in_coda) == 1
    via.set()
    _aspetta_coda()
    assert len(chiamate) == 1 and EO.leggi_copia(EO.cella(LON, LAT)[2]) is not None
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()                        # la volta dopo: altezze OSM
    p = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    assert "osm" not in d and p["dbsn_CZ-1"]["origine_altezza"] == "osm_height" and p["dbsn_CZ-4"]["origine_altezza"] == "osm_piani"


def test_coda_osm_limitata_ed_errori(lento, monkeypatch):
    (c, f), via, _ = lento
    monkeypatch.setattr(EO, "OSM_CODA_MAX", 1)
    EO._osm_coda.append((0.0, 0.0, "altra")); EO._osm_in_coda.add("altra")         # coda già piena
    assert EO.avvia_osm(LON, LAT, "x") == "rimandato"
    EO._osm_coda.clear(); EO._osm_in_coda.clear()
    EO._osm_errori["y"] = time.monotonic()                                         # errore recente: non si riprova subito
    assert EO.avvia_osm(LON, LAT, "y") == "non_disponibile"


def test_coda_piena_risposta(lento, monkeypatch):
    (c, f), via, _ = lento
    monkeypatch.setattr(EO, "avvia_osm", lambda lo, la, nome: "rimandato")
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    d = r.json()
    assert d["osm"]["stato"] == "in_arrivo" and d["osm"]["coda_piena"] and d["osm"]["riprova_s"] == EO.OSM_RIPROVA_PIENA_S
    monkeypatch.setattr(EO, "avvia_osm", lambda lo, la, nome: "non_disponibile")
    r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
    assert r.json()["osm"]["stato"] == "non_disponibile" and "riprova_s" not in r.json()["osm"]
    assert r.headers["cache-control"] == "no-store"                                  # il LiDAR è ancora in arrivo


def test_dbsn_non_prende_il_turno(lento):
    """Il turno di Overpass occupato (un'altra cella in corso) non ferma la risposta DBSN."""
    (c, f), via, _ = lento
    assert EO._turno.acquire(timeout=1)
    try:
        t = time.monotonic()
        r = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}")
        assert r.status_code == 200 and time.monotonic() - t < 3 and r.json()["osm"]["stato"] == "in_arrivo"
    finally:
        EO._turno.release()


def test_fuori_dal_dbsn_si_aspetta_overpass(lento):
    """Fuori dalle province DBSN tutto come prima: la rotta aspetta Overpass e risponde con gli edifici OSM."""
    (c, f), via, chiamate = lento
    lon, lat = 12.0, 43.0                                                          # Umbria: nessun GeoPackage
    risultato = {}
    th = threading.Thread(target=lambda: risultato.update(r=c.get(f"/api/edifici/osm?lon={lon}&lat={lat}")))
    th.start()
    th.join(1.0)
    assert th.is_alive() and not EO._osm_coda                                       # aspetta Overpass, niente sottofondo
    via.set()
    th.join(10)
    d = risultato["r"].json()
    assert risultato["r"].status_code == 200 and "osm" not in d and "sagome" not in d and len(chiamate) == 1


def test_intestazione_licenza_iride_latin1():
    """(10/12/2026 sera) Licenza IRIDE col trattino lungo nell'intestazione X-Licenza: prima 500 (UnicodeEncodeError)."""
    from servizio import edifici_osm as E
    lic = "ODbL 1.0; altezza Licenza d'uso IRIDE dell'ASI – prodotto derivato (art. 10); CC BY 4.0"
    h = E.intestazione_latin1(lic)
    h.encode("latin-1")
    assert h == "ODbL 1.0; altezza Licenza d'uso IRIDE dell'ASI - prodotto derivato (art. 10); CC BY 4.0"
    r = E._rispondi({"type": "FeatureCollection", "features": [], "quote_dtm": True,
                     "sagome": {"licenza": "ODbL 1.0", "altezze_lidar": 1, "licenze_altezze": [lic.split("altezza ")[1].split(";")[0]]}})
    assert r.status_code == 200 and "IRIDE" in r.headers["x-licenza"]


def test_piani_di_ogni_corpo(client, monkeypatch):
    """(10/12/2026) Ogni corpo ha `piani` = {n, interpiano, piano_terra, fonte, motivo} (edifici3d/piani.py): LiDAR p90 −
    1,5 m, OSM building:levels prima della stima, capannone un piano; con `dbsn-piani` la sezione ISTAT 2011 e il
    controllo ISTAT della provincia: l'interpiano della sezione scritto nel GeoPackage conta solo a calibrazione accesa."""
    c, f = client
    _misura(f, {1: 12.0, 2: 14.0, 3: 10.0})
    from edifici3d import piani as PI
    PI.aggiungi_colonne(f)
    con = sqlite3.connect(f)
    con.execute("UPDATE edifici SET sez_istat = '0790230000004', interpiano_stima = 3.0, piani_stima = 4 WHERE fid = 2")
    con.execute("INSERT OR REPLACE INTO info VALUES ('piani_istat', ?)",
                (json.dumps({"versione": PI.regole()["versione"], "sezioni_controllate": 10, "sezioni_vicine_istat": 7}),))
    con.commit(); con.close()
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    fs = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    assert all(set(p["piani"]) == {"n", "interpiano", "piano_terra", "fonte", "motivo"} for p in fs.values())
    assert all("_interpiano_istat" not in p for p in fs.values())
    a = fs["dbsn_CZ-1"]["piani"]                    # LiDAR 12 m → gronda 10,5 m → 3 piani
    assert a["n"] == 3 and a["interpiano"] == 3.5 and "90° percentile − 1,5 m" in a["fonte"] and a["motivo"] is None
    b = fs["dbsn_CZ-2"]                              # 14 − 1,5 = 12,5 m → 3 piani (4 con i 3 m della sezione, ignorati)
    assert b["sez_istat"] == "0790230000004"
    assert b["piani"]["n"] == 3 and b["piani"]["interpiano"] == 3.5 and "ISTAT" not in b["piani"]["fonte"]
    assert fs["dbsn_CZ-3"]["piani"]["n"] == 1 and fs["dbsn_CZ-3"]["piani"]["motivo"].startswith("uso produttivo")
    o = fs["dbsn_CZ-4"]["piani"]                     # building:levels = 3 da OSM
    assert o["n"] == 3 and o["fonte"].startswith("OpenStreetMap building:levels") and o["interpiano"] == 3.4
    k = d["piani_istat"]
    assert (k["ruolo"], k["province"], k["sezioni_controllate"], k["sezioni_vicine"]) == ("controllo", "CZ", 10, 7), k
    assert "ISTAT, Censimento 2011" in k["attribuzione"] and "_controllo_istat" not in d
    # interruttore acceso: torna l'interpiano della sezione, con l'attribuzione ISTAT
    acceso = copy.deepcopy(PI.regole()); acceso["calibrazione"]["attiva"] = True
    with monkeypatch.context() as m:
        m.setattr(PI, "regole", lambda file=None: acceso)
        d2 = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    b2 = {x["properties"]["id"]: x["properties"] for x in d2["features"]}["dbsn_CZ-2"]["piani"]
    assert b2["n"] == 4 and "sezione ISTAT 2011" in b2["fonte"] and d2["piani_istat"]["corpi"] == 1
    assert "ISTAT, Censimento 2011" in d2["attribuzione"]
    # uguale alla funzione del sito per gli stessi corpi (la pagina la usa dove il server non manda i piani)
    assert PI.piani_corpo({k: v for k, v in fs["dbsn_CZ-5"].items() if k != "piani"})["piani"] == fs["dbsn_CZ-5"]["piani"]["n"]


def test_piani_senza_modulo(client, monkeypatch):
    """Senza edifici3d.piani nell'immagine la risposta resta com'era (la pagina stima da sé) e la chiave interna sparisce."""
    c, f = client
    _misura(f, {1: 12.0})
    monkeypatch.setattr(EO, "PI", None)
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    assert all(not isinstance(x["properties"].get("piani"), dict) for x in d["features"]) and "piani_istat" not in d


def test_coda_bloccata_riparte(monkeypatch):
    """(11/12/2026) Protezione della coda: una cella in lavoro da più di LIDAR_PST_LAVORO_MAX_S fa ripartire la coda con
    un filo nuovo (generazione nuova), la cella bloccata esce dalla coda e non si riprova subito."""
    avviati = []
    monkeypatch.setattr(EO, "_avvia_lavoratore", lambda: avviati.append(EO._generazione[0]))
    monkeypatch.setattr(C, "LIDAR_PST_LAVORO_MAX_S", 900)
    EO._in_lavoro.clear(); EO._bloccate.clear(); EO._in_coda.clear()
    k = ("/dati/dbsn/PD.gpkg", "1186_4540")
    EO._in_coda.add(k)
    EO._in_lavoro.update(file=Path(k[0]), cella=k[1], dal=1000.0, gen=EO._generazione[0])
    g0 = EO._generazione[0]
    assert EO.controlla_coda_lidar(adesso=1000.0 + 600) == ""          # 10 minuti: ancora al lavoro
    assert EO._generazione[0] == g0 and not avviati
    assert EO.controlla_coda_lidar(adesso=1000.0 + 901) == "1186_4540"  # oltre 15 minuti: bloccata
    assert EO._generazione[0] == g0 + 1 and avviati == [g0 + 1]
    assert k not in EO._in_coda and k in EO._bloccate and not EO._in_lavoro
    EO._bloccate.clear()


def test_cella_bloccata_non_torna_subito_in_coda(client, monkeypatch):
    c, f = client
    import sqlite3 as sq
    con = sq.connect(f)
    cella = con.execute("SELECT DISTINCT cella FROM edifici WHERE cella IS NOT NULL").fetchone()[0]
    con.close()
    EO.accoda_lidar(f, [cella])
    assert (str(f), cella) in EO._in_coda                               # senza blocco: in coda
    EO._coda_lidar.clear(); EO._in_coda.clear()
    EO._bloccate[(str(f), cella)] = EO.time.time()
    try:
        EO.accoda_lidar(f, [cella])
        assert (str(f), cella) not in EO._in_coda
    finally:
        EO._bloccate.clear()


def test_altezze_mase_2003_dopo_il_lidar(client):
    """31/12/2026 (Paolo): edificato 2003 dei capoluoghi solo dove mancano DB regionale e LiDAR, prima di OSM; anno, avviso,
    licenza e attribuzione nella risposta."""
    c, f = client
    _misura(f, {1: 12.0})
    con = sqlite3.connect(f)
    con.execute("ALTER TABLE edifici ADD COLUMN h_mase REAL")
    con.execute("UPDATE edifici SET h_mase = 8.5 WHERE fid IN (1, 4)")               # 1 ha il LiDAR, 4 ha i piani OSM
    con.commit(); con.close()
    d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
    p = {x["properties"]["id"]: x["properties"] for x in d["features"]}
    a, b = p["dbsn_CZ-1"], p["dbsn_CZ-4"]
    assert a["origine_altezza"] == "pst_lidar" and a["gronda"] == 12.0
    assert b["origine_altezza"] == "mase_2003" and b["gronda"] == 8.5 and b["anno_altezza"] == 2003 and "osm_id" not in b
    assert b["licenza"] == "ODbL 1.0; altezza CC BY 4.0" and "può essere cambiato" in b["fonte_altezza"]
    assert d["altezze"]["mase_2003"] == 1 and d["sagome"]["altezze_mase_2003"] == 1 and "2003" in d["sagome"]["testo"]
    assert "2003" in d["attribuzione"] and "2003" in d["nota"] and "2003" in d["licenza"]


def test_tetti_stimati_nella_rotta_e_interruttore(client, monkeypatch):
    """(31/12/2026) Falde stimate da ortofoto e LiDAR: la rotta dà origine, fiducia, fonte della pendenza e foto, senza il ricordo
    di com'era; con TETTI_STIMATI=false la stessa cella torna al tetto piano di prima, senza ricalcoli."""
    import json
    c, f = client
    _misura(f, {1: 12.0})
    q = [[LON, LAT], [LON + 1e-4, LAT], [LON, LAT + 1e-4], [LON, LAT]]
    pz = lambda g: {"forma": "una_falda", "gronda": g, "colmo": g + 2, "pendenza": 20.0, "azimut": 180.0, "qualita": "stimata", "rmse": 0.6,  # noqa: E731
                    "stima": True, "fiducia": 0.8, "pendenza_da": "LiDAR", "gruppo": 1, "anello": q,
                    "falde": [{"anello": [[*p, g] for p in q], "pendenza": 20.0, "orientamento": 180.0, "pendenza_da": "LiDAR"}]}
    prima = {"forma": "piano", "gronda": 10.0, "colmo": 10.0, "pendenza": 0.0, "motivo": "forma non riconosciuta", "qualita": "bassa",
             "anello": q, "falde": [{"anello": [[*p, 10.0] for p in q], "pendenza": 0.0, "orientamento": None}], "gruppo": 1, "area": 60.0}
    t = {"forma": "composto", "gronda": 9.0, "colmo": 11.5, "falde": pz(9.0)["falde"], "pezzi": [pz(9.0), pz(9.5)], "fonte": "pst", "anno": 2012,
         "stimato": {"pezzi": 1, "parti": 2, "origine": "tetto stimato da ortofoto e LiDAR", "fiducia": 0.8, "pendenza_da": "LiDAR",
                     "foto": {"fonte": "agea", "anno": "2024"}}, "senza_stima": [prima]}
    con = sqlite3.connect(f)
    con.execute("UPDATE edifici SET tetto = ? WHERE fid = 1", (json.dumps(t),))
    con.commit(); con.close()

    def leggi():
        d = c.get(f"/api/edifici/osm?lon={LON}&lat={LAT}").json()
        return next(x["properties"] for x in d["features"] if x["properties"].get("tetto") and x["properties"]["id"] == "dbsn_CZ-1")
    monkeypatch.setenv("TETTI_STIMATI", "true")
    p = leggi()
    assert p["tetto"]["stimato"]["fiducia"] == 0.8 and p["tetto"]["stimato"]["foto"]["anno"] == "2024" and p["gronda"] == 9.0
    assert "senza_stima" not in p["tetto"] and len(p["tetto"]["pezzi"]) == 2
    monkeypatch.setenv("TETTI_STIMATI", "false")
    p = leggi()
    assert p["tetto"]["forma"] == "piano" and p["tetto"]["motivo"] == "forma non riconosciuta" and p["gronda"] == 10.0
    assert "stimato" not in p["tetto"] and "pezzi" not in p["tetto"] and EO.foto_tetti() is None
    monkeypatch.delenv("TETTI_STIMATI")
    assert EO.foto_tetti() is None                                # spenti in partenza (31/12/2026)
    monkeypatch.setenv("TETTI_STIMATI", "true")
    assert callable(EO.foto_tetti())


def test_prova_tetti_su_una_copia(client, tmp_path):
    """Il comando della prova sul server lavora su un GeoPackage nuovo con le sole sagome della cella."""
    from servizio import prova_tetti as PT
    _c, f = client
    _misura(f, {1: 12.0})
    con = sqlite3.connect(f)
    cella = con.execute("SELECT cella FROM edifici WHERE fid = 1").fetchone()[0]
    prima = con.execute("SELECT count(*), sum(h_lidar) FROM edifici").fetchone()
    con.close()
    n = PT.cella_in_prova(f, cella, tmp_path / "prova.gpkg")
    e = DB.sagome(tmp_path / "prova.gpkg", [cella])
    assert n == len(e) > 0 and all(x["h_lidar"] is None for x in e)
    con = sqlite3.connect(f)
    assert con.execute("SELECT count(*), sum(h_lidar) FROM edifici").fetchone() == prima
    con.close()
    assert PT.riassunto([{"forma": "piano", "falde": [{}], "nota": "x"}])["pezzi piani con la nota"] == 1
