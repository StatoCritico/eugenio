"""Regole di Ecobonus e Conto Termico in incentivi_calcolo.js, con node e conti fatti a mano (02/01/2027)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="manca node")


def node(js):
    r = subprocess.run(["node", "-e", f"const I = require({json.dumps(str(SITO / 'incentivi_calcolo.js'))}); const out = (() => {{ {js} }})(); console.log(JSON.stringify(out));"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def esiti(riga, parte):
    return [c["esito"] for c in riga["controlli"] if parte in c["testo"]]


def test_scop_ed_efficienza_stagionale():
    # al minimo di legge SCOP e ηs coincidono per ogni macchina: 40·SCOP − 3 (aria, salamoia) o − 8 (acqua di falda)
    t = node("return I.PDC;")
    for nome, x in t.items():
        if x["scop"]:
            assert 40 * x["scop"] - x["corr"] == pytest.approx(x["eta"]), nome
    r = node("""const p = { spesa: 10000, tipo: "aria/acqua", kw: 8, kwVecchio: 24, cop: 3.9, inverter: true }, f = (x, v = {}) => I.ecobonus({ chi: "unita", abitazione: true, zona: "E", disperdente: 400, ...v, lavori: { pdc: { ...p, ...x } } }).righe[0];
      return [f({}), f({ scop: 2.82 }), f({ scop: 2.83 }), f({ eta: 110 }), f({}, { dal2026: false }), f({ scop: 4, cop: 3.89 }), f({ kw: 26.5, scop: 4 }), f({ kw: 26.4, scop: 4 })];""")
    assert esiti(r[0], "SCOP") == ["da verificare"] and r[0]["ammessa"]                    # senza SCOP mai «rispettato»
    assert esiti(r[1], "SCOP") == ["non rispettato"] and not r[1]["ammessa"]
    assert esiti(r[2], "SCOP") == ["rispettato"] and esiti(r[3], "ηs") == ["rispettato"]
    assert esiti(r[4], "SCOP") == []                                                     # lavori iniziati prima del 4/2/2026: solo COP
    assert esiti(r[5], "COP 3,89") == ["non rispettato"]                                 # tutti e due: 3,895 con inverter
    assert esiti(r[6], "potenza") == ["da verificare"] and esiti(r[7], "potenza") == ["rispettato"]      # 24 · 1,1 = 26,4


def test_quarto_dell_involucro_e_u_di_partenza():
    r = node("""const f = (d, x, v = {}) => I.ecobonus({ chi: "unita", abitazione: true, zona: "B", disperdente: d, ...v, lavori: { parete: { spesa: 9000, m2: 80, U: 0.3, U0: 1.2, ...x } } });
      return [f(2000, {}), f(null, {}, { suUnita: true }), f(200, {}, { suUnita: true }), f(400, { U0: 0.35, daEpoca: true }), f(400, { U0: 0.38 }), f(300, { U0: undefined }), f(50, {}, { suUnita: true })];""")
    assert esiti(r[6]["righe"][0], "più grandi") == ["da verificare"]
    assert esiti(r[0]["righe"][0], "25 %") == ["non rispettato"] and r[0]["mancano"] == 420 and "mancano 420 m²" in json.dumps(r[0], ensure_ascii=False)
    assert esiti(r[1]["righe"][0], "dell'unità") == ["da verificare"] and r[1]["detrazione"] == 4500
    assert esiti(r[2]["righe"][0], "25 %") == ["rispettato"] and r[2]["mancano"] == 0
    assert esiti(r[3]["righe"][0], "dall'epoca") == ["non rispettato"] and r[3]["detrazione"] == 0
    assert esiti(r[4]["righe"][0], "prima dei lavori") == ["non rispettato"]                # deve superare, non eguagliare
    assert esiti(r[5]["righe"][0], "prima dei lavori") == ["da verificare"]


def test_costi_massimi():
    r = node("""const f = (x, zona = "E", iva) => I.ecobonus({ chi: "unita", abitazione: true, zona, iva, lavori: { finestre: { spesa: 30000, m2: 20, U: 1, U0: 3, ...x } } });
      return [f({ beni: 24000 }), f({ beni: 24000, oscurante: true }), f({}), f({ spesa: 15000 }), f({ beni: 24000, oscurante: true }, "E", 0.1), f({ beni: 24000 }, "C"),
        I.costoMassimo("parete", { posa: "interno", m2: 1 }, "D").max, I.costoMassimo("pdc", { tipo: "aria/acqua", ibrida: true, kw: 5 }, "D").max];""")
    assert r[0]["spesa"] == 30000 - (24000 - 780 * 20) and r[0]["nonCongrue"] == 8400        # 780 €/m² in zona E
    assert r[1]["spesa"] == 30000 - (24000 - 900 * 20)
    assert r[2]["spesa"] == 30000 and esiti(r[2]["righe"][0], "soli beni") == ["da verificare"]     # solo il totale: avviso, nessun taglio
    assert esiti(r[3]["righe"][0], "congruo") == ["rispettato"]
    assert r[4]["spesa"] == pytest.approx(30000 - 6000 * 1.1)                             # con la sua IVA
    assert r[5]["spesa"] == 30000 - (24000 - 660 * 20)
    assert r[6:] == [104, 1860]


def test_requisiti_degli_altri_lavori():
    r = node("""const f = (k, x, v = {}) => I.ecobonus({ chi: "unita", abitazione: true, zona: "E", ...v, lavori: { [k]: { spesa: 1000, ...x } } }).righe[0];
      return [f("scaldacqua", { cop: 2.6, classeA: true, litri: 200 }), f("scaldacqua", { cop: 2.7, classeA: true, litri: 200 }), f("scaldacqua", { cop: 2.7 }), f("scaldacqua", { cop: 2.7 }, { dal2026: false }),
        f("schermature", { m2: 10, m2Ammessi: 12, gtot: 0.35, mobili: true }), f("schermature", { m2: 10, m2Ammessi: 12, gtot: 0.36, mobili: true }), f("schermature", { m2: 10, m2Ammessi: 0 }), f("solare", { keymark: false, garanzia: true }), f("solare", { keymark: true, garanzia: true }), f("regolazione", { classeB: null, m2: 100 })];""")
    assert [x["ammessa"] for x in r] == [False, True, True, True, True, False, False, False, True, True]
    assert all(c["esito"] == "rispettato" for c in r[1]["controlli"]) and esiti(r[2], "classe") == ["da verificare"] and esiti(r[3], "classe energetica") == []
    assert esiti(r[9], "classe B") == ["da verificare"]


def test_parti_comuni_e_condomini():
    r = node("""const L = { parete: { spesa: 100000, m2: 500, U: 0.2, U0: 1.2 } }, v = { chi: "parti", unita: 10, zona: "E", disperdente: 1000, abitazione: true, lavori: L }, m = I.leggiMillesimi("nome;millesimi;principale\\nRossi;600;sì\\nBianchi;250,5;no\\n\\n;149,5;S\\nsenza numero"), a = I.ecobonus({ ...v, quotaPrincipali: 0.7495 });
      return { a, m, u: I.scriviMillesimi(m.righe), t: I.daIndirizzo("600p_250.5_149.5p_x"), d: I.riparto(a, m.righe), z: I.ecobonus({ ...v, quotaPrincipali: 0 }) };""")
    assert r["a"]["aliquota"] == pytest.approx(0.7495 * 0.5 + 0.2505 * 0.36) and r["z"]["aliquota"] == 0.36      # parti comuni: non conta la casella dell'unità
    assert [x["nome"] for x in r["m"]["righe"]] == ["Rossi", "Bianchi", "Unità 3"] and r["m"]["somma"] == 1000 and r["m"]["scartate"] == ["senza numero"]
    assert r["u"] == "600p_250.5_149.5p" and "Rossi" not in r["u"] and r["t"] == "Unità 1; 600; sì\nUnità 2; 250,5; no\nUnità 3; 149,5; sì"
    assert sum(x["detrazione"] for x in r["d"]) == pytest.approx(r["a"]["detrazione"]) and r["d"][1]["rata"] == pytest.approx(25050 * 0.36 / 10)


def test_cavallo_d_anno_scadenza_e_documenti():
    r = node("""const L = { finestre: { spesa: 40000, m2: 60, U: 1, U0: 3 } }, v = { chi: "unita", abitazione: true, zona: "E", lavori: L }, a = I.ecobonus({ ...v, giaDetratte: 70000 }), b = I.ecobonus({ ...v, giaDetratte: 96000 });
      return { a, b, s: [I.scadenzaEnea("2027-01-31"), I.scadenzaEnea("2027-12-15"), I.scadenzaEnea("2027-02-30"), I.scadenzaEnea("")], c: I.calendario("2027-01-31", new Date("2027-01-02T10:00:00Z")), d: I.documenti(v, a), e: I.documenti({ ...v, chi: "parti" }, a), casa: I.bonusCasa(a), no: I.bonusCasa(a, { residenziale: false }) };""")
    assert r["a"]["tetto"] == 26000 == r["a"]["spesa"] and r["a"]["oltre"] == 14000 and r["b"]["tetto"] == 0 == r["b"]["detrazione"]
    assert r["s"] == ["2027-05-01", "2028-03-14", None, None]                            # 90 giorni, anche a cavallo d'anno bisestile
    assert "DTSTART;VALUE=DATE:20270501\r\nDTEND;VALUE=DATE:20270502" in r["c"] and r["c"].startswith("BEGIN:VCALENDAR\r\n") and r["c"].endswith("END:VCALENDAR\r\n") and "DTSTAMP:20270102T100000Z" in r["c"]
    assert any("non risulta richiesto" in d[1] for d in r["d"]) and any(d[0].startswith("Delibera") for d in r["e"])
    assert r["casa"]["detrazione"] == 20000 and r["no"]["detrazione"] == 0


def test_conto_termico_macchine():
    r = node("""const f = (x, v = {}) => I.contoTermico({ soggetto: "residenziale", zona: "E", ...v, lavori: { pdc: { spesa: 20000, kw: 10, ...x } } }).righe[0];
      return [f({ tipo: "acqua/acqua, media temperatura", scop: 2.95 }), f({ tipo: "acqua/acqua, bassa temperatura", scop: 3.325 }), f({ tipo: "aria/aria VRF", scop: 4 }), f({ tipo: "aria/aria VRF", scop: 4, kw: 12.1 }), f({ tipo: "aria/aria rooftop", scop: 3.2 }), f({ tipo: "aria/aria rooftop", scop: 3.2, ci: 0.1 }),
        f({ tipo: "aria/acqua, media temperatura", scop: 4, ibrida: true }, { soggetto: "impresa" }), f({ tipo: "aria/acqua, media temperatura", scop: 4, spesa: 5000 }), f({ tipo: "aria/acqua, media temperatura", eta: 157 })];""")
    assert r[0]["kp"] == pytest.approx(1) and r[1]["kp"] == pytest.approx(1)              # 8 punti, non 3
    assert not r[2]["ammessa"] and r[3]["ammessa"]                                       # VRF solo oltre 12 kW
    assert r[4]["incentivo"] == 0 and esiti(r[4], "Ci") == ["da verificare"]
    assert r[5]["annuo"] == pytest.approx(0.1 * 10 * 1700 * (1 - 1 / 3.2))
    assert not r[6]["ammessa"]                                                           # imprese: niente ibridi a gas
    assert r[7]["comanda"] == "spesa" and r[7]["spesaUtile"] == pytest.approx(r[7]["formula"] / 0.65) and r[8]["formula"] == pytest.approx(r[7]["formula"])


def test_conto_termico_tempi_imprese_biomassa():
    r = node("""const s = { spesa: 9000, tipo: "stufa", kw: 12, ce: 1.5, stelle5: true, sostituisce: true }, f = (b, v = {}) => I.contoTermico({ soggetto: "residenziale", zona: "E", ...v, lavori: { biomassa: { ...s, ...b } } }), P = { spesa: 90000, kw: 60, tipo: "aria/acqua, media temperatura", scop: 4 };
      return { a: f({}), b: f({ stelle5: false }), c: f({ tipo: "caldaia", accumulo: 239 }), d: f({ tipo: "caldaia", accumulo: 240 }), s: f({}, { slitta: true }), i: f({ spesa: 2000 }, { soggetto: "impresa" }),
        g: I.contoTermico({ soggetto: "residenziale", zona: "E", lavori: { pdc: P } }), q: [I.imprese({ lavori: { parete: { spesa: 1 } } }, 0.15), I.imprese({ lavori: { parete: { spesa: 1 }, tetto: { spesa: 1 } } }, 0.15), I.imprese({ lavori: {} }, 1)] };""")
    assert r["a"]["righe"][0]["annuo"] == pytest.approx(1167.5, abs=1)                     # 3,35 · ln 12 · 1.700 · 0,055 · 1,5
    assert not r["b"]["righe"][0]["ammessa"] and not r["c"]["righe"][0]["ammessa"] and r["d"]["righe"][0]["ammessa"]
    assert r["s"]["flussi"][0] == 0 and r["s"]["flussi"][1] == pytest.approx(r["a"]["totale"])
    assert r["i"]["totale"] == pytest.approx(900)                                        # imprese: 45 % di 2.000
    assert r["g"]["totale"] > 15000 and not r["g"]["unica"] and r["g"]["flussi"] == pytest.approx([r["g"]["totale"] / 5] * 5)
    assert [x and x["basta"] for x in r["q"]] == [True, False, None]                     # 10 % con un lavoro, 20 % con più lavori


def test_ammissibilita_e_combinazioni():
    r = node("""const bene = { generatore: "si", smaltito: "si", locali: "si", distacco: "no", riserva: "no", altrui: "no", soloacqua: "no", recente: "no" }, a = (x) => I.ammissibilita({ ...bene, ...x }).esito, L = { pdc: { spesa: 1 }, scaldacqua: { spesa: 1000, incentivo: 400 } };
      return [I.ammissibilita().esito, a({}), a({ altrui: "si" }), a({ altrui: "si", distacco: "si" }), I.combinazioni({ unaCaldaia: true, soggetto: "residenziale", fotovoltaico: true, lavori: L }).map((c) => c[1]), I.combinazioni({ soggetto: "terziario", fotovoltaico: true, lavori: L }).map((c) => c[1]),
        I.combinazioni({ soggetto: "pa", fotovoltaico: true, lavori: { pdc: { spesa: 1, ibrida: true } } }).map((c) => c[1]), I.contoTermico({ unaCaldaia: true, lavori: L }).totale, I.contoTermico({ lavori: L }).totale];""")
    assert r == ["da completare", "ammissibile", "chiedere al GSE", "probabilmente no", [False, False], [None, True], [False], 0, 400]
