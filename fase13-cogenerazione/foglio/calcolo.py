"""calcolo.py – formule del foglio CHP_autoconsumo.

Contiene solo testo di formule (nessun dato):
  SCALARI   catena di calcolo con nomi definiti , scritta nel foglio «auto» da AH in poi;
  PIANO     formule nuove delle celle del foglio originale (stessa posizione), con il numero dell'errore corretto;
  ORARIE    colonne orarie (righe 4–8787) del foglio «Piano»;
  GIORNI    colonne giornaliere (righe 4–369).
I segnaposto {r}, {p} valgono riga e riga precedente; {id} è l'indirizzo in Dati della voce con quel codice.
"""
R0, R1, RG = 4, 8787, 369            # prima riga, ultima riga oraria, ultima riga giornaliera
N_ORE, N_GIORNI = 8784, 366


def col(c):
    """Colonna oraria assoluta del foglio Piano."""
    return f"Piano!${c}${R0}:${c}${R1}"


# ------------------------------------------------------------------ catena di calcolo (nome, etichetta, formula)
SCALARI = [
    ("#", "Calendario", None),
    ("DataInizio", "Primo giorno dell'anno", "=DATE(Anno,1,1)"),
    ("Bisestile", "Anno bisestile (1 = sì)", "=IF(DATE(Anno,12,31)-DATE(Anno,1,1)=365,1,0)"),
    ("OreAnno", "Ore dell'anno", "=8760+24*Bisestile"),
    ("pq_a", "Pasqua (algoritmo di Meeus): a", "=MOD(Anno,19)"),
    ("pq_b", "b", "=INT(Anno/100)"),
    ("pq_c", "c", "=MOD(Anno,100)"),
    ("pq_g", "g", "=INT((pq_b-INT((pq_b+8)/25)+1)/3)"),
    ("pq_h", "h", "=MOD(19*pq_a+pq_b-INT(pq_b/4)-pq_g+15,30)"),
    ("pq_l", "l", "=MOD(32+2*MOD(pq_b,4)+2*INT(pq_c/4)-pq_h-MOD(pq_c,4),7)"),
    ("pq_m", "m", "=INT((pq_a+11*pq_h+22*pq_l)/451)"),
    ("Pasqua", "Domenica di Pasqua", "=DATE(Anno,INT((pq_h+pq_l-7*pq_m+114)/31),MOD(pq_h+pq_l-7*pq_m+114,31)+1)"),
    ("#", "Modello in uso", None),
    ("RegimeN", "Numero del regime in uso", "=MATCH(RegimeScelto,ElencoRegimi,0)"),
    ("RigaMod", "Riga del modello nel database", "=MATCH(ModelloScelto,ElencoModelli,0)"),
    ("PelBase", "Potenza elettrica di catalogo (kWe)", "=INDEX(DB_kWe,RigaMod)"),
    ("Pel_n", "Potenza elettrica in uso (kWe)", "=PelBase*Scala"),
    ("Correzioni", "Correzioni prudenti accese (quante)", '=IF(UsaRendReali="Sì",1,0)+IF(UsaMonostadio="Sì",1,0)+IF(UsaCaldaieCHP="Sì",1,0)'),
    ("FattEl", "Fattore sul rendimento elettrico", '=IF(UsaRendReali="Sì",FattRealeEl,1)'),
    ("FattTh", "Fattore sul rendimento termico", '=IF(UsaRendReali="Sì",FattRealeTh,1)'),
    ("QuotaRec", "Quota del calore recuperabile (intercooler)", '=IF(AND(UsaMonostadio="Sì",TempMandata>=70),1-QuotaIntercooler,1)'),
    ("EtaCaldAcc", "Rendimento delle caldaie con il cogeneratore acceso", '=IF(UsaCaldaieCHP="Sì",EtaCaldaieCHP,EtaCaldaie)'),
    ("EtaEl50", "Rendimento elettrico al 50 %", "=INDEX(DB_el50,RigaMod)*FattEl"),
    ("EtaEl75", "Rendimento elettrico al 75 %", "=INDEX(DB_el75,RigaMod)*FattEl"),
    ("EtaEl100", "Rendimento elettrico al 100 %", "=INDEX(DB_el100,RigaMod)*FattEl"),
    ("EtaTh50", "Rendimento termico al 50 %", "=INDEX(DB_th50,RigaMod)*FattTh"),
    ("EtaTh75", "Rendimento termico al 75 %", "=INDEX(DB_th75,RigaMod)*FattTh"),
    ("EtaTh100", "Rendimento termico al 100 %", "=INDEX(DB_th100,RigaMod)*FattTh"),
    ("Pth_n", "Potenza termica in uso (kWt)", "=Pel_n*EtaTh100/EtaEl100"),
    ("comb_100", "Combustibile a pieno carico (kW sul PCI)", "=Pel_n/EtaEl100"),
    ("xmin", "Minimo tecnico (quota della potenza)", "=INDEX(DB_min,RigaMod)"),
    ("CostoKWe", "Costo specifico (€/kWe)", "=INDEX(DB_eurkwe,RigaMod)"),
    ("Manut", "Manutenzione in uso (€/MWhe)", "=IF(ISNUMBER(ManutOverride),ManutOverride,INDEX(DB_manut,RigaMod))"),
    ("OreRev", "Ore tra due revisioni", "=INDEX(DB_orerev,RigaMod)"),
    ("Investimento", "Investimento senza IVA (€)", '=IF(AND(MetodoInvest="importo a mano",ISNUMBER(InvestOverride)),InvestOverride*Scala^EspScala,CostoKWe*Pel_n)'),
    ("Cmacchina", "Rapporto energia/calore C = Pel/Pth", "=Pel_n/Pth_n"),
    ("el_d1", "η el., carico < 75 %: pendenza", "=(EtaEl75-EtaEl50)/0.25"),
    ("el_c1", "η el., carico < 75 %: intercetta", "=EtaEl50-el_d1*0.5"),
    ("el_d2", "η el., carico ≥ 75 %: pendenza", "=(EtaEl100-EtaEl75)/0.25"),
    ("el_c2", "η el., carico ≥ 75 %: intercetta", "=EtaEl75-el_d2*0.75"),
    ("th_b1", "η term., carico < 75 %: pendenza", "=(EtaTh75-EtaTh50)/0.25"),
    ("th_a1", "η term., carico < 75 %: intercetta", "=EtaTh50-th_b1*0.5"),
    ("th_b2", "η term., carico ≥ 75 %: pendenza", "=(EtaTh100-EtaTh75)/0.25"),
    ("th_a2", "η term., carico ≥ 75 %: intercetta", "=EtaTh75-th_b2*0.75"),
    ("q_75", "Calore/potenza elettrica nominale al 75 %", "=0.75*EtaTh75/EtaEl75"),
    ("q_100", "Calore/potenza elettrica nominale al 100 %", "=EtaTh100/EtaEl100"),
    ("#", "Costanti economiche", None),
    ("kEl", "Moltiplicatore IVA ordinaria", '=IF(IVAdet="Sì",1,1+IVAord)'),
    ("kR", "Moltiplicatore IVA sul gas per l'elettricità", '=IF(IVAdet="Sì",1,1+IF(IVAgasCHP="22 % (ordinaria)",IVAord,IVArid))'),
    ("AccGasElEff", "Accisa sul gas per l'elettricità (€/Sm³)", "=AccGasEl*QuotaAutoprod"),
    ("AccGasThTot", "Accisa sul gas per il calore (€/Sm³)", "=AccGasTh+AddizReg"),
    ("CCal", "Costo del calore da caldaia (€/kWh)", "=(PGcaldUso+AccGasThTot)*kEl/(EtaCaldaie*PCI)"),
    ("COM", "Manutenzione e olio (€/kWh elettrico)", "=(Manut/1000+OlioKg*OlioPrezzo/1000)*kEl"),
    ("cGasPieno", "Gas con accisa per uso termico e IVA ordinaria (€/Sm³)", "=(PGchpUso+AccGasThTot)*kEl"),
    ("ScontoGas", "Sconto di accisa e IVA sul gas per l'elettricità (€/Sm³)", "=cGasPieno-(PGchpUso+AccGasElEff)*kR"),
    ("CO2rete", "Emissioni della rete (kg CO₂/kWh)", "=INDEX(FattoriCO2,MATCH(SelCO2,ElencoCO2,0))"),
    ("TepGas", "Energia primaria del gas (tep/1.000 Sm³)", "=PCI*1000/11630"),
    ("#", "Totali dell'anno (kWh, h)", None),
    ("TotCaricoEl", "Carico elettrico", f"=SUM({col('AO')})"),
    ("TotCaricoTh", "Carico termico", f"=SUM({col('AC')})"),
    ("TotEel", "Elettricità prodotta", f"=SUM({col('AV')})"),
    ("TotAuto", "Autoconsumo", f"=SUM(Piano!$AP${R0}:$AR${R1})"),
    ("TotImm", "Immissione", f"=SUM(Piano!$AS${R0}:$AU${R1})"),
    ("TotPrel", "Prelievo residuo dalla rete", f"=SUM({col('BD')})"),
    ("TotPth", "Calore prodotto", f"=SUM({col('AW')})"),
    ("TotUtile", "Calore utile (utenze, accumulo, assorbitore)", f"=SUM({col('CA')})"),
    ("TotDissip", "Calore dissipato", f"=SUM({col('BC')})"),
    ("TotCaldaie", "Calore delle caldaie", f"=SUM({col('CB')})"),
    ("TotCaldOn", "di cui con il cogeneratore acceso", f"=SUMIF({col('CD')},1,{col('CB')})"),
    ("TotFreddo", "Freddo dell'assorbitore", f"=SUM({col('AZ')})"),
    ("TotComb", "Combustibile del cogeneratore", f"=SUM({col('BB')})"),
    ("TotOre", "Ore di funzionamento", f"=SUM({col('CD')})"),
    ("TotAvvii", "Avviamenti", f"=SUM({col('CC')})"),
    ("TotGasCHP", "Gas del cogeneratore (Sm³)", "=TotComb/PCI"),
    ("OreEq", "Ore equivalenti a pieno carico", "=TotEel/Pel_n"),
    ("MaxCaldaie", "Massima richiesta alle caldaie (kW)", f"=MAX({col('CB')})"),
    ("#", "Quota CHP, PES e certificati bianchi (DM 4/8/2011, Reg. 2015/2402, DM 5/9/2011)", None),
    ("E_tot", "Elettricità E (MWh)", "=TotEel/1000"),
    ("H_tot", "Calore utile H (MWh)", "=TotUtile/1000"),
    ("F_tot", "Combustibile F (MWh)", "=TotComb/1000"),
    ("EtaGlob", "Rendimento globale (E + H) / F", "=IF(F_tot=0,0,(E_tot+H_tot)/F_tot)"),
    ("C_usato", "Rapporto energia/calore C usato", '=IF(MetodoC="di base",Cdefault,Cmacchina)'),
    ("H_CHP", "H CHP (MWh)", "=H_tot"),
    ("E_CHP", "E CHP (MWh)", "=IF(EtaGlob>=SogliaRendGlob,E_tot,MIN(H_CHP*C_usato,E_tot))"),
    ("E_nonCHP", "E non CHP (MWh)", "=E_tot-E_CHP"),
    ("F_nonCHP", "F non CHP (MWh)", "=IF(E_tot=0,0,E_nonCHP/(E_tot/F_tot))"),
    ("F_CHP", "F CHP (MWh)", "=F_tot-F_nonCHP"),
    ("AnnoRif", "Anno dei rendimenti di riferimento (regola dei 10 anni)", "=MAX(AnnoCostruzione,AnnoEsercizio-10)"),
    ("RefE0", "Rif. elettrico, prima delle correzioni", "=INDEX(RefElVal,MATCH(AnnoRif,RefElAnni,1))"),
    ("CorrCl", "Correzione climatica (punti %)", "=INDEX(CorrClima,MATCH(ZonaClima,ZoneClima,0))"),
    ("RefE1", "Rif. elettrico corretto per il clima", "=RefE0+CorrCl/100"),
    ("QuotaImm", "Quota immessa della produzione", "=IF(TotEel=0,0,TotImm/TotEel)"),
    ("FPerdUE", "Fattore di perdita di rete (PES)", "=INDEX(PerdUEimm,MATCH(Tensione,ElencoTensioni,0))*QuotaImm+INDEX(PerdUEaut,MATCH(Tensione,ElencoTensioni,0))*(1-QuotaImm)"),
    ("RefE", "Rif. elettrico corretto", "=RefE1*FPerdUE"),
    ("RefH", "Rif. termico", '=INDEX(RefThVal,MATCH(AnnoRif,RefThAnni,1),IF(TipoRecupero="Acqua calda",1,IF(TipoRecupero="Vapore",2,3)))'),
    ("CHPEeta", "Rendimento elettrico CHP", "=IF(F_CHP=0,0,E_CHP/F_CHP)"),
    ("CHPHeta", "Rendimento termico CHP", "=IF(F_CHP=0,0,H_CHP/F_CHP)"),
    ("PES", "PES", "=IF(F_CHP=0,0,1-1/(CHPHeta/RefH+CHPEeta/RefE))"),
    ("SogliaPES", "Soglia PES per la taglia", "=IF(Pel_n<SogliaPiccolaKW,SogliaPESpiccola,SogliaPESgrande)"),
    ("CAR", "Alto rendimento (CAR)", '=IF(IF(Pel_n<SogliaPiccolaKW,PES>SogliaPESpiccola,PES>=SogliaPESgrande),"Sì","No")'),
    ("CO2spec", "Emissioni per kWh cogenerato (g/kWh)", "=IF(E_CHP+H_CHP=0,0,F_CHP/PCI*CO2gas*1000/(E_CHP+H_CHP))"),
    ("RigaDM", "Riga delle perdite del DM 2011", "=INDEX(MappaDM,MATCH(Tensione,ElencoTensioni,0))"),
    ("FPerdCB", "Fattore di perdita di rete (certificati)", '=IF(TabPerditeCB="DM 4/8/2011 all. VII",INDEX(PerdDMimm,RigaDM)*QuotaImm+INDEX(PerdDMaut,RigaDM)*(1-QuotaImm),FPerdUE)'),
    ("EtaERifC", "Rif. elettrico per i certificati", "=EtaERif*FPerdCB"),
    ("EtaTRif", "Rif. termico per i certificati", '=IF(TipoRecupero="Uso diretto gas di scarico",EtaTRifFumi,EtaTRifAcqua)'),
    ("RISP", "RISP (MWh)", "=E_CHP/EtaERifC+H_CHP/EtaTRif-F_CHP"),
    ("Kcoef", "Coefficiente K", '=IF(MetodoK="unico",INDEX(K_val,MATCH(Pel_n/1000,K_da,1)),SUMPRODUCT((Pel_n/1000>K_da)*((Pel_n/1000<K_a)*Pel_n/1000+(Pel_n/1000>=K_a)*K_a-K_da)*K_val)/(Pel_n/1000))'),
    ("CB", "Certificati bianchi dell'anno", '=IF(AND(CAR="Sì",RISP>0),ROUND(RISP*TepCB*Kcoef,0),0)'),
    ("ValoreTEE", "Valore dei certificati (€)", "=CB*PrezzoTEE"),
    ("#", "Bilancio economico del primo anno (€, IVA compresa se non detraibile)", None),
    ("GasPre", "Gas delle caldaie prima (Sm³)", "=TotCaricoTh/(EtaCaldaie*PCI)"),
    ("GasPost", "Gas delle caldaie dopo (Sm³)", "=((TotCaldaie-TotCaldOn)/EtaCaldaie+TotCaldOn/EtaCaldAcc)/PCI"),
    ("GasCHP", "Gas del cogeneratore (Sm³)", "=TotGasCHP"),
    ("GasCHPel", "di cui per l'elettricità (Sm³)", "=MIN(GasCHP,SC*TotEel)"),
    ("C_ElPre", "Prima: elettricità", f"=SUMPRODUCT({col('AO')},{col('BN')})*kEl"),
    ("C_AccPre", "Prima: accisa elettrica", "=SUM(AccMesePre)"),
    ("C_GasPre", "Prima: gas delle caldaie", "=GasPre*(PGcaldUso+AccGasThTot)*kEl"),
    ("C_Pre", "Totale prima", "=C_ElPre+C_AccPre+C_GasPre"),
    ("C_ElPost", "Dopo: elettricità prelevata", f"=SUMPRODUCT({col('BD')},{col('BN')})*kEl"),
    ("C_AccPost", "Dopo: accisa elettrica", "=SUM(AccMesePost)"),
    ("C_GasPost", "Dopo: gas delle caldaie", "=GasPost*(PGcaldUso+AccGasThTot)*kEl"),
    ("C_GasCHPm", "Dopo: gas del cogeneratore, materia e rete", "=GasCHPel*PGchpUso*kR+(GasCHP-GasCHPel)*PGchpUso*kEl"),
    ("C_GasCHPa", "Dopo: gas del cogeneratore, accise", "=GasCHPel*AccGasElEff*kR+(GasCHP-GasCHPel)*AccGasThTot*kEl"),
    ("C_Man", "Dopo: manutenzione", "=(TotEel/1000*Manut+ManutFissa)*kEl"),
    ("C_Olio", "Dopo: olio", "=TotEel/1000*OlioKg*OlioPrezzo*kEl"),
    ("C_Avv", "Dopo: avviamenti", "=TotAvvii*CostoAvv*kEl"),
    ("C_Vent", "Dopo: ventilatori dei dissipatori", f"=SUMPRODUCT({col('BC')},{col('BN')})/RappDissip*kEl"),
    ("C_Adem", "Dopo: officina elettrica, pratiche, presidio", "=(SUM(CostoOfficina)+SUM(CostoPresidio))*kEl"),
    ("CO2anno", "Costo annuo della CO₂ sul gas in più (€)", "=(GasPost+GasCHP-GasPre)*CO2gas/1000*N(PrezzoCO2)*kEl"),
    ("C_CO2", "Dopo: costo della CO₂ nel primo anno", "=IF(AnnoEsercizio>=AnnoCO2,CO2anno,0)"),
    ("R_Imm", "Ricavi dall'energia immessa (negativi)", f"=-SUMPRODUCT({col('AS')}+{col('AT')}+{col('AU')},{col('BO')})"),
    ("R_TEE", "Ricavi dai certificati (negativi)", "=-ValoreTEE"),
    ("C_Post", "Totale dopo", "=SUM(C_ElPost,C_AccPost,C_GasPost,C_GasCHPm,C_GasCHPa,C_Man,C_Olio,C_Avv,C_Vent,C_Adem,C_CO2,R_Imm,R_TEE)"),
    ("Risparmio", "Risparmio annuo (positivo = guadagno)", "=C_Pre-C_Post"),
    ("S_el", "Parte che cresce con l'elettricità", "=C_ElPre-C_ElPost-C_Vent-R_Imm"),
    ("S_gas", "Parte che cresce con il gas (materia)", "=(GasPre-GasPost)*PGcaldUso*kEl-C_GasCHPm"),
    ("S_om", "Accise, manutenzione, olio, avviamenti", "=C_AccPre-C_AccPost+(GasPre-GasPost)*AccGasThTot*kEl-C_GasCHPa-C_Man-C_Adem-C_Olio-C_Avv"),
    ("S_tee", "Certificati bianchi", "=-R_TEE"),
    ("InvAggiunto", "Connessione, pratiche, misuratori, caldaia di riserva (€, senza IVA)", "=SUM(InvConnessione)+SUM(InvPratiche)+SUM(InvMisuratori)+SUM(CostoRiserva)"),
    ("InvTot", "Investimento (€)", "=(Investimento+InvAggiunto)*kEl"),
    ("CostoRev", "Costo di una revisione (€)", "=RevPerc*Investimento*kEl"),
    ("DetrAnno", "Rata annua della detrazione, anni 1–10 (€)", "=N(QuotaDetrazione)*MIN(InvTot,100000)/10"),
    ("Prestito", "Finanziamento (€)", "=IF(N(FinAnni)>=1,N(FinQuota)*InvTot,0)"),
    ("Rata", "Rata annua del finanziamento (€)", "=IF(Prestito=0,0,IF(N(FinTasso)=0,Prestito/FinAnni,Prestito*FinTasso/(1-(1+FinTasso)^-FinAnni)))"),
    ("AnniVita", "Anni di vita utile", "=IF(TotOre=0,999,VitaOre/TotOre)"),
    ("RispDomestico", "Risparmio se il gas fosse a uso domestico (€)",
     "=Risparmio+(SUMPRODUCT((GasPre>DomDa)*(((GasPre<DomA)*GasPre+(GasPre>=DomA)*DomA)-DomDa)*DomAliq)"
     "-SUMPRODUCT(((GasPost+GasCHP-GasCHPel)>DomDa)*((((GasPost+GasCHP-GasCHPel)<DomA)*(GasPost+GasCHP-GasCHPel)+((GasPost+GasCHP-GasCHPel)>=DomA)*DomA)-DomDa)*DomAliq))*kEl"
     "-(GasPre-(GasPost+GasCHP-GasCHPel))*AccGasTh*kEl"),
    ("RispAltraIVA", "Risparmio con l'altra aliquota IVA sul gas (€)",
     '=Risparmio+IF(IVAdet="Sì",0,GasCHPel*(PGchpUso+AccGasElEff)*(IVAord-IVArid))*IF(IVAgasCHP="22 % (ordinaria)",1,-1)'),
    ("#", "Indicatori della valutazione", None),
    ("VAN", "VAN, scenario base (€)", "=SUM(FlAtt1)"),
    ("VAN_2", "VAN, scenario prudente (€)", "=SUM(FlAtt2)"),
    ("VAN_3", "VAN, scenario favorevole (€)", "=SUM(FlAtt3)"),
    ("VAN_4", "VAN, scenario a scelta (€)", "=SUM(FlAtt4)"),
    ("TIR", "TIR, scenario base", '=IFERROR(IRR(Flusso1),IFERROR(IRR(Flusso1,-0.1),IFERROR(IRR(Flusso1,-0.3),IFERROR(IRR(Flusso1,-0.6),"non calcolabile"))))'),
    ("TIR_2", "TIR, scenario prudente", '=IFERROR(IRR(Flusso2),IFERROR(IRR(Flusso2,-0.1),IFERROR(IRR(Flusso2,-0.3),IFERROR(IRR(Flusso2,-0.6),"non calcolabile"))))'),
    ("TIR_3", "TIR, scenario favorevole", '=IFERROR(IRR(Flusso3),IFERROR(IRR(Flusso3,-0.1),IFERROR(IRR(Flusso3,-0.3),IFERROR(IRR(Flusso3,-0.6),"non calcolabile"))))'),
    ("TIR_4", "TIR, scenario a scelta", '=IFERROR(IRR(Flusso4),IFERROR(IRR(Flusso4,-0.1),IFERROR(IRR(Flusso4,-0.3),IFERROR(IRR(Flusso4,-0.6),"non calcolabile"))))'),
    ("PBatt", "Ritorno attualizzato, base (anni)", '=IF(INDEX(FlCum1,31)<0,"non rientra",MAX(Rientro1))'),
    ("PBatt_2", "Ritorno attualizzato, prudente (anni)", '=IF(INDEX(FlCum2,31)<0,"non rientra",MAX(Rientro2))'),
    ("PBatt_3", "Ritorno attualizzato, favorevole (anni)", '=IF(INDEX(FlCum3,31)<0,"non rientra",MAX(Rientro3))'),
    ("PBatt_4", "Ritorno attualizzato, a scelta (anni)", '=IF(INDEX(FlCum4,31)<0,"non rientra",MAX(Rientro4))'),
    ("PBsempl", "Ritorno semplice, base (anni)", '=IF(INDEX(CumSempl,31)<0,"non rientra",MAX(RientroS))'),
    ("InvSuRisp", "Investimento / risparmio del primo anno (anni)", '=IF(Risparmio<=0,"non rientra",InvTot/Risparmio)'),
    ("LCOE", "Costo livellato dell'elettricità, al netto del calore (€/MWh)",
     '=IF(SUM(EnAtt)=0,"",(InvTot+SUMPRODUCT(FlQuota,((C_GasCHPm-(GasPre-GasPost)*PGcaldUso*kEl)*(1+CrescGas)^(FlAnno-1)'
     '+(C_GasCHPa+C_Man+C_Adem+C_Olio+C_Avv-(GasPre-GasPost)*AccGasThTot*kEl)*(1+CrescOM)^(FlAnno-1)+C_Vent*(1+CrescEl)^(FlAnno-1)+(AnnoEsercizio+FlAnno-1>=AnnoCO2)*CO2anno)/(1+Tasso)^FlAnno)'
     '+SUMPRODUCT(FlRev,CostoRev*(1+CrescOM)^(FlAnno-1)/(1+Tasso)^FlAnno))/SUM(EnAtt))'),
    ("ValoreElMedio", "Valore medio dell'elettricità prodotta (€/MWh)", '=IF(TotEel=0,"",(C_ElPre-C_ElPost-R_Imm)/TotEel*1000)'),
    ("SparkSpread", "Margine medio elettricità – gas (€/MWh)", '=IF(TotEel=0,"",ValoreElMedio-(C_GasCHPm+C_GasCHPa)/TotEel*1000)'),
    ("#", "Energia primaria ed emissioni", None),
    ("ElVent", "Elettricità dei ventilatori (kWh)", "=TotDissip/RappDissip"),
    ("CredImm", "Energia immessa contata come evitata (kWh)", '=IF(CreditoImm="Sì",TotImm,0)'),
    ("TepPre", "Energia primaria prima (tep)", "=GasPre*TepGas/1000+TotCaricoEl/1000*TepEl"),
    ("TepPost", "Energia primaria dopo (tep)", "=(GasPost+GasCHP)*TepGas/1000+(TotPrel+ElVent-CredImm)/1000*TepEl"),
    ("TepRisparmiati", "Variazione di energia primaria (tep, negativa = risparmio)", "=TepPost-TepPre"),
    ("CO2Pre", "Emissioni prima (t)", "=GasPre*CO2gas/1000+TotCaricoEl*CO2rete/1000"),
    ("CO2Post", "Emissioni dopo (t)", "=(GasPost+GasCHP)*CO2gas/1000+(TotPrel+ElVent-CredImm)*CO2rete/1000"),
    ("CO2Risparmiata", "Variazione di CO₂ (t, negativa = risparmio)", "=CO2Post-CO2Pre"),
    ("CO2A", "Variazione dovuta al gas (t)", "=(GasPost+GasCHP-GasPre)*CO2gas/1000"),
    ("CO2B", "Variazione dell'elettricità di rete (MWh)", "=(TotPrel+ElVent-CredImm-TotCaricoEl)/1000"),
    ("CO2conMedio", "Variazione con il fattore medio dei consumi (t)", "=CO2A+CO2B*INDEX(FattoriCO2,1)"),
    ("CO2conTermo", "Variazione con il fattore termoelettrico (t)", "=CO2A+CO2B*INDEX(FattoriCO2,2)"),
    ("CO2conGas", "Variazione con il fattore delle centrali a gas (t)", "=CO2A+CO2B*INDEX(FattoriCO2,3)"),
    ("CO2pareggio", "Fattore di rete di pareggio (kg/kWh)", '=IF(CO2B=0,"",-CO2A/CO2B)'),
    ("#", "Appoggio al foglio Piano", None),
    ("TensMTBT", "MT o BT per i parametri della delibera 42/02 (storici)", '=IF(RigaDM<=4,"MT","BT")'),
]

# ------------------------------------------------------------------ colonne orarie di Piano
# (colonna, formula, intestazioni righe 1-3 solo per le nuove, formato)


def _eta(x): return f"IF({x}<0.75,el_c1+el_d1*{x},el_c2+el_d2*{x})"


def _margine(x, F):
    """Guadagno dell'ora al carico x, con combustibile F (kWh), rispetto a tutto spento (€)."""
    return (f"MIN({x}*Pel_n,AO{{r}})*BN{{r}}*kEl+MAX({x}*Pel_n-AO{{r}},0)*BO{{r}}"
            f"+(AC{{r}}-(AC{{r}}-MIN(AC{{r}},{F}*IF({x}<0.75,th_a1+th_b1*{x},th_a2+th_b2*{x})*QuotaRec))*EtaCaldaie/EtaCaldAcc)*CCal"
            f"-{F}/PCI*cGasPieno+MIN({F}/PCI,SC*{x}*Pel_n)*ScontoGas-{x}*Pel_n*COM")


ORARIE = [
    ("AF", "=DataInizio+INT((AI{r}-1)/24)"),
    ("AJ", "=IF(BG{r}=1,MONTH(AF{r}),0)"),
    ("AK", "=IF(OR(BK{r}=3,AG{r}<7,AG{r}>22),3,IF(BK{r}=2,2,IF(AND(AG{r}>7,AG{r}<19),1,2)))"),
    ("AL", "=AJ{r}*10+AK{r}"),
    ("AM", '=IF(ISNUMBER({ElMis}),{ElMis},"")'),
    ("AN", '=IF(ISNUMBER({ReattivaMis}),{ReattivaMis},"")'),
    ("AB", '=IF(ISNUMBER({GasOrarioMis}),{GasOrarioMis},"")'),
    ("AX", '=IF(ISNUMBER({FrigoMis}),{FrigoMis},"")'),
    ("AC", '=IF(BG{r}=0,0,IF(AB{r}="",INDEX($CF$4:$CF$369,INT((AI{r}-1)/24)+1)*INDEX(ProfThUso,AG{r}+1,BK{r}),AB{r})*$E$31*$L$29*$S$2)'),
    ("AO", '=IF(BG{r}=0,0,IF(AM{r}="",BH{r},IF(AND(AM{r}=0,ZeriMancanti="Sì"),BH{r},AM{r}))*$T$2)'),
    ("CG", "=IF(ISNUMBER(LimImmissione),MIN(1,MAX(0,AO{r}-IF($I$3<=0,0,MIN(AO{r},MIN($I$3,AY{r})/$I$31))+LimImmissione)/Pel_n),1)"),
    ("CH", "=MIN(BQ{r},CG{r})"),
    ("CI", "=IF(OR(BM{r}<>6,CG{r}<xmin),0,CG{r}*Pel_n/" + _eta("CG{r}") + ")"),
    ("CJ", "=IF(OR(BM{r}<>6,CH{r}<xmin,CH{r}<=0),0,CH{r}*Pel_n/" + _eta("CH{r}") + ")"),
    ("BE", '=IF(BM{r}=5,0,IF(BM{r}=4,IF(CG{r}>=xmin,CG{r},0),IF(BM{r}=1,IF(MIN(AO{r}/Pel_n,CH{r})>=xmin,MIN(AO{r}/Pel_n,CH{r}),0),'
           'IF(BM{r}=2,IF(MIN(AO{r}/Pel_n,CG{r})>=xmin,MIN(AO{r}/Pel_n,CG{r}),IF(AND(SottoMinimo="Minimo tecnico (immette)",AO{r}>0,CG{r}>=xmin),xmin,0)),'
           'IF(BM{r}=3,IF(CH{r}>=xmin,CH{r},0),IF(BR{r}>0,CG{r},IF(BS{r}>0,CH{r},0)))))))'),
    ("AV", "=BE{r}*Pel_n"),
    ("BB", "=IF(BE{r}=0,0,AV{r}/IF(BE{r}<0.75,el_c1+el_d1*BE{r},el_c2+el_d2*BE{r}))"),
    ("AW", "=IF(BE{r}=0,0,BB{r}*IF(BE{r}<0.75,th_a1+th_b1*BE{r},th_a2+th_b2*BE{r}))"),
    ("AP", "=IF($AK{r}=1,MIN($AV{r},$AO{r}-$BV{r}),0)"),
    ("AQ", "=IF($AK{r}=2,MIN($AV{r},$AO{r}-$BV{r}),0)"),
    ("AR", "=IF($AK{r}=3,MIN($AV{r},$AO{r}-$BV{r}),0)"),
    ("AS", "=IF($AK{r}=1,$AV{r}-$AP{r},0)"),
    ("AT", "=IF($AK{r}=2,$AV{r}-$AQ{r},0)"),
    ("AU", "=IF($AK{r}=3,$AV{r}-$AR{r},0)"),
    ("AY", '=IF(BG{r}=0,0,IF(AX{r}="",IF(INDEX(PesoFrM,AJ{r})=0,0,INDEX(FrigoMese,AJ{r})*BJ{r}/INDEX(PesoFrM,AJ{r})),AX{r}*$I$31))'),
    ("AZ", "=IF($I$3<=0,0,IF(MIN($I$3,AY{r},(AW{r}*QuotaRec-BT{r})*COPass)<CaricoMinAss*$I$3,MIN($I$3,AY{r},(AW{r}*QuotaRec-BT{r})*COPass*0.9),MIN($I$3,AY{r},(AW{r}*QuotaRec-BT{r})*COPass)))"),
    ("BA", "=IF($L$3<=0,0,MIN($L$3,AZ{r}*QuotaRecBT,AC{r}-BT{r}-BY{r}))"),
    ("BC", "=AW{r}-BT{r}-BU{r}-BX{r}"),
    ("BD", "=AO{r}-BV{r}-AP{r}-AQ{r}-AR{r}"),
    ("BG", "=IF(AI{r}<=OreAnno,1,0)"),
    ("BH", "=IF(BG{r}=0,0,IF(INDEX(PesoElMF,AJ{r},AK{r})>0,INDEX(ElFattMF,AJ{r},AK{r})*BI{r}/INDEX(PesoElMF,AJ{r},AK{r}),INDEX(ElFattMF,AJ{r},AK{r})/INDEX(OreMF,AJ{r},AK{r})))"),
    ("BI", "=IF(BG{r}=0,0,INDEX(ProfElUso,AG{r}+1,BK{r}))"),
    ("BJ", "=IF(BG{r}=0,0,INDEX(ProfFrUso,AG{r}+1,BK{r}))"),
    ("BK", "=IF(OR(WEEKDAY(AF{r},2)=7,COUNTIF(Festivita,AF{r})>0),3,IF(WEEKDAY(AF{r},2)=6,2,1))"),
    ("BL", "=IF(BG{r}=0,0,IF(AND((DAY(AF{r})-1)*24+AG{r}>=(MAX(1,INDEX(FermoGiorno,AJ{r}))-1)*24,(DAY(AF{r})-1)*24+AG{r}<(MAX(1,INDEX(FermoGiorno,AJ{r}))-1)*24+INDEX($C$10:$C$21,AJ{r})),1,0))"),
    ("BM", "=IF(OR(BG{r}=0,BL{r}=1),5,INDEX($O$10:$Q$21,AJ{r},AK{r}))"),
    ("BN", "=IF(BG{r}=0,0,INDEX(PrezzoAcqMF,AJ{r},AK{r}))"),
    ("BO", "=IF(BG{r}=0,0,INDEX(PrezzoCesMF,AJ{r},AK{r}))"),
    ("BP", "=AC{r}/Pel_n/QuotaRec"),
    ("BQ", "=IF(BP{r}<=0,0,IF(BP{r}>=q_100,1,IF(BP{r}>=q_75,2*BP{r}*el_c2/((th_a2-BP{r}*el_d2)+SQRT(MAX(0,(th_a2-BP{r}*el_d2)^2+4*th_b2*BP{r}*el_c2))),"
           "2*BP{r}*el_c1/((th_a1-BP{r}*el_d1)+SQRT(MAX(0,(th_a1-BP{r}*el_d1)^2+4*th_b1*BP{r}*el_c1))))))"),
    ("BR", "=IF(CI{r}=0,-1," + _margine("CG{r}", "CI{r}") + ")"),
    ("BS", "=IF(CJ{r}=0,-1," + _margine("CH{r}", "CJ{r}") + ")"),
    ("BT", "=MIN(AW{r}*QuotaRec,AC{r})"),
    ("BU", "=IF(AZ{r}=0,0,AZ{r}/COPass/IF(AZ{r}<CaricoMinAss*$I$3,0.9,1))"),
    ("BV", "=IF(AZ{r}=0,0,MIN(AO{r},AZ{r}/$I$31))"),
    ("BW", "=BZ{p}*(1-PerdAcc)"),
    ("BX", "=IF(CapAcc<=0,0,MIN(AW{r}*QuotaRec-BT{r}-BU{r},MAX(0,CapAcc-BW{r})))"),
    ("BY", "=IF(CapAcc<=0,0,MIN(AC{r}-BT{r},BW{r}))"),
    ("BZ", "=BW{r}+BX{r}-BY{r}"),
    ("CA", "=BT{r}+BU{r}+BY{r}"),
    ("CB", "=AC{r}-BT{r}-BY{r}-BA{r}"),
    ("CC", "=IF(AND(BE{r}>0,N(BE{p})=0),1,0)"),
    ("CD", "=IF(BE{r}>0,1,0)"),
]
PRIMA_RIGA = {"BW": "=0", "CC": "=IF(BE4>0,1,0)"}      # riga 4: non c'è l'ora precedente
NUOVE = {   # intestazioni delle colonne nuove: riga 2, riga 3, formato
    "BG": ("Valida", "1/0", "0"), "BH": ("El. ricostr.", "kWh", "#,##0"), "BI": ("Peso el.", "–", "0.00"), "BJ": ("Peso frigo", "–", "0.00"),
    "BK": ("Tipo giorno", "1 fer 2 sab 3 fes", "0"), "BL": ("Fermo", "1/0", "0"), "BM": ("Modalità", "1–6", "0"),
    "BN": ("Prezzo acq.", "€/kWh", "0.0000"), "BO": ("Prezzo imm.", "€/kWh", "0.0000"), "BP": ("Calore/Pel", "–", "0.000"),
    "BQ": ("Carico term.", "–", "0%"), "BR": ("Margine 100%", "€/h", "#,##0.00"), "BS": ("Margine ins. t.", "€/h", "#,##0.00"),
    "BT": ("Utile diretto", "kWh", "#,##0"), "BU": ("All'assorb.", "kWh", "#,##0"), "BV": ("El. frigo evit.", "kWh", "#,##0"),
    "BW": ("Acc. inizio", "kWh", "#,##0"), "BX": ("Carica", "kWh", "#,##0"), "BY": ("Scarica", "kWh", "#,##0"), "BZ": ("Acc. fine", "kWh", "#,##0"),
    "CA": ("Calore utile", "kWh", "#,##0"), "CB": ("Caldaie", "kWh", "#,##0"), "CC": ("Avviam.", "n.", "0"), "CD": ("In marcia", "1/0", "0"),
    "CF": ("Gas in uso", "Sm³/gg", "#,##0"), "CG": ("Carico ammesso", "limite d'imm.", "0%"), "CH": ("Term. ammesso", "–", "0%"),
    "CI": ("Comb. pieno", "kWh, solo modo 6", "#,##0"), "CJ": ("Comb. ins. t.", "kWh, solo modo 6", "#,##0"),
}
GIORNI = [
    ("Y", "=DataInizio+Z{r}-1"),
    ("AA", '=IF(ISNUMBER({GasGiorno}),{GasGiorno},"")'),
    ("AD", "=IF(YEAR(Y{r})=Anno,MONTH(Y{r}),0)"),
    ("AE", '=IF(AD{r}=0,"",IF(INDEX($A$10:$A$21,AD{r})="x",SUM(INDEX($BD$4:$BD$8787,(Z{r}-1)*24+1):INDEX($BD$4:$BD$8787,Z{r}*24)),0))'),
    ("CF", '=IF(AD{r}=0,0,IF(ISNUMBER(AA{r}),AA{r}*IF(AND(TaraGas="Sì",INDEX(GasMisM,AD{r})>0),INDEX(GasFattM,AD{r})/INDEX(GasMisM,AD{r}),1),'
           'INDEX(GasFattM,AD{r})*IF(INDEX(GGsumM,AD{r})>0,QuotaBaseGas/INDEX($D$10:$D$21,AD{r})+(1-QuotaBaseGas)*N({GradiGiorno})/INDEX(GGsumM,AD{r}),1/INDEX($D$10:$D$21,AD{r}))))'),
]


# ------------------------------------------------------------------ celle di Piano (righe 1–213)
def piano():
    """{cella: (formula o testo, motivo)}. «link» = collegamento a Dati; «eN» = errore N di ANALISI.md; «v5» = logica del v5; altro = nota."""
    m = {}

    def s(c, f, perche): m[c] = (f, perche)
    a, b = R0, R1
    # --- testata
    s("E2", "={PotCaldaie}/1000", "link")
    s("U1", "={PercTaglia}", "link"); s("U2", "={SogliaTaglia}", "link"); s("K2", "={MaggTaglia}", "link")
    s("S2", "={MoltTh}", "link"); s("T2", "={MoltEl}", "link")
    s("A3", '=IFERROR(INDEX($R$28:$R$45,MATCH({ModelloScelto},auto!$L$165:$L$182,0)),"–")', "link")
    s("E3", "=Pth_n", "v5"); s("G3", "=Pel_n", "v5")
    s("I3", "={PotAss}", "link"); s("L3", "={PotRecBT}", "link"); s("I4", "={COPass}*100", "link"); s("L4", "={QuotaRecBT}*100", "link")
    s("I5", "=IF(I3=0,0,TotFreddo/I3/(OreAnno/24))", "e2: ora è un risultato della simulazione oraria")
    s("I6", None, "prezzo dell'acqua: non entrava in nessun calcolo"); s("J6", None, "come sopra")
    for f, c in zip((1, 2, 3), "VWX"):
        s(f"{c}3", f"=SUM(INDEX(OreMF,0,{f}))/OreAnno*168", "e13: ore medie vere della fascia")
    s("T4", "={CatTermico}", "link"); s("T5", "={CatFrigo}", "link"); s("T6", "={CatElettrico}", "link")
    for r in (4, 5, 6): s(f"U{r}", f"=MATCH(T{r},ElencoCategorie,0)", "OFFSET/HLOOKUP → MATCH")
    s("C4", f'=COUNTIF($BE${a}:$BE${b},">=0.9999")/OreAnno', "e12: carico interpolato")
    s("C5", f'=COUNTIF($BE${a}:$BE${b},">=0.75")/OreAnno-C4', "e12")
    s("C6", f'=COUNTIF($BE${a}:$BE${b},">0")/OreAnno-C5-C4', "e12")
    for r, n in ((4, 100), (5, 75), (6, 50)):
        s(f"E{r}", f"=EtaTh{n}*100", "v5"); s(f"G{r}", f"=EtaEl{n}*100", "v5")
    s("K4", f'=IFERROR(SMALL($AO${a}:$AO${b},ROUND($U$1*OreAnno,0)+COUNTIF($AO${a}:$AO${b},"=0"))/U2,0)', "e14")
    s("K5", f'=IFERROR(SMALL($AC${a}:$AC${b},ROUND($U$1*OreAnno,0)+COUNTIF($AC${a}:$AC${b},"=0"))/U2,0)', "e14")
    s("K6", '=IFERROR(SMALL($AO$3600:$AO$6400,ROUND($U$1*OreAnno,0)+COUNTIF($AO$3600:$AO$6400,"=0")),0)', "e14")
    s("K7", '=IFERROR(SMALL($AC$3600:$AC$6400,ROUND($U$1*OreAnno,0)+COUNTIF($AC$3600:$AC$6400,"=0")),0)', "e14")
    s("A7", '=IF({UsaPers}="Sì",0,MATCH({RegimeScelto},ElencoRegimi,0))', "link")
    s("E7", '=IF(A7=0,"Regime personalizzato",INDEX(ElencoRegimi,A7))', "OFFSET/VLOOKUP → INDEX")
    s("H8", "Produzione (immissione in rete)", "e11"); s("AS2", "Immissione in rete", "e11")
    # --- tabella mensile
    for i in range(12):
        r = 10 + i
        s(f"A{r}", f'=IF(INDEX(FrigoMese,{i+1})>0,"x","")', "link: mesi con richiesta di freddo")
        s(f"C{r}", "={FermoOre[%d,0]}" % i, "link")
        s(f"D{r}", f"=DAY(DATE(Anno,$K{r}+1,0))", "e14")
        for c, h in zip("EFGHIJ", ("AP", "AQ", "AR", "AS", "AT", "AU")):
            s(f"{c}{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$K{r},{h}${a}:{h}${b})', "v5: il fermo è già nelle ore")
        s(f"L{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$K{r},$CA${a}:$CA${b})', "e1, v5: calore utile")
        s(f"M{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$K{r},$AZ${a}:$AZ${b})', "e2: assorbitore ora per ora sul calore in eccesso")
        s(f"N{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$K{r},$BA${a}:$BA${b})', "e2")
        for j, c in enumerate("OPQ"):
            s(f"{c}{r}", f'=IF($A$7=0,MATCH(INDEX(MatricePers,$K{r},{c}$9),ElencoModalita,0),INDEX(auto!$H$197:$J$475,14*($A$7-1)+1+$K{r},{c}$9))', "OFFSET → INDEX")
        s(f"S{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$K{r},$BB${a}:$BB${b})', "v5")
        s(f"T{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$K{r},$BC${a}:$BC${b})', "v5")
        s(f"V{r}", "={GasFattM[%d,0]}" % i, "link")
        s(f"W{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$K{r},$AC${a}:$AC${b})/($L$29*$E$31)', "e6")
        s(f"X{r}", f'=IF(OR(V{r}=0,$S$2=0),"",W{r}/$S$2/V{r}-1)', "e6")
        for f, base in ((1, 27), (2, 44), (3, 61)):
            q = base + i
            s(f"V{q}", "={ElFattMF[%d,%d]}" % (i, f - 1), "link")
            s(f"W{q}", f'=SUMIF($AL${a}:$AL${b},"="&(U{q}*10+{f}),$AO${a}:$AO${b})', "e14: righe fino a 8787")
            s(f"X{q}", f'=IF(OR(V{q}=0,$T$2=0),"",W{q}/$T$2/V{q}-1)', "e13: atteso 0 senza curva misurata")
    s("X22", '=IF(OR(V22=0,$S$2=0),"",W22/$S$2/V22-1)', "e6")
    for t in (39, 56, 73): s(f"X{t}", f'=IF(OR(V{t}=0,$T$2=0),"",W{t}/$T$2/V{t}-1)', "e13")
    # --- prezzi e indicatori
    s("E23", "=PGcaldUso", "link")
    for j, c in enumerate("FGH"):
        s(f"{c}23", "={PrezzoAcqF[0,%d]}" % j, "link"); s(f"{c}24", f'=IF(ISNUMBER(INDEX(PrezzoCesUso,1,{j+1})),INDEX(PrezzoCesUso,1,{j+1}),"manca")', "valore a mano o media dei dati GME, scelto in Dati")
    s("E24", "=IF(G25=0,0,SUM(E35,I35:I37,E37:G37,L38)/G25)", "protezione da zero")
    s("J23", "=IF(G32=0,0,H25/G32)", "protezione da zero")
    s("L23", "=IF(E32*E31=0,0,(E25+M25)/(E32*E31))", "e1; E32 è combustibile, quindi × rendimento")
    s("J24", f"=SUM(BE{a}:BE{b})/OreAnno", "e14")
    s("L24", "=IF(E25=0,0,T22/E25/1000)", "protezione da zero")
    s("E25", f"=SUM(L10:L21)/1000-SUM(BU{a}:BU{b})/1000", "e2: calore alle utenze, senza quello all'assorbitore")
    s("H25", "=SUM(E10:G21)/1000", "e11")
    s("C26", "={CopGhiaccio}", "link"); s("G26", "={FrigKg}", "link")
    s("E26", '=IFERROR(SMALL($AE$4:$AE$369,MAX(1,(1-C26)*365+C26*COUNTIF($AE$4:$AE$369,"=0"))),0)', "protezione")
    s("O26", "k€", "e16")
    s("E28", "={CO2gas}*1000", "link"); s("G28", "=CO2rete*1000", "link (fattore scelto in Dati)"); s("I28", "={SC}", "link")
    s("L29", "={PCI}", "link"); s("E30", "={ZonaDPR412}", "link"); s("G30", "={AccGasTh}+{AddizReg}", "link"); s("I30", "={AccEl1}", "link")
    s("L30", "={PrezzoTEE}", "link"); s("E31", "={EtaCaldaie}", "link"); s("I31", "={EERfrigo}", "link")
    s("E32", "=W22*L29/1000", "e6: W22 ora è il gas vero")
    s("G32", "=TotCaricoEl/1000", "uguale a (W39+W56+W73)/1000")
    s("I32", "=C_GasPre/1000", "e6, e7: gas con accisa e IVA"); s("L32", "=(C_ElPre+C_AccPre)/1000", "v5: con accisa e IVA")
    s("I33", f"=SUM(BV{a}:BV{b})/1000", "e2")
    s("E34", "=(C_GasPre-C_GasPost)/1000", "v5"); s("G34", "=(C_ElPre-C_ElPost+C_AccPre-C_AccPost)/1000", "e11")
    s("E35", "=(GasCHP*(PGchpUso+AccGasThTot)*kEl+C_CO2)/1000", "v5: gas come per uso termico; lo sconto è in E37")
    s("G35", "=Manut/1000", "link (contratto o modello)"); s("H35", "€/kWhe", "e8: è un costo per kWh prodotto")
    s("I35", "=(C_Man+C_Avv+C_Adem)/1000", "e8")
    s("E36", "={OlioKg}", "link"); s("G36", "={OlioPrezzo}", "link"); s("I36", "=C_Olio/1000", "v5")
    s("E37", "=-GasCHPel*((PGchpUso+AccGasThTot)*kEl-(PGchpUso+AccGasElEff)*kR)/1000", "e7: accisa e IVA ridotte solo sul gas per l'elettricità")
    s("G37", "=R_Imm/1000", "e11"); s("I37", "=R_TEE/1000", "v5")
    s("G38", "={RappDissip}", "link"); s("L38", "=C_Vent/1000", "v5: al prezzo dell'ora")
    s("G40", "=-RISP*TepCB", "v5: risparmio secondo il DM 5/9/2011"); s("H40", "TEP RISP", "la delibera 42/02 è superata")
    s("I40", "=TepRisparmiati", "v5"); s("L40", "=CO2Risparmiata", "v5")
    s("E41", "={Tasso}", "link"); s("G41", "={Durata}", "link"); s("E42", "=InvTot/1000", "link (investimento di Dati, con IVA se non detraibile)")
    s("G42", '=IF(E40<0,E42/-E40,"non rientra")', "e3: E40 negativo = risparmio")
    s("I42", "=VAN/1000", "v5: tutti gli anni della durata"); s("L42", "=IF(E42*G41=0,0,I42/E42/G41)", "protezione da zero")
    s("M42", "TIR", "indicatore nuovo in celle libere"); s("N42", "=TIR", "indicatore nuovo in celle libere")
    s("C43", "=TensMTBT", "link (tensione di Dati)")
    s("E44", '=IF(G25=0,0,(1-IF(C43="MT",2.8,4.3)/100)*(1-H25/G25)+(1-IF(C43="MT",6.5,4.3)/100)*H25/G25)', "protezione da zero")
    s("G44", "=IF(G25*G29=0,0,1-G29/(G25/IF(G3>1000,0.4,0.38)/E44+E25/0.8))", "e1")
    s("I44", "=IF(E25+G25=0,0,E25/(E25+G25))", "e1")
    s("E46", "={Combustibile}", "link"); s("I46", "={TipoRecupero}", "link"); s("N46", "={ZonaClima}", "link")
    s("E47", "=CB", "v5"); s("I47", "=Kcoef", "v5: K per quote di potenza"); s("M47", "=RISP", "v5: con quota CHP e perdite di rete")
    s("E48", "=PES", "v5"); s("F48", '=IF(Pel_n<SogliaPiccolaKW,">0",">=0,10")&IF(CAR="Sì"," CAR"," no CAR")', "v5: soglia per taglia")
    s("I48", "=RefH*100", "v5"); s("M48", "=RefE*100", "v5")
    # --- riquadro A50:M78 (si sostituisce solo in riquadro_car)
    for c, (v, _) in riquadro_car().items(): s(c, v, "verifica di alto rendimento e certificati bianchi")
    # --- tabelle dei grafici
    for i in range(12):
        r = 82 + i; d = 10 + i
        s(f"E{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$D{r},$AC${a}:$AC${b})/$D{d}/24', "e14"); s(f"F{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$D{r},$AO${a}:$AO${b})/$D{d}/24', "e14")
        r = 97 + i
        for j, (c, w) in enumerate((("E", 27), ("F", 44), ("G", 61))):
            s(f"{c}{r}", f"=IF(INDEX(OreMF,$D{r},{j+1})=0,0,$W{w+i}/INDEX(OreMF,$D{r},{j+1}))", "e13: ore vere della fascia nel mese")
        r = 112 + i; h = f"(24*D{d}-C{d})"
        s(f"E{r}", f"=IF({h}<=0,0,SUM(E{d}:J{d})/{h})", "protezione da zero"); s(f"F{r}", f"=IF({h}<=0,0,(L{d}+N{d})/{h})", "protezione da zero")
        s(f"G{r}", f"=IF({h}<=0,0,M{d}/{h})", "protezione da zero")
        r = 126 + i
        s(f"E{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$D{r},$BD${a}:$BD${b})/24/D{d}', "dalla simulazione oraria, non dalle medie")
        s(f"F{r}", f'=SUMIF($AJ${a}:$AJ${b},"="&$D{r},$CB${a}:$CB${b})/24/D{d}', "dalla simulazione oraria, non dalle medie")
        s(f"G{r}", f"=S{d}/24/D{d}", "stessa base (ore del mese) per le tre curve")
    fx = lambda x, n=0: f"FIXED({x},{n})"
    s("B84", f'={fx("E2",1)}&" "&F2', "e15"); s("B87", f'=C59&" ("&{fx("E61")}&" "&F61&")"', "e15")
    s("B90", f'={fx("W22")}&" "&J29', "e15"); s("B93", f'={fx("G32")}&" "&H32', "e15")
    for r, t, v in ((99, "W39", "V2"), (100, "W56", "W2"), (101, "W73", "X2")): s(f"B{r}", f'={fx(t+"/1000")}&" "&$I$25&" in fascia "&{v}', "e15; tutte dai calcolati")
    s("B104", f'={fx("N32",1)}&" "&O32', "e15"); s("B106", f'={fx("G147")}&" TEP"', "e15"); s("B108", f'={fx("G152")}&" "&M40', "e15")
    s("B114", f'={fx("G3")}&" "&H3', "e15"); s("B115", f'={fx("E3")}&" "&F3', "e15")
    s("B118", '=ROUND(J23*100,0)&"% del consumo elettrico"', "e15"); s("B119", '=ROUND(L23*100,0)&"% del consumo termico"', "e15")
    s("B120", '=ROUND(L24*100,0)&"% dissipazione intenzionale"', "e15")
    s("B123", f'=IF(GasCHP+GasPost>=GasPre,"+","")&{fx("GasCHP+GasPost-GasPre")}&" "&J29&IF(GasPre=0,""," ("&ROUND((GasCHP+GasPost-GasPre)/GasPre*100,0)&"%)")', "e15")
    s("B129", f'="Cogeneratore: "&{fx("GasCHP")}&" "&J29', "e15"); s("B130", f'="Caldaie: "&{fx("GasPost")}&" "&J29', "e15")
    s("B131", f'="Totale: "&{fx("GasCHP+GasPost")}&" "&J29', "e15")
    s("B134", f'={fx("TotPrel/1000")}&" "&H32', "e15"); s("B137", f'={fx("TotImm/1000")}&" "&H32', "e15")
    # --- bilancio
    s("E143", "=I34+E35+E37+I35+I36+I37+L38", "il v4 dimenticava manutenzione, olio e ventilatori: E143+F143 non dava G143")
    s("G145", "=IF(G142=0,0,G144/G142)", "protezione da zero")
    s("E147", "=GasPre*TepGas/1000", "v5"); s("F147", "=TotCaricoEl/1000*TepEl", "v5")
    s("E148", "=(GasPost+GasCHP)*TepGas/1000", "v5"); s("F148", "=(TotPrel+ElVent-CredImm)/1000*TepEl", "v5")
    s("G150", "=IF(G147=0,0,G149/G147)", "protezione da zero")
    s("E152", "=GasPre*CO2gas/1000", "v5"); s("F152", "=TotCaricoEl*CO2rete/1000", "v5")
    s("E153", "=(GasPost+GasCHP)*CO2gas/1000", "v5"); s("F153", "=(TotPrel+ElVent-CredImm)*CO2rete/1000", "v5")
    s("G155", "=IF(G152=0,0,G154/G152)", "protezione da zero")
    for r in range(24):
        for c, t in (("V", "$Q$6:$AE$29"), ("W", "$Q$33:$AE$56"), ("X", "$Q$60:$AE$83")):
            s(f"{c}{165+r}", f"=INDEX(auto!{t},$U{165+r}+1,{c}$164)", "OFFSET → INDEX")
    # --- valutazione pluriennale
    s("C171", "k€", "e16"); s("C172", "k€", "e16")
    s("E172", "=CostoKWe*Pel_n*kEl/1000", "costo di catalogo del modello, al posto di 1.200 €/kWe fissi")
    s("E173", "=TotOre", "v5: ore vere"); s("F173", "=OreAnno-SUM(C10:C21)", "e14"); s("E174", "={VitaOre}", "link"); s("F174", "=AnniVita", "v5")
    s("C176", "={RevPerc}", "link"); s("E176", "=C176*E171", "e9, v5: quota dell'investimento")
    s("C177", "=IF(E174=0,0,OreRev/E174)", "v5: ore tra revisioni del modello"); s("F177", "=IF(E173=0,0,E177/E173)", "protezione da zero")
    s("B180", f'="Termico: "&V163&IF(COUNT($AB${a}:$AB${b})=0,""," (non utilizzato)")', "la cella AB4 ora è una formula")
    s("B182", f'="Elettrico: "&X163&IF(COUNT($AM${a}:$AM${b})=0,""," (non utilizzato)")', "la cella AM4 ora è una formula")
    for c, n in (("J", ""), ("L", "2"), ("M", "3"), ("N", "4")):
        s(f"{c}185", "={Tasso%s}" % n, "link"); s(f"{c}186", "={CrescEl%s}" % n, "link"); s(f"{c}187", "={CrescGas%s}" % n, "link")
    s("J189", "base", "nome dello scenario"); s("K189", "non attual.", "e10"); s("L189", "prudente", "nome dello scenario")
    s("M189", "favorevole", "nome dello scenario"); s("N189", "a scelta", "nome dello scenario"); s("K190", "k€", "e10")
    for i in range(21):
        r = 191 + i
        for c, n in (("J", "FlCum1"), ("K", "CumSempl"), ("L", "FlCum2"), ("M", "FlCum3"), ("N", "FlCum4")):
            s(f"{c}{r}", f"=INDEX({n},$I{r}+1)/1000", "e10: flusso base non attualizzato (colonna nascosta)" if c == "K" else "e9: revisione attualizzata; e10")
    # --- etichette in k€ (errore 16)
    for c, t in (("J32", "k€ (term)"), ("M32", "k€ (elet)"), ("O32", "k€"), ("F34", "k€ (term)"), ("H34", "k€ (elet)"), ("J34", "k€ (term)"), ("M34", "k€ (elet)"),
                 ("O34", "k€"), ("F35", "k€"), ("J35", "k€"), ("J36", "k€"), ("F37", "k€"), ("H37", "k€"), ("J37", "k€"), ("O37", "k€"), ("M38", "k€"), ("O38", "k€"),
                 ("F40", "k€"), ("F42", "k€"), ("J42", "k€")):
        s(c, t, "e16")
    return m


def riquadro_car():
    """Riquadro A50:M78 di Piano: {cella: (testo o formula, formato o None)}. È l'unico punto da cambiare per sostituirlo.
    C59, F60, E61 e F61 servono anche ad altre celle di Piano: vanno lasciate dove sono."""
    q = {f"{c}{r}": (None, None) for r in range(51, 79) for c in "ABCEFGHIJLM"}      # si parte dal riquadro vuoto, con i suoi stili
    p3, pc = "0.000", "0.0%"
    q.update({
        "A50": ("VERIFICA DI ALTO RENDIMENTO (CAR) E CERTIFICATI BIANCHI", None),
        "B51": ("Anno di esercizio considerato", None), "G51": ("=AnnoEsercizio", "0"), "H51": ("esito", None), "I51": ('=IF(CAR="Sì","è CAR","non è CAR")', None),
        "A52": ("DATI DELLA SIMULAZIONE", None), "I52": ("RIFERIMENTI E GRANDEZZE CALCOLATE", None),
        "B54": ("Impianto", None), "B55": ("Modello in uso", None), "C55": ("={ModelloScelto}", None),
        "A56": ("a", None), "B56": ("Potenza elettrica nominale", None), "C56": ("Pn", None), "E56": ("=Pel_n", None), "F56": ("kWe", None),
        "B58": ("Alimentazione dell'impianto di cogenerazione", None), "B59": ("Combustibile utilizzato", None), "C59": ("={Combustibile}", None),
        "A60": ("d", None), "B60": ("Quantità di combustibile utilizzato", None), "C60": ("M", None), "E60": ("=I29", None), "F60": ("=VLOOKUP(C59,auto!$G$166:$J$187,4,0)", None),
        "A61": ("e", None), "B61": ("Potere calorifico inferiore", None), "C61": ("PCI", None), "E61": ("=L29/1.163*1000", None), "F61": ("=VLOOKUP(C59,auto!$G$166:$I$187,2,0)", None),
        "B63": ("Produzione di energia elettrica", None),
        "A64": ("h", None), "B64": ("Energia elettrica prodotta", None), "C64": ("E", None), "E64": ("=E_tot", None), "F64": ("MWhe", None),
        "A65": ("i", None), "B65": ("di cui immessa in rete", None), "C65": ("Ei", None), "E65": ("=TotImm/1000", None), "F65": ("MWhe", None),
        "B66": ("Produzione di energia termica", None),
        "A67": ("r", None), "B67": ("Calore utile (utenze e assorbitore)", None), "C67": ("H", None), "E67": ("=H_CHP", None), "F67": ("MWht", None),
        "B68": ("Quota cogenerativa", None),
        "A69": ("t", None), "B69": ("Elettricità riconosciuta come cogenerata", None), "C69": ("q", None), "E69": ("=IF(E_tot=0,0,E_CHP/E_tot)", pc), "F69": ("= m / h", None),
        "I54": ("ηe,rif", None), "J54": ("=RefE", p3), "L54": ("con clima e perdite di rete", None),
        "I55": ("ηt,rif", None), "J55": ("=RefH", p3), "L55": ('=TEXT(AnnoRif,"0")&", "&LOWER({TipoRecupero})', None),
        "H56": ("b", None), "I56": ("C", None), "J56": ("=C_usato", p3), "L56": ("_", None), "M56": ("rapporto energia/calore", None),
        "H57": ("c", None), "I57": ("ηmin", None), "J57": ("=SogliaRendGlob", p3), "L57": ("_", None), "M57": ("rendimento globale minimo", None),
        "H60": ("f", None), "I60": ("F", None), "J60": ("=F_tot", None), "L60": ("MWh", None), "M60": ("combustibile = d * e", None),
        "H61": ("g", None), "I61": ("ηglob", None), "J61": ("=EtaGlob", p3), "L61": ("_", None), "M61": ("= (h + r) / f", None),
        "H64": ("m", None), "I64": ("E,chp", None), "J64": ("=E_CHP", None), "L64": ("MWhe", None), "M64": ("h se g >= c, altrimenti r * b", None),
        "H67": ("s", None), "I67": ("F,chp", None), "J67": ("=F_CHP", None), "L67": ("MWh", None), "M67": ("f meno la parte non cogenerata", None),
        "H69": ("u", None), "I69": ("RISP", None), "J69": ("=RISP", None), "L69": ("MWh", None), "M69": ("m/ηe + r/ηt - s (DM 5/9/2011)", None),
        "B71": ("Esito e certificati bianchi", None),
        "A73": ("j", None), "C73": ("PES", None), "E73": ("=PES", pc), "G73": ("soglia: v", None),
        "A74": ("v", None), "C74": ("min", None), "E74": ("=SogliaPES", pc), "G74": ('=IF(Pel_n<SogliaPiccolaKW,"soglia, da superare","soglia minima")', None),
        "H73": ("z", None), "I73": ("CAR", None), "J73": ("=CAR", None), "L73": ("j rispetto a v", None),
        "A76": ("w", None), "C76": ("tep", None), "E76": ("=RISP*TepCB", None), "F76": ("tep", None), "G76": ("= u * 0,086", None),
        "A77": ("x", None), "C77": ("K", None), "E77": ("=Kcoef", p3), "G77": ("per scaglioni", None),
        "A78": ("y", None), "C78": ("CB", None), "E78": ("=CB", None), "F78": ("CB/anno", None), "G78": ("= w * x se è CAR", None),
        "I76": ("Valore", None), "J76": ("=ValoreTEE/1000", None), "L76": ("k€/anno", None),
        "I77": ("Durata", None), "J77": ("={AnniTEE}", None), "L77": ("anni", None),
        "I78": ("CO₂", None), "J78": ("=CO2spec", None), "L78": ("g/kWh cogenerato", None),
    })
    return q


def auto():
    """Celle del foglio auto collegate a Dati (posizioni del v4)."""
    m = {}
    for i in range(24):
        for k in range(15):
            from openpyxl.utils import get_column_letter as L
            c = L(17 + k)
            m[f"{c}{6+i}"] = "={Prof_termico[%d,%d]}" % (i, k * 3)
            m[f"{c}{33+i}"] = "={Prof_frigo[%d,%d]}" % (i, k * 3)
            m[f"{c}{60+i}"] = "={Prof_elettrico[%d,%d]}" % (i, k * 3)
            if i == 0:
                for r in (1, 5, 32, 59): m[f"{c}{r}"] = f"=INDEX(ElencoCategorie,{k+1})"
    for n in range(20):
        r = 197 + 14 * n
        m[f"G{r}"] = f"=INDEX(ElencoRegimi,{n+1})"
        for i in range(12):
            for j, c in enumerate("HIJ"): m[f"{c}{r+1+i}"] = "=MATCH({RegimiTab[%d,%d]},ElencoModalita,0)" % (n, i * 3 + j)
    m["Y164"] = "verif."
    m["I191"] = "Economico"; m["J191"] = 6
    m["H11"] = "=AnnoRif"; m["H25"] = "=RefE0*100"; m["I25"] = "=INDEX(RefThVal,MATCH(AnnoRif,RefThAnni,1),1)*100"; m["J25"] = "=INDEX(RefThVal,MATCH(AnnoRif,RefThAnni,1),3)*100"
    m["G10"] = "Reg. (UE) 2015/2402"
    m["I36"] = 11.315; m["I37"] = 16.043; m["J36"] = "={CorrClima[0,0]}"; m["J37"] = "={CorrClima[1,0]}"
    for i in range(5):
        m[f"H{42+i}"] = "={PerdDMimm[%d,0]}" % i; m[f"I{42+i}"] = "={PerdDMaut[%d,0]}" % i
        m[f"H{52+i}"] = "={K_da[%d,0]}" % i; m[f"I{52+i}"] = "={K_val[%d,0]}" % i
    m["H60"] = "={EtaERif}"; m["I60"] = "={EtaTRifAcqua}"; m["J60"] = "={EtaTRifFumi}"
    m["I178"] = "=PCI/1.163*1000"
    for z, ro, ep in (("A", 1.22, 2.7), ("B", 1.22, 2.7), ("C", 1.22, 2.7), ("D", 1.18, 3), ("E", 1.15, 3), ("F", 1.15, 3)):
        r = 166 + "ABCDEF".index(z); m[f"B{r}"] = ro; m[f"C{r}"] = ep
    for i in range(18):
        r = 165 + i; k = f"MATCH($L{r},ElencoModelli,0)"
        m[f"L{r}"] = f'=IF({i+1}>NFiltrati,"",INDEX(ListaFiltrata,{i+1}))'
        m[f"Q{r}"] = f'=IF($L{r}="","",INDEX(DB_kWe,{k}))'
        for c, n in (("R", "DB_el50"), ("S", "DB_el75"), ("T", "DB_el100"), ("U", "DB_th50"), ("V", "DB_th75"), ("W", "DB_th100")):
            m[f"{c}{r}"] = f'=IF($L{r}="","",INDEX({n},{k})*100)'
        m[f"P{r}"] = f'=IF($L{r}="","",Q{r}/T{r}*W{r})'; m[f"X{r}"] = f'=IF($L{r}="","",Q{r}/T{r}*W{r})'; m[f"Y{r}"] = f'=IF($L{r}="","",X{r}/P{r})'
    return m
