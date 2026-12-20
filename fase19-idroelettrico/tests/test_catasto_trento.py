"""Catasto di Trento: grandi derivazioni idroelettriche (impianti e condotte) e centrali del PUP, su un campione vero
dei tre zip del SIAT (5 pratiche GDI, 9 righe del P017; titolare tolto)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from idro.catasti import trento as T

CAMPIONE = Path(__file__).parent / "dati" / "catasto_trento_campione.json"
# titolari delle 9 righe P017 del campione nello zip originale (campo descr e «Titolare=» in note)
TITOLARI = ("AGSM", "ENEL", "PRIMIERO ENERGIA", "ACSM PRIMIERO", "ASM ROVERETO", "EDISON")


def _el():
    return T.leggi(CAMPIONE)


def _per_nome(el):
    return {e["nome"]: e for e in el}


def test_contratto():
    assert T.FONTE == "cat_trento" and T.LICENZA == "CC BY 4.0"
    assert "Provincia autonoma di Trento" in T.ATTRIBUZIONE and "CC BY 4.0" in T.ATTRIBUZIONE
    assert set(T.STRATI) == {"impianti", "condotte", "pup"}
    assert all("descr" not in campi for _, campi in T.STRATI.values())          # il titolare non si scarica


def test_titolare_tolto_dalle_note():
    # riga vera del P017 (CIMEGO_1)
    assert T._senza_titolare("Q_media=7436 | Q_max=34050 | kw_nom=52984 | Titolare=ENEL") == \
        "Q_media=7436 | Q_max=34050 | kw_nom=52984"


def test_conteggi_per_tipo():
    el = _el()
    assert Counter(e["tipo"] for e in el) == {"centrale": 13, "presa": 28, "restituzione": 12}
    assert all(e["fonte"] == "cat_trento" and e["attributi"]["licenza"] == "CC BY 4.0" for e in el)
    assert sum(1 for e in el if e["attributi"].get("dmv")) == 4


def test_pup_fuso_con_la_centrale_gdi():
    n = _per_nome(_el())
    # S. COLOMBANO_2 + S. COLOMBANO_3: due concessioni nella stessa centrale, sommate
    a = n["S. COLOMBANO"]["attributi"]
    assert a["potenza_concessione_kw"] == 6952 + 1338
    assert a["q_media_m3s"] == round(1.705 + 2.967, 3) and a["qmax_m3s"] == 11.0
    assert {c["codice"] for c in a["concessioni_pup"]} == {"S. COLOMBANO_2", "S. COLOMBANO_3"}
    # BUSSOLENGO: il punto del PUP è a ~19 km, ma è la stessa centrale (stesso nome); posizione della GDI
    b = n["BUSSOLENGO"]
    assert b["attributi"]["potenza_concessione_kw"] == 43400 and b["attributi"]["posizione"] == "esatta"
    assert b["id_fonte"].startswith("gdi-")
    # CASTELPIETRA non ha centrale GDI: resta centrale del PUP; Q_max=0 nel PUP → niente qmax
    c = n["CASTELPIETRA"]
    assert c["id_fonte"] == "pup-castelpietra" and c["attributi"]["potenza_concessione_kw"] == 3765
    assert "qmax_m3s" not in c["attributi"] and "pratica" not in c["attributi"]
    # nessuna potenza installata inventata
    assert all("potenza_mw" not in e["attributi"] for e in _el())
    assert sum(1 for e in _el() if e["tipo"] == "centrale" and "potenza_concessione_kw" in e["attributi"]) == 8


def test_collegamenti_presa_centrale():
    el = _el()
    per_id = {e["id_fonte"]: e for e in el}
    n = _per_nome(el)

    def centrale(nome_presa):
        a = n[nome_presa]["attributi"]
        return per_id[a["collegato_a"][0]["id"]]["nome"], a["collegamento"]

    assert centrale("OPERA DI PRESA SU TORRENTE MASO") == ("CARZANO", "unica centrale")
    assert centrale("OPERA PRESA IMPIANTO CHIEVO DA SCARICO CENTRALE BUSSOLENGO") == ("CHIEVO", "nome")
    assert centrale("OPERA DI PRESA per DMV dalla traversa di Ala") == ("Traversa di Ala (DMV)", "nome")
    assert centrale("OPERA DI PRESA per DMV da bacino Busa") == ("Busa (DMV)", "dmv")
    assert centrale("OPERA DI PRESA TRAVERSA DI ALA") == ("BUSSOLENGO", "condotte")
    assert centrale("OPERA DI PRESA LAGO DI SCHENER") == ("VAL SCHENER", "condotte")
    # gruppo «-1D» di GDI19AD: le condotte portano a più centrali → nessun collegamento
    assert "collegato_a" not in n["OPERA DI PRESA BACINO SPECCHERI"]["attributi"]
    for e in el:
        for leg in e["attributi"].get("collegato_a") or []:
            assert leg["verso"] == ("valle" if e["tipo"] == "presa" else "monte")
            assert per_id[leg["id"]]["tipo"] == "centrale"
            assert per_id[leg["id"]]["attributi"]["pratica"] == e["attributi"]["pratica"]


def test_restituzioni():
    el = _el()
    per_id = {e["id_fonte"]: e for e in el}
    r = {e["nome"]: per_id[e["attributi"]["collegato_a"][0]["id"]]["nome"] for e in el if e["tipo"] == "restituzione"}
    assert r["Restituzione CHIEVO"] == "CHIEVO"
    assert r["Restituzione DMV Val Schener"] == "Pontet (DMV)"
    assert r["Restituzione S. COLOMBANO (DMV)"] == "S. Colombano (DMV)"


def test_condotte_sulle_prese():
    el = _el()
    prese = [e for e in el if e["tipo"] == "presa"]
    con = [e for e in prese if e["attributi"].get("condotta_m")]
    assert len(con) >= 20
    for e in con:
        assert e["attributi"]["condotta_m"] > 0
        for linea in e["attributi"]["condotta"]:
            assert len(linea) >= 2 and all(10.4 < x < 12.0 and 45.3 < y < 46.6 for x, y in linea)


def test_niente_titolari():
    testo = json.dumps(_el(), ensure_ascii=False).upper()
    for t in TITOLARI:
        assert t not in testo, t
    assert "TITOLARE" not in testo
    d = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    assert all("descr" not in f["properties"] and "Titolare" not in (f["properties"].get("note") or "")
               for f in d["pup"]["features"])


def test_coordinate_in_wgs84():
    for e in _el():
        if e["attributi"].get("codice_pup", "").endswith("(BL)"):
            continue
        # provincia di Trento, più le centrali delle GDI trentine fuori provincia (Bussolengo e Chievo, Verona)
        assert 10.44 < e["lon"] < 11.98 and 45.40 < e["lat"] < 46.54, e["chiave"]
    n = _per_nome(_el())
    assert 45.67 < n["CARZANO"]["lat"] < 46.54 and 10.44 < n["CARZANO"]["lon"] < 11.98
