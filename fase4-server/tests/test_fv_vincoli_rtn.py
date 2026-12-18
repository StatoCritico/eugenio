"""Linea AT/AAT e stazione RTN più vicine (18/12/2026, decisione di Paolo, opzione B): risposta dell'analisi, relazione PDF
(sezione 3 e appendice «Confronto»), cabine primarie (colonne del raccordo o calcolo al volo) e terreni della CER. Archivi
sintetici nel formato della fase 18 (nessuna rete)."""
from __future__ import annotations

import sys
from pathlib import Path

from shapely.geometry import LineString, box

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fv_vincoli import CORPO, _testo_pdf, ambiente  # noqa: E402,F401 - fixture e corpo comuni
from test_rete import RACCORDO, api, db_vuoto, saturato  # noqa: E402,F401

from fv_vincoli import archivio as FR  # noqa: E402
from servizio import config as C, rete as R  # noqa: E402

NOTA = "Distanza in linea d'aria; posizioni da OpenStreetMap (ODbL), indicative"
CAPACITA = "Capacità di connessione: non ancora pubblicata da Terna"


def archivi_rete(cartella: Path) -> None:
    FR.scrivi_archivio(cartella / "linee_elettriche_at.sqlite", {"id": "linee_elettriche_at"}, [
        (LineString([(12.60, 43.95), (12.60, 44.15)]), "Linea 132 kV Prova", "linea_at",
         {"osm": "way/7", "voltage": "132000", "operator": "Terna"})])
    FR.scrivi_archivio(cartella / "stazioni_elettriche.sqlite", {"id": "stazioni_elettriche"}, [
        (box(12.70, 44.10, 12.702, 44.102), "SE Prova", "stazione_rtn", {"osm": "way/8", "voltage": "380000;132000",
                                                                         "operator": "Terna"}),
        (box(12.53, 44.04, 12.531, 44.041), "CP non RTN", "cabina_primaria", {"voltage": "132000"})])


def test_analisi_relazione_e_confronto(ambiente):  # noqa: F811
    c, _, dati = ambiente
    archivi_rete(dati / "fv_vincoli")
    d = c.post("/api/fv-vincoli/analisi", json=CORPO).json()
    r = d["rete_rtn"]
    assert r["disponibile"] and r["nota_distanza"] == NOTA and r["nota_capacita"] == CAPACITA
    assert r["linea"]["nome"] == "Linea 132 kV Prova" and r["linea"]["tensione"] == "132 kV" and r["linea"]["distanza_m"] > 2000
    assert r["stazione"]["nome"] == "SE Prova" and r["stazione"]["gestore"] == "Terna" and r["stazione"]["distanza_m"] > 10_000
    assert any("OpenStreetMap" in f["testo"] and "Linee AT" in f["testo"] for f in d["fonti"])
    assert "cavidotto" not in str(r).lower()
    t = " ".join(_testo_pdf(c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO).content).split())
    for x in ("Rete di trasmissione nazionale (RTN)", "Linea AT/AAT più vicina", "Stazione RTN più vicina", "SE Prova",
              NOTA, CAPACITA, "© contributori OpenStreetMap (ODbL 1.0)"):
        assert x in t, x
    altra = {**CORPO, "particelle": [{"comune": "Rimini", "foglio": "73", "particella": "141"}], "potenza_kwp": 400}
    t = " ".join(_testo_pdf(c.post("/api/fv-vincoli/relazione?formato=pdf", json={**CORPO, "confronto": [altra]}).content).split())
    assert "Linea AT/AAT km" in t and "Stazione RTN km" in t


def test_analisi_senza_archivi_della_rete(ambiente):  # noqa: F811
    c, _, _ = ambiente
    d = c.post("/api/fv-vincoli/analisi", json=CORPO).json()
    assert d["rete_rtn"]["disponibile"] is False and "non ancora preparato" in d["rete_rtn"]["nota"]
    t = " ".join(_testo_pdf(c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO).content).split())
    assert "Linea AT/AAT e stazione RTN più vicine: linee AT e stazioni RTN: archivio non ancora preparato" in t


def test_cabine_al_volo_e_dal_raccordo(api, monkeypatch):  # noqa: F811
    cartella = C.DATI / "fv_vincoli"
    cartella.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(C, "CARTELLA_FV_VINCOLI", cartella, raising=False)
    # senza archivio: nessun campo, nessun errore
    p = {x["properties"]["cod_ac"]: x["properties"] for x in api.get("/api/rete/cabine").json()["features"]}
    assert p["AC001E00001"]["rtn_distanza_m"] is None
    archivi_rete(cartella)
    R._rtn_file.cache_clear()
    g = api.get("/api/rete/cabine").json()
    assert g["rtn"]["nota_distanza"] == NOTA and g["rtn"]["nota_capacita"] == CAPACITA and "ODbL" in g["rtn"]["attribuzione"]
    p = {x["properties"]["cod_ac"]: x["properties"] for x in g["features"]}
    rim = p["AC001E00001"]                               # Rimini Nord (12.56, 44.07): SE Prova a ~12 km
    assert rim["rtn_nome"] == "SE Prova" and rim["rtn_gestore"] == "Terna" and rim["rtn_tensione"] == "380/132 kV"
    assert 10_000 < rim["rtn_distanza_m"] < 14_000
    assert p["AC002A00001"]["rtn_nome"] == "SE Prova"     # anche le aree di altri gestori, a qualunque distanza
    com = api.get("/api/rete/cabine/comune/099014").json()
    assert com["cabine"][0]["rtn_nome"] == "SE Prova" and com["rtn"]["nota_capacita"] == CAPACITA
    # colonne del raccordo della fase 7: valgono loro, niente calcolo al volo
    righe = RACCORDO.strip().splitlines()
    testa = righe[0] + ",nota,rtn_nome,rtn_tensione,rtn_gestore,rtn_osm_id,rtn_lat,rtn_lon,rtn_distanza_m"
    righe = [testa, righe[1] + ",,SE Dal Raccordo,220 kV,Terna,way/9,44.1,12.6,4321"] + [x + ",,,,,,,," for x in righe[2:]]
    C.RETE_RACCORDO.write_text("\n".join(righe) + "\n", encoding="utf-8")
    R._rtn_file.cache_clear()
    p = {x["properties"]["cod_ac"]: x["properties"] for x in api.get("/api/rete/cabine").json()["features"]}
    assert p["AC001E00001"]["rtn_nome"] == "SE Dal Raccordo" and p["AC001E00001"]["rtn_distanza_m"] == 4321
    assert p["AC001E00002"]["rtn_nome"] == "SE Prova"     # riga senza colonne compilate: al volo
