"""Pagine «Ombre e percorso del sole», «Sole e irradiazione su tetti e facciate» e «Producibilità con le ombre» (26/12/2026) nel
browser, sulla demo sintetica e su un archivio di prova; rotte /api simulate, nessuna rete. Si salta senza Playwright, Chromium
o WebGL 2. Le schermate vanno in /tmp/fv3d_prove se la cartella c'è."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

from test_mappe_browser import attendi, base, browser  # noqa: F401

FOTO = Path("/tmp/fv3d_prove")
EE, S = "window.EUGENIO_EDIFICIO3D", "window.EUGENIO_EDIFICIO3D.stato"


def _clima(tipo: bool) -> dict:
    """Anno sintetico (sole a campana, più alto d'estate), nei due formati del server: ora d'inizio in UTC+1 (anno tipo) o
    ora che finisce in UTC (anno reale). Stesso meteo: i due risultati devono coincidere."""
    ghi, t = [], []
    for i in range(8760):
        g, ora = i // 24, i % 24 + 0.5                                     # ora solare italiana, metà dell'ora
        dec = math.radians(-23.45 * math.cos(2 * math.pi * (g + 10) / 365))
        h = math.radians(15 * (ora - 12 - 0.16))
        cz = math.sin(math.radians(44.05)) * math.sin(dec) + math.cos(math.radians(44.05)) * math.cos(dec) * math.cos(h)
        ghi.append(round(max(0, 780 * cz), 1))
        t.append(round(14 - 10 * math.cos(2 * math.pi * (g - 20) / 365) + 4 * math.sin(2 * math.pi * (ora - 9) / 24), 1))
    d = {"istat": "099014", "comune": "Rimini", "passo_ore": 1, "ghi": ghi, "dhi": [round(0.4 * x, 1) for x in ghi], "t": t, "vento": [8.0] * 8760, "fonte": "prova"}
    if tipo:
        return {**d, "anno": "tipo", "periodo": "2016-2025", "inizio": "2025-01-01T00:00:00+01:00", "riferimento": "inizio", "tempo": "solare"}
    return {**d, "anno": 2025, "inizio": "2025-01-01T00:00:00+00:00", "ore_mancanti": 0}


def _apri(browser, url, larghezza=1440, altezza=900, tema=None, tipo_ok=True, pvgis=None):
    ctx = browser.new_context(viewport={"width": larghezza, "height": altezza}, locale="it-IT", timezone_id="Europe/Rome", accept_downloads=True)
    if tema:
        ctx.add_init_script(f"localStorage.setItem('tema', '{tema}')")
    pg = ctx.new_page()
    pg.errori, pg.chieste = [], []
    pg.on("pageerror", lambda e: pg.errori.append(f"{e} {e.stack}"[:600]))

    def api(r):
        u, q = r.request.url, r.request
        pg.chieste.append((u, q.post_data if q.method == "POST" else None))
        if "/api/anno-tipo/" in u:
            return r.fulfill(json=_clima(True)) if tipo_ok else r.fulfill(status=503, json={"detail": "x"})
        if "/api/edifici/clima-orario/" in u:
            return r.fulfill(json=_clima(False))
        if "/api/edifici/orizzonte" in u:
            return r.fulfill(json={"angoli": [6 if 48 <= k <= 56 else 0 for k in range(72)], "quota_dem": 5, "raggio_km": 25, "fonte": "prova"})
        if "/api/edifici/pvgis" in u and pvgis:
            return pvgis(r)
        return r.fulfill(status=404, body="{}")

    pg.route(lambda u: not u.startswith("http://127.0.0.1"), lambda r: r.abort())
    pg.route("**/api/**", api)
    pg.route(re.compile(r"^http://127\.0\.0\.1:\d+/edifici3d/"), lambda r: r.fulfill(status=404, body="{}"))
    pg.goto(url)
    if not pg.evaluate("!!document.createElement('canvas').getContext('webgl2')"):
        ctx.close()
        pytest.skip("WebGL 2 non disponibile")
    attendi(pg, f"window.EUGENIO_EDIFICIO3D && {S}.pronto && {S}.mappa", 30000)
    pg.wait_for_selector("html[data-collegamento-pronto]", state="attached", timeout=30000)
    return ctx, pg


def _demo(pg):
    pg.evaluate(f"(() => {{ const c = {S}.indice.centro; {EE}.scegli2d('E-DEMO', c[0], c[1]); }})()")
    pg.evaluate("document.getElementById('genera-3d').click()")
    attendi(pg, f"{S}.in3d && {S}.corpi.length === 3 && window.EUGENIO_VISTA3D.info().attiva", 30000)


def _tetto(pg, corpo, gradi):
    """Tetto a falde dato con la tegola, come farebbe il clic sulla mappa."""
    pg.fill("#inclinazione-tetti", str(gradi))
    pg.dispatch_event("#inclinazione-tetti", "change")
    pg.evaluate(f"""(async () => {{ const c = {S}.corpi.find((x) => x.id === '{corpo}'), ll = {S}.proj.indietro(window.EUGENIO_EDIFICI.centroide(c.ring)); {S}.mappa.jumpTo({{ pitch: 0, bearing: 0 }});
      await new Promise((r) => setTimeout(r, 400)); await {EE}.cliccaTegola({{ lngLat: {{ lng: ll[0], lat: ll[1] }}, point: {S}.mappa.project(ll) }}); }})()""")


def _numero(t):
    return float(t.replace("−", "-").replace("%", "").replace(".", "").replace(",", ".").strip())


def _righe(pg, sel):
    return pg.evaluate(f"[...document.querySelectorAll('{sel} tbody tr')].map((r) => [...r.cells].map((c) => ((c.querySelector('span') || c).childNodes[0] || c).textContent.trim()))")


def _foto(pg, nome):
    if FOTO.is_dir():
        pg.screenshot(path=str(FOTO / nome), full_page=False)


# ------------------------------------------------------------------ passi e tetti
@pytest.mark.parametrize("pagina, passi", [
    ("fv-ombre.html", ["Cerca l'edificio", "Livelli della mappa", "Edificio", "Ombre di un giorno", "Percorso del sole in un punto", "Quanto tolgono le ombre ai tetti", "Ombre per la relazione",
                       "Tetti: controlla e correggi", "Corpi e altezze", "Report"]),
    ("fv-irradiazione.html", ["Cerca l'edificio", "Livelli della mappa", "Edificio", "Sole su tetti e facciate", "Tetti: controlla e correggi", "Corpi e altezze", "Report"]),
    ("fv-producibilita.html", ["Cerca l'edificio", "Livelli della mappa", "Edificio", "Aree dei moduli", "Producibilità", "Tetti: controlla e correggi", "Corpi e altezze", "Stringhe e cavo",
                               "Impianto già acceso: misurato e calcolato", "Confronto con PVGIS", "Report"])])
def test_solo_i_passi_della_pagina(browser, base, pagina, passi):
    ctx, pg = _apri(browser, base + pagina + "?archivio=demo")
    _demo(pg)
    visti = pg.evaluate("[...document.querySelectorAll('.pannello .passo')].filter((p) => p.offsetParent).map((p) => p.querySelector('h2').textContent.trim())")
    assert visti == [f"{i + 1}{x}" for i, x in enumerate(passi)], visti
    assert pg.locator("#orologio-mappa .orologio-quadrante").count() == 1
    assert pg.locator("#passo-obblighi").is_hidden() and pg.locator("#passo-consumi").is_hidden()
    assert not pg.errori, pg.errori
    ctx.close()


def test_tetti_correggibili_e_stessi_della_vista(browser, base):
    """Tegola: falde → piano → stima. Falda corretta nella tabella. Il calcolo usa le quote che disegna la vista three.js."""
    ctx, pg = _apri(browser, base + "fv-ombre.html?archivio=demo")
    _demo(pg)
    _tetto(pg, "C1", 30)
    c1 = f"{S}.corpi.find((x) => x.id === 'C1')"
    assert pg.evaluate(f"{c1}.fonteTetto") == "falde" and pg.evaluate(f"{c1}.falde.length") == 2
    # stesse quote in sole_calcoli.js e in vista3d.js, su ogni vertice delle falde
    scarto = pg.evaluate(f"""(() => {{ const c = {c1}, a = window.EUGENIO_VISTA3D._calcoli.faldeDi(c), b = window.EUGENIO_SOLE.faldeDi(c); let m = 0;
      a.forEach((f, k) => f.pts.forEach((p) => {{ m = Math.max(m, Math.abs(f.z(p) - window.EUGENIO_SOLE.quota(b[k].piano, p))); }})); return m; }})()""")
    assert scarto < 0.25, scarto
    i = pg.locator("#tabella-falde tbody tr").first.locator("input").first
    i.fill("40"); i.dispatch_event("change")
    assert pg.evaluate(f"{c1}.falde[0].pendenza") == 40 and pg.evaluate(f"{c1}.falde[0].fonte") == "falda corretta a mano"
    pg.click("#ripristina")
    _tetto(pg, "C1", 30)
    assert pg.evaluate(f"{c1}.fonteTetto") == "scelto-piano" and pg.evaluate(f"!{c1}.falde")
    _tetto(pg, "C1", 30)
    assert pg.evaluate(f"{c1}.fonteTetto") == "piano" and "valgono le stime" in pg.inner_text("#stato-tetti")
    assert pg.evaluate("localStorage.getItem('eugenio-tetti-piani-v1')") == "[]"
    assert not pg.errori, pg.errori
    ctx.close()


# ------------------------------------------------------------------ ombre
def test_ombre_percorso_ore_orizzonte_e_relazione(browser, base):
    ctx, pg = _apri(browser, base + "fv-ombre.html?archivio=demo&giorno=2026-06-21&ora=720")
    _demo(pg)
    pg.wait_for_selector("#tabella-ore tbody tr")
    assert pg.locator("#grafico-percorso svg[role=img] path").count() > 15 and pg.locator("#grafico-percorso .sole-ora").count() == 1
    r = _righe(pg, "#tabella-ore")
    assert r[0][0] == "21 giugno (scelto)" and r[3][0] == "21 giugno" and r[0][1:] == r[3][1:], r
    assert all(_numero(x[1]) <= _numero(x[2]) for x in r)
    # il sole del diagramma segue l'orologio
    x0 = pg.get_attribute("#grafico-percorso .sole-ora", "cx")
    pg.evaluate(f"{EE}.orologio.imposta({{ giorno: '2026-12-21', minuti: 600 }})")
    attendi(pg, f"document.querySelector('#grafico-percorso .sole-ora').getAttribute('cx') !== '{x0}'")
    attendi(pg, "document.querySelector('#tabella-ore tbody th').textContent.startsWith('21 dicembre')")
    # orizzonte a mano: un muro a 80° toglie quasi tutto; testo sbagliato = messaggio; ritorno al calcolato
    prima = _numero(_righe(pg, "#tabella-ore")[4][1])
    pg.evaluate("document.querySelector('.orizzonte-utente').open = true")
    pg.fill("#orizzonte-mano", "0:80, 180:80"); pg.dispatch_event("#orizzonte-mano", "change")
    attendi(pg, "document.querySelector('#tabella-ore tbody tr:last-child td').textContent === '0'")
    pg.fill("#orizzonte-mano", "sud alto"); pg.dispatch_event("#orizzonte-mano", "change")
    assert "azimut:altezza" in pg.inner_text("#messaggio-orizzonte")
    pg.click("#orizzonte-copia")
    pg.wait_for_timeout(400)
    assert abs(_numero(_righe(pg, "#tabella-ore")[4][1]) - prima) < 0.03 * prima
    pg.click("#orizzonte-togli")
    with pg.expect_download() as d:
        pg.click("#orizzonte-csv")
    righe = Path(d.value.path()).read_text(encoding="utf-8-sig").splitlines()
    assert righe[2].startswith("azimut_gradi;altezza_gradi") and len(righe) == 183
    # perdite, due estremi e ostacoli
    pg.click("#calcola-ombre")
    pg.wait_for_selector("#tabella-perdite tbody tr", timeout=60000)
    assert "anno tipo 2016–2025 di Rimini" in pg.inner_text("#messaggio-perdite")
    t = {x[0].split(" ·")[0]: x for x in _righe(pg, "#tabella-perdite")}
    assert _numero(t["C3"][3]) > -1.5                                         # la torre è più alta di tutto
    assert _numero(t["C2"][4]) < _numero(t["C2"][3]) < -5, t                  # C2 è all'ombra della torre; stringa unica peggio
    o = _righe(pg, "#tabella-relazione")
    assert any(x[0].startswith("C2") and x[1] == "corpo C3" for x in o), o
    assert "stesso edificio" in pg.inner_text("#tabella-relazione") and "altro edificio" in pg.inner_text("#tabella-relazione")
    rep = pg.evaluate(f"{EE}.corpoReport()")
    assert rep["titolo"] == "Ombre e percorso del sole" and rep["obblighi"] is None and rep["ombre_tetti"]["ostacoli"] and rep["percorso_sole"]["ore_anno"] > 0 and len(rep["immagini"]) == 2
    assert not pg.errori, pg.errori
    ctx.close()


def test_punto_sul_3d_e_nel_collegamento(browser, base):
    """Il clic in prospettiva prende il tetto o la facciata che si vede, non il terreno dietro."""
    ctx, pg = _apri(browser, base + "fv-ombre.html?archivio=demo")
    _demo(pg)
    pg.wait_for_timeout(800)
    # proiezione sullo schermo del centro del tetto della torre e di un punto a mezza facciata
    v = pg.evaluate(f"""(() => {{ const m = {S}.mappa, c = {S}.corpi.find((x) => x.id === 'C3'), q = window.EUGENIO_EDIFICI.centroide(c.ring), tr = m.transform, ll = tr.getCameraLngLat(), cam = {S}.proj.avanti([ll.lng, ll.lat]), H = tr.getCameraAltitude() - {S}.q0;
      const suolo = (x, y, z) => {{ const t = H / (H - z); return {S}.proj.indietro([cam[0] + (x - cam[0]) * t, cam[1] + (y - cam[1]) * t]); }};
      const f = (x, y, z) => {{ const l = suolo(x, y, z); return {{ lngLat: {{ lng: l[0], lat: l[1] }}, point: m.project(l) }}; }};
      const y0 = Math.min(...c.ring.map((p) => p[1])); return [f(q[0], q[1], c.gronda), f(q[0], y0, 16)]; }})()""")
    testi = []
    for e in v:
        pg.click("#scegli-punto")
        pg.evaluate(f"(e) => {S}.mappa.fire('click', e)", e)
        testi.append(pg.inner_text("#testo-punto"))
    assert "tetto del corpo C3" in testi[0] and "facciata del corpo C3 verso S" in testi[1], testi
    pg.wait_for_timeout(800)
    url = pg.evaluate("location.href")
    assert "punto=" in url
    ore = _righe(pg, "#tabella-ore")[4][1]
    ctx.close()
    ctx, pg = _apri(browser, url)
    attendi(pg, "document.querySelector('#testo-punto').textContent.startsWith('Punto dal collegamento')")
    pg.wait_for_selector("#tabella-ore tbody tr")
    pg.wait_for_timeout(500)
    assert abs(_numero(_righe(pg, "#tabella-ore")[4][1]) - _numero(ore)) <= 0.03 * _numero(ore)
    assert not pg.errori, pg.errori
    ctx.close()


# ------------------------------------------------------------------ irradiazione
def test_irradiazione_tabelle_scala_e_colori(browser, base):
    ctx, pg = _apri(browser, base + "fv-irradiazione.html?archivio=demo")
    _demo(pg)
    _tetto(pg, "C1", 30)
    pg.click("#calcola-sole")
    pg.wait_for_selector("#tabella-tetti tbody tr", timeout=90000)
    t = {x[0]: x for x in _righe(pg, "#tabella-tetti")}
    sud, nord = t["C1 · falda S1"], t["C1 · falda S2"]
    assert _numero(sud[2]) > 1.3 * _numero(nord[2]) and _numero(sud[4]) > 90 > _numero(nord[4]), t
    assert "Verso nord: C1 · falda S2" in pg.inner_text("#consiglio-sole")
    f = {x[0]: x for x in _righe(pg, "#tabella-facciate")}
    assert set(f) == {"N", "E", "S", "O"} and _numero(f["S"][2]) > _numero(f["E"][2]) > _numero(f["N"][2])
    assert all(0 < _numero(x[5]) <= 100 for x in f.values())
    # di partenza niente moduli sulle facciate; la quota si imposta nella pagina
    assert all(_numero(x[6]) == _numero(x[7]) == 0 for x in f.values()) and "niente moduli" in pg.inner_text("#nota-facciate")
    pg.fill("#quota-facciata", "40"); pg.dispatch_event("#quota-facciata", "change")
    attendi(pg, "document.querySelector('#nota-facciate').textContent === ''")
    assert all(_numero(x[7]) > 0 for x in _righe(pg, "#tabella-facciate"))
    # scala fissa: stesso colore per gli stessi kWh/m², qualunque edificio; tetti e facciate disegnati dalla vista three.js
    assert pg.evaluate("[0, 900, 1800, 2500].map(window.EUGENIO_SOLE_PAGINA.coloreScala)") == ["rgb(255,255,204)", "rgb(65,182,196)", "rgb(37,52,148)", "rgb(37,52,148)"]
    assert "1.800" in pg.inner_text("#scala-sole")
    attendi(pg, "window.EUGENIO_VISTA3D.info().sopra > 200")
    # kWp: dimezzando la potenza del modulo si dimezzano, senza rifare il sole
    kwp = _numero(sud[6])
    pg.fill("#modulo-w", "225"); pg.dispatch_event("#modulo-w", "change")
    assert abs(_numero({x[0]: x for x in _righe(pg, "#tabella-tetti")}["C1 · falda S1"][6]) - kwp / 2) < 0.1
    with pg.expect_download() as d:
        pg.click("#csv-sole")
    csv = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert csv.count("\ntetto;") == 4 and csv.count("\nfacciata;") > 100
    # un tetto corretto dopo il calcolo: si ricalcola, mai risultati vecchi
    _tetto(pg, "C1", 30)
    attendi(pg, "[...document.querySelectorAll('#tabella-tetti tbody th')].some((x) => x.textContent === 'C1 · tetto piano')", 60000)
    assert not pg.errori, pg.errori
    ctx.close()


def test_anno_tipo_e_anno_reale_stessa_convenzione(browser, base):
    """Stesso meteo nei due formati del server (ora d'inizio UTC+1, ora che finisce UTC): stesso risultato. Se l'anno tipo non
    risponde, l'anno reale e il messaggio che lo dice."""
    ctx, pg = _apri(browser, base + "fv-irradiazione.html?archivio=demo")
    _demo(pg)
    r = pg.evaluate("""(() => { const U = window.EUGENIO_SOLE_PAGINA, d = { ghi: [0, 0, 5], passo_ore: 1 };
      return [U.normalizza({ ...d, inizio: '2025-01-01T00:00:00+01:00', riferimento: 'inizio', anno: 'tipo', periodo: '2016-2025' }, 'tipo').inizio, U.normalizza({ ...d, inizio: '2025-01-01T00:00:00+00:00', anno: 2025 }, 'reale').inizio]; })()""")
    assert r == ["2025-01-01T00:00:00.000Z", "2025-01-01T00:00:00.000Z"]
    ctx.close()
    ctx, pg = _apri(browser, base + "fv-irradiazione.html?archivio=demo", tipo_ok=False)
    _demo(pg)
    pg.click("#calcola-sole")
    pg.wait_for_selector("#tabella-tetti tbody tr", timeout=90000)
    assert "anno tipo di questo comune ora non risponde: uso l'anno reale 2025" in pg.inner_text("#messaggio-sole")
    ctx.close()


# ------------------------------------------------------------------ producibilità
def _pvgis_finto(r):
    d = r.request.post_data_json
    return r.fulfill(json={"aree": [{"id": a["id"], "con_orizzonte": {"kwh_anno": a["kwp"] * 1200, "kwh_mensili": [a["kwp"] * 100] * 12, "banca_dati": "PVGIS-SARAH3", "anni": [2005, 2023]},
                                    "senza_orizzonte_utente": {"kwh_anno": a["kwp"] * 1250}} for a in d["aree"]], "nota": "Nota.", "fonte": "PVGIS"})


def test_producibilita_aree_risultati_e_passaggio(browser, base):
    ctx, pg = _apri(browser, base + "fv-producibilita.html?archivio=demo", pvgis=_pvgis_finto)
    _demo(pg)
    _tetto(pg, "C1", 35)
    pg.click("#aree-tutte")
    aree = pg.evaluate(f"{S}.aree.map((a) => [a.id, a.corpo, a.montaggio, a.inclinazione])")
    assert [a[0] for a in aree] == ["A1", "A2", "A3"] and aree[0][2:] == ["aderente", 35], aree
    # moduli contati sulla falda inclinata: a 35° il 22 % in più della pianta
    m2 = pg.evaluate(f"window.EUGENIO_EDIFICI.area({S}.aree[0].ring)")
    moduli = int(pg.locator("#tabella-fv tbody tr").first.locator("input").nth(2).input_value())
    assert moduli == int(m2 / math.cos(math.radians(35)) / (1.13 * 1.76)) and moduli > 1.2 * int(m2 / (1.13 * 1.76))
    # nomi mai ripetuti: tolta A1, la nuova è A4
    pg.locator("#tabella-fv button", has_text="Togli").first.click()
    pg.click("#aree-tutte")
    assert sorted(pg.evaluate(f"{S}.aree.map((a) => a.id)")) == ["A2", "A3", "A4"]
    pg.click("#calcola-fv")
    pg.wait_for_selector("#tabella-resa tbody tr", timeout=60000)
    r = {x[0]: x for x in _righe(pg, "#tabella-resa")}
    assert set(r) == {"A2", "A3", "A4", "Impianto"} and _numero(r["A4"][3]) > _numero(r["A2"][3])
    assert sum(_numero(r[k][2]) for k in ("A2", "A3", "A4")) == pytest.approx(_numero(r["Impianto"][2]), abs=2)
    assert all(55 < _numero(x[4]) < 86 for x in r.values()), r
    # taglio dell'inverter: zero senza limite, cresce con il rapporto
    tagli = pg.evaluate("window.EUGENIO_FV_PAGINA.F.r.taglio.map((x) => x.v)")
    assert tagli[0] == 0 and all(b >= a for a, b in zip(tagli, tagli[1:]))
    pg.fill("#inverter-kw", "40"); pg.dispatch_event("#inverter-kw", "change")
    assert "L'inverter da 40,0 kW" in pg.inner_text("#messaggio-fv") and _numero(_righe(pg, "#tabella-resa")[-1][2]) < _numero(r["Impianto"][2])
    # PVGIS: stesse perdite e stesso montaggio
    pg.click("#calcola-pvgis")
    pg.wait_for_selector("#pvgis tbody tr")
    chiesto = json.loads(next(b for u, b in pg.chieste if "pvgis" in u))
    assert {a["perdite"] for a in chiesto["aree"]} == {14} and {a["montaggio"] for a in chiesto["aree"]} == {"telai", "aderente"}
    # passaggio al calcolo in autoconsumo secondo il contratto (azimut 0 = sud)
    p = pg.evaluate("window.EUGENIO_FV_PAGINA.perAutoconsumo()")
    assert p["versione"] == 1 and p["comune"]["istat"] == "099014" and len(p["aree"]) == 3
    a4 = next(a for a in p["aree"] if a["id"] == "A4")
    assert abs(a4["azimut"]) < 10 and len(a4["ombre_mensili"]) == 12 and len(a4["orizzonti"]) == 9 and p["modulo"]["gamma"] == -0.29 and 43 < p["modulo"]["noct"] < 53      # area aderente: +10 °C, pesati sulla potenza
    u = pg.evaluate("window.EUGENIO_FV_PAGINA.indirizzoAutoconsumo(window.EUGENIO_FV_PAGINA.perAutoconsumo())")
    assert "gamma=-0.29" in u and "noct=" in u and "istat=099014" in u and "kwp=" not in u
    rep = pg.evaluate(f"{EE}.corpoReport()")
    assert rep["fv_impianto"]["inverter"] == 40 and len(rep["fv_impianto"]["mensile"]) == 12 and "misure" not in json.dumps(list(rep))
    # niente risultati vecchi: cambiano i lati del modulo e tutto si svuota
    pg.fill("#modulo-w", "400"); pg.dispatch_event("#modulo-w", "change")
    assert not _righe(pg, "#tabella-resa") and not _righe(pg, "#pvgis") and pg.locator("#grafico-fv svg[role=img]").count() == 0
    assert pg.is_disabled("#calcola-pvgis") and pg.is_disabled("#porta-autoconsumo")
    # le aree tornano dal collegamento
    pg.wait_for_timeout(600)
    url, prima = pg.evaluate("location.href"), pg.evaluate(f"{S}.aree.map((a) => [a.corpo, a.inclinazione, a.montaggio, Math.round(window.EUGENIO_EDIFICI.area(a.ring) / 5)])")
    pg.goto(url)
    attendi(pg, f"window.EUGENIO_EDIFICIO3D && {S}.pronto && {S}.aree.length === 3", 30000)
    assert pg.evaluate(f"{S}.aree.map((a) => [a.corpo, a.inclinazione, a.montaggio, Math.round(window.EUGENIO_EDIFICI.area(a.ring) / 5)])") == prima
    assert not pg.errori, pg.errori
    ctx.close()


def test_stringhe_cavo_e_misure_nel_browser(browser, base):
    ctx, pg = _apri(browser, base + "fv-producibilita.html?archivio=demo")
    _demo(pg)
    pg.click("#aree-tutte")
    pg.click("#calcola-fv")
    pg.wait_for_selector("#tabella-resa tbody tr", timeout=60000)
    r = pg.evaluate("window.EUGENIO_FV_PAGINA.calcolaStringa({ voc: 40, vmp: 33, beta: -0.25, gamma: -0.35, serie: 24, vdc: 1000, min: 200, max: 850, tmin: -10, tcalda: 70 })")
    assert r["vuoto"] == pytest.approx(40 * 1.0875 * 24) and r["ok"] == [False, False, True] and r["piu"] == 22 and r["meno"] == 8
    c = pg.evaluate("window.EUGENIO_FV_PAGINA.calcolaCavo({ kw: 100, m: 100, mm2: 95, tipo: 'cu', fasi: 3, cosfi: 1, ore: [100, 50, 0] })")
    assert c["I"] == pytest.approx(144.34, abs=0.01)
    assert c["caduta"] == pytest.approx(c["piena"]) == pytest.approx(100 * 1e5 * 0.01724 * 1.1965 * 100 / 95 / 400 ** 2, rel=1e-3)      # P·R/V²
    assert c["anno"] == pytest.approx(c["piena"] * (100 ** 2 + 50 ** 2) / 100 / 150, rel=1e-6)
    calcolati = pg.evaluate("window.EUGENIO_FV_PAGINA.F.r.impianto.mensile")
    n = len(pg.chieste)
    pg.fill("#misure", "\n".join(["mese;kWh"] + [f"2025-{m + 1:02d};{calcolati[m]:.0f}" for m in range(12)]))
    pg.click("#confronta-misure")
    pg.wait_for_selector("#tabella-misure tbody tr")
    assert "entro il 10 %" in pg.inner_text("#messaggio-misure") and len(_righe(pg, "#tabella-misure")) == 13
    # i kWh dell'utente non escono dal browser
    assert all(b is None and "clima-orario" in u for u, b in pg.chieste[n:]) and "misur" not in pg.evaluate("location.href")
    m = pg.evaluate("window.EUGENIO_FV_PAGINA.leggiMisure('mese;x\\n03/2025 1.240\\n2025-04;1.240,5\\n2025-13;4\\n2025-05\\t900')")
    assert m["mesi"] == {"2025-03": 1240, "2025-04": 1240.5, "2025-05": 900} and m["scartate"] == ["2025-13;4"]
    assert not pg.errori, pg.errori
    ctx.close()


def test_pvgis_in_manutenzione_e_vecchio_indirizzo(browser, base):
    ctx, pg = _apri(browser, base + "fv-pvgis.html?archivio=demo", pvgis=lambda r: r.fulfill(status=503, json={"detail": "PVGIS è in manutenzione: il confronto non è disponibile."}))
    assert "fv-producibilita.html?archivio=demo" in pg.url
    assert pg.url.endswith("#passo-pvgis") or "#" not in pg.url
    _demo(pg)
    pg.click("#aree-tutte")
    pg.click("#calcola-fv")
    pg.wait_for_selector("#tabella-resa tbody tr", timeout=60000)
    pg.click("#calcola-pvgis")
    attendi(pg, "document.getElementById('messaggio-pvgis').textContent.includes('in manutenzione')")
    assert "302" not in pg.inner_text("#messaggio-pvgis")
    assert not pg.errori, pg.errori
    ctx.close()


# ------------------------------------------------------------------ temi e telefono
@pytest.mark.parametrize("tema", ["dark", "light"])
@pytest.mark.parametrize("larghezza", [1440, 390])
@pytest.mark.parametrize("pagina, calcola, attesa", [("fv-ombre.html", "#calcola-ombre", "#tabella-perdite"), ("fv-irradiazione.html", "#calcola-sole", "#tabella-tetti"), ("fv-producibilita.html", "#calcola-fv", "#tabella-resa")])
def test_temi_e_telefono(browser, base, tema, larghezza, pagina, calcola, attesa):
    ctx, pg = _apri(browser, base + pagina + "?archivio=demo", larghezza, 900 if larghezza > 500 else 844, tema=tema)
    _demo(pg)
    if "producibilita" in pagina:
        pg.click("#aree-tutte")
    pg.click(calcola)
    pg.wait_for_selector(f"{attesa} tbody tr", timeout=90000)
    pg.wait_for_timeout(600)
    assert pg.evaluate("document.documentElement.scrollWidth") <= larghezza
    if larghezza < 500:       # la tabella dei risultati si legge senza scorrere di lato
        w = pg.evaluate(f"(() => {{ const e = document.querySelector('{attesa} .tabella-scorre'); return [e.scrollWidth, e.clientWidth]; }})()")
        assert w[0] <= w[1] + 1, w
    _foto(pg, f"{pagina[:-5]}_{tema}_{larghezza}.png")
    assert not pg.errori, pg.errori
    ctx.close()


# ------------------------------------------------------------------ tetti stimati dal rilievo (archivio di prova)
def test_tetti_dal_rilievo_e_volumi_dei_vicini(browser, base, tmp_path):
    """Stesso archivio di Modelli 3D (falde dal DSM, colmo DBTR, vicino in due pezzi con un volume tecnico): anche qui i tetti
    partono dalla stima, l'area prende pendenza e orientamento della falda e gli ostacoli sono i volumi che si vedono."""
    pytest.importorskip("shapely")
    from test_vista3d_browser import _apri as apri_archivio, _genera, _pronta
    ctx, pg, lon, lat = apri_archivio(browser, base, tmp_path, "fv-producibilita.html")
    _genera(pg, lon, lat, S, EE)
    _pronta(pg)
    t = pg.evaluate(f"Object.fromEntries([...{S}.corpi, ...{S}.vicini].map((c) => [c.id, c.fonteTetto]))")
    assert t["K1"] == "colmo" and t["K2"] == "dsm" and t["V1"] == "dsm-piano", t
    pg.click("#aree-tutte")
    a = pg.evaluate(f"{S}.aree.map((a) => [a.corpo, a.montaggio, a.inclinazione, a.orientamento])")
    k2 = next(x for x in a if x[0] == "K2")
    assert k2[1] == "aderente" and 9 <= k2[2] <= 12 and abs(k2[3] - 180) <= 3, a
    v = pg.evaluate(f"{EE}.ostacoliRelativi().filter((o) => o.corpo === 'V1').map((o) => [o.gronda, !!o.tecnico])")
    d = min(x[0] for x in v)                                                # quota del piede del vicino rispetto all'edificio
    assert sorted(round(x[0] - d, 3) for x in v) == [0, 6, 9] and sum(x[1] for x in v) == 1, v
    assert not pg.errori, pg.errori
    ctx.close()
