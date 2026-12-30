"""Orologio impostabile sopra la mappa di Territorio › Modelli 3D (orologio.js, 10/12/2026, richiesta di Paolo).

Nel browser (Chromium headless, Playwright; si salta se mancano Playwright, Chromium o WebGL), sulla demo sintetica:
  - lancetta dei minuti trascinata col mouse oltre le 12 (l'ora avanza), lancetta delle ore oltre le 12 (passa al
    pomeriggio), trascinamento col dito (eventi touch veri di Chromium);
  - tastiera sul quadrante (frecce ±15 minuti, Maiuscolo+frecce ±1 ora, attributi ARIA dello slider), ora scritta in cifre,
    interruttore 0–12 / 12–24;
  - data: frecce, «Oggi», solstizi ed equinozi; alba e tramonto nel punto;
  - collegamento salvabile con giorno e ora, riaperto in una pagina nuova; giorno e ora nelle righe del PNG e nel report;
  - ombre ricalcolate, luce della mappa e EUGENIO_VISTA3D.impostaSole (finta) al più una volta per fotogramma;
  - «Ciclo del giorno» che fa girare le lancette;
  - pagine di Edificio invariate (nessun orologio, campi giorno e ora come prima); dal 26/12/2026 l'orologio c'è anche nelle
    pagine del Fotovoltaico su ombre, irradiazione e producibilità (test_fv3d_browser.py);
  - 375 px senza scorrimento di lato. Screenshot in /tmp/orologio_prove se la cartella c'è.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from test_mappe_browser import base, browser  # noqa: F401

FOTO = Path("/tmp/orologio_prove")
S = "window.EUGENIO_EDIFICIO3D.stato"
O = "window.EUGENIO_EDIFICIO3D.orologio"

# spia sulla vista 3D (vista3d.js): registra le chiamate a impostaSole anche quando la vista vera sostituisce l'oggetto
FINTA_VISTA = """(() => { const chiamate = []; let v = null;
  Object.defineProperty(window, 'EUGENIO_VISTA3D', { configurable: true, get() { return v; }, set(o) {
    const f = o.impostaSole; o.impostaSole = function (x) { chiamate.push(x); return f ? f.call(this, x) : undefined; };
    o.chiamate = chiamate; v = o; } });
  window.EUGENIO_VISTA3D = {}; })();"""


def _apri(browser, url, larghezza=1400, altezza=950, tocco=False):
    ctx = browser.new_context(viewport={"width": larghezza, "height": altezza}, locale="it-IT", has_touch=tocco)
    ctx.add_init_script(FINTA_VISTA)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route(lambda u: not u.startswith("http://127.0.0.1"), lambda r: r.abort())
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    pg.route(re.compile(r"^http://127\.0\.0\.1:\d+/edifici3d/"), lambda r: r.fulfill(status=404, body="{}"))
    pg.goto(url)
    if not pg.evaluate("!!document.createElement('canvas').getContext('webgl2') || !!document.createElement('canvas').getContext('webgl')"):
        ctx.close()
        pytest.skip("WebGL non disponibile in questo Chromium")
    pg.wait_for_function(f"window.EUGENIO_EDIFICIO3D && {S}.pronto && {S}.mappa", timeout=30000)
    pg.wait_for_selector("html[data-collegamento-pronto]", state="attached", timeout=30000)
    return ctx, pg


def _foto(pg, nome, sel=None):
    if FOTO.is_dir():
        (pg.locator(sel) if sel else pg).screenshot(path=str(FOTO / nome))


def _valore(pg):
    return pg.evaluate(f"(() => {{ const v = {O}.valore(); return {{ giorno: v.giorno, minuti: v.minuti }}; }})()")


def _imposta(pg, giorno, minuti):
    pg.evaluate(f"{O}.imposta({{ giorno: '{giorno}', minuti: {minuti} }})")
    pg.wait_for_function(f"document.getElementById('ora').value === '{minuti}' && document.getElementById('giorno').value === '{giorno}'")


def _punto(pg, angolo_gradi, frazione):
    """Punto sullo schermo del quadrante: angolo da mezzogiorno in senso orario, distanza come frazione del raggio."""
    b = pg.locator("#orologio-mappa .orologio-quadrante").bounding_box()
    cx, cy, r = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, b["width"] / 2
    a = math.radians(angolo_gradi)
    return cx + math.sin(a) * r * frazione, cy - math.cos(a) * r * frazione


def _trascina(pg, da, a, passi=12, raggio=0.7):
    """Trascina col mouse lungo l'arco da `da` ad `a` gradi (in senso orario se a > da)."""
    pg.mouse.move(*_punto(pg, da, raggio))
    pg.mouse.down()
    for k in range(1, passi + 1):
        pg.mouse.move(*_punto(pg, da + (a - da) * k / passi, raggio))
    pg.mouse.up()
    pg.wait_for_timeout(100)


def _demo_3d(pg):
    pg.wait_for_function(f"{S}.indice", timeout=30000)
    pg.evaluate(f"(() => {{ const c = {S}.indice.centro; window.EUGENIO_EDIFICIO3D.scegli2d('E-DEMO', c[0], c[1]); }})()")
    pg.evaluate("document.getElementById('genera-3d').click()")
    pg.wait_for_function(f"{S}.in3d && {S}.corpi.length === 3", timeout=30000)


def _ombre(pg):
    return pg.evaluate(f"{S}.mappa.getSource('ombre').serialize().data.features.length")


def test_orologio_sopra_la_mappa_trascinamento_tastiera_data(browser, base):
    ctx, pg = _apri(browser, base + "modelli3d.html?archivio=demo")
    q = pg.locator("#orologio-mappa .orologio-quadrante")
    # sopra la mappa, prima della mappa nel documento
    assert pg.evaluate("""(() => { const o = document.getElementById('orologio-mappa').getBoundingClientRect(),
        m = document.getElementById('mappa3d').getBoundingClientRect(); return o.bottom <= m.top + 1; })()""")
    assert q.get_attribute("role") == "slider" and q.get_attribute("aria-valuemin") == "0" and q.get_attribute("aria-valuemax") == "1439"
    assert pg.locator("#orologio-mappa #anima").count() == 1          # «Ciclo del giorno» accanto all'ora
    assert pg.get_attribute("#giorno", "type") == "hidden" and pg.get_attribute("#ora", "type") == "hidden"

    # minuti oltre le 12: 10:50 → 11:10
    _imposta(pg, "2026-06-21", 650)
    _trascina(pg, 300, 420, raggio=0.75)
    assert _valore(pg) == {"giorno": "2026-06-21", "minuti": 670}
    assert pg.input_value("#ora") == "670" and q.get_attribute("aria-valuenow") == "670"
    assert pg.input_value("#orologio-mappa .orologio-ora") == "11:10"
    # e all'indietro: 11:10 → 10:45
    _trascina(pg, 60, -90, raggio=0.75)
    assert _valore(pg)["minuti"] == 645
    # ore oltre le 12: 10:00 → 14:00 (si passa al pomeriggio), vicino al centro vince la lancetta delle ore
    _imposta(pg, "2026-06-21", 600)
    _trascina(pg, 300, 420, raggio=0.35)
    assert _valore(pg)["minuti"] == 840
    assert pg.get_attribute("#orologio-mappa [role=radio]:nth-child(2)", "aria-checked") == "true"
    assert pg.locator("#orologio-mappa .orologio-numero").first.text_content() == "12"     # numeri del pomeriggio
    _foto(pg, "orologio_trascinato_1400.png", "#orologio-mappa")
    # minuti oltre la mezzanotte: il giorno avanza
    _imposta(pg, "2026-06-21", 23 * 60 + 50)
    _trascina(pg, 300, 420, raggio=0.75)
    assert _valore(pg) == {"giorno": "2026-06-22", "minuti": 10}

    # tastiera
    _imposta(pg, "2026-06-21", 600)
    q.focus()
    pg.keyboard.press("ArrowRight"); pg.keyboard.press("ArrowUp")
    assert _valore(pg)["minuti"] == 630
    pg.keyboard.press("Shift+ArrowRight")
    assert _valore(pg)["minuti"] == 690
    pg.keyboard.press("Shift+ArrowLeft"); pg.keyboard.press("ArrowDown")
    assert _valore(pg)["minuti"] == 615
    pg.wait_for_timeout(50)
    assert "10:15" in q.get_attribute("aria-valuetext")
    pg.keyboard.press("Home")
    assert _valore(pg)["minuti"] == 0
    # ora in cifre e metà del giorno
    pg.fill("#orologio-mappa .orologio-ora", "7.45")
    pg.press("#orologio-mappa .orologio-ora", "Enter")
    assert _valore(pg)["minuti"] == 465
    pg.click("#orologio-mappa [role=radio]:nth-child(2)")
    assert _valore(pg)["minuti"] == 465 + 720
    pg.fill("#orologio-mappa .orologio-ora", "25:00")
    pg.press("#orologio-mappa .orologio-ora", "Tab")                  # non valido: resta com'era
    assert _valore(pg)["minuti"] == 1185 and pg.input_value("#orologio-mappa .orologio-ora") == "19:45"

    # data: frecce, solstizi ed equinozi, oggi
    pg.click("#orologio-mappa .orologio-freccia >> nth=1")
    assert _valore(pg)["giorno"] == "2026-06-22"
    pg.click("#orologio-mappa .orologio-freccia >> nth=0"); pg.click("#orologio-mappa .orologio-freccia >> nth=0")
    assert _valore(pg)["giorno"] == "2026-06-20"
    notevoli = pg.evaluate("[...document.querySelectorAll('#orologio-mappa .orologio-notevole')].map((b) => b.dataset.giorno)")
    assert notevoli == ["2026-03-20", "2026-06-21", "2026-09-23", "2026-12-21"], notevoli
    pg.click("#orologio-mappa .orologio-notevole >> nth=3")
    assert _valore(pg)["giorno"] == "2026-12-21" and pg.input_value("#giorno") == "2026-12-21"
    assert pg.get_attribute("#orologio-mappa .orologio-notevole >> nth=3", "aria-pressed") == "true"
    pg.click("#orologio-mappa .orologio-oggi")
    oggi = pg.evaluate("window.EUGENIO_OROLOGIO.locale(new Date()).giorno")
    assert _valore(pg)["giorno"] == oggi
    pg.fill("#orologio-mappa .orologio-giorno", "2026-03-01")
    assert _valore(pg)["giorno"] == "2026-03-01"

    # alba e tramonto nel punto (demo in Emilia-Romagna): 21 dicembre ~07:30 e ~16:40, 21 giugno ~05:30 e ~21:00
    _imposta(pg, "2026-12-21", 720)
    pg.wait_for_timeout(50)
    t = pg.inner_text("#orologio-mappa .orologio-sole")
    al, tr = re.search(r"Alba (\d\d):(\d\d) · tramonto (\d\d):(\d\d)", t).group(1, 3)
    assert al == "07" and tr == "16", t
    assert "sull'orizzonte" in t and "da nord (S)" in t
    _imposta(pg, "2026-06-21", 720)
    pg.wait_for_timeout(50)
    t = pg.inner_text("#orologio-mappa .orologio-sole")
    al, tr = re.search(r"Alba (\d\d):\d\d · tramonto (\d\d):\d\d", t).groups()
    assert al == "05" and tr in ("20", "21"), t
    _imposta(pg, "2026-06-21", 120)
    pg.wait_for_timeout(50)
    assert "sotto l'orizzonte" in pg.inner_text("#orologio-mappa .orologio-sole")
    assert not pg.errori, pg.errori
    ctx.close()


def test_tocco_col_dito(browser, base):
    ctx, pg = _apri(browser, base + "modelli3d.html?archivio=demo", 375, 800, tocco=True)
    _imposta(pg, "2026-06-21", 650)
    pg.locator("#orologio-mappa").scroll_into_view_if_needed()
    cdp = ctx.new_cdp_session(pg)
    punti = [_punto(pg, 300 + 120 * k / 10, 0.75) for k in range(11)]
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": punti[0][0], "y": punti[0][1]}]})
    for x, y in punti[1:]:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y}]})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    pg.wait_for_timeout(150)
    assert _valore(pg)["minuti"] == 670
    assert not pg.errori, pg.errori
    ctx.close()


def test_ombre_luce_vista3d_e_un_ricalcolo_per_fotogramma(browser, base):
    ctx, pg = _apri(browser, base + "modelli3d.html?archivio=demo")
    _demo_3d(pg)
    _imposta(pg, "2026-06-21", 720)
    pg.wait_for_timeout(100)
    assert _ombre(pg) > 0
    v = pg.evaluate("window.EUGENIO_VISTA3D.chiamate.at(-1)")
    assert 125 < v["azimut"] < 155 and 58 < v["altezza"] < 72, v      # 12:00 ora legale = 10:00 UTC: sole a sud-est
    assert pg.evaluate("window.EUGENIO_VISTA3D.chiamate.at(-1).data instanceof Date")
    # la luce della mappa segue il sole
    luce = pg.evaluate(f"{S}.mappa.getLight().position")
    assert abs(luce[1] - (v["azimut"] + 180) % 360) < 1e-6, luce
    # di notte niente ombre
    _imposta(pg, "2026-06-21", 60)
    pg.wait_for_timeout(100)
    assert _ombre(pg) == 0 and pg.evaluate("window.EUGENIO_VISTA3D.chiamate.at(-1).altezza") < 0
    # cinquanta spostamenti nello stesso fotogramma: un solo ricalcolo
    n = pg.evaluate("""(async () => {
        const q = document.querySelector('#orologio-mappa .orologio-quadrante'), r = q.getBoundingClientRect();
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2, R = r.width * 0.37;
        await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
        const prima = window.EUGENIO_VISTA3D.chiamate.length;
        const ev = (tipo, a) => q.dispatchEvent(new PointerEvent(tipo, { bubbles: true, pointerId: 7, pointerType: 'mouse', button: 0,
          clientX: cx + Math.sin(a) * R, clientY: cy - Math.cos(a) * R }));
        ev('pointerdown', Math.PI / 6);
        for (let k = 1; k <= 50; k++) ev('pointermove', Math.PI / 6 + k * 0.08);
        ev('pointerup', Math.PI / 6 + 4);
        await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
        return window.EUGENIO_VISTA3D.chiamate.length - prima; })()""")
    assert n == 1, n
    # PNG e report con giorno e ora
    _imposta(pg, "2026-06-21", 630)
    righe = " ".join(pg.evaluate("window.EUGENIO_EDIFICIO3D.opzioniImmagine().righe"))
    assert "Ombre e sole: 21/06/2026 alle 10:30 (ora italiana)" in righe, righe
    note = " ".join(pg.evaluate("window.EUGENIO_EDIFICIO3D.corpoReport().note"))
    assert "Ombre e sole: 21/06/2026 alle 10:30" in note
    _foto(pg, "modelli3d_3d_1400.png")
    # «Ciclo del giorno»: le lancette girano
    prima = _valore(pg)["minuti"]
    pg.click("#anima")
    pg.wait_for_timeout(700)
    pg.click("#anima")
    dopo = _valore(pg)["minuti"]
    assert dopo != prima and pg.input_value("#ora") == str(dopo)
    assert pg.get_attribute("#orologio-mappa .orologio-quadrante", "aria-valuenow") == str(dopo)
    assert pg.get_attribute("#anima", "aria-pressed") == "false"
    assert not pg.errori, pg.errori
    ctx.close()


def test_collegamento_con_giorno_e_ora(browser, base):
    ctx, pg = _apri(browser, base + "modelli3d.html?archivio=demo")
    _demo_3d(pg)
    pg.click("#orologio-mappa .orologio-notevole >> nth=1")              # 21 giugno
    pg.locator("#orologio-mappa .orologio-quadrante").focus()
    _imposta(pg, "2026-06-21", 600)
    pg.locator("#orologio-mappa .orologio-quadrante").focus()
    pg.keyboard.press("Shift+ArrowRight"); pg.keyboard.press("ArrowRight")    # 11:15
    pg.wait_for_timeout(800)
    link = pg.input_value("#collegamento-indirizzo")
    assert "giorno=2026-06-21" in link and "ora=675" in link and "edificio=E-DEMO" in link, link
    ctx.close()
    ctx, pg = _apri(browser, link)
    pg.wait_for_function(f"{S}.in3d && {S}.edificio === 'E-DEMO'", timeout=30000)
    pg.wait_for_function(f"{O}.valore().minuti === 675")
    assert _valore(pg) == {"giorno": "2026-06-21", "minuti": 675}
    assert pg.input_value("#orologio-mappa .orologio-ora") == "11:15"
    assert pg.input_value("#orologio-mappa .orologio-giorno") == "2026-06-21"
    pg.wait_for_timeout(300)
    assert _ombre(pg) > 0
    assert not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("pagina", ["edificio-consumi.html", "edificio-geometria.html"])
def test_pagine_di_edificio_invariate(browser, base, pagina):
    ctx, pg = _apri(browser, base + pagina + "?archivio=demo")
    assert pg.locator(".orologio").count() == 0
    assert pg.evaluate("window.EUGENIO_EDIFICIO3D.orologio") is None
    assert pg.get_attribute("#ora", "type") == "range" and pg.get_attribute("#giorno", "type") == "date"
    _demo_3d(pg)
    pg.fill("#giorno", "2026-06-21")
    pg.eval_on_selector("#ora", "r => { r.value = 720; r.dispatchEvent(new Event('input', {bubbles: true})); }")
    pg.wait_for_timeout(200)
    assert re.search(r"Ore \d\d:\d\d – ", pg.inner_text("#sole"))
    assert "Ombre e sole" not in " ".join(pg.evaluate("window.EUGENIO_EDIFICIO3D.opzioniImmagine().righe"))
    assert not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("tema", ["dark", "light"])
def test_telefono_375(browser, base, tema):
    ctx, pg = _apri(browser, base + "modelli3d.html?archivio=demo&giorno=2026-12-21&ora=570", 375, 800)
    if tema == "light":
        pg.evaluate("document.documentElement.dataset.theme = 'light'")
    pg.wait_for_timeout(300)
    assert pg.evaluate("document.documentElement.scrollWidth") <= 375
    b = pg.locator("#orologio-mappa").bounding_box()
    assert b["x"] >= 0 and b["x"] + b["width"] <= 375
    for sel in (".orologio-quadrante", ".orologio-ora", ".orologio-giorno", ".orologio-oggi", ".orologio-notevole >> nth=3", "#anima"):
        e = pg.locator(f"#orologio-mappa {sel}").bounding_box()
        assert e["x"] >= 0 and e["x"] + e["width"] <= 375, sel
    assert _valore(pg) == {"giorno": "2026-12-21", "minuti": 570}
    pg.locator("#orologio-mappa").scroll_into_view_if_needed()
    _foto(pg, f"orologio_375_{tema}.png", "#orologio-mappa")
    _foto(pg, f"modelli3d_375_{tema}.png")
    assert not pg.errori, pg.errori
    ctx.close()
