"""Trasformazioni (UTA) e diagramma dell'aria nel browser: aggiunte del 30/12/2026 (Chromium, serie sintetica ?prova=1).

- clima secco (Bolzano): niente «0,0 kW», ma «—» con il motivo e il pulsante che corregge la sequenza; montagna (Livigno):
  non serve raffreddare e la pagina lo dice;
- tipi 12–15 in tabella e riepilogo, foglio Excel rifiutato con il rimando a Progetto UTA;
- ventilatore dalle perdite di carico, g/m³ e m³/h in tabella e CSV, avviso «condizione irreale»;
- diagramma: «Adatta ai punti», densità, scala Δh/Δx in pagina, nel riquadro ↗, in PNG e SVG, nelle due viste; collegamento;
  altitudine e pressione modificabili (campoQuota).
Si salta se Playwright o Chromium non ci sono."""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from test_aria_trasformazioni_browser import K, apri, base, browser, leggi, scrivi, val  # noqa: F401 (fixture comuni)

D = "window.EUGENIO_ARIA_PAGINA.diagramma"
LISTA = ".aria-trasformazioni-lista[data-stagione=estate]"


def riga(i):
    return f"{LISTA} .aria-trasformazioni-riga[data-riga='{i}']"


def condizioni(pg, quota, t, ur):
    for sel, v in ((f"{K}quota", quota), (f"{K}estate-te", t), (f"{K}estate-ure", ur)):
        scrivi(pg, sel, v)


def senza_errori(pg):
    assert not pg.errori, pg.errori


@pytest.mark.parametrize("larghezza", [1366, 375])
def test_bolzano_trattino_motivo_e_rimedio(base, browser, larghezza):  # noqa: F811
    ctx, pg = apri(browser, base, larghezza=larghezza)
    condizioni(pg, "262", "32,5", "30")
    frigo = pg.locator(".cifra", has=pg.locator('[data-cifra="frigo"]'))
    assert leggi(pg, '[data-cifra="frigo"]') == "—" and pg.get_attribute('[data-cifra="frigo"]', "data-valore") == ""
    assert "già più secca dell'immissione" in frigo.inner_text() and "0,0" not in frigo.inner_text()
    assert leggi(pg, '[data-cifra="acqua"]') == "—" and leggi(pg, '[data-stima="frigo"]') == "—"
    assert leggi(pg, '[data-cifra="termica"]') != "—"                                  # l'inverno riesce
    assert leggi(pg, '[data-riep="estate.raggiungibile"]') == "NO"
    b = pg.locator("#aria-trasf-riepilogo [data-rimedio]")
    assert b.count() == 1 and b.get_attribute("data-rimedio") == "sostituisci"
    assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza
    b.click()
    pg.wait_for_timeout(300)
    assert pg.input_value(f"{riga(1)} select") == "Raffreddamento sensibile"
    assert 14 < val(pg, '[data-cifra="frigo"]') < 20 and leggi(pg, '[data-riep="estate.raggiungibile"]') == "SÌ (umidità diversa)"
    esito = leggi(pg, ".messaggio[data-esito=estate]")
    assert "più secca del richiesto" in esito and "invece del 50 %" in esito and "Il foglio Excel" in esito
    assert pg.locator("#aria-trasf-riepilogo [data-rimedio]").count() == 0
    # di nuovo in un clima umido: si propone di tornare alla deumidificazione
    condizioni(pg, "5", "32", "60")
    b = pg.locator("#aria-trasf-riepilogo [data-rimedio]")
    assert b.get_attribute("data-rimedio") == "deumidifica" and leggi(pg, '[data-cifra="frigo"]') == "—"
    b.click()
    pg.wait_for_timeout(300)
    assert leggi(pg, '[data-riep="estate.raggiungibile"]') == "SÌ" and val(pg, '[data-cifra="acqua"]') > 20
    senza_errori(pg)
    ctx.close()


def test_livigno_non_serve_raffreddare(base, browser):  # noqa: F811
    ctx, pg = apri(browser, base)
    condizioni(pg, "1816", "19,5", "50")
    testo = pg.locator(".cifra", has=pg.locator('[data-cifra="frigo"]')).inner_text()
    assert "0,0 kW" in testo and "non serve raffreddare" in testo and "post-riscaldamento" in testo
    assert pg.locator("#aria-trasf-riepilogo [data-rimedio]").count() == 0
    senza_errori(pg)
    ctx.close()


def test_tipi_nuovi_ed_excel(base, browser):  # noqa: F811
    ctx, pg = apri(browser, base)
    condizioni(pg, "120", "33", "55")
    scelti = [("Ruota essiccante", "AUTO"), ("Batteria a espansione diretta", "12"), ("Deumidificatore a ciclo frigorifero", "7"), ("Raffrescamento evaporativo diretto", "0,8")]
    for i, (t, p1) in enumerate(scelti):
        pg.select_option(f"{riga(i)} select", t)
        pg.fill(f"{riga(i)} input[data-p='1']", p1)
    pg.wait_for_timeout(300)
    r = pg.evaluate("(() => { const r = window.EUGENIO_ARIA_PAGINA.risultati().estate; return { c: r.righe.map((o) => o.codice), r: r.riepilogo, t: r.righe.map((o) => o.t) }; })()")
    assert r["c"][:4] == [15, 14, 13, 12] and r["t"][0] > 33 and r["t"][2] > r["t"][1] and r["t"][3] < r["t"][2]
    for k in ("compressori", "rigenerazione", "adsorbita", "consumoEvaporativo"):
        assert val(pg, f'[data-riep="estate.{k}"]') == pytest.approx(r["r"][k]) and r["r"][k] > 0
    assert "rigenerazione" in leggi(pg, f"{riga(0)} .aria-trasformazioni-nota")
    scaricati = []
    pg.on("download", lambda d: scaricati.append(d))
    pg.click(f"{K}xlsx")
    pg.wait_for_timeout(600)
    msg = pg.locator("#aria-trasf-scarica .messaggio")
    assert not scaricati and "Foglio non preparato" in msg.inner_text() and "Ruota essiccante" in msg.inner_text()
    assert msg.locator("a[href='aria-progetto.html']").count() == 1
    senza_errori(pg)
    ctx.close()


def test_ventilatore_portate_e_csv(base, browser):  # noqa: F811
    ctx, pg = apri(browser, base)
    pg.click(f"{riga(3)} button[data-azione=perdite]")
    pg.wait_for_timeout(250)
    for c, v in (("filtri", "300"), ("batterie", "200"), ("recuperatore", "200"), ("canali", "300"), ("etaVent", "0,625"), ("etaMot", "0,8")):
        pg.fill(f"{riga(3)} input[data-perdita={c}]", v)
    pg.wait_for_timeout(300)
    # 5000 m³/h · 1000 Pa / (0,625·0,8) = 2,778 kW; SFP 2000 W/(m³/s)
    testo = leggi(pg, f"{riga(3)} .aria-trasformazioni-ventilatore-esito")
    assert "prevalenza 1.000 Pa" in testo and "2,78 kW" in testo and "SFP 2.000" in testo
    assert val(pg, '[data-riep="estate.ventilatori"]') == pytest.approx(2.7778, abs=1e-3) and leggi(pg, '[data-riep="estate.raggiungibile"]') == "SÌ"
    assert pg.is_disabled(f"{riga(3)} input[data-p='1']")
    # resta dopo la ricarica (l'indirizzo della simulazione si riscrive al più ogni 350 ms)
    pg.wait_for_timeout(700)
    pg.reload()
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA && window.EUGENIO_ARIA_PAGINA.clima()", timeout=20000)
    pg.wait_for_timeout(300)
    assert val(pg, '[data-riep="estate.elettricaVentilatori"]') == pytest.approx(2.7778, abs=1e-3)
    # portata nel punto e g/m³: coerenti con massa e volume specifico
    tr = 'table[data-stagione=estate] tr[data-riga="1"]'
    p = pg.evaluate("(() => { const o = window.EUGENIO_ARIA_PAGINA.risultati().estate.righe[1]; return [o.mdot, o.uscita.v, o.uscita.xg]; })()")
    assert val(pg, f"{tr} [data-k=m3h]") == pytest.approx(p[0] * 3600 * p[1]) and val(pg, f"{tr} [data-k=gm3]") == pytest.approx(p[2] / p[1])
    with pg.expect_download() as dl:
        pg.click(f"{K}csv")
    csv = Path(dl.value.path()).read_text(encoding="utf-8-sig")
    testata = next(x for x in csv.splitlines() if x.startswith("N;Tipo")).split(";")
    corpo = next(x for x in csv.splitlines() if x.startswith("2;Raffreddamento con deumidificazione")).split(";")
    ingresso = next(x for x in csv.splitlines() if x.startswith("0;Ingresso")).split(";")
    im, ig = testata.index("Portata nel punto [m³/h]"), testata.index("Umidità [g/m³]")
    assert float(corpo[im].replace(",", ".")) == pytest.approx(p[0] * 3600 * p[1], abs=0.1) and float(corpo[ig].replace(",", ".")) == pytest.approx(p[2] / p[1], abs=1e-3)
    assert float(ingresso[im].replace(",", ".")) == pytest.approx(5000, abs=0.1)
    assert "Ventilatore riga 4 dalle perdite di carico" in csv and "SFP 2000 W/(m³/s)" in csv
    # si torna a ΔT
    pg.click(f"{riga(3)} button[data-azione=perdite]")
    pg.wait_for_timeout(300)
    assert pg.input_value(f"{riga(3)} input[data-p='1']") == "0,7" and pg.locator('[data-riep="estate.elettricaVentilatori"]').count() == 0
    senza_errori(pg)
    ctx.close()


def test_batteria_impossibile_trattino(base, browser):  # noqa: F811
    """x di uscita che la batteria non può dare con quel BF (nessun ADP): riga con l'avviso e «—» con il motivo."""
    ctx, pg = apri(browser, base)
    pg.fill(f"{riga(1)} input[data-p='1']", "5")
    pg.fill(f"{riga(1)} input[data-p='2']", "0,9")
    pg.wait_for_timeout(300)
    assert "Dati batteria non validi" in leggi(pg, f"{riga(1)} .aria-trasformazioni-nota")
    assert leggi(pg, '[data-cifra="frigo"]') == "—" and "non calcolata" in pg.locator(".cifra").first.inner_text()
    senza_errori(pg)
    ctx.close()


def test_condizione_irreale(base, browser):  # noqa: F811
    ctx, pg = apri(browser, base)
    box = "[data-irreale=estate]"
    assert pg.locator(box).is_hidden()                                                 # valori dal clima: nessun avviso
    scrivi(pg, f"{K}estate-ure", "99")
    c = pg.evaluate("window.EUGENIO_ARIA_PAGINA.configurazione().estate.esterno")
    atteso = pg.evaluate("(c) => window.EUGENIO_CLIMA_ARIA.avvisoPlausibile(window.EUGENIO_ARIA_PAGINA.scelta.serieReale(), c.t, c.ur)", c)
    assert atteso and leggi(pg, box) == atteso
    pg.click("#aria-trasf-estate .aria-trasformazioni-collegamento")
    pg.wait_for_timeout(300)
    assert pg.locator(box).is_hidden()
    pg.evaluate("window.EUGENIO_CLIMA_ARIA = undefined")                               # modulo assente: la pagina va avanti
    scrivi(pg, f"{K}estate-ure", "98")
    assert pg.locator(box).is_hidden() and val(pg, '[data-riep="estate.frigoTotale"]') > 0
    senza_errori(pg)
    ctx.close()


def test_anno_tipo_cambia_solo_la_nuvola(base, browser):  # noqa: F811
    ctx, pg = apri(browser, base)
    A = "window.EUGENIO_ARIA_PAGINA"
    prima = pg.evaluate(f"{A}.configurazione()")
    pg.check(f"{K}nuvola")
    pg.evaluate(f"{A}.scelta.annoTipo(true)")
    pg.wait_for_function(f"{A}.scelta.serie() && {A}.scelta.serie().annoTipo", timeout=20000)
    pg.wait_for_timeout(400)
    assert pg.evaluate(f"{A}.configurazione()") == prima                               # progetto sugli anni reali
    assert pg.evaluate(f"{A}.scelta.serieReale().annoTipo") is None
    assert "ore dell'anno tipo" in leggi(pg, "#diagramma-aria .aria-legenda") and "ore della serie" not in leggi(pg, "#diagramma-aria .aria-legenda")
    senza_errori(pg)
    ctx.close()


@pytest.mark.parametrize("modo", ["psicrometrico", "mollier"])
def test_diagramma_adatta_densita_scala(base, browser, modo):  # noqa: F811
    ctx, pg = apri(browser, base)
    pg.click(f"button[data-modo={modo}]")
    pg.wait_for_timeout(200)
    intera = pg.evaluate(f"{D}.svg({{ fascia: false }})")
    assert pg.evaluate(f"{D}.vista().intera") and "ρ " not in intera and "polo" not in intera and "dentro R" not in intera    # spente in partenza
    dentro = "#diagramma-aria .aria-diagramma-strumenti "
    pg.click(dentro + "[data-vista=adatta]")
    pg.check(dentro + "[data-vista=densita]")
    pg.check(dentro + "[data-vista=scala]")
    pg.wait_for_timeout(200)
    v = pg.evaluate(f"{D}.vista()")
    assert not v["intera"] and v["u1"] - v["u0"] < (60 if modo == "psicrometrico" else 30)
    # tutti i punti della sequenza dentro la vista
    assert pg.evaluate("""() => { const A = window.EUGENIO_ARIA_PAGINA, r = A.risultati(), D = A.diagramma, c = D.canvas;
      return [...r.estate.punti, ...r.inverno.punti].every((q) => { const [x, y] = D.pixel(q.t, q.x); return D.coordinate(x, y) !== null && x > 0 && y > 0 && x < c.clientWidth && y < c.clientHeight; }); }""")
    svg = pg.evaluate(f"{D}.svg()")
    scritta = "polo Δh/Δx [kJ/g]" if modo == "mollier" else "fuori Δh/Δx [kJ/g], dentro R"
    assert "ρ 1," in svg and scritta in svg and "densità dell'aria umida" in svg and "Fonte: EuGEnio" in svg and "NaN" not in svg
    grande = pg.evaluate(f"async () => (await {D}.png(1)).size")
    # riquadro ↗: stesso disegno e stessi comandi
    pg.click("#diagramma-aria .grafico-apri")
    pg.wait_for_timeout(400)
    q = pg.locator("dialog[open]")
    assert scritta in q.locator("svg[role=img]").inner_html() and q.locator("[data-vista=scala]").is_checked()
    q.locator("[data-vista=scala]").uncheck()
    pg.wait_for_timeout(300)
    assert scritta not in q.locator("svg[role=img]").inner_html() and not pg.is_checked(dentro + "[data-vista=scala]")
    q.locator("[data-vista=adatta]").click()
    pg.wait_for_timeout(300)
    assert pg.evaluate(f"{D}.vista().intera") and q.locator("[data-vista=adatta]").inner_text() == "Adatta ai punti"
    pg.keyboard.press("Escape")
    pg.uncheck(dentro + "[data-vista=densita]")
    assert pg.evaluate(f"{D}.svg({{ fascia: false }})") == intera                       # vista intera come prima
    assert pg.evaluate(f"async () => (await {D}.png(1)).size") != grande
    senza_errori(pg)
    ctx.close()


def test_scala_come_il_foglio(base, browser):  # noqa: F811
    """geometria del foglio Excel: goniometro (centro (0; 30), raggi 7 e 9) e scala di bordo con il polo (0; 20)."""
    ctx, pg = apri(browser, base)
    s = pg.evaluate("(() => { const G = window.EUGENIO_DIAGRAMMA_ARIA.geometriaScala; return { p: G('psicrometrico'), m: G('mollier') }; })()")
    assert s["p"]["centro"] == [0, 30] and s["m"]["centro"] == [0, 20]
    for o in s["p"]["R"]:
        if o["valore"] == 0:
            assert o["uv"] == pytest.approx([0, 23])
            continue
        i = 1.006 * (1 / o["valore"] - 1) / 2501 * 1000                                # formule delle celle D, E, F del foglio
        x = -abs(i) * 7 / math.sqrt(1 + i * i) + 30
        assert o["uv"] == pytest.approx([-7 if i == 0 else (x - 30) / i, x], abs=1e-9), o
    for o in s["p"]["q"]:
        i = 1.006 / (o["valore"] - 2.501)
        x = -abs(i) * 9 / math.sqrt(1 + i * i) + 30
        assert o["uv"] == pytest.approx([(x - 30) / i, x], abs=1e-9), o
    for o in s["m"]["q"]:
        p = (o["valore"] * 1000 - 2501) / 1006
        xb = 30 if -10 <= 20 + 30 * p <= 50 else (30 / p if p > 0 else -30 / p)
        assert o["uv"] == pytest.approx([xb, 20 + p * xb], abs=1e-9), o
    # retta con R = 0,5: Δh/Δx = 2501/(1 − R) circa 5 kJ/g, scritto sotto il diagramma
    pg.evaluate(f"{D}.svuota().retta('r', {{ t: 26, ur: 50 }}, {{ R: 0.5 }}, {{ etichetta: 'Prova' }}).scala(true)")
    assert "Prova 5,0" in leggi(pg, "#diagramma-aria .aria-legenda-curve") and "R 0,50" in leggi(pg, "#diagramma-aria .aria-legenda-curve")
    senza_errori(pg)
    ctx.close()


def test_collegamento_e_quota(base, browser):  # noqa: F811
    ctx, pg = apri(browser, base)
    pg.evaluate(f"{D}.adatta(true).scala(true)")
    pg.wait_for_timeout(1500)
    url = pg.evaluate("location.href")
    assert "adatta=1" in url and "scala=1" in url and "densita" not in url
    pg.goto(url)
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA && window.EUGENIO_ARIA_PAGINA.clima()", timeout=20000)
    assert pg.evaluate(f"[{D}.adatta(), {D}.scala(), {D}.densita()]") == [True, True, False]
    # componente per le altre pagine aria
    pg.evaluate("""() => { const b = document.createElement('div'); b.id = 'prova-quota'; document.querySelector('#aria-trasf-opzioni').after(b);
      window.Q = window.EUGENIO_DIAGRAMMA_ARIA.campoQuota(b, { quotaSerie: () => 262, pressioneSerie: () => 98183, su: (s) => { window.ULTIMO = s; window.EUGENIO_ARIA_PAGINA.diagramma.pressione(s.p); } }); }""")
    assert pg.evaluate("Q.pressione()") == 98183 and "altitudine del comune (262 m)" in leggi(pg, "#prova-quota .aiuto")
    pg.fill("#prova-quota [data-quota=quota]", "1.816")
    assert pg.evaluate("ULTIMO.p") == pytest.approx(101325 * (1 - 2.25577e-5 * 1816) ** 5.2559) and pg.evaluate(f"{D}.pressione()") == pg.evaluate("ULTIMO.p")
    pg.fill("#prova-quota [data-quota=pressione]", "95000")
    assert pg.evaluate("ULTIMO") == {"p": 95000, "quota": 1816, "manuale": True}
    pg.fill("#prova-quota [data-quota=pressione]", "5")
    assert pg.evaluate("Q.pressione()") == 95000 and "fuori dal campo" in leggi(pg, "#prova-quota .aiuto")
    pg.click("#prova-quota button")
    assert pg.evaluate("ULTIMO") == {"p": 98183, "quota": 262, "manuale": False}
    senza_errori(pg)
    ctx.close()
