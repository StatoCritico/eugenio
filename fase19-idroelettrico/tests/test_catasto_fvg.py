"""Catasto delle utilizzazioni d'acqua del Friuli Venezia Giulia (IRDAT, WFS IDROGRAF): campione vero del 20/12/2026,
letto dal browser dell'app di Paolo (8 pratiche, quattro strati, EPSG:6708)."""
from __future__ import annotations

import json
import urllib.parse
from collections import Counter
from pathlib import Path

import pytest

from idro.catasti import fvg as F

CAMPIONE = Path(__file__).parent / "dati" / "catasto_fvg_campione.json"


@pytest.fixture(scope="module")
def el():
    return F.leggi(CAMPIONE)


def test_conteggi(el):
    # 9 opere nello strato impianti, di cui 8 centrali (una vasca resta fuori) + 1 centrale stimata (PN/IPD/1164/2:
    # solo la presa); 10 prese superficiali + 1 presa da canale; 7 restituzioni superficiali + 1 restituzione in canale
    assert Counter(e["tipo"] for e in el) == {"centrale": 9, "presa": 11, "restituzione": 8}
    assert not any(e["id_fonte"] == "cen-29996" for e in el)                  # la vasca


def test_numeri_e_collegamenti(el):
    d = {e["id_fonte"]: e for e in el}
    a = d["cen-30678"]["attributi"]                                           # Barcis, Cellina
    assert a["potenza_concessione_kw"] == pytest.approx(389.23) and "potenza_mw" not in a
    assert a["salto_m"] == pytest.approx(3.9) and a["q_media_m3s"] == pytest.approx(10.18)
    assert a["qmax_m3s"] == pytest.approx(16.0) and a["scadenza"] == "2055-03-13"
    assert a["fiume"] == "Torrente Cellina" and a["comune"] == "Barcis" and a["posizione"] == "esatta"
    assert d["pre-26297"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-30678"}]
    assert d["res-27458"]["attributi"]["collegato_a"] == [{"verso": "monte", "id": "cen-30678"}]
    # due prese di una centrale: portate sommate (44 + 39 l/s), salto di concessione 159,7 m → circa 130 kW
    e = d["cen-29534"]["attributi"]
    assert e["q_media_m3s"] == pytest.approx(0.083) and e["salto_m"] == pytest.approx(159.7)
    assert 9.81 * e["q_media_m3s"] * e["salto_m"] == pytest.approx(e["potenza_concessione_kw"], rel=0.01)
    # salto dalle quote quando manca il campo: Spilimbergo 138,45 − 134,60
    assert d["cen-31313"]["attributi"]["salto_m"] == pytest.approx(3.85)
    assert d["cen-31313"]["attributi"]["stato"] == "in progetto"
    # pratica con due centrali: presa e restituzione vanno alla centrale con lo stesso numero d'opera
    assert d["pre-34763"]["attributi"]["collegato_a"][0]["id"] == "cen-34765"
    assert d["pre-38721"]["attributi"]["collegato_a"][0]["id"] == "cen-36800"
    assert d["res-36684"]["attributi"]["collegato_a"][0]["id"] == "cen-36800"
    assert "potenza_concessione_kw" not in d["cen-34765"]["attributi"]       # 0 kW nel dato = non compilato
    # nodi dei canali: presa da canale collegata alla centrale del consorzio
    n = d["nod-32845"]["attributi"]
    assert n["tipo_presa"] == "da canale" and n["collegato_a"] == [{"verso": "valle", "id": "cen-31191"}]
    # pratica senza centrale nello strato impianti: centrale stimata alla presa
    s = d["cen-p-PN/IPD/1164/2"]
    assert s["attributi"]["centrale_stimata"] is True and s["attributi"]["posizione"] == "presa"
    assert d["pre-26397"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "cen-p-PN/IPD/1164/2"}]


def test_regole_generali(el):
    testo = json.dumps(el, ensure_ascii=False)
    for campo in ("DESCRIZIONE", "DECRETO", "titolare", "concessionario", "Foglio", "Mappale", "codice_fiscale"):
        assert campo not in testo
    centrali = {e["id_fonte"] for e in el if e["tipo"] == "centrale"}
    for e in el:
        a = e["attributi"]
        assert e["fonte"] == "cat_fvg" and a["licenza"] == F.LICENZA and a["tabella"].startswith("IRDAT IDROGRAF:")
        assert F.BBOX[0] < e["lon"] < F.BBOX[2] and F.BBOX[1] < e["lat"] < F.BBOX[3]      # WGS84, in FVG
        for leg in a.get("collegato_a") or []:
            assert leg["id"] in centrali
        if e["tipo"] != "centrale":
            assert a["collegato_a"]


def test_fiume_e_richiesta():
    assert F.fiume("TorrenteCellina") == "Torrente Cellina"
    assert F.fiume("RoggiaDestra di Spilimbergo detta di Lestans") == "Roggia Destra di Spilimbergo detta di Lestans"
    assert F.fiume(None) is None
    for nome, (tipo, campi) in F.STRATI.items():
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(F._url(tipo, campi, 1000)).query)
        assert q["cql_filter"] == ["USO LIKE '%Idroelettric%'"] and q["startIndex"] == ["1000"]
        assert "DESCRIZIONE" not in q["propertyName"][0] and "DECRETO_CONCESSIONE" not in q["propertyName"][0]
        assert q["propertyName"][0].endswith("SHAPE")


def test_scarica_a_pagine(tmp_path, monkeypatch):
    """`scarica` usa impianti._apri e chiede le pagine finché il WFS ne dà meno di PAGINA."""
    vero = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    chiamate = []
    monkeypatch.setattr(F, "PAGINA", 2)

    def finto(url, timeout=180):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        nome = {v[0]: k for k, v in F.STRATI.items()}[q["typeNames"][0]]
        i = int(q["startIndex"][0])
        chiamate.append((nome, i))
        s = vero[nome]
        return json.dumps({"crs": s["crs"], "numberMatched": len(s["features"]),
                           "features": s["features"][i:i + 2]}).encode()

    monkeypatch.setattr(F.I, "_apri", finto)
    f = F.scarica(tmp_path / "fvg.json")
    d = json.loads(f.read_text(encoding="utf-8"))
    assert [len(d[k]["features"]) for k in F.STRATI] == [9, 10, 7, 2]
    assert ("impianti", 8) in chiamate and ("nodi", 2) not in chiamate
    assert Counter(e["tipo"] for e in F.leggi(f)) == {"centrale": 9, "presa": 11, "restituzione": 8}
