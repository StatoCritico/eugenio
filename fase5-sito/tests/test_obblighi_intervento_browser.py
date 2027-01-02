"""Pagina «Obblighi di legge» nel browser sulla demo sintetica (02/01/2027), rotte /api simulate: lavori e livello, scelta dell'utente, H'T secondo
intervento e data, ampliamento, casi particolari, indirizzo, report, telefono. Si salta senza Playwright."""
from __future__ import annotations

import json
import re

import pytest

from test_fv3d_browser import EE, S, _apri  # noqa: F401
from test_mappe_browser import attendi, base, browser  # noqa: F401

OP = "window.EUGENIO_OBBLIGHI_PAGINA"
DEMO = "edificio-obblighi.html?archivio=demo&edificio=E-DEMO&titolo=2026-12-26"


def _pagina(browser, base, extra="", larghezza=1440):
    ctx, pg = _apri(browser, base + DEMO + extra, larghezza)
    attendi(pg, f"{OP} && {OP}.M.fatti > 0", 40000)
    pg.wait_for_timeout(500)
    pg.evaluate("document.querySelectorAll('.pannello details').forEach((d) => { d.open = true; })")
    return ctx, pg


def _fai(pg, id_, v):
    n = pg.evaluate(f"{OP}.M.fatti")
    pg.evaluate("([i, v]) => { const e = document.getElementById(i) || document.querySelector(`[data-campo='${i}']`); if (e.type === 'checkbox') e.checked = v; else e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v])
    attendi(pg, f"{OP}.M.fatti > {n}", 15000)


def _liv(pg):
    return pg.input_value("#intervento-199")


def _ht(pg):
    return pg.evaluate(f"(() => {{ const o = {S}.obblighi; return [o.ht_richiesto, o.ht_max, o.ht_max_primo_livello, o.ht_testo]; }})()")


def test_dai_lavori_al_livello(browser, base):  # noqa: F811
    ctx, pg = _pagina(browser, base)
    assert _liv(pg) == "primo" and "Segna qui sotto" in pg.inner_text("#risposta-intervento")
    _fai(pg, "t-si", True)                                                    # tetto 1.060 su 4.150 m²: 25,5 %
    assert _liv(pg) == "secondo" and "25,5 %" in pg.inner_text("#risposta-intervento") and "cambia con l'altezza" in pg.inner_text("#margine")
    r = _ht(pg)
    assert r[0] is False and r[1] is None and r[2] is None and "secondo livello" in r[3]
    _fai(pg, "t-pc", "50")
    assert _liv(pg) == "riqualificazione" and pg.input_value("[data-campo='t-m2']") == "529.9" and "nessuna potenza minima" in pg.inner_text("#obblighi-breve")
    _fai(pg, "impianto", "tutto")
    assert _liv(pg) == "impianto" and "26,5" in pg.inner_text("#obblighi-breve")
    _fai(pg, "w-si", True)
    assert _liv(pg) == "primo" and _ht(pg)[2] == pytest.approx(0.55) and "il tuo caso" in pg.inner_text("#tabella-livelli tr.caso-corrente")
    # la scelta dell'utente vince, e si può tornare indietro
    _fai(pg, "intervento-199", "secondo")
    _fai(pg, "f-si", True)
    assert _liv(pg) == "secondo" and "Nell'elenco hai scelto" in pg.inner_text("#risposta-intervento")
    attendi(pg, "/livello_mio=1/.test(location.search) && /lavori=t50_f100_wN100/.test(location.search)", 5000)
    pg.click("#usa-livello")
    assert _liv(pg) == "primo"
    # data di prima: le tabelle non ci sono
    _fai(pg, "data-titolo", "2026-06-02")
    assert _ht(pg)[0] is False and "DM 26/6/2015" in _ht(pg)[3] and "non valgono" in pg.inner_text("#tabella-u")
    assert not pg.errori, pg.errori
    ctx.close()


def test_u_centimetri_e_ht(browser, base):  # noqa: F811
    ctx, pg = _pagina(browser, base, "&epoca=E12&lavori=t100_p100_f100&impianto=tutto")
    attendi(pg, f"{OP}.M.ht", 10000)
    assert _liv(pg) == "primo"
    h = pg.evaluate(f"{OP}.M.ht")
    assert h["oggi"] > h["dopo"] > 0 and h["massimo"] == pytest.approx(0.55) and "La combinazione più corta che basta: " in pg.inner_text("#ht")
    _fai(pg, "impianto", "no")
    assert _liv(pg) == "secondo" and "ponti termici compresi" in pg.inner_text("#tabella-u") and "non richiesto in questo caso" in pg.inner_text("#ht") and "combinazione" not in pg.inner_text("#ht")
    _fai(pg, "p-si", False); _fai(pg, "f-si", False); _fai(pg, "t-pc", "20"); _fai(pg, "ob-posa", "interno")
    assert _liv(pg) == "riqualificazione" and "0,364" in pg.inner_text("#tabella-u") and "30 %" in pg.inner_text("#tabella-u")
    # sottotetto freddo: cambia la voce
    _fai(pg, "sopra", "freddo")
    assert "Ultimo solaio" in pg.inner_text("#tabella-lavori")
    assert not pg.errori, pg.errori
    ctx.close()


def test_casi_particolari_indirizzo_e_report(browser, base):  # noqa: F811
    ctx, pg = _pagina(browser, base, "&amp_parte=misure&amp_volume=600&amp_superficie=420&cu_caldo=no&cu_unita=intero&dia_lavoro=distacco&dia_potenza=150&deroghe=vincolo_zzz&tappe=2027-03~t100~no!2029-04~p100_f100~tutto&millesimi=80&unita_pianta=90")
    assert _liv(pg) == "ampliamento" and "come un edificio nuovo" in pg.inner_text("#ampliamento")
    r = _ht(pg)                                                              # S/V 420/600 = 0,70: zona E, 0,50 per la sola parte nuova
    assert r[0] is True and r[1] == pytest.approx(EE_MAX) and "della parte nuova" in json.dumps(pg.evaluate(f"{S}.obblighi.righe"), ensure_ascii=False)
    _fai(pg, "amp-volume", "400")
    assert _liv(pg) == "riqualificazione" and _ht(pg)[0] is False                                         # 400 m³ e meno del 15 %: esistente
    _fai(pg, "amp-separata", True)
    assert _liv(pg) == "nuovo"
    assert "Da chiedere al Comune" in pg.inner_text("#cambio-uso") and "Seconda lettura" in pg.inner_text("#cambio-uso")
    assert "obbligatoria" in pg.inner_text("#diagnosi") and "parere scritto" in pg.inner_text("#deroghe")
    assert pg.locator("#tappe .tappa input:visible").count() == 10 and pg.locator("#tappe tbody tr").count() == 2
    pg.fill("#deroghe-note", "Via Rossi 7")
    _fai(pg, "amp-parte", "")
    pg.click("#calcola-solare")
    attendi(pg, "document.querySelector('#solare table')", 40000)
    attendi(pg, "/tappe=/.test(location.search)", 5000)
    assert "Rossi" not in pg.url and "deroghe=vincolo&" in pg.url + "&"
    s = pg.evaluate(f"{EE}.corpoReport().sezioni_edificio")
    t = [x["titolo"] for x in s]
    assert {"Che cosa scatta a ogni livello", "Rinnovabili per una sola unità", "Cambio d'uso", "Serve una diagnosi energetica?", "Area solare equivalente estiva", "Deroghe e vincoli: lista di controllo", "Lavori a tappe"} <= set(t) or "Rinnovabili per una sola unità" not in t
    assert "Via Rossi 7" in json.dumps(s) and not re.search(r"NaN|undefined|Infinity", json.dumps(s)) and len(s) <= 20 and all(len(x["intestazioni"]) <= 8 and len(x["testi"]) <= 12 for x in s)
    # l'area solare segue le schermature
    a = pg.evaluate("parseFloat(document.querySelector('#solare .cifra b').textContent.replace(',', '.'))")
    _fai(pg, "schermo", "20")
    assert pg.evaluate("parseFloat(document.querySelector('#solare .cifra b').textContent.replace(',', '.'))") == pytest.approx(a / 3, abs=0.001)
    q = pg.get_attribute("#verso-fer", "href")
    assert "edificio=E-DEMO" in q and "titolo=2026-12-26" in q and "intervento=" in q and "archivio=demo" in q
    assert not pg.errori, pg.errori
    ctx.close()


EE_MAX = 0.50


def test_telefono(browser, base):  # noqa: F811
    ctx, pg = _pagina(browser, base, "&epoca=E12&lavori=t100_f100&impianto=tutto&tappe=2027-03~t100~no", 375)
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for x in ("passo-intervento", "passo-obblighi", "passo-livelli", "passo-casi"):
        assert pg.is_visible(f"#{x}") and not re.search(r"NaN|undefined|Infinity", pg.inner_text(f"#{x}")), x
    assert pg.evaluate("[...document.querySelectorAll('#tabella-lavori, #tappe, #ht, #margine')].every((e) => e.scrollWidth <= e.clientWidth + 1)")
    assert not pg.errori, pg.errori
    ctx.close()
