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
    # D17: il parco esclude per decisione (V5), per legge «condiziona» (nulla osta): «segnala» vale solo fino a «condiziona»
    assert r[0]["applicato"] == {"norma": "condiziona", "prudente": "condiziona"} and r[0]["bloccata"]["norma"]
    assert "fino all'effetto di legge" in r[0]["avviso"] and d["avvisi_scelte"] == [r[0]["avviso"]]
    assert "vieta" not in r[0] and "tetto" not in r[0] and not any("critico" in m for m in d["motivi"][:1])
    assert d["effetti_utente"] == {"prova_parco": "segnala"} and d["parametri"]["effetti_utente"] == {"prova_parco": "segnala"}
    e = {x["strato"]: x for x in d["esiti"]}["prova_parco"]
    assert e["effetto_utente"] == "segnala" and e["effetti_originali"]["norma"] == "esclude" and e["effetto"] == "condiziona"
    assert e["origine_effetto"] == "decisione" and e["effetto_legge"] == "condiziona"
    # DE (Paolo, 02/12/2026): nota del registro quando l'analista abbassa il parco, nella riga, nell'esito e nell'elenco
    assert "zona A" in r[0]["nota_scelta"] and d["note_scelte"] == [r[0]["nota_scelta"]] and "zona A" in e["nota"]
    assert base["scelte_analista"] == [] and base["note_scelte"] == []
    # effetto di legge (fascia del fiume «condiziona»): «segnala» toglie solo l'esclusione prudente, con l'avviso
    f = c.post("/api/fv-vincoli/analisi", json={**CORPO, "effetti_utente": {"prova_fiumi": "segnala"}}).json()
    r = f["scelte_analista"][0]
    assert r["applicato"] == {"norma": "condiziona", "prudente": "condiziona"} and "fino all'effetto di legge" in r["avviso"]
    # D13: fascia delle strade senza classifica nel corpo e nei parametri
    q = c.post("/api/fv-vincoli/analisi", json={**CORPO, "fascia_strade_senza_classifica_m": 35}).json()
    assert q["parametri"]["fascia_strade_senza_classifica_m"] == 35
    assert c.post("/api/fv-vincoli/analisi", json={**CORPO, "fascia_strade_senza_classifica_m": 500}).status_code == 422
    assert {g["gruppo"]: g["semaforo"] for g in d["gruppi"]}["ambiente"] == "giallo"
    # vecchio id degli UCP del PPTR (collegamenti salvati): alias accettato, non 422
    assert FA.ALIAS_STRATI["pug_pptr_ucp"][0] == "pug_pptr_ucp_esclude"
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
    assert "vieta" not in s["prova_parco"] and "nota_tetto" not in i
    assert s["prova_parco"]["origine_effetto"] == "decisione" and s["prova_parco"]["effetto_legge"] == "condiziona"
    assert s["prova_parco"]["norma_legge"] == "L. 394/1991 art. 13" and not s["prova_parco"]["bloccato"]
    assert s["prova_frane"]["origine_effetto"] == "legge" and s["prova_frane"]["bloccato"]
    assert i["fascia_strade_senza_classifica_m"] == 20 and i["alias_strati"]["pug_pptr_ucp"]
    assert i["alias_strati"]["er_ps267"] == ["er_ps267_z1", "er_ps267_z2"]          # DB: PS267 per zona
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
    for x in ("Indice", "In breve: le tre domande", "Risposta", "Scelte dell'analista", "Effetti di legge",
              "fino all'effetto di legge", "Minimo di legge", "L. 394/1991 art. 13", "meno severa",
              "Effetti abbassati dall'analista", "zona A (riserva integrale)",
              "per scelta dell'analista; norma: esclude",
              "Area utile in GeoJSON", "Appendice – Confronto", "Confronto tra i terreni", "400 kWp",
              "analisi non riuscita", "entro 3 km", "Cabina primaria"):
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
