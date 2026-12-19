"""Prove di idro.portate (aggancio, scala per area, ripiego, stazioni), idro.deflusso e idro.energia (agente C,
18/12/2026). Solo archivi sintetici scritti qui; curve con risultati calcolati a mano."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

from idro import deflusso, energia, portate  # noqa: E402
from idro.portate import GIORNI_DURATA, q_nodo, scrivi_celle  # noqa: E402

CURVA = [float(366 - d) / 100 for d in GIORNI_DURATA]       # una curva qualunque, decrescente
MENSILI = [float(m) for m in range(1, 13)]


@pytest.fixture()
def archivi(tmp_path):
    efas = [
        # vicino al nodo (10,45): due celle, una con area simile al nodo (100 km²) e una a monte più piccola
        {"lon": 10.000, "lat": 45.010, "area_ups_km2": 30.0, "q_media": 0.6, "durata": CURVA, "mensili": MENSILI,
         "anni": "1992-2025"},
        {"lon": 10.010, "lat": 45.005, "area_ups_km2": 80.0, "q_media": 2.0, "durata": [2 * v for v in CURVA],
         "mensili": [2 * v for v in MENSILI], "anni": "1992-2025"},
        # lontana 10 km: fuori dal raggio di 3 km
        {"lon": 10.13, "lat": 45.0, "area_ups_km2": 100.0, "q_media": 9.0, "durata": CURVA, "mensili": MENSILI,
         "anni": "1992-2025"},
    ]
    river = [
        {"lon": 11.002, "lat": 44.0, "area_ups_km2": 400.0, "q_media": 8.0, "durata": None, "mensili": None,
         "anni": "1971-2000", "extra": {"q_min_mensile": 1.0}},
    ]
    scrivi_celle(tmp_path / "portate_efas.sqlite", {"id": "efas"}, efas)
    scrivi_celle(tmp_path / "portate_riveratlas.sqlite", {"id": "riveratlas"}, river)
    return tmp_path


def test_schema_e_info(archivi):
    i = portate.leggi_info(archivi / "portate_efas.sqlite")
    assert i["n_elementi"] == "3" and i["versione_formato"] == "1"
    with pytest.raises(ValueError):
        scrivi_celle(archivi / "x.sqlite", {}, [{"lon": 0, "lat": 0, "area_ups_km2": 1, "q_media": 1, "durata": [1, 2]}])
    assert not (archivi / "x.sqlite").exists()


def test_aggancio_area_piu_simile_e_scala(archivi):
    q = q_nodo(10.0, 45.0, 100.0, archivi)
    assert q["fonte"] == "efas"
    assert q["cella"]["area_ups_km2"] == 80.0                 # non la più vicina (30 km²) ma la più simile
    assert q["fattore_area"] == pytest.approx(100 / 80)
    assert q["q_media"] == pytest.approx(2.0 * 100 / 80)
    assert q["durata"][0] == pytest.approx(2 * CURVA[0] * 100 / 80, rel=1e-3)
    assert q["mensili"][11] == pytest.approx(24 * 100 / 80)
    assert len(q["durata"]) == 37 and q["avvisi"] == []
    # nodo piccolo: aggancio alla cella da 30 km² e avviso di affidabilità
    q2 = q_nodo(10.0, 45.0, 25.0, archivi)
    assert q2["cella"]["area_ups_km2"] == 30.0 and q2["q_media"] == pytest.approx(0.5)
    assert any("poco affidabile" in a for a in q2["avvisi"])


def test_ripiego_riveratlas(archivi):
    q = q_nodo(11.0, 44.0, 500.0, archivi)                   # nessuna cella EFAS entro 3 km
    assert q["fonte"] == "riveratlas" and q["q_media"] == pytest.approx(10.0)
    assert q["durata"] is None and q["mensili"] is None
    assert any("RiverATLAS" in a for a in q["avvisi"])
    assert q_nodo(5.0, 40.0, 100.0, archivi) is None         # niente da nessuna parte


def test_aggancio_incerto(archivi):
    q = q_nodo(10.0, 45.0, 1000.0, archivi)                  # aree vicine tutte troppo diverse
    assert q["fonte"] == "efas" and q["cella"]["area_ups_km2"] == 80.0
    assert any("aggancio incerto" in a for a in q["avvisi"])


def test_archivio_efas_mancante(archivi):
    (archivi / "portate_efas.sqlite").unlink()
    q = q_nodo(11.0, 44.0, 400.0, archivi)
    assert q["fonte"] == "riveratlas" and any("non ancora preparato" in a for a in q["avvisi"])


def test_stazioni_correzione(archivi, tmp_path):
    csv = tmp_path / "stazioni.csv"
    csv.write_text("codice,nome,lon,lat,area_km2,q_media_misurata,periodo,fonte,licenza\n"
                   "S1,Ponte finto,10.01,45.005,80,2.5,2000-2020,prova,CC BY 4.0\n"
                   "S2,Senza numeri,10.0,45.0,,,,,\n", encoding="utf-8")
    st = portate.leggi_stazioni(csv)
    assert [s["codice"] for s in st] == ["S1"]
    s = portate.fattore_stazione(st[0], archivi)
    assert s["fattore"] == pytest.approx(2.5 / 2.0)
    vicina = portate.stazione_vicina(10.0, 45.0, 100.0, [s])
    assert vicina["codice"] == "S1"
    q = portate.correggi(q_nodo(10.0, 45.0, 100.0, archivi), vicina)
    assert q["q_media"] == pytest.approx(2.5 * 100 / 80)
    assert q["correzione"]["fattore"] == pytest.approx(1.25) and any("stessa asta" in a for a in q["avvisi"])
    # il file del repository ha solo l'intestazione
    assert portate.leggi_stazioni() == []
    assert portate.STAZIONI.read_text(encoding="utf-8").strip() == ",".join(portate.COLONNE_STAZIONI)


# ----------------------------------------------------------------------------------------------- deflusso ecologico

def test_de_ripiego_fuori_er():
    # decisione di Paolo del 18/12/2026: fuori dall'Emilia-Romagna il 20 % della portata media (non più il 10 %)
    d = deflusso.deflusso_ecologico(5.0, 200.0, "Toscana")
    assert d["mensile"] == [1.0] * 12 and d["frazione"] == 0.20 and not d["da_confermare"]
    assert any("regola regionale non disponibile" in a for a in d["avvisi"])
    assert deflusso.deflusso_ecologico(5.0, 200.0, None)["mensile"] == [1.0] * 12


def test_de_emilia_romagna_formula():
    # c. 3: k = 0,086 − 2,24e-5 · 200 = 0,08152 ; DMV = 0,08152 · 5 = 0,4076
    d = deflusso.deflusso_ecologico(5.0, 200.0, "Emilia-Romagna", affluente_po=True)
    assert d["k"] == pytest.approx(0.08152) and d["mensile"] == [pytest.approx(0.4076)] * 12
    assert not d["da_confermare"] and "art. 54" in d["fonte"]
    d = deflusso.deflusso_ecologico(5.0, 200.0, "Emilia-Romagna", affluente_po=False)
    assert d["k"] == pytest.approx(0.075 - 0.00448)
    # c. 2: bacino piccolo collinare con il minimo di 50 l/s, montano al 50 %
    d = deflusso.deflusso_ecologico(0.2, 20.0, "Emilia-Romagna", affluente_po=True, quota_media_m=400)
    assert d["mensile"][0] == pytest.approx(0.05) and any("50 l/s" in a for a in d["avvisi"])
    d = deflusso.deflusso_ecologico(0.2, 20.0, "Emilia-Romagna", affluente_po=True, quota_media_m=900)
    assert d["mensile"][0] == pytest.approx(0.1)
    # c. 4: Taro oltre 1.830 km² e Po al 10 %
    assert deflusso.deflusso_ecologico(30.0, 2000.0, "Emilia-Romagna", corso="Fiume Taro")["mensile"][0] == 1.33
    assert deflusso.deflusso_ecologico(1500.0, 70000.0, "Emilia-Romagna", corso="Po")["mensile"][0] == pytest.approx(150)


# --------------------------------------------------------------------------------------------------------- energia

def test_energia_curva_costante_a_mano():
    """Curva piatta 2 m³/s, DE 0,5, H 10 m, η 0,8: Q_disp = 1,5 tutto l'anno = Q_progetto.
    P = 0,8·9,81·1,5·10 = 117,72 kW; E = 117,72·8760 h = 1.031,2272 MWh; P_conc = 9,81·1,5·10 = 147,15 kW."""
    e = energia.energia([2.0] * 37, 0.5, 10.0)
    assert e["q_progetto"] == pytest.approx(1.5)
    assert e["potenza_kw"] == pytest.approx(117.72)
    assert e["energia_mwh"] == pytest.approx(1031.2272)
    assert e["potenza_concessione_kw"] == pytest.approx(147.15)
    assert e["ore_equivalenti"] == pytest.approx(8760)
    assert sum(e["mensile_mwh"]) == pytest.approx(e["energia_mwh"])
    assert e["mensile_mwh"][0] == pytest.approx(1031.2272 * 31 / 365)


def test_energia_curva_a_gradini_a_mano():
    """Curva: 4 m³/s per i giorni ≤ 120, poi 1 m³/s fino al 200 (interpolata fra 120 e 130), poi 0,1.
    Con DE 0 e Q_progetto dato = 4: minimo tecnico 0,6 → la coda a 0,1 non produce."""
    curva = [4.0 if d <= 120 else (1.0 if d <= 200 else 0.1) for d in GIORNI_DURATA]
    e = energia.energia(curva, None, 5.0, q_progetto=4.0, rendimento=1.0)
    giorni = energia.curva_giornaliera(curva)
    # a mano: giorni 1–120 a 4; 121–129 interpolati da 4 a 1 (4 − 0,3·k); 130–200 a 1;
    # 201–209 da 1 verso 0,1 (1 − 0,09·k): turbinano solo quelli ≥ 0,6 (k ≤ 4); dal 210 in poi 0,1 < 0,6
    q = 120 * 4 + sum(4 - 0.3 * k for k in range(1, 10)) + 71 * 1 + sum(1 - 0.09 * k for k in range(1, 5))
    assert giorni[0] == 4.0 and giorni[364] == pytest.approx(0.1)
    assert e["q_media_derivata"] == pytest.approx(q / 365)
    assert e["energia_mwh"] == pytest.approx(9.81 * 5.0 * 24 * q / 1000)
    assert e["potenza_kw"] == pytest.approx(9.81 * 4 * 5)
    assert e["giorni_funzionamento"] == 120 + 9 + 71 + 4


def test_energia_q_progetto_e_mensile():
    e = energia.energia(CURVA, [0.1] * 12, 20.0, mensili=MENSILI)
    q120 = (366 - 120) / 100 - 0.1
    assert e["q_progetto"] == pytest.approx(q120)
    assert e["q_minimo_tecnico"] == pytest.approx(0.15 * q120)
    assert sum(e["mensile_mwh"]) == pytest.approx(e["energia_mwh"])
    assert e["mensile_mwh"][0] < e["mensile_mwh"][11]          # gennaio più povero di dicembre con queste medie


def test_rio_di_testata_cella_oltre_il_raggio(archivi):
    """(19/12/2026, Rio Rosta a Bardi) nessuna cella EFAS entro 3 km e nessun RiverATLAS: si cerca fino a 10 km e si
    scala per area, con l'avviso dell'aggancio incerto."""
    q = q_nodo(10.20, 45.0, 20.0, archivi)                   # la cella da 100 km² sta a ~5,5 km
    assert q["fonte"] == "efas" and q["cella"]["area_ups_km2"] == 100.0
    assert q["q_media"] == pytest.approx(9.0 * 20 / 100)
    assert any("aggancio incerto" in a and "5,5 km" in a.replace(".", ",") for a in q["avvisi"])
    assert q_nodo(10.40, 45.0, 20.0, archivi) is None        # oltre 10 km: ancora niente
