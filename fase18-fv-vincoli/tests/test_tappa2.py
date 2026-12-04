"""Prove della tappa 2 della fase 18 (01/12/2026): paesaggio e beni culturali ad uso interno, alluvioni e IFFI in CC BY-SA.

- verifica dei nomi degli strati del SITAP e del Geoportale nazionale dai GetCapabilities (campioni sintetici) e
  correzioni applicate da scarico e costruzione; zone di prova (Murgia, Rimini);
- «solo elaborazioni»: nessuna geometria di uno strato `mostrabile = false` esce dall'analisi (solo il retino unico,
  dentro il terreno);
- licenza dei risultati (CC BY-SA 4.0 solo se alluvioni o IFFI trovano qualcosa, anche per l'area utile: D16);
- nota «cartografia ricognitiva, non certificativa» e usi civici «da chiedere al Comune».
Nessuna rete.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

shapely = pytest.importorskip("shapely")
pytest.importorskip("pyproj")
from shapely.geometry import box, shape  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fv_vincoli as FV  # noqa: E402
from fv_vincoli import analisi as FA, archivio as FR, avvisi as AV, strati_ambiente as A, strati_paesaggio as P  # noqa: E402

CAMPIONI = Path(__file__).with_name("campioni")
T = box(16.450, 40.800, 16.456, 40.804)                           # terreno nella Murgia (~25 ha)
# strato non mostrabile (licenza non dichiarata) che attraversa il terreno: i suoi vertici stanno tutti FUORI dal terreno
# e hanno decimali riconoscibili, così si può cercarli in tutta la risposta
VINCOLO = shapely.Polygon([(16.4471234, 40.7981234), (16.4531234, 40.7981234), (16.4531234, 40.8061234),
                           (16.4471234, 40.8061234)])
FIUME = box(16.4581234, 40.7991234, 16.4585234, 40.8051234)       # a ~170 m: solo «vicino», fuori dal terreno
VERTICI = [f"{x:.7f}" for g in (VINCOLO, FIUME) for x, y in g.exterior.coords] + \
          [f"{y:.7f}" for g in (VINCOLO, FIUME) for x, y in g.exterior.coords]


def _strato(sid, gruppo, effetto, prudente=None, mostrabile=False, licenza="non dichiarata (SITAP, MiC)", **k):
    return {"id": sid, "nome": sid.replace("_", " "), "gruppo": gruppo, "effetto": effetto,
            "effetto_prudente": prudente or effetto, "fascia_m": 0.0, "vicino_m": 500.0, "fonte": "prova", "url": "",
            "licenza": licenza, "attribuzione": "", "mostrabile": mostrabile, "modulo": "strati_prova", "norma": "n", **k}


STRATI = [
    _strato("paesaggio_136", "paesaggio", "condiziona", "esclude"),
    _strato("paesaggio_142_acque", "paesaggio", "condiziona", "esclude", fascia_m=150.0),
    _strato("paesaggio_142_usi_civici", "paesaggio", "condiziona", "esclude"),         # archivio che manca
    _strato("beni_culturali_vincolati", "beni_culturali", "condiziona", "esclude"),
    _strato("alluvioni_p3", "rischi", "esclude", mostrabile=True, licenza="CC BY-SA 4.0"),
    _strato("iffi_frane", "rischi", "segnala", "condiziona", mostrabile=True, licenza="CC BY-SA 4.0"),   # manca
]


@pytest.fixture(autouse=True)
def senza_moduli_veri(monkeypatch):
    """Solo la valutazione generica degli archivi: nessun modulo degli altri agenti (sole.py chiamerebbe PVGIS)."""
    monkeypatch.setattr(FA, "modulo", lambda n: None)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: None)


@pytest.fixture()
def dati(tmp_path):
    d = tmp_path / "fv_vincoli"
    FR.scrivi_archivio(d / "paesaggio_136.sqlite", {"id": "paesaggio_136", "mostrabile": "false"},
                       [(VINCOLO, "AREA PANORAMICA DI PROVA", "art. 136", {})])
    FR.scrivi_archivio(d / "paesaggio_142_acque.sqlite", {"id": "paesaggio_142_acque", "mostrabile": "false"},
                       [(FIUME, "TORRENTE DI PROVA", "art. 142 c. 1 c", {})])
    FR.scrivi_archivio(d / "beni_culturali_vincolati.sqlite", {"id": "beni_culturali_vincolati", "mostrabile": "false"},
                       [(shapely.Point(16.4601234, 40.8021234), "MASSERIA DI PROVA", "bene", {})])
    FR.scrivi_archivio(d / "alluvioni_p3.sqlite", {"id": "alluvioni_p3", "licenza": "CC BY-SA 4.0"},
                       [(box(16.50, 40.85, 16.51, 40.86), "P3", "alluvione", {})])       # lontano: «nessuna»
    return d


def _geometrie(x, percorso=""):
    """(percorso, geometria) di tutte le geometrie GeoJSON di una risposta."""
    if isinstance(x, dict):
        if isinstance(x.get("type"), str) and "coordinates" in x:
            yield percorso, x
            return
        for k, v in x.items():
            yield from _geometrie(v, f"{percorso}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _geometrie(v, f"{percorso}[{i}]")


# ---------------------------------------------------------------------------------------------- 1. nomi del SITAP
CAP_GEOSERVER = """<?xml version="1.0" encoding="UTF-8"?>
<wfs:WFS_Capabilities version="2.0.0" xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:ows="http://www.opengis.net/ows/1.1">
 <FeatureTypeList>
  <FeatureType xmlns:sitap_public="x"><Name>sitap_public:wms_sitap_v1497_pol</Name><Title>v1497</Title></FeatureType>
  <FeatureType><Name>sitap_public:wms_sitap_v1497_lin</Name></FeatureType>
  <FeatureType><Name>sitap_public:WMS_SITAP_V1497_PUN</Name></FeatureType>
  <FeatureType><Name>sitap_ws:vw_vasvia_boschi_v2</Name></FeatureType>
  <FeatureType><Name>sitap_ws:tab_usi_civici</Name></FeatureType>
 </FeatureTypeList>
</wfs:WFS_Capabilities>"""
CAP_MAPSERVER = """<?xml version="1.0"?><WFS_Capabilities version="1.1.0" xmlns="http://www.opengis.net/wfs">
<FeatureTypeList><FeatureType><Name>IBA_2025</Name><Title>IBA</Title></FeatureType></FeatureTypeList></WFS_Capabilities>"""


def test_nomi_capabilities_wfs_2_e_1_1():
    assert AV is not None
    assert A.nomi_capabilities(CAP_GEOSERVER.encode())[:2] == ["sitap_public:wms_sitap_v1497_pol", "sitap_public:wms_sitap_v1497_lin"]
    assert A.nomi_capabilities(CAP_MAPSERVER.encode()) == ["IBA_2025"]
    with pytest.raises(IOError):
        A.nomi_capabilities(b"<HTML>Access Denied")


def test_verifica_nomi_corregge_e_applica(tmp_path, monkeypatch):
    fonti = [f for f in P.FONTI_PAESAGGIO if f.layer in ("sitap_public:wms_sitap_v1497_pol", "sitap_public:wms_sitap_v1497_pun",
                                                          "sitap_ws:vw_vasvia_boschi", "sitap_ws:tab_usi_civici",
                                                          "sitap_public:zone_altimetriche")]
    fonti += [f for f in A.FONTI if f.strato in ("iba", "ramsar")]
    chiesti = []

    def leggi(url):
        chiesti.append(url)
        if "IBA.map" in url:
            return CAP_MAPSERVER.encode()
        if "RAMSAR" in url:
            raise IOError("HTTP 403 Access Denied")
        return CAP_GEOSERVER.encode()
    r = A.verifica_nomi(fonti, tmp_path, leggi=leggi, pausa=0)
    assert len(chiesti) == 3 and all("request=GetCapabilities" in u for u in chiesti)
    assert "sitap_public:wms_sitap_v1497_pol" in r["ok"] and "IBA_2025" in r["ok"] and "sitap_ws:tab_usi_civici" in r["ok"]
    assert r["corretti"]["sitap_public:wms_sitap_v1497_pun"] == "sitap_public:WMS_SITAP_V1497_PUN"     # maiuscole
    assert r["corretti"]["sitap_ws:vw_vasvia_boschi"] == "sitap_ws:vw_vasvia_boschi_v2"               # molto simile
    assert "sitap_public:zone_altimetriche" in r["da_decidere"]                                       # nessun simile
    assert any("RAMSAR" in u for u in r["errori"])
    corr = A.leggi_correzioni(tmp_path)
    assert corr == r["corretti"]
    # lo scarico usa il nome corretto (e la cartella dei grezzi col nuovo nome), la costruzione la ritrova
    visti = []
    monkeypatch.setattr(A, "scarica_geoserver", lambda url, layer, cartella, bbox=None: (visti.append(layer), cartella.mkdir(parents=True), 1)[2])
    out = A.scarica_fonti([f for f in fonti if f.strato == "paesaggio_142_boschi"], tmp_path)
    assert visti == ["sitap_ws:vw_vasvia_boschi_v2"] and not out["errori"]
    assert (tmp_path / "paesaggio_142_boschi" / A.corretta(fonti[[f.strato for f in fonti].index("paesaggio_142_boschi")], corr).codice).is_dir()
    # un file di correzioni rovinato non rompe niente
    (tmp_path / A.CORREZIONI).write_text("{rotto", encoding="utf-8")
    assert A.leggi_correzioni(tmp_path) == {}


def test_zone_di_prova_e_riga_di_comando(tmp_path, capsys):
    for nome, (lon, lat) in (("murgia", (16.45, 40.80)), ("rimini", (12.5657, 44.0594))):
        x0, y0, x1, y1 = A.ZONE[nome]
        assert x0 < lon < x1 and y0 < lat < y1
        assert 30 < (x1 - x0) * 111.32 * 0.76 < 45 and 35 < (y1 - y0) * 111.32 < 45      # ~20 km attorno
    # costruzione ritagliata sulla Murgia dai campioni (come sul server dopo `scarica --zona murgia`)
    f136 = next(f for f in P.FONTI_PAESAGGIO if f.layer == "sitap_public:wms_sitap_v1497_pol")
    d = tmp_path / "lavoro" / "paesaggio_136" / f136.codice
    d.mkdir(parents=True)
    shutil.copy(CAMPIONI / "sitap_136.json", d / "sitap_136.json")
    pytest.importorskip("pyogrio")
    assert A.main(["costruisci", "--gruppo", "paesaggio", "--zona", "murgia", "--strati", "paesaggio_136",
                   "--lavoro", str(tmp_path / "lavoro"), "--dest", str(tmp_path / "dati")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["paesaggio"]["paesaggio_136"]["elementi"] >= 1
    info = FR.leggi_info(tmp_path / "dati" / "paesaggio_136.sqlite")
    assert info["mostrabile"] == "false" and "16.21" in info["copertura"]
    # verifica dalla riga di comando: servizi irraggiungibili → codice 1 e errori nell'uscita, niente file
    A_leggi = A._leggi
    try:
        A._leggi = lambda u, **k: (_ for _ in ()).throw(IOError("connessione chiusa"))
        assert A.main(["verifica", "--gruppo", "beni_culturali", "--lavoro", str(tmp_path / "l2")]) == 1
    finally:
        A._leggi = A_leggi
    out = json.loads(capsys.readouterr().out)
    assert out["errori"] and not (tmp_path / "l2" / A.CORREZIONI).exists()


# ---------------------------------------------------------------------------------------------- 2. solo elaborazioni
@pytest.mark.parametrize("lettura", ["norma", "prudente"])
def test_solo_elaborazioni_nell_analisi(dati, lettura):
    d = FA.analizza(T, 900, cer=False, dati=dati, strati=STRATI, lettura=lettura, regione="Puglia")
    testo = json.dumps(d)
    for v in VERTICI:                               # nessun vertice degli strati non mostrabili nella risposta
        assert v not in testo, v
    tutte = list(_geometrie(d))
    assert {p.split(".")[1] for p, _ in tutte} <= {"terreno", "utilizzabile", "esclusa", "aree"}
    dentro = T.buffer(AV.TOLLERANZA_GRADI)
    for p, g in tutte:
        assert shape(g).within(dentro), p           # tutto dentro il terreno: il retino non esce dal terreno
    es = {e["strato"]: e for e in d["esiti"]}
    assert es["paesaggio_136"]["esito"] == "interferenza" and es["paesaggio_142_acque"]["esito"] == "vicino"
    assert all(k not in str(es) for k in ("_geom", "coordinates"))
    a = d["aree"]
    # prudente: il vincolo non mostrabile esclude → area utile non disegnata, resta il retino unico; norma: condiziona
    assert (a["prudente"]["terra"]["geometria"] is None) and a["prudente"]["terra"]["geometria_riservata"]
    assert a["prudente"]["terra"]["esclusa_geometria"] is not None
    assert a["norma"]["terra"]["geometria"] is not None and a["norma"]["terra"]["esclusa_geometria"] is None
    if lettura == "prudente":
        assert d["utilizzabile"] is None and d["esclusa"] is not None


def test_solo_elaborazioni_toglie_geometrie_fuori_posto():
    r = {"terreno": shapely.geometry.mapping(T), "utilizzabile": shapely.geometry.mapping(T.buffer(-0.0001)),
         "esclusa": shapely.geometry.mapping(box(16.44, 40.79, 16.46, 40.81)),            # esce dal terreno
         "esiti": [{"strato": "x", "elementi": [{"nome": "a", "geometria": shapely.geometry.mapping(VINCOLO)}]}],
         "cumulo": {"impianti": [shapely.geometry.mapping(FIUME)]},
         "aree": {"norma": {"terra": {"geometria": None, "esclusa_geometria": shapely.geometry.mapping(T.buffer(-0.0002))}}}}
    tolti = AV.solo_elaborazioni(r, T)
    assert sorted(tolti) == ["cumulo.impianti[0]", "esclusa", "esiti[0].elementi[0].geometria"]
    assert r["esclusa"] is None and r["utilizzabile"] is not None and r["terreno"] is not None
    assert r["aree"]["norma"]["terra"]["esclusa_geometria"] is not None
    assert AV.solo_elaborazioni(r, T) == []


# ---------------------------------------------------------------------------------------------- 3. licenza CC BY-SA
def test_licenza_cc_by_sa_solo_se_lo_strato_trova_qualcosa(dati):
    """D16 (decisione di Paolo, 02/12/2026): CC BY-SA solo se uno strato CC BY-SA trova qualcosa (interferenza, fascia,
    vicino), non se è solo letto con esito «nessuna interferenza»; GeoJSON allineato alla relazione."""
    d = FA.analizza(T, 900, cer=False, dati=dati, strati=STRATI, regione="Puglia")
    lic = d["licenze"]                                     # alluvioni lontane: «nessuna» → CC BY
    assert lic["relazione"] == lic["numeri"] == lic["area_utile"] == "CC BY 4.0" and not lic["strati_sa"]
    # alluvioni vicine (entro 500 m): «vicino» → CC BY-SA per relazione, CSV e GeoJSON
    FR.scrivi_archivio(dati / "alluvioni_p3.sqlite", {"id": "alluvioni_p3", "licenza": "CC BY-SA 4.0"},
                       [(box(16.4575, 40.800, 16.458, 40.804), "P3", "alluvione", {})])
    d = FA.analizza(T, 900, cer=False, dati=dati, strati=STRATI, regione="Puglia")
    lic = d["licenze"]
    assert lic["relazione"] == lic["numeri"] == lic["area_utile"] == "CC BY-SA 4.0"
    assert [x["strato"] for x in lic["strati_sa"]] == ["alluvioni_p3"]          # IFFI non disponibile: non usato
    assert "by-sa/4.0" in lic["url"] and "stessa licenza" in lic["testo"] and "GeoJSON" in lic["testo"]
    assert FA.licenza_area_utile({"tagliata_da": []}, d) == "CC BY-SA 4.0"
    # senza l'archivio delle alluvioni (esito «non disponibile») niente SA
    (dati / "alluvioni_p3.sqlite").unlink()
    d = FA.analizza(T, 900, cer=False, dati=dati, strati=STRATI, regione="Puglia")
    assert d["licenze"]["relazione"] == "CC BY 4.0" and not d["licenze"]["strati_sa"]


def test_licenze_con_cumulo_nc():
    es = [{"strato": "iffi_frane", "nome": "IFFI", "esito": "vicino", "licenza": "CC BY-SA 4.0"},
          {"strato": "alluvioni_p3", "nome": "P3", "esito": "nessuna", "licenza": "CC BY-SA 4.0"},     # letto, niente trovato
          {"strato": "tz", "esito": "nessuna", "licenza": "CC BY-NC 4.0"},
          {"strato": "nc_sa", "esito": "nessuna", "licenza": "CC BY-NC-SA 3.0 IT"}]
    lic = AV.licenze(es, [], {"nota_nc": "include dati TZ-SAM"})
    # D16: la licenza resta quella dei risultati, con l'asterisco spiegato dalla nota TZ-SAM
    assert lic["relazione"] == "CC BY-SA 4.0" and lic["nc"] and lic["asterisco"] and "CC BY-SA 4.0*" in lic["testo"]
    assert lic["nota_nc"].startswith("* ") and "CC BY-NC 4.0" in lic["nota_nc"]
    assert [x["strato"] for x in lic["strati_sa"]] == ["iffi_frane"]
    vuote = AV.licenze([], [], None)
    assert vuote["relazione"] == vuote["area_utile"] == "CC BY 4.0" and not vuote["asterisco"] and vuote["nota_nc"] == ""


def test_registro_alluvioni_e_iffi_sono_cc_by_sa():
    """Il registro unito dichiara CC BY-SA proprio gli strati per cui la relazione diventa CC BY-SA."""
    reg = {s["id"]: s for s in FV.registro()}
    sa = {sid for sid, s in reg.items() if AV._sa(s.get("licenza"))}
    assert {"alluvioni_p1", "alluvioni_p2", "alluvioni_p3", "iffi_frane"} <= sa
    assert not any(AV._sa(reg[x]["licenza"]) for x in ("impianti_fv_tzsam",) if x in reg)


# ---------------------------------------------------------------------------------------------- 4. note
def test_nota_ricognitiva_e_usi_civici(dati):
    d = FA.analizza(T, 900, cer=False, dati=dati, strati=STRATI, regione="Puglia")
    ng = d["note_gruppi"]
    assert set(ng) == {"paesaggio", "beni_culturali"}
    assert "ricognitiva, non certificativa" in ng["paesaggio"]["testo"] and "visualizzatore del MiC" in ng["paesaggio"]["testo"]
    url = [c["url"] for c in ng["paesaggio"]["collegamenti"]]
    assert url == ["https://sitap.cultura.gov.it/", "http://www.sit.puglia.it/"]
    assert ng["beni_culturali"]["collegamenti"][0]["url"].startswith("https://cultura.gov.it/vincoli-in-rete")
    es = {e["strato"]: e for e in d["esiti"]}
    assert "non certificativa" in es["paesaggio_136"]["avviso"] and es["paesaggio_136"]["collegamenti"]
    assert "avviso" not in es["alluvioni_p3"]
    uc = es["paesaggio_142_usi_civici"]
    assert uc["esito"] == "non_disponibile" and "da chiedere al Comune" in uc["nota"] and uc["da_chiedere"] == "Comune"
    # Regione senza geoportale nell'elenco: rimando generico; Regione con i perimetri degli usi civici: niente «da chiedere»
    n = AV.nota_ricognitiva("paesaggio", "Molise")
    assert "geoportale della Regione Molise" in n["testo"] and len(n["collegamenti"]) == 1
    assert AV.nota_ricognitiva("rischi", "Puglia") is None
    assert AV.nota_usi_civici({"esito": "nessuna"}, "Lazio") == ""
    assert "da chiedere al Comune" in AV.nota_usi_civici({"esito": "nessuna"}, "Puglia")
    assert "confermare presso il Comune" in AV.nota_usi_civici({"esito": "interferenza"}, "Lazio")


def test_collegamenti_interi_e_https_o_http():
    for c in [AV.MIC_SITAP, AV.MIC_VIR, *AV.GEOPORTALI.values()]:
        assert re.fullmatch(r"https?://[a-z0-9.-]+\.it/\S*", c["url"]), c
