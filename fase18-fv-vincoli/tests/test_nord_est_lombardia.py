"""Prove dell'agente nord-est-lombardia (18/12/2026): Lombardia (reticolo RIRU, carta forestale) e Province autonome
di Trento e di Bolzano, su CAMPIONI VERI presi il 18/12/2026 (tests/campioni/):
  lombardia_riru_campione.zip      pochi tratti dei quattro shapefile del RIRU (Regione Lombardia, CC BY 4.0), tagliati
  lombardia_forestale_*.json       risposte del MapServer della carta forestale (Regione Lombardia, CC BY 4.0)
  trento_siti_bonifica_campione.zip  4 siti dell'anagrafe APPA (Provincia autonoma di Trento, CC0): 2 aperti, 2 chiusi
  bolzano_*_25832.json             risposte dei WFS della Provincia di Bolzano in EPSG:25832 (CC0)
Nessuna rete."""
from __future__ import annotations

import json
import shutil
import sys
import tomllib
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import regioni as R  # noqa: E402

CAMPIONI = QUI / "campioni"
pytest.importorskip("pyogrio")
lom = pytest.importorskip("fv_vincoli.regioni.lombardia")
taa = pytest.importorskip("fv_vincoli.regioni.trentino_alto_adige")

MIEI = ("lom_", "tn_", "bz_")


class _Risposta:
    def __init__(self, dati):
        self.dati = dati

    def raise_for_status(self):
        return None

    def json(self):
        return self.dati


class ClientFinto:
    """Risponde con i campioni veri secondo l'indirizzo e i parametri."""
    def __init__(self, risposte):
        self.risposte = risposte          # lista di (funzione(url, params) -> bool, dati)
        self.chiamate = []

    def get(self, url, params=None):
        self.chiamate.append((url, dict(params or {})))
        for cond, dati in self.risposte:
            if cond(url, params or {}):
                return _Risposta(dati)
        raise AssertionError(f"richiesta inattesa: {url} {params}")


# ------------------------------------------------------------------------------------------------ registro
def test_registro_strati_nuovi():
    strati = [s for s in FV.registro() if s["id"].startswith(MIEI)]
    assert len(strati) == 12
    for s in strati:
        assert FV.modulo(s["modulo"]) is not None
        assert s["licenza"] in ("CC BY 4.0", "CC0 1.0") and s["mostrabile"] is True and s.get("valore_legale")
        if s["id"].startswith("lom_"):
            assert s["regione"] == "Lombardia" and not s.get("provincia")
        else:
            assert s["regione"] == "Trentino-Alto Adige"
            assert s["provincia"] == ("Trento" if s["id"].startswith("tn_") else "Bolzano")
    per_id = {s["id"]: s for s in strati}
    assert per_id["tn_siti_bonifica"]["sostituisce"] == ["siti_bonifica"]
    assert per_id["lom_boschi_carta_forestale"]["sostituisce"] == ["paesaggio_142_boschi"]
    for sid in ("lom_reticolo_polizia_idraulica", "tn_reticolo_polizia_idraulica", "bz_reticolo_polizia_idraulica"):
        assert per_id[sid]["sostituisce"] == ["reticolo_polizia_idraulica"] and per_id[sid]["fascia_m"] == 10


def test_ruoli_e_allegati():
    regole = tomllib.loads((Path(FV.QUI) / "regole_idonee.toml").read_text(encoding="utf-8"))
    assert "tn_siti_bonifica" in regole["ruoli"]["siti_potenzialmente_inquinati"]
    assert {"tn_pup_tutele_paesistiche", "bz_pp_tutele"} <= set(regole["ruoli"]["beni_tutelati"])
    a = tomllib.loads((Path(FV.QUI) / "allegati.toml").read_text(encoding="utf-8"))
    ids = {v["id"] for v in a["verifica"]}
    assert {"lom_dati_nc", "lom_mappa_aree_idonee", "tn_aree_idonee", "bz_siti_contaminati"} <= ids
    taa_ = next(r for r in a["regione"] if r["nome"] == "Trentino-Alto Adige")
    assert taa_["modulo"] == "regioni.trentino_alto_adige"


# ------------------------------------------------------------------------------------------------ province autonome
def _es(sid, esito="nessuna"):
    return {"strato": sid, "esito": esito, "nome": sid}


STRATI = [{"id": "paesaggio_136", "nome": "Art. 136", "copertura": "nazionale"},
          {"id": "tn_x", "nome": "Trento", "regione": "Trentino-Alto Adige", "provincia": "Trento",
           "sostituisce": ["paesaggio_136"]},
          {"id": "bz_x", "nome": "Bolzano", "regione": "Trentino-Alto Adige", "provincia": "Bolzano",
           "sostituisce": ["paesaggio_136"]}]


def test_provincia_dal_codice_istat():
    assert R.provincia_ctx({"comune_istat": "022205"}) == "Trento"
    assert R.provincia_ctx({"comune_istat": "021008"}) == "Bolzano"
    assert R.provincia_ctx({"comune_istat": "017029"}) is None
    s = STRATI[1]
    assert R.pertinenza(s, "Trentino-Alto Adige", "Trento") == "si"
    assert R.pertinenza(s, "Trentino-Alto Adige", "Bolzano") == "no"
    assert R.pertinenza(s, "Trentino-Alto Adige", None) == "ignota"
    assert R.pertinenza(s, "Lombardia", None) == "no"


def test_applica_solo_nella_propria_provincia(monkeypatch):
    monkeypatch.setattr(R, "registro", lambda: STRATI)
    esiti = [_es("paesaggio_136", "interferenza"), _es("tn_x"), _es("bz_x")]
    a_trento = R.applica([dict(e) for e in esiti], STRATI, {"comune_istat": "022205"})
    assert [e["strato"] for e in a_trento] == ["tn_x"] and a_trento[0]["sostituisce"] == ["paesaggio_136"]
    a_bolzano = R.applica([dict(e) for e in esiti], STRATI, {"comune_istat": "021008"})
    assert [e["strato"] for e in a_bolzano] == ["bz_x"]
    # provincia ignota (solo la regione): niente sostituzioni, restano solo gli esiti provinciali che trovano qualcosa
    ignota = R.applica([_es("paesaggio_136", "interferenza"), _es("tn_x", "vicino"), _es("bz_x")], STRATI,
                       {"regione": "Trentino-Alto Adige"})
    assert [e["strato"] for e in ignota] == ["paesaggio_136", "tn_x"] and "sostituisce" not in ignota[1]


# ------------------------------------------------------------------------------------------------ Lombardia
def test_reticolo_riru_dal_campione(tmp_path):
    cart = tmp_path / "lombardia"
    cart.mkdir()
    shutil.copy(CAMPIONI / "lombardia_riru_campione.zip", cart / "reticolo_idrografico_regionale_unificato.zip")
    righe, extra = lom.righe_reticolo(cart)
    classi = {t for _g, _n, t, _a in righe}
    assert classi == {"RIP", "RIP_AIPO", "RIB", "RIM"} and extra["elementi_per_classe"]["RIB"] == 3
    for g, _n, _t, a in righe:
        assert g.geom_type in ("LineString", "MultiLineString") and 8.4 < g.centroid.x < 11.5 and 44.6 < g.centroid.y < 46.7
        assert a["classe"] in lom.TIPI_RIRU.values()
    # archivio e valutazione: un terreno a 5 m da un tratto è nella fascia di 10 m (esclude per legge)
    s = next(x for x in FV.registro() if x["id"] == "lom_reticolo_polizia_idraulica")
    R.costruisci_strato(s, righe, tmp_path)
    import shapely
    from pyproj import Transformer
    a_m = Transformer.from_crs(4326, 3035, always_xy=True)
    a_g = Transformer.from_crs(3035, 4326, always_xy=True)

    def tr(t_, geom):
        return shapely.transform(geom, lambda xy: __import__("numpy").column_stack(t_.transform(xy[:, 0], xy[:, 1])))
    linea = tr(a_m, righe[0][0])
    # terreno: dischetto di 30 m sul tratto meno 4 m attorno a ogni tratto → fuori dall'alveo ma dentro i 10 m
    tutti = shapely.union_all([tr(a_m, g) for g, *_ in righe])
    terreno = tr(a_g, linea.interpolate(0.5, normalized=True).buffer(30).difference(tutti.buffer(4)))
    e = next(x for x in lom.valuta(terreno, {"dati": tmp_path, "regione": "Lombardia"}) if x["strato"] == s["id"])
    assert e["esito"] in ("fascia", "interferenza") and e["letture"]["norma"]["effetto"] == "esclude"
    assert "polizia idraulica" in e["nota"]


def test_carta_forestale_dal_campione():
    strati = json.loads((CAMPIONI / "lombardia_forestale_strati.json").read_text(encoding="utf-8"))
    feat = json.loads((CAMPIONI / "lombardia_forestale_1.json").read_text(encoding="utf-8"))
    c = ClientFinto([
        (lambda u, p: u.endswith("/MapServer") and p.get("f") == "json", strati),
        (lambda u, p: p.get("returnIdsOnly") == "true", {"objectIdFieldName": "OBJECTID", "objectIds": [780, 826]}),
        (lambda u, p: "objectIds" in p, feat),
    ])
    assert lom.foglie_forestali(c) == [1]
    righe, extra = lom.righe_boschi(c)
    assert len(righe) == 2 and all(g.geom_type in ("Polygon", "MultiPolygon") for g, *_ in righe)
    assert righe[0][1] == "bosco: Abieteti" and righe[0][3]["categoria"] == "Abieteti"
    assert 9.0 < righe[0][0].centroid.x < 11.0


# ------------------------------------------------------------------------------------------------ Trento
def test_trento_siti_solo_procedimenti_aperti(tmp_path):
    shutil.copy(CAMPIONI / "trento_siti_bonifica_campione.zip", tmp_path / f"p_TN_{taa.TN_ZIP['bonifica']}.zip")
    righe, extra = taa.righe_tn_bonifica(tmp_path)
    assert extra["siti_totali"] == 4 and extra["siti_aperti"] == 2 == len(righe)
    assert {a["stato"] for *_x, a in righe} == {"Sito potenzialmente inquinato", "Siti inquinati"}
    g = righe[0][0]
    assert g.geom_type in ("Polygon", "MultiPolygon") and 10.4 < g.centroid.x < 11.9 and 45.6 < g.centroid.y < 46.6
    assert not taa.aperto_tn({"classifica": "Sito non contaminato"}) and not taa.aperto_tn({"classifica": "Siti bonificati"})


# ------------------------------------------------------------------------------------------------ Bolzano
def _client_wfs(nome):
    dati = json.loads((CAMPIONI / nome).read_text(encoding="utf-8"))
    return ClientFinto([(lambda u, p: p.get("request") == "GetFeature", dati)])


def test_bolzano_wfs_in_25832_trasformato_in_4326():
    c = _client_wfs("bolzano_tutele_25832.json")
    fs = taa._wfs(taa.BZ_PIANI, taa.BZ_TUTELE[0], c, bbox=(11.28, 46.46, 11.38, 46.52))
    _url, p = c.chiamate[0]
    assert p["srsName"] == "EPSG:25832" and p["bbox"].endswith(",EPSG:25832") and p["startIndex"] == "0"
    x, y = fs[0]["geometry"]["coordinates"][0][0][:2]
    assert 11.0 < x < 11.6 and 46.3 < y < 46.7
    assert round(x, 6) != round(x, 4)                     # precisione piena (in 4326 il GeoServer arrotonda a 4 decimali)


def test_bolzano_tutele_e_vincolo(monkeypatch):
    monkeypatch.setattr(taa, "BZ_TUTELE", taa.BZ_TUTELE[:1])
    righe, _ = taa.righe_bz_tutele(_client_wfs("bolzano_tutele_25832.json"))
    assert {t for _g, _n, t, _a in righe} == {"Autorizzazione paesaggistica da parte dell'amministrazione",
                                             "Zona di rispetto paesaggistico"}
    v, extra = taa.righe_bz_vincolo(_client_wfs("bolzano_vincolo_25832.json"))
    assert len(v) == 1 and v[0][3]["codice"] == 1 and extra["codici"] == [1, 4]      # il codice 3 (soppresso) no
