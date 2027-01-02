"""Pompe di calore › Scelta e taglia, calcoli 7–11: esempi svolti a mano e bilanci contro le funzioni pure (node)."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
SITO = QUI.parent / "sito"


def js(codice):
    testa = f"const K=require({json.dumps(str(QUI / 'pdc_node.js'))}),M=require({json.dumps(str(SITO / 'pdc_scelta_b.js'))}),B=require({json.dumps(str(SITO / 'pdc_base.js'))});const s=(id)=>M.strumenti.find(x=>x.id===id),v=(id,c)=>K.PAG.valori(s(id),c);"
    r = subprocess.run(["node", "-e", f"{testa}(async()=>{{{codice}}})().then(x=>console.log(JSON.stringify(x,(k,y)=>y===Infinity?'inf':y)))"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def vicino(a, b, rel=1e-6, ass=1e-6):
    assert a == pytest.approx(b, rel=rel, abs=ass)


# ---------------------------------------------------------------- 7
def test_potenza_impegnata():
    r = js("return [M.disponibile(3),M.disponibile(40),...[3.3,3.31,6.6,6.61,11,11.1,33,34.2].map(M.potenzaDaChiedere)]")
    vicino(r[0], 3.3)
    assert r[1:] == [40, 3, 3.5, 6, 7, 10, 15, 30, 35]


def test_gestore_a_mano():
    """Limite 3 kW. Ora 1: casa 1, auto 1, pompa 2 (COP 3) = 4 → si rinvia 1 kWh dell'auto. Ora 2: casa 2, pompa 2 → 1 kWh elettrico
    di pompa, cioè 3 kWh di calore. Ora 3: liberi 2 kW elettrici e 4 kW termici nella macchina → recupera tutto e l'auto riprende."""
    r = js("""return M.picchi({altri:[[1,2,1]],rinvio:[1,0,0],kwRinvio:1,pel:[2,2,0],res:[0,0,0],resa:[6,6,0],cap:[6,6,4],copPieno:[3,3,3],mese:[1,1,1],soglia:3})""")
    g = r["gestore"]
    assert r["max"] == 4 and r["oreOltre"] == 2 and r["orePrima"] == 0 and g["ore"] == 2 and g["orePompa"] == 1 and g["oreNonBasta"] == 0
    vicino(g["caloreMax"], 3)
    vicino(g["rinvioMax"], 1)
    assert g["oreCalore"] == 1 and r["prima"][0] == 2 and r["dopo"][0] == 4


def test_quarti_e_mancanti():
    r = js("return M.picchi({altri:[[1],[1],[5],[NaN]],rinvio:[0],kwRinvio:0,pel:[1],res:[0],resa:[3],cap:[3],copPieno:[3],mese:[1],soglia:3})")
    assert r["max"] == 6 and r["oreOltre"] == 0.25 and r["gestore"]["oreNonBasta"] == 0.25


def test_curva_utente():
    """Curva letta: 1 kWh ogni ora → 1 kW; con i quarti 0,5 kWh → 2 kW; l'ora doppia del 26/10/2025 torna alla media; il file si somma alla casa."""
    r = js("""const i=M.slot(1026,2),o=new Array(8760).fill(1);o[i]=2;o[5]=null;const a=M.curvaKw({anno:2025,ore:o,quarti:null}),b=M.curvaKw({anno:2025,ore:o,quarti:[0,1,2,3].map(()=>new Array(8760).fill(0.5))});
      const x=K.contesto(),z=s('contatore').calcola(v('contatore',{curva:{anno:2025,ore:new Array(8760).fill(4),quarti:null,mancanti:0},apparecchi:[]}),x),w=s('contatore').calcola(v('contatore',{notte:4,giorno:4,sera:4,apparecchi:[]}),x);
      return [a.length,a[0][i],a[0][0],Number.isNaN(a[0][5]),b.length,b[2][7],z.cifre.map(c=>c.v),w.cifre.map(c=>c.v),M.slot(101,0),M.slot(1231,23),M.slot(229,3)===M.slot(228,3)]""")
    assert r[:6] == [1, 1, 1, True, 4, 2] and r[6] == r[7] and r[8:] == [0, 8759, True]


def test_lettura_file():
    r = js("""globalThis.EUGENIO_CURVE=require(SITO+'/curve_locali.js');const righe=['data;kWh'];for(let g=0;g<365;g++){for(let h=0;h<24;h++){const d=new Date(Date.UTC(2025,0,1,h)+g*864e5),z=(n)=>String(n).padStart(2,'0');righe.push(`${z(d.getUTCDate())}/${z(d.getUTCMonth()+1)}/2025 ${z(h)}:00;0,50`)}}
      const c=K.PAG.campiDi(s('contatore')).find(x=>x.k==='curva'),d=await c.leggi({name:'a.csv',nome:'a.csv',byte:new TextEncoder().encode(righe.join('\\n'))});return [d.anno,d.esito,M.curvaKw(d)[0][100]]""".replace("SITO", json.dumps(str(SITO))))
    assert r[0] == 2025 and r[2] == 0.5 and "kWh" in r[1]
    e = js("const c=K.PAG.campiDi(s('contatore')).find(x=>x.k==='curva');try{await c.leggi({name:'a.csv'});return 'no'}catch(e){return e.message}")
    assert "non è disponibile" in e


def test_contatore_verso():
    r = js("""const x=K.contesto();return [[],[['Auto',7,20,23,'no']]].map(a=>{const z=s('contatore').calcola(v('contatore',{apparecchi:a.map(([nome,kw,da,a_,rinvia])=>({nome,kw,da,a:a_,rinvia}))}),x);return z.cifre.map(c=>c.v)})""")
    assert r[1][0] > r[0][0] + 5 and r[1][1] > r[0][1]


def test_costi_fissi():
    r = js("return [M.costoFisso({kw:6,spesa:9000,fissi:100,anni:15},20),M.costoFisso({kw:6,spesa:null,fissi:null,anni:15},20)]")
    assert r == [820, None]


# ---------------------------------------------------------------- 8
def test_sole():
    """Sole fuori dall'atmosfera a 20° Sud il 3 settembre: 32,2 MJ/m² al giorno (valore tipico di tabella); la ripartizione oraria somma a 1."""
    r = js("const g=M.geometria(-20,0,246),e=M.geometria(44.5,0,172),i=M.geometria(44.5,60,355);return [g.ra*3.6,[...e.rt].reduce((a,b)=>a+b),[...e.rd].reduce((a,b)=>a+b),e.rb[12],i.rb[12],M.soleGiorno(10,26,10,0.16),M.soleGiorno(10,60,10,0.16)]")
    vicino(r[0], 32.2, rel=5e-3)
    vicino(r[1], 1), vicino(r[2], 1), vicino(r[3], 1)
    assert r[4] > 2
    vicino(r[5], 6.4), vicino(r[6], 7.5)


def test_collettore():
    """Piano orizzontale: il sole sul piano è quello sull'orizzontale; senza perdite il calore è il rendimento ottico per il sole."""
    r = js("const g=M.geometria(44.5,0,172),t=new Array(24).fill(20);return [M.collettore(g,6,t,{eta0:.8,a1:0,a2:0,tm:45}),M.collettore(g,6,t,{eta0:.8,a1:4,a2:0,tm:45})]")
    vicino(r[0]["piano"], 6, rel=2e-3), vicino(r[0]["calore"], 4.8, rel=2e-3)   # le ore rasenti l'orizzonte sono limitate
    assert 4.8 - 0.1 * 24 < r[1]["calore"] < 4.8


def test_bilancio_solare():
    """12 kWh al giorno, richiesti 10, serbatoio 3: giorno 1 avanzano 2; giorno 2 12 + 2 − 10 = 4 → 3 tenuti e 1 perso; senza sole restano 3."""
    r = js("const b=M.bilancioSolare([12,12,0],[10,10,10],[0,0,0],3);return [[...b.uA],b.perso,b.resta]")
    assert r == [[10, 10, 3], 1, 0]


def test_solare_pagina():
    r = js("""const x=K.contesto(),f=(c)=>s('solare').calcola(v('solare',c),x);const a=f({}),b=f({modo:'scritta'}),c=f({area:0.5}),d=f({cop:3});return [a,b,c,d].map(z=>({u:z.cifre.map(q=>q.v),t:z.tabelle[0].righe[12]}))""")
    a, b, c, d = r
    assert 1000 < a["t"][1] < 2000                                    # kWh/m² all'anno sul piano
    vicino(b["t"][2], 497 * 4 * 0.8, rel=2e-3)                        # 12 mesi scritti · 4 m² · perdite 20 %
    assert c["u"][0] < a["u"][0] and a["t"][3] <= a["t"][2] + 1e-6
    assert d["u"][1] > a["u"][1]                                      # con una pompa peggiore il sole fa risparmiare di più


# ---------------------------------------------------------------- 9
def test_pareggio():
    r = js("const c=(t)=>3+0.1*t;return [M.copPareggio(.30,.10,.9),M.tScambio(c,2.5),M.tScambio(c,0.1)===-Infinity,M.tScambio(c,9)]")
    vicino(r[0], 2.7), vicino(r[1], -5)
    assert r[2] is True and r[3] == "inf"


def test_due_fonti_a_mano():
    """Tre ore da 10 kW, pompa da 8 kW con COP 2, 4, 2; rete da 6 kW accesa nelle prime due; pareggio 3.
    Ora 1: rete 6 + pompa 4. Ora 2: pompa 8 + rete 2. Ora 3: pompa 8, mancano 2."""
    r = js("return M.dueFonti({q:[10,10,10],resa:[8,8,8],el:[4,2,4],attiva:[1,1,0],quotaRete:[1,1,1],kwRete:6,pareggio:3,mese:[1,1,1]})")
    assert (r["rete"], r["pdc"], r["scoperto"], r["el"]) == (8, 20, 2, 8)
    assert r["oreScoperte"] == 1 and r["oreRete"] == 2 and r["cambi"] == 1


def test_tele_costo_minimo():
    """Scegliere ora per ora non costa mai più delle altre regole che danno lo stesso calore."""
    r = js("const t=s('seconda').calcola(v('seconda',{prezzo_el:.3,prezzo_calore:.09}),K.contesto()).tabelle[0].righe;return t")
    assert r[2][5] <= r[1][5] + 1e-6 and abs(sum(r[2][1:4]) - sum(r[1][1:4])) < 1e-3


def test_legna():
    """60 kg · 4 · 0,85 = 204 kWh; la casa ne prende 20 · 5 = 100; restano 104 → 104 / (1,163 · 45) = 1,987 m³.
    Con 2.000 litri si arriva a 84,7 °C; sopra 55 °C: 5 − 15/8,94 ore di fuoco + 29,7 · 2,326 / 20 di scarico = 6,78 ore."""
    r = js("return M.caricaLegna({kg:60,pci:4,resa:.85,ore:5,preso:20,ti:40,tmax:85,limite:55,litri:2000})")
    vicino(r["E"], 204), vicino(r["litri"], 104 / (1.163 * 45) * 1000)
    vicino(r["tFine"], 40 + 104 / 2.326)
    sale = 104 / 5 / 2.326
    vicino(r["oreSopra"], 5 - 15 / sale + (r["tFine"] - 55) * 2.326 / 20)
    z = js("return M.caricaLegna({kg:60,pci:4,resa:.85,ore:5,preso:0,ti:40,tmax:85,limite:55,litri:2000}).oreSopra")
    assert z == "inf"


# ---------------------------------------------------------------- 10
def test_una_sola_capacita():
    """Con scambio aria-muri fortissimo la casa è una capacità sola: C = 10 kWh/K, H = 0,25 kW/K, τ = 40 h.
    Spenta 10 h da 20 °C con 0 °C fuori: 20·e^(−0,25) = 15,58 °C. Con 10 kW: τ·ln((40 − 15,58)/(40 − 20)) = 7,98 h (arrivo a 19,98 °C)."""
    r = js("const c={H:.25,ca:1,cm:9,g:1e5},o={c,te:0,t:20,p:10,ritardo:0};const a=M.assenza(o,10);return [a.fine.a,a.ripresa.ore,a.anticipo,a.calore,a.sempre]")
    t0 = 20 * math.exp(-0.25)
    vicino(r[0], t0, rel=1e-3)
    vicino(r[1], 40 * math.log((40 - t0) / (40 - 19.98)), rel=0.02)
    assert r[2] < r[1]                                                # accendendo prima si è scesi di meno
    assert r[3] < r[4] == 50


def test_ripresa_bilancio():
    """Il calore dato dalla macchina meno quello disperso è quello accumulato in aria e muri."""
    r = js("const c=M.casa(.28,120,'media'),q={a:12,m:14};let p=0,d=0;for(let i=0;i<400;i++){p+=M.passo(q,c,5,20,9,.05)*.05;d+=c.H*(q.a-5)*.05}return [p-d,c.ca*(q.a-12)+c.cm*(q.m-14),q.a]")
    vicino(r[0], r[1], rel=1e-6)
    assert r[2] <= 20 + 1e-9


def test_ripresa_versi():
    r = js("""const o=(p,te,x={})=>({c:M.casa(.28,120,'media'),te,t:20,p,ritardo:.3,...x}),f=(...a)=>M.assenza(o(...a),12);const a=f(9,5),b=f(12,5),c=f(3,5),d=f(9,5,{minima:17});
      return [a.ripresa.ore,b.ripresa.ore,c.ripresa.ore,c.anticipo,d.fine.a,a.fine.a,a.calore,a.sempre,M.ripresa(o(M.potenzaPer(o(0,5),a.fine,4),5),a.fine,.05).ore]""")
    assert r[1] < r[0] and r[2] == "inf" and r[3] == "inf"
    vicino(r[4], 17, ass=1e-6)
    assert r[5] < 17 and r[6] < r[7]
    vicino(r[8], 4, ass=0.11)


# ---------------------------------------------------------------- 11
def test_radiante():
    """Portico: (0,15·50 + 25)/2 = 16,25; 25/2,15 = 11,63; da aggiungere 4,62 W/m². Cantina a 10 °C con 0,5: (7,5 + 10)/0,5 = 35."""
    r = js("return [M.versoIlBasso(50,.15,2,20,-5),M.versoIlBasso(50,.15,.5,20,10),M.versoIlBasso(50,.15,4,20,-5).giu,M.versoIlBasso(0,.15,2,20,-5)]")
    vicino(r[0]["giu"], 16.25), vicino(r[0]["base"], 25 / 2.15), vicino(r[0]["extra"], 16.25 - 25 / 2.15)
    vicino(r[1]["giu"], 35), vicino(r[1]["extra"], 35 - 10 / 0.65)
    vicino(r[2], 16.25 / 2)


def test_sfioro():
    r = js("const z=[['a',500,'no'],['b',450,'no'],['c',250,'no'],['d',150,'si']].map(([nome,lh,aperta])=>({nome,lh,aperta}));return [M.sfioro(z,1200),M.sfioro(z,100),M.sfioro(z,2000)]")
    assert (r[0]["serve"], r[0]["zone"], r[0]["tutte"]) == (1050, 3, 1350)
    assert r[1]["serve"] == 0 and r[1]["zone"] == 0 and r[2]["zone"] == "inf"


def test_saltuario():
    r = js("const c=M.casa(.6,250,'media'),o=(min,p=20)=>({c,te:6,t:20,p,ritardo:.3,minima:min}),f=(...a)=>M.settimana(...a);return [f(o(8),2),f(o(16),2),f(o(8),7),f(o(8),5),f(o(8,7),2)]")
    sempre = 0.6 * 14 * 168
    assert 0.6 * 14 * 48 < r[0]["calore"] < r[1]["calore"] < sempre
    vicino(r[2]["calore"], sempre)
    assert r[0]["calore"] < r[3]["calore"] < sempre and r[0]["anticipo"] > r[1]["anticipo"] and r[4]["calore"] is None


def test_mare():
    r = js("return [{},{soglia_no:500,soglia_att:1000},{soglia_no:100,soglia_att:1000},{soglia_no:100,soglia_att:200},{soglia_no:900,soglia_att:200}].map(c=>{const z=s('casi').calcola(v('casi',{caso:'mare',...c}));return z.errore||z.frase})")
    assert "chiedile" in r[0] and "esclude" in r[1] and "non basta" in r[2] and "non chiede" in r[3] and "più grande" in r[4]


def test_mare_distanza_mancante():
    """Senza la distanza della protezione la pagina non può dire che non serve."""
    r = js("return [{soglia_no:100},{soglia_att:200}].map(c=>s('casi').calcola(v('casi',{caso:'mare',...c})).frase)")
    assert "non chiede" not in r[0] and "chiedila" in r[0] and "fatti confermare" in r[1]


def test_minima_con_cop_normale():
    """Una settimana a 18 °C invece di 20 (fuori 5): il mantenimento usa il COP normale, quindi si risparmia circa 13 kWh su 15 per
    grado e per ora → (1 − 13/15) del consumo, meno il poco che costa la ripresa. Prima usciva «tenere la temperatura costa meno»."""
    r = js("const z=s('ripresa').calcola(v('ripresa',{minima:18,ore_via:168}));return [z.cifre.at(-1).v,z.avvisi.map(a=>a.testo).join(' ')]")
    sempre = 7 / 25 * 15 * 168 / (4.3 * 1.0)                          # COP di targa vicino a quello a 5/35
    assert 0.08 * sempre < r[0] < 2 / 15 * sempre * 1.1 and "costa meno" not in r[1]
    a = js("const c=M.casa(.28,120,'media'),f=(min)=>M.assenza({c,te:5,t:20,p:11,ritardo:.3,minima:min},168);return [f(18),f(null)]")
    assert a[1]["tenuto"] == 0 and 0.28 * 13 * 130 < a[0]["tenuto"] < a[0]["calore"]


def test_gradi_persi_con_tetto():
    """La casa non può scendere sotto la temperatura esterna: al massimo 20 − (−5) = 25 °C."""
    r = js("return s('contatore').calcola(v('contatore',{impegnata:3,kw:5,resistenza:3,picco:9}),K.casi.freddo()).cifre[4].v")
    vicino(r, 25)


def test_solare_stagione():
    """Il campo si vede solo con il riscaldamento; fuori stagione resta solo l'acqua calda; senza riscaldamento la stagione non conta."""
    r = js("""const x=K.casi.freddo(),c=K.PAG.campiDi(s('solare')).find(c=>c.k==='stagione'),g=s('solare').gruppi.find(g=>g.campi.some(c=>c.k==='stagione')),
      f=(o)=>s('solare').calcola(v('solare',o),x).grafici[0].serie.map(y=>Array.from(y.y)),z=['tutto','ott-apr','nov-mar'].map(m=>f({riscalda:true,stagione:m}));
      return [c.et,c.val,!!g.se({riscalda:false}),!!g.se({riscalda:true}),z,f({stagione:'tutto'}),f({stagione:'nov-mar'})]""")
    assert r[:4] == ["Riscaldamento acceso", "ott-apr", False, True] and r[5] == r[6]
    tutto, ott, nov = (z[0] for z in r[4])
    acs = r[5][0]
    vicino(ott[4:9], acs[4:9], rel=0.02)
    assert sum(tutto[4:9]) > 1.2 * sum(ott[4:9]) and ott[0] == tutto[0] == nov[0] and nov[9] < ott[9]
    for z in r[4]:
        assert all(u <= d * 1.001 + 1e-6 for u, d in zip(z[1], z[0]))
