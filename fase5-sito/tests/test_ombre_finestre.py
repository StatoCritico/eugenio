"""Ombre vicine alle finestre, schermature, elenco delle finestre e calcoli di Facciate e tetti con node (02/01/2027): confronto con formule
geometriche scritte a mano e con un tracciatore di raggi indipendente in Python. Nessuna rete, nessun browser."""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
TESTA = f"""
globalThis.EUGENIO_FV = require({json.dumps(str(SITO / 'fv_motore.js'))});
globalThis.EUGENIO_EDIFICI = require({json.dumps(str(SITO / 'edifici_calcoli.js'))});
const N = require({json.dumps(str(SITO / 'edificio_energia.js'))}), O = require({json.dumps(str(SITO / 'edificio_ombre.js'))}), V = require({json.dumps(str(SITO / 'edificio_involucro.js'))});
const esci = (x) => console.log(JSON.stringify(x));
"""


def node(codice: str):
    r = subprocess.run(["node", "-e", TESTA + codice], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def ombra(f, o, g, a):
    return node(f"esci(O.ombra({json.dumps(f)}, {json.dumps(o)}, {g}, {a}));")


def test_sporto_continuo_formula_a_mano():
    """Sole di fronte a 60°: l'ombra di uno sporto di 1 m scende di tan 60° = 1,732 m; i primi 0,30 m cadono sul muro."""
    f = {"w": 1.2, "h": 1.5}
    assert ombra(f, {"sporto": 1, "sopra": 0.3}, 0, 60)["dura"] == pytest.approx((math.tan(math.radians(60)) - 0.3) / 1.5, rel=1e-9)
    # sole di lato di 45°, alto 30°: angolo di profilo atan(tan 30° / cos 45°)
    assert ombra(f, {"sporto": 1, "sopra": 0.3}, 45, 30)["dura"] == pytest.approx((math.tan(math.radians(30)) / math.cos(math.radians(45)) - 0.3) / 1.5, rel=1e-9)
    assert ombra(f, {"sporto": 1, "sopra": 0.3}, 0, 10)["dura"] == 0                       # sole basso: passa sotto
    assert ombra(f, {"sporto": 3, "sopra": 0}, 0, 70)["dura"] == pytest.approx(1)          # tutta in ombra
    assert ombra(f, {"sporto": 1, "sopra": 0}, 100, 30)["dura"] == 0                       # sole dietro la facciata: niente diretta


def test_spalla_e_rientro_a_mano():
    """Spalla di 0,5 m a filo del vetro, sole basso a 45° di lato: ombra larga 0,5 · tan 45° = 0,5 m su 2 m (spalla più alta del raggio)."""
    o = {"spalle": 0.5, "dist": 0, "sopra": 5}
    for g in (45, -45):
        assert ombra({"w": 2, "h": 1}, o, g, 5)["dura"] == pytest.approx(0.25, abs=1 / 24)
    # rientro R = 0,2, sole γ = 45°, tan Ω = 1: restano al sole (w − 0,2) · (h − 0,2)
    a = math.degrees(math.atan(math.cos(math.radians(45))))
    assert 1 - ombra({"w": 2, "h": 1}, {"rientro": 0.2}, 45, a)["dura"] == pytest.approx(1.8 * 0.8 / 2, abs=0.03)


def test_tenda_inclinata_a_mano():
    """Tenda di 1 m inclinata di 45°, attaccata al bordo alto: il bordo esterno scende di 1 m e l'ombra di 1 + tan 30°."""
    r = ombra({"w": 1, "h": 2}, {"tenda": 1, "incl": 45, "sopra": 0}, 0, 30)
    assert r["dura"] == 0 and r["telo"] == pytest.approx((1 + math.tan(math.radians(30))) / 2, rel=1e-9)


def _raggi(f, o, g, a, n=60):
    """Gemello: un raggio per punto, seguito passo per passo contro ogni pannello."""
    t, tp = math.tan(math.radians(g)), math.tan(math.radians(a)) / math.cos(math.radians(g))
    w, h, R, zt = f["w"], f["h"], o["rientro"], f["h"] + o["sopra"]
    dura = tutta = 0
    for i in range(n):
        for j in range(n):
            x, z = w * (i + 0.5) / n, h * (j + 0.5) / n
            def colpisce(z0, y0, lung, xa, xb, pend):
                y = (z0 + y0 * pend - z) / (tp + pend)
                return y0 <= y <= y0 + lung and xa <= x + y * t <= xb
            def spalla(d, y0, lung, z1):
                xs = w + d if t > 0 else -d
                y = (xs - x) / t
                return y0 <= y <= y0 + lung and z + y * tp <= z1
            d = (colpisce(h, 0, R, 0, w, 0) or spalla(0, 0, R, h) or colpisce(zt, R, o["sporto"], -o["oltre"], w + o["oltre"], 0) or spalla(o["dist"], R, o["spalle"], zt))
            e = colpisce(zt, R, o["tenda"], -o["oltre"], w + o["oltre"], math.tan(math.radians(o["incl"])))
            dura += d
            tutta += d or e
    return dura / n / n, (tutta - dura) / n / n


def test_insieme_contro_raggi_indipendenti():
    rnd = random.Random(7)
    casi = []
    for _ in range(60):
        f = {"w": rnd.uniform(0.6, 3), "h": rnd.uniform(0.6, 2.5)}
        o = {"sporto": rnd.uniform(0, 1.5), "sopra": rnd.uniform(0, 0.6), "oltre": rnd.uniform(0, 1), "spalle": rnd.uniform(0, 1), "dist": rnd.uniform(0, 0.5), "rientro": rnd.uniform(0, 0.4), "tenda": rnd.uniform(0, 2), "incl": rnd.uniform(0, 50)}
        casi.append([f, o, rnd.choice([-1, 1]) * rnd.uniform(3, 80), rnd.uniform(5, 75)])
    r = node(f"esci({json.dumps(casi)}.map((c) => O.ombra(...c)));")
    for c, x in zip(casi, r):
        d, t = _raggi(*c)
        assert x["dura"] == pytest.approx(d, abs=0.035) and x["telo"] == pytest.approx(t, abs=0.035), c


def test_cielo_sotto_uno_sporto_continuo():
    """Cielo uniforme, sporto continuo: dal punto a distanza d sotto lo sporto si vede fino all'angolo di profilo atan(d/D); quota = sen φ.
    Media sull'altezza: (√(D² + (G+h)²) − √(D² + G²)) / h."""
    D, G, h = 1.2, 0.4, 1.5
    atteso = (math.hypot(D, G + h) - math.hypot(D, G)) / h
    assert node(f"esci(O.cielo({{ w: 1.2, h: {h} }}, {{ sporto: {D}, sopra: {G} }}));") == pytest.approx(atteso, abs=0.01)
    assert node("esci(O.cielo({ w: 1, h: 1 }, {}));") == 1
    # un telo che lascia passare tutto non riduce niente
    assert node("esci(O.cielo({ w: 1, h: 1 }, { tenda: 2, sopra: 0, incl: 20 }, 0, [], 1));") == pytest.approx(1)


SOLE = """
const n = 8760, t0 = Date.parse("2025-01-01T00:00:00Z"), M = EUGENIO_FV, ghi = [], dhi = [];
for (let i = 0; i < n; i++) { const s = M.sole(new Date(t0 + (i - 0.5) * 3600000), 44, 12), g = s.altezza > 0 ? 800 * Math.sin(s.altezza * Math.PI / 180) : 0; ghi.push(g); dhi.push(0.3 * g); }
const clima = { inizio: "2025-01-01T00:00:00Z", ghi, dhi, t: new Array(n).fill(15) }, piani = [{ id: "S", inclinazione: 90, azimut: 180, orizzonti: [] }, { id: "O", inclinazione: 90, azimut: 270, orizzonti: [] }];
const parti = {}, sole = N.soleOrario(clima, 44, 12, piani, { parti }), mesi = N.calendario(clima.inizio, n).mese;
const vetro = (id, o, fin = [{ w: 1.2, h: 1.5, peso: 1 }]) => O.soleVetri({ totale: sole[id], diretta: parti.diretta[id], riflessa: parti.riflessa[id] }, parti, mesi, id === "S" ? 180 : 270, [], fin, { ...O.BASI, ...o });
const sm = (v, a, b) => v.reduce((s, x, i) => s + (mesi[i] >= a && mesi[i] <= b ? x : 0), 0);
"""


def test_sole_sul_vetro_ora_per_ora():
    r = node(SOLE + """
      const uguale = N.soleOrario(clima, 44, 12, piani), q = (id, o) => { const v = vetro(id, o); return [sm(v, 5, 7) / sm(sole[id], 5, 7), sm(v, 0, 1) / sm(sole[id], 0, 1)]; };
      const i = 12 + 24 * 171, o = { ...O.BASI, sporto: 1.2, sopra: 0.4 }, a = O.ombra({ w: 1.2, h: 1.5 }, o, parti.azimut[i] - 180, parti.altezza[i]).dura, F = O.cielo({ w: 1.2, h: 1.5 }, o, 180);
      const d = parti.diretta.S[i], rif = parti.riflessa.S[i], dif = sole.S[i] - d - rif;
      esci({ stesso: uguale.S.every((x, k) => x === sole.S[k]), niente: Math.max(...vetro("S", {}).map((x, k) => Math.abs(x - sole.S[k]))), S: q("S", o), O: q("O", o), tenda: q("S", { tenda: 1.5 }), sempre: q("S", { tenda: 1.5, quando: "sempre" }), meta: q("S", { ...o, quota: 0.5 }),
        ora: vetro("S", o)[i], mano: d * (1 - a) + dif * F + rif, rif, ghi: ghi[i] });""")
    assert r["stesso"] and r["niente"] < 1e-3                         # il sole sulla facciata non cambia; senza ombre il vetro lo vede tutto
    assert r["ora"] == pytest.approx(r["mano"], rel=1e-5) and r["rif"] == pytest.approx(0.1 * r["ghi"], rel=1e-5)
    assert r["S"][0] < 0.6 and r["S"][1] > 0.8                       # a sud lo sporto ferma l'estate e lascia l'inverno
    assert r["O"][0] > r["S"][0] + 0.1                               # a ovest serve meno
    assert r["tenda"][0] < 0.8 and r["tenda"][1] == pytest.approx(1, abs=1e-4) and r["sempre"][1] < 0.98      # tenda chiusa d'inverno
    assert r["meta"][0] == pytest.approx((1 + r["S"][0]) / 2, rel=1e-4)


def test_cielo_con_ostacoli_lontani():
    """Un vicino che copre il cielo fino a 40° e uno sporto che copre dall'alto: la perdita relativa è più grande che in campo aperto."""
    r = node("const o = { sporto: 1.2, sopra: 0.4 }, f = { w: 1.2, h: 1.5 }; esci([O.cielo(f, o, 180), O.cielo(f, o, 180, [new Array(72).fill(40)])]);")
    assert r[1] < r[0] - 0.1


def test_elenco_somme_medie_csv_e_indirizzo():
    r = node("""
      const righe = [{ piano: 0, lato: "S", l: 1.2, h: 1.5, n: 4, U: 1.3, g: 0.5, schermo: "te" }, { piano: 1, lato: "S", l: 2, h: 2.4, n: 1, U: null, g: null, schermo: "" }, { piano: 0, lato: "N", l: 0.8, h: 1, n: 2, U: 2.8, g: 0.7, schermo: "no" }];
      const inv = { U: { finestra: 5 }, g: 0.8, schermo: 0.6 }, csv = O.scriviCsv(righe);
      esci({ s: O.somme(righe), m: O.medie(righe, inv, { E: 10 }), csv, giro: O.leggiCsv(csv), cod: O.codifica(righe), dec: O.decodifica(O.codifica(righe)), righe,
        strano: O.leggiCsv("Facciata,Larghezza,Altezza,Quantità\\nSW,1.2,1.4,3\\nsud-est,1,1,1\\nalto,1,1,1"), vuoto: O.leggiCsv("a;b;c;d\\n1;2;3;4"), brutto: O.decodifica("1.X.120.150.1...._<b>_1.S.120.150.0....") });""")
    S = 4 * 1.8 + 4.8
    assert r["s"]["S"]["area"] == pytest.approx(S) and r["s"]["S"]["n"] == 5 and r["s"]["N"]["area"] == pytest.approx(1.6)
    A = S + 1.6 + 10
    assert r["m"]["U"] == pytest.approx((7.2 * 1.3 + 4.8 * 5 + 1.6 * 2.8 + 10 * 5) / A) and r["m"]["g"] == pytest.approx((7.2 * 0.5 + 4.8 * 0.8 + 1.6 * 0.7 + 10 * 0.8) / A)
    assert r["m"]["schermo"]["S"] == pytest.approx((7.2 * 0.5 * 0.3 + 4.8 * 0.8 * 0.6) / (7.2 * 0.5 + 4.8 * 0.8)) and r["m"]["schermo"]["N"] == 1 and r["m"]["schermo"]["E"] == 0.6
    assert r["giro"] == {"righe": r["righe"], "errori": []} and "CC BY 4.0" in r["csv"]
    assert r["dec"] == r["righe"] and r["brutto"] == []
    assert [x["lato"] for x in r["strano"]["righe"]] == ["SO", "SE"] and len(r["strano"]["errori"]) == 1 and r["vuoto"]["errori"]


def test_ombre_nell_indirizzo():
    o = {"tutte": {"sporto": 1.2, "sopra": 0.35, "quota": 0.75}, "S": {"tenda": 2, "incl": 25, "passa": 0.1, "quando": "sempre"}, "NO": {"sporto": 0}}
    r = node(f"const c = O.codificaOmbre({json.dumps(o)}); esci([c, O.decodificaOmbre(c), O.decodificaOmbre('pippo.p1_S.zz_E.p999999')]);")
    assert r[1] == o and "." in r[0] and r[2] == {"E": {"sporto": 20}}


def test_limite_gtot_solo_da_est_a_ovest_per_sud():
    assert node("esci([0, 80, 90, 180, 270, 280].map((a) => O.richiesto(a, 'uffici')).concat(O.richiesto(180, 'capannone')));") == [False, False, True, True, True, False, False]


def test_riflettanza_settimana_e_sottotetto():
    r = node("""
      const t = Float32Array.from({ length: 24 * 30 }, (_, i) => (i >= 240 && i < 408 ? 30 : 20)), ore = Uint8Array.from(t, (_, i) => i % 24);
      const cal = { mese: new Uint8Array(48).fill(6) }, ed = { tetto: 100, falde: 120, volumeSottotetto: 150, sopra: "freddo" }, U = 1.5;
      const r = { ti: new Float32Array(48).fill(26), te: new Float32Array(48).fill(30), cal }, sole = new Float32Array(48).fill(800);
      const k = (e) => V.sottotetto({ ...ed, ...e }, U, r, sole, 0.65, N);
      esci({ v: V.verificaRiflettanza([{ area: 50, piana: true }, { area: 30, piana: false }], 0.5), solo: V.verificaRiflettanza([{ area: 30, piana: false }], 0.3), w: V.settimanaCalda(t, ore), chiuso: k({}), aria: k({ ricambiSottotetto: 5 }), zero: N.versoSopra({ ...ed, ricambiSottotetto: 0.5 }, U).H - N.versoSopra(ed, U).H });""")
    assert r["v"] == {"piani": 50, "falde": 30, "suPiani": False, "suFalde": True} and r["solo"]["suPiani"] is None and r["solo"]["suFalde"] is True
    assert r["w"]["da"] == 240 and r["w"]["a"] == 408 and r["zero"] == 0
    sup = 30 + 0.04 * (0.65 * 800 - 40)                                                      # falda al sole: 49,2 °C
    for caso, n in (("chiuso", 0.5), ("aria", 5)):
        Hi, Hf, Ha = 150, 240, 0.335 * n * 150
        t = (Hi * 26 + Hf * sup + Ha * 30) / (Hi + Hf + Ha)
        assert r[caso]["max"] == pytest.approx(t, rel=1e-4) and r[caso]["scende"] == pytest.approx(48 * Hi * (t - 26) / 1000, rel=1e-4)
