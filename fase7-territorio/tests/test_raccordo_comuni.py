"""Raccordo dei codici dei comuni (territorio/raccordo_comuni.py, 07/12/2026) con un campione VERO dell'archivio
temporal/ di geojson-italy al commit bloccato (tests/dati/geojson_italy_campione.json: feature intere con le proprietà
come pubblicate, senza geometrie) e con la tabella vera nel repository (territorio/cambi_codice_comuni.json).
Nessuna chiamata di rete. Fonte: ISTAT via geojson-italy, CC BY 4.0."""
import json
from pathlib import Path

import pytest

from territorio import raccordo_comuni as R

CAMPIONE = Path(__file__).parent / "dati" / "geojson_italy_campione.json"


@pytest.fixture()
def base(tmp_path):
    """Ricompone i file regionali del campione come nell'archivio: temporal/comuni/reg=NN.geojson su una riga."""
    d = json.loads(CAMPIONE.read_text(encoding="utf-8"))
    cart = tmp_path / "temporal" / "comuni"
    cart.mkdir(parents=True)
    for nome, feature in d["file"].items():
        (cart / nome).write_text(json.dumps({"type": "FeatureCollection", "features": feature}, ensure_ascii=False,
                                            separators=(",", ":")), encoding="utf-8")
    return tmp_path


def test_blocco():
    b = R.blocco()
    assert b["repository"] == "guglielmo/geojson-italy" and len(b["commit"]) == 40
    assert b["attribuzione"] == "ISTAT via geojson-italy, CC BY 4.0"
    assert set(b["file"]) == set(R.FILE_ARCHIVIO) and "temporal/INDEX.csv" in b["file"]
    assert all(len(h) == 64 for h in b["file"].values())
    assert R.url("temporal/INDEX.csv").startswith(f"https://raw.githubusercontent.com/guglielmo/geojson-italy/{b['commit']}/")


def test_proprieta_senza_geometrie_e_controllo_formato():
    testo = ('{"type":"FeatureCollection","features":[{"type":"Feature","properties":{"terr_key":"A069","name":"Aggius"},'
             '"geometry":{"type":"Polygon","coordinates":[[[9,40],[9.1,40],[9,40.1],[9,40]]]}}]}')
    assert R.proprieta(testo) == [{"terr_key": "A069", "name": "Aggius"}]
    with pytest.raises(ValueError):          # proprietà annidate: il formato è cambiato, meglio fermarsi
        R.proprieta('{"features":[{"type":"Feature","properties":{"a":{"b":1}},"geometry":null}]}')


def test_versioni_e_intervalli(base):
    v = R.leggi_versioni(base)
    assert len({x["terr_key"] for x in v}) == 8 and set(v[0]) == set(R.CAMPI)
    # Montecopiolo è in due file (Marche fino al 16/06/2021, poi Emilia-Romagna): versioni non ripetute
    mc = [x for x in v if x["terr_key"] == "F478"]
    assert len(mc) == 11 and mc[6]["valid_to"] == mc[7]["valid_from"] == "2021-06-17"
    it = R.intervalli(v)
    agg = [x for x in it if x["terr_key"] == "A069"]
    assert [(x["istat"], x["dal"], x["al"], x["motivo"]) for x in agg] == [
        ("090001", "2001-10-21", "2006-01-01", "initial"),
        ("104001", "2006-01-01", "2016-04-28", "admin_riassegnazione"),
        ("090001", "2016-04-28", "2026-01-01", "admin_riassegnazione"),
        ("113001", "2026-01-01", None, "admin_riassegnazione")]
    # Lonato: stesso codice ISTAT, cambia nome e codice catastale (E667 → M312); terr_key resta E667
    lo = [x for x in it if x["terr_key"] == "E667"]
    assert [(x["belfiore"], x["nome"], x["dal"], x["al"]) for x in lo] == [
        ("E667", "Lonato", "2001-10-21", "2007-11-02"), ("M312", "Lonato del Garda", "2007-11-02", None)]
    # Baranzate: il buco 2003–2004 resta un buco
    ba = [x for x in it if x["terr_key"] == "A618"]
    assert [(x["dal"], x["al"]) for x in ba] == [("2001-12-12", "2003-03-06"), ("2004-06-08", None)]
    # fusione: Lu + Cuccaro Monferrato → Lu e Cuccaro Monferrato (01/02/2019), geometria «union of predecessors»
    fu = [x for x in it if x["terr_key"] == "M420"][0]
    assert fu["motivo"] == "admin_fusione" and fu["dal"] == "2019-02-01" and "union of predecessors" in fu["edizione"]
    assert [x["al"] for x in it if x["terr_key"] in ("E712", "D194")] == ["2019-02-01", "2019-02-01"]


def test_cambi_codice(base):
    cc = R.cambi_codice(R.leggi_versioni(base))
    assert {c["terr_key"] for c in cc} == {"A069", "A192", "F478"}          # Lonato e Baranzate non cambiano codice
    mc = [c for c in cc if c["terr_key"] == "F478"]
    assert mc == [{"terr_key": "F478", "belfiore": "F478", "nome": "Montecopiolo", "vecchio": "041033", "nuovo": "099030",
                   "prov_vecchia": "041", "prov_nuova": "099", "vecchio_dal": "2001-10-21", "dal": "2021-06-17",
                   "nuovo_al": None, "motivo": "admin_riassegnazione"}]
    ag = [(c["vecchio"], c["nuovo"], c["dal"]) for c in cc if c["terr_key"] == "A069"]
    assert ag == [("090001", "104001", "2006-01-01"), ("104001", "090001", "2016-04-28"),
                  ("090001", "113001", "2026-01-01")]


def test_costruisci_e_raccordo(base, tmp_path):
    n = R.costruisci(base, tmp_path / "uscita")
    assert n == {"versioni": 74, "comuni": 8, "intervalli": 15, "cambi": 5, "correnti": 6}
    doc = json.loads((tmp_path / "uscita" / "cambi_codice_comuni.json").read_text(encoding="utf-8"))
    assert doc["fonte"] == "ISTAT via geojson-italy, CC BY 4.0" and len(doc["righe"]) == 5
    assert (tmp_path / "uscita" / "comuni_intervalli.csv").read_text(encoding="utf-8").startswith("terr_key;belfiore;istat")
    r = R.Raccordo(documento=doc)
    assert r.chiave("113001") == "A069" and r.codici("A069") == ["090001", "104001", "113001"]
    assert r.codice_al("113001", "2010-05-01") == "104001" and r.codice_al("090001", "2026-03-01") == "113001"
    assert r.codice_al("037006", "2026-01-01") is None                     # Bologna non ha mai cambiato codice


def test_tabella_nel_repository():
    """La tabella vera: 377 comuni sardi riclassificati il 01/01/2026 (province 112–119), nessun codice ISTAT
    usato da due comuni, attribuzione e commit uguali al blocco."""
    r = R.Raccordo()
    doc = json.loads(R.CAMBI.read_text(encoding="utf-8"))
    assert doc["fonte"] == R.ATTRIBUZIONE and doc["commit"] == R.blocco()["commit"]
    sardi = [c for c in r.righe if c["dal"] == "2026-01-01"]
    assert len(sardi) == 377 and {c["prov_nuova"] for c in sardi} == {f"{p}" for p in range(112, 120)}
    assert len({c["terr_key"] for c in sardi}) == 377
    assert all(r.chiave(c) for c in r.periodi)
    assert r.codice_al("090003", "2026-01-01") == r.codice_al("090003", "2030-01-01")   # Alghero
    assert r.chiave(r.codice_al("090003", "2026-01-01")) == "A192"
