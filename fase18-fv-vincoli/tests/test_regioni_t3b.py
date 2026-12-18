"""Prove della tappa 3b (Basilicata, Puglia, Umbria): convenzione `regione`/`sostituisce` del registro, adattatori con
servizi FINTI (nessuna rete), archivi sintetici, idoneità con la cartografia dell'Umbria."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
from shapely.geometry import Point, box

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import analisi as FA, archivio as FR, idonee, regioni as RG  # noqa: E402
from fv_vincoli.regioni import basilicata as BAS, puglia as PUG, umbria as UMB  # noqa: E402

CAMPIONI = QUI / "campioni"
T = box(16.5194, 40.8486, 16.5230, 40.8508)            # terreno sintetico in Murgia (Altamura)

NAZ = {"id": "paesaggio_136", "nome": "Art. 136 (nazionale)", "gruppo": "paesaggio", "effetto": "condiziona",
       "fonte": "SITAP", "licenza": "non dichiarata", "modulo": "prova_naz", "fascia_m": 0.0, "vicino_m": 500.0}
REG = {"id": "pug_pptr_bp_136", "nome": "PPTR art. 136", "gruppo": "paesaggio", "effetto": "condiziona",
       "effetto_prudente": "esclude", "fonte": "SIT Puglia", "licenza": "IODL 2.0", "modulo": "regioni.puglia",
       "fascia_m": 0.0, "vicino_m": 500.0, "regione": "Puglia", "copertura": "Puglia", "sostituisce": ["paesaggio_136"],
       "mostrabile": True}
UCP = {**REG, "id": "pug_pptr_ucp_esclude", "nome": "PPTR UCP (esclude)", "effetto": "esclude", "sostituisce": []}


def es(sid, esito="nessuna", **k):
    return {"strato": sid, "nome": sid, "gruppo": "paesaggio", "effetto": "condiziona", "esito": esito, "quota": 0.0, **k}


# ------------------------------------------------------------------------------------------------ registro
def test_registro_regionale_coerente():
    strati = FV.registro()
    ids = {s["id"] for s in strati}
    miei = [s for s in strati if s["modulo"].startswith("regioni.")]
    assert len(miei) >= 25
    for s in miei:
        assert s.get("regione") in ("Puglia", "Basilicata", "Umbria", "Emilia-Romagna", "Toscana", "Lombardia",
                                    "Trentino-Alto Adige"), s["id"]
        # (18/12/2026) strati delle province autonome: copertura = la provincia
        assert s["copertura"] == s["regione"] or (s.get("provincia") and s["provincia"] in s["copertura"]), s["id"]
        # reticolo_polizia_idraulica: strato nazionale da OSM di un altro agente dello stesso giorno (unione dei rami)
        assert all(x in ids or x in ("reticolo_polizia_idraulica",) for x in s.get("sostituisce") or []), s["id"]
        assert FV.modulo(s["modulo"]) is not None, s["modulo"]
        if "non dichiarata" in s["licenza"] or "da verificare" in s["licenza"]:
            assert s["mostrabile"] is False, s["id"]
    # una sola fonte regionale per tema nazionale dentro la stessa regione
    visti = {}
    for s in miei:
        for x in s.get("sostituisce") or []:
            k = (s["regione"], s.get("provincia"), x)
            assert k not in visti, (s["id"], visti.get(k))
            visti[k] = s["id"]
    assert FV.modulo("regioni.non_esiste") is None and FV.modulo("regioni..x") is None


# ------------------------------------------------------------------------------------------------ sostituzioni
def test_applica_sostituisce_dentro_la_regione():
    esiti = [es("paesaggio_136", "interferenza", quota=0.3), es("pug_pptr_bp_136", "nessuna"),
             es("pug_pptr_ucp_esclude", "vicino")]
    out = RG.applica(esiti, [NAZ, REG, UCP], {"regione": "Puglia"})
    ids = [e["strato"] for e in out]
    assert ids == ["pug_pptr_bp_136", "pug_pptr_ucp_esclude"]
    assert out[0]["sostituisce"] == ["paesaggio_136"] and "prevale" in out[0]["nota"]


def test_applica_ripiego_nazionale_se_manca_il_regionale():
    esiti = [es("paesaggio_136", "interferenza"), es("pug_pptr_bp_136", "non_disponibile", nota="archivio non ancora preparato")]
    out = RG.applica(esiti, [NAZ, REG], {"comune_istat": "072004"})     # Altamura: regione dal codice ISTAT
    assert [e["strato"] for e in out] == ["paesaggio_136", "pug_pptr_bp_136"]
    assert "Si usano gli strati nazionali" in out[1]["nota"]


def test_applica_fuori_regione_e_regione_ignota():
    esiti = [es("paesaggio_136", "interferenza"), es("pug_pptr_bp_136", "interferenza"),
             es("pug_pptr_ucp_esclude", "nessuna")]
    fuori = RG.applica(esiti, [NAZ, REG, UCP], {"regione": "Emilia-Romagna"})
    assert [e["strato"] for e in fuori] == ["paesaggio_136"]
    ignota = RG.applica(esiti, [NAZ, REG, UCP], {})
    assert [e["strato"] for e in ignota] == ["paesaggio_136", "pug_pptr_bp_136"]   # niente sostituzioni, niente «nessuna»


@pytest.fixture()
def dati(tmp_path):
    FR.scrivi_archivio(tmp_path / "paesaggio_136.sqlite", {"id": "paesaggio_136"},
                       [(box(16.519, 40.848, 16.521, 40.851), "Vincolo SITAP", "136", {})])
    FR.scrivi_archivio(tmp_path / "pug_pptr_bp_136.sqlite", {"id": "pug_pptr_bp_136", "mostrabile": "true"},
                       [(box(16.5215, 40.848, 16.524, 40.851), "Immobili e aree: Murgia", "art. 136", {})])
    return tmp_path


def test_analisi_con_strati_regionali(dati, monkeypatch):
    vero = FV.modulo

    def solo_regioni(n):
        return vero(n) if n and n.startswith("regioni") else None
    monkeypatch.setattr(FA, "modulo", solo_regioni)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", solo_regioni)
    strati = [NAZ, REG, UCP]
    d = FA.analizza(T, 900, dati=dati, strati=strati, regione="Puglia")
    ids = {e["strato"]: e for e in d["esiti"]}
    assert "paesaggio_136" not in ids and ids["pug_pptr_bp_136"]["esito"] == "interferenza"
    assert ids["pug_pptr_ucp_esclude"]["esito"] == "non_disponibile"         # archivio regionale mancante: lo dice
    assert d["aree"]["prudente"]["terra"]["utile_m2"] < d["aree"]["norma"]["terra"]["utile_m2"]
    e = FA.analizza(T, 900, dati=dati, strati=strati, regione="Emilia-Romagna")
    assert {x["strato"] for x in e["esiti"]} == {"paesaggio_136"}


def test_valuta_regionale_fuori_regione(dati):
    out = PUG.valuta(T, {"dati": dati, "regione": "Toscana"})
    assert out and all(e["esito"] == "nessuna" and e.get("pertinente") is False for e in out)
    dentro = {e["strato"]: e for e in PUG.valuta(T, {"dati": dati, "regione": "Puglia"})}
    assert dentro["pug_pptr_bp_136"]["esito"] == "interferenza"
    assert dentro["pug_pptr_bp_136"]["letture"]["prudente"]["effetto"] == "esclude"
    assert dentro["pug_rr24_non_idonee"]["esito"] == "non_disponibile"


# ------------------------------------------------------------------------------------------------ Puglia: adattatori
STRATI_PPTR = [
    {"id": 2, "name": "PPTR aggiornato alla DGR 1155/2026", "subLayerIds": [6, 16], "parentLayerId": -1},
    {"id": 6, "name": "6.1.1 Componenti Geomorfologiche", "subLayerIds": [8, 14], "parentLayerId": 2},
    {"id": 8, "name": "Lame e gravine", "subLayerIds": None, "parentLayerId": 6},
    {"id": 14, "name": "Versanti", "subLayerIds": None, "parentLayerId": 6},
    {"id": 16, "name": "Beni paesaggistici", "subLayerIds": [19, 23, 41], "parentLayerId": 2},
    {"id": 19, "name": "Fiumi e torrenti, acque pubbliche", "subLayerIds": None, "parentLayerId": 16},
    {"id": 23, "name": "Vincolo idrogeologico", "subLayerIds": None, "parentLayerId": 16},
    {"id": 41, "name": "Immobili e aree di notevole interesse pubblico", "subLayerIds": None, "parentLayerId": 16},
    {"id": 65, "name": "PPTR aggiornato alla DGR 328/2026", "subLayerIds": [66], "parentLayerId": -1},
    {"id": 66, "name": "Immobili e aree di notevole interesse pubblico", "subLayerIds": None, "parentLayerId": 65},
]


def _quadrato(x, y, d=0.002, **p):
    return {"type": "Feature", "properties": p,
            "geometry": {"type": "Polygon", "coordinates": [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]]}}


def test_pptr_gruppo_recente_e_parti(monkeypatch):
    nome, foglie = PUG.gruppo_pptr_recente(STRATI_PPTR)
    assert nome.endswith("1155/2026") and [s["id"] for s in foglie] == [8, 14, 19, 23, 41]
    chiesti = []

    def finto(url, c=None, where="1=1", bbox=None, **k):
        chiesti.append(int(url.rsplit("/", 1)[1]))
        return [_quadrato(16.52, 40.85, DENOMINAZI="Gravina di Picciano", NOME_COM="Matera", NORMA="art. 7")]
    monkeypatch.setattr(PUG, "arcgis_features", finto)
    r136, info = PUG.righe_pptr("bp_136", c=object(), strati_servizio=STRATI_PPTR)
    assert chiesti == [41] and r136[0][2].startswith("art. 136") and "1155/2026" in info["edizione"]
    chiesti.clear()
    ucp, _ = PUG.righe_pptr("ucp", c=object(), strati_servizio=STRATI_PPTR)
    assert chiesti == [8, 14] and ucp[0][1] == "Lame e gravine: Gravina di Picciano" and ucp[1][2] == "UCP – Versanti"
    chiesti.clear()
    PUG.righe_pptr("vincolo", c=object(), strati_servizio=STRATI_PPTR)
    assert chiesti == [23]


def test_incendi_csv_e_stato_impianti():
    testo = ("﻿DATA;COMUNE;LOCALITA';LAT;LONG;TIPOLOGIA;CODICE COL;PROV;ANNO\n"
             "2024-04-07;Gravina in Puglia;C.da Albanello;40.788722;16.438278;Bosco;Arancione;BARI;2024\n"
             "2024-05-06;Altamura;Sant'Antonio;40.88;16.68025;Macchia;Arancione;BARI;2024\n"
             "2024-05-06;Errore;X;0;0;Bosco;;;2024\n")
    r, info = PUG.righe_incendi(testo)
    assert len(r) == 2 and r[0][0].equals(Point(16.438278, 40.788722)) and "C.da Albanello" in r[0][1] and r[0][2] == "2024"
    assert len(PUG.righe_incendi(testo, bbox=(16.6, 40.8, 16.7, 40.9))[0]) == 1
    assert PUG._stato({"STATO_IMPIANTO": "REALIZZATO"}) == "realizzato"
    assert PUG._stato({"STATO_IMPIANTO": "NON REALIZZATO", "STATO_PRATICA_AUTORIZZAZIONE": "AUTORIZZATO"}) == "autorizzato"
    assert PUG._stato({"STATO_PRATICA_AUTORIZZAZIONE": "DECADUTO"}) == "decaduto"
    assert PUG._stato({"STATO_PRATICA_AUTORIZZAZIONE": "IN VALUTAZIONE"}) == "in_iter"


def test_impianti_autorizzati_per_fascia(tmp_path):
    righe = [(box(16.530, 40.850, 16.532, 40.852), "FV 1", "fotovoltaico", {"stato": "realizzato", "id_autor": "A1"}),
             (box(16.533, 40.850, 16.534, 40.851), "FV 1b", "fotovoltaico", {"stato": "realizzato", "id_autor": "A1"}),
             (box(16.580, 40.850, 16.590, 40.860), "FV 2", "fotovoltaico", {"stato": "autorizzato", "id_autor": "A2"}),
             (box(16.700, 40.850, 16.701, 40.851), "Eolico", "eolico", {"stato": "in_iter", "id_autor": "E1"})]
    FR.scrivi_archivio(tmp_path / "pug_impianti_fer_2122.sqlite", {"id": "pug_impianti_fer_2122"}, righe)
    r = PUG.impianti_autorizzati(T, {"dati": tmp_path}, fasce_km=[1, 5, 20])
    assert r["disponibile"]
    f1, f5, f20 = r["fasce"]
    assert f1["per_stato"]["fotovoltaico"]["realizzato"]["n"] == 1          # due poligoni, un impianto
    assert "autorizzato" not in f1["per_stato"]["fotovoltaico"] and f5["per_stato"]["fotovoltaico"]["autorizzato"]["n"] == 1
    assert f20["per_stato"]["eolico"]["in_iter"]["n"] == 1 and "eolico" not in f5["per_stato"]
    assert not PUG.impianti_autorizzati(T, {"dati": tmp_path / "vuota"})["disponibile"]


# ------------------------------------------------------------------------------------------------ Basilicata
CAPS = """<?xml version="1.0"?><WFS_Capabilities><FeatureTypeList>
<FeatureType><Name>ppr:beni_paesaggistici_136</Name><Title>Beni paesaggistici art. 136</Title></FeatureType>
<FeatureType><Name>ppr:beni_paesaggistici_art142_g</Name><Title>Boschi</Title></FeatureType>
<FeatureType><Name>ppr:beni_paesaggistici_art142m_ope_legis_2024</Name><Title>Zone archeologiche art. 142m</Title></FeatureType>
</FeatureTypeList></WFS_Capabilities>"""


def test_basilicata_typenames_e_righe(monkeypatch):
    tn = RG.typenames_da_capabilities(CAPS)
    assert tn[0] == ("ppr:beni_paesaggistici_136", "Beni paesaggistici art. 136")
    assert RG.scegli(tn, ["ppr:beni_paesaggistici_136", "ppr:beni_parchi_rimembranza_art136"], ["136"]) == ["ppr:beni_paesaggistici_136"]
    # nome cambiato sul server: si ritrova con le parole chiave
    assert RG.scegli(tn, ["ppr:beni_paesaggistici_art142m_ope_legis"], ["142m"]) == ["ppr:beni_paesaggistici_art142m_ope_legis_2024"]
    monkeypatch.setattr(BAS, "wfs_typenames", lambda url, c=None: tn)
    monkeypatch.setattr(BAS, "wfs_features_a_pagine", lambda url, n, c=None, bbox=None, **kw: iter([[_quadrato(16.40, 40.47, DENOMINAZI="Bosco di Ferrandina")]]))
    righe, info = BAS.righe_fonte("bas_ppr_142_boschi", c=object())
    assert info["typenames"] == ["ppr:beni_paesaggistici_art142_g"] and righe[0][1].endswith("Bosco di Ferrandina")
    monkeypatch.setattr(BAS, "wfs_typenames", lambda url, c=None: [])
    with pytest.raises(RuntimeError, match="nessun typeName"):
        BAS.righe_fonte("bas_ppr_136", c=object(), capabilities={})


def test_basilicata_costruisci_con_servizio_che_non_risponde(tmp_path, monkeypatch):
    def guasto(url, c=None):
        raise RuntimeError("503")
    monkeypatch.setattr(BAS, "wfs_typenames", guasto)
    monkeypatch.setattr(BAS, "client", lambda t=0: object())
    out = BAS.scarica(tmp_path, solo=["bas_ppr_136", "bas_ppr_142_boschi"])
    assert set(out) == {"bas_ppr_136", "bas_ppr_142_boschi"} and all(str(v).startswith("errore") for v in out.values())
    assert not list(tmp_path.glob("*.sqlite"))


# ------------------------------------------------------------------------------------------------ Umbria
def test_umbria_scelta_strati_e_senza_url(tmp_path, monkeypatch):
    strati = [{"id": 0, "name": "Aree idonee fotovoltaico"}, {"id": 1, "name": "Aree non idonee"},
              {"id": 2, "name": "Zone di accelerazione terrestri"}, {"id": 3, "name": "Gruppo", "subLayerIds": [0]}]
    assert [s["id"] for s in UMB._scelti_arcgis(strati, ["idone"])] == [0]
    assert [s["id"] for s in UMB._scelti_arcgis(strati, ["accelera"])] == [2]
    monkeypatch.delenv("FV_UMBRIA_URL", raising=False)
    assert "servizio non indicato" in UMB.scarica(tmp_path)["regioni.umbria"]


def test_umbria_strati_dai_gruppi_del_siat():
    """(07/12/2026) Struttura vera di public/WEBGIS_IMPFER_ETRS89_UTM33N: le parole chiave stanno nei gruppi; si prendono
    solo gli strati areali del gruppo del fotovoltaico, non i gruppi vuoti, i punti, l'eolico o le tutele."""
    P, A = "esriGeometryPoint", "esriGeometryPolygon"
    def g(i, n, p, sub):
        return {"id": i, "name": n, "parentLayerId": p, "subLayerIds": sub, "type": "Group Layer"}
    def f(i, n, p, geo=A):
        return {"id": i, "name": n, "parentLayerId": p, "subLayerIds": None, "type": "Feature Layer", "geometryType": geo}
    strati = [g(0, "IMPIANTI FOTOVOLTAICI", -1, [1, 7, 18]),
              g(1, "Aree di accelerazione di cui all'art.12 del Dlgs 190/2024", 0, [2, 4]), f(2, "Aree industriali - ZAT", 1),
              g(4, "Cave dismesse DGR 1243/2025 - ZAT", 1, [5, 6]), f(5, "Rappresentazione puntuale", 4, P),
              f(6, "Rappresentazione areale ", 4),
              g(7, "Aree idonee di cui all'art.11 bis del Dlgs 190/2024 (in implementazione - dato parziale) ", 0, [8, 13]),
              g(8, "Art. 11 bis c.1 lett. a) Impianti installati ", 7, [9, 10]),
              f(9, "Impianti AU installati - Centroidi", 8, P), f(10, "Impianti AU intallati", 8),
              f(13, "Aree Siti Contaminati", 7),
              g(18, "Ulteriori aree idonee regionali di cui all'art.3 della L.r. 7/2025", 0, [19]),
              {"id": 19, "name": "Art. 3 c.1 lett. h) - Aree adiacenti tracciati viari", "parentLayerId": 18, "subLayerIds": []},
              g(31, "IMPIANTI EOLICI", -1, [33]), g(33, "Aree idonee di cui all'art.11 bis", 31, [37]),
              f(37, "Aree Siti Contaminati", 33),
              g(62, "TUTELE", -1, [63]), f(63, "BENI PAESAGGISTICI art. 136", 62)]
    assert [s["id"] for s in UMB._scelti_arcgis(strati, ["idone"])] == [10, 13]
    assert [s["id"] for s in UMB._scelti_arcgis(strati, ["accelera"])] == [2, 6]
    senza_tipo = [{k: v for k, v in s.items() if k not in ("type", "geometryType")} for s in strati]   # solo ?f=json
    assert [s["id"] for s in UMB._scelti_arcgis(senza_tipo, ["idone"])] == [10, 13]


def test_umbria_idoneita_da_confermare():
    d = json.loads((CAMPIONI / "esiti_er_bonifica_100.json").read_text(encoding="utf-8"))
    esiti, ctx = d["esiti"], {**d["ctx"], "comune_istat": "054039", "regione": ""}   # Perugia
    for e in esiti:
        if e["strato"] in ("paesaggio_136",):
            e.update({"esito": "nessuna", "distanza_m": 2000.0})
    esiti = copy.deepcopy(esiti) + [{"strato": "umb_aree_idonee", "nome": "Aree idonee Umbria", "gruppo": "idonee",
                                     "effetto": "idonea", "esito": "interferenza", "quota": 1.0, "area_m2": 1000.0,
                                     "distanza_m": 0.0, "elementi": [], "fonte": "Regione Umbria – WebGIS",
                                     "licenza": "da verificare"}]
    r = idonee.classifica(esiti, ctx)
    assert r["regione"] == "Umbria"
    c = next(x for x in r["criteri"] if x["id"] == "umb_cartografia_idonee")
    assert c["soddisfatto"] is True and r["classe"] in ("idonea_da_confermare", "da_verificare")
    assert r["classe"] != "idonea"


def test_regole_puglia_aggiornate():
    d = idonee.carica_regole()
    r = {x["id"]: x for x in d["regola"]}
    assert r["pug_stazioni_300"]["stato"] == "vigente" and "n. 26" in r["pug_stazioni_300"]["codice"]
    assert r["pug_stazioni_300"]["affidabilita"] == "media"
    assert {"pug_lr26_agricolo", "pug_rr24_informa", "umb_cartografia_idonee", "umb_lr7_informa"} <= set(r)
    assert "pug_sin" in d["ruoli"]["sin"] and "bas_ppr_142_*" in d["ruoli"]["beni_tutelati"]


def test_umbria_strati_dal_campione_vero_di_layers():
    """(07/12/2026) Risposta vera di /layers del SIAT (gruppo in `parentLayer: {id}`): sul server la scelta tornava vuota."""
    strati = json.loads((CAMPIONI / "umbria_siat_layers.json").read_text(encoding="utf-8"))["layers"]
    assert [s["id"] for s in UMB._scelti_arcgis(strati, ["idone"])] == [10, 12, 13, 16, 17]
    assert [s["id"] for s in UMB._scelti_arcgis(strati, ["accelera"])] == [2, 3, 6]


def test_certificato_intermedio_del_siat_umbro():
    """(07/12/2026) Il SIAT non manda l'intermedio DigiCert: httpx falliva con «unable to get local issuer certificate».
    Il client della fase 18 aggiunge gli intermedi di fv_vincoli/certificati alle radici di certifi (controllo acceso)."""
    import ssl
    from fv_vincoli import scaricatori as S
    ctx = S.contesto_ssl()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
    nomi = [dict(x[0] for x in c["subject"]).get("commonName") for c in ctx.get_ca_certs()]
    assert "DigiCert Global G2 TLS RSA SHA256 2020 CA1" in nomi and "DigiCert Global Root G2" in nomi
    c = S.client(10)
    try:
        assert c is not None
    finally:
        c.close()


def test_arcgis_blocchi_rifiutati_si_dividono(monkeypatch):
    """(07/12/2026) SIT Puglia, siti contaminati: 400 «Unable to complete operation» con 200 identificativi, risposta
    giusta con 20. Lo scarico divide il blocco a metà finché passa, senza passare a `where IN`."""
    from fv_vincoli import regioni as RG
    monkeypatch.setattr(RG.time, "sleep", lambda s: None)
    chieste = []

    class Risp:
        def __init__(self, d):
            self.d = d
        def raise_for_status(self):
            pass
        def json(self):
            return self.d

    class Finto:
        def get(self, url, params=None):
            if params.get("returnIdsOnly"):
                return Risp({"objectIdFieldName": "OBJECTID", "objectIds": list(range(1, 394))})
            assert "where" not in params
            ids = params["objectIds"].split(",")
            chieste.append(len(ids))
            if len(ids) > 30:
                return Risp({"error": {"code": 400, "message": "Unable to complete operation."}})
            return Risp({"features": [{"attributes": {"OBJECTID": int(i)}, "geometry": {"x": 16.0, "y": 41.0}} for i in ids]})

    out = RG.arcgis_features("https://esempio/MapServer/0", Finto(), pausa=0)
    assert sorted(f["properties"]["OBJECTID"] for f in out) == list(range(1, 394))
    assert max(n for n in chieste if n <= 30) <= 30


def test_geojson_arcgis_blocchi_rifiutati_si_dividono(monkeypatch):
    """(07/12/2026) Stesso caso di `arcgis_features` nel secondo scaricatore (siti in bonifica, `strati_rischi`)."""
    from fv_vincoli import scaricatori as S
    monkeypatch.setattr(S.time, "sleep", lambda s: None)

    class Risp:
        def __init__(self, d):
            self.d = d
        def raise_for_status(self):
            pass
        def json(self):
            return self.d

    class Finto:
        def get(self, url, params=None):
            if params.get("returnIdsOnly"):
                return Risp({"objectIds": list(range(1, 394))})
            ids = params["objectIds"].split(",")
            if len(ids) > 30:
                return Risp({"error": {"code": 400, "message": "Unable to complete operation."}})
            return Risp({"features": [{"attributes": {"OBJECTID": int(i)}, "geometry": {"x": 16.0, "y": 41.0}} for i in ids]})

    out = S.geojson_arcgis("https://esempio/MapServer/0", Finto(), pausa=0)
    assert sorted(f["properties"]["OBJECTID"] for f in out) == list(range(1, 394))


def test_basilicata_rsdi_in_https():
    """La RSDI della Basilicata risponde al server solo in https (07/12/2026): nessun indirizzo http nella fase 18."""
    from pathlib import Path
    radice = Path(__file__).resolve().parents[1] / "fv_vincoli"
    for f in [radice / "registro.toml", radice / "strati_rischi.py", radice / "regioni" / "basilicata.py"]:
        assert "http://rsdi.regione.basilicata.it" not in f.read_text(encoding="utf-8"), f.name
    from fv_vincoli.regioni import basilicata
    assert basilicata.RSDI.startswith("https://")


def test_wfs_a_pagine_maxfeatures_e_startindex():
    """(07/12/2026) i boschi della Basilicata in una sola risposta facevano uccidere il processo: ora a pagine."""
    tutte = [_quadrato(16.0 + i / 100, 40.5) for i in range(7)]
    chieste = []

    class Risposta:
        def __init__(self, d): self.d = d
        def raise_for_status(self): pass
        def json(self): return self.d

    class Client:
        def get(self, url, params=None):
            a, n = int(params["startIndex"]), int(params["maxFeatures"])
            chieste.append((a, n))
            return Risposta({"type": "FeatureCollection", "totalFeatures": len(tutte), "features": tutte[a:a + n]})

    pagine = list(RG.wfs_features_a_pagine("https://x/ows", "ppr:boschi", Client(), pagina=3))
    assert [len(p) for p in pagine] == [3, 3, 1] and chieste == [(0, 3), (3, 3), (6, 3)]
