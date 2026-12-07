"""Prove nel browser della tappa 5 della pagina «Valutazione vincoli per fotovoltaico a terra» (01/12/2026), con ?prova=1
(nessun server): riquadro «Personalizza» (effetti per gruppo e strato, nel corpo e nel collegamento in forma compatta,
effetti di legge non modificabili, D17), «In breve» con le tre domande, tabella delle scelte dell'analista, area utile in GeoJSON per scenario con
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
    # D17: lucchetto con la norma, opzioni sotto il minimo di legge spente, strati di legge che escludono bloccati
    assert "per legge condiziona (D.P.R. 357/1997 art. 5" in pg.text_content("#personalizza")
    assert pg.locator("#personalizza .lucchetto-legge").count() >= 3 and "al più «critico»" not in pg.text_content("#personalizza")
    assert pg.is_disabled("select[data-effetto='prova_chiuso']")
    assert pg.evaluate("[...document.querySelector(\"select[data-effetto='prova_natura2000']\").options].filter(o => o.disabled).map(o => o.value)") == ["segnala"]
    _riga(pg, 0, "Rimini (RN)", "73", "140")
    _analizza(pg)
    t = pg.inner_text("#esiti")
    assert pg.locator(".in-breve .risposta").count() == 3 and "Scelte dell'analista" not in t
    utile0 = pg.evaluate(f"{S}.st.esito.aree.prudente.terra.utile_m2")
    # Natura 2000 «condiziona» (sotto non si scende): area utile più grande, niente regola «al più critico», tabella
    pg.locator("#personalizza .gruppo-effetto").first.locator("summary").click()       # strati dell'ambiente
    pg.select_option("select[data-effetto='prova_natura2000']", "condiziona")
    assert pg.locator("#scarica-relazione").is_disabled()                # cambiare una scelta chiede di rifare l'analisi
    assert pg.evaluate(f"{S}.corpo().effetti_utente") == {"prova_natura2000": "condiziona"}
    pg.select_option("select[data-effetto='paesaggio']", "esclude")
    assert "(2 scelte)" in pg.inner_text("#conta-personalizza")
    _analizza(pg)
    assert pg.evaluate(f"{S}.st.esito.aree.prudente.terra.utile_m2") > utile0
    t = pg.inner_text("#esiti")
    assert "Giudizio sintetico: da verificare" in t and "esclusione tolta" not in t and "Regola prudente" not in t
    assert pg.locator("[data-titolo=\"Scelte dell'analista\"] tbody tr").count() == 2
    assert "meno severa" in t and "Minimo di legge" in t and "scelta dell'analista; lettura «prudente»: esclude" in t
    # collegamento in forma compatta e ripristino
    # (07/12/2026, prova instabile) «eu=» c'è già dalle scelte fatte prima della seconda analisi; «calcolato=1» arriva solo
    # con la riscrittura dell'indirizzo dopo l'analisi (in coda, RITARDO di collegamento.js): senza aspettarlo, sotto carico
    # il collegamento preso era quello vecchio e la pagina riaperta cercava solo le particelle (st.esito mai pronto)
    pg.wait_for_function("(v => /eu=/.test(v) && /calcolato=1/.test(v))(document.getElementById('collegamento-indirizzo').value)", timeout=10000)
    link = pg.input_value("#collegamento-indirizzo")
    assert "eu=prova_natura2000.c~paesaggio.e" in link.replace("%7E", "~") and "calcolato=1" in link
    ctx.close()
    ctx, pg = _apri(browser, base, query="?" + link.split("?", 1)[1])
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    assert pg.evaluate(f"{S}.st.effetti") == {"prova_natura2000": "condiziona", "paesaggio": "esclude"}
    assert pg.input_value("select[data-effetto='paesaggio']") == "esclude"
    assert "Scelte dell'analista" in pg.inner_text("#esiti")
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
    assert [f["properties"]["scenario"] for f in gj["features"]] == ["terra", "agrivoltaico"] and gj["licenza"] == "CC BY-SA 4.0"   # D16: come la relazione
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


def test_scelta_sotto_la_legge_e_alias(browser, base):  # noqa: F811
    """D17: «da verificare» su Natura 2000 (via collegamento) vale solo fino a «condiziona», con l'avviso; D19: il vecchio
    id «pug_pptr_ucp» del collegamento diventa i tre strati UCP; D13: la fascia delle strade nel corpo e nel collegamento."""
    ctx, pg = _apri(browser, base, query="?prova=1&p=099014**73*140&eu=prova_natura2000.s~pug_pptr_ucp.c&fs=35&calcolato=1")
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    e = pg.evaluate(f"{S}.st.effetti")
    assert e["prova_natura2000"] == "segnala" and e["pug_pptr_ucp_esclude"] == e["pug_pptr_ucp_segnala"] == "condiziona"
    assert pg.evaluate(f"{S}.corpo().fascia_strade_senza_classifica_m") == 35
    t = pg.inner_text("#esiti")
    assert "Effetti di legge: scelta applicata solo fino all'effetto di legge" in t and "fascia di 35 m" in t
    ctx.close()


def test_nota_dei_parchi_abbassati_e_alias_ps267(browser, base):  # noqa: F811
    """DE (Paolo, 02/12/2026): parchi abbassati dall'analista → nota «zona A» nelle scelte; DB: il vecchio id «er_ps267»
    del collegamento diventa le due zone."""
    ctx, pg = _apri(browser, base, query="?prova=1&p=099014**73*140&eu=prova_parchi.c~er_ps267.c&calcolato=1")
    pg.wait_for_function(f"{S}.st.esito", timeout=30000)
    e = pg.evaluate(f"{S}.st.effetti")
    assert e["prova_parchi"] == "condiziona" and e["er_ps267_z1"] == e["er_ps267_z2"] == "condiziona"
    assert "er_ps267" not in e
    t = pg.inner_text("#esiti")
    assert "Effetti abbassati dall'analista: Parchi e riserve abbassati dall'analista: in zona A" in t
    assert pg.evaluate(f"{S}.st.esito.note_scelte").__len__() == 1
    assert not pg.errori, pg.errori
    ctx.close()
