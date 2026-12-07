"""Prove della tappa 4 (iter e concorrenza): lettori del portale VIA del MASE e di ViaVas, stato dei progetti, archivi
`progetti_via_*`, anagrafe FER della Puglia, «Concorrenza sulla rete» senza doppi conteggi, IPC con l'anagrafe.
Solo campioni sintetici, nessuna rete."""
from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
import sys
from pathlib import Path

import pytest
import shapely
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fv_vincoli import concorrenza as CO  # noqa: E402
from fv_vincoli import cumulo, econnextion  # noqa: E402
from fv_vincoli import impianti_fv as I  # noqa: E402
from fv_vincoli import progetti_via as PV  # noqa: E402

LON0, LAT0 = 16.45, 40.80
C0 = Transformer.from_crs(4326, 3035, always_xy=True).transform(LON0, LAT0)
OGGI = dt.date(2026, 12, 1)


def quadrato(x, y, lato):
    return shapely.box(C0[0] + x - lato / 2, C0[1] + y - lato / 2, C0[0] + x + lato / 2, C0[1] + y + lato / 2)


def terreno(lato=200):
    return I.in_gradi(quadrato(0, 0, lato))


# comune A: 10 × 10 km col terreno al centro; comune B: 10 × 10 km subito a est (da 5 a 15 km)
COMUNI = [{"istat": "016001", "nome": "Alfa", "prov": "BA", "prov_nome": "Bari", "regione": "16", "regione_nome": "Puglia",
           "geom": I.in_gradi(quadrato(0, 0, 10000))},
          {"istat": "016002", "nome": "Beta", "prov": "BA", "prov_nome": "Bari", "regione": "16", "regione_nome": "Puglia",
           "geom": I.in_gradi(quadrato(10000, 0, 10000))}]


# ------------------------------------------------------------------------------------------------ testo e stato
def test_potenza_e_tipologia():
    assert PV.potenza_da_testo("impianto fotovoltaico da 30 MW con accumulo energetico della potenza di 90 MW") == 30
    assert PV.potenza_da_testo("accumulo BESS di 20 MW e impianto agrivoltaico di 45,5 MWp") == 45.5
    assert PV.potenza_da_testo("potenza di picco pari a 28.436,92 kWp") == pytest.approx(28.437, abs=1e-3)
    assert PV.potenza_da_testo("potenza 63,054 Mwe") == pytest.approx(63.054)
    assert PV.potenza_da_testo("impianto fotovoltaico in comune di X") is None
    assert PV.potenza_da_testo('con sistema di accumulo, denominato "Cerro", della potenza nominale di 46,078 MWp') == 46.078
    assert PV.potenza_da_testo("della potenza di 99.792 MW in comune di Uta") == 99.792          # punto decimale
    assert PV.potenza_da_testo("potenza complessiva pari a 21 MWn") == 21
    assert PV.potenza_da_testo("impianto fotovoltaico con sistema di accumulo da 15,336 MW") is None
    assert PV.tipologia_da_testo("impianto agro-fotovoltaico") == "agrivoltaico"
    assert PV.tipologia_da_testo("parco agrivoltaico") == "agrivoltaico"
    assert PV.tipologia_da_testo("impianto fotovoltaico a terra") == "fotovoltaico"


def test_stato_procedure():
    s = PV.stato_procedura
    assert s("Valutazione Impatto Ambientale (PNIEC-PNRR)", "Istruttoria tecnica CTPNRR-PNIEC") == "in_corso"
    assert s("Provvedimento Unico in materia Ambientale", "Conclusa", "Positivo con prescrizioni") == "positivo"
    assert s("Verifica di Assoggettabilità a VIA", "Conclusa", "Da non assoggettare a VIA") == "positivo"
    assert s("Verifica di Assoggettabilità a VIA", "Conclusa", "Da assoggettare a VIA") == "preliminare"
    assert s("Valutazione preliminare", "Conclusa", "") == "preliminare"
    assert s("VIA", "archiviata", "Archiviazione") == "negativo"
    assert s("Valutazione Impatto Ambientale", "Conclusa", "Negativo") == "negativo"
    assert s("Verifica di Ottemperanza", "Verifica amministrativa") == "positivo"
    # progetto: VIA archiviata e poi ripresentata (in corso) → in corso; l'ultima negativa → negativo
    st, _ = PV.stato_progetto([{"procedura": "VIA", "stato": "archiviata", "esito": "", "data_avvio": "2026-01-01"},
                               {"procedura": "VIA", "stato": "in corso", "esito": "", "data_avvio": "2026-06-01"}])
    assert st == "in_corso"
    st, _ = PV.stato_progetto([{"procedura": "VIA", "stato": "in corso", "esito": "", "data_avvio": "2025-01-01"},
                               {"procedura": "VIA", "stato": "Conclusa", "esito": "Negativo", "data_avvio": "2026-06-01"}])
    assert st == "negativo"


MASE_INFO = """<h3>Informazioni generali</h3>
<p><strong>Opera</strong>: Impianto Prova</p>
<p><strong>Progetto</strong>: Progetto di un impianto agrivoltaico della potenza di 40 MWp nei comuni di Alfa (BA) e Beta (BA).</p>
<p><strong>Proponente</strong>: Prova S.r.l.</p>
<p><strong>Tipologia di opera</strong>: Agrivoltaici</p>
<p><strong>Regioni:</strong> Puglia</p><p><strong>Province:</strong> Bari</p>
<p><strong>Comuni:</strong> Alfa, Beta</p>
<table class="table DatiAmministrativiResTable"><thead><tr><th>Procedura</th></tr></thead><tbody>
<tr class="trProcedura"><td>Provvedimento Unico in materia Ambientale (PNIEC-PNRR)</td><td></td><td>9999</td><td>15/09/2023</td>
<td>Conclusa</td><td>x</td><td>y</td></tr>
<tr class="datiAmministrativi" style="display: none"><td>Responsabile del procedimento:</td><td colspan="6">Mario Rossi</td></tr>
<tr class="datiAmministrativi" style="display: none"><td>Data Decreto VIA:</td><td colspan="6">07/10/2024</td></tr>
<tr class="datiAmministrativi" style="display: none"><td>Esito Decreto VIA:</td><td colspan="6">Positivo con prescrizioni</td></tr>
</tbody></table>"""

ER_DETTAGLIO = """<div>Titolo</div><div>IMPIANTO AGRIVOLTAICO DI POTENZA 24.994,98 KWP IN COMUNE DI ALFA</div>
<div>Proponente</div><div>X</div><div>Stato</div><div>archiviata</div><div>Tipo Procedura</div><div>VIA</div>
<div>Tipologia progetto o piano</div><div>Impianti fotovoltaici</div><div>Localizzazione</div><div>Comune</div><div>ALFA</div>
<div>Provincia/Città Metropolitana</div><div>BARI</div><div>Altre localizzazioni</div>
<div>prov. BARI : BETA, GAMMA, prov. TARANTO : DELTA</div><div>Protocollo di attivazione</div><div>Numero</div>
<div>PG.2026.1</div><div>Data</div><div>30/09/2026</div><div>Decisioni</div><div>1 documenti</div><div>Esito Procedura</div>
<div>Descrizione</div><div>03/11/2026 - PG.2026.2 - Lettera</div><div>Archiviazione</div><div>Documenti Presenti</div>"""


def test_lettori_mase_e_viavas():
    m = PV.mase_info(MASE_INFO)
    assert m["comuni"] == ["Alfa", "Beta"] and m["regioni"] == ["Puglia"]
    assert m["procedure"][0]["data_avvio"] == "2023-09-15" and m["procedure"][0]["esito"].startswith("Positivo")
    assert m["procedure"][0]["data_esito"] == "2024-10-07"
    assert "Mario" not in json.dumps(m)                         # nessun nome di persona
    d = PV.er_dettaglio(ER_DETTAGLIO)
    assert d["comuni"] == ["ALFA", "BETA", "GAMMA", "DELTA"] and d["stato"] == "archiviata"
    assert d["esito"] == "Archiviazione" and d["data_avvio"] == "2026-09-30"
    assert PV.stato_procedura(d["procedura"], d["stato"], d["esito"]) == "negativo"
    righe, n = PV.er_elenco('<a href="/viavasweb/ricerca/dettaglio/7">x</a> onSubmitCercaPaginazione( 15, 141, 150')
    assert righe == ["7"] and n == 15


def test_unisci_procedure_viavas():
    base = {"fonte": "er", "codice": "1", "tipologia": "agrivoltaico", "potenza_mw": 25.0, "esito": "", "data_esito": "",
            "url": "", "regioni": ["Puglia"], "province": []}
    a = {**base, "id": "er:1", "titolo": "AGRIVOLTAICO 25 MWP", "procedura": "VIA", "stato": "negativo",
         "stato_fonte": "archiviata", "data_avvio": "2026-09-30", "comuni": ["MIRANDOLA", "ALFA"]}
    b = {**base, "id": "er:2", "titolo": "AGRIVOLTAICO 24,9 MWP", "procedura": "VIA", "stato": "in_corso", "potenza_mw": 24.9,
         "stato_fonte": "in corso", "data_avvio": "2026-10-30", "comuni": ["ALFA"]}
    c = {**base, "id": "er:3", "titolo": "ALTRO 60 MWP", "procedura": "VIA", "stato": "in_corso", "potenza_mw": 60.0,
         "stato_fonte": "in corso", "data_avvio": "2026-10-30", "comuni": ["ALFA"]}
    out = PV.unisci_procedure([a, b, c])
    assert len(out) == 2
    unito = next(x for x in out if x.get("procedure_unite") == 2)
    assert unito["stato"] == "in_corso" and set(unito["comuni"]) == {"MIRANDOLA", "ALFA"}


# ------------------------------------------------------------------------------------------------ archivi
def _progetto(pid, fonte, mw, stato, comuni, data="2026-01-10", esito_data=""):
    return {"id": pid, "fonte": fonte, "codice": pid, "titolo": f"impianto fotovoltaico {mw} MW", "tipologia": "fotovoltaico",
            "potenza_mw": mw, "procedura": "VIA", "stato": stato, "stato_fonte": "", "esito": "", "data_avvio": data,
            "data_esito": esito_data, "url": "", "comuni": comuni, "regioni": ["Puglia"], "province": []}


def _econnextion(cartella: Path, righe: list[tuple]):
    """econnextion.sqlite sintetico (stesso schema di econnextion.costruisci) con i due comuni."""
    con = sqlite3.connect(cartella / "econnextion.sqlite")
    con.executescript("""CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);
        CREATE TABLE progetti (regione TEXT, provincia TEXT, comune TEXT, istat TEXT, fonte TEXT, stato TEXT, potenza_mw REAL);
        CREATE TABLE comuni (rid INTEGER PRIMARY KEY, istat TEXT UNIQUE, nome TEXT, prov TEXT, regione TEXT, wkb BLOB);
        CREATE VIRTUAL TABLE comuni_rt USING rtree(id, minx, maxx, miny, maxy);""")
    for i, c in enumerate(COMUNI, 1):
        x0, y0, x1, y1 = c["geom"].bounds
        con.execute("INSERT INTO comuni VALUES (?,?,?,?,?,?)", (i, c["istat"], c["nome"], c["prov"], "Puglia", c["geom"].wkb))
        con.execute("INSERT INTO comuni_rt VALUES (?,?,?,?,?)", (i, x0, x1, y0, y1))
    con.executemany("INSERT INTO progetti VALUES ('Puglia','BA',?,?,?,?,?)", righe)
    con.executemany("INSERT INTO info VALUES (?,?)", [("id", "econnextion"), ("attribuzione", "Elaborazione su dati Terna (prova)"),
                                                      ("licenza", "dati Terna: solo elaborazioni"), ("edizione", "2026-10-31")])
    con.commit()
    con.close()


@pytest.fixture()
def dati(tmp_path, monkeypatch):
    monkeypatch.setattr(I, "comuni_mappa", lambda mappa=None: COMUNI)
    _econnextion(tmp_path, [("Alfa", "016001", "Solare", "STMG accettate", 50.0),
                            ("Alfa", "016001", "Eolico on-shore", "STMG accettate", 500.0),     # non è solare: fuori
                            ("Beta", "016002", "Solare", "STMD/Contratti", 10.0)])
    mase = [_progetto("mase:1", "mase", 80.0, "in_corso", ["Alfa"]),
            _progetto("mase:2", "mase", 40.0, "positivo", ["Alfa", "Beta"], "2023-09-15", "2024-10-07"),
            _progetto("mase:3", "mase", 70.0, "positivo", ["Alfa"], "2015-01-01", "2016-05-01"),    # VIA di più di 5 anni
            _progetto("mase:4", "mase", 99.0, "negativo", ["Beta"]),
            _progetto("mase:5", "mase", 25.0, "sconosciuto", ["Beta"])]                        # esito non noto (D2)
    r = PV.costruisci(mase, tmp_path / "progetti_via_mase.sqlite", "mase")
    assert r["progetti"] == 5 and r["comuni"] == 2 and r["n_non_abbinati"] == 0
    er = [_progetto("er:9", "er", 80.5, "in_corso", ["ALFA"]),                                      # doppione di mase:1
          _progetto("er:10", "er", 12.0, "preliminare", ["BETA"])]
    PV.costruisci(er, tmp_path / "progetti_via_er.sqlite", "er")
    return tmp_path


def test_archivio_progetti_via(dati):
    con = sqlite3.connect(dati / "progetti_via_mase.sqlite")
    info = dict(con.execute("SELECT chiave, valore FROM info"))
    assert info["mostrabile"] == "false" and json.loads(info["stati"])["positivo"] == 2
    q = dict(con.execute("SELECT istat, quota FROM progetti_comuni WHERE progetto = 'mase:2'"))
    assert q == {"016001": 0.5, "016002": 0.5}                    # la potenza si divide tra i comuni
    assert con.execute("SELECT COUNT(*) FROM comuni").fetchone()[0] == 2
    assert "proponente" not in [r[1] for r in con.execute("PRAGMA table_info(progetti)")]
    con.close()


def test_concorrenza_massimo_per_comune(dati):
    # fascia di 1 km: solo il comune Alfa, per la quota della sua superficie dentro la fascia
    r = CO.concorrenza(terreno(), {"dati": dati}, [1, 20], oggi=OGGI)
    assert r["disponibile"] and [f["km"] for f in r["fasce"]] == [1, 20]
    f1, f20 = r["fasce"]
    assert f1["n_comuni"] == 1 and f20["n_comuni"] == 2
    zona1 = I.in_metri(terreno()).buffer(1000, 32)
    q_a = zona1.area / 1e8                                         # quota di Alfa (100 km²) dentro 1 km
    # Alfa: Econnextion 50 MW, VIA 80 (in corso) + 20 (metà di 40, favorevole recente) = 100 → massimo 100
    assert f1["stima_mw"] == pytest.approx(100 * q_a, abs=0.1)
    assert f1["econnextion"]["mw"] == pytest.approx(50 * q_a, abs=0.1)
    # fascia di 20 km: tutti e due i comuni interi; Beta: Econnextion 10, VIA 20 + 12 (ER, preliminare) = 32 → 32
    assert f20["stima_mw"] == pytest.approx(100 + 32, abs=0.2)
    assert f20["via"]["n"] == 3                                   # mase:1, mase:2, er:10 (er:9 doppione, mase:3 vecchio, mase:4 negativo)
    stati = {s["stato"]: s for s in f20["via"]["per_stato"]}
    assert stati["in_corso"]["mw"] == pytest.approx(80, abs=0.1) and stati["positivo"]["mw"] == pytest.approx(40, abs=0.1)
    assert stati["preliminare"]["n"] == 1
    assert r["doppioni_via"] == 1
    # D1 (02/12/2026): niente stime pesate; D2: VIA favorevoli scadute ed esito non noto a parte, fuori dal totale
    assert "stima_mw_pesati" not in f20 and "mw_pesati" not in f20["econnextion"] and "pesi" not in r
    a_parte = {s["stato"]: s for s in f20["via"]["a_parte"]}
    assert a_parte["scaduto"]["n"] == 1 and a_parte["scaduto"]["mw"] == pytest.approx(70, abs=0.1)
    assert a_parte["sconosciuto"]["n"] == 1 and a_parte["sconosciuto"]["mw"] == pytest.approx(25, abs=0.1)
    assert f20["via"]["mw"] == pytest.approx(80 + 40 + 12, abs=0.2)
    assert [s["stato"] for s in f1["via"]["a_parte"]] == ["scaduto", "sconosciuto"] and f1["via"]["a_parte"][1]["n"] == 0
    assert f20["fonte_prevalente"] == {"econnextion": 0, "via": 2, "puglia": 0, "gem": 0}
    testo = json.dumps(r, ensure_ascii=False)
    assert "mase:1" not in testo and "impianto fotovoltaico 80" not in testo     # solo numeri aggregati
    assert {a["id"] for a in r["archivi"]} == {"econnextion", "progetti_via_mase", "progetti_via_er"}
    assert "massimo tra le fonti" in r["metodo"] and r["fonti"]


def test_concorrenza_senza_archivi_e_cabina(tmp_path):
    rete = {"piu_vicina": {"nome": "CP PROVA", "codice_cp": "DP1", "distanza_m": 3400, "livello": "ROSSO", "lon": 1, "lat": 2},
            "criticita_comune": {"livello": "ARANCIONE"}}
    r = CO.concorrenza(terreno(), {"dati": tmp_path}, [5], rete)
    assert not r["disponibile"] and r["nota"] == CO.NOTA_MANCA
    assert r["cabina_primaria"] == {"nome": "CP PROVA", "codice_cp": "DP1", "distanza_m": 3400, "livello": "ROSSO"}
    assert r["criticita_comune"]["livello"] == "ARANCIONE"
    assert CO.concorrenza(terreno(), {"dati": None})["nota"] == CO.NOTA_MANCA


# ------------------------------------------------------------------------------------------------ anagrafe Puglia
def _esri(g4, attr):
    anelli = [list(map(list, g4.exterior.coords))[::-1]]          # Esri: esterno in senso orario
    return {"attributes": attr, "geometry": {"rings": anelli}}


def test_anagrafe_puglia_concorrenza_e_ipc(dati):
    # due poligoni: autorizzato (4 ha a 600 m dal centro), in valutazione (1 ha a 3 km); uno realizzato (1 ha a 400 m)
    feats = [_esri(I.in_gradi(quadrato(700, 0, 200)), {"OBJECTID": 1, "ID_AUTOR": "F/1", "IMPATTO": "AUTORIZZATO",
                                                        "STATO_IMPIANTO": "NON REALIZZATO", "VERIF_ASSOGG_VIA_DATA": "****"}),
             _esri(I.in_gradi(quadrato(3000, 0, 100)), {"OBJECTID": 2, "ID_AUTOR": "F/2", "IMPATTO": "****",
                                                         "STATO_PRATICA_AUTORIZZAZIONE": "IN VALUTAZIONE"}),
             _esri(I.in_gradi(quadrato(-400, 0, 100)), {"OBJECTID": 3, "ID_AUTOR": "F/3", "IMPATTO": "REALIZZATO"}),
             _esri(I.in_gradi(quadrato(-3000, 0, 100)), {"OBJECTID": 4, "ID_AUTOR": "F/4", "IMPATTO": "ANNULLATO"})]
    r = PV.costruisci_puglia(feats, dati / "impianti_fer_puglia.sqlite")
    assert r["categorie"] == {"autorizzato": 1, "in_valutazione": 1, "realizzato": 1, "escluso": 1}
    c = CO.concorrenza(terreno(), {"dati": dati}, [1, 5], oggi=OGGI)
    p1, p5 = c["fasce"][0]["puglia"], c["fasce"][1]["puglia"]
    assert p1["n"] == 1 and p5["n"] == 2                          # il realizzato e l'annullato non sono concorrenza
    assert p5["mw"] == pytest.approx(5 * CO.DENSITA_AUTORIZZATI_MWP_HA, abs=0.05)
    # IPC: terreno di 10 ha, R_AVA = 1.070 m; dentro l'AVA il realizzato (1 ha) e l'autorizzato (4 ha)
    lato = math.sqrt(100000)
    ipc = cumulo.ipc_puglia(I.in_metri(terreno(lato)), 100000, [], {"dati": dati, "regione": "Puglia"})
    ava = math.pi * (6 * math.sqrt(100000 / math.pi)) ** 2
    assert ipc["anagrafe_puglia"] and ipc["s_it_per_categoria_m2"]["realizzato"] == pytest.approx(10000, rel=0.01)
    assert ipc["s_it_per_categoria_m2"]["autorizzato"] == pytest.approx(40000, rel=0.01)
    assert ipc["s_it_per_categoria_m2"]["in_valutazione"] == 0     # a 3 km: fuori dall'AVA
    assert ipc["valore"] == pytest.approx(100 * 50000 / ava, rel=0.01) and ipc["applicabile"]
    # lo stesso impianto realizzato anche in OSM non si conta due volte (unione delle superfici)
    ipc2 = cumulo.ipc_puglia(I.in_metri(terreno(lato)), 100000, [quadrato(-400, 0, 100)], {"dati": dati, "regione": "Puglia"})
    assert ipc2["s_it_m2"] == pytest.approx(ipc["s_it_m2"], rel=0.001)


def test_analizza_ha_la_concorrenza(dati, monkeypatch):
    import fv_vincoli
    from fv_vincoli import analisi as FA
    monkeypatch.setattr(FA, "modulo", lambda n: None)
    monkeypatch.setattr(fv_vincoli, "modulo", lambda n: None)
    d = FA.analizza(terreno(), 900, dati=dati, strati=[], fasce_km=[2, 10],
                    rete=lambda t, ctx: {"piu_vicina": {"nome": "CP", "distanza_m": 1200, "livello": "GIALLO"}})
    c = d["concorrenza"]
    assert c["disponibile"] and [f["km"] for f in c["fasce"]] == [2, 10] and c["cabina_primaria"]["livello"] == "GIALLO"
    assert any("Terna" in f["testo"] for f in d["fonti"])
    json.dumps(d)


def test_valuta_esiti_del_registro(dati, tmp_path):
    ctx = {"dati": dati, "fasce_km": [1, 20]}
    es = {e["strato"]: e for e in CO.valuta(terreno(), ctx)}
    assert set(es) == {"econnextion", "progetti_via_mase", "progetti_via_er", "impianti_fer_puglia"}
    assert es["progetti_via_mase"]["esito"] == "vicino" and es["progetti_via_mase"]["effetto"] == "informa"
    assert es["impianti_fer_puglia"]["esito"] == "non_disponibile" and es["econnextion"]["esito"] == "vicino"
    assert all(not e["elementi"] and e["mostrabile"] is False for e in es.values())
    assert ctx["_concorrenza"]["disponibile"]                     # l'analisi non la ricalcola
    vuoti = CO.valuta(terreno(), {"dati": tmp_path / "manca"})
    assert all(e["esito"] == "non_disponibile" for e in vuoti)


def test_anagrafe_puglia_solo_in_puglia_o_vicino(dati):
    # 03/12/2026: fuori dalla Puglia, senza poligoni dell'anagrafe entro la fascia, niente colonna a 0 MW
    PV.costruisci_puglia([_esri(I.in_gradi(quadrato(90000, 0, 100)), {"OBJECTID": 9, "ID_AUTOR": "F/9",
                                                                        "IMPATTO": "AUTORIZZATO"})],
                         dati / "impianti_fer_puglia.sqlite")
    c = CO.concorrenza(terreno(), {"dati": dati}, [1, 5], oggi=OGGI)
    assert all(f["puglia"] is None for f in c["fasce"])
    assert "impianti_fer_puglia" not in {a["id"] for a in c["archivi"]}
    assert "impianti_fer_puglia" not in {e["strato"] for e in CO.valuta(terreno(), {"dati": dati})}
