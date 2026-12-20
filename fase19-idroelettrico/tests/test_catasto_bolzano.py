"""Catasto delle derivazioni di Bolzano: lettura di un campione vero del WFS (6 pratiche, riferimenti catastali svuotati)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from idro.catasti import bolzano as B

CAMPIONE = Path(__file__).parent / "dati" / "catasto_bolzano_campione.json"
# comuni catastali del campione originale, prima di svuotarli (i nomi tedeschi e quelli diversi dal comune)
CATASTALI = ("EPPAN", "PRETTAU", "SANKT PANKRAZ", "LUTTACH", "VAHRN", "PFEFFERSBERG", "NIEDERDORF", "LUTAGO",
             "MONTEPONENTE", "VARNA I")
PARTICELLE = {1671, 786, 137, 2639, 372, 131, 1652, 389, 2643, 2642, 2650}


def _el():
    return B.leggi(CAMPIONE)


def test_contratto():
    assert B.FONTE == "cat_bolzano" and B.LICENZA == "CC0 1.0"
    assert "Bolzano" in B.ATTRIBUZIONE and B.URL.startswith("https://")
    u = B._url(0)
    assert "CQL_FILTER=DER_USE_I%3D%27idroelettrico%27" in u and "CAD_" not in u and "srsName=EPSG%3A25832" in u


def test_conteggi_per_tipo():
    el = _el()
    assert Counter(e["tipo"] for e in el) == {"centrale": 6, "presa": 7, "restituzione": 1}
    assert {e["attributi"]["pratica"] for e in el if e["tipo"] == "centrale"} == {
        "111E0033", "068E0014", "084E0005", "108E0011", "113E0003", "004E0001"}
    assert all(e["fonte"] == "cat_bolzano" and e["attributi"]["licenza"] == "CC0 1.0"
               and e["attributi"]["tabella"] == B.TABELLA for e in el)


def test_presa_collegata_alla_centrale_della_pratica():
    el = _el()
    centrali = {e["attributi"]["pratica"]: e["id_fonte"] for e in el if e["tipo"] == "centrale"}
    for e in el:
        if e["tipo"] == "presa":
            assert e["attributi"]["collegato_a"] == [{"verso": "valle", "id": centrali[e["attributi"]["pratica"]]}]
        if e["tipo"] == "restituzione":
            assert e["attributi"]["collegato_a"] == [{"verso": "monte", "id": centrali[e["attributi"]["pratica"]]}]
    # pratica con due prese: tutte e due sulla stessa centrale
    assert sum(1 for e in el if e["tipo"] == "presa" and e["attributi"]["pratica"] == "068E0014") == 2


def test_posizione_della_centrale():
    el = {e["chiave"]: e for e in _el()}
    # con restituzione: alla restituzione; con due restituzioni, alla più bassa
    c = el["cat_bolzano:c-113E0003"]
    r = [e for e in el.values() if e["tipo"] == "restituzione" and e["attributi"]["pratica"] == "113E0003"]
    assert c["attributi"]["posizione"] == "restituzione" and len(r) == 1
    assert c["attributi"]["quota_m"] < r[0]["attributi"]["quota_m"]
    # senza restituzione: baricentro delle prese
    c = el["cat_bolzano:c-111E0033"]
    prese = [e for e in el.values() if e["tipo"] == "presa" and e["attributi"]["pratica"] == "111E0033"]
    assert c["attributi"]["posizione"] == "baricentro" and len(prese) == 2
    assert abs(c["lon"] - sum(p["lon"] for p in prese) / 2) < 1e-9
    # solo restituzione: la centrale c'è, senza prese né salto
    c = el["cat_bolzano:c-004E0001"]
    assert c["attributi"]["posizione"] == "restituzione" and "salto_m" not in c["attributi"]


def test_campi_numerici():
    el = _el()
    d = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    quote = {f["properties"]["DER_NR"]: f["properties"]["DER_AMOUNT"] for f in d["features"]}
    for e in el:
        if e["tipo"] == "presa":
            # DER_AMOUNT è la quota, non la portata: niente portate inventate
            assert e["attributi"]["quota_m"] == quote[int(e["id_fonte"][2:])]
            assert not any(k.startswith(("q_", "qmax")) for k in e["attributi"])
            if "fiume" in e["attributi"]:          # le prese da sorgente non hanno bacino sotteso
                assert isinstance(e["attributi"].get("bacino_km2"), float) and 0 < e["attributi"]["bacino_km2"] < 1000
    c = next(e for e in el if e["id_fonte"] == "c-084E0005")
    presa = next(e for e in el if e["tipo"] == "presa" and e["attributi"]["pratica"] == "084E0005")
    assert c["attributi"]["salto_m"] == round(presa["attributi"]["quota_m"] - c["attributi"]["quota_m"], 2) > 0
    assert all("potenza_mw" not in e["attributi"] for e in el)


def test_niente_riferimenti_catastali():
    el = _el()
    testo = json.dumps(el, ensure_ascii=False).upper()
    for t in CATASTALI:
        assert t not in testo, t
    for e in el:
        assert not any(k.lower().startswith("cad") or "particella" in k or "titolare" in k for k in e["attributi"])
        assert not (set(v for v in e["attributi"].values() if isinstance(v, (int, float))) & PARTICELLE)
    d = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    assert all(f["properties"].get(k) is None for f in d["features"] for k in ("CAD_MUN_I", "CAD_PARC_N"))


def test_coordinate_in_provincia():
    for e in _el():
        assert 10.38 < e["lon"] < 12.48 and 46.21 < e["lat"] < 47.10, e["chiave"]
