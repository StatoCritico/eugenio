"""«Calcolo CHP in autoconsumo» senza browser (30/12/2026): medie per fascia dei prezzi dell'utente, origini dei prezzi, indicatori, le sole tre
correzioni prudenti, avvisi e giudizio, bollette ricostruite dalla curva, scheda Word, parametri pubblicati e testi della pagina."""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
SITO = RADICE / "fase5-sito" / "sito"
NODE = shutil.which("node")
CAMPI = json.loads((SITO / "dati/chp/campi.json").read_text(encoding="utf-8"))
con_node = pytest.mark.skipif(not NODE, reason="Node non disponibile")
TESTA = """
const S = process.argv[1] + "/", fs = require("fs"), M = require(S + "chp_calcolo.js"), A = require(S + "car_calcolo.js"), K = require(S + "chp_consumi.js");
const cat = JSON.parse(fs.readFileSync(S + "dati/chp/campi.json")), norme = A.tabelle(JSON.parse(fs.readFileSync(S + "dati/chp/parametri_chp.json")));
const modelli = M.modelliDa(JSON.parse(fs.readFileSync(S + "dati/chp/modelli.json"))), ing = JSON.parse(fs.readFileSync(0, "utf8"));
const caso = (v, s) => M.daCatalogo(cat, { ...ing, ...v }, s || {}, { modelli });
"""
BASE = {"Anno": 2025, "ModelloScelto": "generico 100 kWe (indicativo)", "Scala": 3, "PGcald": 0.45, "PGchp": 0.43, "PrezzoAcqF": [[0.19, 0.18, 0.16]], "PrezzoCesF": [[0.07, 0.08, 0.06]],
        "GasFattM": [[x * 1000] for x in (60, 50, 40, 20, 12, 9, 8, 8, 10, 20, 45, 58)], "ElFattMF": [[90000, 60000, 90000]] * 12}


def node(codice, ingressi=None):
    r = subprocess.run([NODE, "-e", TESTA + codice, str(SITO)], input=json.dumps(ingressi if ingressi is not None else BASE), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2500:]
    return json.loads(r.stdout)


@con_node
def test_medie_per_fascia():
    o = node("""
const cal = M.calendario(2025, null), s = Array.from({ length: 8784 }, (_, k) => (cal.valido[k] ? 100 + 10 * cal.fascia[k] + cal.mese[k] : null));
const m = M.medieFasce(s, cal), t = s.slice(); let tolte = 0;
for (let k = 0; k < 8784; k++) if (cal.valido[k] && cal.mese[k] === 2) { t[k] = null; tolte++; }
const q = M.medieFasce(t, cal); console.log(JSON.stringify({ m, tolte, q, vuota: M.medieFasce(null, cal), ore: Array.from(cal.oreMF) }));""")
    ore, m = o["ore"], o["m"]
    for f in range(3):
        n = [ore[i * 3 + f] for i in range(12)]
        assert m[f"f{f + 1}"] == pytest.approx(100 + 10 * f + sum(i * x for i, x in enumerate(n)) / sum(n), rel=1e-12)
    assert m["ore"] == 8760 and m["mancanti"] == 0 and m["perMese"][4] == [104, 114, 124]
    assert o["q"]["mancanti"] == o["tolte"] == 744 and o["q"]["perMese"][2] == [None] * 3
    assert o["vuota"]["f1"] is None and o["vuota"]["mancanti"] == 8760


@con_node
def test_origini_dei_prezzi():
    o = node("""
const cal = M.calendario(2025, null), ora = Array.from({ length: 8784 }, (_, k) => (cal.valido[k] ? 90 + 20 * (cal.fascia[k] === 0) : null)), gas = Array.from({ length: 366 }, (_, g) => (g < 365 ? 40 : null));
const p = (v, s) => { const x = M.prepara({ ...caso(v, s) }, norme); return { imm: x.PrezzoCesMF[0], caldaie: x.PGcald, chp: x.PGchp, av: x._avvisi.map((a) => a.codice) }; };
const D = "medie dei dati GME", out = { mano: p({}, { PrezzoZonaleOra: ora, PrezzoGasGiorno: gas }), medie: p({ OriginePrezzoImm: D, CostoVendita: 5, OriginePrezzoGas: D, GasSpread: 0.1 }, { PrezzoZonaleOra: ora, PrezzoGasGiorno: gas }),
  vuote: p({ OriginePrezzoImm: D, OriginePrezzoGas: D }) };
const r = M.analizza(caso({ OriginePrezzoImm: D }, { PrezzoZonaleOra: ora }), norme).out; out.pesate = r.prezzoImmesso.pesate; out.iva = ["impresa", "ente pubblico", "condominio", "ente non commerciale"].map(M.ivaDetraibile);
const senza = caso({ TipoSoggetto: "impresa" }); delete senza.IVAdet; out.impresa = M.prepara(senza, norme).IVAdet; console.log(JSON.stringify(out));""")
    pcs = next(c["predefinito"] for c in CAMPI["campi"] if c["id"] == "PCSgas")
    assert o["mano"]["imm"] == [0.07, 0.08, 0.06] and (o["mano"]["caldaie"], o["mano"]["chp"]) == (0.45, 0.43)
    assert o["medie"]["imm"] == pytest.approx([0.105, 0.085, 0.085]) and o["medie"]["caldaie"] == o["medie"]["chp"] == pytest.approx(40 * pcs + 0.1)
    assert o["vuote"]["imm"] == [0.07, 0.08, 0.06] and o["vuote"]["chp"] == 0.43 and {"IMM", "GAS"} <= set(o["vuote"]["av"])
    assert o["pesate"][0] == pytest.approx(110) and o["pesate"][2] == pytest.approx(90)
    assert o["iva"] == ["Sì", "No", "No", "No"] and o["impresa"] == "Sì"


@con_node
def test_prezzi_di_un_altro_anno():
    """Fasce dell'anno dei prezzi, non di quello dei consumi: il 1° gennaio e i giorni della settimana cambiano."""
    o = node("""
const D = "medie dei dati GME", f = (a) => { const c = M.calendario(a, M.festaDal2026(a)); return Array.from({ length: 8784 }, (_, k) => (c.valido[k] ? [100, 80, 50][c.fascia[k]] : null)); };
const p = (a, x) => M.prepara(caso({ OriginePrezzoImm: D, AnnoPrezzi: x }, { PrezzoZonaleOra: f(a) }), norme).PrezzoCesMF[0];
const r = M.analizza(caso({ OriginePrezzoImm: D, AnnoPrezzi: 2026 }, { PrezzoZonaleOra: f(2026) }), norme).out;
console.log(JSON.stringify({ a24: p(2024, 2024), a26: p(2026, 2026), stesso: p(2025, 2025), sbagliato: p(2024, undefined), pesate: r.prezzoImmesso.pesate, anno: r.prezzoImmesso.medie.anno, conv: M.MWH_SM3 }));""")
    for k in ("a24", "a26", "stesso"):
        assert o[k] == pytest.approx([0.1, 0.08, 0.05], abs=1e-12), k
    assert o["sbagliato"][0] < 0.0999 and o["pesate"] is None and o["anno"] == 2026
    assert o["conv"] == 0.0107 == next(c["predefinito"] for c in CAMPI["campi"] if c["id"] == "PCSgas")


@con_node
def test_indicatori_economici():
    """Stesse definizioni del calcolo fotovoltaico, rifatte qui in Python; con e senza prestito e detrazione."""
    o = node("""
const f = (v) => { const { p, out } = M.analizza(caso(v), norme), s = out.scenari[0]; return { F: s.flussi, VAN: out.VAN, I: out.indicatori, inv: out.InvTot, N: p.Durata, r: p.Tasso, fin: s.finanziamento, S: out.Risparmio }; };
console.log(JSON.stringify({ solo: f({}), debito: f({ FinQuota: 0.6, FinTasso: 0.04, FinAnni: 10, QuotaDetrazione: 0 }), detr: f({ QuotaDetrazione: 0.5 }), co2: f({ PrezzoCO2: 50, AnnoCO2: 2027 }) }));""")
    for x in o.values():
        F, r, N, i = x["F"], x["r"], x["N"], x["I"]
        van = sum(v / (1 + r) ** n for n, v in enumerate(F))
        assert x["VAN"] == pytest.approx(van)
        pos, neg = sum(v * (1 + r) ** (N - n) for n, v in enumerate(F[:N + 1]) if v > 0), -sum(v / (1 + r) ** n for n, v in enumerate(F) if v < 0)
        assert i["MIRR"] == pytest.approx((pos / neg) ** (1 / N) - 1) and i["IndiceProfitto"] == pytest.approx(van / x["inv"])
        assert i["RenditaAnnua"] == pytest.approx(van * r / (1 - (1 + r) ** -N)) and i["ROI"] == pytest.approx(sum(F) / x["inv"])
        prima = [v + (0 if not x["fin"] else x["fin"]["rata"] if 1 <= n <= 10 else -x["fin"]["importo"] if n == 0 else 0) for n, v in enumerate(F)]
        assert sum(v / (1 + i["TIRprimaDebito"]) ** n for n, v in enumerate(prima)) == pytest.approx(0, abs=1e-3)
        # benefici meno costi (investimento compreso) = VAN prima del debito
        assert (i["BeneficiCosti"] > 1) == (sum(v / (1 + r) ** n for n, v in enumerate(prima)) > 0)
        if x["fin"]:
            assert i["LLCR"] == pytest.approx(sum(prima[n] / 1.04 ** n for n in range(1, 11)) / x["fin"]["importo"])
        else:
            assert i["LLCR"] is None
    assert o["detr"]["VAN"] - o["solo"]["VAN"] == pytest.approx(sum(0.5 * min(o["solo"]["inv"], 100000) / 10 / 1.06 ** n for n in range(1, 11)))
    assert o["co2"]["VAN"] < o["solo"]["VAN"]


@con_node
def test_solo_tre_correzioni_e_spente():
    o = node("""
const v = Object.fromEntries(cat.campi.map((c) => [c.id, c.predefinito])), acc = (x) => Object.keys(M.opzioniDaCampi({ ...v, ...x })).filter((k) => !M.SEMPRE.includes(k) && !["D12", "E1"].includes(k));
const r = M.analizza(caso({}), norme).out, tre = M.analizza(caso({ UsaRendReali: "Sì", UsaMonostadio: "Sì", UsaCaldaieCHP: "Sì" }), norme).out, x = ["VAN", "PES", "OreEq", "Risparmio"], q = (a) => x.map((k) => a[k]);
const bassa = M.analizza(caso({ UsaMonostadio: "Sì", TempMandata: 65 }), norme).out;
console.log(JSON.stringify({ base: acc({}), tre: acc({ UsaRendReali: "Sì", UsaMonostadio: "Sì", UsaCaldaieCHP: "Sì" }), campi: M.PRUDENZA.map((c) => c.campo), r: q(r), targa: q(r.targa), prud: q(r.prudente), tre2: q(tre), targaTre: q(tre.targa), voci: r.prudente.voci.map((y) => y.VAN), bassa: q(bassa) }));""")
    assert o["base"] == [] and sorted(o["tre"]) == ["R2", "X4", "X5"]
    assert o["campi"] == CAMPI["correzioni"]["campi"]
    predef = {c["id"]: c["predefinito"] for c in CAMPI["campi"]}
    assert all(predef[k] == "No" for k in o["campi"])
    assert o["r"] == o["targa"] == o["targaTre"] and o["prud"] == o["tre2"] and o["prud"][0] < o["targa"][0]
    assert all(v < 0 for v in o["voci"]) and o["bassa"] == o["r"]            # sotto 70 °C di mandata l'intercooler non pesa


@con_node
def test_avvisi_e_giudizio():
    o = node("""
const g = (v) => { const { out } = M.analizza(caso(v), norme); return { classe: out.giudizio.classe, motivi: out.giudizio.motivi, av: Object.fromEntries(out.semafori.map((x) => [x.codice, x.livello])), testi: out.semafori.map((x) => x.titolo + x.testo).concat(out.giudizio.motivi, out.giudizio.cambia), cause: out.vista.cause.reduce((s, c) => s + c.ore, 0), VAN: out.VAN }; };
let e = null; try { M.analizza(caso({ ModelloScelto: Object.keys(modelli)[0], Scala: 1 }), norme); } catch (x) { e = x.mancanti; }
console.log(JSON.stringify({ base: g({}), esiste: g({ CHPesistente: "Sì" }), caro: g({ PGchp: 1.4, PGcald: 1.4 }), grande: g({ Scala: 45, RegimeScelto: "3. Inseguimento termico" }), zona: g({ SoloRiscaldamento: "Sì", ZonaDPR412: "B" }), senzaCosti: e }));""")
    assert o["base"]["classe"] == "conviene" and o["base"]["cause"] == 8760 and "ESISTE" not in o["base"]["av"]
    assert o["esiste"]["av"]["ESISTE"] == "giallo" and o["esiste"]["VAN"] == o["base"]["VAN"]
    assert o["caro"]["classe"] == "non conviene" and o["caro"]["av"]["C7"] == "rosso"
    assert o["grande"]["av"]["D1"] == "rosso" and o["grande"]["classe"] != "conviene"
    assert o["zona"]["av"]["D7"] == "giallo"
    assert set(o["senzaCosti"]) == {"InvestOverride", "ManutOverride"}
    for x in o.values():
        for t in x["testi"] if isinstance(x, dict) else []:
            assert not re.search(r"undefined|NaN|\bnull\b|Infinity|(?i:forum|paolo)", t), t


@con_node
def test_bollette_dalla_curva():
    righe = list(csv.reader(io.StringIO((SITO / "esempi/chp_curva_quartidora_dati_inventati.csv").read_text(encoding="utf-8")), delimiter=";"))
    tot = sum(float(x.replace(",", ".")) for r in righe[2:] for x in r[1:] if x)
    o = node("""
const x = K.leggiElettrico(fs.readFileSync(S + "esempi/chp_curva_quartidora_dati_inventati.csv", "utf8")), b = x.ore.slice(); for (let h = 24 * 60; h < 24 * 67; h++) b[h] = null;
const som = (m) => m.flat().reduce((a, y) => a + y, 0), mancante = (() => { let s = 0; for (let h = 24 * 60; h < 24 * 67; h++) s += x.ore[h]; return s; })();
const bis = K.da8760({ ore: Array.from({ length: 8760 }, (_, i) => i), anno: 2024, anni: [], avvisi: [], kwh: 0, formato: "", passoMinuti: 60 });
console.log(JSON.stringify({ intera: som(K.completaMesi(x.ore, 2025)), totale: x.totale, buchi: som(K.completaMesi(b, 2025)), mancante, bolletta: K.completaMesi(b, 2025, { bollette: [[1, 2, 3]] })[0], feb29: bis.ore.slice(59 * 24, 60 * 24).every((y) => y === null), dopo: bis.ore[60 * 24], fine: bis.ore[8783] }));""")
    assert o["intera"] == pytest.approx(o["totale"]) and o["totale"] == pytest.approx(tot, rel=2e-4)
    assert abs(o["buchi"] - o["intera"]) < 0.15 * o["mancante"]                       # una settimana ricostruita alla potenza media della fascia
    assert o["bolletta"] == [1, 2, 3] and o["feb29"] and o["dopo"] == 59 * 24 and o["fine"] == 8759


@con_node
def test_scheda_word(tmp_path):
    docx = pytest.importorskip("docx")
    doc = {"titolo": "Scheda <prova> & altro", "sottotitolo": "Comune", "sezioni": [{"titolo": "Sintesi", "blocchi": [
        {"tipo": "paragrafo", "testo": "Giudizio: conviene.", "forte": True}, {"tipo": "avvertenza", "testo": "Nota"}, {"tipo": "elenco", "voci": ["uno", "due"]},
        {"tipo": "chiave_valore", "voci": [{"nome": "Risparmio", "valore": 123456.7, "unita": "€", "decimali": 0}, {"nome": "Vuoto", "valore": None, "unita": "€"}]},
        {"tipo": "tabella", "intestazioni": ["Mese", "MWh"], "decimali": [None, 1], "righe": [["gennaio", 1234.56], ["febbraio", -2]]}]}], "fonti": [{"testo": "Fonte A", "url": "https://esempio.it/?a=1&b=2"}, {"testo": "Fonte B"}]}
    f = tmp_path / "x.docx"
    codice = "const S=process.argv[1]+'/';global.EUGENIO_NUMERI=require(S+'numeri.js');const ff=require(S+'lib/fflate/fflate.js'),W=require(S+'chp_word.js');require('fs').writeFileSync(process.argv[2],W.docx(ff,JSON.parse(require('fs').readFileSync(0,'utf8'))))"
    r = subprocess.run([NODE, "-e", codice, str(SITO), str(f)], input=json.dumps(doc), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    d = docx.Document(str(f))
    testi = [p.text for p in d.paragraphs]
    assert testi[0] == doc["titolo"] and d.paragraphs[0].style.name == "Title" and "Giudizio: conviene." in testi
    assert [p.text for p in d.paragraphs if p.style.name == "heading 1" or p.style.name == "Heading 1"] == ["Sintesi", "Fonti", "Avvertenze"]
    assert [c.text for c in d.tables[0].rows[1].cells] == ["Risparmio", "123.457 €"] and d.tables[0].rows[2].cells[1].text == "–"
    assert [c.text for c in d.tables[1].rows[1].cells] == ["gennaio", "1.234,6"] and d.tables[1].rows[2].cells[1].text == "−2,0"
    assert "EuGEnio" in d.sections[0].footer.paragraphs[0].text
    assert "https://esempio.it/?a=1&b=2" in [x.target_ref for x in d.part.rels.values() if x.is_external]


def test_parametri_pubblicati():
    r = subprocess.run([sys.executable, str(RADICE / "fase13-cogenerazione" / "pubblica_parametri.py"), "--controlla"], timeout=60)
    assert r.returncode == 0, "eseguire fase13-cogenerazione/pubblica_parametri.py"


def test_testi_e_struttura():
    s = (SITO / "chp-autoconsumo.html").read_text(encoding="utf-8")
    assert re.findall(r'data-scheda="(\w+)"', s) == ["dati", "valori", "risultati", "sintesi"] and "<!-- sperimentale -->" in s
    ordine = [s.index(f"{x}.js?v=") for x in ("aspetto", "collegamento", "car_calcolo", "chp_calcolo", "chp_consumi", "gme_utente", "chp_listini", "xlsx_compila", "documenti_locali", "chp_word", "chp_autoconsumo")]
    assert ordine == sorted(ordine)
    for f in ("chp-autoconsumo.html", "chp_autoconsumo.js", "chp_autoconsumo.css", "chp_word.js", "chp_worker.js", "chp_calcolo.js", "chp_consumi.js", "dati/chp/parametri_chp.json"):
        t = (SITO / f).read_text(encoding="utf-8")
        if f.endswith(".html"):
            t = t[t.index("<main"):t.index("</main>")]
        m = re.search(r"(?i)\bforum\b|\b(?:di|da|a) Paolo\b|\bclaude\b|foglio originale|ospedale (?:di|infermi)", t)
        assert not m, (f, t[max(0, m.start() - 60):m.end() + 40])
    js = (SITO / "chp_autoconsumo.js").read_text(encoding="utf-8")
    assert re.findall(r"fetch\(`(/api/[^$`]*)", js) == ["/api/meteo/"]                                     # al server solo il codice del comune
    assert "localStorage" not in js and "FormData" not in js


