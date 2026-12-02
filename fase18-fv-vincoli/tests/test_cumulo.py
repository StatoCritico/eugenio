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


# ------------------------------------------------------------------------------------------------- cumulo
def _archivio(tmp_path: Path, impianti: list[tuple], fonte: str = "osm") -> Path:
    """impianti: [(x, y, lato_m, anno)] relativi a C0 → impianti_fv_osm.sqlite o impianti_fv_tzsam.sqlite (§ 2)."""
    el = []
    for k, (x, y, lato, anno) in enumerate(impianti):
        g = quadrato(x, y, lato)
        area = g.area
        g4 = I.in_gradi(g)
        p = g4.representative_point()
        el.append((g4, f"Impianto {fonte} {k}", "fv_terra",
                   {"area_m2": area, "mwp_stimati": I.mwp_stimati(area, anno), "anno": anno, "fonti": [fonte],
                    "comune": "Prova", "prov": "BA", "regione": "Puglia", "lon": p.x, "lat": p.y}))
    if fonte == "osm":
        info = {"id": I.ID_OSM, "fonte": "OpenStreetMap", "licenza": "ODbL 1.0", "attribuzione": I.ATTRIBUZIONE_OSM}
    else:
        info = {"id": I.ID_TZSAM, "fonte": "TransitionZero TZ-SAM", "licenza": "CC BY-NC 4.0",
                "attribuzione": I.ATTRIBUZIONE_TZSAM.format(edizione="prova"), "modifiche": I.MODIFICHE_TZSAM}
    dest = tmp_path / f"impianti_fv_{fonte}.sqlite"
    I._scrivi(dest, {**info, "edizione": "2026-11-30", "soglia_m2": "2000", "densita_mwp_ha": json.dumps(I.DENSITA_MWP_HA)},
              el)
    return dest


def terreno(lato=100):
    return I.in_gradi(quadrato(0, 0, lato))


def test_fasce_e_distanze_solo_osm(tmp_path):
    # centri a 0,5 / 2 / 4 / 8 / 15 / 25 km a est del terreno (lato 100 m: bordo a 50 m dal centro)
    _archivio(tmp_path, [(d, 0, 100, 2011) for d in (500, 2000, 4000, 8000, 15000, 25000)])
    r = cumulo.cumulo(terreno(), {"dati": tmp_path, "superficie_m2": 10000, "regione": "Puglia"})
    assert r["disponibile"] and r["fasce_km"] == [1, 3, 5, 10, 20]
    assert {f["km"]: f["totale"]["n"] for f in r["fasce"]} == {1: 1, 3: 2, 5: 3, 10: 4, 20: 5}   # 25 km è fuori
    assert all(f["tzsam_solo"]["n"] == 0 and f["osm"]["n"] == f["totale"]["n"] for f in r["fasce"])
    d = [x["distanza_m"] for x in r["impianti"]]
    assert d == sorted(d) and d[0] == pytest.approx(500 - 50 - 50, abs=2)          # bordo-bordo
    assert r["fasce"][-1]["totale"]["mwp_stimati"] == pytest.approx(5 * I.mwp_stimati(10000, 2011), abs=0.01)
    assert r["fasce"][-1]["totale"]["ettari"] == pytest.approx(5.0, abs=0.01)
    assert r["indici"]["quota_superficie_pct"] == pytest.approx(100 * 5 * 10000 / (math.pi * 20050 ** 2), abs=6e-4)
    # senza archivio TZ-SAM: niente nota NC, licenza solo ODbL, ma si dice che manca
    assert r["licenza"].startswith("ODbL") and "CC BY-NC" not in r["licenza"] and "TZ-SAM non presente" in r["nota"]


def test_unione_al_volo_osm_tzsam(tmp_path):
    # OSM: 4 ha a 2 km; TZ-SAM: lo stesso impianto (un po' più largo, deve contare una volta con l'area OSM),
    # un impianto solo TZ-SAM di 1 ha a 8 km, uno a 30 km (fuori)
    _archivio(tmp_path, [(2000, 0, 200, 2011)], "osm")
    _archivio(tmp_path, [(2000, 0, 220, 2017), (8000, 0, 100, 2021), (30000, 0, 100, 2021)], "tzsam")
    r = cumulo.cumulo(terreno(), {"dati": tmp_path}, [3, 10])
    f3, f10 = r["fasce"]
    assert f3["osm"]["n"] == 1 and f3["tzsam_solo"]["n"] == 0 and f3["totale"]["ettari"] == pytest.approx(4.0, abs=0.01)
    assert f10["osm"]["n"] == 1 and f10["tzsam_solo"]["n"] == 1 and f10["totale"]["n"] == 2
    assert f10["tzsam_solo"]["mwp_stimati"] == pytest.approx(I.mwp_stimati(10000, 2021), abs=0.01)
    assert f10["totale"]["mwp_stimati"] == pytest.approx(I.mwp_stimati(40000, 2011) + I.mwp_stimati(10000, 2021), abs=0.02)
    assert r["nota"].startswith(I.NOTA_TZSAM) and "CC BY-NC 4.0" in r["licenza"]
    assert [x["fonte"] for x in r["impianti"]] == ["osm", "tzsam"]
    # con fasce che non arrivano al solo-TZ-SAM: niente nota NC
    r1 = cumulo.cumulo(terreno(), {"dati": tmp_path}, [3])
    assert "CC BY-NC" not in r1["licenza"] and r1["nota"] == ""


def test_epoca_da_tzsam():
    # OSM senza anno: prende l'anno più vecchio dei TZ-SAM che lo ricoprono (stesso criterio dei doppioni); un TZ-SAM
    # «grappolo» più grande dell'impianto vale; un TZ-SAM che lo tocca appena no; TZ-SAM senza anno non conta
    osm = [quadrato(0, 0, 200), quadrato(5000, 0, 200), quadrato(9000, 0, 200)]
    tz = [quadrato(0, 0, 220), quadrato(50, 0, 600), quadrato(5000 + 195, 0, 200), quadrato(9000, 0, 200)]
    assert I.epoca_da_tzsam(osm, tz, [2019, 2017, 2017, None]) == [2017, None, None]
    assert I.epoca_da_tzsam(osm, [], []) == [None, None, None] and I.epoca_da_tzsam([], tz, [2017] * 4) == []


def test_cumulo_epoca_osm_da_tzsam(tmp_path):
    # Impianto OSM di 4 ha senza anno a 2 km, lo stesso in TZ-SAM visto nel 2017: conta una volta (OSM) con la densità
    # «entro il 2017», non «ignota»; un altro OSM con il suo anno (2022) lo tiene anche se TZ-SAM dice 2017
    _archivio(tmp_path, [(2000, 0, 200, None), (6000, 0, 200, 2022)], "osm")
    _archivio(tmp_path, [(2000, 0, 220, 2017), (6000, 0, 220, 2017)], "tzsam")
    r = cumulo.cumulo(terreno(), {"dati": tmp_path}, [3, 10])
    f3, f10 = r["fasce"]
    assert f3["totale"]["n"] == 1 and f3["tzsam_solo"]["n"] == 0
    assert f3["totale"]["mwp_stimati"] == pytest.approx(I.mwp_stimati(40000, 2017), abs=0.01)
    assert f3["totale"]["mwp_stimati"] < I.mwp_stimati(40000, None)
    assert f10["totale"]["mwp_stimati"] == pytest.approx(I.mwp_stimati(40000, 2017) + I.mwp_stimati(40000, 2022), abs=0.02)
    primo = r["impianti"][0]
    assert primo["fonte"] == "osm" and primo["anno"] == 2017 and primo["anno_fonte"] == "tzsam"
    assert r["impianti"][1]["anno"] == 2022 and "anno_fonte" not in r["impianti"][1]
    # TZ-SAM usato (anche solo per l'epoca): attribuzione e nota NC
    assert "CC BY-NC 4.0" in r["licenza"] and r["nota"].startswith(I.NOTA_TZSAM)
    # senza archivio TZ-SAM: densità «ignota»
    (tmp_path / "impianti_fv_tzsam.sqlite").unlink()
    r0 = cumulo.cumulo(terreno(), {"dati": tmp_path}, [3])
    assert r0["fasce"][0]["totale"]["mwp_stimati"] == pytest.approx(I.mwp_stimati(40000, None), abs=0.01)


def test_fasce_scelte_dall_utente():
    assert cumulo.fasce_valide([20, 1, 1, 5]) == [1, 5, 20]
    assert cumulo.fasce_valide([0.5, 80]) == [0.5]                 # oltre 50 km scartata
    assert cumulo.fasce_valide(None) == [1, 3, 5, 10, 20]
    assert cumulo.fasce_valide(["x"]) == [1, 3, 5, 10, 20]


def test_strato_mappa_separato_per_fonte(tmp_path):
    _archivio(tmp_path, [(2000, 0, 200, 2011)], "osm")
    _archivio(tmp_path, [(2000, 0, 220, 2017), (8000, 0, 100, 2021)], "tzsam")
    m = cumulo.strato_mappa(terreno(), {"dati": tmp_path}, [10])
    assert len(m["osm"]["features"]) == 1 and m["osm"]["licenza"].startswith("ODbL")
    assert "OpenStreetMap contributors" in m["osm"]["attribuzione"]
    assert len(m["tzsam"]["features"]) == 1                           # il doppione di OSM non si disegna
    assert m["tzsam"]["nota"] == I.NOTA_TZSAM and "modificati" in m["tzsam"]["modifiche"]
    assert "TransitionZero" in m["tzsam"]["attribuzione"]
    assert m["tzsam"]["features"][0]["geometry"]["type"] in ("Polygon", "MultiPolygon")


def test_distanza_cabina():
    lon, lat = I.in_gradi(shapely.Point(C0[0] + 3050, C0[1])).coords[0]
    lon2, lat2 = I.in_gradi(shapely.Point(C0[0] - 9050, C0[1])).coords[0]
    c = cumulo.distanza_cabina(terreno(), [{"nome": "CP Lontana", "lon": lon2, "lat": lat2},
                                           {"nome": "CP Vicina", "codice": "X1", "lon": lon, "lat": lat},
                                           {"nome": "senza coordinate"}])
    assert c["nome"] == "CP Vicina" and c["codice"] == "X1" and c["distanza_m"] == pytest.approx(3000, abs=2)
    assert cumulo.distanza_cabina(terreno(), []) is None


def test_cabina_nel_cumulo(tmp_path):
    _archivio(tmp_path, [(2000, 0, 100, 2011)])
    lon, lat = I.in_gradi(shapely.Point(C0[0] + 1050, C0[1])).coords[0]
    r = cumulo.cumulo(terreno(), {"dati": tmp_path, "cabine": [{"nome": "CP", "lon": lon, "lat": lat}]}, [5])
    assert r["cabina_primaria"]["distanza_m"] == pytest.approx(1000, abs=2)


def test_radar_compatibile(tmp_path):
    _archivio(tmp_path, [(2000, 0, 100, 2011), (8000, 0, 100, 2011), (28000, 0, 100, 2011)])
    r = cumulo.radar(terreno(), {"dati": tmp_path}, 30)
    assert r["fasce_km"] == [1, 3, 5, 10, 20, 30] and r["fasce"][-1]["totale"]["n"] == 3
    assert cumulo.radar(terreno(), {"dati": tmp_path}, 500)["fasce_km"][-1] == cumulo.FASCIA_MAX_KM


def test_ipc(tmp_path):
    # terreno di 10 ha (lato 316 m): R = √(S/π) = 178 m, R_AVA = 1.070 m; un impianto di 4 ha a 600 m dal centro
    lato = math.sqrt(100000)
    _archivio(tmp_path, [(600 + 100, 0, 200, 2011)])
    r = cumulo.cumulo(terreno(lato), {"dati": tmp_path, "superficie_m2": 100000, "regione": "Puglia"}, [10])
    ipc = r["indici"]["ipc_puglia"]
    r_ava = 6 * math.sqrt(100000 / math.pi)
    assert ipc["r_ava_m"] == pytest.approx(r_ava, abs=1)
    # S_IT = solo gli altri impianti del dominio (stralci della D.D. 162/2014 nelle relazioni di VIA, tappa 4)
    attesa = 100 * 40000 / (math.pi * r_ava ** 2)
    assert ipc["valore"] == pytest.approx(attesa, rel=0.02)
    assert ipc["supera"] is False and ipc["applicabile"] is True and ipc["supera_con_progetto"] is True
    assert ipc["valore_con_progetto"] == pytest.approx(100 * (40000 + 100000) / (math.pi * r_ava ** 2), rel=0.02)
    assert ipc["anagrafe_puglia"] is False and ipc["s_it_per_categoria_m2"]["autorizzato"] == 0


def test_sovrapposto_e_valuta(tmp_path):
    _archivio(tmp_path, [(0, 0, 200, 2011)], "osm")
    _archivio(tmp_path, [(5000, 0, 100, None)], "tzsam")
    r = cumulo.cumulo(terreno(100), {"dati": tmp_path, "superficie_m2": 10000})
    assert r["impianti"][0]["sovrapposto"] and r["indici"]["impianti_sovrapposti"] == 1
    assert r["indici"]["superficie_sovrapposta_m2"] == pytest.approx(10000, rel=0.01)
    e = cumulo.valuta(terreno(100), {"dati": tmp_path, "superficie_m2": 10000})[0]
    assert e["esito"] == "interferenza" and e["distanza_m"] == 0 and e["effetto"] == "informa"
    assert e["quota"] == pytest.approx(1.0, rel=0.01) and len(e["elementi"]) == 2
    assert "CC BY-NC" in e["licenza"] and I.NOTA_TZSAM in e["nota"]


def test_archivi_mancanti(tmp_path):
    r = cumulo.cumulo(terreno(), {"dati": tmp_path})
    assert r["disponibile"] is False and r["nota"] == cumulo.NOTA_MANCA and r["progetti_iter"] is None
    assert cumulo.valuta(terreno(), {"dati": tmp_path})[0]["esito"] == "non_disponibile"
    m = cumulo.strato_mappa(terreno(), {"dati": tmp_path})
    assert m["osm"]["features"] == [] and not m["osm"]["disponibile"]


def test_veloce_su_molti_impianti(tmp_path):
    # 20.000 impianti OSM e 10.000 TZ-SAM su un quadrato di 120 km: cumulo a 20 km sotto i 2 s
    import random
    rnd = random.Random(1)
    osm = [(rnd.uniform(-60000, 60000), rnd.uniform(-60000, 60000), rnd.uniform(50, 400), 2011) for _ in range(20000)]
    tz = [(x + 5, y, lato, 2017) for x, y, lato, _ in osm[:5000]] + \
         [(rnd.uniform(-60000, 60000), rnd.uniform(-60000, 60000), 100, 2017) for _ in range(5000)]
    _archivio(tmp_path, osm, "osm")
    _archivio(tmp_path, tz, "tzsam")
    t0 = time.perf_counter()
    r = cumulo.cumulo(terreno(), {"dati": tmp_path}, [1, 3, 5, 10, 20])
    assert time.perf_counter() - t0 < 2.0
    assert r["fasce"][-1]["osm"]["n"] >= sum(1 for x, y, lato, _ in osm if math.hypot(x, y) < 20000 - lato)
    assert len(r["impianti"]) == cumulo.MAX_ELENCO and r["elenco_troncato"]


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
