"""Prove della tappa 5 della «Valutazione vincoli per fotovoltaico a terra» (01/12/2026): effetti scelti dall'analista nelle
rotte e nella relazione, area utile scaricabile, confronto tra analisi (appendice del PDF), indice e riassunto delle tre
domande. Stessi dati sintetici e stesso WFS finto di test_fv_vincoli.py (nessuna rete)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fv_vincoli import CORPO, _testo_pdf, ambiente  # noqa: E402,F401 - fixture e corpo comuni

from fv_vincoli import analisi as FA  # noqa: E402


def test_analisi_con_scelte_dell_analista(ambiente):  # noqa: F811
    c, _, _ = ambiente
    base = c.post("/api/fv-vincoli/analisi", json=CORPO).json()
    d = c.post("/api/fv-vincoli/analisi", json={**CORPO, "effetti_utente": {"prova_parco": "segnala"}}).json()
    assert d["aree"]["norma"]["terra"]["utile_m2"] > base["aree"]["norma"]["terra"]["utile_m2"]
    r = d["scelte_analista"]
    assert len(r) == 1 and r[0]["strato"] == "prova_parco" and r[0]["differenza_lettura"] == "meno severa"
    # il parco esclude nella lettura «norma»: togliergli l'esclusione porta il giudizio al più a «critico»
    assert r[0]["vieta"] and r[0]["tetto"]["norma"] and d["giudizio"] == "critico" and "critico" in d["motivi"][0]
    assert d["effetti_utente"] == {"prova_parco": "segnala"} and d["parametri"]["effetti_utente"] == {"prova_parco": "segnala"}
    e = {x["strato"]: x for x in d["esiti"]}["prova_parco"]
    assert e["effetto_utente"] == "segnala" and e["effetti_originali"]["norma"] == "esclude"
    assert {g["gruppo"]: g["semaforo"] for g in d["gruppi"]}["ambiente"] == "giallo"
    # gruppo intero e forma compatta non ammessa nel corpo (solo nel collegamento della pagina)
    g = c.post("/api/fv-vincoli/analisi", json={**CORPO, "effetti_utente": {"paesaggio": "esclude"}}).json()
    assert g["aree"]["norma"]["terra"]["utile_m2"] < base["aree"]["norma"]["terra"]["utile_m2"]
    assert g["scelte_analista"][0]["scelta_da"] == "gruppo"
    for sbagliato in ({"boh": "esclude"}, {"prova_parco": "vieta"}, {"Prova Parco": "esclude"}):
        q = c.post("/api/fv-vincoli/analisi", json={**CORPO, "effetti_utente": sbagliato})
        assert q.status_code == 422, sbagliato
    assert "sconosciuto" in c.post("/api/fv-vincoli/analisi", json={**CORPO, "effetti_utente": {"boh": "esclude"}}).json()["detail"]
    # proprietà del GeoJSON e risposte brevi con le particelle trovate dal server
    pr = d["proprieta_area_utile"]
    assert pr["particelle"] == ["Rimini fg. 0073 part. 140", "Rimini fg. 0073 part. 141"] or "part. 140" in pr["particelle"][0]
    assert "prova_parco=segnala" in pr["effetti_utente"] and all("_" != k[0] for k in pr)
    gj = FA.area_utile_geojson(base, "norma")
    assert [f["properties"]["scenario"] for f in gj["features"]] == ["terra", "agrivoltaico"]
    assert gj["features"][0]["properties"]["particelle"].startswith("Rimini")
    assert FA.area_utile_geojson(base, "prudente")["features"] == []          # la taglia la fascia del fiume (licenza chiusa)
    assert "licenza chiusa" in base["aree"]["prudente"]["terra"]["motivo_non_scaricabile"]
    assert [x["id"] for x in d["risposte"]["norma"]] == ["si_puo_fare", "vincoli", "intorno"]
    assert "CP PROVA NORD" in " ".join(d["risposte"]["norma"][2]["punti"])


def test_info_per_personalizza(ambiente):  # noqa: F811
    c, _, _ = ambiente
    i = c.get("/api/fv-vincoli/info").json()
    s = {x["id"]: x for x in i["strati"]}
    assert s["prova_fiumi"]["effetto_prudente"] == "esclude" and s["prova_fiumi"]["personalizzabile"]
    assert s["prova_parco"]["vieta"] and not s["prova_fiumi"]["vieta"]
    assert i["effetti_utente"] == ["esclude", "condiziona", "segnala"] and i["confronto_max"] == 5
    assert i["licenza_area_utile"] == "CC BY 4.0"


def test_relazione_indice_riassunto_scelte_e_confronto(ambiente):  # noqa: F811
    c, _, _ = ambiente
    altra = {**CORPO, "particelle": [{"comune": "Rimini", "foglio": "73", "particella": "141"}], "potenza_kwp": 400}
    rotta = {**CORPO, "particelle": [{"comune": "Atlantide", "foglio": "1", "particella": "1"}]}
    corpo = {**CORPO, "effetti_utente": {"prova_parco": "segnala"}, "confronto": [altra, rotta], "confronto_fascia_km": 3}
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=corpo)
    assert r.status_code == 200, r.text
    from pypdf import PdfReader
    pdf = PdfReader(io.BytesIO(r.content))
    t = " ".join(_testo_pdf(r.content).split())
    for x in ("Indice", "In breve: le tre domande", "Risposta", "Scelte dell'analista", "Regola prudente",
              "esclusione tolta per scelta dell'analista", "meno severa", "per scelta dell'analista; norma: esclude",
              "Area utile in GeoJSON", "Appendice – Confronto", "Confronto tra i terreni", "400 kWp",
              "analisi non riuscita", "entro 3 km", "Cabina primaria", "CRITICO"):
        assert x in t, x
    titoli = [o.title for o in pdf.outline]
    assert titoli[:4] == ["Terreno e risultato", "In breve: le tre domande", "Scelte dell'analista", "1. Si può fare?"]
    assert "Appendice – Confronto" in titoli
    pagine = {o.title: pdf.get_destination_page_number(o) for o in pdf.outline}
    assert pagine["Terreno e risultato"] == 0 and pagine["In breve: le tre domande"] >= 2       # dopo copertina e indice
    assert pagine["1. Si può fare?"] > pagine["In breve: le tre domande"]
    indice = next(" ".join(p.extract_text().split()) for p in pdf.pages if "Indice" in p.extract_text())
    assert f"In breve: le tre domande {pagine['In breve: le tre domande'] + 1}" in indice
    # senza confronto né scelte: niente appendice, niente sezione delle scelte, ma indice e riassunto sì
    t = " ".join(_testo_pdf(c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO).content).split())
    assert "Appendice – Confronto" not in t and "Regola prudente" not in t and "In breve: le tre domande" in t
    assert "nessuna: effetti della lettura scelta" in t
    # più di quattro analisi in più: 422
    assert c.post("/api/fv-vincoli/relazione?formato=pdf", json={**CORPO, "confronto": [altra] * 5}).status_code == 422
