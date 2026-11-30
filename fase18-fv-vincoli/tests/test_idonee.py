"""Prove delle aree idonee (agente C): motore delle regole con esiti SINTETICI e strati delle infrastrutture da campioni
SINTETICI (Overpass JSON e OSM XML). Nessuna rete."""
from __future__ import annotations

import copy
import json
import re
import sqlite3
import sys
import tomllib
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

from fv_vincoli import idonee  # noqa: E402

CAMPIONI = QUI / "campioni"


def caso(nome: str) -> tuple[list[dict], dict]:
    d = json.loads((CAMPIONI / f"esiti_{nome}.json").read_text(encoding="utf-8"))
    return d["esiti"], d["ctx"]


def crit(r: dict, cid: str) -> dict:
    return next(c for c in r["criteri"] if c["id"] == cid)


def esito(esiti: list[dict], sid: str) -> dict:
    return next(e for e in esiti if e["strato"] == sid)


# ------------------------------------------------------------------------------------------------ regole
def test_regole_ben_scritte():
    d = idonee.carica_regole()
    ids = [r["id"] for r in d["regola"]]
    assert len(ids) == len(set(ids)) > 30
    for r in d["regola"]:
        assert r["fonte"].startswith("https://"), r["id"]
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["verificata"]), r["id"]
        if r["tipo"] == "idonea":
            assert r.get("affidabilita") in ("alta", "media"), r["id"]
        if r["ambito"] != "nazionale" and r["tipo"] == "idonea":
            # le aree idonee regionali non sono mai «alta» né eccezioni al divieto agricolo
            assert r["affidabilita"] == "media" and not r.get("eccezione_agricola"), r["id"]
    # solo le lettere del c. 2 dell'art. 11-bis sono eccezioni al divieto agricolo
    ecc = {r["id"] for r in d["regola"] if r.get("eccezione_agricola")}
    assert "naz_l4_zone_produttive" not in ecc and "naz_b_bonifiche" not in ecc
    assert {"naz_l2_autostrade", "naz_l1_stabilimenti", "naz_c_cave", "naz_d_discariche", "naz_e_ferrovie", "naz_f_aeroporti"} <= ecc


def test_regola_scritta_male(tmp_path):
    p = tmp_path / "r.toml"
    p.write_text('[[regola]]\nid="x"\ncodice="c"\nambito="Atlantide"\ntipo="idonea"\ntesto="t"\nstato="vigente"\n'
                 'fonte="https://x"\nverificata="2026-11-30"\ncondizione={}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="ambito"):
        idonee.carica_regole(p)


def test_regione():
    assert idonee.regione({"regione": "emilia romagna"}) == "Emilia-Romagna"
    assert idonee.regione({"comune_istat": "099014"}) == "Emilia-Romagna"
    assert idonee.regione({"comune_istat": "058091"}) == "Lazio"
    assert idonee.regione({"comune_istat": "001272"}) == "Piemonte"
    assert idonee.regione({}) is None


# ------------------------------------------------------------------------------------------------ casi richiesti
def test_fascia_autostradale_cer_sotto_1_mw():
    esiti, ctx = caso("autostrada_cer_er")
    r = idonee.classifica(esiti, ctx)
    assert r["classe"] == "idonea"
    assert r["regime"] == "cer" and r["in_evidenza"]
    c = crit(r, "naz_l2_autostrade")
    assert c["soddisfatto"] is True and c["copertura"] == "intera" and "300 m" in c["misura"]
    assert r["procedura"] == "PAS" and "lett. f" in r["procedura_dettaglio"]["riferimento"]
    assert "nessuna VIA" in r["procedura_dettaglio"]["via"]
    assert r["agricolo"]["fv_a_terra"] == "ammesso_eccezione"
    assert r["regione"] == "Emilia-Romagna"
    ids_info = {i["id"] for i in r["informazioni"]}
    assert {"cer_dm414", "cer_pnrr", "er_10c7_cer", "er_1c5_colture_certificate", "er_4_sau"} <= ids_info
    assert any("Normattiva" in f["url"] or "normattiva" in f["url"] for f in r["fonti"])
    # contratto § 6: campi obbligatori
    for k in ("regime", "classe", "criteri", "procedura", "agricolo", "nota"):
        assert k in r
    for c in r["criteri"]:
        assert {"codice", "testo", "soddisfatto", "misura"} <= set(c)


def test_fascia_autostradale_solo_in_parte():
    esiti, ctx = caso("autostrada_cer_er")
    f = next(x for x in esito(esiti, "autostrade")["fasce"] if x["m"] == 300 and x["tipi"] == ["autostrada"])
    f["quota"] = 0.6
    r = idonee.classifica(esiti, ctx)
    assert r["classe"] == "da_verificare"
    assert crit(r, "naz_l2_autostrade")["soddisfatto"] is None
    # la CER resta: il FV a terra in zona agricola è ammesso per la CER, non per l'autostrada
    assert r["agricolo"]["fv_a_terra"] in ("ammesso_cer", "da_verificare")


def test_agricolo_senza_eccezioni():
    esiti, ctx = caso("agricolo_senza_eccezioni")
    r = idonee.classifica(esiti, ctx)
    assert r["classe"] == "ordinaria" and r["regime"] == "ordinario"
    assert r["agricolo"]["zona_agricola"] == "si"
    assert r["agricolo"]["fv_a_terra"] == "vietato"
    assert r["procedura"] == "non ammesso a terra"
    assert any(i["id"] == "nessuna_legge_lazio" for i in r["informazioni"])
    # agrivoltaico: sempre ammesso, sotto 5 MW in attività libera
    r2 = idonee.classifica(esiti, {**ctx, "agrivoltaico": True})
    assert r2["agricolo"]["fv_a_terra"] == "non_pertinente"
    assert r2["procedura"] == "attività libera" and "lett. e" in r2["procedura_dettaglio"]["riferimento"]
    # stesso terreno per una CER (sotto 1 MW): il divieto agricolo non vale
    r3 = idonee.classifica(esiti, {**ctx, "cer": True, "potenza_kwp": 990})
    assert r3["agricolo"]["fv_a_terra"] == "ammesso_cer" and r3["regime"] == "cer" and r3["procedura"] == "PAS"
    # 6 MW agrivoltaico: autorizzazione unica e verifica di assoggettabilità
    r4 = idonee.classifica(esiti, {**ctx, "agrivoltaico": True, "potenza_kwp": 6000})
    assert r4["procedura"] == "AU" and "verifica di assoggettabilità" in r4["procedura_dettaglio"]["via"]


def test_natura2000():
    esiti, ctx = caso("natura2000")
    r = idonee.classifica(esiti, ctx)
    assert r["classe"] == "non_idonea"
    assert crit(r, "prog_natura2000")["copertura"] == "parziale"
    assert "Corte cost. 156/2026" in crit(r, "prog_natura2000")["nota"]
    assert r["regione"] == "Marche"     # dal codice ISTAT
    assert any("art. 7 c. 2" in n for n in r["procedura_dettaglio"]["note"])
    # niente attività libera nei siti Natura 2000, anche in zona produttiva
    e2 = copy.deepcopy(esiti)
    z = esito(e2, "zone_industriali")
    z["fasce"][0]["quota"] = 1.0
    z["esito"] = "interferenza"
    esito(e2, "uso_suolo_agricolo").update({"esito": "nessuna", "quota": 0.0, "distanza_m": None})
    r2 = idonee.classifica(e2, {**ctx, "potenza_kwp": 3000})
    assert r2["procedura"] == "AU" and r2["classe"] == "da_verificare"
    # area idonea per legge dentro Natura 2000: conflitto → da verificare (scelta prudente)
    e3 = copy.deepcopy(esiti)
    a = esito(e3, "autostrade")
    next(x for x in a["fasce"] if x["m"] == 300 and x["tipi"] == ["autostrada"])["quota"] = 1.0
    assert idonee.classifica(e3, ctx)["classe"] == "da_verificare"


def test_dato_mancante_da_verificare():
    esiti, ctx = caso("dato_mancante")
    r = idonee.classifica(esiti, ctx)
    # autostrada piena ma Natura 2000 non controllata: mai «idonea» per difetto
    assert r["classe"] == "da_verificare"
    assert crit(r, "prog_natura2000")["copertura"] == "ignota"
    assert any("non controllato" in m for m in r["motivi"])
    # archivio delle autostrade mancante: il criterio è ignoto, la classe resta da verificare
    e2 = copy.deepcopy(esiti)
    for e in e2:
        if e["strato"] in ("natura2000", "autostrade"):
            e.update({"esito": "non_disponibile", "fasce": [], "quota": 0.0, "distanza_m": None})
    r2 = idonee.classifica(e2, ctx)
    assert r2["classe"] == "da_verificare"
    assert crit(r2, "naz_l2_autostrade")["soddisfatto"] is None
    # senza alcun esito: da verificare o ordinaria, mai idonea
    r3 = idonee.classifica([], ctx)
    assert r3["classe"] != "idonea"
    assert r3["agricolo"]["zona_agricola"] == "non_nota"


def test_emilia_romagna_regola_regionale():
    esiti, ctx = caso("er_bonifica_100")
    r = idonee.classifica(esiti, ctx)
    assert r["regione"] == "Emilia-Romagna"
    c = crit(r, "er_3a_bonifiche_100")
    assert c["copertura"] == "parziale" and "40 m" in c["misura"]
    assert r["classe"] == "da_verificare"
    assert r["agricolo"]["zona_agricola"] == "no" and r["agricolo"]["fv_a_terra"] == "ammesso"
    # con la fascia calcolata (terreno tutto entro 100 m): resta da verificare (affidabilità media: disponibilità)
    e2 = copy.deepcopy(esiti)
    esito(e2, "sin")["fasce"] = [{"m": 100, "tipi": None, "quota": 1.0, "distanza_m": 40.0}]
    r2 = idonee.classifica(e2, ctx)
    assert crit(r2, "er_3a_bonifiche_100")["soddisfatto"] is True and r2["classe"] == "da_verificare"
    # entro 500 m da un bene tutelato: le Regioni non possono qualificarla idonea (art. 11-bis c. 4 lett. m)
    esito(e2, "paesaggio_136").update({"esito": "vicino", "distanza_m": 200.0})
    c3 = crit(idonee.classifica(e2, ctx), "er_3a_bonifiche_100")
    assert c3["soddisfatto"] is False and "lett. m" in c3["misura"]
    # in Piemonte la stessa regola regionale non c'è
    r4 = idonee.classifica(esiti, {**ctx, "comune_istat": "001272"})
    assert not any(c["id"].startswith("er_") for c in r4["criteri"])
    assert any(c["id"] == "pie_4b_bonifiche_100" for c in r4["criteri"])


def test_sicilia_anello_e_norma_incerta():
    esiti, ctx = caso("agricolo_senza_eccezioni")
    st = esito(esiti, "stazioni_elettriche")
    for f in st["fasce"]:
        f["quota"] = 1.0 if f["m"] == 500 else 0.0
    r = idonee.classifica(esiti, {**ctx, "regione": "Sicilia"})
    c = crit(r, "sic_cabine_500")
    assert c["soddisfatto"] is True and c["stato"] == "incerta"
    assert r["classe"] == "da_verificare"
    # nella prima fascia di 50 m la norma non vale
    next(f for f in st["fasce"] if f["m"] == 50)["quota"] = 0.2
    assert crit(idonee.classifica(esiti, {**ctx, "regione": "Sicilia"}), "sic_cabine_500")["copertura"] == "parziale"


def test_sardegna_sempre_da_verificare():
    esiti, ctx = caso("autostrada_cer_er")
    r = idonee.classifica(esiti, {**ctx, "regione": "Sardegna", "comune_istat": ""})
    assert r["classe"] == "da_verificare"
    assert any("L.R. 20/2024" in m for m in r["motivi"])


def test_procedure_e_soglie():
    esiti, ctx = caso("agricolo_senza_eccezioni")
    e = copy.deepcopy(esiti)
    a = esito(e, "autostrade")
    next(x for x in a["fasce"] if x["m"] == 300 and x["tipi"] == ["autostrada"])["quota"] = 1.0
    r = idonee.classifica(e, {**ctx, "potenza_kwp": 8000})
    assert r["classe"] == "idonea" and r["procedura"] == "PAS" and "lett. b" in r["procedura_dettaglio"]["riferimento"]
    r = idonee.classifica(e, {**ctx, "potenza_kwp": 20000})
    assert r["procedura"] == "AU" and "d-quater" in r["procedura_dettaglio"]["via"]
    r = idonee.classifica(e, {**ctx, "potenza_kwp": 400000})
    assert r["procedura"] == "AU statale"
    # fuori dalle aree idonee e fuori zona agricola: oltre 10 MW VIA statale
    e2 = copy.deepcopy(esiti)
    esito(e2, "uso_suolo_agricolo").update({"esito": "nessuna", "quota": 0.0, "distanza_m": None})
    r = idonee.classifica(e2, {**ctx, "potenza_kwp": 15000})
    assert r["procedura"] == "AU" and "VIA statale" in r["procedura_dettaglio"]["via"]


def test_strato_assente_non_blocca_ma_avvisa():
    esiti, ctx = caso("autostrada_cer_er")
    senza = [e for e in esiti if e["strato"] != "unesco"]
    r = idonee.classifica(senza, ctx)
    assert r["classe"] == "idonea"
    assert any("UNESCO" in a for a in r["avvertenze"])


# ------------------------------------------------------------------------------------------------ strati infrastrutture
def test_classifica_tag():
    from fv_vincoli.strati_infrastrutture import classifica_tag as ct
    assert ct({"highway": "motorway", "ref": "A14"}, "linea") == [("autostrade", "autostrada")]
    assert ct({"highway": "motorway", "ref": "RA 11"}, "linea") == [("autostrade", "raccordo")]
    assert ct({"highway": "motorway"}, "linea") == [("autostrade", "altra_autostrada")]
    assert ct({"highway": "trunk", "oneway": "yes", "lanes": "2"}, "linea") == [("strade_principali", "superstrada")]
    assert ct({"highway": "trunk", "lanes": "2"}, "linea") == [("strade_principali", "extraurbana_principale")]
    assert ct({"railway": "rail"}, "linea") == [("ferrovie", "linea")]
    assert ct({"railway": "tram"}, "linea") == []
    assert ct({"landuse": "retail"}, "area") == [("zone_industriali", "commerciale")]
    assert ct({"power": "plant", "plant:source": "solar"}, "area") == []
    assert ct({"power": "plant", "plant:source": "gas"}, "area") == [("stabilimenti", "centrale")]
    assert ct({"power": "substation", "voltage": "132000;20000"}, "punto") == [("stazioni_elettriche", "cabina_primaria")]
    assert ct({"power": "substation", "voltage": "15000"}, "punto") == []
    assert ct({"power": "substation", "operator": "Terna"}, "punto") == [("stazioni_elettriche", "stazione_rtn")]
    assert ct({"aeroway": "aerodrome", "iata": "RMI"}, "punto") == [("aeroporti", "aeroporto")]


def _ctx_dati(tmp_path):
    return {"dati": tmp_path, "potenza_kwp": 900, "cer": True, "agrivoltaico": False, "regione": "Emilia-Romagna"}


def test_overpass_sintetico_archivi_e_fasce(tmp_path):
    from shapely.geometry import box
    from fv_vincoli import strati_infrastrutture as S
    d = json.loads((CAMPIONI / "overpass_sintetico.json").read_text(encoding="utf-8"))
    n = S.costruisci_overpass(None, tmp_path, risposta=d)
    assert n["autostrade"] >= 3 and n["ferrovie"] >= 2 and n["zone_industriali"] >= 1 and n["discariche"] == 1
    assert n["stazioni_elettriche"] == 1 and n["aeroporti"] == 1 and n["stabilimenti"] == 1
    assert (tmp_path / "LEGGIMI_ODbL_infrastrutture.txt").read_text(encoding="utf-8").count("Open Database License") == 1
    db = sqlite3.connect(tmp_path / "autostrade.sqlite")
    info = dict(db.execute("SELECT chiave, valore FROM info").fetchall())
    tipi = {t for (t,) in db.execute("SELECT tipo FROM elementi")}
    db.close()
    assert info["licenza"] == "ODbL 1.0" and "OpenStreetMap" in info["attribuzione"]
    assert {"autostrada", "svincolo", "raccordo"} <= tipi
    # terreno di ~150 × 220 m a est dell'autostrada A99 SINTETICA (da ~40 m a ~190 m)
    t = box(11.0005, 44.004, 11.0024, 44.006)
    es = S.valuta(t, _ctx_dati(tmp_path))
    a = esito(es, "autostrade")
    f300 = next(x for x in a["fasce"] if x["m"] == 300 and x["tipi"] == ["autostrada"])
    assert f300["quota"] == 1.0 and 30 < f300["distanza_m"] < 50
    f60 = next(x for x in a["fasce"] if x["m"] == 60)
    assert 0 < f60["quota"] < 0.3
    r = idonee.classifica(es, _ctx_dati(tmp_path))
    assert crit(r, "naz_l2_autostrade")["soddisfatto"] is True
    assert any(i["id"] == "naz_fascia_autostrada" for i in r["informazioni"])
    # strati degli altri agenti assenti: avvertenze, non «idonea» per difetto di quei dati… ma qui mancano del tutto
    assert r["avvertenze"]
    # terreno dentro la discarica SINTETICA
    t2 = box(11.0405, 44.0105, 11.0415, 44.0115)
    r2 = idonee.classifica(S.valuta(t2, _ctx_dati(tmp_path)), _ctx_dati(tmp_path))
    assert crit(r2, "naz_d_discariche")["soddisfatto"] is True and r2["classe"] == "da_verificare"


def test_archivio_mancante_non_disponibile(tmp_path):
    from shapely.geometry import box
    from fv_vincoli import strati_infrastrutture as S
    es = S.valuta(box(11.0, 44.0, 11.001, 44.001), _ctx_dati(tmp_path))
    assert {e["strato"] for e in es} == set(S.STRATI)
    assert all(e["esito"] == "non_disponibile" and "non ancora preparato" in e["nota"] for e in es)
    assert idonee.classifica(es, _ctx_dati(tmp_path))["classe"] == "da_verificare"


def test_registro_strati_infrastrutture():
    from fv_vincoli import strati_infrastrutture as S
    d = tomllib.loads((QUI.parent / "fv_vincoli" / "registro.toml").read_text(encoding="utf-8"))
    miei = [s for s in d["strato"] if s["modulo"] == "strati_infrastrutture"]
    assert {s["id"] for s in miei} == set(S.STRATI)
    for s in miei:
        assert s["gruppo"] == "idonee" and s["effetto"] in ("idonea", "informa") and s["licenza"] == "ODbL 1.0"
    # ogni strato citato dalle regole esiste nel registro
    citati = {(r.get("condizione") or {}).get("strato") for r in idonee.carica_regole()["regola"]} - {None}
    assert citati <= {s["id"] for s in miei}


def test_pbf_sintetico(tmp_path):
    pytest.importorskip("osmium")
    from fv_vincoli import strati_infrastrutture as S
    ridotto = S.filtra_pbf(CAMPIONI / "infrastrutture_sintetico.osm", tmp_path / "ridotto.osm.pbf")
    ogg = list(S.oggetti_pbf(ridotto))
    tipi = sorted((f, S.classifica_tag(t, f if f != "area" else "area") or S.classifica_tag(t, "punto"))[0] for t, f, _g, _i in ogg)
    assert tipi.count("linea") == 2 and tipi.count("area") == 1 and tipi.count("punto") == 1
    n = S.costruisci_da_oggetti(iter(ogg), tmp_path / "arch", "SINTETICO", "https://esempio.invalid", "2026-11-30")
    assert n["autostrade"] == 1 and n["zone_industriali"] == 1 and n["ferrovie"] == 1 and n["stazioni_elettriche"] == 1
