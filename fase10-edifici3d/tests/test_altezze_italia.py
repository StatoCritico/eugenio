"""Lettori di `altezze_italia.py` su campioni veri piccoli del 31/12/2026 (MASE Campobasso, Microsoft)."""
from pathlib import Path

import pytest
from shapely.geometry import box

from edifici3d import altezze_italia as AI

DATI = Path(__file__).parent / "dati" / "altezze_italia"
R = AI.carica()


def test_registro():
    """Paolo, 31/12/2026: attiva solo MASE 2003, con l'anno; Microsoft resta spenta."""
    assert {k: v["stato"] for k, v in R.items()} == {"mase_edificato_2003": "attiva", "microsoft_ml": "in_attesa"}
    assert R["mase_edificato_2003"]["anno"] == 2003 and len({c[0] for c in R["mase_edificato_2003"]["capoluoghi"]}) == 103
    with pytest.raises(RuntimeError, match="in attesa"):
        AI.corpi_riquadro(R["microsoft_ml"], (12, 44, 12.01, 44.01), DATI)


def test_mase_assi_e_gronda():
    c = AI.leggi_wfs(DATI / "mase_campobasso.gml", R["mase_edificato_2003"])
    assert c and all(2 <= x["h"] <= 150 for x in c)
    for x in c:
        lon, lat = x["geom"].representative_point().coords[0]
        assert 14.6 < lon < 14.7 and 41.5 < lat < 41.6


def test_risposta_non_gml(tmp_path):
    f = tmp_path / "x.gml"
    f.write_text("<html>errore</html>")
    with pytest.raises(RuntimeError, match="FeatureCollection"):
        AI.leggi_wfs(f, R["mase_edificato_2003"])


def test_url_wfs():
    assert "bbox=41.55,14.65,41.56,14.66" in AI.url_wfs(R["mase_edificato_2003"], (14.65, 41.55, 14.66, 41.56))
    with pytest.raises(ValueError):
        AI.url_wfs(R["mase_edificato_2003"], (7.5, 45.0, 7.7, 45.1))


def test_quadkey_e_indice(tmp_path):
    assert AI.quadkey(14.66, 41.56, 9) == "120232320" and AI.quadkey(12.04, 44.22, 9) == "120232003"
    i = tmp_path / "i.csv"
    i.write_text("Location,QuadKey,Url,Size,UploadDate\nItaly,120232320,u1,1MB,x\nItaly,120232003,u2,1MB,x\nMalta,120232320,u3,1MB,x\n")
    assert AI.tessere_microsoft(i, R["microsoft_ml"], (14.65, 41.55, 14.67, 41.57)) == ["u1"]


def test_microsoft_stima_e_fattore():
    f = R["microsoft_ml"]
    c = AI.leggi_microsoft(DATI / "microsoft.csv.gz")
    assert len(c) == 15
    k = next(x for x in c if x["h"] * f["fattore"] > 3)
    p = AI.altezze([k["geom"]], c, f)[0]
    assert p["qualita"] == "stima" and "non una misura" in p["fonte_altezza"]
    assert abs(p["altezza"] - k["h"] * f["fattore"]) <= 0.26


def test_copertura_e_media_pesata():
    f = R["mase_edificato_2003"]
    s = box(12, 44, 12.0002, 44.0001)
    c = [{"geom": box(12, 44, 12.0001, 44.0001), "h": 10.0}, {"geom": box(12.0001, 44, 12.0002, 44.0001), "h": 20.0}]
    p = AI.altezze([s], c, f)[0]
    assert p["altezza"] == 15.0 and p["corpi"] == 2 and p["qualita"] == "misurata (2003)"
    assert AI.altezze([s], [{"geom": box(12, 44, 12.00008, 44.0001), "h": 10.0}], f) == {}


# ------------------------------------------------------------------------------- MASE 2003 nella catena (31/12/2026)
def _e(**k):
    return {"h_lidar": None, "quota_lidar": None, "pixel_lidar": None, "anno_volo": None, "fonte_lidar": None, "h_mase": 11.0, **k}


def test_mase_solo_dove_manca_il_meglio():
    from edifici3d import dbsn as DB
    p = DB.proprieta_altezza(_e())
    assert p["origine_altezza"] == "mase_2003" and p["gronda"] == 11.0 and p["anno_altezza"] == 2003
    assert "2003" in p["qualita"] and "2003" in p["fonte_altezza"] and "può essere cambiato" in p["fonte_altezza"]
    assert p["licenza_altezza"] == "CC BY 4.0" and "2003" in p["attribuzione_altezza"]
    # LiDAR e DB regionale non si toccano, e non resta traccia del 2003
    l = DB.proprieta_altezza(_e(h_lidar=14.0, pixel_lidar=200, anno_volo=2010))
    r = DB.proprieta_altezza(_e(h_regionale=9.5, anno_regionale=2015, fonte_regionale="DBGT Lombardia – Unità volumetrica (020101)"))
    assert (l["origine_altezza"], l["gronda"]) == ("pst_lidar", 14.0) and (r["origine_altezza"], r["gronda"]) == ("regionale", 9.5)
    assert "2003" not in str(l) + str(r)
    # senza la colonna, come prima: identico
    for k in ({}, {"h_lidar": 14.0, "pixel_lidar": 200, "anno_volo": 2010}, {"h_regionale": 9.5, "anno_regionale": 2015}):
        e = _e(**k)
        if k:
            assert DB.proprieta_altezza(e) == DB.proprieta_altezza({**e, "h_mase": None})
    # il LiDAR ha visto la sagoma senza edificio (demolito dopo il 2003): niente 2003; con pochi pixel invece sì
    assert "origine_altezza" not in DB.proprieta_altezza(_e(pixel_lidar=150, anno_volo=2010, quota_lidar=20.0))
    assert DB.proprieta_altezza(_e(pixel_lidar=3, anno_volo=2010, quota_lidar=20.0))["origine_altezza"] == "mase_2003"
    # altezza regionale non valida (sotto 1,5 m) e nessun LiDAR: vale il 2003
    assert DB.proprieta_altezza(_e(h_regionale=0.8, anno_regionale=2015))["origine_altezza"] == "mase_2003"


def test_mase_spenta_si_ignora(monkeypatch):
    from edifici3d import dbsn as DB
    monkeypatch.setattr(AI, "_voce_mase", dict(R["mase_edificato_2003"], stato="in_attesa"))
    assert "origine_altezza" not in DB.proprieta_altezza(_e())


def test_vicini_non_sovrascrivono_il_2003():
    from edifici3d import osm_campione as OC
    f = {"type": "Feature", "properties": {"origine_altezza": "mase_2003", "gronda": 11.0}, "geometry": box(12, 44, 12.0001, 44.0001).__geo_interface__}
    OC.altezze_da_vicini([f], [(12.0, 44.0, 30.0)] * 5)
    assert f["properties"]["gronda"] == 11.0 and OC.conta_altezze({"features": [f]})["altezze"]["mase_2003"] == 1


def test_elabora_capoluogo(tmp_path, monkeypatch):
    """GeoPackage vero e servizio finto: colonna scritta, doppioni sui bordi tolti, un pezzo giù non ferma gli altri."""
    import sqlite3
    from edifici3d import dbsn as DB
    lon, lat = 14.66, 41.56                                              # Campobasso, centro del registro
    q = lambda k, h=0.0002: box(lon + k * 0.0005, lat, lon + k * 0.0005 + h, lat + h)  # noqa: E731
    f = tmp_path / "CB.gpkg"
    DB.scrivi_gpkg(f, [{"geom": q(k), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 300.0, "quota_dbsn": 700.0} for k in range(4)], {"sigla": "CB"})
    chieste = []

    def finto(fonte, rq, cartella, client=None, forza=False):
        chieste.append(rq)
        if rq[0] >= 14.70 - 1e-9:
            raise RuntimeError("giù")
        return [{"geom": q(k), "h": 12.0 + k, "extra": {"id_edifici": f"i{k}"}} for k in range(3) if q(k).intersects(box(*rq))]
    monkeypatch.setattr(AI, "corpi_riquadro", finto)
    r = AI.elabora_capoluogo(f, "CB", tmp_path, pausa=0)
    con = sqlite3.connect(f)
    assert [x[0] for x in con.execute("SELECT h_mase FROM edifici ORDER BY fid")] == [12.0, 13.0, 14.0, None]
    assert r["corpi"] == 3 and r["con_altezza"] == 3 and r["errori"] and "2003" in con.execute("SELECT valore FROM info WHERE chiave = 'altezze_mase_2003'").fetchone()[0]
    assert DB.proprieta_altezza(DB.sagome(f, ["1466_4156"])[0])["origine_altezza"] == "mase_2003"
    with pytest.raises(ValueError, match="nessun capoluogo"):
        AI.elabora_capoluogo(f, "ZZ", tmp_path)
