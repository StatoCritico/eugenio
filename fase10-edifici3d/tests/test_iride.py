"""Fonte IRIDE dell'ASI nel registro LiDAR (10/12/2026): DSM e DTM S3-HRDEM letti dal catalogo STAC (servizio Discover,
intestazione x-api-key) e dai GeoTIFF remoti del servizio Sign, senza rete.

Le risposte simulate seguono la struttura documentata da IRIDE (https://docs.iride.earth/data/data-access-api/ e
l'esempio «range requests»: item GeoJSON con `assets.<nome>.alternate.https.href` sul servizio Sign) e i campi visti
nel catalogo il 10/12/2026 (collezioni `ou-s3-hrdem-dsm`/`-dtm`, item `220080_DSM10_2020_BNIR` di Bologna, 2020,
RDN2008 UTM 32N = EPSG:7791, 1 m). I raster remoti si sostituiscono con file locali (`percorso_remoto`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("shapely")
pytest.importorskip("rasterio")
httpx = pytest.importorskip("httpx")
from shapely.geometry import box  # noqa: E402

from edifici3d import dbsn as DB  # noqa: E402
from edifici3d import lidar_momento as LM  # noqa: E402

BOLOGNA = (11.3305, 44.4905)                      # cella 1133_4449, dentro il foglio CTR 220080
CHIAVE = "chiave-di-prova-non-vera"


def _quadrato(lon, lat, dx_m, dy_m, lato_m=20.0):
    kx, ky = 111320 * np.cos(np.radians(lat)), 110574
    x, y = lon + dx_m / kx, lat + dy_m / ky
    return box(x, y, x + lato_m / kx, y + lato_m / ky)


def _gpkg(tmp_path, n=4, passo=60):
    righe = [{"geom": _quadrato(*BOLOGNA, passo * k, 0), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 400.0,
              "quota_dbsn": None} for k in range(n)]
    f = tmp_path / "BO.gpkg"
    DB.scrivi_gpkg(f, righe, {"sigla": "BO", "data_dbsn": DB.DATA_DBSN})
    return f


def _raster(dest, edifici, crs, alti, terreno, dsm, riquadro_wgs):
    """GeoTIFF float32 a 1 m nel sistema `crs` che copre il riquadro WGS84 (con 50 m di margine)."""
    import rasterio
    from pyproj import Transformer
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    from shapely.ops import transform
    avanti = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    x0, y0, x1, y1 = riquadro_wgs
    xs, ys = avanti([x0, x1, x0, x1], [y0, y0, y1, y1])
    xa, ya, xb, yb = int(min(xs)) - 50, int(min(ys)) - 50, int(max(xs)) + 50, int(max(ys)) + 50
    tr = from_origin(xa, yb, 1.0, 1.0)
    w, h = xb - xa, yb - ya
    a = np.full((h, w), terreno, dtype="float32")
    if dsm:
        for e, hh in zip(edifici, alti):
            lab = rasterize([(transform(avanti, e["geom"]), 1)], out_shape=(h, w), transform=tr, fill=0, dtype="uint8")
            a[lab == 1] = terreno + hh
    with rasterio.open(dest, "w", driver="GTiff", width=w, height=h, count=1, dtype="float32", crs=crs, transform=tr,
                       nodata=-9999) as d:
        d.write(a, 1)
    return dest


def _item(collezione, id_, anno, bbox):
    """Item STAC come nella documentazione IRIDE: href primario s3:// (interno) e alternate https sul servizio Sign."""
    return {"type": "Feature", "stac_version": "1.0.0", "id": id_, "collection": collezione, "bbox": list(bbox),
            "geometry": {"type": "Polygon", "coordinates": [[[bbox[0], bbox[1]], [bbox[2], bbox[1]], [bbox[2], bbox[3]],
                                                             [bbox[0], bbox[3]], [bbox[0], bbox[1]]]]},
            "properties": {"datetime": f"{anno}-06-01T00:00:00Z", "start_datetime": f"{anno}-01-01T00:00:00Z",
                           "end_datetime": f"{anno}-12-31T23:59:59Z", "aoi": "EMILIA_ROMAGNA", "gsd": 1},
            "assets": {"data": {"href": f"s3://datalake-iss/{collezione}/{id_}.tif",
                                "type": "image/tiff; application=geotiff",
                                "roles": ["data"],
                                "alternate": {"https": {"href": f"https://sign-iss.iride.earth/datalake/collections/"
                                                                f"{collezione}/items/{id_}/assets/data"}}},
                       "full-product": {"href": f"https://sign-iss.iride.earth/datalake/collections/{collezione}/items/"
                                                f"{id_}/assets/full-product", "type": "application/zip"}},
            "links": []}


def _servizio(tmp_path, eds, alti, crs="EPSG:7791", anno=2020, chieste=None, stato=200):
    """Discover simulato (httpx) e raster «remoti» locali per DSM e DTM del foglio 220080."""
    bb = (11.24, 44.40, 11.34, 44.55)
    item = {"ou-s3-hrdem-dsm": _item("ou-s3-hrdem-dsm", f"220080_DSM10_{anno}_BNIR", anno, bb),
            "ou-s3-hrdem-dtm": _item("ou-s3-hrdem-dtm", f"220080_DTM10_{anno}_BNIR", anno, bb)}
    rq = (BOLOGNA[0] - 0.01, BOLOGNA[1] - 0.01, BOLOGNA[0] + 0.02, BOLOGNA[1] + 0.01)
    locali = {}
    for coll, dsm in (("ou-s3-hrdem-dsm", True), ("ou-s3-hrdem-dtm", False)):
        href = item[coll]["assets"]["data"]["alternate"]["https"]["href"]
        locali[href] = str(_raster(tmp_path / f"{coll}.tif", eds, crs, alti, 40.0, dsm, rq))

    def gestisci(req: httpx.Request):
        if chieste is not None:
            chieste.append(req)
        assert req.url.host == "discover-iss.iride.earth" and req.url.path == "/search"
        if stato != 200:
            return httpx.Response(stato, json={"detail": "Unauthorized"})
        coll = req.url.params["collections"]
        bbox = [float(v) for v in req.url.params["bbox"].split(",")]
        assert bbox[0] < BOLOGNA[0] + 0.01 and bbox[2] > BOLOGNA[0]           # riquadro delle sagome
        return httpx.Response(200, json={"type": "FeatureCollection", "features": [item[coll]], "links": [
            {"rel": "self", "href": str(req.url)}], "numberReturned": 1})
    return httpx.Client(transport=httpx.MockTransport(gestisci)), locali


@pytest.fixture
def con_chiave(monkeypatch):
    monkeypatch.setenv("IRIDE_API_KEY", CHIAVE)


# ------------------------------------------------------------------------------------------------------------ registro
def test_registro_iride(monkeypatch):
    monkeypatch.delenv("IRIDE_API_KEY", raising=False)
    v = LM.fonte("iride_hrdem")
    assert v["stato"] == "attiva" and v["modo"] == "stac_cog" and v["tecnica"] == "fotogrammetria"
    assert v["discover"] == "https://discover-iss.iride.earth" and v["sign"] == "https://sign-iss.iride.earth"
    assert v["collezione_dsm"] == "ou-s3-hrdem-dsm" and v["collezione_dtm"] == "ou-s3-hrdem-dtm" and v["asset"] == "data"
    assert v["chiave_env"] == "IRIDE_API_KEY" and v["priorita"] > LM.fonte("pst")["priorita"]
    assert "art. 10" in v["licenza"] and "©ASI" in v["attribuzione"] and "Prodotto elaborato da EuGEnio" in v["attribuzione"]
    assert "IRIDE_API_KEY=" not in LM.REGISTRO.read_text(encoding="utf-8").replace('chiave_env = "IRIDE_API_KEY"', "")
    cella = DB.nome_cella(*BOLOGNA)
    assert [x["id"] for x in LM.fonti_per_cella(cella)] == ["pst"]               # senza chiave: IRIDE non c'è
    monkeypatch.setenv("IRIDE_API_KEY", CHIAVE)
    assert [x["id"] for x in LM.fonti_per_cella(cella)] == ["pst", "iride_hrdem"]  # con la chiave: dopo il PST
    assert LM.tetti_orari(cella) == []                                       # nessun tetto suo: varrebbe per ogni cella


def test_registro_stac_controllato(tmp_path):
    f = tmp_path / "r.toml"
    f.write_text('[[fonte]]\nid="x"\nstato="attiva"\npriorita=1\nnome="x"\narea="x"\nriquadro=[0,0,1,1]\nlicenza="x"\n'
                 'attribuzione="x"\nscheda="https://x"\nrisoluzione=1\nmodo="stac_cog"\ndiscover="https://d"\n'
                 'collezione_dsm="a"\ncollezione_dtm="b"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="chiave_env"):
        LM.carica(f)


def test_href_e_anno():
    f = LM.fonte("iride_hrdem")
    it = _item("ou-s3-hrdem-dsm", "220080_DSM10_2020_BNIR", 2020, (11, 44, 12, 45))
    assert LM.href_asset(f, it) == ("https://sign-iss.iride.earth/datalake/collections/ou-s3-hrdem-dsm/items/"
                                    "220080_DSM10_2020_BNIR/assets/data")
    del it["assets"]["data"]["alternate"]                                  # href s3:// senza alternate: si costruisce
    assert LM.href_asset(f, it).startswith("https://sign-iss.iride.earth/datalake/collections/ou-s3-hrdem-dsm/items/")
    assert LM.anno_item(it) == 2020 and LM.anno_item({"properties": {"datetime": None, "start_datetime": "2022-01-01"}}) == 2022
    amb = LM.ambiente_gdal(dict(f))
    assert amb["CPL_VSIL_CURL_USE_HEAD"] == "NO" and amb["GDAL_HTTP_MULTIRANGE"] == "SINGLE_GET"
    assert "CPL_VSIL_CURL_ALLOWED_EXTENSIONS" not in amb                   # l'URL del Sign non ha estensione


# ------------------------------------------------------------------------------------------------------------ calcolo
def test_cella_misurata_da_iride(tmp_path, monkeypatch, con_chiave):
    f = _gpkg(tmp_path)
    cella = DB.nome_cella(*BOLOGNA)
    eds = DB.sagome(f, [cella])
    alti = [12.0, 7.5, 25.0, 1.0]                                          # l'ultima sotto i 2 m: nessuna altezza
    chieste = []
    cl, locali = _servizio(tmp_path, eds, alti, chieste=chieste)
    lette = []
    monkeypatch.setattr(LM, "percorso_remoto", lambda h: lette.append(h) or locali[h])
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    r = DB.calcola_cella(f, cella, tmp, cl, fonti=[LM.fonte("iride_hrdem")])
    assert r["stato"] == "fatto" and r["fonte"] == "iride_hrdem" and r["con_altezza"] == 3 and r["anno"] == 2020
    assert r["tavola"] == "220080_DSM10_2020_BNIR"
    assert not list(tmp.iterdir())                                        # ritagli cancellati
    # due ricerche (DTM e DSM), la chiave solo nell'intestazione x-api-key, mai nell'indirizzo
    assert len(chieste) == 2 and all(q.headers["x-api-key"] == CHIAVE and CHIAVE not in str(q.url) for q in chieste)
    assert {q.url.params["collections"] for q in chieste} == {"ou-s3-hrdem-dsm", "ou-s3-hrdem-dtm"}
    assert all(h.startswith("https://sign-iss.iride.earth/datalake/collections/") and h.endswith("/assets/data") for h in lette)
    eds = {e["fid"]: e for e in DB.sagome(f, [cella])}
    assert [eds[k]["h_lidar"] for k in sorted(eds)] == [12.0, 7.5, 25.0, None]
    assert all(e["fonte_lidar"] == "iride_hrdem" and e["anno_volo"] == 2020 and e["quota_lidar"] == 40.0 for e in eds.values())
    p = DB.proprieta_altezza(eds[1])
    assert p["fonte_lidar"] == "iride_hrdem" and "art. 10" in p["licenza_altezza"] and "©ASI" in p["attribuzione_altezza"]
    assert "DSM IRIDE dell'ASI" in p["fonte_altezza"] and "2020" in p["fonte_altezza"] and "1 m" in p["fonte_altezza"]
    assert "DSM IRIDE" in p["fonte_quota"]


def test_fuso_33_e_ripiego_dopo_il_pst(tmp_path, monkeypatch, con_chiave):
    """Raster in RDN2008 UTM 33N (EPSG:7792): stesso risultato. IRIDE misura solo le sagome che il PST non copre."""
    f = _gpkg(tmp_path)
    cella = DB.nome_cella(*BOLOGNA)
    eds = DB.sagome(f, [cella])
    cl, locali = _servizio(tmp_path, eds, [10.0] * 4, crs="EPSG:7792", anno=2021)
    monkeypatch.setattr(LM, "percorso_remoto", lambda h: locali[h])
    viste = []

    def pst_finto(cella_, restano, cartella, client=None):                # il PST copre solo le prime due sagome
        viste.extend(e["fid"] for e in restano)
        return {}
    monkeypatch.setattr(DB, "_leggi_pst", pst_finto)
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    r = DB.calcola_cella(f, cella, tmp, cl, fonti=[LM.fonte("pst"), LM.fonte("iride_hrdem")])
    assert r["fonti_provate"] == "pst,iride_hrdem" and r["fonte"] == "iride_hrdem" and r["anno"] == 2021
    assert sorted(viste) == sorted(e["fid"] for e in eds)
    hs = [e["h_lidar"] for e in DB.sagome(f, [cella])]
    assert hs == [10.0] * 4


def test_chiave_rifiutata_senza_svelarla(tmp_path, monkeypatch, con_chiave):
    f = _gpkg(tmp_path)
    cella = DB.nome_cella(*BOLOGNA)
    cl, _ = _servizio(tmp_path, DB.sagome(f, [cella]), [10.0] * 4, stato=401)
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    with pytest.raises(RuntimeError) as e:
        DB.calcola_cella(f, cella, tmp, cl, fonti=[LM.fonte("iride_hrdem")])
    assert "rifiuta la chiave" in str(e.value) and CHIAVE not in str(e.value)
    assert DB.stato_celle(f, [cella])[cella]["stato"] == "errore"


def test_senza_chiave_niente(tmp_path, monkeypatch):
    monkeypatch.delenv("IRIDE_API_KEY", raising=False)
    f = _gpkg(tmp_path)
    cella = DB.nome_cella(*BOLOGNA)
    assert LM.scarica_stac(LM.fonte("iride_hrdem"), DB.sagome(f, [cella]), tmp_path, None, LM.riquadro_cella(cella)) == {}


def test_togli_fonte(tmp_path, monkeypatch, con_chiave):
    """Se l'ASI nega la licenza: `dbsn-togli-fonte --fonte iride_hrdem` svuota le altezze e rimette le celle in coda."""
    f = _gpkg(tmp_path)
    cella = DB.nome_cella(*BOLOGNA)
    cl, locali = _servizio(tmp_path, DB.sagome(f, [cella]), [10.0] * 4)
    monkeypatch.setattr(LM, "percorso_remoto", lambda h: locali[h])
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    DB.calcola_cella(f, cella, tmp, cl, fonti=[LM.fonte("iride_hrdem")])
    with pytest.raises(ValueError):
        DB.togli_fonte(f, "pst")
    assert DB.togli_fonte(f, "iride_hrdem") == {"sagome": 4, "celle": 1}
    assert all(e["h_lidar"] is None and e["fonte_lidar"] is None for e in DB.sagome(f, [cella]))
    assert cella not in DB.stato_celle(f, [cella])
    from edifici3d.__main__ import main
    assert main(["dbsn-togli-fonte", "--fonte", "iride_hrdem", "--uscita", str(tmp_path)]) == 0
