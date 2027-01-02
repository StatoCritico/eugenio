"""Che intervento è (obblighi_intervento.js) e H'T secondo intervento e data (obbligo_fer.js), con node (02/01/2027). Casi calcolati a mano
su una casa di 12 × 10 m alta 6 m: tetto 120, pavimento 120, pareti 264, totale 504 m², volume 720 m³, S/V 0,70."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
TESTA = f"""
globalThis.EUGENIO_FV = require({json.dumps(str(SITO / 'fv_motore.js'))});
const E = require({json.dumps(str(SITO / 'edifici_calcoli.js'))}), N = require({json.dumps(str(SITO / 'edificio_energia.js'))}), X = require({json.dumps(str(SITO / 'obblighi_intervento.js'))}), O = require({json.dumps(str(SITO / 'obbligo_fer.js'))});
const q = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]];
const c = (id, ring, gronda, o = {{}}) => ({{ id, edificio: "E", ring, gronda, colmo: null, tetto: "piano", uso: "residenziale", ...o }});
const casa = [c("a", q(0, 0, 12, 10), 6)], tutti = (v) => Object.fromEntries(E.SETTORI.map((s) => [s, v])), g = E.indicatori(casa), sup = X.superfici(g, tutti(0.15));
const scrivi = (x) => console.log(JSON.stringify(x));
"""


def node(codice: str):
    r = subprocess.run(["node", "-e", TESTA + codice], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_quota_e_livello():
    r = node("""const P = Object.fromEntries(E.SETTORI.map((s) => ["w" + s, 1]));
      scrivi({ tot: sup.totale, tf: X.quota(sup, { t: 1, f: 1 }), meta: X.quota(sup, { wN: 0.5 }).m2, tutto: X.quota(sup, { t: 1, p: 1, f: 1, ...P }).quota,
        l: [[60, "tutto"], [60, "no"], [60, "generatore"], [60, "unita"], [50, "tutto"], [25, "no"], [25.01, "no"], [10, "tutto"], [0, "unita"], [0, "generatore"], [0, "no"]].map(([a, b]) => X.livello(a, b)),
        k: X.classifica(sup, { t: 1 }, "no").manca });""")
    assert r["tot"] == pytest.approx(504)
    assert r["tf"]["m2"] == pytest.approx(120 + 264 * 0.15) and r["tf"]["quota"] == pytest.approx(31.67, abs=0.01)
    assert r["meta"] == pytest.approx(0.5 * 12 * 6 * 0.85) and r["tutto"] == pytest.approx(100)
    assert r["l"] == ["primo", "secondo", "secondo", "secondo", "secondo", "riqualificazione", "secondo", "impianto", "impianto", "generatore", None]
    assert r["k"] == pytest.approx({"secondo": 126 - 120, "primo": 252 - 120})


def test_pavimento_rifatto_per_l_impianto():
    """300 m² di involucro, 100 di pavimento, 20 di finestre: 40 % con il pavimento, 6,7 % senza."""
    r = node("""const s = { tetto: 100, pavimento: 100, pareti: { S: 80 }, finestre: { S: 20 }, totale: 300 };
      scrivi([X.classifica(s, { p: 1, f: 1 }, "tutto", { pavimentoDubbio: true }), X.classifica(s, { p: 1, f: 1 }, "tutto")]);""")
    a, b = r
    assert a["con"]["quota"] == pytest.approx(40) and a["senza"]["quota"] == pytest.approx(6.667, abs=0.001)
    assert (a["livello"], a["livelloSenza"], a["cambia"]) == ("secondo", "impianto", True) and b["cambia"] is False


def test_parti_non_riscaldate():
    """Capanna su sottotetto freddo: conta la pianta (120), non le falde; un piano freddo toglie 44 × 3 m di pareti."""
    r = node("""const k = [c("a", q(0, 0, 12, 10), 6, { colmo: 9, tetto: "capanna" })], i = E.indicatori(k), f = (o) => X.superfici(E.involucroRiscaldato(i, o), tutti(0));
      scrivi([f({}), f({ sopra: "freddo" }), f({ sopra: "freddo", pianiFreddi: 1, interpiano: 3 })]);""")
    assert r[0]["tetto"] > 130 and r[1]["tetto"] == pytest.approx(120) and r[1]["totale"] == pytest.approx(504)
    assert r[2]["totale"] == pytest.approx(504 - 132)


def test_u_massime_e_centimetri():
    r = node("""const s = (l, o) => X.spessore(1.1, l, o);
      scrivi({ u: ["A", "B", "C", "D", "E", "F"].map((z) => ["parete", "tetto", "pavimento", "finestra"].map((e) => X.limiteU(e, z).valore)),
        dentro: X.limiteU("parete", "E", { posa: "interno" }), secondo: X.limiteU("parete", "E", { posa: "interno", livello: "secondo" }), finestra: X.limiteU("finestra", "E", { posa: "interno" }).valore, niente: X.limiteU("parete", "Z"),
        cm: [s(0.28), s(0.28, { ponti: 0.1 }), s(0.364, { posa: "interno" }), s(0.364, { posa: "intercapedine" }), s(1.2), X.spessore(0, 0.28)] });""")
    assert r["u"] == [[0.40, 0.32, 0.42, 3.0]] * 2 + [[0.36, 0.32, 0.38, 2.0], [0.32, 0.26, 0.32, 1.8], [0.28, 0.24, 0.29, 1.4], [0.26, 0.22, 0.28, 1.1]]
    assert r["dentro"]["valore"] == pytest.approx(0.364) and r["dentro"]["aumentato"] and r["secondo"]["valore"] == 0.28 and r["finestra"] == 1.4 and r["niente"] is None
    assert r["cm"] == [10, 11, 7, 8, 0, None]          # 9,3 · 10,6 · 6,4 · 7,1 cm arrotondati per eccesso


def test_ht_e_prima_combinazione():
    r = node("""const s = Object.fromEntries(E.SETTORI.map((k) => [k, { lorda: g.pareti_per_orientamento[k], vetrata: sup.finestre[k], opaca: sup.pareti[k] }]));
      const ed = { superfici: s, tetto: 120, pavimento: 120, sopra: "riscaldato", sotto: "portico", perimetro: 44 }, inv = { U: { parete: 1, tetto: 1, pavimento: 1, finestra: 3 }, ponti: 0, copertura: "media", infiltrazione: 0 };
      const x = { parete: { cm: 10.5, lambda: 0.035 }, tetto: { cm: 10.5, lambda: 0.035 }, pavimento: { cm: 10.5, lambda: 0.035 }, finestre: { U: 1.2 } };
      const k = X.combinazioni(ed, inv, x, 0.6, sup);
      scrivi({ oggi: X.stimaHt(ed, inv, 504), ponti: X.stimaHt(ed, { ...inv, ponti: 0.1 }, 504).ht, n: k.tutte.length, prima: k.prima, tutte: k.tutte[14].ht, no: X.combinazioni(ed, inv, x, 0.1, sup).prima });""")
    assert r["oggi"]["ht"] == pytest.approx((224.4 + 240 + 39.6 * 3) / 504) and r["ponti"] == pytest.approx((224.4 + 240 + 118.8 + 34.44) / 504)
    assert r["n"] == 15 and r["no"] is None                                          # U dopo 10,5 cm: 1/(1 + 3) = 0,25
    assert r["tutte"] == pytest.approx((464.4 * 0.25 + 39.6 * 1.2) / 504)
    assert r["prima"]["nomi"] == ["pareti", "tetto", "finestre"] or r["prima"]["ht"] <= 0.6
    assert len(r["prima"]["nomi"]) == 3 - (1 if (224.4 * .25 + 120 * .25 + 120 + 118.8) / 504 <= 0.6 else 0)


def test_ampliamento_soglie():
    r = node("""scrivi([[100, 720], [108, 720], [108.1, 720], [501, 10000], [500, 10000], [100, null], [600, null], [10, 720, true], [0, 720]].map(([nuovo, base, separata]) => X.ampliamento({ nuovo, base, separata })));""")
    assert [x and x["come"] for x in r] == ["esistente", "esistente", "nuovo", "nuovo", "esistente", None, "nuovo", "nuovo", None]
    assert r[0]["percento"] == pytest.approx(13.89, abs=0.01)


def test_parte_nuova_dal_3d():
    """Corpo accostato: 5 × 10 × 3 m, parete in comune 30 m². Sopralzo: stessa pianta, da 6 a 9 m."""
    r = node("""const v = c("v", q(0, 0, 10, 10), 6);
      scrivi([X.parteNuova([v, c("n", q(10, 0, 5, 10), 3)], ["n"]), X.parteNuova([v, c("n", q(0, 0, 10, 10), 9)], ["n"]), X.parteNuova([v], []), X.parteNuova([v], ["v"]).tutto]);""")
    a, b = r[0], r[1]
    assert (a["volume"], a["pareti"], a["tetti"], a["pavimento"], a["esistente"]) == pytest.approx((150, 60, 50, 50, 600)) and a["sv"] == pytest.approx(160 / 150)
    assert (b["volume"], b["pareti"], b["tetti"], b["pavimento"]) == pytest.approx((300, 120, 100, 0)) and b["sv"] == pytest.approx(220 / 300)
    assert r[2] is None and r[3] is True


def test_margine_delle_altezze():
    r = node("""const conto = (k) => { const i = E.indicatori(k), s = X.superfici(i, tutti(0)), m = E.htMassimo("E", i.s_su_v); return { S: s.totale, V: i.volume_lordo, sv: i.s_su_v, quota: X.quota(s, { t: 1 }).quota, livello: X.livello(X.quota(s, { t: 1 }).quota), massimo: m.valore }; };
      scrivi([X.margine(casa, conto, 3), X.margine([{ ...casa[0], modificato: true }], conto, 3), X.margine([c("g", q(0, 0, 50, 40), 12)], conto, 1)]);""")
    a = r[0]
    assert [x["S"] for x in a["casi"]] == pytest.approx([372, 504, 636]) and [x["massimo"] for x in a["casi"]] == [0.5, 0.5, 0.55] and a["massimoIncerto"]
    assert [x["livello"] for x in a["casi"]] == ["secondo", "riqualificazione", "riqualificazione"] and a["livelloIncerto"]          # 120/372 = 32 %
    assert [x["S"] for x in r[1]["casi"]] == pytest.approx([460, 504, 548]) and not r[2]["livelloIncerto"]


def test_ht_secondo_intervento_e_data():
    r = node("""const f = (intervento, data = "2026-12-26", ampliamento) => { const x = O.requisitoHt({ intervento, data, ampliamento }); return [x.tabella, x.parte]; };
      scrivi({ a: ["nuovo", "demolizione", "primo", "secondo", "impianto", "generatore", "riqualificazione"].map((i) => f(i)[0]), amp: [f("ampliamento", undefined, "nuovo"), f("ampliamento", undefined, "esistente"), f("ampliamento")],
        prima: [f("nuovo", "2026-06-02")[0], f("nuovo", "2026-06-03")[0]], t: O.requisitoHt({ intervento: "secondo", data: "2026-06-02" }).testo,
        riq: O.calcola({ superficie: 500, intervento: "riqualificazione", regione: "08", data: "2026-12-26" }).esito });""")
    assert r["a"] == [10, 10, 11, None, None, None, None] and r["amp"] == [[10, "nuova"], [None, "edificio"], [10, "nuova"]] and r["prima"] == [None, 10]
    assert "DM 26/6/2015" in r["t"] and "anche per il secondo livello" in r["t"] and r["riq"] == "nessuno"


def test_cambio_uso():
    r = node("""const f = (o) => { const x = X.cambioUso(o); return [x.esito, x.letture.length]; };
      scrivi([f({ prima: "escluso" }), f({ caldo: "si" }), f({ caldo: "si", lavori: true, livello: "secondo" }), f({ caldo: "no", unita: "unisce" }), f({ caldo: "no", unita: "sola" }), f({ caldo: "no", unita: "intero" }), f({ caldo: "non-so" }), f({ dopo: "escluso" })]);""")
    assert r == [["nuovo", 0], ["nessuno", 0], ["esistente", 0], ["ampliamento", 0], ["chiedere", 2], ["chiedere", 2], ["chiedere", 2], ["chiedere", 0]]


def test_diagnosi():
    r = node("""const f = (o) => X.diagnosi({ data: "2026-12-26", ...o }).map((x) => x.esito);
      scrivi([f({ lavoro: "impianto", potenza: 100 }), f({ lavoro: "distacco", potenza: 99 }), f({ lavoro: "impianto" }), f({ lavoro: "impianto", potenza: 300, data: "2026-06-02" }), f({ lavoro: "conto", potenza: 300 }),
        f({ appalto: true, livello: "primo", superficie: 1200 }), f({ appalto: true, livello: "secondo", superficie: 1000 }), f({ appalto: true, livello: "impianto", superficie: 5000 }), f({})]);""")
    no = "non richiesta da questa regola"
    assert r == [["obbligatoria"], [no], ["da verificare"], ["da verificare"], ["da verificare"], ["obbligatoria"], [no], [], []]


def test_area_solare():
    r = node("""const F = [{ settore: "S", m2: 10, luglio: 150 }, { settore: "N", m2: 5, luglio: 70 }, { settore: "E", m2: 0, luglio: 200 }];
      scrivi([X.areaSolare({ finestre: F, g: 0.5, schermo: { S: 0.5 }, roma: 175, utile: 100 }), X.areaSolare({ finestre: F, roma: 175, utile: 10, residenziale: false }), X.areaSolare({ finestre: F, roma: 0, utile: 100 })]);""")
    s, n = 10 * 0.75 * 0.5 * 0.5 * 150 / 175, 5 * 0.75 * 0.5 * 70 / 175
    assert r[0]["area"] == pytest.approx(s + n) and r[0]["rapporto"] == pytest.approx((s + n) / 100) and r[0]["limite"] == 0.03 and r[0]["sotto"] and len(r[0]["righe"]) == 2
    assert r[0]["righe"][0]["peso"] == pytest.approx(s / (s + n)) and r[1]["limite"] == 0.04 and not r[1]["sotto"] and r[2] is None


def test_tappe_e_indirizzo():
    r = node("""const t = [{ data: "2027-03", lavori: { t: 1 }, impianto: "no" }, { data: "2029-05", lavori: { t: 0.5, f: 1 }, impianto: "tutto" }, { data: "", lavori: { p: 1, wS: 1 }, impianto: "no" }], s = X.scriviTappe(t);
      scrivi({ r: X.tappe(sup, t), s, di: X.leggiTappe(s), male: X.leggiTappe("x~t100_z9~boh!a"), l: X.leggiLavori("t100_wNE33.3_f0_w5_p999"), u: [X.unita({ kw: 25, S: 1000, millesimi: 100, pianta: 80 }), X.unita({ kw: 25, S: 1000 })] });""")
    a, b, d = r["r"]
    assert a["livello"] == "riqualificazione" and a["quota"] == pytest.approx(100 * 120 / 504)
    assert b["livello"] == "impianto" and b["insieme"]["quota"] == pytest.approx(31.67, abs=0.01) and b["insieme"]["livello"] == "secondo"      # il tetto conta una volta
    assert d["insieme"]["livello"] == "primo" and d["insieme"]["quota"] == pytest.approx(100 * (159.6 + 120 + 72 * 0.85) / 504)
    assert r["di"] == [{"data": "2027-03", "lavori": {"t": 1}, "impianto": "no"}, {"data": "2029-05", "lavori": {"t": 0.5, "f": 1}, "impianto": "tutto"}, {"data": "", "lavori": {"p": 1, "wS": 1}, "impianto": "no"}]
    assert r["male"] == [{"data": "", "lavori": {"t": 1}, "impianto": "no"}] and r["l"] == {"t": 1, "wNE": 0.333, "p": 1}
    assert r["u"][0] == {"millesimi": 2.5, "pianta": 2, "da": 2, "a": 2.5} and r["u"][1] is None
