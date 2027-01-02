"""Gruppi frigo, calcoli 18–23 (sito/pdc_frigo_a.js): esempi svolti a mano, bilanci, versi e confronto con batterie_aria.js, in node."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
SITO = QUI.parent / "sito"
TESTA = f"""
const T = require({json.dumps(str(QUI / 'pdc_node.js'))}), F = require({json.dumps(str(SITO / 'pdc_frigo_a.js'))});
const P = require({json.dumps(str(SITO / 'psicro.js'))}), BA = require({json.dumps(str(SITO / 'batterie_aria.js'))});
const S = Object.fromEntries(F.strumenti.map((s) => [s.id, s])), x = T.contesto();
const calc = (id, c = {{}}, k = x) => S[id].calcola(T.PAG.valori(S[id], c), k);
const cifra = (r, t) => r.cifre.find((y) => y.et.includes(t)).v;
const tab = (r, t) => r.tabelle.find((y) => y.titolo.startsWith(t)).righe;
"""


def js(corpo: str):
    r = subprocess.run(["node", "-e", TESTA + f"console.log(JSON.stringify((() => {{ {corpo} }})()));"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_controllo_generale():
    r = subprocess.run(["node", str(QUI / "pdc_node.js"), str(SITO / "pdc_frigo_a.js")], capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout)
    assert sorted(y["n"] for y in d.values()) == list(range(18, 24))
    assert all(not y["errori"] for y in d.values()), {k: y["errori"] for k, y in d.items()}


def test_resa_di_carnot():
    d = js("""const m = F.macchina({ kw: 400, eer: 3.1, fonte: "aria", tipo: "gradini", min: 0.25 }), w = F.macchina({ kw: 400, eer: 5, fonte: "torre" });
      return { eta: m.eta, targa: m.eer(35), e25: m.eer(25), e10: m.eer(10), e13: m.eer(13), tw10: m.eer(35, 10), cap45: m.cap(45), cap10: m.cap(35, 10), w: w.eer(30) };""")
    assert d["eta"] == pytest.approx(3.1 * 44 / 276.15, rel=1e-9) and d["targa"] == pytest.approx(3.1)
    assert d["e25"] == pytest.approx(3.1 * 44 / 34, rel=1e-9)                       # condensazione da 47 a 37 °C
    assert d["e10"] == d["e13"]                                                     # condensazione mai sotto 25 °C
    assert d["tw10"] / 3.1 - 1 == pytest.approx(279.15 / 276.15 * 44 / 41 - 1, rel=1e-9) and 0.08 < d["tw10"] / 3.1 - 1 < 0.09
    assert d["cap45"] == pytest.approx(360) and d["cap10"] == pytest.approx(436) and d["w"] == pytest.approx(5)


def test_carico_parziale():
    d = js("""const i = F.macchina({ kw: 1, eer: 3, fonte: "aria", tipo: "inverter", min: 0.25, guad: 0.2 }), c = F.macchina({ kw: 1, eer: 3, fonte: "aria", tipo: "gradini", min: 0.5, punti: [{ f: 0.5, ts: 25, eer: 3 * 44 / 34 * 1.1 }] });
      return { g: [0.375, 0.5, 1, 0.1].map((f) => F.gradini(f, 4, 0.15)), i: [1, 0.25, 0.125].map(i.f), c: [1, 0.5, 0.75].map(c.f) };""")
    assert d["g"][0] == pytest.approx(1.5 / (1 + 0.5 / 0.925)) and d["g"][1] == d["g"][2] == 1      # solo il gradino che alterna perde
    assert d["g"][3] == pytest.approx(1 - 0.15 * 0.6)
    assert d["i"] == pytest.approx([1, 1.2, 1.2 * 0.925])
    assert d["c"][:2] == pytest.approx([1, 1.1]) and d["c"][2] == pytest.approx(1.05 * 1.5 / (1 + 0.5 / 0.925))


def test_consumo_bilancio():
    d = js("""const r = calc("consumo", { prezzo: 0.2 }), t = tab(r, "Tre letture"), c = tab(r, "Resa per carico"), caldo = calc("consumo", {}, T.casi.caldo());
      return { t, ore: cifra(r, "di funzionamento"), sommaOre: c.reduce((s, y) => s + y[1], 0), Q: c.reduce((s, y) => s + y[2], 0), caldo: cifra(caldo, "elettricità con"), mite: cifra(r, "elettricità con"), c12: cifra(calc("consumo", { tw: 12 }), "EER medio della macchina"), c7: cifra(r, "EER medio della macchina") };""")
    for _, resa, mwh, _, _ in d["t"]:
        assert resa * mwh == pytest.approx(d["Q"], rel=1e-6)
    assert d["sommaOre"] == pytest.approx(d["ore"]) and d["caldo"] > d["mite"] and d["c12"] > d["c7"]


def test_batteria_fredda_contro_modello_completo():
    """L'acqua più calda che basta, messa nel modello ε-NTU di batterie_aria.js, dà davvero l'umidità voluta."""
    d = js("""const p = 101325, x1 = P.xDaUR(33, 50, p), x2 = P.xDaUR(13, 95, p), m = 20000 / 3600 / P.volume(13, x2, p), c = F.tarata({ t1: 33, x1, t2: 13, x2, wIn: 7, wOut: 12, m, p });
      const v = BA.verifica({ tipo: "fredda", misure: { aria: { t1: 33, x1, t2: 13, x2, m }, acqua: { wIn: 7, wOut: 12 }, p } }).modello, pr = F.acquaMassima(c, 33, x1, 13, x2);
      return { progetto: pr.tw, quota: F.quotaAcqua(c, pr, pr.tw), nulla: F.acquaMassima(c, 15, 0.006, 16, 0.0104), casi: [[33, 50], [30, 60], [26, 70], [22, 85], [20, 90]].map(([t, ur]) => { const x = P.xDaUR(t, ur, p), r = F.acquaMassima(c, t, x, 16, 0.0104), z = BA.resa(v, { m, t, x, p, wIn: r.tw, Cw: v.Cw }); return [r.tw, r.xo, z.x, r.Q, z.Q, F.quotaAcqua(c, r, r.tw), F.quotaAcqua(c, r, 7)]; }) };""")
    assert d["progetto"] == pytest.approx(7, abs=0.01) and d["quota"] == pytest.approx(1, abs=0.01) and d["nulla"] is None
    for tw, xo, xz, q, qz, g, g7 in d["casi"]:
        assert 7 < tw < 15 and xo == pytest.approx(xz, abs=1e-4) and q == pytest.approx(qz, rel=0.02)
        assert g == pytest.approx(1) and g7 < 1                                     # più acqua fredda = meno portata


def test_acqua_risparmio():
    d = js("""const r = calc("acqua"), f = calc("acqua", { pompe: "fissa" }), secca = calc("acqua", { ura: 40, vapore: 5 }); return { regola: [20, 27.5, 35].map(F.regolaAria), r: tab(r, "Modi"), f: tab(f, "Modi"), s: tab(secca, "Modi"), a: secca.avvisi.map((y) => y.testo).join(" ") };""")
    assert d["regola"] == [10, 8.5, 7]
    for t in (d["r"], d["f"]):
        assert t[0][3] == 0 and t[-1][3] >= max(y[3] for y in t if y[4] == 0) - 1e-9
        assert all(a[1] > b[1] for a, b in zip(t[:6], t[1:6]))                      # acqua fissa più calda → meno elettricità al frigo
        per_grado = (1 - t[1][1] / t[0][1]) * 100
        assert 2.5 < per_grado < 5
    assert d["s"][-2][4] > d["r"][-2][4] and "temperatura esterna non va bene" in d["a"]


def test_combinazione_a_mano():
    """Due macchine da 100 kW, EER 4 a pieno carico; la A è a tutto o niente, la B regola e rende il 20 % in più al 25 %."""
    d = js("""const f = (tipo, min, guad) => ({ aux: 2, fonte: "aria", mac: F.macchina({ kw: 100, eer: 4, fonte: "aria", tipo, min, guad, cd: 0.15 }) }), M = [f("gradini", 1, 0), f("inverter", 0.25, 0.2)], c = (b, q, p) => F.combinazione(b, q, [100, 100], [4, 4], M, p);
      return { no: c(1, 150), pari: c(3, 125, true), meglio: c(3, 125), sola: c(2, 100) };""")
    assert d["no"] is None and d["sola"]["w"] == pytest.approx(27)
    pari = 4 + 62.5 / (4 * (1 - 0.15 * 0.375)) + 62.5 / (4 * (1 + 0.2 * 0.375 / 0.75))
    assert d["pari"] == {"w": pytest.approx(pari), "modo": 0}
    assert d["meglio"] == {"w": pytest.approx(4 + 25 + 25 / 4.8), "modo": 2}        # A piena, B al 25 %


def test_sequenza_e_riserva():
    d = js("""const v = T.PAG.valori(S.sequenza), M = v.macchine.map((m) => ({ nome: m.nome, aux: m.aux, fonte: m.fonte, mac: F.macchina({ ...m, min: m.minimo / 100, cd: 0.15, guad: 0.15 }) }));
      const t = x.serie.t, q = Float64Array.from(t, (y) => 150 + Math.max(0, y - 18) * 60), r = F.sequenza(M, q, t, null, 7, 0); let esatto = 0;
      for (let i = 0; i < q.length; i++) { const caps = M.map((m) => m.mac.cap(t[i], 7)), e = M.map((m) => m.mac.eer(t[i], 7)); let w = Infinity; for (let b = 1; b < 8; b++) { const z = F.combinazione(b, q[i], caps, e, M); if (z && z.w < w) w = z.w; } esatto += w; }
      const c = new Float32Array([35, 35, 20]), ris = F.riserva(M, new Float64Array([1300, 900, 0]), c, null, 7, 0.5);
      return { m: r.migliore.kwh, o: r.ordine.kwh, t: r.tutte.kwh, esatto, freddo: r.freddo, q: q.reduce((a, b) => a + b, 0), ris, avv: F.sequenza(M, q, t, null, 7, 0.3).migliore.avv, avv0: r.migliore.avv };""")
    assert d["m"] == pytest.approx(d["esatto"], rel=0.005) and d["m"] < d["o"] < d["t"]      # griglia contro conto esatto
    assert d["freddo"] == pytest.approx(d["q"], rel=0.005) and d["avv"] <= d["avv0"]
    tutte, a, _, c = d["ris"]
    assert tutte["ore"] == 0 and (a["ore"], a["kwh"], a["kw"], a["oreC"]) == (1, 300, 300, 0) and (c["ore"], c["kw"]) == (1, 100)


def test_recupero_e_accumulo():
    d = js("""const r = F.recupera([10, 0, 5], [4, 5, 5], 3), s = F.recupera([10, 0, 5], [4, 5, 5], 0); return { u: Array.from(r.usato), z: Array.from(r.resto), c: r.coperto, s: r.rimasto, c0: s.coperto };""")
    assert d == {"u": [7, 0, 5], "z": [0, 2, 0], "c": 12, "s": 0, "c0": 9}
    d = js("""const v = { caldo: 0, post: 0, accumulo: 0 }, base = calc("polivalente"), solo = calc("polivalente", { ...v, continuo: 20, fisso: 0 }), cald = calc("polivalente", { twc: 60 });
      return { b: tab(base, "Sei"), s: tab(solo, "Sei"), e: tab(base, "Energia"), eer: cifra(base, "EER in recupero"), c: cifra(cald, "EER in recupero") };""")
    assert d["eer"] == pytest.approx(3.1 * 44 / 276.15 * 276.15 / 47, rel=1e-6) and d["c"] < d["eer"]
    el = {r[0].split(" (")[0]: r for r in d["b"]}
    assert el["Polivalente"][1] < el["Frigo e pompa di calore separati"][1] and el["Frigo con recupero totale + caldaia"][2] < el["Frigo con desurriscaldatore + caldaia"][2] < el["Frigo + caldaia"][2]
    assert el["Frigo + caldaia"][2] * 0.92 == pytest.approx(d["e"][1][1], rel=1e-6)     # tutto il caldo dalla caldaia
    assert d["s"][0][3] < 60                                                        # senza carico notturno di freddo il recupero non copre tutto


def test_batteria_calda():
    d = js("""const b = F.batteriaCalda({ t1: 12, t2: 30, w1: 80, w2: 60 }), M = BA.verifica({ tipo: "calda", misure: { aria: { t1: 12, x1: 0.008, t2: 30, m: 5 }, acqua: { wIn: 80, wOut: 60 }, p: 101325 } }).modello, w = b.acquaMinima(13, 20), k = b.superficie(13, 35, 20);
      return { t: b.uscita(12, 80), r: b.ritorno(12, 80), w, tw: b.uscita(13, w), k, tk: b.uscita(13, 35, k), no: b.superficie(13, 20, 21) === Infinity, c: [35, 45, 60].map((y) => [b.uscita(13, y), BA.resa(M, { m: 5, t: 13, x: 0.008, p: 101325, wIn: y, Cw: M.Cw }).t]) };""")
    assert d["t"] == pytest.approx(30) and d["r"] == pytest.approx(60) and d["tw"] == pytest.approx(20) and d["tk"] == pytest.approx(20) and d["k"] > 1 and d["no"]
    for a, b in d["c"]:
        assert a == pytest.approx(b, abs=0.05)
    assert 35 < d["w"] < 45


def test_post_bilancio():
    d = js("""const a = calc("post"), b = calc("post", { recupero: "desurr" }), c = calc("post", { twc: 32 }); return { a: tab(a, "Bilancio"), cop: [a, b, c].map((r) => cifra(r, "coperto")), gas: cifra(a, "gas evitato"), frasi: [a.frase, c.frase] };""")
    v = [r[1] for r in d["a"]]
    assert v[2] == pytest.approx(v[3] + v[4]) and d["gas"] == pytest.approx(v[3] / 0.8)
    assert d["cop"][0] > d["cop"][1] and d["cop"][0] > d["cop"][2] and "La batteria regge" in d["frasi"][0] and "non regge" in d["frasi"][1]


def test_sostituzione():
    d = js("""const v = { prezzo: 0.2, spesa: 60000 }, r = calc("sostituzione", v), t = tab(r, "Quattro"), q = tab(r, "Carico")[0][1], oggi = q / t[2][1] * 1000, m = calc("sostituzione", { ...v, v_misura: 2 * oggi });
      const stessa = calc("sostituzione", { n_kw: 360, n_eer: 2.6, n_tipo: "gradini", n_min: 50, n_seer: null });
      return { c: [F.convenienza(5000, 40000, 0, 10), F.convenienza(5000, 40000, 0.03, 15)], mai: F.convenienza(-1, 10, 0, 5).rientro === Infinity, t, q, doppio: tab(m, "Quattro")[2][3], r: cifra(r, "risparmio calcolato"), stessa: cifra(stessa, "risparmio calcolato") };""")
    assert d["c"][0] == {"rientro": 8, "van": 10000, "massimo": 50000} and d["c"][1]["massimo"] == pytest.approx(5000 * 11.93794, rel=1e-5) and d["mai"]
    for riga in d["t"]:
        assert riga[3] == pytest.approx(d["q"] / riga[1] - d["q"] / riga[2])
    assert d["t"][0][3] > d["t"][2][3] > d["t"][3][3] and d["doppio"] == pytest.approx(2 * d["r"], rel=1e-6) and d["stessa"] == pytest.approx(0, abs=1e-9)


def test_dieci_anni_veloci():
    t = js("""const c = T.contesto(14, 10, 87600), o = {}; for (const s of F.strumenti) { const v = T.PAG.valori(s); s.calcola(v, c); const a = Date.now(); s.calcola(v, c); o[s.id] = Date.now() - a; } return o;""")
    assert max(t.values()) < 900, t                                                 # obiettivo 300 ms; margine per macchine lente


def test_consigli_non_invertiti():
    """Valore fisso che consuma più di oggi, targa non prudente, risparmio tutto sulla carta: la frase segue i numeri."""
    d = js("""const c = T.casi.caldo(), a = calc("acqua", { pompa: 200, b_w2: 15, tw_max: 9 }, c), n = calc("acqua"), t = calc("consumo", { tw: 5, t_zero: 28, minimo: 100 }, c), u = calc("consumo"), s = calc("sostituzione", { n_eer: 2.7, n_tipo: "gradini", n_min: 100 });
      return { a: a.frase, fissi: tab(a, "Modi").slice(1, -2).map((y) => y[3]), n: n.frase, t: tab(t, "Tre"), avv: t.avvisi.map((y) => y.testo).join(" "), u: tab(u, "Tre"), s: s.frase, q: cifra(s, "sulla carta") };""")
    assert max(d["fissi"]) < 0 and "non conviene" in d["a"] and "si risparmiano" not in d["a"]
    assert "si risparmiano" in d["n"]
    assert d["t"][1][1] < 3.1 and d["t"][2][0] == "Resa di targa" and "lettura prudente è il conto ora per ora" in d["avv"]
    assert d["u"][2][0] == "Resa di targa, prudente"
    assert d["q"] == 100 and "102" not in d["s"] and "in più di quella di oggi" in d["s"]
