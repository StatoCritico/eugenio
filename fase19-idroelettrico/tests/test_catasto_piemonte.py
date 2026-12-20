"""Catasto della Regione Piemonte (SIRI «Derivazioni idriche», uso energetico): campione vero dei WFS (20/12/2026).

Il campione contiene le risposte GeoJSON complete (EPSG:32632, proprietà annidate dell'app-schema) per sette
derivazioni energetiche scelte apposta, con le loro prese (`decsiraogc_operecaptazione:Presa`) e restituzioni:
7 (Ticino, grande, presa senza restituzione → baricentro, impianto a Vigevano), 18 (Ticino, uso energetico e agricolo,
due restituzioni), 288 (Bognanco, due prese), 468 (Dora Baltea, la presa non è nello strato pubblico), 964 (da
sorgente: nessuna presa), 2861 (tipo «Non definito», corpo idrico «S.N.»), 323983 (due usi energetici senza potenza).
Titolari, codici fiscali, `denominazioneUso`, `nomeStabColl`, `denomCaptColl`, `denominazionePresa` e
`localitaRestituzione` sono svuotati.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from idro.catasti import piemonte as P

CAMPIONE = Path(__file__).parent / "dati" / "catasto_piemonte_campione.json"


@pytest.fixture(scope="module")
def el():
    return P.leggi(CAMPIONE)


def _d(el):
    return {e["id_fonte"]: e for e in el}


def test_conteggi_per_tipo(el):
    assert Counter(e["tipo"] for e in el) == {"centrale": 7, "presa": 6, "restituzione": 1}
    assert all(e["fonte"] == "cat_piemonte" and e["attributi"]["licenza"] == "CC BY 4.0" for e in el)
    c = [e for e in el if e["tipo"] == "centrale"]
    assert Counter(e["attributi"]["posizione"] for e in c) == {"restituzione": 6, "baricentro": 1}
    assert Counter(e["attributi"].get("tipo_derivazione") for e in c) == {"grande": 3, "piccola": 3, None: 1}


def test_centrali_numeri(el):
    d = _d(el)
    t = d["cen-7"]["attributi"]                          # Ticino, Sforzesco: 30 m³/s, 5.506 kW
    assert t["potenza_concessione_kw"] == 5506 and "potenza_mw" not in t
    assert t["q_media_m3s"] == pytest.approx(30.0) and t["qmax_m3s"] == pytest.approx(41.7)
    assert t["posizione"] == "baricentro" and t["pratica"] == "NO00003" and t["provincia"] == "Novara"
    assert t["comune"] == "Vigevano" and t["scadenza"] == "2029-03-30" and t["stato_concessione"] == "autorizzata"
    b = d["cen-288"]["attributi"]                        # Bognanco
    assert b["potenza_concessione_kw"] == pytest.approx(478.87) and b["q_media_m3s"] == pytest.approx(0.278)
    assert b["corpo_idrico"] == "TORRENTE BOGNA" and b["n_prese"] == 2 and b["posizione"] == "restituzione"
    assert d["cen-468"]["attributi"]["potenza_concessione_kw"] == pytest.approx(10580.32)
    assert d["cen-468"]["attributi"]["n_prese"] == 1 and "n_prese_trovate" not in d["cen-468"]["attributi"]
    # due usi energetici senza potenza: niente potenza (non zero)
    assert "potenza_concessione_kw" not in d["cen-323983"]["attributi"]
    # «S.N.» non è un corpo idrico
    assert "corpo_idrico" not in d["cen-2861"]["attributi"] and d["cen-2861"]["attributi"]["comune"] == "Roddi"
    # uso promiscuo: si tiene, con l'elenco degli usi
    assert d["cen-18"]["attributi"]["usi"] == "energetico, agricolo"


def test_prese_esatte_e_collegate(el):
    d = _d(el)
    prese = [e for e in el if e["tipo"] == "presa"]
    assert {e["id_fonte"] for e in prese} == {"pre-2", "pre-5", "pre-281", "pre-282", "pre-2538", "pre-4865"}
    assert all(e["attributi"]["posizione"] == "esatta" for e in prese)
    for e in prese:
        (leg,) = e["attributi"]["collegato_a"]
        assert leg["verso"] == "valle" and d[leg["id"]]["tipo"] == "centrale"
        assert d[leg["id"]]["attributi"]["pratica"] == e["attributi"]["pratica"]
    assert [x["id"] for x in d["pre-281"]["attributi"]["collegato_a"] + d["pre-282"]["attributi"]["collegato_a"]] == ["cen-288"] * 2
    p = d["pre-2"]
    assert p["attributi"]["comune"] == "Trecate" and p["attributi"]["stato"] == "in uso"
    assert p["lon"] != d["cen-7"]["lon"]                 # la presa vera, non il baricentro
    # senza presa nello strato (468) o da sorgente (964): nessuna presa inventata
    assert not any(e["attributi"].get("pratica") in ("TO00029", "TO01009") for e in prese)
    # la seconda restituzione della 18 è un elemento a sé, collegato verso monte
    r = d["res-4"]["attributi"]
    assert r["collegato_a"] == [{"verso": "monte", "id": "cen-18"}] and r["comune"] == "Oleggio"
    assert d["cen-18"]["attributi"]["comune"] == "Cameri"


def test_niente_titolari(el):
    testo = json.dumps(el, ensure_ascii=False)
    for vietato in P.VIETATI + ("titolare", "codiceFiscale", "S.R.L", "S.P.A", "ENEL"):
        assert vietato not in testo
    # anche nel campione i nomi sono svuotati
    grezzo = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    for f in grezzo["derivazioni"]["features"]:
        tit = f["properties"].get("titolareDerivazione") or {}
        assert tit.get("denomTitDeriv") in ("", None) and tit.get("cfTitDeriv") in ("", None)


def test_coordinate_wgs84_in_piemonte(el):
    lo0, la0, lo1, la1 = P.BBOX
    assert all(lo0 < e["lon"] < lo1 and la0 < e["lat"] < la1 for e in el)
    t = _d(el)["pre-2"]
    assert t["lon"] == pytest.approx(8.804, abs=1e-3) and t["lat"] == pytest.approx(45.4485, abs=1e-3)


def test_scarica_pagine_ripresa_e_campi(tmp_path, monkeypatch):
    """Pagine di derivazioni, poi prese e restituzioni per identificativo; una pagina che cade si riprova e un secondo
    scarico riprende dalle parti già salvate; nel file salvato restano solo i campi utili."""
    grezzo = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    monkeypatch.setattr(P, "PAGINA", 3)
    monkeypatch.setattr(P, "BLOCCO_ID", 4)
    monkeypatch.setattr(P.time, "sleep", lambda s: None)
    chiesti, cadute = [], {"n": 1}

    def finto(url, timeout=180):
        from urllib.parse import parse_qs, urlsplit
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        chiesti.append(q)
        if cadute["n"]:
            cadute["n"] -= 1
            raise OSError("connessione chiusa")
        tipo = q["typeNames"]
        if tipo == P.TIPO_DER:
            assert q["CQL_FILTER"] == P.FILTRO and q["outputFormat"] == "application/json"
            fc = grezzo["derivazioni"]
            i = int(q["startIndex"])
            return json.dumps({**fc, "numberMatched": len(fc["features"]),
                               "features": fc["features"][i:i + int(q["count"])]}).encode()
        campo, chiave = ("idPresa", "prese") if tipo == P.TIPO_PRE else ("idRestituzione", "restituzioni")
        ids = {int(x) for x in q["CQL_FILTER"].split("(")[1].rstrip(")").split(",")}
        fc = grezzo[chiave]
        return json.dumps({**fc, "features": [f for f in fc["features"] if f["properties"][campo] in ids]}).encode()

    monkeypatch.setattr(P.I, "_apri", finto)
    dest = tmp_path / "piemonte.json"
    f = P.scarica(dest)
    assert not dest.with_name(dest.name + ".parti").exists()
    d = json.loads(f.read_text(encoding="utf-8"))
    assert [len(d[k]["features"]) for k in ("derivazioni", "prese", "restituzioni")] == [7, 6, 7]
    testo = f.read_text(encoding="utf-8")
    assert not any(v in testo for v in P.VIETATI)
    assert set(d["derivazioni"]["features"][0]["properties"]) == set(P.CAMPI_DER) | {
        "usiDerivazione", "derivazioniCaptazioni", "oggettoAssociatoDerivazione"}
    assert Counter(e["tipo"] for e in P.leggi(f)) == Counter(e["tipo"] for e in P.leggi(CAMPIONE))
    # 3 pagine di derivazioni (3+3+1) + 1 caduta; prese 7 id → 2 blocchi; restituzioni 7 id → 2 blocchi
    assert len(chiesti) == 3 + 1 + 2 + 2

    # ripresa: le parti già scaricate non si richiedono
    parti = dest.with_name(dest.name + ".parti")
    parti.mkdir()
    (parti / "derivazioni_0.json").write_text(json.dumps({**grezzo["derivazioni"], "numberMatched": 7,
                                                         "features": grezzo["derivazioni"]["features"][:3]}))
    chiesti.clear()
    P.scarica(tmp_path / "piemonte.json")
    assert not any(q["typeNames"] == P.TIPO_DER and q["startIndex"] == "0" for q in chiesti)
