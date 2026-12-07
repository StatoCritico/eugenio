"""DBSN dell'IGM in GeoPackage e LiDAR PST sul momento (30/11/2026, edifici3d/dbsn.py), senza rete: GeoPackage scritto e
riletto (anche da GDAL, se c'è), celle della griglia del PST, altezze da DTM e DSM sintetici, scaricamento dal servizio
del MASE simulato (richiesta, notifica SSE, file), raster cancellati dopo il calcolo. La prova dal vivo (Rimini,
riquadro D44051256_0101, 1.812 sagome, 435 altezze, volo 2008, 35 s) è in AGGIORNAMENTO_2026-11-30.md.
"""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("shapely")
from shapely.geometry import box  # noqa: E402

from edifici3d import dbsn as DB  # noqa: E402

LON, LAT = 16.5945, 38.9055            # Catanzaro (cella 1659_3890)


def _quadrato(dx_m, dy_m, lato_m=20.0, lon=LON, lat=LAT):
    kx, ky = 111320 * np.cos(np.radians(lat)), 110574
    x, y = lon + dx_m / kx, lat + dy_m / ky
    return box(x, y, x + lato_m / kx, y + lato_m / ky)


def _gpkg(tmp_path, n=4):
    righe = [{"geom": _quadrato(40 * k, 0), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 400.0,
              "quota_dbsn": 300.0 + k if k else None} for k in range(n)]
    f = tmp_path / "CZ.gpkg"
    info = DB.scrivi_gpkg(f, righe, {"sigla": "CZ", "regione": "calabria", "data_dbsn": DB.DATA_DBSN})
    DB.scrivi_indice(tmp_path)
    return f, info


def test_celle_e_anni():
    assert DB.nome_cella(12.565, 44.058) == "1256_4405"           # griglia del PST: riquadro D44051256 (12,56–12,57 E)
    assert DB.centro_cella("1256_4405") == pytest.approx((12.565, 44.055))
    assert DB.anno_volo("080213 - 080610") == 2008 and DB.anno_volo(" ") is None
    assert set(DB.celle_attorno(12.565, 44.055, 400)) >= {"1256_4405"} and len(DB.celle_attorno(12.565, 44.055, 400)) <= 9
    assert DB.regione_di("CZ") == "calabria" and DB.regione_di("RN") == "emilia_romagna" and DB.regione_di("SM") is None


def test_anni_del_volo_con_piu_date():
    """07/12/2026 (decisione di Paolo): cella PST con più date di volo → `anno_volo` = la più recente (per i confronti),
    `periodo_volo` = tutte, come intervallo; una sola data o più date dello stesso anno → l'anno solo."""
    assert DB.anno_volo("100327 - 100328 - 160620") == 2016 and DB.periodo_volo("100327 - 100328 - 160620") == "2010–2016"
    assert DB.anno_volo("120705") == 2012 and DB.periodo_volo("120705") == "2012"
    assert DB.periodo_volo("080213 - 080610") == "2008" and DB.periodo_volo(None) is None and DB.periodo_volo(" ") is None
    assert DB.testo_volo("2010–2016") == "voli 2010–2016" and DB.testo_volo("2012") == "volo 2012"


def _riga_pst(**k):
    return {"fid": 1, "h_lidar": 11.0, "anno_volo": 2016, "pixel_lidar": 200, "quota_lidar": 80.0, "quota_dbsn": None,
            "fonte_lidar": "pst", **k}


def test_proprieta_con_piu_date_di_volo():
    p = DB.proprieta_altezza(_riga_pst(periodo_volo="2010–2016"))
    assert p["anno_volo"] == 2016 and p["periodo_volo"] == "2010–2016"
    assert p["qualita"] == "misurata (LiDAR PST, voli 2010–2016)" and "(voli 2010–2016)" in p["fonte_altezza"]
    p = DB.proprieta_altezza(_riga_pst(anno_volo=2012, periodo_volo=None))          # una data (o riga di prima)
    assert p["periodo_volo"] == "2012" and p["qualita"] == "misurata (LiDAR PST, volo 2012)"


def test_periodo_dalle_celle_per_i_geopackage_di_prima(tmp_path):
    """GeoPackage misurati prima del 07/12/2026 (senza la colonna `periodo_volo`, anno = prima data): gli anni si
    rileggono da `celle_lidar.data_volo` quando la cella è del solo PST; il file non cambia."""
    f, _ = _gpkg(tmp_path)
    cella = DB.nome_cella(LON, LAT)
    con = sqlite3.connect(f)
    con.execute("UPDATE edifici SET h_lidar = 11, quota_lidar = 250, pixel_lidar = 300, anno_volo = 2010")
    con.execute("INSERT INTO celle_lidar (cella, stato, data_volo, anno, quando) VALUES (?, 'fatto', ?, 2010, 'x')",
                (cella, "100327 - 100328 - 160620"))
    con.commit(); con.close()
    eds = DB.sagome(f, [cella])
    assert all(e["periodo_volo"] == "2010–2016" and e["anno_volo"] == 2016 for e in eds)
    assert DB.proprieta_altezza(eds[0])["qualita"] == "misurata (LiDAR PST, voli 2010–2016)"
    con = sqlite3.connect(f)
    assert "periodo_volo" not in [r[1] for r in con.execute("PRAGMA table_info(edifici)")]
    con.close()
    DB.aggiorna_schema(f)                                   # cella di una fonte regionale: data_volo non è del PST
    con = sqlite3.connect(f)
    con.execute("UPDATE celle_lidar SET fonte = 'tn_2014,pst'")
    con.commit(); con.close()
    assert all(e["periodo_volo"] is None and e["anno_volo"] == 2010 for e in DB.sagome(f, [cella]))


def test_gpkg_scritto_e_riletto(tmp_path):
    f, info = _gpkg(tmp_path)
    assert info["edifici"] == 4 and info["riquadro"][0] == pytest.approx(LON, abs=1e-6)
    con = sqlite3.connect(f)
    assert con.execute("PRAGMA application_id").fetchone()[0] == 1196444487
    assert con.execute("SELECT table_name, data_type, srs_id FROM gpkg_contents").fetchall() == [("edifici", "features", 4326)]
    con.close()
    eds = DB.sagome(f, [DB.nome_cella(LON + 0.0001, LAT + 0.0001)])
    assert len(eds) == 4 and eds[0]["geom"].equals_exact(_quadrato(0, 0), 1e-9) and eds[0]["edi_uso"] == "01"
    assert eds[1]["quota_dbsn"] == 301.0 and eds[0]["quota_dbsn"] is None
    # riquadro: solo le sagome dentro
    assert len(DB.sagome(f, [eds[0]["cella"]], (LON - 0.001, LAT - 0.001, LON + 0.0003, LAT + 0.001))) == 1
    v = DB.archivi(tmp_path)
    assert [x["sigla"] for x in v] == ["CZ"] and v[0]["edifici"] == 4 and v[0]["file"] == f
    pyogrio = pytest.importorskip("pyogrio")
    assert pyogrio.read_info(f, layer="edifici")["features"] == 4      # GeoPackage valido anche per GDAL


def _raster(path, valori, lon0, lat0):
    import rasterio
    from rasterio.transform import from_origin
    with rasterio.open(path, "w", driver="GTiff", width=1000, height=1000, count=1, dtype="float32", crs="EPSG:4326",
                       transform=from_origin(lon0, lat0 + 0.01, 1e-5, 1e-5), nodata=-9999) as d:
        d.write(valori.astype("float32"), 1)


def test_misura_altezze(tmp_path):
    pytest.importorskip("rasterio")
    f, _ = _gpkg(tmp_path)
    eds = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    lon0, lat0 = 16.59, 38.90
    dtm = np.full((1000, 1000), 250.0)
    dsm = dtm.copy()
    from rasterio.transform import rowcol, from_origin
    tr = from_origin(lon0, lat0 + 0.01, 1e-5, 1e-5)
    for k, h in [(0, 12.0), (1, 1.0), (2, 9.0)]:          # 1: troppo basso (edificio dopo il volo); 3: senza DSM
        x0, y0, x1, y1 = eds[k]["geom"].bounds
        r0, c0 = rowcol(tr, x0, y1); r1, c1 = rowcol(tr, x1, y0)
        dsm[r0:r1, c0:c1] = 250.0 + h
    x0, y0, x1, y1 = eds[3]["geom"].bounds
    r0, c0 = rowcol(tr, x0, y1); r1, c1 = rowcol(tr, x1, y0)
    dsm[r0:r1, c0:c1] = -9999
    _raster(tmp_path / "dtm.tif", dtm, lon0, lat0)
    _raster(tmp_path / "dsm.tif", dsm, lon0, lat0)
    m = DB.misura(tmp_path / "dtm.tif", tmp_path / "dsm.tif", eds)
    assert m[eds[0]["fid"]]["h"] == 12.0 and m[eds[0]["fid"]]["quota"] == 250.0 and m[eds[0]["fid"]]["pixel"] > 100
    assert m[eds[1]["fid"]]["h"] is None and m[eds[2]["fid"]]["h"] == 9.0
    assert eds[3]["fid"] not in m                           # nessun pixel valido


def _zip_tif(tmp_path, nome, valori):
    _raster(tmp_path / nome, valori, 16.59, 38.90)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.write(tmp_path / nome, nome)
        z.writestr("quadro_unione/quadro.shp", b"x")
        z.writestr("../fuori.tif", b"no")                   # nomi pericolosi ignorati
    (tmp_path / nome).unlink()
    return b.getvalue()


@pytest.mark.parametrize("data, anno, periodo, testo", [
    ("120705", 2012, "2012", "volo 2012"),
    ("100327 - 100328 - 160620", 2016, "2010–2016", "voli 2010–2016"),          # 07/12/2026: più date di volo
])
def test_calcola_cella_dal_servizio_simulato(tmp_path, data, anno, periodo, testo):
    pytest.importorskip("rasterio")
    httpx = pytest.importorskip("httpx")
    f, _ = _gpkg(tmp_path)
    eds = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    dtm = np.full((1000, 1000), 250.0)
    dsm = dtm.copy()
    from rasterio.transform import rowcol, from_origin
    tr = from_origin(16.59, 38.91, 1e-5, 1e-5)
    for e in eds:
        x0, y0, x1, y1 = e["geom"].bounds
        r0, c0 = rowcol(tr, x0, y1); r1, c1 = rowcol(tr, x1, y0)
        dsm[r0:r1, c0:c1] = 265.0
    zips = {"dtm_1x1": _zip_tif(tmp_path, "calabria_204_D38901659_0101_DTM.tiff", dtm),
            "dsm_first_1x1": _zip_tif(tmp_path, "calabria_204_D38901659_0101_DSMFirst.tiff", dsm)}
    visti = []

    def gestisci(req: httpx.Request):
        visti.append(f"{req.method} {req.url.path}")
        if req.url.path.endswith("/FeatureServer/2/query"):
            return httpx.Response(200, json={"features": [{"attributes": {"fid": 9, "tavola": "D38901659_0101", "regione": "Calabria",
                                                                            "contratto": "204", "data": data}}]})
        if req.method == "POST" and req.url.path.endswith("/downloads"):
            layer = json.loads(req.content)["layer"]
            return httpx.Response(202, json={"idSessione": layer, "reason": "OK", "numberOfUrl": 1})
        if req.url.path.endswith("/events"):
            sid = req.url.path.split("/")[-2]
            corpo = ("event: notification\ndata: " + json.dumps({"idSessione": sid, "url": f"http://mase-api-gateway.priv/api/v1/downloads/{sid}/file/1",
                                                                  "reason": "METADATA_WARNING"}) + "\n\nevent: end\ndata: \n\n")
            return httpx.Response(200, text=corpo, headers={"content-type": "text/event-stream"})
        if "/file/" in req.url.path:
            assert req.url.host == "sim.mase.gov.it" and req.url.path.startswith("/core/api/esri/api/v1/downloads/")
            return httpx.Response(200, content=zips[req.url.path.split("/")[-3]])
        if req.url.path.endswith("/ack"):
            return httpx.Response(200)
        return httpx.Response(404)
    cl = httpx.Client(transport=httpx.MockTransport(gestisci))
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    r = DB.calcola_cella(f, DB.nome_cella(LON, LAT), tmp, cl)
    assert r["stato"] == "fatto" and r["anno"] == anno and r["con_altezza"] == 4 and r["tavola"] == "D38901659_0101"
    assert r["data_volo"] == data
    assert not list(tmp.iterdir())                           # raster cancellati
    eds = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    assert all(e["h_lidar"] == 15.0 and e["quota_lidar"] == 250.0 and e["anno_volo"] == anno for e in eds)
    assert all(e["periodo_volo"] == periodo for e in eds)                      # colonna scritta nel GeoPackage
    p = DB.proprieta_altezza(eds[0])
    assert p["origine_altezza"] == "pst_lidar" and f"({testo})" in p["fonte_altezza"] and p["quota_terreno"] == 250.0
    assert p["periodo_volo"] == periodo and p["anno_volo"] == anno
    assert DB.stato_celle(f, [DB.nome_cella(LON, LAT)])[DB.nome_cella(LON, LAT)]["stato"] == "fatto"
    assert sum(1 for v in visti if v.endswith("/ack")) == 2


def test_cella_senza_lidar(tmp_path):
    httpx = pytest.importorskip("httpx")
    f, _ = _gpkg(tmp_path)
    cl = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"features": []})))
    r = DB.calcola_cella(f, DB.nome_cella(LON, LAT), tmp_path, cl)
    assert r["stato"] == "non_disponibile" and r["edifici"] == 4


def test_url_pubblico():
    assert DB.url_pubblico("http://mase-api-gateway.apps.dxap-prod.ocp.mase.priv/api/v1/downloads/ab/file/7") == \
        "https://sim.mase.gov.it/core/api/esri/api/v1/downloads/ab/file/7"
    u = "https://sim.mase.gov.it/core/api/esri/api/v1/downloads/ab/file/7"
    assert DB.url_pubblico(u) == u


def test_vicini_lidar():
    fs = []
    for k in range(4):
        g = _quadrato(30 * k, 0)
        p = {"origine_altezza": "pst_lidar", "gronda": 10.0 + k} if k < 3 else {"origine_altezza": "fissa", "gronda": 9.0}
        fs.append({"geometry": g.__geo_interface__, "properties": p})
    assert DB.altezze_da_vicini_lidar(fs) == 1
    assert fs[3]["properties"]["origine_altezza"] == "lidar_vicini" and fs[3]["properties"]["gronda"] == 11.0


def test_vicini_misurati_anche_regionali():
    """30/11/2026 (riunione delle tappe): `lidar_vicini` usa anche le sagome con l'altezza del DB regionale e del LiDAR delle
    Province; le loro origini non diventano «fissa» per i vicini DBTR (osm_campione.ORIGINI_ALTRE)."""
    from edifici3d import osm_campione as OC
    fs = []
    for k, o in enumerate(("regionale", "lidar_regionale", "regionale", "fissa")):
        fs.append({"geometry": _quadrato(30 * k, 0).__geo_interface__, "properties": {"origine_altezza": o, "gronda": 8.0 + k}})
    assert DB.altezze_da_vicini_lidar(fs) == 1
    p = fs[3]["properties"]
    assert p["origine_altezza"] == "lidar_vicini" and p["gronda"] == 9.0 and "DB regionale" in p["fonte_altezza"]
    assert [OC.origine_altezza(f["properties"]) for f in fs[:2]] == ["regionale", "lidar_regionale"]


def test_righe_dal_geodatabase_senza_geopandas(tmp_path, monkeypatch):
    """30/11/2026: sul server l'immagine della fase 10 non ha geopandas («geopandas is required to use
    pyogrio.read_dataframe()»): `righe_gdb` legge con `pyogrio.raw` e non deve importare geopandas né pyarrow."""
    pyogrio = pytest.importorskip("pyogrio")
    import builtins
    import shapely
    from pyogrio.raw import write
    g = [shapely.to_wkb(shapely.Polygon([(7400000, 4310000, 250), (7400020, 4310000, 250), (7400020, 4310020, 250), (7400000, 4310020, 250)])),
         shapely.to_wkb(shapely.Polygon([(7400100, 4310000, 0), (7400101, 4310000, 0), (7400101, 4310001, 0)]))]          # sotto 4 m²: scartata
    f = tmp_path / "Prova_dbsn.gdb"
    write(f, np.array(g, dtype=object), [np.array(["01", "08"], dtype=object), np.array(["01", "01"], dtype=object),
                                         np.array(["04", "02"], dtype=object)],
          fields=["edifc_uso", "edifc_ty", "meta_ist"], layer="edifc", driver="OpenFileGDB", crs="EPSG:7794",
          geometry_type="Polygon Z")
    vero = builtins.__import__

    def senza(nome, *a, **k):
        if nome.split(".")[0] in ("geopandas", "pyarrow"):
            raise ImportError(nome)
        return vero(nome, *a, **k)
    monkeypatch.setattr(builtins, "__import__", senza)
    righe = list(DB.righe_gdb(f))
    assert len(righe) == 1 and righe[0]["edi_uso"] == "01" and righe[0]["fonte_dbsn"] == "04" and righe[0]["quota_dbsn"] == 250.0
    assert righe[0]["area"] == 400.0 and 16 < righe[0]["geom"].centroid.x < 17 and 38 < righe[0]["geom"].centroid.y < 39.5


# ------------------------------------------------------------------ tappa 1 (30/11/2026): tutte le province, date dall'IGM
CAMPIONE = Path(__file__).with_name("dbsn_pagina_igm_campione.html")
LAZIO = {"FR", "LT", "RI", "RM", "VT"}


def test_province_complete():
    sigle = [s for ps in DB.PROVINCE.values() for s in ps]
    assert len(sigle) == 107 and len(set(sigle)) == 107 and all(DB.SIGLA.match(s) for s in sigle)
    assert "SMR" not in sigle and DB.PROVINCE["sardegna"] == ["CA", "NU", "OR", "SS", "SU"]
    assert len(DB.PROVINCE) == 21 and set(DB.DATE_NOTE) == set(sigle)       # 19 regioni + Bolzano e Trento
    assert {s for s, d in DB.DATE_NOTE.items() if d == "2025-09-02"} == LAZIO
    # le sigle coincidono con quelle della pagina dell'IGM (estratto del 30/11/2026)
    assert set(DB.date_da_pagina(CAMPIONE.read_text(encoding="utf-8"))) == set(sigle)


def test_date_dalla_pagina_igm():
    d = DB.date_da_pagina(CAMPIONE.read_text(encoding="utf-8"))
    assert len(d) == 107 and "SMR" not in d and "Lazio" not in d                  # zip regionali e San Marino scartati
    assert {s for s, v in d.items() if v == "2025-09-02"} == LAZIO and d["CZ"] == d["BO"] == "2025-07-28"
    # una sigla con due edizioni: vale la più recente
    t = ('<a href="/porta-magna/data/dbsn/PD_dbsn_2025-07-28.zip">PD</a>'
         '<a href="https://x/porta-magna/data/dbsn/PD_dbsn_2026-03-01.zip">PD</a>')
    assert DB.date_da_pagina(t) == {"PD": "2026-03-01"}


def test_date_province_dalla_pagina_e_ripiego(monkeypatch, caplog):
    httpx = pytest.importorskip("httpx")
    monkeypatch.setattr(DB.time, "sleep", lambda s: None)
    testo = CAMPIONE.read_text(encoding="utf-8").replace("RM_dbsn_2025-09-02", "RM_dbsn_2026-01-15")
    chiamate = []

    def pagina(req):
        chiamate.append(str(req.url))
        if len(chiamate) == 1:                                   # la prima volta l'IGM chiude la connessione
            raise httpx.ConnectError("Connection reset by peer", request=req)
        return httpx.Response(200, text=testo)
    with httpx.Client(transport=httpx.MockTransport(pagina)) as c:
        d, da = DB.date_province(client=c)
    assert da == "pagina IGM" and len(chiamate) == 2 and d["RM"] == "2026-01-15" and d["FR"] == "2025-09-02" and len(d) == 107
    caplog.clear()
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(503))) as c:
        d, da = DB.date_province(client=c)
    assert da == "tabella nota" and d == DB.DATE_NOTE and "pagina dei download dell'IGM non letta" in caplog.text
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text="<html>nuova grafica</html>"))) as c:
        assert DB.date_province(client=c)[1] == "tabella nota"


def test_sigle_delle_regioni():
    assert len(DB.sigle_delle_regioni("tutte")) == 107
    assert DB.sigle_delle_regioni("Emilia-Romagna") == DB.PROVINCE["emilia_romagna"]
    assert DB.sigle_delle_regioni("trentino_alto_adige, valle d'aosta") == ["BZ", "TN", "AO"]
    assert DB.sigle_delle_regioni("calabria,calabria") == DB.PROVINCE["calabria"]
    with pytest.raises(ValueError):
        DB.sigle_delle_regioni("padania")


def _zip_finto(url, dest, timeout=0):
    with zipfile.ZipFile(dest, "w") as z:
        z.writestr("Prova.gdb/a00000001.gdbtable", b"x")
    return dest


def test_prepara_scrive_la_data_in_info_e_indice(tmp_path, monkeypatch):
    visti = []
    monkeypatch.setattr(DB, "_scarica", lambda url, dest, timeout=0: visti.append(url) or _zip_finto(url, dest))
    monkeypatch.setattr(DB, "righe_gdb", lambda gdb: iter([{"geom": _quadrato(0, 0), "area": 400.0}]))
    esito = DB.prepara("rm", tmp_path / "lavoro", tmp_path / "dbsn", "2025-09-02", data_da="pagina IGM")
    assert esito["sigla"] == "RM" and esito["data_dbsn"] == "2025-09-02" and esito["edifici"] == 1
    assert visti == ["https://igmi.esercito.difesa.it/porta-magna/data/dbsn/RM_dbsn_2025-09-02.zip"]
    i = DB.leggi_info(tmp_path / "dbsn" / "RM.gpkg")
    assert i["data_dbsn"] == "2025-09-02" and i["data_da"] == "pagina IGM" and i["regione"] == "lazio"
    v = json.loads((tmp_path / "dbsn" / "indice.json").read_text(encoding="utf-8"))["province"]
    assert v[0]["sigla"] == "RM" and v[0]["data_dbsn"] == "2025-09-02" and v[0]["data_da"] == "pagina IGM"
    assert not list((tmp_path / "lavoro").iterdir())                                  # temporanei cancellati
    DB.prepara("FR", tmp_path / "lavoro", tmp_path / "dbsn")                         # senza data: tabella nota
    assert DB.leggi_info(tmp_path / "dbsn" / "FR.gpkg")["data_dbsn"] == "2025-09-02"


def test_comando_salta_presenti_e_province_fallite(tmp_path, monkeypatch, capsys):
    from edifici3d.__main__ import main
    usc = tmp_path / "dbsn"
    usc.mkdir()
    for s, d in (("CZ", "2025-07-28"), ("KR", "2024-01-01")):        # CZ già fatta, KR di un'edizione vecchia
        DB.scrivi_gpkg(usc / f"{s}.gpkg", [{"geom": _quadrato(0, 0)}], {"sigla": s, "data_dbsn": d})
    monkeypatch.setattr(DB, "date_province", lambda: (dict(DB.DATE_NOTE), "pagina IGM"))
    fatte = []

    def prepara(s, lavoro, uscita, data=None, tieni_zip=False, data_da=""):
        if s == "VV":
            raise RuntimeError("scaricamento non riuscito")
        fatte.append((s, data, data_da))
        return {"sigla": s, "data_dbsn": data, "edifici": 10, "gpkg_mb": 1.0, "zip_mb": 3.0, "secondi": 1}
    monkeypatch.setattr(DB, "prepara", prepara)
    rc = main(["dbsn", "--province", "CZ,VV,KR", "--regioni", "lazio", "--salta-presenti", "--uscita", str(usc),
               "--lavoro", str(tmp_path / "l")])
    righe = [json.loads(r) for r in capsys.readouterr().out.splitlines()]
    assert rc == 1 and righe[0] == {"province": 8, "date_da": "pagina IGM"}
    per = {r["sigla"]: r for r in righe if "sigla" in r}
    assert "saltata" in per["CZ"] and "errore" in per["VV"] and per["KR"]["edifici"] == 10    # VV fallita, KR rifatta
    assert [f[0] for f in fatte] == ["KR", "FR", "LT", "RI", "RM", "VT"] and fatte[1][1:] == ("2025-09-02", "pagina IGM")
    assert righe[-1] == {"fine": True, "preparate": 6, "saltate": 1, "errori": ["VV"], "gpkg_mb": 6.0}
    # senza --salta-presenti si rifà anche CZ; --data forza l'edizione per tutte
    fatte.clear()
    assert main(["dbsn", "--province", "CZ", "--data", "2026-02-02", "--uscita", str(usc)]) == 0
    assert fatte == [("CZ", "2026-02-02", "--data")]


def test_zip_con_gdb_annidato_e_doppio(tmp_path):
    """Zip dell'IGM come quello di Forlì-Cesena (30/11/2026): la cartella .gdb dentro altre cartelle, due volte."""
    import zipfile
    from edifici3d import dbsn
    zf = tmp_path / "FC.zip"
    with zipfile.ZipFile(zf, "w") as z:
        z.writestr("D:/FC_dbsn_2025-07-28/Disclaimer.pdf", b"x")
        z.writestr("D:/FC_dbsn_2025-07-28/Forli-Cesena_dbsn.gdb/a00000001.gdbtable", b"uno")
        z.writestr("FC_dbsn_2025-07-28/Forli-Cesena_dbsn.gdb/a00000001.gdbtable", b"due")
        z.writestr("../fuori.gdb/x", b"no")
    gdb = dbsn.estrai_gdb(zf, tmp_path / "lav")
    assert gdb == tmp_path / "lav" / "Forli-Cesena_dbsn.gdb"
    assert (gdb / "a00000001.gdbtable").read_bytes() == b"uno"
    assert sorted(p.name for p in (tmp_path / "lav").iterdir()) == ["Forli-Cesena_dbsn.gdb"]


def test_zip_senza_gdb(tmp_path):
    import zipfile
    import pytest
    from edifici3d import dbsn
    zf = tmp_path / "X.zip"
    with zipfile.ZipFile(zf, "w") as z:
        z.writestr("leggimi.txt", b"x")
    with pytest.raises(RuntimeError, match="non c'è una cartella .gdb"):
        dbsn.estrai_gdb(zf, tmp_path / "lav")
