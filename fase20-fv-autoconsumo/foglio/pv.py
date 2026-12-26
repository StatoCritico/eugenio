"""Foglio «PV»: il foglio originale di Paolo Bianco, stesse celle, stessa grafica, stessi grafici. Le celle da inserire diventano
collegamenti a «Dati»; le formule sbagliate si correggono sul posto (CORREZIONI, che finisce anche nel registro della Guida)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from xl import Foglio, lettera, rif

OSSATURA = Path(__file__).resolve().parent / "ossatura"
P, U = 4, 8763                                       # prima e ultima riga oraria; Dati e Analisi: riga + 997
MESI12 = range(12)


def z(col: str) -> str:
    """Colonna oraria intera."""
    return f"${col}${P}:${col}${U}"


def formule(H, riga_nomi: int) -> tuple[dict[str, str], dict[str, str]]:
    """(celle, colonne orarie). H(nome) dà la lettera della colonna oraria di Analisi."""
    c: dict[str, str] = {}
    # --- collegamenti a Dati, con le conversioni di unità
    c.update({"D3": "=INDEX(d_ore_fasce,1)", "E3": "=INDEX(d_ore_fasce,2)", "F3": "=INDEX(d_ore_fasce,3)", "D5": "=d_fattore_termico", "E5": "=d_fattore_consumi",
              "E7": "=d_profilo_f", "E8": "=E7", "E9": "=E7", "E11": "=d_lat", "E12": "=d_lon", "E13": "=d_meridiano", "E14": "=d_quota", "E15": "=d_inclinazione",
              "E16": "=d_azimut", "C18": '=IF(d_comune="","",d_comune)', "E21": "=d_potenza_modulo", "E22": "=d_lato_lungo/10", "E23": "=d_lato_corto/10",
              "E25": "=1-d_ombre/100", "E26": "=-d_gamma", "E27": "=d_rendimento_inverter/100", "E28": "=d_noct",
              "E29": "=MAX(0,1-(1-d_perdite/100)/(d_rendimento_inverter/100))", "E30": "=d_potenza_kwp+d_potenza_kwp_2+d_potenza_kwp_3",
              "D139": "=a_prezzo_f1", "D140": "=a_prezzo_f2", "D141": "=a_prezzo_f3", "D144": "=a_vendita_f1", "D145": "=a_vendita_f2", "D146": "=a_vendita_f3",
              "E149": "=d_om_kwp", "E150": "=IF(E30>0,a_costo_assicurazione/E30,0)", "E151": "=a_costi_fissi_anno", "E155": "=d_oneri_autoconsumo*1000",
              "E156": "=d_quota_oneri_autoconsumo/100", "E159": "=d_tep", "E160": "=d_co2_rete/1000", "F209": '=IF(a_iva_detraibile="si","senza Iva","con Iva")',
              "E220": "=a_iva_bolletta/100", "F220": "=d_iva_impianto/100", "I214": "=d_ppa_sconto/100", "J214": "=d_ppa_sconto_2/100", "K214": "=d_ppa_sconto_3/100",
              "I242": "=a_costo_kwp", "I243": "=a_altri_costi", "I244": "=d_costo_copertura_m2", "F246": "=IF(I242*E30>0,d_costo_inverter*a_potenza_ac/(I242*E30),0)",
              "I247": "=d_vita", "J248": "=IF(I245>0,I248/I245,0)", "J249": "=IF(I247>0,d_anno_inverter/I247,0)", "I254": "=d_tasso_sconto/100", "I255": "=d_crescita_prezzo/100",
              "AQ1": "=d_orig_inclinazione_rif", "AT1": "=d_orig_correzione_radiazione", "AU1": "=d_orig_quota_diretta", "AZ1": "=d_orig_nuvole"})
    for k, col in enumerate("JKL", 1):
        c[f"{col}254"] = f"=INDEX(d_scenari_tasso_sconto,{k})/100"
        c[f"{col}255"] = f"=INDEX(d_scenari_crescita_prezzo,{k})/100"
    for k, col in enumerate("IJKL", 1):
        c[f"{col}256"] = f"=INDEX(d_scenari_crescita_oneri,{k})/100"
    for r in (7, 8, 9):
        c[f"F{r}"] = f"=MATCH(E{r},Dati!$D${riga_nomi}:$N${riga_nomi},0)"
    for i in MESI12:
        for base, nome in ((43, "consumi_f1"), (60, "consumi_f2"), (77, "consumi_f3"), (93, "temperatura_mensile")):
            c[f"D{base + i}"] = f'=IF(INDEX(d_{nome},{i + 1})="","",INDEX(d_{nome},{i + 1}))'
        c[f"D{108 + i}"] = f"=INDEX(d_radiazione_mensile,{i + 1})*1000"
    for k, cella in enumerate(("I81", "N81", "I101", "N101", "I121", "N121", "I141", "N141"), 1):
        g = f"INDEX(d_giornate_tipo,{k})"
        c[cella] = f"=DATE(d_anno,VALUE(LEFT({g},2)),VALUE(RIGHT({g},2)))"

    # --- riquadro di sinistra
    c["E24"] = "=E23/100*(SIN(RADIANS(E15))*TAN(RADIANS(23.5+E11))+COS(RADIANS(E15)))"
    c["E31"] = "=E22*E23/10/E21*E30"
    c["E32"] = "=IF(E30>0,E35/E30,0)"
    c["E34"] = f'=SUMIF({z("AY")},">0",{z("AC")})'
    c["E36"], c["F36"] = f'=SUM({z("BC")})', "=IF(E34>0,E36/E34,0)"
    c["E37"], c["F37"] = f'=SUM({z("BB")})', "=IF(E35>0,E37/E35,0)"
    c["E38"] = "=MAX(0,E34-E36)"
    for i in MESI12:
        for base, f in ((43, 1), (60, 2), (77, 3)):
            r = base + i
            c[f"F{r}"] = f'=IF(N(D{r})=0,"",(E{r}-D{r})/D{r})'
        c[f"C{77 + i}"] = f'=AVERAGEIF({z("Y")},B{77 + i},{z("AW")})'
        c[f"E{93 + i}"] = f'=SUMIF({z("Y")},"="&B{93 + i},{z("AW")})/C{43 + i}/24'
        c[f"F{93 + i}"] = f'=IF(OR(N(D{93 + i})=0,E{93 + i}=0),"",(E{93 + i}-D{93 + i})/E{93 + i})'
        c[f"E{108 + i}"] = f'=SUMIF({z("Y")},"="&B{108 + i},{z("AS")})/C{43 + i}'
        c[f"F{108 + i}"] = f'=IF(OR(D{108 + i}=0,E{108 + i}=0),"",(E{108 + i}-D{108 + i})/E{108 + i})'
        c[f"F{124 + i}"] = f"=IF(D{124 + i}>0,E{124 + i}/D{124 + i},0)"
    for r in (55, 72, 89):
        c[f"F{r}"] = f'=IF(N(D{r})=0,"",(E{r}-D{r})/D{r})'
    c["E152"] = "=SUM(E151,(E150+E149)*E30)"

    # --- giornate tipo: riga d'inizio e 24 ore, senza funzioni volatili
    for a, b in (("I", 81), ("N", 81), ("I", 101), ("N", 101), ("I", 121), ("N", 121), ("I", 141), ("N", 141)):
        c[f"{a}{b + 4}"] = f"=({a}{b + 3}-1+INDEX($C$59:$C$70,{a}{b + 2}))*24+1"
    for k, (a, b) in enumerate((("I", 81), ("N", 81), ("I", 101), ("N", 101), ("I", 121), ("N", 121), ("I", 141), ("N", 141))):
        for h in range(24):
            r = 283 + 25 * k + h
            c[f"I{r}"] = f'=INDEX({z("AC")},${a}${b + 4}+G{r})'
            c[f"N{r}"] = f'=INDEX({z("AZ")},${a}${b + 4}+G{r})'

    # --- medie orarie per mese
    for i in MESI12:
        g = f"INDEX($C$43:$C$54,$H{163 + i})"
        for col, base, fa in (("I", 43, "D"), ("J", 60, "E"), ("K", 77, "F")):
            c[f"{col}{163 + i}"] = f"=$E{base + i}*168/{fa}$3/24/{g}"
        g = f"INDEX($C$43:$C$54,$H{177 + i})"
        c[f"I{177 + i}"], c[f"J{177 + i}"] = f"=E{124 + i}/24/{g}", f"=E{43 + i}/24/{g}"
        g = f"INDEX($C$43:$C$54,$H{191 + i})"
        for col, da in (("I", "M"), ("J", "N"), ("K", "P")):
            c[f"{col}{191 + i}"] = f"={da}{191 + i}/24/{g}"

    # --- frasi: FIXED scrive i numeri con i separatori della lingua di chi apre il file (TEXT cambiava risultato con la lingua)
    c.update({"B165": '=FIXED(E55/1000,1)&" MWhe in fascia "&D2', "B166": '=FIXED(E72/1000,1)&" MWhe in fascia "&E2', "B167": '=FIXED(E89/1000,1)&" MWhe in fascia "&F2',
              "B168": '=FIXED(SUM(E55,E72,E89)/1000,1)&" MWhe totali"', "B172": '=FIXED(I206,0)&" €"', "B174": '=FIXED(J206,1)&" TEP"', "E174": '=FIXED(K206,1)&" TCO2"',
              "B180": '=FIXED(E31,0)&" m2 di moduli"', "B182": '=FIXED(100*IF(M206>0,E35/M206,0),1)&"% del consumo elettrico"',
              "B183": '=FIXED(100*IF(E55>0,E35/E55,0),1)&"% del consumo fascia F1"', "B186": '=FIXED(100*IF(M206>0,N206/M206,0),1)&"% prelievo da rete"',
              "B187": '=FIXED(100*IF(M206>0,P206/M206,0),1)&"% autoconsumo"', "B188": '=FIXED(100*IF(M206>0,R206/M206,0),1)&"% immissione in rete"',
              "B195": '=FIXED(E36/1000,1)&" MWhe"', "B198": '=FIXED(N206/1000,1)&" MWhe"', "B199": '=FIXED(100*IF(M206>0,N206/M206,0),1)&"% dei consumi"',
              "B201": '=FIXED(E37/1000,1)&" MWhe"', "B202": '=FIXED(100*IF(E35>0,E37/E35,0),1)&"% della produzione"'})

    # --- indicatori annuali
    iva_e, iva_s = '(1+IF($F$209="Con Iva",$E$220,0))', '(1+IF($F$209="Con Iva",d_iva_servizi/100,0))'
    c["I206"] = f"=(E55*D139+E72*D140+E89*D141+a_bolletta_fissa){iva_e and '*' + iva_e}"
    c["I207"] = f"=(Q210+P210+a_bolletta_fissa_post)*{iva_e}-R210"
    c["I208"] = f"=E152*{iva_s}"
    c["I209"] = "=I207-I206+I208"
    for col in "IJK":
        c[f"{col}210"] = f"=IF({col}206=0,0,{col}209/{col}206)"
    c["O206"] = "=SUM(O207:O209)"
    for k, r in enumerate((207, 208, 209), 1):
        c[f"O{r}"] = f'=SUMIF({z("Z")},"={k}",{z("BC")})'
    c["P210"], c["Q210"], c["R210"] = "=P206*(E155*E156/1000+N(d_accisa_autoconsumo))", "=SUMPRODUCT(Q207:Q209,D139:D141)", "=a_ricavo_anno"

    # --- vendita al cliente (SEU, oggi SSPC con produttore terzo)
    for k, r in enumerate((215, 216, 217), 1):
        for j, col in enumerate("IJ", 1):
            c[f"{col}{r}"] = f'=IF(INDEX(d_ppa_prezzi_ipotesi,{k},{j})="",(1-{col}$214)*$D{138 + k},INDEX(d_ppa_prezzi_ipotesi,{k},{j}))'
    for col in "IJK":
        pr = f"{col}215:{col}217"
        c[f"{col}218"] = f"=SUMPRODUCT($P$207:$P$209,$D$139:$D$141)-SUMPRODUCT($P$207:$P$209,{pr})-SUMPRODUCT($R$207:$R$209,{pr})"
        c[f"{col}219"] = "=$R$210"
        c[f"{col}220"] = f"=SUMPRODUCT($P$207:$P$209,$D$139:$D$141)*$E$220-(SUMPRODUCT($P$207:$P$209,{pr})+SUMPRODUCT($R$207:$R$209,{pr}))*$F$220"
        c[f"{col}221"] = f'={col}218+{col}220*IF($F$209="Con Iva",1,0)-$P$210+{col}219*(1-IF(a_imposte="si",(d_ires+d_irap)/100,0))'
        c[f"{col}222"] = f"=IF($I$206=0,0,{col}221/$I$206)"
        c[f"{col}224"] = f"=SUMPRODUCT($P$207:$P$209+$R$207:$R$209,{pr})"
        c[f"{col}225"] = f'=IF({col}224>$E$152,$I$213/({col}224-$E$152),"")'
    c.update({"N217": "=MAX(0,-I209)", "P217": "=MAX(0,-J209)", "Q217": "=MAX(0,-K209)"})

    # --- valutazione pluriennale
    c.update({"I213": "=I245", "I245": "=SUM(I243,I244*E31,I242*E30)", "I246": "=F246*I242*E30", "I248": "=a_revisione", "I249": "=J249*I247", "I250": "=-I209",
              "I251": '=IF(I250>0,I245/I250,"")'})
    for n in range(26):
        for col, k in (("N", 0), ("O", -1), ("P", 1), ("Q", 2), ("R", 3)):
            c[f"{col}{242 + n}"] = f"=INDEX(a_cumulati,$M{242 + n}+1,{k + 2})"
    for col, k in (("I", 2), ("J", 4), ("K", 5), ("L", 6)):
        c[f"{col}257"] = f"=INDEX(a_cumulati,$I$247+1,{k - (k > 2)})"
        c[f"{col}258"] = f"=IF(AND($I$245>0,ISNUMBER({col}257)),{col}257/$I$247/$I$245,"")"
    # testi corretti
    c.update({"D107": "Wh/m2", "E107": "Wh/m2", "D106": "Comune", "E106": "Oraria", "I205": "€", "N214": "€", "M228": "€", "N241": "€", "P241": "€", "Q241": "€", "R241": "€",
              "O240": "non attual.", "O241": "€", "D36": "autoconsumo", "B243": "Accessori, batteria, IVA", "AS2": "rad oriz", "AY2": "Picco FV"})

    # --- colonne orarie
    A = lambda n: f"Analisi!{H(n)}{{x+997}}"
    o = {"T": "Dati!A{x+997}", "U": "Dati!B{x+997}", "V": "U{r}+1", "W": f"ROW()-{P - 1}", "X": "DAY(T{r})+INDEX($C$59:$C$70,Y{r})", "Y": "MONTH(T{r})",
         "Z": "IF(OR(WEEKDAY(T{r})=1,COUNTIF(a_festivi,T{r})>0),3,IF(WEEKDAY(T{r})=7,IF(AND(U{r}>6,U{r}<23),2,3),IF(OR(U{r}<7,U{r}>22),3,IF(AND(U{r}>7,U{r}<19),1,2))))",
         "AA": "Y{r}*10+Z{r}", "AB": 'IF(Dati!D{x+997}="","",Dati!D{x+997})', "AC": A("consumo"),
         "AD": "(X{r}-1)*360/365",
         "AI": "ACOS(MAX(-1,MIN(1,TAN(RADIANS(AE{r}))/TAN(RADIANS($E$11)))))", "AJ": "IF(ABS(RADIANS(AG{r}))<AI{r},1,-1)", "AK": "IF($E$11*($E$11-AE{r})<0,-1,1)", "AL": "IF(AG{r}<0,-1,1)",
         "AM": "AJ{r}*AK{r}*DEGREES(ASIN(MAX(-1,MIN(1,SIN(RADIANS(AG{r}))*COS(RADIANS(AE{r}))/SQRT(MAX(1E-12,1-AH{r}^2))))))+AL{r}*(1-AJ{r}*AK{r})/2*180",
         "AP": "IF(AH{r}>0,1.1*AO{r}*((1-0.14*$E$14/1000)*0.7^(AN{r}^0.678)+0.14*$E$14/1000),0)",
         "AQ": "AH{r}*COS(RADIANS($AQ$1))+SQRT(1-AH{r}^2)*SIN(RADIANS($AQ$1))*COS(RADIANS(AM{r}))",
         "AT": "AP{r}*MAX(AQ{r},0)*(1+$AT$1)", "AU": "AP{r}*MAX(AR{r},0)*$AU$1*(1+$AT$1)+(1-$AU$1)*AT{r}",
         "AS": A("ghi"), "AV": A("t_misurata"), "AW": A("t_aria"),
         "AX": "(1-$E$29-(AW{r}-25+($E$28-20)*AU{r}/800)*$E$26/100)*$E$25*$E$27", "AY": "MAX(0,AX{r})*$E$30*AU{r}/1000", "AZ": A("ac"),
         "BA": "IF(AZ{r}=0,-1,IF(AC{r}>0,AZ{r}/AC{r},1))", "BB": A("immissione"), "BC": A("autoconsumo"), "BD": A("prelievo")}
    return c, o


def costruisci(cartella, H, sole: dict[str, str], campi: dict) -> Foglio:
    """`sole`: formule delle colonne della posizione del sole (AE-AH, AN, AO, AR), uguali a quelle della pagina."""
    oss = json.loads((OSSATURA / "pv.json").read_text("utf-8"))
    f = Foglio("PV")
    prof = next(c for c in campi["campi"] if c["id"] == "profili_orari")
    celle, orarie = formule(H, int(prof["cella"].split(":")[0][1:]) - 1)
    orarie.update(sole)
    for k, v in oss["celle"].items():
        s, t, x = (v + [None, None])[:3]
        if k in celle:
            x = celle.pop(k)
        elif t in ("f", "fa"):
            x = ("{=" + x + "}") if t == "fa" else "=" + x
        elif t == "n":
            x = int(x) if x == int(x) else x
        f.metti(k, x, s)
    # celle che nell'originale erano del tutto vuote (temperature di lungo periodo, prima riga della colonna O): stile della vicina
    for k in sorted(celle):
        r, n = rif(k)
        if not (k[0] == "D" and 93 <= r <= 104 or k in ("O240", "O241", "O242")):
            raise SystemExit(f"PV: l'originale non ha la cella {k}")
        f.metti(k, celle[k], f.stile(f"{lettera(n + (1 if k[0] == 'D' else -1))}{r}"))
    manca = set(oss["orarie"]) - set(orarie)
    if manca or set(orarie) - set(oss["orarie"]):
        raise SystemExit(f"PV: colonne orarie {manca} {set(orarie) - set(oss['orarie'])}")
    for col, s in oss["orarie"].items():
        f.colonna(col, P, U, orarie[col], s, oss["eccezioni"])
    f.colonne_xml, f.unioni = oss["colonne"], oss["unioni"]
    f.pr = '<sheetPr><tabColor rgb="FF9999FF"/></sheetPr>'
    f.vista = '<sheetViews><sheetView workbookViewId="0"><selection activeCell="A1" sqref="A1"/></sheetView></sheetViews>'
    f.formato_righe = '<sheetFormatPr defaultColWidth="9.0546875" defaultRowHeight="12.75"/>'
    f.filtro, f.stampa, f.interruzioni = oss["filtro"], re.sub(r' cellComments="none"', "", oss["stampa"]), oss["interruzioni"]
    f.intestazione = ("<headerFooter><oddHeader>&amp;L&amp;D - &amp;F&amp;CValutazione tecnico-economica impianto fotovoltaico in autoconsumo&amp;R&amp;P/&amp;N</oddHeader>"
                      "<oddFooter>&amp;L&amp;8Foglio di Paolo Bianco. Fonte: EuGEnio – eugenio.statocritico.it (software AGPL-3.0, dati elaborati CC BY 4.0)&amp;R&amp;8Grafici e tabelle: EuGEnio</oddFooter></headerFooter>")
    testi = {"I246": "costo del solo inverter", "AV2": "temperatura oraria del foglio Dati (da AV); dove manca, AW usa la media del mese con l'escursione giornaliera",
             "D91": "medie mensili di lungo periodo della località, dal foglio Dati (facoltative)", "AB2": "consumi orari misurati, dal foglio Dati (curva del distributore); vuoto = ora mancante",
             "E15": "da 0 a 90", "J248": "costo della revisione in percentuale dell'investimento", "J249": "anno della revisione in percentuale della vita utile"}
    for cella, testo, ancora in oss["commenti"]:
        f.commenti.append((cella, testi.get(cella, re.sub(r"^x+:\n", "", testo)), ancora))
    f.disegno = (OSSATURA / "disegno_pv.xml").read_text("utf-8")
    for g in sorted((OSSATURA / "grafici").glob("pv*.xml")):
        x = g.read_text("utf-8").replace("Budget (k€)", "Budget (€)").replace("VAN (k€)", "VAN (€)")
        # le due fasce dell'anno usano i consumi del calcolo: la colonna AB resta vuota se la curva manca
        x = x.replace("PV!$AB$", "PV!$AC$").replace("(k€)", "(€)")
        f.grafici.append(x)
    cartella.nome("_xlnm.Print_Area", f"PV!{oss['area_stampa']}", 1)
    cartella.nome("_xlnm._FilterDatabase", "PV!$T$1:$BD$8763", 1)
    return f
