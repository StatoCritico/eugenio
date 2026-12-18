"""Prove di `fv_vincoli.rete_rtn` (18/12/2026, decisione di Paolo, opzione B): linea AT/AAT e stazione RTN più vicine a
qualunque distanza, per raggi crescenti; nell'analisi (risposta, confronto, risposte brevi, scheda, fonti) senza cambiare
gli effetti degli strati. Archivi sintetici nello stesso formato di `strati_infrastrutture` (nessuna rete)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from shapely.geometry import LineString, Point, box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fv_vincoli import analisi as FA, archivio as FR, rete_rtn as RT  # noqa: E402

T = box(12.500, 44.020, 12.506, 44.024)          # ~480 × 445 m vicino a Rimini


def _archivi(d: Path, linee=True, stazioni=True):
    if linee:
        FR.scrivi_archivio(d / "linee_elettriche_at.sqlite", {"id": "linee_elettriche_at", "licenza": "ODbL 1.0"}, [
            # linea AAT a ~35 km (fuori dai primi due raggi) e linea AT a ~4 km: vince quella a 4 km (secondo raggio)
            (LineString([(12.95, 43.80), (12.95, 44.30)]), "Linea 380 kV Prova", "linea_aat",
             {"osm": "way/1", "voltage": "380000", "operator": "Terna"}),
            (LineString([(12.56, 44.00), (12.56, 44.05)]), "", "linea_at", {"osm": "way/2", "voltage": "132000;20000"}),
        ])
    if stazioni:
        FR.scrivi_archivio(d / "stazioni_elettriche.sqlite", {"id": "stazioni_elettriche", "licenza": "ODbL 1.0"}, [
            # cabina primaria vicina (non conta: non è RTN) e stazione RTN a ~60 km (terzo raggio superato, quarto)
            (box(12.5090, 44.0210, 12.5100, 44.0220), "CP Vicina", "cabina_primaria", {"osm": "way/10", "voltage": "132000"}),
            (box(13.2500, 44.0200, 13.2520, 44.0215), "SE San Martino", "stazione_rtn",
             {"osm": "way/11", "voltage": "380000;132000", "operator": "Terna"}),
        ])


def test_tensioni_e_testi():
    assert RT.tensioni_kv("380000;150000;150000") == [380, 150]
    assert RT.tensione_testo("132000;20000") == "132/20 kV"
    assert RT.tensione_testo("") == "" and RT.tensioni_kv(None) == []
    assert RT.gestore({"owner": "Terna"}) == "Terna" and RT.gestore({}) == RT.GESTORE_IGNOTO
    assert RT.km_testo(850) == "850 m" and RT.km_testo(12345) == "12,3 km" and RT.km_testo(1234567) == "1.234,6 km"


def test_piu_vicine_per_raggi_crescenti(tmp_path):
    _archivi(tmp_path)
    r = RT.vicine(T, tmp_path)
    assert r["disponibile"] is True and r["nota"] == ""
    li, st = r["linea"], r["stazione"]
    assert li["tipo"] == "linea_at" and li["tensione"] == "132/20 kV" and li["tipo_testo"] == "linea AT"
    assert 4000 < li["distanza_m"] < 4500                       # 0,054° di longitudine a 44° N ≈ 4,3 km
    assert li["gestore"] == RT.GESTORE_IGNOTO and li["nome"] == ""
    assert abs(li["lon"] - 12.56) < 1e-6                          # punto della linea più vicino al terreno
    # la cabina primaria a 300 m non è una stazione RTN: vale quella a ~59 km, trovata col raggio di 150 km
    assert st["nome"] == "SE San Martino" and st["gestore"] == "Terna" and st["tensione"] == "380/132 kV"
    assert 55_000 < st["distanza_m"] < 62_000
    assert r["nota_distanza"] == "Distanza in linea d'aria; posizioni da OpenStreetMap (ODbL), indicative"
    assert r["nota_capacita"] == "Capacità di connessione: non ancora pubblicata da Terna"
    assert "OpenStreetMap" in r["attribuzione"] and "ODbL" in r["attribuzione"]
    assert "cavidotto" not in str(r).lower()
    piatti = RT.campi_piatti(r)
    assert piatti["linea_at_m"] == li["distanza_m"] and piatti["stazione_rtn_m"] == st["distanza_m"]
    assert RT.testo_stazione(st).startswith("SE San Martino (380/132 kV, Terna) a ")


def test_raggio_esatto_non_sceglie_un_elemento_piu_lontano(tmp_path):
    """Un elemento trovato nel riquadro di r ma oltre r non si accetta: col raggio dopo può comparirne uno più vicino
    fuori dal riquadro di prima (diagonale del riquadro)."""
    FR.scrivi_archivio(tmp_path / "stazioni_elettriche.sqlite", {}, [
        (Point(12.503 + 0.024, 44.022 + 0.017), "Diagonale", "stazione_rtn", {"voltage": "220000"}),   # ~2,6 km, nel riquadro di 2 km
        (Point(12.503, 44.022 + 0.0205), "Nord", "stazione_rtn", {"voltage": "220000"}),               # ~2,1 km, fuori
    ])
    st = RT.vicine(T, tmp_path, raggi_km=(2, 10))["stazione"]
    assert st["nome"] == "Nord"


def test_nessun_archivio_e_niente_entro_il_raggio(tmp_path):
    r = RT.vicine(T, tmp_path)
    assert r["disponibile"] is False and r["linea"] is None and "non ancora preparato" in r["nota"]
    assert RT.vicine(T, None)["disponibile"] is False
    _archivi(tmp_path, linee=False)
    r = RT.vicine(T, tmp_path, raggi_km=(2, 10))
    assert r["disponibile"] is True and r["stazione"] is None and r["linea"] is None
    assert "nessuna stazione RTN entro 10 km" in r["nota"] and "linee AT" in r["nota"]


def test_cercatore_punto(tmp_path):
    _archivi(tmp_path)
    with RT.Cercatore(tmp_path) as c:
        st = c.stazione_punto(12.5095, 44.0215)
        assert st["nome"] == "SE San Martino"
        r = c.vicine(Point(12.56, 44.02))
        assert r["linea"]["distanza_m"] == 0


@pytest.fixture()
def senza_moduli(monkeypatch):
    monkeypatch.setattr(FA, "modulo", lambda n: None)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: None)


def test_nell_analisi_senza_cambiare_gli_effetti(tmp_path, senza_moduli):
    _archivi(tmp_path)
    strati = [{"id": "linee_elettriche_at", "nome": "Linee AT", "gruppo": "rete", "effetto": "segnala", "fascia_m": 0.0,
               "vicino_m": 100.0, "fonte": "OSM", "licenza": "ODbL 1.0", "modulo": "strati_assente", "norma": ""}]
    d = FA.analizza(T, 900, dati=tmp_path, strati=strati)
    r = d["rete_rtn"]
    assert r["linea"]["tipo"] == "linea_at" and r["stazione"]["nome"] == "SE San Martino"
    # effetti invariati: la linea a 4 km resta «nessuna» per lo strato (vicino 100 m)
    e = next(x for x in d["esiti"] if x["strato"] == "linee_elettriche_at")
    assert e["esito"] in ("nessuna", "non_disponibile")
    assert any("OpenStreetMap" in f["testo"] and f.get("licenza") == "ODbL 1.0" for f in d["fonti"])
    riga = FA.riga_confronto(d)
    assert riga["linea_at_m"] == r["linea"]["distanza_m"] and riga["stazione_rtn_m"] == r["stazione"]["distanza_m"]
    assert riga["stazione_rtn"] == "SE San Martino"
    intorno = next(x for x in d["risposte"]["norma"] if x["id"] == "intorno")
    testo = " ".join(intorno["punti"])
    assert "Stazione RTN più vicina" not in testo and "stazione RTN più vicina: SE San Martino" in testo
    assert RT.NOTA_DISTANZA in testo and RT.NOTA_CAPACITA in testo


def test_analisi_senza_archivi(tmp_path, senza_moduli):
    d = FA.analizza(T, 900, dati=tmp_path, strati=[])
    assert d["rete_rtn"]["disponibile"] is False
    riga = FA.riga_confronto(d)
    assert riga["linea_at_m"] is None and riga["stazione_rtn_m"] is None


def test_stazioni_per_molti_punti(tmp_path):
    _archivi(tmp_path)
    r = RT.stazioni_rtn_punti(tmp_path, [(12.5095, 44.0215), (13.2510, 44.0207), (None, None)])
    assert r[0]["nome"] == "SE San Martino" and 55_000 < r[0]["distanza_m"] < 62_000
    assert r[1]["distanza_m"] == 0 and r[2] is None
    with RT.Cercatore(tmp_path) as c:                       # stesso risultato della ricerca per raggi crescenti
        assert abs(c.stazione_punto(12.5095, 44.0215)["distanza_m"] - r[0]["distanza_m"]) <= 1
    assert RT.stazioni_rtn_punti(tmp_path / "manca", [(12.5, 44.0)]) == [None]
