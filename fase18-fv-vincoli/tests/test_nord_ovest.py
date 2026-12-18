"""Prove dei moduli regionali di Piemonte e Liguria (18/12/2026, agente nord-ovest) su CAMPIONI VERI presi il 18/12/2026
dai servizi ufficiali (tutti CC BY 4.0, quindi con i valori veri):

  pie_p2_rest_21_*.json   ArcGIS REST dell'ARPA Piemonte, tav. P2 del Ppr, strato 21 (alberi monumentali, multipunti)
  pie_ppr_1497_linee.zip  zip originale «Bene_ex_L_1497_39_linee.zip» di www.datigeo-piem-download.it
  pie_asco.zip            4 record veri dello shapefile ASCO (2 attivi con coordinate, 1 attivo senza, 1 concluso)
  pie_bdtre_el_idr.json   risposta del WFS bdtre_idro (MapServer) ridotta a 6 tratti di tutti i tipi
  lig_wfs.json            risposte del GeoServer della Regione Liguria (siti da bonificare, PTCP, cave), poche feature
Nessuna rete."""
from __future__ import annotations

import copy
import json
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import allegati as AL, idonee  # noqa: E402
from fv_vincoli import regioni as RG  # noqa: E402

CAMPIONI = QUI / "campioni"
pyogrio = pytest.importorskip("pyogrio")
from fv_vincoli.regioni import liguria as LIG, piemonte as PIE  # noqa: E402


class _Risposta:
    def __init__(self, d):
        self._d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self._d


class _ClientREST:
    """Client finto per lo strato 21 della tav. P2: prima gli identificativi, poi le feature."""
    def get(self, url, params=None):
        if params.get("returnIdsOnly") == "true":
            return _Risposta(json.loads((CAMPIONI / "pie_p2_rest_21_ids.json").read_text()))
        return _Risposta(json.loads((CAMPIONI / "pie_p2_rest_21_alberi.json").read_text()))


# ------------------------------------------------------------------------------------------------ Piemonte
def test_rest_multipunti_alberi_monumentali():
    fs = PIE.arcgis_geojson(f"{PIE.P2_REST}/21", _ClientREST(), pausa=0)
    assert len(fs) == 2 and fs[0]["geometry"]["type"] == "Point"
    righe = PIE.righe_geojson(fs, "art. 136 – albero monumentale")
    g, nome, tipo, attr = righe[0]
    assert 7 < g.x < 9 and 44 < g.y < 46
    assert nome.startswith("art. 136 – albero monumentale: Dichiarazione") and attr["codice"] == "C023"


def test_geometrie_esri_linee_e_poligoni():
    assert PIE.geometria_esri({"paths": [[[7, 45], [7.1, 45.1]]]})["type"] == "LineString"
    assert PIE.geometria_esri({"paths": [[[7, 45], [7.1, 45.1]], [[8, 45], [8.1, 45]]]})["type"] == "MultiLineString"
    assert PIE.geometria_esri({"rings": [[[7, 45], [7, 45.1], [7.1, 45.1], [7.1, 45], [7, 45]]]})["type"] == "Polygon"
    assert PIE.geometria_esri({}) is None


def test_zip_p2_vero_e_nomi_con_maiuscole_diverse(tmp_path, monkeypatch):
    """Lo zip vero delle linee ex L. 1497/1939 e lo stesso zip con il .dbf in maiuscolo (come quello degli artt.
    138–141): in tutti e due i casi si leggono attributi e sistema di riferimento."""
    from fv_vincoli import scaricatori
    def finto(url, dest, c=None, tentativi=3):
        shutil.copy(sorgente, dest)
        return Path(dest).stat().st_size
    monkeypatch.setattr(scaricatori, "scarica_file", finto)
    sorgente = CAMPIONI / "pie_ppr_1497_linee.zip"
    righe = PIE.righe_zip("PPR/Bene_ex_L_1497_39_linee.zip", "art. 136 – bene ex L. 1497/1939 (linea)", tmp_path / "a")
    assert len(righe) == 4 and all(g.geom_type in ("LineString", "MultiLineString") for g, *_ in righe)
    assert all(6.6 < g.centroid.x < 9.3 for g, *_ in righe)                      # riproiettato in EPSG:4326
    assert "olmi" in " ".join(n for _g, n, _t, _a in righe) and righe[0][3].get("provvedime")
    # stesso zip con «.DBF» e «.PRJ»: shp_da_zip rinomina
    storto = tmp_path / "storto.zip"
    with zipfile.ZipFile(CAMPIONI / "pie_ppr_1497_linee.zip") as z, zipfile.ZipFile(storto, "w") as w:
        for m in z.namelist():
            nome = m.replace(".dbf", ".DBF").replace(".prj", ".PRJ")
            w.writestr(nome, z.read(m))
    sorgente = storto
    righe2 = PIE.righe_zip("PPR/storto.zip", "x", tmp_path / "b")
    assert len(righe2) == 4 and righe2[0][3].get("provvedime") and all(6.6 < g.centroid.x < 9.3 for g, *_ in righe2)


def test_asco_solo_procedimenti_attivi(tmp_path, monkeypatch):
    from fv_vincoli import scaricatori
    monkeypatch.setattr(scaricatori, "scarica_file",
                        lambda url, dest, c=None, tentativi=3: shutil.copy(CAMPIONI / "pie_asco.zip", dest))
    righe, extra = PIE.righe_asco(tmp_path)
    assert extra["punti_totali"] == 3 and extra["punti_attivi"] == 2     # il record senza coordinate non si legge
    assert {r[3]["comune"] for r in righe} == {"Castelnuovo Scrivia", "Arquata Scrivia"}
    assert all(r[2] == "sito_contaminato_attivo" and 8.5 < r[0].x < 9.2 for r in righe)
    assert PIE.attivo_asco({"STATO_PROCEDIMENTO": "ATTIVO"}) and not PIE.attivo_asco({"STATO_PROC": "CONCLUSO"})


def test_reticolo_bdtre_solo_naturale_e_senza_doppioni():
    d = json.loads((CAMPIONI / "pie_bdtre_el_idr.json").read_text())
    visti = set()
    righe = PIE.righe_reticolo_da_features(d["features"], visti)
    assert len(righe) == 3                                       # 3 naturali; via artificiale, fittizio e virtuale
    assert {r[1] for r in righe} >= {"Fiume Po", "Rio Serralunga", "corso d'acqua senza nome (BDTRE)"}
    assert all(7 < r[0].centroid.x < 8.5 and 44.5 < r[0].centroid.y < 45.5 for r in righe)
    assert PIE.righe_reticolo_da_features(d["features"], visti) == []       # tessera vicina: stessi uuid


def test_tessere_si_dividono_al_massimo(monkeypatch):
    chiamate = []
    def finto(c, tn, bb):
        chiamate.append(bb)
        return [{}] * (PIE.MASSIMO_WFS if len(chiamate) == 1 else 3)
    monkeypatch.setattr(PIE, "_wfs_bdtre", finto)
    fs = PIE.features_tessera(None, "el_idr", (0, 0, 100, 100))
    assert len(chiamate) == 5 and len(fs) == 12
    assert len(list(PIE.tessere((0, 0, 25000, 10000), 10000))) == 3


# ------------------------------------------------------------------------------------------------ Liguria
def _lig(monkeypatch):
    d = json.loads((CAMPIONI / "lig_wfs.json").read_text())
    def pagine(url, tn, c, bbox=None, pagina=LIG.PAGINA):
        fs = copy.deepcopy(d.get(tn, {}).get("features") or [])
        if fs:
            yield fs
    monkeypatch.setattr(LIG, "pagine", pagine)
    return d


def test_liguria_ptcp_regimi(monkeypatch):
    _lig(monkeypatch)
    r, _ = LIG.righe_fonte("lig_ptcp_conservazione", c=object())
    assert len(r) == 1 and "ANI CE" in r[0][1] and r[0][0].geom_type in ("Polygon", "MultiPolygon")
    r, _ = LIG.righe_fonte("lig_ptcp_mantenimento", c=object())
    assert len(r) == 1 and "ANI MA" in r[0][1]


def test_liguria_siti_aperti_e_perimetri_dei_soli_siti_aperti(monkeypatch):
    d = _lig(monkeypatch)
    r, _ = LIG.righe_fonte("lig_siti_contaminati", c=object())
    # 3 punti aperti; i due perimetri (GE126, certificato nel servizio, e GE097) non hanno un punto aperto: fuori
    assert len(r) == 3 and all(g.geom_type == "Point" for g, *_ in r)
    assert any("SP034" in n for _g, n, _t, _a in r)
    # con il punto aperto GE097 il suo perimetro entra
    f = copy.deepcopy(d["M2255:L8852"]["features"][0])
    f["properties"]["numordineregionale"] = "GE097"
    d["M2255:L8852"]["features"].append(f)
    monkeypatch.setattr(LIG, "pagine", lambda url, tn, c, bbox=None, pagina=0: iter([copy.deepcopy(d[tn]["features"])] if d.get(tn) else []))
    r2, _ = LIG.righe_fonte("lig_siti_contaminati", c=object())
    assert sum(g.geom_type in ("Polygon", "MultiPolygon") for g, *_ in r2) == 1
    assert not LIG.tieni("lig_siti_contaminati", "L8852", {"sitocertificato": 1})


def test_liguria_cave_in_esercizio(monkeypatch):
    _lig(monkeypatch)
    r, _ = LIG.righe_fonte("lig_cave_esercizio", c=object())
    assert len(r) == 1 and r[0][3]["regime_nor"] == "Ca"           # la cava «inattiva» resta fuori


# ------------------------------------------------------------------------------------------------ registro e regole
def test_registro_nord_ovest():
    strati = {s["id"]: s for s in FV.registro()}
    miei = [s for s in strati.values() if s["modulo"] in ("regioni.piemonte", "regioni.liguria")]
    assert len(miei) == 23
    for s in miei:
        assert s["licenza"] == "CC BY 4.0" and s["mostrabile"] is True and s["regione"] == s["copertura"]
    assert set(PIE.FONTI) | {"pie_siti_contaminati", "pie_reticolo_polizia_idraulica"} == \
        {s["id"] for s in miei if s["modulo"] == "regioni.piemonte"}
    assert set(LIG.FONTI) == {s["id"] for s in miei if s["modulo"] == "regioni.liguria"}
    assert strati["pie_reticolo_polizia_idraulica"]["fascia_m"] == 10
    assert strati["lig_reticolo_polizia_idraulica"]["sostituisce"] == ["reticolo_polizia_idraulica"]


def test_sostituzione_in_piemonte_e_fuori():
    naz = {"id": "paesaggio_136", "nome": "136", "modulo": "strati_paesaggio"}
    reg = {"id": "pie_ppr_136", "nome": "Ppr", "regione": "Piemonte", "sostituisce": ["paesaggio_136"], "modulo": "regioni.piemonte"}
    es = [{"strato": "paesaggio_136", "esito": "interferenza"}, {"strato": "pie_ppr_136", "esito": "nessuna"}]
    dentro = RG.applica(copy.deepcopy(es), [naz, reg], {"regione": "Piemonte"})
    assert [e["strato"] for e in dentro] == ["pie_ppr_136"]
    fuori = RG.applica(copy.deepcopy(es), [naz, reg], {"regione": "Liguria"})
    assert [e["strato"] for e in fuori] == ["paesaggio_136"]


def test_regola_piemonte_asco_100_al_piu_da_confermare():
    d = idonee.carica_regole()
    r = {x["id"]: x for x in d["regola"]}
    assert r["pie_4b_asco_100"]["affidabilita"] == "media" and r["pie_4b_asco_100"]["condizione"]["strato"] == "pie_siti_contaminati"
    for k in ("lig_3a12_crisi", "lig_3a13_cave", "lig_3a14_zls"):
        assert r[k]["ambito"] == "Liguria" and r[k]["affidabilita"] == "media"
    assert "pie_ppr_136" in d["ruoli"]["beni_tutelati"] and "lig_sin" in d["ruoli"]["sin"]
    assert "pie_siti_contaminati" in d["ruoli"]["siti_potenzialmente_inquinati"]
    esiti = [{"strato": "pie_siti_contaminati", "gruppo": "rischi", "effetto": "segnala", "esito": "vicino",
              "distanza_m": 40.0, "quota": 0.0, "fonte": "Regione Piemonte – ASCO", "licenza": "CC BY 4.0",
              "fasce": [{"m": 100.0, "tipi": None, "quota": 1.0, "distanza_m": 40.0}]}]
    out = idonee.classifica(esiti, {"regione": "Piemonte", "comune_istat": "001272", "potenza_kwp": 500})
    c = next(x for x in out["criteri"] if x["id"] == "pie_4b_asco_100")
    assert c["soddisfatto"] is True and out["classe"] != "idonea"


def test_allegato2_liguria_e_valle_d_aosta():
    reg = FV.registro()
    base = {"esiti": [], "regione": "Liguria"}
    v = {x["id"] for x in AL.allegati(base, reg)["verifiche"]["voci"]}
    assert {"lig_vincolo_idrogeologico", "lig_paesaggio", "lig_pai", "lig_legge_regionale"} <= v
    assert "piano_paesaggistico" not in v
    v = {x["id"] for x in AL.allegati({**base, "regione": "Valle d'Aosta"}, reg)["verifiche"]["voci"]}
    assert {"vda_cartografie", "vda_elettrodotti_siti", "piano_paesaggistico"} <= v
