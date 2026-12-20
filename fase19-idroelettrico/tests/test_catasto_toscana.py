"""Catasto della Regione Toscana (BDSRI, punti con tipologia idroelettrica): campione vero estratto dal database del
20/11/2020 (scaricato il 20/12/2026)."""
from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path

import pytest

from idro.catasti import toscana as T

CAMPIONE = Path(__file__).parent / "dati" / "catasto_toscana_campione.json"


def test_campione_vero():
    el = T.leggi(CAMPIONE)
    d = {e["id_fonte"]: e for e in el}
    # GD2 (5 prese: 3 + 2) → 2 impianti (11.140 e 545 kW); PC0000539 → 2 impianti; PC0000822 (2 prese) → 1; PC0000816 → 1;
    # PC0000016 → 1 mulino
    assert Counter(e["tipo"] for e in el) == {"centrale": 6, "presa": 10, "mulino": 1}
    g = d["cen-16011729"]                                           # GD2, presa con 3.931 l/s
    a = g["attributi"]
    assert g["nome"] == "Derivazione GD2 (1)" and a["potenza_concessione_kw"] == 11140 and a["salto_m"] == 185.8
    assert a["n_prese"] == 3 and a["posizione"] == "presa" and "potenza_mw" not in a
    assert a["q_media_m3s"] == pytest.approx((1528 + 3931) / 1000.0)      # 16011723 + 16011729 (16011734: QCO 0)
    assert d["pre-16011734"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-16011729"}]  # senza PME
    assert d["pre-16011724"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-16011726"}]  # 545 kW
    assert d["cen-16011726"]["attributi"]["potenza_concessione_kw"] == 545
    assert {d["cen-16011949"]["attributi"]["potenza_concessione_kw"], d["cen-16011950"]["attributi"]["potenza_concessione_kw"]} == {79.43, 21.99}
    c = d["cen-16012027"]["attributi"]
    assert c["n_prese"] == 2 and c["q_media_m3s"] == pytest.approx(1.208)
    assert d["pre-16012028"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-16012027"}]
    m = d["mul-16011745"]
    assert m["attributi"]["potenza_concessione_kw"] == pytest.approx(2.235) and "q_media_m3s" not in m["attributi"]
    # coordinate da EPSG:3003: Lunigiana
    assert g["lon"] == pytest.approx(9.849, abs=0.002) and g["lat"] == pytest.approx(44.413, abs=0.002)


def test_regole_generali():
    el = T.leggi(CAMPIONE)
    testo = json.dumps(el, ensure_ascii=False)
    assert "titolare" not in testo and "foglio" not in testo
    centrali = {e["id_fonte"] for e in el if e["tipo"] == "centrale"}
    for e in el:
        assert e["fonte"] == "cat_toscana" and e["attributi"]["licenza"] == "CC BY 4.0" and e["attributi"]["tabella"]
        assert 9.6 < e["lon"] < 10.35 and 43.9 < e["lat"] < 44.5               # WGS84, Massa-Carrara
        for leg in e["attributi"].get("collegato_a") or []:
            assert leg["id"] in centrali


def test_estrai_dal_database(tmp_path):
    """`estrai` legge solo i punti con la tipologia idroelettrica e solo le chiavi utili (schema vero, righe vere)."""
    db = tmp_path / "bdsri.sqlite"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE bdsri (id_reg integer PRIMARY KEY, id_orig varchar(50), cox double, coy double, pro varchar(2),
                            cpt integer, fnt integer, dat date);
        CREATE TABLE bdsri_tab_val (uid integer primary key, id_reg integer, id_tip integer, sig_tip varchar(50),
                                    des_tip varchar(254), val double, des_val text, uni_mis text, fnt integer,
                                    des_fnt char(50), dat date);
        INSERT INTO bdsri VALUES (16011723, 'GD2', 1565702.0, 4912485.0, 'MS', 8, 1, '2007-10-31');
        INSERT INTO bdsri VALUES (15000001, 'X', 1600000.0, 4800000.0, 'FI', 1, 1, '2007-10-31');
        INSERT INTO bdsri_tab_val VALUES (930704, 16011723, 11, 'QCO', 'Portata Concessa', NULL, '1528', 'l/s', 1, 'Province', '2007-10-31');
        INSERT INTO bdsri_tab_val VALUES (930706, 16011723, 49, 'SAL', 'Salto', NULL, '185.8', NULL, 1, 'Province', '2007-10-31');
        INSERT INTO bdsri_tab_val VALUES (930707, 16011723, 62, 'TID', 'Tipologia Idroelettrica', 1.0, 'Centrale Idroelettrica', NULL, 1, 'Province', '2007-10-31');
        INSERT INTO bdsri_tab_val VALUES (930708, 16011723, 63, 'PME', 'Potenza Nominale', NULL, '11140', 'KW', 1, 'Province', '2007-10-31');
        INSERT INTO bdsri_tab_val VALUES (1, 16011723, 99, 'CON', 'Contatore', NULL, 'NO', NULL, 1, 'Province', '2007-10-31');
        INSERT INTO bdsri_tab_val VALUES (2, 15000001, 1, 'USO', 'Uso primario', 4.0, 'Industriale', NULL, 1, 'Province', '2007-10-31');
    """)
    con.commit()
    con.close()
    punti = T.estrai(db)
    assert [p["id_reg"] for p in punti] == [16011723]
    assert set(punti[0]["valori"]) == {"QCO", "SAL", "TID", "PME"}
    assert punti[0]["valori"]["PME"] == {"valore": "11140", "unita": "KW"}
