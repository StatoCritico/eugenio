"""Prove della tappa 5 (01/12/2026): strumenti dell'analista. Effetti scelti dall'utente («Personalizza») mai sotto il
minimo di legge (D17, decisione di Paolo, 02/12/2026; tolta la regola «al più critico»), area utile scaricabile in GeoJSON per scenario, riga del confronto tra analisi, risposte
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


def _strato(id_, gruppo, effetto, prudente=None, mostrabile=True, licenza="CC BY 4.0", fascia=0.0, modulo="strati_prova",
            **k):
    return {"id": id_, "nome": id_.replace("_", " ").capitalize(), "gruppo": gruppo, "effetto": effetto,
            "effetto_prudente": prudente or effetto, "fascia_m": fascia, "vicino_m": 500.0, "fonte": "prova",
            "licenza": licenza, "attribuzione": f"{id_}: prova ({licenza})", "modulo": modulo, "norma": "n",
            "mostrabile": mostrabile, **k}


STRATI = [
    _strato("natura2000", "ambiente", "esclude", origine_effetto="decisione", effetto_legge="condiziona",
            norma_effetto="D.P.R. 357/1997 art. 5"),                                # 30 % a ovest
    _strato("paesaggio_136", "paesaggio", "condiziona", "esclude", origine_effetto="legge"),   # 20 % a est
    _strato("alluvioni_p3", "rischi", "esclude", licenza="CC BY-SA 4.0", origine_effetto="legge"),  # lontano
    _strato("iffi_frane", "rischi", "segnala", "condiziona", licenza="CC BY-SA 4.0", origine_effetto="decisione"),  # centro
    _strato("autostrade", "idonee", "idonea", origine_effetto="legge"),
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
    k.setdefault("strati", STRATI)
    return FA.analizza(T, 900, dati=dati, **k)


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


def test_effetti_di_legge_non_si_allentano(dati):
    """D17 (decisione di Paolo, 02/12/2026): le decisioni (Natura 2000 per V5, letture prudenti) si cambiano fino al
    minimo di legge, non sotto; gli effetti di legge restano, con l'avviso; niente più regola «al più critico»."""
    base = _analizza(dati, lettura="norma")
    # Natura 2000: esclusione per decisione (V5), per legge «condiziona» (VIncA): la scelta «segnala» vale fino a «condiziona»
    d = _analizza(dati, lettura="norma", effetti_utente={"natura2000": "segnala"})
    assert d["aree"]["norma"]["terra"]["utile_m2"] > base["aree"]["norma"]["terra"]["utile_m2"] + 30000
    r = d["scelte_analista"][0]
    assert r["applicato"] == {"norma": "condiziona", "prudente": "condiziona"} and r["bloccata"] == {"norma": True, "prudente": True}
    assert r["legge"] == {"origine": "decisione", "effetto": "condiziona", "norma": "D.P.R. 357/1997 art. 5"}
    assert "fino all'effetto di legge" in r["avviso"] and "D.P.R. 357/1997" in r["avviso"] and d["avvisi_scelte"] == [r["avviso"]]
    assert "vieta" not in r and "tetto" not in r and not hasattr(FA, "tetto_giudizio") and not hasattr(FA, "VIETANO")
    assert not any("critico" in m for m in d["motivi"][:1]) or base["giudizio"] == "critico"
    e = {x["strato"]: x for x in d["esiti"]}["natura2000"]
    assert e["effetto"] == "condiziona" and e["effetto_legge"] == "condiziona"
    # paesaggio: «condiziona» per legge; la scelta «segnala» toglie solo la parte in più della lettura prudente
    p = _analizza(dati, lettura="prudente", effetti_utente={"paesaggio_136": "segnala"})
    r = p["scelte_analista"][0]
    assert r["applicato"] == {"norma": "condiziona", "prudente": "condiziona"} and r["differenza"]["prudente"] == "meno severa"
    assert p["aree"]["prudente"]["terra"]["utile_m2"] > base["aree"]["prudente"]["terra"]["utile_m2"] + 20000
    # alluvioni P3: esclude per legge (lontane dal terreno): la scelta si ignora del tutto, con l'avviso
    q = _analizza(dati, lettura="norma", effetti_utente={"alluvioni_p3": "segnala"})
    r = q["scelte_analista"][0]
    assert r["applicato"] == {"norma": "esclude", "prudente": "esclude"} and "scelta ignorata" in r["avviso"]
    assert q["giudizio"] == base["giudizio"]
    # più severo: sempre ammesso, nessun avviso
    s = _analizza(dati, lettura="norma", effetti_utente={"iffi_frane": "esclude"})
    assert s["scelte_analista"][0]["avviso"] == "" and s["aree"]["norma"]["terra"]["utile_m2"] < base["aree"]["norma"]["terra"]["utile_m2"]
    # strato di legge che esclude e tocca il terreno: la parte esclusa resta quella di legge
    strati = [{**STRATI[0], "origine_effetto": "legge", "effetto_legge": ""}] + STRATI[1:]
    x = FA.analizza(T, 900, dati=dati, strati=strati, margine_m=0, pezzo_min_m2=0, lettura="norma",
                    effetti_utente={"ambiente": "segnala"})
    assert x["aree"]["norma"]["terra"]["utile_m2"] == pytest.approx(base["aree"]["norma"]["terra"]["utile_m2"])
    assert "scelta ignorata" in x["scelte_analista"][0]["avviso"] and FA.bloccato(strati[0]) and not FA.bloccato(STRATI[0])


def test_minimo_di_legge_dell_esito():
    """Un esito può dichiarare il suo minimo di legge (es. UCP del PPTR: doline per decisione, altri contesti per legge)."""
    legale = box(12.500, 44.020, 12.502, 44.024)
    e = {"strato": "x", "effetto": "esclude", "esito": "interferenza", "area_m2": 1000, "quota": 0.5, "_geom": T,
         "effetto_legge": "esclude", "norma_legge": "NTA art. 53", "_geom_legge": legale, "esclusa_legge_m2": 300,
         "quota_legge": 0.15, "letture": {"norma": {"effetto": "esclude", "esclusa_m2": 1000, "quota_esclusa": 0.5},
                                          "prudente": {"effetto": "esclude", "esclusa_m2": 1000, "quota_esclusa": 0.5}}}
    s = _strato("x", "paesaggio", "esclude", origine_effetto="legge")
    m = FA.minimo_legge(e, s)
    assert m["effetto"] == "esclude" and m["geom"] is legale and m["esclusa_m2"] == 300 and m["norma"] == "NTA art. 53"
    es, righe = FA.applica_scelte([e], {"x": s}, {"x": "condiziona"})
    assert es[0]["_geom"] is legale and es[0]["_geom_prudente"] is legale and es[0]["letture"]["norma"]["esclusa_m2"] == 300
    assert "fino all'effetto di legge" in righe[0]["avviso"]
    # senza minimo di legge nell'esito: dal registro (decisione: nessun minimo)
    assert FA.minimo_legge({"effetto": "esclude"}, _strato("y", "sole", "esclude"))["effetto"] == ""


def test_alias_del_vecchio_strato_ucp():
    strati = [_strato(x, "paesaggio", "esclude") for x in FA.ALIAS_STRATI["pug_pptr_ucp"]]
    assert FA.effetti_validi({"pug_pptr_ucp": "c"}, strati) == {x: "condiziona" for x in FA.ALIAS_STRATI["pug_pptr_ucp"]}
    assert FA.effetti_validi({"pug_pptr_ucp": "c", "pug_pptr_ucp_esclude": "e"}, strati)["pug_pptr_ucp_esclude"] == "esclude"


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
    # paesaggio «condiziona» per legge (D17): la scelta «segnala» si ferma a «condiziona», senza esclusione
    assert e["letture"]["prudente"]["effetto"] == "condiziona" and e["letture"]["prudente"]["esclusa_m2"] == 0
    # «esclude» anche nella «norma»: la quota esclusa è quella della lettura che già escludeva
    x = FA.analizza(T, 900, dati=dati, strati=strati, margine_m=0, pezzo_min_m2=0, lettura="norma",
                    effetti_utente={"paesaggio_136": "esclude"})
    assert x["esiti"][0]["letture"]["norma"]["quota_esclusa"] == pytest.approx(x["esiti"][0]["quota"])
    assert x["aree"]["norma"]["terra"]["utile_m2"] == pytest.approx(base["aree"]["prudente"]["terra"]["utile_m2"])
    assert any("copre il" in m for m in x["motivi"])


def test_area_utile_geojson(dati):
    d = _analizza(dati, lettura="norma", strati=[s for s in STRATI if s["id"] != "iffi_frane"])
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
    # CC BY-SA (D16): IFFI trova qualcosa sul terreno, anche solo «da verificare»: il file è CC BY-SA 4.0 come la relazione
    assert FA.area_utile_geojson(_analizza(dati, lettura="norma"))["licenza"] == "CC BY-SA 4.0"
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


def test_registro_classifica_tutti_gli_strati():
    """D17: ogni strato del registro dice se l'effetto è di legge o una decisione; alcuni casi fissati dalle decisioni."""
    reg = {s["id"]: s for s in FV.registro()}
    assert all(s.get("origine_effetto") in FV.ORIGINI for s in reg.values())
    for sid in ("natura2000", "aree_protette", "pendenza_area_utile", "iba", "er_tutele_ptpr_sistemi"):
        assert reg[sid]["origine_effetto"] == "decisione", sid
    for sid in ("incendi_regionali", "er_incendi", "er_ps267_z1", "er_fasce_pai_a", "pug_pptr_ucp_esclude"):
        assert reg[sid]["origine_effetto"] == "legge" and FV.legge(reg[sid])["effetto"] == "esclude", sid
    # DA, DB, DC (decisione di Paolo, 02/12/2026): esclusione per decisione, minimo di legge «condiziona»
    for sid in ("frane_pai_p4", "frane_pai_p3", "er_ps267_z2", "er_dbtr_strade"):   # alluvioni_p3: legge dal 04/12/2026
        assert reg[sid]["origine_effetto"] == "decisione" and FV.legge(reg[sid])["effetto"] == "condiziona", sid
    assert FV.legge(reg["natura2000"])["effetto"] == FV.legge(reg["aree_protette"])["effetto"] == "condiziona"
    assert FV.legge(reg["pendenza_area_utile"])["effetto"] == ""
    assert FA.bloccato(reg["incendi_regionali"]) and not FA.bloccato(reg["natura2000"])
