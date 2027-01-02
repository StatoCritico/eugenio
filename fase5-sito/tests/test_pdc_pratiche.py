"""Pratiche e incentivi (calcoli 64–65): casi decisi a mano sulle regole di sito/pdc_pratiche.js, in node."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
JS = QUI.parent / "sito/pdc_pratiche.js"
TESTA = f"""const V=require({json.dumps(str(JS))}),A=require({json.dumps(str(QUI / 'pdc_node.js'))});
const val=(id,c={{}})=>A.PAG.valori(V.strumenti.find(x=>x.id===id),c),calc=(id,c={{}})=>V.strumenti.find(x=>x.id===id).calcola(val(id,c),null);
const esiti=(c)=>Object.fromEntries(V.adempimenti(val('pratiche',c)).map(x=>[x.nome,x.esito]));"""


def js(corpo):
    r = subprocess.run(["node", "-e", f"{TESTA}\nconsole.log(JSON.stringify((()=>{{{corpo}}})()))"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_regole_complete():
    r = js("return V.REGOLE")
    for k, x in r.items():
        assert x["norma"] and x["art"] and isinstance(x["verificata"], bool), k
        assert x["url"] is None or re.match(r"https://\S+$", x["url"]), k
        assert x["verificata"] or x["nota"], k       # se non riletta, la nota dice perché


@pytest.mark.parametrize("v,atteso", [
    ("{lavoro:'sostituisce',kw:10}", "Non serve"), ("{lavoro:'nuova',kw:15}", "Non serve"), ("{lavoro:'nuova',kw:15.1}", "Serve"),
    ("{lavoro:'sostituisce',kw:10,terminali:true}", "Da chiedere"), ("{lavoro:'sostituisce',kw:30}", "Da chiedere"), ("{lavoro:'sostituisce',kw:30,terminali:true}", "Serve"),
    ("{lavoro:'sostituisce',kw:50}", "Serve"), ("{lavoro:'edificio',kw:5}", "Serve"), ("{lavoro:'nuova',kw:30,processo:true}", "Da chiedere")])
def test_relazione(v, atteso):
    assert js(f"return V.relazioneTecnica({v})[0]") == atteso


def test_soglie():
    r = js("return [V.FRIGORIE,V.anniControllo(12),V.anniControllo(12.1),V.anniControllo(99.9),V.anniControllo(100),V.titolo({kw:500})[0],V.titolo({kw:5,bene:true})[0],V.titolo({kw:5,natura:true})[0],V.titolo({kw:500,processo:true})[0]]")
    assert r[0] == pytest.approx(46.52) and r[1:5] == [None, 4, 4, 2]
    assert r[5:] == ["Non serve", "Serve", "Serve", "Serve"]


def test_casi():
    a = js("return esiti({})")
    assert a["Titolo edilizio"] == "Non serve" and a["Relazione tecnica (ex Legge 10)"] == "Non serve" and a["Dichiarazione di conformità"] == "Serve"
    assert a["Persona e impresa certificate F-gas"] == "Serve" and a["Attrezzature a pressione (INAIL)"] == "Non serve"
    b = js("return esiti({tipo:'mono',gas:'naturale',vincolo:'bene',kw:120,kwf:100,uso:'terziario',incentivo:'termico',lavoro:'nuova'})")
    assert b["Regole sui gas fluorurati"] == "Non serve" and b["Autorizzazione della Soprintendenza"] == "Serve" and b["Titolo edilizio"] == "Serve"
    assert b["Progetto di un professionista iscritto all'albo"] == "Serve" and b["Conto Termico: domanda al GSE"] == "Da chiedere"
    c = js("return [esiti({vincolo:'paesaggio',visibile:true})['Autorizzazione paesaggistica'],esiti({vincolo:'paesaggio',visibile:false})['Autorizzazione paesaggistica'],esiti({kw:10,kw_vecchia:9})['Calcolo che giustifica la potenza'],esiti({kw:10,kw_vecchia:9.5})['Calcolo che giustifica la potenza']||null]")
    assert c == ["Serve", "Da chiedere", "Serve", None]


def test_termico_prudente():
    for i in ("pratiche", "foto"):
        t = json.dumps(js(f"return calc('{i}',{{incentivo:'termico'}})"), ensure_ascii=False)
        assert "correttivo" in t and "non su fonte ufficiale" in t
    # nessuna aliquota di detrazione scritta qui
    assert not re.search(r"\b(36|50|65|70|110) ?%", JS.read_text(encoding="utf-8"))


def test_65_lista():
    r = js("""const a=calc('foto'),b=calc('foto',{vecchio:'caldaia',unita:[{parte:'unica',dove:'Cantina',marca:'X',matricola:'1'}],incentivo:'no'}),l=V.lista(val('foto',{vecchio:'caldaia',incentivo:'no'}));
      return {a:a.cifre[0].v,righe:a.tabelle[0].righe.length,b:b.cifre[0].v,fumi:l.foto.some(x=>/fumi/.test(x.che)),gas:l.doc.some(x=>/recupero del gas/.test(x.che)),gse:l.doc.some(x=>/GSE/.test(x.che)),
      enea:V.lista(val('foto',{incentivo:'detrazione'})).doc.some(x=>/ENEA/.test(x.che)),pers:V.strumenti[1].gruppi[1].campi[0].personale,vuoto:!!calc('foto',{unita:[]}).errore}""")
    assert r["a"] == 3 * 3 + 3 and r["righe"] == 3          # tre foto per ognuna delle tre unità, più tre d'ambiente
    assert r["b"] == 3 + 4 and r["fumi"] and not r["gas"] and not r["gse"] and r["enea"] and r["pers"] and r["vuoto"]
