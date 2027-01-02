"""VRF e split (calcoli 37–42): esempi svolti a mano e bilanci sulle funzioni pure di sito/pdc_vrf.js, in node."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
TESTA = f"""const V=require({json.dumps(str(QUI.parent / 'sito/pdc_vrf.js'))}),B=require({json.dumps(str(QUI.parent / 'sito/pdc_base.js'))}),
P=require({json.dumps(str(QUI.parent / 'sito/psicro.js'))}),A=require({json.dumps(str(QUI / 'pdc_node.js'))});
const calc=(id,c={{}})=>{{const s=V.strumenti.find(x=>x.id===id);return s.calcola(A.PAG.valori(s,c),A.contesto())}};"""


def js(corpo):
    r = subprocess.run(["node", "-e", f"{TESTA}\nconsole.log(JSON.stringify((()=>{{{corpo}}})()))"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_37_potenza():
    r = js("""const pt=[[7,31.5],[2,28.5],[-5,25.5]];
      const o={modo:'caldo',nominale:31.5,punti:pt,te:-5,fTubi:.9,fAltro:1,ur:85,cop:4,brina:false,tara:.1,interne:40};
      return {a:V.potenzaA('caldo',pt,-1.5),b:V.potenzaA('caldo',pt,-12),c:V.potenzaA('caldo',pt,15),d:V.potenzaA('caldo',[[7,10]],-3),e:V.potenzaA('freddo',[[35,10]],40),
        leq:V.lunghezzaEq(60,.5,20),p:V.potenzaVera(o),q:V.potenzaVera({...o,interne:12}),br:V.potenzaVera({...o,brina:true}),cop:[V.caldo(4).cop(7,20),V.freddo(3.6).eer(35,27),V.caldo(4).cop(-5,20)]}""")
    assert r["a"] == pytest.approx(27.0) and r["b"] == pytest.approx(22.5) and r["c"] == 31.5
    assert r["d"] == pytest.approx(7.8) and r["e"] == pytest.approx(9.5) and r["leq"] == 50
    assert r["p"]["utile"] == pytest.approx(25.5 * .9 * .9)
    assert r["q"]["utile"] == 12 and r["q"]["perUnita"] == 1
    assert r["br"]["utile"] < r["p"]["utile"] and 0 < r["br"]["brina"] < .15
    # alla targa torna la targa; a −5 °C: 4 · (42 − 0) / (42 + 12)
    assert r["cop"] == pytest.approx([4, 3.6, 4 * 42 / 54])


def test_37_controllo_tabella():
    r = js("""const t=(p)=>V.controllaPunti(p.map(([modo,t,carico,kw,cop])=>({modo,t,carico,kw,cop}))).segnalati.map(x=>x.testo).join(' | ');
      return [t([['caldo',7,100,31.5,4],['caldo',-5,100,25.5,2.8],['caldo',7,30,9,6]]), t([['caldo',-7,100,4.1,2.5],['caldo',-7,88,7.13,2.6]]), t([['caldo',7,100,8,4],['caldo',-7,100,9,2.8]]), t([['caldo',7,100,8,7]])]""")
    assert r[0] == ""
    assert "7,1 kW all" in r[1].replace(" al ", " all ") and "pieno carico" in r[1]
    assert "cresce" in r[2] and "massimo teorico" in r[3]


def test_38_macchine():
    r = js("""const n=10,t=new Float32Array(n).fill(7),z=new Float64Array(n),q=new Float64Array(n).fill(10);
      const o={t,ur:null,p:101325,qc:q,qf:z,kwc:100,kwf:100,cop:4,eer:3.6,phiMin:.2,cd:.2,guadagno:0,logica:'cascata',avvii:6,attesa:100};
      const a=V.piuMacchine(o,[1,2,4]).ris, b=V.piuMacchine({...o,logica:'insieme'},[1,2,4]).ris, g={...o,qc:new Float64Array(n).fill(60),guadagno:.3}, m=['cascata','insieme','migliore'].map(l=>V.piuMacchine({...g,logica:l},[4]).ris[0]);
      return {a,b,tot:m.map(x=>x.el+x.attesa),corto:V.piuMacchine({...o,qc:new Float64Array(n).fill(130)},[1]).ris[0]}""")
    una, due, quattro = r["a"]
    # una: φ = 0,1, metà del minimo → avviamenti 6/h, resa · (1 − 0,2 · 0,5)
    assert una["minC"] == 10 and una["avvii"] == pytest.approx(60) and una["el"] == pytest.approx(10 * 10 / (4 * .9))
    assert due["minC"] == 0 and due["el"] == pytest.approx(25) and due["attesa"] == pytest.approx(1)   # φ = 0,2, al minimo
    assert quattro["attesa"] == pytest.approx(3)
    assert all(x["minC"] == 10 for x in r["b"])                 # tutte insieme: stesso minimo di una grande
    assert r["tot"][2] <= min(r["tot"][:2]) + 1e-9
    assert r["corto"]["scoperto"] == pytest.approx(300) and r["corto"]["oreScoperte"] == 10


def test_39_umidita():
    r = js("""const p=101325,tb=V.superficie(.75,p),xi=P.xBulboUmido(27,19,p),o={gv:4.5,me:2100,xe:.014,qs:8,ti:26,tb,p},e=V.equilibrio(o);
      const sens=1.02*(27-tb),lat=2500*(xi-P.xSat(tb,p));
      return {tb,shr:sens/(sens+lat),e,bil:4.5+2100*(.014-e.x)-e.tolta,piu:V.equilibrio({...o,gv:9}).x,ferma:V.equilibrio({...o,qs:0}),secca:V.equilibrio({...o,gv:0,xe:.005}).tolta,
        a:calc('umidita').cifre[2].v,tratta:calc('umidita',{x_tratta:8}).cifre[2].v,fissa:calc('umidita',{ventola:'fissa'}).cifre[2].v}""")
    assert 9 < r["tb"] < 13 and r["shr"] == pytest.approx(.75, abs=1e-4)
    assert r["bil"] == pytest.approx(0, abs=1e-9) and r["e"]["tolta"] > 0
    assert r["piu"] > r["e"]["x"] and r["ferma"]["x"] == pytest.approx(.014 + 4.5 / 2100) and r["secca"] == 0
    assert r["tratta"] < r["a"] < r["fissa"]


def test_40_ripartizione():
    r = js("""const u=[['A',100,10,1000,null],['B',100,10,500,null],['A',0,5,1000,50]].map(([nome,mq,kw,ore,apertura])=>({nome,mq,kw,ore,apertura}));
      let peggio=0; for(let i=1;i<300;i++){const v=Array.from({length:1+i%7},(_,j)=>(i*37+j*91)%101+.1),s=V.resti(v,i*12.34,2).reduce((a,b)=>a+b,0);peggio=Math.max(peggio,Math.abs(s-Math.round(i*1234)/100))}
      const c=calc('riparti',{kwh:10001,prezzo:.2537}),t=c.tabelle[0].righe;
      return {u:V.ripartisci(u,.2,'mq'),r:V.resti([1,1,1],100,0),peggio,t,err:calc('riparti',{come:'fermo',watt:5000}).errore}""")
    a, b = r["u"]
    # A: 0,2 · 0,5 + 0,8 · 12.500 / 17.500; B: 0,2 · 0,5 + 0,8 · 5.000 / 17.500
    assert a["quota"] == pytest.approx(.1 + .8 * 12.5 / 17.5) and a["quota"] + b["quota"] == pytest.approx(1)
    assert r["r"] == [34, 33, 33] and r["peggio"] < 1e-6
    *righe, tot = r["t"]
    assert sum(x[2] for x in righe) == tot[2] == 10001
    assert sum(x[5] for x in righe) == pytest.approx(tot[5]) and tot[5] == pytest.approx(round(10001 * .2537, 2))
    assert "impianto fermo" in r["err"]


def test_41_calore():
    r = js("""const f=V.resaCaldo(4,-7,2.4),s=calc('calore').tabelle[0].righe;
      return {f:[f(7,20),f(-7,20)],m:V.resaPesata([10,20,0],[1,1,2],(i)=>[2,4][i]),u:V.erroreCalore(1100,100,.2,.02,.5),s,
        k:calc('calore',{k:.45}).cifre[0].v/calc('calore').cifre[0].v,vuoto:calc('calore',{attesa:50000}).errore}""")
    assert r["f"] == pytest.approx([4, 2.4])
    assert r["m"][:2] == [pytest.approx(3), None]               # 30 / (5 + 5)
    assert r["u"] == pytest.approx((.2**2 + .022**2 + .05**2) ** .5)
    for x in r["s"]:
        assert x[5] == pytest.approx((x[2] - x[3]) * x[4]) and x[6] < x[5] < x[7]
    assert r["k"] == pytest.approx(.5) and "supera" in r["vuoto"]


def test_42_casi():
    r = js("""const s=V.strumenti[5],v=A.PAG.valori(s),g=V.saltoPorta({watt:600,larg:.8,alt:2.1,tm:24,n:1,aperta:true,vent:0});
      return {p:[2,3,5].map(d=>V.portaW(.8,2.1,d)),g,q:V.portaW(.8,2.1,g.dT),vent:V.saltoPorta({watt:680,larg:.8,alt:2.1,tm:24,n:1,aperta:false,vent:1000}).dT,
        i:V.miscelaAria(v,'inverno'),e:V.miscelaAria(v,'estate'),x:V.insieme({caldo:20,freddo:12,te:8,cop:4,eer:3.6}),err:calc('casi',{caso:'porta',aperta:'no'}).errore}""")
    assert r["p"] == pytest.approx([302, 555, 1194], abs=1)
    assert r["q"] == pytest.approx(600) and r["vent"] == pytest.approx(2)
    assert r["i"]["q"] == pytest.approx(432 / 1100) and r["i"]["tm"] == pytest.approx(20 - 25 * 432 / 1100) and r["i"]["kw"] == pytest.approx(3.672)
    assert 2.8 < r["e"]["kw"] < 3.8
    x = r["x"]
    assert x["fr"] == pytest.approx(12) and x["qh"] - x["qh"] / x["dentro"] == pytest.approx(x["fr"]) and x["rec"] < x["sep"]
    assert "ventilatore" in r["err"]


def test_42_split_caldaia():
    r = js("""const t=new Float32Array([14.1,7.1,-2.9]),o={t,ur:null,p:101325,kwh:280,anni:1,zero:17.1,quota:.5,kw:200,cop:4,ti:20,rend:.9,pEl:NaN,pGas:NaN,soglia:NaN},f=(c)=>V.splitCaldaia({...o,...c});
      const c=(te)=>V.caldo(4).cop(te,20), s=V.strumenti[5], a=A.PAG.valori(s,{caso:'caldaia',p_gas:1,p_el:.3}), g=(k)=>s.calcola({...a,...k},A.contesto());
      const sp=(k)=>g(k).cifre[5].v;
      return {cop:[14.1,7.1,-2.9].map(t=>c(t)),x:f({}),y:f({soglia:5}),pr:f({pEl:.35,pGas:.09}),mai:f({pEl:.9,pGas:.05}).calore,corto:f({kw:10}).manca,
        auto:sp({}),altre:[-10,-5,0,5,10,15].map(z=>sp({soglia:z})),err:f({zero:-10}),senza:g({p_gas:null}).cifre.length,caro:g({p_el:.34}).frase,bil:g({}).cifre.map(z=>z.v)}""")
    # richiesta 3 : 10 : 20 su 33 parti, metà agli split
    q = [280 * .5 * k / 33 for k in (3, 10, 20)]
    assert r["x"]["calore"] == pytest.approx(140, rel=1e-5)
    assert r["x"]["elettrica"] == pytest.approx(sum(a / b for a, b in zip(q, r["cop"])), rel=1e-4)
    assert r["x"]["caldaia"] == pytest.approx(140, rel=1e-5) and r["x"]["pareggio"] is None
    assert r["y"]["calore"] == pytest.approx(q[0] + q[1], rel=1e-5)
    assert r["pr"]["pareggio"] == pytest.approx(3.5)            # 0,35 · 0,9 / 0,09
    assert r["cop"][2] < 3.5 < r["cop"][1] and r["pr"]["ottima"] == 7 and r["pr"]["calore"] == pytest.approx(q[0] + q[1], rel=1e-5)
    assert r["mai"] == 0 and r["corto"] > 0 and r["err"] is None and r["senza"] == 4
    assert all(r["auto"] >= x - 1e-6 for x in r["altre"])       # la soglia calcolata è la meno cara
    assert r["bil"][0] + r["bil"][2] == pytest.approx(12000) and "kWh" in r["caro"]
