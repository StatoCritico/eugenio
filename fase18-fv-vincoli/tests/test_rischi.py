"""Prove dell'agente B (fase 18, 30/11/2026): gruppi «rischi», «suolo» e «sole» su dati sintetici, senza rete.

Terreni di prova nella Murgia (Gravina in Puglia, Altamura, Matera) e a Rimini. Le fonti vere sono imitate:
  * mosaicatura frane PAI: FileGDB in WGS84/UTM 32N con il campo per_fr_ita («Elevata P3», …);
  * mosaicatura idraulica: shapefile HPH_/MPH_/LPH_ in EPSG:3035 con il campo scenario, annidati;
  * vincolo idrogeologico: righe già lette (Puglia) e un server ArcGIS vecchio (Esri JSON) finto;
  * EFFIS: un WFS finto che restituisce GeoJSON;
  * carte ISPRA di uso e consumo di suolo: raster a 10 m in EPSG:3035 con le classi vere;
  * DTM: funzione di quote finta (piano inclinato), PVGIS: risposta finta con la struttura di PVcalc.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

shapely = pytest.importorskip("shapely")
pyproj = pytest.importorskip("pyproj")
np = pytest.importorskip("numpy")

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
pytest.importorskip("fv_vincoli.archivio")          # lo scrive l'agente E: senza, queste prove non hanno senso

from shapely.geometry import box, mapping  # noqa: E402

import fv_vincoli as F  # noqa: E402
from fv_vincoli import scaricatori as S, sole, strati_rischi as R, strati_suolo as SU  # noqa: E402

def trasforma(f, g):
    """Come shapely.ops.transform (deprecata): applica f(x, y) a tutte le coordinate."""
    return shapely.transform(g, lambda c: np.column_stack(f(c[:, 0], c[:, 1])))


A3035 = pyproj.Transformer.from_crs(4326, 3035, always_xy=True)
D3035 = pyproj.Transformer.from_crs(3035, 4326, always_xy=True)


def quadrato(lon, lat, lato_m=200.0):
    """Terreno quadrato di `lato_m` metri (EPSG:4326) con il vertice SO in lon, lat."""
    x, y = A3035.transform(lon, lat)
    return trasforma(D3035.transform, box(x, y, x + lato_m, y + lato_m))


GRAVINA = quadrato(16.42, 40.82)
ALTAMURA = quadrato(16.55, 40.83)
MATERA = quadrato(16.60, 40.67)
RIMINI = quadrato(12.57, 44.04)


def ctx(dati, **k):
    return {"dati": Path(dati), "potenza_kwp": 900.0, "cer": True, "agrivoltaico": False, "comune_istat": "",
            "regione": "", "centroide": None, "superficie_m2": 40000.0, **k}


def per_id(esiti):
    return {e["strato"]: e for e in esiti}


# ---------------------------------------------------------------------------------------------- registro e contratto
def test_registro_strati_b_validi():
    st = [s for s in F.registro() if s["modulo"] in ("strati_rischi", "strati_suolo", "sole")]
    ids = {s["id"] for s in st}
    assert {"frane_pai_p4", "frane_pai_p3", "frane_pai_p2", "frane_pai_p1", "frane_pai_aa", "alluvioni_p3",
            "alluvioni_p2", "alluvioni_p1", "iffi_frane", "vincolo_idrogeologico", "incendi_regionali", "incendi_effis",
            "sin", "siti_bonifica", "uso_suolo_agricolo", "uso_suolo_bosco", "suolo_consumato", "cave_miniere",
            "pendenza_forte", "pendenza_area_utile", "esposizione_nord"} <= ids
    eff = {s["id"]: s["effetto"] for s in st}
    # proposta V8: frane P3–P4 escludono; P1–P2 e AA condizionano; alluvioni P3 condizionano dal 04/12/2026 (Paolo)
    assert eff["frane_pai_p4"] == eff["frane_pai_p3"] == "esclude" and eff["alluvioni_p3"] == "condiziona"
    assert eff["frane_pai_p2"] == eff["frane_pai_p1"] == eff["frane_pai_aa"] == "condiziona"
    assert eff["alluvioni_p2"] == eff["alluvioni_p1"] == "condiziona"
    assert eff["sin"] == eff["cave_miniere"] == "idonea"
    # decisioni del 30/11 (21:31): siti potenzialmente inquinati «da_verificare» per le aree idonee, SIN «idonea»;
    # incendi regionali escludono in tutte e due le letture; pendenza 20 % («norma») e 15 % («prudente»)
    per = {s["id"]: s for s in st}
    assert eff["siti_bonifica"] == "segnala" and per["siti_bonifica"]["idoneita"] == "da_verificare"
    assert per["sin"]["idoneita"] == "idonea"
    assert per["incendi_regionali"]["effetto"] == per["incendi_regionali"]["effetto_prudente"] == "esclude"
    assert per["pendenza_area_utile"]["soglia_pct"] == 20 and per["pendenza_area_utile"]["soglia_pct_prudente"] == 15
    assert eff["pendenza_area_utile"] == "esclude" and eff["pendenza_forte"] == "informa"
    # lettura «prudente» (V1) per ogni strato, mai più permissiva della lettura «norma»
    ordine = {"informa": 0, "idonea": 0, "segnala": 1, "condiziona": 2, "esclude": 3}
    for s in st:
        assert s.get("effetto_prudente") in F.EFFETTI, s["id"]
        assert ordine[s["effetto_prudente"]] >= ordine[s["effetto"]], s["id"]
    # ogni classe PAI in un solo strato, tutte le classi coperte
    assert sorted(c for cl in R.strati_per_classe("frane_pai_").values() for c in cl) == sorted(R.CLASSI_FRANE)
    assert sorted(c for cl in R.strati_per_classe("alluvioni_").values() for c in cl) == ["P1", "P2", "P3"]
    # norme: niente più art. 20 D.Lgs. 199/2021 (abrogato dal 22/11/2025)
    norme = {s["id"]: s["norma"] for s in st}
    assert norme["uso_suolo_agricolo"].startswith(
        "D.Lgs. 190/2024 art. 11-bis c. 2 (introdotto dal D.L. 175/2025, conv. L. 4/2026)")
    assert not any("199/2021" in n for n in norme.values())
    assert "353/2000 art. 10" in norme["incendi_regionali"] and "15 anni" in norme["incendi_regionali"]
    # licenza chiusa o non dichiarata → non mostrabile
    assert not next(s for s in st if s["id"] == "vincolo_idrogeologico")["mostrabile"]
    for m in ("strati_rischi", "strati_suolo", "sole"):
        assert callable(getattr(F.modulo(m), "valuta", None))


def test_senza_archivi_tutto_non_disponibile(tmp_path):
    """Archivi assenti: «non_disponibile» con la nota, mai «nessuna» (§ 4)."""
    es = R.valuta(GRAVINA, ctx(tmp_path)) + SU.valuta(GRAVINA, ctx(tmp_path))
    assert es and all(e["esito"] == "non_disponibile" and e["nota"] for e in es)
    for e in es:
        assert {"strato", "nome", "gruppo", "effetto", "esito", "area_m2", "quota", "distanza_m", "elementi", "norma",
                "fonte", "licenza", "anno", "nota", "effetto_prudente", "letture"} <= set(e)
        assert set(e["letture"]) == {"norma", "prudente"}
    assert per_id(es)["frane_pai_p2"]["effetto_prudente"] == "esclude"
    assert per_id(es)["frane_pai_p2"]["classi"] == ["P2"]


# ---------------------------------------------------------------------------------------------- frane PAI
def test_classe_frana():
    assert R.classe_frana("Molto elevata P4") == "P4"
    assert R.classe_frana("Elevata P3") == "P3"
    assert R.classe_frana("Aree di Attenzione AA") == "AA"
    assert R.classe_frana("moderata p1") == "P1"
    assert R.classe_frana("altro") is None


def _scrivi_vettoriale(percorso, geoms, campi: dict, crs: str, driver: str, layer=None):
    from pyogrio.raw import write
    geom = np.array([shapely.to_wkb(g) for g in geoms], dtype=object)
    write(str(percorso), geom, [np.array(v, dtype=object) for v in campi.values()], list(campi), crs=crs, driver=driver,
          geometry_type="Polygon", layer=layer)


def test_frane_pai_da_filegdb(tmp_path):
    pytest.importorskip("pyogrio")
    u = pyproj.Transformer.from_crs(4326, 32632, always_xy=True)
    x, y = u.transform(16.42, 40.82)
    p3 = box(x - 50, y - 50, x + 100, y + 250)          # metà occidentale del terreno di Gravina e oltre
    p1 = box(x + 1000, y, x + 1200, y + 200)             # lontano 1 km: fuori
    gdb = tmp_path / "frane.gdb"
    try:
        _scrivi_vettoriale(gdb, [p3, p1], {"per_fr_ita": ["Elevata P3", "Moderata P1"]}, "EPSG:32632", "OpenFileGDB",
                           layer="per_fr_ita")
    except Exception as e:     # noqa: BLE001 - GDAL senza scrittura FileGDB: si prova con un GeoPackage
        gdb = tmp_path / "frane.gpkg"
        _scrivi_vettoriale(gdb, [p3, p1], {"per_fr_ita": ["Elevata P3", "Moderata P1"]}, "EPSG:32632", "GPKG")
        print("FileGDB non scrivibile:", e)
    n = R.costruisci_frane_pai(gdb, tmp_path)
    assert n == {"frane_pai_p4": 0, "frane_pai_p3": 1, "frane_pai_p2": 0, "frane_pai_p1": 1, "frane_pai_aa": 0}
    e = per_id(R.valuta(GRAVINA, ctx(tmp_path)))
    assert e["frane_pai_p3"]["esito"] == "interferenza"
    assert 0.4 < e["frane_pai_p3"]["quota"] < 0.6
    assert e["frane_pai_p3"]["elementi"][0]["tipo"] == "P3"
    assert "Autorità di bacino" in e["frane_pai_p3"]["nota"]
    assert e["frane_pai_p1"]["esito"] == "nessuna" and e["frane_pai_p4"]["esito"] == "nessuna"
    assert "_geom" in e["frane_pai_p3"]               # per la superficie utilizzabile (effetto «esclude»)
    assert R.leggi_info(tmp_path / "frane_pai_p3.sqlite")["classi"] == "P3"
    # V8 configurabile: P3 e P2 nello stesso strato «condiziona» → l'archivio cambia, l'effetto lo dà il registro
    reg = [dict(s) for s in F.registro()]
    for s in reg:
        if s["id"] == "frane_pai_p3":
            s["classi"], s["effetto"] = ["P3", "P2"], "condiziona"
    reg = [s for s in reg if s["id"] != "frane_pai_p2"]
    alt = tmp_path / "alt"
    n2 = R.costruisci_frane_pai(gdb, alt, strati=reg)
    assert n2["frane_pai_p3"] == 1 and "frane_pai_p2" not in n2
    assert R.leggi_info(alt / "frane_pai_p3.sqlite")["classi"] == "P3, P2"
    with pytest.raises(ValueError):                   # una classe in due strati: errore, non doppio conteggio
        base = next(s for s in reg if s["id"].startswith("frane_pai_"))   # registro unito: il primo strato non è una frana
        R.strati_per_classe("frane_pai_", reg + [{**base, "id": "frane_pai_doppio", "classi": ["P4"]}])


# ---------------------------------------------------------------------------------------------- alluvioni
def test_alluvioni_annidate_rimini(tmp_path):
    pytest.importorskip("pyogrio")
    x, y = A3035.transform(12.57, 44.04)
    cart = tmp_path / "alluvioni"
    cart.mkdir()
    zone = {"HPH_": box(x - 10, y - 10, x + 50, y + 210), "MPH_": box(x - 10, y - 10, x + 120, y + 210),
            "LPH_": box(x - 5000, y - 5000, x + 5000, y + 5000)}                 # P1 enorme: si spezza su griglia
    for pref, g in zone.items():
        _scrivi_vettoriale(cart / f"{pref}Mosaicatura_prova.shp", [g], {"scenario": [f"{pref} prova"]}, "EPSG:3035",
                           "ESRI Shapefile")
    n = R.costruisci_alluvioni(cart, tmp_path)
    assert n["alluvioni_p3"] == 1 and n["alluvioni_p2"] == 1 and n["alluvioni_p1"] > 4    # pezzi da 0,05°
    e = per_id(R.valuta(RIMINI, ctx(tmp_path)))
    assert e["alluvioni_p3"]["esito"] == "interferenza" and e["alluvioni_p3"]["effetto"] == "condiziona"
    assert abs(e["alluvioni_p3"]["quota"] - 0.25) < 0.03
    assert abs(e["alluvioni_p2"]["quota"] - 0.60) < 0.03
    assert e["alluvioni_p1"]["quota"] == pytest.approx(1.0, abs=0.01)
    # a Gravina niente
    g = per_id(R.valuta(GRAVINA, ctx(tmp_path)))
    assert g["alluvioni_p3"]["esito"] == "nessuna"


# ---------------------------------------------------------------------------------------------- vincolo idrogeologico
def test_vincolo_idrogeologico_regioni(tmp_path):
    vinc = trasforma(D3035.transform, box(*A3035.transform(16.549, 40.829), *A3035.transform(16.56, 40.835)))
    righe = {"Puglia": [(vinc, "Vincolo idrogeologico R.D. 3267/1923 – Puglia (Bari)", "vincolo",
                         {"regione": "Puglia", "licenza": "non dichiarata"})]}
    assert R.costruisci_vincolo(tmp_path, tmp_path, righe_per_regione=righe) == 1
    e = per_id(R.valuta(ALTAMURA, ctx(tmp_path, regione="Puglia")))["vincolo_idrogeologico"]
    assert e["esito"] == "interferenza" and e["effetto"] == "condiziona"
    assert "autorizzazione" in e["nota"]
    # Gravina in Puglia, fuori dal perimetro: nessun vincolo (la Puglia è coperta)
    assert per_id(R.valuta(GRAVINA, ctx(tmp_path, regione="Puglia")))["vincolo_idrogeologico"]["esito"] == "nessuna"
    # Rimini: l'Emilia-Romagna non ha un servizio aperto → non disponibile con il motivo, mai «nessuna»
    r = per_id(R.valuta(RIMINI, ctx(tmp_path, regione="Emilia-Romagna")))["vincolo_idrogeologico"]
    assert r["esito"] == "non_disponibile" and "Emilia-Romagna" in r["nota"]
    # Matera (Basilicata) senza regione nel contesto e senza perimetri vicini → non disponibile
    m = per_id(R.valuta(MATERA, ctx(tmp_path)))["vincolo_idrogeologico"]
    assert m["esito"] == "non_disponibile" and "Puglia" in m["nota"]
    # Matera con la regione: il motivo della Basilicata dal censimento
    b = per_id(R.valuta(MATERA, ctx(tmp_path, regione="Basilicata")))["vincolo_idrogeologico"]
    assert b["esito"] == "non_disponibile" and "RSDI" in b["nota"] and b["effetto_prudente"] == "condiziona"


def test_vincolo_sardegna_wfs(tmp_path):
    """Sardegna: WFS del Geoportale (GeoJSON in lon, lat), con comune e normativa negli attributi."""
    zona = {"type": "Feature", "geometry": mapping(quadrato(8.46, 39.11, 500)),
            "properties": {"comune": "SAN GIOVANNI SUERGIU", "normativa": "ART.17 R.D.L. 3267/1923"}}
    f = _Effis([zona])
    righe = R.righe_vincolo("Sardegna", R.VINCOLO_REGIONI["Sardegna"], tmp_path, f)
    assert len(righe) == 1 and righe[0][3]["comune"] == "SAN GIOVANNI SUERGIU" and "Sardegna" in righe[0][1]
    assert "Sardegna" not in R.VINCOLO_SENZA
    R.costruisci_vincolo(tmp_path, tmp_path, righe_per_regione={"Sardegna": righe})
    t = quadrato(8.461, 39.111, 100)
    assert per_id(R.valuta(t, ctx(tmp_path, regione="Sardegna")))["vincolo_idrogeologico"]["esito"] == "interferenza"


class _Risposta:
    def __init__(self, d):
        self._d = d
        self.status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return self._d


class _ArcgisVecchio:
    """Server ArcGIS 10.x senza GeoJSON né paginazione: solo Esri JSON."""

    def __init__(self, feats):
        self.feats = feats

    def get(self, url, params=None):
        if params.get("returnIdsOnly") == "true":
            return _Risposta({"objectIdFieldName": "OBJECTID", "objectIds": list(range(1, len(self.feats) + 1))})
        ids = [int(x) for x in params["objectIds"].split(",")]
        return _Risposta({"features": [self.feats[i - 1] for i in ids]})


def test_arcgis_esri_json_con_buco():
    esterno = [[16.0, 40.0], [16.0, 40.1], [16.1, 40.1], [16.1, 40.0], [16.0, 40.0]]          # orario
    buco = [[16.02, 40.02], [16.08, 40.02], [16.08, 40.08], [16.02, 40.08], [16.02, 40.02]]    # antiorario
    feats = [{"attributes": {"NOME_COMUNE": f"C{i}"}, "geometry": {"rings": [esterno, buco]}} for i in range(450)]
    out = S.geojson_arcgis("https://esempio/MapServer/2", _ArcgisVecchio(feats), pausa=0)
    assert len(out) == 450
    g = shapely.geometry.shape(out[0]["geometry"])
    assert g.geom_type == "Polygon" and len(g.interiors) == 1
    assert g.area == pytest.approx(0.01 - 0.0036, rel=1e-6)


# ---------------------------------------------------------------------------------------------- incendi EFFIS
class _Effis:
    def __init__(self, feats):
        self.feats = feats
        self.chiamate = 0

    def get(self, url, params=None):
        self.chiamate += 1
        return _Risposta({"type": "FeatureCollection", "features": self.feats})


def _incendio(lon, lat, data, paese="IT", id_="1"):
    return {"type": "Feature", "geometry": mapping(quadrato(lon, lat, 400)),
            "properties": {"id": id_, "FIREDATE": f"{data} 00:00:00", "COUNTRY": paese, "AREA_HA": "40",
                           "COMMUNE": "Gravina in Puglia", "AGRIAREAS": "10"}}


def test_incendi_effis(tmp_path):
    import datetime as dt
    feats = [_incendio(16.419, 40.819, "2017-08-12", id_="a"), _incendio(16.419, 40.819, "2005-07-01", id_="vecchio"),
             _incendio(16.0, 41.0, "2020-07-01", paese="AL", id_="estero")]
    f = _Effis(feats)
    tutte = R.scarica_effis(f, riquadri=[(16, 40, 18, 42), (14, 40, 16, 42)], oggi=dt.date(2026, 11, 30))
    assert [x["properties"]["id"] for x in tutte] == ["a"]           # niente doppioni, niente esteri, ultimi 15 anni
    assert f.chiamate == 2
    assert R.costruisci_effis(tutte, tmp_path, oggi=dt.date(2026, 11, 30)) == 1
    e = per_id(R.valuta(GRAVINA, ctx(tmp_path)))["incendi_effis"]
    assert e["esito"] == "interferenza" and e["effetto"] == "segnala"
    assert "2017" in e["nota"] and "353/2000" in e["nota"]
    assert e["elementi"][0]["nome"].startswith("Area percorsa dal fuoco del 2017-08-12")


def test_sin_idoneo(tmp_path):
    sin = {"type": "Feature", "geometry": mapping(quadrato(16.549, 40.829, 600)), "properties": {"nome": "Prova"}}
    assert R.costruisci_sin(tmp_path, tmp_path, features=[sin]) == 1
    e = per_id(R.valuta(ALTAMURA, ctx(tmp_path)))["sin"]
    assert e["esito"] == "interferenza" and e["effetto"] == "idonea" and "11-bis" in e["nota"]
    f0 = next(f for f in e["fasce"] if f["m"] == 0)
    assert f0["quota"] == pytest.approx(1.0) and f0["distanza_m"] == 0.0


def rettangolo_3035(x0, y0, x1, y1):
    return trasforma(D3035.transform, box(x0, y0, x1, y1))


def test_sin_fasce(tmp_path):
    """SIN a 120 m a ovest del terreno di Gravina (200 × 200 m): quote entro 0, 100, 150, 300, 500 m."""
    x, y = A3035.transform(16.42, 40.82)
    sin = {"type": "Feature", "geometry": mapping(rettangolo_3035(x - 500, y, x - 120, y + 200)),
           "properties": {"nome": "Prova"}}
    R.costruisci_sin(tmp_path, tmp_path, features=[sin])
    e = per_id(R.valuta(GRAVINA, ctx(tmp_path)))["sin"]
    assert e["esito"] == "vicino" and e["distanza_m"] == pytest.approx(120, abs=1)
    q = {f["m"]: f["quota"] for f in e["fasce"]}
    assert set(q) >= {0.0, 100.0, 150.0, 300.0, 500.0}
    assert q[0.0] == 0.0 and q[100.0] == 0.0
    assert q[150.0] == pytest.approx(0.15, abs=0.01) and q[300.0] == pytest.approx(0.90, abs=0.01)
    assert q[500.0] == pytest.approx(1.0, abs=0.001)
    assert all(f["tipi"] is None and f["distanza_m"] == pytest.approx(120, abs=1) for f in e["fasce"])


def test_distanze_dalle_regole(tmp_path):
    """Le distanze delle regole delle aree idonee (agente C) si aggiungono alle fasce del registro."""
    p = tmp_path / "regole.toml"
    p.write_text('[ruoli]\nsin = ["sin", "siti_bonifica"]\ncave = ["cave_*"]\n\n'
                 '[[regola]]\ncondizione = { ruolo = "sin", entro_m = 100 }\n\n'
                 '[[regola]]\ncondizione = { ruolo = "cave", entro_m = 350, oltre_m = 50 }\n\n'
                 '[[regola]]\ncondizione = { strato = "sin", entro_m = 700 }\n', encoding="utf-8")
    assert R.distanze_regole("siti_bonifica", p) == {100.0}
    assert R.distanze_regole("cave_miniere", p) == {350.0, 50.0}
    assert R.distanze_regole("sin", p) == {100.0, 700.0}
    s = next(x for x in F.registro() if x["id"] == "sin")
    assert R.distanze_fasce(s, p) == [0.0, 100.0, 150.0, 300.0, 500.0, 700.0]
    assert R.distanze_regole("sin", tmp_path / "manca.toml") == set()


def test_siti_bonifica_puglia(tmp_path):
    x, y = A3035.transform(16.55, 40.83)
    g = rettangolo_3035(x + 150, y, x + 400, y + 200)          # copre un quarto del terreno di Altamura
    anelli = [[list(c) for c in g.exterior.coords]]
    feats = [{"attributes": {"TIPO": "DISCARICA", "NOME": "Ex discarica  prova", "COMUNE": "ALTAMURA",
                             "N_ARCH_REG": "BA/1", "NOTE": " "}, "geometry": {"rings": anelli}}]
    assert R.costruisci_bonifiche(tmp_path, c=_ArcgisVecchio(feats)) == 1
    info = R.leggi_info(tmp_path / "siti_bonifica.sqlite")
    assert "Puglia" in json.loads(info["regioni"])
    e = per_id(R.valuta(ALTAMURA, ctx(tmp_path, regione="Puglia")))["siti_bonifica"]
    assert e["esito"] == "interferenza" and e["quota"] == pytest.approx(0.25, abs=0.02)
    assert e["elementi"][0]["nome"] == "Discarica – Ex discarica prova (ALTAMURA)"
    assert next(f for f in e["fasce"] if f["m"] == 100)["quota"] == pytest.approx(0.75, abs=0.02)
    assert e["effetto"] == "segnala" and e["idoneita"] == "da_verificare"
    assert "non è necessariamente un'area da bonificare" in e["nota"] and "anagrafe regionale" in e["nota"]
    # fuori dalla Puglia: non disponibile, mai «nessuna»
    r = per_id(R.valuta(RIMINI, ctx(tmp_path, regione="Emilia-Romagna")))["siti_bonifica"]
    assert r["esito"] == "non_disponibile" and "fasce" not in r


# ---------------------------------------------------------------------------------------------- incendi regionali
class _WfsFinto:
    """WFS finto: risponde per typeName (Sardegna, Friuli-Venezia Giulia); gli altri (Basilicata) non rispondono."""

    def __init__(self, per_strato):
        self.per_strato = per_strato
        self.chiesti = []

    def get(self, url, params=None):
        tn = params.get("typeName")
        self.chiesti.append((url, tn, params.get("CQL_FILTER")))
        if "basilicata" in url:
            raise ConnectionError("503")
        feats = self.per_strato.get(tn)
        if feats is None:
            class Errore(_Risposta):
                def raise_for_status(self):
                    raise RuntimeError("404")
            return Errore({})
        return _Risposta({"type": "FeatureCollection", "features": feats})


def test_incendi_regionali(tmp_path):
    import datetime as dt
    oggi = dt.date(2026, 11, 30)
    x, y = A3035.transform(9.0, 39.7)
    bosco = rettangolo_3035(x, y, x + 100, y + 200)                  # metà ovest del terreno
    altro = rettangolo_3035(x + 100, y, x + 200, y + 200)            # metà est: seminativo, non vincolato
    sard = {"dbu:areeincendiatetipol2021": [
        {"type": "Feature", "geometry": mapping(bosco),
         "properties": {"tipologia": "BOSCO", "data": "28/07/2021", "cod_incend": "2021/CA/1", "comune": "BARUMINI"}},
        {"type": "Feature", "geometry": mapping(altro), "properties": {"tipologia": "ALTRO", "data": "28/07/2021"}}],
        "dbu:areeincendiatetipol2012": [
        {"type": "Feature", "geometry": mapping(altro),
         "properties": {"tipozona": "PASCOLO", "data": "2012-03-17Z", "idincendio": "CA05001"}}]}
    xf, yf = A3035.transform(13.0, 46.2)
    fvg = {"ZONE_RISC:SUPERFICIE_BOSCATA_BRUCIATA": [
        {"type": "Feature", "geometry": mapping(rettangolo_3035(xf, yf, xf + 50, yf + 50)),
         "properties": {"ANNO_FNIB": 2022, "CODICE": "X"}}],
        "ZONE_RISC:SUPERFICIE_BRUCIATA_PASCOLO": []}
    c = _WfsFinto({**sard, **fvg})
    n = R.costruisci_incendi_regionali(tmp_path, c=c, oggi=oggi)
    assert n == 3                                                    # 2 Sardegna (bosco 2021, pascolo 2012) + 1 FVG
    assert ("https://serviziogc.regione.fvg.it/geoserver/ZONE_RISC/wfs", "ZONE_RISC:SUPERFICIE_BOSCATA_BRUCIATA",
            "ANNO_FNIB>=2011") in c.chiesti
    info = R.leggi_info(tmp_path / "incendi_regionali.sqlite")
    assert set(json.loads(info["regioni"])) == {"Sardegna", "Friuli-Venezia Giulia"}
    assert "Basilicata" in json.loads(info["errori"]) and "Basilicata" in json.loads(info["regioni_senza"])
    terreno = rettangolo_3035(x, y, x + 200, y + 200)
    e = per_id(R.valuta(terreno, ctx(tmp_path, regione="Sardegna")))["incendi_regionali"]
    assert e["esito"] == "interferenza" and e["effetto"] == "esclude" and e["effetto_prudente"] == "esclude"
    assert e["quota"] == pytest.approx(1.0, abs=0.01)                # bosco 2021 + pascolo 2012 (ancora vincolato)
    assert e["letture"]["norma"]["quota_esclusa"] == e["letture"]["prudente"]["quota_esclusa"] == e["quota"]
    assert "_geom" in e and "norma_url" in e and "normattiva" in e["norma_url"]
    assert "2012, 2021" in e["nota"] and "fino al 2036" in e["nota"] and "fino al 2031" in e["nota"]
    nomi = {x["nome"] for x in e["elementi"]}
    assert "Bosco percorso dal fuoco il 2021-07-28 (Sardegna)" in nomi
    # Basilicata non raggiunta, Puglia senza servizio: non disponibile con il motivo
    b = per_id(R.valuta(MATERA, ctx(tmp_path, regione="Basilicata")))["incendi_regionali"]
    assert b["esito"] == "non_disponibile" and "non raggiungibile" in b["nota"] and "EFFIS" in b["nota"]
    p = per_id(R.valuta(GRAVINA, ctx(tmp_path, regione="Puglia")))["incendi_regionali"]
    assert p["esito"] == "non_disponibile" and "Protezione civile" in p["nota"]
    # vincoli scaduti (archivio non ricostruito): «nessuna»
    vecchio = {"esito": "interferenza", "elementi": [{"tipo": "2005"}], "quota": 1.0, "area_m2": 10.0}
    assert R._nota_incendi_regionali(vecchio, oggi)["esito"] == "nessuna"
    d = R._nota_incendi_regionali({"esito": "interferenza", "elementi": [{"tipo": "2014"}]}, oggi)
    assert "fino al 2029" in d["nota"] and "scaduto nel 2024" in d["nota"]


def test_data_iso():
    assert R.data_iso("23/04/2025") == "2025-04-23"
    assert R.data_iso("2012-03-17Z") == "2012-03-17"
    assert R.data_iso(20200318) == "2020-03-18"
    assert R.data_iso("") == "" and R.data_iso(None) == ""


# ---------------------------------------------------------------------------------------------- suolo (raster)
def _raster(percorso, lon, lat, valori: np.ndarray, crs="EPSG:3035", passo=10.0, nodata=0):
    """Raster con l'angolo NO 100 m a ovest e 300 m a nord del punto (lon, lat), righe dall'alto."""
    import rasterio
    from rasterio.transform import from_origin
    t = pyproj.Transformer.from_crs(4326, crs, always_xy=True)
    x, y = t.transform(lon, lat)
    tr = from_origin(x - 100, y + 300, passo, passo)
    with rasterio.open(percorso, "w", driver="GTiff", width=valori.shape[1], height=valori.shape[0], count=1,
                       dtype=valori.dtype, crs=crs, transform=tr, nodata=nodata) as d:
        d.write(valori, 1)


def test_suolo_quote_da_raster(tmp_path):
    pytest.importorskip("rasterio")
    # griglia 40 × 40 (400 m): il terreno di Gravina (200 × 200 m) occupa colonne 10–29 e righe 10–29
    uso = np.full((40, 40), 62, dtype="int16")
    uso[10:30, 10:25] = 11                         # 75 % seminativi
    uso[10:30, 25:28] = 2                          # 15 % bosco
    uso[10:30, 28:30] = 3                          # 10 % cava
    cons = np.full((40, 40), 201, dtype="int16")
    cons[10:30, 28:30] = 123                       # area estrattiva
    cons[10:12, 10:30] = 125                       # 10 % fotovoltaico a terra già presente
    _raster(tmp_path / "uso.tif", 16.42, 40.82, uso)
    _raster(tmp_path / "cons.tif", 16.42, 40.82, cons)
    SU.prepara_cog(tmp_path / "uso.tif", tmp_path / SU.FILE_USO, {"anno": "2023", "fonte": "ISPRA/SNPA"})
    SU.prepara_cog(tmp_path / "cons.tif", tmp_path / SU.FILE_CONSUMO, {"anno": "2025", "fonte": "ISPRA/SNPA"})
    assert json.loads((tmp_path / "uso_suolo_ispra.json").read_text())["formato"] == "COG"
    e = per_id(SU.valuta(GRAVINA, ctx(tmp_path)))
    agr = e["uso_suolo_agricolo"]
    assert agr["esito"] == "interferenza" and agr["effetto"] == "informa"
    assert agr["quota"] == pytest.approx(0.75, abs=0.03)
    assert agr["elementi"][0]["nome"] == "Seminativi"
    assert e["uso_suolo_bosco"]["quota"] == pytest.approx(0.15, abs=0.03)
    assert e["cave_miniere"]["quota"] == pytest.approx(0.10, abs=0.03) and e["cave_miniere"]["effetto"] == "idonea"
    sc = e["suolo_consumato"]
    assert sc["quota"] == pytest.approx(0.20, abs=0.04)
    assert {x["tipo"] for x in sc["elementi"]} == {"fv", "cave"} and "Fotovoltaico" in sc["nota"]
    cv = e["cave_miniere"]
    fq = {f["m"]: f["quota"] for f in cv["fasce"]}
    assert fq[0.0] == pytest.approx(0.10, abs=0.02) and fq[100.0] == pytest.approx(0.60, abs=0.03)
    assert fq[150.0] == pytest.approx(0.85, abs=0.03) and fq[300.0] == pytest.approx(1.0, abs=0.01)
    assert cv["effetto_prudente"] == "idonea" and e["uso_suolo_bosco"]["effetto_prudente"] == "esclude"
    assert e["uso_suolo_agricolo"]["norma"].startswith("D.Lgs. 190/2024 art. 11-bis c. 2")
    # terreno senza cave a 230 m dalla cava: «vicino» con la distanza
    x0, y0 = A3035.transform(16.42, 40.82)
    lontano = trasforma(D3035.transform, box(x0 - 100, y0 + 100, x0 - 50, y0 + 150))
    v = per_id(SU.valuta(lontano, ctx(tmp_path)))["cave_miniere"]
    assert v["esito"] == "vicino" and v["distanza_m"] == pytest.approx(230, abs=12)
    assert next(f for f in v["fasce"] if f["m"] == 300)["quota"] == pytest.approx(1.0, abs=0.01)
    q = SU.quota_agricola(GRAVINA, ctx(tmp_path))
    assert q["disponibile"] and q["quota"] == pytest.approx(0.75, abs=0.03) and "Seminativi" in q["classi"]
    # un terreno minuscolo (5 × 5 m) dentro un pixel di seminativo: si conta il pixel toccato
    x, y = A3035.transform(16.42, 40.82)
    piccolo = trasforma(D3035.transform, box(x + 52, y + 52, x + 57, y + 57))
    assert per_id(SU.valuta(piccolo, ctx(tmp_path)))["uso_suolo_agricolo"]["quota"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------------------------- sole e terreno
def _piano(pendenza_pct: float, verso_nord: bool = True, quota0: float = 400.0):
    """Quote di un piano che scende verso nord (o verso sud) con la pendenza data."""
    def quote(punti, fonti):
        fonti.append("dtm")
        out = []
        for lon, lat in punti:
            x, y = A3035.transform(lon, lat)
            dy = y - 2.0e6
            out.append(quota0 + (-1 if verso_nord else 1) * dy * pendenza_pct / 100.0)
        return out
    return quote


def test_terreno_pendenza_esposizione():
    t = sole.analisi_terreno(MATERA, _piano(30.0, verso_nord=True))
    assert t["disponibile"] and t["pendenza_media_pct"] == pytest.approx(30.0, abs=0.5)
    assert t["quota_pendenza_oltre"] == pytest.approx(1.0, abs=0.01)
    assert t["quota_esposta_nord"] == pytest.approx(1.0, abs=0.01) and t["esposizione_prevalente"] == "N"
    assert t["quota_max_m"] - t["quota_min_m"] == pytest.approx(60.0, abs=8)      # 200 m × 30 %
    assert t["punti"] <= sole.PUNTI_MAX * 2
    s = sole.analisi_terreno(MATERA, _piano(8.0, verso_nord=False))
    assert s["esposizione_prevalente"] == "S" and s["quota_esposta_nord"] == 0.0 and s["quota_pendenza_oltre"] == 0.0
    p = sole.analisi_terreno(MATERA, _piano(0.0))
    assert p["esposizione_prevalente"] == "pianeggiante" and p["pendenza_media_pct"] == pytest.approx(0.0, abs=0.01)


def test_terreno_senza_dtm():
    def rotto(punti, fonti):
        raise RuntimeError("DTM giù")
    t = sole.analisi_terreno(RIMINI, rotto)
    assert not t["disponibile"] and "DTM giù" in t["nota"]
    assert sole.analisi_terreno(RIMINI, lambda p, f: [None] * len(p))["disponibile"] is False


def test_valuta_sole(monkeypatch):
    sole._copia.clear()
    es = per_id(sole.valuta(ALTAMURA, ctx("/inesistente"), quote=_piano(25.0)))
    assert es["pendenza_forte"]["esito"] == "interferenza" and es["pendenza_forte"]["quota"] > 0.95
    assert es["pendenza_forte"]["effetto"] == "informa" and "_geom" not in es["pendenza_forte"]
    u = es["pendenza_area_utile"]
    assert u["esito"] == "interferenza" and u["effetto"] == "esclude" and u["quota"] > 0.95
    assert "_geom" in u and A_m2(u["_geom"]) == pytest.approx(40000, rel=0.05)
    assert es["esposizione_nord"]["esito"] == "interferenza"
    assert all("effetto_prudente" in e for e in es.values())
    assert u["letture"]["norma"]["soglia_pct"] == 20 and u["letture"]["prudente"]["soglia_pct"] == 15
    assert "_geom_prudente" in u
    # 17 %: sotto la soglia «norma» (20 %), sopra la «prudente» (15 %)
    sole._copia.clear()
    es = per_id(sole.valuta(ALTAMURA, ctx("/inesistente"), quote=_piano(17.0)))
    u = es["pendenza_area_utile"]
    assert u["esito"] == "interferenza" and u["quota"] == 0.0 and "_geom" not in u and "_geom_prudente" in u
    assert u["letture"]["norma"]["quota_esclusa"] == 0.0 and u["letture"]["prudente"]["quota_esclusa"] > 0.95
    assert "15 %" in u["nota"] and "20 %" in u["nota"]
    # soglia scelta dall'utente (30 %, vale per tutte e due le letture): niente da togliere
    sole._copia.clear()
    es = per_id(sole.valuta(ALTAMURA, ctx("/inesistente", soglia_pendenza_pct=30), quote=_piano(25.0)))
    assert es["pendenza_area_utile"]["esito"] == "nessuna" and "30 %" in es["pendenza_area_utile"]["nota"]
    assert es["pendenza_area_utile"]["letture"]["prudente"]["soglia_pct"] == 30
    sole._copia.clear()
    es = per_id(sole.valuta(GRAVINA, ctx("/inesistente"), quote=_piano(2.0)))
    assert es["pendenza_forte"]["esito"] == "nessuna" and es["esposizione_nord"]["esito"] == "nessuna"
    assert es["pendenza_area_utile"]["esito"] == "nessuna"


def A_m2(g):
    return trasforma(A3035.transform, g).area


def test_pendenza_tolta_dall_area_utile(monkeypatch, tmp_path):
    """L'analisi dell'agente E toglie la parte ripida dall'area utile (effetto «esclude» con _geom)."""
    from fv_vincoli import analisi
    sole._copia.clear()
    x, y = A3035.transform(16.55, 40.83)

    def quote(punti, fonti):          # metà ovest piana, metà est al 40 %
        fonti.append("dtm")
        out = []
        for lon, lat in punti:
            px, _py = A3035.transform(lon, lat)
            out.append(400.0 + max(0.0, px - (x + 100)) * 0.40)
        return out
    monkeypatch.setattr(sole, "quote_server", quote)
    monkeypatch.setattr(sole, "_pvcalc", lambda p: (_ for _ in ()).throw(RuntimeError("niente rete")))
    monkeypatch.setattr(sole, "da_clima", lambda istat: None)
    r = analisi.analizza(ALTAMURA, 100.0, dati=tmp_path)
    e = next(x for x in r["esiti"] if x["strato"] == "pendenza_area_utile")
    assert e["esito"] == "interferenza" and 0.4 < e["quota"] < 0.6 and "_geom" not in e
    # 40.000 m² − margine di 5 m − metà ripida ≈ 18.000–20.000 m²
    assert 15000 < r["utilizzabile_m2"] < 21000


PVGIS = {"inputs": {"meteo_data": {"radiation_db": "PVGIS-SARAH3", "year_min": 2005, "year_max": 2023,
                                   "horizon_db": "DEM-calculated"},
                    "mounting_system": {"fixed": {"slope": {"value": 35, "optimal": True},
                                                  "azimuth": {"value": -7, "optimal": True}}}},
         "outputs": {"monthly": {"fixed": [{"month": m, "E_m": 100.0 + m} for m in range(1, 13)]},
                     "totals": {"fixed": {"E_y": 1469.33, "H(i)_y": 1889.76, "l_total": -22.25, "SD_y": 50.28}}}}


def test_producibilita_pvgis_e_ripieghi():
    sole._copia.clear()
    chiesti = []

    def pv(p):
        chiesti.append(p)
        return PVGIS
    c = ctx("/x", potenza_kwp=900.0)
    s = sole.producibilita(GRAVINA, c, pvcalc=pv, orizzonte=lambda lat, lon: [5.0] * 36, quote=_piano(3.0))
    assert s["kwh_kwp"] == pytest.approx(1469.3) and s["mwh_anno"] == pytest.approx(1322.4, abs=0.1)
    assert s["inclinazione"] == 35 and s["orientamento"] == pytest.approx(173.0)
    assert len(s["kwh_kwp_mensili"]) == 12 and "PVGIS" in s["fonte"]
    assert chiesti[0]["optimalangles"] == 1 and "userhorizon" in chiesti[0]
    assert s["terreno"]["disponibile"] and "_geom_ripida" not in s["terreno"]

    def giu(p):
        raise RuntimeError("PVGIS 503")
    r = sole.producibilita(GRAVINA, c, pvcalc=giu, orizzonte=None,
                           clima=lambda istat: {"kwh_kwp": 1450.0, "metodo": "clima del comune"}, quote=_piano(3.0))
    assert r["kwh_kwp"] == 1450.0 and r["mwh_anno"] == pytest.approx(1305.0)
    assert sole.producibilita(GRAVINA, c, pvcalc=giu, orizzonte=None, clima=lambda i: None, quote=_piano(3.0)) is None


def test_da_clima_con_meteo_finto(monkeypatch):
    pd = pytest.importorskip("pandas")
    ore = pd.date_range("2024-01-01", "2024-12-31 23:00", freq="h", tz="UTC")
    o = pd.DataFrame({"time": ore, "shortwave_radiation": 1650.0 * 1000 / len(ore)})   # 1.650 kWh/m² all'anno

    class Meteo:
        @staticmethod
        def storico_orario(istat):
            return o
    monkeypatch.setattr(sole, "_servizio", lambda nome: Meteo if nome == "meteo" else None)
    r = sole.da_clima("072023")
    assert r["ghi_kwh_m2"] == pytest.approx(1650.0, abs=1) and r["kwh_kwp"] == pytest.approx(1485.0, abs=1)


def test_carta_consumo_recente_nomi():
    """Nel groupware: cartella dell'anno più recente, file con l'anno (non un periodo, non la versione a 2,5 m)."""
    pytest.importorskip("rasterio")
    G = "https://groupware.sinanet.isprambiente.it/uso-copertura-e-consumo-di-suolo/library/consumo-di-suolo"
    pagine = {
        G: f'<a href="{G}/carta-nazionale-consumo-suolo-2024">2024</a><a href="{G}/carta-nazionale-consumo-suolo-2025/">2025</a>',
        f"{G}/carta-nazionale-consumo-suolo-2025/":
            f'<a href="{G}/carta-nazionale-consumo-suolo-2025/cambiamenti-2024-2025">c</a>'
            f'<a href="/x/download/a/consumo_suolo_2024-2025.tif">p</a>'
            f'<a href="/x/download/b/CS_2025_2_5m.tif">fine</a>'
            f'<a href="/x/download/c/consumo_suolo_2025_10m.tif">giusta</a>',
    }

    class Client:
        def get(self, url, params=None):
            class R:
                text = pagine.get(url, pagine.get(url.rstrip("/") + "/", ""))

                def raise_for_status(self):
                    pass
            return R()
    k = SU.carta_consumo_recente(Client())
    assert k["nome"] == "consumo_suolo_2025_10m.tif" and k["anno"] == 2025
