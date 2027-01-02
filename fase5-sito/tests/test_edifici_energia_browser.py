"""Le cinque pagine di Edifici del 31/12/2026 nel browser sulla demo sintetica, rotte /api simulate: calcolo, epoca proposta dall'ISTAT,
finestre disegnate = finestre calcolate, correzioni, passaggio da una pagina all'altra, report, telefono. Si salta senza Playwright."""
from __future__ import annotations

import re

import pytest

from test_fv3d_browser import EE, S, _apri, _demo  # noqa: F401
from test_mappe_browser import attendi, base, browser  # noqa: F401

P = "window.EUGENIO_EDIFICI_PAGINA"
PAGINE = ["fabbisogno", "involucro", "impianti", "ecobonus", "conto-termico"]


def _apri_demo(browser, base, pagina, extra="", **k):  # noqa: F811
    ctx, pg = _apri(browser, f"{base}/edificio-{pagina}.html?archivio=demo{extra}", **k)
    _demo(pg)
    return ctx, pg


def _calcola(pg):
    pg.evaluate("document.getElementById('calcola-energia').click()")
    attendi(pg, "!document.getElementById('calcola-energia').disabled", 60000)


def _campo(pg, id_, v):
    pg.evaluate("([i, v]) => { const e = document.getElementById(i); if (e.type === 'checkbox') e.checked = v; else e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v])


@pytest.mark.parametrize("pagina", PAGINE)
def test_calcolo_di_ogni_pagina(browser, base, pagina):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, pagina)
    _calcola(pg)
    assert "Scegli l'epoca" in pg.inner_text("#messaggio-energia") and pg.is_hidden("#risultati-energia")      # niente numeri senza epoca
    _campo(pg, "epoca", "E12")
    for k, v in (("prezzo-gas", "1"), ("prezzo-el", "0.25")):
        _campo(pg, k, v)
    if pagina in ("ecobonus", "conto-termico"):
        _calcola(pg)
        assert "Accendi almeno un lavoro" in pg.inner_text("#messaggio-energia")
        for k, v in (("lav-parete", True), ("spesa-parete", "60000"), ("lav-pdc", True), ("spesa-pdc", "20000"), ("pdc-cop", "4.3")):
            _campo(pg, k, v)
        if pagina == "conto-termico":
            _campo(pg, "pdc-scop", "3.9")
    _calcola(pg)
    t = pg.inner_text("#risultati-energia")
    assert pg.is_visible("#risultati-energia") and not re.search(r"NaN|undefined|Infinity", t), t[:800]
    attese = {"fabbisogno": ["Da dove esce il calore", "Tutto insieme"], "involucro": ["Tetto: scuro, freddo o verde", "Ore troppo calde"], "impianti": ["SCOP del riscaldamento", "Quanti collettori"],
              "ecobonus": ["detrazione in dieci anni", "Rispettato: U dopo i lavori"], "conto-termico": ["incentivo in tutto", "Rispettato: SCOP 3,90"]}[pagina]
    assert all(x in t for x in attese), t[:1500]
    # il report porta le stesse tabelle e dice che è una stima
    c = pg.evaluate(f"{EE}.corpoReport()")
    titoli = [s["titolo"] for s in c["sezioni_edificio"]]
    assert "Dati dell'edificio usati nel calcolo" in titoli and any("non sostituisce il calcolo con le norme UNI" in x for s in c["sezioni_edificio"] for x in s["testi"])
    # dati cambiati: il risultato vecchio non va nel report
    _campo(pg, "u-parete", "0.5")
    assert "Hai cambiato i dati" in pg.inner_text("#messaggio-energia") and "sezioni_edificio" not in pg.evaluate(f"{EE}.corpoReport()")
    assert not pg.errori
    ctx.close()


def test_finestre_disegnate_uguali_a_quelle_calcolate(browser, base):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, "involucro")
    info = "window.EUGENIO_VISTA3D.info().nFinestre"
    f = pg.evaluate(f"{P}.superfici()")
    prima = f["finestre"]
    # quelle dell'edificio scelto: il totale disegnato (con i vicini, che non cambiano) si muove della stessa quantità
    tot = pg.evaluate(info)
    _campo(pg, "fin-passo", "6")
    attendi(pg, f"{info} !== {tot}", 15000)
    dopo = pg.evaluate(f"{P}.superfici()")
    assert dopo["finestre"] < prima and tot - pg.evaluate(info) == prima - dopo["finestre"]
    for x in dopo["settori"].values():
        assert x["vetrata"] + x["opaca"] == pytest.approx(x["lorda"]) and 0 <= x["vetrata"] <= 0.9 * x["lorda"] + 1e-6
    # quota scritta a mano su una facciata: vale nei metri quadri; lo zero toglie le finestre da quel lato
    pg.evaluate("(() => { const i = document.querySelector('#tabella-finestre [data-settore=S]'); i.value = 40; i.dispatchEvent(new Event('change', { bubbles: true })); })()")
    attendi(pg, f"{P}.M.facciate.settori.S.scritta", 5000)
    s = pg.evaluate(f"{P}.superfici().settori.S")
    assert s["vetrata"] == pytest.approx(0.4 * s["lorda"])
    attendi(pg, "location.search.includes('vetro=S40')", 5000)
    pg.evaluate("document.getElementById('azzera-facciate').click()")
    attendi(pg, f"{info} === {tot}", 15000)
    assert not pg.errori
    ctx.close()


def test_epoca_istat_da_confermare_e_stessi_dati_nella_pagina_dopo(browser, base):  # noqa: F811
    ctx, pg = _apri(browser, f"{base}/edificio-fabbisogno.html?archivio=demo")
    classi = [{"id": f"E{i}", "nome": n, "edifici": e, "quota": e / 60} for i, n, e in ((10, "1946–1960", 5), (11, "1961–1970", 40), (12, "1971–1980", 15))]
    pg.route("**/api/edifici/epoca*", lambda r: r.fulfill(json={"probabile": "E11", "edifici": 60, "classi": classi}))
    _demo(pg)
    attendi(pg, "document.getElementById('epoca').value === 'E11'", 10000)
    t = pg.inner_text("#nota-epoca")
    assert "Proposta da confermare" in t and "67 %" in t and pg.get_attribute("#u-parete", "placeholder") == "1,20"
    _calcola(pg)
    assert "confermala o cambiala" in pg.inner_text("#messaggio-energia") and "epoca=" not in pg.evaluate("location.search")
    q = pg.evaluate(f"{P}.M.ris.r.perM2.riscaldamento")
    pg.click("#nota-epoca button")
    _campo(pg, "u-tetto", "0.6")
    attendi(pg, "location.search.includes('u_tetto=0.6') && location.search.includes('epoca=E11')", 5000)
    _calcola(pg)
    assert pg.evaluate(f"{P}.M.ris.r.perM2.riscaldamento") < q
    # il collegamento alle altre pagine porta gli stessi dati
    pg.evaluate("(() => { const a = document.querySelector('a[data-stesso-edificio][href*=impianti]'); a.addEventListener('click', (e) => e.preventDefault()); a.click(); window.__h = a.href; })()")
    h = pg.evaluate("window.__h")
    assert "edificio-impianti.html?" in h and "u_tetto=0.6" in h and "epoca=E11" in h and "archivio=demo" in h
    pg.goto(h)
    pg.wait_for_selector("html[data-collegamento-pronto]", state="attached", timeout=30000)
    assert pg.input_value("#u-tetto") == "0.6" and pg.input_value("#epoca") == "E11"
    assert not pg.errori
    ctx.close()


@pytest.mark.parametrize("pagina", ["involucro", "ecobonus"])
def test_telefono_senza_scorrimento_di_lato(browser, base, pagina):  # noqa: F811
    ctx, pg = _apri_demo(browser, base, pagina, larghezza=375, altezza=800, tema="light")
    _campo(pg, "epoca", "E12")
    if pagina == "ecobonus":
        _campo(pg, "lav-parete", True)
        _campo(pg, "spesa-parete", "60000")
    _calcola(pg)
    assert pg.evaluate("document.documentElement.scrollWidth") <= 376
    assert not pg.errori
    ctx.close()
