"""Posizione e rumore (calcoli 53–56): esempi svolti a mano e controlli di verso sulle funzioni pure di sito/pdc_posizione.js, in node."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
TESTA = f"""const V=require({json.dumps(str(QUI.parent / 'sito/pdc_posizione.js'))}),A=require({json.dumps(str(QUI / 'pdc_node.js'))});
const calc=(id,c={{}})=>{{const s=V.strumenti.find(x=>x.id===id);return s.calcola(A.PAG.valori(s,c),null)}};"""


def js(corpo):
    r = subprocess.run(["node", "-e", f"{TESTA}\nconsole.log(JSON.stringify((()=>{{{corpo}}})()))"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_53_campo_libero():
    r = js("""return [V.sorgente({lw:60,r:5,q:2}),V.sorgente({lw:65,r:5,q:4}),V.sorgente({lw:65,r:10,q:4}),V.sorgente({lw:60,r:5,q:2,n:2}),
      V.distanzaPer([{lw:60,q:2}],V.sorgente({lw:60,r:7,q:2})),V.leq(40,8,16)]""")
    assert r[0] == pytest.approx(38.04, abs=.01)
    assert r[1] == pytest.approx(46.05, abs=.01) and r[2] == pytest.approx(40.03, abs=.01)   # raddoppio della distanza: 6 dB
    assert r[3] - r[0] == pytest.approx(3.01, abs=.01) and r[4] == pytest.approx(7) and r[5] == pytest.approx(36.99, abs=.01)


def test_53_differenziale():
    r = js("return [V.differenziale(41,32,'notte'),V.differenziale(38,32,'notte'),V.differenziale(30,32,'notte'),V.differenziale(50,45,'giorno')]")
    assert r[0]["diff"] == pytest.approx(10 * math.log10(10**4.1 + 10**3.2) - 32) and r[0]["esito"] == "oltre"
    assert r[1]["esito"] == "soglia" and r[1]["tot"] < 40
    assert r[2]["esito"] == "entro" and r[3]["lim"] == 5
    # alla sorgente ammessa la differenza è proprio il limite
    b = js("const d=V.differenziale(0,32,'notte'),g=V.differenziale(0,60,'giorno');return [V.differenziale(d.perDiff,32,'notte').diff,V.differenziale(d.ammesso,32,'notte').tot,V.differenziale(g.ammesso,60,'giorno').diff]")
    assert b == pytest.approx([3, 40, 5])


def test_53_schermo():
    r = js("""const o={d:5,hs:1,hr:1,db:1,f:500};return [V.maekawa({...o,hb:2}),V.maekawa({...o,hb:1}),V.maekawa({...o,hb:.2}),V.maekawa({...o,hb:30}),V.maekawa({...o,hb:2,f:125}),V.maekawa({...o,hb:2,db:6})]""")
    delta = math.hypot(1, 1) + math.hypot(4, 1) - 5
    assert r[0]["delta"] == pytest.approx(delta) and r[0]["dB"] == pytest.approx(10 * math.log10(3 + 20 * 2 * delta * 500 / 343))
    assert r[1]["dB"] == pytest.approx(4.77, abs=.01)          # bordo sulla linea di vista
    assert r[2]["dB"] == 0 and r[3]["dB"] == 20 and r[4]["dB"] < r[0]["dB"] and r[5]["dB"] == 0


def test_53_pagina():
    r = js("""const a=calc('rumore'),b=calc('rumore',{notte_db:10}),lw=a.cifre.find(x=>/LwA/.test(x.et)).v,s=V.strumenti[0],v=A.PAG.valori(s);v.sorg[0].lw=lw;
      return {lw,c:s.calcola(v).cifre[1].v,a:a.cifre[0].v,b:b.cifre[0].v,t:calc('rumore',{classe:'II'}).tabelle.map(t=>t.titolo)}""")
    assert r["c"] == pytest.approx(3) and r["a"] - r["b"] == pytest.approx(10)
    assert any("classe II" in t for t in r["t"])


def test_54_tubi_condensa():
    r = js("""return {a:V.ramo({orizz:11,disl:5.5,curve:6},{margine:.15,mCurva:.3}),b:V.ramo({orizz:6,disl:-2,curve:4}),e:V.condensaEstate(5.3,.7),z:V.condensaEstate(5.3,1),i:V.condensaInverno(6,2.8,1,90),c:V.condensaInverno(6,2.8,12,90),
      p:calc('tubi',{lmin:5,lmax:15}).tabelle[0].righe.slice(0,2).map(x=>x[1])}""")
    assert r["a"]["vera"] == pytest.approx(18.975) and r["a"]["equivalente"] == pytest.approx(20.775)
    assert r["b"] == {"vera": 8, "equivalente": None}
    assert r["e"] == pytest.approx(2.29, abs=.01) and r["z"] == 0
    assert r["i"] > 0 and r["c"] == 0
    assert r["p"] == ["va bene", "fuori"]


def test_55_zona():
    r = js("""const m={base:.3,alt:1,oriz:2,sopra:.5,sotto:null},z=(a,n=m)=>V.nellaZona(a,n);
      return [z({dist:1.2,basso:1,alto:2.3}).esito,z({dist:2,basso:1}).esito,z({dist:1,basso:1.9}).esito,z({dist:1,basso:-1,alto:0}).esito,z({dist:1,basso:-1,alto:0},{...m,sotto:0}).esito,z({dist:2.5,basso:0,propria:3}).manca,z({dist:1,basso:0},{...m,oriz:null}).esito]""")
    assert r == [True, False, False, True, False, .5, None]
    # nessuna distanza predefinita: senza manuale nessun giudizio
    v = js("const r=calc('propano');return [V.strumenti[2].gruppi[0].campi.filter(c=>c.tipo==='num').map(c=>c.val),r.tabelle[0].righe.map(x=>x[1])]")
    assert v[0] == [None, None, None] and set(v[1]) == {"manca la distanza del manuale"}


def test_56_griglie():
    r = js("""return [V.velocita(10200,.5,1),V.areaPer(10200,2.5,1),V.areaPer(10200,1.5,1),V.perdita(1.5,2),V.saltoAria(40,10200),V.ritorno(12,.2),V.peggio({m3h:10200,kw:40,r:0,resta:1}).totale,
      V.canale(3600,{lung:10,a:1,b:1,curve:2,zc:.5}).pa,V.canale(3600,{lung:0}).pa]""")
    assert r[0] == pytest.approx(5.67, abs=.01) and r[1] == pytest.approx(1.133, abs=.001) and r[2] == pytest.approx(1.889, abs=.001)
    assert r[3] == pytest.approx(3.6) and r[4] == pytest.approx(40 * 3600 / (1.2 * 1.006 * 10200))
    assert r[5] == pytest.approx(3) and r[6] == pytest.approx(0)
    assert r[7] == pytest.approx((.02 * 10 + 1) * .6) and r[8] == 0
    # bilancio del ritorno: T ingresso = (1 − r) · T fuori + r · T uscita
    ti = 30 + r[5]
    assert ti == pytest.approx(.8 * 30 + .2 * (ti + 12))


def test_56_verso():
    r = js("const k=(c)=>calc('locale',c).cifre.find(x=>x.u==='kWh/anno').v;return [k({ric:0}),k({ric:10}),k({ric:30}),k({ric:10,prev:5}),k({ric:10,prev:500})]")
    assert r[0] < r[1] < r[2] and r[3] > r[1] and r[4] == pytest.approx(r[1])
