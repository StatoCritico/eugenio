"""Prove di Sicilia e Sardegna (18/12/2026, agente isole-sud) su CAMPIONI VERI presi il 18/12/2026 dai servizi delle
Regioni (dati CC BY 4.0, quindi valori veri):
  * tests/campioni/sicilia_*.json: risposte Esri JSON del SITR (https://map.sitr.regione.sicilia.it/gis/rest/services),
    con `outSR=4326` e `maxAllowableOffset` (geometrie alleggerite dal server, struttura invariata);
  * tests/campioni/sardegna_*.json: risposte GeoJSON del WFS del Geoportale (https://webgis2.regione.sardegna.it/geoserver).
Nessuna rete: i client sono finti e restituiscono i campioni."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

shapely = pytest.importorskip("shapely")

from fv_vincoli import registro  # noqa: E402
from fv_vincoli.regioni import applica, costruisci_strato, sardegna, sicilia  # noqa: E402

CAMPIONI = QUI / "campioni"


def _json(nome: str) -> dict:
    return json.loads((CAMPIONI / nome).read_bytes().decode("utf-8"))


class Risposta:
    def __init__(self, d: dict):
        self.content = json.dumps(d).encode("utf-8")
        self._d = d

    def raise_for_status(self):
        return None

    def json(self):
        return self._d


class ClientFinto:
    """Restituisce la prima risposta la cui chiave è contenuta nell'URL (con i parametri); altrimenti un elenco vuoto."""

    def __init__(self, risposte: dict):
        self.risposte = risposte
        self.chiamate = []

    def get(self, url, params=None):
        self.chiamate.append((url, dict(params or {})))
        testo = url + "?" + "&".join(f"{k}={v}" for k, v in (params or {}).items())
        for k, v in self.risposte.items():
            if k in testo:
                return Risposta(v(params or {}) if callable(v) else v)
        return Risposta({"layers": [], "features": []})


# ------------------------------------------------------------------------------------------------ registro
def test_registro_strati_isole():
    strati = {s["id"]: s for s in registro()}
    miei = [s for s in strati.values() if s["id"].startswith(("sic_", "sar_"))]
    assert len(miei) == 27                                  # + sic_ppr_livello_3 (18/12/2026)
    for s in miei:
        assert s["licenza"] == "CC BY 4.0" and s["mostrabile"] is True
        assert s["regione"] in ("Sicilia", "Sardegna") and s["copertura"] == s["regione"]
        assert s["modulo"] == ("regioni.sicilia" if s["id"].startswith("sic_") else "regioni.sardegna")
        assert s.get("origine_effetto") in ("legge", "decisione")
        assert "18/12/2026" in s["note"]                       # data della verifica della licenza
        for x in s.get("sostituisce") or []:                  # sostituiscono strati nazionali veri (il reticolo
            assert x in strati or x == "reticolo_polizia_idraulica"   # nazionale lo aggiunge un altro agente)
    assert strati["sic_regie_trazzere"]["fascia_m"] == pytest.approx(37.68 / 2)
    assert strati["sic_reticolo_ctr"]["fascia_m"] == strati["sar_reticolo"]["fascia_m"] == 10
    # decisioni di Paolo del 18/12/2026: reticoli ufficiali «esclude» per legge; fasce dell'art. 30-ter «condiziona»
    for sid in ("sic_reticolo_ctr", "sar_reticolo"):
        assert strati[sid]["origine_effetto"] == "legge" and not strati[sid].get("effetto_legge")
        assert strati[sid]["effetto"] == strati[sid]["effetto_prudente"] == "esclude"
    f = strati["sar_pai_fascia_30ter"]
    assert f["origine_effetto"] == "decisione" and f["effetto_legge"] == "condiziona"
    assert f["effetto"] == f["effetto_prudente"] == "condiziona" and not f.get("nota_scelta")


# ------------------------------------------------------------------------------------------------ Sicilia
def test_classifica_sottostrati_beni_agrigento():
    strati = {s["id"]: s["name"] for s in _json("sicilia_ag_beni_strati.json")["layers"]}
    attesi = {10: "sic_ppr_136", 11: "sic_ppr_aree_piano", 2: "sic_ppr_beni_archeologici", 3: "sic_ppr_142_archeo",
              4: "sic_ppr_142_montagne", 5: None, 6: "sic_ppr_142_acque", 7: "sic_ppr_142_acque",
              8: "sic_ppr_142_acque", 9: "sic_ppr_142_boschi", 0: None, 1: None}
    assert {k: sicilia.classifica_bene(strati[k]) for k in attesi} == attesi
    # nomi degli altri ambiti (presi dai servizi il 18/12/2026)
    assert sicilia.classifica_bene("aree tutelate - art.134 lett. c  D.lgs.42-04") == "sic_ppr_aree_piano"
    assert sicilia.classifica_bene("corsi d'acqua 150m. - art.142, lett. c, D.lgs. 42/04") == "sic_ppr_142_acque"
    assert sicilia.classifica_bene("vulcano - art.142, lett. l, D.lgs.42/04") == "sic_ppr_142_vulcani"
    assert sicilia.classifica_bene(" zone umide - art.142, lett. i, D.lgs.42/04") == "sic_ppr_142_umide"
    assert sicilia.classifica_bene("Vincoli Archeologici art.10  D.lgs.42-04") == "sic_ppr_beni_archeologici"
    assert sicilia.classifica_bene("parco regionale etna - art.142, lett. f, D.lgs.42/04") is None


def test_feature_esri_poligoni_in_4326():
    fs = sicilia.feature_esri(_json("sicilia_ag_136.json"))
    assert len(fs) == 2
    for g, a in fs:
        assert g.geom_type in ("Polygon", "MultiPolygon") and g.is_valid
        assert 12 < g.centroid.x < 16 and 36 < g.centroid.y < 39         # Sicilia
        assert "NOME" in a


def test_trazzere_dalla_viabilita_storica():
    cl = _json("sicilia_cl_viabilita.json")
    fs = sicilia.feature_esri(cl)
    assert all(g.geom_type in ("LineString", "MultiLineString") for g, _a in fs)
    tr = [a for _g, a in fs if sicilia.e_trazzera("percorsi storici", a)]
    assert len(tr) == 2 and all(a["TIPO"] == "Regie trazzere" for a in tr)     # i percorsi di von Schmettau no
    ct = sicilia.feature_esri(_json("sicilia_ct_viabilita.json"))
    assert ct and all(sicilia.e_trazzera("viabilità storica", a) for _g, a in ct)
    assert sicilia.e_trazzera("regie trazzere", {"NOME": "Fontana di Granci"})          # strato intero
    assert sicilia.e_trazzera("Viabilità storica", {"TRAZZERA": 8, "DENOMINAZI": "x"})
    assert not sicilia.e_trazzera("viabilità storica", {"NOME": "S.P.011", "PROPRIETà": "Strada Provinciale"})


def test_decodifica_latin1():
    b = '{"features": [{"attributes": {"COMUNI_ATT": "Patern'.encode() + b"\xe7" + b'"}}]}'
    d = sicilia.decodifica(b)
    assert d["features"][0]["attributes"]["COMUNI_ATT"].startswith("Patern")


def test_ctr_corsi_ed_elettrodotti_e_spezzatura():
    corsi = sicilia.feature_esri(_json("sicilia_ctr_corsi.json"))
    assert len(corsi) == 4 and all(a["CODICE"] in ("C001", "C002") for _g, a in corsi)
    el = sicilia.feature_esri(_json("sicilia_ctr_elettrodotti.json"))
    assert len(el) == 2 and all(a["DESCRIZION"] == "Elettrodotto" for _g, a in el)
    linea = shapely.LineString([(13.0, 37.0), (13.1, 37.0)])
    pezzi = sicilia.spezza_linee(linea, 0.02)
    assert len(pezzi) == 5 and sum(p.length for p in pezzi) == pytest.approx(linea.length)


def test_livelli_tutela_ragusa():
    fs = sicilia.feature_esri(_json("sicilia_rg_regimi.json"))
    assert fs and all(sicilia.livello_tutela(a) in (1, 2, 3, 4) for _g, a in fs)
    assert sicilia.livello_tutela({"L_TUTELA": "3"}) == 3
    assert sicilia.livello_tutela({"regime_nor": "Livello di tutela 2"}) == 2
    assert sicilia.livello_tutela({"PL": "12"}) is None


def test_trazzere_dal_servizio_finto_e_valutazione(tmp_path):
    cl = _json("sicilia_cl_viabilita.json")
    cl.pop("exceededTransferLimit", None)
    c = ClientFinto({"cl_componenti_paesaggio/MapServer/5/query": cl,
                     "cl_componenti_paesaggio/MapServer?f=json": {"layers": [{"id": 5, "name": "percorsi storici"}]}})
    righe, extra = sicilia._righe_trazzere(c)
    assert righe and all(t == "regia trazzera" for _g, _n, t, _a in righe)
    assert extra["larghezza_legale_m"] == 37.68
    s = next(x for x in registro() if x["id"] == "sic_regie_trazzere")
    costruisci_strato(s, righe, tmp_path)
    linea = righe[0][0]
    p = linea.interpolate(0.5, normalized=True)
    terreno = shapely.box(p.x - 0.0005, p.y - 0.0005, p.x + 0.0005, p.y + 0.0005)
    esiti = {e["strato"]: e for e in sicilia.valuta(terreno, {"dati": tmp_path, "regione": "Sicilia"})}
    e = esiti["sic_regie_trazzere"]
    assert e["esito"] == "interferenza" and e["mostrabile"] is True and "Demanio trazzerale" in e["nota"]
    assert e["letture"]["prudente"]["effetto"] == "esclude"
    fuori = {x["strato"]: x for x in sicilia.valuta(terreno, {"dati": tmp_path, "regione": "Puglia"})}
    assert fuori["sic_regie_trazzere"]["pertinente"] is False


def test_regionale_sostituisce_nazionale_in_sicilia():
    strati = registro()
    esiti = [{"strato": "paesaggio_136", "esito": "interferenza"},
             {"strato": "sic_ppr_136", "esito": "interferenza", "nota": ""},
             {"strato": "sar_ppr_136", "esito": "nessuna"}]
    out = applica(esiti, strati, {"regione": "Sicilia"})
    ids = [e["strato"] for e in out]
    assert ids == ["sic_ppr_136"] and out[0]["sostituisce"] == ["paesaggio_136"]


# ------------------------------------------------------------------------------------------------ Sardegna
def test_reticolo_e_fasce_30ter():
    fs = _json("sardegna_strahler.json")["features"]
    ret = sardegna.righe_fonte("sar_reticolo", fs)
    assert len(ret) == 3 and all(g.geom_type in ("LineString", "MultiLineString") for g, *_ in ret)
    assert all(a["fascia_str"] == 10 for *_x, a in ret)
    fasce = sardegna.righe_fonte("sar_pai_fascia_30ter", fs)
    assert len(fasce) == 3 and all(g.geom_type in ("Polygon", "MultiPolygon") for g, *_ in fasce)
    from fv_vincoli.archivio import in_metri
    for (g, n, t, _a), f in zip(fasce, fs):
        linea = in_metri(shapely.geometry.shape(f["geometry"]))
        assert t == "fascia di 10 m" and "10 m per parte" in n
        assert in_metri(g).area == pytest.approx(2 * 10 * linea.length + 3.14 * 100, rel=0.15)


def test_sardegna_altri_strati():
    el = sardegna.righe_fonte("sar_elettrodotti", _json("sardegna_rete_elettrica.json")["features"])
    assert el and all("150 kV" in n for _g, n, _t, _a in el)
    pts = sardegna.righe_fonte("sar_ppr_143_beni", _json("sardegna_143_pts.json")["features"])
    assert len(pts) == 2 and all(g.geom_type in ("Point", "MultiPoint") for g, *_ in pts)
    assert sardegna.righe_fonte("sar_ppr_136", _json("sardegna_143_pts.json")["features"]) == []   # punti no
    b136 = sardegna.righe_fonte("sar_ppr_136", _json("sardegna_art136.json")["features"])
    assert len(b136) == 1 and "GUSPINI" in b136[0][1] and b136[0][3]["cod_sitap"] == "200036"
    vi = sardegna.righe_fonte("sar_vincolo_idrogeologico", _json("sardegna_vincolo_idro.json")["features"])
    assert len(vi) == 1 and "normativa" in vi[0][3]


def test_wfs_a_pagine_con_riquadro():
    fs = _json("sardegna_strahler.json")["features"]

    def pagina(p):
        i = int(p["startIndex"])
        return {"features": fs[i:i + 2], "totalFeatures": len(fs)}

    c = ClientFinto({"elemento_idrico_strahler": pagina})
    pagine = list(sardegna.wfs_pagine("dbu:elemento_idrico_strahler", c, bbox=(8.9, 39.9, 8.92, 39.92), pagina=2))
    assert [len(x) for x in pagine] == [2, 1]
    p = c.chiamate[0][1]
    assert p["srsName"] == "EPSG:4326" and p["bbox"].endswith(",EPSG:4326")


# ------------------------------------------------------------------------------------------------ allegati
def test_allegato_2_isole_e_calabria():
    from fv_vincoli.allegati import verifiche
    cal = {v["id"] for v in verifiche({"regione": "Calabria", "esiti": []})["voci"]}
    assert {"cal_piano_paesaggistico", "cal_vincolo_idrogeologico", "cal_siti_contaminati",
            "cal_reticolo_demanio"} <= cal
    sic = {v["id"] for v in verifiche({"regione": "Sicilia", "esiti": []})["voci"]}
    assert {"sic_vincolo_idrogeologico", "sic_siti_contaminati", "sic_trazzere_copertura"} <= sic
    assert "piano_paesaggistico" not in sic                  # la Sicilia ha ora un modulo regionale
    sar = {v["id"] for v in verifiche({"regione": "Sardegna", "esiti": []})["voci"]}
    assert {"sar_lr20_cartografia", "sar_siti_contaminati"} <= sar
    assert not any(x.startswith("cal_") for x in sar | sic)
