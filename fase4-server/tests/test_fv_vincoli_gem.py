"""Altri impianti da fonti rinnovabili di Global Energy Monitor nella «Valutazione vincoli per fotovoltaico a terra»
(06/12/2026): rotta POST /api/fv-vincoli/impianti-gem, numeri nella risposta dell'analisi, colonna GEM della concorrenza e
pagine della relazione PDF. Stessi dati sintetici e stesso WFS finto di test_fv_vincoli.py (nessuna rete)."""
from __future__ import annotations

import sys
from pathlib import Path

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fv_vincoli import CORPO, FR, _testo_pdf, ambiente  # noqa: E402,F401 - fixture e corpo comuni

TERRENO = {"type": "Polygon", "coordinates": [[[12.50, 44.02], [12.506, 44.02], [12.506, 44.024], [12.50, 44.024], [12.50, 44.02]]]}


def _gem(dati: Path):
    """Archivio gem_impianti sintetico vicino ai terreni di prova di Rimini."""
    el = [
        (shapely.Point(12.53, 44.03), "Parco eolico X", "eolico",
         {"fonte": "eolico", "progetto": "Parco eolico X", "mw": 24.0, "stato": "esercizio", "precisione": "esatta",
          "gem_luogo": "L1"}),
        (shapely.Point(12.56, 44.05), "Parco eolico Y", "eolico",
         {"fonte": "eolico", "progetto": "Parco eolico Y", "mw": 60.0, "stato": "annunciato", "precisione": "approssimata",
          "gem_luogo": "L2", "offshore": True}),
        (shapely.Point(12.51, 44.03), "FV Z", "fv",
         {"fonte": "fv", "progetto": "FV Z", "mw": 45.0, "stato": "pre_costruzione", "precisione": "esatta", "gem_luogo": "S1",
          "istat": "099014"}),
        (shapely.Point(12.515, 44.025), "FV esistente", "fv",
         {"fonte": "fv", "progetto": "FV esistente", "mw": 5.0, "stato": "esercizio", "precisione": "esatta", "gem_luogo": "S2"}),
        (shapely.Point(12.52, 44.04), "Centrale idro W", "idro",
         {"fonte": "idro", "progetto": "Centrale idro W", "mw": 12.0, "stato": "esercizio", "precisione": "esatta",
          "gem_luogo": "H1"}),
        (shapely.Point(12.54, 44.03), "Segnaposto", "eolico",
         {"fonte": "eolico", "progetto": "Segnaposto", "mw": 99.0, "stato": "esercizio", "precisione": "segnaposto",
          "gem_luogo": "L9"}),
    ]
    FR.scrivi_archivio(dati / "fv_vincoli" / "gem_impianti.sqlite",
                       {"id": "gem_impianti", "licenza": "CC BY 4.0", "mostrabile": "true",
                        "attribuzione": "Global Energy Monitor, Global Wind Power Tracker, February 2026 (CC BY 4.0)",
                        "edizione": "Global Wind Power Tracker, February 2026"}, el)


def test_rotta_impianti_gem(ambiente):  # noqa: F811
    c, _, dati = ambiente
    j = c.post("/api/fv-vincoli/impianti-gem", json={"terreno": TERRENO, "fasce_km": [5]}).json()
    assert j["features"] == [] and j["disponibile"] is False                # archivio non ancora sul server
    _gem(dati)
    r = c.post("/api/fv-vincoli/impianti-gem", json={"terreno": TERRENO, "fasce_km": [1, 10]})
    assert r.status_code == 200, r.text
    j = r.json()
    nomi = {f["properties"]["nome"] for f in j["features"]}
    assert nomi == {"Parco eolico X", "Parco eolico Y", "FV Z", "Centrale idro W"}      # niente FV in esercizio né segnaposto
    assert j["licenza"] == "CC BY 4.0" and "Global Energy Monitor" in j["attribuzione"]
    assert c.post("/api/fv-vincoli/impianti-gem", json={"terreno": TERRENO, "fonte": "osm"}).status_code == 422


def test_analisi_e_relazione_con_gem(ambiente):  # noqa: F811
    c, _, dati = ambiente
    _gem(dati)
    d = c.post("/api/fv-vincoli/analisi", json=CORPO).json()
    g = d["impianti_fer"]
    assert g["disponibile"] and g["segnaposto_esclusi"] == 1
    f10 = g["fasce"][-1]
    assert f10["eolico"]["esercizio"] == {"n": 1, "mw": 24.0} and f10["eolico"]["in_progetto_mare"]["mw"] == 60.0
    assert f10["idro"]["esercizio"]["n"] == 1 and f10["fv_in_progetto"]["mw"] == 45.0
    # concorrenza: l'archivio GEM basta per avere i numeri (senza Econnextion né VIA)
    co = d["concorrenza"]
    assert co["disponibile"] and co["fasce"][-1]["gem"]["mw"] == 45.0
    assert any("Global Energy Monitor" in p for p in d["risposte"]["norma"][-1]["punti"])
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO)
    assert r.status_code == 200, r.text
    t = " ".join(_testo_pdf(r.content).split())
    for x in ("Altri impianti da fonti rinnovabili", "Global Energy Monitor", "Eolico in esercizio", "Parco eolico X",
              "GEM: progetti da 20 MW in su", "segnaposto"):
        assert x in t, x
