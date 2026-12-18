"""Prove di Veneto e Friuli-Venezia Giulia (18/12/2026, agente veneto-fvg): adattatori sui CAMPIONI VERI presi il
18/12/2026 dai geoserver (tests/campioni/veneto_* dell'IDT del Veneto, IODL 2.0 / CC BY, e dell'ARPAV, CC BY 3.0;
fvg_archeo.json del PPR-FVG, CC BY 4.0); per gli strati FVG con licenza non dichiarata (*_struttura.json) solo la
struttura vera con valori sintetici. Nessuna rete."""
from __future__ import annotations

import json
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import regioni  # noqa: E402
from fv_vincoli.archivio import area_m2, cerca, leggi_info  # noqa: E402
from fv_vincoli.regioni import friuli_venezia_giulia as fvg, veneto  # noqa: E402

CAMPIONI = QUI / "campioni"


def campione(nome: str) -> list[dict]:
    return json.loads((CAMPIONI / nome).read_text(encoding="utf-8"))["features"]


# ------------------------------------------------------------------------------------------------ registro
def test_registro_strati_veneto_fvg():
    strati = {s["id"]: s for s in FV.registro()}
    ven = [s for s in strati.values() if s["modulo"] == "regioni.veneto"]
    fv = [s for s in strati.values() if s["modulo"] == "regioni.friuli_venezia_giulia"]
    assert {s["id"] for s in ven} == {"ven_paesaggio_142_acque", "ven_paesaggio_142_montagne", "ven_vincolo_idrogeologico",
                                      "ven_elettrodotti_at", "ven_reticolo"}
    assert len(fv) == 8 and all(s["regione"] == "Friuli-Venezia Giulia" for s in fv)
    assert all(s["regione"] == "Veneto" and s["mostrabile"] for s in ven)         # IODL 2.0, CC BY, CC BY 3.0
    # FVG (decisione di Paolo del 18/12/2026): «Dato pubblico» → IODL 2.0, mostrabile; il reticolo (licenza non
    # dichiarata, senza «Dato pubblico») resta solo per le elaborazioni
    assert [s["id"] for s in fv if not s["mostrabile"]] == ["fvg_reticolo"]
    for s in fv:
        assert s["mostrabile"] == ("CC BY 4.0" in s["licenza"] or s["licenza"].startswith("IODL 2.0")), s["id"]
        if s["licenza"].startswith("IODL 2.0"):
            assert "2626/2014" in s["licenza"] and s["attribuzione"].startswith("Regione autonoma Friuli Venezia Giulia – ")
    assert strati["ven_reticolo"]["fascia_m"] == strati["fvg_reticolo"]["fascia_m"] == 10
    assert strati["ven_reticolo"]["sostituisce"] == strati["fvg_reticolo"]["sostituisce"] == ["reticolo_polizia_idraulica"]
    assert strati["ven_elettrodotti_at"]["effetto"] == "segnala"
    for s in ven + fv:
        assert s["origine_effetto"] == "legge" and s["copertura"] == s["regione"]


# ------------------------------------------------------------------------------------------------ Veneto
def test_fiumi_vincolati_fascia_di_150_m():
    fs = campione("veneto_fiumi_pd.json")
    righe = veneto.righe_fiumi(fs, "PD", parziale=False)
    assert len(righe) == len(fs) == 2
    from shapely.geometry import shape
    from fv_vincoli.archivio import in_metri
    for (g, nome, tipo, a), f in zip(righe, fs):
        assert g.geom_type in ("Polygon", "MultiPolygon") and tipo == "fiume_142c" and "150 m" in nome
        lung = in_metri(shape(f["geometry"])).length
        assert 0.8 * 300 * lung < area_m2(g) < 300 * lung + 3.2 * 150 ** 2   # fascia di 150 m per lato
        assert a["provincia"] == "PD" and a["vincolo"]
    assert veneto.righe_fiumi(fs, "PD", parziale=True)[0][2] == "fiume_142c_parziale"


def test_linea_di_costa_fascia_di_300_m():
    righe = veneto.righe_costa(campione("veneto_costa.json"))
    assert len(righe) == 1 and righe[0][2] == "costa_142a" and area_m2(righe[0][0]) > 0


def test_elettrodotti_solo_alta_tensione():
    fs = campione("veneto_linee_elettriche.json")
    righe = veneto.righe_elettrodotti(fs)
    assert len(fs) == 5 and len(righe) == 3                     # 3 AT (010200) e 2 BT/MT (010100) nel campione
    assert all(t == "linea_at_ctr" and g.geom_type.endswith("LineString") for g, _n, t, _a in righe)


def test_reticolo_arpav_e_vincolo_idrogeologico():
    righe = veneto.righe_reticolo(campione("veneto_reticolo.json"))
    assert len(righe) == 3 and all(n and t == "reticolo" for _g, n, t, _a in righe)
    assert all(g.has_z is False for g, *_ in righe)             # le coordinate Z del servizio si tolgono
    vi = veneto.righe_vincolo_idrogeologico(campione("veneto_vincolo_idrogeologico.json"))
    assert len(vi) == 1 and vi[0][1].startswith("vincolo idrogeologico – ") and vi[0][3]["istat"]


class _Risposta:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self.d


class _Client:
    """Client finto: restituisce le feature a pagine e registra i parametri."""
    def __init__(self, features):
        self.features, self.chiamate = features, []

    def get(self, url, params=None, **_k):
        self.chiamate.append((url, dict(params)))
        i, n = int(params["startIndex"]), int(params["maxFeatures"])
        return _Risposta({"type": "FeatureCollection", "features": self.features[i:i + n], "totalFeatures": len(self.features)})


def test_pagine_con_ordinamento_e_filtro():
    fs = campione("veneto_reticolo.json")
    c = _Client(fs)
    pagine = list(veneto.pagine("u", "geonode:v_idrografia_rete", c, pagina=2, ordina="hydroid"))
    assert [len(p) for p in pagine] == [2, 1]
    assert all(p["sortBy"] == "hydroid" for _u, p in c.chiamate)
    c = _Client(fs)
    list(veneto.pagine("u", "rv:linee_elettriche", c, bbox=(11, 45, 12, 46), extra={"CQL_FILTER": "x"}))
    assert "CQL_FILTER" not in c.chiamate[0][1] and c.chiamate[0][1]["bbox"].endswith("EPSG:4326")


# ------------------------------------------------------------------------------------------------ FVG
def test_fvg_righe_del_ppr_e_del_reticolo():
    tn, tipo, nome, campi = fvg.FONTI["fvg_ppr_142_archeo"][0]
    righe = fvg.righe(campione("fvg_archeo.json"), tipo, nome, campi)
    assert len(righe) == 2 and all(t == "archeo_142m" and g.geom_type.endswith("Polygon") for g, _n, t, _a in righe)
    assert all(a.get("comune") for *_x, a in righe)
    tn, tipo, nome, campi = fvg.FONTI["fvg_reticolo"][0]
    (g, n, t, a), = fvg.righe(campione("fvg_corsi_acqua_struttura.json"), tipo, nome, campi)
    assert n == "Torrente Rio Sintetico" and a["caratteristica"] == "Naturale" and g.geom_type == "LineString"
    tn, tipo, nome, campi = fvg.FONTI["fvg_ppr_136"][0]
    (g, n, t, a), = fvg.righe(campione("fvg_ppr_136_struttura.json"), tipo, nome, campi)
    assert n == "Bene sintetico" and t == "art_136"


def test_fvg_geoserver_https_poi_http():
    class C:
        def __init__(self):
            self.visti = []

        def get(self, u, **_k):
            self.visti.append(u)
            if u.startswith("https"):
                raise OSError("tunnel chiuso")
            return type("R", (), {"status_code": 200})()
    c = C()
    assert fvg.geoserver(c).startswith("http://") and len(c.visti) == 2


# ------------------------------------------------------------------------------------------------ archivi e analisi
def _archivi(tmp_path, monkeypatch):
    rete = veneto.righe_reticolo(campione("veneto_reticolo.json"))
    monkeypatch.setattr(veneto, "raccogli", lambda c=None, bbox=None: {"ven_reticolo": lambda **_k: (rete, {"prova": 1})})
    monkeypatch.setattr(veneto, "client", lambda *_a, **_k: None)
    out = veneto.scarica(tmp_path, solo=["ven_reticolo"])
    assert out == {"ven_reticolo": len(rete)}
    return rete


def test_archivio_e_fascia_di_10_m(tmp_path, monkeypatch):
    rete = _archivi(tmp_path, monkeypatch)
    info = leggi_info(tmp_path / "ven_reticolo.sqlite")
    assert info["regione"] == "Veneto" and info["mostrabile"] == "true" and "CC BY 3.0" in info["licenza"]
    linea = rete[0][0]
    p = linea.interpolate(0.5, normalized=True)
    terreno = p.buffer(0.0005)                                   # ~50 m attorno a un punto del corso d'acqua
    assert cerca(tmp_path / "ven_reticolo.sqlite", terreno.bounds)
    es = {e["strato"]: e for e in veneto.valuta(terreno, {"dati": tmp_path, "regione": "Veneto"})}
    assert es["ven_reticolo"]["esito"] == "interferenza" and es["ven_reticolo"]["letture"]["norma"]["effetto"] == "esclude"
    assert es["ven_vincolo_idrogeologico"]["esito"] == "non_disponibile"       # archivio non costruito
    fuori = {e["strato"]: e for e in veneto.valuta(terreno, {"dati": tmp_path, "regione": "Lombardia"})}
    assert fuori["ven_reticolo"]["pertinente"] is False


def test_sostituzione_dentro_e_fuori_dalla_regione():
    naz = {"id": "reticolo_polizia_idraulica", "nome": "Reticolo (nazionale)", "modulo": "x"}
    reg = {s["id"]: s for s in FV.registro()}
    strati = [naz, reg["ven_reticolo"], reg["fvg_reticolo"]]
    esiti = [{"strato": "reticolo_polizia_idraulica", "esito": "interferenza"},
             {"strato": "ven_reticolo", "esito": "fascia"}, {"strato": "fvg_reticolo", "esito": "nessuna"}]
    dentro = regioni.applica(esiti, strati, {"regione": "Veneto"})
    assert [e["strato"] for e in dentro] == ["ven_reticolo"] and dentro[0]["sostituisce"] == ["reticolo_polizia_idraulica"]
    fvg_ = regioni.applica(esiti, strati, {"regione": "Friuli Venezia Giulia"})
    assert [e["strato"] for e in fvg_] == ["fvg_reticolo"]
    ripiego = regioni.applica([esiti[0], {"strato": "ven_reticolo", "esito": "non_disponibile"}], strati, {"regione": "Veneto"})
    assert [e["strato"] for e in ripiego] == ["reticolo_polizia_idraulica", "ven_reticolo"]
