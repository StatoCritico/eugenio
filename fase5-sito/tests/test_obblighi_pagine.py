"""Pagine «Obbligo di rinnovabili (D.Lgs. 199/2021)» e «Dati per le certificazioni ambientali» (26/12/2026): superficie in pianta
(impronta.js), verifiche e testo (obbligo_verifica.js), rapporti (certificazioni_calcolo.js) con Node; le due pagine in Chromium, sulla
demo sintetica, con le rotte /api simulate. I valori attesi sono calcolati a mano dalle regole lette (vedi obbligo_fer.js)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_fv3d_browser import EE, S, _apri, _demo, _tetto
from test_mappe_browser import attendi, base, browser  # noqa: F401

SITO = Path(__file__).resolve().parents[1] / "sito"
NODE = shutil.which("node")
senza_node = pytest.mark.skipif(not NODE, reason="Node non disponibile")


def _node(codice: str, dati=None):
    testa = "const S = process.argv[1]; const D = JSON.parse(process.argv[2]); const I = require(S + '/impronta.js'), O = require(S + '/obbligo_fer.js'), V = require(S + '/obbligo_verifica.js'), C = require(S + '/certificazioni_calcolo.js');"
    r = subprocess.run([NODE, "-e", f"{testa} console.log(JSON.stringify((() => {{ {codice} }})()))", str(SITO), json.dumps(dati)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _q(x, y, a, b):
    return [[x, y], [x + a, y], [x + a, y + b], [x, y + b], [x, y]]


# ------------------------------------------------------------------ superficie S
@senza_node
def test_impronta_unione():
    casi = [([{"ring": _q(0, 0, 10, 10)}, {"ring": _q(0, 0, 10, 10)[::-1]}], 0, 100),                 # uno sopra l'altro, versi opposti
            ([{"ring": _q(0, 0, 10, 10)}, {"ring": _q(5, 0, 10, 10)}], 0, 150),                       # sovrapposti a metà
            ([{"ring": _q(0, 0, 10, 10)}, {"ring": _q(10, 0, 5, 10)}], 0, 150),                       # accostati
            ([{"ring": _q(0, 0, 10, 10), "buchi": [_q(3, 3, 4, 4)]}], 0, 84),                         # cortile
            ([{"ring": _q(0, 0, 10, 10), "buchi": [_q(3, 3, 4, 4)]}, {"ring": _q(3, 3, 2, 4)}], 0, 92),   # cortile coperto a metà
            ([{"ring": _q(0, 0, 10, 10)}], 1, 144), ([{"ring": _q(0, 0, 10, 10), "buchi": [_q(3, 3, 4, 4)]}], 1, 140), ([], 0, 0)]
    r = _node("return D.map(([c, a]) => I.superficie(c, { aggetto: a }));", [[c, a] for c, a, _ in casi])
    assert r == pytest.approx([x for *_, x in casi], abs=0.01)


@senza_node
def test_superficie_scelta_e_sporti():
    r = _node("return D.map((x) => V.superfici(x));", [
        {"sagoma": 100, "conAggetto": 144, "aggetto": 1, "regione": "03"}, {"sagoma": 100, "conAggetto": 144, "aggetto": 1, "regione": "08"},
        {"sagoma": 100, "conAggetto": 196, "aggetto": 2, "regione": "03"}, {"sagoma": 100, "conAggetto": 144, "aggetto": 1, "regione": "03", "mano": 90}, {}])
    assert [(x["nazionale"], x["regionale"]) for x in r[:4]] == [(100, 144), (100, None), (196, None), (90, None)] and r[4] is None
    assert "nostra lettura" in r[0]["note"][0] and r[3]["fonte"] == "scritta da te" and not r[3]["note"]
    # Lombardia, nuovo: Stato 100 × 0,05 = 5 kW, Regione 144 × 0,05 = 7,2 kW; vale la Regione
    o = _node("return O.calcola(D);", {"superficie": 100, "superficieRegionale": 144, "intervento": "nuovo", "regione": "03", "data": "2026-12-26"})
    assert (o["nazionale"]["kw"], o["regionale"]["kw"], o["kw"]) == (5, 7.2, 7.2) and "6437" in o["norma"]["nome"]


# ------------------------------------------------------------------ casi fatti a mano, dalle regole al testo
CASI = [
    # Toscana (solo Stato), 2024, ristrutturazione rilevante: 800 × 0,025 = 20 kW, quote 60/60; previsti 18 → mancano 2 kW = 5 moduli da 430 W
    (dict(superficie=800, intervento="rilevante", regione="09", data="2024-05-10"), 18, 20, (60, 60), 5, "0,025 · 800 = 20,0 kW"),
    # Toscana dal 3/8/2026, primo livello: 1.041 × 0,025 = 26,025 → 26,1 kW per eccesso, 40/40
    (dict(superficie=1041, intervento="primo", regione="09", data="2026-08-03"), 26.025, 26.025, (40, 40), 0, "0,025 · 1.041 = 26,1 kW"),
    # Emilia-Romagna, nuovo pubblico: 1.060 × 0,05 × 1,1 = 58,3 kW; 80 × 1,1 = 88 %
    (dict(superficie=1060, intervento="nuovo", regione="08", data="2026-12-26", pubblico=True), 60, 58.3, (88, 88), 0, "0,05 · 1.060 · 1,1 = 58,3 kW"),
    # Emilia-Romagna, titolo del 2/8/2026, nuovo con 12 alloggi e 150 m²: 7,5 kW con S, ma 1 kW per alloggio = 12 kW; 80 %
    (dict(superficie=150, intervento="nuovo", regione="08", data="2026-08-02", alloggi=12), 0, 12, (80, 80), 28, "è 12,0 kW"),
    # Lombardia, primo livello: 600 × 0,025 = 15 kW, 50/50
    (dict(superficie=600, intervento="primo", regione="03", data="2026-12-26"), 10, 15, (50, 50), 12, "0,025 · 600 = 15,0 kW"),
    # Lombardia 2027, centro dati nuovo: 5.000 × 0,08 = 400 kW, 65 %
    (dict(superficie=5000, intervento="nuovo", regione="03", data="2027-01-01", usoLombardo="centro_dati"), 400, 400, (65, 65), 0, "0,08 · 5.000 = 400,0 kW"),
    # condominio, impianto termico: 900 × 0,025 = 22,5 kW; 80 millesimi = 1,8 kW; 2 kW previsti coprono l'unità ma non l'edificio
    (dict(superficie=900, intervento="impianto", regione="03", data="2026-12-26", millesimi=80), 2, 22.5, (None, 15), 48, "80 millesimi, corrispondono 1,80 kW"),
    # D.Lgs. 28/2011, 2015: 650 / 65 = 10 kW, 50 e 35 %
    (dict(superficie=650, intervento="nuovo", regione="09", data="2015-03-01"), 10, 10, (50, 35), 0, "1/65 · 650 = 10,0 kW"),
]


@senza_node
@pytest.mark.parametrize("caso, previsti, kw, quote, moduli, frase", CASI)
def test_casi_a_mano(caso, previsti, kw, quote, moduli, frase):
    r = _node("""const o = O.calcola(D.caso), Su = V.superfici({ mano: D.caso.superficie }), p = V.potenza(o, { prevista: D.previsti, modulo_w: 430 });
      return { o, p, testo: V.testo(o, { comune: "Prova", S: Su, potenza: p }) };""", {"caso": caso, "previsti": previsti})
    o, p = r["o"], r["p"]
    assert o["kw"] == pytest.approx(kw) and (o["quote"]["acs"], o["quote"]["totale"]) == quote
    assert p["moduli"] == moduli and p["copre"] is (moduli == 0) and p["manca"] == pytest.approx(max(0, kw - previsti), abs=1e-6)
    assert frase in r["testo"], r["testo"]
    if "millesimi" in caso:
        assert p["quota"] == {"valore": 80, "dovuta": 1.8, "copre": True} and "copre la quota dell'unità" in r["testo"]


@senza_node
def test_nessun_obbligo_nel_testo():
    r = _node("const o = O.calcola(D); return [V.potenza(o, { prevista: 5 }), V.quote(o, {}), V.testo(o, { S: V.superfici({ mano: 500 }), potenza: V.potenza(o) })];",
              {"superficie": 500, "intervento": "secondo", "regione": "08", "data": "2024-01-10"})
    assert r[0]["dovuta"] is None and r[0]["copre"] is None and r[1]["righe"] == [] and "non risulta un obbligo" in r[2]


@senza_node
def test_quote_con_i_consumi():
    prova = "const o = O.calcola(D.caso); return V.quote(o, D.consumi, D.tele);"
    er = dict(superficie=1000, intervento="nuovo", regione="08", data="2026-12-26")
    c = {"acs": {"tot": 1000, "rin": 700}, "risc": {"tot": 3000, "rin": 2500}, "raff": {"tot": 1000, "rin": 900}}
    q = _node(prova, {"caso": er, "consumi": c, "tele": False})["righe"]                    # 70 % e 4.100/5.000 = 82 %
    assert [(x["chi"], x["dovuta"], round(x["raggiunta"], 6), x["ok"]) for x in q] == [("Stato", 60, 70, True), ("Stato", 60, 82, True), ("Emilia-Romagna", 80, 70, False), ("Emilia-Romagna", 80, 82, True)]
    assert all(x["ok"] is None for x in _node(prova, {"caso": er, "consumi": c, "tele": True})["righe"])
    # impianto termico: la quota complessiva non comprende l'acqua calda (300/2.000 = 15 %), in Emilia-Romagna c'è anche il 50 % dell'acqua calda
    c = {"acs": {"tot": 500, "rin": 100}, "risc": {"tot": 2000, "rin": 300}}
    q = _node(prova, {"caso": {**er, "intervento": "impianto"}, "consumi": c, "tele": False})["righe"]
    assert [(x["chi"], x["dovuta"], round(x["raggiunta"], 6), x["ok"]) for x in q] == [("Stato", 15, 15, True), ("Emilia-Romagna", 50, 20, False), ("Emilia-Romagna", 15, 15, True)]
    # senza riscaldamento e raffrescamento nessun esito; parte rinnovabile più grande del totale = errore
    q = _node(prova, {"caso": er, "consumi": {"acs": {"tot": 100, "rin": 90}}, "tele": False})["righe"]
    assert [x["ok"] for x in q] == [True, None, True, None]
    r = _node(prova, {"caso": er, "consumi": {"acs": {"tot": 100, "rin": 190}, "risc": {"rin": 5}}, "tele": False})
    assert len(r["errori"]) == 2 and all(x["ok"] is None for x in r["righe"])


@senza_node
def test_certificazioni_rapporti():
    d = {"produzione": 60000, "autoconsumo": 30000, "elettricita": 100000, "gas": 5000, "altro": 2376.25, "obiettivo_rinnovabile": 50, "fattore": 192.6, "fattore2": None,
         "orientamenti": [{"nome": "sud", "cielo": 80, "finestre": 100}, {"nome": "nord", "cielo": 40, "finestre": 20}], "pavimento": 1000, "obiettivo_luce": 15, "tetti": 1000, "moduli": 300,
         "materiali": [{"m2": 600, "riflettanza": 0.7}, {"m2": 400, "riflettanza": 0.3}, {"m2": 500, "riflettanza": ""}], "riflettanza_minima": 0.6, "gg_oggi": 2000, "gg_futuri": 1700, "t_oggi": 14, "t_futura": 15.5}
    r = _node("return C.calcola(D);", d)
    # gas: 5.000 × 8.190 kcal × 4,1868 / 3.600 = 47.623,75 kWh; totale 150.000 kWh
    assert r["rinnovabile"]["consumo_totale"] == pytest.approx(150000, abs=1.5) and r["rinnovabile"]["prodotta_elettrico"] == 60 and r["rinnovabile"]["prodotta_totale"] == pytest.approx(40, abs=0.01)
    assert r["rinnovabile"]["autoconsumata_elettrico"] == 30 and r["rinnovabile"]["autoconsumo"] == 50 and r["rinnovabile"]["confronto"] == "sopra"
    assert r["emissioni"] == {"evitata": pytest.approx(11.556), "evitata2": None}
    assert r["luce"]["rapporto"] == 12 and r["luce"]["confronto"] == "sotto" and r["luce"]["cielo"] == pytest.approx(8800 / 120)
    assert r["superfici"]["coperta"] == 30 and r["superfici"]["sopra"] == pytest.approx(40) and r["superfici"]["senza_valore"] == 500
    assert r["clima"] == {"gg": -15, "t": 1.5} and r["errori"] == []
    # consumo zero o mancante: nessun rapporto; senza valore dell'utente nessun confronto
    r = _node("return C.calcola(D);", {"produzione": 100, "elettricita": 0})
    assert r["rinnovabile"]["prodotta_elettrico"] is None and r["rinnovabile"]["prodotta_totale"] is None and r["rinnovabile"]["confronto"] is None
    assert len(_node("return C.calcola(D);", {"produzione": 100, "autoconsumo": 200, "elettricita": 150})["errori"]) == 2


def test_nessun_punteggio_e_marchio():
    s = (SITO / "fv-certificazioni.html").read_text(encoding="utf-8")
    main = s[s.index("<main"):s.index("</main>")]
    assert "LEED" not in re.search(r"<title>.*?</title>", s).group(0) + re.search(r"<h1>.*?</h1>", main).group(0)
    testo = re.sub(r'<ul class="stesso-gruppo">.*?</ul>', "", main, flags=re.S)
    assert len(re.findall(r"LEED(?!®)", testo)) == 0 and "marchio registrato" in testo and "non è affiliato" in testo
    assert not re.search(r"(?i)credit[oi] ottenut|punti ottenuti|prefattibilit", testo + (SITO / "fv_certificazioni.js").read_text(encoding="utf-8"))
    assert "ODbL" in testo and "SSP" in testo and "DBSN" in testo                       # difetti L1, L2, L6
    for p in ("edificio-consumi.html", "edificio-obblighi.html", "edificio-geometria.html"):   # L5
        assert f'href="{p}"' in testo


def test_vincoli_portano_alle_pagine():
    s = (SITO / "fv-vincoli.html").read_text(encoding="utf-8")
    p = re.search(r'<p class="aiuto" id="vincoli-obblighi">.*?</p>', s, re.S).group(0)
    assert 'href="fv-dlgs199.html"' in p and 'href="fv-certificazioni.html"' in p
    assert "accendi «Confini delle particelle catastali»" in s and "PDF o in Word" in s


# ------------------------------------------------------------------ pagine nel browser
PRONTA = "window.EUGENIO_DLGS199 && document.documentElement.hasAttribute('data-collegamento-pronto')"


def test_dlgs199_senza_edificio(browser, base):
    """Bastano comune e superficie: Milano, primo livello."""
    ctx, pg = _apri(browser, base + "fv-dlgs199.html?archivio=demo&comune=015146&s=600&titolo=2026-12-26&intervento=primo&previsto=10")
    attendi(pg, f"{PRONTA} && EUGENIO_DLGS199.F.r && EUGENIO_DLGS199.F.r.o.regione", 30000)
    assert pg.input_value("#comune-199") == "Milano (MI)" and "15,0 kW" in re.sub(r"\s+", " ", pg.inner_text("#cifre-fer"))
    t = pg.inner_text("#tabella-fer")
    assert "Lombardia" in t and "40 %" in t and "50 %" in t                             # Stato accanto alla Regione
    assert "Mancano 5,0 kW, circa 12 moduli" in pg.inner_text("#messaggio-verifica")
    assert "kwp=15" in pg.get_attribute("#verso-autoconsumo-fer", "href") and "istat=015146" in pg.get_attribute("#verso-autoconsumo-fer", "href")
    assert pg.is_hidden("#campo-uso-fer") and pg.is_hidden("#passo-fv")
    pg.fill("#titolo-199", "2027-01-02"); pg.select_option("#intervento-fer", "nuovo")
    assert pg.is_visible("#campo-uso-fer")
    pg.select_option("#uso-fer", "centro_dati")
    assert "48,0 kW" in re.sub(r"\s+", " ", pg.inner_text("#cifre-fer"))                                # 600 × 0,08
    pg.fill("#superficie-fer", "")
    assert "Scegli un edificio" in pg.inner_text("#tabella-fer") and pg.input_value("#testo-relazione") == ""
    assert not pg.errori, pg.errori
    ctx.close()


def test_dlgs199_edificio_tetti_e_conti(browser, base):
    ctx, pg = _apri(browser, base + "fv-dlgs199.html?archivio=demo&intervento=nuovo&pubblico=1&titolo=2026-12-26")
    assert "Scegli un edificio" in pg.inner_text("#tabella-fer")
    _demo(pg)
    attendi(pg, "EUGENIO_DLGS199.F.r && EUGENIO_DLGS199.F.luogo", 20000)
    r = pg.evaluate("(() => { const r = EUGENIO_DLGS199.F.r; return [r.sup.S.nazionale, r.o.kw, r.o.quote.totale, r.o.nazionale.quote.totale]; })()")
    assert r == [pytest.approx(1059.8, abs=0.1), pytest.approx(58.29, abs=0.01), 88, 65]
    # un corpo messo due volte non raddoppia la superficie
    assert pg.evaluate(f"EUGENIO_IMPRONTA.superficie([...{S}.corpi, {S}.corpi[0]])") == pytest.approx(1059.8, abs=0.1)
    # area su un tetto piano: potenza presa dai tetti e regola dei 30 cm; su un tetto a falde i telai non vanno
    pg.evaluate(f"""(() => {{ document.getElementById('aggiungi-fv').click(); const c = {S}.corpi[0], ll = {S}.proj.indietro(EUGENIO_EDIFICI.centroide(c.ring)); {S}.mappa.jumpTo({{ center: ll, zoom: 18, pitch: 0, bearing: 0 }}); }})()""")
    pg.wait_for_timeout(500)
    pg.evaluate(f"(() => {{ const m = {S}.mappa, ll = m.getCenter(); m.fire('click', {{ lngLat: ll, point: m.project(ll), originalEvent: new MouseEvent('click') }}); }})()")
    attendi(pg, f"{S}.aree.length === 1 && EUGENIO_DLGS199.F.r.aree.length === 1", 10000)
    kwp = pg.evaluate("EUGENIO_DLGS199.F.r.disegnata")
    assert kwp > 10 and "Potenza presa dalle aree sui tetti" in pg.inner_text("#messaggio-verifica") and "30 cm" in pg.inner_text("#avvisi-posa")
    assert pg.is_hidden("#tabella-fv tbody td:nth-child(9)")
    _tetto(pg, pg.evaluate(f"{S}.corpi[0].id"), 25)
    pg.evaluate(f"(() => {{ const a = {S}.aree[0]; a.montaggio = 'telai'; a.manuale = true; }})()")
    pg.dispatch_event("#modulo-w", "change")
    attendi(pg, "/devono essere aderenti/.test(document.querySelector('#avvisi-posa').textContent)", 10000)
    # conti arrivati da «Calcolo FV in autoconsumo»; un valore scritto a mano non si perde
    pg.fill("#eco-tir", "3.3")
    pg.evaluate("sessionStorage.setItem('eugenio-fv-risultati', JSON.stringify({ versione: 1, kwp: 58.3, van: -1200.4, tir: 2.1, pbt: null, lcoe: 0.1234 })); dispatchEvent(new Event('pageshow'))")
    assert [pg.input_value(f"#eco-{k}") for k in ("kwp", "van", "tir", "pbt", "lcoe")] == ["58.3", "-1200", "3.3", "", "0.123"]
    t = pg.input_value("#testo-relazione")
    assert "VAN -1.200 €, TIR 3,3 % e LCOE 0,123 €/kWh" in t and "non fissa una soglia" in t and "conviene" not in t
    c = pg.evaluate("EUGENIO_DLGS199.corpo()")
    assert [x["chi"] for x in c["regimi"]] == ["Stato", "Emilia-Romagna"] and all(x["indirizzo"].startswith("https://") for x in c["regimi"]) and c["aree"] and c["fonti"]
    # stessa potenza in Edifici › Obblighi di legge
    assert not pg.errori, pg.errori
    ctx.close()


def test_stessa_potenza_nelle_due_pagine(browser, base):
    ctx, pg = _apri(browser, base + "edificio-obblighi.html?archivio=demo&edificio=E-DEMO&intervento=nuovo&pubblico=1&titolo=2026-12-26")
    attendi(pg, f"({S}.obblighi || {{}}).kw != null", 30000)
    assert pg.evaluate(f"{S}.obblighi.kw") == pytest.approx(58.29, abs=0.01)
    # corpo ripetuto: prima la superficie si sommava due volte
    pg.evaluate(f"(() => {{ {S}.corpi.push({{ ...{S}.corpi[0], id: 'doppio' }}); document.getElementById('pubblico-199').dispatchEvent(new Event('change')); }})()")
    pg.wait_for_timeout(500)
    assert pg.evaluate(f"{S}.obblighi.superficie") == pytest.approx(1059.8, abs=0.1) and not pg.errori, pg.errori
    ctx.close()


def _apri_semplice(browser, url, larghezza=1280):
    ctx = browser.new_context(viewport={"width": larghezza, "height": 900}, locale="it-IT")
    pg = ctx.new_page(); pg.errori = []
    pg.on("pageerror", lambda e: pg.errori.append(str(e)))
    pg.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
    pg.goto(url)
    pg.wait_for_function("window.EUGENIO_SCHEDA_CERT && document.documentElement.hasAttribute('data-collegamento-pronto')")
    return ctx, pg


def test_certificazioni_nel_browser(browser, base):
    # dal vecchio indirizzo, con le scelte
    ctx, pg = _apri_semplice(browser, base + "fv-leed.html?da=producibilita&produzione=60000&elettricita=100000&sagome=osm&materiali=ghiaia~400~0.3", 390)
    assert "/fv-certificazioni.html" in pg.url and "60,0" in pg.inner_text("#cifre-rinnovabile")
    assert "il valore che hai scritto" not in pg.inner_text("#cifre-rinnovabile")          # nessun confronto senza il valore dell'utente
    righe = pg.evaluate("Object.fromEntries([...document.querySelectorAll('#tabella-stato tbody tr:not(.riga-tema)')].map((r) => [r.cells[0].textContent, [...r.cells].slice(1).map((c) => c.textContent)]))")
    assert righe["energia prodotta"][1:] == ["portato da Producibilità con le ombre", "EuGEnio, Producibilità con le ombre", "CC BY 4.0"]
    assert righe["consumo elettrico"][1:] == ["scritto a mano", "–", "dato dell'utente"] and righe["gradi giorno di oggi"][1] == "mancante"
    pg.fill("#obiettivo-rinnovabile", "70"); pg.fill("#produzione", "50000"); pg.fill("#tetti", "800")
    assert "sotto il valore che hai scritto: 70 %" in pg.inner_text("#cifre-rinnovabile")
    c = pg.evaluate("EUGENIO_SCHEDA_CERT.corpo()")
    d = {x["voce"]: x for t in c["temi"] for x in t["dati"]}
    assert c["odbl"] and d["superficie dei tetti"]["licenza"] == "ODbL 1.0" and d["energia prodotta"]["stato"] == "scritto a mano"
    pg.fill("#progetto-cert", "Scuola Rossi"); pg.click("#aggiungi-materiale"); pg.fill("#tabella-materiali tbody tr:nth-child(2) input[type=text]", "guaina"); pg.fill("#tabella-materiali tbody tr:nth-child(2) td:nth-child(2) input", "50")
    pg.wait_for_function("/guaina/.test(location.search)", timeout=5000)
    assert "Rossi" not in pg.url
    pg.reload(); pg.wait_for_function("window.EUGENIO_SCHEDA_CERT && EUGENIO_SCHEDA_CERT.F.materiali.length === 2")
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth") and not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("tema, larghezza", [("dark", 1440), ("light", 390)])
def test_dlgs199_temi_e_telefono(browser, base, tema, larghezza):
    ctx, pg = _apri(browser, base + "fv-dlgs199.html?archivio=demo&comune=099014&s=1060&intervento=nuovo&titolo=2026-12-26&previsto=30&millesimi=50&acs=100&acs_rin=90&risc=500&risc_rin=400", larghezza, 844, tema)
    attendi(pg, f"{PRONTA} && EUGENIO_DLGS199.F.r && EUGENIO_DLGS199.F.r.o.regione", 30000)
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth") and pg.locator("#grafico-verifica svg[role=img]").count() == 1
    assert pg.evaluate("(() => { const s = document.querySelector('#tabella-quote .tabella-scorre'); return s.scrollWidth <= s.clientWidth + 1; })()")   # l'esito si vede senza scorrere
    assert not pg.errori, pg.errori
    ctx.close()
