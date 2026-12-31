"""Genera il foglio di «Progetto UTA» (dimensionamento di massima di un'unità di trattamento aria), tutto con formule.

Uso:  python genera_foglio.py                    ../../fase5-sito/sito/strumenti/progetto_UTA.xlsx, con i risultati salvati (LibreOffice)
      python genera_foglio.py --uscita F.xlsx    altrove
      python genera_foglio.py --senza-ricalcolo  senza risultati salvati (prove veloci)
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI))

from openpyxl.cell.rich_text import CellRichText, TextBlock  # noqa: E402
from openpyxl.cell.text import InlineFont  # noqa: E402
from openpyxl.chart import Reference, ScatterChart, Series  # noqa: E402
from openpyxl.chart.data_source import StrRef  # noqa: E402
from openpyxl.chart.label import DataLabel, DataLabelList  # noqa: E402
from openpyxl.chart.layout import Layout, ManualLayout  # noqa: E402
from openpyxl.chart.series import SeriesLabel  # noqa: E402
from openpyxl.chart.shapes import GraphicalProperties  # noqa: E402
from openpyxl.chart.text import RichText  # noqa: E402
from openpyxl.drawing.line import LineProperties  # noqa: E402
from openpyxl.drawing.text import CharacterProperties, Font as FontG, Paragraph, ParagraphProperties  # noqa: E402
from openpyxl.formatting.rule import FormulaRule  # noqa: E402
from openpyxl.styles import Border, Font, PatternFill  # noqa: E402
from openpyxl.workbook.defined_name import DefinedName  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402
from openpyxl.worksheet.pagebreak import Break  # noqa: E402

import calcolo  # noqa: E402
import testi as T  # noqa: E402
from base import BLU, BORDO, CALDO, CAMPI, CAMPO, FONTE, FREDDO, GIALLO, GRIGIO, L, LICENZA, MEDIO, ROSSO, SCURO, TENUE, Modello, cifre, frase, num, psat, pw_x, scelto, stringa, x_di  # noqa: E402
from calcolo import P  # noqa: E402
from ricalcola import converti, errori, salva_risultati, valori  # noqa: E402

PUBBLICO = QUI.parents[1] / "fase5-sito" / "sito" / "strumenti" / "progetto_UTA.xlsx"
RISERVA = {"quota": 120, "est_t": 32, "est_ur": 50, "inv_t": -5, "inv_ur": 80}         # senza comune: come aria/progetto.py
VUOTI = {"v_imposta": "calcolata", "prim_t_inv": "neutra", "sup_frontale": "non scritta", "destinazione": ""}
TIPI_S = P.TIPI[11:15]
# ingressi del trattamento singolo: nome, etichetta, unità, partenza, minimo, massimo, spiegazione (i tre parametri sono in testi.py)
SINGOLO = [("s_tipo", "Trattamento", "", TIPI_S[0], None, None, "Scegli dall'elenco: le tre righe dei parametri cambiano nome con il trattamento."),
           ("s_t", "Temperatura dell'aria in ingresso", "°C", 32.0, -20.0, 60.0, "Aria che entra nel trattamento."),
           ("s_ur", "Umidità relativa dell'aria in ingresso", "%", 50.0, 1.0, 100.0, ""),
           ("s_v", "Portata d'aria", "m³/h", 5000.0, 1.0, 1e6, "Aria a 20 °C alla pressione del luogo.")]
N_AVVISI = 16                                    # righe di avvisi in Risultati; gli altri restano in Calcolo
PRIMA_CELLA = "D7"


def italiano(v) -> str:
    return "" if v is None else f"{v:g}".replace(".", ",").replace("-", "−") if abs(v) < 1e5 else f"{int(v):,}".replace(",", ".")


def nota(c: dict) -> str:
    """Spiegazione del CSV detta per il foglio; le condizioni automatiche qui non vengono dal clima."""
    if c["nome"] in RISERVA:
        v = f"Vuota = {italiano(RISERVA[c['nome']])} {c['unita']}, valore generico. "
        return v + ("Decide la pressione dell'aria." if c["nome"] == "quota" else "Scrivi o copia dalla pagina la condizione del tuo comune.")
    return (c["spiegazione"] or "Scegli dall'elenco.").replace("la pagina", "il foglio").replace("La pagina", "Il foglio").replace("schema e relazione usano", "batterie e diagramma usano")


def quando(q: str, usato) -> str:
    """«a=1&b=2|c=3» → formula vera quando il campo serve."""
    def uno(z):
        k, v = z.split("=")
        return f"{usato(k)}={stringa(CAMPO[k]['scelte'][v])}"
    gruppi = [f"AND({','.join(uno(z) for z in g.split('&'))})" for g in q.split("|")]
    return gruppi[0] if len(gruppi) == 1 else f"OR({','.join(gruppi)})"


# ================================================================ Dati
def dati(M: Modello):
    ws = M.foglio("Dati", "Dati", [45, 9, 34, 37, 92, 16, 32, 13, 20], "FFC000", ripeti="5:5")
    m = M.metti
    m(ws, "A3", "Colori", b=True)
    m(ws, "C3", "calcolato", fondo=GRIGIO, bordo=True, oriz="center")
    m(ws, "D3", "da scrivere", fondo=GIALLO, bordo=True, colore=BLU, oriz="center")
    m(ws, "E3", "Si scrive solo qui, nelle celle gialle. Vuoto = valore di partenza o automatico, mai zero. Le righe grigie non servono con le scelte fatte.", corpo=8, colore="404040", rientro=1)
    m(ws, "A4", '=IF([n_errori]>0,"Dati non validi: "&[n_errori]&" – correggi le celle rosse",IF([n_avvisi]=0,"Nessun avviso",IF([n_gravi]>0,"Non realizzabile","Avvisi: "&[n_avvisi])&" – vedi Risultati, in fondo"))', b=True, colore=ROSSO)
    m(ws, "E4", T.AVVERTENZA, corpo=8, colore="404040", a_capo=True, rientro=1)
    ws.row_dimensions[4].height = 36
    M.fascia(ws, 5, ["Voce", "Unità", "Valore usato", "Valore", "Nota", "Limiti", "Valore di partenza", "Controllo", "Nome in Excel"], 9, "595959", altezza=18)
    r, celle, gruppo = 6, {}, None
    nomi = M.wb.defined_names

    def riga(nome, etichetta, unita, testo, limiti, partenza, valore, usata, controllo, scelta=False):
        nonlocal r
        m(ws, f"A{r}", etichetta, rientro=1, a_capo=True)
        m(ws, f"B{r}", unita, colore=TENUE)
        m(ws, f"C{r}", usata.replace("#", f"D{r}"), i=True, corpo=8, colore=TENUE, oriz="center", a_capo=True, formato="General", fondo=GRIGIO, bordo=True)
        m(ws, f"D{r}", valore, colore=BLU, fondo=GIALLO, bordo=True, oriz="left" if scelta else "right", rientro=1, formato="General")
        m(ws, f"E{r}", testo, corpo=8, colore="404040", a_capo=True, rientro=1)
        m(ws, f"F{r}", limiti, corpo=8, colore=TENUE)
        m(ws, f"G{r}", partenza, corpo=8, colore=TENUE, a_capo=True, oriz="left")
        m(ws, f"H{r}", controllo.replace("#", f"D{r}"), corpo=8, b=True, colore=ROSSO)
        m(ws, f"I{r}", f"d_{nome}", corpo=8, colore="7F7F7F")
        nomi[f"d_{nome}"], nomi[f"u_{nome}"] = DefinedName(f"d_{nome}", attr_text=f"Dati!$D${r}"), DefinedName(f"u_{nome}", attr_text=f"Dati!$C${r}")
        lungo = max(len(testo) if not testo.startswith("=") else 100, 1)
        ws.row_dimensions[r].height = 15 if lungo <= 118 else 24 if lungo <= 230 else 35
        celle[nome] = r
        r += 1

    def numero(c, minimo, massimo, vuoto):
        """Formule di «usato» e «controllo»: accettano anche numeri incollati come testo, con la virgola o con il punto."""
        v = f'IF(ISNUMBER(#),#,IFERROR(_xlfn.NUMBERVALUE(SUBSTITUTE(TRIM(#),"−","-"),IF(ISNUMBER(FIND(",",#)),",","."),IF(ISNUMBER(FIND(",",#)),".",",")),1E+99))'
        buono = f"AND({v}>={num(minimo)},{v}<={num(massimo)})"
        d = num(vuoto) if isinstance(vuoto, (int, float)) else stringa(vuoto)
        return f'=IF(TRIM(#)="",{d},IF({buono},{v},{d}))', f'=IF(TRIM(#)="","",IF({buono},"","non valido"))'

    def convalida(riga_, c, minimo, massimo, unita):
        t = f"Un numero da {italiano(minimo)} a {italiano(massimo)}{' ' + unita if unita else ''}, oppure vuoto."
        dv = DataValidation(type="decimal", operator="between", formula1=num(minimo), formula2=num(massimo), allow_blank=True, showErrorMessage=True, showInputMessage=True)
        dv.errorTitle, dv.error, dv.promptTitle, dv.prompt = "Valore non valido", t, c[:32], t
        ws.add_data_validation(dv)
        dv.add(f"D{riga_}")

    def elenco(riga_, nome):
        dv = DataValidation(type="list", formula1=f"e_{nome}", allow_blank=True, showErrorMessage=True, showInputMessage=True)
        dv.errorTitle, dv.error, dv.prompt = "Valore non valido", "Scegli dall'elenco.", "Scegli dall'elenco."
        ws.add_data_validation(dv)
        dv.add(f"D{riga_}")

    def scegli(nome, vuoto):
        return (f'=IFERROR(INDEX(e_{nome},MATCH(TRIM(#),e_{nome},0)),{stringa(vuoto)})', f'=IF(TRIM(#)="","",IF(ISNUMBER(MATCH(TRIM(#),e_{nome},0)),"","non valido"))')

    def testata(titolo, nota):
        nonlocal r
        M.fascia(ws, r, [titolo], 9)
        if nota:
            m(ws, f"E{r}", nota, corpo=8, colore="FFFFFF", fondo=SCURO, a_capo=True, rientro=1)
            ws.row_dimensions[r].height = 25 if len(nota) > 95 else 16
        r += 1

    for c in CAMPI:
        if c["gruppo"] != gruppo:
            gruppo = c["gruppo"]
            if gruppo == "acqua":
                ws.row_breaks.append(Break(id=r - 1))
            testata(T.GRUPPI[gruppo], T.NOTE_GRUPPI.get(gruppo))
        n, p = c["nome"], c["partenza"]
        if c["tipo"] == "numero":
            vuoto = p if p is not None else RISERVA.get(n, VUOTI.get(n))
            u, k = numero(c, c["minimo"], c["massimo"], vuoto)
            riga(n, c["etichetta"], c["unita"], nota(c), f"da {italiano(c['minimo'])} a {italiano(c['massimo'])}", p if p is not None else (f"vuoto = {italiano(vuoto)}" if n in RISERVA else f"vuoto = {vuoto}"), p, u, k)
            convalida(r - 1, c["etichetta"], c["minimo"], c["massimo"], c["unita"])
        elif c["tipo"] == "scelta":
            riga(n, c["etichetta"], c["unita"], nota(c), "elenco", c["scelte"][p], c["scelte"][p], *scegli(n, c["scelte"][p]), scelta=True)
            elenco(r - 1, n)
        else:
            riga(n, c["etichetta"], c["unita"], nota(c), "testo libero", None, p, '=IF(#="","",#)', "=\"\"", scelta=True)
    ultima = r - 1
    M.righe_dati = dict(celle)                       # nome → riga, solo i campi della pagina
    # righe che non servono: grigie
    usato = lambda k: f"$C${celle[k]}"
    for c in CAMPI:
        if c["quando"]:
            z = celle[c["nome"]]
            ws.conditional_formatting.add(f"A{z}:G{z}", FormulaRule(formula=[f"NOT({quando(c['quando'], usato)})"], font=Font(color="A6A6A6"), fill=PatternFill("solid", start_color="EDEDED", end_color="EDEDED")))

    # ---------------- trattamento singolo, dopo tutte le righe della pagina
    r += 1
    testata("Trattamento singolo (facoltativo, indipendente dalla macchina)", T.NOTA_SINGOLO)
    s0 = r
    for n, e, un, p, mi, ma, sp in SINGOLO:
        if n == "s_tipo":
            riga(n, e, un, sp, "elenco", p, p, *scegli(n, p), scelta=True)
            elenco(r - 1, n)
        else:
            riga(n, e, un, sp, f"da {italiano(mi)} a {italiano(ma)}", p, p, *numero(None, mi, ma, p))
            convalida(r - 1, e, mi, ma, un)
    per = lambda f: f"IF(u_s_tipo={stringa(TIPI_S[0])},{f(0)},IF(u_s_tipo={stringa(TIPI_S[1])},{f(1)},IF(u_s_tipo={stringa(TIPI_S[2])},{f(2)},{f(3)})))"
    for k in range(3):
        par = lambda j: (lambda i: stringa(T.PARAMETRI[i][k][j]))
        tip = lambda i: num(P.TIPICI[T.PARAMETRI[i][k][3]]) if T.PARAMETRI[i][k][3] else ('"da scrivere"' if k == 0 else '"nessuno"')
        u, c = numero(None, -100.0, 1000.0, "")
        u = u.replace('=IF(TRIM(#)="","",', f'=IF(TRIM(#)="",{per(tip)},', 1)
        riga(f"s_p{k + 1}", "=" + per(par(0)), "=" + per(par(1)), "=" + per(par(4)), "=" + per(par(2)), "=" + per(tip), None, u, c)
        convalida(r - 1, f"Parametro {k + 1}", -100.0, 1000.0, "")
    fine = r - 1
    # il calcolo del trattamento guarda se il parametro è scritto: u_s_p… deve restare testo quando manca
    for z, formula, nome in ((r + 1, f'=COUNTIF(H6:H{ultima},"non valido")', "n_errori"), (r + 2, f'=COUNTIF(H{s0}:H{fine},"non valido")+(H{celle["quota"]}="non valido")', "n_errori_s")):
        m(ws, f"A{z}", "Dati non validi della macchina" if nome == "n_errori" else "Dati non validi del trattamento singolo", colore=TENUE, corpo=8, rientro=1)
        m(ws, f"C{z}", formula, nome, corpo=8, colore=TENUE, oriz="center", formato="0", fondo=GRIGIO, bordo=True)
    ws.conditional_formatting.add(f"D6:D{fine}", FormulaRule(formula=['$H6="non valido"'], font=Font(color="9C0006", bold=True), fill=PatternFill("solid", start_color="FFC7CE", end_color="FFC7CE")))
    ws.freeze_panes = "B6"
    ws.print_area = f"A1:H{r + 2}"
    M.fine_dati, M.singolo = fine, (s0, fine)
    M.celle_dati = celle
    return ws


def elenchi(M: Modello, C):
    """Voci dei menu, in fondo a Stati."""
    voci = {c["nome"]: list(c["scelte"].values()) for c in CAMPI if c["tipo"] == "scelta"}
    voci["s_tipo"] = TIPI_S
    C.testa_stati("Elenchi dei menu di Dati", ["Menu", "Voci"])
    for n, v in voci.items():
        for i, t in enumerate(v):
            C._c(1, (CAMPO[n]["etichetta"] if n in CAMPO else "Trattamento singolo") if i == 0 else None)
            C._c(2, t)
            C.rs += 1
        M.wb.defined_names[f"e_{n}"] = DefinedName(f"e_{n}", attr_text=f"Stati!$B${C.rs - len(v)}:$B${C.rs - 1}")


# ================================================================ Risultati
def risultati(M: Modello, C):
    ws = M.foglio("Risultati", "Risultati", [45] + [13] * 10, "548235", ripeti="1:2")
    m, N = M.metti, 11
    m(ws, "A3", T.AVVERTENZA, corpo=8, colore="404040", a_capo=True)
    ws.merge_cells("A3:K3")
    ws.row_dimensions[3].height = 25
    m(ws, "A4", '=IF(u_destinazione="","",u_destinazione)', b=True, corpo=11)
    r = 6
    ok = {"e": "[S.ok]", "i": "[i.ok]", "p": "[ok]", "A": "[A.ok]", "B": "[B.ok]"}
    v = lambda o, f: f'=IF({ok[o]},{f},"—")'
    pw = lambda o, f, zero: f'=IF({ok[o]},IF({f}>0.005,{f},"{zero}"),"—")'
    vuoto = lambda f: f'IF(ISNUMBER({f}),{f},"—")'

    def sezione(titolo, testate=None):
        nonlocal r
        M.fascia(ws, r, [titolo], N)
        r += 1
        if testate:
            M.fascia(ws, r, testate, N, MEDIO, "000000", "center", 26)
            r += 1

    def valore(cella, f, nome, formato="#,##0.00", forte=False):
        m(ws, cella, f, nome, formato=formato, fondo=GRIGIO, bordo=True, oriz="right", b=forte)

    def riga(etichetta, chiavi, formule, formato="#,##0.00", forte=False, unita=None, nota=None, altezza=None):
        nonlocal r
        m(ws, f"A{r}", etichetta, rientro=1, b=forte, a_capo=True)
        for i, (k, f) in enumerate(zip(chiavi, formule)):
            if f is not None:
                valore(f"{L(2 + i)}{r}", f, f"R.{k}" if k else None, formato, forte)
        if unita:
            m(ws, f"{L(2 + len(formule))}{r}", unita, colore=TENUE, rientro=1)
        if nota:
            q = L(2 + len(formule) + (1 if unita else 0))
            m(ws, f"{q}{r}", nota, corpo=8, colore="404040", a_capo=True)
            ws.merge_cells(f"{q}{r}:{L(N)}{r}")
        if altezza:
            ws.row_dimensions[r].height = altezza
        r += 1

    # ---------------- cifre principali
    sezione("1 In breve")
    cm = "IF([comanda]=\"imposta\",\"scritta a mano\",IF([comanda]=\"carico_estate\",\"comanda il carico sensibile estivo\",IF([comanda]=\"carico_inverno\",\"comandano le dispersioni invernali\",IF([comanda]=\"rinnovo_persone\",\"comanda il rinnovo per le persone\",IF([comanda]=\"rinnovo_ricambi\",\"comanda il rinnovo per i ricambi orari\",\"comanda il rinnovo per la CO₂\")))))"
    perche = "vedi gli avvisi in fondo: il risultato non si può calcolare"
    riga("Portata di mandata", ["V"], [v("p", "[V]")], "#,##0", True, "m³/h", f'=IF([ok],{cm},"{perche}")')
    riga("Aria esterna", ["VOA"], [v("p", "[VOA]")], "#,##0", True, "m³/h", f'=IF([ok],{frase("{q} % della mandata", q=cifre("([f]*100)", 0))},"")')
    riga("Batteria fredda, estate", ["frigo"], [pw("e", "[S.frigo]", "non serve")], "#,##0.00", True, "kW",
         f'=IF([S.ok],IF([S.frigo]>0.005,{frase("{s} kW sensibili e {l} kW latenti", s=cifre("([S.frigo]-[S.lat])", 2), l=cifre("[S.lat]", 2))},"l\'aria esterna basta"),"{perche}")')
    riga("Post-riscaldamento estivo da fornire", ["netto"], [pw("e", "[S.netto]", "nessuno")], "#,##0.00", True, "kW",
         f'=IF([S.ok],IF([S.tot]-[S.netto]>0.005,{frase("altri {c} kW coperti dal recupero", c=cifre("([S.tot]-[S.netto])", 2))},""),"{perche}")')
    riga("Batteria calda, inverno", ["caldo"], [pw("i", "[i.caldo]", "non serve")], "#,##0.00", True, "kW",
         f'=IF([i.ok],IF(-[it.rec]>0.005,{frase("altri {c} kW arrivano dal recuperatore", c=cifre("(-[it.rec])", 2))},""),"{perche}")')
    riga("Acqua per umidificare, inverno", ["acqua"], [pw("i", "[i.acqua]", "nessuna")], "#,##0.00", True, "kg/h",
         f'=IF([i.ok],IF([i.vap]>0.005,{frase("vapore: {c} kW al generatore", c=cifre("[i.vap]", 2))},IF([i.acqua]>0.005,"evaporata nell\'aria","")),"{perche}")')
    riga("Ricambi orari", ["ricambi"], [v("p", "[V]/[volume]")], "#,##0.0", False, "1/h", f'=IF([ok],{frase("di cui {c} di aria esterna", c=cifre("([VOA]/[volume])", 1))},"")')
    r += 1

    sezione("2 Immissione", ["", "Estate", "Inverno"])
    riga("Temperatura di immissione [°C]", ["e.t", "i.t"], [v("e", "[IS.t]"), v("i", "[II.t]")], "#,##0.0")
    riga("Differenza con l'ambiente [K]", ["e.dt", "i.dt"], [v("e", "-[S.dt]"), v("i", "[i.dt]")], "#,##0.0")
    riga("Umidità specifica [g/kg]", ["e.x", "i.x"], [v("e", "[IS.xg]"), v("i", "[II.xg]")], "#,##0.0")
    riga("UR che si ottiene in ambiente [%]", ["e.ur", "i.ur"], [v("e", "[S.ur]"), v("i", "[i.ur]")], "#,##0")
    r += 1

    sezione("3 Portata: chi comanda", ["", "m³/h", ""])
    for e, k, f, c in (("Carico sensibile estivo", "V_est", "IF([primaria],\"non conta\",[V_est])", "carico_estate"), ("Dispersioni invernali", "V_inv", "IF([primaria],\"non conta\",[V_inv])", "carico_inverno"),
                       ("Rinnovo per le persone", "r_persone", "IF([calcolo],[r_persone],\"non conta\")", "rinnovo_persone"), ("Rinnovo per i ricambi orari", "r_ricambi", "IF([calcolo],[r_ricambi],\"non conta\")", "rinnovo_ricambi"),
                       ("Rinnovo per la CO₂", "r_co2", "IF([calcolo],[r_co2],\"non conta\")", "rinnovo_co2"), ("Scritta a mano", "v_mano", "IF(ISNUMBER(u_v_imposta),u_v_imposta,\"no\")", "imposta")):
        riga(e, [k], [f'=IF([dati_ok],{f},"—")'], "#,##0")
        m(ws, f"C{r - 1}", f'=IF(AND([ok],[comanda]="{c}"),"comanda","")', b=True, colore="548235", rientro=1)
    r += 1

    sezione("4 Quanto resta ai terminali", ["", "Dall'aria [kW]", "Ai terminali [kW]"])
    tm = lambda o, f: f'=IF([primaria],IF({ok[o]},{f},"—"),"solo aria")'
    riga("Estate, sensibile", ["tes", "tesr"], [tm("e", "[S.qs]"), tm("e", "u_est_qs-[S.qs]")])
    riga("Estate, latente", ["tel", "telr"], [tm("e", "[S.ql]"), tm("e", "u_est_ql-[S.ql]")])
    riga("Inverno, dispersioni", ["tis", "tisr"], [tm("i", "[i.qs]"), tm("i", "u_inv_qs-[i.qs]")])
    m(ws, f"A{r}", "Solo con l'aria primaria. Un valore negativo vuol dire che l'aria dà più del necessario.", corpo=8, colore=TENUE)
    r += 2

    ws.row_breaks.append(Break(id=r - 1))
    for st, o, nome in (("estate", "e", "Estate"), ("inverno", "i", "Inverno")):
        sezione(f"{'5' if o == 'e' else '6'} Da dove viene la potenza – {st}", [nome, "Sensibile [kW]", "Latente [kW]", "Totale [kW]"])
        if o == "e":
            rr = [("Carico dell'ambiente", "[S.oa]", "[S.ql]"), ("Carico dell'aria esterna", "[et.est]", "[el.est]"), ("Recuperatore", "[et.rec]", "[el.rec]"), ("Ventilatore", "[S.vent]", "0"), ("Post-riscaldamento", "[S.post]", "0")]
        else:
            rr = [("Carico dell'ambiente", "[it.amb]", "[il.amb]"), ("Carico dell'aria esterna", "[it.est]", "[il.est]"), ("Recuperatore", "[it.rec]", "[il.rec]"), ("Ventilatore", "-[i.vent]", "0")]
        a = r
        for i, (e, t, l) in enumerate(rr):
            riga(e, [f"{o}o{i}s", f"{o}o{i}l", f"{o}o{i}t"], [v(o, f"{t}-({l})"), v(o, l), v(o, t)])
        riga("Potenza della batteria fredda" if o == "e" else "Calore da fornire (batterie e vapore)", [f"{o}os", f"{o}ol", f"{o}ot"], [v(o, f"SUM({q}{a}:{q}{r - 1})") for q in "BCD"], forte=True)
        r += 1
    m(ws, f"A{r - 1}", "Il carico dell'aria esterna è quello per portarla alle condizioni dell'ambiente; il recuperatore ne toglie una parte (valori negativi).", corpo=8, colore=TENUE)
    r += 1

    sezione("7 Confronto tra le due sequenze estive", ["", "A: miscela, poi batteria", "B: batteria, poi miscela", "Differenza B − A"])
    ws.row_dimensions[r - 1].height = 38
    for e, k in (("Potenza frigorifera [kW]", "frigo"), ("di cui latente [kW]", "lat"), ("Riscaldamento dopo il freddo [kW]", "tot"), ("Condensa [kg/h]", "cond")):
        riga(e, [f"A.{k}", f"B.{k}", f"BA.{k}"], [v("A", f"[A.{k}]"), v("B", f"[B.{k}]"), f'=IF(AND([A.ok],[B.ok]),[B.{k}]-[A.{k}],"—")'])
    m(ws, f"A{r}", '=IF(NOT([ok]),"",IF([f]>=1-0.000000001,IF([primaria],"L\'aria primaria qui è tutta esterna: non c\'è ricircolo e le due sequenze sono la stessa.","Con tutta aria esterna non c\'è ricircolo: le due sequenze sono la stessa. Riduci l\'aria esterna per confrontarle."),'
                   'IF(AND([A.ok],[B.ok]),IF(AND([A.modo]="nessuno",[B.modo]="nessuno"),"In queste condizioni non serve freddo: le due sequenze danno lo stesso risultato.",IF([A.tot]-[B.tot]>0.005,IF([A.frigo]-[B.frigo]<0.005,"Con la B non serve riscaldare dopo il freddo, ma qui la batteria doppia recupera già quel calore: la potenza frigorifera è la stessa.",'
                   '"Trattando solo l\'aria esterna si evita il post-riscaldamento e altrettanto freddo: il ricircolo non viene raffreddato e poi riscaldato."),"Le due sequenze consumano lo stesso: non c\'è post-riscaldamento da evitare.")),"Una delle due sequenze non arriva alle condizioni richieste: vedi gli avvisi.")))', corpo=8, colore="404040")
    m(ws, f"A{r + 1}", '=IF([S.ok],"La macchina usa la sequenza "&IF([selB],"B.","A."),"")', corpo=8, colore="404040")
    r += 3

    sezione("8 Recupero per il post-riscaldamento")
    sc = lambda c: scelto("post_recupero", c)
    se = lambda c, f: f'=IF({sc(c)},IF([S.ok],{f},"—"),"non usata")'
    riga("Batteria doppia: calore spostato", ["doppia"], [se("doppia", "[S.doppia]")], unita="kW", nota="Raffredda l'aria prima della batteria e la riscalda dopo: riduce anche la potenza frigorifera.")
    riga("Condensazione: calore disponibile", ["disp"], [se("condensazione", "[S.disp]")], unita="kW", nota="Potenza frigorifera × (1 + 1/EER) × quota recuperabile.")
    riga("Condensazione: post-riscaldamento coperto", ["pcond"], [se("condensazione", "[S.pcond]")], unita="kW", nota="La potenza frigorifera non cambia.")
    r += 1

    ws.row_breaks.append(Break(id=r - 1))
    sezione("9 Batterie lato acqua", ["", "Potenza [kW]", "Aria in ingresso [°C]", "Aria in uscita [°C]", "Acqua, mandata [°C]", "Acqua, ritorno [°C]", "Portata d'acqua [l/h]", "ΔT medio log. [K]", "UA [kW/K]", "Superficie (ADP) [°C]", "Velocità aria [m/s]"])
    for q in ("q1", "q2", "q3", "q4", "q5"):
        o, fr = ("e" if q in ("q1", "q2", "q3") else "i"), q in ("q1", "q2")
        m(ws, f"A{r}", f"=[{q}.nome]", rientro=1)
        c = lambda f: f'=IF({ok[o]},IF([{q}.c],{f},""),"—")'
        wi, wo = ("u_fredda_in", "u_fredda_out") if fr else ("u_calda_in", "u_calda_out")
        for i, (k, f, fo) in enumerate((("Q", None, "#,##0.00"), ("t1", f"[{q}.t1]", "0.0"), ("t2", f"[{q}.t2]", "0.0"), ("wi", wi, "0.0"), ("wo", wo, "0.0"), ("acqua", vuoto(f"[{q}.acqua]"), "#,##0"), ("L", vuoto(f"[{q}.L]"), "0.0"),
                                        ("UA", vuoto(f"[{q}.UA]"), "0.00"), ("adp", f'IF([{q}.bag],{vuoto(f"[{q}.adp]")},"asciutta")' if fr else None, "0.0"), ("vel", f'IF(ISNUMBER([{q}.vel]),[{q}.vel],"")', "0.0"))):
            g = f'=IF({ok[o]},IF([{q}.c],[{q}.Q],"non serve"),"—")' if k == "Q" else c(f) if f else None
            if g:
                valore(f"{L(2 + i)}{r}", g, f"R.{q}.{k}", fo)
        r += 1
    m(ws, f"A{r}", f'="Fluido: "&IF({scelto("glicole", "nessuno")},"acqua",LOWER(u_glicole)&" al "&{cifre("u_glicole_percento", 0)}&" % in volume")&". UA: capacità di scambio, da confrontare con quella del costruttore. «—»: le temperature di aria e acqua non lo permettono, vedi gli avvisi."', corpo=8, colore=TENUE)
    r += 2

    # ---------------- avvisi
    sezione("10 Avvisi e motivi")
    a0, a1 = C.messaggi
    m(ws, f"A{r}", '=IF([n_avvisi]=0,"Nessun avviso.","In tutto: "&[n_avvisi])', "R.n_avvisi", b=True)
    r += 1
    M.avvisi = (r, r + N_AVVISI - 1)
    for k in range(1, N_AVVISI + 1):
        i = f"MATCH({k},Calcolo!$B${a0}:$B${a1},0)"
        for q, col in (("A", "A"), ("B", "C"), ("C", "H")):
            m(ws, f"{q}{r}", f'=IFERROR(INDEX(Calcolo!${col}${a0}:${col}${a1},{i}),"")', a_capo=True, rientro=1 if q == "A" else 0, corpo=9 if q != "B" else 8)
        ws.merge_cells(f"C{r}:K{r}")
        ws.row_dimensions[r].height = 24
        r += 1
    for liv, col in (("errore", "FFC7CE"), ("attenzione", "FFEB9C"), ("info", "DDEBF7")):
        ws.conditional_formatting.add(f"A{M.avvisi[0]}:K{M.avvisi[1]}", FormulaRule(formula=[f'$B{M.avvisi[0]}="{liv}"'], fill=PatternFill("solid", start_color=col, end_color=col)))
    m(ws, f"A{r}", '=IF([n_avvisi]>16,"Altri avvisi nel foglio Calcolo, sezione 12.","")', corpo=8)
    ws.freeze_panes = "A3"
    ws.print_area = f"A1:K{r}"


# ================================================================ Diagramma
def _testo_g(corpo, colore="404040", b=False):
    cp_ = CharacterProperties(sz=corpo * 100, b=b, solidFill=colore, latin=FontG(typeface="Arial"))
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp_), endParaRPr=cp_)])


def diagramma(M: Modello, C):
    ws = M.foglio("Diagramma", "Diagramma dell'aria", [6, 38, 14, 14, 14, 14, 16, 16], "0070C0", ripeti="1:2")
    m = M.metti
    # ---------------- dati del grafico, in Stati
    st, N = C.st, 40
    est, inv = C.n_punti["pe"], C.n_punti["pi"]
    gamma = lambda c, f: f"{f}(IF([S.ok],{f}({c}{est[0]}:{c}{est[1]}),{20 if c == 'C' else 5}),IF([i.ok],{f}({c}{inv[0]}:{c}{inv[1]}),{20 if c == 'C' else 5}))"
    C.testa_stati("Diagramma: campo disegnato", ["Grandezza", "Valore"])
    for id, n, f in (("dia.t0", "T minima [°C]", f"MIN(-10,5*INT(({gamma('C', 'MIN')}-1)/5))"), ("dia.t1", "T massima [°C]", f"MAX(40,5*ROUNDUP(({gamma('C', 'MAX')}+1)/5,0))"), ("dia.x1", "x massima [g/kg]", f"MAX(20,5*ROUNDUP(({gamma('D', 'MAX')}+1)/5,0))")):
        C._c(1, n)
        C._c(2, f"={f}", id, "0.0")
        C.rs += 1
    C.testa_stati("Diagramma: temperatura in cui ogni curva esce in alto", ["Curva", None, None, None, "Vapore [Pa]", None, None, None, None, "Inizio", *[f"passo {i}" for i in range(1, calcolo.PASSI_RUGIADA)], "T [°C]"])
    UR = (100, 80, 60, 40, 20)
    for u in UR:
        C.rugiada(f"dc{u}", f"UR {u} %", f"{pw_x('([dia.x1]/1000)')}/{num(u / 100)}")
    C.testa_stati("Diagramma: curve di UR costante", ["Punto", *[z for u in UR for z in (f"T, UR {u} %", f"x, UR {u} %")]])
    r0 = C.rs
    for i in range(N + 1):
        C._c(1, i, formato="0")
        for j, u in enumerate(UR):
            t = f"{L(2 + 2 * j)}{C.rs}"
            C._c(2 + 2 * j, f"=[dia.t0]+(MIN([dia.t1],[dc{u}.tdew])-[dia.t0])*{i}/{N}", formato="0.00")
            C._c(3 + 2 * j, f"=1000*{x_di(f'({num(u / 100)}*{psat(t)})')}", formato="0.000")
        C.rs += 1
    r1 = C.rs - 1
    C.testa_stati("Diagramma: percorsi", ["Scritta", "Numero", "T [°C]", "x [g/kg]", None, "Retta ambiente: T", "x"],
                  "Una riga per ogni possibile punto; quelle in più ripetono l'immissione, senza numero. Stagione non realizzabile: tutto sul punto dell'ambiente.")
    righe = {}
    for k, o, n, io, A, I in (("pe", "[S.ok]", 8, 7, "AE", "IS"), ("pi", "[i.ok]", 7, 6, "AI", "II")):
        a, b, tot = C.n_punti[k]
        amb = f'IF({o},[{k}{io + 1}.n]&" A","A")'
        p0 = C.rs
        for i in range(1, n + 1):
            C._c(2, f"=MIN({i},[{k}{io}.n])", formato="0")
            C._c(1, f'=IF(AND({o},B{C.rs}={i}),B{C.rs}&""," ")')
            idx = f"MATCH(B{C.rs},$B${a}:$B${b},0)"
            C._c(3, f"=IF({o},INDEX($C${a}:$C${b},{idx}),[{A}.t])", formato="0.000")
            C._c(4, f"=IF({o},INDEX($D${a}:$D${b},{idx}),[{A}.xg])", formato="0.000")
            if i <= 2:
                C._c(6, f"=IF(OR({o},{i}=1),[{A if i == 1 else I}.t],[{A}.t])" if i == 1 else f"=IF({o},[{I}.t],[{A}.t])", formato="0.000")
                C._c(7, f"=[{A}.xg]" if i == 1 else f"=IF({o},[{I}.xg],[{A}.xg])", formato="0.000")
            C.rs += 1
        C._c(1, f"={amb}")
        C._c(3, f"=[{A}.t]", formato="0.000")
        C._c(4, f"=[{A}.xg]", formato="0.000")
        righe[k] = (p0, C.rs - 1, C.rs)
        C.rs += 1

    # ---------------- grafico
    g = ScatterChart()
    g.style, g.scatterStyle, g.roundedCorners = 2, "lineMarker", False
    g.height, g.width = 14.6, 25.5

    def serie(cx, cy, a, b, nome=None, ref=None, colore="7F7F7F", spessore=0.75, tratto=None, segno=None, dim=6, vuoto=False, etichetta=None, corpo=9):
        s = Series(Reference(st, min_col=cy, min_row=a, max_row=b), Reference(st, min_col=cx, min_row=a, max_row=b))
        s.tx = SeriesLabel(strRef=StrRef(f"Stati!$A${ref}")) if ref else SeriesLabel(v=nome)
        s.smooth = False
        s.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True) if vuoto else LineProperties(solidFill=colore, w=int(spessore * 12700), prstDash=tratto))
        s.marker.symbol = segno or "none"
        if segno:
            s.marker.size = dim
            s.marker.graphicalProperties = GraphicalProperties(solidFill=colore, ln=LineProperties(solidFill="FFFFFF", w=6350))
        if etichetta:
            d = DataLabel(idx=0, dLblPos=etichetta, showSerName=True, showVal=False, showCatName=False, showLegendKey=False, showPercent=False, showBubbleSize=False, txPr=_testo_g(corpo, colore, True))
            s.dLbls = DataLabelList(dLbl=[d], showSerName=False, showVal=False, showCatName=False, showLegendKey=False, showPercent=False, showBubbleSize=False)
        g.series.append(s)

    for j, u in enumerate(UR):
        serie(2 + 2 * j, 3 + 2 * j, r0, r1, "Saturazione (UR 100 %)" if u == 100 else f"UR {u} %", colore="262626" if u == 100 else "A6A6A6", spessore=2 if u == 100 else 0.75)
    for j, u in enumerate(UR):                                   # scritta su ogni curva, poco prima della fine
        k = r1 - 3
        serie(2 + 2 * j, 3 + 2 * j, k, k, f"{u} %", colore="7F7F7F", vuoto=True, etichetta="l" if u == 100 else "r", corpo=8)
    for k, col, nome in (("pe", FREDDO, "Estate"), ("pi", CALDO, "Inverno")):
        a, b, amb = righe[k]
        serie(6, 7, a, a + 1, f"{nome}: retta ambiente", colore=col, spessore=1.25, tratto="dash")
        serie(3, 4, a, b, f"{nome}: percorso dell'aria", colore=col, spessore=2.5, segno="circle", dim=6)
        serie(3, 4, amb, amb, ref=amb, colore=col, vuoto=True, segno="square", dim=9, etichetta="r")
        for i in range(a, b + 1):
            serie(3, 4, i, i, ref=i, colore=col, vuoto=True, etichetta=("t" if ((i - a) % 2 == 0) == (k == "pe") else "b"))
    for asse, t in ((g.x_axis, "Temperatura [°C]"), (g.y_axis, "Umidità specifica x [g/kg di aria secca]")):
        asse.title, asse.delete, asse.title.overlay = t, False, False
        asse.title.tx.rich.p[0].pPr = ParagraphProperties(defRPr=CharacterProperties(sz=900, b=False, latin=FontG(typeface="Arial")))
        asse.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E3E3E3", w=6350))
        asse.number_format, asse.txPr, asse.majorTickMark, asse.tickLblPos = "0", _testo_g(9), "out", "low"
        asse.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill="808080", w=9525))
    g.x_axis.tickLblPos, g.y_axis.tickLblPos = "low", "high"
    g.x_axis.scaling.max = g.x_axis.scaling.min = None
    g.x_axis.majorUnit, g.y_axis.majorUnit = 5, 2
    g.y_axis.scaling.min, g.y_axis.crosses = 0, "max"
    g.legend = None                                              # Excel mostra anche le voci tolte (31/12/2026): la legenda è la riga 4, a colori
    g.graphical_properties = GraphicalProperties(solidFill="FFFFFF", ln=LineProperties(solidFill=BORDO, w=6350))
    m(ws, "A3", "I numeri sono quelli della tabella qui sotto; A = aria dell'ambiente. La linea tratteggiata è la retta ambiente: dice dove deve stare l'aria immessa, non che cosa fa la macchina.", corpo=8, colore="404040")
    m(ws, "A4", "", corpo=9)
    voci = [("262626", "▬ Saturazione (UR 100 %)")]
    for col, nome in ((FREDDO, "Estate"), (CALDO, "Inverno")):
        voci += [(col, f"●▬● {nome}: percorso dell'aria"), (col, f"╌╌ {nome}: retta ambiente")]
    ws["A4"].value = CellRichText(*[TextBlock(InlineFont(rFont="Arial", sz=8, b=True, color=col), t + ("     " if i < len(voci) - 1 else "")) for i, (col, t) in enumerate(voci)])
    ws.add_chart(g, "A5")
    for x in range(4, 35):
        ws.row_dimensions[x].height = 15
    fine = 34
    m(ws, f"A{fine}", f"{FONTE} ({LICENZA}).", i=True, corpo=8, colore=TENUE)
    m(ws, f"A{fine + 1}", '=IF(NOT([ok]),"Risultati non disponibili: vedi gli avvisi in Risultati.",IF([S.ok],"","Estate non realizzabile: il percorso non è disegnato. ")&IF([i.ok],"","Inverno non realizzabile: il percorso non è disegnato."))', b=True, colore=ROSSO)
    r = fine + 3
    for k, o, nome in (("pe", "[S.ok]", "Estate"), ("pi", "[i.ok]", "Inverno")):
        a, b, tot = C.n_punti[k]
        M.fascia(ws, r, [f"Punti della macchina – {nome.lower()}"], 8, FREDDO if k == "pe" else CALDO)
        M.fascia(ws, r + 1, ["N.", "Punto", "T [°C]", "UR [%]", "x [g/kg]", "h [kJ/kg]", "Rugiada [°C]", "Aria [m³/h]"], 8, MEDIO, "000000", "center", 18)
        r += 2
        for i in range(1, tot + 1):
            c = f"AND({o},{i}<=[{k}{tot - 1}.n])"
            idx = f"MATCH({i},Stati!$B${a}:$B${b},0)"
            prima = '"—"' if i == 1 else '""'
            m(ws, f"A{r}", f'=IF({c},{i},IF({o},"",{prima}))', f"D.{k}{i}.n", oriz="center", bordo=True, b=True, formato="0")
            for q, (col, ch, fo) in enumerate((("A", "nome", "General"), ("C", "t", "0.0"), ("E", "ur", "0"), ("D", "xg", "0.0"), ("F", "h", "0.0"), ("G", "tdew", "0.0"), ("H", "V", "#,##0"))):
                m(ws, f"{L(2 + q)}{r}", f'=IF({c},INDEX(Stati!${col}${a}:${col}${b},{idx}),IF({o},"",{prima}))', f"D.{k}{i}.{ch}", formato=fo, bordo=True, oriz="left" if q == 0 else "right")
            r += 1
        r += 1
    m(ws, f"A{r}", "Aria: portata nel punto, alla temperatura e all'umidità di quel punto. L'aria espulsa è in tabella ma non nel diagramma.", corpo=8, colore=TENUE)
    ws.page_setup.fitToHeight = 1
    ws.page_setup.orientation = "portrait"
    ws.print_area = f"A1:H{r}"


# ================================================================ Trattamento singolo
def trattamento(M: Modello, C):
    ws = M.foglio("Trattamento", "Trattamento singolo", [48, 17, 11, 92], "7030A0", ripeti="1:2")
    m = M.metti
    m(ws, "A3", "Indipendente dal dimensionamento: non cambia e non usa i risultati della macchina. Legge solo il gruppo «Trattamento singolo» e l'altitudine del foglio Dati. Calcolo di massima.", b=True, colore=ROSSO)
    r = 5
    t = C.tipo_s
    per = lambda a, b, c, d: f"IF({t[0]},{a},IF({t[1]},{b},IF({t[2]},{c},{d})))"
    dopo = lambda f: f'=IF([s.ok],{f},"—")'
    pot = lambda f: f'=IF([s.ok],IF([s.no],"non serve",{f}),"—")'

    def sezione(x):
        nonlocal r
        M.fascia(ws, r, [x], 4)
        r += 1

    def riga(e, f, un, nome=None, fo="#,##0.00", nota=None, forte=False):
        nonlocal r
        m(ws, f"A{r}", e, rientro=1, b=forte)
        m(ws, f"B{r}", f, f"T.{nome}" if nome else None, formato=fo, fondo=GRIGIO, bordo=True, oriz="right", b=forte)
        m(ws, f"C{r}", un, colore=TENUE, rientro=1)
        if nota:
            m(ws, f"D{r}", nota, corpo=8, colore="404040", a_capo=True, rientro=1)
        r += 1
    m(ws, f"A{r}", "=u_s_tipo", "T.tipo", b=True, corpo=12, colore=SCURO)
    r += 1
    esito = (f'=IF(NOT([s.dati]),"Dati non validi: correggi le celle rosse in Dati.",IF([s.manca],"Manca un dato: scrivi "&{per(stringa("–"), stringa("l" + chr(39) + "umidità specifica di uscita"), stringa("la temperatura di evaporazione"), stringa("l" + chr(39) + "umidità specifica di uscita"))}&" in Dati.",'
             + per('IF([w.gelo],"Non realizzabile: il bulbo umido è a 0 °C o sotto, il raffrescamento evaporativo non si usa.","Realizzabile.")',
                   'IF(NOT([d.ok]),"Non realizzabile: l\'umidità richiesta è troppo bassa per la superficie, oppure resa o COP non sono positivi.",IF([d.no],"Non serve: l\'aria in ingresso è già più secca di quella richiesta.","Realizzabile."))',
                   'IF(NOT([x.ok]),"Non realizzabile: il bypass deve stare tra 0 e 1 e l\'EER essere positivo.",IF([x.si],"Realizzabile.","Non realizzabile: la temperatura di evaporazione non è più bassa di quella dell\'aria."))',
                   'IF(NOT([r.ok]),"Non realizzabile: servono un\'umidità di uscita positiva, un rapporto di almeno 1 e un calore di rigenerazione positivo.",IF([r.no],"Non serve: l\'aria in ingresso è già più secca di quella richiesta.","Realizzabile."))') + "))")
    m(ws, f"A{r}", esito, "T.esito", b=True)
    r += 2
    sezione("Aria")
    M.fascia(ws, r, ["", "Valore", "Unità", "Nota"], 4, MEDIO, "000000", "center", 16)
    r += 1
    for g, s, f in (("Ingresso", "SI", lambda x: f'=IF([s.dati],{x},"—")'), ("Uscita", "SU", dopo)):
        k = "in" if s == "SI" else "out"
        riga(f"{g}: temperatura", f(f"[{s}.t]"), "°C", f"{k}.t", "0.0", forte=k == "out")
        riga(f"{g}: umidità relativa", f(f"[{s}.ur]"), "%", f"{k}.ur", "0.0", forte=k == "out")
        riga(f"{g}: umidità specifica", f(f"[{s}.xg]"), "g/kg", f"{k}.xg", "0.00", forte=k == "out")
        riga(f"{g}: entalpia", f(f"[{s}.h]"), "kJ/kg", f"{k}.h", "0.0")
        riga(f"{g}: rugiada", f(f"[{s}.tdew]"), "°C", f"{k}.tdew", "0.0")
    r += 1
    sezione("Potenze sull'aria (segno meno: calore tolto all'aria)")
    riga("Totale", pot("[s.Qt]"), "kW", "Qt", nota="Portata × differenza di entalpia.", forte=True)
    riga("Sensibile", pot("[s.Qs]"), "kW", "Qs")
    riga("Latente", pot("[s.Ql]"), "kW", "Ql")
    r += 1
    sezione("Acqua, elettricità e calore")
    no = '"non previsto"'
    riga("Acqua evaporata nell'aria", dopo(per("[s.acqua]", no, no, no)), "kg/h", "evaporata")
    riga("Acqua consumata, con lo spurgo", dopo(per("[w.acqua]", no, no, no)), "kg/h", "consumo", nota="Evaporata × C/(C − 1), con C cicli di concentrazione. Non conta l'acqua trascinata.")
    riga("Acqua tolta all'aria", pot(per(no, "-[s.acqua]", "-[s.acqua]", "-[s.acqua]")), "kg/h", "tolta", nota="Condensa per deumidificatore ed espansione diretta; acqua adsorbita per la ruota.")
    riga("Potenza elettrica", pot(per('"non calcolata"', "[s.pel]", "[s.pel]", '"non calcolata"')), "kW", "Pel", forte=True, nota="Compressore. La pompa dell'evaporativo, il motore della ruota e i ventilatori non sono calcolati.")
    riga("Calore di rigenerazione", pot(per(no, no, no, "[s.qrig]")), "kW", "Qrig", nota="Da dare all'aria di rigenerazione della ruota.", forte=True)
    r += 1
    sezione("Dati interni")
    riga("Bulbo umido dell'aria in ingresso", '=IF([s.dati],[w.tw],"—")', "°C", "tw", "0.0")
    riga("Superficie fredda", dopo(per(no, 'IF([d.si],[sd.tdew],"non serve")', "u_s_p1", no)), "°C", "tADP", "0.0", nota="Media (ADP) per il deumidificatore, di evaporazione per l'espansione diretta.")
    riga("Deumidificatore: calore tolto dall'evaporatore", pot(per(no, "[s.m]*[d.qe]", no, no)), "kW", "Qev")
    riga("Deumidificatore: calore ceduto dal condensatore", pot(per(no, "[s.m]*([d.qe]+[d.pel])", no, no)), "kW", "Qcond", nota="Torna tutto nella stessa aria: esce più secca e più calda.")
    riga("Deumidificatore: resa", pot(per(no, "IF([d.pel]>0,[d.dx]*3600/[d.pel],0)", no, no)), "kg/kWh", "resa")
    riga("Deumidificatore: COP", pot(per(no, "IF([d.pel]>0,[d.qe]/[d.pel],0)", no, no)), "–", "cop")
    r += 1
    sezione("Avvisi")
    si = lambda i, c: f"AND([s.ok],NOT([s.no]),IF({t[i]},{c},FALSE))"
    for k, (c, x) in enumerate((
            (si(0, "AND(ISNUMBER(u_s_p2),[w.t]>[w.t0]+0.000000001)"), "Fermato alla temperatura minima di uscita."),
            (si(0, "[w.cicli]<=1"), "Cicli di concentrazione non maggiori di 1: lo spurgo non è calcolato."),
            (f'OR({si(1, "[sd.tdew]<0")},{si(2, "u_s_p1<0")})', "Superficie sotto 0 °C: rischio di brina, serve lo sbrinamento (non calcolato)."),
            (si(1, "[d.qe]>8*[d.pel]"), "La resa chiede un COP sopra 8, poco realistico in queste condizioni."),
            (si(2, "[x.xe]>=[SI.x]"), "Batteria asciutta: la superficie sta sopra la rugiada dell'aria."),
            (si(3, f"[r.er]*3600<[r.k]*{calcolo.R0}"), "Energia di rigenerazione più bassa del calore di adsorbimento: valore non fisico."),
            (si(3, "[r.xt]<0.001"), "Umidità di uscita sotto 1 g/kg: da verificare con il costruttore."),
            ("AND([s.ok],[SU.ur]>100.01)", "Uscita oltre la saturazione: stato non fisico."))):
        m(ws, f"A{r}", f'=IF({c},{stringa(x)},"")', f"T.avviso{k}", rientro=1, colore="C55A11", b=True)
        r += 1
    m(ws, f"A{r}", f'=IF(AND([s.ok],{",".join(f"[T.avviso{k}]=" + chr(34) * 2 for k in range(8))}),"Nessun avviso.","")', rientro=1, colore=TENUE)
    m(ws, f"A{r + 1}", "I valori tipici usati quando un parametro è vuoto sono indicativi, di uso comune, senza una fonte citata: per scegliere una macchina servono quelli del costruttore.", corpo=8, colore=TENUE)
    ws.print_area = f"A1:D{r + 1}"
    ws.page_setup.fitToHeight = 1
    ws.page_setup.orientation = "landscape"


# ================================================================ Guida
def guida(M: Modello):
    ws = M.foglio("Guida", "Guida", [28, 130], "7F7F7F", orizzontale=False, ripeti="1:2")
    r = 4
    for titolo, righe in (("Prima di tutto", [("Che cos'è", T.AVVERTENZA)]), ("Come si usa", T.USO), ("Fogli", T.FOGLI), ("Colori", [("Giallo", "da scrivere"), ("Grigio", "calcolato: non scrivere"), ("Rosso chiaro", "dato non valido, da correggere")]),
                          ("Come calcola", T.METODO), ("Limiti", T.LIMITI), ("Parole", T.GLOSSARIO), ("Fonti e licenze", T.FONTI)):
        M.fascia(ws, r, [titolo], 2)
        r += 1
        for a, b in righe:
            f = {"Giallo": GIALLO, "Grigio": GRIGIO, "Rosso chiaro": "FFC7CE"}.get(a)
            M.metti(ws, f"A{r}", a, b=True, a_capo=True, bordo=True, vert="top", fondo=f, oriz="left")
            M.metti(ws, f"B{r}", b, a_capo=True, bordo=True, vert="top")
            ws.row_dimensions[r].height = 12.5 * -(-len(b) // 158) + 2
            r += 1
        r += 1
    ws.print_area = f"A1:B{r - 2}"


def costruisci() -> Modello:
    M = Modello()
    dati(M)
    C = calcolo.costruisci(M)
    M.calcolo = C
    diagramma(M, C)
    elenchi(M, C)
    risultati(M, C)
    trattamento(M, C)
    guida(M)
    M.risolvi()
    C.st.print_area, C.ws.print_area = f"A1:O{C.rs}", f"A1:H{C.r}"
    C.ws.freeze_panes = C.st.freeze_panes = "B4"
    wb = M.wb
    wb._sheets = [wb[n] for n in ("Dati", "Risultati", "Diagramma", "Trattamento", "Calcolo", "Stati", "Guida")]
    wb.active = 0
    for ws in wb:
        ws.sheet_view.tabSelected = ws.title == "Dati"
        ws.sheet_view.zoomScale = 100
    wb["Dati"].sheet_view.selection[-1].activeCell = wb["Dati"].sheet_view.selection[-1].sqref = PRIMA_CELLA
    wb.calculation.fullCalcOnLoad = True
    p = wb.properties
    p.creator = p.lastModifiedBy = "EuGEnio – eugenio.statocritico.it"
    p.title, p.subject = "Progetto UTA", "Dimensionamento di massima di un'unità di trattamento aria"
    p.created = p.modified = dt.datetime(2026, 1, 1)
    return M


def genera(uscita: Path, ricalcolo: bool = True) -> Modello:
    M = costruisci()
    M.wb.save(uscita)
    if ricalcolo:
        with tempfile.TemporaryDirectory(prefix="excel_") as d:
            v = valori(converti([uscita], Path(d))[0])
        err = errori(v)
        n = salva_risultati(uscita, v)
        print(f"{n} formule, errori {len(err)}", *err[:20], sep="\n  ")
        if err:
            raise SystemExit(1)
    return M


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--uscita", type=Path, default=PUBBLICO)
    ap.add_argument("--senza-ricalcolo", action="store_true")
    a = ap.parse_args()
    genera(a.uscita, not a.senza_ricalcolo)
    print(a.uscita, f"{a.uscita.stat().st_size / 1e3:.0f} kB")
