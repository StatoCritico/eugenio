"""Prove nel browser della vista 3D con three.js di Territorio › Modelli 3D (10/12/2026, decisioni di Paolo): livello
three.js solo in modelli3d.html e, dal 26/12/2026, nelle pagine del Fotovoltaico su ombre, irradiazione e producibilità (le
pagine di Edificio restano con le estrusioni di MapLibre e con la sezione «Coperture»), tetti solo stimati in Modelli 3D (falde dal DSM, colmo DBTR, piani), sagome divise in pezzi, casella
«Finestre (stima)» accesa in partenza e nel collegamento, niente finestre su capannoni e monumentali, finestre accese di
notte, clic e Maiuscolo + clic sui volumi, immagine scaricata con il livello. Rotte /api simulate, nessuna rete; si salta
senza Playwright o Chromium (o senza WebGL 2)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

from test_mappe_browser import (SITO, _archivio_tetti, _clic_su_corpo, _con_strati, _genera, _servi_archivio,  # noqa: E402,F401
                                _terreno_in_pendenza, attendi, base, browser, pagina, webgl)

S, EE, V = "window.EUGENIO_EDIFICIO3D.stato", "window.EUGENIO_EDIFICIO3D", "window.EUGENIO_VISTA3D"


def _archivio_vista3d(radice):
    """L'archivio di _archivio_tetti (E-K: K1 con il colmo DBTR, K2, K3 capannone; vicino V1) con, nel contesto, il tetto
    come lo dà la rotta del server (contratto del 10/12/2026, fase10 tetti_dsm.py): K2 «una_falda» del DSM (anello
    [lon, lat, z], z sopra il piede, da 8,5 m a sud a 10,5 m a nord, con tetto.gronda 8,5 m: la gronda del corpo, 9 m,
    trasla le falde di +0,5 m) e piani come oggetto; V1 «composto», diviso in due pezzi piani (gronda 6 e 12 m), con un
    volume tecnico sul pezzo alto; un corpo «M1» chiesa monumentale (DBSN edifc_mon = 01, piani n null) accanto a V1."""
    lon, lat = _archivio_tetti(radice)
    for p in (radice / "cc-by" / "er" / "prodotti" / "contesto").glob("*.json"):
        fc = json.loads(p.read_text(encoding="utf-8"))
        nuove = []
        for f in fc["features"]:
            pr, ring = f["properties"], f["geometry"]["coordinates"][0]
            ys = [q[1] for q in ring]
            if pr["id"] == "K2":
                y0, y1 = min(ys), max(ys)
                pr["tetto"] = {"forma": "una_falda", "gronda": 8.5, "colmo": 10.5, "fonte": "LiDAR RER", "anno": 2023, "qualita": "buona",
                               "falde": [{"anello": [[q[0], q[1], round(8.5 + 2 * (q[1] - y0) / (y1 - y0), 3)] for q in ring]}]}
                pr["piani"] = {"n": 3, "interpiano": 3.0, "piano_terra": 3.0, "fonte": "prova"}
            if pr["id"] == "K3":            # capannone a shed: due strisce che salgono verso nord, con il salto in mezzo
                xs = [q[0] for q in ring]
                x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
                ym = (y0 + y1) / 2
                pr["tetto"] = {"forma": "shed", "gronda": 8.0, "colmo": 10.0, "fonte": "LiDAR RER", "anno": 2023, "qualita": "buona",
                               "falde": [{"anello": [[x0, a, 8.0], [x1, a, 8.0], [x1, b, 10.0], [x0, b, 10.0], [x0, a, 8.0]]} for a, b in ((y0, ym), (ym, y1))]}
            if pr["id"] == "V1":
                xs = [q[0] for q in ring]
                x0, x1, xm, ya, yb = min(xs), max(xs), (min(xs) + max(xs)) / 2, min(ys), max(ys)
                xq, yq = xm + (x1 - xm) * 0.3, ya + (yb - ya) * 0.3
                vol = [[xq, yq], [xq + (x1 - xm) * 0.2, yq], [xq + (x1 - xm) * 0.2, yq + (yb - ya) * 0.2], [xq, yq + (yb - ya) * 0.2], [xq, yq]]
                pr["tetto"] = {"forma": "composto", "gronda": 9.0, "fonte": "LiDAR RER", "anno": 2023,
                               "pezzi": [{"forma": "piano", "gronda": 6.0, "anello": [[x0, ya], [xm, ya], [xm, yb], [x0, yb], [x0, ya]]},
                                         {"forma": "piano", "gronda": 12.0, "anello": [[xm, ya], [x1, ya], [x1, yb], [xm, yb], [xm, ya]],
                                          "volumi": [{"anello": vol, "base": 12.0, "alto": 15.0}]}]}
                dx = (x1 - x0) * 1.5
                m = json.loads(json.dumps(f))
                m["geometry"]["coordinates"] = [[[q[0] - dx, q[1]] for q in ring]]
                m["properties"].update({"id": "M1", "edificio": "E-M", "gronda": 14.0, "nome": "Chiesa di San Rocco", "edifc_mon": "01",
                                        "piani": {"n": None, "interpiano": None, "piano_terra": None, "fonte": "prova", "motivo": "luogo di culto"}})
                m["properties"].pop("tetto", None)
                nuove.append(m)
        fc["features"] += nuove
        p.write_text(json.dumps(fc), encoding="utf-8")
    return lon, lat


def _apri(browser, base, tmp_path, pagina_html="modelli3d.html", tema=None):
    lon, lat = _archivio_vista3d(tmp_path)
    ctx, pg = pagina(browser)
    if tema:
        ctx.add_init_script(f"localStorage.setItem('tema', '{tema}')")
    _con_strati(pg)
    pg.route(re.compile(r"^http://127\.0\.0\.1:\d+/edifici3d/"), _servi_archivio(tmp_path))
    pg.route("**/api/terreno/**", _terreno_in_pendenza(lat))
    pg.goto(base + pagina_html)
    webgl(pg)
    if not pg.evaluate("!!document.createElement('canvas').getContext('webgl2')"):
        pytest.skip("WebGL 2 non disponibile: three.js non parte")
    return ctx, pg, lon, lat


def _pronta(pg):
    attendi(pg, f"{V}.info().attiva && {V}.info().corpi > 0", 30000)


def test_vista_three_solo_in_modelli3d_e_tetti_stimati(browser, base, tmp_path):
    """La vista three.js si accende in Modelli 3D da vicino (zoom ≥ 15) e copre i corpi caricati: le loro estrusioni di
    MapLibre si nascondono; da lontano torna il fill-extrusion. Tetti: K2 dal DSM (fonte, anno, qualità), K1 dal colmo
    DBTR, gli altri piani; V1 in due pezzi; nota «Tetti: N stimati dal rilievo, M dal colmo DBTR, P piani»."""
    ctx, pg, lon, lat = _apri(browser, base, tmp_path)
    _genera(pg, lon, lat, S, EE)
    _pronta(pg)
    assert pg.evaluate("!!document.querySelector('script[src^=\"vista3d.js\"]')")
    t = pg.evaluate(f"Object.fromEntries([...{S}.corpi, ...{S}.vicini].map((c) => [c.id, [c.fonteTetto, c.tetto, (c.falde || []).length, c.gronda]]))")
    assert t["K1"][:3] == ["colmo", "capanna", 2], t
    assert t["K2"][:3] == ["dsm", "monofalda", 1] and t["K2"][3] == 9, t
    assert t["K3"][:3] == ["dsm", "capanna", 2] and t["V1"][0] == "dsm-piano" and t["V1"][3] == 9, t
    assert pg.evaluate(f"{S}.vicini.find((c) => c.id === 'V1').pezzi.map((q) => [q.gronda, q.volumi.length])") == [[6, 0], [12, 1]]
    assert abs(pg.evaluate(f"{S}.corpi.find((c) => c.id === 'K2').falde[0].basso") - 9.0) < 0.05     # traslata di +0,5 m
    falda = pg.evaluate(f"{S}.corpi.find((c) => c.id === 'K2').falde[0]")
    assert 9 < falda["pendenza"] < 12.5 and abs(falda["orientamento"] - 180) < 3, falda   # circa 2 m su 10–11 m, scende a sud
    assert "tetto a una falda, falde stimate dal DSM LiDAR RER, 2023, qualità buona" in pg.text_content("#tabella-corpi")
    assert "stimato dal colmo DBTR" in pg.text_content("#tabella-corpi") and "tetto shed, falde stimate dal DSM" in pg.text_content("#tabella-corpi")
    assert pg.text_content("#nota-tetti") == "Tetti: 2 con falde stimate dal rilievo, 1 piano (con volumi tecnici), 1 stimato dal colmo DBTR, 1 senza rilievo.", pg.text_content("#nota-tetti")
    # i corpi disegnati da three.js spariscono dalle estrusioni (filtro) e il livello per il clic è acceso
    filtro = json.dumps(pg.evaluate(f"{S}.mappa.getFilter('corpi')"))
    assert all(x in filtro for x in ("K1", "K2", "K3", "V1", "M1")), filtro
    assert pg.evaluate(f"{S}.mappa.getLayoutProperty('pick3d', 'visibility')") == "visible"
    assert pg.evaluate(f"{S}.mappa.getFilter('scelto')") is not None
    # da lontano: solo le estrusioni di MapLibre
    pg.evaluate(f"{S}.mappa.jumpTo({{ zoom: 14.5 }})")
    attendi(pg, f"!{V}.info().attiva")
    assert pg.evaluate(f"{S}.mappa.getFilter('scelto')") is None
    assert "V1" not in json.dumps(pg.evaluate(f"{S}.mappa.getFilter('corpi')")) and "M1" not in json.dumps(pg.evaluate(f"{S}.mappa.getFilter('corpi')"))
    pg.evaluate(f"{S}.mappa.jumpTo({{ zoom: 17.5 }})")
    attendi(pg, f"{V}.info().attiva")
    # immagine e report dicono tetti e finestre
    righe = " ".join(pg.evaluate(f"{EE}.opzioniImmagine().righe"))
    assert "Tetti: 2 con falde stimate dal rilievo, 1 piano (con volumi tecnici), 1 stimato dal colmo DBTR, 1 senza rilievo." in righe and "Finestre ipotetiche: 1/8 della superficie in pianta" in righe, righe
    rep = pg.evaluate(f"{EE}.corpoReport()")
    assert rep["tetti"]["conteggi"]["colmo"] == 1 and rep["tetti"]["conteggi"]["dsm"] == 2 and rep["tetti"]["finestre"]
    # piani per pezzo e volumi tecnici nella geometria; K2 con i piani dati (3)
    assert pg.evaluate(f"{V}._calcoli.pianiDi({S}.corpi.find((c) => c.id === 'K2')).n") == 3
    # (10/12/2026 sera) contorni delle falde: colmi, displuvi e gronde come linee, leggibili anche dall'alto
    assert pg.evaluate(f"{V}.info().contorni") >= 8
    assert not pg.errori, pg.errori
    ctx.close()


def test_coperture_assente_in_modelli3d_presente_in_edificio(browser, base):
    """La sezione «Coperture» (tegola, Inclinazione, Reset piani, Esporta e Importa tetti) non c'è più in Modelli 3D e resta
    nelle pagine Edificio, che non caricano vista3d.js né three.js; passi rinumerati."""
    ctx, pg = pagina(browser)
    pg.goto(base + "modelli3d.html")
    attendi(pg, "window.EUGENIO_EDIFICIO3D && !!window.EUGENIO_EDIFICIO3D.stato.mappa", 30000)
    for x in ("#passo-coperture", "#tegola", "#inclinazione-tetti", "#reset-piani", "#esporta-tetti", "#importa-tetti"):
        assert pg.locator(x).count() == 0, x
    passi = pg.evaluate("[...document.querySelectorAll('.pannello .passo')].map((p) => p.querySelector('h2').textContent.trim())")
    assert passi[:4] == ["1Cerca l'edificio", "2Livelli della mappa", "3Edificio", "4Corpi"], passi
    assert pg.is_checked("#strato-finestre") and "Finestre (stima)" in pg.text_content("#livelli-mappa")
    for nome in ("edificio-geometria.html", "edificio-consumi.html"):
        pg.goto(base + nome)
        attendi(pg, "window.EUGENIO_EDIFICIO3D && !!window.EUGENIO_EDIFICIO3D.stato.mappa && !!document.getElementById('tegola').dataset.pronto", 30000)
        assert pg.locator("#passo-coperture #tegola").count() == 1
        assert pg.locator("#strato-finestre").count() == 0
        assert not pg.evaluate("!!window.EUGENIO_VISTA3D"), nome
        assert not pg.evaluate("performance.getEntriesByType('resource').some((r) => /vista3d|three/.test(r.name))"), nome
    assert not pg.errori, pg.errori
    ctx.close()


def test_html_vista3d_e_three_solo_in_modelli3d():
    """Solo modelli3d.html, le pagine del Fotovoltaico e quelle nuove di Edifici (tetti stimati ma correggibili) caricano vista3d.js."""
    fotovoltaico = {"fv-ombre.html", "fv-irradiazione.html", "fv-producibilita.html", "fv-dlgs199.html",
                    "edificio-fabbisogno.html", "edificio-involucro.html", "edificio-impianti.html", "edificio-ecobonus.html", "edificio-conto-termico.html"}   # (31/12/2026)
    for p in SITO.glob("*.html"):
        t = p.read_text(encoding="utf-8")
        if p.name == "modelli3d.html":
            assert 'src="vista3d.js' in t and 'data-vista3d="three"' in t and 'id="passo-coperture"' not in t
        elif p.name in fotovoltaico:
            assert 'src="vista3d.js' in t and 'data-vista3d="three"' in t and 'data-tetti="stimati"' in t and 'id="tegola"' in t
        else:
            assert "vista3d.js" not in t and "lib/three/" not in t, p.name
    assert (SITO / "lib" / "three" / "LICENSE").read_text(encoding="utf-8").startswith("The MIT License")
    assert "`three/`" in (SITO / "lib" / "README.md").read_text(encoding="utf-8")


def test_finestre_capannoni_monumentali_e_notte(browser, base, tmp_path):
    """Finestre sui soli corpi abitabili: niente sul capannone K3 e sulla chiesa M1 (DBSN edifc_mon = 01); casella
    «Finestre (stima)» accesa in partenza, nel collegamento e nella legenda; di notte (sole sotto −6°) le finestre si
    accendono: pixel caldi nell'immagine della mappa che di giorno non ci sono."""
    ctx, pg, lon, lat = _apri(browser, base, tmp_path)
    _genera(pg, lon, lat, S, EE)
    _pronta(pg)
    info = pg.evaluate(f"{V}.info()")
    assert "K3" in info["senzaFinestre"] and "M1" in info["senzaFinestre"], info
    assert {"K1", "K2", "V1"} <= set(info["conFinestre"]) and info["nFinestre"] > 20, info
    assert pg.is_checked("#strato-finestre") and not pg.is_hidden("#legenda-finestre")
    assert "Finestre ipotetiche: 1/8 della superficie in pianta per piano" in pg.text_content("#legenda-finestre")

    def caldi():
        pg.wait_for_timeout(700)
        return pg.evaluate("""(() => new Promise((ok) => { const m = window.EUGENIO_EDIFICIO3D.stato.mappa;
          m.once('render', () => { const c = m.getCanvas(), g = c.getContext('webgl2') || c.getContext('webgl');
            const w = g.drawingBufferWidth, h = g.drawingBufferHeight, px = new Uint8Array(w * h * 4);
            g.readPixels(0, 0, w, h, g.RGBA, g.UNSIGNED_BYTE, px); let n = 0;
            for (let i = 0; i < px.length; i += 4) if (px[i] > 200 && px[i + 1] > 130 && px[i + 1] < 235 && px[i + 2] < 150 && px[i] - px[i + 2] > 90) n++;
            ok(n); }); m.triggerRepaint(); }))()""")
    pg.evaluate(f"{S}.mappa.jumpTo({{ zoom: 18.5, pitch: 60, bearing: -25, elevation: {S}.q0 }})")
    pg.evaluate(f"{V}.impostaSole({{ azimut: 180, altezza: 30 }})")
    giorno = caldi()
    r = pg.evaluate(f"{V}.impostaSole({{ azimut: 300, altezza: -10 }})")
    assert r["notte"] == 1
    notte = caldi()
    assert notte > giorno + 30, (giorno, notte)
    assert pg.evaluate(f"{V}.impostaSole({{ azimut: 250, altezza: -4 }})")["notte"] == 0.5
    # casella spenta: niente finestre (neanche di notte) e via dalla legenda; nel collegamento finestre=0
    pg.evaluate(f"{V}.impostaSole({{ azimut: 300, altezza: -10 }})")
    pg.uncheck("#strato-finestre")
    assert pg.is_hidden("#legenda-finestre") and not pg.evaluate(f"{V}.info().finestre")
    spente = caldi()
    assert spente < notte / 3, (spente, notte)
    attendi(pg, "/[?&]finestre=0/.test(location.search)", 5000)
    # dal campo «Ora»: le 22 a dicembre sono notte
    pg.check("#strato-finestre")
    pg.evaluate("document.getElementById('giorno').value = '2026-12-10'; document.getElementById('ora').value = 22 * 60;"
                "document.getElementById('ora').dispatchEvent(new Event('input'))")
    assert pg.evaluate(f"{V}.info().notte") == 1
    assert not pg.errori, pg.errori
    ctx.close()


def test_clic_e_maiuscolo_clic_nella_vista_three(browser, base, tmp_path):
    """Con la vista three.js accesa il clic su un volume sceglie l'edificio e Maiuscolo + clic lo aggiunge (livello pick3d)."""
    ctx, pg, lon, lat = _apri(browser, base, tmp_path)
    _genera(pg, lon, lat, S, EE)
    _pronta(pg)
    pg.evaluate(f"""(() => {{ const c = {S}.vicini.find((x) => x.id === 'V1'); const ll = {S}.proj.indietro(window.EUGENIO_EDIFICI.centroide(c.ring));
        {S}.mappa.jumpTo({{ center: ll, pitch: 0, bearing: 0, elevation: {S}.q0 }}); }})()""")
    pg.wait_for_timeout(500)
    _clic_su_corpo(pg, S, "V1")
    attendi(pg, f"{S}.edificio === 'E-V' && /^Edificio E-V:/.test(document.getElementById('messaggio').textContent)", 20000)
    _pronta(pg)
    pg.wait_for_timeout(500)
    pg.evaluate(f"""(() => {{ const c = [...{S}.corpi, ...{S}.vicini].find((x) => x.id === 'K1');
        const ll = {S}.proj.indietro(window.EUGENIO_EDIFICI.centroide(c.ring));
        {S}.mappa.jumpTo({{ pitch: 0, bearing: 0 }});
        {S}.mappa.fire('click', {{ lngLat: {{ lng: ll[0], lat: ll[1] }}, point: {S}.mappa.project(ll), originalEvent: {{ shiftKey: true }} }}); }})()""")
    attendi(pg, f"{S}.edifici.length === 2 && {S}.edifici.includes('E-K')", 20000)
    assert not pg.errori, pg.errori
    ctx.close()


def test_immagine_scaricata_con_il_livello(browser, base, tmp_path):
    """Il PNG scaricato contiene i volumi di three.js (pixel nel colore dell'edificio scelto) e la riga delle finestre."""
    ctx, pg, lon, lat = _apri(browser, base, tmp_path)
    _genera(pg, lon, lat, S, EE)
    _pronta(pg)
    pg.evaluate(f"{S}.mappa.jumpTo({{ zoom: 18.3, pitch: 50, bearing: -20, elevation: {S}.q0 }})")
    pg.wait_for_timeout(1500)
    with pg.expect_download() as d:
        pg.evaluate("document.querySelector('#scarica-3d button[data-formato=\"png\"]').click()")
    dest = tmp_path / "vista.png"
    d.value.save_as(dest)
    from PIL import Image
    im = Image.open(dest).convert("RGB")
    prim = pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--primario').trim()")
    pr = tuple(int(prim.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) if prim.startswith("#") else (232, 98, 66)
    vicini = sum(1 for px in im.getdata() if all(abs(px[i] - pr[i] * k) < 40 for i in range(3) for k in (0.8,)))
    assert vicini > 300, vicini
    assert not pg.errori, pg.errori
    ctx.close()


@pytest.mark.parametrize("tema", ["dark", "light"])
def test_schermate_giorno_e_notte(browser, base, tmp_path, tema):
    """Schermate di controllo (giorno e notte, tema scuro e chiaro) in /tmp: nessun errore nella pagina."""
    ctx, pg, lon, lat = _apri(browser, base, tmp_path, tema=tema)
    _genera(pg, lon, lat, S, EE)
    _pronta(pg)
    pg.evaluate(f"{S}.mappa.jumpTo({{ zoom: 18.4, pitch: 60, bearing: -25, elevation: {S}.q0 }})")
    for nome, sole in (("giorno", "{ azimut: 200, altezza: 25 }"), ("notte", "{ azimut: 300, altezza: -12 }"),
                       ("dallalto", "{ azimut: 180, altezza: 60 }")):
        if nome == "dallalto":
            pg.evaluate(f"{S}.mappa.jumpTo({{ zoom: 17.6, pitch: 15, bearing: 0 }})")
        pg.evaluate(f"{V}.impostaSole({sole})")
        pg.wait_for_timeout(1200)
        pg.locator("#mappa3d").screenshot(path=str(Path("/tmp") / f"vista3d_{nome}_{tema}.png"))
    assert not pg.errori, pg.errori
    ctx.close()
