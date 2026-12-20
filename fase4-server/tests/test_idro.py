"""Prove delle «Opportunità idroelettriche» (fase 19, servizio/idro.py e idro_relazione.py, agente F, 18/12/2026).

Il motore vero (`idro.scouting.analizza`, `idro.approfondisci`) lo scrive un altro agente: qui c'è un **motore finto** che
risponde nella forma del § 3 del contratto (`fase19-idroelettrico/CONTRATTO.md`) e registra cosa riceve. Comuni, tabella di
raccordo delle cabine e archivio della rete sono sintetici, scritti qui. Nessuna rete.
"""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import types
import zipfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from shapely.geometry import LineString, box, mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from servizio import config as C, fv_vincoli as F, idro as I, idro_relazione as RZ, protezione as P   # noqa: E402

# area GSE di prova con coordinate «riconoscibili» (17 decimali): non devono mai tornare indietro
GSE = {"type": "Polygon", "coordinates": [[[9.8012345678901234, 44.601234567890123], [9.9012345678901234, 44.601234567890123],
                                           [9.9012345678901234, 44.681234567890123], [9.8012345678901234, 44.681234567890123],
                                           [9.8012345678901234, 44.601234567890123]]]}
BARDI = mapping(box(9.66, 44.55, 9.82, 44.70))           # confine «del comune» di prova (~200 km²)


def alternativa(i: int, tipo="B", potenza=200.0, classe="idonea speditiva", lon=9.75, lat=44.62, h10=False):
    cs = [{"id": "H1", "esito": "ok", "motivo": "salto sufficiente", "fonte": "DTM"},
          {"id": "H4", "esito": "segnala" if classe != "idonea speditiva" else "ok", "motivo": "corpo idrico in stato buono (ERA: repulsione)",
           "fonte": "PdG 2021"}]
    if h10:
        cs.append({"id": "H10", "esito": "non_disponibile", "motivo": "nessuna cabina", "fonte": ""})
    return {"id": f"{tipo}-{i}", "tipo": tipo, "fiume": "Torrente Ceno", "presa": [lon, lat], "restituzione": [lon + 0.01, lat - 0.005],
            "tracciato": {"type": "LineString", "coordinates": [[lon, lat], [lon + 0.01, lat - 0.005]]},
            "salto_m": 20.0 + i, "lunghezza_m": 1500, "area_km2": 45.0, "q_media": 1.0, "q_progetto": 0.8,
            "de": {"metodo": "DMV PTA Emilia-Romagna (k·Qm)", "mensile": [0.1] * 12},
            "potenza_kw": potenza, "potenza_concessione_kw": potenza * 0.9, "energia_mwh": potenza * 4, "ore_equivalenti": 4000,
            "regime": {"derivazione": "piccola", "titolo": "PAS (lett. b)", "fer_x": "accesso diretto" if potenza <= 1000 else "asta"},
            "controlli": cs, "classe": classe, "punteggio": 100 - i}


class AreaNonAmmessa(ValueError):
    pass


class Motore:
    """Motore finto: risposta del § 3 e registro delle chiamate (area ricevuta, parametri, rete)."""
    AreaNonAmmessa = AreaNonAmmessa

    def __init__(self):
        self.chiamate = []

    def analizza(self, area, parametri=None, archivi=None, *, dati_fv=None, rete_elettrica=None):
        self.chiamate.append({"area": area, "parametri": parametri, "archivi": archivi, "rete": rete_elettrica, "dati_fv": dati_fv})
        if parametri.get("tipo_area") == "provincia":
            raise self.AreaNonAmmessa("province mai")
        return {"versione": 1, "area_km2": 0, "regione": "Emilia-Romagna", "parametri": dict(parametri),
                "alternative": [alternativa(1, potenza=200, h10=True), alternativa(2, "A", 60, "da verificare"),
                                alternativa(3, "B", 1500, "non idonea", lon=9.78)],
                "sfruttamento": {"potenza_nota_mw": 12.5, "potenziale_residuo_mw": 1.76, "indice": 0.88, "copertura": 0.74},
                "avvisi": ["DE fuori dall'Emilia-Romagna: 20 % della portata media"],
                "licenze": [{"id": "efas", "testo": "Contains modified Copernicus Emergency Management Service information"}],
                "fonti": [{"testo": "EFAS v5 (prova)"}],
                # un motore sbadato che rimanda l'area: il server deve toglierla
                "geometria": area}


def approfondisci(alternativa, parametri=None, archivi=None, *, dati_fv=None, rete_elettrica=None, dtm_fine=None):
    """Forma vera di idro.approfondisci.approfondisci (contratto § 4)."""
    alt = {**alternativa, "potenza_kw": 210.0, "energia_mwh": 850.0}
    giorni = list(range(10, 361, 10)) + [365]
    mesi = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
    return {"versione": 1, "regione": "Emilia-Romagna", "lettura": (parametri or {}).get("lettura", "prudente"),
            "parametri": dict(parametri or {}), "alternativa": alt,
            "profilo": {"fonte": "rete", "salto_m": alternativa["salto_m"], "punti": [
                {"progressiva_m": x * 100, "lon": 9.75, "lat": 44.62, "quota_m": 500 - x * 1.3 + (x % 3),
                 "quota_monotona_m": 500 - x * 1.3} for x in range(16)]},
            "curva_durata": [{"giorni": g, "q_naturale": 3.0 - k * 0.07, "q_disponibile": 2.9 - k * 0.07,
                              "q_turbinata": min(0.8, max(0, 2.9 - k * 0.07))} for k, g in enumerate(giorni)],
            "mesi": [{"mese": m, "q_naturale": 1.0 + (i % 6) * 0.1, "de": 0.12, "q_disponibile": 0.9, "energia_mwh": 60.0 + i}
                     for i, m in enumerate(mesi)],
            "turbina": {"scelta": {"id": "francis", "nome": "Francis", "campo": "H 10–300 m, Q 0,5–20 m³/s", "nota": ""},
                        "alternative": [{"id": "banki", "nome": "Banki (cross-flow)"}], "salto_m": 21, "portata_m3s": 0.8},
            "iter": [{"passo": "Concessione di derivazione d'acqua pubblica", "norma": "R.D. 1775/1933", "quando": "sempre",
                      "chi": "Regione"},
                     {"passo": "Titolo abilitativo dell'impianto", "norma": "D.Lgs. 190/2024", "quando": "PAS", "chi": "Comune"}],
            "registro_rischi": {"titolo": "Registro dei rischi", "lettura": "prudente", "righe": [
                {"controllo": "H4", "rischio": "ERA: corpo idrico in stato buono", "effetto": "segnala",
                 "effetto_testo": "da verificare", "condizione": "studio di impatto", "chi": "Autorità di distretto"}]},
            "avvisi": [], "fonti": [], "licenze": [], "nota": "Primo controllo indicativo"}


@pytest.fixture()
def ambiente(tmp_path, monkeypatch):
    dati = tmp_path / "dati"
    (dati / "idro").mkdir(parents=True)
    pq.write_table(pa.table({"istat": ["034002", "034027"], "nome": ["Bardi", "Parma"], "belfiore": ["A646", "G337"],
                             "provincia": ["PR", "PR"], "regione": ["Emilia-Romagna", "Emilia-Romagna"],
                             "lat": [44.63, 44.80], "lon": [9.73, 10.33]}), dati / "comuni.parquet")
    monkeypatch.setattr(C, "DATI", dati)
    monkeypatch.setattr(C, "CARTELLA_IDRO", dati / "idro", raising=False)
    rac = tmp_path / "raccordo_cp.csv"
    rac.write_text("cod_ac,gestore,cod_cp_ed,nome_cp_ed,comuni_serviti,osm_id,osm_nome,lat,lon,punteggio_nome,distanza_m,esito,data_raccordo,versione_ac\n"
                   "AC034567,e-distribuzione,DP034,CP BORGO VAL DI TARO,034002,1,Borgotaro,44.49,9.77,1,0,ok,2026-11-17,2025\n",
                   encoding="utf-8")
    monkeypatch.setattr(C, "RETE_RACCORDO", rac)
    monkeypatch.setattr(C, "RETE_DB", tmp_path / "manca.sqlite")
    monkeypatch.setattr(C, "TURNSTILE_SITEKEY", "")
    monkeypatch.setattr(C, "TURNSTILE_SECRET", "")
    F._comuni_file.cache_clear()
    P.limiti.clear()
    I._valutazioni().azzera()
    m = Motore()
    monkeypatch.setattr(I, "IS", types.SimpleNamespace(analizza=m.analizza, AreaNonAmmessa=AreaNonAmmessa))
    monkeypatch.setattr(I, "IA", types.SimpleNamespace(approfondisci=approfondisci))
    app = FastAPI()
    app.include_router(I.router)
    return TestClient(app), m, dati


def corpo(tipo="poligono", **kw):
    a = {"tipo": tipo}
    if tipo == "poligono":
        a["geometria"] = mapping(box(9.70, 44.60, 9.80, 44.66))
    elif tipo == "cabina":
        a.update(cod_ac="AC034567", geometria=GSE)
    elif tipo == "comune":
        a.update(comune="Bardi", geometria=BARDI)
    elif tipo == "fiume":
        a.update(linea=mapping(LineString([(9.70, 44.60), (9.75, 44.62), (9.80, 44.61)])), fascia_m=400, nome="Ceno")
    a.update(kw.pop("area", {}))
    return {"area": a, **kw}


# ---------------------------------------------------------------------------------------------- rotte
def test_senza_motore_503(ambiente, monkeypatch):
    c, _, _ = ambiente
    monkeypatch.setattr(I, "IS", None)
    r = c.post("/api/idro/scouting", json=corpo())
    assert r.status_code == 503 and "non installato" in r.json()["detail"]
    i = c.get("/api/idro/info").json()
    assert i["disponibile"] is False and i["area_max_km2"] == 300


def test_info(ambiente):
    c, _, _ = ambiente
    i = c.get("/api/idro/info").json()
    assert i["disponibile"] and i["approfondimento"]
    p = i["parametri"]
    # H_min_m dal motore (decisione del 18/12/2026: 5 m; regole.toml lo porta il motore), P_min_kw 50 kW
    salti = (I.regole().get("salti") or {})
    assert p["H_min_m"] == salti.get("H_min_m", 5) and p["P_min_kw"] == 50 and p["rendimento"] == 0.8 and p["giorni_progetto"] == 120
    assert p["minimo_tecnico"] == 0.15 and p["L_max_m"] == 2000 and p["lettura"] == "prudente"
    assert i["valutazioni_ora"] == 10
    oltre = next(x for x in i["fer_x"]["classi"] if x["id"] == "oltre_1mw")
    assert oltre["ricavo_eur_mwh"] == 90                       # DM 18/06/2026, Allegato 1
    assert next(x for x in i["fer_x"]["classi"] if x["id"] == "fino_1mw")["ricavo_eur_mwh"] == ""
    assert {s["id"] for s in i["strati"]} == {"rete", "impianti", "impianti_osm", "canali_osm", "sottesi"}


def test_scouting_poligono(ambiente):
    c, m, _ = ambiente
    r = c.post("/api/idro/scouting", json=corpo(parametri={"H_min_m": 8, "lettura": "norma"}))
    assert r.status_code == 200, r.text
    d = r.json()
    assert r.headers["X-EuGEnio-Valutazioni"] == "9/10" and r.headers["Cache-Control"] == "no-store"
    assert len(d["alternative"]) == 3 and d["area"]["tipo"] == "poligono" and 30 < d["area"]["km2"] < 70
    # parametri: quelli scelti più i predefiniti
    par = m.chiamate[0]["parametri"]
    assert par["H_min_m"] == 8 and par["P_min_kw"] == 50 and par["lettura"] == "norma" and par["tipo_area"] == "poligono"
    assert "costo_eur_kw" not in par                              # economia solo se l'utente la chiede
    assert d["parametri"]["lettura"] == "norma"
    # H10: la funzione della rete arriva al motore; il server completa H10 dove manca o non è disponibile
    assert callable(m.chiamate[0]["rete"])
    rv = m.chiamate[0]["rete"](9.75, 44.62)                     # forma di fv_vincoli.rete_vicina (contratto § 3)
    assert rv["disponibile"] and rv["fonti"]
    cab = rv["piu_vicina"]
    assert cab["nome"] == "CP BORGO VAL DI TARO" and cab["area_gse"] == "AC034567" and 14000 < cab["distanza_m"] < 16000
    for a in d["alternative"]:
        h = [x for x in a["controlli"] if x["id"] == "H10"]
        assert len(h) == 1 and h[0]["esito"] == "segnala" and "BORGO VAL DI TARO" in h[0]["motivo"]
        assert a["rete"]["area_gse"] == "AC034567"
    assert "geometria" not in d                                   # l'area non torna indietro
    assert "economia" not in d["alternative"][0] and d["economia_attiva"] is False
    assert any("Copernicus" in x.get("testo", "") for x in d["licenze"])
    assert not any(x.get("id") == "gse" for x in d["licenze"])  # solo con la cabina


def test_cabina_poligono_gse_mai_rimandato_ne_salvato(ambiente, tmp_path):
    c, m, dati = ambiente
    prima = {p for p in tmp_path.rglob("*")}
    r = c.post("/api/idro/scouting", json=corpo("cabina"))
    assert r.status_code == 200, r.text
    testo = r.text
    # il motore ha ricevuto il poligono per il calcolo …
    assert m.chiamate[0]["area"]["coordinates"][0][0][0] == pytest.approx(9.8012345678901234)
    assert m.chiamate[0]["parametri"]["cod_ac"] == "AC034567" and m.chiamate[0]["parametri"]["tipo_area"] == "cabina"
    # … ma la risposta ha solo il codice, con l'attribuzione del GSE
    assert "9.8012345678" not in testo and "44.60123456" not in testo
    d = r.json()
    assert d["area"] == {"tipo": "cabina", "cod_ac": "AC034567", "nome": "area convenzionale AC034567",
                         "attribuzione": "© GSE S.p.A. – CC BY-NC-SA 3.0 IT", "nota": I.NOTA_GSE, "km2": d["area"]["km2"]}
    assert "CC BY-NC-SA 3.0 IT" in d["nota_area_gse"] and any(x.get("id") == "gse" for x in d["licenze"])
    # niente su disco: nessun file nuovo nella cartella delle prove (archivi, copie)
    dopo = {p for p in tmp_path.rglob("*")}
    assert not [p for p in dopo - prima if "__pycache__" not in str(p)]
    # relazione Word: solo il codice
    r = c.post("/api/idro/relazione?formato=docx", json=corpo("cabina"))
    assert r.status_code == 200
    xml = zipfile.ZipFile(io.BytesIO(r.content)).read("word/document.xml").decode()
    assert "AC034567" in xml and "CC BY-NC-SA 3.0 IT" in xml and "9.80123" not in xml and "9,80123" not in xml


def test_cabina_senza_poligono_o_codice(ambiente):
    c, _, _ = ambiente
    r = c.post("/api/idro/scouting", json={"area": {"tipo": "cabina", "cod_ac": "AC034567"}})
    assert r.status_code == 422 and "poligono" in r.json()["detail"]
    r = c.post("/api/idro/scouting", json={"area": {"tipo": "cabina", "cod_ac": "AC 1;drop", "geometria": GSE}})
    assert r.status_code == 422


def test_comune_e_fiume(ambiente):
    c, m, _ = ambiente
    r = c.post("/api/idro/scouting", json=corpo("comune"))
    assert r.status_code == 200, r.text
    assert r.json()["area"]["istat"] == "034002" and r.json()["area"]["nome"] == "Bardi"
    # confine di un altro comune: rifiutato
    r = c.post("/api/idro/scouting", json=corpo("comune", area={"geometria": mapping(box(10.2, 44.7, 10.4, 44.9))}))
    assert r.status_code == 422
    r = c.post("/api/idro/scouting", json=corpo("fiume"))
    assert r.status_code == 200, r.text
    a = r.json()["area"]
    assert a["fascia_m"] == 400 and 8000 < a["lunghezza_m"] < 10000 and 5 < a["km2"] < 9
    assert m.chiamate[-1]["area"]["type"] == "Polygon"


def test_area_troppo_grande_o_fuori(ambiente):
    c, _, _ = ambiente
    r = c.post("/api/idro/scouting", json=corpo(area={"geometria": mapping(box(9.0, 44.0, 10.0, 45.0))}))
    assert r.status_code == 400 and "al massimo 300 km²" in r.json()["detail"]
    r = c.post("/api/idro/scouting", json=corpo(area={"geometria": mapping(box(2.0, 44.0, 2.1, 44.1))}))
    assert r.status_code == 422 and "fuori dall'Italia" in r.json()["detail"]


def test_dieci_scouting_all_ora(ambiente):
    c, _, _ = ambiente
    for i in range(10):
        r = c.post("/api/idro/scouting", json=corpo(parametri={"H_min_m": 5 + i}))
        assert r.status_code == 200, (i, r.text)
    assert r.headers["X-EuGEnio-Valutazioni"] == "0/10"
    # la stessa analisi (anche con un'altra lettura o con l'economia), l'approfondimento e la relazione non contano di nuovo
    r = c.post("/api/idro/scouting", json=corpo(parametri={"H_min_m": 5, "lettura": "norma"}, economia={"costo_eur_kw": 4000}))
    assert r.status_code == 200
    a = r.json()["alternative"][0]
    assert c.post("/api/idro/approfondisci", json={"alternativa": a}).status_code == 200
    r = c.post("/api/idro/relazione?formato=pdf", json=corpo(parametri={"H_min_m": 9}, alternativa_id="B-1"))
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    # una nuova no
    r = c.post("/api/idro/scouting", json=corpo(parametri={"H_min_m": 30}))
    assert r.status_code == 429 and "scouting delle opportunità idroelettriche" in r.json()["detail"]


def test_turnstile(ambiente, monkeypatch):
    c, _, _ = ambiente
    monkeypatch.setattr(C, "TURNSTILE_SITEKEY", "chiave-pubblica-di-prova")
    monkeypatch.setattr(C, "TURNSTILE_SECRET", "segreto-di-prova")
    r = c.post("/api/idro/scouting", json=corpo())
    assert r.status_code == 401 and r.headers.get("X-EuGEnio-Verifica") == "1"
    assert c.post("/api/idro/approfondisci", json={"alternativa": alternativa(1)}).status_code == 401
    assert c.post("/api/idro/relazione", json=corpo()).status_code == 401
    assert c.get("/api/idro/info").status_code == 200                       # info e strati senza verifica
    assert "idro" in P.TIPI_PROTETTI
    js = (Path(__file__).resolve().parents[2] / "fase5-sito" / "sito" / "protezione.js").read_text(encoding="utf-8")
    assert "idro\\/(?:scouting|approfondisci|relazione)" in js


def test_economia_fer_x(ambiente):
    c, _, _ = ambiente
    d = c.post("/api/idro/scouting", json=corpo(economia={"costo_eur_kw": 5000})).json()
    piccola, grande = d["alternative"][0], d["alternative"][2]
    # fino a 1 MW: nessuna tariffa verificabile (ARERA non l'ha ancora fissata) → campo vuoto con la nota
    assert piccola["economia"]["ricavo_eur_mwh"] is None and "inserisci il tuo valore" in piccola["economia"]["fonte_ricavo"]
    assert piccola["economia"]["investimento_eur"] == 1_000_000 and piccola["economia"]["anni_ritorno_semplice"] is None
    # oltre 1 MW: prezzo di esercizio FER X dell'idroelettrico (90 €/MWh)
    assert grande["economia"]["ricavo_eur_mwh"] == 90 and "FER X (DM 18/06/2026)" in grande["economia"]["fonte_ricavo"]
    assert grande["economia"]["ricavo_eur_anno"] == 90 * 6000
    # valore dell'utente
    d = c.post("/api/idro/scouting", json=corpo(economia={"costo_eur_kw": 5000, "ricavo_eur_mwh": 120})).json()
    e = d["alternative"][0]["economia"]
    assert e["ricavo_eur_mwh"] == 120 and e["fonte_ricavo"] == "valore inserito dall'utente"
    assert e["anni_ritorno_semplice"] == round(1_000_000 / (120 * 800), 1)
    assert "GME" not in json.dumps(d)


def test_approfondisci(ambiente, monkeypatch):
    c, _, _ = ambiente
    r = c.post("/api/idro/approfondisci", json={"alternativa": alternativa(1), "economia": {"costo_eur_kw": 3000}})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["turbina"]["scelta"]["nome"] == "Francis" and len(d["curva_durata"]) == 37
    assert d["economia"]["investimento_eur"] == 630_000 and d["alternativa"]["economia"]["nota"].startswith("costo")
    monkeypatch.setattr(I, "IA", None)
    r = c.post("/api/idro/approfondisci", json={"alternativa": alternativa(1)})
    assert r.status_code == 503


@pytest.mark.parametrize("formato,magia", [("pdf", b"%PDF"), ("docx", b"PK")])
def test_relazione(ambiente, formato, magia):
    c, _, _ = ambiente
    r = c.post(f"/api/idro/relazione?formato={formato}", json=corpo("comune", alternativa_id="B-1", economia={"costo_eur_kw": 4500}))
    assert r.status_code == 200, r.text
    assert r.content[:len(magia)] == magia and len(r.content) > 5000
    assert "idroelettrico_034002" in r.headers["Content-Disposition"]
    if formato == "docx":
        xml = zipfile.ZipFile(io.BytesIO(r.content)).read("word/document.xml").decode()
        for t in ("Scheda riassuntiva", "Alternativa approfondita B-1", "Registro dei rischi", "Allegato A – Verifiche non fatte",
                  "Autorità di bacino distrettuale", "Soprintendenza", "Ente parco", "Gestore della rete elettrica",
                  "Allegato B – Licenze e fonti", "Contains modified Copernicus Emergency Management Service information",
                  "AMBER", "Francis", "R.D. 1775/1933", "inserisci il tuo valore", "valore inserito dall'utente"):
            assert t in xml, t
    assert c.post("/api/idro/relazione?formato=odt", json=corpo()).status_code == 400
    assert c.post("/api/idro/relazione", json=corpo(alternativa_id="X-99")).status_code == 404


def test_relazione_senza_alternative_e_documento_diretto():
    esito = {"area": {"tipo": "poligono", "nome": "prova", "km2": 3.2}, "parametri": dict(I.PREDEFINITI), "alternative": [],
             "licenze": I.LICENZE}
    assert RZ.file(esito, None, None, "pdf")[:4] == b"%PDF"
    png = RZ.png_profilo([{"progressiva_m": 0, "quota_m": 100}, {"progressiva_m": 500, "quota_m": 80}])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_strati(ambiente):
    c, _, dati = ambiente
    f = dati / "idro" / "rete_emilia-romagna.sqlite"
    con = sqlite3.connect(f)
    con.execute("CREATE TABLE tratti (id INTEGER PRIMARY KEY, wkb BLOB, valle INTEGER, ordine INTEGER, nome TEXT, corpo_idrico TEXT, "
                "bacino TEXT, area_monte_km2 REAL, area_valle_km2 REAL, lunghezza_m REAL, quota_monte_m REAL, quota_valle_m REAL, "
                "fonte_tracciato TEXT)")
    con.execute("CREATE VIRTUAL TABLE tratti_rt USING rtree(id, minx, maxx, miny, maxy)")
    g = LineString([(9.70, 44.60), (9.72, 44.61)])
    con.execute("INSERT INTO tratti VALUES (1, ?, NULL, 2, 'Torrente Ceno', '', '', 40, 45, 2000, 600, 560, 'dtm')", (g.wkb,))
    con.execute("INSERT INTO tratti_rt VALUES (1, 9.70, 9.72, 44.60, 44.61)")
    con.commit()
    con.close()
    d = c.get("/api/idro/strati?id=rete&bbox=9.6,44.5,9.8,44.7").json()
    assert d["strato"] == "rete" and d["licenza"] == "CC BY 4.0" and len(d["features"]) == 1
    assert d["features"][0]["properties"]["nome"] == "Torrente Ceno"
    assert c.get("/api/idro/strati?id=rete&bbox=9,44,10,45").status_code == 400
    assert c.get("/api/idro/strati?id=amber&bbox=9.6,44.5,9.8,44.7").status_code == 404     # AMBER mai servito
    d = c.get("/api/idro/strati?id=impianti_osm&bbox=9.6,44.5,9.8,44.7").json()
    assert d["disponibile"] is False and d["licenza"] == "ODbL 1.0"


def test_strati_impianti_senza_amber(ambiente):
    pytest.importorskip("fv_vincoli")
    from fv_vincoli import archivio as FR
    from shapely.geometry import Point
    c, _, dati = ambiente
    FR.scrivi_archivio(dati / "idro" / "impianti.sqlite", {"id": "impianti", "licenza": "CC BY 4.0"},
                       [(Point(9.71, 44.61), "Centrale di prova", "centrale", {"fonte": "jrc", "potenza_mw": 2.0}),
                        (Point(9.72, 44.62), "Traversa AMBER", "sbarramento", {"fonte": "amber"})])
    d = c.get("/api/idro/strati?id=impianti&bbox=9.6,44.5,9.8,44.7").json()
    nomi = [x["properties"].get("nome") for x in d["features"]]
    assert nomi == ["Centrale di prova"]


def test_strati_sottesi_e_condotte(ambiente, monkeypatch):
    """Il motore dà `impianto` come chiave (testo): prima del 19/12 ogni tratto finiva nell'eccezione e lo strato era
    vuoto. Le condotte (Arpae) escono con `condotta: true`."""
    c, _, dati = ambiente
    (dati / "idro" / "rete_emilia-romagna.sqlite").write_bytes(b"")
    (dati / "idro" / "impianti.sqlite").write_bytes(b"")
    finti = [{"impianto": "arpae_er:imp-6", "nome": "Capoponte", "fonte": "arpae_er", "stato": "sotteso",
              "tracciato": {"type": "LineString", "coordinates": [[9.70, 44.60], [9.71, 44.61]]}, "salto_m": 12.0,
              "lunghezza_m": 900.0},
             {"impianto": "arpae_er:imp-6", "nome": "Capoponte", "fonte": "arpae_er", "stato": "condotta",
              "tracciato": {"type": "MultiLineString", "coordinates": [[[9.70, 44.60], [9.705, 44.605]]]},
              "lunghezza_m": 700.0},
             {"impianto": "amber:1", "nome": "x", "fonte": "amber", "stato": "sotteso",
              "tracciato": {"type": "LineString", "coordinates": [[9.70, 44.60], [9.71, 44.61]]}}]
    from idro import impianti as II
    monkeypatch.setattr(II, "sottesi", lambda *a, **k: finti)
    d = c.get("/api/idro/strati?id=sottesi&bbox=9.6,44.5,9.8,44.7").json()
    pr = [f["properties"] for f in d["features"]]
    assert [(x["impianto"], x["condotta"]) for x in pr] == [("Capoponte", False), ("Capoponte", True)]


def test_rotte_nell_app():
    from servizio.app import app
    percorsi = set(app.openapi()["paths"])
    for p in ("/api/idro/info", "/api/idro/scouting", "/api/idro/approfondisci", "/api/idro/relazione", "/api/idro/strati", "/api/idro/siti"):
        assert p in percorsi, p
    assert P.soglia("idro_valutazioni") == (C.IDRO_ORA, 3600) and C.IDRO_ORA == 10
    df = (Path(__file__).resolve().parents[1] / "api" / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY fase19-idroelettrico/idro /app/idro" in df


def test_area_non_ammessa_dal_motore_400(ambiente, monkeypatch):
    c, m, _ = ambiente
    monkeypatch.setattr(I, "parametri_motore", lambda r, par, desc: {**par, "tipo_area": "provincia"})
    r = c.post("/api/idro/scouting", json=corpo())
    assert r.status_code == 400 and "province mai" in r.json()["detail"]


def test_motore_vero_senza_archivi(ambiente, monkeypatch):
    """Il motore vero della fase 19 (idro.scouting e idro.approfondisci) con la cartella degli archivi vuota: la rotta
    risponde con gli avvisi «non ancora preparato» e nessuna alternativa; l'area GSE non torna indietro."""
    S = pytest.importorskip("idro.scouting")
    A = pytest.importorskip("idro.approfondisci")
    c, _, _ = ambiente
    monkeypatch.setattr(I, "IS", S)
    monkeypatch.setattr(I, "IA", A)
    monkeypatch.setattr(I, "dati_fv", lambda: None)
    r = c.post("/api/idro/scouting", json=corpo("cabina"))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["area"]["cod_ac"] == "AC034567" and "9.8012345678" not in r.text
    assert d["alternative"] == [] and any("non ancora" in x for x in d["avvisi"])
    r = c.post("/api/idro/relazione?formato=pdf", json=corpo("cabina"))
    assert r.status_code == 200 and r.content[:4] == b"%PDF"


def test_siti_idroelettrici(ambiente):
    """(20/12/2026) GET /api/idro/siti: solo le centrali in Italia, OSM senza doppioni, mai AMBER, potenza installata o di
    concessione, tipologia dai codici JRC o dal testo della fonte, intervallo delle potenze per lo slider."""
    pytest.importorskip("fv_vincoli")
    from fv_vincoli import archivio as FR
    from shapely.geometry import Point
    c, _, dati = ambiente
    I._siti.cache_clear()
    assert c.get("/api/idro/siti").json()["disponibile"] is False          # archivi mancanti: elenco vuoto, non un errore
    I._siti.cache_clear()
    FR.scrivi_archivio(dati / "idro" / "impianti.sqlite", {"id": "impianti", "licenza": "CC BY 4.0", "edizione": "2026-12-20"}, [
        (Point(9.71, 44.61), "Suviana", "centrale", {"fonte": "jrc", "potenza_mw": 44.0, "tipo_impianto": "HDAM",
                                                     "regione": "Emilia-Romagna", "fonti": ["jrc:1", "gem:2"], "salto_m": 120}),
        (Point(9.72, 44.62), "Capoponte", "centrale", {"fonte": "arpae_er", "potenza_concessione_kw": 180.5, "comune": "Bardi",
                                                       "tipologia_arpae": "Ad acqua fluente", "regione": "Emilia-Romagna"}),
        (Point(9.73, 44.63), "Presa del Ceno", "presa", {"fonte": "arpae_er"}),
        (Point(9.74, 44.64), "Traversa AMBER", "centrale", {"fonte": "amber", "potenza_mw": 1}),
        (Point(8.90, 46.30), "Verzasca", "centrale", {"fonte": "jrc", "potenza_mw": 105, "paese": "CH"}),
        (Point(9.75, 44.65), "Senza potenza", "centrale", {"fonte": "cat_piemonte", "regione": "Piemonte"}),
        (Point(9.76, 44.66), "Bargi", "centrale", {"fonte": "jrc", "potenza_mw": 330, "tipo_impianto": "HPHS",
                                                   "regione": "Emilia-Romagna"})])
    FR.scrivi_archivio(dati / "idro" / "impianti_osm.sqlite", {"id": "impianti_osm", "licenza": "ODbL 1.0"}, [
        (Point(9.71, 44.61), "Suviana", "centrale", {"fonte": "osm", "doppione_di": "jrc:1"}),
        (Point(9.80, 44.70), "Mulino", "mulino", {"fonte": "osm"}),
        (Point(9.81, 44.71), "Centralina", "centrale", {"fonte": "osm", "potenza_mw": 0.05, "regione": "Emilia-Romagna"})])
    r = c.get("/api/idro/siti")
    assert r.status_code == 200 and "max-age" in r.headers["cache-control"]
    d = r.json()
    righe = [dict(zip(d["colonne"], x)) for x in d["righe"]]
    per = {x["nome"]: x for x in righe}
    assert set(per) == {"Suviana", "Capoponte", "Senza potenza", "Bargi", "Centralina"}
    assert per["Suviana"]["potenza_kw"] == 44000 and per["Suviana"]["tipologia"] == "bacino" and per["Suviana"]["n_fonti"] == 2
    assert per["Capoponte"]["potenza_kw"] == 180.5 and per["Capoponte"]["potenza_da"] == "concessione"
    assert per["Capoponte"]["tipologia"] == "fluente" and per["Capoponte"]["comune"] == "Bardi"
    assert per["Bargi"]["tipologia"] == "pompaggio" and per["Senza potenza"]["tipologia"] == "nd"
    assert per["Senza potenza"]["potenza_kw"] is None
    assert per["Centralina"]["licenza"] == "ODbL 1.0" and per["Centralina"]["id"].startswith("o")
    assert d["potenza_kw"] == {"min": 50.0, "max": 330000.0} and d["n"] == 5
    assert set(d["tipologie"]) == {"fluente", "bacino", "pompaggio", "nd"}
    assert "amber" not in json.dumps(d).lower().replace("amber barrier", "")
