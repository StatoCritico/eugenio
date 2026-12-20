"""Veneto: centrali idroelettriche autorizzate del PTRC 2020, campione vero del WFS (5 centrali su 17, link svuotato)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from idro.catasti import veneto as V

CAMPIONE = Path(__file__).parent / "dati" / "catasto_veneto_campione.json"


def _el():
    return V.leggi(CAMPIONE)


def test_contratto():
    assert V.FONTE == "cat_veneto" and V.LICENZA == "IODL 2.0"
    assert "Regione del Veneto" in V.ATTRIBUZIONE and "IODL 2.0" in V.ATTRIBUZIONE
    assert "srsName=EPSG%3A4326" in V._url() and "outputFormat=application%2Fjson" in V._url()


def test_conteggi_e_potenza():
    el = _el()
    assert Counter(e["tipo"] for e in el) == {"centrale": 5}
    p = {e["nome"]: e["attributi"]["potenza_mw"] for e in el}
    assert p == {"Agordo": 24.0, "Arsie": 34.0, "Fadalto": 210.0, "Sorio Nuova": 14.7, "Soverzene": 221.5}
    assert all(e["attributi"]["posizione"] == "esatta" and e["attributi"]["licenza"] == "IODL 2.0" for e in el)
    assert len({e["id_fonte"] for e in el}) == 5
    # nessuna presa: niente collegamenti
    assert all("collegato_a" not in e["attributi"] for e in el)


def test_niente_gestore():
    testo = json.dumps(_el(), ensure_ascii=False).lower()
    assert "enel" not in testo and "link" not in testo


def test_coordinate_in_veneto():
    for e in _el():
        assert 10.6 < e["lon"] < 13.1 and 44.7 < e["lat"] < 46.7, e["chiave"]
    n = {e["nome"]: e for e in _el()}
    assert abs(n["Soverzene"]["lon"] - 12.3027) < 1e-3 and abs(n["Soverzene"]["lat"] - 46.2010) < 1e-3


def test_coordinate_in_metri(tmp_path):
    # se il servizio rispondesse in EPSG:3003 (il sistema dei dati), si riproietta
    f = tmp_path / "v.json"
    f.write_text(json.dumps({"type": "FeatureCollection", "crs": {"type": "name", "properties": {
        "name": "urn:ogc:def:crs:EPSG::3003"}}, "features": [{"type": "Feature", "id": "x.16", "geometry": {
            "type": "Point", "coordinates": [1754833.6087519, 5121702.17536544]}, "properties": {
            "impianto": "Soverzene", "potenza mw": "221.5"}}]}), encoding="utf-8")
    e = V.leggi(f)[0]
    assert abs(e["lon"] - 12.3027) < 1e-3 and abs(e["lat"] - 46.2010) < 1e-3 and e["id_fonte"] == "16"
