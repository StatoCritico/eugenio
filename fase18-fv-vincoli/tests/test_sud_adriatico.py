"""Prove dell'agente sud-adriatico (18/12/2026): Campania (vincolo idrogeologico, reticolo con la fascia di polizia
idraulica, elettrodotti della CTR) su CAMPIONI VERI del Geoportale della Regione Campania (CC BY 4.0, presi il
18/12/2026 da geomaps.regione.campania.it); voci dell'Allegato 2 per Abruzzo, Molise e Campania; legge del Molise."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from shapely.geometry import box

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import allegati as AL, idonee, regioni as RG  # noqa: E402
from fv_vincoli.archivio import cerca, leggi_info  # noqa: E402
from fv_vincoli.regioni import campania as CAM  # noqa: E402

CAMPIONI = QUI / "campioni"


def campione(nome: str) -> dict:
    return json.loads((CAMPIONI / nome).read_text(encoding="utf-8"))


class ServizioFinto:
    """Risponde alle richieste `query` di un MapServer con il campione vero: identificativi e feature per objectIds."""

    def __init__(self, risposta: dict, rifiuta_oltre: int | None = None):
        self.risposta = risposta
        self.rifiuta_oltre = rifiuta_oltre
        self.richieste = []

    def get(self, url, params=None):
        params = params or {}
        self.richieste.append((url, dict(params)))
        if params.get("returnIdsOnly"):
            ids = [f["attributes"].get("OBJECTID") or f["attributes"].get("objectid") for f in self.risposta["features"]]
            return _Risposta({"objectIdFieldName": "OBJECTID", "objectIds": ids})
        chiesti = {int(x) for x in str(params.get("objectIds", "")).split(",") if x}
        if self.rifiuta_oltre and len(chiesti) > self.rifiuta_oltre:
            return _Risposta({"error": {"code": 400, "message": "Unable to complete operation."}})
        fs = [f for f in self.risposta["features"]
              if (f["attributes"].get("OBJECTID") or f["attributes"].get("objectid")) in chiesti]
        return _Risposta({**self.risposta, "features": fs})


class _Risposta:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        return None

    def json(self):
        return self.d


@pytest.fixture(autouse=True)
def senza_attese(monkeypatch):
    monkeypatch.setattr(RG.time, "sleep", lambda *_a: None)


# ------------------------------------------------------------------------------------------------ registro
def test_registro_campania():
    per_id = {s["id"]: s for s in FV.registro()}
    miei = [s for s in per_id.values() if s["modulo"] == "regioni.campania"]
    assert {s["id"] for s in miei} == {"cam_vincolo_idrogeologico", "cam_reticolo_polizia_idraulica", "cam_ctr_elettrodotti"}
    for s in miei:
        assert s["regione"] == s["copertura"] == "Campania"
        assert s["licenza"] == "CC BY 4.0" and s["mostrabile"] is True and s["origine_effetto"] == "legge"
        assert s["url"].startswith("https://geomaps.regione.campania.it/")
    assert per_id["cam_vincolo_idrogeologico"]["sostituisce"] == ["vincolo_idrogeologico"]
    r = per_id["cam_reticolo_polizia_idraulica"]
    assert r["sostituisce"] == ["reticolo_polizia_idraulica"] and r["fascia_m"] == 10 and r["effetto"] == "esclude"
    e = per_id["cam_ctr_elettrodotti"]
    assert e["effetto"] == "segnala" and e["gruppo"] == "rete" and not e["sostituisce"]
    assert FV.modulo("regioni.campania") is CAM


# ------------------------------------------------------------------------------------------------ scarico (campioni veri)
def test_geometrie_esri_dei_campioni_veri():
    v = campione("campania_vincolo_idrogeologico.json")
    r = campione("campania_reticolo.json")
    c = campione("campania_ctr_elettrodotti.json")
    assert v["geometryType"] == "esriGeometryPolygon" and v["spatialReference"]["wkid"] == 4326
    assert r["geometryType"] == c["geometryType"] == "esriGeometryPolyline"
    gv = [CAM.geometria_esri(f["geometry"]) for f in v["features"]]
    assert all(g.geom_type in ("Polygon", "MultiPolygon") and g.is_valid for g in gv)
    assert all(13.7 < g.centroid.x < 15.9 and 39.9 < g.centroid.y < 41.6 for g in gv)
    gr = [CAM.geometria_esri(f["geometry"]) for f in r["features"]]
    assert all(g.geom_type in ("LineString", "MultiLineString") and g.length > 0 for g in gr)
    assert CAM.geometria_esri({}) is None and CAM.geometria_esri({"paths": [[[14.7, 41.0]]]}) is None


def test_righe_reticolo_nomi_e_tagli():
    fs = [(CAM.geometria_esri(f["geometry"]), f["attributes"]) for f in campione("campania_reticolo.json")["features"]]
    righe = CAM.righe_reticolo(fs)
    nomi = {n for _g, n, _t, _a in righe}
    assert "FOSSO CERRETELLO" in nomi and "corso d'acqua A2617" in nomi       # etichetta, altrimenti il codice
    assert all(t == "corso_d_acqua" for _g, _n, t, _a in righe)
    for g, *_r in righe:                                                     # nessun pezzo oltre una cella di 0,05°
        x0, y0, x1, y1 = g.bounds
        assert x1 - x0 <= CAM.PASSO_LINEE + 1e-9 and y1 - y0 <= CAM.PASSO_LINEE + 1e-9
    lungo = next(g for g, a in fs if a["NOME"] == "FOSSO CERRETELLO")
    pezzi = [g for g, n, _t, _a in righe if n == "FOSSO CERRETELLO"]
    assert abs(sum(p.length for p in pezzi) - lungo.length) < 1e-9


def test_righe_elettrodotti_solo_i_codici_delle_linee():
    d = campione("campania_ctr_elettrodotti.json")
    fs = [(CAM.geometria_esri(f["geometry"]), f["attributes"]) for f in d["features"]]
    fs.append((fs[0][0], {"tipo": "22230000", "descr": "Binario a scart. Ordinario"}))    # altro codice CTR: fuori
    righe = CAM.righe_elettrodotti(fs)
    assert len({id(r) for r in righe}) == len(righe) and righe
    assert {t for _g, _n, t, _a in righe} == {"linea_elettrica_aerea"}
    assert all(n == "Linea elettrica aerea nuda" and a["codice_ctr"] == "25130000" for _g, n, _t, a in righe)
    assert "tipo IN ('25130000','25130200')" == CAM.FONTI["cam_ctr_elettrodotti"][1]


def test_feature_arcgis_a_blocchi_che_si_dividono():
    s = ServizioFinto(campione("campania_vincolo_idrogeologico.json"), rifiuta_oltre=1)
    out = CAM.feature_arcgis("https://esempio/MapServer/17", s, blocco=4, bbox=(14.24, 40.53, 14.26, 40.55))
    assert len(out) == 4 and all(g.geom_type in ("Polygon", "MultiPolygon") for g, _a in out)
    ids = next(p for _u, p in s.richieste if p.get("returnIdsOnly"))
    assert ids["geometry"].startswith("14.240000,40.530000") and ids["inSR"] == 4326
    assert all(p.get("outSR") == 4326 for _u, p in s.richieste if "objectIds" in p)


@pytest.fixture
def dati(tmp_path, monkeypatch):
    """Archivi costruiti dai campioni veri con lo scarico del modulo (servizio finto che risponde con i campioni)."""
    risposte = {"17": campione("campania_vincolo_idrogeologico.json"), "13": campione("campania_reticolo.json"),
                "3": campione("campania_ctr_elettrodotti.json")}

    class Instradatore:
        def get(self, url, params=None):
            n = url.rstrip("/").split("/")[-2]
            return ServizioFinto(risposte[n]).get(url, params)

    monkeypatch.setattr(CAM, "client", lambda *_a, **_k: Instradatore())
    esito = CAM.scarica(tmp_path)
    assert esito == {"cam_vincolo_idrogeologico": esito["cam_vincolo_idrogeologico"],
                     "cam_reticolo_polizia_idraulica": esito["cam_reticolo_polizia_idraulica"],
                     "cam_ctr_elettrodotti": esito["cam_ctr_elettrodotti"]}
    assert all(isinstance(v, int) and v > 0 for v in esito.values()), esito
    return tmp_path


def test_archivi_dai_campioni(dati):
    info = leggi_info(dati / "cam_reticolo_polizia_idraulica.sqlite")
    assert info["licenza"] == "CC BY 4.0" and info["regione"] == "Campania" and info["mostrabile"] == "true"
    assert "Cartografia_Tematica/MapServer/13" in info["servizio"]
    el = cerca(dati / "cam_ctr_elettrodotti.sqlite", (14.69, 40.99, 14.73, 41.03))
    assert len(el) >= 3 and all(t == "linea_elettrica_aerea" for _g, _n, t, _a in el)


def _vicino_al_fiume(dati, metri_gradi: float):
    g, *_r = next(x for x in cerca(dati / "cam_reticolo_polizia_idraulica.sqlite", (14.6, 40.9, 14.8, 41.1))
                  if x[1] == "FOSSO CERRETELLO")
    p = g.interpolate(0.5, normalized=True)
    return box(p.x + metri_gradi, p.y - 0.0004, p.x + metri_gradi + 0.0008, p.y + 0.0004)


def test_fascia_di_polizia_idraulica(dati):
    ctx = {"dati": dati, "regione": "Campania"}
    sopra = {e["strato"]: e for e in CAM.valuta(_vicino_al_fiume(dati, -0.0004), ctx)}
    r = sopra["cam_reticolo_polizia_idraulica"]
    assert r["esito"] == "interferenza" and 0 < r["quota"] < 1 and "R.D. 523/1904" in r["norma"]
    assert "dall'asse" in r["nota"] and r["letture"]["norma"]["effetto"] == "esclude" and r["mostrabile"] is True
    # a ~5 m dall'asse (0,00006° di longitudine ≈ 5 m): fuori dal fiume ma dentro la fascia di 10 m
    vicino = {e["strato"]: e for e in CAM.valuta(_vicino_al_fiume(dati, 0.00006), ctx)}
    v = vicino["cam_reticolo_polizia_idraulica"]
    assert v["esito"] in ("fascia", "interferenza") and v["area_m2"] > 0


def test_sostituzione_e_fuori_regione(dati):
    t = _vicino_al_fiume(dati, -0.0004)
    strati = [s for s in FV.registro() if s["id"] in ("vincolo_idrogeologico", "cam_vincolo_idrogeologico")]
    esiti = CAM.valuta(t, {"dati": dati, "regione": "Campania"}) + [
        {"strato": "vincolo_idrogeologico", "nome": "naz", "esito": "non_disponibile", "quota": 0.0}]
    out = RG.applica(esiti, strati, {"regione": "Campania"})
    ids = [e["strato"] for e in out]
    assert "vincolo_idrogeologico" not in ids and "cam_vincolo_idrogeologico" in ids
    cam_v = next(e for e in out if e["strato"] == "cam_vincolo_idrogeologico")
    assert cam_v["sostituisce"] == ["vincolo_idrogeologico"] and "prevale" in cam_v["nota"]
    # in Molise gli strati della Campania non compaiono
    fuori = CAM.valuta(t, {"dati": dati, "regione": "Molise"})
    assert all(e["esito"] == "nessuna" and e["pertinente"] is False for e in fuori)
    assert RG.applica(fuori, strati, {"regione": "Molise"}) == []


def test_vincolo_idrogeologico_dal_campione(dati):
    g, *_r = cerca(dati / "cam_vincolo_idrogeologico.sqlite", (14.24, 40.53, 14.26, 40.55))[0]
    p = g.representative_point()
    e = next(x for x in CAM.valuta(box(p.x - 1e-5, p.y - 1e-5, p.x + 1e-5, p.y + 1e-5), {"dati": dati, "regione": "Campania"})
             if x["strato"] == "cam_vincolo_idrogeologico")
    assert e["esito"] == "interferenza" and e["effetto"] == "condiziona" and "probatorio" in e["nota"]


def test_archivi_mancanti_non_disponibili(tmp_path):
    out = CAM.valuta(box(14.70, 41.00, 14.701, 41.001), {"dati": tmp_path, "regione": "Campania"})
    assert {e["esito"] for e in out} == {"non_disponibile"}


# ------------------------------------------------------------------------------------------------ allegati e regole
def _voci(regione: str) -> set[str]:
    d = AL.testi()
    return {v["id"] for v in d["verifica"] if regione in (v.get("regioni") or [])}


def test_allegato2_abruzzo_molise_campania():
    assert {"abr_geoportale_nc", "abr_tratturi", "abr_vincolo_idrogeologico", "abr_siti_contaminati"} <= _voci("Abruzzo")
    assert {"mol_tratturi", "mol_ptpaav", "mol_vincolo_idrogeologico", "mol_cartografia_idonee",
            "mol_siti_contaminati"} <= _voci("Molise")
    assert {"cam_ppr", "cam_siti_contaminati"} <= _voci("Campania")
    d = {v["id"]: v for v in AL.testi()["verifica"]}
    assert "CC BY-NC 3.0" in d["abr_geoportale_nc"]["motivo"]
    assert d["abr_vincolo_idrogeologico"]["strati"] == ["vincolo_idrogeologico"]
    cats = AL.testi()["categorie"]
    assert all(d[k]["categoria"] in cats for k in d if k[:4] in ("abr_", "mol_", "cam_"))


def test_molise_legge_in_vigore():
    testo, specifico = AL.testo_regione("Molise")
    assert specifico and "L.R. 24/11/2026 n. 14" in testo["legge_aree_idonee"]
    assert testo["stato_legge"].lower().startswith("in vigore")
    r = next(x for x in idonee.carica_regole()["regola"] if x["id"] == "mol_lr14_informa")
    assert r["ambito"] == "Molise" and r["tipo"] == "informa" and r["stato"] == "vigente"
