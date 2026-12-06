"""Impianti da fonti rinnovabili di Global Energy Monitor (fv_vincoli/gem.py, 06/12/2026): lettura dei tracker da uno zip,
posizioni segnaposto, righe «TZ ID» separate, numeri per fascia, concorrenza e strato della mappa. Tracker sintetici
scritti qui (mai dati veri nel repository)."""
from __future__ import annotations

import sqlite3
import zipfile

import pytest
import shapely

openpyxl = pytest.importorskip("openpyxl")

from fv_vincoli import gem  # noqa: E402
from fv_vincoli.archivio import leggi_info  # noqa: E402

COL_EOL = ["Date Last Researched", "Country/Area", "Project Name", "Phase Name", "Capacity (MW)", "Installation Type",
           "Status", "Start year", "Operator", "Owner", "Latitude", "Longitude", "Location accuracy", "City",
           "Major area (prefecture, district)", "State/Province", "GEM location ID", "GEM phase ID",
           "Other IDs (unit/phase)", "Wiki URL"]
COL_IDRO = ["Date Last Researched", "Country/Area 1", "Country/Area 2", "Project Name", "Capacity (MW)", "Binational",
            "Country/Area 1 Capacity (MW)", "Country/Area 2 Capacity (MW)", "Status", "Start Year", "Technology Type",
            "Latitude", "Longitude", "Location Accuracy", "City 1", "State/Province 1", "GEM location ID", "GEM unit ID"]
COL_GEO = ["Date Last Researched", "Country/Area", "Project Name", "Unit Name", "Unit Capacity (MW)", "Technology",
           "Status", "Start Year", "Latitude", "Longitude", "Location Accuracy", "City", "State/Province",
           "GEM location ID", "GEM unit ID"]
# terreno di prova vicino a Troia (FG): 15,31 E 41,36 N
LON, LAT = 15.31, 41.36


def _riga(col, **v):
    return [v.get(c) for c in col]


def _xlsx(percorso, fogli: dict, about: str):
    wb = openpyxl.Workbook()
    wb.active.title = "About"
    wb["About"]["A1"] = about
    for nome, (col, righe) in fogli.items():
        ws = wb.create_sheet(nome)
        ws.append(col)
        for r in righe:
            ws.append(_riga(col, **r))
    wb.save(percorso)


@pytest.fixture()
def zip_gem(tmp_path):
    d = tmp_path / "xlsx"
    d.mkdir()
    eol = [
        # in esercizio a ~2,5 km, due fasi dello stesso progetto (si conta un parco)
        {"Country/Area": "Italy", "Project Name": "Parco A", "Phase Name": 1, "Capacity (MW)": 20, "Installation Type": "Onshore",
         "Status": "operating", "Start year": 2010, "Latitude": LAT, "Longitude": LON + 0.03, "Location accuracy": "exact",
         "GEM location ID": "L1", "GEM phase ID": "P1"},
        {"Country/Area": "Italy", "Project Name": "Parco A", "Phase Name": 2, "Capacity (MW)": 10, "Installation Type": "Onshore",
         "Status": "operating", "Start year": 2012, "Latitude": LAT, "Longitude": LON + 0.031, "Location accuracy": "exact",
         "GEM location ID": "L1", "GEM phase ID": "P2"},
        # in progetto a ~8 km
        {"Country/Area": "Italy", "Project Name": "Parco B", "Capacity (MW)": 80, "Installation Type": "Onshore",
         "Status": "pre-construction", "Latitude": LAT + 0.07, "Longitude": LON, "Location accuracy": "approximate",
         "GEM location ID": "L2", "GEM phase ID": "P3"},
        # due progetti diversi sulla stessa posizione approssimata: segnaposto, scartati
        {"Country/Area": "Italy", "Project Name": "Parco C", "Capacity (MW)": 30, "Installation Type": "Onshore",
         "Status": "operating", "Latitude": LAT + 0.01, "Longitude": LON + 0.01, "Location accuracy": "approximate",
         "GEM location ID": "L3", "GEM phase ID": "P4"},
        {"Country/Area": "Italy", "Project Name": "Parco D", "Capacity (MW)": 30, "Installation Type": "Onshore",
         "Status": "announced", "Latitude": LAT + 0.01, "Longitude": LON + 0.01, "Location accuracy": "approximate",
         "GEM location ID": "L4", "GEM phase ID": "P5"},
        # annullato: fuori dai numeri
        {"Country/Area": "Italy", "Project Name": "Parco E", "Capacity (MW)": 50, "Installation Type": "Onshore",
         "Status": "cancelled - inferred 4 y", "Latitude": LAT, "Longitude": LON - 0.02, "Location accuracy": "exact",
         "GEM location ID": "L5", "GEM phase ID": "P6"},
        # altro paese: ignorato
        {"Country/Area": "France", "Project Name": "Parc F", "Capacity (MW)": 50, "Installation Type": "Onshore",
         "Status": "operating", "Latitude": LAT, "Longitude": LON, "Location accuracy": "exact"},
    ]
    sol = [
        # progetto FV da 60 MW in costruzione a ~4 km: concorrenza
        {"Country/Area": "Italy", "Project Name": "FV G", "Capacity (MW)": 60, "Status": "construction",
         "Latitude": LAT - 0.035, "Longitude": LON, "Location accuracy": "exact", "GEM location ID": "S1", "GEM phase ID": "SP1"},
        # progetto sotto 20 MW e FV in esercizio: non usati
        {"Country/Area": "Italy", "Project Name": "FV H", "Capacity (MW)": 5, "Status": "announced",
         "Latitude": LAT - 0.02, "Longitude": LON, "Location accuracy": "exact", "GEM location ID": "S2", "GEM phase ID": "SP2"},
        {"Country/Area": "Italy", "Project Name": "FV I", "Capacity (MW)": 8, "Status": "operating",
         "Latitude": LAT - 0.01, "Longitude": LON, "Location accuracy": "exact", "GEM location ID": "S3", "GEM phase ID": "SP3"},
        # riga con «TZ ID»: archivio separato CC BY-NC
        {"Country/Area": "Italy", "Project Name": "FV TZ", "Capacity (MW)": 9, "Status": "operating",
         "Latitude": LAT - 0.012, "Longitude": LON, "Location accuracy": "exact", "GEM location ID": "S4", "GEM phase ID": "SP4",
         "Other IDs (unit/phase)": "WKSL: 1,TZ: 123,GVP: 4"},
    ]
    idro = [
        {"Country/Area 1": "Switzerland", "Country/Area 2": "Italy", "Project Name": "Diga J", "Capacity (MW)": 100,
         "Binational": "yes", "Country/Area 1 Capacity (MW)": 60, "Country/Area 2 Capacity (MW)": 40, "Status": "operating",
         "Latitude": LAT + 0.1, "Longitude": LON, "Location Accuracy": "exact", "GEM location ID": "H1", "GEM unit ID": "HU1"},
    ]
    geo = [{"Country/Area": "Italy", "Project Name": "Centrale K", "Unit Name": 1.0, "Unit Capacity (MW)": 20,
            "Technology": "flash", "Status": "operating", "Latitude": LAT - 0.15, "Longitude": LON,
            "Location Accuracy": "exact", "GEM location ID": "G1", "GEM unit ID": "GU1"}]
    _xlsx(d / "Global-Wind-Power-Tracker-February-2026.xlsx", {"Data": (COL_EOL, eol), "Below Threshold": (COL_EOL, [])},
          "Global Wind Power Tracker - February 2026")
    _xlsx(d / "Global-Solar-Power-Tracker-February-2026.xlsx", {"Utility-Scale (1 MW+)": (COL_EOL[:5] + COL_EOL[6:], sol)},
          "Global Solar Power Tracker - February 2026")
    _xlsx(d / "Global-Hydropower-Tracker-March-2026.xlsx", {"Data": (COL_IDRO, idro)}, "Global Hydropower Tracker - March 2026")
    _xlsx(d / "Geothermal-Power-Tracker-March-2026-Final.xlsx", {"Data": (COL_GEO, geo)},
          "Global Geothermal Power Tracker - March 2026")
    z = tmp_path / "gem-data.zip"
    with zipfile.ZipFile(z, "w") as f:
        for p in d.iterdir():
            f.write(p, p.name)
    return z


@pytest.fixture()
def dati(tmp_path, zip_gem):
    out = tmp_path / "dati"
    r = gem.costruisci_da(zip_gem, out)
    assert r["archivi"] == {gem.ID: 11, gem.ID_TZ: 1}
    return out


def terreno():
    return shapely.Point(LON, LAT).buffer(0.002)


def test_archivi_licenze_e_segnaposto(dati):
    i = leggi_info(dati / f"{gem.ID}.sqlite")
    assert i["licenza"] == "CC BY 4.0" and i["mostrabile"] == "true"
    assert "Global Wind Power Tracker, February 2026" in i["edizione"] and "Global Bioenergy" not in i["edizione"]
    assert leggi_info(dati / f"{gem.ID_TZ}.sqlite")["licenza"] == "CC BY-NC 4.0"
    con = sqlite3.connect(dati / f"{gem.ID}.sqlite")
    righe = {n: a for n, a in con.execute("SELECT nome, attributi FROM elementi")}
    con.close()
    assert '"segnaposto"' in righe["Parco C"] and '"segnaposto"' in righe["Parco D"]
    assert '"esatta"' in righe["Parco A – 1"]
    assert '"mw": 40.0' in righe["Diga J"]                     # quota italiana dell'impianto binazionale
    assert "Centrale K – 1" in righe                            # «Unit Name» 1.0 → 1
    assert not any("TZ" in n for n in righe) and not any("France" in a for a in righe.values())


def test_intorno_per_fascia(dati):
    g = gem.intorno(terreno(), {"dati": dati}, [1, 5, 10, 20])
    assert g["disponibile"] and g["licenza"] == "CC BY 4.0"
    f5, f10, f20 = g["fasce"][1], g["fasce"][2], g["fasce"][3]
    assert f5["eolico"]["esercizio"] == {"n": 1, "mw": 30.0}          # due fasi, un parco
    assert f5["eolico"]["in_progetto"]["n"] == 0 and f10["eolico"]["in_progetto"] == {"n": 1, "mw": 80.0}
    assert f5["fv_in_progetto"]["n"] == 1 and f5["fv_in_progetto"]["mw"] == 60.0   # sotto 20 MW e in esercizio esclusi
    assert f20["idro"]["esercizio"] == {"n": 1, "mw": 40.0} and f20["geo"]["esercizio"]["n"] == 1
    assert g["segnaposto_esclusi"] == 2
    nomi = [v["nome"] for v in g["vicini"]]
    assert nomi[0] == "Parco A" and g["vicini"][0]["fasi"] == 2 and g["vicini"][0]["mw"] == 30.0
    assert "Parco E" not in nomi and "FV I" not in nomi and "FV H" not in nomi
    assert "eolico: 1 parco in esercizio (30 MW), 1 in progetto (80 MW)" in gem.riassunto(g)


def test_valuta_e_mappa(dati):
    ctx = {"dati": dati, "fasce_km": [1, 3, 5, 10, 20]}
    e = gem.valuta(terreno(), ctx)[0]
    assert e["strato"] == gem.ID and e["esito"] == "vicino" and e["effetto"] == "informa" and ctx["_gem"]["disponibile"]
    m = gem.strato_mappa(terreno(), ctx, [10])
    nomi = {f["properties"]["nome"] for f in m["features"]}
    assert nomi == {"Parco A – 1", "Parco A – 2", "Parco B", "FV G"}
    assert m["licenza"] == "CC BY 4.0" and all(f["geometry"]["type"] == "Point" for f in m["features"])


def test_archivio_assente():
    g = gem.intorno(terreno(), {"dati": None}, [5])
    assert not g["disponibile"] and "non ancora" in g["nota"]
    assert gem.valuta(terreno(), {"dati": None})[0]["esito"] == "non_disponibile"


def test_concorrenza_con_gem(dati):
    from fv_vincoli.concorrenza import concorrenza
    c = concorrenza(terreno(), {"dati": dati}, [1, 5])
    assert c["disponibile"]
    f1, f5 = c["fasce"]
    assert f1["gem"]["n"] == 0 and f5["gem"]["mw"] == 60.0
    assert [s["stato"] for s in f5["gem"]["per_stato"]] == ["annunciato", "pre_costruzione", "costruzione"]
    assert f5["stima_mw"] == 60.0                      # senza confini dei comuni: solo GEM, per distanza
    assert any(a["id"] == "gem_impianti" and a["mostrabile"] for a in c["archivi"])


def test_stato():
    assert gem.stato("shelved - inferred 2 y") == "sospeso"
    assert gem.stato("cancelled - inferred 4 y") == "annullato"
    assert gem.stato("pre-construction") == "pre_costruzione"
    assert gem.stato("boh") == "sconosciuto"
