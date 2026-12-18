"""Prove della tappa 3a (Emilia-Romagna, 01/12/2026): registro degli strati regionali, prevalenza del regionale sul
nazionale (`regioni.applica`, convenzione della tappa 3), valutazioni proprie di `regioni.emilia_romagna` (usi civici, variante PAI fuori copertura,
incendi, siti contaminati, microzonazione), costruttori da file sintetici, DBTR dal vivo con un WMS finto, cumulo con
l'uso del suolo regionale. Nessuna rete: campioni sintetici in `tests/campioni/er_*` e in cartelle temporanee."""
from __future__ import annotations

import datetime as dt
import io
import json
import sys
from pathlib import Path

import pytest
from shapely.geometry import Point, box, mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fv_vincoli as FV  # noqa: E402
from fv_vincoli import analisi as FA, archivio as FR, regioni as RG  # noqa: E402
from fv_vincoli.regioni import emilia_romagna as E, er_dbtr as D  # noqa: E402

CAMPIONI = Path(__file__).resolve().parent / "campioni"
T = box(12.500, 44.020, 12.506, 44.024)                 # ~480 × 445 m vicino a Rimini
COMUNE = box(12.40, 43.95, 12.65, 44.10)


@pytest.fixture(autouse=True)
def senza_rete(monkeypatch):
    def vietato(*a, **k):
        raise AssertionError("niente rete nelle prove")
    monkeypatch.setattr(D, "RICHIEDI", vietato)
    monkeypatch.setenv("FV_VINCOLI_DBTR", "0")
    D._copia.clear()


def strato(sid):
    return next(s for s in FV.registro() if s["id"] == sid)


# ---------------------------------------------------------------------------------------------- registro
def test_registro_strati_er():
    r = FV.registro()
    per_id = {s["id"]: s for s in r}
    er = [s for s in r if s["modulo"] == "regioni.emilia_romagna"]
    assert len(er) == 53                       # er_ps267 diviso per zona (DB, 02/12/2026); er_natura2000 (04/12/2026); er_dbtr_idrografia (18/12/2026)
    for s in er:
        assert s["id"].startswith("er_") and s["copertura"] == "Emilia-Romagna" and s["regione"] == "Emilia-Romagna"
        if s["id"].startswith("er_fasce_pai_var_"):        # GeoPackage AdBPo senza licenza: solo elaborazioni
            assert s["mostrabile"] is False and "non dichiarata" in s["licenza"] and "salvaguardia" in s["valore_legale"]
            continue
        assert s["licenza"] == "CC BY 4.0" and s["mostrabile"] is True and s.get("valore_legale")
        assert s["id"] in E.COSTRUTTORI or s["id"] in E.DBTR
        for x in s.get("sostituisce") or []:
            assert x in per_id and per_id[x]["copertura"] == "nazionale" or x in ("incendi_regionali", "siti_bonifica")
    sost = [x for s in er for x in s.get("sostituisce") or []]
    assert len(sost) == len(set(sost))                     # un nazionale è sostituito da un solo regionale
    assert {"alluvioni_p3", "frane_pai_p4", "paesaggio_136", "iffi_frane", "uso_suolo_agricolo", "siti_bonifica"} <= set(sost)
    # nuovi campi letti senza errori da registro() e ruoli delle aree idonee aggiornati
    regole = (Path(FV.QUI) / "regole_idonee.toml").read_text(encoding="utf-8")
    assert "er_uso_suolo_agricolo" in regole and "er_siti_contaminati" in regole and "er_paesaggio_142_*" in regole


def test_strati_pgra_per_classe():
    nomi = ["itn008_p3_rp_vigente", "iti021_p3_rsp_vigente", "itn008_p2_rp_vigente", "iti01319_h_rp_pda2025",
            "itr081_m_rscm_pda2025", "itn999_p3_rp_vigente", "paipo_fasciaa_dis_fiume_vigente"]
    assert E.strati_pgra(nomi, "p3", "vigente") == ["itn008_p3_rp_vigente", "iti021_p3_rsp_vigente"]
    assert E.strati_pgra(nomi, "p3", "pda2025") == ["iti01319_h_rp_pda2025"]
    assert E.strati_pgra(nomi, "p2", "pda2025") == ["itr081_m_rscm_pda2025"]


# ---------------------------------------------------------------------------------------------- prevalenza regionale
NAZ = {"id": "naz", "nome": "Nazionale", "gruppo": "rischi", "effetto": "esclude", "fonte": "ISPRA", "licenza": "CC BY-SA 4.0",
       "modulo": "prova_assente", "copertura": "nazionale", "mostrabile": True, "fascia_m": 0.0, "vicino_m": 0.0}
REG = {**NAZ, "id": "reg", "nome": "Regionale", "fonte": "AdBPo", "licenza": "CC BY 4.0", "copertura": "Emilia-Romagna",
       "regione": "Emilia-Romagna", "sostituisce": ["naz"]}
SOLO = {**NAZ, "id": "solo", "nome": "Solo regionale", "effetto": "segnala", "copertura": "Emilia-Romagna",
        "regione": "Emilia-Romagna"}


def _es(sid, esito="interferenza", nota=""):
    return {**FR.esito_vuoto({"id": sid, "nome": sid, "gruppo": "rischi", "effetto": "esclude"}, esito, nota)}


def test_applica_dentro_fuori():
    strati = [NAZ, REG, SOLO]
    es = [_es("naz"), _es("reg", "nessuna"), _es("solo")]
    dentro = RG.applica([dict(x) for x in es], strati, {"regione": "Emilia Romagna"})
    assert [e["strato"] for e in dentro] == ["reg", "solo"] and dentro[0]["sostituisce"] == ["naz"]
    fuori = RG.applica([dict(x) for x in es], strati, {"regione": "Marche"})
    assert [e["strato"] for e in fuori] == ["naz"]


def test_applica_regionale_mancante():
    es = RG.applica([_es("naz"), _es("reg", "non_disponibile", "fuori copertura")], [NAZ, REG], {"regione": "Emilia-Romagna"})
    assert [e["strato"] for e in es] == ["naz", "reg"] and "nazionali" in es[1]["nota"]


def test_analizza_usa_il_regionale_dentro_e_il_nazionale_fuori(tmp_path, monkeypatch):
    vero = FV.modulo
    solo_regioni = lambda n: vero(n) if n == "regioni" else None   # noqa: E731
    monkeypatch.setattr(FA, "modulo", solo_regioni)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", solo_regioni)
    FR.scrivi_archivio(tmp_path / "naz.sqlite", {"id": "naz"}, [(box(12.500, 44.020, 12.503, 44.024), "ISPRA P3", "P3", {})])
    FR.scrivi_archivio(tmp_path / "reg.sqlite", {"id": "reg"}, [(box(12.500, 44.020, 12.501, 44.024), "AdBPo P3", "P3", {})])
    strati = [NAZ, REG, SOLO]
    dentro = FA.analizza(T, 300, dati=tmp_path, strati=strati, regione="Emilia-Romagna", margine_m=0, pezzo_min_m2=0)
    fuori = FA.analizza(T, 300, dati=tmp_path, strati=strati, regione="Marche", margine_m=0, pezzo_min_m2=0)
    sup = dentro["superficie_m2"]
    assert dentro["utilizzabile_m2"] == pytest.approx(sup * 5 / 6, rel=0.02)          # esclude solo 1/6 (regionale)
    assert fuori["utilizzabile_m2"] == pytest.approx(sup / 2, rel=0.02)               # esclude 1/2 (nazionale)
    assert {e["strato"] for e in dentro["esiti"]} == {"reg", "solo"}
    assert {e["strato"] for e in fuori["esiti"]} == {"naz"}
    json.dumps(dentro)


# ---------------------------------------------------------------------------------------------- valutazioni di strati_er
@pytest.fixture()
def dati_er(tmp_path):
    w = lambda sid, righe, **i: FR.scrivi_archivio(tmp_path / f"{sid}.sqlite", {"id": sid, **i}, righe)  # noqa: E731
    w("er_comuni", [(COMUNE, "Rimini", "usi civici: si", {"istat": "099014", "usi_civici": "SI"})])
    w("er_uom", [(box(12.3, 43.9, 12.7, 44.2), "Marecchia-Conca", "ITI01319", {}), (box(9, 44.5, 11, 45), "Po", "ITN008", {})])
    w("er_paesaggio_142_usi_civici", [(Point(12.5065, 44.0222), "Uso civico: Demanio X", "incerto: da accertare", {})])
    w("er_frane_p3", [(box(12.503, 44.020, 12.506, 44.024), "Frana quiescente complessa", "P3", {})])
    anno = dt.date.today().year
    w("er_incendi", [(box(12.500, 44.020, 12.502, 44.021), "Incendio", str(anno - 2), {})])
    w("er_siti_contaminati", [(Point(12.5065, 44.022), "Distributore (Rimini)", "potenzialmente contaminato", {})])
    w("er_ms_comuni", [(COMUNE, "Rimini", "Assente", {})])
    w("er_microzonazione", [(box(12.6, 44.06, 12.61, 44.07), "lontano", "liquefazione", {})])
    w("er_capacita_uso", [(box(12.49, 44.01, 12.52, 44.03), "Capacità d'uso classe II (s2)", "II", {})])
    return tmp_path


def test_valuta_strati_er(dati_er):
    es = {e["strato"]: e for e in E.valuta(T, {"dati": dati_er, "regione": "Emilia-Romagna", "comune_istat": "099014"})}
    assert len(es) == 53 and all("_geom" not in e or e["esito"] in ("interferenza", "fascia") for e in es.values())
    uc = es["er_paesaggio_142_usi_civici"]
    assert uc["esito"] == "vicino" and uc.get("possibile") and "chiedere al comune" in uc["nota"].lower()
    assert "DGR 1018/2026" in uc["nota"] and uc["effetto_prudente"] == "esclude" and uc["valore_legale"].startswith("ricognitivo")
    fr = es["er_frane_p3"]
    assert fr["esito"] == "interferenza" and fr["quota"] == pytest.approx(0.5, abs=0.02) and "salvaguardia" in fr["nota"]
    inc = es["er_incendi"]
    assert inc["esito"] == "interferenza" and "catasto comunale" in inc["nota"] and str(dt.date.today().year + 13) in inc["nota"]
    sc = es["er_siti_contaminati"]
    assert sc["esito"] in ("vicino", "fascia", "interferenza") and sc["fasce"][0]["m"] == 0
    assert any(f["m"] == 100 and f["quota"] > 0 for f in sc["fasce"]) and "da verificare" in sc["nota"]
    assert es["er_microzonazione"]["esito"] == "non_disponibile" and "senza studio" in es["er_microzonazione"]["nota"]
    assert "alta capacità" in es["er_capacita_uso"]["nota"]
    assert es["er_alluvioni_p3"]["esito"] == "non_disponibile"                        # archivio non preparato
    assert es["er_dbtr_strade"]["esito"] == "non_disponibile" and "spento" in es["er_dbtr_strade"]["nota"]
    assert all(e["copertura"] == "Emilia-Romagna" and "letture" in e for e in es.values())


def test_siti_contaminati_solo_procedimenti_aperti(dati_er):
    """D14 (decisione di Paolo, 02/12/2026): non contaminato, certificato e bonificato non contano."""
    ctx = {"dati": dati_er, "regione": "Emilia-Romagna", "comune_istat": "099014"}
    for stato, conta in (("certificato", False), ("non contaminato", False), ("bonificato", False),
                         ("attivata la bonifica", True), ("monitoraggio bonifica", True), ("da monitorare", True)):
        FR.scrivi_archivio(dati_er / "er_siti_contaminati.sqlite", {"id": "er_siti_contaminati"},
                           [(Point(12.5065, 44.022), "Sito", stato, {"stato": stato.capitalize()})])
        e = next(x for x in E.valuta(T, ctx) if x["strato"] == "er_siti_contaminati")
        assert (e["esito"] != "nessuna") is conta, stato
        assert any(f["quota"] > 0 for f in e["fasce"]) is conta, stato
    assert E.sito_aperto("x", "potenzialmente contaminato") and not E.sito_aperto("x", "x", {"stato": "Certificato"})


def test_frane_fuori_dalle_uom_della_variante(dati_er):
    po = box(10.500, 44.700, 10.506, 44.704)            # Reggiano: UoM Po
    FR.scrivi_archivio(dati_er / "er_frane_p3.sqlite", {"id": "er_frane_p3"}, [(po, "Frana", "P3", {})])
    e = next(x for x in E.valuta(po, {"dati": dati_er, "regione": "Emilia-Romagna", "comune_istat": "035001"})
             if x["strato"] == "er_frane_p3")
    assert e["esito"] == "non_disponibile" and "PTCP" in e["nota"]
    # e l'analisi tiene la frana nazionale (ISPRA), con la nota sull'esito regionale
    es = RG.applica([e, _es("frane_pai_p3")], FV.registro(), {"regione": "Emilia-Romagna"})
    assert any(x["strato"] == "frane_pai_p3" for x in es) and "nazionali" in next(x for x in es if x["strato"] == "er_frane_p3")["nota"]


def test_usi_civici_comune_senza(dati_er):
    FR.scrivi_archivio(dati_er / "er_comuni.sqlite", {"id": "er_comuni"},
                       [(COMUNE, "Rimini", "usi civici: no", {"istat": "099014", "usi_civici": "NO"})])
    FR.scrivi_archivio(dati_er / "er_paesaggio_142_usi_civici.sqlite", {"id": "x"},
                       [(Point(12.70, 44.30), "lontano", "accertato", {})])
    e = next(x for x in E.valuta(T, {"dati": dati_er, "regione": "Emilia-Romagna"}) if x["strato"] == "er_paesaggio_142_usi_civici")
    assert e["esito"] == "nessuna" and "Nessun uso civico censito nel Comune di Rimini" in e["nota"]


def test_fuori_regione_e_copre(dati_er):
    lazio = box(12.5, 41.9, 12.51, 41.91)
    es = E.valuta(lazio, {"dati": dati_er, "regione": "Lazio"})
    assert all(e["esito"] == "non_disponibile" and "fuori" in e["nota"] for e in es)
    assert E.copre(T, {"dati": dati_er}) is True and E.copre(lazio, {"dati": dati_er}) is False
    assert E.copre(lazio, {"comune_istat": "037006"}) is True and E.copre(T, {"comune_istat": "058091"}) is False


# ---------------------------------------------------------------------------------------------- costruttori (file sintetici)
def test_righe_siti_csv():
    righe = list(E.righe_siti(CAMPIONI / "er_siti_contaminati.csv"))
    assert len(righe) == 3 and righe[0][0].geom_type == "Point"
    assert 12.4 < righe[0][0].x < 12.7 and 43.9 < righe[0][0].y < 44.2 and righe[0][2] == "potenzialmente contaminato"
    assert len(list(E.righe_siti(CAMPIONI / "er_siti_contaminati.csv", bbox=(12.5, 44.0, 12.6, 44.1)))) == 2


def test_righe_incendi_bosco_pascolo_15_anni(tmp_path):
    gpd = pytest.importorskip("geopandas")
    oggi = dt.date(2026, 12, 1)
    df = gpd.GeoDataFrame({"INC_ID": ["1", "2", "3", "4"], "MACRO_UDS": ["BOSCO", "ALTRO", "PASCOLO", "BOSCO"],
                           "ANNO_RIF": ["2020", "2020", "2012", "2005"], "DATA_INC": ["2020-08-01"] * 4,
                           "LOCALITA": ["A", "B", "C", "D"], "NOME_COM": ["VERUCCHIO"] * 4, "COM": ["099020"] * 4},
                          geometry=[box(745000 + i * 100, 4880000, 745050 + i * 100, 4880050) for i in range(4)], crs="EPSG:25832")
    f = tmp_path / "incendi.gpkg"
    df.to_file(f)
    r = list(E.righe_incendi([str(f)], oggi=oggi))
    assert [x[2] for x in r] == ["2020", "2012"] and r[0][3]["soprassuolo"] == "bosco"   # ALTRO e 2005 fuori
    assert 12.0 < r[0][0].centroid.x < 13.0


def test_uso_suolo_cinque_strati_da_un_file():
    gml = [CAMPIONI / "er_uso_suolo.geojson"]
    agr = list(E.c_uso_suolo_agricolo(None, None, None, gml))
    assert {x[2] for x in agr} == {"seminativi", "colture permanenti"} and len(agr) == 2       # dissolti per classe
    assert [x[2] for x in E.c_uso_suolo_bosco(None, None, None, gml)] == ["boschi"]
    assert [x[2] for x in E.c_cave(None, None, None, gml)] == ["Qi"]
    fv = list(E.c_impianti_fv(None, None, None, gml))
    assert len(fv) == 1 and fv[0][3]["mwp_stimati"] > 0 and fv[0][3]["fonti"] == ["uso_suolo_er_2023"]


def test_costruisci_strato_scrive_l_archivio(tmp_path, monkeypatch):
    monkeypatch.setitem(E.COSTRUTTORI, "er_siti_contaminati", lambda tmp, c, bbox: E.righe_siti(CAMPIONI / "er_siti_contaminati.csv"))
    n = E.costruisci_strato("er_siti_contaminati", tmp_path, tmp_path / "tmp")
    i = FR.leggi_info(tmp_path / "er_siti_contaminati.sqlite")
    assert n == 3 and i["copertura"] == "Emilia-Romagna" and i["licenza"] == "CC BY 4.0" and json.loads(i["regioni"]) == ["Emilia-Romagna"]
    r = E.costruisci(tmp_path, ["er_nessuno*"], tmp_path / "tmp")
    assert r == {}
    with pytest.raises(ValueError):
        E.costruisci(tmp_path, ["strato_che_non_esiste"], tmp_path / "tmp")


# ---------------------------------------------------------------------------------------------- DBTR (WMS finto)
def _png(w, h, righe=(), colonne=()):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for j in righe:
        d.line([(0, j), (w, j)], fill=(200, 0, 0, 255), width=2)
    for i in colonne:
        d.line([(i, 0), (i, h)], fill=(0, 0, 200, 255), width=2)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def test_dbtr_strada_con_fascia(monkeypatch):
    pytest.importorskip("PIL")
    chiamate = []

    def finto(p):
        chiamate.append(p["request"])
        w, h = int(p["width"]), int(p["height"])
        if p["request"] == "GetMap":
            # una strada orizzontale a metà del riquadro, che passa dentro il terreno
            return _png(w, h, righe=[h // 2] if "STR_PA" in p["layers"] else []), "image/png"
        return json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": None, "properties": {
            "St_amm": "2", "St_num": "SS72", "St_nom": "Consolare Rimini-San Marino", "Cf_es": "3"}}]}).encode(), "application/geojson"
    monkeypatch.setattr(D, "RICHIEDI", finto)
    s = strato("er_dbtr_strade")
    e = D.valuta(T, {}, [s])[0]
    assert e["esito"] == "interferenza" and "Ss72" in e["elementi"][0]["nome"] and "tipo C" in e["elementi"][0]["nome"]
    # fascia di 30 m + mezza carreggiata (5 m) per lato: ~70 m su 445 m di terreno
    assert 0.12 < e["quota"] < 0.20 and "_geom" in e and e["letture"]["prudente"]["effetto"] == "esclude"
    assert chiamate.count("GetMap") == 1 and "GetFeatureInfo" in chiamate
    D.valuta(T, {}, [s])
    assert chiamate.count("GetMap") == 1                      # copia in memoria


def test_dbtr_cimiteri_solo_aree_cimiteriali(monkeypatch):
    pytest.importorskip("PIL")

    def finto(p):
        w, h = int(p["width"]), int(p["height"])
        if p["request"] == "GetMap":
            return _png(w, h, colonne=[5]), "image/png"         # un'area al bordo ovest del riquadro, a ~400 m
        return json.dumps({"features": [{"properties": {"Ty_sub": "5", "D_ty_sub": "impianto sportivo"}}]}).encode(), "x"
    monkeypatch.setattr(D, "RICHIEDI", finto)
    e = D.valuta(T, {}, [strato("er_dbtr_cimiteri")])[0]
    assert e["esito"] == "nessuna"                              # impianto sportivo: scartato dal filtro
    monkeypatch.setattr(D, "RICHIEDI", lambda p: (_ for _ in ()).throw(TimeoutError("lento")))
    D._copia.clear()
    e = D.valuta(T, {}, [strato("er_dbtr_cimiteri")])[0]
    assert e["esito"] == "non_disponibile" and "riprovare" in e["nota"]


def test_fascia_strada():
    assert D.fascia_strada({"Cf_es": "1", "St_amm": "1", "St_num": "A14"})[1:] == (60.0, 12.0)
    assert D.fascia_strada({"Cf_es": "98", "St_amm": "9"})[1] == 10.0
    nome, f, _ = D.fascia_strada({"Cf_es": "98", "St_amm": "5", "St_num": "2845", "St_nom": "VIA DELLA FONTANINA"})
    assert f == 20.0 and "2845" not in nome and "Via Della Fontanina" in nome


def test_fascia_strade_senza_classifica_parametro():
    """D13 (decisione di Paolo, 02/12/2026): classifica mancante → 20 m predefiniti, parametro dell'utente."""
    from fv_vincoli.archivio import in_gradi, in_metri
    s = strato("er_dbtr_strade")
    x0, _y0, x1, y1 = in_metri(T).bounds
    strada = in_gradi(box(x0 - 50, y1 + 5, x1 + 50, y1 + 8))                         # 5 m a nord del terreno
    el = [{"geom": strada, "nome": "Via X (classifica non assegnata)", "tipo": "classifica non assegnata",
           "fascia": 20.0, "fascia_prudente": 20.0, "senza_classifica": True}]
    e20 = D.esito(s, T, el, {})
    e40 = D.esito(s, T, el, {"fascia_strade_senza_classifica_m": 40})
    e0 = D.esito(s, T, el, {"fascia_strade_senza_classifica_m": 0})
    assert e20["esito"] == "fascia" and e40["area_m2"] > 1.5 * e20["area_m2"] and e0["esito"] == "vicino"
    assert D.fascia_ignota({}) == 20.0 and D.fascia_ignota({"fascia_strade_senza_classifica_m": 500}) == 100.0


# ---------------------------------------------------------------------------------------------- cumulo
def test_aggiungi_al_cumulo_senza_doppioni(tmp_path):
    a = box(12.520, 44.020, 12.522, 44.022)              # anche in OSM
    b = box(12.540, 44.020, 12.542, 44.022)              # solo nell'uso del suolo regionale
    FR.scrivi_archivio(tmp_path / "impianti_fv_osm.sqlite", {"id": "impianti_fv_osm"}, [(a, "OSM", "impianto", {})])
    FR.scrivi_archivio(tmp_path / "er_impianti_fv.sqlite", {"id": "er_impianti_fv"},
                       [(a, "FV", "impianto_fv", {"area_m2": 35000, "mwp_stimati": 1.75}),
                        (b, "FV", "impianto_fv", {"area_m2": 35000, "mwp_stimati": 1.75})])
    base = {"fasce": [{"km": 1, "n": 0, "ettari": 0, "mwp_stimati": 0}, {"km": 5, "n": 1, "ettari": 3.5, "mwp_stimati": 2}],
            "fonti": []}
    r = E.aggiungi_al_cumulo(base, T, {"dati": tmp_path, "regione": "Emilia-Romagna"})
    assert [f["n_er"] for f in r["fasce"]] == [0, 1] and r["fasce"][1]["n"] == 2 and r["fasce"][1]["mwp_stimati"] == 3.75
    assert "CC BY 4.0" in r["fonti"][-1]["licenza"] and "2023" in r["nota_er"]
    assert E.aggiungi_al_cumulo(base, T, {"dati": tmp_path, "regione": "Toscana"}) is base


def test_fasce_della_variante_pai_2025_da_geopackage(tmp_path):
    """Aggiunta di Paolo del 02/12/2026 (con D12): fasce A/B/C della variante PAI 2025 dal GeoPackage dell'AdBPo (EPSG:3035),
    solo per elaborazioni, stessi effetti delle fasce vigenti; insieme alle vigenti vince il più severo."""
    gpd = pytest.importorskip("geopandas")
    from fv_vincoli.archivio import in_metri
    x0, y0, x1, y1 = in_metri(T).bounds
    gpkg = tmp_path / "fasce.gpkg"
    for f, (a, b) in {"A": (x0 - 10, x0 + (x1 - x0) / 3), "B": (x0 - 10, x1 + 10), "C": (x0 - 500, x1 + 500)}.items():
        gpd.GeoDataFrame({"FASCIA": [f], "CODIDRO": ["0600000000000"], "NOMEIDRO": ["Fiume Reno"], "PIANO": ["PAI"]},
                         geometry=[box(a, y0 - 10, b, y1 + 10)], crs="EPSG:3035").to_file(
            gpkg, layer=f"PAIPo_Fascia{f}_dis_fiume", driver="GPKG")
    dati = tmp_path / "dati"
    for f in "abc":
        righe = list(E._c_fascia_variante(f, gpkg)(tmp_path, None, None))
        assert len(righe) == 1 and righe[0][2] == f"fascia {f.upper()} variante" and "Reno" in righe[0][1]
        FR.scrivi_archivio(dati / f"er_fasce_pai_var_{f}.sqlite", E._info(strato(f"er_fasce_pai_var_{f}")), righe)
        assert FR.leggi_info(dati / f"er_fasce_pai_var_{f}.sqlite")["mostrabile"] == "false"
    # fascia A vigente su un terzo del terreno, dall'altro lato
    FR.scrivi_archivio(dati / "er_fasce_pai_a.sqlite", E._info(strato("er_fasce_pai_a")),
                       [(FR.in_gradi(box(x1 - (x1 - x0) / 3, y0 - 10, x1 + 10, y1 + 10)), "A vigente", "fascia A", {})])
    es = {e["strato"]: e for e in E.valuta(T, {"dati": dati, "regione": "Emilia-Romagna", "comune_istat": "037006"})}
    va, vb, vc = es["er_fasce_pai_var_a"], es["er_fasce_pai_var_b"], es["er_fasce_pai_var_c"]
    assert va["letture"]["norma"]["effetto"] == "esclude" and vb["letture"]["norma"]["effetto"] == "condiziona"
    # B e C: «condiziona» anche nella lettura prudente dal 04/12/2026 (Paolo, confronto AUSL; prima 3A del 02/12)
    assert vb["letture"]["prudente"]["effetto"] == "condiziona" and vc["letture"]["norma"]["effetto"] == "condiziona"
    assert vc["letture"]["prudente"]["effetto"] == "condiziona" and "salvaguardia" in va["nota"] and va["mostrabile"] is False
    strati = [s for s in FV.registro() if s["id"] in ("er_fasce_pai_a", "er_fasce_pai_var_a", "er_fasce_pai_var_b")]
    d = FA.analizza(T, 300, dati=dati, strati=strati, regione="Emilia-Romagna", margine_m=0, pezzo_min_m2=0)
    sup = d["superficie_m2"]
    assert d["aree"]["norma"]["terra"]["utile_m2"] == pytest.approx(sup / 3, rel=0.05)      # A vigente + A variante
    assert d["aree"]["prudente"]["terra"]["utile_m2"] == pytest.approx(sup / 3, rel=0.05)   # B condiziona anche nella prudente (04/12)
    assert d["aree"]["norma"]["terra"]["geometria"] is None                                 # solo elaborazioni
