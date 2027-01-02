"""Ecobonus e Conto Termico nel browser sulla demo sintetica (02/01/2027): unità in condominio, schermature, pompa di calore, condòmini,
scadenza, confronti, telefono. Si salta senza Playwright. FOTO_INCENTIVI=cartella salva le schermate."""
from __future__ import annotations

import os
import re

import pytest

from test_edifici_energia_browser import EE, _apri_demo, _calcola, _campo
from test_mappe_browser import attendi, base, browser  # noqa: F401

X = "window.EUGENIO_INCENTIVI_PAGINA"
RIS = "window.EUGENIO_EDIFICI_PAGINA.M.ris"


def _campi(pg, **k):
    for i, v in k.items():
        _campo(pg, i.replace("_", "-"), v)


def _foto(pg, nome):
    if os.environ.get("FOTO_INCENTIVI"):
        pg.evaluate("document.getElementById('passo-energia').scrollIntoView()")
        pg.locator("#passo-energia").screenshot(path=f"{os.environ['FOTO_INCENTIVI']}/{nome}.png")


def _testo(pg):
    pg.evaluate("document.querySelectorAll('#risultati-energia details').forEach((d) => { d.open = true; })")
    t = pg.inner_text("#risultati-energia")
    assert not re.search(r"NaN|undefined|Infinity|null", t), t[:1500]
    return t


def test_ecobonus_completo(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "ecobonus")
    _campi(pg, epoca="E12", prezzo_gas="1", prezzo_el="0.25", lav_parete=True, spesa_parete="60000", beni_parete="30000", lav_pdc=True, spesa_pdc="20000", pdc_cop="4.3", kw_vecchio="30", pdc_tutto=True,
           lav_schermature=True, spesa_schermature="5000", eco_gia="70000", eco_fine="2027-06-30", eco_unita="4")
    _calcola(pg)
    t = _testo(pg)
    for a in ("Da verificare: serve lo SCOP di catalogo", "= 26.000 € di spesa ancora ammessa", "superficie disperdente dell'unità", "entro il 28/09/2027", "Ecobonus o Bonus casa", "Ecobonus e Conto Termico a confronto", "Controlla in Obblighi di legge", "U prima dei lavori"):
        assert a in t, a
    assert "intervento=impianto" in pg.get_attribute("#risultati-energia a[href*=obblighi]", "href")
    # la proposta per l'unità si usa con un pulsante
    _campi(pg, eco_posizione="mezzo")
    pg.evaluate("document.getElementById('eco-proponi').click()")
    d = float(pg.input_value("#eco-disperdente"))
    assert d == pytest.approx(pg.evaluate("window.EUGENIO_EDIFICI_COMUNE.riscaldata().pareti_esposte / 4"), abs=1)
    _campi(pg, pdc_scop="3.9", eco_gia="0")
    _calcola(pg)
    t = _testo(pg)
    assert "Rispettato: SCOP 3,90" in t and "serve la superficie disperdente" not in t
    with pg.expect_download() as f:
        pg.evaluate("[...document.querySelectorAll('#risultati-energia button')].find((b) => /\\.ics/.test(b.textContent)).click()")
    assert f.value.suggested_filename == "scadenza-enea-2027-09-28.ics"
    titoli = [s["titolo"] for s in pg.evaluate(f"{EE}.corpoReport()")["sezioni_edificio"]]
    assert {"Lavori e requisiti", "Documenti e scadenze", "Ecobonus o Bonus casa: due strade", "Regole usate"} <= set(titoli)
    assert not pg.is_disabled("#csv-energia")
    _foto(pg, "ecobonus_chiaro")
    assert not pg.errori
    ctx.close()


def test_schermature_solo_sui_lati_ammessi(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "ecobonus", "&schermi=N40_S30")
    _campi(pg, epoca="E12", lav_schermature=True, spesa_schermature="5000", m2_schermature="5", schermo_gtot="0.1")
    _calcola(pg)
    r = pg.evaluate(f"""(() => {{ const x = {RIS}, P = {X}, s = P.latiSchermature(x), f = (m2) => P.schermiDopo(x.inv, s.ammessi, s.m2, m2, 0.1); return {{ s, oggi: x.inv.schermo, zero: f(0), meta: f(s.m2 / 2), tutti: f(s.m2), az: x.b.facciate.map((y) => [y.id, y.azimut]) }}; }})()""")
    amm = r["s"]["ammessi"]
    assert amm and set(amm) == {k for k, a in r["az"] if 89.5 <= a <= 270.5} & set(amm) and "N" not in amm
    assert r["oggi"]["N"] == 0.4 and r["tutti"]["N"] == 0.4 and r["zero"] == r["oggi"]       # le schermature scritte restano
    for k in amm:
        assert r["tutti"][k] == pytest.approx(0.1) and r["meta"][k] == pytest.approx((r["oggi"][k] + 0.1) / 2)
    assert not pg.errori
    ctx.close()


def test_pompa_al_posto_dell_impianto_o_ibrida(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "ecobonus")
    _campi(pg, epoca="E12", lav_pdc=True, spesa_pdc="20000", pdc_cop="4", pdc_potenza="5")          # macchina piccola: serve integrazione
    _calcola(pg)
    f = f"(async () => {{ const x = {RIS}, P = {X}; return P.risparmio(x, P.lavori(x)); }})()"
    a = pg.evaluate(f)
    _campi(pg, pdc_modo="ibrida", pdc_acqua="resta")
    b = pg.evaluate(f)
    assert a["gas"] == 0 and b["gas"] > 0 and a["el"] > b["el"]
    _campi(pg, pdc_modo="sola")
    c = pg.evaluate(f)
    assert 0 < c["gas"] < b["gas"]                                                         # resta solo l'acqua calda a gas
    _campi(pg, lav_solare=True, spesa_solare="5000", m2_solare="4")
    d = pg.evaluate(f)
    assert d["gas"] < c["gas"] and "Solare termico" in d["nota"]
    # spessore: nessuna proposta se la parete è già sotto il limite
    _campi(pg, lav_parete=True, spesa_parete="10000", u_parete="0.2")
    _calcola(pg)
    assert "Non rispettato: U prima dei lavori 0,20" in _testo(pg) and pg.get_attribute("#cm-parete", "placeholder") == ""
    assert not pg.errori
    ctx.close()


def test_condomini_senza_nomi_nell_indirizzo(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "ecobonus")
    _campi(pg, epoca="E12", lav_finestre=True, spesa_finestre="50000", eco_chi="parti", eco_unita="2", eco_millesimi="Rossi; 600; sì\nVerdi; 400; no")
    attendi(pg, "location.search.includes('millesimi=600p_400')", 5000)
    assert "Rossi" not in pg.evaluate("location.href") and pg.is_hidden("#eco-solo-unita") and pg.is_visible("#eco-riparto")
    _calcola(pg)
    t = _testo(pg)
    assert "Divisione fra i condòmini" in t and "Rossi" in t and "44,4 %" in t              # 0,6·50 + 0,4·36
    u = pg.evaluate("location.href")
    pg.goto(u)
    pg.wait_for_selector("html[data-collegamento-pronto]", state="attached", timeout=30000)
    assert pg.input_value("#eco-millesimi").startswith("Unità 1; 600; sì")
    assert not pg.errori
    ctx.close()


def test_nomi_vecchi_della_pompa_nell_indirizzo(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "ecobonus", "&lav_pdc=1&pdc_tipo=aria%2Facqua")
    attendi(pg, "document.getElementById('pdc-tipo').value === 'aria/acqua, media temperatura'", 15000)
    assert not pg.errori
    ctx.close()


def test_conto_termico_completo(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "conto-termico")
    _campi(pg, epoca="E12", prezzo_gas="1", prezzo_el="0.25", ct_soggetto="residenziale", lav_pdc=True, spesa_pdc="20000", pdc_cop="4.3", pdc_scop="3.9", lav_scaldacqua=True, spesa_scaldacqua="2000", scaldacqua_incentivo="500", ct_una_caldaia=True,
           ct_d_distacco="si", lav_biomassa=True, spesa_biomassa="6000", bio_kw="12", bio_ce="1.5", bio_stelle="si", bio_sostituisce="si", ct_fine="2027-11-20")
    _calcola(pg)
    t = _testo(pg)
    for a in ("va rivista con il decreto correttivo", "Probabilmente non è ammissibile", "Quanto conta la spesa", "Lavori insieme", "il primo incasso cade l'anno dopo", "Stufa o caldaia a biomassa", "a confronto"):
        assert a in t, a
    _foto(pg, "conto_chiaro")
    _campi(pg, ct_soggetto="impresa", lav_tetto=True, spesa_tetto="20000")
    _calcola(pg)
    assert "richiesta preliminare" in _testo(pg)
    assert not pg.errori
    ctx.close()


@pytest.mark.parametrize("pagina,tema,larghezza", [("ecobonus", "dark", 375), ("conto-termico", "light", 375), ("ecobonus", "dark", 1280), ("ecobonus", "light", 1280)])
def test_telefono_e_tema_scuro(browser, base, pagina, tema, larghezza):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, pagina, larghezza=larghezza, altezza=800, tema=tema)
    _campi(pg, epoca="E12", prezzo_gas="1", prezzo_el="0.25", lav_parete=True, spesa_parete="60000", lav_pdc=True, spesa_pdc="20000", pdc_cop="4.3", pdc_scop="3.9", lav_finestre=True, spesa_finestre="20000")
    if pagina == "ecobonus":
        _campi(pg, eco_chi="parti", eco_unita="3", eco_millesimi="A; 400; sì\nB; 300; no\nC; 300; sì", beni_finestre="15000")
    pg.evaluate("document.querySelectorAll('#passo-energia details').forEach((d) => { d.open = true; })")
    _calcola(pg)
    _testo(pg)
    assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza + 1
    _foto(pg, f"{pagina}_{tema}_{larghezza}")
    assert not pg.errori
    ctx.close()
