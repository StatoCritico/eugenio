"""Strumenti della pagina Edifici › Fabbisogno (02/01/2027) nel browser, sulla demo sintetica: ogni pulsante dà un risultato che entra nel
report, la taratura si vede e si annulla, ponti termici a metri, parete della verifica di Glaser, telefono. Si salta senza Playwright."""
from __future__ import annotations

import json
import os
import re

import pytest

from test_edifici_energia_browser import EE, P, _apri_demo, _calcola, _campo
from test_mappe_browser import attendi, base, browser  # noqa: F401

STRUMENTI = ["taratura", "ordine", "spessori", "posa", "muffa", "piani", "lati", "lavorazioni", "nicchie", "quote", "raccolta"]
FOTO = os.environ.get("FOTO_FABBISOGNO")


def _strumento(pg, nome):
    pg.evaluate("(n) => { const d = document.querySelector(`.strumento-edificio[data-nome=${n}]`); d.open = true; d.querySelector('[data-strumento]').click(); }", nome)
    attendi(pg, f"!document.querySelector('[data-strumento={nome}]').disabled", 120000)
    return pg.inner_text(f".strumento-edificio[data-nome={nome}] .uscita")


def test_ogni_strumento_e_report(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "fabbisogno")
    assert "scegli l'epoca" in _strumento(pg, "ordine").lower()                                     # senza epoca: lo dice, niente numeri
    for k, v in (("epoca", "E12"), ("prezzo-gas", "1"), ("prezzo-el", "0.25"), ("cassonetti", "10"), ("processo-portata", "2000"), ("csv-piani_fuori_terra", "4"), ("dist-piano", "ultimo"), ("nic-n", "12"), ("quo-spesa", "12000"),
                 ("costo-parete", "90000"), ("costo-tetto", "20000"), ("costo-pavimento", "15000"), ("costo-finestre", "60000"), ("costo-recupero", "40000"), ("costo-notte", "9000"), ("costo-cassonetti", "3000"), ("costo-massimo", "60000")):
        _campo(pg, k, v)
    _calcola(pg)
    t = pg.inner_text("#risultati-energia")
    assert all(x in t for x in ("Ponti termici", "Aria da cappe e lavorazioni", "Cassonetti isolati", "Che cosa cambia senza lavori", "1 grado in meno")) and "superficie delle finestre" in t
    _campo(pg, "consumo-reale", str(round(0.8 * pg.evaluate(f"{P}.M.ris.r.anno.riscaldamento") / 0.75 / 9.525)))
    _campo(pg, "consumo-acs", False)
    _calcola(pg)
    assert "ridotti in proporzione" in pg.inner_text("#risultati-energia")
    testi = {n: _strumento(pg, n) for n in STRUMENTI}
    if FOTO:
        pg.locator("#passo-energia").screenshot(path=f"{FOTO}/energia.png")
        pg.locator("#passo-strumenti").screenshot(path=f"{FOTO}/strumenti.png")
        print(json.dumps(testi, ensure_ascii=False, indent=1))
    for n, x in testi.items():
        assert len(x) > 150 and not re.search(r"NaN|undefined|Infinity|non è riuscito", x), (n, x)
    assert "Usa la combinazione" in testi["taratura"] and "1. " in testi["ordine"] and "Con 60.000 €" in testi["ordine"]
    s = pg.evaluate(f"{EE}.corpoReport()")["sezioni_edificio"]
    assert len(s) <= 20 and {"Raccolta dati per la diagnosi", "Calore per piano", "In che ordine"} <= {x["titolo"] for x in s}       # il server ne legge venti
    # i piani insieme fanno l'edificio intero (con aria delle lavorazioni divisa fra i piani): cambia solo quanto sole e apporti si usano
    insieme = float(re.search(r"Insieme fanno ([\d.]+) kWh", testi["piani"]).group(1).replace(".", ""))
    assert insieme == pytest.approx(0.8 * pg.evaluate(f"{P}.M.ris.r.anno.riscaldamento"), rel=0.06)
    _strumento(pg, "quote")                                                                        # rifatto: non si doppia
    assert len(pg.evaluate(f"{EE}.corpoReport()")["sezioni_edificio"]) == len(s)
    with pg.expect_download() as d:
        pg.evaluate("document.getElementById('csv-raccolta').click()")
    righe = open(d.value.path(), encoding="utf-8-sig").read()
    assert righe.startswith('"dato";"valore";"stato"') and "CC BY 4.0" in righe
    # dati cambiati: le uscite vecchie spariscono
    _campo(pg, "u-parete", "0.9")
    assert pg.inner_text(".strumento-edificio[data-nome=piani] .uscita") == ""
    assert not pg.errori
    ctx.close()


def test_taratura_si_vede_e_si_annulla(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "fabbisogno")
    _campo(pg, "epoca", "E12")
    assert "Manca il consumo vero" in _strumento(pg, "taratura")
    q = pg.evaluate(f"{P}.M.ris.r.anno.riscaldamento")
    _campo(pg, "consumo-acs", False)
    _campo(pg, "consumo-reale", str(round(0.8 * q / 0.75 / 9.525)))
    _strumento(pg, "taratura")
    pg.evaluate("[...document.querySelectorAll('.strumento-edificio[data-nome=taratura] .uscita button')].find((b) => b.textContent === 'Usa la combinazione').click()")
    attendi(pg, "document.getElementById('risultati-energia').innerText.includes('Dati corretti con la taratura') && !document.querySelector('[data-strumento=taratura]').disabled && !document.getElementById('calcola-energia').disabled", 60000)
    r = pg.evaluate(f"{P}.M.ris.r.anno.riscaldamento / (Number(document.getElementById('consumo-reale').value) * 9.525 * Number(document.getElementById('rendimento').value) / 100)")
    assert r == pytest.approx(1, abs=0.06) and pg.input_value("#t-inverno") != ""
    assert any("taratura" in y for x in pg.evaluate(f"{EE}.corpoReport()")["sezioni_edificio"] for y in x["testi"])
    attendi(pg, "location.search.includes('taratura=')", 5000)
    # la correzione si vede anche nelle altre pagine, con lo stesso indirizzo
    cerca = pg.evaluate("location.search")
    pg.goto(f"{base}/edificio-impianti.html{cerca}")
    pg.wait_for_selector("html[data-collegamento-pronto]", state="attached", timeout=30000)
    assert "temperatura d'inverno" in pg.evaluate("window.EUGENIO_EDIFICI_COMUNE.testoTaratura()")
    pg.evaluate("window.EUGENIO_EDIFICI_COMUNE.annullaTaratura()")
    assert pg.input_value("#t-inverno") == "" and pg.input_value("#rendimento") == "75" and pg.evaluate("window.EUGENIO_EDIFICI_COMUNE.testoTaratura()") is None
    assert not pg.errori
    ctx.close()


def test_ponti_a_metri_e_parete_di_glaser(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "fabbisogno")
    _campo(pg, "epoca", "E12")
    pg.evaluate("document.querySelectorAll('#passo-dati details').forEach((d) => { d.open = true; }); document.getElementById('calcola-ponti').click()")
    t = pg.inner_text("#tabella-ponti")
    assert "Angoli sporgenti" in t and "calcolo di EuGEnio" in t and "W/K nel calcolo" in t and not re.search("NaN|undefined", t)
    pg.evaluate("document.querySelector('#tabella-ponti .bottone').click()")
    w = float(pg.input_value("#ponti-wk"))
    assert w > 0 and "è in uso" in pg.inner_text("#nota-ponti")
    _calcola(pg)
    assert pg.evaluate(f"{P}.M.ris.r.H.ponti") == pytest.approx(w)
    assert any("Ponti termici a metri" in y for x in pg.evaluate(f"{EE}.corpoReport()")["sezioni_edificio"] for y in x["testi"])
    # metri scritti a mano: il totale cambia e resta nell'indirizzo
    pg.evaluate("(() => { const i = document.querySelector('#tabella-ponti input[aria-label^=Architravi][aria-label*=metri]'); i.value = 500; i.dispatchEvent(new Event('change', { bubbles: true })); })()")
    attendi(pg, "location.search.includes('ponti_metri=architrave')", 5000)
    assert "altro numero" in pg.inner_text("#nota-ponti")
    # la parete salvata dalla verifica di Glaser
    assert pg.is_hidden("#riga-glaser")
    pg.evaluate("localStorage.setItem('eugenio-glaser-parete', JSON.stringify({ nome: 'Muro <b>prova</b>', tipo: 'parete', U: 0.412, strati: [{ nome: 'Mattoni pieni', cm: 30 }], quando: '2027-01-02' })); window.dispatchEvent(new Event('focus'))")
    assert pg.evaluate("!document.getElementById('riga-glaser').hidden")
    pg.evaluate("document.getElementById('usa-glaser').click()")
    assert pg.input_value("#u-parete") == "0.412"
    _calcola(pg)
    assert any("Mattoni pieni 30,0 cm" in y or "Mattoni pieni 30 cm" in y for x in pg.evaluate(f"{EE}.corpoReport()")["sezioni_edificio"] for y in x["testi"])
    assert not pg.errori
    ctx.close()


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_telefono(browser, base, tema):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "fabbisogno", larghezza=375, altezza=800, tema=tema)
    for k, v in (("epoca", "E12"), ("prezzo-gas", "1"), ("consumo-reale", "6000"), ("nic-n", "5"), ("quo-spesa", "9000"), ("processo-portata", "900"), ("dist-piano", "terra"), ("costo-parete", "50000")):
        _campo(pg, k, v)
    _calcola(pg)
    for n in STRUMENTI:
        _strumento(pg, n)
    pg.evaluate("document.querySelectorAll('#passo-dati details').forEach((d) => { d.open = true; }); document.getElementById('calcola-ponti').click()")
    assert pg.evaluate("document.documentElement.scrollWidth") <= 376
    larghi = pg.evaluate("[...document.querySelectorAll('#passo-energia .tabella-scorre, #passo-strumenti .tabella-scorre, #passo-dati .tabella-scorre')].filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => `${e.dataset.titolo} ${e.scrollWidth}/${e.clientWidth}`)")
    assert not larghi, larghi
    if FOTO:
        for q in ("dati", "energia", "strumenti"):
            pg.locator(f"#passo-{q}").screenshot(path=f"{FOTO}/{q}-{tema}.png")
    assert not pg.errori
    ctx.close()


def test_casi_scomodi(browser, base):  # noqa: F811
    """Usi diversi, sottotetto freddo, metà edificio riscaldata, zona F, un piano solo: niente buchi, W/K scritti divisi con la quota."""
    ctx, pg = _apri_demo(browser, base, "fabbisogno")
    for k, v in (("epoca", "E10"), ("uso", "residenziale"), ("uso-2", "commerciale"), ("uso-2-quota", "30"), ("sopra", "freddo"), ("sotto", "cantina"), ("quota-climatizzata", "50"), ("ponti-wk", "100"), ("zona-climatica", "F"), ("consumo-reale", "9000"), ("consumo-vettore", "calore"),
                 ("consumo-acs", False), ("sc-posa", "intercapedine"), ("sc-cavita", "0"), ("condizionatore", "no"), ("notte", "tapparelle"), ("dist-piano", "intermedio")):
        _campo(pg, k, v)
    _calcola(pg)
    assert pg.evaluate(f"{P}.M.ris.r.H.ponti") == pytest.approx(50)
    t = pg.inner_text("#risultati-energia")
    assert "ultimo solaio" in t and "Nell'intercapedine non entrano" in t and not re.search("NaN|undefined|Infinity", t)
    for n in ("taratura", "ordine", "spessori", "posa", "muffa", "piani", "lati", "raccolta"):
        x = _strumento(pg, n)
        assert len(x) > 100 and not re.search(r"NaN|undefined|Infinity|non è riuscito", x), (n, x)
    _campo(pg, "csv-piani_fuori_terra", "1")
    assert "Con un solo piano" in _strumento(pg, "piani")
    assert not pg.errori
    ctx.close()
