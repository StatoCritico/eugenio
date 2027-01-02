"""Motore di edificio_energia.js e incentivi_calcolo.js con node (31/12/2026): casi con soluzione nota, bilancio che chiude, gemello
indipendente del bilancio in Python, regole degli incentivi. Nessuna rete, nessun browser."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
TESTA = f"""
globalThis.EUGENIO_FV = require({json.dumps(str(SITO / 'fv_motore.js'))});
const E = require({json.dumps(str(SITO / 'edifici_calcoli.js'))}), N = require({json.dumps(str(SITO / 'edificio_energia.js'))}), I = require({json.dumps(str(SITO / 'incentivi_calcolo.js'))});
const zero = () => Object.fromEntries(N.SETTORI.map((s) => [s, {{ lorda: 0, vetrata: 0, opaca: 0 }}]));
const costante = (n, v) => new Array(n).fill(v);
"""


def node(codice: str):
    r = subprocess.run(["node", "-e", TESTA + codice], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


CASO = """
const n = 8760, clima = { inizio: "2025-01-01T00:00:00Z", t: Array.from({ length: n }, (_, i) => 14 - 10 * Math.cos(2 * Math.PI * (i / 24 - 18) / 365) - 4 * Math.cos(2 * Math.PI * ((i % 24) - 3) / 24)) };
const sole = Object.fromEntries(N.SETTORI.map((s, k) => [s, Float32Array.from({ length: n }, (_, i) => Math.max(0, (150 + 40 * k) * Math.sin(Math.PI * ((i % 24) - 6) / 12)))])); sole.tetto = Float32Array.from({ length: n }, (_, i) => Math.max(0, 600 * Math.sin(Math.PI * ((i % 24) - 6) / 12)));
const sup = zero(); N.SETTORI.forEach((s, k) => { sup[s] = { lorda: 60, vetrata: 5 + k, opaca: 55 - k }; });
const ed = { netta: 480, volume: 1300, superfici: sup, tetto: 200, pavimento: 200 };
const inv = { U: { parete: 1.1, tetto: 1.4, pavimento: 1.2, finestra: 4.5 }, g: 0.8, telaio: 0.75, schermo: 0.6, ponti: 0.1, copertura: "media", massa: "media", infiltrazione: 0.25 };
const us = { ...N.USI.uffici, recupero: 0.3, raffresca: true, periodo: N.PERIODI.E };
"""


def test_regime_stazionario():
    """Fuori 0 °C sempre, niente sole né apporti, impianto sempre acceso: potenza = dispersioni × 20 K."""
    r = node("""
      const n = 8760, clima = { inizio: "2025-01-01T00:00:00Z", t: costante(n, 0) }, buio = Object.fromEntries([...N.SETTORI, "tetto"].map((s) => [s, new Float32Array(n)]));
      const sup = zero(); sup.S = { lorda: 100, vetrata: 20, opaca: 80 };
      const ed = { netta: 200, volume: 540, superfici: sup, tetto: 0, pavimento: 0 };
      const inv = { U: { parete: 0.5, tetto: 1, pavimento: 1, finestra: 2 }, g: 0.6, ponti: 0, infiltrazione: 0.2, massa: "media" };
      const us = { apporti: 0, fuori: 0, rinnovo: 0.3, orario: [0, 24], giorni: 7, inverno: 20, attenuata: 20, estate: 26, recupero: 0, periodo: null };
      const x = N.bilancio(ed, inv, us, clima, buio);
      console.log(JSON.stringify({ q: x.caldo[5000], H: x.Htot, regime: x.regime }));""")
    # pareti 40 + finestre 40 + aria 0,335 × 540 × 0,5; in più i 15 W/m² persi dalle pareti verso il cielo (80 × 0,5 × 0,04 × 15 W)
    H = 0.5 * 80 + 2 * 20 + 0.335 * 540 * 0.5
    assert r["H"] == pytest.approx(H, rel=1e-9) and r["regime"] == pytest.approx(H * 20 / 1000, rel=1e-6)
    cielo = 0.5 * 80 * 0.04 * 15
    assert r["q"] == pytest.approx(H * 20 + cielo, rel=2e-3)


def test_bilancio_chiude_e_gemello_python():
    r = node(CASO + """const x = N.bilancio(ed, inv, us, clima, sole);
      console.log(JSON.stringify({ anno: x.anno, t: clima.t, S: N.SETTORI.map((s) => Array.from(sole[s])), T: Array.from(sole.tetto), pot: x.potenza, tp: x.tProgetto, oltre: x.oltre }));""")
    a = r["anno"]
    assert a["riscaldamento"] - a["raffrescamento"] + a["sole"] + a["interni"] + a["soleOpaco"] == pytest.approx(a["trasmissione"] + a["ventilazione"], abs=0.002 * a["trasmissione"])
    p = gemello(r["t"], r["S"], r["T"])
    assert p["caldo"] == pytest.approx(a["riscaldamento"], rel=0.005) and p["freddo"] == pytest.approx(a["raffrescamento"], rel=0.01)
    assert 40 < a["riscaldamento"] / 480 < 200


def gemello(t, S, T):
    """Le stesse equazioni scritte da capo, con il sistema 2×2 risolto con numpy e la potenza trovata a parte."""
    np = pytest.importorskip("numpy")
    import datetime as dt
    n, Af, V = 8760, 480, 1300
    vet, op = [5 + k for k in range(8)], [55 - k for k in range(8)]
    Hp, Ht, Hg, Hv = sum(op) * 1.1, 200 * 1.4, 200 * 1.2 * 0.6, sum(vet) * 4.5
    Hb = 0.1 * (Hp + Ht)                                                      # ponti termici: W/K senza sole
    Hop, His = Hp + Ht + Hg + Hb, 15 * Af
    Hms = 1 / (1 / Hop - 1 / His)
    Cm, Ca = 60 * Af, max(0.335 * V * 5, 5 * Af)
    inf, rin = 0.335 * V * 0.25, 0.335 * V * 0.8
    suolo = np.array([np.mean([t[(i - k) % n] for k in range(2160)]) for i in range(0, n, 24)]).repeat(24)[:n]
    prog = sorted(t)[round(0.004 * (n - 1))]
    Pmax = 1.3 * (Hop + Hv + inf + rin * 0.7) * max(5, 20 - prog)
    Ti = Tm = 20.0
    caldo = freddo = 0.0
    t0 = dt.datetime(2025, 1, 1, 0, 30)
    for giro in (0, 1):
        for i in range(n):
            d = t0 + dt.timedelta(hours=i)
            gma = d.month * 100 + d.day
            dentro = d.weekday() < 5 and 7 <= d.hour < 19
            inverno = gma >= 1015 or gma <= 415
            qs = absp = 0.0
            for k in range(8):
                I = S[k][i]
                f = 0.6 if I > 200 and (not inverno or Ti > 25) else 1
                qs += vet[k] * 0.75 * 0.8 * 0.9 * I * f
                absp += op[k] * 1.1 * 0.04 * 0.6 * I
            ass = Hms / Hop * (absp - Hp * 0.04 * 15 + Ht * 0.04 * (0.65 * T[i] - 40))
            qi = Af * (12 if dentro else 1.5)
            ap = 0.335 * V * 2 if (not inverno and Ti > 24 and t[i] < Ti - 1) else 0
            Hve = inf + ap + (rin * (1 - (0 if (not inverno and t[i] < Ti) else 0.3)) if dentro else 0)
            A = np.array([[Ca + Hv + Hve + His, -His], [-His, Cm + His + Hms]])
            b = np.array([Ca * Ti + 0.5 * qi + 0.1 * qs + (Hv + Hve) * t[i], Cm * Tm + 0.5 * qi + 0.9 * qs + ass + Hms * ((Hp + Ht + Hb) * t[i] + Hg * suolo[i]) / Hop])
            x0 = np.linalg.solve(A, b)
            dx = np.linalg.solve(A, np.array([1.0, 0.0]))
            Q = 0.0
            ob = 20 if dentro else 16
            if inverno and x0[0] < ob:
                Q = min((ob - x0[0]) / dx[0], Pmax)
            elif not inverno and dentro and x0[0] > 26:
                Q = (26 - x0[0]) / dx[0]
            Ti, Tm = x0 + Q * dx
            if giro:
                caldo += max(Q, 0) / 1000
                freddo += max(-Q, 0) / 1000
    return {"caldo": caldo, "freddo": freddo}


def test_parti_non_riscaldate_terreno_e_usi():
    """Nodi in equilibrio rifatti a mano, opzioni nel verso giusto, usi diversi = somma delle zone."""
    r = node(CASO + """
      const b = (e, i, u) => { const x = N.bilancio({ ...ed, ...e }, { ...inv, ...i }, { ...us, ...u }, clima, sole), a = x.anno; return { q: a.riscaldamento, f: a.raffrescamento, H: x.H, oltre: x.oltre, chiude: a.riscaldamento - a.raffrescamento + a.sole + a.interni + a.soleOpaco - a.trasmissione - a.ventilazione }; };
      const o = { base: b({ perimetro: 60 }), freddo: b({ perimetro: 60, sopra: "freddo", falde: 230, volumeSottotetto: 300 }), ventilato: b({ perimetro: 60, sopra: "ventilato", falde: 230, volumeSottotetto: 300 }), cantina: b({ perimetro: 60, sotto: "cantina" }), garage: b({ perimetro: 60, sotto: "garage" }), portico: b({ perimetro: 60, sotto: "portico" }),
        scala: b({ perimetro: 60, interne: 50 }), notte: b({ perimetro: 60 }, { notteR: 0.2 }), cassonetti: b({ perimetro: 60 }, { cassonettiWK: 20 }), processo: b({ perimetro: 60 }, {}, { processo: { portata: 1000, orario: [8, 12], giorni: 5 } }),
        mai: b({ perimetro: 60 }, {}, { aperture: "mai", raffresca: false }), si: b({ perimetro: 60 }, {}, { raffresca: false }), vent: b({ perimetro: 60 }, {}, { aperture: "ventilatore", raffresca: false }),
        uguali: b({ perimetro: 60 }, {}, { parti: [{ quota: 0.5, uso: N.USI.uffici }, { quota: 0.5, uso: N.USI.uffici }] }), misti: b({ perimetro: 60 }, {}, { parti: [{ quota: 0.7, uso: N.USI.uffici }, { quota: 0.3, uso: N.USI.ospedale }] }),
        lato: b({ perimetro: 60 }, { schermo: { N: 0.6, NE: 0.6, E: 0.6, SE: 0.6, S: 0.6, SO: 0.6, O: 0.6, NO: 0.1 } }) };
      console.log(JSON.stringify(o));""")
    B = 200 / 30
    assert r["base"]["H"]["pavimento"] == pytest.approx(200 / (1 / 1.2 + 0.05 + 0.18 * B))
    Hi, He = 200 * 1.4, 230 * 2 + 0.335 * 0.5 * 300
    assert r["freddo"]["H"]["tetto"] == pytest.approx(Hi * He / (Hi + He))
    assert r["portico"]["H"]["pavimento"] == pytest.approx(240) and r["scala"]["H"]["interne"] == pytest.approx(50 * 1.1 / 2)
    assert r["freddo"]["H"]["tetto"] < r["ventilato"]["H"]["tetto"] < Hi
    assert r["cantina"]["H"]["pavimento"] < r["garage"]["H"]["pavimento"] < r["portico"]["H"]["pavimento"]
    assert all(abs(x["chiude"]) < 0.003 * r["base"]["q"] for x in r.values())
    assert r["notte"]["q"] < r["base"]["q"] < min(r["cassonetti"]["q"], r["processo"]["q"], r["scala"]["q"])
    assert r["mai"]["oltre"] >= r["si"]["oltre"] >= r["vent"]["oltre"] and r["lato"]["f"] < r["base"]["f"]
    assert r["uguali"]["q"] == pytest.approx(r["base"]["q"], rel=1e-6) and r["uguali"]["H"] == pytest.approx(r["base"]["H"])
    assert r["misti"]["q"] > r["base"]["q"]


def test_ponti_dopo_i_lavori_e_taglia_della_pompa():
    r = node(CASO + """const f = (x) => { const y = N.applica(inv, us, x, ed); return [N.pontiWK(ed, y.inv), y.inv.fattoreMassa || 1, y.inv.U.parete]; }, l = { cm: 10, lambda: 0.035 };
      console.log(JSON.stringify({ oggi: N.pontiWK(ed, inv), est: f({ parete: l }), int: f({ parete: { ...l, posa: "interno" } }), tetto: f({ tetto: l }), meta: f({ parete: { ...l, quota: 0.5 } }), t: N.tagliaPdc(10, -5, 55, 0), resa: N.potenzaPdc(-5, 55, { potenza: N.tagliaPdc(10, -5, 55, 0) }) }));""")
    assert r["est"][0] == pytest.approx(r["oggi"] / 2) and r["int"][:2] == [pytest.approx(r["oggi"]), 0.6] and r["tetto"][0] == pytest.approx(r["oggi"])
    assert r["meta"][0] == pytest.approx(0.75 * r["oggi"]) and r["meta"][2] == pytest.approx((1.1 + r["est"][2]) / 2)
    assert r["t"] > 14 and r["resa"] == pytest.approx(10000)


def test_geometria_falde_sovrapposti_e_parti_fredde():
    r = node("""
      const q = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]], c = (id, ring, gronda, o = {}) => ({ id, edificio: 1, ring, gronda, colmo: null, tetto: "piano", ...o }), f = (k) => { const g = E.indicatori(k); return [g.volume_lordo, g.superficie_tetti, g.pareti_esposte, g.perimetro_esposto, E.partiFacciate(k).reduce((s, p) => s + p.area, 0)]; };
      const cap = E.indicatori([c(1, q(0, 0, 20, 10), 9, { colmo: 12, tetto: "capanna" })]);
      console.log(JSON.stringify({ mono: f([c(1, q(0, 0, 20, 10), 6, { colmo: 9, tetto: "monofalda" })]), cap: f([c(1, q(0, 0, 20, 10), 6, { colmo: 9, tetto: "capanna" })]), due: f([c(1, q(0, 0, 20, 10), 6), c(2, q(0, 0, 20, 10), 9)]), torre: f([c(1, q(0, 0, 20, 10), 6), c(2, q(5, 2, 5, 5), 15)]),
        pendio: f([c(1, q(0, 0, 10, 10), 9, { quota: 0 }), c(2, q(10, 0, 10, 10), 9, { quota: 3 })]), freddo: E.involucroRiscaldato(cap, { sopra: "freddo", pianiFreddi: 1, interpiano: 3 }) }));""")
    assert r["mono"][:4] == pytest.approx([1500, 200 * math.hypot(10, 3) / 10, 360 + 30 + 60, 60])
    assert r["cap"][:3] == pytest.approx([1500, 200 * math.hypot(5, 3) / 5, 390])
    assert r["due"] == pytest.approx([1800, 200, 540, 60, 540]) and r["torre"] == pytest.approx([1425, 200, 540, 60, 540])
    assert r["pendio"][2] == pytest.approx(570) and r["pendio"][4] == pytest.approx(570)
    assert (r["freddo"]["volume_lordo"], r["freddo"]["pareti_esposte"], r["freddo"]["superficie_tetti"]) == pytest.approx((1200, 360, 200))


def test_interventi_e_coperture_vanno_nel_verso_giusto():
    r = node(CASO + """const base = N.bilancio(ed, inv, us, clima, sole), f = (x) => { const y = N.applica(inv, us, x), b = N.bilancio(ed, y.inv, y.uso, clima, sole); return [b.anno.riscaldamento, b.anno.raffrescamento, b.tettoMax]; };
      console.log(JSON.stringify({ base: [base.anno.riscaldamento, base.anno.raffrescamento, base.tettoMax], cappotto: f({ parete: { cm: 12, lambda: 0.035 } }), finestre: f({ finestre: { U: 1.3, g: 0.5 } }), aria: f({ recupero: 0.8 }), schermo: f({ schermo: 0.2 }),
        scura: f({ copertura: "scura" }), fredda: f({ copertura: "fredda" }), verde: f({ copertura: "verde" }), U: N.conIsolante(1, 10, 0.05) }));""")
    b = r["base"]
    assert r["U"] == pytest.approx(1 / 3)                                    # 1 + 0,10/0,05 = 3 m²K/W
    assert all(r[k][0] < b[0] for k in ("cappotto", "finestre", "aria"))
    assert r["schermo"][1] < b[1] and r["fredda"][1] < b[1] < r["scura"][1]
    assert r["fredda"][0] > b[0] > r["scura"][0] and r["verde"][0] < b[0]     # il tetto freddo costa un po' d'inverno, il verde isola
    assert r["fredda"][2] < r["verde"][2] < r["scura"][2]


def test_pompa_di_calore():
    r = node("""
      const n = 8760, cl = (t) => ({ inizio: "2025-01-01T00:00:00Z", t: costante(n, t) }), q = new Float32Array(n).fill(5000), p = { potenza: 10, cop: 4, mandata: 35, tProgetto: 7, brina: 0.1, acsT: 52, acs: false };
      const a = N.pompaCalore(q, null, cl(7), p), b = N.pompaCalore(q, null, cl(-8), { ...p, tProgetto: -8 }), c = N.pompaCalore(q, null, cl(7), { ...p, potenza: 3 }), d = N.pompaCalore(q, null, cl(2), { ...p, tProgetto: 2 }), e = N.pompaCalore(q, null, cl(2), { ...p, tProgetto: 2, brina: 0 }), f = N.pompaCalore(q, null, cl(-8), { ...p, tProgetto: -8, limite: -5 });
      console.log(JSON.stringify({ a, b, c, d: d.scop, e: e.scop, f, cop: N.copPdc(7, 35, p), cat: N.potenzaPdc(7, 35, p) }));""")
    assert r["cop"] == pytest.approx(4) and r["cat"] == pytest.approx(10000)          # il punto di catalogo torna
    assert r["a"]["scop"] == pytest.approx(4) and r["a"]["elettrica"] == pytest.approx(8760 * 5 / 4, rel=1e-6) and r["a"]["integrazione"] == 0
    carnot = lambda te, tw: (tw + 5 + 273.15) / (tw + 5 - te + 7)                      # noqa: E731
    assert r["b"]["scop"] == pytest.approx(4 * carnot(-8, 35) / carnot(7, 35), rel=1e-6)
    assert r["c"]["integrazione"] == pytest.approx(8760 * 2, rel=1e-6) and r["c"]["copertura"] == pytest.approx(0.6, rel=1e-6)
    assert r["d"] == pytest.approx(0.9 * r["e"], rel=1e-6)                             # brina
    assert r["f"]["elettrica"] == 0 and r["f"]["integrazione"] == pytest.approx(8760 * 5)


def test_solare_termico_conserva_l_energia():
    r = node("""
      const n = 8760, cl = { inizio: "2025-01-01T00:00:00Z", t: costante(n, 15) }, G = Float32Array.from({ length: n }, (_, i) => Math.max(0, 700 * Math.sin(Math.PI * ((i % 24) - 6) / 12))), a = N.acquaCalda({ litri: 600, tErogata: 45, tRete: 15 }, cl);
      const s = { eta0: 0.75, a1: 3.8, a2: 0.015 }, f = (area) => N.solareTermico(G, a, cl, { ...s, area, accumulo: Math.max(100, area * 60) }); console.log(JSON.stringify({ a: a.annuo, r: [0, 4, 8, 16, 60].map(f) }));""")
    assert r["a"] == pytest.approx(600 * 1.163 * 30 * 365 / 1000, rel=1e-4)
    cop = [x["copertura"] for x in r["r"]]
    assert cop[0] == pytest.approx(0, abs=0.02) and cop == sorted(cop) and cop[-1] <= 1 + 1e-9
    for x in r["r"][1:]:
        assert x["utile"] <= sum(x["mensile"]["raccolto"]) + 5 and 0 < x["efficienza"] < 0.75
    assert r["r"][1]["resa"] > r["r"][3]["resa"] > r["r"][4]["resa"]


def test_finestre_ed_epoche():
    r = node("""console.log(JSON.stringify({ q: N.quotaFacciata({ larghezza: 1.2, altezza: 1.5, passo: 3, interpiano: 3 }), e: [1900, 1919, 1960, 1961, 2005, 2020].map((a) => N.epocaDaAnno(a).id), u: N.EPOCHE.map((e) => e.parete), v: N.epocaDaAnno(null) }));""")
    assert r["q"] == pytest.approx(0.2) and r["e"] == ["E8", "E9", "E10", "E11", "E15", "E16b"] and r["u"] == sorted(r["u"], reverse=True) and r["v"] is None


# ---------------------------------------------------------------------------------------------- incentivi
def test_ecobonus_2027():
    r = node("""
      const L = { parete: { spesa: 60000, m2: 150, U: 0.23 }, finestre: { spesa: 30000, m2: 20, U: 1.31 }, pdc: { spesa: 50000, tipo: "aria/acqua", kw: 36, cop: 3.61, inverter: true } }, v = { chi: "unita", abitazione: true, zona: "E", disperdente: 400, lavori: L };
      console.log(JSON.stringify({ a: I.ecobonus(v), b: I.ecobonus({ ...v, abitazione: false, giaDetratte: 60000, lavori: { parete: L.parete } }), c: I.ecobonus({ ...v, chi: "parti", unita: 12, lavori: { parete: { spesa: 600000, m2: 101, U: 0.2 } } }), d: I.ecobonus({ ...v, lavori: { parete: { spesa: 1000, m2: 100, U: 0.2 } } }),
        e: I.ecobonus({ ...v, imposta: 4000 }), cop: [I.copMinimo("aria/acqua", 35, false), I.copMinimo("aria/acqua", 35.1, false), I.copMinimo("aria/aria", 5, true)] }));""")
    a = r["a"]
    assert [x["ammessa"] for x in a["righe"]] == [True, False, True]                    # finestre a 1,31 in zona E: no
    assert (a["tetto"], a["spesa"], a["oltre"], a["detrazione"], a["rata"]) == (96000, 96000, 14000, 48000, 4800)
    assert r["b"]["spesa"] == 36000 and r["b"]["detrazione"] == pytest.approx(12960)     # lavori in prosecuzione, 36 %
    assert r["c"]["tetto"] == 480000 and r["c"]["detrazione"] == 240000                  # parti comuni, 40.000 € per unità
    assert not r["d"]["righe"][0]["ammessa"]                                             # 25 % esatto non basta
    assert r["e"]["utile"] == 4000 and r["e"]["persa"] == pytest.approx(8000)
    assert r["cop"] == pytest.approx([4.1, 3.8, 3.705])


def test_conto_termico():
    r = node("""
      const pdc = { spesa: 14000, tipo: "aria/acqua, media temperatura", kw: 12, scop: 4 }, casa = { soggetto: "residenziale", zona: "E" };
      console.log(JSON.stringify({ a: I.contoTermico({ ...casa, lavori: { pdc } }), b: I.contoTermico({ ...casa, lavori: { pdc: { ...pdc, spesa: 5000 } } }), c: I.contoTermico({ ...casa, lavori: { parete: { spesa: 1000, m2: 10, U: 0.2 } } }),
        d: I.contoTermico({ soggetto: "pa", zona: "E", lavori: { parete: { spesa: 50000, m2: 100, U: 0.2, posa: "esterno" } } }), e: I.contoTermico({ soggetto: "pa", pieno: true, zona: "C", lavori: { parete: { spesa: 15000, m2: 100, U: 0.2, posa: "esterno" } } }),
        f: I.contoTermico({ ...casa, lavori: { solare: { spesa: 9000, m2: 5.04, qu: 524.2, uso: "acs" } } }), g: I.contoTermico({ ...casa, lavori: { pdc: { ...pdc, tipo: "aria/aria split (fino a 12 kW)", kw: 14, scop: 4 } } }) }));""")
    # Ia = Ci · P · Quf · (1 − 1/SCOP) · kp, con kp = ηs/ηs minima e ηs = 100 · SCOP/2,5 − 3
    annuo = 0.150 * 12 * 1700 * (1 - 1 / 4) * ((100 * 4 / 2.5 - 3) / 110)
    assert r["a"]["totale"] == pytest.approx(2 * annuo) and r["a"]["flussi"][:3] == pytest.approx([2 * annuo, 0, 0])   # fino a 15.000 € i privati hanno una rata sola
    assert r["b"]["totale"] == pytest.approx(0.65 * 5000)                                # mai oltre il 65 % della spesa
    assert r["c"]["totale"] == 0                                                         # involucro: non per le case dei privati
    assert r["d"]["totale"] == pytest.approx(0.5 * 200 * 100)                            # zona E: 50 % del costo massimo 200 €/m²
    assert r["e"]["totale"] == pytest.approx(15000) and r["e"]["unica"]
    assert r["f"]["righe"][0]["annuo"] == pytest.approx(0.35 * 524.2 * 5.04) and r["f"]["righe"][0]["anni"] == 2
    assert r["g"]["totale"] == 0
    assert not math.isnan(r["a"]["totale"])
