"""Resa misurata (calcoli 57–63): esempi svolti a mano contro le funzioni pure di pdc_misure.js, con node. Formule in formule_pdc/misure.md."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
SITO = QUI.parent / "sito"
TESTA = f"""const M = require({json.dumps(str(SITO / 'pdc_misure.js'))}), H = require({json.dumps(str(QUI / 'pdc_node.js'))}), f = require({json.dumps(str(SITO / 'firma_energetica.js'))}), PAG = H.PAG;
const file = (testo, nome = "a.csv") => ({{ name: nome, byte: new TextEncoder().encode(testo) }}), arr = (x) => Array.from(x, (y) => (Number.isFinite(y) ? y : null));
const S = (id) => M.strumenti.find((s) => s.id === id), fai = (id, cambi, ctx) => S(id).calcola(PAG.valori(S(id), cambi), ctx);
const meteo = (n, ini = Date.UTC(2021, 0, 1)) => {{ const w = f.meteoEsempio(ini, n); return {{ serieReale: {{ t: Float32Array.from(w.t), n, inizio: ini }}, oreReali: {{ base: ini / 3.6e6 }}, comune: "Prova" }}; }};
"""


def js(codice):
    r = subprocess.run(["node", "-e", f"{TESTA}(async () => {{ const R = await (async () => {{ {codice} }})(); console.log(JSON.stringify(R)); }})().catch((e) => {{ console.error(e); process.exit(1); }});"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def leggi(testo, funzione="leggiMisure"):
    """colonne lette, oppure {errore}"""
    return js(f"try {{ const d = await M.{funzione}(file({json.dumps(testo)})); return {{ t: arr(d.t), passo: d.passo, avvisi: d.avvisi, esito: d.esito, col: Object.fromEntries(Object.entries(d.col).map(([k, v]) => [k, arr(v)])) }}; }} catch (e) {{ return {{ errore: e.message }}; }}")


# ------------------------------------------------------------------ date, numeri, CSV
def test_date():
    casi = {"31/01/2026 08:15": True, "31/01/26 8.15": True, "2026-01-31T08:15:00Z": True, "2026-01-31 08:15:00+01:00": True, "20260131": True, "01/2026": True, "31/01/2026 8:15 PM": True,
            "31/02/2026": False, "13/13/2026": False, "2026-01-31 25:00": False, "ciao": False, "": False, "12,5": False, "29/02/2025": False, "29/02/2024": True}
    d = js(f"return {json.dumps(list(casi))}.map((x) => M.istante(x));")
    assert [x is not None for x in d] == list(casi.values())
    assert d[0] == d[1] == d[2] and d[6] - d[0] == 720
    assert js('return [M.istante("31/12/2026 24:00"), M.istante("01/01/2027"), M.istante("01/01/2027", "9"), M.istante("01/01/2027", "09:30")];') == [29979360 + 0, 29979360, 29979360 + 540, 29979360 + 570]


@pytest.mark.parametrize("celle,atteso", [
    (["1,5", "2", "1.234,5"], [1.5, 2, 1234.5]), (["1.5", "2.25"], [1.5, 2.25]), (["1,234.5", "2,000.0"], [1234.5, 2000]), (["1.234", "3,5"], [1234, 3.5]),
    (["1.234", "2.5"], [1.234, 2.5]), (["1,5", "2.5"], [1.5, 2.5]), (["", "n/d", "--", "−3,2", "4 kW", "1.000.000"], [None, None, None, -3.2, 4, 1000000])])
def test_numeri(celle, atteso):
    assert js(f'return arr(M.colonna({json.dumps(celle)}, ";", [], "x"));') == pytest.approx(atteso)


def test_csv_formati():
    it = "Impianto di prova\n\nData;Energia elettrica [kWh];Energia termica [kWh];T esterna [°C]\n01/01/2026;80,5;240;2,5\n02/01/2026;83;212;-1\n"
    a = leggi(it)
    assert a["col"] == {"el": [80.5, 83], "qt": [240, 212], "te": [2.5, -1]} and a["passo"] == 1440
    iso = "\ufeffsep=,\r\n\"time\",\"kWh electric\",\"kWh heat\",\"outdoor temp\"\r\n2026-01-01,80.5,240,2.5\r\n2026-01-02,83,212,-1\r\n"
    assert leggi(iso)["col"] == a["col"]
    assert leggi(it.replace(";", "\t"))["col"] == a["col"]
    # virgola come separatore e come decimale, senza virgolette
    assert leggi("data,kWh el,kWh term\n01/01/2026,80,5,240,0\n02/01/2026,83,0,212,0\n")["col"] == {"el": [80.5, 83], "qt": [240, 212]}
    # data e ora separate, unità su una seconda riga, potenze in W e l/min
    x = leggi("Data;Ora;Potenza elettrica;Mandata;Ritorno;Portata\n;;[W];[°C];[°C];[l/min]\n01/01/2026;00:00;2000;40;35;25\n01/01/2026;00:30;2000;40;35;25\n01/01/2026;01:00;1000;40;35;25\n")
    assert x["passo"] == 30 and x["col"]["el"] == [1, 1, 0.5] and x["col"]["portata"] == [1.5, 1.5, 1.5]


def test_csv_rotti():
    x = leggi("data;kWh elettrici;kWh termici\n02/01/2026;83;212\n31/02/2026;1;1\ntotale;999;999\n01/01/2026;80;abc\n03/01/2026;;\n04/01/2026;5\n")
    assert x["col"]["el"] == [80, 83, None, 5] and x["col"]["qt"] == [None, 212, None, None]
    assert 999 not in x["col"]["el"] and any("saltat" in a for a in x["avvisi"])
    assert "vuoto" in leggi("")["errore"] and "vuoto" in leggi("\n\n")["errore"]
    assert "colonne" in leggi("ciao\nmondo\n")["errore"]
    assert "date" in leggi("a;b;c\n1;2;3\n4;5;6\n")["errore"]
    assert "elettricità" in leggi("data;kWh termici\n01/01/2026;5\n02/01/2026;5\n")["errore"]
    assert "calore" in leggi("data;kWh elettrici\n01/01/2026;5\n02/01/2026;5\n")["errore"]
    assert "CSV" in js('try { await M.leggiMisure({ byte: new Uint8Array([0x50,0x4b,3,4]) }); } catch (e) { return e.message; }')
    # date americane provate dal file, ordine rovesciato, titoli mancanti
    u = leggi("date;kWh el;kWh heat\n01/12/2026;1;3\n01/13/2026;2;6\n01/14/2026;3;9\n")
    assert u["passo"] == 1440 and any("mese" in a for a in u["avvisi"])
    v = leggi("data;kWh el;kWh term\n03/01/2026;3;9\n02/01/2026;2;6\n01/01/2026;1;3\n")
    assert v["col"]["el"] == [1, 2, 3]
    w = leggi("01/01/2026;10;30\n02/01/2026;12;36\n")
    assert w["col"] == {"el": [10, 12], "qt": [30, 36]} and any("titoli" in a for a in w["avvisi"])


def test_csv_letture_progressive_e_codifica():
    x = leggi("data;Lettura contatore elettrico [kWh];Lettura kWh termici\n01/01/2026;1000;5000\n02/01/2026;1080;5240\n03/01/2026;1163;5452\n")
    assert x["col"]["el"] == [None, 80, 83] and x["col"]["qt"] == [None, 240, 212]
    # cinque giorni di consumi crescenti NON sono una lettura progressiva
    y = leggi("data;kWh elettrici;kWh termici\n" + "".join(f"0{i}/01/2026;{40 + 5 * i};{100 + i}\n" for i in range(1, 6)))
    assert y["col"]["el"] == [45, 50, 55, 60, 65]
    d = js('const t = "data;Energia elettrica (kWh);Energia termica (kWh)\\n01/01/2026;1;3\\n02/01/2026;1;3\\n# \\u00e0"; const b = Uint8Array.from(t, (c) => c.charCodeAt(0)); const u = new Uint8Array(2 + 2 * t.length); u.set([255, 254]); for (let i = 0; i < t.length; i++) { u[2 + 2 * i] = t.charCodeAt(i) & 255; } return [(await M.leggiMisure({ byte: b })).n, (await M.leggiMisure({ byte: u })).n];')
    assert d == [2, 2]


# ------------------------------------------------------------------ 57
def test_resa_esempi():
    # 212 kWh termici con 83 elettrici → 2,55; potenza 1,163 · 1,72 · 5 = 10 kW
    a = js('const o = { cw: 1.163, eT: 0.2, eQ: 0.03, eP: 0.01, eC: 0.05, attesa: () => null }; const a = M.resaContatori([{ E: 83, Q: 212, te: NaN, tw: NaN }], o), b = M.resaContatori([{ E: 2.9, Q: NaN, V: 1.72, dt: 5, te: NaN, tw: NaN }], o); return [a.resa, a.inc, b.Q, b.inc];')
    assert a[0] == pytest.approx(2.554, abs=1e-3) and a[1] == pytest.approx(math.hypot(0.05, 0.01)) and a[2] == pytest.approx(10.0, abs=0.01)
    assert a[3] == pytest.approx(0.065, abs=0.001)       # salto 5 K, sonde ±0,2 K, portata ±3 %, potenza ±1 % → circa 6,5 %


def test_resa_e_somma_non_media_e_sbrinamenti():
    a = js('const o = { cw: 1.163, eT: 0.2, eQ: 0.03, eP: 0.01, eC: 0.05, attesa: () => null }; return [M.resaContatori([{ E: 10, Q: 50 }, { E: 90, Q: 180 }], o).resa, M.resaContatori([{ E: 2, Q: NaN, V: 1, dt: 5 }, { E: 1, Q: NaN, V: 1, dt: -2 }], o).Q];')
    assert a == pytest.approx([2.3, 1.163 * 3])


def test_resa_al_punto_di_targa_e_file():
    # alle condizioni di targa misurato = targa → rapporto 1; il file dà lo stesso totale delle righe
    r = js('const r = fai("resa", { contatori: [{ quando: "x", el: 100, ter: 430, te: 7, tw: 35 }] }); const d = await M.leggiMisure(file("data ora;kW elettrici;portata m3/h;mandata;ritorno;T esterna\\n01/01/2026 00:00;2;1;40;35;5\\n01/01/2026 01:00;2;1;40;35;5\\n02/01/2026 00:00;2;1;40;35;5\\n")); const q = fai("resa", { dati: "file", file: d }); return [r.cifre[0].v, r.cifre[3].v, q.cifre[0].v, q.cifre[1].v, q.dati.righe.length, fai("resa", { dati: "file" }).errore];')
    assert r[0] == pytest.approx(r[1]) and r[2] == pytest.approx(1.163 * 5 / 2) and r[3] == 6 and r[4] == 2 and "file" in r[5]


# ------------------------------------------------------------------ 58
def test_firma_ritrova_la_legge():
    # consumo inventato: 48 kWh/giorno di base, 12 kWh/giorno per grado sotto 15 °C, 24 sopra 22 °C
    a = js('const x = meteo(17520), m = { inizio: x.serieReale.inizio, t: x.serieReale.t }, n = 17520, v = new Float64Array(n), g = new Map(); for (let i = 0; i < n; i++) { const k = f.giornoLocale(m.inizio + i * 3.6e6); const y = g.get(k) || [0, 0]; y[0] += m.t[i]; y[1]++; g.set(k, y); } for (let i = 0; i < n; i++) { const y = g.get(f.giornoLocale(m.inizio + i * 3.6e6)), t = y[0] / y[1]; v[i] = 2 + 0.5 * Math.max(0, 15 - t) + Math.max(0, t - 22); } const A = M.firmaGiorni({ inizio: m.inizio, n, v }, m, { passo: 60 }), F = A.gruppi[0].F; return [24 * F.base, 24 * F.sh, 24 * F.sc, F.th, F.tc, A.notte, A.kwh, A.caldo + A.freddo + somma(A)]; function somma(A) { return 24 * F.base * A.giorni; }')
    assert a[:6] == pytest.approx([48, 12, 24, 15, 22, 2], abs=0.05) and a[6] == pytest.approx(a[7], rel=1e-3)


def test_macchina_giorno():
    # freddo di progetto: calore = potenza · 24; a 7/35 COP di targa; senza richiesta tutto zero
    a = js('const o = { picco: 8, tProg: -5, tZero: 16, kw: 50, cop: 4.3, mandata: 45 }; return [M.macchinaGiorno(-5, o), M.macchinaGiorno(16, o), M.macchinaGiorno(-5, { ...o, kw: 4 })];')
    assert a[0]["calore"] == pytest.approx(192) and a[0]["el"] == pytest.approx(192 / a[0]["cop"]) and a[1]["el"] == 0
    assert a[2]["el"] > a[0]["el"] and a[2]["ore"] == pytest.approx(24)          # troppo piccola: gira sempre e aggiunge la resistenza


def test_curva_da_file_oraria_e_giornaliera():
    a = js("""const x = meteo(17520); const g = (k) => new Date(Date.UTC(2022, 0, 1 + k)).toISOString().slice(0, 10);
      let h = "data_ora;kWh\\n", d = "data;kWh\\n"; for (let k = 0; k < 120; k++) { d += `${g(k)};24,0\\n`; for (let i = 0; i < 24; i++) h += `${g(k)} ${String(i).padStart(2, "0")}:00;1,0\\n`; }
      const A = await M.leggiCurva(file(h)), B = await M.leggiCurva(file(d)), s = (c) => Array.from(c.serie.v).filter(Number.isFinite).reduce((p, q) => p + q, 0); let e = null; try { await M.leggiCurva(file("mese;kWh\\n01/2026;5\\n02/2026;5\\n")); } catch (z) { e = z.message; }
      const r = fai("firma", { curva: B }, x); return [s(A), s(B), A.passo, B.passo, e, r.errore || r.cifre.length, M.firmaGiorni({ inizio: 0, n: 2400, v: new Float64Array(2400).fill(1) }, { inizio: x.serieReale.inizio, t: x.serieReale.t }).errore];""")
    assert a[0] in (2880, 2879) and a[1] == pytest.approx(2880) and a[2] == 60 and a[3] == 1440 and a[4] and "anni" in a[6]


# ------------------------------------------------------------------ 59
def test_scheda():
    a = js('return [[-7, 2, 7, 12].map((t) => Math.round(100 * M.parziale(t, -10))), M.limiteCaldo(7, 35), M.limiteFreddo(35, 7), M.leggiPunto({ te: 12, tw: 24, kw: 2.16, cop: 7 }, 7, -10, -7), M.leggiPunto({ te: 2, tw: 30, kw: 3.77, cop: 4 }, 7, -10, -7).tipo, M.leggiPunto({ te: -7, tw: 34, kw: 4, cop: 3 }, 7, -10, -7).tipo];')
    assert a[0] == [88, 54, 35, 15] and a[1] == pytest.approx(308.15 / 28) and a[2] == pytest.approx(280.15 / 28)
    assert a[3]["tipo"] == "minimo" and a[3]["cr"] == pytest.approx(0.498, abs=0.005) and a[4:] == ["ridotto", "manca"]


def test_taratura_passa_per_i_punti():
    a = js('const t = M.tara([{ te: 7, tw: 35, cop: 4.6 }, { te: -7, tw: 55, cop: 2.05 }]); return [t.cop(7, 35), t.cop(-7, 55), t.cop(0, 45), fai("scheda", { cop1: 12 }).frase, fai("scheda", { el1: 2.5 }).tabelle[1].righe.map((r) => r[1])];')
    assert a[:2] == pytest.approx([4.6, 2.05]) and 2.05 < a[2] < 4.6 and "impossibile" in a[3] and "sospetto" in a[4]


# ------------------------------------------------------------------ 60
def test_collaudo():
    a = js('const o = { tm: 40, tr: 35, tmi: 39, tri: 35, gp: 1.72, el: 2.5, minuti: 60, cw: 1.163, eT: 0.2, eQ: 0.03, eP: 0.01 }; const x = M.collaudo(o), y = M.collaudo({ ...o, minutiS: 6, kwhS: 1 }), z = M.collaudo({ ...o, freddo: true, tm: 7, tr: 12, tmi: 8, tri: 12 }), w = M.collaudo({ ...o, eT: 0.1, eQ: 0.02 }); return [x, y, z, w.incR, M.esitoProva(10, 0.05, 9, 0), M.esitoProva(10, 0.05, 11, 0), M.esitoProva(10, 0.05, 10.2, 0), M.esitoProva(10, 0.05, 10, 0.06)];')
    x, y, z = a[:3]
    assert x["lorda"] == pytest.approx(10.0, abs=0.01) and x["resa"] == pytest.approx(4.0, abs=0.01) and x["incR"] == pytest.approx(0.065, abs=0.001) and a[3] == pytest.approx(0.036, abs=0.001)
    assert x["gs"] == pytest.approx(1.72 * 5 / 4) and x["quota"] == pytest.approx(0.2) and x["persi"] == pytest.approx(1)
    # bilancio sull'acqua: il calore che entra nell'impianto è quello della macchina
    assert x["gs"] * (39 - 35) == pytest.approx(1.72 * 5)
    assert y["netta"] == pytest.approx((x["lorda"] - 1) / 1.1)
    assert z["lorda"] == pytest.approx(x["lorda"]) and z["persi"] == pytest.approx(1) and z["gs"] == pytest.approx(x["gs"])
    assert a[4:] == ["conforme", "non conforme", "non decidibile", "conforme"]


def test_verbale_esiti():
    a = js('return [fai("verbale", { g_kw: 8, g_resa: 2.8 }), fai("verbale", { g_resa: 5 }), fai("verbale", { tm: 30 }), fai("verbale", { gas_kg: 3, gwp: 675 })].map((r) => r.errore || [r.cifre[0].v, r.cifre[r.cifre.length - 1].v]);')
    assert a[0][0] == "conforme" and a[1][0] == "non conforme" and "mandata" in a[2] and a[3][1] == pytest.approx(2.025)


# ------------------------------------------------------------------ 61
def test_diagnosi():
    prima = js("""const b = PAG.valori(S("diagnosi")), D = (c) => M.diagnosi({ ...b, pressione: b.pressione_imp, ...c }).cause[0].id;
      const x = M.diagnosi({ ...b, pressione: 1.4, tm: 45, tr: 38, tmi: 40, tri: 35, portata: 1, portata_imp: 2 });
      return [D({}), D({ tm: 42, tr: 37, pressione: 0.4 }), D({ sintomo: "cicli", tm: 35, tr: 33.5, aperti: 20, minima: 4, portata: 2 }), D({ tm: 45, tr: 40, tmi: 38, tri: 35, portata: 1, portata_imp: 1 }), D({ sintomo: "blocco", tm: 40, tr: 35, errore: "bassa", ghiaccio: "parziale" }), D({ sintomo: "blocco", tm: 40, tr: 35, errore: "corrente" }), x.gs, x.attesi];""")
    assert prima[:6] == ["portata", "aria", "minimo", "attacchi", "gas", "elettrico"]
    assert prima[6] == pytest.approx(1 * 10 / 5) and prima[7] == pytest.approx(5)        # 1·45 + 1·35 su 2 → 40 °C: 5 K spiegati dal bilancio


# ------------------------------------------------------------------ 62
def test_perdita_dalla_curva():
    a = js("""const prova = (g) => { const x = meteo(17520), c = M.curvaEsempio(x, g), P = f.periodi(c.serie, f.allineaMeteo(c.serie, { inizio: x.serieReale.inizio, t: x.serieReale.t }), { periodo: "giorno" }).punti, r = M.deriva(P, P.length >> 1, 10); return [r.allarme, r.percento, r.calo, r.cambio && r.cambio.da, r.soglia]; };
      return [prova(null), prova({ da: 0.72, piu: 0.35 }), prova({ da: 0.72, piu: 0.15 }), Date.UTC(2021, 0, 1) + 0.72 * 17520 * 3.6e6];""")
    assert not a[0][0] and a[1][0] and a[2][0]
    assert 20 < a[1][1] < 36 and abs(a[1][3] - a[3]) < 45 * 864e5          # data del cambio entro un mese e mezzo
    assert a[1][2] == pytest.approx(1 - 1 / 1.35, abs=0.06)


def test_perdita_dalle_misure():
    a = js('const r = (q, kwt) => ({ quando: q, te: 5, tw: 40, kwt, kwe: 2.5 }); const x = M.caloMisure([r("prima", 10), r("dopo", 8)], false, 0.07); return [x.calo, x.inc, M.caloMisure([r("prima", 10)], false, 0.07), fai("gas-perso", { dati: "misure", olio: "si", misure: [r("prima", 10), r("dopo", 7)] }, meteo(8760)).cifre[0].v, fai("gas-perso", { dati: "misure", misure: [r("prima", 10), r("dopo", 10)] }, meteo(8760)).cifre[0].v];')
    assert a[0] == pytest.approx(0.2) and a[1] == pytest.approx(math.sqrt(2) * 0.07 * 0.8) and a[2] is None and a[3] == "forte" and a[4] == "nessuno"


# ------------------------------------------------------------------ 63
def test_cicli_contati_a_mano():
    # 10 minuti accesa a 2 kW, 10 spenta, per 4 ore: 12 accensioni; la prima marcia è tagliata dall'inizio
    a = js("""const t = ["data ora;Potenza elettrica [kW];Mandata;Ritorno;Portata [m3/h]"]; for (let i = 0; i < 240; i++) { const on = i % 20 >= 10, sb = i >= 110 && i < 113; t.push(`12/01/2026 ${String(Math.floor(i / 60)).padStart(2, "0")}:${String(i % 60).padStart(2, "0")};${on ? "2,0" : "0,05"};${sb ? 30 : on ? 40 : 35};35;1,0`); }
      const d = await M.leggiMinuti(file(t.join("\\n"))), r = M.cicli(d); return [d.passo, r.avvii.length, r.marce, r.sbr.map((s) => [s.minuti, s.kwh]), r.E, r.Q, r.cop, r.minOn];""")
    assert a[0] == 1 and a[1] == 12 and set(a[2]) == {10} and len(a[2]) == 11
    assert a[3] == [[3, pytest.approx(3 * 1.163 * 5 / 60)]]
    assert a[4] == pytest.approx(120 * 2 / 60 + 120 * 0.05 / 60) and a[5] == pytest.approx(1.163 * 5 * (117 - 3) / 60) and a[6] == pytest.approx(a[5] / a[4]) and a[7] == 120


def test_cicli_quindici_minuti_e_buchi():
    a = js("""const e = M.minutiEsempio(); const r = fai("cicli", {}); const righe = ["data;kW"]; for (let i = 0; i < 200; i++) righe.push(`${new Date(Date.UTC(2026, 0, 1, 0, 15 * i)).toISOString().slice(0, 16)};${i % 2 ? 2 : 0.1}`);
      const d = await M.leggiMinuti(file(righe.join("\\n"))), q = fai("cicli", { minuti: d }); const buco = { t: Float64Array.from([0, 1, 2, 3, 600, 601, 602, 603]), n: 8, passo: 1, avvisi: [], col: { el: Float64Array.from([0, 0, 2, 2, 0, 0, 2, 2].map((x) => x / 60)) } };
      let err = null; try { await M.leggiMinuti(file("data;kW\\n" + Array.from({ length: 20 }, (_, i) => `2026-01-${String(i + 1).padStart(2, "0")};3`).join("\\n"))); } catch (z) { err = z.message; }
      return [r.avvisi[0].testo, q.avvisi.some((x) => x.grave && x.testo.includes("NON è affidabile")), M.cicli(buco, { soglia: 1 }).avvii.length, M.cicli(buco, { soglia: 1 }).marce.length, err, M.cicli(e).sbr.length, M.cicli(e).secchi];""")
    assert "INVENTATA" in a[0] and a[1] and a[2] == 2 and a[3] == 0 and "minuto" in a[4] and a[5] > 20 and a[6] == 0


def test_tempi():
    a = js('const x = meteo(87600), t = (g) => { const a = performance.now(); g(); return performance.now() - a; }; x.serieReale.n = 87600; fai("firma", {}, x); fai("gas-perso", {}, x); return [t(() => fai("firma", { giorni: "separati" }, x)), t(() => fai("gas-perso", {}, x)), t(() => fai("cicli", {}))];')
    assert max(a) < 1000


def test_sonda_che_basta_per_decidere():
    """La precisione suggerita è proprio il confine: un po' meglio decide, un po' peggio no. Vale sopra e sotto la soglia."""
    d = js("""const out = []; for (const c of [{ g_resa: 3.45, g_kw: 9 }, { g_resa: 3.8, g_kw: 9 }, { g_kw: 9.9, g_resa: 3 }, { g_kw: 11.1, g_resa: 3 }]) {
        const b = { ...c, e_port: 1, e_el: 1, e_sonda: 0.4 }, r = fai("verbale", b), s = Number(/± ([\\d,]+) K/.exec(r.avvisi.map((y) => y.testo).join(" "))[1].replace(",", "."));
        out.push([s, r.cifre[0].v, fai("verbale", { ...b, e_sonda: Math.floor((s - 0.006) * 100) / 100 }).cifre[0].v, fai("verbale", { ...b, e_sonda: s + 0.01 }).cifre[0].v]); } return out;""")
    for s, prima, meglio, peggio in d:
        assert prima == peggio == "non decidibile" and meglio != "non decidibile", d
    m, kr = 3.6022, 3.6022 / 3.4489
    atteso = 5 / math.sqrt(2) * math.sqrt((1 - 3.45 / m) ** 2 - 2 * 0.01 ** 2 - (0.3 * (kr - 1)) ** 2)
    assert d[0][0] == pytest.approx(atteso, abs=0.006)
