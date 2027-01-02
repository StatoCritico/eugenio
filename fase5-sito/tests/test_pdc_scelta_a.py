"""Pompe di calore › Scelta e taglia, calcoli 1–6: esempi svolti a mano, bilanci e versi contro le funzioni pure (node). Nessuna rete."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
SITO = QUI.parent / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
TESTA = f"""
const A = require({json.dumps(str(SITO / 'pdc_scelta_a.js'))}), B = require({json.dumps(str(SITO / 'pdc_base.js'))}), N = require({json.dumps(str(QUI / 'pdc_node.js'))});
const S = (id) => A.strumenti.find((s) => s.id === id), ctx = N.contesto(12, 11), fai = (id, c = {{}}) => S(id).calcola(JSON.parse(JSON.stringify(N.PAG.valori(S(id), c))), ctx);
const LC = {{ picco: 10, t_progetto: -5, t_zero: 16, mandata: 45, mesi: "ott-apr" }};
"""


def node(codice: str):
    r = subprocess.run(["node", "-e", TESTA + codice], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_ogni_calcolo_regge_partenza_e_limiti():
    r = subprocess.run(["node", str(QUI / "pdc_node.js"), str(SITO / "pdc_scelta_a.js")], capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout)
    assert [x["n"] for x in d.values()] == [1, 2, 3, 4, 5, 6] and all(x["errori"] == [] and len(x["titolo"]) <= 42 for x in d.values()), d


# ------------------------------------------------------------------ 2
def test_radiatore_svolto_a_mano():
    """1.500 W con radiatori da 2.000 W a ΔT 50: ΔT = 50·0,75^(1/1,3) = 40,07; con salto 10 K la mandata è 65,1 °C.
    A 50 °C ΔT = 25, fattore 0,5^1,3 = 0,4061: 812 W, mancano 688 W, 40,6 W per elemento → 17."""
    r = node("""const q = { carico: 1500, resa: 2000, elemento: 100 }; console.log(JSON.stringify({ tm: A.acquaMedia(1500, 2000, 20, 1.3), f: A.fattoreResa(50, 10, 20, 1.3), e: A.elementiInPiu(q, 50, 10, 20, 1.3), zero: A.elementiInPiu(q, 66, 10, 20, 1.3), mai: A.elementiInPiu(q, 25, 10, 20, 1.3) === Infinity }))""")
    assert r["tm"] == pytest.approx(60.07, abs=0.01) and r["f"] == pytest.approx(0.4061, abs=1e-4)
    assert (r["e"], r["zero"], r["mai"]) == (17, 0, True)


def test_prova_in_un_giorno_freddo_torna_al_progetto():
    r = node("""const c = { ti: 20, dt: 40, salto: 10, n: 1.3 }, phi = (16 - 4) / 21, p = A.daProva({ tZero: 16, tProgetto: -5, ti: 20, teProva: 4, mandata: A.mandataPhi(phi, c), salto: 10 * phi, tiProva: 20, n: 1.3 });
      const g = A.rettaCentralina(c), scarti = []; for (let k = 0; k <= 50; k++) { const f = k / 50; scarti.push(g.mite + (g.freddo - g.mite) * f - A.mandataPhi(f, c)); } console.log(JSON.stringify({ p, g, scarti }))""")
    assert r["p"]["dt"] == pytest.approx(40) and r["p"]["salto"] == pytest.approx(10)
    assert r["g"]["freddo"] == pytest.approx(65) and r["g"]["mite"] == pytest.approx(65 - 40 / 1.3 - 5)
    assert min(r["scarti"]) > -1e-9 and r["scarti"][-1] == pytest.approx(0, abs=1e-9)           # mai sotto la curva vera


def test_ore_coperte_crescono_e_gli_elementi_abbassano_l_acqua():
    r = node("""const a = fai("radiatori"), b = fai("radiatori", { obiettivo: 60 }); console.log(JSON.stringify({ q: a.tabelle[1].righe.map((x) => x[1]), a: a.cifre[2].v, b: b.cifre[2].v, scop: a.cifre[3].v, meglio: a.cifre[4].v }))""")
    assert r["q"] == sorted(r["q"]) and 0 < r["q"][0] < r["q"][-1] <= 100
    assert r["a"] > r["b"] > 0 and r["meglio"] > r["scop"]


def test_dopo_l_isolamento_serve_acqua_meno_calda():
    """Dispersione al 70 %: ΔT 40·0,7^(1/1,3) = 30,4; salto 7 K; mandata 20 + 30,4 + 3,5 = 53,9 °C invece di 65. 117 W a ΔT 50 → 41 W a 22,5."""
    r = node("""const c = { ti: 20, dt: 40, salto: 10, n: 1.3 }; console.log(JSON.stringify([A.mandataIsolata(0.7, c), A.mandataIsolata(1, c), 117 * A.fattoreResa(42.5 + 2.5, 5, 20, 1.3)]))""")
    assert r[0] == pytest.approx(20 + 40 * 0.7 ** (1 / 1.3) + 3.5) and r[1] == pytest.approx(65) and r[2] == pytest.approx(41.5, abs=0.2)


def test_continuo_o_a_orari():
    r = node("""const c = { ti: 20, dt: 35, salto: 10, n: 1.3 }, P = A.profilo(ctx.serie, ctx.ore, { ...LC, picco: 1 }); P.ora = ctx.ore.ora;
      const f = (calo, tau = 50) => A.gestione(P, c, { da: 6, a: 22, calo, tau, cop: 4.3, tZero: 16, tProgetto: -5 }); console.log(JSON.stringify({ c: f(0), m: f(1), s: f(Infinity), leggera: f(Infinity, 20), q: P.q.reduce((a, b) => a + b, 0) }))""")
    c, m, s = r["c"], r["m"], r["s"]
    assert c["calore"] == pytest.approx(r["q"], rel=0.01)                            # sempre acceso = carico a regime
    assert c["calore"] > m["calore"] > s["calore"] > r["leggera"]["calore"] and c["scop"] > s["scop"] and c["acqua"] < s["acqua"]


# ------------------------------------------------------------------ 3
def test_taglia_come_la_simulazione_comune():
    """Le ore calcolate una volta per tutte danno gli stessi totali di simulaPdc di pdc_base.js."""
    r = node("""const P = A.profilo(ctx.serie, ctx.ore, LC), m = { kw: 9, cop: 4.3, pmin: 3, freddo: null }, a = A.provaTaglia(P, m, LC);
      const b = B.simulaPdc({ t: ctx.serie.t, ur: ctx.serie.ur, p: ctx.serie.p, q: P.q, kw: 9, cop: 4.3, pmin: 3, acqua: (te) => B.curvaAcqua(te, { mandata: 45, tProgetto: -5 }) });
      const c = A.provaTaglia(P, { ...m, freddo: 9 }, LC); console.log(JSON.stringify({ a, b: [b.calore, b.elettrica, b.integrazione, b.oreInt, b.oreMin], c: c.int, tot: P.q.reduce((s, x) => s + x, 0) }))""")
    a = r["a"]
    assert [a["calore"], a["el"], a["int"]] == pytest.approx(r["b"][:3], rel=1e-5) and [a["oreInt"], a["oreMin"]] == r["b"][3:]
    assert a["calore"] + a["int"] == pytest.approx(r["tot"], rel=1e-9) and r["c"] < a["int"]


def test_temperatura_in_casa_a_regime():
    """Fuori sempre −5 °C, carico 10 kW (H = 10/21 kW/K), macchina che dà 8 kW: la casa si ferma 2/H = 4,2 °C sotto i 20."""
    r = node("""const n = 2000, P = { te: new Float32Array(n).fill(-5), tw: new Float32Array(n).fill(45), perd: new Float32Array(n), acceso: new Uint8Array(n).fill(1), q: new Float64Array(n).fill(10), n }, o = { ...LC, ti: 20, soglia: 19, tau: 50 };
      const kw = (x) => x / B.potenzaRel(-5, 45); console.log(JSON.stringify([A.temperaturaCasa(P, { kw: kw(8), cop: 4 }, o), A.temperaturaCasa(P, { kw: kw(10), cop: 4 }, o)]))""")
    assert r[0]["min"] == pytest.approx(20 - 2 * 21 / 10, abs=1e-6)
    # sotto 19 dopo −50·ln(1 − 1/4,2) = 13,6 ore
    assert 2000 - r[0]["sotto"] == math.floor(-50 * math.log(1 - 1 / 4.2))
    assert r[1]["min"] == pytest.approx(20) and r[1]["sotto"] == 0


def test_criteri_e_inerzia():
    r = node("""const P = A.profilo(ctx.serie, ctx.ore, LC), br = A.brinaMedia(P), f = (tau) => A.criteri(P, 4.3, { ...LC, ti: 20, soglia: 19, ammesse: 10, tau }, 1, br), a = f(20), b = f(100);
      const t = fai("taglie"); console.log(JSON.stringify({ a, b, biv: t.tabelle[0].righe.map((x) => x[3]), cop: t.tabelle[0].righe.map((x) => x[4]), min: t.tabelle[1].righe.map((x) => x[1]) }))""")
    assert r["a"]["picco"] == pytest.approx(r["b"]["picco"]) and r["a"]["ora"] > r["b"]["ora"]    # casa pesante: basta meno potenza
    assert r["cop"] == sorted(r["cop"]) and r["min"] == sorted(r["min"])
    num = [x for x in r["biv"] if not isinstance(x, str)]
    assert num == sorted(num, reverse=True)


# ------------------------------------------------------------------ 4
def test_pareggio_e_rendimento():
    """0,25 €/kWh, 1,00 €/Smc, rendimento 1,00: COP di pareggio = 0,25·9,525 = 2,381."""
    r = node("""const c = { r30: 1.06, r60: 0.96 }; console.log(JSON.stringify([A.copPareggio(0.25, 1, 1), A.rendCaldaia(30, c), A.rendCaldaia(45, c), A.rendCaldaia(75, c)]))""")
    assert r == pytest.approx([2.38125, 1.06, 1.01, 0.96])
    assert node("console.log(A.copPareggio(0.25, 1.1, 0.97))") == pytest.approx(2.1, abs=0.01)


def test_ora_ibrida_svolta_a_mano():
    """10 kW, acqua 50/40, pompa che dà la metà: esce a 45 °C, la caldaia riceve 45 °C e dà 5 kW con rendimento 1,01."""
    r = node("""const te = 0, c = 4, kw = 5 / B.potenzaRel(te, 45), o = { picco: 10, salto: 10, kw, cop: c, limite: null, twMax: 55, r30: 1.06, r60: 0.96 };
      const m = B.pompa({ cop: c, ts: 7, tw: 35 }); console.log(JSON.stringify({ h: A.oraIbrida(te, 10, 50, 0, o), cop: m.cop(0, 45), spenta: A.oraIbrida(te, 10, 50, 0, { ...o, limite: 2 }), calda: A.oraIbrida(te, 10, 50, 0, { ...o, kw: 100, twMax: 42 }) }))""")
    h = r["h"]
    assert h["pompa"] is None and h["sola"] == pytest.approx(10 / (1.06 - 0.10 / 3))
    assert h["d"] == pytest.approx(5, abs=0.02) and h["el"] == pytest.approx(h["d"] / r["cop"], rel=2e-3) and h["gas"] == pytest.approx((10 - h["d"]) / 1.01, rel=1e-3)
    assert r["spenta"]["d"] == 0 and r["spenta"]["gas"] == h["sola"]
    assert r["calda"]["d"] == pytest.approx(2)                                       # preriscaldo: (42 − 40)/(50 − 40)


def test_ibrido_chiude_e_va_nel_verso_giusto():
    r = node("""const v = { ...LC, mandata: 60 }, P = A.profilo(ctx.serie, ctx.ore, v), o = { picco: 10, salto: 10, kw: 9, cop: 4.2, limite: null, twMax: 55, r30: 1.06, r60: 0.96 }, I = A.ibrido(P, o);
      const s = (ts, m) => I.con(ts, m); console.log(JSON.stringify({ cal: I.calore, sola: I.sola, a: [-15, 0, 5].map((t) => s(t, "a")), p: [-15, 0, 5].map((t) => s(t, "p")), ist: [0, 2, 5].map((h) => I.alterna(5, h)), rip: I.alterna(5, 0) }))""")
    for a, p in zip(r["a"], r["p"]):
        assert p["d"] >= a["d"] and 0 <= a["d"] <= r["cal"]
    assert [x["d"] for x in r["p"]] == sorted((x["d"] for x in r["p"]), reverse=True) and r["sola"]["d"] == 0
    assert r["rip"]["el"] == pytest.approx(r["a"][2]["el"], rel=1e-6) and r["rip"]["gas"] == pytest.approx(r["a"][2]["gas"], rel=1e-6)   # somma a gruppi = ora per ora
    c = [x["cambi"] for x in r["ist"]]
    assert c[0] >= c[1] >= c[2] > 0


def test_temperatura_che_costa_meno_segue_i_prezzi():
    r = node("""const f = (e, g) => { const r = fai("caldaia", { p_el: e, p_gas: g, kw: 20, mandata: 50 }); return [r.cifre[1].v === -Infinity || r.cifre[1].v === "mai" ? -99 : r.cifre[1].v, r.tabelle[1].righe[0][1]]; }; console.log(JSON.stringify([f(0.1, 1.5), f(0.3, 1), f(0.9, 0.5)]))""")
    assert r[0][1] == "mai" and r[0][0] == -99 and r[2][1] >= 14
    assert r[1][1] == pytest.approx(r[1][0], abs=1.5)                                # il minimo della spesa cade dove il COP è pari


# ------------------------------------------------------------------ 5
def test_due_macchine_in_serie():
    """4 e 4,3 → 2,36; 5 e 5 → 2,78; 3,2 e 4 → 2,06; 3,5 e 4,5 → 2,25 e per 350 kW il primo stadio vale 272 kW."""
    r = node("""console.log(JSON.stringify([[4, 4.3], [5, 5], [3.2, 4], [3.5, 4.5]].map(([a, b]) => A.stadi(350, a, b))))""")
    assert [round(x["cop"], 2) for x in r] == [2.36, 2.78, 2.06, 2.25] and r[3]["q1"] == pytest.approx(272.2, abs=0.1)
    for x in r:
        assert x["el"] == pytest.approx(350 / x["cop"]) and x["q1"] + x["el2"] == pytest.approx(350)


def test_serie_ottima_preriscaldo_e_gruppi():
    r = node("""const v = N.PAG.valori(S("due-in-serie")), M = A.macchineSerie(v), best = M.serie(0, 70, 0), prova = []; for (let t = 15; t <= 45; t++) prova.push(M.serie(0, 70, 0, t).cop);
      const P = A.profilo(ctx.serie, ctx.ore, v), G = A.gruppi(P); let e1 = 0, e2 = 0, q = 0; for (let i = 0; i < P.n; i++) if (P.q[i] > 0) { q += P.q[i]; e1 += P.q[i] / M.serie(P.te[i], P.tw[i], P.perd[i]).cop; } for (const g of G) e2 += g.q / M.serie(g.te, g.tw, g.perd).cop;
      console.log(JSON.stringify({ best, prova, mite: M.serie(12, 35, 0), pre: M.prima(0, 70, 50, 0), c55: B.pompa({ cop: 4, ts: 7, tw: 35 }).cop(0, 55), blocco: M.prima(0, 70, 60, 0), e1, e2, q, qg: G.reduce((s, g) => s + g.q, 0) }))""")
    assert r["best"]["cop"] == pytest.approx(max(r["prova"])) and r["mite"]["c2"] is None      # con acqua tiepida lavora solo la prima
    assert r["pre"] == pytest.approx(1 / (0.25 / r["c55"] + 0.75)) and r["blocco"] == 1           # (55 − 50)/(70 − 50) = 25 %
    assert r["qg"] == pytest.approx(r["q"], rel=1e-9) and r["e2"] == pytest.approx(r["e1"], rel=3e-3)


# ------------------------------------------------------------------ 6
def test_cop_di_sistema():
    """20,1 kW di calore con 4,26 kW elettrici e 1,3 kW di pompe: da 4,72 a 3,62. Con 10 % di calore perso in più la macchina consuma il 10 % in più."""
    r = node("""const q = 20.1, cop = 20.1 / 4.26, z = { w: 0, ore: 0 }, pompe = [{ nome: "p", w: 1300, ore: 1, compresa: false }];
      console.log(JSON.stringify({ a: A.copSistema({ q, cop, pompe, attesa: z, perdite: [] }), b: A.copSistema({ q, cop, pompe: [{ ...pompe[0], compresa: true }], attesa: z, perdite: [] }), c: A.copSistema({ q: 1000, cop: 4, pompe: [], attesa: z, perdite: [{ nome: "s", w: 200, ore: 1000, recupero: 0.5 }] }), tutto: A.copSistema({ q: 1000, cop: 4, pompe, attesa: { w: 10, ore: 1000 }, perdite: [{ nome: "s", w: 100, ore: 1000, recupero: 0 }] }) }))""")
    assert r["a"]["cop"] == pytest.approx(20.1 / 5.56) and r["b"]["cop"] == pytest.approx(20.1 / 4.26)
    assert r["c"]["el"] == pytest.approx(275) and r["c"]["cop"] == pytest.approx(4 / 1.1)
    t = r["tutto"]
    assert t["el"] == pytest.approx(250 + 25 + 1.3 + 10) and t["voci"][-1]["cop"] == pytest.approx(t["cop"]) and all(x["senza"] > t["cop"] for x in t["voci"])


def test_testi_pubblici_senza_riferimenti_interni():
    s = (SITO / "pdc_scelta_a.js").read_text(encoding="utf-8").lower()
    assert not any(x in s for x in ("forum", "edilclima", "discussion", "paolo", "toFixed".lower()))


def test_stagione_di_riscaldamento():
    """Calcoli 1, 7, 9, 48 e 49: stesso campo e stesse voci dei calcoli 2–5. Il calore del carico lineare cade nei mesi scelti; il fresco non cambia."""
    codice = """
const K=require('./pdc_node.js'),B=require('../sito/pdc_base.js'),f=(n)=>require('../sito/pdc_'+n+'.js').strumenti,S=[...f('scelta_a'),...f('scelta_b'),...f('geotermia')],x=K.casi.freddo();
const campo=(n)=>K.PAG.campiDi(S.find(s=>s.n===n)).find(c=>c.k==='mesi'),calc=(n,o)=>{const s=S.find(z=>z.n===n);return s.calcola(K.PAG.valori(s,o),x)};
const q=(m)=>B.carico(x.serie.t,x.ore,{picco:10,tProgetto:-5,tZero:16,mesi:B.STAGIONI[m]}),ore=(m)=>q(m).filter(y=>y>0).length;
const v=['tutto','ott-apr','nov-mar'];
console.log(JSON.stringify({campi:[1,2,3,4,5,7,9,48,49].map(n=>{const c=campo(n);return [c.et,c.voci,c.val]}),ore:v.map(ore),
 brina:v.map(m=>calc(1,{mesi:m}).cifre[0].v),pdc:v.map(m=>{const c=calc(9,{mesi:m}).cifre;return c.find(y=>y.et==='con la pompa di calore accesa').v}),
 contatore:v.map(m=>calc(7,{mesi:m,impegnata:3}).cifre[1].v),
 falda:v.map(m=>calc(48,{mesi:m}).cifre[1].v),fresco:v.map(m=>calc(49,{mesi:m}).grafici[1].serie.map(s=>s.y))}))"""
    r = subprocess.run(["node", "-e", codice], cwd=Path(__file__).resolve().parent, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    d = json.loads(r.stdout)
    assert all(c == d["campi"][1] for c in d["campi"]) and d["campi"][0][2] == "ott-apr"
    assert d["pdc"] == d["ore"]                                       # la pompa lavora in tutte e sole le ore con carico
    for k in ("ore", "brina", "contatore", "falda"):
        assert d[k][0] >= d[k][1] >= d[k][2] and d[k][0] > d[k][2], k
    (ca, fa), (cb, fb), _ = d["fresco"]
    assert fa == fb and sum(fb) > 0 and sum(cb[4:9]) == 0 < sum(ca[4:9]) and cb[:4] == ca[:4]
