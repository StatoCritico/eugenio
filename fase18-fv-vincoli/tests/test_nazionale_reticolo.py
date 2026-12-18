"""Prove dell'agente nazionale-reticolo (18/12/2026): reticolo per la polizia idraulica da OpenStreetMap (nazionale) e dal
DBTR (Emilia-Romagna), lacune della Basilicata (vincolo idrogeologico, sito di interesse regionale), voci dell'Allegato 2.

Campioni veri (regola del 07/12/2026): `reticolo_overpass_rimini.json` (Overpass, ODbL, 18/12/2026) e
`er_dbtr_idrografia_getmap.png` + `er_dbtr_idrografia_gfi.json` (WMS DBTR, CC BY 4.0, 18/12/2026). Per la Basilicata
(licenza non dichiarata) solo la struttura vera con valori sintetici. Nessuna rete."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from shapely.geometry import box

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
CAMPIONI = QUI / "campioni"

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import strati_infrastrutture as S  # noqa: E402

T_RIMINI = box(12.4695, 44.0285, 12.4725, 44.0310)        # stesso terreno dei campioni veri (Rimini, Mavone e Oriale Sarzano)


def strato(sid):
    return next(s for s in FV.registro() if s["id"] == sid)


# ---------------------------------------------------------------------------------------------- registro
def test_registro_reticolo():
    s = strato("reticolo_polizia_idraulica")
    assert s["modulo"] == "strati_infrastrutture" and s["copertura"] == "nazionale" and s["mostrabile"] is True
    # decisione di Paolo del 18/12/2026: «segnala», prudente «condiziona» (tracciato indicativo)
    assert s["effetto"] == "segnala" and s["effetto_prudente"] == "condiziona" and s["origine_effetto"] == "legge"
    assert s["fascia_m"] == 10 and "523/1904" in s["norma"] and "art. 96" in s["norma"] and s["licenza"] == "ODbL 1.0"
    er = strato("er_dbtr_idrografia")
    assert er["sostituisce"] == ["reticolo_polizia_idraulica"] and er["licenza"] == "CC BY 4.0" and er["mostrabile"] is True
    assert er["effetto"] == er["effetto_prudente"] == "esclude" and er["origine_effetto"] == "legge"   # 18/12/2026
    for sid, sost in (("bas_vincolo_idrogeologico", "vincolo_idrogeologico"), ("bas_siti_bonifica", "siti_bonifica")):
        b = strato(sid)
        assert b["regione"] == "Basilicata" and b["sostituisce"] == [sost] and b["mostrabile"] is False
        assert "non dichiarata" in b["licenza"]
    assert strato("bas_vincolo_idrogeologico")["effetto"] == strato("vincolo_idrogeologico")["effetto"]
    assert strato("bas_siti_bonifica")["idoneita"] == "da_verificare"
    from fv_vincoli import idonee
    assert "bas_siti_bonifica" in idonee.carica_regole()["ruoli"]["siti_potenzialmente_inquinati"]


# ---------------------------------------------------------------------------------------------- OSM: classificazione
def test_classifica_reticolo():
    c = S.classifica_tag
    R = "reticolo_polizia_idraulica"
    assert (R, "fiume") in c({"waterway": "river"}, "linea")
    assert (R, "torrente_rio") in c({"waterway": "stream", "intermittent": "yes"}, "linea")
    assert (R, "canale") in c({"waterway": "canal"}, "linea")
    assert (R, "canale_minore") in c({"waterway": "drain", "name": "Mavone grande"}, "linea")
    assert (R, "canale_minore") in c({"waterway": "ditch", "name": "Fosso del Re"}, "linea")
    assert not c({"waterway": "drain"}, "linea") and not c({"waterway": "ditch", "name": " "}, "linea")   # fossi privati
    for t in ({"tunnel": "culvert"}, {"tunnel": "yes"}, {"tunnel": "flooded"}, {"location": "underground"}):
        assert not c({"waterway": "stream", **t}, "linea")                                           # tratti intubati
    assert (R, "torrente_rio") in c({"waterway": "stream", "tunnel": "no"}, "linea")
    assert (R, "alveo") in c({"natural": "water", "water": "river"}, "area")
    assert (R, "alveo") in c({"waterway": "riverbank"}, "area")
    assert not c({"natural": "water", "water": "lake"}, "area")
    # gli altri strati non cambiano
    assert c({"power": "line", "voltage": "380000"}, "linea") == [("linee_elettriche_at", "linea_aat")]


def test_pbf_sintetico_reticolo(tmp_path):
    """Stesso giro del PBF delle infrastrutture: un solo filtro, un archivio in più."""
    pytest.importorskip("osmium")
    n = S.costruisci(tmp_path / "arch", [CAMPIONI / "reticolo_sintetico.osm"], tmp=tmp_path / "t")
    assert n["reticolo_polizia_idraulica"] == 4                 # fiume, torrente, scolo con nome, alveo
    assert n["linee_elettriche_at"] == 0 and not list((tmp_path / "t").glob("*.pbf"))
    from fv_vincoli.archivio import cerca, leggi_info
    p = tmp_path / "arch" / "reticolo_polizia_idraulica.sqlite"
    tipi = sorted(t for _g, _n, t, _a in cerca(p, (10.9, 43.9, 11.1, 44.1)))
    assert tipi == ["alveo", "canale_minore", "fiume", "torrente_rio"]
    assert leggi_info(p)["licenza"] == "ODbL 1.0"
    assert "reticolo_polizia_idraulica.sqlite" in (tmp_path / "arch" / "LEGGIMI_ODbL_infrastrutture.txt").read_text()


# ---------------------------------------------------------------------------------------------- OSM: campione vero
@pytest.fixture
def dati_osm(tmp_path):
    d = json.loads((CAMPIONI / "reticolo_overpass_rimini.json").read_text(encoding="utf-8"))
    n = S.costruisci_overpass((12.462, 44.024, 12.482, 44.036), tmp_path, risposta=d)
    assert n["reticolo_polizia_idraulica"] >= 12                 # 20 vie, 8 tombinate (tunnel=culvert) escluse
    return tmp_path


def test_reticolo_campione_vero(dati_osm):
    from fv_vincoli.archivio import cerca
    el = cerca(dati_osm / "reticolo_polizia_idraulica.sqlite", (12.462, 44.024, 12.482, 44.036))
    assert {t for _g, _n, t, _a in el} == {"canale_minore"}
    assert all(a.get("tunnel") != "culvert" for _g, _n, _t, a in el)
    assert {"Mavone grande", "Oriale Sarzano"} <= {n for _g, n, _t, _a in el}


def test_valuta_reticolo_fascia(dati_osm):
    s = strato("reticolo_polizia_idraulica")
    e = next(x for x in S.valuta(T_RIMINI, {"dati": dati_osm}) if x["strato"] == "reticolo_polizia_idraulica")
    assert e["esito"] in ("interferenza", "fascia") and e["effetto"] == "segnala" and "_geom" in e
    assert "indicativo" in e["nota"] and "10 m" in e["nota"] and "4 m" in e["nota"] and "demanial" in e["nota"]
    assert any("Oriale Sarzano" in x["nome"] for x in e["elementi"])
    # la fascia di 10 m per lato copre al più ~20 m per ogni scolo che attraversa il terreno (~240 × 280 m)
    assert 0 < e["quota"] < 0.35 and e["norma"] == s["norma"]
    lontano = next(x for x in S.valuta(box(12.60, 44.20, 12.601, 44.201), {"dati": dati_osm})
                   if x["strato"] == "reticolo_polizia_idraulica")
    assert lontano["esito"] == "nessuna" and lontano["nota"] == ""


def test_reticolo_non_disponibile(tmp_path):
    e = next(x for x in S.valuta(T_RIMINI, {"dati": tmp_path}) if x["strato"] == "reticolo_polizia_idraulica")
    assert e["esito"] == "non_disponibile"


# ---------------------------------------------------------------------------------------------- DBTR (risposte vere)
def _wms_finto(chiamate):
    camp = json.loads((CAMPIONI / "er_dbtr_idrografia_gfi.json").read_text(encoding="utf-8"))
    png = (CAMPIONI / "er_dbtr_idrografia_getmap.png").read_bytes()
    risposte = {(g["i"], g["j"]): g["risposta"] for g in camp["getfeatureinfo"]}

    def finto(p):
        chiamate.append(p["request"])
        assert p["layers"] == camp["getmap"]["layers"] and p["bbox"] == camp["getmap"]["bbox"]
        if p["request"] == "GetMap":
            return png, "image/png"
        r = risposte.get((int(p["i"]), int(p["j"])), {"type": "FeatureCollection", "features": []})
        return json.dumps(r).encode(), "application/geo+json"
    return finto


def test_dbtr_idrografia_risposte_vere(monkeypatch):
    pytest.importorskip("PIL")
    pytest.importorskip("rasterio")
    from fv_vincoli.regioni import er_dbtr as D
    D._copia.clear()
    chiamate = []
    monkeypatch.setattr(D, "RICHIEDI", _wms_finto(chiamate))
    s = strato("er_dbtr_idrografia")
    e = D.valuta(T_RIMINI, {}, [s])[0]
    assert e["esito"] == "interferenza" and e["elementi"][0]["nome"] == "Corso d'acqua: Fosso Oriale Sarzano"
    assert e["elementi"][0]["tipo"] == "canale" and e["elementi"][0]["fascia_m"] == 10.0
    assert e["letture"]["norma"]["effetto"] == e["letture"]["prudente"]["effetto"] == "esclude"   # 18/12/2026
    assert e["letture"]["norma"]["quota_esclusa"] > 0 and "523/1904" in e["nota"] and "_geom" in e
    assert chiamate.count("GetMap") == 1 and chiamate.count("GetFeatureInfo") >= 3
    D._copia.clear()


def test_dbtr_scritte_scartate(monkeypatch):
    """Un pezzo del disegno senza attributi è una scritta del WMS, non un corso d'acqua."""
    pytest.importorskip("PIL")
    pytest.importorskip("rasterio")
    from fv_vincoli.regioni import er_dbtr as D
    D._copia.clear()
    png = (CAMPIONI / "er_dbtr_idrografia_getmap.png").read_bytes()
    monkeypatch.setattr(D, "RICHIEDI", lambda p: (png, "image/png") if p["request"] == "GetMap"
                        else (b'{"type":"FeatureCollection","features":[]}', "application/geo+json"))
    e = D.valuta(T_RIMINI, {}, [strato("er_dbtr_idrografia")])[0]
    assert e["esito"] == "nessuna"
    D._copia.clear()


def test_nome_corso():
    from fv_vincoli.regioni import er_dbtr as D
    assert D.nome_corso({"Apposi": "FIUME", "Nome": "MONTONE"}) == "Fiume Montone"
    assert D.nome_corso({"Apposi": "97", "Nome": "Null"}) == ""


def test_er_sostituisce_osm():
    from fv_vincoli import regioni as RG
    strati = [strato("reticolo_polizia_idraulica"), strato("er_dbtr_idrografia")]
    naz = {"strato": "reticolo_polizia_idraulica", "esito": "fascia", "nota": ""}
    reg = {"strato": "er_dbtr_idrografia", "esito": "nessuna", "nota": ""}
    ctx = {"regione": "Emilia-Romagna"}
    out = RG.applica([dict(naz), dict(reg)], strati, ctx)
    assert [e["strato"] for e in out] == ["er_dbtr_idrografia"] and out[0]["sostituisce"] == ["reticolo_polizia_idraulica"]
    # DBTR non raggiungibile: resta lo strato OSM (ripiego)
    out = RG.applica([dict(naz), {**reg, "esito": "non_disponibile"}], strati, ctx)
    assert {e["strato"] for e in out} == {"reticolo_polizia_idraulica", "er_dbtr_idrografia"}
    # fuori dall'Emilia-Romagna vale l'OSM
    out = RG.applica([dict(naz), dict(reg)], strati, {"regione": "Marche"})
    assert [e["strato"] for e in out] == ["reticolo_polizia_idraulica"]


def test_er_dbtr_idrografia_nel_modulo():
    from fv_vincoli.regioni import emilia_romagna as E, er_dbtr as D
    assert "er_dbtr_idrografia" in E.DBTR and "er_dbtr_idrografia" in D.STRATI and "er_dbtr_idrografia" in D.NOTE


# ---------------------------------------------------------------------------------------------- Basilicata
def test_basilicata_vincolo_meno_escluse(monkeypatch, tmp_path):
    from fv_vincoli.regioni import basilicata as B
    camp = json.loads((CAMPIONI / "bas_vincolo_idrogeologico_sintetico.json").read_text(encoding="utf-8"))
    chiesti = []

    def wfs(url, tn, c=None, versione="1.0.0", srs="EPSG:4326", bbox=None, extra=None):
        chiesti.append((tn, extra))
        return camp["vincolo"] if tn.endswith(":vincolo_idrogeologico") else camp["escluse"]
    monkeypatch.setattr(B, "geojson_wfs", wfs)
    monkeypatch.setattr(B, "wfs_typenames", lambda url, c=None: [("vincolo_idrogeologico:vincolo_idrogeologico", ""),
                                                                  ("vincolo_idrogeologico:aree_escluse_vincolo", "")])
    righe, extra = B.righe_vincolo(c=object(), bbox=(15.6, 40.4, 15.8, 40.6))
    assert len(righe) == 2 and extra["aree_escluse"] == 1
    assert chiesti[0][1]["bbox"].endswith(",EPSG:4326")            # riquadro con la sigla (GeoServer, sistema nativo 25833)
    primo = next(r for r in righe if "zona I)" in r[1])
    assert primo[0].area == pytest.approx(0.02 * 0.02 - 0.01 * 0.01, rel=0.01)     # area esclusa tolta
    assert primo[1] == "vincolo idrogeologico: Comune SINTETICO (zona I)" and primo[2] == "zona I"
    assert set(primo[3]) <= {"comune", "provincia", "zona", "sottozona"}
    # archivio e valutazione con il modulo regionale
    from fv_vincoli.regioni import costruisci_strato
    costruisci_strato(strato("bas_vincolo_idrogeologico"), righe, tmp_path)
    es = {e["strato"]: e for e in B.valuta(box(15.705, 40.505, 15.707, 40.507), {"dati": tmp_path, "regione": "Basilicata"})}
    v = es["bas_vincolo_idrogeologico"]
    assert v["esito"] == "nessuna"                                  # dentro l'area esclusa
    v = {e["strato"]: e for e in B.valuta(box(15.715, 40.515, 15.717, 40.517),
                                          {"dati": tmp_path, "regione": "Basilicata"})}["bas_vincolo_idrogeologico"]
    assert v["esito"] == "interferenza" and v["effetto"] == "condiziona" and v["mostrabile"] is False
    assert "Ufficio foreste" in v["nota"]


# ---------------------------------------------------------------------------------------------- Allegato 2
def test_allegato2_voci_nuove():
    from fv_vincoli import allegati as AL
    es = {"regione": "Umbria", "esiti": [
        {"strato": "reticolo_polizia_idraulica", "esito": "fascia", "nome": "x"},
        {"strato": "vincolo_idrogeologico", "esito": "non_disponibile", "nome": "Vincolo idrogeologico", "nota": ""}]}
    v = AL.verifiche(es)
    ids = {x["id"] for x in v["voci"]}
    assert {"reticolo_polizia_idraulica", "umb_vincolo_idrogeologico", "umb_siti_contaminati", "umb_piano_paesaggistico"} <= ids
    assert "strato:vincolo_idrogeologico" not in ids                       # assorbito dalla voce dell'Umbria
    v = AL.verifiche({"regione": "Basilicata", "esiti": []})
    assert {"bas_vincolo_idrogeologico", "bas_siti_contaminati"} <= {x["id"] for x in v["voci"]}
    assert "reticolo_polizia_idraulica" not in {x["id"] for x in v["voci"]}


def test_solo_reticolo(tmp_path):
    """`costruisci --solo reticolo_polizia_idraulica`: un solo archivio, gli altri restano come sono."""
    pytest.importorskip("osmium")
    n = S.costruisci(tmp_path / "arch", [CAMPIONI / "reticolo_sintetico.osm"], tmp=tmp_path / "t",
                     strati=["reticolo_polizia_idraulica"])
    assert n == {"reticolo_polizia_idraulica": 4}
    assert sorted(x.name for x in (tmp_path / "arch").glob("*.sqlite")) == ["reticolo_polizia_idraulica.sqlite"]
    assert "errore" in S.costruisci(tmp_path / "arch", [CAMPIONI / "reticolo_sintetico.osm"], strati=["fiumi"])
