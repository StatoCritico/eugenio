"""Righello delle mappe dell'8/12/2026 (richiesta di Paolo), in tutte le pagine che lo usano:
  - righello e gomma nella prima riga sotto la mappa, dopo i pulsanti d'azione (come «Genera il 3D») e prima delle caselle
    e delle altre scelte;
  - spezzate, vertici trascinabili, aree, clic destro che interrompe, totali, misura fissa e gomma sono provati a fondo in
    test_prove_1911_browser.py (Stato della rete elettrica); qui la stessa logica su una pagina 3D e su una con i modi.
"""
from __future__ import annotations

import pytest

from test_mappe_browser import attendi, base, browser, pagina, webgl  # noqa: F401
from test_prove_1911_browser import _pagina_rete, _tela

# pagina, mappa, riga attesa (dove stanno righello e gomma), pulsanti d'azione che devono stare prima
PAGINE = [
    ("ortofoto.html", "#mappa-ortofoto", None, []),
    ("edifici-pubblici.html", "#mappa-pubblici", None, []),
    ("aggiungi-dbtr.html", "#mappa-dbtr", None, []),
    ("modelli3d.html", "#mappa3d", "#comandi-edificio", ["#genera-3d"]),
    ("fv-ombre.html", "#mappa3d", "#comandi-edificio", ["#genera-3d"]),
    ("fv-cabine.html?prova=1", "#mappa-dettaglio", "#comandi-punti", ["#modo-sposta", "#svuota-punti"]),
    ("edificio-cer.html", "#mappa-cer", "#comandi-sedi", ["#modo-sposta", "#sedi-svuota"]),
    ("fv-cer.html", "#mappa-dettaglio", ".comandi-dettaglio", []),
    ("fv-vincoli.html", "#mappa-dettaglio", ".comandi-dettaglio", []),
    ("atlante-meteo.html", "#mappa-atlante", ".comandi-atlante", ["#contagocce"]),
    ("rete-elettrica.html?prova=1", "#mappa-rete", "#strati-rete", []),
    ("pluviometria.html", "#mappa-pioggia", "#strati-pioggia", []),
]


@pytest.mark.parametrize("pagina_html,mappa,riga,prima", PAGINE)
def test_righello_e_gomma_nella_prima_riga_sotto_la_mappa(browser, base, pagina_html, mappa, riga, prima):
    ctx, pg = _pagina_rete(browser)
    pg.goto(base + pagina_html)
    webgl(pg)
    attendi(pg, f"!!document.querySelector('{mappa}') && !!document.querySelector('button.righello-gomma')", 25000)
    assert pg.locator("button.righello").count() == 1 and pg.locator("button.righello-gomma").count() == 1
    assert pg.locator("button.righello-gomma").is_disabled()            # senza misure la gomma è spenta
    g = "document.querySelector('.righello-gruppo')"
    # sotto la mappa
    assert pg.evaluate(f"""(() => {{ const m = document.querySelector('{mappa}').getBoundingClientRect(),
        b = {g}.getBoundingClientRect(); return b.top >= m.bottom - 1 && b.top - m.bottom < 200; }})()""")
    if riga:
        assert pg.evaluate(f"!!document.querySelector('{riga}').contains({g})")
        # prima di tutte le caselle, le tendine e i cursori della riga
        assert pg.evaluate(f"""[...document.querySelector('{riga}').querySelectorAll('input, select')]
            .every((e) => !!({g}.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING))""")
        # dopo i pulsanti d'azione
        for s in prima:
            assert pg.evaluate(f"!!({g}.compareDocumentPosition(document.querySelector('{s}')) & Node.DOCUMENT_POSITION_PRECEDING)"), s
    assert not pg.errori, pg.errori
    ctx.close()


def test_spezzata_trascinamento_e_gomma_su_una_pagina_3d(browser, base):
    """Modelli 3D: la riga di «Genera il 3D»; vertici, spezzate e gomma come nella rete elettrica; la gomma col doppio clic
    toglie tutto; spento il righello i clic tornano alla pagina."""
    ctx, pg = _pagina_rete(browser)
    pg.goto(base + "modelli3d.html")
    webgl(pg)
    attendi(pg, "!!document.querySelector('#comandi-edificio .righello-gomma')", 30000)
    m = "document.querySelector('#mappa3d')"
    R = "window.EUGENIO_EDIFICIO3D.stato.righello"
    attendi(pg, f"!!{R}")
    pg.click("#comandi-edificio button.righello")
    x, y, w, h = _tela(pg, "#mappa3d")
    cx, cy = x + w / 2, y + h / 2
    for dx, dy in ((-100, -50), (0, -70), (100, -40), (150, 30)):       # spezzata di quattro vertici
        pg.mouse.click(cx + dx, cy + dy)
    st = pg.evaluate(f"{R}.misura()")
    assert len(st["punti"]) == 4 and not st["chiuso"], st
    l1 = st["lunghezza"]
    # trascina il secondo vertice: la lunghezza cambia, i vertici restano quattro
    pg.mouse.move(cx, cy - 70); pg.mouse.down(); pg.mouse.move(cx, cy - 20, steps=4); pg.mouse.up()
    st = pg.evaluate(f"{R}.misura()")
    assert len(st["punti"]) == 4 and abs(st["lunghezza"] - l1) > 1e-3, st
    pg.mouse.click(cx + 150, cy + 30, button="right")                   # interrompi
    pg.mouse.click(cx - 120, cy + 60); pg.mouse.click(cx - 40, cy + 80)  # seconda misura
    assert len(pg.evaluate(f"{R}.misura().linee")) == 2
    g = pg.locator("#comandi-edificio button.righello-gomma")
    g.dblclick()
    assert pg.evaluate(f"{R}.misura().linee") == [] and g.is_disabled()
    pg.keyboard.press("Escape")
    assert pg.get_attribute("#comandi-edificio button.righello", "aria-pressed") == "false"
    assert pg.evaluate(f"!{m}.classList.contains('righello-attivo')")
    assert not pg.errori, pg.errori
    ctx.close()


def test_particelle_scelte_col_retino_pieno_se_i_confini_sono_accesi(browser, base):
    """08/12/2026, 13:29 (Paolo): con «Confini delle particelle catastali» acceso le particelle scelte (qui il terreno della
    Valutazione vincoli) hanno il riempimento pieno, altrimenti risaltano poco; spenta la casella torna leggero."""
    from test_mappe_browser import _con_strati
    ctx, pg = _pagina_rete(browser)
    _con_strati(pg)
    pg.goto(base + "fv-vincoli.html")
    webgl(pg)
    S = "window.EUGENIO_FV_VINCOLI.st"
    attendi(pg, f"{S}.det && {S}.det.getLayer('fv-terreno-fondo') && {S}.strati && !document.getElementById('strato-particelle').disabled", 25000)
    op = f"{S}.det.getPaintProperty('fv-terreno-fondo', 'fill-opacity')"
    assert pg.evaluate(op) == 0.12
    pg.check("#strato-particelle")
    assert pg.evaluate(op) == 0.5
    pg.uncheck("#strato-particelle")
    assert pg.evaluate(op) == 0.12
    assert not pg.errori, pg.errori
    ctx.close()
