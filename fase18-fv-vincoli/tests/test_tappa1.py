"""Prove della tappa 1 (01/12/2026): correzioni trovate provando i moduli sui dati veri della Murgia e di Rimini.
Solo campioni sintetici, nessuna rete."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from shapely.geometry import LineString, Polygon

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
CAMPIONI = QUI / "campioni"


def test_linee_at_per_tensione():
    from fv_vincoli import strati_infrastrutture as S
    c = S.classifica_tag
    assert c({"power": "line", "voltage": "132000", "operator": "Terna"}, "linea") == [("linee_elettriche_at", "linea_at")]
    assert c({"power": "line", "voltage": "380000"}, "linea") == [("linee_elettriche_at", "linea_aat")]
    assert c({"power": "line", "operator": "Terna"}, "linea") == [("linee_elettriche_at", "linea_at")]
    assert c({"power": "cable", "voltage": "150000"}, "linea") == [("linee_elettriche_at", "cavo_at")]
    # MT: strato a parte dal 04/12/2026 (confronto con le relazioni AUSL)
    assert c({"power": "line", "voltage": "15000"}, "linea") == [("linee_elettriche_mt", "linea_mt")]
    assert c({"power": "minor_line", "voltage": "20000"}, "linea") == [("linee_elettriche_mt", "linea_mt")]


def test_aree_di_servizio_solo_lungo_le_autostrade():
    """highway=services sulla SS 96 ad Altamura non è un sito autostradale (lett. e)."""
    from fv_vincoli import strati_infrastrutture as S
    a14 = LineString([(12.40, 44.06), (12.50, 44.07)])
    vicina = Polygon([(12.45, 44.0652), (12.4506, 44.0652), (12.4506, 44.0656), (12.45, 44.0656)])   # ~10 m
    lontana = Polygon([(16.55, 40.80), (16.551, 40.80), (16.551, 40.801), (16.55, 40.801)])
    el = [(a14, "A14", "autostrada", {}), (vicina, "", "area_autostradale", {}), (lontana, "", "area_autostradale", {})]
    tenuti = S.solo_aree_autostradali(el)
    assert [e[2] for e in tenuti] == ["autostrada", "area_autostradale"] and tenuti[1][0] is vicina
    # senza autostrade nel riquadro le aree di servizio cadono tutte
    assert S.solo_aree_autostradali([(lontana, "", "area_autostradale", {})]) == []


def test_piu_estratti_senza_doppioni(tmp_path):
    """Estratti regionali letti uno dopo l'altro: le vie a cavallo dei confini contano una volta."""
    pytest.importorskip("osmium")
    from fv_vincoli import strati_infrastrutture as S
    f = CAMPIONI / "infrastrutture_sintetico.osm"
    uno = S.costruisci(tmp_path / "uno", [f], tmp=tmp_path / "t1")
    due = S.costruisci(tmp_path / "due", [f, f], tmp=tmp_path / "t2")
    assert uno == due and uno["autostrade"] == 1 and uno["stazioni_elettriche"] == 1
    assert not list((tmp_path / "t2").glob("*.pbf"))                          # temporanei cancellati
    assert "errore" in S.costruisci(tmp_path / "tre", [f, tmp_path / "manca.osm.pbf"])


def test_pendenza_non_nasconde_la_superficie_utile():
    """La parte ripida (DTM CC BY) si toglie ma non rende «riservata» la geometria dell'area utile."""
    from shapely.geometry import box
    from fv_vincoli import registro
    from fv_vincoli.analisi import aree_utili
    per_id = {s["id"]: s for s in registro()}
    t = box(12.430, 44.000, 12.432, 44.0015)
    ripida = box(12.430, 44.000, 12.4305, 44.0015)
    e = {"strato": "pendenza_area_utile", "gruppo": "sole", "effetto": "esclude", "esito": "interferenza",
         "area_m2": 1000.0, "quota": 0.25, "_geom": ripida}
    aree, _ = aree_utili(t, [e], per_id, None, 5.0, 0.0)
    a = aree["norma"]["terra"]
    assert a["vincoli_m2"] > 0 and not a["geometria_riservata"] and a["geometria"] is not None
    # uno strato con licenza non dichiarata la nasconde ancora
    e2 = {**e, "strato": "paesaggio_136", "gruppo": "paesaggio"}
    assert aree_utili(t, [e2], per_id, None, 5.0, 0.0)[0]["norma"]["terra"]["geometria_riservata"]


def test_lettura_vettoriale_filtrata_completa(tmp_path, monkeypatch):
    """Con un filtro si leggono tutti gli elementi, una volta sola (prima, a pagine con skip_features, il FileGDB delle
    frane ridava sempre la prima pagina: copie degli stessi poligoni e gli altri persi)."""
    pytest.importorskip("pyogrio")
    import numpy as np
    from pyogrio.raw import write
    from fv_vincoli import scaricatori as S
    f = tmp_path / "frane.gpkg"
    geom = np.array([Polygon([(i, 0), (i + 0.5, 0), (i + 0.5, 0.5)]).wkb for i in range(25)], dtype=object)
    write(f, geom, [np.array([f"P{i % 2 + 3}" for i in range(25)], dtype=object), np.arange(25)], ["classe", "n"],
          driver="GPKG", geometry_type="Polygon", crs="EPSG:4326")
    monkeypatch.setattr(S, "BLOCCO", 4)
    letti = [a["n"] for _g, a in S.leggi_vettoriale(f, where="classe = 'P3'")]
    assert sorted(letti) == list(range(0, 25, 2))                   # 13 elementi, nessun doppione
    assert len(list(S.leggi_vettoriale(f))) == 25
    assert [a["n"] for _g, a in S.leggi_vettoriale(f, bbox=(0, 0, 2.2, 1))] == [0, 1, 2]


def _filegdb_frane(percorso, n: int):
    """FileGDB sintetico come la mosaicatura delle frane (EPSG:32632, campo per_fr_ita): pari «Elevata P3», dispari
    «Media P2», quadratini di 50 m su una griglia di 1.000 colonne."""
    import numpy as np
    import shapely
    from pyogrio.raw import write
    i = np.arange(n)
    x, y = 600_000 + (i % 1000) * 100.0, 4_900_000 + (i // 1000) * 100.0
    g = shapely.to_wkb(shapely.box(x, y, x + 50, y + 50))
    classe = np.where(i % 2 == 0, "Elevata P3", "Media P2").astype(object)
    write(percorso, g, [classe, i.astype(np.int32)], ["per_fr_ita", "n"], driver="OpenFileGDB",
          geometry_type="Polygon", crs="EPSG:32632", layer="frane")


def test_regressione_filegdb_filtrato_a_piu_blocchi(tmp_path):
    """Regressione del difetto delle frane (tappa 1, 01/12/2026): nel FileGDB (driver OpenFileGDB) `skip_features` con
    un `where` conta gli elementi **non** filtrati, quindi la lettura a pagine di 20.000 ridava elementi già letti e ne
    perdeva altri (P4 di tutta Italia: 8 copie degli stessi 20.000 poligoni). Qui 21.000 elementi filtrati su 42.000:
    più di un blocco anche con il BLOCCO vero; il codice di prima dava doppioni."""
    pytest.importorskip("pyogrio")
    pytest.importorskip("pyarrow")
    from fv_vincoli import scaricatori as S
    f = tmp_path / "frane.gdb"
    _filegdb_frane(f, 42_000)
    letti = [a["n"] for _g, a in S.leggi_vettoriale(f, where="per_fr_ita LIKE '%P3'")]
    assert len(letti) == len(set(letti)) == 21_000                  # nessun doppione, nessuno perso
    assert set(letti) == set(range(0, 42_000, 2))


def test_regressione_frane_pai_blocco_piccolo(tmp_path, monkeypatch):
    """Costruzione delle frane da un FileGDB con BLOCCO piccolo (molti blocchi per classe): ogni poligono finisce una
    volta sola nell'archivio della sua classe."""
    pytest.importorskip("pyogrio")
    import sqlite3
    from fv_vincoli import scaricatori as S
    from fv_vincoli import strati_rischi as R
    f = tmp_path / "frane.gdb"
    _filegdb_frane(f, 103)
    monkeypatch.setattr(S, "BLOCCO", 7)
    R.costruisci_frane_pai(f, tmp_path / "arch")
    for sid, attesi in (("frane_pai_p3", 52), ("frane_pai_p2", 51)):
        db = sqlite3.connect(tmp_path / "arch" / f"{sid}.sqlite")
        n, distinti = db.execute("SELECT count(*), count(DISTINCT wkb) FROM elementi").fetchone()
        assert n == distinti == attesi, sid
    assert sqlite3.connect(tmp_path / "arch" / "frane_pai_p4.sqlite").execute(
        "SELECT count(*) FROM elementi").fetchone()[0] == 0


def test_riga_di_comando_analizza_con_cabine_e_tabella(tmp_path, monkeypatch):
    """`analizza` dalla riga di comando: cabina primaria dall'archivio OSM, tabella per particella, risposta come la
    rotta (gruppi, avvertenza), JSON su file. Senza rete: moduli degli altri agenti spenti, niente server."""
    import json
    from shapely.geometry import Point, box, mapping
    from fv_vincoli import __main__ as CLI
    from fv_vincoli import analisi as FA
    from fv_vincoli.archivio import scrivi_archivio
    monkeypatch.setattr(FA, "modulo", lambda n: None)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", lambda n: None)
    monkeypatch.setattr(CLI, "comune_del_punto", lambda lon, lat: {"istat": "099014", "nome": "Rimini", "regione": "Emilia-Romagna"})
    monkeypatch.setattr(CLI, "area_gse_nel_punto", lambda lon, lat, timeout=20.0: "AC000PROVA")
    dati = tmp_path / "dati"
    scrivi_archivio(dati / "stazioni_elettriche.sqlite", {"id": "stazioni_elettriche"},
                    [(Point(12.48, 44.08), "CP finta", "cabina_primaria", {}), (Point(12.40, 44.0), "lontana", "cabina_primaria", {}),
                     (Point(12.476, 44.078), "trazione", "altro", {})])
    t = box(12.474, 44.078, 12.477, 44.0805)
    f = tmp_path / "t.geojson"
    f.write_text(json.dumps({"type": "Feature", "properties": {"riferimento": "H294_004200.701",
                 "parti": {"belfiore": "H294", "foglio": "42", "particella": "701"}}, "geometry": mapping(t)}))
    out = tmp_path / "esito.json"
    assert CLI.main(["analizza", "--geojson", str(f), "--potenza", "800", "--cer", "--senza-server", "--dati", str(dati),
                     "--uscita", str(out)]) == 0
    d = json.loads(out.read_text())
    assert d["comune"]["istat"] == "099014" and d["regione"] == "Emilia-Romagna"
    assert d["cumulo"]["cabina_primaria"]["nome"] == "CP finta" and d["cumulo"]["cabina_primaria"]["distanza_m"] > 0
    assert d["particelle_tabella"][0]["riferimento"] == "H294_004200.701" and d["particelle"][0]["foglio"] == "42"
    assert d["gruppi"] and d["avvertenza"] and d["riga_di_comando"]["moduli_server"] is False
    assert not any(str(k).startswith("_") for k in d)
