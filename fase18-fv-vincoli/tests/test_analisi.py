"""Prove del pacchetto della fase 18 (agente E): archivio, valutazione generica di uno strato, analisi complessiva con moduli
di gruppo di prova o mancanti, particelle dal WFS (lettura del GML), riga di comando. Nessuna rete."""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fv_vincoli as FV  # noqa: E402
from fv_vincoli import __main__ as CLI, analisi as FA, archivio as FR, particelle as FP  # noqa: E402

T = box(12.500, 44.020, 12.506, 44.024)
STRATI = [
    {"id": "esclude", "nome": "Esclude", "gruppo": "ambiente", "effetto": "esclude", "fascia_m": 0.0, "vicino_m": 1000.0,
     "fonte": "prova", "licenza": "CC BY 4.0", "modulo": "strati_prova", "norma": "n1"},
    {"id": "condiziona", "nome": "Condiziona", "gruppo": "paesaggio", "effetto": "condiziona", "fascia_m": 100.0, "vicino_m": 500.0,
     "fonte": "prova", "licenza": "CC BY 4.0", "modulo": "strati_prova", "norma": "n2"},
    {"id": "manca", "nome": "Manca", "gruppo": "rischi", "effetto": "esclude", "fascia_m": 0.0, "vicino_m": 0.0,
     "fonte": "prova", "licenza": "CC BY 4.0", "modulo": "modulo_assente", "norma": ""},
]


@pytest.fixture()
def dati(tmp_path):
    FR.scrivi_archivio(tmp_path / "esclude.sqlite", {"id": "esclude"}, [(box(12.500, 44.020, 12.503, 44.024), "Zona", "ZSC", {})])
    FR.scrivi_archivio(tmp_path / "condiziona.sqlite", {"id": "condiziona"}, [(box(12.5070, 44.020, 12.5072, 44.024), "Fiume", "f", {})])
    return tmp_path


def test_valuta_strato(dati):
    ctx = {"dati": dati}
    e = FR.valuta_strato(STRATI[0], T, ctx)
    assert e["esito"] == "interferenza" and e["quota"] == pytest.approx(0.5, abs=0.01) and "_geom" in e
    f = FR.valuta_strato(STRATI[1], T, ctx)
    assert f["esito"] == "fascia" and 0 < f["quota"] < 0.2 and f["distanza_m"] > 50
    m = FR.valuta_strato(STRATI[2], T, ctx)
    assert m["esito"] == "non_disponibile" and m["nota"] == FR.NOTA_MANCA


def test_analizza_senza_moduli(dati):
    d = FA.analizza(T, 900, cer=True, dati=dati, strati=STRATI)
    assert d["cer"] and d["idoneita"]["classe"] == "da_verificare" and not d["cumulo"]["disponibile"]
    assert d["utilizzabile_m2"] < d["superficie_m2"] * 0.5 and d["sole"]["kwh_kwp"] > 1000
    assert d["giudizio"] == "critico" and any("resta utilizzabile solo" in m for m in d["motivi"]) and all("_geom" not in e for e in d["esiti"])
    assert {g["gruppo"]: g["semaforo"] for g in FA.riassunto_gruppi(d["esiti"])} == {"ambiente": "rosso", "paesaggio": "giallo", "rischi": "grigio"}
    json.dumps(d)                                            # serializzabile


def test_analizza_con_moduli_di_prova(dati, monkeypatch):
    gruppo = types.SimpleNamespace(valuta=lambda t, ctx: [{**FR.esito_vuoto(STRATI[0], "nessuna"), "nota": "dal modulo"}])
    rotto = types.SimpleNamespace(classifica=lambda e, c: 1 / 0)
    monkeypatch.setattr(FA, "modulo", lambda n: {"strati_prova": gruppo, "idonee": rotto}.get(n))
    d = FA.analizza(T, 5000, cer=True, dati=dati, strati=STRATI)
    es = {e["strato"]: e for e in d["esiti"]}
    assert es["esclude"]["nota"] == "dal modulo" and es["condiziona"]["esito"] == "fascia"   # gli altri: generici
    assert d["cer"] is False                                  # 5 MWp: niente CER
    assert "non riuscita" in d["idoneita"]["nota"]


def test_giudizi():
    e = [{"effetto": "esclude", "esito": "interferenza", "quota": 1.0, "nome": "Parco"}]
    assert FA.giudizio(10000, 0, 500, 0, e, {}, False)[0] == "non fattibile"
    assert FA.giudizio(10000, 9000, 500, 600, [], {"classe": "non_idonea"}, False)[0] == "critico"
    assert FA.giudizio(10000, 9000, 500, 600, [], {"classe": "idonea"}, True)[0] == "fattibile"


def test_registro_e_cli(tmp_path, capsys):
    assert FV.registro() == [] or isinstance(FV.registro(), list)
    assert CLI.main(["info", "--dati", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["dati"] == str(tmp_path)
    assert CLI.main(["costruisci", "--modulo", "modulo_assente", "--dest", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"modulo_assente": "modulo assente"}
    g = tmp_path / "t.geojson"
    g.write_text(json.dumps({"type": "Polygon", "coordinates": [list(T.exterior.coords)]}))
    assert CLI.main(["analizza", "--geojson", str(g), "--potenza", "300", "--dati", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["potenza_kwp"] == 300


def test_lettura_gml():
    xml = ('<wfs:FeatureCollection numberMatched="unknown"><wfs:member><CP:CadastralParcel gml:id="x"><gml:Polygon gml:id="p">'
           '<gml:exterior><gml:LinearRing><gml:posList>44.0 12.0 44.0 12.1 44.1 12.1 44.1 12.0 44.0 12.0</gml:posList></gml:LinearRing>'
           '</gml:exterior></gml:Polygon><CP:NATIONALCADASTRALREFERENCE>H294A007300.140</CP:NATIONALCADASTRALREFERENCE>'
           '</CP:CadastralParcel></wfs:member></wfs:FeatureCollection>')
    [(rif, g)] = FP.leggi_particelle(xml)
    assert rif == "H294A007300.140" and g.bounds == (12.0, 44.0, 12.1, 44.1)
    assert FP.scomponi(rif)["sezione"] == "A" and FP.scomponi(rif)["foglio"] == "73"
    assert FP.norm_foglio("73") == "0073" and FP.norm_particella("0140") == "140"
    with pytest.raises(ValueError):
        FP.norm_foglio("7;3")
    assert len(FP.celle((12.0, 44.0, 12.03, 44.02))) == 3 * 3
