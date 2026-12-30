"""Cogenerazione › conti delle pagine cog-* (cog_calcoli.js, emissioni_cog.js), con Node, 30/12/2026. Casi inventati.

- spark spread: esempio fatto a mano senza accise né IVA, pareggi che azzerano davvero il margine, conto orario uguale a quello per fascia se i
  prezzi sono piatti, gas del giorno;
- simulazione: niente correzioni prudenti in partenza, le tre insieme peggiorano il risultato, accumulo e assorbitore;
- confronto: cogeneratore uguale al motore, energia conservata con la pompa di calore, pareggio che riporta al costo di oggi;
- rischio: lineare a funzionamento fisso, mai peggio con la regolazione rifatta;
- CAR: l'inverno mite dà il budget più piccolo; al budget il rendimento globale è proprio la soglia;
- emissioni: giudizio sul termoelettrico, controlli sui dati.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="Node non disponibile")
q = pytest.approx
PROLOGO = r"""
const S = process.argv[1], fs = require("fs"), K = require(S + "/cog_calcoli.js"), CAR = require(S + "/car_calcolo.js"), CHP = require(S + "/chp_calcolo.js"), EM = require(S + "/emissioni_cog.js");
const cat = JSON.parse(fs.readFileSync(S + "/dati/chp/campi.json", "utf8")), N = CAR.tabelle(JSON.parse(fs.readFileSync(S + "/dati/chp/parametri_chp.json", "utf8")));
const v = { Anno: 2025, kWe: 200, etaE: 0.38, etaT: 0.44, xmin: 0.5, CatTermico: "ospedale", CatElettrico: "ospedale", CatFrigo: "ospedale", EtaCaldaie: 0.9, PGcald: 0.45, PGchp: 0.45, PrezzoAcqF: [0.2, 0.19, 0.16], PrezzoCesF: [0.1, 0.1, 0.09],
  ManutOverride: 20, GasFattM: [60, 52, 42, 28, 16, 14, 14, 13, 15, 26, 42, 56].map((x) => x * 1000), ElFattMF: Array.from({ length: 12 }, () => [60000, 40000, 60000]), RegimeScelto: "3. Inseguimento termico", PotAss: 0, CapAcc: 0 };
const semplice = { ...N, kWe: 100, etaE: 0.38, etaT: 0.44, u: 1, EtaCaldaie: 0.9, PCI: 9.525, PGchp: 0.4, PGcald: 0.4, IVAdet: "Sì", ManutOverride: 18, AccGasTh: 0, AccGasEl: 0, AddizReg: 0 };
"""


def node(codice):
    r = subprocess.run([NODE, "-e", PROLOGO + f"console.log(JSON.stringify((() => {{ {codice} }})()));", str(SITO)], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr[-2500:]
    return json.loads(r.stdout)


def test_spark_spread_e_pareggi():
    # gas 0,40 €/Sm³ = 41,995 €/MWh; D = 1/0,38 − 0,44/(0,38·0,9) = 1,345
    r = node("return { s: K.spark(semplice, 0.15), m: K.spark({ ...semplice, u: 0.5 }, 0.15), p: K.pareggi({ ...semplice, u: 0.5 }, 0.09) }")
    g = 0.4 / 9.525 * 1000
    assert r["s"]["lordo"] == q(150 - g / 0.38) and r["s"]["netto"] == q(150 - g * (1 / 0.38 - 0.44 / 0.38 / 0.9) - 18) and r["s"]["netto"] == q(75.5, abs=0.05)
    assert r["m"]["netto"] == q(48.5, abs=0.05)
    p = r["p"]
    z = node(f"return [K.spark({{ ...semplice, u: 0.5 }}, {p['elettricita'] / 1000}).netto, K.spark({{ ...semplice, u: 0.5, PGchp: {p['gas']}, PGcald: {p['gas']} }}, 0.09).netto, K.spark({{ ...semplice, u: {p['quotaCalore']} }}, 0.09).netto]")
    assert z == [q(0, abs=1e-6)] * 3
    # con IVA che non si detrae e accise vere il gas del cogeneratore costa come nel motore
    r = node("const w = { ...semplice, ...N, IVAdet: 'No', IVAgasCHP: '10 % (ridotta)' }, c = CHP.costanti({ OlioKg: 0, OlioPrezzo: 0, AddizReg: 0, ...w }, 18); return [K.spark(w, 0.15).gas, 1000 * CHP.costoGas({ AddizReg: 0, ...w }, c, 1 / 0.38, 1), K.spark(w, 0.15).valore]")
    assert r[0] == q(r[1]) and r[2] == q(150 * 1.22)


def test_spark_spread_ora_per_ora():
    r = node("""const cal = CHP.calendario(2025), piatta = Array.from({ length: 8784 }, (_, k) => (k < 8760 ? 80 : null)), a = K.sparkOre(semplice, cal, piatta, null, { quotaFissa: 70 }), b = K.sparkMesi(semplice, cal, Array(36).fill(0.15), Array(36).fill(0));
      const gas = Array(366).fill(null); gas[0] = 0.4 / K.CONV_PCS; const c = K.sparkOre(semplice, cal, piatta, gas, { quotaFissa: 70 });
      const alta = piatta.map((x, k) => (x === null ? null : k % 24 < 12 ? -60 : 80)), d = K.sparkOre(semplice, cal, alta, null, { quotaFissa: 70 });
      return { a: [a.medio, a.ore, a.oreConvenienti, a.sempre], b: [b.medio.netto, b.ore, b.oreConvenienti, b.sempre], c: c.medio, d: [d.oreConvenienti, d.soloConvenienti - d.sempre] }""")
    assert r["a"] == [q(x) for x in r["b"]] and r["a"][1] == 8760 and r["c"] == q(r["a"][0])
    assert r["d"][0] == 4380 and r["d"][1] > 0


def test_simulazione_correzioni_accumulo_assorbitore():
    r = node("""const ing = K.ingressi(cat, v), s = K.simula(ing, N), a = K.affiancati(ing, N), freddo = K.ingressi(cat, { ...v, PotAss: 100, RegimeScelto: "4. Piena potenza", FrigoMese: [0,0,0,0,20000,60000,80000,80000,40000,0,0,0] });
      return { attive: s.out.opzioniAttive, ris: s.out.Risparmio, a, acc: K.volumi({ ...ing, CapAcc: 400, PerdAcc: 0.005 }, N, [0, 1]).map((x) => x.risparmio), tri: K.trigenerazione(freddo, N, [0, 0.5]).map((x) => [x.freddo, x.diss, x.risparmio]),
        tre: K.PRUDENZA.map((c) => c.id), reg: K.regimi(ing, N).map((x) => x.risparmio), co2: s.out.CO2perFattore[K.TERMO] }""")
    assert not {"X4", "X5", "R1", "R2", "R3", "R4", "R6", "T1"} & set(r["attive"])       # niente correzioni che l'utente non ha chiesto
    assert r["tre"] == ["UsaRendReali", "UsaMonostadio", "UsaCaldaieCHP"]
    assert r["a"]["targa"]["risparmio"] == q(r["ris"]) and r["a"]["prudente"]["risparmio"] < r["ris"] and r["a"]["prudente"]["PES"] < r["a"]["targa"]["PES"]
    assert r["acc"][1] > r["acc"][0]
    assert r["tri"][0][0] == 0 and r["tri"][1][0] > 0 and r["tri"][1][1] < r["tri"][0][1] and r["tri"][1][2] > r["tri"][0][2]
    assert r["a"]["targa"]["co2"] == q(-r["co2"]) and r["co2"] < 0


def test_confronto():
    r = node("""const ing = K.ingressi(cat, v), pdc = { kWt: 150, COP: 3.2, Tm: 55, soloSeConviene: false, investimenti: { chp: 300000 } }, r = K.confronta(ing, N, pdc), s = K.simula(ing, N).out, T = Array.from({ length: 8784 }, (_, k) => (k < 8760 ? 12 - 10 * Math.cos(2 * Math.PI * k / 8760) : null)), f = K.confronta(ing, N, { ...pdc, temperature: T });
      return { a: r.alternative, pre: s.C_Pre, post: s.C_Post, caldaie: s.TotCaldaie, th: s.TotCaricoTh, cop: f.alternative.map((x) => x.COP), targa: K.copOra(pdc, 7), freddo: K.copOra(pdc, -7), solo: K.confronta(ing, N, { ...pdc, COP: 1.2, soloSeConviene: true }).alternative.find((x) => x.id === "pdc") }""")
    a = {x["id"]: x for x in r["a"]}
    assert a["oggi"]["costo"] == q(r["pre"]) and a["chp"]["costo"] == q(r["post"]) and list(a) == ["oggi", "chp", "pdc", "ibrido"]
    for x in a.values():
        assert x["elettricita"] + x["gas"] + x["altro"] + x["certificati"] == q(x["costo"]), x["id"]
    # la pompa toglie gas alle caldaie ed elettricità ne aggiunge, in proporzione al COP
    p = a["pdc"]
    assert p["elettricitaPdc"] == q(p["calorePdc"] / 3.2) and p["prelievo"] - a["oggi"]["prelievo"] == q(p["elettricitaPdc"])
    assert (a["oggi"]["gasSm3"] - p["gasSm3"]) * 9.525 * 0.9 / 1000 == q(p["calorePdc"])
    assert a["ibrido"]["calorePdc"] <= r["caldaie"] / 1000 + 1e-6 and a["ibrido"]["gasSm3"] < a["chp"]["gasSm3"] + 1
    # al prezzo di pareggio la soluzione costa come oggi (certificati e gas fermi)
    k, o = a["chp"]["pareggioEl"], a["oggi"]
    assert o["costo"] - o["elettricita"] + k * o["elettricita"] == q(a["chp"]["costo"] - a["chp"]["elettricita"] + k * a["chp"]["elettricita"])
    assert a["chp"]["VAN"] is not None and a["pdc"]["VAN"] is None
    assert r["targa"] == q(3.2) and r["freddo"] < 3.2 and r["cop"][2] < 3.2 * 48 / 43          # sotto il COP alla temperatura media (12 °C): si scalda quando fa freddo
    assert r["solo"]["elettricitaPdc"] == 0 and r["solo"]["costo"] == q(r["pre"])


def test_rischio():
    r = node("""const ing = K.ingressi(cat, { ...v, PGcald: 0.9, PGchp: 0.9, RegimeScelto: "4. Piena potenza" }), a = K.rischio(ing, N), b = K.rischio(ing, N, { fissaEl: 0.05 }), s = K.simula(ing, N).out;
      const z = CHP.esegui({ ...ing, opz: K.opzioni(ing), PrezzoAcqF: ing.PrezzoAcqF.map((x) => x * 0.8), PrezzoCesF: ing.PrezzoCesF.map((x) => x * 0.8), PGcald: 0.9 * 1.2, PGchp: 0.9 * 1.2 }, { norme: N, dimensionamento: false }).Risparmio;
      return { a, b: b.tabella[0][2].fisso, base: s.Risparmio, z }""")
    a = r["a"]
    assert a["base"] == q(r["base"]) and a["tabella"][2][2]["fisso"] == q(r["base"]) and a["forbice"]["fisso"] == q(r["z"])
    for x in (y for riga in a["tabella"] for y in riga):
        assert x["rifatto"] >= x["fisso"] - 1e-6 and x["fisso"] == q(a["a"] * (1 + x["dx"]) + a["b"] * (1 + x["dy"]) + a["cost"])
    assert any(x["rifatto"] > x["fisso"] + 100 for riga in a["tabella"] for x in riga)      # con il gas caro spegnere conviene
    assert a["a"] * a["pareggioEl"] + a["b"] + a["cost"] == q(0, abs=1e-4)
    assert r["b"] > a["tabella"][0][2]["fisso"]                                              # la parte fissa attenua la variazione
    assert a["conCO2"][0]["risparmio"] == q(r["base"]) and a["conCO2"][2]["risparmio"] < a["conCO2"][1]["risparmio"]


def test_budget_dissipazione_inverno_mite():
    r = node("""const mesi = Array.from({ length: 12 }, (_, i) => (i < 9 ? { E: 330, H: 260, D: 80, gas: 330 / 0.42 / 9.525 * 1000, Imm: 0 } : { E: 330, H: 330 }));
      const d = (kWe, r = 0, diss = null) => K.budgetCar({ kWe, etaE: 0.42, etaT: 0.43, AnnoCostruzione: 2024, AnnoEsercizio: 2026, Tensione: ">= 12 - < 50 kV", ZonaClima: "Zona A", TipoRecupero: "Acqua calda", PCI: 9.525, mesiFatti: 9, mesi, quotaBase: 0.2, r, dissipatoreKW: diss,
        scenari: [["mite", 0.7], ["medio", 1], ["rigido", 1.3]].map(([id, k]) => ({ id, nome: id, fattori: Array(12).fill(k) })), oreMese: Array(12).fill(730) }, N);
      const b = d(600), t = b.scenari.map((s) => ({ d: s.budget.oreInPiu.dissipati, x: s.budget.oreInPiu.MWhe, lim: s.budget.oreInPiu.limite, E: s.E, H: s.H, F: s.F, eta: s.car.EtaGlob, prog: s.progressivo[11] }));
      return { t, piccolo: d(600, 0, 10).scenari[1].budget.oreInPiu.limite, grande: d(1200).sogliaPES, sotto: d(600).sogliaPES, curva: b.curva, soglia: K.prezzoSoglia({ ...semplice, ...N, IVAdet: "No", IVAgasCHP: "10 % (ridotta)", RappDissip: 50 }),
        ore: K.oreMigliori(CHP.calendario(2025), Array.from({ length: 8784 }, (_, k) => (k < 8760 ? k % 24 : null)), { daMese: 11, soglia: 100, quotaFissa: 80, kWe: 500, MWhe: 5 }) }""")
    mite, medio, rigido = r["t"]
    assert mite["d"] < medio["d"] <= rigido["d"] and mite["eta"] < medio["eta"] and mite["E"] == medio["E"]        # il caso critico è l'inverno mite
    for s in r["t"]:
        assert s["prog"] == q(s["eta"])
        if s["lim"] == "rendimento globale" and s["x"] > 0:
            assert (s["E"] + s["x"] + s["H"]) / (s["F"] + s["x"] / 0.42) == q(0.75)
    assert r["piccolo"] == "dissipatore" and r["grande"] == 0.1 and r["sotto"] == 0
    c = [x for x in r["curva"] if x["EtaGlob"] < 0.75]
    assert c and all(0 < x["E_CHP"] < x["E"] and x["PES"] > 0 for x in c)               # sotto soglia l'unità si divide, non si perde tutto
    assert 100 < r["soglia"] < 200
    assert r["ore"]["oltre"] == 31 * 3 and r["ore"]["usate"] == 10 and r["ore"]["minimo"] == 103


def test_emissioni():
    r = node("""const d = { elettrica_mwh: 1000, calore_mwh: 1150, gas_mwh_pci: 2650 }, f = { fattore_gas_t_tj: 59.089, rendimento_caldaia: 0.9 };
      return { t: EM.calcola(d, { ...f, fattore_rete_g_kwh: 366.5 }), a: EM.altre(d, { rendimento_caldaia: 0.9, etaSistema: 0.413 }), ok: EM.controlla(d), alto: EM.controlla({ ...d, calore_mwh: 5000 }), cond: EM.controlla({ ...d, calore_mwh: 1600 }), vuoto: EM.controlla({ ...d, calore_mwh: NaN }),
        p: [EM.conPerdite(100, 0.038, 0), EM.conPerdite(100, 0.038, 1), EM.conPerdite(100, 0, 0.3)], termo: EM.TERMO }""")
    assert r["t"]["evitata_t"] == q(74.6, abs=0.05) and r["termo"] == "termoelettrica_lorda"
    assert r["a"]["primaria_mwh"] == q(1049, abs=1) and r["a"]["tep_evitati"] == q(69.0, abs=0.05)
    assert r["ok"] == [] and r["alto"][0]["livello"] == "errore" and r["cond"][0]["livello"] == "avviso" and r["vuoto"][0]["campo"] == "calore"
    assert r["p"] == [q(100 / 0.962), q(100), q(100)]


def test_nessun_prezzo_di_borsa_nei_file_delle_pagine():
    import re
    for f in [*SITO.glob("cog_*.js"), *SITO.glob("cog-*.html"), SITO / "gme_utente.js"]:
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"\b(?:TTF|IGI|MTE|MT-Gas|EEX)\b", t.split("<main")[-1]), f.name
        assert not re.search(r"(?i)\bforum\b|\bPaolo\b|\bagente [A-Z]\b", t.split("<main")[-1].split("</main>")[0]), f.name
