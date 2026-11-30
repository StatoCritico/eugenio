"""Prove del radar degli impianti FV a terra (cumulo.py), del costruttore (impianti_fv.py) e di Econnextion, con campioni
sintetici: nessun dato vero (né OSM, né TZ-SAM, né Terna)."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import pytest
import shapely
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fv_vincoli import cumulo, econnextion  # noqa: E402
from fv_vincoli import impianti_fv as I  # noqa: E402

LON0, LAT0 = 16.45, 40.80                       # Murgia (solo come posizione)
C0 = Transformer.from_crs(4326, 3035, always_xy=True).transform(LON0, LAT0)


def quadrato(x, y, lato):
    """Quadrato in EPSG:3035 col centro in (x, y) relativo a C0."""
    return shapely.box(C0[0] + x - lato / 2, C0[1] + y - lato / 2, C0[0] + x + lato / 2, C0[1] + y + lato / 2)


def cand(g, fonte="osm", tipo="plant", mw=None, anno=None, rif="w1", tetto=False, nome=""):
    return {"geom": g, "fonte": fonte, "tipo": tipo, "rif": rif, "nome": nome, "operatore": "", "mw": mw, "anno": anno,
            "tetto": tetto}


# ------------------------------------------------------------------------------------------------- impianti_fv
def test_potenza_e_anno():
    assert I.potenza_mw("1 MW") == 1.0
    assert I.potenza_mw("998 kW") == pytest.approx(0.998)
    assert I.potenza_mw("1,5 MWp") == 1.5
    assert I.potenza_mw("0.99MW") == 0.99
    assert I.potenza_mw("yes") is None and I.potenza_mw("1000") is None and I.potenza_mw(None) is None
    assert I.anno("2011-06") == 2011 and I.anno("~2010") == 2010 and I.anno("") is None and I.anno("1850") is None


def test_densita_per_epoca():
    assert I.densita(2011) == I.DENSITA_MWP_HA["entro_2017"]
    assert I.densita(2023) == I.DENSITA_MWP_HA["dal_2018"]
    assert I.densita(None) == I.DENSITA_MWP_HA["ignota"]
    assert I.mwp_stimati(20000, 2011) == pytest.approx(2 * I.DENSITA_MWP_HA["entro_2017"])


def test_generatori_dentro_recinto_e_tetti():
    recinto = cand(quadrato(0, 0, 200), tipo="plant", rif="w10")
    dentro = cand(quadrato(0, 0, 50), tipo="generator", rif="w11")
    # due file di pannelli vicine (5 m) fuori dal recinto: un solo impianto
    fila1 = cand(quadrato(1000, 0, 60), tipo="generator", rif="w12", mw=0.5)
    fila2 = cand(quadrato(1065, 0, 60), tipo="generator", rif="w13", mw=0.5)
    tetto = cand(quadrato(3000, 0, 100), tipo="generator", rif="w14", tetto=True)
    out = I.raggruppa_generatori([recinto, dentro, fila1, fila2, tetto])
    assert len(out) == 2
    gruppo = next(c for c in out if c["tipo"] == "generator")
    assert gruppo["n_generatori"] == 2 and gruppo["mw"] == pytest.approx(1.0)


def test_unione_senza_doppioni():
    a = cand(quadrato(0, 0, 200), rif="w1")                                  # 4 ha OSM
    b = cand(quadrato(500, 0, 150), rif="w2")                                # 2,25 ha OSM
    # TZ-SAM: un «cluster» che copre a e b (deve confermarli, non fonderli) e uno da solo
    tz_ab = cand(shapely.union_all([quadrato(0, 0, 210), quadrato(500, 0, 160), quadrato(250, 0, 300).difference(
        quadrato(250, 0, 299))]), fonte="tzsam", tipo="tzsam", mw=4.0, anno=2017, rif="77")
    tz_solo = cand(quadrato(3000, 0, 100), fonte="tzsam", tipo="tzsam", mw=0.5, anno=2021, rif="78")
    piccolo = cand(quadrato(6000, 0, 30), rif="w3")                          # 900 m²: sotto soglia
    imp = I.unisci([a, b, tz_ab, tz_solo, piccolo])
    assert len(imp) == 3
    per_area = sorted(imp, key=lambda x: -x["area_m2"])
    assert per_area[0]["fonti"] == ["osm", "tzsam"] and per_area[1]["fonti"] == ["osm", "tzsam"]
    assert per_area[0]["area_m2"] == pytest.approx(40000, rel=1e-6)          # vale il recinto OSM
    assert per_area[0]["mwp_tzsam"] + per_area[1]["mwp_tzsam"] == pytest.approx(4.0, rel=0.05)
    assert per_area[0]["anno"] == 2017 and per_area[0]["mwp_stimati"] == pytest.approx(4 * I.DENSITA_MWP_HA["entro_2017"])
    assert per_area[2]["fonti"] == ["tzsam"] and per_area[2]["anno"] == 2021


def test_unione_osm_sovrapposti():
    a = cand(quadrato(0, 0, 200), rif="w1")
    b = cand(quadrato(20, 0, 200), rif="w2")             # 90 % sovrapposto: stesso impianto
    c = cand(quadrato(195, 0, 200), rif="w3")            # tocca appena: impianto diverso
    imp = I.unisci([a, b, c])
    assert len(imp) == 2


def test_ispra_cambi_classe_125(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    import numpy as np
    from rasterio.transform import from_origin
    a = np.zeros((40, 40), dtype="uint32")
    a[2:12, 2:12] = 2125          # 1 ha passato da suolo non consumato a FV a terra
    a[20:25, 20:30] = 122125      # 0,5 ha da cantiere a FV
    a[30:35, 30:35] = 2111        # edificio: non conta
    f = tmp_path / "cambi.tif"
    with rasterio.open(f, "w", driver="GTiff", width=40, height=40, count=1, dtype="uint32", crs="EPSG:3035",
                       transform=from_origin(C0[0], C0[1], 10, 10)) as dst:
        dst.write(a, 1)
    out = I.leggi_ispra_cambi(f)
    assert sorted(round(c["geom"].area) for c in out) == [5000, 10000]
    imp = I.unisci(out)
    assert all(i["fonti"] == ["ispra"] and "solo ISPRA" in i["nota"] for i in imp)


# ------------------------------------------------------------------------------------------------- radar
def _archivio(tmp_path: Path, impianti: list[tuple]) -> Path:
    """impianti: [(x, y, lato_m, anno, fonti)] relativi a C0 → impianti_fv.sqlite nel formato del contratto."""
    el = []
    for k, (x, y, lato, anno, fonti) in enumerate(impianti):
        g = quadrato(x, y, lato)
        area = g.area
        g4 = I.in_gradi(g)
        p = g4.representative_point()
        el.append((g4, f"Impianto {k}", "fv_terra", {"area_m2": area, "mwp_stimati": I.mwp_stimati(area, anno),
                                                       "anno": anno, "fonti": fonti, "comune": "Prova", "prov": "BA",
                                                       "regione": "Puglia", "lon": p.x, "lat": p.y}))
    dest = tmp_path / "impianti_fv.sqlite"
    I._scrivi(dest, {"id": "impianti_fv", "fonte": "OpenStreetMap", "licenza": "ODbL 1.0 (OpenStreetMap)",
                     "attribuzione": I.ATTRIBUZIONE_OSM, "edizione": "prova", "soglia_m2": "2000",
                     "densita_mwp_ha": json.dumps(I.DENSITA_MWP_HA)}, el)
    return dest


def terreno(lato=100):
    return I.in_gradi(quadrato(0, 0, lato))


def test_radar_fasce_e_distanze(tmp_path):
    # centri a 0,5 / 2 / 4 / 8 / 15 / 25 / 35 km a est del terreno (lato 100 m: bordo a 50 m dal centro)
    distanze = [500, 2000, 4000, 8000, 15000, 25000, 35000]
    _archivio(tmp_path, [(d, 0, 100, 2011, ["osm"]) for d in distanze])
    r = cumulo.radar(terreno(), {"dati": tmp_path, "superficie_m2": 10000, "regione": "Puglia"}, 30)
    assert r["disponibile"] and r["n_impianti"] == 6               # quello a 35 km è fuori
    d = [x["distanza_m"] for x in r["impianti"]]
    assert d == sorted(d)
    assert d[0] == pytest.approx(500 - 50 - 50, abs=2)             # bordo-bordo
    fasce = {f["km"]: f["n"] for f in r["fasce"]}
    assert fasce == {1: 1, 3: 2, 5: 3, 10: 4, 20: 5, 30: 6}
    assert r["mwp_stimati"] == pytest.approx(6 * I.mwp_stimati(10000, 2011), abs=0.01)
    assert r["indici"]["area_studio_km2"] == pytest.approx(math.pi * 30.05 ** 2, rel=0.01)
    assert r["indici"]["quota_superficie_pct"] == pytest.approx(100 * 6 * 10000 / (math.pi * 30050 ** 2), abs=6e-4)
    assert r["fonti"][0]["licenza"].startswith("ODbL")


def test_radar_raggio_variabile_e_limiti(tmp_path):
    _archivio(tmp_path, [(2000, 0, 100, 2011, ["osm"]), (8000, 0, 100, 2011, ["osm"])])
    r = cumulo.radar(terreno(), {"dati": tmp_path}, 5)
    assert r["raggio_km"] == 5 and [f["km"] for f in r["fasce"]] == [1, 3, 5] and r["n_impianti"] == 1
    assert cumulo.radar(terreno(), {"dati": tmp_path}, 500)["raggio_km"] == cumulo.RAGGIO_MAX_KM
    assert cumulo.radar(terreno(), {"dati": tmp_path}, 0.1)["raggio_km"] == cumulo.RAGGIO_MIN_KM


def test_radar_ipc(tmp_path):
    # terreno di 10 ha (lato 316 m): R = √(S/π) = 178 m, R_AVA = 1.070 m; un impianto di 4 ha a 600 m dal centro
    lato = math.sqrt(100000)
    _archivio(tmp_path, [(600 + 100, 0, 200, 2011, ["osm"])])
    r = cumulo.radar(terreno(lato), {"dati": tmp_path, "superficie_m2": 100000, "regione": "Puglia"}, 10)
    ipc = r["indici"]["ipc_puglia"]
    r_ava = 6 * math.sqrt(100000 / math.pi)
    assert ipc["r_ava_m"] == pytest.approx(r_ava, abs=1)
    attesa = 100 * (40000 + 100000) / (math.pi * r_ava ** 2)        # impianto tutto dentro l'AVA + terreno
    assert ipc["valore"] == pytest.approx(attesa, rel=0.02)
    assert ipc["supera"] is True and ipc["applicabile"] is True


def test_radar_sovrapposto_e_valuta(tmp_path):
    _archivio(tmp_path, [(0, 0, 200, 2011, ["osm", "tzsam"]), (5000, 0, 100, None, ["tzsam"])])
    r = cumulo.radar(terreno(100), {"dati": tmp_path, "superficie_m2": 10000}, 30)
    assert r["impianti"][0]["sovrapposto"] and r["indici"]["impianti_sovrapposti"] == 1
    assert r["indici"]["superficie_sovrapposta_m2"] == pytest.approx(10000, rel=0.01)
    e = cumulo.valuta(terreno(100), {"dati": tmp_path, "superficie_m2": 10000})[0]
    assert e["esito"] == "interferenza" and e["distanza_m"] == 0 and e["effetto"] == "informa"
    assert e["quota"] == pytest.approx(1.0, rel=0.01) and len(e["elementi"]) == 2


def test_radar_archivio_mancante(tmp_path):
    r = cumulo.radar(terreno(), {"dati": tmp_path}, 30)
    assert r["disponibile"] is False and r["nota"] == cumulo.NOTA_MANCA and r["progetti_iter"] is None
    assert cumulo.valuta(terreno(), {"dati": tmp_path})[0]["esito"] == "non_disponibile"


def test_radar_veloce_su_molti_impianti(tmp_path):
    # 20.000 impianti su un quadrato di 120 km: il radar a 30 km deve restare sotto i 2 s
    import random
    rnd = random.Random(1)
    imp = [(rnd.uniform(-60000, 60000), rnd.uniform(-60000, 60000), rnd.uniform(50, 400), 2011, ["osm"])
           for _ in range(20000)]
    _archivio(tmp_path, imp)
    t0 = time.perf_counter()
    r = cumulo.radar(terreno(), {"dati": tmp_path}, 30)
    assert time.perf_counter() - t0 < 2.0
    attesi = sum(1 for x, y, lato, *_ in imp if math.hypot(x, y) < 30000 - lato)
    assert r["n_impianti"] >= attesi and len(r["impianti"]) == cumulo.MAX_ELENCO and r["elenco_troncato"]


# ------------------------------------------------------------------------------------------------- Econnextion
def _mappa(tmp_path: Path) -> Path:
    """Mappa del sito sintetica: regione 16 «Puglia» con due comuni quadrati (10 km) a ovest e a est di C0."""
    S, AX, AY = 0.0010012596459353985, -313.67365575107954, 5226.851664605516
    utm = Transformer.from_crs(4326, 32632, always_xy=True)

    def percorso(x0, x1, y0, y1):
        pts = []
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            lon, lat = I.in_gradi(shapely.Point(C0[0] + x, C0[1] + y)).coords[0]
            e, n = utm.transform(lon, lat)
            pts.append(f"{S * e + AX:.4f},{-S * n + AY:.4f}")
        return "M" + "L".join(pts) + "Z"

    m = tmp_path / "mappa"
    m.mkdir()
    (m / "italia.json").write_text(json.dumps({"regioni": [{"cod": "16", "nome": "Puglia", "d": ""}]}), encoding="utf-8")
    (m / "16.json").write_text(json.dumps({"province": [{"cod": "072", "sigla": "BA", "nome": "Bari", "d": ""}],
                                           "comuni": [
        {"istat": "072001", "nome": "Ovest", "prov": "BA", "d": percorso(-10000, 0, -5000, 5000)},
        {"istat": "072002", "nome": "Sant'Est", "prov": "BA", "d": percorso(0, 10000, -5000, 5000)}]}), encoding="utf-8")
    return m


def test_econnextion_scarica_a_pagine():
    righe = [["PUGLIA", "BARI", "OVEST", "FER", "Solare", "STMG accettate", float(i)] for i in range(7)]
    chiamate = []

    def post(corpo):
        chiamate.append(corpo)
        i = int(corpo["pageIndex"])
        return {"Columns": {"Regione": "String", "Provincia": "String", "Comune": "String", "Tipo Impianto": "String",
                            "Fonte": "String", "Stato Connessione": "String", "Potenza (MW)": "Number"},
                "Count": 7, "Data": righe[i * 3:(i + 1) * 3], "LastDate": "/Date(1793401200000+0100)/"}

    econnextion.PAGINA, vecchia = 3, econnextion.PAGINA
    try:
        d = econnextion.scarica(post, pausa=0)
    finally:
        econnextion.PAGINA = vecchia
    assert len(d["righe"]) == 7 and len(chiamate) == 3 and d["aggiornamento"] == "2026-10-31"
    assert chiamate[0]["filterViewBy"] == "Municipality" and chiamate[0]["db"] == "enti"


def test_econnextion_archivio_e_radar(tmp_path):
    mappa = _mappa(tmp_path)
    col = ["Regione", "Provincia", "Comune", "Tipo Impianto", "Fonte", "Stato Connessione", "Potenza (MW)"]
    righe = [dict(zip(col, r)) for r in [
        ["PUGLIA", "BARI", "OVEST", "FER", "Solare", "Progetti con nulla osta", 100.0],
        ["PUGLIA", "BARI", "SANT'EST", "FER", "Solare", "STMG accettate", 50.0],
        ["PUGLIA", "BARI", "SANT'EST", "FER", "Eolico on-shore", "STMG accettate", 999.0],
        ["PUGLIA", "BARI", "NESSUNO", "FER", "Solare", "STMG accettate", 1.0]]]
    dati = tmp_path / "dati"
    r = econnextion.costruisci({"righe": righe, "aggiornamento": "2026-10-31"}, dati / "econnextion.sqlite", mappa)
    assert r["solare"] == 3 and r["comuni_non_abbinati"] == ["NESSUNO (BARI, PUGLIA)"]
    # terreno 2 km dentro «Ovest»: il cerchio di 1,5 km tocca solo Ovest, quello di 3 km anche «Sant'Est»
    t = I.in_gradi(quadrato(-2000, 0, 10))
    p = cumulo.progetti_iter(I.in_metri(t), {"dati": dati}, 1.5)
    assert [c["istat"] for c in p["comuni"]] == ["072001"]
    assert p["stati"][0]["stato"] == "Progetti con nulla osta" and p["stati"][0]["mw_comuni"] == 100.0
    q = p["comuni"][0]["quota_area"]
    assert p["mw_quota_totale"] == pytest.approx(100 * q, abs=0.11)
    assert p["mw_pesati"] == pytest.approx(100 * q * econnextion.PESI_STATO["Progetti con nulla osta"], abs=0.11)
    p2 = cumulo.progetti_iter(I.in_metri(t), {"dati": dati}, 3)
    assert {c["istat"] for c in p2["comuni"]} == {"072001", "072002"}
    assert sum(s["mw_comuni"] for s in p2["stati"]) == pytest.approx(150.0)     # l'eolico non conta
    # mai righe del file nella risposta: solo comuni, stati aggregati e totali
    assert set(p2) == {"comuni", "stati", "mw_quota_totale", "mw_pesati", "fonte", "licenza", "data", "nota"}


def test_comuni_mappa_e_ricerca(tmp_path):
    com = I.comuni_mappa(_mappa(tmp_path))
    assert [c["istat"] for c in com] == ["072001", "072002"] and com[0]["regione_nome"] == "Puglia"
    assert com[0]["geom"].area > 0
    cc = I.Comuni(com)
    lon, lat = I.in_gradi(shapely.Point(C0[0] - 5000, C0[1])).coords[0]
    assert cc.trova(lon, lat)["istat"] == "072001"
    lon, lat = I.in_gradi(shapely.Point(C0[0] + 50000, C0[1])).coords[0]
    assert cc.trova(lon, lat) is None
