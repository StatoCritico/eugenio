"""Prove di L7 (18/12/2026, agente «infrastrutture»): autostrade, strade, ferrovie e aeroporti dal DBSN dell'IGM
(fonte ufficiale, ODbL 1.0) al posto di OpenStreetMap. Campione VERO del WFS «dbsn-simplex» (Rimini, più due elementi
ferroviari che il DBSN ha preso da OpenStreetMap) ed estratto vero della pagina di download; nessuna rete."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import shapely
from shapely.geometry import box, shape

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import idonee, regioni as RG, strati_infrastrutture as OSM, strati_infrastrutture_igm as I  # noqa: E402
from fv_vincoli.archivio import leggi_info  # noqa: E402

CAMPIONI = QUI / "campioni"
WFS = json.loads((CAMPIONI / "igm_dbsn_wfs_rimini.json").read_text(encoding="utf-8"))
RISPOSTE = {k: v for k, v in WFS.items() if not k.startswith("_")}
# terreno a ~37 m dall'A14 (Rimini sud), tutto entro 300 m
T_A14 = box(12.59385, 44.01158, 12.59515, 44.01278)
# terreno accanto alla Firenze–Roma linea lenta, tratto che il DBSN ha preso da OpenStreetMap (meta_ist 03)
T_OSM = box(11.9930, 43.0142, 11.9945, 43.0150)


@pytest.fixture(scope="module")
def dati(tmp_path_factory):
    d = tmp_path_factory.mktemp("igm")
    n = I.costruisci_wfs(None, d, risposte=RISPOSTE)
    assert n == {"igm_autostrade": 22, "igm_strade_principali": 19, "igm_ferrovie": 7, "igm_aeroporti": 1}
    return d


def es(strato, esito="vicino", **k):
    return {"strato": strato, "nome": strato, "gruppo": "idonee", "effetto": "idonea", "esito": esito, "elementi": [],
            "distanza_m": k.pop("distanza_m", 40.0), "fonte": k.pop("fonte", ""), "licenza": k.pop("licenza", ""), **k}


# ------------------------------------------------------------------------------------------------ classificazione

def _igm_ufficiale() -> bool:
    """Il DBSN dell'IGM vale come fonte ufficiale per la V4 se gli id igm_* non stanno in [fonti] non_ufficiali
    (decisione di Paolo del 18/12/2026: fonte ufficiale; la prova test_dbsn_fonte_ufficiale_decisione_18_12 lo fissa)."""
    return "igm_autostrade" not in (idonee.carica_regole().get("fonti") or {}).get("non_ufficiali", [])

def test_classifica_codici_dbsn():
    c = I.classifica
    assert c("tr_str", {"tr_str_cf": "01", "tr_str_ty": "01", "tr_str_sta": "01", "tr_str_nom": "A14_Autostrada Adriatica"}) \
        == [("igm_autostrade", "autostrada")]
    assert c("tr_str", {"tr_str_cf": "01", "tr_str_ty": "01", "tr_str_nom": "RA11_Raccordo"}) == [("igm_autostrade", "raccordo")]
    assert c("tr_str", {"tr_str_cf": "01", "tr_str_ty": "01", "tr_str_nom": "UNK"}) == [("igm_autostrade", "altra_autostrada")]
    assert c("tr_str", {"tr_str_cf": "01", "tr_str_ty": "04"}) == [("igm_autostrade", "svincolo")]
    assert c("tr_str", {"tr_str_cf": "02", "tr_str_ty": "01"}) == [("igm_strade_principali", "superstrada")]
    assert c("tr_str", {"tr_str_cf": "03", "tr_str_ty": "01"}) == [("igm_strade_principali", "extraurbana_secondaria")]
    assert c("tr_str", {"tr_str_cf": "01", "tr_str_ty": "01", "tr_str_sta": "02"}) == []         # in costruzione
    assert c("tr_str", {"tr_str_cf": "05", "tr_str_ty": "01"}) == []                             # urbana di quartiere
    assert c("sv_str", {"sv_str_ty": "0401"}) == [] and c("sv_str", {"sv_str_ty": "01"}) == [("igm_autostrade", "area_autostradale")]
    assert c("el_fer", {"el_fer_sta": "03"}) == [("igm_ferrovie", "linea_dismessa")]
    assert c("sv_aer", {"sv_aer_ty": "01", "sv_aer_uso": "05"}) == [("igm_aeroporti", "militare")]
    assert c("sv_aer", {"sv_aer_ty": "01", "sv_aer_uso": "06", "sv_aer_iat": "UNK"}) == [("igm_aeroporti", "aviosuperficie")]
    assert c("sv_aer", {"sv_aer_ty": "01", "sv_aer_uso": "01", "sv_aer_iat": "RMI"}) == [("igm_aeroporti", "aeroporto")]
    assert c("sv_aer", {"sv_aer_ty": "05"}) == [("igm_aeroporti", "eliporto")]
    a = I.attributi("tr_str", {"classid": "{AB}", "meta_ist": "03", "tr_str_cf": "03", "tr_str_nom": "SS16_Adriatica"})
    assert a == {"dbsn": "AB", "origine": "OpenStreetMap", "classifica_cds": "C", "classifica_amministrativa": "statale"}
    assert I.nome_dbsn("A14_Autostrada Adriatica") == "A14 Autostrada Adriatica" and I.nome_dbsn("UNK") == ""


def test_campione_vero_wfs_archivi(dati):
    """Campione vero: A14 e SP31 a Rimini, la Bologna–Ancona, l'aeroporto Fellini (LIPR, RMI), la stazione di Rimini.
    L'area di casello del campione non tocca i tratti di A14 del riquadro: il filtro delle aree autostradali la toglie."""
    from fv_vincoli.archivio import cerca
    info = leggi_info(dati / "igm_aeroporti.sqlite")
    assert info["licenza"] == "ODbL 1.0" and "Istituto Geografico Militare" in info["attribuzione"]
    assert info["mostrabile"] == "true" and info["n_da_osm"] == "0"
    aer = cerca(dati / "igm_aeroporti.sqlite", (12.5, 43.9, 12.7, 44.1))
    assert [(n, t, a.get("icao"), a.get("iata")) for _g, n, t, a in aer] == \
        [("Aeroporto internazionale Federico Fellini - Rimini", "aeroporto", "LIPR", "RMI")]
    aut = cerca(dati / "igm_autostrade.sqlite", (12.5, 43.9, 12.7, 44.1))
    assert {t for *_x, t, _a in aut} == {"autostrada"} and all(n == "A14 Autostrada Adriatica" for _g, n, _t, _a in aut)
    fer = cerca(dati / "igm_ferrovie.sqlite", (11.9, 42.9, 12.7, 44.1))
    assert sum(1 for *_x, a in fer if a.get("origine") == "OpenStreetMap") == 2
    assert leggi_info(dati / "igm_ferrovie.sqlite")["n_da_osm"] == "2"
    assert sorted(x.name for x in dati.iterdir()) == ["LEGGIMI_ODbL_igm_dbsn.txt"] + [f"{s}.sqlite" for s in sorted(I.STRATI)]


# ------------------------------------------------------------------------------------------------ valutazione
def test_valuta_fasce_anche_per_le_regole_dello_strato_sostituito(dati):
    e = {x["strato"]: x for x in I.valuta(T_A14, {"dati": dati})}
    a = e["igm_autostrade"]
    assert a["esito"] == "vicino" and 30 < a["distanza_m"] < 45
    f300 = next(f for f in a["fasce"] if f["m"] == 300 and f["tipi"] == ["autostrada"])
    assert f300["quota"] == 1.0                    # tutto entro 300 m (regola naz_l2_autostrade, strato «autostrade»)
    assert any(f["m"] == 60 for f in a["fasce"])   # fascia del Codice della strada (naz_fascia_autostrada)
    assert "OpenStreetMap" not in a["fonte"]
    s = e["igm_strade_principali"]
    assert {(f["m"], tuple(f["tipi"])) for f in s["fasce"]} >= {(150.0, ("superstrada",))}
    # 18/12/2026: le fasce di 40 e 30 m non sono più regole «informa» ma lo strato igm_fasce_stradali
    assert not any(f["m"] in (30.0, 40.0) for f in s["fasce"])


def test_elementi_da_openstreetmap_restano_non_ufficiali(dati):
    e = {x["strato"]: x for x in I.valuta(T_OSM, {"dati": dati})}["igm_ferrovie"]
    assert e["esito"] in ("vicino", "interferenza") and "OpenStreetMap" in e["fonte"] and "OpenStreetMap" in e["nota"]
    reg = {s["id"]: s for s in FV.registro()}
    assert idonee.fonte_strato(e, idonee.carica_regole(), reg)[1] is False
    ufficiale = {**e, "fonte": reg["igm_ferrovie"]["fonte"]}
    assert idonee.fonte_strato(ufficiale, idonee.carica_regole(), reg)[1] is _igm_ufficiale()    # ODbL da sola non basta più


def test_archivio_mancante_non_disponibile(tmp_path):
    e = I.valuta(T_A14, {"dati": tmp_path})
    assert {x["esito"] for x in e} == {"non_disponibile"} and len(e) == 5     # 4 archivi + igm_fasce_stradali


# ------------------------------------------------------------------------------------------------ sostituzioni
def test_sostituzione_nazionale_e_ripiego():
    strati = FV.registro()
    osm = es("autostrade", fonte="OpenStreetMap", licenza="ODbL 1.0")
    igm = es("igm_autostrade", fonte="Istituto Geografico Militare – DataBase di Sintesi Nazionale (DBSN)")
    out = RG.applica([osm, igm, es("ferrovie"), es("igm_ferrovie", "non_disponibile")], strati, {"regione": "Marche"})
    ids = [x["strato"] for x in out]
    assert ids == ["igm_autostrade", "ferrovie"]
    assert out[0]["sostituisce"] == ["autostrade"] and "prevale" in out[0]["nota"]
    assert "non ancora disponibile" in out[1]["nota"]
    # regione ignota: la sostituzione nazionale vale lo stesso
    assert [x["strato"] for x in RG.applica([osm, igm], strati, {})] == ["igm_autostrade"]


def test_regole_esistenti_leggono_lo_strato_che_sostituisce(dati):
    """naz_l2_autostrade (strato = "autostrade", affidabilità alta) con l'esito IGM: criterio certo, fonte ufficiale,
    classe «idonea»; con lo stesso esito ma da OpenStreetMap resta «idonea_da_confermare» (V4 invariata)."""
    ctx = {"regione": "Marche", "potenza_kwp": 900, "cer": True, "dati": dati}
    esiti = RG.applica(I.valuta(T_A14, ctx) + [es("autostrade", fonte="OpenStreetMap", licenza="ODbL 1.0")],
                       FV.registro(), ctx)
    c = idonee.classifica(esiti, ctx)
    k = next(x for x in c["criteri"] if x["id"] == "naz_l2_autostrade")
    assert k["copertura"] == "intera" and k["fonte_ufficiale"] is _igm_ufficiale()
    if _igm_ufficiale():
        assert k["livello"] == "certa" and c["classe"] == "idonea"
    else:
        assert k["livello"] != "certa" and c["classe"] != "idonea"
    osm = [{**x, "strato": "autostrade", "fonte": "OpenStreetMap", "licenza": "ODbL 1.0", "sostituisce": None}
           if x["strato"] == "igm_autostrade" else x for x in esiti]
    c2 = idonee.classifica(osm, ctx)
    assert c2["classe"] == "idonea_da_confermare"
    # fasce del Codice della strada per le strade di tipo B e C: dal 18/12/2026 strato igm_fasce_stradali, non più regole
    assert not any(i["id"].startswith("naz_fascia_extraurbana") for i in c["informazioni"])


# ------------------------------------------------------------------------------------------------ registro e testi
def test_registro_e_regole():
    reg = {s["id"]: s for s in FV.registro()}
    for sid, osm in (("igm_autostrade", "autostrade"), ("igm_strade_principali", "strade_principali"),
                     ("igm_ferrovie", "ferrovie"), ("igm_aeroporti", "aeroporti")):
        s = reg[sid]
        assert s["sostituisce"] == [osm] and osm in reg and not s.get("regione")
        assert s["licenza"] == "ODbL 1.0" and s["mostrabile"] is True and s["fonte_ufficiale"] is True
        assert s["modulo"] == "strati_infrastrutture_igm" and FV.modulo(s["modulo"]) is not None
        assert s["effetto"] == reg[osm]["effetto"] and s["gruppo"] == reg[osm]["gruppo"]
    # decisione di Paolo del 18/12/2026: il DBSN è fonte ufficiale per la V4 (nessun id igm_* tra i non ufficiali)
    nu = (idonee.carica_regole().get("fonti") or {}).get("non_ufficiali", [])
    assert not {"igm_autostrade", "igm_strade_principali", "igm_ferrovie", "igm_aeroporti"} & set(nu)
    from fv_vincoli import allegati
    t = allegati.testi()
    assert {"enac_igm", "fasce_strade_igm"} <= {v["id"] for v in t["verifica"]}
    assert len({v["id"] for v in t["verifica"]}) == len(t["verifica"])
    assert allegati.valore_legale("igm_ferrovie", reg["igm_ferrovie"])["classe"] == "tecnico"


def test_elenco_province_dalla_pagina_vera():
    html = (CAMPIONI / "igm_dbsn_download_estratto.html").read_text(encoding="utf-8")
    el = I.elenco_province(html + html.replace("2025-07-28", "2024-01-01"))
    assert [(s, d) for s, d, _u in el] == [("BO", "2025-07-28"), ("FC", "2025-07-28"), ("RN", "2025-07-28")]
    assert el[2][2] == "https://igmi.esercito.difesa.it/porta-magna/data/dbsn/RN_dbsn_2025-07-28.zip"


def test_costruisci_senza_zip(tmp_path, monkeypatch):
    monkeypatch.delenv("FV_VINCOLI_DBSN_ZIP", raising=False)
    assert "errore" in I.costruisci(tmp_path)


def test_dbsn_fonte_ufficiale_decisione_18_12(dati):
    """Decisione di Paolo del 18/12/2026: con il DBSN il terreno a ~37 m dall'A14 è «idonea» (criterio certo, fonte
    ufficiale); gli elementi del DBSN presi da OpenStreetMap restano non ufficiali (prova sopra)."""
    assert _igm_ufficiale()
    ctx = {"regione": "Marche", "potenza_kwp": 900, "cer": True, "dati": dati}
    osm = es("autostrade", fonte="OpenStreetMap", licenza="ODbL 1.0")      # lo strato che il DBSN sostituisce
    c = idonee.classifica(RG.applica(I.valuta(T_A14, ctx) + [osm], FV.registro(), ctx), ctx)
    k = next(x for x in c["criteri"] if x["id"] == "naz_l2_autostrade")
    assert k["fonte_ufficiale"] is True and k["livello"] == "certa" and c["classe"] == "idonea"
