"""Altezze dei DB topografici regionali nelle sagome DBSN (tappa 2, 30/11/2026, edifici3d/altezze_regionali.py), senza
rete: abbinamento su geometrie sintetiche (1:1, più corpi in una sagoma, sovrapposizione insufficiente), scarti, colonne
aggiunte a un GeoPackage già fatto, provincia intera con il servizio della Regione simulato, D2 (dove c'è un'altezza
regionale valida vale quella, il LiDAR resta come altra misura) nelle proprietà della scheda. La prova dal vivo (Lodi) è nel README della fase 10.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("shapely")
pytest.importorskip("pyproj")
from shapely.geometry import Polygon, box  # noqa: E402

from edifici3d import altezze_regionali as AR, dbsn as DB, regionali as R  # noqa: E402

LON, LAT = 9.4955, 45.3155            # Lodi (cella 949_4531, pezzo 189_906)
KX, KY = 111320 * np.cos(np.radians(LAT)), 110574


def _c(geom, h, base=80.0, suolo=True, anno=2008):
    return {"geom": geom, "h": h, "base": base, "suolo": suolo, "anno": anno}


# ------------------------------------------------------------------------------------------- abbinamento
def test_uno_a_uno():
    s = box(0, 0, 20, 10)
    e = AR.abbina([s], [_c(box(0.3, 0.2, 20.2, 10.1), 9.45)])
    assert e[0]["gronda"] == 9.4 or e[0]["gronda"] == 9.5        # arrotondata al decimetro
    assert e[0]["colmo"] is None and e[0]["corpi"] == 1 and e[0]["iou"] > 0.9 and e[0]["quota"] == 80.0


def test_piu_corpi_in_una_sagoma():
    s = box(0, 0, 20, 10)
    corpi = [_c(box(0, 0, 12, 10), 10.0, 80.0), _c(box(12, 0, 20, 10), 20.0, 81.0),
             _c(box(2, 2, 6, 6), 3.0, 90.0, suolo=False),            # porzione sovrapposta: sommità 93 m
             _c(box(30, 0, 40, 10), 50.0)]                           # fuori dalla sagoma
    e = AR.abbina([s], corpi)[0]
    assert e["gronda"] == pytest.approx(14.0)                         # (10·120 + 20·80) / 200
    assert e["quota"] == pytest.approx(80.4)                          # basi pesate sull'area
    assert e["colmo"] == pytest.approx(81.0 + 20.0 - 80.4)            # sommità più alta sopra la quota della sagoma
    assert e["corpi"] == 3


def test_sovrapposizione_insufficiente_e_corpo_grande():
    s = box(0, 0, 10, 10)
    assert AR.abbina([s], [_c(box(7, 0, 17, 10), 8.0)]) == {}          # 30 % della sagoma, IoU 0,18
    assert AR.abbina([s], [_c(box(4, 4, 6, 6), 8.0)]) == {}            # corpo piccolo dentro: copre il 4 %
    e = AR.abbina([s], [_c(box(-5, -5, 15, 15), 12.0)])                # sagoma dentro un corpo grande (IoU 0,25)
    assert e[0]["gronda"] == 12.0 and e[0]["copertura"] == 1.0
    e = AR.abbina([s], [_c(box(4, 0, 14, 10), 6.0)])                   # 60 % della sagoma
    assert e[0]["gronda"] == 6.0


def test_scarti():
    torre = box(0, 0, 3, 3)                                            # 3 × 3 m alta 60 m: snellezza 20
    basse = [box(20 * k, 50, 20 * k + 12, 62) for k in range(1, 5)]
    sagome = [torre, *basse]
    esiti = {0: {"gronda": 60.0}, 1: {"gronda": 7.0}, 2: {"gronda": 1.2}, 3: {"gronda": 9.0}, 4: {"gronda": 8.0}}
    sc = AR.scarta(sagome, esiti)
    assert set(sc) == {0, 2} and "non plausibile" in sc[0] and "sotto 1,5" in sc[2]


def test_fonte_e_attribuzione_come_l_adattatore():
    a = R.ADATTATORI[AR.REGIONI["lombardia"]["adattatore"]]
    assert AR.REGIONI["lombardia"]["fonte"] == a.fonte and AR.REGIONI["lombardia"]["attribuzione"] == a.attribuzione
    assert AR.testo_metri(9.45) == "9,5" and AR.testo_metri(12) == "12"


def test_anni():
    assert AR.anno_da_data(1222560000000) == 2008                     # DATA_INI del DBGT (ms)
    assert AR.anno_da_data("2019-05-22") == 2019 and AR.anno_da_data(None) is None and AR.anno_da_data("x") is None
    assert AR.anno_edizione("lombardia") == 2025


def test_adattatore_lombardia_estrusione_per_altezza():
    g = Polygon([(0, 0, 77.459), (10, 0, 77.459), (10, 10, 77.459), (0, 10, 77.459)])
    p2, z = R._poligono(g)
    c = R.LOMBARDIA.corpo({"CLASSID": "A", "CEDIUV": "E", "UN_VOL_AV": 9.45, "UN_VOL_QE": 9.45, "UN_VOL_EX": "02",
                           "UN_VOL_POR": "01"}, p2, z, None)
    assert c.gronda == 9.45 and c.quota_terreno == pytest.approx(77.459)   # UN_VOL_QE non è una quota


# ------------------------------------------------------------------------------------------- GeoPackage
def _q(dx, dy, lato=20.0):
    x, y = LON + dx / KX, LAT + dy / KY
    return box(x, y, x + lato / KX, y + lato / KY)


def _gpkg(tmp_path, n=4):
    righe = [{"geom": _q(40 * k, 0), "edi_uso": "01", "edi_ty": "01", "fonte_dbsn": "04", "area": 400.0, "quota_dbsn": 80.0}
             for k in range(n)]
    f = tmp_path / "LO.gpkg"
    DB.scrivi_gpkg(f, righe, {"sigla": "LO", "regione": "lombardia", "data_dbsn": DB.DATA_DBSN})
    DB.scrivi_indice(tmp_path)
    return f


def test_colonne_su_gpkg_gia_fatto(tmp_path):
    f = _gpkg(tmp_path)
    vecchie = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    assert "h_regionale" not in vecchie[0]                             # file senza le colonne: si legge come prima
    assert AR.aggiungi_colonne(f) == [n for n, _ in AR.COLONNE]
    assert AR.aggiungi_colonne(f) == []                                # idempotente
    eds = DB.sagome(f, [DB.nome_cella(LON, LAT)])
    assert len(eds) == 4 and eds[0]["h_regionale"] is None and eds[0]["fonte_regionale"] is None
    pyogrio = pytest.importorskip("pyogrio")
    assert pyogrio.read_info(f, layer="edifici")["features"] == 4      # ancora un GeoPackage valido


def _righe_servizio():
    """Unità volumetriche come le dà il servizio ArcGIS (WGS84 con z): una per sagoma 0, due per la sagoma 1, una
    spostata sulla 2 (sovrapposizione insufficiente), un sotterraneo, nessuna sulla 3."""
    def pz(dx, dy, w, h, z):
        x, y = LON + dx / KX, LAT + dy / KY
        return Polygon([(x, y, z), (x + w / KX, y, z), (x + w / KX, y + h / KY, z), (x, y + h / KY, z)])
    base = {"UN_VOL_EX": "02", "UN_VOL_POR": "01", "DATA_INI": 1222560000000, "CEDIUV": "E"}
    return [({**base, "OBJECTID": 1, "CLASSID": "V1", "UN_VOL_AV": 9.0, "UN_VOL_QE": 9.0}, pz(0, 0, 20, 20, 80.0)),
            ({**base, "OBJECTID": 2, "CLASSID": "V2", "UN_VOL_AV": 6.0, "UN_VOL_QE": 6.0}, pz(40, 0, 10, 20, 80.0)),
            ({**base, "OBJECTID": 3, "CLASSID": "V3", "UN_VOL_AV": 12.0, "UN_VOL_QE": 12.0, "DATA_INI": None},
             pz(50, 0, 9, 20, 80.0)),                                   # senza data: anno dell'edizione
            ({**base, "OBJECTID": 4, "CLASSID": "V4", "UN_VOL_AV": 15.0, "UN_VOL_QE": 15.0}, pz(94, 0, 20, 20, 80.0)),
            ({**base, "OBJECTID": 5, "CLASSID": "V5", "UN_VOL_AV": 3.0, "UN_VOL_QE": 3.0, "UN_VOL_POR": "08"},
             pz(120, 0, 20, 20, 77.0))]


def test_provincia_con_servizio_simulato(tmp_path, monkeypatch):
    f = _gpkg(tmp_path)
    chiamate = []

    def finto(fonte, rq, dest, client=None, pausa=0.5):
        chiamate.append(rq)
        assert Path(dest).parent.exists()
        return _righe_servizio()
    monkeypatch.setattr(AR, "scarica_pezzo", finto)
    lavoro = tmp_path / "lavoro"
    r = AR.elabora_provincia(f, "lombardia", lavoro)
    assert r["pezzi"] == 1 and r["sagome"] == 4 and r["abbinate"] == 2 and r["con_altezza"] == 2
    assert r["scarti_lettura: sotterranei"] == 1 and r["colonne_aggiunte"] and not r["errori"]
    assert not any(lavoro.iterdir())                                   # temporanei cancellati
    con = sqlite3.connect(f)
    righe = con.execute("SELECT fid, h_regionale, quota_regionale, anno_regionale, licenza_regionale, corpi_regionali "
                        "FROM edifici ORDER BY fid").fetchall()
    assert righe[0] == (1, 9.0, 80.0, 2008, "CC BY 4.0 (Regione Lombardia)", 1)
    assert righe[1][1] == 8.8 and righe[1][5] == 2 and righe[1][3] == 2008   # (6·200 + 12·180) / 380, anno del corpo più grande
    assert righe[2][1] is None and righe[3][1] is None
    assert con.execute("SELECT stato, abbinate FROM pezzi_regionali").fetchall() == [("fatto", 2)]
    info = DB.leggi_info(f)["altezze_regionali"]
    assert info["con_altezza"] == 2 and info["anni"] == [2008] and "Regione Lombardia" in info["attribuzione"]
    con.close()
    # seconda volta: il pezzo fatto si salta
    r2 = AR.elabora_provincia(f, "lombardia", lavoro)
    assert r2.get("pezzi_saltati") == 1 and len(chiamate) == 1


def test_provincia_servizio_giu(tmp_path, monkeypatch):
    f = _gpkg(tmp_path)
    monkeypatch.setattr(AR, "scarica_pezzo", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("503")))
    r = AR.elabora_provincia(f, "lombardia", tmp_path / "lavoro")
    assert r["errori"] and r["errori"][0]["errore"] == "503" and r["pezzi_fatti"] == 0


# ------------------------------------------------------------------------------------------- D2
def _e(**k):
    base = {"fid": 1, "h_lidar": None, "anno_volo": None, "pixel_lidar": None, "quota_lidar": None, "quota_dbsn": 80.0,
            "h_regionale": 9.0, "colmo_regionale": None, "quota_regionale": 79.5, "anno_regionale": 2008,
            "fonte_regionale": R.LOMBARDIA.fonte, "licenza_regionale": "CC BY 4.0 (Regione Lombardia)", "corpi_regionali": 1}
    return {**base, **k}


def test_d2_solo_regionale():
    p = DB.proprieta_altezza(_e())
    assert p["origine_altezza"] == "regionale" and p["gronda"] == 9.0 and p["anno_regionale"] == 2008
    assert p["quota_terreno"] == 79.5 and "regionale" in p["fonte_quota"]             # quota regionale prima di quella DBSN
    assert p["attribuzione_altezza"] == R.LOMBARDIA.attribuzione and "altra_misura" not in p


def test_d2_vale_la_regionale_anche_con_lidar_piu_recente():
    """D2 modificata (30/11/2026 pomeriggio): regionale 2008 + LiDAR 2010 → vale la regionale (gronda), il LiDAR resta
    nella scheda come altra misura; la quota resta quella del DTM LiDAR."""
    p = DB.proprieta_altezza(_e(h_lidar=11.0, anno_volo=2010, pixel_lidar=200, quota_lidar=79.8))
    assert p["origine_altezza"] == "regionale" and p["gronda"] == 9.0 and p["anno_regionale"] == 2008
    assert p["altra_misura"] == {"origine": "pst_lidar", "altezza": 11.0, "anno": 2010} and "anno_volo" not in p
    assert p["quota_terreno"] == 79.8 and p["attribuzione_altezza"] == R.LOMBARDIA.attribuzione


def test_d2_altra_misura_pst_con_piu_date_di_volo():
    """07/12/2026: LiDAR PST di una cella con più date di volo come altra misura → `periodo` «2010–2016» (l'anno resta il
    più recente, per i confronti); con una sola data niente `periodo`."""
    p = DB.proprieta_altezza(_e(h_lidar=11.0, anno_volo=2016, periodo_volo="2010–2016", pixel_lidar=200))
    assert p["altra_misura"] == {"origine": "pst_lidar", "altezza": 11.0, "anno": 2016, "periodo": "2010–2016"}
    assert "anno_volo" not in p and "periodo_volo" not in p and p["origine_altezza"] == "regionale"
    p = DB.proprieta_altezza(_e(h_lidar=11.0, anno_volo=2012, periodo_volo="2012", pixel_lidar=200))
    assert p["altra_misura"] == {"origine": "pst_lidar", "altezza": 11.0, "anno": 2012} and "periodo_volo" not in p


def test_d2_regionale_con_piu_corpi_e_lidar_regionale():
    p = DB.proprieta_altezza(_e(h_lidar=11.0, anno_volo=2010, pixel_lidar=200, anno_regionale=2015, colmo_regionale=12.5,
                                corpi_regionali=3))
    assert p["origine_altezza"] == "regionale" and p["gronda"] == 9.0 and p["colmo"] == 12.5 and "anno_volo" not in p
    assert p["altra_misura"] == {"origine": "pst_lidar", "altezza": 11.0, "anno": 2010}
    assert "3 corpi" in p["fonte_altezza"]
    p = DB.proprieta_altezza(_e(h_lidar=12.0, anno_volo=2014, pixel_lidar=800, fonte_lidar="tn_2014"))
    assert p["origine_altezza"] == "regionale" and p["altra_misura"]["origine"] == "lidar_regionale"


def test_d2_regionale_non_valida_vale_il_lidar():
    """Altezza regionale fuori dai limiti (non valida): vale il LiDAR, la regionale resta come altra misura; senza LiDAR
    la sagoma passa a OSM, vicini, GHSL o 9 m."""
    p = DB.proprieta_altezza(_e(h_regionale=0.8, h_lidar=11.0, anno_volo=2010, pixel_lidar=200))
    assert p["origine_altezza"] == "pst_lidar" and p["gronda"] == 11.0
    assert p["altra_misura"] == {"origine": "regionale", "altezza": 0.8, "anno": 2008, "licenza": "CC BY 4.0 (Regione Lombardia)",
                                 "attribuzione": R.LOMBARDIA.attribuzione}
    assert "origine_altezza" not in DB.proprieta_altezza(_e(h_regionale=0.8))
    assert AR.regionale_valida(9.0) and not AR.regionale_valida(None) and not AR.regionale_valida(float("nan"))


def test_senza_regionale_come_prima():
    p = DB.proprieta_altezza(_e(h_regionale=None, h_lidar=11.0, anno_volo=2010, pixel_lidar=200))
    assert p["origine_altezza"] == "pst_lidar" and "altra_misura" not in p


def test_anno_dell_edizione_senza_data():
    g = Polygon([(LON, LAT, 80.0), (LON + 1e-4, LAT, 80.0), (LON + 1e-4, LAT + 1e-4, 80.0), (LON, LAT + 1e-4, 80.0)])
    cs, _ = AR.corpi_regionali([({"CLASSID": "A", "UN_VOL_AV": 7.0, "UN_VOL_QE": 7.0, "UN_VOL_EX": "02", "UN_VOL_POR": "01"}, g),
                                ({"CLASSID": "B", "UN_VOL_AV": 7.0, "UN_VOL_EX": "02", "UN_VOL_POR": "03",
                                  "DATA_INI": "2019-05-22"}, g)], "lombardia", 2025)
    assert [(c["anno"], c["anno_da_data"], c["suolo"]) for c in cs] == [(2025, False, True), (2019, True, False)]
