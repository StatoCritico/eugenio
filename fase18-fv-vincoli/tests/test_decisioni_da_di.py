"""Prove delle decisioni di Paolo del 02/12/2026 (12:14–12:23) sulla classificazione legge/decisione, DA–DI: aree PAI
con il minimo di legge «condiziona», PS267 diviso per zona, fasce stradali, parchi, UCP della Puglia senza misure
specifiche, note del mosaico PTPR e del bosco, soglie della 4.4.1 parte seconda per sito. Senza rete (campioni sintetici)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fv_vincoli as FV  # noqa: E402
from fv_vincoli import analisi as FA, archivio as FR  # noqa: E402
from fv_vincoli.regioni import emilia_romagna as E, puglia as PUG  # noqa: E402

REG = {s["id"]: s for s in FV.registro()}
T_ER = box(12.500, 44.020, 12.506, 44.024)                 # Rimini
T_PUG = box(16.5194, 40.8486, 16.5230, 40.8508)            # Altamura
# 04/12/2026 (Paolo, dopo il confronto con le relazioni AUSL): le P3 delle alluvioni non escludono più, condizionano per
# legge in tutte e due le letture; restano escluse per decisione solo le frane P3–P4
PAI_P4_P3 = ("frane_pai_p4", "frane_pai_p3", "er_frane_p4", "er_frane_p3")
PAI_ALTRI = ("alluvioni_p3", "er_alluvioni_p3", "er_alluvioni_pgra3_p3", "pug_pai_alluvioni_ap",
             "frane_pai_p2", "frane_pai_aa", "frane_pai_p1", "alluvioni_p2", "alluvioni_p1", "er_alluvioni_p2",
             "er_alluvioni_p1", "er_alluvioni_pgra3_p2", "er_alluvioni_pgra3_p1", "er_frane_p2", "er_frane_p1",
             "pug_pai_alluvioni_mp", "pug_pai_alluvioni_bp")


def _esito(sid, area=1000.0, quota=0.5):
    s = REG[sid]
    return {"strato": sid, "nome": s["nome"], "gruppo": s["gruppo"], "effetto": s["effetto"],
            "effetto_prudente": s["effetto_prudente"], "esito": "interferenza", "area_m2": area, "quota": quota,
            "norma": s["norma"], "nota": "", "_geom": box(0, 0, 1, 1)}


# ------------------------------------------------------------------------------------------------ DA, DD: aree PAI
@pytest.mark.parametrize("sid", PAI_P4_P3 + PAI_ALTRI)
def test_aree_pai_minimo_di_legge_condiziona(sid):
    s = REG[sid]
    lg = FV.legge(s)
    assert lg["effetto"] == "condiziona" and "387/2003 art. 12" in lg["norma"] and "studio di compatibilità" in lg["norma"]
    assert not FA.bloccato(s) and s.get("nota_scelta")
    if sid in PAI_P4_P3:          # esclusione predefinita: decisione (effetti decisi restano)
        assert s["origine_effetto"] == "decisione" and s["effetto"] == s["effetto_prudente"] == "esclude"
    else:                         # «condiziona» per legge, anche P1 (DD)
        assert s["origine_effetto"] == "legge" and s["effetto"] == "condiziona"


def test_pai_p4_abbassata_fino_a_condiziona_con_la_nota():
    es, righe = FA.applica_scelte([_esito("frane_pai_p4")], REG, {"frane_pai_p4": "segnala"})
    r = righe[0]
    assert r["applicato"] == {"norma": "condiziona", "prudente": "condiziona"} and r["avviso"]
    assert "studio di compatibilità" in r["nota_scelta"] and r["nota_scelta"] in es[0]["nota"]
    es, righe = FA.applica_scelte([_esito("frane_pai_p4")], REG, {"rischi": "condiziona"})
    assert righe[0]["avviso"] == "" and righe[0]["nota_scelta"]
    # più severa: nessuna nota (P2 prudente esclude già; norma da condiziona a esclude)
    es, righe = FA.applica_scelte([_esito("frane_pai_p2")], REG, {"frane_pai_p2": "esclude"})
    assert righe[0]["nota_scelta"] == "" and "studio" not in es[0]["nota"]
    # P1 non scende a «segnala» (DD)
    _es, righe = FA.applica_scelte([_esito("frane_pai_p1")], REG, {"frane_pai_p1": "segnala"})
    assert righe[0]["applicato"]["norma"] == "condiziona" and righe[0]["avviso"].startswith("scelta ignorata")


# ------------------------------------------------------------------------------------------------ DB: PS267 per zona
def test_ps267_diviso_per_zona():
    assert "er_ps267" not in REG
    z1, z2 = REG["er_ps267_z1"], REG["er_ps267_z2"]
    assert FA.bloccato(z1) and FV.legge(z1)["effetto"] == "esclude"
    assert not FA.bloccato(z2) and FV.legge(z2) == {"origine": "decisione", "effetto": "condiziona",
                                                    "norma": z2["norma_effetto"]}
    assert z2["effetto"] == z2["effetto_prudente"] == "esclude" and "studio di compatibilità" in z2["nota_scelta"]
    assert E.zona_ps267("PS267 Zona 1") == "1" and E.zona_ps267("PS267 Zona 2") == "2"
    assert E.zona_ps267("PS267") == "1" and E.zona_ps267(None) == "1"          # non riconosciuta: zona 1 (prudenza)
    assert FA.ALIAS_STRATI["er_ps267"] == ("er_ps267_z1", "er_ps267_z2")
    assert E._scelti(["er_ps267"]) == ["er_ps267_z1", "er_ps267_z2"]


def test_ps267_alias_nei_collegamenti_e_scelte():
    eu = FA.effetti_validi({"er_ps267": "condiziona"}, FV.registro())
    assert eu == {"er_ps267_z1": "condiziona", "er_ps267_z2": "condiziona"}
    es, righe = FA.applica_scelte([_esito("er_ps267_z1"), _esito("er_ps267_z2")], REG, eu)
    r1, r2 = righe
    assert r1["applicato"]["norma"] == "esclude" and r1["avviso"].startswith("scelta ignorata") and r1["nota_scelta"] == ""
    assert r2["applicato"]["norma"] == "condiziona" and r2["avviso"] == "" and "zona 2" in r2["nota_scelta"]


def test_ripartisci_ps267_senza_rete(tmp_path):
    FR.scrivi_archivio(tmp_path / "er_ps267.sqlite", {"id": "er_ps267", "data_costruzione": "2026-12-01"}, [
        (box(12.50, 44.02, 12.51, 44.03), "PS267 Zona 1 (PAI Marecchia-Conca)", "PS267 Zona 1",
         {"pai_leg": "PS267 Zona 1", "articolo": "ART.14"}),
        (box(12.51, 44.02, 12.52, 44.03), "PS267 Zona 2 (PAI Marecchia-Conca)", "PS267 Zona 2",
         {"pai_leg": "PS267 Zona 2", "articolo": "ART.16"}),
        (box(12.52, 44.02, 12.53, 44.03), "PS267 Zona 2 (PAI Reno)", "PS267 Zona 2", {"pai_leg": "PS267 Zona 2"})])
    assert E.ripartisci_ps267(tmp_path) == {"er_ps267_z1": 1, "er_ps267_z2": 2}
    info = FR.leggi_info(tmp_path / "er_ps267_z2.sqlite")
    assert info["id"] == "er_ps267_z2" and "er_ps267.sqlite del 2026-12-01" in info["ripartito_da"]
    assert [t for _g, _n, t, _a in FR.cerca(tmp_path / "er_ps267_z1.sqlite", (12, 44, 13, 45))] == ["PS267 Zona 1"]
    assert E.main(["ripartisci-ps267", "--dest", str(tmp_path)]) == 0
    with pytest.raises(FileNotFoundError):
        E.ripartisci_ps267(tmp_path / "vuota")


# ------------------------------------------------------------------------------------------------ DC, DE: note
def test_fasce_stradali_ridotte_con_la_nota():
    s = REG["er_dbtr_strade"]
    assert FV.legge(s)["effetto"] == "condiziona" and s["origine_effetto"] == "decisione" and not FA.bloccato(s)
    _es, righe = FA.applica_scelte([_esito("er_dbtr_strade")], REG, {"er_dbtr_strade": "segnala"})
    r = righe[0]
    assert r["applicato"]["norma"] == "condiziona" and r["avviso"]
    assert r["nota_scelta"].startswith("Fascia di rispetto stradale ridotta dall'analista: verificare il confine stradale")
    assert "artt. 26 e 28 del Regolamento del Codice della strada" in r["nota_scelta"]


def test_parchi_abbassati_con_la_nota_della_zona_a():
    _es, righe = FA.applica_scelte([_esito("aree_protette")], REG, {"ambiente": "condiziona"})
    assert "zona A (riserva integrale)" in righe[0]["nota_scelta"] and "piano del parco" in righe[0]["nota_scelta"]


# ------------------------------------------------------------------------------------------------ DF: UCP Puglia
def test_ucp_senza_misure_specifiche_condiziona_per_legge():
    s = REG["pug_pptr_ucp_segnala"]
    assert (s["effetto"], s["effetto_prudente"], s["origine_effetto"]) == ("condiziona", "condiziona", "legge")
    assert FV.legge(s)["effetto"] == "condiziona" and "art. 89" in FV.legge(s)["norma"]
    _es, righe = FA.applica_scelte([_esito("pug_pptr_ucp_segnala")], REG, {"paesaggio": "segnala"})
    assert righe[0]["applicato"]["prudente"] == "condiziona" and righe[0]["avviso"].startswith("scelta ignorata")


# ------------------------------------------------------------------------------------------------ DG, DH: note sempre
def test_note_mosaico_ptpr_e_bosco(tmp_path):
    FR.scrivi_archivio(tmp_path / "er_tutele_ptpr.sqlite", {"id": "er_tutele_ptpr"},
                       [(box(12.501, 44.021, 12.503, 44.023), "PTPR/PTCP zone di particolare interesse", "art. 19", {})])
    FR.scrivi_archivio(tmp_path / "er_uso_suolo_bosco.sqlite", {"id": "er_uso_suolo_bosco"},
                       [(box(12.503, 44.021, 12.504, 44.022), "Boschi", "boschi", {})])
    es = {e["strato"]: e for e in E.valuta(T_ER, {"dati": tmp_path, "regione": "Emilia-Romagna", "dbtr_dal_vivo": False})}
    assert "PTCP (o PTAV) e del PUG" in es["er_tutele_ptpr"]["nota"]
    assert "D.Lgs. 34/2018" in es["er_uso_suolo_bosco"]["nota"] and "compensazione (art. 8)" in es["er_uso_suolo_bosco"]["nota"]
    assert FV.legge(REG["er_tutele_ptpr"])["effetto"] == "condiziona"
    assert FV.legge(REG["er_uso_suolo_bosco"])["effetto"] == FV.legge(REG["uso_suolo_bosco"])["effetto"] == "segnala"


# ------------------------------------------------------------------------------------------------ DI: soglie 4.4.1
@pytest.mark.parametrize("contesto, nome, kw", [
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Murgia Alta", 200),        # SIC L
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Murgia di Sud Est", 200),  # SIC M
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Bosco Difesa Grande", 3),  # SIC C
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Foresta Umbra", 0),        # SIC P: solo edifici
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Testa del Gargano", 0),    # SIC E
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Le Cesine", 0),            # SIC F, ZPS B
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Isola di S. Andrea", 3),   # SIC B e ZPS E: la più bassa
    ("siti_rilevanza_naturalistica", "Siti di rilevanza naturalistica: Sito ignoto", 0),          # non riconosciuto
    ("rispetto_parchi", "Aree di rispetto dei parchi: Terra delle Gravine", 3),                   # G
    ("rispetto_parchi", "Aree di rispetto dei parchi: Medio Fortore", 3),                         # F
    ("rispetto_parchi", "Aree di rispetto dei parchi: Lama Balice", 0),                           # D: solo edifici
    ("rispetto_parchi", "Aree di rispetto dei parchi: Bosco Incoronata", 0),                      # H
    ("coni_visuali", "Coni visuali: Castel del Monte", 3),                                        # fascia A (la più severa)
    ("paesaggi_rurali", "Paesaggi rurali", 0), ("versanti", "Versanti", 0), ("rispetto_boschi", "x", 0),
])
def test_soglie_441_per_sito(contesto, nome, kw):
    assert PUG.soglia_ucp_kw(contesto, nome) == kw


def _esclude(dati, potenza):
    return next(x for x in PUG.valuta(T_PUG, {"dati": dati, "regione": "Puglia", "potenza_kwp": potenza})
                if x["strato"] == "pug_pptr_ucp_esclude")


def test_soglia_per_sito_nella_valutazione(tmp_path):
    attr = PUG.attributi_ucp("Siti di rilevanza naturalistica")
    FR.scrivi_archivio(tmp_path / "pug_pptr_ucp_esclude.sqlite", {"id": "pug_pptr_ucp_esclude"},
                       [(T_PUG, "Siti di rilevanza naturalistica: Murgia Alta", "UCP – Siti di rilevanza naturalistica", attr)])
    e = _esclude(tmp_path, 150)
    assert e["letture"]["norma"]["effetto"] == "condiziona" and "piano di miglioramento aziendale" in e["nota"]
    assert _esclude(tmp_path, 250)["letture"]["norma"]["effetto"] == "esclude"
    FR.scrivi_archivio(tmp_path / "pug_pptr_ucp_esclude.sqlite", {"id": "pug_pptr_ucp_esclude"},
                       [(T_PUG, "Siti di rilevanza naturalistica: Foresta Umbra", "UCP – Siti di rilevanza naturalistica", attr)])
    e = _esclude(tmp_path, 3)                    # Foresta Umbra: solo FV sugli edifici, nessuna eccezione
    assert e["letture"]["norma"]["effetto"] == "esclude" and "Sotto la soglia della 4.4.1 per" not in e["nota"]
