"""Falda e geotermia (calcoli 48–52): esempi svolti a mano e prove numeriche contro le funzioni pure di pdc_geotermia.js."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parent.parent / "sito"


def js(espr):
    c = f"const A=require('./pdc_geotermia.js'),P=require('./pdc_pagina.js'),K=require('../tests/pdc_node.js'),s=i=>A.strumenti.find(x=>x.id===i),calc=(i,v)=>s(i).calcola(P.valori(s(i),v),K.contesto());console.log(JSON.stringify({espr},(k,v)=>v===Infinity?'inf':v===-Infinity?'-inf':v))"
    r = subprocess.run(["node", "-e", c], cwd=SITO, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def simpson(f, a, b, n):
    d = (b - a) / n
    return d / 3 * (f(a) + f(b) + sum(f(a + i * d) * (4 if i % 2 else 2) for i in range(1, n)))


def e1(x):
    return simpson(lambda u: math.exp(-x * math.exp(u)), 0, math.log(60 / x + 2), 4000)


def test_falda():
    # 100 kW, COP 5, salto 4 K, 40 m, rendimento 0,5: 80 kW dall'acqua, 17,2 m³/h, 3,75 kW di pompa, da 5,0 a 4,2
    r = js("A.puntoFalda({pt:100,cop:5,salto:4,metri:40,rend:.5})")
    assert r["sorgente"] == pytest.approx(80) and r["m3h"] == pytest.approx(17.2, abs=0.01)
    assert r["pompa"] == pytest.approx(3.75, abs=0.01) and r["sistema"] == pytest.approx(4.21, abs=0.01)
    assert js("[A.limiteScarico(4,1),A.limiteScarico(4,null),A.limiteScarico(4,6)]") == [4, 1, 1]
    assert js("A.saltoFiume(20,4,980)") == pytest.approx(0.08)
    assert js("[2,8].map(m=>A.tSorgente({inverno:8,estate:24},m))") == pytest.approx([8, 24])
    assert js("[A.macchinaCaldo(5).cop(7,35),A.macchinaFreddo(4.8).eer(35,7)]") == pytest.approx([5, 4.8])


def test_falda_anno():
    v = js("[{},{dislivello:150},{giri:'fissa'},{limite:1},{t_falda:10}].map(v=>calc('falda',v).cifre.map(c=>c.v))")
    base, fondo, fissa, limite, fredda = v
    assert base[4] > fondo[4] and fissa[3] > base[3] and fredda[4] < base[4]
    assert limite[0] == pytest.approx(4 * base[0]) and limite[3] == pytest.approx(4 * base[3])
    # alla prevalenza limite il vantaggio è nullo (dislivello e perdite nella stessa proporzione)
    h = base[5]
    z = js(f"calc('falda',{{dislivello:{h * 0.75},perdite:{h * 0.25}}}).cifre[4].v")
    assert abs(z) < 1e-6 * base[1]


def test_integrale_esponenziale():
    x = [1e-6, 0.01, 0.3, 0.999, 1.001, 3, 10]
    assert js(f"{x}.map(A.e1)") == pytest.approx([e1(k) for k in x], rel=1e-7)
    y = [0.1, 1, 2.4, 2.6, 4]
    assert js(f"{y}.map(A.erf)") == pytest.approx([math.erf(k) for k in y], rel=1e-12)


def test_risposta_sonda():
    # tempi brevi o sonda lunghissima: la sorgente finita diventa quella infinita
    a = 1e-6
    for r, t in ((0.075, 730 * 3600), (7, 5 * 365 * 86400), (0.075, 10 * 365 * 86400)):
        assert js(f"A.rispostaSonda({t},{r},1e6,{a})") == pytest.approx(e1(r * r / (4 * a * t)), rel=2e-3)
    # in tempi lunghi la sonda finita si ferma: il regime medio sulla profondità è 2·(ln(h/r) − 1)
    g = js("A.rispostaSonda(1e13,.075,100,1e-6)")
    assert g < e1(0.075**2 / 4e7) and g == pytest.approx(2 * (math.log(100 / 0.075) - 1), rel=1e-3)
    # forza bruta: integrale doppio della sorgente puntiforme con l'immagine opposta, media sulla profondità
    h, r, t = 20.0, 3.0, 3e7
    k = 1 / math.sqrt(4 * a * t)

    def punto(z):
        f = lambda s: math.erfc(k * math.hypot(r, s)) / math.hypot(r, s)
        return simpson(lambda s: f(z - s) - f(z + s), 0, h, 200)
    assert js(f"A.rispostaSonda({t},{r},{h},{a})") == pytest.approx(simpson(punto, 0, h, 200) / h, rel=1e-4)


def test_tre_impulsi():
    lam, a, r = 2.0, 1e-6, 0.075
    G = lambda s: e1(r * r / (4 * a * s)) / (4 * math.pi * lam)
    h6, m = 6 * 3600, 730 * 3600
    R6, R1, R10 = G(h6), G(m + h6) - G(h6), G(121 * m + h6) - G(m + h6)
    L = (1000 * R10 + 3000 * R1 + 8000 * (R6 + 0.1)) / 12
    x = js("A.treImpulsi({r:.075,a:1e-6,lambda:2,rb:.1,qa:1000,qm:3000,qh:8000,t0:14,tf:2})")
    assert [x["r6"], x["rm"], x["ra"], x["metri"]] == pytest.approx([R6, R1, R10, L], rel=1e-6)


CAMPO = "{t0:14,h:100,r:.075,rb:.1,lambda:2,a:1e-6,b:7,forma:'griglia',anni:10,orePunta:6}"


def test_campo():
    # coppie: 2×2 → ogni sonda ha due vicine a 7 m e una a 9,9 m
    d = {round(x["r"], 2): x["quante"] for x in js("A.distanze(4,7,'griglia')")}
    assert d == {7.0: 2, 9.9: 1}
    assert js("A.distanze(3,5,'fila').reduce((s,x)=>s+x.quante,0)") == 2
    # carico costante: la parete segue la risposta totale al gradino (sovrapposizione telescopica)
    c = "Array(12).fill({media:2,caldo:2,freddo:0})"
    x = js(f"[A.campoSonde({CAMPO},{c},4),[...A.resistenze({CAMPO},4,120)]]")
    atteso = 14 - 2000 / 400 * sum(x[1][109:121]) / 12
    assert x[0]["anni"][9]["parete"] == pytest.approx(atteso)
    assert x[0]["min"] == pytest.approx(14 - 2000 / 400 * (x[1][120] + 0.1))
    # interferenza: sonde vicine più fredde, lontanissime come una sola
    t = js(f"[4,10,1000].map(b=>A.campoSonde({{...{CAMPO},b}},{c},4).min).concat(A.campoSonde({CAMPO},Array(12).fill({{media:.5,caldo:.5,freddo:0}}),1).min)")
    assert t[0] < t[1] < t[2] and t[2] == pytest.approx(t[3], abs=1e-6)
    # carico in pareggio: nessuna deriva; metà anno preso, metà reso
    p = js(f"A.campoSonde({{...{CAMPO},anni:20}},Array.from({{length:12}},(_,i)=>({{media:i<6?2:-2,caldo:i<6?4:0,freddo:i<6?0:4}})),4)")
    assert abs(p["anni"][19]["parete"] - p["anni"][5]["parete"]) < 0.1


def test_sonde_minime():
    c = "Array.from({length:12},(_,i)=>({media:i<3||i>9?6:0,caldo:i<3||i>9?15:0,freddo:0}))"
    n, prima, dopo = js(f"(n=>[n,A.campoSonde({CAMPO},{c},n-1).min,A.campoSonde({CAMPO},{c},n).min])(A.sondeNecessarie({CAMPO},{c},1,30))")
    assert prima < 1 <= dopo and n > 1
    a, b = js("[{},{picco_f:0}].map(v=>calc('sonde',{fori:3,...v}).cifre.map(c=>c.v))")
    assert b[2] <= a[2]      # senza ricarica estiva il fluido è più freddo


def test_sporco():
    # uscita da 13 a 5 °C con acqua a 35 °C: resa circa −21 %
    r = js("(m=>m.cop(5)/m.cop(13))(require('./pdc_base.js').pompa({cop:5,ts:13,tw:35,fonte:'acqua',saltoEvap:2}))")
    assert 1 - r == pytest.approx(1 - 29 / 37, abs=1e-9) and 1 - r == pytest.approx(0.216, abs=0.001)
    # lavaggio 200 €, k = 0,02 €/giorno²: 141 giorni; il costo medio lì è minimo
    t = js("A.intervalloLavaggio(200,.02)")
    f = lambda g: 200 / g + 0.02 * g / 2
    assert t == pytest.approx(141.4, abs=0.1) and f(t) < min(f(t * 0.95), f(t * 1.05))


def test_terreno():
    f = js("A.armonica(Float32Array.from({length:8766*2},(_,i)=>13-11*Math.cos(2*Math.PI/365.25*(i/24-20))+5*Math.sin(i*2*Math.PI/24)),Date.UTC(2024,0,1))")
    assert [f["tm"], f["a"], f["g0"]] == pytest.approx([13, 11, 20], abs=0.02)
    # inizio della serie a metà anno: stessa fase
    f = js("A.armonica(Float32Array.from({length:8766*2},(_,i)=>13-11*Math.cos(2*Math.PI/365.25*(i/24+181-20))),Date.UTC(2023,6,1))")
    assert f["g0"] == pytest.approx(20, abs=0.1)
    # d = √(365,25·0,05/π) = 2,41 m: a quella profondità l'ampiezza è 1/e e il ritardo 58 giorni
    d = js("A.smorzamento(.05)")
    assert d == pytest.approx(2.411, abs=0.001)
    g = [js(f"A.tTerreno({d},{20 + 365.25 / (2 * math.pi)},{{tm:13,a:11,g0:20}},.05)"), 13 + 0.03 * d - 11 / math.e]
    assert g[0] == pytest.approx(g[1])
    assert js("A.ariaTubo(0,12,5,20,300)") == pytest.approx(12 * (1 - math.exp(-100 / 102)))


@pytest.mark.parametrize("o,regime", [
    ("{tipo:'verticali',kw:49,m:80}", "libera"), ("{tipo:'verticali',kw:50,m:80}", "pas"), ("{tipo:'verticali',kw:12,m:100}", "pas"),
    ("{tipo:'verticali',kw:12,m:80,vincolo:true}", "pas"), ("{tipo:'verticali',kw:500,m:80}", "oltre"), ("{tipo:'verticali',kw:20,m:251}", "oltre"),
    ("{tipo:'orizzontali',kw:12,m:2}", "libera"), ("{tipo:'orizzontali',kw:12,m:3}", "pas"), ("{tipo:'verticali',kw:12,m:80,edificio:'nuovo'}", "edilizio"),
    ("{tipo:'falda',kw:100,m:40}", "concessione"), ("{tipo:'falda',kw:2000,m:40}", "geotermico")])
def test_permessi(o, regime):
    r = js(f"A.percorso({{edificio:'esistente',cambia:false,vincolo:false,rispetto:false,confine:null,...{o}}})")
    assert r["regime"] == regime and len(r["passi"]) >= 3


def test_regole():
    R = {k: x for k, x in js("A.REGOLE").items() if k != "limiti"}
    for k, x in R.items():
        assert x["articolo"] and x["url"].startswith("https://") and x["verifica"] == "02/01/2027" and isinstance(x["verificata"], bool), k
        assert x["verificata"] or x["nota"], k
    r = js("A.percorso({tipo:'verticali',kw:60,m:100,edificio:'esistente',confine:3,rispetto:false})")
    assert "indagini" in r["chiavi"] and "ispra" in r["chiavi"] and len(r["blocchi"]) == 1


def test_sporco_blocco_sopra_uscita_pulita():
    # prima: «Conviene lavarlo ogni −12 giorni»
    r = js("calc('sporco',{blocco:9.5,prezzo:.25,lavaggio:200})")
    assert "blocco" in r["errore"]


def test_frase_con_sonde_scritte():
    a, b, c = js("[1,8,null].map(n=>calc('sonde',{fori:n}).frase)")
    assert "non basta" in a and "ne servono 3" in a and "bastano" in b and "basterebbero 3" in b and c.startswith("Per 12")
