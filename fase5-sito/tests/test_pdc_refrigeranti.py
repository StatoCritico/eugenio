"""Gas refrigeranti (pdc_refrigeranti.js, calcoli 29–36): esempi svolti a mano, regole di legge riga per riga, bilanci e versi."""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
JS = QUI.parent / "sito" / "pdc_refrigeranti.js"


def node(codice):
    r = subprocess.run(["node", "-e", f"const M=require({json.dumps(str(JS))});const PAG=require({json.dumps(str(JS.parent / 'pdc_pagina.js'))});"
                        f"const S=(id,c)=>{{const s=M.strumenti.find(x=>x.id===id);return s.calcola(PAG.valori(s,c||{{}}),null)}};console.log(JSON.stringify((()=>{{{codice}}})()))"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def vicino(a, b, rel=0.01):
    assert abs(a - b) <= rel * abs(b), (a, b)


def test_ogni_calcolo_e_numeri():
    r = subprocess.run(["node", str(QUI / "pdc_node.js"), str(JS)], capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout)
    assert sorted(x["n"] for x in d.values()) == list(range(29, 37))
    assert all(x["errori"] == [] for x in d.values()), d


# GWP pubblicati nelle tabelle dei produttori, che usano R1234yf = 4 e R1234ze(E) = 7 (il regolamento dà 0,501 e 1,37)
NOTI = {"R410A": 2088, "R407C": 1774, "R404A": 3922, "R507A": 3985, "R407A": 2107, "R407F": 1825, "R422D": 2729, "R448A": 1387, "R449A": 1397, "R452A": 2140, "R452B": 698,
        "R454A": 239, "R454B": 466, "R454C": 148, "R455A": 148, "R513A": 631, "R450A": 605, "R515B": 293}


def test_gwp_miscele():
    d = node("return Object.fromEntries(Object.entries(M.MISCELE).map(([k,c])=>[k,[M.gas(k).gwp,c]]))")
    assert set(d) == set(NOTI)
    for k, (g, c) in d.items():
        assert abs(sum(c.values()) - 100) < 1e-9, k
        tabella = g + c.get("R1234yf", 0) / 100 * (4 - 0.501) + c.get("R1234ze(E)", 0) / 100 * (7 - 1.37)
        assert abs(tabella - NOTI[k]) <= 1, (k, tabella)


def test_soglie_in_kg():
    d = node("return ['R32','R134a','R407C','R410A','R404A'].map(g=>[5,50,500].map(t=>M.kgSoglia(M.gas(g),t,1e9)))")
    for riga, att in zip(d, [(7.41, 74.1, 741), (3.5, 35, 350), (2.82, 28.2, 282), (2.4, 24, 239.5), (1.27, 12.7, 127.5)]):
        for a, b in zip(riga, att):
            vicino(a, b, 0.005)


@pytest.mark.parametrize("gas,o,t,mesi,ril", [
    ("R410A", {"kg": 21.5}, 44.88, 12, False), ("R410A", {"kg": 21.5, "rilevatore": True}, 44.88, 24, False), ("R32", {"kg": 3.25}, 2.19, 0, False),
    ("R410A", {"kg": 24}, 50.1, 6, False), ("R410A", {"kg": 240}, 501, 3, True), ("R1234ze(E)", {"kg": 690}, 0.945, 3, True), ("R1234ze(E)", {"kg": 690, "rilevatore": True}, 0.945, 6, True),
    ("R455A", {"kg": 1.4}, 0.204, 12, False), ("R455A", {"kg": 1.4, "ermetica": True}, 0.204, 0, False), ("R410A", {"kg": 4.7, "ermetica": True}, 9.81, 0, False), ("R410A", {"kg": 4.9, "ermetica": True}, 10.23, 12, False),
    ("R1234yf", {"kg": 2.5, "ermetica": True}, 0.00125, 12, False), ("R1234yf", {"kg": 2.5, "ermetica": True, "residenziale": True}, 0.00125, 0, False), ("R290", {"kg": 500}, 0.01, 0, False),
    ("R134a", {"kg": 5 / 1.43}, 5, 12, False), ("R1234yf", {"kg": 1}, 0.0005, 12, False), ("R22", {"kg": 30}, 58.8, 6, False)])
def test_controlli(gas, o, t, mesi, ril):
    d = node(f"return M.controlli(M.gas({json.dumps(gas)}),{json.dumps(o)})")
    vicino(d["t"], t, 0.01)
    assert (d["mesi"], d["rilevatoreObbligo"]) == (mesi, ril)


def test_scadenza():
    assert node("return [M.piuMesi('2026-08-31',6),M.piuMesi('2026-01-15',12),M.leggiData('31/02/2026'),M.leggiData('1/2/2026')]") == ["2027-02-28", "2027-01-15", None, "2026-02-01"]
    r = node("return S('controlli',{ultimo:'10/01/2026',oggi:'02/01/2027'})")
    assert r["cifre"][2]["v"] == "10/01/2027" and "fra 8 giorni" in r["cifre"][2]["nota"]


# riga per riga dell'allegato IV: (tipo, kW, kg, gas, ultimo giorno ammesso, primo giorno vietato)
@pytest.mark.parametrize("tipo,kw,kg,gas,si,no", [
    ("chiller", 12, 2, "R32", "2026-12-31", "2027-01-01"), ("chiller", 12, 2, "R454C", "2031-12-31", "2032-01-01"), ("chiller", 13, 5, "R134a", "2026-12-31", "2027-01-01"), ("chiller", 500, 50, "R32", "2060-01-01", None),
    ("chiller", 500, 50, "R513A", "2060-01-01", None), ("mono", 12, 2, "R32", "2026-12-31", "2027-01-01"), ("mono", 12, 2, "R454C", "2031-12-31", "2032-01-01"), ("mono", 30, 5, "R32", "2026-12-31", "2027-01-01"), ("mono", 30, 5, "R454C", "2060-01-01", None),
    ("mono", 60, 9, "R32", "2029-12-31", "2030-01-01"), ("split_aa", 5, 1.5, "R410A", "2024-12-31", "2025-01-01"), ("split_aa", 5, 3, "R410A", "2028-12-31", "2029-01-01"), ("split_aa", 5, 1.5, "R32", "2028-12-31", "2029-01-01"),
    ("split_aw", 12, 2, "R32", "2026-12-31", "2027-01-01"), ("split_aw", 12, 2, "R454C", "2034-12-31", "2035-01-01"), ("multi", 12, 4, "R454C", "2034-12-31", "2035-01-01"), ("multi", 40, 15, "R410A", "2028-12-31", "2029-01-01"),
    ("multi", 40, 15, "R32", "2032-12-31", "2033-01-01"), ("multi", 40, 15, "R454C", "2060-01-01", None), ("refr_auto", 2, 1, "R134a", "2024-12-31", "2025-01-01"), ("refr", 20, 10, "R134a", "2029-12-31", "2030-01-01"),
    ("mono", 8, 1, "R290", "2060-01-01", None)])
def test_divieti(tipo, kw, kg, gas, si, no):
    m = json.dumps({"tipo": tipo, "kw": kw, "kg": kg, "caso": "no"})
    d = node(f"const g=M.gas('{gas}'),m={m};return [M.vendibile(g,m,'{si}'),{f'M.vendibile(g,m,{json.dumps(no)})' if no else 'null'}]")
    assert d[0]["vietata"] is False
    if no:
        assert d[1]["vietata"] is True and d[0]["prossima"]["dal"] == no
    else:
        assert d[0]["prossima"] is None


def test_sicurezza_e_deroghe():
    f = "const v=(t,kw,g,d,o)=>{const r=M.vendibile(M.gas(g),{tipo:t,kw,kg:2,caso:'no',...o},d);return [r.vietata,r.prossima&&r.prossima.dal]};"
    d = node(f + "return [v('mono',10,'R32','2027-02-01',{sicurezza:true}),v('mono',10,'R410A','2027-02-01',{sicurezza:true}),v('split_aa',5,'R410A','2027-02-01',{sicurezza:true}),"
             "v('chiller',10,'R134a','2027-02-01',{caso:'medicale'}),v('chiller',20,'R134a','2027-02-01',{caso:'medicale'}),v('mono',30,'R410A','2027-02-01',{caso:'interno'}),v('mono',20,'R410A','2027-02-01',{caso:'interno'}),"
             "v('doppio_aw',10,'R32','2027-02-01',{caso:'doppio'}),v('chiller',10,'R134a','2029-01-01',{caso:'medicale'}),v('mono',10,'R134a','2027-02-01',{caso:'asciuga'}),v('mono',11,'R134a','2027-02-01',{caso:'asciuga'})]")
    assert d == [[False, None], [True, None], [True, None], [False, "2029-01-01"], [True, None], [False, "2028-01-01"], [True, None], [False, "2028-01-01"], [True, None], [False, "2029-01-01"], [False, "2031-01-01"]]


def test_ricarica():
    f = "const r=(g,u,f,d)=>{const x=M.ricarica(M.gas(g),u,f,d);return [x.vergine,x.recuperato]};"
    d = node(f + "return [r('R410A','clima',0,'2040-01-01'),r('R404A','clima',0,'2025-12-31'),r('R404A','clima',0,'2026-01-01'),r('R404A','clima',0,'2032-01-01'),r('R404A','freddo',0,'2027-01-01'),r('R404A','freddo',0,'2030-01-01'),r('R134a','freddo',0,'2032-01-01'),r('R134a','freddo',1,'2032-01-01'),r('R22','clima',0,'2027-01-01'),r('R422D','clima',0,'2027-01-01')]")
    assert d == [[True, True], [True, True], [False, True], [False, False], [False, True], [False, False], [False, True], [True, True], [False, False], [False, True]]


def test_reversibile_e_risposte():
    r = node("return S('divieti',{tipo:'reversibile',kw:30,gas:'R32',data:'02/01/2027'})")
    assert r["cifre"][0]["v"] == "dipende"
    r = node("return S('divieti',{tipo:'split_aw',kw:10,gas:'R32',data:'02/01/2027'})")
    assert r["cifre"][0]["v"] == "no" and "01/01/2028" in r["avvisi"][0]["testo"]
    assert all(x["url"].startswith("https://") and x["data"] and isinstance(x["verificata"], bool) for x in node("return Object.values(M.REGOLE)"))


def test_censimento_csv():
    testo = '"Fonte: prova"\n\nsede;macchina;tipo;kw;gas;kg;ermetica;rilevatore;ultimo_controllo;kg_aggiunti;anno\n"Osp; A";Frigo 1;chiller;350;R-134a;95,5;no;no;15/03/2026;6;2009\nB;VRF;VRF;45;r410a;1.021,5;No;Sì;2026-06-10;;\nC;x;split;5;R999;1;;;;;\nD;y;;;R32;abc;;;;;\n\nLicenza;CC BY\n'
    d = node(f"const d=M.leggiCsv({json.dumps(testo)});return [d,M.censisci(d.righe,{{oggi:'2027-01-02',vita:15,pEta:1,pPerdita:1,pGas:1}})]")
    righe, c = d[0]["righe"], d[1]
    assert len(righe) == 2 and righe[0]["sede"] == "Osp; A" and righe[0]["kg"] == 95.5 and righe[1]["kg"] == 1021.5 and righe[1]["rilevatore"] == "si" and righe[1]["tipo"] == "multi"
    assert [x["riga"] for x in d[0]["scarti"]] == [6, 7]
    vicino(c[0]["t"], 136.6)
    assert c[0]["mesi"] == 6 and c[0]["stato"] == "scaduto" and c[0]["prossimo"] == "2026-09-15"
    vicino(c[0]["punti"], 18 / 15 + 6 / 95.5 * 10)
    vicino(c[0]["tPerse"], 8.58)
    r = node("return S('censimento',{oggi:'02/01/2027'})")
    assert sum(x[4] for x in r["tabelle"][1]["righe"]) == pytest.approx(r["cifre"][3]["v"])
    # il CSV di dettaglio si rilegge com'è
    d = node("const r=S('censimento',{oggi:'02/01/2027'}).dati,t=[r.testa,...r.righe].map(x=>x.map(y=>y===null?'':String(y).replace('.',typeof y==='number'?',':'.')).join(';')).join('\\n');const l=M.leggiCsv(t);return [l.righe.length,l.scarti.length,l.righe[2].gas,l.righe[1].kg]")
    assert d == [5, 0, "R404A", 21.5]


def test_locale():
    d = node("const g=M.gas('R32'),l=M.lflKg(g);return [l,M.locale({kg:2.5,area:20,altezza:2.7,lfl:l,quota:.2},g.m),M.locale({kg:9,area:30,altezza:1,lfl:.307,quota:.2},g.m),M.lflKg(M.gas('R290')),M.lflKg(M.gas('R454C')),M.gas('R454B').lflVol]")
    vicino(d[0], 0.307)
    vicino(d[1]["c"], 2.5 / 54)
    vicino(d[1]["areaMin"], 2.5 / (0.2 * d[0]) / 2.7)
    vicino(d[2]["kgMax"], 1.84)           # 30 m³, 20 % del limite: non 9 kg
    assert d[2]["circuiti"] == 5
    vicino(d[3], 0.038, 0.02)
    vicino(d[4], 0.293, 0.02)             # Le Chatelier contro il valore pubblicato
    vicino(d[5], 11.8, 0.02)


def test_sala():
    V = 190 * 7
    d = node(f"return [115/{V},M.portataFuga(115,{V},10,.06),M.piccoFuga(115,{V},10,20000),M.portataFuga(690,{V},10,.06),M.rientro(690,{V},10,20000,.06),M.portataFuga(50,{V},10,.06),[...Array(4001).keys()].map(i=>M.concFuga(690,{V},10,20000,i/100))]")
    vicino(d[0], 0.0865)
    vicino(d[0] * (1 - math.exp(-20000 / V / 6)) / (20000 / V / 6), d[2], 1e-6)
    assert d[1] < 115 * 6 / 0.06 and d[3] > d[1] and d[5] == 0
    vicino(node(f"return M.piccoFuga(115,{V},10,{d[1]})"), 0.06, 1e-6)
    c = d[6]                               # bilancio: gas entrato = uscito + rimasto
    uscito = sum((a + b) / 2 for a, b in zip(c, c[1:])) * (0.01 / 60) * 20000
    vicino(uscito + c[-1] * V, 690, 1e-3)
    vicino(c[round((10 + d[4]) * 100)], 0.06, 0.01)
    r = node("return S('sala')")
    vicino(r["tabelle"][0]["righe"][0][7], 2.0)
    vicino(r["tabelle"][0]["righe"][1][2], 0.519)


def test_serra():
    d = node("return M.serra(2087.5,{kg:10,perdita:2,recupero:80,kwh:30000,anni:15,fe:.25})")
    vicino(d["fughe"], 6.2625)
    vicino(d["fine"], 4.175)
    vicino(d["elettrica"], 112.5)
    r = node("return S('serra')")
    k = 30000 / (1 + r["cifre"][2]["v"] / 100)   # con questi kWh la peggiore pareggia
    vicino(node(f"const r=S('serra',{{kwh_a:{k}}});return r.cifre[0].v-r.cifre[1].v+1000"), 1000, 1e-6)


def test_tubi():
    d = node("return M.caricaTubi([{mm:7.92,m:25,compresi:5,gm:40},{mm:7.92,m:25,compresi:5,gm:null},{mm:5,m:3,compresi:5,gm:20}],893)")
    vicino(d[0]["kg"], 0.8)
    vicino(d[1]["fisica"], math.pi / 4 * 0.792 ** 2 * 0.893 * 100)
    vicino(d[1]["kg"], 0.88)
    assert d[2]["kg"] == 0


def test_cambio():
    d = node("return [M.esitoTubi('acqua','no',true)[0],M.esitoTubi('murati','si',true)[0],M.esitoTubi('vista','si',false)[0],M.esitoTubi('murati','boh',false)[0],M.costiOpzioni([{resa:3,anni:10,spesa:5000,man:200},{resa:3,anni:10,spesa:null,man:null}],60000,.25,.03)]")
    assert d[:4] == ["si tengono", "si cambiano", "si tengono dopo lavaggio e prova", "chiedi al costruttore"]
    vicino(d[4][0]["annuo"], 5000 + 200 + 5000 * 0.03 / (1 - 1.03 ** -10))
    assert d[4][1]["annuo"] is None and d[4][1]["energia"] == 5000


def test_testi_pubblici():
    t = JS.read_text(encoding="utf-8")
    assert not re.search(r"edilclima|\bforum\b|\bPaolo\b|1\.25|\*\* 1[.,]25", t, re.I)
    s = node("return S('locale')")
    assert any("progettista" in a["testo"] for a in s["avvisi"])
