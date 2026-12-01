"""Prove nel browser della tappa 5 della pagina «Valutazione vincoli per fotovoltaico a terra» (01/12/2026), con ?prova=1
(nessun server): riquadro «Personalizza» (effetti per gruppo e strato, nel corpo e nel collegamento in forma compatta,
regola prudente), «In breve» con le tre domande, tabella delle scelte dell'analista, area utile in GeoJSON per scenario con
la spiegazione quando il pulsante è spento, confronto tra al più cinque analisi della sessione e appendice nel PDF."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fv_vincoli_browser import S, _apri, _riga, base, browser  # noqa: E402,F401 - fixture comuni


def _analizza(pg):
    pg.evaluate(f"{S}.st.esito = null")
    pg.click("#analizza")
    pg.wait_for_function(f"{S}.st.esito && !document.querySelector('#scarica-relazione').disabled", timeout=30000)


def test_personalizza_e_collegamento(browser, base):  # noqa: F811
    ctx, pg = _apri(browser, base)
    pg.click("#personalizza-box summary")
    righe = pg.locator("#personalizza .riga-effetto.gruppo")
    assert righe.count() == 4                                             # ambiente, paesaggio, beni culturali, rischi (non il suolo)
    assert "Uso del suolo" not in pg.inner_text("#personalizza")         # informativo: non si cambia
    assert "senza esclusione il giudizio è al più «critico»" in pg.text_content("#personalizza")
    _riga(pg, 0, "Rimini (RN)", "73", "140")
    _analizza(pg)
    t = pg.inner_text("#esiti")
    assert pg.locator(".in-breve .risposta").count() == 3 and "Scelte dell'analista" not in t
    utile0 = pg.evaluate(f"{S}.st.esito.aree.prudente.terra.utile_m2")
    # Natura 2000 «da verificare»: area utile più grande, giudizio «critico» con la nota, tabella delle scelte
    pg.locator("#personalizza .gruppo-effetto").first.locator("summary").click()       # strati dell'ambiente
    pg.select_option("select[data-effetto='prova_natura2000']", "segnala")
    assert pg.locator("#scarica-relazione").is_disabled()                # cambiare una scelta chiede di rifare l'analisi
    assert pg.evaluate(f"{S}.corpo().effetti_utente") == {"prova_natura2000": "segnala"}
    pg.select_option("select[data-effetto='paesaggio']", "esclude")
    assert "(2 scelte)" in pg.inner_text("#conta-personalizza")
    _analizza(pg)
    assert pg.evaluate(f"{S}.st.esito.aree.prudente.terra.utile_m2") > utile0
    t = pg.inner_text("#esiti")
    assert "Giudizio sintetico: critico" in t and "esclusione tolta per scelta dell'analista" in t
    assert pg.locator("[data-titolo=\"Scelte dell'analista\"] tbody tr").count() == 2
    assert "meno severa" in t and "Regola prudente" in t and "scelta dell'analista; lettura «prudente»: esclude" in t
    # collegamento in forma compatta e ripristino
    pg.wait_for_function("/eu=/.test(document.getElementById('collegamento-indirizzo').value)", timeout=10000)
    link = pg.input_value("#collegamento-indirizzo")
    assert "eu=prova_natura2000.s~paesaggio.e" in link.replace("%7E", "~")
    ctx.close()
    ctx, pg = _apri(browser, base, query="?" + link.split("?", 1)[1])
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    assert pg.evaluate(f"{S}.st.effetti") == {"prova_natura2000": "segnala", "paesaggio": "esclude"}
    assert pg.input_value("select[data-effetto='paesaggio']") == "esclude"
    assert "Giudizio sintetico: critico" in pg.inner_text("#esiti")
    pg.click("#personalizza-box summary")
    pg.click("#azzera-personalizza")
    assert pg.evaluate(f"{S}.st.effetti") == {} and pg.input_value("select[data-effetto='paesaggio']") == ""
    assert not pg.errori, pg.errori
    ctx.close()


def test_area_utile_e_confronto(browser, base):  # noqa: F811
    ctx, pg = _apri(browser, base)
    _riga(pg, 0, "Rimini (RN)", "73", "140")
    _analizza(pg)
    # lettura «prudente» (prova): area utile tagliata da strati chiusi → pulsante spento con la spiegazione
    assert pg.locator("#scarica-utile").is_disabled() and "licenza chiusa" in pg.inner_text("#motivo-utile")
    pg.select_option("#lettura", "norma")
    assert not pg.locator("#scarica-utile").is_disabled() and "FV a terra e agrivoltaico" in pg.inner_text("#motivo-utile")
    with pg.expect_download() as d:
        pg.click("#scarica-utile")
    gj = json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
    assert [f["properties"]["scenario"] for f in gj["features"]] == ["terra", "agrivoltaico"] and gj["licenza"] == "CC BY 4.0"
    p = gj["features"][0]["properties"]
    for k in ("particelle", "superficie_terreno_m2", "superficie_utile_m2", "lettura", "margine_m", "pezzo_min_m2", "fonti",
              "attribuzioni", "licenza", "tagliata_da"):
        assert k in p, k
    assert p["lettura"] == "norma" and "Rimini fg. 73 part. 140" in p["particelle"] and "Agenzia delle Entrate" in p["attribuzioni"]
    # confronto: tre analisi (la stessa due volte resta una), poi appendice nel corpo della relazione
    assert pg.locator("#confronto-tabella tbody tr").count() == 1 and pg.locator("#confronto-pdf").is_disabled()
    _riga(pg, 0, "Rimini (RN)", "73", "150")
    _analizza(pg)
    pg.fill("#potenza", "500")
    _analizza(pg)
    _analizza(pg)
    assert pg.locator("#confronto-tabella tbody tr").count() == 3
    assert pg.locator("#confronto-tabella tbody tr.questa").count() == 1
    assert "(questa analisi)" in pg.inner_text("#confronto-tabella tbody tr.questa")
    assert "Impianti entro 5 km" in pg.inner_text("#confronto-tabella")
    pg.select_option("#confronto-fascia", "10")
    assert "Impianti entro 10 km" in pg.inner_text("#confronto-tabella")
    pg.check("#confronto-pdf")
    with pg.expect_download():
        pg.click("#scarica-relazione")
    c = pg.evaluate(f"{S}.st.ultimaRelazione")
    assert len(c["confronto"]) == 2 and c["confronto_fascia_km"] == 10 and "lettura" not in c["confronto"][0]
    assert {x["particelle"][0]["particella"] for x in c["confronto"]} == {"140", "150"}
    # al più cinque analisi; × toglie una riga
    for n in ("151", "152", "153"):
        _riga(pg, 0, "Rimini (RN)", "73", n)
        _analizza(pg)
    assert pg.locator("#confronto-tabella tbody tr").count() == 5
    pg.locator("#confronto-tabella tbody tr").first.locator("button").click()
    assert pg.locator("#confronto-tabella tbody tr").count() == 4
    pg.click("#svuota-confronto")
    assert pg.locator("#confronto-box").is_hidden()
    assert not pg.errori, pg.errori
    ctx.close()
