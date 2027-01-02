"""Pagina «Geometria e luce naturale» nel browser sulla demo sintetica (02/01/2027), rotte /api simulate: piani, scheda, luce, rapporto con
il pavimento, cappotto, indirizzo, report, telefono. Si salta senza Playwright. Le schermate vanno in /tmp/geometria_prove se c'è."""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

import pytest

from test_fv3d_browser import EE, S, _apri, _tetto  # noqa: F401
from test_mappe_browser import attendi, base, browser  # noqa: F401

FOTO = Path("/tmp/geometria_prove")
GP = "window.EUGENIO_GEOMETRIA_PAGINA"


def _demo(pg):
    pg.evaluate(f"(() => {{ const c = {S}.indice.centro; {EE}.scegli2d('E-DEMO', c[0], c[1]); }})()")
    pg.evaluate("document.getElementById('genera-3d').click()")
    attendi(pg, f"{S}.in3d && {S}.corpi.length === 3 && !!document.querySelector('#luce .cifra') && !!document.querySelector('#cappotto table')", 30000)


def _campo(pg, id_, v):
    pg.evaluate("([i, v]) => { const e = document.getElementById(i); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v])
    attendi(pg, f"{GP}.M.daFare === false", 15000)


def _n(t):
    return float(re.sub(r"[^\d,−-]", "", t).replace("−", "-").replace(",", "."))


def test_la_pagina_intera(browser, base, tmp_path):  # noqa: F811
    ctx, pg = _apri(browser, base + "edificio-geometria.html?archivio=demo")
    assert pg.is_hidden("#passo-luce") and pg.is_hidden("#passo-cappotto")
    _demo(pg)
    passi = pg.evaluate("[...document.querySelectorAll('.pannello .passo')].filter((p) => p.offsetParent).map((p) => p.querySelector('h2').textContent.replace(/^\\d+/, '').trim())")
    i = passi.index("Indicatori geometrici")
    assert passi[i + 1:i + 6] == ["Superficie utile piano per piano", "Scheda delle superfici", "Luce naturale in una stanza", "Rapporto fra finestra e pavimento", "Prima e dopo il cappotto"]
    for x in ("passo-piani", "passo-scheda", "passo-luce", "passo-aria", "passo-cappotto"):
        assert not re.search(r"NaN|undefined|Infinity", pg.inner_text(f"#{x}")), x
    # vetri: gli stessi del disegno 3D, e la pagina lo dice
    m2 = pg.evaluate(f"Object.values(window.EUGENIO_VISTA3D.vetrate({S}).settori).reduce((a, b) => a + b, 0)")
    assert m2 > 0 and "disegno 3D" in pg.inner_text("#scheda-pareti") and "come le disegna il 3D" in json.dumps(pg.evaluate(f"{S}.obblighi.righe"), ensure_ascii=False)
    assert pg.evaluate(f"{S}.obblighi.quota_vetrata") == pytest.approx(100 * m2 / pg.evaluate(f"{S}.geometria.superficie_disperdente"))
    # con un tetto a capanna compaiono sottotetto e timpani, nella tabella e nei piani
    assert "Sottotetto" not in pg.inner_text("#geometria") and "sottotetto" not in pg.inner_text("#tabella-piani")
    corpo = pg.evaluate(f"{S}.corpi[0].id")
    _tetto(pg, corpo, 25)
    attendi(pg, "document.getElementById('geometria').innerText.includes('Sottotetto')", 15000)
    assert "sottotetto" in pg.inner_text("#tabella-piani") and "già nel volume" in pg.inner_text("#geometria")
    # piani: la correzione cambia il totale e il pulsante lo riporta nel campo della superficie netta
    prima = pg.evaluate(f"{GP}.M.piani.totale.nettaCalda")
    pg.fill("[data-campo='0-muri']", "10")
    pg.dispatch_event("[data-campo='0-muri']", "change")
    dopo = pg.evaluate(f"{GP}.M.piani.totale.nettaCalda")
    assert dopo > prima
    pg.click("#usa-netta")
    assert pg.input_value("#csv-superficie_netta") == str(round(dopo)) and pg.evaluate(f"{S}.superfici.superficie_netta.fonte") == "csv"
    attendi(pg, "location.search.includes('piani_utili=0__10')", 5000)
    # scheda: CSV, Excel e volumi
    for k, controllo in (("csv", lambda b: "Superfici per corpo" in b.decode("utf-8-sig") and "timpano" in b.decode("utf-8-sig") and "CC BY 4.0" in b.decode("utf-8-sig")), ("xlsx", lambda b: b[:2] == b"PK"), ("geojson", lambda b: len(json.loads(b)["features"]) == 3)):
        with pg.expect_download() as d:
            pg.click(f"#scheda-{k}")
        f = tmp_path / d.value.suggested_filename
        d.value.save_as(f)
        assert f.suffix == f".{k}" and controllo(f.read_bytes()), k
    assert "xl/worksheets/sheet4.xml" in zipfile.ZipFile(next(tmp_path.glob("*.xlsx"))).namelist()
    assert not pg.errori, pg.errori
    # il modello scaricato si rilegge nella pagina con lo stesso volume
    v = pg.evaluate(f"{S}.geometria.volume_lordo")
    pg.set_input_files("#modello-file", str(next(tmp_path.glob("*.geojson"))))
    attendi(pg, f"{S}.modello && {S}.corpi.length === 3", 20000)
    assert pg.evaluate(f"{S}.corpi.reduce((s, c) => s + window.EUGENIO_EDIFICI.areaCorpo(c) * c.gronda, 0)") == pytest.approx(v, rel=0.25)
    ctx.close()


def test_luce_aria_e_cappotto(browser, base):  # noqa: F811
    ctx, pg = _apri(browser, base + "edificio-geometria.html?archivio=demo")
    _demo(pg)
    val = lambda: _n(pg.inner_text("#luce .cifra b"))                           # noqa: E731
    a = val()
    _campo(pg, "luce-ostruzione", "0")
    libera = val()
    assert libera >= a > 0
    _campo(pg, "luce-ostruzione", "45")
    assert val() < 0.45 * libera and "45°" in json.dumps(pg.evaluate(f"{GP}.M.sezioni.luce.testi"), ensure_ascii=False)
    _campo(pg, "luce-ostruzione", "")
    _campo(pg, "luce-soglia", "0.5")
    assert "scritta da te" in pg.inner_text("#luce")
    _campo(pg, "luce-altezza", "2.5")
    assert "La finestra non sta nella stanza" in pg.inner_text("#luce") and "Correggi prima" in pg.inner_text("#aeroilluminante")
    _campo(pg, "luce-altezza", "1.5")
    assert "almeno 1/8" in pg.inner_text("#aeroilluminante")
    _campo(pg, "aria-apertura", "scorrevole")
    assert "meno di 1/8" in pg.inner_text("#aeroilluminante") and pg.get_attribute("#aria-apribile", "placeholder") == "50"
    _campo(pg, "stanza-altezza", "2.6")
    assert "sotto 2,70 m" in pg.inner_text("#aeroilluminante")
    # cappotto: fuori cresce, dentro no
    righe = lambda: pg.evaluate("[...document.querySelectorAll('#cappotto tbody tr')].map((r) => [...r.cells].map((c) => c.textContent))")      # noqa: E731
    assert righe()[0][3].startswith("+")
    _campo(pg, "cap-posa", "interno")
    r = {x[0]: x for x in righe()}
    assert r["Volume lordo (m³)"][1] == r["Volume lordo (m³)"][2] and r["Superficie utile (m²)"][3].startswith("−")
    _campo(pg, "cap-tetto", "12")
    _campo(pg, "cap-posa-tetto", "interno")
    assert "sotto i 2,70 m" in pg.inner_text("#cappotto")
    # report: solo ciò che l'utente ha toccato
    t = [s["titolo"] for s in pg.evaluate(f"{EE}.corpoReport().sezioni_edificio")]
    assert "Prima e dopo il cappotto" in t and "Che cosa alza la luce naturale" in t and "Superficie utile piano per piano" not in t
    # l'indirizzo riporta stanza e cappotto
    attendi(pg, "location.search.includes('cap_posa=interno') && location.search.includes('stanza_altezza=2.6')", 5000)
    assert not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("nome, larghezza, tema", [("chiaro", 1440, "light"), ("scuro", 1440, "dark"), ("telefono", 375, "light")])
def test_schermate_e_telefono(browser, base, nome, larghezza, tema):  # noqa: F811
    ctx, pg = _apri(browser, base + "edificio-geometria.html?archivio=demo", larghezza=larghezza, altezza=900, tema=tema)
    _demo(pg)
    pg.evaluate("document.querySelectorAll('.passo details').forEach((d) => { d.open = d.closest('#passo-luce, #passo-cappotto, #passo-piani') !== null; })")
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), nome
    senza = pg.evaluate("[...document.querySelectorAll('#passo-piani input, #passo-luce :is(input, select), #passo-aria :is(input, select), #passo-cappotto :is(input, select)')].filter((e) => !e.labels.length && !e.getAttribute('aria-label')).map((e) => e.id)")
    assert not senza, senza
    if FOTO.is_dir():
        for x in ("geometria", "piani", "scheda", "luce", "aria", "cappotto"):
            pg.locator(f"#passo-{x}").screenshot(path=str(FOTO / f"{nome}_{x}.png"))
    assert not pg.errori, pg.errori
    ctx.close()


def test_indirizzo_riapre_le_stesse_scelte(browser, base):  # noqa: F811
    ctx, pg = _apri(browser, base + "edificio-geometria.html?archivio=demo")
    _demo(pg)
    altra = pg.evaluate("document.getElementById('luce-facciata').options[3].value")
    _campo(pg, "luce-facciata", altra)
    _campo(pg, "cap-parete", "16")
    pg.fill("[data-campo='1-lorda']", "500")
    pg.dispatch_event("[data-campo='1-lorda']", "change")
    attendi(pg, "location.search.includes('piani_utili=1_500') && location.search.includes('cap_parete=16')", 5000)
    url, netta, luce = pg.url, pg.evaluate(f"{GP}.M.piani.totale.nettaCalda"), pg.inner_text("#luce .cifra b")
    ctx.close()
    ctx, pg = _apri(browser, url)
    attendi(pg, f"{S}.corpi.length === 3 && document.getElementById('luce-facciata').value === '{altra}' && {GP}.M.correzioni[1]", 30000)
    attendi(pg, f"document.querySelector('#luce .cifra b').innerText === {json.dumps(luce)}", 10000)
    assert pg.evaluate(f"{GP}.M.piani.totale.nettaCalda") == pytest.approx(netta) and pg.input_value("#cap-parete") == "16"
    assert not pg.errori, pg.errori
    ctx.close()
