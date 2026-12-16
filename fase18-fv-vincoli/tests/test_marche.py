"""Marche (16/12/2026): ulteriori aree idonee della legge approvata il 15/12/2026 (PdL 73/2026, non ancora sul BUR).

Regole `mar_` di `regole_idonee.toml` e condizione nuova per elenco di comuni (`{ comuni = "mar_acic" }`, aree di crisi
industriale complessa dagli elenchi del MIMIT). Nessuno strato nuovo: bastano gli esiti degli strati nazionali.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fv_vincoli import idonee  # noqa: E402

FABRIANO, TERRE_ROVERESCHE, ANCONA, FERMO = "042017", "041070", "042002", "109006"

# terreno NON agricolo nella carta dell'uso del suolo, lontano da beni tutelati, aree protette, Natura 2000 e UNESCO
BASE = [{"strato": "uso_suolo_agricolo", "esito": "nessuna", "quota": 0.0, "distanza_m": 300.0, "fonte": "ISPRA"},
        {"strato": "paesaggio_136", "esito": "nessuna", "distanza_m": 3000.0,
         "fasce": [{"m": 500, "tipi": None, "quota": 0.0}]},
        {"strato": "natura2000", "esito": "nessuna", "distanza_m": 5000.0},
        {"strato": "aree_protette", "esito": "nessuna", "distanza_m": 5000.0},
        {"strato": "unesco", "esito": "nessuna", "distanza_m": 5000.0}]


def _ctx(**k):
    return {"regione": "Marche", "potenza_kwp": 900, "comune_istat": FABRIANO, **k}


def _criterio(r, id_):
    return next(x for x in r["criteri"] if x["id"] == id_)


def _regole_vigenti(tmp_path) -> Path:
    """Copia delle regole con le regole marchigiane «vigenti» (come saranno dopo la pubblicazione sul BUR)."""
    t = idonee.REGOLE.read_text(encoding="utf-8")
    t = re.sub(r'(id = "mar_[^"]+"(?:\n(?!\[\[regola\]\]).*)*?\nstato = )"incerta"', r'\1"vigente"', t)
    p = tmp_path / "regole.toml"
    p.write_text(t, encoding="utf-8")
    return p


def test_regole_marche_caricate():
    d = idonee.carica_regole()
    ids = {r["id"] for r in d["regola"] if r["ambito"] == "Marche"}
    assert {"mar_2a_crisi_complessa", "mar_2f_cave", "mar_1_2bis_sau", "mar_2_altre", "mar_5_transitorie"} <= ids
    acic = d["comuni"]["mar_acic"]
    # 56 + 40 + 42 comuni degli elenchi del MIMIT: con le fusioni 134 codici pieni e Terre Roveresche in parte
    assert len(acic["codici"]) == 134 and acic["parziali"] == [TERRE_ROVERESCHE]
    assert FABRIANO in acic["codici"] and FERMO in acic["codici"] and ANCONA not in acic["codici"]


def test_crisi_complessa_finche_non_e_sul_bur_da_verificare():
    r = idonee.classifica(BASE, _ctx())
    c = _criterio(r, "mar_2a_crisi_complessa")
    assert c["copertura"] == "intera" and c["stato"] == "incerta" and c["livello"] == "dubbia"
    assert "Fabriano" not in c["misura"] and "aree di crisi industriale complessa" in c["misura"]
    assert c["fonte_dati"] == "elenchi dei comuni del MIMIT" and c["fonte_ufficiale"]
    assert r["classe"] == "da_verificare"
    assert any("mimit.gov.it" in f["url"] for f in r["fonti"])


def test_crisi_complessa_vigente_idonea_da_confermare(tmp_path):
    r = idonee.classifica(BASE, _ctx(), percorso_regole=_regole_vigenti(tmp_path))
    c = _criterio(r, "mar_2a_crisi_complessa")
    assert c["livello"] == "da_confermare" and r["classe"] == "idonea_da_confermare"
    # il PPAR non è un dato aperto: resta tra i limiti da controllare
    assert any("PPAR" in t for t in c["limiti"])
    # le aree idonee regionali non tolgono il divieto del FV a terra in zona agricola (qui il terreno non è agricolo)
    assert not c["eccezione_agricola"]


def test_crisi_complessa_su_terreno_agricolo_da_verificare(tmp_path):
    base = [dict(x) for x in BASE]
    base[0] = {"strato": "uso_suolo_agricolo", "esito": "interferenza", "quota": 1.0, "distanza_m": 0.0, "fonte": "ISPRA"}
    r = idonee.classifica(base, _ctx(), percorso_regole=_regole_vigenti(tmp_path))
    c = _criterio(r, "mar_2a_crisi_complessa")
    assert c["livello"] == "dubbia" and any("CDU" in t for t in c["limiti"])
    assert r["classe"] != "idonea_da_confermare"


def test_esclusioni_natura2000_e_beni_tutelati(tmp_path):
    regole = _regole_vigenti(tmp_path)
    base = [dict(x) for x in BASE]
    base[2] = {"strato": "natura2000", "esito": "interferenza", "quota": 1.0, "distanza_m": 0.0}
    c = _criterio(idonee.classifica(base, _ctx(), percorso_regole=regole), "mar_2a_crisi_complessa")
    assert c["copertura"] == "esclusa" and "Natura 2000" in c["misura"]
    base = [dict(x) for x in BASE]
    base[1] = {"strato": "paesaggio_136", "esito": "vicino", "distanza_m": 200.0, "quota": 0.0,
               "fasce": [{"m": 500, "tipi": None, "quota": 1.0, "distanza_m": 200.0}]}
    c = _criterio(idonee.classifica(base, _ctx(), percorso_regole=regole), "mar_2a_crisi_complessa")
    assert c["copertura"] == "esclusa" and "11-bis c. 4 lett. m" in c["misura"]


def test_comuni_fuori_parziali_e_ignoti():
    c = _criterio(idonee.classifica(BASE, _ctx(comune_istat=ANCONA)), "mar_2a_crisi_complessa")
    assert c["copertura"] == "nessuna" and "non compreso" in c["misura"]
    c = _criterio(idonee.classifica(BASE, _ctx(comune_istat=TERRE_ROVERESCHE)), "mar_2a_crisi_complessa")
    assert c["copertura"] == "parziale" and "Barchi" in c["misura"]
    c = _criterio(idonee.classifica(BASE, _ctx(comune_istat="")), "mar_2a_crisi_complessa")
    assert c["copertura"] == "ignota"


def test_cave_recuperate_con_controllo_manuale(tmp_path):
    base = BASE + [{"strato": "cave_miniere", "esito": "interferenza", "quota": 1.0, "distanza_m": 0.0, "fonte": "ISPRA"}]
    r = idonee.classifica(base, _ctx(comune_istat=ANCONA), percorso_regole=_regole_vigenti(tmp_path))
    c = _criterio(r, "mar_2f_cave")
    assert c["copertura"] == "intera" and c["livello"] == "dubbia" and "L.R. Marche 71/1997" in c["controllo_manuale"]


def test_soglie_sau_regionali_in_zona_agricola():
    base = [dict(x) for x in BASE]
    base[0] = {"strato": "uso_suolo_agricolo", "esito": "interferenza", "quota": 1.0, "distanza_m": 0.0, "fonte": "ISPRA"}
    r = idonee.classifica(base, _ctx())
    sau = next(i for i in r["informazioni"] if i["id"] == "mar_1_2bis_sau")
    # SAU ISTAT 2020 delle Marche 455.099 ha: 0,8–3 % = 3.641–13.653 ha
    assert "455.099 ha" in sau["misura"] and "3.641–13.653 ha" in sau["misura"] and "comune: " not in sau["misura"]
    assert any(i["id"] == "mar_5_transitorie" for i in r["informazioni"])


def test_fuori_marche_regole_marchigiane_assenti():
    r = idonee.classifica(BASE, {"regione": "Umbria", "potenza_kwp": 900, "comune_istat": "054024"})
    assert not any(c["id"].startswith("mar_") for c in r["criteri"] + r["informazioni"])


def test_elenco_di_comuni_sconosciuto_rifiutato(tmp_path):
    t = idonee.REGOLE.read_text(encoding="utf-8").replace('comuni = "mar_acic" }', 'comuni = "mar_nessuno" }')
    p = tmp_path / "regole.toml"
    p.write_text(t, encoding="utf-8")
    with pytest.raises(ValueError, match="mar_nessuno"):
        idonee.carica_regole(p)


def test_allegato_2_voci_marchigiane():
    from fv_vincoli import allegati as AL
    r = idonee.classifica(BASE, _ctx())
    esito = {"regione": "Marche", "comune_istat": FABRIANO, "esiti": BASE, "idoneita": r}
    ids = {v["id"] for v in AL.verifiche(esito)["voci"]}
    assert {"mar_legge_bur", "mar_ppar", "mar_crisi_cdu"} <= ids and "mar_cave_accertamento" not in ids
    esito_ancona = {**esito, "comune_istat": ANCONA,
                    "idoneita": idonee.classifica(BASE, _ctx(comune_istat=ANCONA))}
    ids = {v["id"] for v in AL.verifiche(esito_ancona)["voci"]}
    assert "mar_legge_bur" in ids and "mar_ppar" not in ids
