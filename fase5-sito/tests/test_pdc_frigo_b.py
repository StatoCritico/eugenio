"""Pompe di calore › Gruppi frigo, calcoli 24–28: esempi svolti a mano (formule_pdc/frigo_b.md), versi e bilanci, in node."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
TESTA = f"""const X = require({json.dumps(str(QUI / 'pdc_node.js'))}), F = require({json.dumps(str(QUI.parent / 'sito' / 'pdc_frigo_b.js'))}), B = require({json.dumps(str(QUI.parent / 'sito' / 'pdc_base.js'))});
const S = Object.fromEntries(F.strumenti.map((s) => [s.n, s])), calc = (n, cambi, c) => S[n].calcola(X.PAG.valori(S[n], cambi), c || X.contesto()), cifra = (r, et) => r.cifre.find((y) => y.et.includes(et)).v;
const tab = (r, t) => r.tabelle.find((y) => y.titolo.startsWith(t)).righe;
"""


def js(corpo):
    r = subprocess.run(["node", "-e", f"{TESTA}console.log(JSON.stringify((() => {{ {corpo} }})()))"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_ondate_esempi():
    d = js("""const m = { kw35: 100, calo: 0.01, taglio: 43, arresto: 46, resto: 0.5 };
      return { r10: F.rialzo(0.1, 10), r20: F.rialzo(0.2, 10), dT: F.saltoAria(100, 3, 39216), p: [35, 38, 42, 43, 44.5, 46, 46.1].map((t) => F.potenzaCaldo(t, m)) };""")
    assert d["r10"] == pytest.approx(1.111, abs=1e-3) and d["r20"] == pytest.approx(2.5)
    assert d["dT"] == pytest.approx(10, abs=0.01)                     # 133,3 kW su 39.216 m³/h
    assert d["p"] == pytest.approx([100, 97, 93, 92, 71, 50, 0])


def test_ondate_serie():
    # 4 ore a mano: 30 e 36 °C bastano, 40 °C manca, 47 °C ferma
    d = js("""const m = { kw35: 100, calo: 0.01, taglio: 43, arresto: 46, resto: 0.5 }, r = F.scoperto([30, 36, 40, 47], [50, 90, 100, 100], [2025, 2025, 2025, 2025], m, 0);
      const c = X.contesto(22, 11), a = calc(24, { ricircolo: 0 }, c), b = calc(24, { ricircolo: 20 }, c), p = calc(24, { tipo: "pdc", kw_caldo: 12, quota_freddo: 70, picco: 8 }, c), q = calc(24, { t2: 45, kw2: 80, ricircolo: 0 });
      const u = calc(24, { t2: 45, kw2: 80, ricircolo: 0 }, c);
      return { r: [r.ore, r.kwh, r.ferma, r.filaMax, r.tot], f: [0.5, 0.75, 1].map((f) => { const x = F.tagliaPer([30, 36, 40, 47], [50, 90, 100, 100], m, 0, f); return x === Infinity ? -1 : x; }), a: cifra(a, "non basta"), b: cifra(b, "non basta"), nota: p.cifre[0].nota, q: tab(u, "Potenza").find((y) => y[0] === 40)[2] };""")
    assert d["r"] == pytest.approx([2, 5 + 100, 1, 2, 340])
    assert d["f"] == pytest.approx([90 / 99 * 100, 100 / 95 * 100, -1])
    assert d["b"] > d["a"] > 0
    assert "8,4" in d["nota"]                                        # 12 kW · 70 %
    assert d["q"] == pytest.approx(90)                               # retta fra 100 a 35 °C e 80 a 45 °C


def test_due_stagioni():
    d = js("""const m = { kw35: 100, calo: 0, taglio: 43, arresto: 46, resto: 0.5 }, c = X.contesto(20, 10), b = { tipo: "pdc", kw_caldo: 6, kw_inverno: 6, picco: 15, ricircolo: 0 }, r = calc(24, { ...b, insieme: 60 }, c), t = calc(24, { ...b, insieme: 100 }, c);
      return { due: [F.dueStagioni(6, 9, 0.7), F.dueStagioni(15, 9, 0.7)], el: F.elettricaFreddo([35, 35, 47], [50, 120, 80], m, 0, 1, () => 4), p: cifra(r, "due stagioni"), pr: cifra(t, "due stagioni"),
        avv: r.avvisi.some((y) => y.testo.includes("volte quella dell'inverno")) };""")
    assert d["due"] == pytest.approx([9 / 0.7, 15])
    assert d["el"] == pytest.approx((50 + 100 + 0) / 4)
    assert d["p"] == pytest.approx(0.6 * d["pr"]) and d["avv"]


def test_condensa_esempi():
    d = js("""const n = (k) => Array(k).fill(0), una = (te, ur, extra) => F.condensazione({ t: [te], ur: [ur], p: 101325, q: [100], mese: [7], tw: 7, tr: 12, eerAria: 3.2, eerAcqua: 5.5, tCond: 30, minCond: 18, saltoCond: 5, avvTorre: 4.5, avvDry: 7, auxTorre: 2, auxDry: 3, modo: "fissa", cicli: 4, soglia: 25, efficacia: 0.7, ariaDry: 8, gratis: true, scambiatore: 2, perdere: null, ...extra });
      const c = una(35, 40), i = una(-3, 80), m = una(2, 80), tbu = B.bulboUmido(35, 40, 101325), ew = B.frigo({ eer: 5.5, tw: 7, ts: 30, fonte: "acqua" }).eer(tbu + 4.5);
      return { m3h: F.aPerdere(26, 4, 30), perdere10: F.aPerdere(10, 4, 7.2), ev: F.evaporata(675), re: F.reintegro(1, 4), g: [5, 7, 9.5, 12, 15].map((t) => F.quotaGratis(t, 7, 12)), tbu, ew,
        aria: c.r.aria.el, torre: c.r.torre, dry: c.r.dry, adia: c.r.adia, iDry: i.r.dry, mDry: m.r.dry };""")
    assert d["m3h"] == pytest.approx(0.931, abs=1e-3)                 # 26 kW, EER 4, 30 °C di salto
    assert d["perdere10"] == pytest.approx(1.49, abs=0.01)
    assert d["ev"] == 1 and d["re"] == pytest.approx(4 / 3)
    assert d["g"] == pytest.approx([1, 1, 0.5, 0, 0])
    assert d["aria"] == pytest.approx(100 / 3.2)
    assert d["torre"]["el"] == pytest.approx(100 / d["ew"] + 2)
    assert d["torre"]["m3"] == pytest.approx((100 + 100 / d["ew"]) / 675 * 4 / 3)
    assert d["dry"]["m3"] == 0 and d["dry"]["comp"] > d["adia"]["comp"] > d["torre"]["comp"]
    giu = 0.7 * (35 - d["tbu"])
    assert d["adia"]["m3"] == pytest.approx((100 + d["adia"]["comp"]) * giu / 8 / 675 * 4 / 3)
    assert d["iDry"]["comp"] == 0 and d["iDry"]["el"] == pytest.approx(3)       # −3 + 7 + 2 = 6 °C: tutto gratis
    assert d["mDry"]["gratis"] == pytest.approx(20)                             # 2 + 7 + 2 = 11 °C: (12 − 11)/5


def test_condensa_versi():
    d = js("""const g = (x) => tab(calc(25, x), "Confronto"), a = g({}), b = g({ avv_torre: 8 }), c = g({ cicli: 8 }), p = calc(25, { perdere: true, prezzo_el: 0.2, prezzo_acqua: 2, tratta: 1000, inverno: true });
      const t = tab(p, "Confronto"); return { a: a.map((r) => [r[3], r[5]]), b: b[1][3], c: c[1][5], nT: t.length, spesa: t[1], gelo: F.geloDry([5, 5, -2, 20], [95, 95, 95, 95], 101325, [1, 1, 1, 7], 8), avv: p.avvisi.map((y) => y.testo).join(" ") };""")
    assert d["b"] > d["a"][1][0] and d["c"] < d["a"][1][1]
    assert d["nT"] == 5 and d["spesa"][6] == pytest.approx(d["spesa"][3] * 0.2 + d["spesa"][5] * 2 + 1000)
    assert d["gelo"] == {"ore": 3, "max": 3}
    assert "linee guida nazionali" in d["avv"]


def test_pompe():
    d = js("""const o = { gn: 50, h: 30, rend: 0.68, hFissa: 0.5, fisse: 0 }, P = F.pompaggio({ q: [100, 290.75, 0], accesa: () => true, dt: 5, gn: 50, gmin: 25, h: 30, rend: 0.68, hFissa: 0.5, fisse: 0 });
      return { piena: F.pompaA(50, o), meta: F.pompaA(25, o), cubo: F.pompaA(25, { ...o, hFissa: 0 }), fisse: F.pompaA(25, { ...o, hFissa: 0, fisse: 0.1 }), P: { ...P, dt: P.dtMedio("oggi") },
        g: calc(26, { dt_mis: 2.5, kw_mis: 232.6 }).cifre[0].nota, t: tab(calc(26, {}), "Confronto"), v: cifra(calc(26, { giro: "carico" }), "senza richiesta") };""")
    assert d["piena"] == pytest.approx(6.01, abs=0.01)                # 50 m³/h a 30 m, 68 %
    assert d["meta"] == pytest.approx(6.01 * 0.5 * 0.625, abs=0.01)
    assert d["cubo"] == pytest.approx(d["piena"] / 8) and d["fisse"] == pytest.approx(d["piena"] * (0.1 + 0.9 / 8))
    p = d["P"]
    assert p["r"]["oggi"]["kwh"] == pytest.approx(3 * d["piena"]) and p["vuote"] == 1 and p["kwhVuote"] == pytest.approx(d["piena"])
    assert p["r"]["costante"]["m3"] == pytest.approx(25 + 50 + 25) and p["r"]["spenta"]["ore"] == 2
    assert p["dt"] == pytest.approx(390.75 / (1.163 * 150))
    assert d["g"].startswith("80,0")                                 # 232,6 / (1,163 · 2,5)
    k = [r[3] for r in d["t"]]
    assert k[0] > k[1] > k[2] > k[3] > 0 and d["v"] == 0


def test_piccolo_freddo():
    d = js("""const o = { t: [35, 35], attiva: () => true, mese: [1, 1], L: 20, kwC: 400, eerC: 3, minC: 0.25, pompeC: 8, kwP: 20, eerP: 4, auxP: 0.5, tw: 7, tr: 12, avv: 8, auxF: 1, cd: 0.15 }, r = F.fuoriStagione(o), f = F.fuoriStagione({ ...o, t: [-3, -3] }), g = F.fuoriStagione({ ...o, eerC: 6, pompeC: 1 }), s = F.fuoriStagione({ ...o, eerC: 6, pompeC: 1, L: g.soglia, auxP: 0.5 * g.soglia / 20 });
      return { r, f, g: g.soglia, s, merce: F.calorMerce(100, 18, 3.5), dentro: F.caricoBanchi(2, 2.5, 1.75, true), fuori: F.caricoBanchi(2, 2.5, 1.75, false), st: calc(27, { origine: "stimo", merce: 100, dt_merce: 18 }).tabelle[1].righe };""")
    # 20 kW su 400 con minimo 25 %: φ/min = 0,2 → resa × (1 − 0,15 · 0,8) = 0,88
    assert d["r"]["centrale"] == pytest.approx(2 * (20 / (3 * 0.88) + 8)) and d["r"]["piccolo"] == pytest.approx(2 * (5 + 0.5))
    assert d["r"]["gratis"] == pytest.approx(d["r"]["piccolo"]) and d["r"]["soglia"] is None      # Infinity
    assert d["f"]["gratis"] == pytest.approx(2) and d["f"]["oreTot"] == 2                       # −3 + 8 = 5 °C
    assert 5 < d["g"] < 50 and d["s"]["centrale"] == pytest.approx(d["s"]["piccolo"], rel=1e-6)
    assert d["merce"] == pytest.approx(1.75) and d["dentro"] == pytest.approx(3.75) and d["fuori"] == pytest.approx(-3.25)
    assert d["st"][-1][1] == pytest.approx(15 + 2 + 1.75)


def test_fasce():
    d = js("""return { p: [2024, 2025, 2026, 2027, 2018, 2013, 2016].map(F.pasquetta), f: [[2026, 701, 2, 8], [2026, 701, 2, 7], [2026, 701, 2, 19], [2026, 701, 2, 23], [2026, 704, 5, 8], [2026, 704, 5, 6], [2026, 705, 6, 12], [2026, 602, 1, 12], [2026, 406, 0, 12]].map((a) => F.fascia(...a)) };""")
    assert d["p"] == [401, 421, 406, 329, 402, 401, 328]
    assert d["f"] == [1, 2, 2, 3, 2, 3, 3, 3, 3]


def test_accumulo():
    d = js("""const o = { q: [0, 0, 50, 80], giorni: [[0, 2, 4]], costo0: [1, 1, 0.1, 0.2], costoC: [0.05, 0.08, 9, 9], libera: [60, 100, 0, 0], tiene: 1 }, a = F.gestisci({ ...o, capacita: 100 }), b = F.gestisci({ ...o, capacita: 1000 }), c = F.gestisci({ ...o, capacita: 1000, tiene: 0.5 });
      const C = X.contesto(18, 9), pr = { f1: 0.3, f2: 0.25, f3: 0.15 }, r = calc(28, pr, C), t = tab(r, "Prima"), v = tab(r, "Quanto").map((y) => y[2]), senza = calc(28, {}, C), pari = calc(28, { f1: 0.2, f2: 0.2, f3: 0.2 }, C);
      return { a, b, c, cap: cifra(r, "serbatoio pieno"), risp: cifra(r, "risparmiati"), t, v, gio: F.cicli(Array.from({ length: 72 }, (_, i) => i % 24), 22, 7), dE: cifra(senza, "elettricità in meno"), dP: cifra(pari, "elettricità in meno"), ghi: cifra(calc(28, { ...pr, mezzo: "ghiaccio" }, C), "serbatoio pieno") };""")
    a, b = d["a"], d["b"]
    # 100 kWh: prima l'ora da 0,20 (80 kWh), poi 20 nell'ora da 0,10; carica 60 a 0,05 e 40 a 0,08
    assert [a["scarica"][str(i)] for i in range(4)] == pytest.approx([0, 0, 20, 80])
    assert [a["carica"][str(i)] for i in range(4)] == pytest.approx([60, 40, 0, 0])
    assert a["guadagno"] == pytest.approx(80 * 0.2 + 20 * 0.1 - 60 * 0.05 - 40 * 0.08)
    assert sum(b["scarica"].values()) == pytest.approx(130)
    assert sum(d["c"]["scarica"].values()) == pytest.approx(0.5 * sum(d["c"]["carica"].values()))
    assert d["cap"] == pytest.approx(1.163 * 60 * 7 * 0.9) and d["ghi"] == pytest.approx(60 * 45)
    assert d["gio"] == [[22, 31, 46], [46, 55, 70], [70, 72, 72]]
    assert d["risp"] > 0 and d["t"][-1][3] - d["t"][-1][4] == pytest.approx(d["risp"])
    assert all(y >= x - 1e-6 for x, y in zip(d["v"], d["v"][1:]))
    assert d["dE"] >= 0 and d["dP"] == pytest.approx(d["dE"])


def test_tempo():
    d = js("""const c = X.contesto(16, 11, 87600); return F.strumenti.map((s) => { s.calcola(X.PAG.valori(s), c); const t = Date.now(); s.calcola(X.PAG.valori(s), c); return Date.now() - t; });""")
    assert max(d) < 900, d                                           # obiettivo 300 ms, con margine per macchine cariche


def test_stessa_macchina_dei_calcoli_18_23():
    """Stessa targa e stesso carico: aria e torre consumano come nel motore di pdc_frigo_a.js, anche con acqua diversa da 7 °C."""
    d = js(f"""const A = require({json.dumps(str(QUI.parent / 'sito' / 'pdc_frigo_a.js'))}), c = X.casi.freddo(), out = [];
      for (const tw of [7, 10, 14]) {{ const r = calc(25, {{ picco: 500, base: 50, mandata: tw, ritorno: tw + 5, eer_aria: 3.2, eer_acqua: 5.5, avv_torre: 4, aux_torre: 0, gratis: false }}, c), t = tab(r, "Confronto");
        const q = B.carico(c.serie.t, c.ore, {{ picco: 500, tProgetto: 34, tZero: 18, base: 50, oraDa: 7, oraA: 21, giorni: "tutti" }});
        for (const [i, fonte, eer] of [[0, "aria", 3.2], [1, "torre", 5.5]]) {{ const s = A.simula({{ q, ts: A.sorgente(c.serie, fonte, 4, q), mac: A.macchina({{ kw: 1e5, eer, fonte, min: 0.01, cd: 0 }}), tw, mese: c.ore.mese }}); out.push([t[i][3], s.kwh / c.anni]); }} }}
      return out;""")
    for mio, suo in d:
        assert mio == pytest.approx(suo, rel=1e-6)
    assert d[0][0] > d[2][0] > d[4][0]                               # acqua più calda, meno elettricità


def test_san_francesco():
    d = js("return [[2025, 1004, 5, 10], [2026, 1004, 6, 10], [2027, 1004, 0, 10], [2024, 1004, 4, 10]].map((a) => F.fascia(...a));")
    assert d == [2, 3, 3, 1]                                         # festa nazionale dal 2026
