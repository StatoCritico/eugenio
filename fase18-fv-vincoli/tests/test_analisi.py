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


@pytest.fixture(autouse=True)
def senza_moduli_veri(monkeypatch):
    """Nessuna prova dipende dai moduli degli altri agenti (idonee.py, sole.py che chiamerebbe PVGIS, cumulo.py…): dopo
    l'unione dei rami ci sono, ma qui si provano solo struttura e analisi; chi vuole un modulo lo mette lui."""
    monkeypatch.setattr(FA, "modulo", lambda n: None)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: None)
    monkeypatch.setattr(CLI, "modulo", lambda n: None, raising=False)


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


def test_analizza_senza_moduli(dati, monkeypatch):
    monkeypatch.setattr(FA, "modulo", lambda n: None)          # indipendente dai moduli degli altri agenti (idonee.py…)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: None)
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
    pa = [{"effetto": "condiziona", "esito": "nessuna", "gruppo": "paesaggio", "nome": "Art. 142"}]
    assert FA.giudizio(10000, 0, 500, 0, e, {}, False)[0] == "non fattibile"
    assert FA.giudizio(10000, 9000, 500, 600, [], {"classe": "non_idonea"}, False)[0] == "critico"
    assert FA.giudizio(10000, 9000, 500, 600, pa, {"classe": "idonea"}, True)[0] == "fattibile"
    # senza strati del paesaggio (o con quelli non disponibili) al più «da verificare»
    g, m = FA.giudizio(10000, 9000, 500, 600, [], {"classe": "idonea"}, True)
    assert g == "da verificare" and m[0] == FA.MOTIVO_PAESAGGIO
    nd = [{**pa[0], "esito": "non_disponibile"}]
    assert FA.giudizio(10000, 9000, 500, 600, nd, {"classe": "idonea"}, True)[0] == "da verificare"


def test_giudizio_cer_testo_di_idonee():
    """Con CER e classe «ordinaria» niente «idoneità … non riconosciuta: regime ordinario»: per la CER l'area idonea non
    serve per la deroga agricola. Si usano motivi e avvertenze di idonee.classifica."""
    pa = [{"effetto": "condiziona", "esito": "nessuna", "gruppo": "paesaggio", "nome": "Art. 142"}]
    i = {"classe": "ordinaria", "in_evidenza": True, "motivi": ["nessuna area idonea riconosciuta negli strati disponibili"],
         "avvertenze": ["non controllato: siti FS (dato non disponibile)"], "agricolo": {"fv_a_terra": "ammesso_cer"}}
    g, m = FA.giudizio(10000, 9000, 500, 600, pa, i, True)
    assert g == "fattibile" and not any("non riconosciuta" in x for x in m)
    assert "aree idonee: nessuna area idonea riconosciuta negli strati disponibili" in m
    assert "aree idonee: non controllato: siti FS (dato non disponibile)" in m
    g, m = FA.giudizio(10000, 9000, 500, 600, pa, {**i, "classe": "da_verificare", "motivi": ["siti FS: solo in parte"]}, True)
    assert g == "fattibile con condizioni" and "aree idonee: siti FS: solo in parte" in m
    agr = {**i, "agricolo": {"fv_a_terra": "vietato", "nota": "zona agricola: FV con moduli a terra non ammesso"}}
    assert FA.giudizio(10000, 9000, 500, 600, pa, agr, False)[0] == "critico"
    assert FA.giudizio(10000, 9000, 500, 600, pa, agr, False, agrivoltaico=True)[0] == "fattibile"
    # classi nuove dell'agente C: «idonea_da_confermare» ed eccezione agricola da confermare non sono mai un via libera
    for x in ({"classe": "idonea_da_confermare"}, {"classe": "idonea", "agricolo": {"fv_a_terra": "ammesso_eccezione_da_confermare"}}):
        assert FA.giudizio(10000, 9000, 500, 600, pa, x, False)[0] == "fattibile con condizioni"


def test_letture_scenari_e_particelle(dati):
    """Lettura «norma» e «prudente» (effetto_prudente del registro), due scenari, pezzo minimo, tabella per particella,
    geometria dell'area utile mai restituita se la taglia uno strato non mostrabile."""
    strati = [{**STRATI[0], "mostrabile": True}, {**STRATI[1], "effetto_prudente": "esclude", "mostrabile": False}]
    p1, p2 = box(12.500, 44.020, 12.503, 44.024), box(12.503, 44.020, 12.506, 44.024)
    parts = [{"riferimento": "A", "geometria": p1}, {"riferimento": "B", "geometria": p2}]
    d = FA.analizza(T, 900, dati=dati, strati=strati, particelle=parts, comune_istat="099014", regione="Emilia-Romagna",
                    lettura="norma")
    a = d["aree"]
    assert set(a) == {"norma", "prudente"} and set(a["norma"]) == {"terra", "agrivoltaico"}
    assert a["prudente"]["terra"]["utile_m2"] < a["norma"]["terra"]["utile_m2"]          # la fascia del fiume esclude
    assert a["norma"]["terra"]["geometria"] is not None and d["utilizzabile"] is not None
    assert a["prudente"]["terra"]["geometria"] is None and a["prudente"]["terra"]["geometria_riservata"]
    assert d["giudizi"]["norma"]["giudizio"] and d["giudizi"]["prudente"]["giudizio"]
    righe = {r["riferimento"]: r for r in d["particelle_tabella"]}
    assert righe["A"]["letture"]["norma"]["esclusa_m2"] > 0.9 * righe["A"]["superficie_m2"]
    assert "Esclude" in righe["A"]["letture"]["norma"]["motivi"] and righe["B"]["letture"]["norma"]["esclusa_m2"] == 0
    assert righe["B"]["letture"]["prudente"]["esclusa_m2"] > 0 and righe["B"]["letture"]["norma"]["condizionata_m2"] > 0
    assert righe["B"]["letture"]["norma"]["utile_terra_m2"] == pytest.approx(a["norma"]["terra"]["utile_m2"], rel=0.02)
    # pezzo minimo enorme: niente di utile
    z = FA.analizza(T, 900, dati=dati, strati=strati, pezzo_min_m2=1e7)
    assert z["utilizzabile_m2"] == 0 and z["aree"]["norma"]["terra"]["pezzi_scartati"] >= 1 and z["giudizio"] == "non fattibile"
    # lettura prudente (predefinita, V1): i campi principali sono i suoi; la parte esclusa c'è sempre come retino unico (V2)
    p = FA.analizza(T, 900, dati=dati, strati=strati)
    assert p["lettura"] == "prudente" and p["utilizzabile_m2"] == p["aree"]["prudente"]["terra"]["utile_m2"] and p["utilizzabile"] is None
    assert p["esclusa"]["type"] in ("Polygon", "MultiPolygon") and p["aree"]["norma"]["terra"]["esclusa_geometria"]
    # pezzo minimo dalla potenza (V7, 30/11 ore 21:31): 20 % della superficie necessaria, almeno 2.000 m², senza tetto
    assert p["pezzo_min_automatico"] and p["pezzo_min_m2"] == 2520 and p["aree"]["prudente"]["agrivoltaico"]["pezzo_min_m2"] == 4500
    assert FA.pezzo_minimo(100) == 2000 and FA.pezzo_minimo(50000) == 140000 and "almeno 2.000 m²" in p["pezzo_min_regola"]
    assert len(d["verifiche_non_fatte"]) == 5 and [x["id"] for x in d["domande"]] == ["si_puo_fare", "vincoli", "intorno"]
    with pytest.raises(ValueError):
        FA.analizza(T, 900, dati=dati, strati=strati, lettura="a caso")


def test_ctx_comune_e_regione(dati, monkeypatch):
    visti = {}
    finto = types.SimpleNamespace(classifica=lambda e, c: visti.update(c) or {"classe": "ordinaria", "motivi": []},
                                  regione=lambda c: "Emilia-Romagna" if c.get("comune_istat", "").startswith("099") else None)
    monkeypatch.setattr(FA, "modulo", lambda n: {"idonee": finto}.get(n))
    d = FA.analizza(T, 900, cer=True, dati=dati, strati=STRATI, comune_istat="099014")
    assert visti["comune_istat"] == "099014" and visti["regione"] == "Emilia-Romagna" and d["regione"] == "Emilia-Romagna"


def _impianti(cartella, nome, elementi):
    FR.scrivi_archivio(cartella / f"{nome}.sqlite", {"id": nome, "licenza": "x"},
                       [(g, n, "fv", {"area_m2": None, **a}) for g, n, a in elementi], passo=1e9)


def test_cumulo_per_fasce(dati):
    """OSM e TZ-SAM in archivi separati, somme senza doppioni, fasce dell'utente."""
    from fv_vincoli import intorno as FI
    vicino = box(12.510, 44.020, 12.512, 44.022)           # ~0,3 km a est
    lontano = box(12.560, 44.020, 12.563, 44.023)          # ~4,3 km
    _impianti(dati, "impianti_fv_osm", [(vicino, "A", {"mwp_stimati": 2.0}), (lontano, "B", {})])
    _impianti(dati, "impianti_fv_tzsam", [(box(12.5105, 44.0205, 12.5115, 44.0215), "dup", {}),     # dentro A: doppione
                                          (box(12.530, 44.020, 12.531, 44.021), "C", {"mwp_stimati": 0.4})])  # ~1,9 km
    r = FI.cumulo_fasce(T, {"dati": dati}, [1, 3, 5])
    f = {x["km"]: x for x in r["fasce"]}
    assert r["disponibile"] and r["doppioni"] == 1 and r["fasce_km"] == [1, 3, 5]
    assert (f[1]["n"], f[3]["n"], f[5]["n"]) == (1, 2, 3) and f[3]["n_tzsam"] == 1 and f[5]["n_osm"] == 2
    assert f[1]["mwp"] == 2.0 and f[5]["ettari"] > f[3]["ettari"] and "CC BY-NC" in r["nota_nc"]
    assert [a["sigla"] for a in r["archivi"]] == ["OSM", "TZ-SAM"] and all(a["disponibile"] for a in r["archivi"])
    assert FI.fasce_valide("20, 1,3;3") == [1, 3, 20] and FI.fasce_valide(None) == [1, 3, 5, 10, 20]
    with pytest.raises(ValueError):
        FI.fasce_valide([60])
    vuoto = FI.cumulo_fasce(T, {"dati": dati / "niente"}, None)
    assert not vuoto["disponibile"] and vuoto["fasce"][0]["n"] == 0 and "non ancora preparato" in vuoto["nota"]
    d = FA.analizza(T, 900, dati=dati, strati=STRATI, fasce_km=[2, 10])
    assert [x["km"] for x in d["cumulo"]["fasce"]] == [2, 10]


def test_registro_e_cli(tmp_path, capsys, monkeypatch):
    assert FV.registro() == [] or isinstance(FV.registro(), list)
    assert CLI.main(["info", "--dati", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["dati"] == str(tmp_path)
    assert CLI.main(["costruisci", "--modulo", "modulo_assente", "--dest", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"modulo_assente": "modulo assente"}
    g = tmp_path / "t.geojson"
    g.write_text(json.dumps({"type": "Polygon", "coordinates": [list(T.exterior.coords)]}))
    assert CLI.main(["analizza", "--geojson", str(g), "--potenza", "300", "--dati", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["potenza_kwp"] == 300
    assert CLI.main(["analizza", "--geojson", str(g), "--potenza", "300", "--dati", str(tmp_path), "--fasce", "2,4",
                     "--lettura", "prudente", "--comune-istat", "099014"]) == 0
    o = json.loads(capsys.readouterr().out)
    assert o["lettura"] == "prudente" and o["cumulo"]["fasce_km"] == [2, 4] and o["comune_istat"] == "099014"
    # --gruppo infrastrutture = modulo strati_infrastrutture (agente C), anche se i suoi strati sono nel gruppo «idonee»
    assert CLI._moduli_scelti([{"modulo": "strati_infrastrutture", "gruppo": "idonee"}], "infrastrutture", None) == ["strati_infrastrutture"]
    # senza rete: il modulo è finto (quello vero scaricherebbe l'estratto OSM)
    finto = types.SimpleNamespace(scarica=lambda dest: f"scaricato in {dest.name}")
    monkeypatch.setattr(CLI, "modulo", lambda n: finto if n == "strati_infrastrutture" else None)
    monkeypatch.setattr(CLI, "registro", lambda *a: [{"id": "x", "modulo": "strati_infrastrutture", "gruppo": "idonee"}])
    assert CLI.main(["scarica", "--gruppo", "infrastrutture", "--dest", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["strati_infrastrutture"].startswith("scaricato")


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


def test_letture_degli_esiti_e_mostrabile_dell_esito(dati, monkeypatch):
    """Esiti con `letture` (moduli dell'agente A) e `mostrabile: false` nell'esito (archivio da un ripiego chiuso)."""
    def valuta(t, ctx):
        e = FR.valuta_strato(STRATI[1], t, ctx)
        return [{**e, "effetto": "condiziona", "mostrabile": False,
                 "letture": {"norma": {"effetto": "condiziona"}, "prudente": {"effetto": "esclude"}}}]
    monkeypatch.setattr(FA, "modulo", lambda n: {"strati_prova": types.SimpleNamespace(valuta=valuta)}.get(n))
    strati = [{**STRATI[1], "mostrabile": True}]                      # il registro direbbe «mostrabile»
    d = FA.analizza(T, 900, dati=dati, strati=strati, lettura="prudente")
    assert d["aree"]["prudente"]["terra"]["utile_m2"] < d["aree"]["norma"]["terra"]["utile_m2"]
    assert d["utilizzabile"] is None and d["aree"]["prudente"]["terra"]["geometria_riservata"]
    assert d["esiti"][0]["effetto_prudente"] == "esclude" and all(not k.startswith("_") for e in d["esiti"] for k in e)
    assert [g["semaforo"] for g in FA.riassunto_gruppi(d["esiti"], "prudente")] == ["rosso"]


def test_attributi_non_json(tmp_path):
    import datetime
    FR.scrivi_archivio(tmp_path / "d.sqlite", {"id": "d", "mostrabile": "false"},
                       [(box(12.5, 44.0, 12.51, 44.01), "x", "t", {"data": datetime.date(2024, 5, 1)})])
    assert FR.cerca(tmp_path / "d.sqlite", (12.4, 43.9, 12.6, 44.1))[0][3] == {"data": "2024-05-01"}
    assert FR.archivio_mostrabile(tmp_path / "d.sqlite") is False


def test_lettura_prudente_con_geom_prudente(dati, monkeypatch):
    """Pendenza (modulo dell'agente B): `_geom` = oltre il 20 % (norma), `_geom_prudente` = oltre il 15 % (prudente)."""
    s = {"id": "pendenza_area_utile", "nome": "Pendenza", "gruppo": "suolo", "effetto": "esclude", "fonte": "DTM",
         "licenza": "CC BY 4.0", "modulo": "sole", "mostrabile": True}
    norma, prudente = box(12.500, 44.020, 12.501, 44.024), box(12.500, 44.020, 12.503, 44.024)
    visti = {}

    def valuta(t, ctx):
        visti.update(ctx)
        return [{**FR.esito_vuoto(s, "interferenza"), "area_m2": FR.area_m2(norma), "quota": 1 / 6, "_geom": norma,
                 "_geom_prudente": prudente,
                 "letture": {"norma": {"effetto": "esclude", "quota_esclusa": 1 / 6},
                             "prudente": {"effetto": "esclude", "quota_esclusa": 0.5}}}]
    monkeypatch.setattr(FA, "modulo", lambda n: {"sole": types.SimpleNamespace(valuta=valuta)}.get(n))
    d = FA.analizza(T, 300, dati=dati, strati=[s], margine_m=0, pezzo_min_m2=0)
    a = d["aree"]
    assert a["norma"]["terra"]["vincoli_m2"] == pytest.approx(FR.area_m2(norma), rel=0.01)
    assert a["prudente"]["terra"]["vincoli_m2"] == pytest.approx(FR.area_m2(prudente), rel=0.01)
    assert "\"_geom" not in json.dumps(d)            # nessuna chiave privata, a nessun livello
    # soglie modificabili (Paolo 30/11 ore 21:38): predefinite 20/15, nel ctx con le loro chiavi; quella generica solo se cambiata
    assert visti["soglia_pendenza_norma_pct"] == 20 and visti["soglia_pendenza_prudente_pct"] == 15
    assert "soglia_pendenza_pct" not in visti and visti["sin_idonei"] is True
    d = FA.analizza(T, 300, dati=dati, strati=[s], pendenza_prudente_pct=12, sin_idonei=False)
    assert visti["soglia_pendenza_pct"] == 12 and visti["sin_idonei"] is False
    assert d["parametri"]["pendenza_prudente_pct"] == 12 and d["parametri"]["sin_idonei"] is False
    assert any("SIN" in a for a in d["idoneita"]["avvertenze"])


def test_cumulo_ripiego_epoca_da_tzsam(dati, monkeypatch):
    """Ripiego intorno.cumulo_fasce (senza il modulo cumulo): l'impianto OSM senza anno prende l'epoca dal TZ-SAM che lo
    ricopre (decisione di Paolo, 02/12/2026); quello con il suo anno lo tiene; nota NC anche senza impianti solo TZ-SAM."""
    from fv_vincoli import intorno as FI
    from fv_vincoli import impianti_fv as I
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: None)
    a, b = box(12.510, 44.020, 12.512, 44.022), box(12.530, 44.020, 12.532, 44.022)
    area_a, area_b = I.in_metri(a).area, I.in_metri(b).area
    _impianti(dati, "impianti_fv_osm", [(a, "A", {"area_m2": area_a, "mwp_stimati": I.mwp_stimati(area_a)}),
                                        (b, "B", {"area_m2": area_b, "anno": 2022, "mwp_stimati": I.mwp_stimati(area_b, 2022)})])
    _impianti(dati, "impianti_fv_tzsam", [(a.buffer(0.0001), "a", {"anno": 2017}), (b.buffer(0.0001), "b", {"anno": 2017})])
    r = FI.cumulo_fasce(T, {"dati": dati}, [1, 5])
    f = {x["km"]: x for x in r["fasce"]}
    assert r["calcolo"] == "intorno.cumulo_fasce" and r["doppioni"] == 2 and r["osm_epoca_tzsam"] == 1
    assert f[1]["n"] == 1 and f[1]["mwp"] == pytest.approx(I.mwp_stimati(area_a, 2017), abs=0.01)
    assert f[5]["mwp"] == pytest.approx(I.mwp_stimati(area_a, 2017) + I.mwp_stimati(area_b, 2022), abs=0.02)
    assert f[5]["n_tzsam"] == 0 and "CC BY-NC" in r["nota_nc"]
    # senza TZ-SAM: densità «anno ignoto», niente nota NC
    (dati / "impianti_fv_tzsam.sqlite").unlink()
    r0 = FI.cumulo_fasce(T, {"dati": dati}, [1])
    assert r0["fasce"][0]["mwp"] == pytest.approx(I.mwp_stimati(area_a), abs=0.01) and not r0["nota_nc"]


def test_cumulo_dall_interfaccia_di_d(dati, monkeypatch):
    """Adattatore per `cumulo.cumulo` dell'agente D (fasce con osm / tzsam_solo / totale)."""
    from fv_vincoli import intorno as FI
    r = {"disponibile": True, "fasce_km": [2, 10], "licenza": "ODbL 1.0 + CC BY-NC 4.0", "nota": "",
         "fasce": [{"km": 2, "osm": {"n": 1, "ettari": 2.0, "mwp_stimati": 1.0}, "tzsam_solo": {"n": 1, "ettari": 1.0, "mwp_stimati": 0.5},
                    "totale": {"n": 2, "ettari": 3.0, "mwp_stimati": 1.5}, "area_fascia_km2": 13.0},
                   {"km": 10, "osm": {"n": 3, "ettari": 9.0, "mwp_stimati": 5.0}, "tzsam_solo": {"n": 1, "ettari": 1.0, "mwp_stimati": 0.5},
                    "totale": {"n": 4, "ettari": 10.0, "mwp_stimati": 5.5}, "area_fascia_km2": 320.0}],
         "impianti": [{"distanza_m": 700, "_g": "x"}], "fonti": [{"fonte": "TZ-SAM", "licenza": "CC BY-NC 4.0", "attribuzione": "TZ-SAM",
                                                                 "modifiche": "ritaglio", "usata": True}]}
    finto = types.SimpleNamespace(cumulo=lambda t, ctx, f: r)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: finto if n == "cumulo" else None)
    c = FI.cumulo_fasce(T, {"dati": dati}, [2, 10])
    assert [f["n"] for f in c["fasce"]] == [2, 4] and c["fasce"][0]["n_tzsam"] == 1 and c["fasce"][1]["mwp"] == 5.5
    assert c["piu_vicino_m"] == 700 and "CC BY-NC" in c["nota_nc"] and "impianti" not in c
    assert any("ritaglio" in f["testo"] for f in c["fonti"])
