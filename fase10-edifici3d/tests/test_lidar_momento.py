"""Registro delle fonti LiDAR sul momento e lettori regionali (tappa 3, 30/11/2026: `fonti/lidar_momento.toml`,
`edifici3d/lidar_momento.py`, `dbsn.calcola_cella`), senza rete: scelta delle fonti per priorità e copertura, colonna
`fonte_lidar` aggiunta ai GeoPackage già fatti, WCS simulato (Bolzano, 0,5 m, EPSG:25832), tessere ASCII sintetiche con
quadro d'unione WFS simulato (Trento), ripiego sul PST per le sagome che la fonte regionale non copre, file cancellati.
"""
from __future__ import annotations

import io
import json
import re
import sqlite3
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

MERANO = (11.1625, 46.6705)          # cella 1116_4667
ROVERETO = (11.0425, 45.8905)        # cella 1104_4589


@pytest.fixture(autouse=True)
def _senza_chiavi(monkeypatch):
    """(10/12/2026) Le fonti con chiave (IRIDE) restano fuori, come su un server senza IRIDE_API_KEY."""
    monkeypatch.delenv("IRIDE_API_KEY", raising=False)


def _quadrato(lon, lat, dx_m, dy_m, lato_m=20.0):
    kx, ky = 111320 * np.cos(np.radians(lat)), 110574
    x, y = lon + dx_m / kx, lat + dy_m / ky
    return box(x, y, x + lato_m / kx, y + lato_m / ky)


def _gpkg(tmp_path, punto, n=4, passo=60, sigla="BZ"):
    righe = [{"geom": _quadrato(*punto, passo * k, 0), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 400.0,
              "quota_dbsn": None} for k in range(n)]
    f = tmp_path / f"{sigla}.gpkg"
    DB.scrivi_gpkg(f, righe, {"sigla": sigla, "data_dbsn": DB.DATA_DBSN})
    return f


def _registro(**cambi):
    out = []
    for v in LM.carica():
        v = dict(v)
        v.update(cambi.get(v["id"], {}))
        out.append(v)
    return out


# ------------------------------------------------------------------------------------------------------------ registro
def test_registro_vero():
    reg = LM.carica()
    attive = [v["id"] for v in reg if v["stato"] == "attiva"]
    assert attive == ["tn_2014", "bz_05", "pst"]           # ordine di priorità (IRIDE spenta dal 16/12/2026, Paolo)
    attesa = {v["id"] for v in reg if v["stato"] == "in_attesa"}
    assert {"genova_2018", "sardegna_2008", "er_rer_2023", "pnrr_dsm", "iride_hrdem"} <= attesa
    for v in reg:                                                       # campi per la pagina e la Sitografia
        assert v["licenza"] and v["attribuzione"] and v["scheda"].startswith("https://") and v["area"]
    # la più recente vince: fra le fonti con l'anno, priorità crescente = anno non crescente
    con_anno = [v for v in reg if v.get("anno") and v.get("tecnica", "lidar") == "lidar"]   # i DSM fotogrammetrici dopo
    assert all(a["anno"] >= b["anno"] for a, b in zip(con_anno, con_anno[1:]))
    assert [v for v in reg if v["stato"] == "attiva" and v.get("tecnica", "lidar") == "lidar"][-1]["id"] == "pst"
    lidar = [v["priorita"] for v in reg if v.get("tecnica", "lidar") == "lidar"]
    assert all(v["priorita"] > max(lidar) for v in reg if v.get("tecnica") == "fotogrammetria")
    bz = LM.fonte("bz_05")
    assert bz["licenza"] == "CC0 1.0" and bz["modo"] == "wcs" and bz["risoluzione"] == 0.5
    tn = LM.fonte("tn_2014")
    assert tn["licenza"] == "CC BY 4.0" and tn["quadro_strato"] == "stem:inqlid2014_new" and tn["modo"] == "tessere_ascii"
    assert LM.fonte(None)["id"] == "pst"                                   # righe scritte prima della tappa 3
    # (30/11/2026, decisioni di Paolo) Trento: tetto orario separato di 15 celle; Bolzano: anno = data della scheda RNDT;
    # Adige 0,2 m 2024 resta in attesa
    assert tn["celle_ora"] == 15 and not bz.get("celle_ora") and not LM.fonte("pst").get("celle_ora")
    assert bz["anno_da_scheda"] is True and "data della scheda" in bz["attribuzione"] and "data della scheda" in bz["anni"]
    assert LM.testo_anno(bz, 2013) == "2013 (data della scheda)" and LM.testo_anno(tn, 2014) == "2014"
    assert LM.fonte("bz_adige_2024")["stato"] == "in_attesa"
    rovereto, merano, cosenza = DB.nome_cella(11.0425, 45.8905), DB.nome_cella(11.1575, 46.6705), DB.nome_cella(16.25, 39.3)
    assert LM.tetti_orari(rovereto) == [("tn_2014", 15)] and LM.tetti_orari(merano) == [] and LM.tetti_orari(cosenza) == []


def test_registro_controllato(tmp_path):
    f = tmp_path / "r.toml"
    f.write_text('[[fonte]]\nid = "x"\nstato = "attiva"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="senza"):
        LM.carica(f)
    f.write_text('[[fonte]]\nid="x"\nstato="attiva"\npriorita=1\nnome="x"\narea="x"\nriquadro=[0,0,1,1]\nlicenza="x"\n'
                 'attribuzione="x"\nscheda="https://x"\nrisoluzione=1\nmodo="wcs"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="crs"):                          # una fonte attiva deve dire dove scaricare
        LM.carica(f)


def test_fonti_per_cella_e_pixel():
    assert [v["id"] for v in LM.fonti_per_cella(DB.nome_cella(*MERANO))] == ["bz_05", "pst"]
    assert [v["id"] for v in LM.fonti_per_cella(DB.nome_cella(*ROVERETO))] == ["tn_2014", "pst"]
    assert [v["id"] for v in LM.fonti_per_cella(DB.nome_cella(16.5945, 38.9055))] == ["pst"]       # Catanzaro
    # fonte in attesa mai usata, anche se copre la cella
    reg = _registro(genova_2018={"stato": "in_attesa"})
    assert "genova_2018" not in [v["id"] for v in LM.fonti_per_cella(DB.nome_cella(8.93, 44.41), reg)]
    assert LM.pixel_minimi(1.0) == 10 and LM.pixel_minimi(0.25) == 40 and LM.pixel_minimi(0.04) == 250
    assert LM.pixel_minimi(4.0) == 10                                     # mai sotto i 10 pixel


# ------------------------------------------------------------------------------------------------------ raster finti
def _altezze_su_griglia(edifici, crs, x0, y1, passo, w, h, alti, terreno=300.0, buchi=()):
    """DTM e DSM sintetici nel sistema `crs` (origine in alto a sinistra x0, y1)."""
    from pyproj import Transformer
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    from shapely.ops import transform
    avanti = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    tr = from_origin(x0, y1, passo, passo)
    dtm = np.full((h, w), terreno, dtype="float32")
    dsm = dtm.copy()
    for e, hh in zip(edifici, alti):
        lab = rasterize([(transform(avanti, e["geom"]), 1)], out_shape=(h, w), transform=tr, fill=0, dtype="uint8")
        dsm[lab == 1] = terreno + hh
    for e in buchi:                                                       # zone senza dati (fuori dal rilievo)
        lab = rasterize([(transform(avanti, e["geom"]).buffer(5), 1)], out_shape=(h, w), transform=tr, fill=0, dtype="uint8")
        dsm[lab == 1] = -9999
        dtm[lab == 1] = -9999
    return dtm, dsm, tr


def _tiff(valori, tr, crs):
    from rasterio.io import MemoryFile
    with MemoryFile() as m:
        with m.open(driver="GTiff", width=valori.shape[1], height=valori.shape[0], count=1, dtype="float32", crs=crs,
                    transform=tr, nodata=-9999) as d:
            d.write(valori, 1)
        return m.read()


def _ascii(valori, x0, y0, passo):
    righe = [f"ncols {valori.shape[1]}", f"nrows {valori.shape[0]}", f"xllcenter {x0 + passo / 2:.2f}",
             f"yllcenter {y0 + passo / 2:.2f}", f"cellsize {passo:.2f}", "nodata_value -9999.00"]
    righe += [" ".join(f"{v:.2f}" for v in r) for r in valori]
    return ("\n".join(righe) + "\n").encode()


# ------------------------------------------------------------------------------------------------------------ WCS
def test_bolzano_wcs_simulato(tmp_path):
    f = _gpkg(tmp_path, MERANO, sigla="BZ")
    cella = DB.nome_cella(*MERANO)
    eds = DB.sagome(f, [cella])
    alti = [12.0, 7.5, 25.0, 1.0]                                         # l'ultima: dopo il volo (sotto 2 m)
    chieste = []

    def gestisci(req: httpx.Request):
        u = str(req.url)
        chieste.append(u)
        assert "geoservices9.civis.bz.it" in u and "scalefactor" not in u     # 0,5 m nativi
        e = re.search(r"subset=E\(([\d.]+),([\d.]+)\)", u.replace("%28", "(").replace("%29", ")").replace("%2C", ","))
        n = re.search(r"subset=N\(([\d.]+),([\d.]+)\)", u.replace("%28", "(").replace("%29", ")").replace("%2C", ","))
        x0, x1, y0, y1 = float(e[1]), float(e[2]), float(n[1]), float(n[2])
        w, h = round((x1 - x0) / 0.5), round((y1 - y0) / 0.5)
        dtm, dsm, tr = _altezze_su_griglia(eds, "EPSG:25832", x0, y1, 0.5, w, h, alti)
        return httpx.Response(200, content=_tiff(dsm if "DigitalElevationModel" in u else dtm, tr, "EPSG:25832"))
    cl = httpx.Client(transport=httpx.MockTransport(gestisci))
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    reg = [v for v in LM.carica() if v["id"] in ("bz_05", "pst")]
    r = DB.calcola_cella(f, cella, tmp, cl, fonti=reg)
    assert r["stato"] == "fatto" and r["fonte"] == "bz_05" and r["fonti_provate"] == "bz_05,pst" and r["con_altezza"] == 3
    assert r["anno"] == 2013 and len(chieste) == 2                        # PST mai chiamato: tutte coperte da Bolzano
    assert not list(tmp.iterdir())                                        # raster cancellati
    eds = {e["fid"]: e for e in DB.sagome(f, [cella])}
    assert [eds[k]["h_lidar"] for k in sorted(eds)] == [12.0, 7.5, 25.0, None]
    assert all(e["fonte_lidar"] == "bz_05" and e["pixel_lidar"] >= 40 and e["quota_lidar"] == 300.0 for e in eds.values())
    p = DB.proprieta_altezza(eds[1])
    assert p["origine_altezza"] == "lidar_regionale" and p["licenza_altezza"] == "CC0 1.0"
    assert "(2013 (data della scheda))" in p["fonte_altezza"] and "2013 (data della scheda)" in p["qualita"], p
    assert "Bolzano" in p["fonte_altezza"] and "0,5 m" in p["fonte_altezza"] and "Bolzano" in p["fonte_quota"]
    s = DB.stato_celle(f, [cella])[cella]
    assert s["fonte"] == "bz_05" and s["anno"] == 2013


def test_wcs_parziale_ripiego_sul_pst(tmp_path, monkeypatch):
    """Due sagome fuori dal DTM 0,5 m di Bolzano (nodata): misurate dalla fonte successiva (PST simulato)."""
    f = _gpkg(tmp_path, MERANO, sigla="BZ")
    cella = DB.nome_cella(*MERANO)
    eds = DB.sagome(f, [cella])

    def gestisci(req: httpx.Request):
        u = str(req.url).replace("%28", "(").replace("%29", ")").replace("%2C", ",")
        e = re.search(r"subset=E\(([\d.]+),([\d.]+)\)", u)
        n = re.search(r"subset=N\(([\d.]+),([\d.]+)\)", u)
        x0, x1, y0, y1 = float(e[1]), float(e[2]), float(n[1]), float(n[2])
        w, h = round((x1 - x0) / 0.5), round((y1 - y0) / 0.5)
        dtm, dsm, tr = _altezze_su_griglia(eds, "EPSG:25832", x0, y1, 0.5, w, h, [10.0] * 4, buchi=eds[2:])
        return httpx.Response(200, content=_tiff(dsm if "DigitalElevationModel" in u else dtm, tr, "EPSG:25832"))
    cl = httpx.Client(transport=httpx.MockTransport(gestisci))
    viste = []

    def pst_finto(cella_, restano, cartella, client=None):
        viste.extend(e["fid"] for e in restano)
        lon0, lat0 = 11.16, 46.68
        dtm, dsm, tr = _altezze_su_griglia(restano, "EPSG:4326", lon0, lat0, 1e-5, 1000, 1000, [6.0] * len(restano), terreno=290.0)
        import rasterio
        for nome, v in (("dtm", dtm), ("dsm", dsm)):
            with rasterio.open(cartella / f"{nome}.tif", "w", driver="GTiff", width=1000, height=1000, count=1, dtype="float32",
                               crs="EPSG:4326", transform=tr, nodata=-9999) as d:
                d.write(v, 1)
        return {"dtm": cartella / "dtm.tif", "dsm": cartella / "dsm.tif", "crs": None, "anno": 2011, "tavola": "D46671116_0101",
                "mb": 8.0}
    monkeypatch.setattr(DB, "_leggi_pst", pst_finto)
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    r = DB.calcola_cella(f, cella, tmp, cl, fonti=[LM.fonte("bz_05"), LM.fonte("pst")])
    assert r["fonte"] == "bz_05,pst" and r["con_altezza"] == 4 and r["anno"] == 2013
    assert sorted(viste) == sorted(e["fid"] for e in eds[2:])            # al PST solo le sagome non coperte
    got = {e["fid"]: e for e in DB.sagome(f, [cella])}
    assert [got[e["fid"]]["fonte_lidar"] for e in eds] == ["bz_05", "bz_05", "pst", "pst"]
    assert [got[e["fid"]]["anno_volo"] for e in eds] == [2013, 2013, 2011, 2011]
    assert DB.proprieta_altezza(got[eds[3]["fid"]])["origine_altezza"] == "pst_lidar"
    assert not list(tmp.iterdir())


# ------------------------------------------------------------------------------------------------------ tessere ASCII
def test_trento_tessere_ascii_simulate(tmp_path):
    """Quadro d'unione WFS con quattro tessere di 100 m (due toccano le sagome), ASCII 0,5 m senza sistema dichiarato:
    si scaricano solo le due tessere utili, si uniscono e si cancellano."""
    from pyproj import Transformer
    f = _gpkg(tmp_path, ROVERETO, n=3, passo=40, sigla="TN")
    cella = DB.nome_cella(*ROVERETO)
    eds = DB.sagome(f, [cella])
    xs, ys = Transformer.from_crs("EPSG:4326", "EPSG:25832", always_xy=True).transform(
        [e["geom"].bounds[0] for e in eds] + [e["geom"].bounds[2] for e in eds],
        [e["geom"].bounds[1] for e in eds] + [e["geom"].bounds[3] for e in eds])
    lato = 100
    ex0, ny0 = int(min(xs) // lato * lato), int(min(ys) // lato * lato)
    nx = int(max(xs) // lato * lato - ex0) // lato + 1
    assert nx >= 2                                                       # le sagome stanno a cavallo di due tessere
    tess = []
    for i in range(nx + 2):                                              # più due tessere lontane (non toccano sagome)
        x0 = ex0 + i * lato
        tess.append({"x_min": x0, "y_min": ny0, "n_tavola": f"5h{x0 // 100}{ny0 // 100}"})
    file_visti = []

    def gestisci(req: httpx.Request):
        u = str(req.url)
        if "siat.provincia.tn.it/geoserver/wfs" in u:
            assert "inqlid2014_new" in u
            return httpx.Response(200, json={"type": "FeatureCollection", "features": [
                {"type": "Feature", "properties": t, "geometry": box(t["x_min"], t["y_min"], t["x_min"] + lato, t["y_min"] + lato).__geo_interface__}
                for t in tess]})
        m = re.search(r"/(5h\d+)_(DSMFirst|DTM)\.asc$", u)
        assert m, u
        file_visti.append(m[1] + m[2])
        t = next(t for t in tess if t["n_tavola"] == m[1])
        w = round(lato / 0.5)
        dtm, dsm, _tr = _altezze_su_griglia(eds, "EPSG:25832", t["x_min"], t["y_min"] + lato, 0.5, w, w, [9.0, 14.0, 21.5],
                                           terreno=180.0)
        return httpx.Response(200, content=_ascii(dsm if m[2] == "DSMFirst" else dtm, t["x_min"], t["y_min"], 0.5))
    cl = httpx.Client(transport=httpx.MockTransport(gestisci))
    tmp = tmp_path / "lavoro"
    tmp.mkdir()
    r = DB.calcola_cella(f, cella, tmp, cl, fonti=[LM.fonte("tn_2014")])
    assert r["stato"] == "fatto" and r["fonte"] == "tn_2014" and r["anno"] == 2014 and r["con_altezza"] == 3
    assert len(file_visti) == 2 * nx                                     # solo le tessere che toccano le sagome
    assert not list(tmp.iterdir())
    got = sorted(DB.sagome(f, [cella]), key=lambda e: e["fid"])
    assert [e["h_lidar"] for e in got] == [9.0, 14.0, 21.5] and {e["fonte_lidar"] for e in got} == {"tn_2014"}
    p = DB.proprieta_altezza(got[0])
    assert p["origine_altezza"] == "lidar_regionale" and p["licenza_altezza"] == "CC BY 4.0" and "Trento" in p["attribuzione_altezza"]


def test_nessuna_fonte_e_schema_idempotente(tmp_path):
    f = _gpkg(tmp_path, ROVERETO, sigla="TN")
    cella = DB.nome_cella(*ROVERETO)
    assert DB.sagome(f, [cella])[0]["fonte_lidar"] is None              # file di prima della tappa 3: si legge lo stesso
    assert DB.stato_celle(f, [cella]) == {}
    DB.aggiorna_schema(f)
    DB.aggiorna_schema(f)                                                # due volte: nessun errore
    con = sqlite3.connect(f)
    assert "fonte_lidar" in [r[1] for r in con.execute("PRAGMA table_info(edifici)")]
    con.close()
    # quadro d'unione vuoto (zona fuori dal rilievo): cella senza LiDAR, fonte segnata come provata
    cl = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"features": []})))
    r = DB.calcola_cella(f, cella, tmp_path, cl, fonti=[LM.fonte("tn_2014"), LM.fonte("pst")])
    assert r["stato"] == "non_disponibile" and r["fonti_provate"] == "tn_2014,pst"
    assert DB.stato_celle(f, [cella])[cella]["fonti_provate"] == "tn_2014,pst"


def test_errore_di_rete_segnato(tmp_path):
    f = _gpkg(tmp_path, ROVERETO, sigla="TN")
    cella = DB.nome_cella(*ROVERETO)

    def giu(req):
        raise httpx.ConnectError("giù")
    cl = httpx.Client(transport=httpx.MockTransport(giu))
    with pytest.raises(RuntimeError, match="tn_2014"):
        DB.calcola_cella(f, cella, tmp_path, cl, fonti=[LM.fonte("tn_2014")])
    assert DB.stato_celle(f, [cella])[cella]["stato"] == "errore"
