"""analisi.py – foglio «Analisi»: avvisi, confronto «di targa / prudente», indicatori, sensibilità, fermi, energia, tabella mensile.

Il confronto fra le due valutazioni rifà davvero la simulazione oraria: le colonne da `R0` in poi e la catena `…_alt` sono copie
automatiche delle formule di calcolo.py, con le correzioni prudenti rovesciate rispetto a quelle in uso nel foglio Piano.
"""
import re
from copy import copy

from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as LC

import calcolo as K

R0 = 1004                                   # prima riga delle ore; Piano comincia dalla 4
N = K.N_ORE
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
LARGHEZZE = [44] + [16] * 13
# colonne orarie da rifare, nell'ordine in cui stanno in Analisi
COPIE = ["BP", "BQ", "CH", "CI", "CJ", "BR", "BS", "BE", "AV", "BB", "AW", "BT", "AZ", "BU", "BV", "BW", "BX", "BY", "BZ", "BA", "BC", "CB", "CA", "AP", "AS", "BD", "CC", "CD"]
DIVERSE = {"AP": "=MIN(AV{r},AO{r}-BV{r})", "AS": "=AV{r}-AP{r}", "BD": "=AO{r}-BV{r}-AP{r}"}
AJ, AL = "Piano!$AJ$4:$AJ$8787", "Piano!$AL$4:$AL$8787"
T, G = "attenzione", "da guardare"


def se(cond, testo=G): return f'=IF({cond},"{testo}","a posto")'


def righe_avvisi():
    """(voce, valore, formato, soglia, formato, esito, spiegazione); {v} e {s} = celle di valore e soglia."""
    est = f"INDEX({K.col('AC')},(DATE(Anno,6,1)-DataInizio)*24+1):INDEX({K.col('AC')},(DATE(Anno,10,1)-DataInizio)*24)"
    oreest = f"COUNTIFS({AJ},\">=6\",{AJ},\"<=9\",{K.col('CD')},1,{K.col('CA')},\">0\")/((DATE(Anno,10,1)-DATE(Anno,6,1))*24)"
    el = K.col("AO")
    return [
        ("Prezzi da compilare", '=IF(COUNT(PrezzoAcqF)<3,"acquisto ","")&IF(OR(PGcaldUso=0,PGchpUso=0),"gas ","")&IF(COUNT(PrezzoCesUso)<3,"immessa","")', None, "nessuno", None,
         '=IF(OR(COUNT(PrezzoAcqF)<3,PGcaldUso=0,PGchpUso=0),"attenzione",IF(COUNT(PrezzoCesUso)<3,"da guardare","a posto"))', "Un prezzo che manca vale 0 €: il risultato economico non è attendibile finché non si compila."),
        ("Investimento della macchina (€, senza IVA)", "=Investimento", "#,##0", "più di 0", None, se("Investimento<=0", T), "Se il modello non ha un costo, scrivere l'importo in Dati, gruppo 10: senza, VAN e ritorno non valgono."),
        ("Manutenzione (€/MWh prodotto)", "=Manut", "0.0", "più di 0", None, se("Manut+ManutFissa<=0", T), "Se il modello non ha un costo, scrivere quello del contratto in Dati, gruppo 10. Per le macchine piccole contare anche un costo fisso annuo."),
        ("Ore tra due revisioni", "=OreRev", "#,##0", "più di 0", None, se("OreRev<=0"), "Se manca, il calcolo non conta nessuna revisione."),
        ("Dati GME: elettricità, ore mancanti", '=IF(OriginePrezzoImm="a mano","non usati",SUM(OreGMEmanc))', "#,##0", 0, "0",
         '=IF(OriginePrezzoImm="a mano","non serve",IF(SUM(OreGMEmanc)=0,"a posto",IF(MIN(OreGME)=0,"attenzione","da guardare")))', "Le medie usano solo le ore presenti. Una fascia senza dati prende il prezzo scritto a mano."),
        ("Dati GME: gas, giorni mancanti", '=IF(OriginePrezzoGas="a mano","non usati",OreAnno/24-GiorniGME)', "#,##0", 0, "0",
         '=IF(OriginePrezzoGas="a mano","non serve",IF(GiorniGME=OreAnno/24,"a posto",IF(GiorniGME=0,"attenzione","da guardare")))', "La media usa solo i giorni presenti. Senza dati valgono i prezzi scritti a mano."),
        ("Prezzo dell'immessa sul prezzo di acquisto", '=IF(OR(COUNT(PrezzoCesUso)=0,SUM(PrezzoAcqF)=0),"–",AVERAGE(PrezzoCesUso)/AVERAGE(PrezzoAcqF))', "0%", 0.5, "0%",
         '=IF(ISNUMBER({v}),IF({v}>{s},IF(QuotaImm>QuotaImmMax,"attenzione","da guardare"),"a posto"),"non serve")', "L'energia immessa vale di solito molto meno di quella acquistata: sopra la metà il prezzo va ricontrollato."),
        ("Ore senza curva elettrica", "=OreAnno-COUNT(INDEX(ElMis,1):INDEX(ElMis,OreAnno))", "#,##0", 0, "0", se("{v}>0"), "Le ore mancanti si ricostruiscono dalle bollette con il profilo del tipo di edificio: il risultato è meno preciso."),
        ("Ore a zero nella curva elettrica", "=COUNTIF(INDEX(ElMis,1):INDEX(ElMis,OreAnno),0)", "#,##0", 0, "0", se("{v}>0"), "Zero è letto come consumo zero. Se sono buchi di misura, svuotare le celle oppure scegliere «Sì» in Dati, gruppo 2."),
        ("Cogeneratore già presente", "=CHPesistente", None, "No", None, se('CHPesistente="Sì"'), "La curva è il prelievo dalla rete: il consumo vero dell'edificio può essere più alto di quello usato qui."),
        ("Ore equivalenti a piena potenza", "=OreEq", "#,##0", "=CoefOreRosso", "#,##0", '=IF({v}<CoefOreRosso,"attenzione",IF({v}<=CoefOreVerde,"da guardare","a posto"))', "Con poche ore l'impianto si ripaga a fatica. Fra le due soglie di Dati è tipico del solo riscaldamento."),
        ("Gas del cogeneratore per kWe (Sm³)", "=TotGasCHP/Pel_n", "#,##0", "=SogliaSm3KWe", "#,##0", '=IF({v}<{s},"nota","a posto")', "Indicatore di confronto: il giudizio viene dalle ore equivalenti."),
        ("Mesi con cogeneratore acceso oltre metà del tempo", "=SUMPRODUCT((MeseOreOn>0.5*MeseOre)*1)", "0", "=MesiMinimi", "0", se("{v}<{s}"), "Conviene un uso del calore lungo tutto l'anno, non solo d'inverno."),
        ("Ore da giugno a settembre con calore utile", f"={oreest}", "0%", "=QuotaEstivaMin", "0%", se("{v}<{s}"), "D'estate serve un uso del calore: acqua calda, processo o assorbitore."),
        ("Calore di base richiesto in estate (kWt)", f"=PERCENTILE({est},0.1)", "#,##0", "=ZoccoloMinKW", "#,##0", se("OR({v}<{s},Pth_n>2*{v})"), "Richiesta superata nel 90 % delle ore estive. La macchina è grande se la sua potenza termica supera due volte questo valore."),
        ("Potenza contro carico elettrico di base (kWe)", "=Pel_n", "#,##0", f"=PERCENTILE(INDEX({el},1):INDEX({el},OreAnno),0.3)", "#,##0",
         '=IF(OR(AND(COUNTIF(ModalitaUso,2)>0,Pel_n>{s}),QuotaImm>QuotaImmMax),"da guardare","a posto")', "La soglia è il carico superato nel 70 % delle ore: oltre, seguendo l'elettricità la macchina modula molto o immette."),
        ("Energia immessa sulla prodotta", "=QuotaImm", "0%", "=QuotaImmMax", "0%", se("{v}>{s}"), "L'energia immessa rende poco: conviene ridurre la taglia o cambiare regolazione."),
        ("Calore utile per kWe (MWh)", "=TotUtile/1000/Pel_n", "0.0", "=IndiceTermMin", "0.0", se("OR({v}<IndiceTermMin,{v}>IndiceTermMax)"), "Un valore fuori dall'intervallo di Dati indica una taglia o un consumo da ricontrollare."),
        ("Calore dissipato sul calore prodotto", "=IF(TotPth=0,0,TotDissip/TotPth)", "0%", "=QuotaDissMax", "0%", se("{v}>{s}"), "Il calore buttato riduce risparmio, PES e certificati."),
        ("Rendimento globale", "=EtaGlob", "0.0%", "=SogliaRendGlob", "0.0%", se("{v}<{s}"), "Sotto la soglia solo una parte dell'elettricità conta come cogenerata."),
        ("PES", "=PES", "0.0%", "=SogliaPES", "0.0%", se('CAR<>"Sì"', T), "Risparmio di energia primaria per l'alto rendimento: più di zero sotto 1 MWe, almeno 10 % da 1 MWe."),
        ("Emissioni per kWh cogenerato (g)", "=CO2spec", "#,##0", "=LimiteCO2CAR", "#,##0", '=IF({v}>{s},"nota","a posto")', "Limite europeo per le unità nuove, da verificare nelle norme italiane: solo informativo."),
        ("Rendimento elettrico più termico di targa", "=INDEX(DB_el100,RigaMod)+INDEX(DB_th100,RigaMod)", "0%", 0.95, "0%", se("{v}>{s}"), "Sopra il 95 % è possibile solo con la condensazione: ricontrollare la scheda tecnica."),
        ("Tempo di ritorno semplice (anni)", "=PBsempl", "0.0", "=RitornoMax", "0", '=IF(ISNUMBER({v}),IF({v}>{s},"da guardare","a posto"),"attenzione")', "Un cogeneratore ben scelto rientra di solito in 3-5 anni."),
        ("Richiesta massima alle caldaie (kW)", "=MaxCaldaie", "#,##0", '=IF(N(PotCaldaie)=0,"non indicata",PotCaldaie)', "#,##0", '=IF(ISNUMBER({s}),IF({v}>{s},"attenzione","a posto"),"nota")', "Il cogeneratore si ferma per guasti e manutenzione: le caldaie devono coprire tutta la richiesta."),
        ("Meno di 50 kWe o sole parti comuni", '=IF(PodComuni="Sì","parti comuni",Pel_n)', "#,##0", 50, "0", se('OR(Pel_n<50,PodComuni="Sì")'), "Nelle case il consumo elettrico contemporaneo è basso: molta energia finisce in rete."),
        ("Zona climatica e uso del calore", '=ZonaDPR412&IF(SoloRiscaldamento="Sì",", solo riscaldamento","")', None, "–", None, se('AND(SoloRiscaldamento="Sì",OR(ZonaDPR412="A",ZonaDPR412="B",ZonaDPR412="C"))'), "Nelle zone miti il solo riscaldamento dà poche ore."),
        ("Assorbitore: potenza (kWf)", "=PotAss", "#,##0", 100, "0", '=IF(PotAss=0,"non serve",IF(PotAss<{s},"da guardare","a posto"))', "Sotto 100 kWf e senza conduzione professionale costo e manutenzione pesano molto."),
        ("Assorbitore: temperatura di mandata (°C)", "=TempMandata", "0", 80, "0", '=IF(PotAss=0,"non serve",IF({v}<{s},"attenzione","a posto"))', "Sotto 80 °C un assorbitore ad acqua calda a semplice effetto non lavora."),
        ("Officina elettrica e pratiche (€/anno)", '=IF(ISNUMBER(CostoOfficina),CostoOfficina,"da compilare")', "#,##0", "–", None, '=IF(ISNUMBER(CostoOfficina),"a posto","da guardare")', "Dogane, verifiche dei contatori e pratica CAR costano ogni anno: se la cella è vuota valgono 0 €."),
        ("IVA detraibile e tipo di soggetto", '=IVAdet&", "&TipoSoggetto', None, "–", None, '=IF((TipoSoggetto="impresa")=(IVAdet="Sì"),"a posto","da guardare")', "Di solito l'IVA si detrae solo se il soggetto è un'impresa. L'aliquota ridotta sul gas va confermata con chi segue le imposte."),
        ("Certificati bianchi e detrazione insieme", '=IF(AND(N(QuotaDetrazione)>0,R_TEE<0),"insieme","no")', None, "no", None, se('{v}="insieme"', T), "Non si contano tutti e due: mettere a zero uno dei due valori."),
        ("Finanziamento", '=IF(N(FinQuota)=0,"nessuno",Prestito)', "#,##0", "–", None, '=IF(N(FinQuota)=0,"non serve",IF(OR(Prestito=0,NOT(ISNUMBER(FinTasso))),"attenzione","a posto"))', "Servono quota, tasso e anni; senza anni il prestito non si conta."),
        ("Caldaie con il cogeneratore acceso", "=EtaCaldaieCHP", "0%", "=EtaCaldaie", "0%", se("{v}>{s}", T), "Nella valutazione prudente deve essere più basso del rendimento medio, altrimenti migliora il risultato."),
        ("Obblighi sulle fonti rinnovabili", '=IF(TipoIntervento="","non indicato",TipoIntervento)', None, "–", None, '=IF(OR(TipoIntervento="",TipoIntervento="nessuno"),"nota","da guardare")',
         "Un cogeneratore a gas di regola non copre gli obblighi di energia rinnovabile di nuovi edifici e ristrutturazioni: vanno coperti a parte. Verificare le norme nazionali e regionali."),
    ]


class Analisi:
    def __init__(self, libro):
        self.L = libro; self.w = libro.N; self.r = 1

    # ---------------------------------------------------------------- scrittura
    def metti(self, c, r, v, fmt=None, bold=False, nota=False, al=None, nome=None):
        x = self.w[f"{c}{r}"]; x.value = v
        x.font = self.L.f.font(size=9 if nota else 10, bold=bold, italic=nota, color="595959" if nota else "000000")
        if fmt: x.number_format = fmt
        if al: x.alignment = Alignment(horizontal=al)
        if nome: self.nome(nome, f"${c}${r}"); self.L.mappa.setdefault("analisi", {})[nome] = f"{c}{r}"
        return x

    def nome(self, n, rif): self.L.nome(n, "Analisi!" + rif.replace(":", ":Analisi!").replace(":Analisi!", ":"))

    def titolo(self, t, nota=None):
        f = self.L.f; self.r += 1
        for i in range(1, len(LARGHEZZE) + 1):
            x = self.w.cell(self.r, i); x.fill = f.RIEMPI[f.TITOLO]; x.font = f.font(bold=True, color="FFFFFF")
        self.w.cell(self.r, 1, t); self.r += 1
        for n in ([nota] if isinstance(nota, str) else nota or []): self.metti("A", self.r, n, nota=True); self.r += 1

    def testa(self, voci, alta=26):
        f = self.L.f
        for i, t in enumerate(voci):
            x = self.w.cell(self.r, i + 1, t); x.font = f.font(size=9, bold=True); x.fill = f.RIEMPI[f.TESTATA]
            x.alignment = Alignment(horizontal="left" if i == 0 else "center", vertical="center", wrap_text=True)
        self.w.row_dimensions[self.r].height = alta; self.r += 1

    def bordo(self, r0, r1, c1):
        for riga in self.w.iter_rows(min_row=r0, max_row=r1, min_col=1, max_col=c1):
            for x in riga: x.border = self.L.f.BORDO

    # ================================================================== foglio
    def costruisci(self):
        w = self.w; f = self.L.f
        w.sheet_properties.outlinePr.summaryBelow = False; w.sheet_properties.tabColor = "70AD47"; w.sheet_view.showGridLines = False
        for i, l in enumerate(LARGHEZZE): w.column_dimensions[LC(i + 1)].width = l
        for i in range(len(LARGHEZZE) + 1, len(COPIE) + 3): w.column_dimensions[LC(i)].width = 12
        w["A1"] = f.CITA; w["A1"].font = f.font(size=8, italic=True, color="7F7F7F")
        w["A2"] = "Analisi – avvisi, valutazione prudente, sensibilità, tabella mensile"; w["A2"].font = f.font(size=14, bold=True)
        w["A3"] = '="Non ci si scrive: gli ingressi stanno nel foglio Dati."&IF(NomeProgetto="",""," Studio: "&NomeProgetto)'; w["A3"].font = f.font(size=9, italic=True)
        self.r = 4
        self.avvisi(); self.confronto(); self.indicatori(); self.sensibilita(); self.forbice(); self.fermi(); self.ambiente(); self.mensile(); self.gme(); self.fisco()
        fine = self.r
        self.appoggio(); self.ore()
        w.freeze_panes = "B4"
        w.print_area = f"A1:N{fine}"; w.page_setup.orientation = "landscape"; w.page_setup.paperSize = 9; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True; w.print_title_rows = "1:2"
        w.oddFooter.left.text = f.CITA; w.oddFooter.right.text = "&P/&N"

    def avvisi(self):
        self.titolo("1. Avvisi", "Aiutano a leggere i risultati, non bloccano il calcolo. Le soglie sono nel foglio Dati, gruppi 11, 13 e 18. «attenzione» è più grave di «da guardare».")
        self.testa(["Che cosa", "Valore", "Soglia", "Esito", "Che cosa vuol dire"]); ini = self.r
        for voce, val, fv, sog, fs, esito, spiega in righe_avvisi():
            r = self.r; sost = lambda t: t.replace("{v}", f"B{r}").replace("{s}", f"C{r}") if isinstance(t, str) else t
            self.metti("A", r, voce); self.metti("B", r, sost(val), fv, al="right").alignment = Alignment(horizontal="right", shrink_to_fit=True)
            self.metti("C", r, sog, fs, al="right"); self.metti("D", r, sost(esito), bold=True, al="center"); self.metti("E", r, spiega, nota=True); self.r += 1
        self.bordo(ini, self.r - 1, 4); z = f"D{ini}:D{self.r-1}"
        for t, col, sf in ((T, "9C0006", "FFC7CE"), (G, "7F6000", "FFEB9C"), ("a posto", "006100", "C6EFCE")):
            self.w.conditional_formatting.add(z, CellIsRule(operator="equal", formula=[f'"{t}"'], font=Font(color=col, bold=True), fill=PatternFill(bgColor=sf)))
        self.metti("A", self.r, "Quante righe: attenzione, da guardare", bold=True); self.metti("B", self.r, f'=COUNTIF({z},"{T}")', "0", al="right", nome="AvvisiGravi"); self.metti("C", self.r, f'=COUNTIF({z},"{G}")', "0", al="right", nome="AvvisiMinori"); self.r += 1

    def confronto(self):
        self.titolo("2. Valutazione «di targa» e «prudente», una accanto all'altra",
                    ["Di targa = dati del costruttore. Prudente = con le correzioni accese in Dati, gruppo 17; se non ce n'è nessuna accesa, con tutte e tre.",
                     "Tutte e due rifanno la simulazione ora per ora. Il foglio Piano mostra la valutazione in uso."])
        self.testa(["Grandezza", "Unità", "Di targa", "Prudente", "Differenza"]); ini = self.r
        self.metti("A", self.r, "Correzioni comprese"); self.metti("C", self.r, "nessuna", al="right"); self.metti("D", self.r, '=IF(Correzioni=0,"tutte e tre",Correzioni&" su 3")', al="right"); self.r += 1
        for n, et, u, fmt, k in CONFRONTO:
            r = self.r; div = "/1000" if k else ""
            self.metti("A", r, et); self.metti("B", r, u, al="center")
            self.metti("C", r, f"=IF(Correzioni=0,{n},{n}_alt){div}", fmt, al="right", nome=f"{n}_targa"); self.metti("D", r, f"=IF(Correzioni=0,{n}_alt,{n}){div}", fmt, al="right", nome=f"{n}_prud")
            self.metti("E", r, f'=IF(AND(ISNUMBER(C{r}),ISNUMBER(D{r})),D{r}-C{r},"")', fmt, al="right"); self.r += 1
        self.bordo(ini, self.r - 1, 5)

    def indicatori(self):
        self.titolo("3. Indicatori economici (scenario base)", "Prezzi e tassi sono al netto dell'inflazione. Gli altri tre scenari sono in fondo al foglio Piano.")
        self.testa(["Indicatore", "Valore", "Unità", "Che cosa dice"], 14); ini = self.r
        for et, v, fmt, u, t, n in [
            ("VAN", "=VAN", "#,##0", "€", "guadagno totale riportato a oggi con il tasso di sconto", None),
            ("TIR", "=TIR", "0.0%", "", "rendimento annuo dell'investimento", None),
            ("TIR modificato (MIRR)", '=IF(OR(SUM(AnEntr)=0,SUM(AnUsc)=0),"non calcolabile",(SUM(AnEntr)/SUM(AnUsc))^(1/Durata)-1)', "0.0%", "", "come il TIR, ma i guadagni si reinvestono al tasso di sconto", "MIRR_base"),
            ("Indice di profitto", '=IF(InvTot=0,"",VAN/InvTot)', "0.00", "", "guadagno per ogni euro investito", "IndiceProfitto"),
            ("Benefici / costi", '=IF(InvTot+SUM(AnCosti)=0,"",SUM(AnBenefici)/(InvTot+SUM(AnCosti)))', "0.00", "", "sopra 1 i benefici superano i costi", "BeneficiCosti"),
            ("Rendita annua equivalente", "=IF(Tasso=0,VAN/Durata,VAN*Tasso/(1-(1+Tasso)^-Durata))", "#,##0", "€/anno", "il VAN diviso in rate annue uguali", "RenditaAnnua"),
            ("ROI", '=IF(InvTot=0,"",SUM(Flusso1)/InvTot)', "0%", "", "somma dei flussi, senza sconto, sull'investimento", "ROI_base"),
            ("TIR prima del debito", '=IFERROR(IRR(AnPrima),IFERROR(IRR(AnPrima,-0.1),IFERROR(IRR(AnPrima,-0.3),"non calcolabile")))', "0.0%", "", "rendimento dell'impianto, senza guardare come si finanzia", "TIRprima"),
            ("LLCR", '=IF(Prestito=0,"senza debito",SUM(AnCopre)/Prestito)', "0.00", "", "quante volte i flussi coprono il prestito", "LLCR_base"),
            ("Tempo di ritorno semplice", "=PBsempl", "0.0", "anni", "anni per riprendere la spesa, revisioni comprese", None),
            ("Tempo di ritorno attualizzato", "=PBatt", "0.0", "anni", "come sopra, con il tasso di sconto", None),
            ("Costo dell'elettricità prodotta", "=LCOE", "0.0", "€/MWh", "su tutta la vita, tolto il valore del calore", None),
            ("Valore medio dell'elettricità prodotta", "=ValoreElMedio", "0.0", "€/MWh", "quella autoconsumata evita l'acquisto, il resto si vende", None),
            ("Margine medio elettricità – gas", "=SparkSpread", "0.0", "€/MWh", "prima di manutenzione e valore del calore", None)]:
            self.metti("A", self.r, et); self.metti("B", self.r, v, fmt, al="right", nome=n); self.metti("C", self.r, u, al="center"); self.metti("D", self.r, t, nota=True); self.r += 1
        self.bordo(ini, self.r - 1, 3)

    def sensibilita(self):
        self.titolo("4. Se cambiano i prezzi di elettricità e gas", "Righe: elettricità, acquistata e immessa. Colonne: gas, senza accise. Il funzionamento resta quello di oggi.")
        passi = [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3]
        for t, base, a, b, n in (("Risparmio del primo anno (€)", "Risparmio", "S_el", "S_gas", "SensRisparmio"), ("VAN, scenario base (€)", "VAN", "VAel", "VAgas", "SensVAN")):
            self.testa([t] + passi, 14); q = self.r - 1; ini = self.r
            for i in range(2, 9): self.w.cell(q, i).number_format = '"gas +"0%;"gas -"0%;"gas "0%'
            for p in passi:
                self.metti("A", self.r, p, '"elettricità +"0%;"elettricità -"0%;"elettricità "0%', al="left")
                for j in range(7): c = LC(2 + j); self.metti(c, self.r, f"={base}+{a}*$A{self.r}+{b}*{c}${q}", "#,##0;[Red]-#,##0", al="right", bold=(p == 0 and j == 3))
                self.r += 1
            self.bordo(ini, self.r - 1, 8); self.nome(n, f"$B${ini}:$H${self.r-1}"); self.r += 1
        for et, v, fmt, u in (("Gas del cogeneratore che azzera il risparmio", '=IF(C_GasCHPm<=0,"",PGchpUso+Risparmio/(C_GasCHPm/PGchpUso))', "0.000", "€/Sm³, con il prezzo del gas delle caldaie fermo"),
                              ("Aumento di tutto il gas che azzera il risparmio", '=IF(S_gas<0,-Risparmio/S_gas,"nessuno")', "0%", "caldaie e cogeneratore"),
                              ("Variazione dell'elettricità che lo azzera", '=IF(S_el>0,-Risparmio/S_el,"nessuna")', "0%", "acquistata e immessa")):
            self.metti("A", self.r, et); self.metti("B", self.r, v, fmt, al="right"); self.metti("C", self.r, u, nota=True); self.r += 1

    def forbice(self):
        self.titolo("5. Forbice: elettricità più bassa e gas più caro insieme", "Le due variazioni si cambiano in Dati, gruppo 18.")
        self.testa(["Caso", "Elettricità", "Gas", "Risparmio (€/anno)", "VAN (€)", "Nota"]); ini = self.r
        for et, celle, nota in (
            ("Prezzi di oggi", ((0, None), (0, None), ("=Risparmio", None), ("=VAN", None)), None),
            ("Forbice, stesso funzionamento", (("=SensEl", None), ("=SensGas", None), ("=Risparmio+S_el*SensEl+S_gas*SensGas", "ForbiceRisparmio"), ("=VAN+VAel*SensEl+VAgas*SensGas", "ForbiceVAN")), None),
            ("Forbice, funzionamento rifatto", (("=SensEl", None), ("=SensGas", None), ('=IF(COUNTIF(ModalitaUso,6)=0,ForbiceRisparmio,IF(ISNUMBER(PagForbiceRisp),PagForbiceRisp,"solo nella pagina"))', None),
                                                ('=IF(COUNTIF(ModalitaUso,6)=0,ForbiceVAN,IF(ISNUMBER(PagForbiceVAN),PagForbiceVAN,"solo nella pagina"))', None)),
             '=IF(COUNTIF(ModalitaUso,6)=0,"uguale: il regime scelto non guarda i prezzi","valore della pagina, non si ricalcola")')):
            self.metti("A", self.r, et)
            for c, (v, n), fmt in zip("BCDE", celle, ("0%", "0%", "#,##0", "#,##0")): self.metti(c, self.r, v, fmt, al="right", nome=n)
            self.metti("F", self.r, nota, nota=True); self.r += 1
        self.bordo(ini, self.r - 1, 5)

    def fermi(self):
        self.titolo("6. Se la macchina si ferma più del previsto o si rompe", "Le disponibilità si aggiungono ai fermi programmati. Con il fermo definitivo i flussi finiscono in quell'anno; le rate del finanziamento restano.")
        self.testa(["Caso", "Disponibilità", "Ultimo anno", "Risparmio (€/anno)", "VAN (€)", "Ritorno attualizzato (anni)"]); ini = self.r; self.casi = []
        for et, d, a in (("Come previsto", 1, "nessuno"), ("Disponibilità normale", "=DispBase", "nessuno"), ("Disponibilità bassa", "=DispCHP", "nessuno"), ("Normale e fermo definitivo", "=DispBase", "=AnnoStop"), ("Bassa e fermo definitivo", "=DispCHP", "=AnnoStop")):
            self.metti("A", self.r, et); self.metti("B", self.r, d, "0%", al="right"); self.metti("C", self.r, a, "0", al="right"); self.casi.append(self.r); self.r += 1
        self.bordo(ini, self.r - 1, 6)

    def ambiente(self):
        self.titolo("7. Energia primaria ed emissioni", "La CO₂ evitata si calcola rispetto alle centrali termoelettriche. Gli altri fattori servono solo da confronto.")
        self.testa(["Grandezza", "Prima", "Dopo", "Variazione", "Unità", "Nota"], 14); ini = self.r; v = "(TotPrel+ElVent)"; pre = "GasPre*CO2gas/1000+TotCaricoEl*INDEX(FattoriCO2,2)/1000"
        for et, a, b, u, t, f in (("Energia primaria, con l'immessa come evitata", "TepPre", "TepPost", "tep", "fattori di Dati, gruppo 12", "#,##0"),
                                  ("Energia che entra nell'edificio, in tep", "GasPre*PCI/1000*0.086+TotCaricoEl/1000*TepEl", f"(GasPost+GasCHP)*PCI/1000*0.086+{v}/1000*TepEl", "tep", "solo gas ed elettricità che entrano: è il conto per diagnosi ed energy manager", "#,##0"),
                                  ("Energia finale che entra nell'edificio", "(GasPre*PCI+TotCaricoEl)*0.0000036", f"((GasPost+GasCHP)*PCI+{v})*0.0000036", "TJ", "la direttiva 2023/1791 chiede la diagnosi oltre 10 TJ e un sistema di gestione oltre 85 TJ", "#,##0.0"),
                                  ("CO₂, centrali termoelettriche", pre, pre + "+CO2conTermo", "t", "valore da usare", "#,##0")):
            r = self.r; self.metti("A", r, et); self.metti("B", r, "=" + a, f, al="right"); self.metti("C", r, "=" + b, f, al="right"); self.metti("D", r, f"=C{r}-B{r}", f, al="right"); self.metti("E", r, u, al="center"); self.metti("F", r, t, nota=True); self.r += 1
        for et, n, u, f in (("Confronto: fattore medio dei consumi", "CO2conMedio", "t", "#,##0"), ("Confronto: centrali a gas", "CO2conGas", "t", "#,##0"), ("Fattore della rete che annulla la variazione", "CO2pareggio", "kg/kWh", "0.000")):
            self.metti("A", self.r, et); self.metti("D", self.r, "=" + n, f, al="right"); self.metti("E", self.r, u, al="center"); self.r += 1
        self.bordo(ini, self.r - 1, 5)

    def mensile(self):
        self.titolo("8. Tabella mensile (per la relazione di Legge 10 e i software di calcolo)", "Dalla simulazione ora per ora, valutazione in uso. L'ultima colonna usa il rendimento elettrico di sistema di Dati, gruppo 18: non è il PES.")
        self.testa(["Mese", "Elettricità prodotta (kWh)", "Autoconsumata (kWh)", "Immessa (kWh)", "Prelevata (kWh)", "Calore utile (kWh)", "Calore dissipato (kWh)", "Calore dalle caldaie (kWh)",
                    "Gas del cogeneratore (Sm³)", "Gas delle caldaie (Sm³)", "Ore in marcia (h)", "Carico medio (%)", "Avviamenti (n.)", "Primaria risparmiata (MWh)"], 38)
        ini = self.r; fm = lambda j: "0%" if j == 10 else "#,##0.0" if j == 12 else "#,##0"
        for m in range(12):
            r = self.r; self.metti("A", r, MESI[m]); S = lambda c: f"SUMIF({AJ},{m+1},{K.col(c)})"; on = f"SUMIFS({K.col('CB')},{AJ},{m+1},{K.col('CD')},1)"
            v = [f"={S('AV')}", f"=B{r}-D{r}", f"={S('AS')}+{S('AT')}+{S('AU')}", f"={S('BD')}", f"={S('CA')}", f"={S('BC')}", f"={S('CB')}", f"={S('BB')}/PCI", f"=((H{r}-{on})/EtaCaldaie+{on}/EtaCaldAcc)/PCI",
                 f"={S('CD')}", f"=IF(K{r}=0,0,B{r}/K{r}/Pel_n)", f"={S('CC')}", f"=(B{r}/EtaElSistema+F{r}/EtaCaldaie-I{r}*PCI)/1000"]
            for j, x in enumerate(v): self.metti(LC(2 + j), r, x, fm(j), al="right")
            self.r += 1
        r = self.r; self.metti("A", r, "anno", bold=True)
        for j in range(13): c = LC(2 + j); self.metti(c, r, f"=IF(K{r}=0,0,B{r}/K{r}/Pel_n)" if j == 10 else f"=SUM({c}{ini}:{c}{r-1})", fm(j), bold=True, al="right")
        self.r += 1; self.bordo(ini, r, 14); self.nome("TabMensile", f"$B${ini}:$N${r}"); self.nome("MeseOreOn", f"$K${ini}:$K${r-1}")
        ch = BarChart(); ch.type = "col"; ch.grouping = "stacked"; ch.overlap = 100; ch.gapWidth = 60; ch.title = "Calore del mese (kWh)"
        for c in (6, 7, 8): ch.add_data(Reference(self.w, min_col=c, min_row=ini - 1, max_row=r - 1), titles_from_data=True)
        ch.set_categories(Reference(self.w, min_col=1, min_row=ini, max_row=r - 1))
        for x, col in zip(ch.series, ("C55A11", "A6A6A6", "2E75B6")): x.graphicalProperties.solidFill = col
        ch.legend.position = "b"; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.y_axis.number_format = "#,##0"; ch.width, ch.height = 26, 7.2
        self.r += 1; self.w.add_chart(ch, f"A{self.r}"); self.r += 15
        self.metti("A", self.r, self.L.f.CITA).font = self.L.f.font(size=8, italic=True, color="7F7F7F"); self.L.citazioni.append(("Analisi: calore del mese", f"A{self.r}")); self.r += 1

    def gme(self):
        self.titolo("9. Prezzo dell'energia immessa dai dati GME incollati", "Medie delle sole ore presenti, in €/MWh, senza la trattenuta. L'ultima colonna pesa il prezzo sull'energia davvero immessa: è solo informativa.")
        self.testa(["Mese", "Media F1", "Media F2", "Media F3", "Ore con dati", "Ore mancanti", "Pesata sull'immessa"]); ini = self.r; P = "PrezzoZonaleOra"; I = f"({K.col('AS')}+{K.col('AT')}+{K.col('AU')})"
        for m in range(13):
            r = self.r; self.metti("A", r, MESI[m] if m < 12 else "anno", bold=m == 12); sel = f"({AJ}={m+1})" if m < 12 else f"({AJ}>0)"
            for j, c in enumerate("BCD"): self.metti(c, r, f'=IFERROR(AVERAGEIFS({P},{AL},{(m+1)*10+j+1}),"")' if m < 12 else f'=IF(ISNUMBER(INDEX(MediaZonale,1,{j+1})),INDEX(MediaZonale,1,{j+1}),"")', "0.00", al="right")
            self.metti("E", r, f"=SUMPRODUCT({sel}*ISNUMBER({P}))", "#,##0", al="right"); self.metti("F", r, (f"=INDEX(MeseOre,{m+1})" if m < 12 else "=OreAnno") + f"-E{r}", "#,##0", al="right")
            k = f"SUMPRODUCT({sel}*ISNUMBER({P})*{I})"; self.metti("G", r, f'=IF({k}=0,"",SUMPRODUCT({sel}*{I},{P})/{k})', "0.00", al="right", nome="PesataImm" if m == 12 else None); self.r += 1
        self.bordo(ini, self.r - 1, 7)

    def fisco(self):
        self.titolo("10. Se cambiano accisa e IVA del gas", "Confronti sul risparmio del primo anno: non entrano nel VAN.")
        self.testa(["Caso", "Risparmio (€/anno)", "Differenza (€/anno)"]); ini = self.r
        for et, n in (("Calcolo in uso", "Risparmio"), ("Se il gas pagasse l'accisa per usi domestici", "RispDomestico"), ("Con l'altra IVA sul gas per l'elettricità", "RispAltraIVA")):
            self.metti("A", self.r, et); self.metti("B", self.r, "=" + n, "#,##0", al="right"); self.metti("C", self.r, f"=B{self.r}-Risparmio", "#,##0", al="right"); self.r += 1
        self.bordo(ini, self.r - 1, 3)

    # ================================================================== calcoli di appoggio
    def appoggio(self):
        self.r += 2; capo = self.r + 1; self.titolo("Calcoli di appoggio (non serve leggerli)")
        self.testa(["Mese", "Ore del mese"], 14); a = self.r
        for m in range(12): self.metti("A", self.r, MESI[m]); self.metti("B", self.r, f"=24*DAY(DATE(Anno,{m+2},0))", "0"); self.r += 1
        self.nome("MeseOre", f"$B${a}:$B${a+11}"); self.r += 1
        # --- anni dello scenario base
        self.testa(["Anno", "Flusso prima della rata", "Entrate capitalizzate", "Uscite scontate", "Benefici scontati", "Costi scontati", "Copertura del prestito", "Elettricità scontata", "Gas scontato"]); a = self.r
        for y in range(31):
            r = self.r; self.metti("A", r, y, "0", al="left"); F = f"INDEX(Flusso1,{y+1})"; q = f"INDEX(FlQuota,{y+1})"
            v = [f"={F}" + ("-Prestito" if y == 0 else f"+IF({y}<=N(FinAnni),Rata,0)"), f"=IF({y}<=Durata,MAX(0,{F})*(1+Tasso)^(Durata-{y}),0)", f"=IF({y}<=Durata,MAX(0,-{F})/(1+Tasso)^{y},0)"]
            if y:
                e, g, o = (f"(1+{n})^{y-1}" for n in ("CrescEl", "CrescGas", "CrescOM"))
                v += [f"=({q}*((C_ElPre-C_ElPost-R_Imm)*{e}+(GasPre-GasPost)*PGcaldUso*kEl*{g}+(C_AccPre-C_AccPost+(GasPre-GasPost)*AccGasThTot*kEl)*{o}+IF({y}<=AnniTEE,S_tee,0))+IF(AND({y}<=10,{y}<=Durata),DetrAnno,0))/(1+Tasso)^{y}",
                      f"=({q}*(C_Vent*{e}+C_GasCHPm*{g}+(C_GasCHPa+C_Man+C_Adem+C_Olio+C_Avv)*{o}+IF(AnnoEsercizio+{y-1}>=AnnoCO2,CO2anno,0))+INDEX(FlRev,{y+1})*CostoRev*{o})/(1+Tasso)^{y}",
                      f"=IF({y}<=N(FinAnni),B{r}/(1+N(FinTasso))^{y},0)", f"={q}*S_el*{e}/(1+Tasso)^{y}", f"={q}*S_gas*{g}/(1+Tasso)^{y}"]
            else: v += [0] * 5
            for j, x in enumerate(v): self.metti(LC(2 + j), r, x, "#,##0")
            self.r += 1
        for c, n in zip("BCDEFG", ("AnPrima", "AnEntr", "AnUsc", "AnBenefici", "AnCosti", "AnCopre")): self.nome(n, f"${c}${a}:${c}${a+30}")
        self.metti("A", self.r, "Totale, elettricità e gas"); self.metti("H", self.r, f"=SUM(H{a}:H{a+30})", "#,##0", nome="VAel"); self.metti("I", self.r, f"=SUM(I{a}:I{a+30})", "#,##0", nome="VAgas"); self.r += 2
        # --- fermi: quantità ridotte e flussi
        self.testa(["Fermi e guasti: quantità"] + [f"caso {i+1}" for i in range(5)], 14); b = self.r

        def accise(c):
            x = f"({c}{b}*ConsMeseDopo+(1-{c}{b})*ConsMesePrima)"
            return f"=SUMPRODUCT(({x}<=1200000)*(AccEl1*(({x}<200000)*{x}+({x}>=200000)*200000)+AccEl2*({x}>200000)*({x}-200000))+({x}>1200000)*(AccEl1*200000+AccElFisso))*kEl"
        voci = [("disponibilità", lambda c, z: f"=$B${z}"), ("ultimo anno", lambda c, z: f"=IF(ISNUMBER($C${z}),$C${z},999)"), ("certificati", lambda c, z: f'=IF(AND(CAR="Sì",RISP>0),ROUND(RISP*{c}{b}*TepCB*Kcoef,0),0)'),
                ("accisa elettrica dopo", lambda c, z: accise(c)), ("parte elettricità", lambda c, z: f"=S_el*{c}{b}"), ("parte gas", lambda c, z: f"=S_gas*{c}{b}"),
                ("parte accise ed esercizio", lambda c, z: f"=C_AccPre-{c}{b+3}+{c}{b}*((GasPre-GasPost)*AccGasThTot*kEl-C_GasCHPa-TotEel/1000*Manut*kEl-C_Olio-C_Avv)-ManutFissa*kEl-C_Adem"),
                ("certificati (€)", lambda c, z: f"={c}{b+2}*N(PrezzoTEE)"), ("CO₂ (€)", lambda c, z: f"=CO2anno*{c}{b}"), ("ore di marcia", lambda c, z: f"=TotOre*{c}{b}"), ("anni di vita", lambda c, z: f"=IF({c}{b+9}=0,999,VitaOre/{c}{b+9})")]
        for i, (et, f) in enumerate(voci):
            self.metti("A", self.r, et)
            for j, z in enumerate(self.casi): self.metti(LC(2 + j), self.r, f(LC(2 + j), z), "0.00" if i in (0, 10) else "#,##0")
            self.r += 1
        self.r += 1; self.testa(["Fermi e guasti: flussi (€)"] + [f"{t} {i+1}" for i in range(5) for t in ("flusso", "cumulato scontato")]); a = self.r
        for y in range(31):
            r = self.r; self.metti("A", r, y, "0", al="left")
            for j in range(5):
                c, F, U = LC(2 + j), LC(2 + 2 * j), LC(3 + 2 * j); Q = lambda k: f"${c}${b+k}"
                if y == 0: self.metti(F, r, "=-InvTot+Prestito", "#,##0"); self.metti(U, r, f"={F}{r}", "#,##0"); continue
                o = f"(1+CrescOM)^{y-1}"; fatte = lambda t: f"MAX(0,INT((MIN({t},{Q(10)})*{Q(9)}-0.001)/OreRev))"
                self.metti(F, r, f"=IF(AND({y}<=Durata,{y}<={Q(1)}),MAX(0,MIN(1,{Q(10)}-{y-1}))*({Q(4)}*(1+CrescEl)^{y-1}+{Q(5)}*(1+CrescGas)^{y-1}+{Q(6)}*{o}+IF({y}<=AnniTEE,{Q(7)},0)-IF(AnnoEsercizio+{y-1}>=AnnoCO2,{Q(8)},0))"
                                 f"-IF(OreRev<=0,0,({fatte(y)}-{fatte(y-1)})*CostoRev*{o})+IF({y}<=10,DetrAnno,0),0)-IF({y}<=N(FinAnni),Rata,0)", "#,##0")
                self.metti(U, r, f"={U}{r-1}+{F}{r}/(1+Tasso)^{y}", "#,##0")
            self.r += 1
        for j, z in enumerate(self.casi):
            c, U = LC(2 + j), LC(3 + 2 * j); A0, A1 = f"${U}${a}:${U}${a+29}", f"${U}${a+1}:${U}${a+30}"
            self.metti("D", z, f"={c}{b+4}+{c}{b+5}+{c}{b+6}+{c}{b+7}-IF(AnnoEsercizio>=AnnoCO2,{c}{b+8},0)", "#,##0", al="right", nome=f"FermoRisp_{j}"); self.metti("E", z, f"={U}{a+30}", "#,##0", al="right", nome=f"FermoVAN_{j}")
            self.metti("F", z, f'=IF({U}{a+30}<0,"non rientra",SUMPRODUCT(MAX(({A0}<0)*({A1}>=0)*($A${a}:$A${a+29}-{A0}/({A1}-{A0}+({A1}={A0}))))))', "0.0", al="right", nome=f"FermoPB_{j}")
        self.r += 1; self.catena()
        for r in range(capo + 1, self.r + 1): self.w.row_dimensions[r].outlineLevel = 1; self.w.row_dimensions[r].hidden = True

    # ---------------------------------------------------------------- la seconda valutazione
    def catena(self):
        """Copia della catena di calcolo per la valutazione opposta a quella in uso: nomi …_alt e colonne orarie di questo foglio."""
        nomi = [n for n, _, _ in K.SCALARI if n != "#"]; form = {n: f for n, _, f in K.SCALARI if n != "#"}; et = {n: e for n, e, _ in K.SCALARI}
        SIMBOLO = r"(?<![\w$!])([A-Za-z_][A-Za-z0-9_]*)(?![\w(!])"
        parole = lambda f: set(re.findall(SIMBOLO, re.sub(r'"[^"]*"', "", f)))
        radice = {"FattEl": "=IF(Correzioni=0,FattRealeEl,1)", "FattTh": "=IF(Correzioni=0,FattRealeTh,1)", "QuotaRec": "=IF(AND(Correzioni=0,TempMandata>=70),1-QuotaIntercooler,1)", "EtaCaldAcc": "=IF(Correzioni=0,EtaCaldaieCHP,EtaCaldaie)"}
        cop = "|".join(COPIE + ["AQ", "AR", "AT", "AU"])
        cambia = set(radice) | {"AccMesePost", "FlAtt1", "Flusso1", "FlCum1", "Rientro1", "CumSempl", "RientroS", "FlQuota", "FlRev"}
        while True:
            piu = {n for n in nomi if n not in cambia and (parole(form[n]) & cambia or re.search(rf"Piano!\$({cop})\$4", form[n]))}
            if not piu: break
            cambia |= piu
        serve, coda = set(), [x[0] for x in CONFRONTO] + "TotOre AnniVita S_el S_gas S_om S_tee CO2anno el_c1 el_c2 el_d1 el_d2 th_a1 th_a2 th_b1 th_b2 q_75 q_100 QuotaRec EtaCaldAcc".split()
        while coda:                              # solo gli antenati dei risultati mostrati
            n = coda.pop()
            if n in serve or n not in cambia: continue
            serve.add(n)
            if n in form and n not in radice: coda += list(parole(form[n]))
        P = self.pos = {c: LC(2 + i) for i, c in enumerate(COPIE)}
        z = lambda c: f"Analisi!${P[c]}${R0}:${P[c]}${R0+N-1}"

        def trad(f):
            f = f.replace(f"Piano!$AP${K.R0}:$AR${K.R1}", z("AP")).replace(f"Piano!$AS${K.R0}:$AU${K.R1}", z("AS")).replace(f"{K.col('AS')}+{K.col('AT')}+{K.col('AU')}", z("AS"))
            f = re.sub(rf"Piano!\$({'|'.join(COPIE)})\$4:\$\1\$8787", lambda m: z(m.group(1)), f)
            return "".join(p if p.startswith('"') else re.sub(SIMBOLO, lambda m: m.group(1) + "_alt" if m.group(1) in cambia else m.group(1), p) for p in re.split(r'("[^"]*")', f))
        self.trad = trad
        self.testa(["Valutazione opposta a quella in uso", "Valore", "Codice"], 14)
        for n in [x for x in nomi if x in serve]:
            self.metti("A", self.r, et[n], nota=True); self.metti("B", self.r, radice.get(n) or trad(form[n]), "#,##0.00##", al="right"); self.metti("C", self.r, n + "_alt", nota=True); self.nome(n + "_alt", f"$B${self.r}"); self.r += 1
        self.r += 1; self.testa(["Mese", "Consumo dopo (kWh)", "Accisa dopo (€)"]); a = self.r
        for m in range(12):
            r = self.r; self.metti("A", r, MESI[m]); S = lambda c: f"SUMIF({AJ},{m+1},{z(c)})"
            self.metti("B", r, f"=INDEX(ConsMesePrima,{m+1})-{S('BV')}+{S('BC')}/RappDissip", "#,##0"); self.metti("C", r, self.L.accisa(f"B{r}"), "#,##0"); self.r += 1
        self.nome("AccMesePost_alt", f"$C${a}:$C${a+11}"); self.r += 1
        self.testa(["Anno", "Quota di vita", "Revisioni", "Flusso", "Attualizzato", "Cumulato", "Rientro", "Cumulato semplice", "Rientro semplice"]); a = self.r
        for y in range(31):
            r = self.r; self.metti("A", r, y, "0", al="left"); fatte = lambda t: f"MAX(0,INT((MIN({t},AnniVita_alt)*TotOre_alt-0.001)/OreRev))"
            if y == 0: v = [0, 0, "=-InvTot+Prestito", f"=D{r}", f"=E{r}", '=""', f"=D{r}", '=""']
            else: v = [f"=IF({y}<=Durata,MAX(0,MIN(1,AnniVita_alt-{y-1})),0)", f"=IF(OR({y}>Durata,OreRev<=0),0,{fatte(y)}-{fatte(y-1)})", trad(self.L.flusso(str(y), f"B{r}", f"C{r}", "")), f"=D{r}/(1+Tasso)^{y}", f"=F{r-1}+E{r}",
                       f'=IF(AND(F{r-1}<0,F{r}>=0),{y-1}-F{r-1}/(F{r}-F{r-1}),"")', f"=H{r-1}+D{r}", f'=IF(AND(H{r-1}<0,H{r}>=0),{y-1}-H{r-1}/(H{r}-H{r-1}),"")']
            for j, x in enumerate(v): self.metti(LC(2 + j), r, x, "0.00" if j in (0, 5, 7) else "#,##0")
            self.r += 1
        for n, c in (("FlQuota", "B"), ("FlRev", "C"), ("Flusso1", "D"), ("FlAtt1", "E"), ("FlCum1", "F"), ("Rientro1", "G"), ("CumSempl", "H"), ("RientroS", "I")): self.nome(n + "_alt", f"${c}${a}:${c}${a+30}")
        assert self.r < R0 - 5, self.r

    def ore(self):
        w = self.w; f = self.L.f; P = self.pos
        for i in range(1, len(COPIE) + 2): x = w.cell(R0 - 3, i); x.fill = f.RIEMPI[f.TITOLO]; x.font = f.font(bold=True, color="FFFFFF")
        w.cell(R0 - 3, 1, "Simulazione oraria della valutazione opposta a quella in uso (si calcola all'apertura)")
        nomi = {**{c: v[0] for c, v in K.NUOVE.items()}, "AV": "El. prodotta", "BB": "Combustibile", "AW": "Calore prod.", "BE": "Carico", "AZ": "Freddo ass.", "BA": "Recupero b.t.", "BC": "Dissipato", "BD": "Residuo rete", "AP": "Autoconsumo", "AS": "Immissione"}
        w.cell(R0 - 1, 1, "N. ora").font = f.font(size=9, bold=True)
        for c in COPIE: x = w[f"{P[c]}{R0-1}"]; x.value = nomi[c]; x.font = f.font(size=9, bold=True)
        form = dict(K.ORARIE); d = R0 - K.R0

        def trad(t):
            t = re.sub(r"(?<![\w!])\$([A-Z]{1,2})\$(\d+)", r"Piano!$\1$\2", t)
            t = re.sub(r"\$?\b([A-Z]{2})\{(r|p)\}", lambda m: f"{P[m.group(1)]}{{{'q' if m.group(2) == 'r' else 'o'}}}" if m.group(1) in P else f"Piano!${m.group(1)}{{{m.group(2)}}}", t)
            return self.trad(t)
        a = w.cell(R0, 1); a.font = f.font(size=8, color="7F7F7F"); sa = a._style; b = w.cell(R0, 2); b.font = f.font(size=9); b.number_format = "#,##0.00"; sb = b._style
        prima = {c: trad(v.replace("BE4", "BE{r}")) for c, v in K.PRIMA_RIGA.items()}; tutte = {c: trad(DIVERSE.get(c, form[c])) for c in COPIE}
        for i in range(N):
            q = R0 + i; x = w.cell(q, 1, i + 1); x._style = copy(sa)
            for j, c in enumerate(COPIE): x = w.cell(q, 2 + j, (prima[c] if i == 0 and c in prima else tutte[c]).format(r=q - d, p=q - d - 1, q=q, o=q - 1)); x._style = copy(sb)
            w.row_dimensions[q].outlineLevel = 1; w.row_dimensions[q].hidden = True


# nome, etichetta, unità, formato, in migliaia
CONFRONTO = [
    ("OreEq", "Ore equivalenti a piena potenza", "h", "#,##0", 0), ("TotEel", "Elettricità prodotta", "MWh", "#,##0", 1), ("TotUtile", "Calore utile", "MWh", "#,##0", 1), ("TotDissip", "Calore dissipato", "MWh", "#,##0", 1),
    ("TotGasCHP", "Gas del cogeneratore", "Sm³", "#,##0", 0), ("GasPost", "Gas delle caldaie", "Sm³", "#,##0", 0), ("EtaGlob", "Rendimento globale", "", "0.0%", 0), ("PES", "PES", "", "0.0%", 0), ("CAR", "Alto rendimento (CAR)", "", None, 0),
    ("CB", "Certificati bianchi", "TEE/anno", "#,##0", 0), ("Risparmio", "Risparmio del primo anno", "€/anno", "#,##0", 0), ("VAN", "VAN, scenario base", "€", "#,##0", 0), ("TIR", "TIR, scenario base", "", "0.0%", 0),
    ("PBsempl", "Tempo di ritorno semplice", "anni", "0.0", 0), ("PBatt", "Tempo di ritorno attualizzato", "anni", "0.0", 0), ("CO2Risparmiata", "Variazione di CO₂ (negativa = risparmio)", "t/anno", "#,##0", 0),
    ("TepRisparmiati", "Variazione di energia primaria", "tep/anno", "#,##0", 0),
]
