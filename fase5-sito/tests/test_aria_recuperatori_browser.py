"""Recuperatori e free cooling nel browser (Chromium, Playwright; 30/12/2026), con la serie sintetica (?prova=1): schede e
vecchio indirizzo, confronto, avviso sulla legionella, convenienza con e senza listini, regolamento, collegamento, e i file
Excel, ODS e PDF generati davvero dal servizio (fase 4) con la regola della citazione."""
from __future__ import annotations

import functools
import io
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
RADICE = Path(__file__).resolve().parents[2]
SITO = RADICE / "fase5-sito" / "sito"
TIPI = ["piastre", "sensibile", "entalpico", "batteria", "termo"]
FINTO = """window.EUGENIO_CHP_LISTINI = { proposte: async (o) => { window.chiesto = o; const c = { fonte: 'Fonte di prova', data: 'gennaio', nota: 'Nota.', unita: '€/kWh', offerta: 'x', titolo: 'Listino', predefinita: true };
  return [0.2, 0.3, 0.1].map((v, i) => ({ ...c, campo: 'PrezzoAcqF', indice: i, valore: v })).concat([{ ...c, campo: 'PGcald', unita: '€/Sm³', offerta: 'g', valore: 0.8 }]); } };"""


class Silenzioso(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silenzioso, directory=str(SITO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"Chromium non disponibile: {e}")
        yield b
        b.close()


def apri(browser, indirizzo, tema="scuro", larghezza=1366, listini=None):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    pg.route("**/chp_listini.js*", lambda r: r.fulfill(status=200, content_type="text/javascript", body=listini) if listini else r.fulfill(status=404, body=""))
    if tema == "chiaro":
        pg.add_init_script("localStorage.setItem('tema','light')")
    pg.goto(indirizzo)
    pg.wait_for_function("window.EUGENIO_RECUPERATORI_PAGINA && window.EUGENIO_ARIA_PAGINA.scelta.serie()", timeout=30000)
    pg.wait_for_timeout(600)
    return ctx, pg


def scrivi(pg, k, v):
    pg.evaluate("""([k, v]) => { const e = document.getElementById('rc-' + k); e.value = v; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); }""", [k, v])
    pg.wait_for_timeout(350)


def ris(pg):
    return pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.aggiorna()")


@pytest.mark.parametrize("tema,larghezza", [("scuro", 1366), ("chiaro", 375)])
def test_confronto_predefinito(base, browser, tema, larghezza):
    ctx, pg = apri(browser, base + "aria-recuperatori.html?prova=1", tema, larghezza)
    r = ris(pg)
    assert list(r["tipi"]) == TIPI and r["opzioni"]["V"] == 3000                      # 30 % di 10.000 m³/h
    q = r["tipi"]
    assert q["sensibile"]["kwhInverno"] > q["piastre"]["kwhInverno"] > q["batteria"]["kwhInverno"] > 0
    assert q["entalpico"]["oreUmidaSempre"] > q["entalpico"]["oreUmida"] and q["termo"]["kwhEl"] > q["piastre"]["kwhEl"]
    assert pg.locator("#rc-tabella-anno thead th").count() == 6 and pg.locator("#rc-tabella-mesi tbody tr").count() == 13
    assert pg.locator("#rc-grafico-anno svg.osservabile").count() == 1 and pg.locator("#rc-grafico-mesi svg.osservabile").count() == 1
    assert pg.is_hidden("#diagramma-aria") and pg.is_visible("#lato-recuperatori")
    # stesso ambiente della scheda Free cooling, un solo valore
    scrivi(pg, "invernoT", "22")
    assert pg.input_value("#fc-invernoT") == "22" and ris(pg)["opzioni"]["inverno"]["t"] == 22
    # piastre = numeri della scheda Free cooling a parità di dati (gruppo «Tutto il giorno, tutto l'anno»)
    scrivi(pg, "piastre_es", "70")
    a, b = ris(pg)["tipi"]["piastre"], pg.evaluate("window.EUGENIO_ARIA_PAGINA.risultati()[1]")
    for x, y in (("kwhInverno", "kwhInverno"), ("kwhEstate", "kwhEstate"), ("kwhEl", "kwhElettrici"), ("oreBrina", "oreBrina")):
        assert a[x] == pytest.approx(b[y], rel=1e-6), x
    # valore sbagliato: nessun risultato, non un numero calcolato con altro
    scrivi(pg, "piastre_dp", "abc")
    assert ris(pg) is None and "non va bene" in pg.inner_text("#rc-risultati") and pg.locator("#rc-tabella-anno").count() == 0
    for s in ("convenienza", "freecooling", "confronto"):
        pg.click(f"#scheda-{s}")
        pg.wait_for_timeout(250)
        assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza + 1, s
    assert not pg.errori, pg.errori
    ctx.close()


def test_vecchio_indirizzo_e_scheda_free_cooling(base, browser):
    ctx, pg = apri(browser, base + "aria-freecooling.html?prova=1&V=12000&epsS=0%2C80&diagramma=mollier")
    assert "aria-recuperatori.html?" in pg.url and "scheda=freecooling" in pg.url and "V=12000" in pg.url
    assert pg.get_attribute("#scheda-freecooling", "aria-selected") == "true" and pg.is_visible("#diagramma-aria canvas")
    assert pg.input_value("#fc-V") == "12000" and pg.input_value("#fc-epsS") == "0,80" and pg.is_visible("#fc-tabella-gruppi")
    assert pg.evaluate("window.EUGENIO_ARIA_PAGINA.diagramma.modo()") == "mollier"
    pg.click("#scheda-confronto")
    pg.wait_for_timeout(300)
    assert pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.risultati().opzioni.V") == 3600      # segue la portata del free cooling
    assert not pg.errori, pg.errori
    ctx.close()


def test_antigelo_portata_e_legionella(base, browser):
    ctx, pg = apri(browser, base + "aria-recuperatori.html?prova=1")
    a = ris(pg)
    scrivi(pg, "invernoUR", "60")
    scrivi(pg, "antigelo", "preriscaldo")
    scrivi(pg, "tpre", "5")
    b = ris(pg)
    assert b["tipi"]["piastre"]["kwhPre"] > 0 and "Energia del preriscaldo" in pg.inner_text("#rc-tabella-anno")
    pg.evaluate("document.querySelectorAll('.aria-rc-dettagli').forEach((d) => { d.open = true; })")
    pg.click("text=Uffici (8–18, lun–ven)")
    pg.wait_for_timeout(300)
    c = ris(pg)["comune"]
    assert 2500 < c["ore"] < 2700 and c["ventProfilo"] < 0.31 * c["ventPieno"] and a["comune"]["ventProfilo"] == pytest.approx(a["comune"]["ventPieno"])
    pg.click("text=Sempre accesa")
    # legionella: finché non si conferma il calcolo non cambia; niente finestre del browser
    pg.on("dialog", lambda d: pg.errori.append("finestra del browser"))
    pg.check("#rc-ev")
    pg.wait_for_timeout(300)
    assert "rischio legionella" in pg.inner_text("#rc-legionella") and "79/CSR" in pg.inner_text("#rc-legionella")
    assert ris(pg)["opzioni"]["evaporativo"]["attivo"] is False and pg.is_hidden("#rc-ev-campi")
    pg.click("#rc-ev-annulla")
    assert not pg.is_checked("#rc-ev") and pg.is_hidden("#rc-legionella")
    pg.check("#rc-ev")
    pg.click("#rc-ev-conferma")
    r = ris(pg)
    assert r["tipi"]["piastre"]["acqua"] > 0 and r["tipi"]["entalpico"]["acqua"] == 0 and pg.is_visible("#rc-ev-campi")
    assert "Acqua consumata" in pg.inner_text("#rc-tabella-anno")
    pg.uncheck("#rc-ev")
    pg.wait_for_timeout(300)
    pg.check("#rc-ev")
    assert pg.is_visible("#rc-ev-conferma")                                            # riattivando l'avviso torna
    assert not pg.errori, pg.errori
    ctx.close()


def test_convenienza_e_listini(base, browser):
    ctx, pg = apri(browser, base + "aria-recuperatori.html?prova=1&scheda=convenienza")
    assert pg.is_hidden("#rc-listini") and "il prezzo dell'elettricità" in pg.inner_text("#rc-euro")
    assert all(v["netto"] is None for v in pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.euro().e").values())
    scrivi(pg, "eu_ele", "0,25")
    scrivi(pg, "eu_gas", "0,9525")
    scrivi(pg, "eu_i_piastre", "5000")
    scrivi(pg, "eu_m_piastre", "100")
    e, q = pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.euro().e.piastre"), pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.risultati().tipi.piastre")
    netto = q["kwhInverno"] * 0.1 / 0.9 + q["kwhEstate"] * 0.25 / 3 - q["kwhEl"] * 0.25 - 100
    assert e["netto"] == pytest.approx(netto, rel=1e-9) and e["rientro"] == pytest.approx(5000 / netto) and e["van"] == pytest.approx(netto * 9.7122490 - 5000, rel=1e-6)
    assert pg.locator("#rc-grafico-euro svg.osservabile").count() == 1 and pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.euro().e.termo.van") is None
    ctx.close()
    ctx, pg = apri(browser, base + "aria-recuperatori.html?prova=1&scheda=convenienza", listini=FINTO)
    pg.click("#rc-riempi")
    pg.wait_for_function("document.getElementById('rc-eu_ele').value !== ''")
    f = pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.risultati().comune.fasce")
    assert float(pg.input_value("#rc-eu_ele").replace(",", ".")) == pytest.approx(0.2 * f[0] + 0.3 * f[1] + 0.1 * f[2], abs=6e-5)
    assert pg.input_value("#rc-eu_gas") == "0,8" and "Fonte di prova" in pg.inner_text("#rc-listini") and pg.evaluate("window.chiesto.regione")
    assert not pg.errori, pg.errori
    ctx.close()


def test_regolamento_e_collegamento(base, browser):
    ctx, pg = apri(browser, base + "aria-recuperatori.html?prova=1")
    for k, v in (("reg_V", "3600"), ("reg_eta", "80"), ("reg_by", "si"), ("reg_vel", "si"), ("reg_dpi", "300"), ("reg_ei", "55"), ("reg_dpe", "250"), ("reg_ee", "50")):
        scrivi(pg, k, v)
    assert pg.evaluate("window.EUGENIO_RECUPERATORI_PAGINA.regolamento().esito") == "ok" and "al più 1.160" in pg.inner_text("#rc-tabella-reg")
    scrivi(pg, "reg_eta", "72,9")
    assert "non è rispettato" in pg.inner_text("#rc-reg-esito")
    assert pg.locator('#rc-regolamento a[href="faq.html#efficienza-recuperatore"]').count() == 1
    scrivi(pg, "V", "8000")
    scrivi(pg, "tm_modo", "curva")
    scrivi(pg, "tm_curvai", "-10: 2,5\n5: 3,9")
    pg.evaluate("document.querySelectorAll('.aria-rc-dettagli').forEach((d) => { d.open = true; })")
    pg.click("text=Ridotta di notte")
    pg.wait_for_timeout(900)
    a, link = ris(pg), pg.input_value("#collegamento-indirizzo")
    assert "r_V=8000" in link and len(link) < 2000
    ctx.close()
    ctx, pg = apri(browser, link)
    pg.wait_for_timeout(1500)
    b = ris(pg)
    assert b["opzioni"] == a["opzioni"] and b["tipi"]["termo"]["kwhEl"] == pytest.approx(a["tipi"]["termo"]["kwhEl"])
    assert pg.input_value("#rc-reg_eta") == "72,9" and pg.input_value("#collegamento-indirizzo") == link
    assert not pg.errori, pg.errori
    ctx.close()


def test_excel_ods_pdf(base, browser, tmp_path):
    """I documenti di Confronto e Free cooling passano dal servizio vero; citazione in cima a ogni foglio e nel piè di stampa."""
    openpyxl = pytest.importorskip("openpyxl")
    pytest.importorskip("fpdf")
    pytest.importorskip("odf")
    sys.path.insert(0, str(RADICE / "fase4-server"))
    from servizio import report as S
    ctx, pg = apri(browser, base + "aria-recuperatori.html?prova=1")
    for k, v in (("eu_ele", "0,25"), ("eu_gas", "0,9"), ("eu_i_piastre", "5000"), ("reg_V", "3600")):
        scrivi(pg, k, v)
    pg.click("#scheda-convenienza")
    pg.wait_for_timeout(300)

    def servizio(r):
        f = r.request.url.split("formato=")[1]
        r.fulfill(status=200, body=S.genera(S.Documento.model_validate_json(r.request.post_data), f), headers={"Content-Type": S.FORMATI[f], "Content-Disposition": f'attachment; filename="prova.{f}"'})
    pg.route("**/api/report*", servizio)
    file = {}
    for dove, scheda in (("#rc-report-confronto", "confronto"), ("#fc-report", "freecooling")):
        pg.click(f"#scheda-{scheda}")
        pg.wait_for_timeout(300)
        for f in ("xlsx", "ods", "pdf"):
            with pg.expect_download(timeout=60000) as d:
                pg.click(f"{dove} button[data-formato={f}]")
            file[scheda, f] = Path(d.value.path()).read_bytes()
            assert len(file[scheda, f]) > 5000
            (tmp_path / f"{scheda}.{f}").write_bytes(file[scheda, f])
    for scheda, fogli in (("confronto", 10), ("freecooling", 3)):
        wb = openpyxl.load_workbook(io.BytesIO(file[scheda, "xlsx"]))
        assert len(wb.sheetnames) == fogli, wb.sheetnames
        for ws in wb:
            assert ws["A1"].value.startswith("Fonte: EuGEnio") and ws.oddFooter.left.text.startswith("Fonte: EuGEnio"), ws.title
        assert not any(ws._charts for ws in wb)
    wb = openpyxl.load_workbook(io.BytesIO(file["confronto", "xlsx"]))
    m = wb["Mesi Piastre"]
    assert m["A15"].value == "anno" and m["B15"].value == pytest.approx(sum(m[f"B{i}"].value for i in range(3, 15))) and m["B15"].value == pytest.approx(ris(pg)["tipi"]["piastre"]["kwhInverno"], rel=1e-6)
    with pg.expect_download() as d:
        pg.click("#scheda-confronto")
        pg.click("#rc-report-confronto-csv")
    t = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert t.count("anno;") >= 5 and "Dati sintetici di prova" in t and "CC BY 4.0" in t
    assert not pg.errori, json.dumps(pg.errori)
    ctx.close()


def test_anno_tipo_potenze_dagli_anni_reali(base, browser):
    """Ore ed energia dall'anno tipo; potenze di picco e condizioni di progetto restano quelle degli anni reali. Avviso sulle condizioni irreali."""
    ctx, pg = apri(browser, base + "aria-recuperatori.html?prova=1")
    fc = "window.EUGENIO_ARIA_PAGINA.risultati().map((r) => [r.kwhInverno, r.piccoInverno, r.piccoFcH, r.piccoEstate])"
    a, fa, pa = ris(pg), pg.evaluate(fc), pg.evaluate("window.EUGENIO_ARIA_PAGINA.progetto()")
    pg.evaluate("document.getElementById('aria-clima-tipo').click()")
    pg.wait_for_function("window.EUGENIO_ARIA_PAGINA.scelta.annoTipo() && window.EUGENIO_ARIA_PAGINA.scelta.serie().annoTipo", timeout=20000)
    pg.wait_for_timeout(700)
    b, fb, pb = ris(pg), pg.evaluate(fc), pg.evaluate("window.EUGENIO_ARIA_PAGINA.progetto()")
    for k in TIPI:
        assert b["tipi"][k]["piccoInverno"] == a["tipi"][k]["piccoInverno"] and b["tipi"][k]["piccoEstate"] == a["tipi"][k]["piccoEstate"], k
        assert b["tipi"][k]["kwhInverno"] != a["tipi"][k]["kwhInverno"]
    assert b["anni"] < 1.01 and pa == pb and [r[1:] for r in fa] == [r[1:] for r in fb] and fa[0][0] != fb[0][0]
    assert "anno tipo" in pg.inner_text("#rc-risultati")
    pg.click("#scheda-freecooling")
    pg.fill("#fc-prog-estT", "35")
    pg.fill("#fc-prog-estUR", "95")
    pg.wait_for_timeout(300)
    assert "irreale" in pg.inner_text("#aria-progetto")
    assert not pg.errori, pg.errori
    ctx.close()
