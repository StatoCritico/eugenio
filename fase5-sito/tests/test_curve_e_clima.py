"""Correzioni del 26/12/2026: curve di carico della skill load-curve nella CER e clima orario con ore mancanti.

I file di prova escono dallo script di elaborazione che sta nella skill pubblicata (strumenti/load-curve.zip, SKILL.md),
fatto girare su un archivio SINTETICO nel formato del portale: se la skill cambia formato, la prova se ne accorge.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parents[1]
SITO = QUI / "sito"
NODE = shutil.which("node")
POD = "IT001E00000001"
pytestmark = pytest.mark.skipif(not NODE, reason="Node non disponibile")


def node(codice: str, *argomenti) -> dict:
    testa = ("const E = require(process.argv[1] + '/edifici_calcoli.js'); globalThis.EUGENIO_EDIFICI = E;"
             "const F = require(process.argv[1] + '/cer_fv_calcolo.js'), fs = require('fs');")
    r = subprocess.run([NODE, "-e", testa + codice, str(SITO), *map(str, argomenti)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def kwh_quarto(g: date, k: int) -> float:
    """0,25 kWh a quarto d'ora di notte; 2 kWh dalle 12 alle 13 (l'ora 13 del portale)."""
    return 2.0 if k // 4 == 12 else 0.25


@pytest.fixture(scope="module")
def file_skill(tmp_path_factory):
    """CODICE_POD.csv, .xlsx e _15min.csv del 2025, prodotti dallo script della skill da un archivio mensile sintetico."""
    pytest.importorskip("openpyxl")
    base = tmp_path_factory.mktemp("pod")
    testo = zipfile.ZipFile(SITO / "strumenti" / "load-curve.zip").read("load-curve/SKILL.md").decode("utf-8")
    script = next(b for b in re.findall(r"```python\n(.*?)```", testo, re.S) if "def build_xlsx" in b)
    (base / "proc.py").write_text(script, encoding="utf-8")
    arch = base / "download" / POD
    arch.mkdir(parents=True)
    testa = "Giorno;" + ";".join(f"{i // 4:02d}:{i % 4 * 15:02d}-{(i + 1) // 4 % 24:02d}:{(i + 1) % 4 * 15:02d}" for i in range(96))
    g, mesi = date(2025, 1, 1), {}
    while g.year == 2025:
        v = [kwh_quarto(g, k) for k in range(96)]
        riga = lambda w: f'"{g:%d/%m/%Y}";' + ";".join('"' + f"{x:g}".replace(".", ",") + '"' for x in w) + ";"
        rr = mesi.setdefault(g.month, [])
        if g == date(2025, 3, 30):                      # ora legale: le 02-03 non esistono
            rr.append(riga(v[:8] + [0] * 4 + v[12:]))
        elif g == date(2025, 10, 26):                   # ora solare: due righe, le 02-03 due volte
            rr += [riga(v[:12] + [0] * 84), riga([0] * 8 + v[8:])]
        else:
            rr.append(riga(v))
        g += timedelta(days=1)
    for m, rr in mesi.items():
        (arch / f"curva_{POD}_2025-{m:02d}.csv").write_text("\n".join([testa, *rr]) + "\n", encoding="utf-8")
    # un quartorario già presente, scritto col punto decimale: le sue righe che restano passano alla virgola (31/12/2026)
    (base / "outputs").mkdir()
    (base / "outputs" / f"SEDE1_{POD}_15min.csv").write_text("\n".join([testa, "31/12/2024;" + ";".join(["17.915"] * 96)]) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, str(base / "proc.py"), f"SEDE1:{POD}"], check=True, env={**os.environ, "POD_DIR": str(base)}, capture_output=True)
    out = base / "outputs"
    q = out / f"SEDE1_{POD}_15min.csv"
    righe = q.read_text(encoding="utf-8").splitlines()
    assert righe[1] == "31/12/2024;" + ";".join(["17,915"] * 96) and not any("." in r for r in righe[1:])
    q.write_text("\n".join([righe[0], *righe[2:]]) + "\n", encoding="utf-8")
    # l'.xlsx passa da /api/converti: qui la stessa funzione del server
    sys.path.insert(0, str(QUI.parent / "fase4-server"))
    from servizio import tabelle
    (out / "convertito.csv").write_bytes(tabelle.in_csv((out / f"SEDE1_{POD}.xlsx").read_bytes()))
    return out


ATTESO = 365 * (23 * 1 + 8)            # 8.760 ore: 23 da 1 kWh e una da 8 kWh ogni giorno


def test_file_della_skill_load_curve(file_skill):
    o = node(r"""
      const d = process.argv[2], pod = process.argv[3], nome = `SEDE1_${pod}`;
      const T = (f) => fs.readFileSync(`${d}/${f}`, 'utf8');
      const file = [{ nome: nome + '.csv', testo: T(nome + '.csv') }, { nome: nome + '_15min.csv', testo: T(nome + '_15min.csv') },
        { nome: nome + '.xlsx', testo: T('convertito.csv'), decimalePunto: true }];
      const g = (f) => { const c = F.leggiCurve([f]), v = c.serie.get(pod) || [];
        return { ids: [...c.serie.keys()], alias: c.alias.get(pod), tot: v.reduce((a, b) => a + b, 0), cop: c.copertura.get(pod), passo: c.passoMinuti,
          formato: c.formato, anni: c.anni, h: [0, 11, 12, 13, 23].map((h) => v[F.slot(7, 1, h)]), mar: v[F.slot(3, 30, 2)], ott: v[F.slot(10, 26, 2)] }; };
      const insieme = F.leggiCurve(file);
      const perId = (id, pod) => { const c = F.collegaCurve(insieme, [{ id, pod }]); return [...c.serie.keys()].join() + ':' + Math.round(F.totale(c.serie.get(id) || [0])); };
      console.log(JSON.stringify({ uno: file.map(g), insieme: { n: insieme.serie.size, tot: F.totale(insieme.serie.get(pod)), avvisi: insieme.avvisi, formato: insieme.formato },
        legami: [perId('sede1'), perId(pod), perId(pod + '7'), perId('A1', pod), perId('altro')] }));""", file_skill, POD)
    for x, formato, passo in zip(o["uno"], ("orario", "giorno", "orario"), (60, 15, 60)):
        assert x["ids"] == [POD] and x["alias"] == ["SEDE1", f"SEDE1_{POD}"] and x["anni"] == [2025]
        assert x["tot"] == pytest.approx(ATTESO) and x["cop"] == 1 and x["formato"] == formato and x["passo"] == passo
        assert x["h"] == [1, 1, 8, 1, 1]                    # ORA 13 = 12:00-13:00
        assert x["mar"] == 0 and x["ott"] == 2             # cambi d'ora come li scrive la skill
    # gli stessi dati in tre file non si sommano
    assert o["insieme"]["n"] == 1 and o["insieme"]["tot"] == pytest.approx(ATTESO)
    assert "contate una volta sola" in o["insieme"]["avvisi"][0] and o["insieme"]["formato"] == "misto"
    # l'edificio si trova col codice, col POD (con o senza cifra di controllo) o con la colonna pod
    assert o["legami"] == [f"sede1:{ATTESO}", f"{POD}:{ATTESO}", f"{POD}7:{ATTESO}", f"A1:{ATTESO}", f"{POD}:0"]


def test_archivio_mensile_del_portale(file_skill):
    o = node(r"""
      const dir = `${process.argv[2]}/../download/${process.argv[3]}`;
      const c = F.leggiCurve(fs.readdirSync(dir).map((n) => ({ nome: n, testo: fs.readFileSync(`${dir}/${n}`, 'utf8') })));
      console.log(JSON.stringify({ ids: [...c.serie.keys()], tot: F.totale(c.serie.get(process.argv[3])), avvisi: c.avvisi }));""", file_skill, POD)
    assert o == {"ids": [POD], "tot": pytest.approx(ATTESO), "avvisi": []}


def test_data_e_ora_in_due_colonne_e_formati_di_prima():
    o = node(r"""
      const righe = (t, f) => [t, ...Array.from({ length: 48 }, (_, i) => f(1 + Math.floor(i / 24), i % 24))].join('\n');
      const v = (c, id) => [0, 1, 23].map((h) => c.serie.get(id)[h]);
      const a = F.leggiCurve(righe('data;ora;A;B', (g, h) => `0${g}/01/2025;${h};${h};2`));        // ore da 0 a 23, due edifici
      const b = F.leggiCurve(righe('pod;data;ora;kwh', (g, h) => `X;0${g}/01/2025;${h + 1};${h}`));   // ore da 1 a 24
      const c = F.leggiCurve(righe('data;ora;A', (g, h) => `0${g}/01/2025;${h}:00;${h}`));
      const d = F.leggiCurve(righe('data_ora;kWh', (g, h) => `0${g}/01/2025 ${h}:00;${h}`), { nome: 'Scuola.csv' });
      console.log(JSON.stringify({ a: v(a, 'A'), b: v(b, 'X'), c: v(c, 'A'), d: v(d, 'Scuola'), n: [a, b, c, d].map((x) => x.serie.size) }));""")
    assert o == {"a": [0, 1, 23], "b": [0, 1, 23], "c": [0, 1, 23], "d": [0, 1, 23], "n": [2, 1, 1, 1]}


def test_una_riga_al_giorno_senza_pod():
    """File del portale di e-distribuzione (ExportData_<mese>.csv): né POD né id nel file, a volte nemmeno nel nome."""
    o = node(r"""
      const testa = 'Giorno;' + Array.from({ length: 96 }, (_, i) => `${String(i >> 2).padStart(2, '0')}:${String(i % 4 * 15).padStart(2, '0')}-x`.replace('-x', '-' + `${String((i + 1 >> 2) % 24).padStart(2, '0')}:${String((i + 1) % 4 * 15).padStart(2, '0')}`)).join(';');
      const t = [testa, ...[1, 2, 3].map((g) => `"0${g}/10/2026";` + Array.from({ length: 96 }, (_, i) => `"0,${i < 4 ? 5 : 250}"`).join(';') + ';')].join('\\n');
      const r = (c) => { const [id, v] = [...c.serie][0]; return { n: c.serie.size, id, h: [v[F.slot(10, 1, 0)], v[F.slot(10, 1, 5)]], f: c.formato, a: c.avvisi.join() }; };
      const h24 = ['data;' + Array.from({ length: 24 }, (_, i) => `${i}:00`).join(';'), '01/10/2026;' + Array(24).fill('1').join(';')].join('\\n');
      console.log(JSON.stringify([r(F.leggiCurve(t)), r(F.leggiCurve(t, { nome: 'ExportData_ottobre.csv' })), r(F.leggiCurve(t, { nome: 'curva_IT001E00000001_2026-10.csv' })), r(F.leggiCurve(h24))]));""".replace("\\\\n", "\\n"))
    assert [(x["n"], x["id"], x["f"]) for x in o] == [(1, "curva", "giorno"), (1, "ExportData_ottobre", "giorno"), (1, POD, "giorno"), (1, "curva", "giorno")]
    assert o[0]["h"] == [2, 1] and o[3]["h"] == [1, 1]
    assert "non c'è il POD" in o[1]["a"] and o[2]["a"] == ""


def test_punto_decimale_o_migliaia():
    """«0.250» era letto 250; «1.234» da solo è ambiguo e lo decide il resto del file."""
    o = node(r"""
      const file = (v) => { const c = F.leggiCurve(['data_ora;A', ...v.map((x, i) => `01/01/2025 ${i}:00;${x}`)].join('\n')), s = c.serie.get('A'); return [...v.map((_, i) => s[i]), c.avvisi.length]; };
      globalThis.window = globalThis; require(process.argv[1] + '/tabelle.js');
      console.log(JSON.stringify({ uno: ['0.250', '1.234,5', '1234.5', '1.234', '-0.125', '1.234.567', '0,250'].map((x) => F.numero(x)),
        tab: ['0.250', '1.234,5', '1234.5', '1.234', '0,250'].map((x) => window.EUGENIO_TABELLE.numero(x)),
        file: [['0.250', '1.234'], ['1.234', '1234.5'], ['1.234', '0,5'], ['1.234', '1.234,5'], ['1.234', '1234'], ['1.234', '12.345'], ['1.234', '1.234.567'], ['1.234', '12'], ['1,234.5', '2.125']].map(file) }));""")
    assert o["uno"] == [0.25, 1234.5, 1234.5, 1234, -0.125, 1234567, 0.25] and o["tab"] == [0.25, 1234.5, 1234.5, 1234, 0.25]
    assert o["file"] == [[0.25, 1.234, 0], [1.234, 1234.5, 0], [1234, 0.5, 0], [1234, 1234.5, 0], [1.234, 1234, 0],
                         [1234, 12345, 1], [1234, 1234567, 0], [1234, 12, 1], [1234.5, 2.125, 0]]


def test_fuso_orario():
    o = node(r"""
      const h = (s) => { const d = F.dataOra(s); return d && [d.a, d.mese, d.g, d.h, d.min]; };
      const righe = ['data_ora;A']; const righeOff = ['data_ora;A'];
      for (let t = Date.UTC(2024, 11, 31, 23); t < Date.UTC(2025, 11, 31, 23); t += 36e5) righe.push(`${new Date(t).toISOString()};1`);
      const c = F.leggiCurve(righe.join('\n'));
      console.log(JSON.stringify({ d: ['2025-07-01T10:00Z', '2025-07-01T10:00:00+02:00', '2025-01-15 10:30:00+00:00', '2025-12-31T23:30Z', '2025-07-01T10:00', '2025-07-01T06:00:00-0400', '2025-07-01'].map(h),
        tot: F.totale(c.serie.get('A')), cop: c.copertura.get('A'), anni: c.anni, ott: c.serie.get('A')[F.slot(10, 26, 2)] }));""")
    assert o["d"] == [[2025, 7, 1, 12, 0], [2025, 7, 1, 10, 0], [2025, 1, 15, 11, 30], [2026, 1, 1, 0, 30], [2025, 7, 1, 10, 0], [2025, 7, 1, 12, 0], [2025, 7, 1, 0, 0]]
    assert o["tot"] == 8760 and o["cop"] == 1 and o["anni"] == [2025] and o["ott"] == 2


def test_clima_con_ore_mancanti():
    """Con la griglia piena e i null la produzione di dicembre c'è; togliendo le ore (come faceva il server) spariva."""
    o = node(r"""
      const lat = 44.06, lon = 12.57, cl = E.climaSintetico(2025, lat, lon);
      const da = (Date.UTC(2025, 9, 29, 10) - Date.parse(cl.inizio)) / 36e5, fuori = (i) => i >= da && i < da + 302;
      const buca = (v) => v.map((x, i) => (fuori(i) ? null : x)), taglia = (v) => v.filter((_, i) => !fuori(i));
      const nulli = { ...cl, ghi: buca(cl.ghi), dhi: buca(cl.dhi), t: buca(cl.t), anno: 2025, ore_mancanti: 302 };
      const tagliati = { ...cl, ghi: taglia(cl.ghi), dhi: taglia(cl.dhi), t: taglia(cl.t) };
      const mesi = (c) => { const v = F.produzionePerKwp(c, lat, lon), m = Array(12).fill(0); v.forEach((x, s) => { m[F.meseDiSlot(s)] += x; }); return m; };
      const area = [{ id: 'a', inclinazione: 25, orientamento: 180, kwp: 1, orizzonti: [new Float32Array(72)] }], corpo = [{ id: 'a', edificio: 'E', ring: [[0,0],[10,0],[10,10],[0,10],[0,0]], gronda: 9 }];
      const parti = E.partiFacciate(corpo, []), oz = parti.map(() => new Float32Array(72));
      const facc = (c) => Object.values(E.riepilogoFacciate(parti, E.irraggiamentoFacciate(c, lat, lon, parti, oz))).reduce((s, x) => s + x.kwh, 0);
      console.log(JSON.stringify({ intero: mesi(cl), nulli: mesi(nulli), tagliati: mesi(tagliati), aree: [cl, nulli].map((c) => E.producibilita(c, lat, lon, area)[0].kwh),
        facciate: [cl, nulli].map(facc), testo: E.testoAnnoClima(nulli), stesso: E.completaClima(cl) === cl }));""")
    nov, dic = 10, 11
    assert o["tagliati"][dic] < 0.6 * o["intero"][dic]                           # l'errore di prima, riprodotto
    assert o["nulli"][dic] == pytest.approx(o["intero"][dic], rel=1e-6) and o["nulli"][nov] == pytest.approx(o["intero"][nov], rel=0.08)
    assert sum(o["nulli"]) == pytest.approx(sum(o["intero"]), rel=0.01)
    assert o["aree"][1] == pytest.approx(o["aree"][0], rel=0.01) and o["facciate"][1] == pytest.approx(o["facciate"][0], rel=0.01)
    assert o["testo"] == "2025 (302 ore senza dati, sostituite con la media della stessa ora nello stesso mese)" and o["stesso"]


def test_testi_della_pagina():
    s = re.sub(r"\s+", " ", (SITO / "fv-cer.html").read_text(encoding="utf-8"))
    assert "I file restano nel tuo browser" not in s and "passano dal nostro server" in s and "non li salva" in s
    assert re.search(r'<input id="file-curve" type="file" multiple', s)
    assert "ERA5/Copernicus corretto verso ICON" not in (SITO / "fv_cer.js").read_text(encoding="utf-8")


def test_pagina_cer_con_i_file_della_skill_e_clima_con_buchi(file_skill, tmp_path):
    """La pagina vera (senza ?prova=1): tre file dello stesso POD, l'.xlsx convertito dal server, clima con ore nulle; GSE finto."""
    import functools
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    pw = pytest.importorskip("playwright.sync_api")

    class Muto(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    clima = node("const c = E.climaSintetico(2025, 44.06, 12.57); console.log(JSON.stringify(c));")
    da = 301 * 24 + 10
    for k in ("ghi", "dhi", "t"):
        clima[k][da:da + 100] = [None] * 100
    clima.update(sintetico=False, comune="Rimini", anno=2025, ore_mancanti=100, avviso=None)
    edifici = tmp_path / "edifici.csv"
    edifici.write_text(f"id;pod;denominazione;lat;lon\nS1;{POD};Scuola;44.06;12.57\n", encoding="utf-8")
    convertiti = []

    def api(r):
        u = r.request.url
        if "/clima-orario/" in u:
            return r.fulfill(json=clima)
        if "/api/converti" in u:
            convertiti.append(u)
            return r.fulfill(json={"formato": "xlsx", "fogli": ["Orario", "Riepilogo"], "foglio_usato": "Orario", "csv": (file_skill / "convertito.csv").read_text(encoding="utf-8")})
        return r.fulfill(status=404, json={"detail": "assente"})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Muto, directory=str(SITO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with pw.sync_playwright() as p:
            try:
                b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
            except Exception as e:  # noqa: BLE001
                pytest.skip(f"Chromium non disponibile: {e}")
            pg = b.new_context(viewport={"width": 1366, "height": 900}).new_page()
            errori = []
            pg.on("pageerror", lambda e: errori.append(str(e)))
            pg.route("**/api/**", api)
            pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/fv-cer.html")
            pg.wait_for_function("window.EUGENIO_CER_FV_PAGINA", timeout=20000)
            pg.evaluate("""() => { const g = window.EUGENIO_RETE.gse; g.areaNelPunto = async () => ({ COD_AC: 'AC001E00001', RAG_SOC: 'prova' });
              g.aree = async () => ({ type: 'FeatureCollection', features: [] }); }""")
            pg.set_input_files("#file-edifici", str(edifici))
            pg.set_input_files("#file-curve", [str(file_skill / f"SEDE1_{POD}{x}") for x in (".csv", "_15min.csv", ".xlsx")])
            pg.click("#carica")
            pg.wait_for_function("!document.querySelector('#calcola').disabled", timeout=30000)
            t = pg.inner_text("#messaggio-edifici")
            assert "1 edifici, 1 con la curva di carico" in t and "contate una volta sola" in t and len(convertiti) == 1
            pg.click("#calcola")
            pg.wait_for_function("window.EUGENIO_CER_FV_PAGINA.st.calcolato && !document.querySelector('#calcola').disabled", timeout=60000)
            c = pg.evaluate("""(() => { const c = window.EUGENIO_CER_FV_PAGINA.st.cabine[0], m = Array(12).fill(0);
              c.pKwp.forEach((x, s) => { m[window.EUGENIO_CER_FV.meseDiSlot(s)] += x; }); return { m, kwh: c.curva.kwh, P: c.ris.P, e: c.errore }; })()""")
            assert not c["e"] and c["kwh"] == pytest.approx(ATTESO) and c["P"] > 0 and min(c["m"]) > 20
            assert "Rimini 2025 (100 ore senza dati" in pg.inner_text("#elenco-cabine")
            if os.environ.get("EUGENIO_SCHERMATE"):
                pg.locator("#passo-edifici").screenshot(path=os.environ["EUGENIO_SCHERMATE"] + "/cer1.png")
                pg.locator("#elenco-cabine").screenshot(path=os.environ["EUGENIO_SCHERMATE"] + "/cer2.png")
            assert not errori, errori
            b.close()
    finally:
        srv.shutdown()
