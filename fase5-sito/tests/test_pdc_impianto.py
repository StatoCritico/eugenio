"""Pompe di calore, pagina «Impianto e terminali» (pdc_impianto.js, calcoli 12–17): esempi svolti a mano e bilanci, in node."""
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


def js(codice: str):
    testo = (f"const I = require({json.dumps(str(SITO / 'pdc_impianto.js'))}), B = require({json.dumps(str(SITO / 'pdc_base.js'))}), P = require({json.dumps(str(SITO / 'psicro.js'))}),"
             f" T = require({json.dumps(str(QUI / 'pdc_node.js'))}); const x = T.contesto(), fa = (id, c = {{}}, y = x) => {{ const s = I.strumenti.find((z) => z.id === id); return s.calcola(T.PAG.valori(s, c), y); }};"
             f"console.log(JSON.stringify((() => {{ {codice} }})()));")
    r = subprocess.run(["node", "-e", testo], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


# ---------------------------------------------------------------- 12 volano
def test_litri():
    a, b = js("const o = { pmin: 4, banda: 5, perOra: 4, minuti: 10, minSbr: 5, kwSbr: 10, caloSbr: 10 }; return [I.litriNecessari(o), I.litriNecessari({ ...o, pmin: 10, minuti: 6, costruttore: 500 })]")
    assert a["marcia"] == pytest.approx(114.6, abs=0.1)          # 4 · 10/60 · 1000 / (1,163 · 5)
    assert a["sbrina"] == pytest.approx(71.7, abs=0.1)
    assert a["accendi"] == pytest.approx(43.0, abs=0.1)
    assert b["marcia"] == pytest.approx(172, abs=0.1) and b["serve"] == 500


def test_accensioni_tornano_con_la_durata_del_ciclo():
    c = js("return I.cicli([1.5, 0, 6, 5], 5, 5)")
    accesa, spenta = 1.163 * 0.1 * 5 / 3.5, 1.163 * 0.1 * 5 / 1.5  # 100 litri: 10 e 23 minuti
    assert (60 * accesa, 60 * spenta) == (pytest.approx(9.97, abs=0.01), pytest.approx(23.26, abs=0.01))
    assert c["ore"] == 1 and c["perLitro"] / 100 == pytest.approx(1 / (accesa + spenta))


# ---------------------------------------------------------------- 13 tubi
def test_perdite_di_carico():
    d = js("const fl = { rho: I.rhoAcqua(40), mu: I.muAcqua(40) }, fr = { rho: I.rhoAcqua(10), mu: I.muAcqua(10) }; return { a: I.tubo(1720, 20, 0.007, fl), b: I.tubo(430, 16, 0.007, fr), c: I.tubo(430, 20, 0.007, fr), lam: I.attrito(1000, 0), tur: I.attrito(1e5, 0), ruv: I.attrito(1e7, 0.01), rho: fl.rho, mu: fr.mu }")
    assert d["a"]["v"] == pytest.approx(1.52, abs=0.01)
    re, f = d["a"]["re"], 0.02                                   # controllo indipendente: Colebrook-White per iterazione
    for _ in range(50):
        f = (-2 * math.log10(0.007 / 20 / 3.7 + 2.51 / (re * math.sqrt(f)))) ** -2
    assert d["a"]["paM"] == pytest.approx(f / 0.02 * d["rho"] * d["a"]["v"] ** 2 / 2, rel=0.03)
    assert d["b"]["v"] == pytest.approx(0.594, abs=0.002) and 340 < d["b"]["paM"] < 430
    assert 110 < d["c"]["paM"] < 150
    assert d["lam"] == pytest.approx(0.064, rel=0.01)            # laminare: 64/Re
    assert d["tur"] == pytest.approx(0.0180, rel=0.02)           # liscio, Prandtl-Kármán
    assert d["ruv"] == pytest.approx(0.0379, rel=0.01)           # tutto ruvido, von Kármán: (2·log10(3,7/0,01))^-2
    assert d["rho"] == pytest.approx(992.2, abs=0.2) and d["mu"] == pytest.approx(1.306e-3, rel=0.01)


def test_inversi_dei_tubi():
    g, t, d = js("const fl = { rho: 992, mu: 6.5e-4 }, g = I.portataMax(20, 0.007, fl, 250, 1); return [g, I.tubo(g, 20, 0.007, fl), I.diametroMin(g, 0.007, fl, 250, 1)]")
    assert t["paM"] == pytest.approx(250, rel=1e-4) and t["v"] < 1
    assert d == pytest.approx(20, abs=0.01)


def test_isolante_rugiada():
    d = js("const r = P.tRugiada(P.xDaUR(28, 60, 101325), 101325); return [r, I.isolante(28, 7, 26, 6, 0.04, 8).ts, I.isolante(28, 7, 26, 9, 0.04, 8).ts, I.spessoreMin(28, 7, 26, 0.04, 8, r), I.isolante(28, 7, 26, 0, 0.04, 8).ts]")
    assert d[0] == pytest.approx(19.5, abs=0.1)
    assert d[1] == pytest.approx(d[0], abs=0.4) and d[2] - d[0] == pytest.approx(2, abs=0.3)
    assert 5 < d[3] < 7 and d[4] == pytest.approx(7)


# ---------------------------------------------------------------- 14 miscelazione
def test_miscela_e_diagnosi():
    d = js("""const m = (gp, gs, a, b) => B.miscela(gp, gs, a, b).mandata, g = (a, b, c, e) => I.diagnosi({ tp1: a, tp2: b, ts1: c, ts2: e, eT: 0.1 });
      return [m(10, 20, 6, 12), m(5, 10, 7, 12), m(1, 2.5, 7, 12), g(9, 12, 13, 13.5), g(40, 35, 37, 35), g(40, 35, 40, 35), g(40, 33, 36, 35)]""")
    assert d[0] == 9 and d[1] == 9.5 and d[2] == pytest.approx(10)
    a = d[3]
    assert a["r"] == pytest.approx(6) and a["attesa"] == pytest.approx(12.75) and a["interni"] == pytest.approx(0.25)
    assert a["interni"] == pytest.approx((13.5 - 12) / 6)        # ritorno della macchina diverso da quello dell'impianto = rimescolamento
    assert [y["esito"] for y in d[4:]] == ["portata", "buono", "incoerente"]


def test_costo_dei_gradi():
    s, d, z = js("return [fa('miscela', { modo: 'gradi', gradi: 8, serve: 40.5 }), fa('miscela', { modo: 'gradi', gradi: 8, uso: 'freddo' }), fa('miscela', { gs: 1.2 })].map((r) => r.cifre.map((c) => c.v))")
    assert 8 < s[2] < 20 and 8 < d[2] < 30                       # circa 1,5–2,5 % per grado
    assert z[0] == 0 and z[2] == 0


# ---------------------------------------------------------------- 15 radiante
def test_resa_pannelli_e_rugiada():
    d = js("const r = (ur) => P.tRugiada(P.xDaUR(26, ur, 101325), 101325); return [I.resaPannello(26, 18, 3, 7, 0.1), I.resaPannello(26, 22, 3, 7, 0.1), r(50), r(60)]")
    assert d == [pytest.approx(26.8, abs=0.1), pytest.approx(10.3, abs=0.1), pytest.approx(14.8, abs=0.1), pytest.approx(17.6, abs=0.1)]


def test_bilancio_del_vapore():
    d = js("""const s = { m: 300, k: 2, g: 0.2 }, n = 0.5, xe = 0.012; let x = 0.010, entra = 0, tolta = 0; const passi = 2000, h = 1 / passi;
      const u = I.oraVapore(0.010, xe, n, s, 0.3, 0.009); for (let i = 0; i < passi; i++) { const v = 0.3; x += h * (s.m * n * (xe - x) + s.g - v) / (s.m * s.k); }
      let y = 0.010; for (let i = 0; i < 500; i++) y = I.oraVapore(y, xe, n, s, 0, 0).x; return [u.x, x, u.d, y]""")
    assert d[2] == 0.3 and d[0] == pytest.approx(d[1], rel=1e-5)
    assert d[3] == pytest.approx(0.012 + 0.2 / 150)              # a regime: esterno + persone / ricambio


def test_deumidificatore_toglie_ore_di_condensa():
    r = js("return fa('radiante').tabelle[0].righe")
    assert r[0][1] < r[1][1] and r[2][1] < r[3][1] and r[0][2] > r[1][2] and r[1][4] == 0
    a, b = js("const f = (l) => I.asciuga(0.014, 0.014, 0.3, { m: 313, k: 2, g: 0.18 }, l, 0.0114, 101325); return [f(30), f(0) === Infinity]")
    assert 0.5 < a < 5 and b


# ---------------------------------------------------------------- 16 ventilconvettori
def test_ventilconvettore_ridà_il_catalogo():
    a, b, c, w = js("""const k = { pt: 1.25, ps: 0.96, aria: 220, ti: 27, ur: 47, tm: 9.5 }; return [I.ventilFreddo(k, { ti: 27, ur: 47, tm: 9.5 }), I.ventilFreddo(k, { ti: 27, ur: 47, tm: 12.5 }),
      I.ventilFreddo(k, { ti: 27, ur: 30, tm: 16 }), I.ventilCaldo(1.5, 20, 42.5, 20, 31.25)]""")
    assert a["sens"] == pytest.approx(0.96, rel=1e-3) and a["lat"] == pytest.approx(0.29, rel=1e-3)
    assert b["sens"] < a["sens"] and b["lat"] < 0.7 * a["lat"]   # con acqua più calda cala prima il latente
    assert c["lat"] == 0 and w == pytest.approx(0.75)


def test_ventilconvettore_esiti():
    r, due = js("return [fa('ventilconvettori').tabelle, fa('ventilconvettori', { num: 2 }).tabelle]")
    assert r[0]["righe"][1][6] == "va bene" and "rumore" in r[0]["righe"][2][6]
    assert due[0]["righe"][0][5] == pytest.approx(33.01, abs=0.01)   # 30 + 3 dB
    assert r[2]["righe"][0][1] < r[2]["righe"][1][1]                 # curva climatica meno dell'acqua fissa


# ---------------------------------------------------------------- 17 gelo
def test_tubo_fermo():
    f, n, mai = js("const o = { di: 26, de: 32, sp: 19, lam: 0.04, h: 20, tw: 35, te: -5 }, f = I.tuboFermo(o), t = new Array(60).fill(-5); return [f, I.oreFatali(t, f.tau, 35, 12).n, I.oreFatali(t, f.tau, 35, 3).n]")
    litri = math.pi * 0.013 ** 2 * 1000
    ua = 1 / (math.log(35 / 16) / (2 * math.pi * 0.04) + 1 / (2 * math.pi * 0.035 * 20))
    assert f["litri"] == pytest.approx(litri) and f["ua"] == pytest.approx(ua)
    assert f["aZero"] == pytest.approx(1.163 * litri / ua * math.log(40 / 5)) and 3 < f["aZero"] < 12
    assert n == 49 and mai == 0                                   # 60 ore tutte a −5: ogni partenza con 12 ore davanti


def test_ore_a_rischio_contro_forza_bruta():
    a, b = js("""const t = Array.from(x.serie.t).slice(0, 2000), tau = 2.5, n = I.oreFatali(t, tau, 35, 10).n; let m = 0;
      for (let i = 0; i + 10 <= t.length; i++) { let w = 35; for (let k = 0; k < 10; k++) { w = t[i + k] + (w - t[i + k]) * Math.exp(-1 / tau); if (w <= 0) { m++; break; } } } return [n, m]""")
    assert a == b > 0


def test_glicole():
    d = js("return [I.effettoGlicole('propilenico', 30, 0, 1.7, 26), I.effettoGlicole('etilenico', 30, 35, 1.7, 26), 1000 * I.viscosita('propilenico', 30, 35), 1000 * I.viscosita('etilenico', 30, 0), I.glicoleMinimo('propilenico', -13), I.periodi([1, -1, -2, 3, -1], 0)]")
    assert d[0]["tGelo"] == pytest.approx(-13, abs=0.3) and 1.03 < d[0]["portata"] < 1.10
    assert d[0]["perdita"] > d[1]["perdita"] > 1 and d[1]["pompa"] == pytest.approx(d[1]["portata"] * d[1]["perdita"])
    assert d[2] == pytest.approx(1.866, rel=0.05) and d[3] == pytest.approx(4.154, rel=0.05)   # CoolProp 8.2
    assert 28 <= d[4] <= 31 and d[5] == {"ore": 3, "lungo": 2}


def test_dieci_anni_in_tempo():
    ms = js("const y = T.contesto(14, 10, 87600); return I.strumenti.map((s) => { const v = T.PAG.valori(s); s.calcola(v, y); const a = Date.now(); s.calcola(v, y); return Date.now() - a; })")
    assert max(ms) < 1000, ms                                     # obiettivo 300 ms: margine per macchine lente


def test_tutti_i_calcoli():
    r = subprocess.run(["node", str(QUI / "pdc_node.js"), str(SITO / "pdc_impianto.js")], capture_output=True, text=True, timeout=120)
    d = json.loads(r.stdout)
    assert [x["n"] for x in d.values()] == list(range(12, 18)) and all(not x["errori"] for x in d.values()), d


def test_glicole_resa_persa():
    """COP più basso del 20 % → consumo × 1/0,8 = +25 %, non +20 %. Il consumo della macchina si ricava da due valori."""
    a, b, c = js("return [null, 20, 30].map((k) => fa('gelo', { cop_gl: k }).tabelle[1].righe[2][1])")
    assert (c - a) / (b - a) == pytest.approx((1 / 0.7 - 1) / (1 / 0.8 - 1), rel=1e-6)


def test_consigli_che_seguono_i_numeri():
    r = js("const a = (z) => z.avvisi.map((y) => y.testo).join(' ');"
           "return [a(fa('miscela', { gp: 3, gs: 2 })), a(fa('miscela')), fa('radiante', { deum: 0, tw: 24 }, T.casi.freddo()).frase, a(fa('radiante', { deum: 0 })), fa('radiante', { deum: 0 }).tabelle[0].righe, a(fa('radiante')), fa('radiante').tabelle[0].righe]")
    assert "Rimedi" not in r[0] and "Rimedi" in r[1] and "deumidificatore" not in r[2]
    assert r[4][0][1] < r[4][2][1] and "aiuta" in r[3] and r[6][0][1] > r[6][2][1] and "porta dentro vapore" in r[5]
