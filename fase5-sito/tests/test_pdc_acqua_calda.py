"""Acqua calda con pompa di calore (calcoli 43–47): esempi svolti a mano contro le funzioni pure di pdc_acqua_calda.js."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parent.parent / "sito"


def js(espr):
    c = f"const A=require('./pdc_acqua_calda.js'),P=require('./pdc_pagina.js'),s=i=>A.strumenti.find(x=>x.id===i),calc=(i,v)=>s(i).calcola(P.valori(s(i),v));console.log(JSON.stringify({espr},(k,v)=>v===Infinity?'inf':v))"
    r = subprocess.run(["node", "-e", c], cwd=SITO, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_accumulo_una_punta():
    # 91 kW per 1,5 h con 14 kW di macchina: (91 − 14)·1,5 = 115,5 kWh; con 41 K 2.422 litri, con 20 K 4.966
    g = js("A.giornata([{da:7,ore:1.5,kWh:136.5}],14)")
    assert g["kWh"] == pytest.approx(115.5)
    assert js("A.litriAccumulo(115.5,41)") == pytest.approx(115.5 / (1.163e-3 * 41)) == pytest.approx(2422, abs=1)
    assert js("A.litriAccumulo(115.5,20)") == pytest.approx(4966, abs=1)
    # 74 kWh: 7 K di salto utile chiedono oltre 9.000 litri, 30 K poco più di 2.100
    assert js("[A.litriAccumulo(74,45),A.litriAccumulo(74,7),A.litriAccumulo(74,30)]") == pytest.approx([1414, 9090, 2121], abs=1)


def test_accumulo_docce():
    # 3.750 litri a 40 °C da 10, punta 18 min, ricarica 1,5 h: 130,8 kWh, 72,7 kW, 2.344 litri a 50 °C
    r = js("calc('accumulo',{uso:40,fredda:10,docce:75,minuti:5,portata:10,punta:18,ricarica:1.5,tacc:50,utile:100})")
    c = [x["v"] for x in r["cifre"]]
    assert c[1] == pytest.approx(72.7, abs=0.1) and c[0] == pytest.approx(2344, abs=2)


def test_accumulo_profilo():
    # la forma vale: a cavallo di mezzanotte, due punte vicine si sommano, lontane no; la potenza minima è l'inversa
    assert js("A.giornata([{da:23.5,ore:1,kWh:30}],10).kWh") == pytest.approx(20)
    vicine, lontane = js("[9,18].map(h=>A.giornata([{da:7,ore:1,kWh:30},{da:h,ore:1,kWh:30}],10).kWh)")
    assert vicine == pytest.approx(30) and lontane == pytest.approx(20)   # 20 − 10 recuperati + 20
    assert js("A.giornata([{da:7,ore:1,kWh:30}],1).kWh") == "inf"
    assert js("A.potenzaMinima([{da:7,ore:1,kWh:30}],20)") == pytest.approx(10, abs=1e-6)
    # forza bruta al minuto
    ev = [(6.5, 1, 20), (13, 0.5, 8), (19, 2, 25)]
    q = [sum(k / (o * 60) for d, o, k in ev if d * 60 <= m < (d + o) * 60) for m in range(1440)]
    s = mx = 0
    for m in range(4320):
        s = max(0, s + q[m % 1440] - 4 / 60)
        mx = max(mx, s)
    assert js("A.giornata([{da:6.5,ore:1,kWh:20},{da:13,ore:.5,kWh:8},{da:19,ore:2,kWh:25}],4).kWh") == pytest.approx(mx, abs=1e-6)


def test_serpentino():
    # 10 kW, 400 W/m²K, 5 m², 5 K: la formula esatta sta vicino a P/(U·S) + ΔT/2 = 7,5 K
    tm = js("A.mandataSerpentino(50,10,400,5,5)")
    assert tm == pytest.approx(50 + 5 / (1 - math.exp(-1))) and tm - 50 == pytest.approx(7.91, abs=0.01)
    # verifica con la differenza media logaritmica
    a, b = tm - 50, tm - 5 - 50
    assert 0.4 * 5 * (a - b) / math.log(a / b) == pytest.approx(10)


def test_ricircolo():
    # tubo 22 mm, 13 mm di isolante 0,04 W/mK, 52/18 °C
    w = 2 * math.pi * 34 / (math.log(48 / 22) / 0.04 + 2 / (10 * 0.048))
    assert js("A.wattMetro(52,18,22,13,0.04)") == pytest.approx(w) == pytest.approx(9.03, abs=0.01)
    # misura: 1 m³/h e 10 K su 200 m = 58 W/m; 14 h al giorno per 30 giorni = 4.885 kWh
    assert 1.163 * 10 * 1000 / 200 == pytest.approx(58.15) and 1.163 * 10 * 14 * 30 == pytest.approx(4885, abs=1)
    # DN20 (21,6 mm) con tubo d'acciaio: circa 50 mm/m; liscio circa 32, comunque troppo per una pompa da 4 m su 200 m
    assert js("[A.metriPerMetro(1,21.6,.15),A.metriPerMetro(1,21.6)]") == pytest.approx([0.049, 0.032], abs=0.002)
    r = js("calc('ricircolo',{modo:'misura',g:1,tmand:50,trit:40,metri:200,di:21.6,prev:4})")
    assert any("impossibile" in a["testo"] for a in r["avvisi"])
    g = js("A.portataMassima(4,200,21.6)")
    assert js(f"A.metriPerMetro({g},21.6)*200") == pytest.approx(4, rel=1e-6)
    # accumulo da 200 litri, 52 °C in un locale a 18: circa 670 kWh/anno
    assert js("A.uaAccumulo(200)") * 34 * 8.76 == pytest.approx(674, abs=1)
    # spento < a orari < continuo; più fermate fanno perdere di più
    t = js("[24,14,4].map(h=>A.tubiGiorno(.5,34,.02,h)).concat(A.tubiGiorno(.5,34,.02,14,6))")
    assert t[0] == 12 and t[0] > t[3] > t[1] > t[2] and t[1] > 7


def test_legionella():
    o = "{litri:2000,fredda:10,locale:20,usoLitri:0,tUso:40,rete:0,litriRete:0,tmax:55,cop:()=>3,recupero:0}"
    # 2.000 litri da 50 a 65 °C: 34,9 kWh a ciclo (un terzo con la macchina fino a 55, il resto resistenza)
    c = js(f"A.strategia({o},50,{{t:65,ore:0,volte:1}})")
    assert c["ciclo"] == pytest.approx(34.89) and c["cicloEl"] == pytest.approx(34.89 / 3 / 3 + 34.89 * 2 / 3)
    assert js(f"A.strategia({o},50,{{t:65,ore:0,volte:52}}).ciclo") == pytest.approx(1814, abs=1)
    r = js("calc('legionella',{})")
    assert r["avvisi"][0]["grave"] and "valutazione del rischio" in r["avvisi"][0]["testo"]
    # bilancio: pompa·COP + resistenza = calore, senza ciclo
    s = js("A.strategia({litri:1000,fredda:12,locale:20,usoLitri:1000,tUso:40,rete:1,litriRete:0,tmax:70,cop:()=>2.5,recupero:0},60,null)")
    assert s["pompa"] * 2.5 == pytest.approx(s["uso"] + s["perdite"]) and s["resistenza"] == 0


def test_estate():
    # 300 litri da 15 a 50 °C con 8 kW: 1,53 h
    r = js("A.interruzione({litri:300,tacc:50,tin:15,tubi:0,tfreddo:7,kwAcqua:8,kwFreddo:7,inversione:0,carico:4,litriFreddo:0,banda:5,capacita:5.4})")
    assert r["ore"] == pytest.approx(1.526, abs=0.001) and r["gradi"] == pytest.approx(4 * r["ore"] / 5.4)
    assert r["ripresa"] == pytest.approx(r["ore"] * 4 / 3)
    # il serbatoio freddo indicato dall'avviso copre la pausa
    l = 4 * r["ore"] / (1.163e-3 * 5)
    assert js(f"A.interruzione({{litri:300,tacc:50,tin:15,tubi:0,tfreddo:7,kwAcqua:8,kwFreddo:7,inversione:0,carico:4,litriFreddo:{l}+1e-6,banda:5,capacita:5.4}}).scoperte") == 0


def test_scaldacqua():
    assert js("A.copNetto(3,3.5)") == pytest.approx(1.909, abs=0.001)
    m = "{cop:()=>3,copAnello:()=>4.5,copRisc:3.5,eer:3,portata:300,kw:1.5,terreno:14,ua:{casa:30,terreno:40,fuori:10},anello:30,anelloEstate:15}"
    inv, est = "{te:0,ti:20,tipo:'inverno'}", "{te:28,ti:26,tipo:'estate'}"
    d = js(f"['casa','espulsa','cantina','fuori','anello'].map(k=>[A.scaldacquaGiorno(k,6,{m},{inv}),A.scaldacquaGiorno(k,6,{m},{est})])")
    assert 6 / d[0][0]["netta"] == pytest.approx(1.909, abs=0.001)
    assert d[1][0]["netta"] == pytest.approx(2 + 0.34 * 300 * 4 / 1000 * 20 / 3.5)            # solo l'aria che entra, non anche il calore tolto
    assert d[0][1]["netta"] == pytest.approx(2 - 4 / 3) and d[1][1]["netta"] > 2              # estate: aiuta solo l'aria resa in casa
    assert 6 / d[4][0]["netta"] == pytest.approx(4.5 * 3.5 / (4.5 + 3.5 - 1))                # due macchine in serie
    # cantina: 4 kWh tolti al giorno = 166,7 W su 80 W/K → 2,08 K; quota della casa 30/80
    c = d[2][0]
    assert c["prima"] - c["aria"] == pytest.approx(4000 / 24 / 80, abs=1e-6)
    assert c["netta"] == pytest.approx(2 + 4 * 30 / 80 / 3.5, abs=1e-6)


def test_legionella_caldo_sotto_tiepido():
    assert "sempre caldo" in js("calc('legionella',{calda:50,tiepida:59})")["errore"]


def test_limite_ventilazione_obbligatoria():
    assert any("ventilazione obbligatoria" in t for t in js("s('scaldacqua').limiti"))
