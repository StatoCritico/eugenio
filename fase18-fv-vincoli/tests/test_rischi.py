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
from shapely.ops import transform as trasforma  # noqa: E402

import fv_vincoli as F  # noqa: E402
from fv_vincoli import scaricatori as S, sole, strati_rischi as R, strati_suolo as SU  # noqa: E402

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
    assert {"frane_pai_p3p4", "frane_pai_p1p2", "alluvioni_p3", "alluvioni_p2", "alluvioni_p1", "iffi_frane",
            "vincolo_idrogeologico", "incendi_effis", "sin", "uso_suolo_agricolo", "uso_suolo_bosco",
            "suolo_consumato", "cave_miniere", "pendenza_forte", "esposizione_nord"} <= ids
    eff = {s["id"]: s["effetto"] for s in st}
    assert eff["frane_pai_p3p4"] == eff["alluvioni_p3"] == "esclude"
    assert eff["frane_pai_p1p2"] == eff["alluvioni_p2"] == eff["alluvioni_p1"] == "condiziona"
    assert eff["sin"] == eff["cave_miniere"] == "idonea"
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
                "fonte", "licenza", "anno", "nota"} <= set(e)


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
    assert n == {"frane_pai_p3p4": 1, "frane_pai_p1p2": 1}
    e = per_id(R.valuta(GRAVINA, ctx(tmp_path)))
    assert e["frane_pai_p3p4"]["esito"] == "interferenza"
    assert 0.4 < e["frane_pai_p3p4"]["quota"] < 0.6
    assert e["frane_pai_p3p4"]["elementi"][0]["tipo"] == "P3"
    assert "Autorità di bacino" in e["frane_pai_p3p4"]["nota"]
    assert e["frane_pai_p1p2"]["esito"] == "nessuna"
    assert "_geom" in e["frane_pai_p3p4"]             # per la superficie utilizzabile (effetto «esclude»)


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
    assert e["alluvioni_p3"]["esito"] == "interferenza" and e["alluvioni_p3"]["effetto"] == "esclude"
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
    assert es["esposizione_nord"]["esito"] == "interferenza"
    sole._copia.clear()
    es = per_id(sole.valuta(GRAVINA, ctx("/inesistente"), quote=_piano(2.0)))
    assert es["pendenza_forte"]["esito"] == "nessuna" and es["esposizione_nord"]["esito"] == "nessuna"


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
