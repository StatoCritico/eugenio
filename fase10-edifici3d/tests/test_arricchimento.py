"""Arricchimento (31/12/2026): mappature verso il DPR 412/93, fusione delle fonti, uso misto, epoca, piani, licenze."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from edifici3d import arricchimento as A, piani as PI  # noqa: E402

R = A.regole()


def test_mappe_solo_categorie_note():
    note = set(R["categorie"])
    mappe = [R[k] for k in ("dbsn_uso", "dbsn_tipo", "dbtr_uso", "overture_subtype", "istat21_tipo", "catasto")] + list(R["osm"].values())
    assert all(v in note for m in mappe for v in m.values())
    assert {k for f in R["fiducia"].values() for k in f} - {"base"} <= note


@pytest.mark.parametrize("uso,ty,atteso", [
    ("0101", "01", "E.1(1)"), ("05", "01", "E.4(2)"), ("030102", "01", "E.3"), ("030301", "01", "E.7"), ("0801", "01", "E.8"),
    ("1202", "01", "E.1(3)"), ("11", "01", "E.1(1)"), ("0702", "01", "E.5"), ("100202", "01", "E.6(2)"), ("0101", "23", "NR"),
    ("0101", "11", "E.4(2)"), ("0904", "01", "NR"), ("060301", "01", "E.2")])
def test_dbsn(uso, ty, atteso):
    assert A.uso_dbsn(uso, ty)["categoria"] == atteso


def test_dbsn_non_definito_e_vuoto():
    assert A.uso_dbsn("93", "01") is None and A.uso_dbsn("95", "93") is None and A.uso_dbsn(None) is None


@pytest.mark.parametrize("v,cod,atteso", [(101, "0101", "E.1(1)"), (102, "0102", "NR"), (5, "05", "E.4(2)"), (30102, "030102", "E.3"),
                                          (705, "0705", "E.1(3)"), ("801.0", "0801", "E.8"), (100202, "100202", "E.6(2)")])
def test_dbtr(v, cod, atteso):
    assert A.codice_dbtr(v) == cod and A.uso_dbtr(v)["categoria"] == atteso


def test_dbtr_non_assegnato():
    assert A.uso_dbtr(98) is None and A.uso_dbtr(None) is None and A.uso_dbtr("abc") is None


def test_osm():
    assert A.uso_osm({"building": "yes"}) is None and A.uso_osm({"building": "farm"}) is None
    assert A.uso_overture("agricultural", "farm")["categoria"] == "NR"
    assert A.uso_osm({"building": "yes", "amenity": "school"})["categoria"] == "E.7"
    assert A.uso_osm({"building": "apartments", "shop": "bakery"})["categoria"] == "E.1(1)"     # uso misto, non negozio
    assert A.uso_osm({"building": "yes", "shop": "vacant"}) is None
    assert A.uso_overture("commercial", "hotel")["categoria"] == "E.1(3)" and A.uso_overture() is None


def test_catasto():
    assert [A.uso_catasto(x)["categoria"] for x in ("A/2", "a03", "A/10", "C/6", "D/2", "B 5")] == \
        ["E.1(1)", "E.1(1)", "E.2", "NR", "E.1(3)", "E.7"]
    assert A.uso_catasto("X/1") is None and A.uso_catasto(None) is None


def test_fusione_specifico_batte_predefinito():
    e = A.fondi_uso([A.uso_dbsn("0101"), A.uso_osm({"building": "hotel"})], 300)
    assert e["categoria"] == "E.1(3)" and e["contraddizioni"] and not e["predefinito"]
    assert e["fiducia"] == pytest.approx(0.55)              # il predefinito non conta come contraddizione


def test_fusione_accordo_disaccordo_e_origine():
    solo = A.fondi_uso([A.uso_dbsn("0801")])["fiducia"]
    assert A.fondi_uso([A.uso_dbsn("0801"), A.uso_osm({"building": "industrial"})])["fiducia"] == pytest.approx(solo + 0.1)
    assert A.fondi_uso([A.uso_dbsn("0801"), A.uso_dbtr(801)])["fiducia"] == pytest.approx(solo)       # stessa origine
    c = A.fondi_uso([A.uso_dbsn("0702"), A.uso_osm({"building": "industrial"})])      # il commerciale del DBSN è debole
    assert c["categoria"] == "E.8" and c["fiducia"] == pytest.approx(0.25) and len(c["contraddizioni"]) == 1


def test_fusione_utente_vince_e_sezione_ultima():
    u = A.testimonianza("utente", "E.2", "dichiarato")
    assert A.fondi_uso([A.uso_dbsn("0801"), u])["categoria"] == "E.2"
    assert A.fondi_uso([A.uso_dbsn("0101"), A.uso_istat21(12)])["categoria"] == "E.1(1)"
    assert A.fondi_uso([None, A.uso_istat21("9.0")])["categoria"] == "E.3"
    assert A.fondi_uso([None])["categoria"] is None


def test_piccola_sagoma():
    assert "pertinenza" in A.fondi_uso([A.uso_dbsn("01")], 30)["nota"] and "nota" not in A.fondi_uso([A.uso_dbsn("01")], 90)


def test_uso_misto():
    assert A.uso_misto("E.1(1)", {"E.1(1)": 75, "E.5": 25}) == [{"categoria": "E.1(1)", "quota": 0.75, "ipotesi": False},
                                                                {"categoria": "E.5", "quota": 0.25, "ipotesi": False}]
    m = A.uso_misto("E.1(1)", None, "E.5", 4)
    assert [x["quota"] for x in m] == [0.75, 0.25] and all(x["ipotesi"] for x in m)
    assert len(A.uso_misto("E.1(1)", None, "E.5", 1)) == 1 and A.uso_misto(None) == []


def test_epoca():
    e = A.epoca({"E8": 1, "E11": 6, "E12": 3})
    assert (e["da"], e["a"], e["classe"], e["fiducia"], e["livello"]) == (1961, 1970, "1961–1970", 0.6, "sezione")
    assert A.epoca({"E8": 9})["classe"] == "prima del 1919" and A.epoca({"E16": 9})["classe"] == "dopo il 2005"
    assert A.epoca({"E8": 2})["classe"] is None and A.epoca(None)["fiducia"] == 0
    a = A.epoca({"E8": 9}, "1987-05-01", "OpenStreetMap start_date", "ODbL 1.0")
    assert a["da"] == 1987 and a["livello"] == "edificio" and a["licenza"] == "ODbL 1.0"


def test_piani_regole_attive():
    p = {"gronda": 14.4, "uso": "residenziale"}
    e = A.piani(p, interpiano_sezione=2.8)                                      # la sezione ISTAT non conta (31/12/2026)
    assert (e["piani"], e["interpiano"], e["min"], e["max"]) == (4, 3.5, 3, 5) and e["piani"] == PI.piani_corpo(p)["piani"]
    assert A.piani(p, piani_utente=6)["fiducia"] == 1.0
    assert A.piani({"gronda": 12, "uso": "culto"})["piani"] is None


def test_per_licenza():
    d = A.per_licenza([A.uso_dbsn("0101"), A.uso_osm({"building": "house"}), A.uso_istat21(12), None])
    assert {k: len(v) for k, v in d.items()} == {"ODbL 1.0": 2, "CC BY 4.0": 1}
