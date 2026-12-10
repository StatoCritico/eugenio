"""«Stato della rete elettrica» e «Cabine primarie» (17/11/2026, servizio/rete.py): regola della criticità, raccolta
delle interruzioni, saturazione notturna, tabella di raccordo e rotte /api/rete/….

  cd fase4-server && python -m pytest tests/test_rete.py -q
Niente rete: e-distribuzione (ArcGIS, gettone, comuniServiti) è sostituita da un httpx.MockTransport."""
from __future__ import annotations

import datetime as dt
import json
import logging
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from servizio import config as C, protezione as P, rete as R  # noqa: E402

ROMA = R.ROMA
T0 = dt.datetime(2026, 11, 17, 18, 2, tzinfo=ROMA)


# ---------------------------------------------------------------------------------------------- regola del contratto
@pytest.mark.parametrize("conteggi, atteso", [
    ({}, {"livello": None, "quota": None, "pieno": None, "strisce": None}),
    ({"VERDE": 0, "ROSSO": 0}, {"livello": None, "quota": None, "pieno": None, "strisce": None}),
    ({"VERDE": 3}, {"livello": "VERDE", "quota": 1.0, "pieno": None, "strisce": None}),
    ({"VERDE": 1, "GIALLO": 2}, {"livello": "GIALLO", "quota": 0.667, "pieno": "GIALLO", "strisce": None}),
    ({"VERDE": 3, "GIALLO": 1}, {"livello": "GIALLO", "quota": 0.25, "pieno": None, "strisce": ["VERDE", "GIALLO"]}),
    ({"GIALLO": 2, "ARANCIONE": 1}, {"livello": "ARANCIONE", "quota": 0.333, "pieno": None,
                                     "strisce": ["GIALLO", "ARANCIONE"]}),
    ({"VERDE": 2, "ROSSO": 3}, {"livello": "ROSSO", "quota": 0.6, "pieno": "ROSSO", "strisce": None}),
    ({"ARANCIONE": 3, "ROSSO": 2}, {"livello": "ROSSO", "quota": 0.4, "pieno": None, "strisce": ["ARANCIONE", "ROSSO"]}),
    ({"GIALLO": 1, "ROSSO": 1}, {"livello": "ROSSO", "quota": 0.5, "pieno": None, "strisce": ["ARANCIONE", "ROSSO"]}),
    ({"rosso": 1, "Verde": 0, "BLU": 7}, {"livello": "ROSSO", "quota": 1.0, "pieno": "ROSSO", "strisce": None}),
])
def test_classe_comune(conteggi, atteso):
    assert R.classe_comune(conteggi) == atteso


def test_livello_cabina_e_date():
    assert R.livello_cabina({"VERDE": 2, "GIALLO": 0}) == "VERDE"
    assert R.livello_cabina({"VERDE": 2, "ARANCIONE": 1, "GIALLO": 5}) == "ARANCIONE"
    assert R.livello_cabina({}) is None and R.livello_cabina(None) is None
    assert R.data_it("17/11/2026 14:00") == "2026-11-17T14:00:00+01:00"
    assert R.data_it("17/07/2026 14:00") == "2026-07-17T14:00:00+02:00"     # ora legale
    assert R.data_it("In corso di definizione") is None and R.data_it(None) is None
    assert R.NOTA_DURATA.startswith("Durata stimata")
    assert C.RETE_PAUSA_S >= 4


# ---------------------------------------------------------------------------------------------- interruzioni
def riga(id_, cs, comune, n, inizio="17/11/2026 14:00", prev="17/11/2026 20:00", causa="Guasto", codice="GM",
         lat=44.1, lon=12.2):
    return {"id_interruzione": id_, "cod_cs": cs, "comune": comune, "num_cli_disalim": n, "data_interruzione": inizio,
            "data_prev_ripristino": prev, "causa_disalimentazione": causa, "causa_interruzione": codice,
            "latitudine": lat, "longitudine": lon, "provincia": "Rimini", "regione": "Nord-est",
            "descrizione_territoriale": f"zona {id_}", "dataultimoaggiornamento": "17/11/2026 18:01", "cft": "D000X",
            "note": ""}


def trasporto_interruzioni(fonte: dict):
    """Strato ArcGIS finto a pagine di 2 righe; fonte["righe"] si cambia tra una lettura e l'altra."""
    def h(req: httpx.Request) -> httpx.Response:
        if fonte.get("guasto"):
            return httpx.Response(500)
        q = {k: v[0] for k, v in parse_qs(urlsplit(str(req.url)).query).items()}
        assert "ITA_power_cut_map_layer_View" in str(req.url) and q["returnGeometry"] == "false"
        off = int(q["resultOffset"])
        pag = fonte["righe"][off:off + 2]
        fonte["pagine"] = fonte.get("pagine", 0) + 1
        return httpx.Response(200, json={"features": [{"attributes": r} for r in pag],
                                         "exceededTransferLimit": off + 2 < len(fonte["righe"])})
    return h


@pytest.fixture
def db_vuoto(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "RETE_DB", tmp_path / "rete" / "rete.sqlite")
    monkeypatch.setattr(C, "RETE_RACCORDO", tmp_path / "rete" / "raccordo_cp.csv")
    monkeypatch.setattr(C, "DATI", tmp_path / "dati")
    R._cache.clear()
    return C.RETE_DB


def test_raccolta_interruzioni(db_vuoto):
    fonte = {"righe": [riga(1, "CS1", 99014, 10), riga(1, "CS2", 99014, 5, lat=44.2), riga(1, "CS3", 99013, 30),
                       riga(2, "CS9", 37006, 4, causa="Lavoro Programmato", codice="LV", prev="In corso di definizione"),
                       riga(3, "CS7", 37006, 1)]}
    cl = httpx.Client(transport=httpx.MockTransport(trasporto_interruzioni(fonte)))
    e = R.raccogli_interruzioni(cl, T0)
    assert e == {**e, "esito": "ok", "righe": 5, "interruzioni": 3, "nuove": 3, "chiuse": 0}
    assert fonte["pagine"] == 3                          # paginazione: 2 + 2 + 1
    db = R.connetti(db_vuoto, scrittura=False)
    i1 = db.execute("SELECT * FROM interruzioni WHERE id_interruzione=1").fetchone()
    assert i1["num_cli_disalim"] == 45 and i1["n_cs"] == 3 and i1["comuni"] == "099013;099014"
    assert i1["comune"] == "099013" and i1["data_interruzione"] == "2026-11-17T14:00:00+01:00"
    assert i1["data_prev_ripristino"] == "2026-11-17T20:00:00+01:00" and i1["chiusa_il"] is None
    i2 = db.execute("SELECT * FROM interruzioni WHERE id_interruzione=2").fetchone()
    assert i2["data_prev_ripristino"] is None and i2["prev_ripristino_testo"] == "In corso di definizione"
    assert db.execute("PRAGMA user_version").fetchone()[0] == R.SCHEMA_VERSIONE
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    db.close()

    # seconda lettura: la 3 sparisce (chiusa), la 1 ha meno clienti (resta il massimo), la 4 è nuova
    fonte["righe"] = [riga(1, "CS1", 99014, 2), riga(2, "CS9", 37006, 6, causa="Lavoro Programmato", codice="LV"),
                      riga(4, "CS5", 99014, 8, inizio="17/11/2026 18:10")]
    t1 = T0 + dt.timedelta(minutes=15)
    e = R.raccogli_interruzioni(cl, t1)
    assert (e["nuove"], e["chiuse"]) == (1, 1)
    db = R.connetti(db_vuoto, scrittura=False)
    r = {x["id_interruzione"]: x for x in db.execute("SELECT * FROM interruzioni")}
    assert r[3]["chiusa_il"] == R.iso(t1) and r[3]["ultima_lettura"] == R.iso(T0)
    assert r[1]["num_cli_disalim"] == 45 and r[1]["ultima_lettura"] == R.iso(t1)
    assert db.execute("SELECT num_cli_disalim FROM interruzioni_cs WHERE id_interruzione=1 AND cod_cs='CS1'"
                      ).fetchone()[0] == 10
    assert r[2]["num_cli_disalim"] == 6 and r[2]["data_prev_ripristino"] == "2026-11-17T20:00:00+01:00"
    db.close()

    # la 3 ricompare (la fonte aveva saltato una lettura): si riapre
    fonte["righe"].append(riga(3, "CS7", 37006, 1))
    R.raccogli_interruzioni(cl, t1 + dt.timedelta(minutes=15))
    db = R.connetti(db_vuoto, scrittura=False)
    assert db.execute("SELECT chiusa_il FROM interruzioni WHERE id_interruzione=3").fetchone()[0] is None
    db.close()


def test_interruzioni_lettura_vuota_sospetta_e_errore(db_vuoto):
    fonte = {"righe": [riga(k, f"CS{k}", 99014, 1) for k in range(1, 13)]}
    cl = httpx.Client(transport=httpx.MockTransport(trasporto_interruzioni(fonte)))
    R.raccogli_interruzioni(cl, T0)
    fonte["righe"] = []
    e = R.raccogli_interruzioni(cl, T0 + dt.timedelta(minutes=15))
    assert e["esito"] == "sospetta" and e["chiuse"] == 0
    fonte["guasto"] = True
    with pytest.raises(httpx.HTTPStatusError):
        R.raccogli_interruzioni(cl, T0 + dt.timedelta(minutes=30))
    db = R.connetti(db_vuoto, scrittura=False)
    esiti = [r[0] for r in db.execute("SELECT esito FROM letture ORDER BY quando")]
    assert esiti == ["ok", "sospetta", "errore"]
    assert db.execute("SELECT COUNT(*) FROM interruzioni WHERE chiusa_il IS NULL").fetchone()[0] == 12
    assert db.execute("SELECT valore FROM meta WHERE chiave='interruzioni_aggiornate'").fetchone()[0] == R.iso(T0)
    db.close()


# ---------------------------------------------------------------------------------------------- saturazione
def trasf(cp, nome, tr, liv, sez="271"):
    return {"CodCabinaPrimaria": cp, "NomeCabinaPrimaria": nome, "CodTrasformatore": tr, "CodiceMontante": "71",
            "IdSezioneATMT": sez, "LivSaturTraformatore": liv}


SERVITI = {
    "099": [{"CodiceIstat": "099014", "Descrizione": "RIMINI", "ElencoTrasformatori": [
                trasf("DV001", "RIMINI NORD", "01", "ROSSO"), trasf("DV001", "RIMINI NORD", "01", "ROSSO", sez="272"),
                trasf("DV001", "RIMINI NORD", "02", "GIALLO"), trasf("DV002", "RIMINI SUD", "01", "VERDE"),
                trasf("DV002", "RIMINI SUD", "02", "VERDE")]},
            {"CodiceIstat": "099013", "Descrizione": "RICCIONE", "ElencoTrasformatori": [
                trasf("DV002", "RIMINI SUD", "01", "VERDE")]}],
    "037": [{"CodiceIstat": "037006", "Descrizione": "BOLOGNA", "ElencoTrasformatori": [
                trasf("DE003", "BOLOGNA EST", "01", "ARANCIONE"), trasf("DE003", "BOLOGNA EST", "02", "ARANCIONE")]}],
}
# (10/12/2026) campione VERO di livelloCP.NTH (Rimini, periodo 06/2026, salvato senza gettone) e righe SINTETICHE per
# l'abbinamento con le cabine finte DV001/DV002 delle prove: DV001/«1» montante 272 al 5 % e 271 senza (abbinati per
# montante a IdSezioneATMT), DV001/«02» montante 999 all'1 % (montante non ritrovato: vale il trasformatore), DV002/«07»
# (trasformatore non ritrovato: vale la cabina)
CAMPIONE_INV = Path(__file__).resolve().parent / "campioni" / "rete" / "livelloCP_NTH_099_periodo_06-2026.json"
INV_SINTETICHE = [
    {"Codice": "DV001", "Descrizione": "RIMINI NORD", "IdTrasf": "1", "Montante": "272", "InvFlusso1": "S", "InvFlusso5": "S"},
    {"Codice": "DV001", "Descrizione": "RIMINI NORD", "IdTrasf": "1", "Montante": "271", "InvFlusso1": "N", "InvFlusso5": "N"},
    {"Codice": "DV001", "Descrizione": "RIMINI NORD", "IdTrasf": "02", "Montante": "999", "InvFlusso1": "S", "InvFlusso5": "N"},
    {"Codice": "DV002", "Descrizione": "RIMINI SUD", "IdTrasf": "07", "Montante": "271", "InvFlusso1": "N", "InvFlusso5": "N"},
]
PROVINCE = [{"cod_pro": 1, "f1": 1, "f2": "Piemonte", "f4": "Torino"},
            {"cod_pro": 37, "f1": 8, "f2": "Emilia-Romagna", "f4": "Bologna"},
            {"cod_pro": 99, "f1": 8, "f2": "Emilia-Romagna", "f4": "Rimini"}]
COMUNI_ED = [{"pro_com_t": "099014", "pro_com": 99014, "comune": "Rimini", "cod_prov": 99, "cod_reg": 8, "servitoed": 1},
             {"pro_com_t": "037006", "pro_com": 37006, "comune": "Bologna", "cod_prov": 37, "cod_reg": 8, "servitoed": 1},
             {"pro_com_t": "099013", "pro_com": 99013, "comune": "Riccione", "cod_prov": 99, "cod_reg": 8, "servitoed": 0},
             {"pro_com_t": "021008", "pro_com": 21008, "comune": "Bolzano", "cod_prov": 21, "cod_reg": 4, "servitoed": 0},
             {"pro_com_t": "037099", "pro_com": 37099, "comune": "Vecchio Fuso", "cod_prov": 37, "cod_reg": 8,
              "servitoed": 0},
             {"pro_com_t": " ", "pro_com": 0, "comune": " ", "cod_prov": 0, "cod_reg": 0, "servitoed": 1}]


def trasporto_saturazione(stato: dict):
    stato.setdefault("chiamate", [])
    stato.setdefault("gettoni", 0)

    def h(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if req.method == "GET" and "aree-critiche" in u:
            return httpx.Response(200, text="<html></html>")
        if "ProvinceCritiche" in u or "View_ComuniGestiti" in u:
            q = {k: v[0] for k, v in parse_qs(urlsplit(u).query).items()}
            dati = PROVINCE if "ProvinceCritiche" in u else COMUNI_ED
            off = int(q["resultOffset"])
            return httpx.Response(200, json={"features": [{"attributes": r} for r in dati[off:off + 4]],
                                             "exceededTransferLimit": off + 4 < len(dati)})
        if "tokenservice" in u:
            if req.headers.get("origin") != "https://www.e-distribuzione.it" or "aree-critiche" not in req.headers.get(
                    "referer", ""):
                return httpx.Response(500)
            corpo = json.loads(req.content)
            assert corpo["service"] == "areecritiche" and corpo["data"].startswith("DataRichiesta:")
            stato["messaggio"] = corpo["data"]
            stato["gettoni"] += 1
            return httpx.Response(200, json={"responseCode": "0",
                                             "responseData": {"token": f"GETTONE-SEGRETO-{stato['gettoni']}"}})
        if "comuniServiti" in u:
            corpo = json.loads(req.content)
            assert corpo["Token"] == f"GETTONE-SEGRETO-{stato['gettoni']}"     # un gettone nuovo per ogni chiamata
            stato["chiamate"].append(corpo["Provincia"])
            if corpo["Provincia"] == "001":
                return httpx.Response(500, text=f"errore interno {corpo['Token']}")
            if corpo["Provincia"] in stato.get("vuote", ()):           # (10/12/2026) «OK» ma senza comuni
                return httpx.Response(200, json={"CodiceEsito": "0", "DescrizioneEsito": "OK",
                                                 "Provincia": corpo["Provincia"], "ElencoComuni": None})
            return httpx.Response(200, json={"CodiceEsito": "0", "DescrizioneEsito": "OK",
                                             "Provincia": corpo["Provincia"],
                                             "ElencoComuni": SERVITI.get(corpo["Provincia"], [])})
        if "livelloCP.NTH" in u:                                        # (10/12/2026) inversione di flusso
            corpo = json.loads(req.content)
            assert corpo["Token"] == f"GETTONE-SEGRETO-{stato['gettoni']}"
            assert stato["messaggio"] == (f"DataRichiesta:{corpo['DataRichiesta']}Periodo:{corpo['Periodo']}"
                                          f"Provincia:{corpo['Provincia']}")
            stato.setdefault("inversioni", []).append((corpo["Provincia"], corpo["Periodo"]))
            if corpo["Provincia"] == "001" or corpo["Provincia"] in stato.get("inv_guasto", ()):
                return httpx.Response(500, text=f"errore interno {corpo['Token']}")
            if corpo["Provincia"] == "037":                             # «OK» senza cabine: errore della provincia
                return httpx.Response(200, json={"CodiceEsito": "0", "DescrizioneEsito": "OK", "CabinePrimarie": None})
            j = json.loads(CAMPIONE_INV.read_text(encoding="utf-8"))
            j["Periodo"] = corpo["Periodo"]
            j["CabinePrimarie"]["CabinaPrimaria"] += INV_SINTETICHE
            return httpx.Response(200, json=j)
        return httpx.Response(404)
    return h


def comuni_parquet(cartella: Path):
    import pandas as pd
    cartella.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"istat": ["099014", "099013", "037006", "037007", "021008", "001272"],
                  "nome": ["Rimini", "Riccione", "Bologna", "Nuovo Fuso", "Bolzano", "Torino"],
                  "regione_cod": ["08", "08", "08", "08", "04", "01"]}).to_parquet(cartella / "comuni.parquet")


@pytest.fixture
def saturato(db_vuoto, monkeypatch, caplog):
    pytest.importorskip("pyarrow")
    comuni_parquet(C.DATI)
    monkeypatch.setattr(R, "MIN_COMUNI_ED", 2)
    pause = []
    monkeypatch.setattr(R.time, "sleep", lambda s: pause.append(s))
    stato = {}
    cl = httpx.Client(headers=R.INTESTAZIONI, transport=httpx.MockTransport(trasporto_saturazione(stato)))
    caplog.set_level(logging.DEBUG)
    esito = R.aggiorna_saturazione(cl, pausa=4, ora=T0)
    return {"esito": esito, "stato": stato, "pause": pause, "cl": cl, "log": caplog}


def test_saturazione_notturna(saturato, db_vuoto):
    e, st = saturato["esito"], saturato["stato"]
    assert e["ok"] == 2 and list(e["falliti"]) == ["001"] and e["comuni_ed"] == 5
    assert st["chiamate"].count("001") == 3            # primo giro + 2 ripassi
    assert min(saturato["pause"]) >= 4 and 15 in saturato["pause"]
    testo_log = saturato["log"].text
    assert "GETTONE-SEGRETO" not in testo_log and "GETTONE-SEGRETO" not in json.dumps(e)
    for f in db_vuoto.parent.glob("rete.sqlite*"):            # anche il giornale WAL
        assert b"GETTONE-SEGRETO" not in f.read_bytes(), f.name
    db = R.connetti(db_vuoto, scrittura=False)
    assert db.execute("SELECT COUNT(*) FROM saturazione WHERE mese='2026-11'").fetchone()[0] == 8
    t = db.execute("SELECT esito, errore, ultimo_ok FROM tentativi_province WHERE provincia='001'").fetchone()
    assert t["esito"] == "errore" and "HTTP 500" in t["errore"] and "GETTONE" not in t["errore"] and t["ultimo_ok"] is None
    # comune 2021 fuso dopo il 2021 e ritrovato per nome? «Vecchio Fuso» non c'è: codice attuale nullo
    ced = {r["istat_2021"]: r["istat"] for r in db.execute("SELECT * FROM comuni_ed")}
    assert ced["021008"] == "021008" and ced["037099"] is None and "000000" not in ced
    db.close()


def test_saturazione_una_fotografia_al_mese(saturato, db_vuoto):
    cl = saturato["cl"]
    SERVITI["037"][0]["ElencoTrasformatori"][0]["LivSaturTraformatore"] = "ROSSO"
    try:
        R.aggiorna_saturazione(cl, pausa=4, ora=T0 + dt.timedelta(days=1), ripassi=0)
        R.aggiorna_saturazione(cl, pausa=4, ora=dt.datetime(2026, 12, 1, 1, 15, tzinfo=ROMA), ripassi=0)
    finally:
        SERVITI["037"][0]["ElencoTrasformatori"][0]["LivSaturTraformatore"] = "ARANCIONE"
    db = R.connetti(db_vuoto, scrittura=False)
    mesi = dict(db.execute("SELECT mese, COUNT(*) FROM saturazione GROUP BY mese").fetchall())
    assert mesi == {"2026-11": 8, "2026-12": 8}
    assert db.execute("SELECT livello FROM saturazione WHERE mese='2026-11' AND comune='037006' AND cod_trasf='01'"
                      ).fetchone()[0] == "ROSSO"           # l'ultima lettura del mese sostituisce la prima
    db.close()


# ---------------------------------------------------------------------------------------------- rotte
RACCORDO = """cod_ac,gestore,cod_cp_ed,nome_cp_ed,comuni_serviti,osm_id,osm_nome,lat,lon,punteggio_nome,distanza_m,esito,data_raccordo,versione_ac
AC001E00001,e-distribuzione,DV001,RIMINI NORD,099014,way/1,Rimini Nord,44.07,12.56,0.95,120,sicuro,2026-11-17,AC_Comuni_2025
AC001E00002,e-distribuzione,DE003,BOLOGNA EST,037006,way/2,CP Bologna Est,44.49,11.38,0.8,300,da_verificare,2026-11-17,AC_Comuni_2025
AC002A00001,Altro Distributore,,,021008,way/3,Bolzano Sud,46.48,11.33,,,solo_gse,2026-11-17,AC_Comuni_2025
"""


@pytest.fixture
def api(saturato, monkeypatch):
    C.RETE_RACCORDO.write_text(RACCORDO, encoding="utf-8")
    fonte = {"righe": [riga(1, "CS1", 99014, 10, lat=44.06, lon=12.57), riga(1, "CS2", 99013, 5),
                       riga(2, "CS9", 37006, 4, causa="Lavoro Programmato", codice="LV", lat=44.5, lon=11.34)]}
    cl = httpx.Client(transport=httpx.MockTransport(trasporto_interruzioni(fonte)))
    R.raccogli_interruzioni(cl, T0)
    fonte["righe"] = fonte["righe"][2:]                  # la 1 si chiude
    R.raccogli_interruzioni(cl, T0 + dt.timedelta(minutes=15))
    fonte["righe"].append(riga(5, "CS4", 99014, 7, inizio="17/11/2026 18:20", lat=44.05, lon=12.6))
    R.raccogli_interruzioni(cl, T0 + dt.timedelta(minutes=30))
    monkeypatch.setattr(R, "adesso", lambda: T0 + dt.timedelta(minutes=40))
    P.limiti.clear()
    app = FastAPI()
    app.include_router(R.router)
    yield TestClient(app)
    P.limiti.clear()


def test_rotta_stato(api):
    r = api.get("/api/rete/stato")
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=60"
    j = r.json()
    assert j["province_mancanti"] == ["001"] and j["attive"] == 2
    assert j["saturazione_aggiornata"] == R.iso(T0) and j["interruzioni_aggiornate"] == R.iso(T0 + dt.timedelta(minutes=30))
    assert j["raccolta_dal"] == R.iso(T0) and j["raccordo"]["righe"] == 3 and j["raccordo"]["con_posizione"] == 3
    assert "ODbL" in j["licenze"]["posizioni_cabine"]["licenza"] and "e-distribuzione" in j["licenze"]
    assert set(j["fonti"]) >= {"interruzioni", "saturazione", "comuni_gestiti"}


def test_rotta_cabine(api):
    r = api.get("/api/rete/cabine")
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=1800"
    g = r.json()
    assert g["type"] == "FeatureCollection" and "ODbL" in g["licenza"] and "OpenStreetMap" in g["attribuzione"]
    f = {x["properties"]["cod_ac"]: x for x in g["features"]}
    assert set(f) == {"AC001E00001", "AC001E00002", "AC002A00001"}
    assert g["senza_posizione"] == 1                     # DV002 senza riga di raccordo
    p = f["AC001E00001"]["properties"]
    assert f["AC001E00001"]["geometry"]["coordinates"] == [12.56, 44.07]
    assert p["livello"] == "ROSSO" and p["trasf"] == {"VERDE": 0, "GIALLO": 1, "ARANCIONE": 0, "ROSSO": 1}
    assert p["cod_cp_ed"] == "DV001" and p["data_saturazione"] == R.iso(T0) and p["gestore"] == "e-distribuzione"
    altro = f["AC002A00001"]["properties"]
    assert altro["livello"] is None and altro["gestore"] == "Altro Distributore"     # grigio
    assert all("rings" not in json.dumps(x["geometry"]) and x["geometry"]["type"] == "Point" for x in g["features"])
    r8 = api.get("/api/rete/cabine?regione=8").json()
    assert {x["properties"]["cod_ac"] for x in r8["features"]} == {"AC001E00001", "AC001E00002"}
    assert api.get("/api/rete/cabine?regione=04").json()["features"][0]["properties"]["cod_ac"] == "AC002A00001"
    assert api.get("/api/rete/cabine?regione=99").status_code == 422


def test_rotta_comuni(api):
    r = api.get("/api/rete/comuni?regione=08")
    assert r.status_code == 200
    c = {x["istat"]: x for x in r.json()}
    assert set(c) == {"099014", "099013", "037006", "037007"}
    rim = c["099014"]
    # trasformatori distinti: DV001/01 ROSSO (due sezioni, contato una volta), DV001/02 GIALLO, DV002/01 e /02 VERDE
    assert rim["trasf"] == {"VERDE": 2, "GIALLO": 1, "ARANCIONE": 0, "ROSSO": 1}
    assert (rim["livello"], rim["quota"], rim["pieno"], rim["strisce"]) == ("ROSSO", 0.25, None, ["ARANCIONE", "ROSSO"])
    assert rim["cabine"] == ["DV001", "DV002"] and rim["concessionario"] and rim["dato_disponibile"]
    assert c["037006"]["pieno"] == "ARANCIONE" and c["099013"]["livello"] == "VERDE"
    assert c["099013"]["pieno"] is None and c["099013"]["strisce"] is None
    # servitoed = 0 ma con trasformatori e-distribuzione: concessionario, colore della criticità, servito in parte
    assert c["099013"]["concessionario"] and c["099013"]["servito_in_parte"] and c["099013"]["dato_disponibile"]
    assert not rim["servito_in_parte"] and not c["037007"]["servito_in_parte"]
    assert c["037007"]["livello"] is None and c["037007"]["concessionario"]
    bz = {x["istat"]: x for x in api.get("/api/rete/comuni?regione=4").json()}
    assert bz["021008"]["concessionario"] is False and bz["021008"]["dato_disponibile"] is False
    assert bz["021008"]["servito_in_parte"] is False
    to = {x["istat"]: x for x in api.get("/api/rete/comuni?regione=01").json()}
    assert to["001272"]["concessionario"] and not to["001272"]["dato_disponibile"]    # Torino: dato non disponibile


def test_rotta_cabine_comune(api):
    j = api.get("/api/rete/cabine/comune/099014").json()
    assert j["concessionario"] and j["criticita"]["livello"] == "ROSSO" and j["nome"] == "Rimini"
    cab = {c["cod_cp_ed"]: c for c in j["cabine"]}
    assert set(cab) == {"DV001", "DV002"}
    assert cab["DV001"]["cod_ac"] == "AC001E00001" and cab["DV001"]["lat"] == 44.07
    assert cab["DV002"]["lat"] is None and cab["DV002"]["livello"] == "VERDE"
    t = {x["cod_trasf"]: x for x in cab["DV001"]["trasformatori_del_comune"]}
    assert t["01"]["livello"] == "ROSSO" and len(t["01"]["montanti"]) == 2
    ric = api.get("/api/rete/cabine/comune/099013").json()
    assert ric["concessionario"] and ric["servito_in_parte"] and ric["criticita"]["livello"] == "VERDE"
    assert not j["servito_in_parte"]
    bz = api.get("/api/rete/cabine/comune/021008").json()
    assert not bz["concessionario"] and [c["cod_ac"] for c in bz["cabine"]] == ["AC002A00001"]
    assert api.get("/api/rete/cabine/comune/99014").status_code == 422


def test_rotta_interruzioni_attive(api):
    r = api.get("/api/rete/interruzioni/attive")
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=120"
    g = r.json()
    p = {x["properties"]["id"]: x["properties"] for x in g["features"]}
    assert set(p) == {2, 5} and g["attribuzione"] == R.FONTE_ED and g["nota_durata"].startswith("Durata stimata")
    assert p[5]["inizio"] == "2026-11-17T18:20:00+01:00" and p[5]["durata_finora_min"] == 22   # 18:42 − 18:20
    assert p[2]["causa"] == "Lavoro Programmato" and p[2]["clienti"] == 4 and p[2]["attiva"]
    assert p[5]["nome_comune"] == "Rimini" and p[2]["nome_comune"] == "Bologna"
    assert {x["properties"]["id"] for x in api.get("/api/rete/interruzioni/attive?regione=08").json()["features"]} \
        == {2, 5}
    assert api.get("/api/rete/interruzioni/attive?regione=01").json()["features"] == []
    bb = api.get("/api/rete/interruzioni/attive?bbox=12.0,43.9,12.8,44.3").json()
    assert [x["properties"]["id"] for x in bb["features"]] == [5]
    assert api.get("/api/rete/interruzioni/attive?bbox=1,2,3").status_code == 422


def test_rotta_interruzioni_comune(api):
    j = api.get("/api/rete/interruzioni/comune/099014").json()
    assert j["dal"] == R.iso(T0) and j["nome"] == "Rimini"
    # 1 (chiusa: ultima lettura 18:02 − inizio 14:00 = 242 min, 10 clienti nel comune) e 5 (attiva, 7 clienti)
    assert j["totale"] == {"n": 2, "guasti": 2, "programmati": 0, "clienti": 17, "durata_media_min": 242,
                           "durata_max_min": 242, "durata_non_nota": 0, "attive": 1}
    assert j["per_mese"] == [{"mese": "2026-11", "n": 2, "guasti": 2, "programmati": 0, "clienti": 17,
                              "durata_media_min": 242, "durata_max_min": 242, "durata_non_nota": 0}]
    assert j["ultime"][1]["durata_incerta"] is False and "durata_almeno_min" not in j["ultime"][1]
    assert j["per_causa"] == {"Guasto": 2} and [a["id"] for a in j["attive"]] == [5]
    assert [u["id"] for u in j["ultime"]] == [5, 1] and j["ultime"][1]["durata_min"] == 242
    assert j["ultime"][1]["chiusa_il"] == R.iso(T0 + dt.timedelta(minutes=15))
    assert api.get("/api/rete/interruzioni/comune/099014?da=2026-12").json()["totale"]["n"] == 0
    assert api.get("/api/rete/interruzioni/comune/099014?da=2026-11&a=2026-11").json()["totale"]["n"] == 2
    assert api.get("/api/rete/interruzioni/comune/099014?da=2026-13").status_code == 422
    vuoto = api.get("/api/rete/interruzioni/comune/001272").json()
    assert vuoto["totale"]["n"] == 0 and vuoto["per_mese"] == [] and vuoto["totale"]["durata_media_min"] is None


def test_rotte_senza_database_e_limite(db_vuoto, monkeypatch):
    P.limiti.clear()
    app = FastAPI()
    app.include_router(R.router)
    t = TestClient(app)
    for u in ("/api/rete/cabine", "/api/rete/comuni?regione=08", "/api/rete/interruzioni/attive",
              "/api/rete/interruzioni/comune/099014", "/api/rete/cabine/comune/099014"):
        assert t.get(u).status_code == 503, u
    assert not db_vuoto.exists()                          # le rotte non creano il database
    j = t.get("/api/rete/stato").json()
    assert j["saturazione_aggiornata"] is None and j["raccordo"]["righe"] == 0
    monkeypatch.setattr(C, "RETE_ORA", 2)
    P.limiti.clear()
    assert [t.get("/api/rete/stato").status_code for _ in range(3)] == [200, 200, 429]
    P.limiti.clear()


# ---------------------------------------------------------------------------------------------- servizio del GSE (20/11/2026)
def _gse(risposta):
    viste = []

    def gestore(req: httpx.Request) -> httpx.Response:
        viste.append(req)
        return risposta(req) if callable(risposta) else risposta
    return httpx.Client(transport=httpx.MockTransport(gestore)), viste


def test_controllo_servizio_gse_risponde():
    cl, viste = _gse(httpx.Response(200, json={"currentVersion": 11.5, "layers": [
        {"id": 0, "name": "AC_2025"}, {"id": 2, "name": "Comuni"}, {"id": 5, "name": "Aree modificate 2025"}]}))
    e = R.controlla_servizio_gse(cl)
    assert e == {"ok": True, "servizio": R.URL_GSE_AREE, "strato_0": "AC_2025", "strati": 3}
    # una sola richiesta, alla descrizione del FeatureServer con f=json: nessuna query delle aree
    assert len(viste) == 1 and str(viste[0].url) == R.URL_GSE_AREE + "?f=json"
    assert R.URL_GSE_AREE.endswith("/AC_Comuni_2025/FeatureServer") and "/query" not in str(viste[0].url)


@pytest.mark.parametrize("risposta, testo", [
    (httpx.Response(503, text="non disponibile"), "HTTP 503"),
    (httpx.Response(200, text="<html>pagina</html>"), "non JSON"),
    (httpx.Response(200, json={"error": {"code": 400, "message": "Invalid URL"}}), "Invalid URL"),
    (httpx.Response(200, json={"layers": [{"id": 1, "name": "Altro"}]}), "strato 0"),
])
def test_controllo_servizio_gse_non_risponde(risposta, testo):
    cl, _ = _gse(risposta)
    with pytest.raises(RuntimeError, match=testo):
        R.controlla_servizio_gse(cl)


def test_controllo_servizio_gse_rete_assente():
    def guasto(req):
        raise httpx.ConnectError("nessuna rete", request=req)
    cl, _ = _gse(guasto)
    with pytest.raises(RuntimeError, match="non raggiungibile"):
        R.controlla_servizio_gse(cl)


def test_indirizzo_gse_uguale_nel_server_e_nel_browser():
    """Un solo indirizzo per lato: URL_GSE_AREE (server) e GSE.SERVIZIO di rete.js (browser) devono coincidere."""
    rete_js = (Path(__file__).resolve().parents[2] / "fase5-sito" / "sito" / "rete.js").read_text(encoding="utf-8")
    import re
    m = re.search(r'const GSE_FS = "([^"]+)"', rete_js)
    assert m and m.group(1) == R.URL_GSE_AREE
    assert rete_js.count("services-eu1.arcgis.com") == 1
    py = Path(R.__file__).read_text(encoding="utf-8")
    assert py.count("services-eu1.arcgis.com") == 1


def test_rotta_interruzioni_periodo(api):
    """(22/11/2026) Interruzioni in corso in un periodo, per l'animazione di «Dati pluviometrici»: la 1 (chiusa alla
    seconda lettura) c'è se il periodo comprende la prima lettura; la 5 è nuova e attiva; periodo troppo lungo → 422."""
    da, a = T0 - dt.timedelta(hours=6), T0 + dt.timedelta(minutes=40)
    r = api.get("/api/rete/interruzioni/periodo", params={"da": da.isoformat(), "a": a.isoformat()})
    assert r.status_code == 200
    j = r.json()
    ids = {f["properties"]["id"] for f in j["features"]}
    assert {1, 2, 5} <= ids
    p1 = next(f["properties"] for f in j["features"] if f["properties"]["id"] == 1)
    assert not p1["attiva"] and p1["fine_stimata"] == R.iso(T0)
    tardi = api.get("/api/rete/interruzioni/periodo",
                    params={"da": (T0 + dt.timedelta(minutes=20)).isoformat(), "a": a.isoformat()}).json()
    assert 1 not in {f["properties"]["id"] for f in tardi["features"]}
    assert api.get("/api/rete/interruzioni/periodo", params={"da": "2026-11-01T00:00:00Z", "a": "2026-11-20T00:00:00Z"}
                   ).status_code == 422
    assert api.get("/api/rete/interruzioni/periodo", params={"da": "ieri", "a": "oggi"}).status_code == 422


def test_durata_non_nota_dopo_un_buco(db_vuoto, monkeypatch):
    """(09/12/2026, decisione di Paolo) Raccolta ferma per giorni (06–09/12): le interruzioni chiuse alla ripartenza hanno
    la fine ignota. Durata «non nota» (con la durata minima) e fuori da medie e massimi; quelle chiuse normalmente no."""
    fonte = {"righe": [riga(1, "CS1", 99014, 10), riga(2, "CS2", 99014, 3, inizio="17/11/2026 17:00")]}
    cl = httpx.Client(transport=httpx.MockTransport(trasporto_interruzioni(fonte)))
    R.raccogli_interruzioni(cl, T0)
    fonte["righe"] = fonte["righe"][1:]                                     # la 1 si chiude dopo 15 minuti: nota
    R.raccogli_interruzioni(cl, T0 + dt.timedelta(minutes=15))
    fonte["righe"] = []                                                     # dopo tre giorni senza letture la 2 non c'è più
    t_dopo = T0 + dt.timedelta(days=3)
    assert R.raccogli_interruzioni(cl, t_dopo)["chiuse"] == 1
    monkeypatch.setattr(R, "adesso", lambda: t_dopo)
    j = R.interruzioni_comune("099014")
    assert j["totale"]["n"] == 2 and j["totale"]["durata_non_nota"] == 1
    # media e massimo solo sulla 1: 18:02 − 14:00 = 242 min (la 2, vista fino alle 18:17, non conta)
    assert j["totale"]["durata_media_min"] == 242 and j["totale"]["durata_max_min"] == 242
    u = {x["id"]: x for x in j["ultime"]}
    assert u[2]["durata_incerta"] and u[2]["durata_min"] is None and u[2]["durata_almeno_min"] == 77   # 18:17 − 17:00
    assert u[2]["nota"] == R.NOTA_BUCO and not u[1]["durata_incerta"] and u[1]["durata_min"] == 242
    assert j["nota_buco"] == R.NOTA_BUCO
    # una sola lettura saltata non basta: resta sotto la soglia di BUCO_MIN minuti
    r = {"chiusa_il": R.iso(T0 + dt.timedelta(minutes=30)), "ultima_lettura": R.iso(T0)}
    assert not R.durata_incerta(r) and R.durata_incerta({**r, "chiusa_il": R.iso(T0 + dt.timedelta(minutes=R.BUCO_MIN + 1))})
    assert not R.durata_incerta({"chiusa_il": None, "ultima_lettura": R.iso(T0)})


# ---------------------------------------------------------------------------------------------- inversione di flusso (10/12/2026)
def test_periodo_e_anno_di_riferimento():
    """Periodo del trimestre come la pagina (aree-critiche.js, setDataTrimestri) e anno = anno precedente al periodo."""
    casi = {1: "09/2025", 3: "09/2025", 4: "12/2025", 6: "12/2025", 7: "03/2026", 9: "03/2026", 10: "06/2026", 12: "06/2026"}
    for mese, atteso in casi.items():
        assert R.periodo_trimestre(dt.datetime(2026, mese, 10, tzinfo=ROMA)) == atteso, mese
    assert R.anno_riferimento("06/2026") == 2025 and R.anno_riferimento("09/2025") == 2024
    assert R.anno_riferimento(None) is None and R.anno_riferimento("2026-06") is None
    assert R._norm_codice("01") == "1" and R._norm_codice(" 1r ") == "1R" and R._norm_codice(None) == ""


def test_lettura_del_campione_vero_di_livellocp():
    """Il campione vero (Rimini, 06/2026) letto da chiama_inversioni: gettone chiesto con «…Periodo:…Provincia:…», corpo con
    Periodo e Provincia, 19 sezioni AT/MT; il gettone non finisce negli errori."""
    viste = []

    def h(req):
        viste.append(req)
        if "tokenservice" in str(req.url):
            return httpx.Response(200, json={"responseCode": "0", "responseData": {"token": "GETTONE-SEGRETO-X"}})
        return httpx.Response(200, content=CAMPIONE_INV.read_bytes(), headers={"Content-Type": "application/json"})
    cl = httpx.Client(headers=R.INTESTAZIONI, transport=httpx.MockTransport(h))
    righe = R.chiama_inversioni(cl, "099", "06/2026")
    assert len(righe) == 19 and {r["Codice"] for r in righe} >= {"DE001382598", "DE001381064"}
    gettone, chiamata = json.loads(viste[0].content), json.loads(viste[1].content)
    assert gettone["service"] == "areecritiche" and gettone["data"].endswith("Periodo:06/2026Provincia:099")
    assert str(viste[1].url) == R.URL_LIVELLO_CP and viste[1].headers["origin"] == "https://www.e-distribuzione.it"
    assert chiamata["Token"] == "GETTONE-SEGRETO-X" and chiamata["Periodo"] == "06/2026" and chiamata["Provincia"] == "099"
    assert chiamata["DataRichiesta"] in gettone["data"]
    conta = {(r["InvFlusso1"], r["InvFlusso5"]) for r in righe}
    assert conta == {("N", "N"), ("S", "N"), ("S", "S")}

    def errore(req):
        if "tokenservice" in str(req.url):
            return httpx.Response(200, json={"responseCode": "0", "responseData": {"token": "GETTONE-SEGRETO-X"}})
        return httpx.Response(200, json={"CodiceEsito": "0", "DescrizioneEsito": "OK", "CabinePrimarie": {"NumeroCabine": 0}})
    with pytest.raises(RuntimeError, match="senza cabine") as e:
        R.chiama_inversioni(httpx.Client(transport=httpx.MockTransport(errore)), "099", "06/2026")
    assert "GETTONE" not in str(e.value)


def test_inversioni_nel_giro_notturno(saturato, db_vuoto):
    e, st = saturato["esito"], saturato["stato"]
    inv = e["inversioni"]
    assert inv["periodo"] == "06/2026" and inv["anno_riferimento"] == 2025 and inv["ok"] == 1
    assert set(inv["falliti"]) == {"001", "037"} and "senza cabine" in inv["falliti"]["037"]
    assert st["inversioni"].count(("001", "06/2026")) == 3          # stessi ritentativi della saturazione
    assert min(saturato["pause"]) >= 4
    # il gettone non è mai scritto: né nel registro, né nell'esito, né nel database (anche il WAL)
    assert "GETTONE-SEGRETO" not in saturato["log"].text and "GETTONE-SEGRETO" not in json.dumps(e)
    for f in db_vuoto.parent.glob("rete.sqlite*"):
        assert b"GETTONE-SEGRETO" not in f.read_bytes(), f.name
    db = R.connetti(db_vuoto, scrittura=False)
    assert db.execute("PRAGMA user_version").fetchone()[0] == 2
    assert db.execute("SELECT COUNT(*) FROM inversioni WHERE provincia='099' AND mese='2026-11'").fetchone()[0] == 23
    r = db.execute("SELECT * FROM inversioni WHERE cod_cp='DE001381064' AND id_trasf='1R'").fetchone()
    assert (r["inv1"], r["inv5"], r["montante"], r["periodo"], r["nome_cp"]) == (1, 1, "260", "06/2026", "TALAMELLO")
    assert db.execute("SELECT inv1 + inv5 FROM inversioni WHERE cod_cp='DE001382598' AND id_trasf='02'").fetchone()[0] == 1
    p = db.execute("SELECT * FROM inversioni_province WHERE provincia='099'").fetchone()
    assert (p["n_cabine"], p["n_righe"], p["periodo"]) == (11, 23, "06/2026")
    t = {x["provincia"]: x for x in db.execute("SELECT * FROM tentativi_inversioni")}
    assert t["099"]["esito"] == "ok" and t["037"]["esito"] == "errore" and "GETTONE" not in t["001"]["errore"]
    # registro a parte: la saturazione di Bologna (037) resta «ok», quindi nessun effetto sulle email
    assert db.execute("SELECT esito FROM tentativi_province WHERE provincia='037'").fetchone()[0] == "ok"
    db.close()
    assert R.province_ferme(ora=T0 + dt.timedelta(days=10)) == ["001"]


def test_inversione_provincia_che_fallisce_conserva_la_fotografia(saturato, db_vuoto):
    saturato["stato"]["inv_guasto"] = {"099"}
    e = R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=T0 + dt.timedelta(days=1), ripassi=0)
    assert e["ok"] == 2 and "099" in e["inversioni"]["falliti"] and e["inversioni"]["ok"] == 0
    db = R.connetti(db_vuoto, scrittura=False)
    assert db.execute("SELECT COUNT(*) FROM inversioni WHERE provincia='099'").fetchone()[0] == 23
    t = db.execute("SELECT * FROM tentativi_inversioni WHERE provincia='099'").fetchone()
    assert t["esito"] == "errore" and t["ultimo_ok"] == R.iso(T0) and t["in_errore_dal"] == R.iso(T0 + dt.timedelta(days=1))
    assert db.execute("SELECT valore FROM meta WHERE chiave='inversioni_aggiornate'").fetchone()[0] == R.iso(T0)
    db.close()
    # anche un giro solo dell'inversione (comando a mano rete-inversioni) usa le province del database
    saturato["stato"]["inv_guasto"] = set()
    e = R.aggiorna_inversioni(saturato["cl"], pausa=4, ora=T0 + dt.timedelta(days=2), ripassi=0)
    assert e["ok"] == 1 and set(e["falliti"]) == {"001", "037"}


def test_comuniserviti_ok_ma_vuota_e_un_errore(saturato, db_vuoto):
    """(10/12/2026) comuniServiti «OK» con ElencoComuni nullo (visto dal vivo per 099 e 040): errore della provincia,
    ritentata, fotografia conservata (prima veniva cancellata senza scrivere nulla)."""
    st = saturato["stato"]
    st["vuote"] = {"099"}
    prima = len(st["chiamate"])
    e = R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=T0 + dt.timedelta(days=1), ripassi=1)
    assert "099" in e["falliti"] and "senza comuni" in e["falliti"]["099"] and e["ok"] == 1
    assert st["chiamate"][prima:].count("099") == 2                 # ritentata come le altre
    db = R.connetti(db_vuoto, scrittura=False)
    assert db.execute("SELECT COUNT(*) FROM saturazione WHERE provincia='099' AND mese='2026-11'").fetchone()[0] == 6
    t = db.execute("SELECT * FROM tentativi_province WHERE provincia='099'").fetchone()
    assert t["esito"] == "errore" and t["ultimo_ok"] == R.iso(T0) and "senza comuni" in t["errore"]
    db.close()
    # il mese dopo, ancora vuota: la fotografia di novembre resta quella attuale per le rotte
    R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=dt.datetime(2026, 12, 1, 1, 15, tzinfo=ROMA), ripassi=0)
    R._cache.clear()
    assert {c["cod_cp_ed"] for c in R.cabine_comune("099014")["cabine"]} == {"DV001", "DV002"}
    # _salva_provincia rifiuta comunque una risposta senza comuni
    db = R.connetti(db_vuoto)
    with pytest.raises(RuntimeError, match="senza comuni"):
        R._salva_provincia(db, "099", {"ElencoComuni": None}, "2026-11", R.iso(T0))
    assert db.execute("SELECT COUNT(*) FROM saturazione WHERE provincia='099' AND mese='2026-11'").fetchone()[0] == 6
    db.close()


def test_trimestre_non_pubblicato(saturato, db_vuoto):
    """(10/12/2026, scelta B di Paolo) dal 01/12/2026 comuniServiti risponde «OK» senza comuni per tutte le province: il
    trimestre nuovo non è pubblicato. Niente email delle province ferme per RETE_NON_PUBBLICATO_GIORNI (30) giorni, le
    rotte restano sul mese con le righe e /api/rete/stato lo dichiara; alla prima provincia riuscita tutto torna normale."""
    st = saturato["stato"]
    st["vuote"] = {"037", "099"}                                   # Torino resta HTTP 500
    t1 = dt.datetime(2026, 12, 1, 1, 15, tzinfo=ROMA)
    e = R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=t1, ripassi=0)
    assert e["ok"] == 0 and e["non_pubblicata"] is True
    db = R.connetti(db_vuoto, scrittura=False)
    assert R.saturazione_non_pubblicata(db) == R.iso(t1)
    assert db.execute("SELECT COUNT(*) FROM saturazione_province WHERE mese='2026-12'").fetchone()[0] == 0
    db.close()
    # 4 giorni dopo (oltre le 72 ore): ferme ma nessuna email; dopo 30 giorni l'avviso torna
    R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=t1 + dt.timedelta(days=4), ripassi=0)
    db = R.connetti(db_vuoto, scrittura=False)
    assert R.saturazione_non_pubblicata(db) == R.iso(t1)          # resta la data del primo giro vuoto
    db.close()
    assert R.province_ferme(ora=t1 + dt.timedelta(days=5), percorso=db_vuoto) == []
    assert R.province_ferme(ora=t1 + dt.timedelta(days=31), percorso=db_vuoto) == ["001", "037", "099"]
    R._cache.clear()
    s = R.stato()
    assert s["saturazione_non_pubblicata_dal"] == R.iso(t1) and "non ha ancora pubblicato" in s["nota_non_pubblicata"]
    assert {c["cod_cp_ed"] for c in R.cabine_comune("099014")["cabine"]} == {"DV001", "DV002"}   # ancora novembre
    # pubblicato: la prima provincia riuscita toglie lo stato
    st["vuote"] = set()
    R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=t1 + dt.timedelta(days=9), ripassi=0)
    db = R.connetti(db_vuoto, scrittura=False)
    assert R.saturazione_non_pubblicata(db) is None
    db.close()
    assert R.stato()["nota_non_pubblicata"] is None


def test_una_provincia_vuota_non_e_un_trimestre_non_pubblicato(saturato, db_vuoto):
    """Una sola provincia «OK ma vuota» mentre le altre riescono: errore normale di quella provincia, non «non
    pubblicato» (le email restano quelle di sempre)."""
    st = saturato["stato"]
    st["vuote"] = {"099"}
    e = R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=T0 + dt.timedelta(days=1), ripassi=0)
    assert e["ok"] == 1 and e["non_pubblicata"] is False             # Bologna riuscita: errore della sola Rimini


def test_province_non_servite_e_mese_senza_righe(saturato, db_vuoto):
    """(10/12/2026) Province senza comuni serviti da e-distribuzione (Bolzano nei dati di prova): non si chiedono, esito
    «non_servita», non ferme e non «mancanti». Un mese registrato con zero righe non nasconde quello di prima."""
    db = R.connetti(db_vuoto)
    assert R.province_non_servite(db) == {"021"}
    with R.transazione(db):
        db.execute("INSERT INTO province VALUES ('021', 'Bolzano', '04', 'Trentino-Alto Adige', NULL, NULL, ?)", (R.iso(T0),))
        db.execute("INSERT INTO saturazione_province VALUES ('2026-12', '099', ?, 0, 0)", (R.iso(T0),))
    db.close()
    st = saturato["stato"]
    prima = len(st["chiamate"])
    e = R.aggiorna_saturazione(saturato["cl"], pausa=4, ora=T0 + dt.timedelta(days=1), ripassi=0)
    assert "021" not in st["chiamate"][prima:] and e["non_servite"] == ["021"]
    assert "021" not in [p for p, _ in st.get("inversioni", [])]
    db = R.connetti(db_vuoto, scrittura=False)
    assert db.execute("SELECT esito FROM tentativi_province WHERE provincia='021'").fetchone()[0] == "non_servita"
    assert db.execute("SELECT esito FROM tentativi_inversioni WHERE provincia='021'").fetchone()[0] == "non_servita"
    db.close()
    R._cache.clear()
    s = R.stato()
    assert "021" not in s["province_mancanti"] and s["province_non_servite"] == ["021"]
    assert "021" not in s["inversione_flusso"]["province_mancanti"]
    assert {c["cod_cp_ed"] for c in R.cabine_comune("099014")["cabine"]} == {"DV001", "DV002"}
    assert R.province_ferme(ora=T0 + dt.timedelta(days=10), percorso=db_vuoto) == ["001"]


def test_rotte_con_l_inversione(api):
    j = api.get("/api/rete/cabine/comune/099014").json()
    cab = {c["cod_cp_ed"]: c for c in j["cabine"]}
    d1 = cab["DV001"]
    assert (d1["inversione"], d1["inversione_letta"], d1["sezioni_inversione"], d1["sezioni_inversione_5"],
            d1["sezioni_inversione_lette"], d1["anno_inversione"]) == ("5%", True, 2, 1, 3, 2025)
    t = {x["cod_trasf"]: x for x in d1["trasformatori_del_comune"]}
    # trasformatore «01» = IdTrasf «1»: montanti abbinati su IdSezioneATMT (271 senza, 272 al 5 %)
    assert (t["01"]["inversione"], t["01"]["inversione_abbinata"]) == ("5%", "trasformatore")
    m = {x["id_sezione"]: x for x in t["01"]["montanti"]}
    assert (m["271"]["inversione"], m["271"]["inversione_abbinata"]) == (None, "montante")
    assert (m["272"]["inversione"], m["272"]["inversione_abbinata"]) == ("5%", "montante")
    # «02»: montante 999 non ritrovato → vale il trasformatore
    assert (t["02"]["inversione"], t["02"]["inversione_abbinata"]) == ("1%", "trasformatore")
    assert [(x["inversione"], x["inversione_abbinata"]) for x in t["02"]["montanti"]] == [("1%", "trasformatore")]
    # DV002: trasformatore «07» non tra quelli della saturazione → dato della cabina (nessuna inversione), dichiarato
    d2 = cab["DV002"]
    assert d2["inversione"] is None and d2["inversione_letta"] and d2["sezioni_inversione"] == 0
    t2 = d2["trasformatori_del_comune"][0]
    assert (t2["inversione"], t2["inversione_abbinata"]) == (None, "cabina")
    inv = j["inversione_flusso"]
    assert (inv["cabine"], inv["cabine_5"], inv["cabine_lette"], inv["sezioni"], inv["sezioni_5"], inv["sezioni_lette"]) \
        == (1, 1, 2, 2, 1, 4)
    assert inv["anno_inversione"] == 2025 and inv["data_inversione"] == R.iso(T0) and inv["fonte"] == R.FONTE_INV
    # Bologna: provincia non letta (risposta vuota) → nessun dato, non «assente»
    bo = api.get("/api/rete/cabine/comune/037006").json()
    assert bo["cabine"][0]["inversione"] is None and bo["cabine"][0]["inversione_letta"] is False
    assert bo["cabine"][0]["trasformatori_del_comune"][0]["inversione_abbinata"] is None
    # GeoJSON: inversione peggiore e numero di sezioni per cabina
    g = api.get("/api/rete/cabine").json()
    f = {x["properties"]["cod_ac"]: x["properties"] for x in g["features"]}
    assert (f["AC001E00001"]["inversione"], f["AC001E00001"]["sezioni_inversione"]) == ("5%", 2)
    assert f["AC001E00002"]["inversione_letta"] is False and f["AC002A00001"]["inversione"] is None
    assert g["anno_inversione"] == 2025 and R.FONTE_INV in g["attribuzione"]
    # stato: data della lettura, anno di riferimento, fonte
    s = api.get("/api/rete/stato").json()
    i = s["inversione_flusso"]
    assert i["aggiornata"] == R.iso(T0) and i["periodo"] == "06/2026" and i["anno_riferimento"] == 2025
    assert i["province_mancanti"] == ["001", "037"] and i["fonte"] == R.FONTE_INV and "TICA" in i["nota"]
    assert "inversione_flusso" in s["licenze"] and "inversione_flusso" in s["fonti"]
    assert "GETTONE" not in json.dumps(s)


def test_database_della_versione_1(db_vuoto):
    """Database scritto prima del 10/12/2026 (schema 1): le rotte rispondono senza l'inversione finché il worker non
    aggiorna lo schema, che poi crea le tabelle nuove senza toccare le vecchie."""
    import sqlite3
    db_vuoto.parent.mkdir(parents=True)
    db = sqlite3.connect(db_vuoto)
    db.executescript(R._SCHEMA[1])
    db.execute("PRAGMA user_version=1")
    db.execute("INSERT INTO meta VALUES ('saturazione_aggiornata', '2026-12-09T01:20:00+01:00')")
    db.commit()
    db.close()
    s = R.stato()
    assert s["saturazione_aggiornata"] == "2026-12-09T01:20:00+01:00" and s["inversione_flusso"]["aggiornata"] is None
    ro = R.connetti(db_vuoto, scrittura=False)
    assert R._inversioni_attuali(ro) == {}
    ro.close()
    rw = R.connetti(db_vuoto)
    assert rw.execute("PRAGMA user_version").fetchone()[0] == 2
    assert rw.execute("SELECT COUNT(*) FROM inversioni").fetchone()[0] == 0
    assert R._meta(rw, "saturazione_aggiornata") == "2026-12-09T01:20:00+01:00"
    rw.close()
