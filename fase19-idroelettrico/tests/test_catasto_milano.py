"""Catasto della Città metropolitana di Milano (punti di presa SIPIUI): campione vero dell'API Socrata (20/12/2026)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from idro.catasti import milano as M

CAMPIONE = Path(__file__).parent / "dati" / "catasto_milano_campione.json"


def test_campione_vero():
    el = M.leggi(CAMPIONE)
    d = {e["id_fonte"]: e for e in el}
    # 14 righe idroelettriche = 7 punti ripetuti due volte, in 4 pratiche; la presa irrigua resta fuori
    assert Counter(e["tipo"] for e in el) == {"centrale": 4, "presa": 7}
    c = d["cen-MI021108232009"]                                    # Cassano d'Adda: 3 prese
    a = c["attributi"]
    assert a["posizione"] == "presa" and a["n_prese"] == 3
    assert a["q_media_m3s"] == pytest.approx((76363 + 9211 + 20100) / 1000.0)
    assert c["lon"] == pytest.approx(9.526963, abs=1e-5)           # alla presa con la portata maggiore (76.363 l/s)
    assert c["nome"] == "Derivazione MI021108232009 – Cassano D'Adda"
    for p in ("pre-39828", "pre-39829", "pre-39830"):
        assert d[p]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-MI021108232009"}]
    assert d["pre-39829"]["attributi"]["q_media_m3s"] == pytest.approx(20.1) and "comune" not in d["pre-39829"]["attributi"]
    assert "q_media_m3s" not in d["cen-MI03095082020"]["attributi"]          # portata non indicata
    assert d["cen-MI03299001996"]["attributi"]["q_media_m3s"] == pytest.approx(1.05)


def test_regole_generali():
    el = M.leggi(CAMPIONE)
    testo = json.dumps(el, ensure_ascii=False)
    for campo in ("foglio", "mappale", "cod_pozzo", "titolare"):
        assert campo not in testo
    centrali = {e["id_fonte"] for e in el if e["tipo"] == "centrale"}
    for e in el:
        assert e["fonte"] == "cat_milano" and e["attributi"]["licenza"] == "CC0 1.0" and e["attributi"]["tabella"]
        assert 8.6 < e["lon"] < 9.65 and 45.15 < e["lat"] < 45.7              # WGS84, area metropolitana di Milano
        for leg in e["attributi"].get("collegato_a") or []:
            assert leg["id"] in centrali
