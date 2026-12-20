"""Catasto della Regione Liguria (Derivazioni Idriche, strato M1916): campione vero del WFS (20/12/2026).

Il campione è la risposta GeoJSON completa del WFS (EPSG:3003) per dieci pratiche scelte apposta: le grandi GDE00512/G
(gronde Penna e Sturla con gli «sbocchi» e il lago di Giacopiane), SVD1600026/G (quattro salti, prese e restituzioni
nello strato delle grandi), IMD293/G (Roja, presa e restituzione) e GDE00119-I/G (Lavezze, senza restituzione); le
piccole SVD0000475 e SVD0002057 (restituzioni nello strato L6305), SVD0000958 (restituzione nello strato delle piccole,
con portata negativa), SVD0500116 (due prese, nessuna restituzione), GDE4225 (solo restituzione, idroelettrico negli
«altri usi») e GDE0001 (record di prova). `concessionari`, `rif_catastali_punto` e `oggetto` sono svuotati.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from idro.catasti import liguria as L

CAMPIONE = Path(__file__).parent / "dati" / "catasto_liguria_campione.json"


@pytest.fixture(scope="module")
def el():
    return L.leggi(CAMPIONE)


def _d(el):
    return {e["id_fonte"]: e for e in el}


def test_conteggi_per_tipo(el):
    # 9 pratiche (GDE0001 è un record di prova, scartato); 29 prese, 4 restituzioni in più, 2 sbocchi di gronda
    assert Counter(e["tipo"] for e in el) == {"centrale": 9, "presa": 29, "restituzione": 4, "opera_idraulica": 2}
    assert not any(e["attributi"].get("pratica") == "GDE0001" for e in el)
    assert all(e["fonte"] == "cat_liguria" and e["attributi"]["licenza"] == "CC BY 4.0" for e in el)
    assert all(e["attributi"]["tabella"].startswith("Regione Liguria M1916:L630") for e in el)


def test_centrali_posizione_potenza(el):
    d = _d(el)
    roja = d["cen-IMD293/G"]["attributi"]
    assert roja["posizione"] == "restituzione" and roja["potenza_concessione_kw"] == pytest.approx(5613.4)
    assert roja["q_media_m3s"] == pytest.approx(5.191) and roja["qmax_m3s"] == pytest.approx(8.5)
    assert roja["tipo_derivazione"] == "grande" and roja["stato"] == "in esercizio" and roja["scadenza"] == "2029-03-31"
    assert "potenza_mw" not in roja                    # potenza di concessione, non installata
    # senza restituzione: centrale al punto della derivazione
    lav = d["cen-GDE00119-I/G"]
    assert lav["attributi"]["posizione"] == "derivazione" and lav["attributi"]["potenza_concessione_kw"] == 3190
    assert (lav["lon"], lav["lat"]) == (d["pre-11006603"]["lon"], d["pre-11006603"]["lat"])
    # gronde: centrale al punto con la potenza (lago di Giacopiane), gli sbocchi sono opere idrauliche
    gia = d["cen-GDE00512/G"]
    assert gia["attributi"]["posizione"] == "derivazione" and gia["attributi"]["potenza_concessione_kw"] == pytest.approx(5438.24)
    assert gia["attributi"]["n_prese"] == 16
    assert {d[k]["attributi"]["opera"] for k in ("opi-11010751", "opi-11010752")} == {"sbocco di gronda"}
    # quattro salti con potenze diverse (110 + 240 kW): sommate; centrale alla restituzione con la portata più grande
    sv = d["cen-SVD1600026/G"]["attributi"]
    assert sv["potenza_concessione_kw"] == pytest.approx(350) and sv["posizione"] == "restituzione"
    assert sv["n_prese"] == 4
    # restituzione nello strato delle piccole (portata negativa) e nello strato L6305
    assert d["cen-SVD0000958"]["attributi"]["posizione"] == "restituzione"
    assert d["cen-SVD0000958"]["attributi"]["stato"] == "in istruttoria"
    assert d["cen-SVD0000475"]["attributi"]["potenza_concessione_kw"] == 56
    assert d["cen-SVD0000475"]["attributi"]["tabella"] == "Regione Liguria M1916:L6305"
    # potenza 0 = non compilata: niente potenza
    assert "potenza_concessione_kw" not in d["cen-SVD0000958"]["attributi"]
    # solo restituzione, idroelettrico come «altro uso»
    assert d["cen-GDE4225"]["attributi"]["posizione"] == "restituzione"


def test_collegamenti(el):
    d = _d(el)
    centrali = {k for k, e in d.items() if e["tipo"] == "centrale"}
    for e in el:
        if e["tipo"] == "centrale":
            continue
        leg = e["attributi"]["collegato_a"]
        assert len(leg) == 1 and leg[0]["id"] in centrali
        assert leg[0]["verso"] == ("monte" if e["tipo"] == "restituzione" else "valle")
        assert leg[0]["id"] == f"cen-{e['attributi']['pratica']}"
    assert sum(1 for e in el if e["tipo"] == "presa" and e["attributi"]["collegato_a"][0]["id"] == "cen-SVD1600026/G") == 4
    # le restituzioni in più della SV32 (tre) e di SVD0002057 (una)
    assert Counter(e["attributi"]["pratica"] for e in el if e["tipo"] == "restituzione") == {"SVD1600026/G": 3, "SVD0002057": 1}
    p = d["pre-11006603"]["attributi"]
    assert p["q_media_m3s"] == pytest.approx(1.306) and p["tipo_presa"] == "presa superficiale"
    assert p["potenza_concessione_kw"] == 3190 and p["stato_concessione"] == "in esercizio"


def test_niente_titolari_ne_catasto(el):
    testo = json.dumps(el, ensure_ascii=False)
    for vietato in ("concessionari", "rif_catastali", "FOGLIO", "MAPPALE", "titolare", "nome_comune_conc"):
        assert vietato not in testo
    grezzo = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    for fc in grezzo["strati"].values():
        for f in fc["features"]:
            assert f["properties"]["concessionari"] in ("", None)       # svuotati anche nel campione
            assert f["properties"]["rif_catastali_punto"] in ("", None)
    assert all("oggetto" not in e["attributi"] for e in el)


def test_coordinate_wgs84_in_liguria(el):
    lo0, la0, lo1, la1 = L.BBOX
    assert all(lo0 < e["lon"] < lo1 and la0 < e["lat"] < la1 for e in el)
    roja = _d(el)["cen-IMD293/G"]
    assert roja["lon"] == pytest.approx(7.5441, abs=1e-3) and roja["lat"] == pytest.approx(43.8735, abs=1e-3)


def test_scarica_pagina_e_chiede_solo_i_campi(tmp_path, monkeypatch):
    grezzo = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    chiesti = []
    monkeypatch.setattr(L, "PAGINA", 3)

    def finto(url, timeout=180):
        from urllib.parse import parse_qs, urlsplit
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        chiesti.append(q)
        fc = grezzo["strati"][q["typeNames"].split(":")[1]]
        i = int(q["startIndex"])
        return json.dumps({**fc, "numberMatched": len(fc["features"]),
                           "features": fc["features"][i:i + int(q["count"])]}).encode()

    monkeypatch.setattr(L.I, "_apri", finto)
    f = L.scarica(tmp_path / "liguria.json")
    d = json.loads(f.read_text(encoding="utf-8"))
    assert [len(d["strati"][s]["features"]) for s in ("L6303", "L6304", "L6305")] == [29, 10, 4]
    assert len(chiesti) == 10 + 4 + 2                  # pagine da 3: 29 → 10, 10 → 4, 4 → 2
    assert all("IDRO" in q["CQL_FILTER"] and "concessionari" not in q["propertyName"] for q in chiesti)
    for fc in d["strati"].values():
        for x in fc["features"]:
            assert set(x["properties"]) == set(L.CAMPI)
    assert Counter(e["tipo"] for e in L.leggi(f)) == Counter(e["tipo"] for e in L.leggi(CAMPIONE))
