"""Prove della tappa 5 (01/12/2026): strumenti dell'analista. Effetti scelti dall'utente («Personalizza») con la regola
prudente sugli strati che vietano, area utile scaricabile in GeoJSON per scenario, riga del confronto tra analisi, risposte
brevi alle tre domande. Nessuna rete, nessun modulo degli altri agenti (campioni sintetici scritti qui)."""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest
from shapely.geometry import box, shape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fv_vincoli as FV  # noqa: E402
from fv_vincoli import analisi as FA, archivio as FR  # noqa: E402

T = box(12.500, 44.020, 12.506, 44.024)                       # ~21 ha


def _strato(id_, gruppo, effetto, prudente=None, mostrabile=True, licenza="CC BY 4.0", fascia=0.0, modulo="strati_prova"):
    return {"id": id_, "nome": id_.replace("_", " ").capitalize(), "gruppo": gruppo, "effetto": effetto,
            "effetto_prudente": prudente or effetto, "fascia_m": fascia, "vicino_m": 500.0, "fonte": "prova",
            "licenza": licenza, "attribuzione": f"{id_}: prova ({licenza})", "modulo": modulo, "norma": "n",
            "mostrabile": mostrabile}


STRATI = [
    _strato("natura2000", "ambiente", "esclude"),                                   # 30 % a ovest
    _strato("paesaggio_136", "paesaggio", "condiziona", "esclude"),                 # 20 % a est
    _strato("alluvioni_p3", "rischi", "esclude", licenza="CC BY-SA 4.0"),           # nessuna interferenza (lontano)
    _strato("iffi_frane", "rischi", "segnala", "condiziona", licenza="CC BY-SA 4.0"),  # striscia al centro
    _strato("autostrade", "idonee", "idonea"),
]


@pytest.fixture(autouse=True)
def senza_moduli_veri(monkeypatch):
    monkeypatch.setattr(FA, "modulo", lambda n: None)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: None)


@pytest.fixture()
def dati(tmp_path):
    FR.scrivi_archivio(tmp_path / "natura2000.sqlite", {"id": "natura2000"}, [(box(12.4990, 44.019, 12.5018, 44.025), "ZSC", "ZSC", {})])
    FR.scrivi_archivio(tmp_path / "paesaggio_136.sqlite", {"id": "paesaggio_136"}, [(box(12.5048, 44.019, 12.507, 44.025), "Bene", "136", {})])
    FR.scrivi_archivio(tmp_path / "alluvioni_p3.sqlite", {"id": "alluvioni_p3"}, [(box(12.60, 44.10, 12.61, 44.11), "P3", "P3", {})])
    FR.scrivi_archivio(tmp_path / "iffi_frane.sqlite", {"id": "iffi_frane"}, [(box(12.5029, 44.019, 12.5031, 44.025), "Frana", "f", {})])
    FR.scrivi_archivio(tmp_path / "autostrade.sqlite", {"id": "autostrade"}, [(box(12.70, 44.10, 12.71, 44.11), "A14", "a", {})])
    return tmp_path


def _analizza(dati, **k):
    k.setdefault("pezzo_min_m2", 0)
    k.setdefault("margine_m", 0)
    return FA.analizza(T, 900, dati=dati, strati=STRATI, **k)


def test_effetti_validi():
    assert FA.effetti_validi({"paesaggio": "e", "natura2000": "segnala"}, STRATI) == {"paesaggio": "esclude", "natura2000": "segnala"}
    assert FA.effetti_validi(None, STRATI) == {}
    for sbagliato in ({"boh": "esclude"}, {"natura2000": "vieta"}, {"autostrade": "esclude"}):
        with pytest.raises(ValueError):
            FA.effetti_validi(sbagliato, STRATI)


def test_gruppo_e_strato_e_ctx(dati, monkeypatch):
    base = _analizza(dati, lettura="norma")
    n_base = base["aree"]["norma"]["terra"]["utile_m2"]
    assert base["scelte_analista"] == [] and base["effetti_utente"] == {}
    # il gruppo «paesaggio» esclude anche nella lettura «norma»: l'area utile scende come nella «prudente»
    d = _analizza(dati, lettura="norma", effetti_utente={"paesaggio": "esclude"})
    assert d["aree"]["norma"]["terra"]["utile_m2"] < n_base
    assert d["aree"]["norma"]["terra"]["utile_m2"] == pytest.approx(base["aree"]["prudente"]["terra"]["utile_m2"], rel=1e-3)
    r = d["scelte_analista"]
    assert len(r) == 1 and r[0]["strato"] == "paesaggio_136" and r[0]["scelta_da"] == "gruppo" and r[0]["chiave"] == "paesaggio"
    assert r[0]["differenza"] == {"norma": "più severa", "prudente": "uguale"} and r[0]["differenza_lettura"] == "più severa"
    assert d["parametri"]["effetti_utente"] == {"paesaggio": "esclude"}
    e = {x["strato"]: x for x in d["esiti"]}["paesaggio_136"]
    assert e["effetto"] == "esclude" and e["effetti_originali"] == {"norma": "condiziona", "prudente": "esclude"}
    assert all(not k.startswith("_") for x in d["esiti"] for k in x)
    # lo strato prevale sul gruppo
    d = _analizza(dati, lettura="prudente", effetti_utente={"paesaggio": "esclude", "paesaggio_136": "segnala"})
    assert d["aree"]["prudente"]["terra"]["utile_m2"] == pytest.approx(base["aree"]["norma"]["terra"]["utile_m2"], rel=1e-3)
    assert d["scelte_analista"][0]["scelta_da"] == "strato" and d["scelte_analista"][0]["differenza_lettura"] == "meno severa"
    # nel contesto dei moduli (contratto § 5, tappa 5)
    visti = {}
    finto = types.SimpleNamespace(classifica=lambda e, c: visti.update(c) or {"classe": "ordinaria", "motivi": []})
    monkeypatch.setattr(FA, "modulo", lambda n: {"idonee": finto}.get(n))
    _analizza(dati, effetti_utente={"rischi": "c"})
    assert visti["effetti_utente"] == {"rischi": "condiziona"}
    json.dumps(d)


def test_regola_prudente_sugli_strati_che_vietano(dati):
    """Natura 2000 (V5) tolta dalle esclusioni: area utile più grande, ma giudizio al più «critico» con la nota; uno
    strato che non tocca il terreno non fa scattare il tetto; rendere più severo uno strato non lo fa mai."""
    base = _analizza(dati, lettura="norma")
    d = _analizza(dati, lettura="norma", effetti_utente={"natura2000": "segnala"})
    assert d["aree"]["norma"]["terra"]["utile_m2"] > base["aree"]["norma"]["terra"]["utile_m2"] + 30000
    r = d["scelte_analista"][0]
    assert r["vieta"] and r["tetto"] == {"norma": True, "prudente": True} and "critico" in r["nota"]
    assert d["giudizio"] in ("critico", "non fattibile") and d["giudizi"]["prudente"]["giudizio"] in ("critico", "non fattibile")
    assert any("esclusione tolta per scelta dell'analista" in m for m in d["motivi"])
    # alluvioni P3 (esclude per legge) ma lontane dal terreno: nessun tetto
    q = _analizza(dati, lettura="norma", effetti_utente={"alluvioni_p3": "segnala"})
    assert q["scelte_analista"][0]["tetto"] == {"norma": False, "prudente": False} and q["giudizio"] == base["giudizio"]
    # più severo: nessun tetto
    s = _analizza(dati, lettura="norma", effetti_utente={"iffi_frane": "esclude"})
    assert not any(s["scelte_analista"][0]["tetto"].values()) and s["aree"]["norma"]["terra"]["utile_m2"] < base["aree"]["norma"]["terra"]["utile_m2"]
    # la funzione da sola
    righe = [{"nota": "n", "tetto": {"norma": True}}]
    assert FA.tetto_giudizio("fattibile", ["a"], righe, "norma") == ("critico", ["n", "a"])
    assert FA.tetto_giudizio("non fattibile", ["a"], righe, "norma") == ("non fattibile", ["a", "n"])
    assert FA.tetto_giudizio("fattibile", ["a"], righe, "prudente") == ("fattibile", ["a"])


def test_scelte_con_le_letture_del_modulo(dati, monkeypatch):
    """Esito di un modulo con `letture` (agente A) e `_geom`: la scelta dell'utente vale nelle due letture."""
    parte = box(12.5040, 44.020, 12.506, 44.024)

    def valuta(t, ctx):
        e = FR.esito_vuoto(STRATI[1], "interferenza")
        q = FR.area_m2(parte) / FR.area_m2(T)
        return [{**e, "area_m2": FR.area_m2(parte), "quota": q, "distanza_m": 0, "_geom": parte, "effetto_prudente": "esclude",
                 "letture": {"norma": {"effetto": "condiziona", "esclusa_m2": 0, "quota_esclusa": 0},
                             "prudente": {"effetto": "esclude", "esclusa_m2": FR.area_m2(parte), "quota_esclusa": q}}}]
    strati = [{**STRATI[1], "modulo": "strati_a"}]
    monkeypatch.setattr(FA, "modulo", lambda n: types.SimpleNamespace(valuta=valuta) if n == "strati_a" else None)
    base = FA.analizza(T, 900, dati=dati, strati=strati, margine_m=0, pezzo_min_m2=0)
    assert base["aree"]["prudente"]["terra"]["utile_m2"] < base["aree"]["norma"]["terra"]["utile_m2"]
    d = FA.analizza(T, 900, dati=dati, strati=strati, margine_m=0, pezzo_min_m2=0, effetti_utente={"paesaggio_136": "segnala"})
    assert d["aree"]["prudente"]["terra"]["utile_m2"] == pytest.approx(d["aree"]["norma"]["terra"]["utile_m2"])
    e = d["esiti"][0]
    assert e["letture"]["prudente"]["effetto"] == "segnala" and e["letture"]["prudente"]["esclusa_m2"] == 0
    # «esclude» anche nella «norma»: la quota esclusa è quella della lettura che già escludeva
    x = FA.analizza(T, 900, dati=dati, strati=strati, margine_m=0, pezzo_min_m2=0, lettura="norma",
                    effetti_utente={"paesaggio_136": "esclude"})
    assert x["esiti"][0]["letture"]["norma"]["quota_esclusa"] == pytest.approx(x["esiti"][0]["quota"])
    assert x["aree"]["norma"]["terra"]["utile_m2"] == pytest.approx(base["aree"]["prudente"]["terra"]["utile_m2"])
    assert any("copre il" in m for m in x["motivi"])


def test_area_utile_geojson(dati):
    d = _analizza(dati, lettura="norma")
    g = FA.area_utile_geojson(d)
    assert g["type"] == "FeatureCollection" and [f["properties"]["scenario"] for f in g["features"]] == ["terra", "agrivoltaico"]
    p = g["features"][0]["properties"]
    for k in ("particelle", "superficie_terreno_m2", "superficie_utile_m2", "scenario_nome", "lettura", "margine_m",
              "pezzo_min_m2", "pendenza_norma_pct", "sin_idonei", "fonti", "attribuzioni", "licenza", "avvertenza"):
        assert k in p, k
    assert p["licenza"] == "CC BY 4.0" and g["licenza"] == "CC BY 4.0" and "Natura2000" in p["tagliata_da"]
    assert "Agenzia delle Entrate" in p["attribuzioni"] and "natura2000: prova" in p["attribuzioni"]
    assert shape(g["features"][0]["geometry"]).area > 0 and g["non_inclusi"] == []
    assert d["aree"]["norma"]["terra"]["motivo_non_scaricabile"] == ""
    # CC BY-SA: se la taglia uno strato CC BY-SA (IFFI reso «esclude») il file diventa CC BY-SA 4.0
    s = FA.area_utile_geojson(_analizza(dati, lettura="norma", effetti_utente={"iffi_frane": "esclude"}))
    assert s["licenza"] == "CC BY-SA 4.0" and s["features"][0]["properties"]["licenza"] == "CC BY-SA 4.0"
    assert "iffi_frane=esclude" in s["features"][0]["properties"]["effetti_utente"]
    # strato non mostrabile che taglia: niente geometria, il motivo è nel file e nell'area
    strati = [{**STRATI[0], "mostrabile": False}] + STRATI[1:]
    r = FA.analizza(T, 900, dati=dati, strati=strati, lettura="norma")
    h = FA.area_utile_geojson(r)
    assert h["features"] == [] and len(h["non_inclusi"]) == 2 and "licenza chiusa" in h["non_inclusi"][0]["motivo"]
    assert "licenza chiusa" in r["aree"]["norma"]["terra"]["motivo_non_scaricabile"]
    assert r["proprieta_area_utile"]["particelle"] == ["terreno"]


def test_riga_confronto_e_risposte(dati):
    d = _analizza(dati, lettura="prudente")
    d["cumulo"] = {"fasce": [{"km": 1, "n": 0, "ettari": 0, "mwp": 0}, {"km": 5, "n": 3, "ettari": 6.5, "mwp": 4.2},
                             {"km": 10, "n": 7, "ettari": 20, "mwp": 13}], "cabina_primaria": {"nome": "CP X", "distanza_m": 2400},
                   "disponibile": True}
    r = FA.riga_confronto(d)
    assert r["fascia_km"] == 5 and r["impianti"] == 3 and r["cabina_m"] == 2400 and r["giudizio"] == d["giudizi"]["prudente"]["giudizio"]
    assert r["utile_terra_m2"] == d["aree"]["prudente"]["terra"]["utile_m2"] and r["classe"] == d["idoneita"]["classe"]
    assert FA.riga_confronto(d, "norma", 10)["impianti"] == 7 and FA.riga_confronto(d, "norma", 3)["impianti"] is None
    risp = FA.risposte_domande(d, "prudente")
    assert [x["id"] for x in risp] == ["si_puo_fare", "vincoli", "intorno"]
    assert risp[1]["semaforo"] == "rosso" and any("Natura2000" in p for p in risp[1]["punti"])
    assert "3" not in risp[2]["risposta"] or "impianti" in risp[2]["risposta"]
    assert "7 impianti FV a terra entro 10 km" in risp[2]["risposta"] and "2,4 km" in risp[2]["risposta"]
    assert set(_analizza(dati)["risposte"]) == {"norma", "prudente"}
