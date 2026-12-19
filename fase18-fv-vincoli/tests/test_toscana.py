"""Prove della Toscana (10/12/2026, L.R. Toscana 35/2026): strati dal grafo stradale e ferroviario e dal SISBON della
Regione su CAMPIONI VERI (tests/campioni/toscana_*: pochi elementi dei file originali vicino a Cascina, Regione Toscana,
CC BY 4.0) e regole delle aree idonee. Nessuna rete."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

from fv_vincoli import idonee  # noqa: E402

CAMPIONI = QUI / "campioni"
pyogrio = pytest.importorskip("pyogrio")
toscana = pytest.importorskip("fv_vincoli.regioni.toscana")


# ------------------------------------------------------------------------------------------------ strati
def test_filtro_strade_solo_regionali_a_carreggiate_separate():
    righe, extra = toscana.righe_strade(CAMPIONI / "toscana_elem_strad.shp")
    assert len(righe) == 8                                     # 8 tratti regionali a carreggiate separate nel campione
    assert all("FI-PI-LI" in n for _g, n, _t, _a in righe)
    assert all(a.get("comp_ele") == "carreggiate separate" for _g, _n, _t, a in righe)
    g = righe[0][0]
    assert g.geom_type in ("LineString", "MultiLineString") and 10.4 < g.centroid.x < 10.7   # già in EPSG:4326
    assert "comp_ele" in extra["filtro"]


def test_filtro_ferrovie_in_esercizio_fuori_dalle_gallerie():
    righe, _ = toscana.righe_ferrovie(CAMPIONI / "toscana_elem_ferr.shp")
    tutte = pyogrio.read_dataframe(CAMPIONI / "toscana_elem_ferr.shp", read_geometry=False)
    attese = ((tutte.cod_sta == "0200") & (tutte.cod_sed != "0700")).sum()
    assert 0 < len(righe) == attese < len(tutte)


def test_sisbon_solo_procedimenti_attivi(tmp_path):
    import zipfile
    cartella = tmp_path / "toscana"
    cartella.mkdir()
    with zipfile.ZipFile(cartella / "siti_bonifiche.zip", "w") as z:
        z.write(CAMPIONI / "toscana_sisbon.gpkg", "SitiBonifiche.gpkg")
    # niente rete: lo scarico non si fa, lo zip del campione è già al suo posto
    import fv_vincoli.scaricatori as sc
    vecchio = sc.scarica_file
    sc.scarica_file = lambda url, dest, *a, **k: Path(dest).stat().st_size
    try:
        righe, extra = toscana.righe_bonifiche(cartella)
    finally:
        sc.scarica_file = vecchio
    assert extra["punti_totali"] == 8 and extra["punti_attivi"] == len(righe) == 5
    assert all(g.geom_type == "Point" for g, *_ in righe)


# ------------------------------------------------------------------------------------------------ regole
def _archivi(tmp_path):
    """Archivi dei tre strati dai campioni (come li costruisce scarica)."""
    from fv_vincoli import registro
    from fv_vincoli.regioni import costruisci_strato
    s = {x["id"]: x for x in registro() if x["modulo"] == "regioni.toscana"}
    costruisci_strato(s["tos_strade_regionali_doppie"], toscana.righe_strade(CAMPIONI / "toscana_elem_strad.shp")[0], tmp_path)
    costruisci_strato(s["tos_ferrovie"], toscana.righe_ferrovie(CAMPIONI / "toscana_elem_ferr.shp")[0], tmp_path)
    return tmp_path


def _terreno_a(metri: float, lato: float = 100):
    """Quadrato di `lato` m a `metri` m (in x e y) dal punto medio del primo tratto della FI-PI-LI del campione."""
    from shapely.geometry import box
    from fv_vincoli.archivio import in_gradi, in_metri
    g = toscana.righe_strade(CAMPIONI / "toscana_elem_strad.shp")[0][0][0]
    c = in_metri(g.interpolate(0.5, normalized=True))
    return in_gradi(box(c.x + metri, c.y + metri, c.x + metri + lato, c.y + metri + lato))


BASE = [{"strato": "uso_suolo_agricolo", "esito": "interferenza", "quota": 1.0, "distanza_m": 0.0, "fonte": "ISPRA"},
        {"strato": "paesaggio_136", "esito": "nessuna", "distanza_m": 3000.0,
         "fasce": [{"m": 500, "tipi": None, "quota": 0.0}]},
        {"strato": "natura2000", "esito": "nessuna", "distanza_m": 5000.0},
        {"strato": "aree_protette", "esito": "nessuna", "distanza_m": 5000.0},
        {"strato": "impianti_fv_osm", "esito": "nessuna", "distanza_m": 2000.0}]


def _classe(tmp_path, terreno, **ctx):
    dati = _archivi(tmp_path)
    c = {"regione": "Toscana", "dati": str(dati), "potenza_kwp": 900, "comune_istat": "050008", **ctx}
    es = toscana.valuta(terreno, c)
    # 18/12/2026: PIT e vincolo idrogeologico (agente centro) non hanno archivio in queste prove: li si tratta come
    # «nessun bene vicino», come paesaggio_136 nella BASE, invece di «non disponibile» (che porta a «da verificare»)
    for e in es:
        if e["esito"] == "non_disponibile" and (e["strato"].startswith("tos_pit_") or e["strato"] == "tos_vincolo_idrogeologico"):
            e.update(esito="nessuna", distanza_m=3000.0, fasce=[{"m": 500, "tipi": None, "quota": 0.0}])
    return idonee.classifica(BASE + es, c), es


def test_entro_300_m_dalla_fipili_idonea_da_confermare(tmp_path):
    r, es = _classe(tmp_path, _terreno_a(60))
    e = next(x for x in es if x["strato"] == "tos_strade_regionali_doppie")
    assert e["fasce"][0]["m"] == 300 and e["fasce"][0]["quota"] == 1.0
    assert r["classe"] == "idonea_da_confermare"
    c = next(x for x in r["criteri"] if x["id"] == "tos_3g_strade")
    assert c["livello"] == "da_confermare" and any("Cammini" in t for t in c["limiti"])
    assert "Cammini" in r["dichiarazione"]
    # le aree idonee regionali non tolgono il divieto del FV a terra in zona agricola
    assert r["agricolo"]["fv_a_terra"] == "vietato"


def test_parte_oltre_300_m_non_basta(tmp_path):
    r, es = _classe(tmp_path, _terreno_a(60, lato=600))        # quadrato grande: in parte oltre 300 m
    e = next(x for x in es if x["strato"] == "tos_strade_regionali_doppie")
    assert 0 < e["fasce"][0]["quota"] < 1
    c = next(x for x in r["criteri"] if x["id"] == "tos_3g_strade")
    assert c["copertura"] == "parziale" and r["classe"] == "da_verificare"


def test_oltre_5_mw_edifici_residenziali_da_verificare(tmp_path):
    r, _ = _classe(tmp_path, _terreno_a(60), potenza_kwp=6000)
    assert not any(x["id"] == "tos_3g_strade" for x in r["criteri"])
    c = next(x for x in r["criteri"] if x["id"] == "tos_3g_strade_oltre5")
    assert c["livello"] == "dubbia" and r["classe"] == "da_verificare"
    assert any("150 m" in m for m in r["motivi"])


def test_beni_tutelati_entro_500_m_escludono(tmp_path):
    base = [dict(x) for x in BASE]
    base[1] = {"strato": "paesaggio_136", "esito": "vicino", "distanza_m": 200.0, "quota": 0.0,
               "fasce": [{"m": 500, "tipi": None, "quota": 1.0, "distanza_m": 200.0}]}
    dati = _archivi(tmp_path)
    ctx = {"regione": "Toscana", "dati": str(dati), "potenza_kwp": 900, "comune_istat": "050008"}
    r = idonee.classifica(base + toscana.valuta(_terreno_a(60), ctx), ctx)
    c = next(x for x in r["criteri"] if x["id"] == "tos_3g_strade")
    assert c["copertura"] == "esclusa" and r["classe"] != "idonea_da_confermare"


def test_impianti_vicini_sulla_sau_aprono_una_verifica(tmp_path):
    base = [dict(x) for x in BASE]
    base[4] = {"strato": "impianti_fv_osm", "esito": "vicino", "distanza_m": 250.0, "quota": 0.0}
    dati = _archivi(tmp_path)
    ctx = {"regione": "Toscana", "dati": str(dati), "potenza_kwp": 900, "comune_istat": "050008"}
    r = idonee.classifica(base + toscana.valuta(_terreno_a(60), ctx), ctx)
    c = next(x for x in r["criteri"] if x["id"] == "tos_3g_strade")
    assert c["livello"] == "dubbia" and any("art. 8 c. 1" in t for t in c["limiti"])


def test_agrivoltaico_e_soglie_sau(tmp_path):
    r, _ = _classe(tmp_path, _terreno_a(2000), agrivoltaico=True)     # lontano da strade e ferrovie
    c = next(x for x in r["criteri"] if x["id"] == "tos_5_agrivoltaico")
    assert c["copertura"] == "intera" and r["classe"] == "idonea_da_confermare"
    sau = next(i for i in r["informazioni"] if i["id"] == "tos_5_soglie_sau")
    # Cascina (050008): SAU ISTAT 2020 4.386 ha → 3 % = 132 ha; Toscana 651.434 ha → 0,8–1,2 %
    assert "4.386 ha" in sau["misura"] and "132 ha" in sau["misura"] and "5.211–7.817 ha" in sau["misura"]
    # oltre 20 MW l'art. 5 non vale
    r2, _ = _classe(tmp_path, _terreno_a(2000), agrivoltaico=True, potenza_kwp=25000)
    assert not any(x["id"] == "tos_5_agrivoltaico" for x in r2["criteri"])


def test_soglie_sau_numeri():
    t = idonee.soglie_sau("053011", {"comune": 3.0}, "Toscana")            # Grosseto
    assert "29.747 ha" in t and "892 ha" in t
    assert "non calcolata" in idonee.soglie_sau("", {"comune": 3.0})


def test_fuori_toscana_regole_toscane_assenti():
    r = idonee.classifica(BASE, {"regione": "Umbria", "potenza_kwp": 900})
    assert not any(c["id"].startswith("tos_") for c in r["criteri"])
