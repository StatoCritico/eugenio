"""Catasto della Regione Calabria (Derivazioni Superficiali): campione vero del GeoJSON regionale (20/12/2026)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from idro.catasti import calabria as C

CAMPIONE = Path(__file__).parent / "dati" / "catasto_calabria_campione.json"


@pytest.mark.parametrize("testo, atteso", [
    ("2.327,74", 2327.74), ("1902,85", 1902.85), ("248.44", 248.44), ("999.00", 999.0), ("892", 892.0),
    ("1067,50", 1067.5), ("1186.90", 1186.9), ("1.500", 1500.0), ("0.500", 0.5), ("134,10", 134.1),
    (None, None), ("", None), (215.7, 215.7)])
def test_numero_separatori_misti(testo, atteso):
    assert C.numero(testo) == (pytest.approx(atteso) if atteso is not None else None)


def test_campione_vero():
    el = C.leggi(CAMPIONE)
    d = {e["id_fonte"]: e for e in el}
    # 12 punti idroelettrici o di forza motrice (l'irriguo resta fuori): 4 pratiche con presa → 4 centrali e 4 prese,
    # 5 coclee → 5 centrali
    assert Counter(e["tipo"] for e in el) == {"centrale": 9, "presa": 4}
    c = d["cen-07/CZ_2016"]                                        # Satriano: «2.327,74» kW
    a = c["attributi"]
    assert a["potenza_concessione_kw"] == pytest.approx(2327.74) and "potenza_mw" not in a
    assert a["salto_m"] == pytest.approx(54.08 - 11.30) and a["q_media_m3s"] == pytest.approx(5.55)
    assert a["posizione"] == "restituzione" and c["lon"] == pytest.approx(16.5325, abs=1e-4)
    assert d["pre-17"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-07/CZ_2016"}]
    assert d["pre-11"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-17/CZ_2018"}]
    assert d["cen-17/CZ_2018"]["attributi"]["salto_m"] == pytest.approx(19.0)
    # presa senza restituzione: centrale al punto di presa
    m = d["cen-19CZ/2019"]["attributi"]
    assert m["posizione"] == "presa" and "potenza_concessione_kw" not in m and m["q_media_m3s"] == pytest.approx(1.689)
    # forza motrice: tenuta
    assert d["cen-01/CZ/2020"]["attributi"]["uso"] == "forza motrice"
    # coclee: una centrale per punto, con la sua potenza; Tarsia (115.900 l/s per 248 kW) senza portata
    assert d["coc-43"]["attributi"]["potenza_concessione_kw"] == pytest.approx(248.44)
    assert d["coc-43"]["attributi"]["posizione"] == "esatta"
    assert "q_media_m3s" not in d["coc-48"]["attributi"]
    assert sorted(d[f"coc-{i}"]["attributi"]["potenza_concessione_kw"] for i in (59, 60, 61)) == [84.86, 99.79, 238.3]


def test_regole_generali():
    el = C.leggi(CAMPIONE)
    testo = json.dumps(el, ensure_ascii=False)
    for campo in ("INTESTAZIO", "FOGLIO", "PARTICELLA", "foglio", "particella", "titolare"):
        assert campo not in testo
    for e in el:
        assert e["fonte"] == "cat_calabria" and e["attributi"]["licenza"] == "CC BY 4.0" and e["attributi"]["tabella"]
        assert 15.5 < e["lon"] < 17.3 and 37.85 < e["lat"] < 40.2               # WGS84, in Calabria
    centrali = {e["id_fonte"] for e in el if e["tipo"] == "centrale"}
    for e in el:
        for leg in e["attributi"].get("collegato_a") or []:
            assert leg["id"] in centrali
