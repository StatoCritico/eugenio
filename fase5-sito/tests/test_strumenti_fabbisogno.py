"""Strumenti della pagina Fabbisogno (edificio_analisi.js) e novità del motore (02/01/2027): casi a mano, bilancio che chiude, gemello Python."""
from __future__ import annotations

import pytest

from test_edifici_energia import CASO, SITO, node, pytestmark  # noqa: F401

TESTA = f"const X = require('{SITO}/edificio_analisi.js'), K = require('{SITO}/condensa.js'), P = require('{SITO}/psicro.js');" + CASO + """
const Q = (e, i, u) => N.bilancio(e, i, u, clima, sole), ed2 = { ...ed, perimetro: 60 };
"""


def test_vicini_e_recupero_delle_lavorazioni_a_regime():
    """Fuori 0 °C, niente sole: potenza = dispersioni × 20 K − calore dai vicini; il recupero toglie la sua quota dell'aria estratta."""
    r = node(f"const X = require('{SITO}/edificio_analisi.js');" + """
      const n = 8760, clima = { inizio: "2025-01-01T00:00:00Z", t: costante(n, 0) }, buio = Object.fromEntries([...N.SETTORI, "tetto"].map((s) => [s, new Float32Array(n)])), sup = zero(); sup.S = { lorda: 100, vetrata: 20, opaca: 80 };
      const ed = { netta: 200, volume: 540, superfici: sup, tetto: 0, pavimento: 0 }, inv = { U: { parete: 0.5, tetto: 1, pavimento: 1, finestra: 2 }, g: 0.6, ponti: 0, infiltrazione: 0.2, massa: "media" }, us = { apporti: 0, fuori: 0, rinnovo: 0, orario: [0, 24], giorni: 7, inverno: 20, attenuata: 20, estate: 26, periodo: null };
      const f = (e, u) => N.bilancio({ ...ed, ...e }, inv, { ...us, ...u }, clima, buio), p = { portata: 300, orario: [0, 24], giorni: 7 }, a = f(), v = f({ vicini: { H: 30, T: 24 } }), o = f({ vicini: { H: 30, T: 18 } }, { riscalda: false });
      console.log(JSON.stringify({ a: a.caldo[500], v: v.caldo[500], spento: o.ti[500], vic: [v.anno.vicini, o.anno.vicini], p: f({}, { processo: p }).caldo[500], r: f({}, { processo: { ...p, recupero: 0.6 } }).caldo[500], h: f({}, { processo: { ...p, recupero: 0.6 } }).H.processo }));""")
    assert r["v"] == pytest.approx(r["a"] - 30 * 4, rel=1e-3)
    h = 0.5 * 80 + 2 * 20 + 0.335 * 540 * 0.2
    assert r["spento"] == pytest.approx((30 * 18 - 0.5 * 80 * .04 * 15) / (h + 30), rel=0.01)    # alloggio spento: solo i vicini lo scaldano
    assert r["p"] - r["a"] == pytest.approx(0.335 * 300 * 20, rel=1e-3) and r["r"] - r["a"] == pytest.approx(0.4 * 0.335 * 300 * 20, rel=1e-3) and r["h"] == pytest.approx(0.4 * 0.335 * 300)
    assert min(r["vic"]) > 0


def test_gemello_python_con_vicini_e_lavorazioni():
    np = pytest.importorskip("numpy")
    import datetime as dt
    r = node(TESTA + """const x = Q({ ...ed2, vicini: { H: 200, T: 20 } }, inv, { ...us, processo: { portata: 1500, orario: [8, 16], giorni: 5, recupero: 0.5 } }), a = x.anno;
      console.log(JSON.stringify({ a, Hg: x.H.pavimento, t: clima.t, S: N.SETTORI.map((s) => Array.from(sole[s])), T: Array.from(sole.tetto), chiude: a.riscaldamento - a.raffrescamento + a.sole + a.interni + a.soleOpaco + a.vicini - a.trasmissione - a.ventilazione }));""")
    assert abs(r["chiude"]) < 0.003 * r["a"]["riscaldamento"]
    t, n, af, v = r["t"], 8760, 480, 1300
    vet, op = [5 + k for k in range(8)], [55 - k for k in range(8)]
    hp, ht, hg, hv = sum(op) * 1.1, 200 * 1.4, r["Hg"], sum(vet) * 4.5
    hb, his = .1 * (hp + ht), 15 * af
    hop = hp + ht + hg + hb
    hms = 1 / (1 / hop - 1 / his)
    cm, ca = 60 * af, max(.335 * v * 5, 5 * af)
    inf, rin, pro = .335 * v * .25, .335 * v * .8, .335 * 1500
    te = np.array(t)
    cum = np.cumsum(np.concatenate([te[-2159:], te]))
    suolo = np.concatenate([[cum[2159]], cum[2160:] - cum[:-2160]]) / 2160
    suolo = te.mean() + .35 * (suolo - te.mean())
    prog = sorted(t)[round(.004 * (n - 1))]
    pmax = 1.3 * (hop + hv + inf + rin * .7 + pro * .5) * max(5, 20 - prog)
    ti = tm = 20.0
    caldo = freddo = vicini = 0.0
    t0 = dt.datetime(2025, 1, 1, 0, 30)
    for giro in (0, 1):
        for i in range(n):
            d = t0 + dt.timedelta(hours=i)
            gma, lav = d.month * 100 + d.day, d.weekday() < 5
            dentro, inverno, fuori = lav and 7 <= d.hour < 19, gma >= 1015 or gma <= 415, t[i]
            qs = ass = 0.0
            for k in range(8):
                s = r["S"][k][i]
                qs += vet[k] * .75 * .8 * .9 * s * (.6 if s > 200 and (not inverno or ti > 25) else 1)
                ass += op[k] * 1.1 * .04 * .6 * s
            ass = hms / hop * (ass - hp * .04 * 15 + ht * .04 * (.65 * r["T"][i] - 40))
            qi, gratis = af * (12 if dentro else 1.5), not inverno and fuori < ti
            hve = inf + (.335 * v * 2 if not inverno and ti > 24 and fuori < ti - 1 else 0) + (rin * (1 - (0 if gratis else .3)) if dentro else 0) + (pro * (1 - (0 if gratis else .5)) if lav and 8 <= d.hour < 16 else 0)
            hw = 200 if inverno else 0
            a11, a22 = ca + hv + hve + his + hw, cm + his + hms
            b1, b2 = ca * ti + .5 * qi + .1 * qs + (hv + hve) * fuori + hw * 20, cm * tm + .5 * qi + .9 * qs + ass + hms * ((hp + ht + hb) * fuori + hg * suolo[i]) / hop
            det = a11 * a22 - his * his
            x1, x2, d1, d2 = (b1 * a22 + his * b2) / det, (a11 * b2 + his * b1) / det, a22 / det, his / det
            q, ob = 0.0, 20 if dentro else 16
            if inverno and x1 < ob:
                q = min((ob - x1) / d1, pmax)
            elif not inverno and dentro and x1 > 26:
                q = (26 - x1) / d1
            ti, tm = x1 + q * d1, x2 + q * d2
            if giro:
                caldo, freddo, vicini = caldo + max(q, 0) / 1000, freddo + max(-q, 0) / 1000, vicini + hw * (20 - ti) / 1000
    assert (caldo, freddo, vicini) == pytest.approx((r["a"]["riscaldamento"], r["a"]["raffrescamento"], r["a"]["vicini"]), rel=0.01)


def test_intercapedine_cassonetti_e_ponti_scritti():
    r = node(TESTA + """const l = { cm: 8, lambda: 0.04 }, f = (x, i = inv) => N.applica({ ...i, cassonettiWK: 30 }, us, x, ed).inv;
      console.log(JSON.stringify({ i: f({ parete: { ...l, posa: "intercapedine" } }).U.parete, e: f({ parete: l }).U.parete, un: f({ parete: { cm: 1, lambda: 0.3, posa: "intercapedine" } }).U.parete, c: f({ cassonetti: true }).cassonettiWK, cf: f({ cassonetti: true, finestre: { U: 1.3 } }).cassonettiWK, p: N.pontiWK(ed, f({ parete: l, pontiWK: 12 })) }));""")
    assert r["e"] == pytest.approx(1 / (1 / 1.1 + 2)) and r["i"] == pytest.approx(1 / (1 / 1.1 - .05 / .28 + 2))     # l'aria ferma non c'è più
    assert r["un"] == pytest.approx(1.1) and r["c"] == r["cf"] == pytest.approx(10) and r["p"] == 12


def test_gestione_e_orari():
    r = node(TESTA + """const b = Q(ed2, inv, us).anno.riscaldamento, parti = { ...us, parti: [{ quota: .5, uso: N.USI.uffici }, { quota: .5, uso: N.USI.residenziale }] };
      console.log(JSON.stringify({ o: [[[6, 23], -1], [[6, 23], -3], [[6, 23], 3], [[0, 24], 2], [[8, 12], -3]].map(([a, d]) => X.orarioCon(a, d)), b, g: Object.fromEntries(X.gestione(us).map((s) => [s.id, Q(ed2, inv, s.uso).anno.riscaldamento])), t: X.mutaUso(parti, () => ({ inverno: 18 })).parti.map((p) => p.uso.inverno), m: X.mutaUso(parti, () => ({ inverno: 18 }), true).parti.map((p) => p.uso.inverno), h24: X.gestione(N.USI.ospedale).map((s) => s.id) }));""")
    assert r["o"] == [[6, 22], [7, 21], [4, 24], [0, 24], [8, 12]]
    g, b = r["g"], r["b"]
    assert all(g[k] < b for k in ("gradi", "ore", "notte", "spento", "aria")) and g["spento"] < g["notte"] and g["continuo"] > b
    assert r["t"] == [18, 18] and r["m"] == [18, 20] and "notte" not in r["h24"]


def test_taratura_ritrova_la_temperatura_vera():
    """Il consumo «vero» è quello dello stesso edificio a 18,6 °C: la taratura deve ritrovarlo e dire quanto spiega ogni altro dato."""
    r = node(TESTA + """(async () => {
      const q = (s) => Q(ed2, s.inv, s.us).anno.riscaldamento, vero = q({ inv, us: X.mutaUso(us, () => ({ inverno: 18.6 })) }), x = { ed: ed2, inv, us }, f = (s) => q(s) - vero * s.eta / 0.75;
      const a = await X.taratura(x, 0.75, f), b = await X.taratura(x, 0.75, f, { noti: ["t-inverno", "u-parete"] }), alto = await X.taratura(x, 0.75, (s) => q(s) - 3 * vero), v = X.applicaIncerti(x, 0.75, {}, a.insieme.valori);
      const p = (T) => Object.fromEntries(T.righe.map((y) => [y.id, [y.valore, y.copre, y.basta]])), U = b.righe.find((y) => y.id === "U");
      console.log(JSON.stringify({ a: p(a), ins: a.insieme, resta: f(v) / f({ inv, us, eta: 0.75 }), b: b.insieme.righe.map((y) => y.id), campi: U.campi(0.9), cambia: U.cambia(0.9).inv.U, alto: alto.insieme.copre, versi: alto.righe.map((y) => y.valore - y.base) })); })();""")
    assert r["a"]["temperatura"][0] == pytest.approx(18.6, abs=0.11) and r["a"]["temperatura"][2]
    assert 0 < r["a"]["orario"][1] <= 1.1 and 0.5 <= r["a"]["aria"][0] < 1 and 0.8 <= r["a"]["U"][0] < 1 and r["a"]["rendimento"][0] > 0.75
    assert abs(r["resta"]) < 0.2 and 0 < r["ins"]["quota"] < 1
    assert "temperatura" not in r["b"] and "u-parete" not in r["campi"] and r["cambia"]["parete"] == 1.1 and r["cambia"]["tetto"] == pytest.approx(1.26)     # un dato scritto dall'utente non si tocca
    assert 0 < r["alto"] < 1 and all(v >= 0 for v in r["versi"][:4]) and r["versi"][4] <= 0                                   # oltre i limiti non va: lo dice


def test_ordine_combinazione_e_spessori():
    r = node(TESTA + """(async () => {
      const g = { a: 100, b: 60, c: 30 }, calore = (x) => 1000 - Object.keys(x).reduce((s, k) => s + g[k], 0), l = (ca, cb, cc) => [["a", ca], ["b", cb], ["c", cc]].map(([id, costo]) => ({ id, nome: id, x: { [id]: 1 }, costo }));
      const s = await X.ordine(l(null, 5, 5), calore), e = await X.ordine(l(1000, 200, 50), calore), k = await X.combinazione(l(1000, 200, 850), calore, 1100), z = await X.combinazione(l(1000, 200, 50), calore, 10);
      const f = (cm) => Q(ed2, cm ? N.applica(inv, us, { parete: { cm, lambda: 0.035 } }, ed2).inv : inv, us).anno.riscaldamento, c = X.curva(f);
      console.log(JSON.stringify({ s: s.passi.map((p) => p.id), e: [e.euro, ...e.passi.map((p) => p.id)], cum: e.passi[2].cumulato, k, z, c: c.map((y) => y.kwh), b: X.basta(c), cm: X.cmPer(1, 0.25, 0.04), persa: X.superficiePersa(300, 3, 8.5) })); })();""")
    assert r["s"] == ["a", "b", "c"] and r["e"] == [True, "c", "b", "a"] and r["cum"] == 190
    assert r["k"]["nomi"] == ["a"] and r["z"] is None                                        # b + c costano 1.050 e danno 90; a da solo ne dà 100
    d = [a - b for a, b in zip(r["c"], r["c"][1:])]
    assert all(a > b > 0 for a, b in zip(d, d[1:])) and 4 <= r["b"] <= 24                    # ogni centimetro rende meno del precedente
    assert r["cm"] == pytest.approx(12) and r["persa"] == pytest.approx(10)


def test_piani_lati_e_distacco():
    r = node(TESTA + """const tot = (f) => f.reduce((a, [y, k]) => a + k * Object.values(Q(y.ed, y.inv, us).H).reduce((p, q) => p + q, 0), 0), e = { ...ed2, interne: 30, sopra: "freddo", falde: 220, volumeSottotetto: 250 }, i = { ...inv, pontiWK: 90, cassonettiWK: 12 }, intero = Object.values(Q(e, i, us).H).reduce((p, q) => p + q, 0);
      const g = X.gruppi(4).map(([t, k]) => [X.piano(e, i, 4, t), k, Q(X.piano(e, i, 4, t).ed, X.piano(e, i, 4, t).inv, us).anno.riscaldamento]);
      const calori = { terra: 120, intermedio: 100, ultimo: 180 }, o = { calori, n: 4, tipo: "ultimo", quota: 0.5, fissa: 0.3, etaPrima: 0.8, etaDopo: 0.8 }, d = X.distacco(o), p = X.distacco({ ...o, etaDopo: d.pareggio, daiVicini: 0 });
      console.log(JSON.stringify({ intero, piani: tot(g), q: g.map((x) => x[2]), lati: tot([[X.meta(e, i, true), 1], [X.meta(e, i, false), 1]]), gr: [1, 2, 3].map((n) => X.gruppi(n).map((x) => x[0])), d, p }));""")
    assert r["piani"] == pytest.approx(r["intero"]) == pytest.approx(r["lati"])              # i pezzi rifanno l'edificio intero
    assert r["q"][1] < min(r["q"][0], r["q"][2]) and r["gr"] == [["unico"], ["terra", "ultimo"], ["terra", "intermedio", "ultimo"]]
    d = r["d"]
    assert (d["tot"], d["suo"], d["prima"], d["dopo"]) == pytest.approx((500, 90, 625, 512.5))
    assert d["suoPrima"] == pytest.approx(625 * (.3 / 8 + .7 * 90 / 500)) and d["suoDopo"] == pytest.approx(512.5 * .3 / 8)
    assert d["restoPrima"] + d["suoPrima"] == pytest.approx(625) and r["p"]["restoDopo"] == pytest.approx(r["p"]["restoPrima"])


def test_nicchie_umidita_e_quota_fissa():
    r = node(TESTA + """console.log(JSON.stringify({ w: [X.usoQuota({ processo: { portata: 2000 }, potenza: 8 }, 0.25)].flatMap((y) => [y.processo.portata, y.potenza]), u: X.uNicchia(1), d: X.umiditaDopo({ ti: 20, ur: 50, te: 5, urEst: 80, nPrima: 0.5, nDopo: 0.25 }, P), p: [P.psat(20), P.psat(5)], q: X.quotaFissa({ spesa: 10000, fissa: 0.3, calo: 0.4, appartamenti: 10 }) }));""")
    assert r["w"] == [500, 2] and r["u"] == pytest.approx(1 / (.17 + .415))
    pi, pe = .5 * r["p"][0], .8 * r["p"][1]
    assert r["d"] == pytest.approx(100 * (pe + 2 * (pi - pe)) / r["p"][0])
    q = r["q"]
    assert q["dopo"] == 7200 and q["righe"][1]["percento"] == q["righe"][1]["importo"] == 720      # nella media le due regole coincidono
    assert q["righe"][0]["importo"] == pytest.approx((3000 + .3 * 4200) / 10) and q["righe"][2]["percento"] == pytest.approx((2160 + 2 * 5040) / 10)
