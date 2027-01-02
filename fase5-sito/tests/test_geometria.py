"""Calcoli di edificio_geometria.js con node (02/01/2027): piani, luce in una stanza, rapporto con il pavimento, prima e dopo il cappotto,
scheda. I casi sono calcolati a mano; il cappotto si confronta con la sagoma allargata da shapely. Nessuna rete, nessun browser."""
from __future__ import annotations

import io
import json
import math
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
TESTA = f"""
globalThis.EUGENIO_FV = require({json.dumps(str(SITO / 'fv_motore.js'))});
const E = require({json.dumps(str(SITO / 'edifici_calcoli.js'))}), G = require({json.dumps(str(SITO / 'edificio_geometria.js'))});
const q = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]];
const c = (id, ring, gronda, o = {{}}) => ({{ id, edificio: "E", ring, gronda, colmo: null, tetto: "piano", uso: "residenziale", ...o }});
const scrivi = (x) => console.log(JSON.stringify(x));
"""


def node(codice: str):
    r = subprocess.run(["node", "-e", TESTA + codice], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


# ------------------------------------------------------------------ piani
def test_piani_totali_e_correzioni():
    r = node("""const k = [c(1, q(0, 0, 20, 10), 10.8), c(2, q(20, 0, 10, 10), 7.3)];
      scrivi({ base: G.pianiUtili(k), scritti: G.pianiUtili(k, { interrati: 1, correzioni: { 0: { lorda: 250, muri: 50 }, 1: { quota: 90 }, 2: { caldo: false }, i1: { caldo: true } } }), lorda: G.pianiUtili(k, { lorda: 1600 }), due: G.pianiUtili(k, { piani: 2 }),
        torre: [G.pianiUtili([c(1, q(0, 0, 20, 10), 7.3), c(2, q(5, 2, 5, 5), 14.3)]).totale.lorda, E.superfici([c(1, q(0, 0, 20, 10), 7.3), c(2, q(5, 2, 5, 5), 14.3)]).superficie_lorda.valore] });""")
    b = r["base"]                                                              # 3 piani da 200 e 2 da 100
    assert [x["lorda"] for x in b["righe"]] == [300, 300, 200] and b["totale"]["netta"] == pytest.approx(800 * 0.82) and b["totale"]["nettaCalda"] == b["totale"]["netta"]
    s = r["scritti"]
    assert [x["id"] for x in s["righe"]] == ["i1", "0", "1", "2"]
    assert [x["netta"] for x in s["righe"]] == pytest.approx([300 * 0.82, 200, 270, 164])
    assert s["totale"]["nettaCalda"] == pytest.approx(246 + 200 + 270) and s["totale"]["lorda"] == pytest.approx(300 + 250 + 300 + 200)
    assert r["lorda"]["totale"]["lorda"] == pytest.approx(1600) and [x["lorda"] for x in r["due"]["righe"]] == [300, 200]      # 2 · 7,3/10,8 = 1,35 → 1 piano
    assert r["torre"] == pytest.approx([175 * 2 + 25 * 4] * 2)                  # corpi sulla stessa pianta: una volta sola


def test_sottotetto_alto_almeno_un_metro_e_mezzo():
    r = node("""const t = (tetto) => G.quotaAlta(c(1, q(0, 0, 20, 10), 6, { colmo: 9, tetto }), 1.5);
      const p = G.pianiUtili([c(1, q(0, 0, 20, 10), 6, { colmo: 9, tetto: "capanna" })]);
      scrivi({ q: ["capanna", "monofalda", "padiglione", "piano"].map(t), basso: G.quotaAlta(c(1, q(0, 0, 20, 10), 6, { colmo: 7, tetto: "capanna" }), 1.5), s: p.righe[p.righe.length - 1] });""")
    assert r["q"] == pytest.approx([0.5, 0.5, 0.5 * 0.75, 0]) and r["basso"] == 0          # padiglione: rettangolo di 15 × 5 m su 20 × 10
    assert r["s"]["nome"] == "sottotetto" and r["s"]["lorda"] == pytest.approx(100) and r["s"]["caldo"] is False


def test_correzioni_nell_indirizzo():
    r = node("""const o = { 0: { lorda: 210, quota: 80, caldo: true }, s: { muri: 5.5 }, i1: { caldo: false } }; const t = G.scriviCorrezioni(o);
      scrivi({ t, r: G.leggiCorrezioni(t), male: G.leggiCorrezioni("x_1~0_-5__~__proto___1~1_abc___1"), vuoto: G.scriviCorrezioni({}) });""")
    assert r["r"] == {"0": {"lorda": 210, "quota": 80, "caldo": True}, "s": {"muri": 5.5}, "i1": {"caldo": False}} and r["vuoto"] == ""
    assert r["male"] == {"1": {"caldo": True}} and re.fullmatch(r"[\w.~]+", r["t"])


# ------------------------------------------------------------------ luce e aria
def test_cielo_visto_dalla_finestra():
    r = node("""const f = { larghezza: 1.2, altezza: 1.5 }, o = (h) => new Float32Array(72).fill(h);
      scrivi({ libera: G.cieloFinestra(f), ost: [20, 30, 60].map((a) => G.cieloFinestra({ ...f, ostruzione: a })), tutto: G.cieloFinestra({ ...f, orizzonte: o(90) }), corte: G.cieloFinestra({ ...f, orizzonte: o(30) }), dietro: G.cieloFinestra({ ...f, azimut: 180, orizzonte: Float32Array.from({ length: 72 }, (_, k) => (Math.cos((k * 5 - 180) * Math.PI / 180) < -0.01 ? 80 : 0)) }),
        rientro: [0.1, 0.4, 1].map((a) => G.cieloFinestra({ ...f, arretramento: a })), sporto: [0.5, 1, 2].map((s) => G.cieloFinestra({ ...f, sporto: s, sopra: 0.3 })), sito: E.cieloVisto(o(30), 90, 180) });""")
    assert r["libera"] == pytest.approx(0.5)
    assert r["ost"] == pytest.approx([(1 - math.sin(math.radians(a))) / 2 for a in (20, 30, 60)], abs=3e-3)       # ostacolo lungo e parallelo
    assert r["tutto"] == 0 and r["dietro"] == pytest.approx(0.5, abs=1e-3)       # ciò che sta dietro la facciata non conta
    assert r["corte"] == pytest.approx(0.5 * r["sito"], abs=3e-3)                # stessa regola del cielo visto dalle facciate
    assert 0.5 > r["rientro"][0] > r["rientro"][1] > r["rientro"][2] > 0 and 0.5 > r["sporto"][0] > r["sporto"][1] > r["sporto"][2] > 0


def test_sporto_infinito_come_formula():
    """Sporto di s metri sopra il vetro: dal punto a quota y si vede il cielo sotto l'angolo β = atan((H + d − y)/s), cioè sen β / 2."""
    r = node("scrivi(G.cieloFinestra({ larghezza: 1, altezza: 1.5, sporto: 1, sopra: 0.3 }));")
    atteso = sum(math.sin(math.atan((1.8 - y * 1.5) / 1)) / 2 for y in (1 / 6, 0.5, 5 / 6)) / 3
    assert r == pytest.approx(atteso, abs=4e-3)


def test_fattore_medio_a_mano():
    r = node("""const s = { stanza: { larghezza: 3.5, profondita: 4, altezza: 2.7 }, finestra: { numero: 1, larghezza: 1.2, altezza: 1.5, telaio: 0.25 }, vetro: 0.7 };
      scrivi({ a: G.luce({ ...s, cielo: 0.5 }), meta: G.luce({ ...s, cielo: 0.25 }), luc: G.luce({ ...s, cielo: 0.5, lucernario: 1, cieloLucernario: 1 }) });""")
    S = 28 + 40.5
    rm = (14 * 0.3 + 14 * 0.7 + (40.5 - 1.8) * 0.6 + 1.8 * 0.1) / S
    assert r["a"]["superfici"] == pytest.approx(S) and r["a"]["riflessione"] == pytest.approx(rm)
    assert r["a"]["fattore"] == pytest.approx(100 * 0.7 * 1.35 * 0.5 / (S * (1 - rm))) == pytest.approx(1.519, abs=1e-3)
    assert r["meta"]["fattore"] == pytest.approx(r["a"]["fattore"] / 2) and r["luc"]["fattore"] > 2 * r["a"]["fattore"]      # un m² in orizzontale vede il doppio del cielo


def test_rapporto_con_il_pavimento():
    r = node("""const f = { pavimento: 14, larghezza: 1.2, altezza: 1.5, telaio: 0.25 }; scrivi([G.aria({ ...f, risvolto: 0.03 }), G.aria({ ...f, apribile: 0.5 }), G.aria({ ...f, pavimento: 20 }), G.aria({ ...f, numero: 2, risvolto: 0.05 })]);""")
    a, b, p, due = r
    assert a["serve"] == 1.75 and a["oggi"]["foro"] == pytest.approx(1.8) and a["dopo"]["foro"] == pytest.approx(1.14 * 1.47) and a["dopo"]["vetro"] == pytest.approx(1.14 * 1.47 * 0.75)
    assert (1.2 - 2 * a["margine"]) * (1.5 - a["margine"]) == pytest.approx(1.75) and 0.01 < a["margine"] < 0.013
    assert b["oggi"]["rapporti"]["apribile"] == pytest.approx(0.9 / 14) and p["margine"] == 0 and p["pavimentoMassimo"]["oggi"] == pytest.approx(14.4)
    assert due["dopo"]["foro"] == pytest.approx(2 * 1.1 * 1.45) and 2 * (1.2 - 2 * due["margine"]) * (1.5 - due["margine"]) == pytest.approx(1.75)


# ------------------------------------------------------------------ cappotto
def _sagome():
    from shapely.affinity import rotate
    from shapely.geometry import Polygon, box
    return {"scatola": box(0, 0, 20, 10), "elle": Polygon([(0, 0), (20, 0), (20, 8), (8, 8), (8, 18), (0, 18)]), "ruotata": rotate(box(0, 0, 14, 9), 31), "trapezio": Polygon([(0, 0), (18, 0), (14, 9), (3, 9)]),
            "cortile": Polygon(box(0, 0, 30, 30).exterior.coords, [list(box(10, 10, 20, 20).exterior.coords)[::-1]])}


def test_cappotto_esterno_come_la_sagoma_allargata():
    pytest.importorskip("shapely")
    F, H, s, t = _sagome(), 9.0, 0.14, 0.2
    casi = {k: {"ring": [list(p) for p in g.exterior.coords], "buchi": [[list(p) for p in r.coords] for r in g.interiors]} for k, g in F.items()}
    r = node(f"""const F = {json.dumps(casi)}; scrivi(Object.fromEntries(Object.entries(F).map(([k, g]) => [k, G.cappotto([c(1, g.ring, {H}, {{ buchi: g.buchi }})], [], {{ parete: {s}, tetto: {t} }})])));""")
    for k, g in F.items():
        b, d = g.buffer(s, join_style=2), r[k]["dopo"]
        assert d["pianta"] == pytest.approx(b.area) and d["tetti"] == pytest.approx(b.area) and d["volume"] == pytest.approx(b.area * (H + t)) and d["pareti"] == pytest.approx(b.length * (H + t)), k
        assert d["sv"] == pytest.approx((2 * b.area + b.length * (H + t)) / (b.area * (H + t)))
        assert r[k]["prima"]["volume"] == pytest.approx(g.area * H) and r[k]["nettaPersa"] == 0


def test_cappotto_due_corpi_come_uno():
    """Una pianta a elle fatta di due corpi accostati dà gli stessi numeri della stessa elle in un corpo solo."""
    r = node("""const o = { parete: 0.14, tetto: 0.1 }, due = [c(1, q(0, 0, 20, 8), 9), c(2, q(0, 8, 8, 10), 9)], una = [c(1, [[0, 0], [20, 0], [20, 8], [8, 8], [8, 18], [0, 18], [0, 0]], 9)];
      const i = { parete: 0.1, posaParete: "interno", muro: 0.3 }; scrivi({ due: G.cappotto(due, [], o), una: G.cappotto(una, [], o), idue: G.cappotto(due, [], { ...i, piani: { 1: 3, 2: 3 } }).nettaPersa, iuna: G.cappotto(una, [], { ...i, piani: { 1: 3 } }).nettaPersa });""")
    for k in ("volume", "pareti", "tetti", "pianta", "disperdente"):
        assert r["due"]["dopo"][k] == pytest.approx(r["una"]["dopo"][k]), k
    assert r["due"]["spigoli"] == pytest.approx(4 * 9) and r["idue"] == pytest.approx(r["iuna"])


def test_cappotto_interno_vicini_e_altezze():
    r = node("""const k = [c(1, q(0, 0, 20, 10), 9)], v = [c("a", q(20, 0, 10, 10), 20, { edificio: "A" }), c("b", q(0, 14, 10, 5), 6, { edificio: "B" })];
      scrivi({ i: G.cappotto(k, [], { parete: 0.1, posaParete: "interno", tetto: 0.08, posaTetto: "interno", pavimento: 0.05, muro: 0.4, piani: { 1: 3 } }), v: G.cappotto(k, v, { parete: 0.12 }) });""")
    i, v = r["i"], r["v"]
    assert i["dopo"]["volume"] == i["prima"]["volume"] == 1800 and i["dopo"]["pareti"] == i["prima"]["pareti"]
    assert i["nettaPersa"] == pytest.approx(3 * (19.2 * 9.2 - 19 * 9))            # dentro i muri da 40 cm: 19,2 × 9,2 m → 19 × 9 m
    assert (i["altezza"]["ultimo"], i["altezza"]["terra"]) == pytest.approx((2.62, 2.65))
    # il lato est è in aderenza a un edificio più alto: crescono solo tre lati (20,12 × 10,24)
    assert v["aderenti"] == 1 and v["distanza"]["oggi"] == pytest.approx(4) and v["distanza"]["dopo"] == pytest.approx(3.88)
    assert v["dopo"]["pianta"] == pytest.approx(20.12 * 10.24) and v["dopo"]["volume"] == pytest.approx(20.12 * 10.24 * 9)
    assert v["dopo"]["pareti"] == pytest.approx((2 * 20.12 + 10.24) * 9)


# ------------------------------------------------------------------ vetri e scheda
def test_una_stima_sola_dei_vetri():
    r = node("""const g = E.indicatori([c(1, q(0, 0, 20, 10), 10.5)]), v = { settori: { ...Object.fromEntries(E.SETTORI.map((s) => [s, 0])), S: 45, N: 30 }, finestre: 40 };
      scrivi({ dis: E.quotaVetrataStimata(g, "residenziale", v), uso: E.quotaVetrataStimata(g, "residenziale"), zero: E.quotaVetrataStimata(g, "capannone", { settori: v.settori, finestre: 0 }) });""")
    disp = 630 + 400
    assert r["dis"]["fonte"] == "disegnate" and r["dis"]["m2"] == pytest.approx(75) and r["dis"]["quota"] == pytest.approx(7500 / disp)
    assert r["uso"]["fonte"] == "uso" and r["uso"]["quota"] == pytest.approx(100 * 0.15 * 630 / disp) and r["zero"]["fonte"] == "uso" and r["zero"]["finestre_su_pareti"] == 0.08


def test_scheda_csv_excel_e_modello():
    r = node("""const k = [c("a", q(0, 0, 20, 10), 6, { colmo: 9, tetto: "capanna", quota: 12 }), c("b", q(20, 0, 10, 10), 9)], v = [c("v", q(0, 10, 20, 5), 4, { edificio: "V" })], d = G.scheda({ nome: "=prova", comune: "Rimini", corpi: k, vicini: v, uso: "uffici", superfici: E.superfici(k), piani: G.pianiUtili(k), fonti: ["Sagome: prova"] });
      const X = require(process.cwd() + "/documenti_locali.js") , D = X.xlsx ? X : globalThis.EUGENIO_DOCUMENTI, ff = require(process.cwd() + "/lib/fflate/fflate.js");
      scrivi({ g: E.indicatori(k, v), d, csv: G.csv(d, "02/01/2027"), x: Buffer.from(D.xlsx(ff, d)).toString("base64"), m: G.modello3d(k, ([x, y]) => [12 + x / 1e5, 44 + y / 1e5], { nome: "p" }) });""".replace("process.cwd()", json.dumps(str(SITO))))
    g, d, testo = r["g"], r["d"], r["csv"]
    assert testo.startswith("Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0)") and "circa 3 m" in testo and '"=prova – Rimini"' in testo
    for x in ("Pareti per orientamento", "timpano", "altro corpo dello stesso edificio", "edificio vicino", "Rapporto S/V", "Sagome: prova", "sottotetto"):
        assert x in testo, x
    t = d["sezioni"][2]["blocchi"][0]["righe"]                                  # una riga per superficie di ogni corpo
    aria = sum(x[6] for x in t if x[2] == "aria esterna")
    assert aria == pytest.approx(g["pareti_esposte"] + g["superficie_tetti"]) and sum(x[6] for x in t if x[1] == "timpano") == pytest.approx(30)
    assert sum(x[6] for x in t if x[2] == "edificio vicino") == pytest.approx(80) and sum(x[6] for x in t if x[2].startswith("altro corpo")) == pytest.approx(2 * 60)
    o = d["sezioni"][1]["blocchi"][0]["righe"]
    assert o[-1][1] == pytest.approx(g["pareti_esposte"]) and o[-1][2] + o[-1][3] == pytest.approx(o[-1][1])
    import base64
    z = zipfile.ZipFile(io.BytesIO(base64.b64decode(r["x"])))
    fogli = z.read("xl/workbook.xml").decode()
    assert all(x in fogli for x in ("Riepilogo", "Superfici per corpo", "Corpi", "Piani", "Info")) and "CC BY 4.0" in z.read("xl/worksheets/sheet1.xml").decode()
    m = r["m"]
    assert m["formato"] == "eugenio-modello-1" and len(m["features"]) == 2 and m["features"][0]["properties"]["colmo"] == 9 and m["features"][0]["properties"]["quota_terreno"] == 12
