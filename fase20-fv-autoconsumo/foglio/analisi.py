"""Foglio «Analisi»: tutto ciò che il foglio originale non aveva. Le formule sono quelle di FORMULE.md (paragrafi A-F), le stesse
della pagina e del gemello Python; i nomi definiti `a_…` sono i risultati che PV e Dati richiamano."""
from __future__ import annotations

import re

from dati import BORDO, FONTE, GRIGIO, LICENZA, MEDIO, MESI, ORE, RIGA_ORE, SCURO
from xl import Foglio, disegno, grafico, lettera, numero

U = RIGA_ORE + ORE - 1
ANNI = 40                                            # «Durata del calcolo» arriva a 40 anni
PEREZ = [[0, -0.008, 0.588, -0.062, -0.06, 0.072, -0.022], [1.065, 0.13, 0.683, -0.151, -0.019, 0.066, -0.029], [1.23, 0.33, 0.487, -0.221, 0.055, -0.064, -0.026],
         [1.5, 0.568, 0.187, -0.295, 0.109, -0.152, -0.014], [1.95, 0.873, -0.392, -0.362, 0.226, -0.462, 0.001], [2.8, 1.132, -1.237, -0.412, 0.288, -0.823, 0.056],
         [4.5, 1.06, -1.6, -0.359, 0.264, -1.127, 0.131], [6.2, 0.678, -0.327, -0.25, 0.156, -1.377, 0.251]]
PROFILI = ["costante", "abitazione", "albergo", "commercio", "cinema", "industria", "ospedale", "scuola", "ufficio", "universita", "personale"]
KG = [[1] * 11, [1, 1, 1, 1, 1, 0.4, 0.9, 0.3, 0.3, 0.5, 1], [1, 1, 1, 0.4, 1, 0.3, 0.85, 0.3, 0.3, 0.3, 1]]
VERDE, ROSSO, BLU, VIOLA, GIALLO, GRIGIOS = "2E8B57", "C0504D", "4472C4", "7F5FA8", "E0A800", "7F7F7F"

# --- colonne orarie: (nome, titolo, unità, formula). [x] = stessa riga, [x^] = riga prima, {PV:X} = colonna di PV alla stessa ora
SOLE = [
    ("n", "Ora dell'anno", "0-8759", f"ROW()-{RIGA_ORE}"),
    ("ora", "Ora", "h", "MOD([n],24)"),
    ("mese", "Mese", "", "MONTH({PV:T})"),
    ("fascia", "Fascia", "", "{PV:Z}"),
    ("kf", "Mese-fascia", "1-36", "([mese]-1)*3+[fascia]"),
    ("ol", "Ora legale", "0/1", "IF(AND(a_ora_legale=1,[n]>=a_ol_inizio,[n]<a_ol_fine),1,0)"),
    ("of", "Ore fisiche", "n.", "IF(a_ora_legale=0,1,IF([n]=a_ol_inizio,0,IF([n]=a_ol_fine-1,2,1)))"),
    ("rm", "Riga del meteo", "n.", "MOD([n]-a_scarto_meteo-a_meteo_solare*[ol],8760)+1"),
    ("ghi", "Globale orizzontale", "W/m²", "MAX(0,N(INDEX(d_irradianza,[rm])))"),
    ("t_misurata", "Temperatura letta", "°C", 'IF(INDEX(d_temperatura,[rm])="","",INDEX(d_temperatura,[rm]))'),
    ("t_aria", "Temperatura usata", "°C", 'IF([t_misurata]<>"",[t_misurata],IF(INDEX(d_temperatura_mensile,[mese])="",15,INDEX(d_temperatura_mensile,[mese])'
     "+INDEX(d_escursione_mensile,[mese])/2*COS(2*PI()*([ora]-15)/24)))"),
    ("tj", "Secoli dal 2000", "", "({PV:T}+([ora]-0.5-[ol])/24+2415018.5-2451545)/36525"),
    ("ma", "Anomalia media", "rad", "RADIANS(357.52911+[tj]*(35999.05029-0.0001537*[tj]))"),
    ("l0", "Longitudine media", "rad", "RADIANS(MOD(280.46646+[tj]*(36000.76983+[tj]*0.0003032),360))"),
    ("lam", "Longitudine apparente", "rad", "[l0]+RADIANS(SIN([ma])*(1.914602-[tj]*(0.004817+0.000014*[tj]))+SIN(2*[ma])*(0.019993-0.000101*[tj])+SIN(3*[ma])*0.000289"
     "-0.00569-0.00478*SIN(RADIANS(125.04-1934.136*[tj])))"),
    ("eps", "Obliquità", "rad", "RADIANS(23+(26+(21.448-[tj]*(46.815+[tj]*(0.00059-[tj]*0.001813)))/60)/60+0.00256*COS(RADIANS(125.04-1934.136*[tj])))"),
    ("decl", "Declinazione", "°", "DEGREES(ASIN(SIN([eps])*SIN([lam])))"),
    ("ecc", "Eccentricità", "", "0.016708634-[tj]*(0.000042037+0.0000001267*[tj])"),
    ("yy", "tan²(ε/2)", "", "TAN([eps]/2)^2"),
    ("eqt", "Equazione del tempo", "min", "4*DEGREES([yy]*SIN(2*[l0])-2*[ecc]*SIN([ma])+4*[ecc]*[yy]*SIN([ma])*COS(2*[l0])-0.5*[yy]^2*SIN(4*[l0])-1.25*[ecc]^2*SIN(2*[ma]))"),
    ("a0", "Altezza geometrica", "°", "DEGREES(ASIN({PV:AH}))"),
    ("alt", "Altezza con rifrazione", "°", "IF([a0]>-0.575,[a0]+1.02/TAN(RADIANS([a0]+10.3/([a0]+5.11)))/60,[a0])"),
    ("azs", "Azimut del sole", "° da sud", "{PV:AM}"),
    ("e0", "Fuori atmosfera", "W/m²", "{PV:AO}"),
    ("att", "Sole attivo", "0/1", "IF(AND([alt]>0,[ghi]>0),1,0)"),
    ("cz", "cos z", "", "SIN(RADIANS([alt]))"),
    ("zr", "z", "rad", "RADIANS(90-[alt])"),
    ("kt", "Indice di serenità", "", "IF(OR([att]=0,[cz]<=0.01),0,MIN(1,[ghi]/([e0]*[cz])))"),
    ("dhi", "Diffusa orizzontale", "W/m²", 'IF([att]=0,0,IF(INDEX(d_irradianza_diffusa,[rm])<>"",MIN([ghi],INDEX(d_irradianza_diffusa,[rm])),[ghi]*IF([cz]<=0.01,1,IF([kt]<=0.22,1-0.09*[kt],'
     "IF([kt]<=0.8,0.9511-0.1604*[kt]+4.388*[kt]^2-16.638*[kt]^3+12.336*[kt]^4,0.165)))))"),
    ("dni", "Diretta normale", "W/m²", "IF(AND([att]=1,[cz]>0.087),MIN(1100,MAX(0,[ghi]-[dhi])/[cz]),0)"),
    ("pi", "Riga di Perez", "1-8", "IF([dhi]>0,MATCH((([dhi]+[dni])/[dhi]+1.041*[zr]^3)/(1+1.041*[zr]^3),INDEX(a_perez,0,1),1),1)"),
    ("del", "Δ di Perez", "", "IF([dhi]>0,[dhi]/([cz]+0.50572*(6.07995+[alt])^-1.6364)/[e0],0)"),
    ("f1", "F1 (o indice Hay-Davies)", "", 'IF([dhi]<=0,0,IF(a_haydavies=1,MIN(1,[dni]/[e0]),MAX(0,INDEX(a_perez,[pi],2)+INDEX(a_perez,[pi],3)*[del]+INDEX(a_perez,[pi],4)*[zr])))'),
    ("f2", "F2", "", "IF(OR([dhi]<=0,a_haydavies=1),0,INDEX(a_perez,[pi],5)+INDEX(a_perez,[pi],6)*[del]+INDEX(a_perez,[pi],7)*[zr])"),
    ("den", "Divisore circumsolare", "", "MAX([cz],IF(a_haydavies=1,0.01745,COS(RADIANS(85))))"),
]


def _campo(k: int) -> list[tuple[str, str, str, str]]:
    b, g = f"a_beta_{k}", f"a_gamma_{k}"
    on = f"OR([att]=0,a_kwp_{k}=0)"
    return [
        (f"cosi{k}", f"cos incidenza, campo {k}", "", f"IF({on},0,COS(RADIANS([alt]))*SIN({b})*COS(RADIANS([azs]-{g}))+[cz]*COS({b}))"),
        (f"circ{k}", f"Circumsolare, campo {k}", "W/m²", f"IF({on},0,[dhi]*[f1]*MAX(0,[cosi{k}])/[den])"),
        (f"iso{k}", f"Cielo, campo {k}", "W/m²", f"IF({on},0,[dhi]*((1-[f1])*(1+COS({b}))/2+[f2]*SIN({b})))"),
        (f"poa{k}", f"Irradianza sul piano, campo {k}", "W/m²", f"IF({on},0,[dni]*MAX(0,[cosi{k}])+MAX(0,[iso{k}]+[circ{k}])+[ghi]*INDEX(d_albedo,[mese])*(1-COS({b}))/2)"),
        (f"g{k}", f"Irradianza utile, campo {k}", "kW/m²",
         f"IF({on},0,MAX(0,(1-EXP(-MAX(0,[cosi{k}])/0.16))/(1-EXP(-1/0.16))*([dni]*MAX(0,[cosi{k}])+IF([iso{k}]+[circ{k}]<0,0,[circ{k}]))+a_kd_{k}*IF([iso{k}]+[circ{k}]<0,0,[iso{k}])"
         f"+[ghi]*INDEX(d_albedo,[mese])*(a_kr_{k}*(1-COS({b}))/2+a_bifacciale*(1+COS({b}))/2)+a_bifacciale*([dni]*MAX(0,-[cosi{k}])+[dhi]*(1-COS({b}))/2))*1.009/1000)"),
        (f"pdc{k}", f"Potenza dei moduli, campo {k}", "kW", f"IF([g{k}]<=0,0,MAX(0,a_kwp_{k}*[g{k}]*MAX(0,1+a_k1*LN([g{k}])+a_k2*LN([g{k}])^2)"
         f"*(1+d_gamma/100*([t_aria]+[poa{k}]*(d_noct-20)/800-25))*a_ombre_{k}))"),
    ]


TAU, UU = (-0.375, -0.125, 0.125, 0.375), ("", "-3*", "3*", "-")                  # forma dentro l'ora (FORMULE A7)
QUARTI = (1, 2, 3, 4)
somma4 = lambda x: "+".join(x.format(j=j) for j in QUARTI)       # noqa: E731
IMPIANTO = [
    ("pin", "Ingresso dell'inverter", "kW", "a_ks*([pdc1]+[pdc2]+[pdc3])"),
    ("x", "Carico dell'inverter", "%", "IF(a_potenza_ac>0,100*[pin]*d_rendimento_inverter/100/a_potenza_ac,0)"),
    ("rel", "Rendimento relativo", "%", "IF([x]<=INDEX(d_curva_inverter,1,1),INDEX(d_curva_inverter,2,1),IF([x]>=INDEX(d_curva_inverter,1,6),INDEX(d_curva_inverter,2,6),"
     "FORECAST([x],INDEX(d_curva_inverter,2,MATCH([x],INDEX(d_curva_inverter,1,0),1)):INDEX(d_curva_inverter,2,MATCH([x],INDEX(d_curva_inverter,1,0),1)+1),"
     "INDEX(d_curva_inverter,1,MATCH([x],INDEX(d_curva_inverter,1,0),1)):INDEX(d_curva_inverter,1,MATCH([x],INDEX(d_curva_inverter,1,0),1)+1))))"),
    ("pu", "Uscita senza limite", "kW", "IF(OR([x]<d_soglia_avvio,[of]=0),0,[pin]*d_rendimento_inverter/100*[rel]/100)"),
    ("hs", "Indice di cielo sereno", "", 'IF(AND([att]=1,[cz]>0.1,[of]>0),MIN(1.2,[ghi]/(1098*[cz]*EXP(-0.057/[cz]))),"")'),
    ("vr", "Variabilità dentro l'ora", "", 'IF([hs]="",0,MIN(0.45,0.8*[hs]*MAX(0,1-[hs])+0.5*SQRT((([hs]-IF([hs^]="",[hs],[hs^]))^2+([hs]-IF([hs+]="",[hs],[hs+]))^2)/2)))'),
    ("tr", "Pendenza dentro l'ora", "", "IF([pin]>0,MAX(-1,MIN(1,(N([pin+])-N([pin^]))/2/[pin])),0)"),
    *[(f"k{j}", f"Fattore del quarto {j}", "", f"1+[tr]*({TAU[j - 1]})+({UU[j - 1]}[vr])/SQRT(5)") for j in QUARTI],
    ("tinv", "Tagliata dall'inverter", "kWh", "(" + somma4("MAX(0,[pu]*[k{j}]-a_potenza_ac)") + ")/4"),
    ("pinv", "Uscita dell'inverter", "kW", "[pu]-[tinv]"),
    *[(f"p{j}", f"Produzione, quarto {j}", "kWh", f"(MIN([pu]*[k{j}],a_potenza_ac)-a_k_linea*MIN([pu]*[k{j}],a_potenza_ac)^2)*IF([pu]*[k{j}]>0.7*a_potenza_ac,1-d_perdita_distacchi/100,1)/4") for j in QUARTI],
    ("ac", "Produzione", "kWh", "[p1]+[p2]+[p3]+[p4]"),
    # consumi
    ("tg", "Tipo di giorno", "1-3", "IF(OR(WEEKDAY({PV:T})=1,COUNTIF(a_festivi,{PV:T})>0),3,IF(WEEKDAY({PV:T})=7,2,1))"),
    ("w", "Peso del profilo", "", "[of]*INDEX(d_profili_orari,[ora]+1,a_profilo)*INDEX(a_kg,[tg],a_profilo)*IF(AND(a_modo=1,N(INDEX(d_mesi_chiusi,[mese]))=1),d_consumo_base_chiusura/100,1)"),
    ("mis", "Consumo misurato", "kWh", 'IF(Dati!D{r}="","",Dati!D{r})'),
    ("misv", "Misurato per le medie", "kWh", 'IF([of]=0,"",[mis])'),
    ("mk", "Ora mancante", "0/1", 'IF(AND(a_modo=3,[mis]="",[of]>0),1,0)'),
    ("wm", "Peso delle ore mancanti", "", "[w]*[mk]"),
    ("kh", "Chiave mese-fascia-ora", "", "[kf]*100+[ora]"),
    ("km", "Chiave mese-ora", "", "[mese]*100+[ora]"),
    ("med", "Media delle ore misurate", "kWh", 'IF([mk]=0,0,IF(AND(d_metodo_ore_mancanti<>"media_misurata",INDEX(a_mf_dalle_bollette,[kf])=1),0,'
     "IFERROR(AVERAGEIF(<kh>,[kh],<misv>),IFERROR(AVERAGEIF(<km>,[km],<misv>),IFERROR(AVERAGEIF(<ora>,[ora],<misv>),IFERROR(AVERAGE(<misv>),0))))))"),
    ("cb", "Consumo di base", "kWh", 'IF(a_modo=3,IF([mis]<>"",[mis],IF([mk]=0,0,IF(AND(d_metodo_ore_mancanti<>"media_misurata",INDEX(a_mf_dalle_bollette,[kf])=1),'
     "INDEX(a_mf_resto,[kf])*[w]/INDEX(a_mf_peso_mancante,[kf]),[med]))),IF(a_modo=2,IF(INDEX(a_mf_peso,[kf])>0,"
     "INDEX(a_mf_consumo,[kf])*[w]/INDEX(a_mf_peso,[kf]),0),IF(a_somma_pesi>0,N(d_consumo_annuo)*[w]/a_somma_pesi,0)))"),
    ("v", "Peso della pompa di calore", "", "IF(AND(d_pdc_fabbisogno>0,OR([mese]>=10,[mese]<=4)),[of]*MAX(0,d_pdc_t_base-[t_aria])/MAX(0.3,1+d_pdc_cop_pendenza/100*([t_aria]-7)),0)"),
    ("cq", "Consumo prima degli spostamenti", "kWh", "[cb]*d_fattore_consumi+IF(a_somma_pdc>0,d_pdc_fabbisogno/d_pdc_scop*[v]/a_somma_pdc,0)"),
    ("us", "Spostabile", "kWh", "IF([ac]=0,d_quota_spostabile/100*[cq],0)"),
    ("es", "Spazio nelle ore di sole", "kWh", "IF(d_quota_spostabile>0,MIN(MAX(0,[ac]-[cq]),a_potenza_spostabile),0)"),
    ("ug", "Spostabile nel giorno", "kWh", "IF(d_quota_spostabile>0,INDEX(a_giorni,INT([n]/24)+1,3),0)"),
    ("sg", "Spazio nel giorno", "kWh", "IF(d_quota_spostabile>0,INDEX(a_giorni,INT([n]/24)+1,4),0)"),
    ("c", "Consumo prima dello scaldacqua", "kWh", "IF(OR([ug]=0,[sg]=0),[cq],IF([ac]=0,[cq]-[us]*MIN([ug],[sg])/[ug],[cq]+[es]*MIN([ug],[sg])/[sg]))"),
    # bilancio: quarti d'ora per l'uso diretto
    ("zt", "Consumo dei quattro quarti", "kWh", "IF(a_modo=3," + somma4("N(INDEX(d_curva_quarto_{j},[n]+1))") + ",0)"),
    *[(f"z{j}", f"Quota del quarto {j}", "", f"IF([zt]>0,N(INDEX(d_curva_quarto_{j},[n]+1))/[zt],0.25)") for j in QUARTI],
    ("zm", "Quota più alta", "", "MAX([z1],[z2],[z3],[z4])"),
    *[(f"e{j}", f"Eccedenza, quarto {j}", "kWh", f"MAX(0,[p{j}]-[c]*[z{j}])") for j in QUARTI],
    ("ecc0", "Eccedenza dell'uso diretto", "kWh", "[e1]+[e2]+[e3]+[e4]"),
    ("elim", "Eccedenza oltre il limite", "kWh", somma4("MAX(0,[e{j}]-a_limite/4)")),
    ("npk", "Picco del consumo scoperto", "kW", "4*MAX(0," + ",".join(f"[c]*[z{j}]-[p{j}]" for j in QUARTI) + ")"),
    ("d", "Autoconsumo diretto", "kWh", "[ac]-[ecc0]"),
    ("nn", "Consumo scoperto", "kWh", "MAX(0,[c]-[d])"),
    ("cal0", "Calore già dato nel giorno", "kWh", "IF([ora]=0,0,[cal^])"),
    ("q", "Allo scaldacqua", "kWh", 'IF(a_cop_scaldacqua=0,0,MIN([ecc0],d_diverter_kw,MAX(0,d_acs_giorno-[cal0])/a_cop_scaldacqua))'),
    ("cal", "Calore nel giorno", "kWh", "[cal0]+[q]*a_cop_scaldacqua"),
    ("s1", "Eccedenza", "kWh", "[ecc0]-[q]"),
    ("td", "Tagliata recuperabile", "kWh", "IF(a_dc=1,[tinv],0)"),
    ("lim", "Limite di scarica", "kW", "IF(a_dc=1,IF([td]>0,0,MAX(0,a_potenza_ac-[pinv])),1E+9)"),
    ("car", "In batteria", "kWh", "IF(d_capacita>0,MIN([s1]+[td],a_potenza_batteria,MAX(0,d_capacita-[soc^])/a_eta),0)"),
    ("sca", "Dalla batteria", "kWh", "IF(d_capacita>0,MAX(MIN([nn],a_potenza_batteria,[lim],MAX(0,[soc^]-a_soc_ordinario)*a_eta),"
     "IF(a_picchi=1,MIN(MAX(0,[npk]-d_potenza_impegnata),[nn],a_potenza_batteria,[lim],MAX(0,[soc^]-a_soc_min)*a_eta),0)),0)"),
    ("soc", "Carica della batteria", "kWh", "[soc^]+[car]*a_eta-[sca]/a_eta"),
    ("ecce", "Eccedenza dopo la batteria", "kWh", "[s1]-([car]-MIN([td],[car]))"),
    ("immissione", "Immessa in rete", "kWh", "[ecce]-MIN([ecce],MAX(0,[elim]-[q]-([car]-MIN([td],[car]))))"),
    ("tagliata", "Tagliata", "kWh", "[tinv]-MIN([td],[car])+[ecce]-[immissione]"),
    ("prelievo", "Prelevata", "kWh", "[nn]-[sca]"),
    ("rpk", "Picco di prelievo", "kW", "MAX(0,[npk]-[sca])"),
    ("ipk", "Picco di immissione", "kW", "MIN(a_limite,MAX(0,4*MAX([e1],[e2],[e3],[e4])-[q]-([car]-MIN([td],[car]))))"),
    ("cpk", "Picco di consumo", "kW", "4*[c]*[zm]+[q]"),
    ("autoconsumo", "Autoconsumata", "kWh", "[d]+[q]+[sca]"),
    ("consumo", "Consumo", "kWh", "[c]+[q]"),
    ("mem", "Prelievo dei membri", "kWh", "MAX(0,N(INDEX(d_curva_membri,[n]+1)))"),
    ("cond", "Condivisa", "kWh", "IF(a_scenario<>\"cer\",0,IF(a_curva_membri=1,MIN([immissione],[mem]),[immissione]*d_quota_condivisa/100))"),
    ("pz", "Prezzo zonale", "€/MWh", "N(INDEX(a_mf_pz,[kf]))"),
    ("pzm", "Prezzo zonale mancante", "0/1", 'IF(INDEX(a_mf_pz,[kf])="",1,0)'),
    ("pun", "PUN", "€/MWh", "N(INDEX(a_mf_pun,[kf]))"),
    ("pmk", "Prezzo di mercato", "€/kWh", "INDEX(a_mercato,[fascia])"),
    ("pv", "Parte variabile della tariffa", "€/MWh", "IF([pzm]=1,0,MAX(0,d_tip_soglia-[pz]))"),
    ("i0", "Immessa senza batteria", "kWh", "[s1]-MIN([s1],MAX(0,[elim]-[q]))"),
]
TAGLIE, CAPACITA, DCAC = 6, 8, 6
CONFRONTI = []
for _j in range(1, TAGLIE + 1):
    _e = f"MAX(0,[p{{j}}]*INDEX(d_taglie,{_j})/100-[c]*[z{{j}}])"
    CONFRONTI += [(f"et{_j}", f"Eccedenza, taglia {_j}", "kWh", somma4(_e)), (f"it{_j}", f"Immessa, taglia {_j}", "kWh", f"IF(a_limite>=1E+9,[et{_j}],{somma4(f'MIN({_e},a_limite/4)')})")]
for _j in range(1, CAPACITA + 1):
    _b = f"INDEX(a_cap_kwh,{_j})"
    CONFRONTI += [
        (f"cb{_j}", f"In batteria, capacità {_j}", "kWh", f"IF({_b}>0,MIN([s1]+[td],{_b}/2,MAX(0,{_b}-[sb{_j}^])/a_eta),0)"),
        (f"sb{_j}", f"Carica, capacità {_j}", "kWh", f"[sb{_j}^]+IF({_b}>0,[cb{_j}]*a_eta-MAX(MIN([nn],{_b}/2,[lim],MAX(0,[sb{_j}^]-{_b}*a_soc_ordinario_q)*a_eta),"
         f"IF(a_picchi=1,MIN(MAX(0,[npk]-d_potenza_impegnata),[nn],{_b}/2,[lim],MAX(0,[sb{_j}^]-{_b}*a_soc_min_q)*a_eta),0))/a_eta,0)"),
        (f"ib{_j}", f"Immessa, capacità {_j}", "kWh", f"[s1]-([cb{_j}]-MIN([td],[cb{_j}]))-MIN([s1]-([cb{_j}]-MIN([td],[cb{_j}])),MAX(0,[elim]-[q]-([cb{_j}]-MIN([td],[cb{_j}]))))"),
    ]
# confronto fra inverter: parte sempre dall'inverter di riferimento, così la scelta automatica non torna su se stessa
CONFRONTI += [("xr", "Carico, inverter di riferimento", "%", "IF(a_potenza_rif>0,100*[pin]*d_rendimento_inverter/100/a_potenza_rif,0)"),
              ("relr", "Rendimento relativo, riferimento", "%", next(f for n, _, _, f in IMPIANTO if n == "rel").replace("[x]", "[xr]")),
              ("pur", "Uscita senza limite, riferimento", "kW", "IF(OR([xr]<d_soglia_avvio,[of]=0),0,[pin]*d_rendimento_inverter/100*[relr]/100)")]
for _j in range(1, DCAC + 1):
    _p = f"INDEX(a_dc_pac,{_j})"
    CONFRONTI += [(f"r{_j}{q}", f"Produzione, DC/AC {_j}, quarto {q}", "kWh", f"(MIN([pur]*[k{q}],{_p})-a_k_linea*MIN([pur]*[k{q}],{_p})^2)*IF([pur]*[k{q}]>0.7*{_p},1-d_perdita_distacchi/100,1)/4") for q in QUARTI]
    _e = f"MAX(0,[r{_j}{{j}}]-[cq]*[z{{j}}])"
    CONFRONTI += [(f"ir{_j}", f"Produzione, DC/AC {_j}", "kWh", somma4(f"[r{_j}{{j}}]")), (f"er{_j}", f"Eccedenza, DC/AC {_j}", "kWh", somma4(_e)),
                  (f"ie{_j}", f"Immessa, DC/AC {_j}", "kWh", f"IF(a_limite>=1E+9,[er{_j}],{somma4(f'MIN({_e},a_limite/4)')})")]
_tutte = {c[0]: c for c in IMPIANTO + CONFRONTI}
# prima ciò che non dipende dall'inverter scelto, confronto DC/AC compreso: la scelta automatica legge solo colonne già pronte
_prima = ["pin", "hs", "vr", "tr", *(f"k{q}" for q in QUARTI), *(c[0] for c in IMPIANTO[[c[0] for c in IMPIANTO].index("tg"):[c[0] for c in IMPIANTO].index("cq") + 1]), "zt", *(f"z{q}" for q in QUARTI), "zm",
          "mem", "pz", "pzm", "pun", "pmk", "pv", "xr", "relr", "pur", *(c[0] for c in CONFRONTI if re.fullmatch(r"r\d\d|[ie]r\d|ie\d", c[0]))]
COLONNE = SOLE + _campo(1) + _campo(2) + _campo(3) + [_tutte[n] for n in _prima] + [c for n, c in _tutte.items() if n not in _prima]
LETTERE = {n: lettera(i + 1) for i, (n, *_ ) in enumerate(COLONNE)}


def H(nome: str) -> str:
    return LETTERE[nome]


def R(nome: str, prima: int = RIGA_ORE) -> str:
    """Tutta la colonna oraria (con prima=RIGA_ORE-1: spostata di un'ora indietro)."""
    c = LETTERE[nome]
    return f"${c}${prima}:${c}${prima + ORE - 1}"


def _oraria(f: str) -> str:
    f = re.sub(r"\[(\w+)\^\]", lambda m: LETTERE[m[1]] + "{p}", f)
    f = re.sub(r"\[(\w+)\+\]", lambda m: LETTERE[m[1]] + "{x+1}", f)          # riga dopo
    f = re.sub(r"\[(\w+)\]", lambda m: LETTERE[m[1]] + "{r}", f)
    f = re.sub(r"<(\w+)>", lambda m: R(m[1]) if m[1] in LETTERE else m[0], f)
    return re.sub(r"\{PV:(\w+)\}", r"PV!\1{x-997}", f)


TABELLE_ORE = {"d_irradianza", "d_irradianza_diffusa", "d_temperatura", "d_temperatura_mensile", "d_escursione_mensile", "d_albedo", "d_curva_inverter", "d_profili_orari", "d_mesi_chiusi",
               "d_curva_membri", "d_taglie", "d_curva_quarto_1", "d_curva_quarto_2", "d_curva_quarto_3", "d_curva_quarto_4"}


class Pagina:
    """Riempie la parte alta del foglio, riga per riga."""

    def __init__(self, cartella):
        self.cartella, self.f, self.r = cartella, Foglio("Analisi"), 1
        X = cartella.stili.xf
        self.tit, self.cit = X(grassetto=True, corpo=14, colore=SCURO), X(corpo=8, corsivo=True, colore="FF595959")
        self.gr, self.testa = X(grassetto=True, corpo=10, colore="FFFFFFFF", fondo=SCURO), X(grassetto=True, corpo=8, fondo=MEDIO, a_capo=True, oriz="center")
        self.testa_sx = X(grassetto=True, corpo=8, fondo=MEDIO, a_capo=True)
        self.nome, self.un, self.nota = X(rientro=1), X(colore="FF595959"), X(corpo=8, colore="FF595959")
        self.fmt: dict[str, int] = {}
        self.X = X
        self.grafici: list[tuple[int, int, int, int, str, str]] = []

    def num(self, formato="#,##0", grassetto=False) -> int:
        k = (formato, grassetto)
        if k not in self.fmt:
            self.fmt[k] = self.X(fondo=GRIGIO, bordo=BORDO, formato=formato, oriz="right", grassetto=grassetto)
        return self.fmt[k]

    def sezione(self, titolo: str, livello=True):
        self.r += 1
        for k in range(1, 46):
            self.f.metti(f"{lettera(k)}{self.r}", titolo if k == 1 else None, self.gr)
        self.f.riga(self.r, ht=16)
        self.r += 1

    def voce(self, codice: str | None, etichetta: str, unita: str, formula, formato="#,##0.####", nota="", grassetto=False) -> str:
        r = self.r
        self.f.metti(f"A{r}", etichetta, self.X(rientro=1, grassetto=True) if grassetto else self.nome)
        self.f.metti(f"B{r}", unita, self.un)
        self.f.metti(f"C{r}", formula, self.num(formato, grassetto))
        if nota:
            self.f.metti(f"D{r}", nota, self.nota)
        if codice:
            self.cartella.nome("a_" + codice, f"Analisi!$C${r}")
        self.r += 1
        return f"$C${r}"

    def testata(self, voci: list[str], alta=26):
        for k, t in enumerate(voci, 1):
            self.f.metti(f"{lettera(k)}{self.r}", t, self.testa_sx if k == 1 else self.testa)
        self.f.riga(self.r, ht=alta)
        self.r += 1

    def intervallo(self, codice: str, zona: str):
        self.cartella.nome("a_" + codice, "Analisi!" + re.sub(r"([A-Z]+)(\d+)", r"$\1$\2", zona))


# colonne della tabella dei casi: nome → titolo (l'ordine è quello delle colonne, da C)
CASI_COL = [("kw", "Potenza kWp"), ("pac", "Inverter kW"), ("sp", "Produzione kWh"), ("ad1", "Autocons. FV F1"), ("ad2", "Autocons. FV F2"), ("ad3", "Autocons. FV F3"),
            ("as1", "Da batteria F1"), ("as2", "Da batteria F2"), ("as3", "Da batteria F3"), ("si", "Immessa kWh"), ("sct", "Consumo kWh"), ("scar", "In batteria kWh"),
            ("picco", "Picco evitato kW"), ("v1", "Immessa a prezzo zonale €"), ("m1", "Immessa a mercato €"), ("oe", "Prelievo a PUN €"), ("ic", "Condivisa kWh"),
            ("tv", "Parte variabile €"), ("vp", "Condivisa a prezzo zonale €"), ("mz", "Prezzo zonale mancante"), ("b", "Batteria kWh"), ("cfv", "Costo FV €"), ("cbat", "Costo batteria €"),
            ("fp", "× prezzo"), ("fc", "× costi annui"), ("fv", "× vendita"), ("tasso", "Tasso reale %"), ("cresc", "Crescita prezzo %"),
            # derivate
            ("risd", "Risparmio dal FV €"), ("risb", "Risparmio da batteria €"), ("rispot", "Risparmio potenza €"), ("pz1", "Prezzo medio immessa €/MWh"), ("nb", "Durata batteria anni"), ("kb", "Cambi della batteria"),
            ("crid", "Corrispettivo RID €"), ("pmg", "PMG valido"), ("fn", "Quota oltre l'obbligo"), ("inc", "Tariffa premio €"), ("val", "Valorizzazione €"), ("ccer", "Costo GSE CER €"),
            ("cusf", "CUSf €/MWh"), ("i0", "Investimento €"), ("cost", "Costi annui €"), ("sosti", "Sost. inverter €"), ("sostb", "Sost. batteria €"), ("detr", "Detrazione €/anno"),
            ("iper", "Iperammortamento €"), ("rata", "Rata €"), ("rn", "Tasso nominale"), ("gp", "Crescita nominale prezzo"),
            ("van", "VAN €"), ("tir", "TIR %"), ("pbt", "PBT anni"), ("lcoe", "LCOE €/kWh")]
KC = {n: lettera(3 + i) for i, (n, _) in enumerate(CASI_COL)}
FASI = [("fb", "Fattore batteria"), ("in", "Immessa, kWh"), ("vend", "Vendita e valorizzazione, €"), ("inc", "Tariffa premio, €"), ("cs", "Costi e sostituzioni, €"),
        ("f", "Flusso, €"), ("cum", "Cumulato, €"), ("inv", "Incrocio dello zero, anno")]
A0 = 4                                               # colonna dell'anno 0 nei blocchi dei flussi (D)
FINE_ANNI = lettera(A0 + ANNI)


def casi() -> list[tuple[str, str]]:
    c = [("base", "Caso base"), ("senza", "Stesso caso senza batteria")]
    c += [(f"sc{j}", f"Scenario {j}: tasso e crescita del prezzo") for j in (1, 2, 3)]
    for n, t in (("prezzo", "Prezzo dell'energia"), ("prod", "Energia prodotta"), ("costo", "Costo dell'impianto"), ("costi", "Costi annui"), ("vend", "Valore dell'immessa"), ("tasso", "Tasso di sconto")):
        a, b = ("−1 punto", "+1 punto") if n == "tasso" else ("−10 %", "+10 %") if n == "prod" else ("−20 %", "+20 %")
        c += [(f"{n}_b", f"{t} {a}"), (f"{n}_a", f"{t} {b}")]
    c += [(f"tg{j}", f"Taglia {j}") for j in range(1, TAGLIE + 1)] + [(f"cp{j}", f"Capacità {j}") for j in range(1, CAPACITA + 1)]
    return c + [(f"dc{j}", f"DC/AC {j}") for j in range(1, DCAC + 1)]


def costruisci(cartella) -> tuple[Foglio, dict[str, str], dict[str, str]]:
    p = Pagina(cartella)
    f, voce = p.f, p.voce
    # ---------------------------------------------------------------- testata
    f.metti("A1", "Calcolo FV in autoconsumo – Analisi", p.tit)
    f.metti("A2", f"{FONTE} ({LICENZA}). Qui non si scrive: tutto viene da Dati. Formule: FORMULE.md nel codice pubblico di EuGEnio.", p.cit)
    f.metti("A4", "Controlli", p.X(grassetto=True))
    f.metti("A5", '=IF(C6>0,"Mancano dati indispensabili: i risultati economici restano vuoti","")', p.X(grassetto=True, colore="FFC00000"))
    p.r = 8

    # righe fisse, decise prima perché le formule si citano a vicenda
    n_casi = len(casi())
    # ---------------------------------------------------------------- 1 sintesi
    p.sezione("1 Sintesi")
    s = "IF(a_errori>0,\"\",{})".format
    riga_sintesi = p.r
    voce("produzione", "Energia prodotta nel primo anno", "kWh", f"=SUM({R('ac')})", "#,##0", grassetto=True)
    voce("resa", "Resa", "kWh/kWp", "=IF(a_kwp>0,a_produzione/a_kwp,0)", "#,##0")
    voce("irradiazione", "Irradiazione sul piano dei moduli", "kWh/m²", f"=IF(a_kwp>0,(a_kwp_1*SUM({R('poa1')})+a_kwp_2*SUM({R('poa2')})+a_kwp_3*SUM({R('poa3')}))/a_kwp/1000,0)", "#,##0")
    voce("pr", "Resa rispetto all'ideale (PR)", "-", "=IF(a_irradiazione>0,a_resa/a_irradiazione,0)", "0.000")
    voce("consumo", "Consumo annuo", "kWh", f"=SUM({R('consumo')})", "#,##0", grassetto=True)
    voce("autoconsumo", "Energia autoconsumata", "kWh", f"=SUM({R('autoconsumo')})", "#,##0", "Diretta, scaldacqua e batteria.", True)
    voce("autoconsumo_pct", "Autoconsumo", "% della produzione", "=IF(a_produzione>0,100*a_autoconsumo/a_produzione,0)", "0.0")
    voce("autosufficienza_pct", "Autosufficienza", "% dei consumi", "=IF(a_consumo>0,100*a_autoconsumo/a_consumo,0)", "0.0")
    voce("da_batteria", "di cui dalla batteria", "kWh", f"=SUM({R('sca')})", "#,##0")
    voce("immissione", "Energia immessa in rete", "kWh", f"=SUM({R('immissione')})", "#,##0")
    voce("prelievo", "Energia prelevata dalla rete", "kWh", f"=SUM({R('prelievo')})", "#,##0")
    voce("tagliata", "Energia tagliata", "kWh", f"=SUM({R('tagliata')})", "#,##0", "Dall'inverter o dal limite di immissione.")
    voce("picco_prelievo", "Picco di prelievo", "kW", f"=MAX({R('rpk')})", "#,##0.0", "Media di un quarto d'ora.")
    voce("picco_immissione", "Picco di immissione", "kW", f"=MAX({R('ipk')})", "#,##0.0")
    voce("cicli", "Cicli della batteria", "n./anno", "=IF(d_capacita-a_soc_min>0,a_da_batteria/a_eta/(d_capacita-a_soc_min),0)", "#,##0")
    kb = {n: f"{KC[n]}{{b}}" for n in KC}            # celle della riga base, completate dopo
    base_ref = lambda n: f"${KC[n]}${riga_casi}"
    riga_casi = 0
    posti = p.r
    p.r += 19                                        # le voci economiche si scrivono quando si conosce la riga dei casi
    fine_sintesi = p.r + 1

    # ---------------------------------------------------------------- 2 avvisi (riempiti in fondo)
    p.r = fine_sintesi
    p.sezione("2 Avvisi")
    riga_avvisi = p.r
    p.r += 42

    # ---------------------------------------------------------------- 3 valori usati
    p.sezione("3 Valori usati nel calcolo")
    voce("modo", "Consumi da: 1 annuo, 2 bollette, 3 curva", "", '=IF(d_modo_consumi="curva",3,IF(d_modo_consumi="mensili_fasce",2,IF(d_modo_consumi="annuo",1,IF(COUNT(d_curva_consumi)>0,3,IF(COUNT(d_consumi_f1)+COUNT(d_consumi_f2)+COUNT(d_consumi_f3)>0,2,1)))))', "0",
         "Automatico: la curva se c'è, altrimenti le bollette divise nelle ore con il profilo dell'edificio, altrimenti il consumo annuo.")
    voce("scenario", "Scenario per l'immessa", "", '=IF(d_scenario="","rid",d_scenario)', "@")
    impresa = 'd_tipo_soggetto="impresa"'
    casa = 'OR(d_tipo_soggetto="abitazione_principale",d_tipo_soggetto="altra_abitazione",d_tipo_soggetto="condominio")'
    voce("iva_detraibile", "IVA recuperata", "", f'=IF(d_iva_detraibile<>"",d_iva_detraibile,IF({impresa},"si","no"))', "@")
    voce("imposte", "Imposte sul reddito", "", f'=IF(d_imposte<>"",d_imposte,IF({impresa},"si","no"))', "@")
    voce("tip_tassata", "Tariffa premio tassata", "", f'=IF(d_tip_tassata<>"",d_tip_tassata,IF({impresa},"si","no"))', "@")
    voce("iva_bolletta", "IVA della bolletta", "%", f'=IF(d_iva_bolletta<>"",d_iva_bolletta,IF({casa},10,22))', "0.##")
    voce("detrazione", "Detrazione", "%", '=IF(d_detrazione_aliquota<>"",d_detrazione_aliquota,IF(d_tipo_soggetto="abitazione_principale",IF(d_anno_spesa<=2026,50,36),'
         'IF(OR(d_tipo_soggetto="altra_abitazione",d_tipo_soggetto="condominio"),IF(d_anno_spesa<=2026,36,30),0)))', "0.##")
    for n, c in (("ivab", "a_iva_bolletta"), ("ivai", "d_iva_impianto"), ("ivabt", "d_iva_batteria"), ("ivasv", "d_iva_servizi")):
        voce(n, {"ivab": "IVA: moltiplicatore della bolletta", "ivai": "… dell'impianto", "ivabt": "… della batteria", "ivasv": "… dei servizi"}[n], "-", f'=IF(a_iva_detraibile="si",1,1+{c}/100)', "0.00##")
    voce("prezzo_f1", "Prezzo del prelievo in F1, senza IVA", "€/kWh", "=N(d_prezzo_f1)", "0.0000")
    voce("prezzo_f2", "… in F2", "€/kWh", '=IF(d_prezzo_f2="",a_prezzo_f1,d_prezzo_f2)', "0.0000")
    voce("prezzo_f3", "… in F3", "€/kWh", '=IF(d_prezzo_f3="",a_prezzo_f1,d_prezzo_f3)', "0.0000")
    p.intervallo("prezzi", f"C{p.r - 3}:C{p.r - 1}")
    voce("onere_auto", "Oneri e accisa sull'autoconsumo, con IVA", "€/kWh", "=(N(d_oneri_autoconsumo)*d_quota_oneri_autoconsumo/100+N(d_accisa_autoconsumo))*a_ivab", "0.0000")
    voce("mercato_f1", "Prezzo di mercato in F1", "€/kWh", "=N(d_prezzo_mercato_f1)", "0.0000")
    voce("mercato_f2", "… in F2", "€/kWh", '=IF(d_prezzo_mercato_f2="",a_mercato_f1,d_prezzo_mercato_f2)', "0.0000")
    voce("mercato_f3", "… in F3", "€/kWh", '=IF(d_prezzo_mercato_f3="",a_mercato_f1,d_prezzo_mercato_f3)', "0.0000")
    p.intervallo("mercato", f"C{p.r - 3}:C{p.r - 1}")
    voce("zona", "Zona degli incentivi", "", '=IF(d_zona_incentivi="","sud",d_zona_incentivi)', "@")
    voce("costo_kwp", "Costo dell'impianto", "€/kWp", "=" + _costo("a_kwp"), "#,##0")
    voce("costo_batteria", "Costo della batteria", "€/kWh", "=" + _costo_bat("d_capacita"), "#,##0")
    voce("costi_fissi", "Costi fissi annui", "€/anno", "=" + _fissi("a_kwp"), "#,##0")
    voce("superficie_moduli", "Superficie dei moduli per kWp", "m²/kWp", "=1000/d_potenza_modulo*d_lato_lungo*d_lato_corto/1000000", "0.000")
    voce("costi_una_tantum", "Costi che non dipendono dai kWp", "€", "=d_n_impianti*N(d_costo_fisso)+N(d_costo_connessione)+N(d_costo_quadri)+N(d_costo_sicurezza_tetto)+N(d_costo_strutture)"
         "+N(d_costo_amianto)-N(d_costo_evitato_tetto)", "#,##0")
    voce("p0", "Potenza minima di legge", "kW", '=IF(d_potenza_minima<>"",d_potenza_minima,IF(AND(d_obbligo_attivo="si",N(d_superficie_pianta)>0),MAX(a_k_obbligo,N(d_k_locale))*d_superficie_pianta'
         '*IF(OR(d_edificio_pubblico="si",AND(d_edificio_pubblico="",d_tipo_soggetto="ente_pubblico")),1.1,1),0))', "#,##0.0", "Casi regionali e date particolari: pagina «Obblighi di legge».")
    dt = 'IF(d_data_titolo="",DATE(2026,12,26),DATE(VALUE(LEFT(d_data_titolo,4)),VALUE(MID(d_data_titolo,6,2)),VALUE(RIGHT(d_data_titolo,2))))'
    nuova, demo = 'd_tipo_intervento="nuova_costruzione"', 'd_tipo_intervento="demolizione_ricostruzione"'
    voce("data_titolo", "Data del titolo edilizio", "", "=" + dt, "dd/mm/yyyy")
    voce("k_obbligo", "Coefficiente k", "kW/m²", f"=IF(a_data_titolo>=DATE(2026,8,3),IF(OR({nuova},{demo}),0.05,0.025),IF(a_data_titolo>=DATE(2022,6,13),IF({nuova},0.05,IF({demo},0.025,0)),"
         f"IF(OR({nuova},{demo}),IF(a_data_titolo>=DATE(2017,1,1),1/50,IF(a_data_titolo>=DATE(2014,1,1),1/65,IF(a_data_titolo>=DATE(2012,5,31),1/80,0))),0)))", "0.0000")
    voce("quota_oltre", "Regola «oltre l'obbligo» (1 = si applica)", "", f"=IF(AND(a_p0>0,OR({nuova},{demo})),1,0)", "0")

    p.sezione("4 Calendario e impianto")
    voce("bisestile", "Anno bisestile (il 29 febbraio si salta)", "0/1", "=IF(DAY(DATE(d_anno,3,0))=29,1,0)", "0")
    voce("ora_legale", "Ora legale nei consumi", "0/1", '=IF(d_ora_legale="no",0,1)', "0")
    fm = "(DATE(d_anno,{m},31)-WEEKDAY(DATE(d_anno,{m},31))+1-DATE(d_anno,1,1)-a_bisestile)*24"
    voce("ol_inizio", "Inizio dell'ora legale", "ora dell'anno", "=" + fm.format(m=3) + "+2", "0")
    voce("ol_fine", "Fine dell'ora legale", "ora dell'anno", "=" + fm.format(m=10) + "+3", "0")
    voce("scarto_meteo", "Ore da togliere per leggere il meteo", "h", '=IF(d_riferimento_orario_meteo="utc",1,0)', "0")
    voce("meteo_solare", "Il meteo non segue l'ora legale", "0/1", '=IF(d_riferimento_orario_meteo="civile",0,1)', "0")
    voce("haydavies", "Modello di Hay e Davies al posto di Perez", "0/1", '=IF(d_trasposizione="haydavies",1,0)', "0")
    for k, z in ((1, ""), (2, "_2"), (3, "_3")):
        voce(f"kwp_{k}", f"Campo {k}: potenza", "kWp", f"=N(d_potenza_kwp{z})", "#,##0.0##")
        voce(f"beta_{k}", f"Campo {k}: inclinazione", "rad", f"=RADIANS(N(d_inclinazione{z}))", "0.0000")
        voce(f"gamma_{k}", f"Campo {k}: orientamento", "° da sud", f"=N(d_azimut{z})", "0.0")
        voce(f"ombre_{k}", f"Campo {k}: quota senza ombre", "-", f"=1-N(d_ombre{z})/100", "0.000")
        b = f"MAX(a_beta_{k},0.000001)"
        t1, t2 = f"(SIN({b})+(PI()-{b}-SIN({b}))/(1+COS({b})))", f"(SIN({b})+({b}-SIN({b}))/(1-COS({b})))"
        c = "(4/(3*PI())+(0.5*0.16-0.154)*{t})*{t}/0.16".format
        voce(f"kd_{k}", f"Campo {k}: vetro, luce del cielo", "-", f"=1-EXP(-{c(t=t1)})", "0.0000")
        voce(f"kr_{k}", f"Campo {k}: vetro, luce dal terreno", "-", f"=1-EXP(-{c(t=t2)})", "0.0000")
    voce("kwp", "Potenza dei moduli", "kWp", "=a_kwp_1+a_kwp_2+a_kwp_3", "#,##0.0##", grassetto=True)
    voce("potenza_rif", "Inverter scritto nei dati", "kW", '=IF(d_potenza_ac<>"",d_potenza_ac,a_kwp/d_dc_ac)', "#,##0.0##")
    # senza a_errori, che dipende dall'immessa e quindi dall'inverter
    voce("inverter_scelto", "Inverter scelto dal calcolo", "0/1", '=IF(AND(d_scelta_inverter="ottimizzata",d_prezzo_f1<>"",COUNT(d_irradianza)>0,a_kwp>0,SUM(a_dc_consumo)>0,OR(d_scenario<>"mercato",d_prezzo_mercato_f1<>""),'
         'OR(d_scenario<>"ssp",a_n_ssp=0,AND(SUM(a_dc_mz)=0,COUNT(a_mf_pun)=36))),1,0)', "0", "Zero anche quando mancano i dati per scegliere.")
    voce("potenza_ac", "Potenza dell'inverter", "kW", '=IF(a_inverter_scelto=1,INDEX(a_dc_pac,MATCH(MAX(a_dc_van),a_dc_van,0)),a_potenza_rif)', "#,##0.0##", "Con la scelta ottimizzata: il rapporto con il VAN più alto nella tabella «Moduli e inverter».", True)
    voce("ks", "Quota dopo le perdite di sistema, inverter escluso", "-", "=MIN(1,(1-d_perdite/100)/(d_rendimento_inverter/100))", "0.0000")
    voce("k1", "Poco sole: k1", "-", "=IF(d_gamma>=-0.32,-0.006756,-0.017237)", "0.000000")
    voce("k2", "Poco sole: k2", "-", "=IF(d_gamma>=-0.32,-0.016444,-0.040465)", "0.000000")
    voce("bifacciale", "Fattore di bifaccialità", "-", "=N(d_bifaccialita)", "0.00")
    voce("k_linea", "Perdita della linea per kW", "1/kW", '=IF(AND(N(d_cavo_lunghezza)>0,N(d_cavo_sezione)>0),IF(d_fornitura="monofase",2*0.0225*d_cavo_lunghezza*1000/(d_cavo_sezione*230^2),'
         "0.0225*d_cavo_lunghezza*1000/(d_cavo_sezione*400^2)),0)", "0.000000")
    voce("kc", "Caduta di tensione a piena potenza", "-", "=a_k_linea*a_potenza_ac", "0.0000")
    voce("limite", "Limite di immissione", "kW", '=IF(d_limite_immissione="",1E+9,d_limite_immissione)', '[>=1000000]"nessuno";#,##0.0')
    voce("profilo", "Colonna del profilo", "n.", "=MATCH(d_profilo_f,$C${kg}:$M${kg},0)", "0")
    riga_profilo = p.r - 1
    voce("somma_pesi", "Somma dei pesi del profilo", "", f"=SUM({R('w')})", "#,##0.0")
    voce("somma_pdc", "Somma dei pesi della pompa di calore", "", f"=SUM({R('v')})", "#,##0.0")
    voce("potenza_spostabile", "Potenza spostabile", "kW", '=IF(d_potenza_spostabile="",1E+9,d_potenza_spostabile)', '[>=1000000]"nessun limite";#,##0.0')
    voce("cop_scaldacqua", "Resa dello scaldacqua (0 = non c'è)", "-", '=IF(d_diverter="resistenza",1,IF(d_diverter="scaldacqua_pdc",d_diverter_cop,0))', "0.0#")
    voce("dc", "Batteria in continua", "0/1", '=IF(d_accoppiamento="dc",1,0)', "0")
    voce("eta", "Rendimento di una sola via", "-", "=SQRT(d_rendimento_batteria/100)", "0.0000")
    voce("potenza_batteria", "Potenza della batteria", "kW", '=IF(d_potenza_batteria="",0.5*d_capacita,d_potenza_batteria)', "#,##0.0")
    voce("soc_min_q", "Carica minima", "quota", "=MAX(N(d_soc_minimo),N(d_riserva_emergenza))/100", "0.00")
    voce("soc_min", "Carica minima", "kWh", "=d_capacita*a_soc_min_q", "#,##0.0")
    voce("soc_iniziale", "Carica iniziale", "quota", "=MAX(a_soc_min_q,N(d_soc_iniziale)/100)", "0.00")
    voce("picchi", "Taglio dei picchi attivo", "0/1", '=IF(AND(d_taglio_picchi="si",d_potenza_impegnata<>""),1,0)', "0")
    voce("soc_ordinario_q", "Carica sotto cui non si scarica per l'autoconsumo", "quota", "=IF(a_picchi=1,a_soc_min_q+(1-a_soc_min_q)/2,a_soc_min_q)", "0.00")
    voce("soc_ordinario", "Carica sotto cui non si scarica per l'autoconsumo", "kWh", "=d_capacita*a_soc_ordinario_q", "#,##0.0")
    voce("curva_membri", "C'è la curva dei membri", "0/1", "=IF(COUNT(d_curva_membri)>0,1,0)", "0")
    voce("t_ires", "Aliquota IRES applicata", "-", '=IF(a_imposte="si",d_ires/100,0)', "0.000")
    voce("t_imposte", "Aliquote IRES e IRAP applicate", "-", '=IF(a_imposte="si",(d_ires+d_irap)/100,0)', "0.000")
    # copie dei dati richiamati a ogni ora: così le 8.760 formule leggono celle di questo foglio e il ricalcolo è molto più rapido
    p.r += 1
    p.testata(["Dati richiamati ora per ora", "Nome", "Valore"], 14)
    p.copie = {}
    for n in sorted({x for _, _, _, fo in COLONNE for x in re.findall(r"\bd_\w+", fo)} - TABELLE_ORE):
        f.metti(f"A{p.r}", n[2:].replace("_", " "), p.nome)
        f.metti(f"B{p.r}", n, p.nota)
        f.metti(f"C{p.r}", f'=IF({n}="","",{n})', p.num("General"))
        p.copie[n] = f"$C${p.r}"
        p.r += 1
    p.r += 1
    # Pasqua, festivi, tabelle
    p.testata(["Pasqua (Meeus)", "", *"abcdegjklnq", "giorno"], 14)
    r = p.r
    pas = ["=MOD(d_anno,19)", "=INT(d_anno/100)", "=MOD(d_anno,100)", f"=INT(D{r}/4)", f"=MOD(D{r},4)", f"=INT((8*D{r}+13)/25)", f"=MOD(19*C{r}+D{r}-F{r}-H{r}+15,30)", f"=INT(E{r}/4)", f"=MOD(E{r},4)",
           f"=MOD(32+2*G{r}+2*J{r}-I{r}-K{r},7)", f"=INT((C{r}+11*I{r}+22*L{r})/451)", f"=DATE(d_anno,INT((I{r}+L{r}-7*M{r}+114)/31),MOD(I{r}+L{r}-7*M{r}+114,31)+1)"]
    f.metti(f"A{r}", "Domenica di Pasqua", p.nome)
    for i, x in enumerate(pas):
        f.metti(f"{lettera(3 + i)}{r}", x, p.num("dd/mm/yyyy" if i == 11 else "0"))
    pasqua = f"$N${r}"
    p.r += 1
    r = p.r
    f.metti(f"A{r}", "Giorni festivi dell'anno", p.nome)
    quattro = 'OR(d_festivo_4_ottobre="si",AND(d_festivo_4_ottobre="",d_anno>=2026))'
    for i in range(14):
        x = f"INDEX(d_festivi,{i + 1})"
        f.metti(f"{lettera(3 + i)}{r}", f'=IF({x}="","",IF({x}="pasquetta",{pasqua}+1,IF(AND({x}="10-04",NOT({quattro})),"",DATE(d_anno,VALUE(LEFT({x},2)),VALUE(RIGHT({x},2))))))', p.num("dd/mm/yyyy"))
    p.intervallo("festivi", f"C{r}:P{r}")
    p.r += 2
    p.testata(["Peso dei giorni per profilo (valori indicativi EuGEnio)", "", *PROFILI], 14)
    kg = p.r - 1
    f.celle[riga_profilo][3] = (f.celle[riga_profilo][3][0], "f", f"MATCH(d_profilo_f,$C${kg}:$M${kg},0)")
    for i, t in enumerate(("lunedì-venerdì", "sabato", "domenica e festivi")):
        f.metti(f"A{p.r}", t, p.nome)
        for j, x in enumerate(KG[i]):
            f.metti(f"{lettera(3 + j)}{p.r}", x, p.num("0.00"))
        p.r += 1
    p.intervallo("kg", f"C{kg + 1}:M{kg + 3}")
    p.r += 1
    p.testata(["Coefficienti di Perez 1990", "riga", "ε da", "F11", "F12", "F13", "F21", "F22", "F23"], 14)
    for i, x in enumerate(PEREZ):
        f.metti(f"B{p.r}", i + 1, p.num("0"))
        for j, y in enumerate(x):
            f.metti(f"{lettera(3 + j)}{p.r}", y, p.num("0.000"))
        p.r += 1
    p.intervallo("perez", f"C{p.r - 8}:I{p.r - 1}")

    # ---------------------------------------------------------------- 5 mesi e fasce
    p.sezione("5 Bilancio per mese e per fascia")
    col_m = [("ac", "Produzione kWh"), ("consumo", "Consumo kWh"), ("d", "Autocons. diretto kWh"), ("q", "Scaldacqua kWh"), ("sca", "Da batteria kWh"), ("immissione", "Immessa kWh"), ("tagliata", "Tagliata kWh"),
             ("prelievo", "Prelevata kWh"), ("cond", "Condivisa kWh")]
    p.testata(["Mese", "", *[t for _, t in col_m], "Autosuff. %", "Bilancio mensile kWh", "Irradiazione sul piano kWh/m²", "Misurata / simulata %"])
    m0 = p.r
    for m in range(12):
        r = p.r
        f.metti(f"A{r}", MESI[m], p.nome)
        f.metti(f"B{r}", m + 1, p.num("0"))
        for j, (n, _) in enumerate(col_m):
            f.metti(f"{lettera(3 + j)}{r}", f"=SUMIF({R('mese')},$B{r},{R(n)})", p.num())
        f.metti(f"L{r}", f"=IF(D{r}>0,100*(E{r}+F{r}+G{r})/D{r},0)", p.num("0.0"))
        f.metti(f"M{r}", f"=MIN(C{r},D{r})", p.num())
        f.metti(f"N{r}", f"=IF(a_kwp>0,(a_kwp_1*SUMIF({R('mese')},$B{r},{R('poa1')})+a_kwp_2*SUMIF({R('mese')},$B{r},{R('poa2')})+a_kwp_3*SUMIF({R('mese')},$B{r},{R('poa3')}))/a_kwp/1000,0)", p.num("0.0"))
        f.metti(f"O{r}", f'=IF(OR(INDEX(d_produzione_misurata,{m + 1})="",C{r}=0),"",100*INDEX(d_produzione_misurata,{m + 1})/C{r})', p.num("0.0"))
        p.r += 1
    f.metti(f"A{p.r}", "Anno", p.X(rientro=1, grassetto=True))
    for j in (*range(3, 12), 13, 14):
        f.metti(f"{lettera(j)}{p.r}", f"=SUM({lettera(j)}{m0}:{lettera(j)}{m0 + 11})", p.num("#,##0", True))
    f.metti(f"L{p.r}", f"=IF(D{p.r}>0,100*(E{p.r}+F{p.r}+G{p.r})/D{p.r},0)", p.num("0.0", True))
    f.metti(f"D{p.r + 1}", None)
    p.cartella.nome("a_bilancio_mensile", f"Analisi!$M${p.r}")
    p.r += 1
    f.metti(f"A{p.r}", "Il «bilancio mensile» (quello di Legge 10) compensa giorno e notte e fa sembrare più alto l'autoconsumo: vale quello orario.", p.nota)
    p.r += 2
    p.testata(["Fascia", "", "Consumo kWh", "Autocons. FV kWh", "Da batteria kWh", "Immessa kWh", "Prelevata kWh"])
    fa0 = p.r
    for k in (1, 2, 3):
        r = p.r
        f.metti(f"A{r}", f"F{k}", p.nome)
        for j, n in enumerate(("consumo", None, "sca", "immissione", "prelievo")):
            x = f"SUMIF({R('fascia')},{k},{{}})".format
            f.metti(f"{lettera(3 + j)}{r}", "=" + (x(R(n)) if n else f"{x(R('d'))}+{x(R('q'))}"), p.num())
        p.r += 1
    g_mesi = p.r + 1
    p.r += 21

    # ---------------------------------------------------------------- 6 mesi e fasce, prezzi
    p.sezione("6 Mesi e fasce: ricostruzione dei consumi e prezzi")
    p.testata(["Mese e fascia", "Mese", "Fascia", "Bolletta kWh", "Ore", "Peso", "Misurati kWh", "Ore mancanti", "Peso mancante", "Consumo usato kWh", "Da ricostruire kWh", "Prezzo zonale €/MWh", "PUN €/MWh",
               "Immessa kWh", "Condivisa kWh", "Prelevata kWh", "Tariffa premio €/MWh", "Ore dalle bollette"])
    k0 = p.r
    k1 = k0 + 35
    for m in range(12):
        for fa in (1, 2, 3):
            r, k = p.r, m * 3 + fa
            f.metti(f"A{r}", f"{MESI[m]} F{fa}", p.nome)
            f.metti(f"B{r}", m + 1, p.num("0"))
            f.metti(f"C{r}", fa, p.num("0"))
            sif = lambda n: f"=SUMIF({R('kf')},{k},{R(n)})"
            f.metti(f"D{r}", f'=IF(INDEX(d_consumi_f{fa},{m + 1})="","",INDEX(d_consumi_f{fa},{m + 1}))', p.num())
            f.metti(f"E{r}", sif("of"), p.num())
            f.metti(f"F{r}", sif("w"), p.num("#,##0.0"))
            f.metti(f"G{r}", sif("mis"), p.num())
            f.metti(f"H{r}", sif("mk"), p.num())
            f.metti(f"I{r}", sif("wm"), p.num("#,##0.0"))
            zf, zd, ze = f"$C${k0}:$C${k1}", f"$D${k0}:$D${k1}", f"$E${k0}:$E${k1}"
            f.metti(f"J{r}", f'=IF(D{r}<>"",D{r},IF(SUMIFS({ze},{zf},C{r},{zd},">=0")>0,SUMIFS({zd},{zf},C{r})/SUMIFS({ze},{zf},C{r},{zd},">=0")*E{r},0))', p.num())
            f.metti(f"K{r}", f"=MAX(0,N(D{r})-G{r})", p.num())
            f.metti(f"R{r}", f'=IF(AND(D{r}<>"",N(D{r})>=G{r},I{r}>0),1,0)', p.num("0"))
            f.metti(f"L{r}", f'=IF(INDEX(d_prezzi_zonali_mf,{fa},{m + 1})<>"",INDEX(d_prezzi_zonali_mf,{fa},{m + 1}),IF(d_prezzo_zonale<>"",d_prezzo_zonale,""))', p.num("#,##0.00"))
            f.metti(f"M{r}", f'=IF(INDEX(d_pun_mf,{fa},{m + 1})<>"",INDEX(d_pun_mf,{fa},{m + 1}),IF(d_pun<>"",d_pun,""))', p.num("#,##0.00"))
            f.metti(f"N{r}", sif("immissione"), p.num())
            f.metti(f"O{r}", sif("cond"), p.num())
            f.metti(f"P{r}", sif("prelievo"), p.num())
            f.metti(f"Q{r}", f"=IF(AND(a_scenario=\"cer\",a_kwp<=1000),(MIN(a_tip_tetto,a_tip_base+IF(L{r}=\"\",0,MAX(0,d_tip_soglia-N(L{r}))))+a_tip_zona)*a_tip_riduzione*$" + KC["fn"] + "${casi0},0)", p.num("#,##0.00"))
            p.r += 1
    for n, c in (("bolletta", "D"), ("peso", "F"), ("peso_mancante", "I"), ("consumo", "J"), ("resto", "K"), ("pz", "L"), ("pun", "M"), ("dalle_bollette", "R")):
        p.intervallo("mf_" + n, f"{c}{k0}:{c}{k1}")
    p.r += 1
    voce("manca_pz", "Manca il prezzo zonale in un mese con immissione", "0/1", f'=IF(SUMPRODUCT(({R("immissione")}>0)*{R("pzm")})>0,1,0)', "0")
    voce("tip_base", "Tariffa premio: base", "€/MWh", "=" + _tip("a_kwp", 2, "d_tip_base"), "#,##0.0")
    voce("tip_tetto", "Tariffa premio: tetto", "€/MWh", "=" + _tip("a_kwp", 3, "d_tip_tetto"), "#,##0.0")
    voce("tip_zona", "Tariffa premio: aggiunta di zona", "€/MWh", '=IF(d_tip_zona<>"",d_tip_zona,IF(a_zona="nord",10,IF(a_zona="centro",4,0)))', "#,##0.0")
    voce("tip_riduzione", "Tariffa premio: quota dopo il contributo", "-", "=1-0.5*MIN(N(d_contributo),40)/40*(1-N(d_quota_enti_esenti)/100)", "0.000")
    voce("valorizzazione", "Valorizzazione ARERA, parte fissa", "€/MWh", '=N(d_valorizzazione)+IF(d_configurazione="gruppo",N(d_valorizzazione_gruppo),0)', "#,##0.00")
    voce("perdite_evitate", "Valorizzazione ARERA, perdite evitate", "del prezzo zonale", '=IF(d_configurazione="gruppo",IF(d_perdite_evitate<>"",d_perdite_evitate,IF(a_kwp<=100,2.6,1.2))/100,0)', "0.000")
    voce("n_tip", "Anni di tariffa premio", "anni", "=MAX(0,d_durata_tip-IF(OR(d_data_adesione=\"\",d_data_esercizio=\"\"),0,INT((" + _data("d_data_adesione") + "-" + _data("d_data_esercizio") + ")/365.25)))", "0")
    voce("n_ssp", "Anni residui di scambio sul posto", "anni", '=IF(OR(d_ssp_prima_firma="",d_data_esercizio=""),0,MAX(0,15-INT((' + _data("d_data_esercizio") + "-" + _data("d_ssp_prima_firma") + ")/365.25)))", "0")
    voce("ferx", "Tariffa FER X", "€/MWh", '=IF(d_ferx_prezzo<>"",d_ferx_prezzo,INDEX(d_tab_ferx,2,MATCH(a_zona,INDEX(d_tab_ferx,1,0),0)))+IF(d_ferx_amianto="si",27,0)', "#,##0.0")
    voce("ferx_riduzione", "Tariffa FER X: quota dopo il contributo", "-", "=1-0.35*MIN(N(d_contributo),40)/40", "0.000")

    # ---------------------------------------------------------------- 7 casi
    p.sezione("7 Casi economici: una riga per caso (energie e costi del primo anno, risultati)")
    p.testata(["Caso", "Sigla", *[t for _, t in CASI_COL]], 38)
    riga_casi = p.r
    r_dc = riga_casi + [n for n, _ in casi()].index("dc1")
    for sigla, col in (("dc_pac", "pac"), ("dc_van", "van"), ("dc_mz", "mz"), ("dc_consumo", "sct")):
        p.intervallo(sigla, f"{KC[col]}{r_dc}:{KC[col]}{r_dc + DCAC - 1}")
    elenco = casi()
    blocco0 = 0
    righe = {n: riga_casi + i for i, (n, _) in enumerate(elenco)}
    p.r += len(elenco)
    casi_fine = p.r - 1
    dopo_casi = p.r

    # sostituzioni rimaste in sospeso
    for riga in f.celle.values():
        for k, c in list(riga.items()):
            if c[1] == "f" and "{casi0}" in c[2]:
                riga[k] = (c[0], "f", c[2].replace("{casi0}", str(riga_casi)))

    # ---------------------------------------------------------------- 8 flussi del caso base, voce per voce
    p.sezione("8 Flussi del caso base, anno per anno (euro correnti)")
    voci_f = ["Anno", "", "Calo dei moduli", "Batteria", "Prodotta kWh", "Autocons. kWh", "Immessa kWh", "Prelevata kWh", "Risparmio €", "Vendita €", "Tariffa premio €", "Valorizzazione €", "Detrazione €", "Altro €",
              "Costi annui €", "Sostituzioni €", "Fine vita €", "Ammortam.", "Base imponibile €", "Interessi €", "IRAP €", "IRES €", "Prima del debito €", "Rata €", "Flusso €", "Cumulato €", "Attualizzato €", "Cum. attual. €", "DSCR"]
    p.testata(voci_f)
    ff0 = p.r
    B = base = lambda n: f"${KC[n]}${riga_casi}"
    for n in range(ANNI + 1):
        r, q = p.r, p.r - 1
        vivo = lambda x: f"=IF($B{r}>d_vita,0,{x})"
        f.metti(f"A{r}", None, p.nome)
        f.metti(f"B{r}", n, p.num("0"))
        if n == 0:
            f.metti(f"A{r}", "Investimento", p.nome)
            f.metti(f"W{r}", f"=-{B('i0')}", p.num())
            f.metti(f"Y{r}", f"=-{B('i0')}*(1-N(d_quota_debito)/100)", p.num())
            f.metti(f"Z{r}", f"=Y{r}", p.num())
            f.metti(f"AA{r}", f"=Y{r}", p.num())
            f.metti(f"AB{r}", f"=Y{r}", p.num())
        else:
            ii = f"(1+d_inflazione/100)^({n}-1)"
            ip = f"((1+d_inflazione/100)*(1+d_crescita_prezzo/100))^({n}-1)"
            c = {"C": "1" if n == 1 else f"(1-d_degrado_1/100)*(1-d_degrado/100)^({n}-2)", "D": f"(1-N(d_degrado_batteria)/100)^({n}-1-{B('nb')}*MIN(INT(({n}-1)/{B('nb')}),{B('kb')}))",
                 "E": f"{B('sp')}*C{r}", "F": f"({B('ad1')}+{B('ad2')}+{B('ad3')})*C{r}+({B('as1')}+{B('as2')}+{B('as3')})*D{r}", "G": f"MAX(0,{B('si')}*C{r}+{B('scar')}*(C{r}-D{r}))",
                 "H": f"MAX(0,{B('sct')}-F{r})", "I": f"({B('risd')}*C{r}+{B('risb')}*D{r}+{B('rispot')})*{ip}", "J": _vendita(B, f"G{r}", f"H{r}", str(n)),
                 "K": f"IF(AND(a_scenario=\"cer\",{n}<=a_n_tip,{B('si')}>0),{B('inc')}*G{r}/{B('si')},0)", "L": f"IF({B('si')}>0,{B('val')}*G{r}/{B('si')}*{ii},0)",
                 "M": f"IF({n}<=d_detrazione_rate,{B('detr')},0)", "N": f"IF({n}<=N(d_altro_beneficio_anni),N(d_altro_beneficio),0)", "O": f"{B('cost')}*{ii}+{B('ccer')}",
                 "P": f"{_sost(B, str(n))}*{ii}",
                 "Q": f"IF({n}=d_vita,N(d_valore_residuo)/100*{B('cfv')}-N(d_costo_smaltimento)*{B('kw')}*{ii},0)", "R": f"MAX(0,MIN(d_ammortamento/100,1-d_ammortamento/100*({n}-1)))",
                 "S": f"I{r}+J{r}+L{r}+N{r}+IF(a_tip_tassata=\"si\",K{r},0)-O{r}-P{r}+Q{r}-{B('i0')}*R{r}", "T": _interessi(B, str(n)),
                 "U": f"IF(a_imposte=\"si\",d_irap/100*S{r},0)", "V": f"IF(a_imposte=\"si\",d_ires/100*(S{r}-T{r}-{B('iper')}*R{r}),0)",
                 "W": f"I{r}+J{r}+K{r}+L{r}+M{r}+N{r}-O{r}-P{r}+Q{r}-U{r}-V{r}", "X": f"IF({n}<=d_durata_debito,{B('rata')},0)", "Y": f"W{r}-X{r}", }
            for k, x in c.items():
                f.metti(f"{k}{r}", vivo(x), p.num("0.0000" if k in "CDR" else "#,##0"))
            f.metti(f"Z{r}", f"=Z{q}+Y{r}", p.num())
            f.metti(f"AA{r}", f"=Y{r}/(1+{B('rn')})^{n}", p.num())
            f.metti(f"AB{r}", f"=AB{q}+AA{r}", p.num())
            f.metti(f"AC{r}", f'=IF(X{r}>0,W{r}/X{r},"")', p.num("0.00"))
        p.r += 1
    ff1 = p.r - 1
    g_flussi = p.r + 1
    p.r += 21

    # ---------------------------------------------------------------- 9 confronti
    p.sezione("9 Confronti: taglia, batteria, inverter, sensibilità")
    Cc = lambda n, c: f"${KC[c]}${righe[n]}"
    aut = lambda n: "+".join(Cc(n, c) for c in ("ad1", "ad2", "ad3", "as1", "as2", "as3"))
    vuoto_se = lambda x: f'=IF(a_errori>0,"",{x})'
    p.testata(["Taglia dell'impianto (solo FV)", "% della potenza", "kWp", "Prodotta kWh", "Autoconsumo %", "Autosufficienza %", "Immessa kWh", "Investimento €", "VAN €", "TIR %", "PBT anni", "Potenza minima di legge kW"])
    t0 = p.r
    for j in range(1, TAGLIE + 1):
        n, r = f"tg{j}", p.r
        f.metti(f"A{r}", f"Taglia {j}", p.nome)
        for c, x, fm in (("B", f"=INDEX(d_taglie,{j})", "0"), ("C", f"={Cc(n, 'kw')}", "#,##0.0"), ("D", f"={Cc(n, 'sp')}", "#,##0"), ("E", f"=IF(D{r}>0,100*({aut(n)})/D{r},0)", "0.0"),
                         ("F", f"=IF({Cc(n, 'sct')}>0,100*({aut(n)})/{Cc(n, 'sct')},0)", "0.0"), ("G", f"={Cc(n, 'si')}", "#,##0"), ("H", vuoto_se(Cc(n, "i0")), "#,##0"), ("I", vuoto_se(Cc(n, "van")), "#,##0"),
                         ("J", vuoto_se(Cc(n, "tir")), "0.0"), ("K", vuoto_se(Cc(n, "pbt")), "0.0"), ("L", "=a_p0", "#,##0.0")):
            f.metti(f"{c}{r}", x, p.num(fm))
        p.r += 1
    t1 = p.r - 1
    p.r += 1
    p.testata(["Capacità della batteria", "kWh per kWp", "kWh", "Dalla batteria kWh", "Cicli/anno", "Autoconsumo %", "Autosufficienza %", "Costo della batteria €", "Risparmio e vendita anno 1 €", "Valore marginale €/kWh", "VAN €", "PBT anni"])
    b0 = p.r
    for j in range(1, CAPACITA + 1):
        n, r = f"cp{j}", p.r
        f.metti(f"A{r}", f"Capacità {j}", p.nome)
        sc = "+".join(Cc(n, c) for c in ("as1", "as2", "as3"))
        for c, x, fm in (("B", f"=INDEX(d_capacita_confronto,{j})", "0.00"), ("C", f"=B{r}*a_kwp", "#,##0.0"), ("D", f"={sc}", "#,##0"), ("E", f"=IF(C{r}>0,D{r}/a_eta/(C{r}*(1-a_soc_min_q)),0)", "#,##0"),
                         ("F", f"=IF({Cc(n, 'sp')}>0,100*({aut(n)})/{Cc(n, 'sp')},0)", "0.0"), ("G", f"=IF({Cc(n, 'sct')}>0,100*({aut(n)})/{Cc(n, 'sct')},0)", "0.0"), ("H", f"={Cc(n, 'cbat')}", "#,##0"),
                         ("I", vuoto_se(f"{Cc(n, 'risd')}+{Cc(n, 'risb')}+{Cc(n, 'rispot')}+{lettera(A0 + 1)}{{v{n}}}+{lettera(A0 + 1)}{{i{n}}}"), "#,##0"),
                         ("J", '=""' if j == 1 else f'=IF(OR(a_errori>0,C{r}<=C{r - 1}),"",(I{r}-I{r - 1})/(C{r}-C{r - 1}))', "#,##0.00"), ("K", vuoto_se(Cc(n, "van")), "#,##0"), ("L", vuoto_se(Cc(n, "pbt")), "0.0")):
            f.metti(f"{c}{r}", x, p.num(fm))
        p.r += 1
    b1 = p.r - 1
    p.r += 1
    p.testata(["Moduli e inverter (solo FV)", "DC/AC", "Inverter kW", "Prodotta kWh", "Tagliata kWh", "Tagliata %", "Investimento €", "VAN €"])
    d0 = p.r
    for j in range(1, DCAC + 1):
        n, r = f"dc{j}", p.r
        f.metti(f"A{r}", f"Rapporto {j}", p.nome)
        for c, x, fm in (("B", f"=INDEX(d_dc_ac_confronto,{j})", "0.00"), ("C", f"={Cc(n, 'pac')}", "#,##0.0"), ("D", f"={Cc(n, 'sp')}", "#,##0"), ("E", "=(" + "+".join(f"SUMPRODUCT(({R('pur')}*{R('k%d' % q)}>C{r})*({R('pur')}*{R('k%d' % q)}-C{r}))" for q in QUARTI) + ")/4", "#,##0"),
                         ("F", f"=IF(D{r}+E{r}>0,100*E{r}/(D{r}+E{r}),0)", "0.0"), ("G", vuoto_se(Cc(n, "i0")), "#,##0"), ("H", vuoto_se(Cc(n, "van")), "#,##0")):
            f.metti(f"{c}{r}", x, p.num(fm))
        p.r += 1
    d1 = p.r - 1
    p.r += 1
    p.testata(["Sensibilità del VAN", "Variazione", "VAN basso €", "VAN alto €", "Differenza dal base, basso €", "Differenza dal base, alto €"])
    s0 = p.r
    for n, t, v in (("prezzo", "Prezzo dell'energia", "±20 %"), ("prod", "Energia prodotta", "±10 %"), ("costo", "Costo dell'impianto", "±20 %"), ("costi", "Costi annui", "±20 %"),
                    ("vend", "Valore dell'energia immessa", "±20 %"), ("tasso", "Tasso di sconto", "±1 punto")):
        r = p.r
        f.metti(f"A{r}", t, p.nome)
        f.metti(f"B{r}", v, p.num("@"))
        f.metti(f"C{r}", vuoto_se(Cc(n + "_b", "van")), p.num())
        f.metti(f"D{r}", vuoto_se(Cc(n + "_a", "van")), p.num())
        f.metti(f"E{r}", f'=IF(C{r}="","",C{r}-{B("van")})', p.num())
        f.metti(f"F{r}", f'=IF(D{r}="","",D{r}-{B("van")})', p.num())
        p.r += 1
    s1 = p.r - 1
    p.r += 1
    # batteria da sola
    p.testata(["La sola batteria (con meno senza)", "", "Valore"], 14)
    fr = lambda n, x: f"${lettera(A0)}{{{x}{n}}}:${FINE_ANNI}{{{x}{n}}}"
    voce("bat_van", "VAN della batteria", "€", f'=IF(OR(a_errori>0,d_capacita=0),"",{B("van")}-{Cc("senza", "van")})', "#,##0")
    diff = p.r + 1
    voce("bat_tir", "TIR della batteria", "%", f'=IF(OR(a_errori>0,d_capacita=0),"",{_tir(f"$D${diff + 1}:${FINE_ANNI}${diff + 1}", f"$D${diff + 1}")})', "0.0")
    voce("bat_pbt", "Ritorno della batteria", "anni", f'=IF(OR(a_errori>0,d_capacita=0),"",{_pbt(f"$E${diff + 3}:${FINE_ANNI}${diff + 3}", f"${FINE_ANNI}${diff + 2}")})', "0.0")
    f.metti(f"A{p.r}", "Differenza dei flussi, €", p.nome)
    f.metti(f"A{p.r + 1}", "Cumulato, €", p.nome)
    f.metti(f"A{p.r + 2}", "Incrocio dello zero, anno", p.nome)
    for n in range(ANNI + 1):
        c, q = lettera(A0 + n), lettera(A0 + n - 1)
        f.metti(f"{c}{p.r}", f"={c}{{fbase}}-{c}{{fsenza}}", p.num())
        f.metti(f"{c}{p.r + 1}", f"={c}{p.r}" if n == 0 else f"={q}{p.r + 1}+{c}{p.r}", p.num())
        f.metti(f"{c}{p.r + 2}", '=""' if n == 0 else f'=IF(AND({c}{p.r + 1}>=0,{q}{p.r + 1}<0),{n}-1-{q}{p.r + 1}/{c}{p.r},"")', p.num("0.0"))
    if diff + 1 != p.r:
        raise SystemExit("righe della batteria da sola")
    p.r += 3
    voce("cap_suggerita", "Capacità suggerita dai consumi serali", "kWh", None, "#,##0", "La minore tra la mediana delle eccedenze di un giorno e quella dei prelievi senza sole, senza batteria.")
    riga_sugg = p.r - 1
    g_conf = p.r + 1
    p.r += 41

    # ---------------------------------------------------------------- 10 terzo investitore
    p.sezione("10 Terzo investitore: l'impianto lo paga un altro (euro correnti)")
    p.testata(["Ipotesi di prezzo al cliente", "", "1", "2", "3"], 14)
    pt0 = p.r
    for k in (1, 2, 3):
        f.metti(f"A{p.r}", f"Prezzo in F{k}", p.nome)
        f.metti(f"B{p.r}", "€/kWh", p.un)
        f.metti(f"C{p.r}", f'=IF(d_ppa_modo="prezzo",N(d_ppa_prezzo),a_prezzo_f{k}*(1-N(d_ppa_sconto)/100))', p.num("0.0000"))
        for j, c in ((1, "D"), (2, "E")):
            f.metti(f"{c}{p.r}", f'=IF(INDEX(d_ppa_prezzi_ipotesi,{k},{j})<>"",INDEX(d_ppa_prezzi_ipotesi,{k},{j}),a_prezzo_f{k}*(1-N(d_ppa_sconto_{j + 1})/100))', p.num("0.0000"))
        p.r += 1
    zA = f"$D${fa0}:$D${fa0 + 2}+$E${fa0}:$E${fa0 + 2}"
    voce("ppa_quota", "Quota di autoconsumo coperta dal contratto", "-", "=IF(a_autoconsumo>0,MIN(1,d_ppa_quota_max/100*a_consumo/a_autoconsumo),0)", "0.000")
    rt = {}
    for et, un, fo, k in (("Risparmio del cliente, anno 1", "€", "a_ppa_quota*SUMPRODUCT({zA},a_prezzi-{c}{a}:{c}{b})*a_ivab", "cli"), ("Ricavo del terzo dal cliente, anno 1", "€", "a_ppa_quota*SUMPRODUCT({zA},{c}{a}:{c}{b})", "ric"),
                          ("VAN del terzo", "€", None, "van"), ("TIR del terzo", "%", None, "tir"), ("Ritorno del terzo", "anni", None, "pbt")):
        f.metti(f"A{p.r}", et, p.nome)
        f.metti(f"B{p.r}", un, p.un)
        rt[k] = p.r
        for c in "CDE":
            if fo:
                f.metti(f"{c}{p.r}", "=IF(a_errori>0,\"\"," + fo.format(zA=zA, c=c, a=pt0, b=pt0 + 2) + ")", p.num())
        p.r += 1
    f.metti(f"A{p.r}", "Anno", p.nome)
    for n in range(ANNI + 1):
        f.metti(f"{lettera(A0 + n)}{p.r}", n, p.num("0"))
    ra = p.r
    p.r += 1
    for j, c in enumerate("CDE"):
        for i, t in enumerate(("Flusso del terzo, ipotesi {}", "Cumulato", "Incrocio dello zero")):
            f.metti(f"A{p.r + i}", t.format(j + 1) if i == 0 else t, p.nome)
        for n in range(ANNI + 1):
            col, q, r = lettera(A0 + n), lettera(A0 + n - 1), p.r
            L = ff0 + n
            if n == 0:
                x = f"=-({B('cfv')}+{B('cbat')})*(1-N(d_contributo)/100)"
            else:
                iv = "/a_ivasv"                      # costi senza IVA; sostituzione della batteria e dell'inverter comprese
                somma = (f"N({c}${rt['ric']})*((1+d_inflazione/100)*(1+d_crescita_prezzo/100))^({n}-1)*$F{L}/MAX(0.000001,a_autoconsumo)+$J{L}+$K{L}+$L{L}-({B('cost')}{iv}*(1+d_inflazione/100)^({n}-1)+{B('ccer')})"
                         f"-{_sost(B, str(n), iv, '/a_ivabt')}"
                         f"*(1+d_inflazione/100)^({n}-1)+$Q{L}-N(d_affitto_tetto)*(1+d_inflazione/100)^({n}-1)")
                x = f"=IF({n}>d_vita,0,({somma})*(1-(d_ires+d_irap)/100)+(d_ires+d_irap)/100*({B('cfv')}+{B('cbat')})*(1-N(d_contributo)/100)*$R{L})"
            f.metti(f"{col}{r}", x, p.num())
            f.metti(f"{col}{r + 1}", f"={col}{r}" if n == 0 else f"={q}{r + 1}+{col}{r}", p.num())
            f.metti(f"{col}{r + 2}", '=""' if n == 0 else f'=IF(AND({col}{r + 1}>=0,{q}{r + 1}<0),{n}-1-{q}{r + 1}/{col}{r},"")', p.num("0.0"))
        z = f"$D${p.r}:${FINE_ANNI}${p.r}"
        f.metti(f"{c}{rt['van']}", vuoto_se(f"SUMPRODUCT({z}/(1+{B('rn')})^$D${ra}:${FINE_ANNI}${ra})"), p.num())
        f.metti(f"{c}{rt['tir']}", vuoto_se(_tir(z, f"$D${p.r}")), p.num("0.0"))
        zi = f"$E${p.r + 2}:${FINE_ANNI}${p.r + 2}"
        f.metti(f"{c}{rt['pbt']}", vuoto_se(_pbt(zi, f"${FINE_ANNI}${p.r + 1}")), p.num("0.0"))
        p.r += 3

    # ---------------------------------------------------------------- 11 ambiente e verifiche
    p.sezione("11 Ambiente, obbligo e verifiche tecniche")
    voce("co2_evitata", "CO₂ evitata nel primo anno", "t", "=(a_autoconsumo*d_co2_rete+a_immissione*N(d_co2_immessa))/1000000", "#,##0.0")
    voce("co2_netta", "CO₂ che resta: prelievo meno immissione", "t", "=(a_prelievo*d_co2_rete-a_immissione*N(d_co2_immessa))/1000000", "#,##0.0")
    voce("co2_alternativa", "CO₂ evitata con il secondo fattore", "t", '=IF(d_co2_alternativo="","",a_produzione*d_co2_alternativo/1000000)', "#,##0.0")
    voce("tep", "Energia primaria risparmiata", "tep", "=a_produzione*d_tep/1000", "#,##0.0")
    voce("ep_nren", "Energia primaria non rinnovabile", "MWh", "=a_produzione*d_fp_nren/1000", "#,##0")
    voce("ep_tot", "Energia primaria totale", "MWh", "=a_produzione*d_fp_tot/1000", "#,##0")
    voce("ritorno_energetico", "Ritorno energetico", "anni", '=IF(OR(d_energia_incorporata="",a_resa=0),"",d_energia_incorporata/(a_resa*d_fp_nren))', "0.0")
    voce("co2_vita", "CO₂ evitata in tutta la vita, meno quella dei moduli", "t", f'=IF(d_co2_incorporata="","",(SUM(F{ff0 + 1}:F{ff1})*d_co2_rete+SUM(G{ff0 + 1}:G{ff1})*N(d_co2_immessa))/1000000-d_co2_incorporata*a_kwp/1000)', "#,##0")
    voce("obbligo_ok", "Potenza minima rispettata", "", '=IF(a_p0<=0,"non serve",IF(a_kwp>=a_p0,"si","no"))', "@")
    voce("kwp_tetto", "Potenza che sta nella superficie scritta", "kWp", '=IF(AND(d_area_copertura="",N(d_area_facciata)=0),"",(N(d_area_copertura)+N(d_area_facciata))/d_m2_per_kwp)', "#,##0.0")
    voce("ore_oltre", "Ore di prelievo oltre la potenza impegnata", "h", f'=IF(d_potenza_impegnata="","",COUNTIF({R("rpk")},">"&d_potenza_impegnata))', "#,##0")
    voce("ore_mancanti", "Ore di consumo ricostruite", "h", f"=SUM({R('mk')})", "#,##0")
    voce("ore_meteo", "Ore senza irradianza", "h", "=8760-COUNT(d_irradianza)", "#,##0")
    voce("t_min", "Temperatura minima usata per le stringhe", "°C", f'=IF(d_temperatura_minima<>"",d_temperatura_minima,MIN({R("t_aria")})-5)', "0.0")
    voce("voc_freddo", "Tensione a vuoto a freddo", "V", '=IF(OR(d_controllo_stringhe<>"si",N(d_voc)*N(d_moduli_in_serie)=0),"",d_voc*d_moduli_in_serie*(1+N(d_beta_voc)*(a_t_min-25)/100))', "#,##0")
    voce("vmp_caldo", "Tensione di lavoro a caldo (cella a 70 °C)", "V", '=IF(OR(d_controllo_stringhe<>"si",N(d_vmp)*N(d_moduli_in_serie)=0),"",d_vmp*d_moduli_in_serie*(1+d_gamma*45/100))', "#,##0")
    voce("vmp_freddo", "Tensione di lavoro a freddo", "V", '=IF(OR(d_controllo_stringhe<>"si",N(d_vmp)*N(d_moduli_in_serie)=0),"",d_vmp*d_moduli_in_serie*(1+N(d_beta_voc)*(a_t_min-25)/100))', "#,##0")
    voce("chiusura", "Controllo: produzione = usi + immessa + tagliata", "kWh", f"=SUM({R('ac')})+SUMPRODUCT(({R('td')}<{R('car')})*{R('td')}+({R('td')}>={R('car')})*{R('car')})-SUM({R('d')})-SUM({R('q')})-SUM({R('car')})"
         f"-SUM({R('ecce')})", "0.000", "Deve essere zero.")
    voce("chiusura_consumi", "Controllo: consumi = autoconsumo + prelievo", "kWh", "=a_consumo-a_autoconsumo-a_prelievo", "0.000", "Deve essere zero.")
    voce("chiusura_van", "Controllo: VAN dei flussi per voce = VAN della tabella dei casi", "€", f'=IF(a_errori>0,"",AB{ff1}-{B("van")})', "0.00", "Deve essere zero.")

    # ---------------------------------------------------------------- 12 blocchi dei flussi
    p.sezione("12 Flussi di tutti i casi (anni sulle colonne, euro correnti)")
    f.metti(f"A{p.r}", "Anno", p.testa_sx)
    for n in range(ANNI + 1):
        f.metti(f"{lettera(A0 + n)}{p.r}", n, p.testa)
    ranni = p.r
    p.r += 1
    blocchi0 = p.r
    riga_di = {}
    for n, t in elenco:
        for i, (k, _) in enumerate(FASI):
            riga_di[f"{k}{n}"] = p.r + i
        p.r += len(FASI)
    if p.r > RIGA_ORE - 5:
        raise SystemExit(f"Analisi: troppe righe sopra le ore ({p.r})")
    for n, t in elenco:
        K = lambda c, n=n: f"${KC[c]}${righe[n]}"
        g = lambda k, n=n: riga_di[k + n]
        for i, (k, et) in enumerate(FASI):
            r = riga_di[k + n]
            f.metti(f"A{r}", f"{t} – {et}" if k == "f" else et, p.X(rientro=1, grassetto=True) if k == "f" else p.nome)
            f.metti(f"B{r}", n, p.nota)
            f.riga(r, livello=1, hidden=True)
            for a in range(ANNI + 1):
                c, q = lettera(A0 + a), lettera(A0 + a - 1)
                N = f"{c}${ranni}"
                ii = f"(1+d_inflazione/100)^({N}-1)"
                if a == 0:
                    x = {"f": f"=-{K('i0')}*(1-N(d_quota_debito)/100)", "cum": f"={c}{g('f')}"}.get(k)
                    if x:
                        f.metti(f"{c}{r}", x, p.num())
                    continue
                fpn = "1" if a == 1 else f"(1-d_degrado_1/100)*(1-d_degrado/100)^({N}-2)"
                x = {
                    "fb": f"(1-N(d_degrado_batteria)/100)^({N}-1-{K('nb')}*MIN(INT(({N}-1)/{K('nb')}),{K('kb')}))",
                    "in": f"MAX(0,{K('si')}*{fpn}+{K('scar')}*({fpn}-{c}{g('fb')}))",
                    "vend": _vendita(K, f"{c}{g('in')}", f"MAX(0,{K('sct')}-({K('ad1')}+{K('ad2')}+{K('ad3')})*{fpn}-({K('as1')}+{K('as2')}+{K('as3')})*{c}{g('fb')})", N) + f"+IF({K('si')}>0,{K('val')}*{c}{g('in')}/{K('si')}*{ii},0)",
                    "inc": f"IF(AND(a_scenario=\"cer\",{N}<=a_n_tip,{K('si')}>0),{K('inc')}*{c}{g('in')}/{K('si')},0)",
                    "cs": f"{K('cost')}*{ii}+{K('ccer')}+{_sost(K, N)}*{ii}"
                          f"-IF({N}=d_vita,N(d_valore_residuo)/100*{K('cfv')}-N(d_costo_smaltimento)*{K('kw')}*{ii},0)",
                    "f": f"(({K('risd')}*{fpn}+{K('risb')}*{c}{g('fb')}+{K('rispot')})*{K('gp')}^({N}-1)+{c}{g('vend')}+IF({N}<=N(d_altro_beneficio_anni),N(d_altro_beneficio),0)-{c}{g('cs')})*(1-a_t_imposte)"
                         f"+{c}{g('inc')}*IF(a_tip_tassata=\"si\",1-a_t_imposte,1)+IF({N}<=d_detrazione_rate,{K('detr')},0)+MAX(0,MIN(d_ammortamento/100,1-d_ammortamento/100*({N}-1)))*(a_t_imposte*{K('i0')}+a_t_ires*{K('iper')})"
                         f"+a_t_ires*{_interessi(K, N)}-IF({N}<=d_durata_debito,{K('rata')},0)",
                    "cum": None, "inv": None}[k]
                if k == "cum":
                    f.metti(f"{c}{r}", f"={q}{r}+{c}{g('f')}", p.num())
                elif k == "inv":
                    f.metti(f"{c}{r}", f'=IF(AND({c}{g("cum")}>=0,{q}{g("cum")}<0),{N}-1-{q}{g("cum")}/{c}{g("f")},"")', p.num("0.0"))
                else:
                    f.metti(f"{c}{r}", f"=IF({N}>d_vita,0,{x})", p.num("0.0000" if k == "fb" else "#,##0"))
    f.riga(blocchi0 - 2, chiusa=True)

    _tabella_casi(p, elenco, righe, riga_di, riga_casi, ranni, fa0)
    return _finale(p, locals())


# ------------------------------------------------------------------ formule ripetute
def _tab(tab: str, x: str, riga: int, colonne: int) -> str:
    """Tabella a scaglioni: prima colonna con limite ≥ x."""
    return f"INDEX({tab},{riga},MIN({colonne},SUMPRODUCT((INDEX({tab},1,0)<{x})*(INDEX({tab},1,0)<>\"\"))+1))"


def _costo(kw: str) -> str:
    x = f"({kw})/d_n_impianti"
    return f'IF(d_costo_kwp<>"",d_costo_kwp,IF(d_posa="terra",{_tab("d_tab_costo_terra", x, 2, 3)},{_tab("d_tab_costo_copertura", x, 2, 4)}))'


def _costo_bat(b: str) -> str:
    return f'IF(d_costo_batteria<>"",d_costo_batteria,IF({b}<=20,650,350))'


def _fissi(kw: str) -> str:
    return f'IF(d_costi_fissi<>"",d_costi_fissi,IF({kw}<=20,20,1000))'


def _tip(kw: str, riga: int, scritto: str) -> str:
    return f'IF({scritto}<>"",{scritto},IF({kw}>MAX(INDEX(d_tab_tip,1,0)),0,{_tab("d_tab_tip", kw, riga, 3)}))'


def _data(x: str) -> str:
    return f"DATE(VALUE(LEFT({x},4)),VALUE(MID({x},6,2)),VALUE(RIGHT({x},2)))"


def _interessi(K, n: str) -> str:
    i, de = "(N(d_tasso_debito)/100)", f"({K('i0')}*N(d_quota_debito)/100)"
    return f"IF(AND({n}<=d_durata_debito,{i}>0,{de}>0),({de}*(1+{i})^({n}-1)-{K('rata')}*((1+{i})^({n}-1)-1)/{i})*{i},0)"


def _sost(K, n: str, iva_i: str = "", iva_b: str = "") -> str:
    """Sostituzioni dell'anno n ai prezzi di oggi: inverter e batteria, non se resta meno di un quarto della loro durata."""
    a = "MAX(1,N(d_anno_inverter))"
    return (f"(IF(N(d_anno_inverter)>0,IF(AND(MOD({n},{a})=0,{n}/{a}<=INT((d_vita-{a}/4)/{a})),{K('sosti')}{iva_i},0),0)"
            f"+IF({K('b')}>0,IF(AND(MOD({n},{K('nb')})=0,{n}/{K('nb')}<={K('kb')}),{K('sostb')}{iva_b},0),0))")


def _tir(z: str, f0: str) -> str:
    return f'IF(OR({f0}>=0,SUM({z})<=0),"",IFERROR(IRR({z},0.1)*100,""))'


def _pbt(incroci: str, ultimo: str) -> str:
    """Ultimo passaggio del cumulato da negativo a positivo; nullo se alla fine è negativo."""
    return f'IF({ultimo}<0,"",IF(COUNT({incroci})=0,0,MAX({incroci})))'


def _vendita(K, inn: str, rn: str, n: str) -> str:
    """Vendita dell'immessa nell'anno n (§ D3), senza tariffa premio né valorizzazione."""
    ge = f"((1+d_inflazione/100)*(1+N(d_crescita_prezzo_immessa)/100))^({n}-1)"
    ii, en = f"(1+d_inflazione/100)^({n}-1)", f"{inn}/1000"
    pmg = f"{K('pmg')}*d_pmg*{ii}*MIN({en},1500)"
    rid = f"(IF({K('mz')}=1,{pmg},MAX({en}*{K('pz1')}*{ge},IF({K('pmg')}=1,{pmg}+{K('pz1')}*{ge}*MAX(0,{en}-1500),0)))-IF({inn}>0.001,{K('crid')},0))"
    cei, oe = f"{en}*{K('pz1')}*{ge}", f"IF({K('sct')}>0,{K('oe')}*{rn}/MAX(0.000001,{K('sct')}-{'-'.join(K(c) for c in ('ad1', 'ad2', 'ad3', 'as1', 'as2', 'as3'))})*{K('gp')}^({n}-1),0)"
    ssp = f"MIN({oe},{cei})+{K('cusf')}*MIN({inn},{rn})/1000+IF(d_ssp_liquida<>\"no\",MAX(0,{cei}-{oe}),0)-IF({K('kw')}<=3,0,IF({K('kw')}<=20,30,30+{K('kw')}-20))"
    ferx = f"{en}*({K('fn')}*a_ferx*a_ferx_riduzione+IF({K('mz')}=1,0,(1-{K('fn')})*{K('pz1')}*{ge}))"
    return (f"{K('fv')}*IF(a_scenario=\"mercato\",IF({K('si')}>0,{K('m1')}*{inn}/{K('si')}*{ge},0),IF(AND(a_scenario=\"ferx\",{n}<=20,{K('kw')}<=1000),{ferx},"
            f"IF(AND(a_scenario=\"ssp\",{n}<=a_n_ssp),{ssp},{rid})))")


def _tabella_casi(p: Pagina, elenco, righe, riga_di, riga_casi, ranni, fa0):
    f = p.f
    fas, P, C, PZ, PMK, PUN, PV, MEM = (R(x) for x in ("fascia", "ac", "c", "pz", "pmk", "pun", "pv", "mem"))
    for n, t in elenco:
        r = righe[n]
        K = lambda c: f"${KC[c]}${r}"
        B = lambda c: f"${KC[c]}${riga_casi}"
        x: dict[str, str] = {c: B(c) for c in ("kw", "pac", "sp", "ad1", "ad2", "ad3", "as1", "as2", "as3", "si", "sct", "scar", "picco", "v1", "m1", "oe", "ic", "tv", "vp", "mz", "b", "cfv", "cbat", "fp", "fc", "fv", "tasso", "cresc")}
        gap = f"({_tip(K('kw'), 3, 'd_tip_tetto')}-{_tip(K('kw'), 2, 'd_tip_base')})"

        def immessa(I: str, prel: str):
            """Grandezze che dipendono dall'immessa (I) e dal prelievo (prel) ora per ora."""
            cond = lambda peso: (f"IF(a_scenario<>\"cer\",0,IF(a_curva_membri=1,SUMPRODUCT((({I})<{MEM})*({I})*{peso}+(({I})>={MEM})*{MEM}*{peso}),"
                                 f"SUMPRODUCT(({I})*{peso})*d_quota_condivisa/100))")
            x.update(si=f"IF(SUMPRODUCT({I})<0.001,0,SUMPRODUCT({I}))", v1=f"SUMPRODUCT(({I})*{PZ})/1000", m1=f"IF(a_scenario=\"mercato\",SUMPRODUCT(({I})*{PMK}),0)", oe=f"IF(a_scenario=\"ssp\",SUMPRODUCT(({prel})*{PUN})/1000,0)",
                     ic=cond("1"), tv=cond(f"(({PV}<{gap})*{PV}+({PV}>={gap})*{gap})") + "/1000", vp=cond(PZ) + "/1000", mz=f"IF(SUMPRODUCT((({I})>0.000001)*{R('pzm')})>0,1,0)")
        picco = lambda cons, prel: f"IF(d_taglio_picchi=\"si\",MAX(0,SUMPRODUCT(MAX({cons}))-MAX(0," + ",".join(f"SUMPRODUCT(MAX({y}))" for y in ([prel] if isinstance(prel, str) else prel)) + ")),0)"
        costo_fv = f"{K('kw')}*{_costo(K('kw'))}+a_costi_una_tantum+N(d_costo_copertura_m2)*{K('kw')}*a_superficie_moduli+N(d_costo_inverter)*({K('pac')}-a_potenza_rif*{K('kw')}/MAX(0.000001,a_kwp))"
        div = "IF(a_cop_scaldacqua>0,N(d_costo_diverter),0)"
        if n == "base":
            x.update(kw="a_kwp", pac="a_potenza_ac", sp="a_produzione", sct="a_consumo", scar=f"SUM({R('car')})", b="N(d_capacita)", cfv=f"{costo_fv}+{div}", cbat=f"{K('b')}*{_costo_bat(K('b'))}",
                     fp="1", fc="1", fv="1", tasso="d_tasso_sconto", cresc="d_crescita_prezzo", **{f"ad{k}": f"$D${fa0 + k - 1}" for k in (1, 2, 3)}, **{f"as{k}": f"$E${fa0 + k - 1}" for k in (1, 2, 3)})
            immessa(R("immissione"), R("prelievo"))
            x["picco"] = picco(R("cpk"), R("rpk"))
        elif n == "senza":
            x.update(as1="0", as2="0", as3="0", scar="0", b="0", cbat="0")
            immessa(R("i0"), R("nn"))
            x["picco"] = picco(R("cpk"), R("npk"))
        elif n.startswith("sc"):
            j = n[2]
            x.update(tasso=f"INDEX(d_scenari_tasso_sconto,{j})", cresc=f"INDEX(d_scenari_crescita_prezzo,{j})")
        elif n[:2] == "tg":
            k, I = f"(INDEX(d_taglie,{n[2]})/100)", R("it" + n[2])
            dd = f"({P}*{k}-{R('et' + n[2])})"
            x.update(kw=f"a_kwp*{k}", pac=f"a_potenza_ac*{k}", sp=f"a_produzione*{k}", sct=f"SUM({C})", scar="0", b="0", cbat="0", cfv=f"{costo_fv}+{div}", as1="0", as2="0", as3="0",
                     **{f"ad{h}": f"SUMPRODUCT(({fas}={h})*{dd})" for h in (1, 2, 3)})
            immessa(I, f"{C}-{dd}")
            x["picco"] = picco(f"4*{C}*{R('zm')}", [f"4*({C}*{R('z%d' % q)}-{R('p%d' % q)}*{k})" for q in QUARTI])
        elif n[:2] == "cp":
            j = n[2]
            cur, pre = R("sb" + j), R("sb" + j, RIGA_ORE - 1)
            sca = f"({R('cb' + j)}*a_eta-({cur}-{pre}))*a_eta"
            x.update(b=f"INDEX(d_capacita_confronto,{j})*a_kwp", cbat=f"{K('b')}*{_costo_bat(K('b'))}", scar=f"SUM({R('cb' + j)})",
                     **{f"as{h}": f"SUMPRODUCT(({fas}={h})*{sca})" for h in (1, 2, 3)})
            immessa(R("ib" + j), f"{R('nn')}-{sca}")
            x["picco"] = picco(R("cpk"), f"{R('npk')}-{sca}")
        elif n[:2] == "dc":
            pp = R("ir" + n[2])
            C = R("cq")                              # prima degli spostamenti: dipendono dall'inverter scelto
            dd = f"({pp}-{R('er' + n[2])})"
            I = R("ie" + n[2])
            x.update(pac=f"IF(N(INDEX(d_dc_ac_confronto,{n[2]}))>0,a_kwp/INDEX(d_dc_ac_confronto,{n[2]}),0)", sp=f"SUM({pp})", sct=f"SUM({C})", scar="0", b="0", cbat="0", as1="0", as2="0", as3="0",
                     cfv=f"{costo_fv}+{div}", **{f"ad{h}": f"SUMPRODUCT(({fas}={h})*{dd})" for h in (1, 2, 3)})
            immessa(I, f"{C}-{dd}")
            x["picco"] = picco(f"4*{C}*{R('zm')}", [f"4*({C}*{R('z%d' % q)}-{R('r%s%d' % (n[2], q))})" for q in QUARTI])
        else:
            voce, verso = n.split("_")
            k = {"prod": ("0.9", "1.1")}.get(voce, ("0.8", "1.2"))[verso == "a"]
            if voce == "prod":
                x.update({c: f"{B(c)}*{k}" for c in ("sp", "ad1", "ad2", "ad3", "as1", "as2", "as3", "si", "scar", "v1", "m1", "ic", "tv", "vp")})
            elif voce == "tasso":
                x["tasso"] = f"{B('tasso')}{'+' if verso == 'a' else '-'}1"
            elif voce == "costo":
                x.update(cfv=f"{B('cfv')}*{k}", cbat=f"{B('cbat')}*{k}")
            else:
                x[{"prezzo": "fp", "costi": "fc", "vend": "fv"}[voce]] = k
        # --- grandezze derivate, uguali per tutti i casi
        kw, si = K("kw"), K("si")
        cic = f"(({K('as1')}+{K('as2')}+{K('as3')})/a_eta/({K('b')}*(1-a_soc_min_q)))"
        zero, uno, fin = lettera(A0), lettera(A0 + 1), FINE_ANNI
        fr = lambda k, da=zero: f"${da}${riga_di[k + n]}:${fin}${riga_di[k + n]}"
        an = lambda da=zero: f"${da}${ranni}:${fin}${ranni}"
        i, nd, de = "(N(d_tasso_debito)/100)", "d_durata_debito", f"({K('i0')}*N(d_quota_debito)/100)"
        bfv, tab = f"MIN({K('cfv')},{kw}*IF(d_iper_modulo=\"c\",{_tab('d_tab_iper_c', kw, 2, 5)},{_tab('d_tab_iper_b', kw, 2, 5)}))", "d_iper_aliquote"
        xi = f"(({bfv}+MIN({K('cbat')},{bfv}*{_tab('d_tab_iper_alfa', kw, 2, 5)}))*(1-N(d_contributo)/100))"
        x.update(
            risd="+".join(f"{K(f'ad{h}')}*(a_prezzo_f{h}*{K('fp')}*a_ivab-a_onere_auto)" for h in (1, 2, 3)), risb="+".join(f"{K(f'as{h}')}*(a_prezzo_f{h}*{K('fp')}*a_ivab-a_onere_auto)" for h in (1, 2, 3)),
            rispot=f"{K('picco')}*N(d_quota_potenza)*a_ivab", pz1=f"IF({si}>0,{K('v1')}/({si}/1000),IF(COUNT(a_mf_pz)=36,AVERAGE(a_mf_pz),0))",
            nb=f"MAX(1,INT(IF({K('b')}*(1-a_soc_min_q)<=0,d_anni_batteria,IF({cic}>0,MIN(d_anni_batteria,d_cicli_garantiti/{cic}),d_anni_batteria))))",
            kb=f"INT((d_vita-{K('nb')}/4)/{K('nb')})",
            crid=f'IF(d_rid_corrispettivo<>"",d_rid_corrispettivo,IF({kw}<=3,0,MIN(10000,0.7*MIN({kw},20)+0.65*MIN(MAX(0,{kw}-20),180)+0.6*MAX(0,{kw}-200))))',
            pmg=f'IF({kw}<=IF(a_scenario="cer",MIN(d_pmg_soglia,100),d_pmg_soglia),1,0)', fn=f"IF(AND(a_quota_oltre=1,{kw}>0),MAX(0,{kw}-a_p0)/{kw},1)",
            inc=f'IF(AND(a_scenario="cer",{kw}<=1000),({K("tv")}+({_tip(kw, 2, "d_tip_base")}+a_tip_zona)*{K("ic")}/1000)*a_tip_riduzione*{K("fn")}*d_quota_produttore/100,0)',
            val=f'IF(a_scenario="cer",({K("ic")}*a_valorizzazione/1000+{K("vp")}*IF(d_configurazione="gruppo",IF(d_perdite_evitate<>"",d_perdite_evitate,IF({kw}<=100,2.6,1.2))/100,0))*d_quota_produttore/100,0)', ccer=f'IF(a_scenario<>"cer",0,IF({kw}<=3,0,IF({kw}<=20,15,15+{kw}-20)))*{K("fc")}',
            cusf=f'IF(d_cusf<>"",d_cusf,INDEX(d_tab_cusf,2,MATCH(d_ssp_utenza,INDEX(d_tab_cusf,1,0),0))+IF({kw}<=20,INDEX(d_tab_cusf,3,MATCH(d_ssp_utenza,INDEX(d_tab_cusf,1,0),0)),IF({kw}<=200,'
                 f'IF(d_ssp_incentivi="si",0,MIN(INDEX(d_tab_cusf,3,MATCH(d_ssp_utenza,INDEX(d_tab_cusf,1,0),0)),MAX(0,d_ssp_limite-INDEX(d_tab_cusf,2,MATCH(d_ssp_utenza,INDEX(d_tab_cusf,1,0),0))))),0)))',
            i0=f"({K('cfv')}*a_ivai+{K('cbat')}*a_ivabt)*(1-N(d_contributo)/100)",
            cost=f"(N(d_om_kwp)*{kw}+N(d_assicurazione)/100*({K('cfv')}+{K('cbat')})+{_fissi(kw)}+N(d_pulizia)+N(d_accantonamento_guasti)*{kw}+IF(a_scenario=\"cer\",N(d_costi_cer),0))*a_ivasv*{K('fc')}",
            sosti=f"(N(d_costo_inverter)*{K('pac')}+N(d_quota_revisione)/100*{K('cfv')})*a_ivasv", sostb=f"{K('cbat')}*N(d_costo_sostituzione_batteria)/100*a_ivabt",
            detr=f'MIN(a_detrazione/100*MIN({K("i0")},d_detrazione_tetto*d_unita_immobiliari)/d_detrazione_rate,IF(d_irpef_capiente="",1E+99,d_irpef_capiente))',
            iper=f'IF(d_iper="si",INDEX({tab},1)/100*MIN({xi},2500000)+INDEX({tab},2)/100*MAX(0,MIN({xi},10000000)-2500000)+INDEX({tab},3)/100*MAX(0,MIN({xi},20000000)-10000000),0)',
            rata=f"IF({de}<=0,0,IF({i}=0,{de}/{nd},{de}*{i}/(1-(1+{i})^-{nd})))", rn=f"(1+{K('tasso')}/100)*(1+d_inflazione/100)-1", gp=f"(1+d_inflazione/100)*(1+{K('cresc')}/100)",
            van=f"SUMPRODUCT({fr('f')}/(1+{K('rn')})^{an()})", tir=_tir(fr("f"), f"${zero}${riga_di['f' + n]}"), pbt=_pbt(fr("inv", uno), f"${fin}${riga_di['cum' + n]}"),
            lcoe="0")
        x["lcoe"] = f"IF({K('sp')}>0,({K('i0')}+SUMPRODUCT({fr('cs', uno)}/(1+{K('rn')})^{an(uno)}))/({K('sp')}*SUMPRODUCT(a_calo/(1+{K('rn')})^a_calo_anni)),0)"
        if n.startswith("prod"):                     # la durata della batteria resta quella del caso base
            x["nb"] = B("nb")
            aa = lambda F: "-".join(F(c) for c in ("ad1", "ad2", "ad3", "as1", "as2", "as3"))
            x["oe"] = f"{B('oe')}*({K('sct')}-{aa(K)})/MAX(0.000001,{B('sct')}-{aa(B)})"
        f.metti(f"A{r}", t, p.nome)
        f.metti(f"B{r}", n, p.nota)
        for c, _ in CASI_COL:
            fm = {"pz1": "0.00", "nb": "0", "pmg": "0", "mz": "0", "fn": "0.000", "rn": "0.0000", "gp": "0.0000", "lcoe": "0.0000", "tir": "0.00", "pbt": "0.0", "fp": "0.0", "fc": "0.0", "fv": "0.0", "tasso": "0.0#", "cresc": "0.0#",
                  "cusf": "0.00", "kw": "#,##0.0", "pac": "#,##0.0", "picco": "0.0"}.get(c, "#,##0")
            f.metti(f"{KC[c]}{r}", "=" + x[c], p.num(fm, c in ("van", "tir", "pbt")))


# ------------------------------------------------------------------ sintesi economica, avvisi, grafici, ore
def _avvisi(L: dict) -> list[tuple[str, str, str, str]]:
    """(livello, sigla, condizione, testo)."""
    van, base = L["van"], L["base"]
    pdc_inv = "+".join(f"(C{L['m0'] + i}<0.4*D{L['m0'] + i})" for i in (0, 1, 11))
    return [
        ("errore", "dati", "OR(AND(a_modo=1,d_consumo_annuo=\"\"),AND(a_modo=2,OR(COUNT(d_consumi_f1)=0,COUNT(d_consumi_f2)=0,COUNT(d_consumi_f3)=0)),AND(a_modo=3,COUNT(d_curva_consumi)=0))",
         "Mancano i consumi: scrivi il consumo annuo, le bollette di tutte e tre le fasce oppure incolla la curva oraria."),
        ("errore", "dati", 'd_prezzo_f1=""', "Manca il prezzo dell'energia prelevata in F1 (solo la parte per kWh, senza IVA)."),
        ("errore", "dati", "COUNT(d_irradianza)=0", "Mancano i dati del sole: incolla le 8.760 ore di irradianza in fondo a Dati."),
        ("errore", "dati", "a_kwp<=0", "Manca la potenza dell'impianto."),
        ("errore", "prezzi", 'AND(a_scenario="mercato",d_prezzo_mercato_f1="")', "Scenario «mercato»: manca il prezzo di vendita in F1."),
        ("errore", "prezzi", f'AND(a_scenario="ssp",a_n_ssp>0,OR(a_manca_pz=1,COUNT(a_mf_pun)<36))', "Scambio sul posto: servono il prezzo zonale e il PUN medi."),
        ("avviso", "sole", "AND(COUNT(d_irradianza)>0,COUNT(d_irradianza)<8760)", "Mancano ore di dati del sole: in quelle ore la produzione vale zero."),
        ("avviso", "resa", "OR(a_pr>0.85,AND(a_kwp>0,a_pr<0.65))", "Resa rispetto all'ideale fuori dal campo consueto (0,65-0,85): controlla perdite, ombre e dati del sole."),
        ("avviso", "ombre", "OR(a_ombre_1<0.5,AND(a_kwp_2>0,a_ombre_2<0.5),AND(a_kwp_3>0,a_ombre_3<0.5))", "Un campo perde più di metà dell'energia per le ombre: valuta un altro posto."),
        ("avviso", "superficie", 'AND(a_kwp_tetto<>"",a_kwp>N(a_kwp_tetto))', "La potenza non sta nella superficie scritta."),
        ("avviso", "inverter", "AND(a_potenza_ac>0,a_kwp>1.3*a_potenza_ac+0.000001)", "Moduli oltre 1,3 volte l'inverter: guarda l'energia tagliata nella tabella «Moduli e inverter»."),
        ("avviso", "inverter", 'AND(a_inverter_scelto=1,OR(a_potenza_ac=MIN(a_dc_pac),a_potenza_ac=MAX(a_dc_pac)))', "L'inverter scelto è all'estremo della lista dei rapporti: aggiungine altri nel gruppo 10 per cercare oltre."),
        ("avviso", "limite", f"AND(a_produzione>0,I{L['m0'] + 12}-SUM({R('tinv')})>0.1*a_produzione)", "Il limite di immissione fa perdere più del 10 % della produzione."),
        ("avviso", "linea", "a_kc>0.02", "Caduta di tensione oltre il 2 % a piena potenza: valuta una linea più grossa o più corta."),
        ("avviso", "linea", 'AND(N(d_cavo_lunghezza)>0,d_cavo_sezione="")', "Scrivi la sezione della linea: senza, la lunghezza non conta."),
        ("avviso", "fase", 'AND(a_potenza_ac>6,OR(d_fornitura="monofase",d_inverter_fase="monofase"))', "Oltre 6 kW in monofase: chiedi al distributore."),
        ("avviso", "fase", 'AND(d_capacita>0,d_fornitura="trifase",d_fasi_batteria="monofase")', "Batteria monofase su fornitura trifase: controlla che lo squilibrio tra le fasi sia ammesso."),
        ("avviso", "stringhe", 'AND(d_controllo_stringhe="si",OR(AND(N(d_vdc_max)>0,N(a_voc_freddo)>N(d_vdc_max)),AND(N(d_mppt_max)>0,N(a_vmp_freddo)>N(d_mppt_max)),AND(N(a_vmp_caldo)>0,N(a_vmp_caldo)<N(d_mppt_min))))',
         "Le stringhe escono dalle tensioni ammesse dall'inverter: cambia il numero di moduli in serie."),
        ("avviso", "garanzia", 'AND(d_garanzia_residua<>"",100*(1-d_degrado_1/100)*(1-d_degrado/100)^(N(d_garanzia_anni)-2)<N(d_garanzia_residua))', "Il calo dei moduli scritto porta sotto la potenza garantita."),
        ("avviso", "consumi", "AND(a_modo=3,a_ore_mancanti>876)", "Più del 10 % delle ore di consumo è ricostruito: controlla la curva."),
        ("avviso", "consumi", "AND(a_modo=2,COUNT(d_consumi_f1)+COUNT(d_consumi_f2)+COUNT(d_consumi_f3)<36)", "Mancano alcune bollette: i mesi vuoti sono stimati dagli altri."),
        ("avviso", "autoconsumo", 'AND(d_capacita=0,d_quota_spostabile=0,OR(d_tipo_soggetto="abitazione_principale",d_tipo_soggetto="altra_abitazione"),a_autoconsumo_pct>50,a_produzione>0.5*a_consumo)',
         "Autoconsumo sopra il 50 % in una casa senza batteria: è raro. Controlla i consumi."),
        ("avviso", "taglia", "AND(a_consumo>0,a_produzione>=a_consumo)", "L'impianto produce più di quanto consumi: parti dai consumi veri della bolletta, non dai fabbisogni di APE o Legge 10."),
        ("avviso", "inverno", f"AND(a_consumo>0,a_produzione>=a_consumo,({pdc_inv})>0)", "Sull'anno la produzione copre i consumi, ma in un mese d'inverno non arriva al 40 %."),
        ("avviso", "contatore", 'N(a_ore_oltre)>0', "In alcune ore il prelievo supera la potenza impegnata, contando la media di ogni quarto d'ora."),
        ("avviso", "batteria", "AND(d_capacita>0,OR(a_cicli<100,a_cicli>400))", "Cicli della batteria fuori dal campo consueto (100-400 all'anno): controlla la capacità."),
        ("avviso", "batteria", f'AND(d_capacita>0,a_errori=0,OR(a_bat_pbt="",N(a_bat_pbt)>{base("nb")}))', "Da sola la batteria non si ripaga prima di doverla cambiare."),
        ("avviso", "consuntivo", f'COUNTIF(O{L["m0"]}:O{L["m0"] + 11},">110")+COUNTIF(O{L["m0"]}:O{L["m0"] + 11},"<90")>0', "I valori misurati si scostano oltre il 10 % dal calcolo in almeno un mese: usa il meteo dello stesso anno."),
        ("avviso", "obbligo", 'a_obbligo_ok="no"', "La potenza dei moduli è sotto il minimo di legge."),
        ("avviso", "a terra", 'd_posa="terra"', "In area agricola gli impianti a terra hanno limiti di legge, e non valgono per l'obbligo sugli edifici."),
        ("avviso", "vendita", 'AND(a_scenario<>"mercato",a_manca_pz=1)', "Manca il prezzo zonale: la vendita conta solo il prezzo minimo garantito, se spetta."),
        ("avviso", "vendita", 'AND(a_scenario="mercato",a_immissione<300000)', "Con meno di circa 300 MWh immessi all'anno è difficile trovare un compratore: confronta con il ritiro dedicato."),
        ("avviso", "tariffa", 'AND(OR(a_scenario="cer",a_scenario="ferx"),OR(a_kwp>1000,d_zona_incentivi="",N(d_contributo)>40))', "Tariffa: oltre 1.000 kW non spetta; senza zona uso «sud»; il contributo non può superare il 40 %."),
        ("avviso", "CER", 'AND(a_scenario="cer",a_curva_membri=0)', "Energia condivisa stimata con una quota fissa: con la curva dei membri il calcolo è ora per ora."),
        ("avviso", "SSP", 'a_scenario="ssp"', "Lo scambio sul posto è chiuso: vale solo per convenzioni già attive (serve la data della prima firma), al massimo 15 anni e 500 kW."),
        ("avviso", "preventivo", f"AND(d_costo_kwp<>\"\",OR(N(d_costo_kwp)<0.7*{L['costo_tab']},N(d_costo_kwp)>1.5*{L['costo_tab']}))", "Il costo per kWp è lontano da quello di riferimento: controlla che cosa comprende il preventivo."),
        ("avviso", "bolletta", "AND(d_spesa_annua<>\"\",(a_prezzo_f1*{f1}+a_prezzo_f2*{f2}+a_prezzo_f3*{f3})*a_ivab>1.02*N(d_spesa_annua))".format(f1=f"$C${L['fa0']}", f2=f"$C${L['fa0'] + 1}", f3=f"$C${L['fa0'] + 2}"),
         "Con i prezzi scritti la spesa supera quella della bolletta: usa solo la parte per kWh, senza quote fisse."),
        ("avviso", "detrazione", "AND(a_detrazione>0,OR(a_kwp>20,d_anno_spesa>=2027))", "Detrazione: oltre 20 kW di norma non spetta; per le spese dal 2027 le aliquote dipendono dalla legge di bilancio."),
        ("avviso", "debito", f'AND(N(d_quota_debito)>0,OR(d_tasso_debito="",AND({base("rata")}>0,MIN(AC{L["ff0"] + 1}:AC{L["ff1"]})<1)))', "Debito: manca il tasso (contato a zero) oppure in qualche anno i benefici non coprono la rata."),
    ]


def _finale(p: Pagina, L: dict) -> tuple[Foglio, dict[str, str], dict[str, str]]:
    f, voce, B = p.f, p.voce, L["B"]
    casi_r, ff0, ff1 = L["riga_casi"], L["ff0"], L["ff1"]
    righe, riga_di, ranni = L["righe"], L["riga_di"], L["ranni"]
    # sigle rimaste nei confronti delle capacità e nella batteria da sola
    for riga in f.celle.values():
        for k, c in list(riga.items()):
            if c[1] == "f" and "{" in c[2] and "{r}" not in c[2]:
                t = re.sub(r"\{(v|i)(cp\d)\}", lambda m: str(riga_di[("vend" if m[1] == "v" else "inc") + m[2]]), c[2])
                t = re.sub(r"\{f(base|senza)\}", lambda m: str(riga_di["f" + m[1]]), t)
                riga[k] = (c[0], "f", t)
    # ---------------- sintesi economica
    p.r = L["posti"]
    e = lambda x: f'=IF(a_errori>0,"",{x})'
    ric = f"J{ff0 + 1}+K{ff0 + 1}+L{ff0 + 1}"
    voce("investimento", "Investimento", "€", e(B("i0")), "#,##0", "Con l'IVA se non si recupera, meno il contributo.", True)
    voce("risparmio_1", "Risparmio in bolletta, anno 1", "€", e(f"I{ff0 + 1}"), "#,##0")
    voce("ricavi_1", "Ricavi dall'energia immessa, anno 1", "€", e(ric), "#,##0")
    voce("costi_1", "Costi, anno 1", "€", e(f"O{ff0 + 1}"), "#,##0")
    voce("van", "VAN", "€", e(B("van")), "#,##0", grassetto=True)
    voce("tir", "TIR nominale", "%", e(B("tir")), "0.0", grassetto=True)
    voce("tir_reale", "TIR al netto dell'inflazione", "%", '=IF(OR(a_errori>0,a_tir=""),"",100*((1+a_tir/100)/(1+d_inflazione/100)-1))', "0.0")
    voce("pbt", "Tempo di ritorno semplice", "anni", e(B("pbt")), "0.0", grassetto=True)
    z = f"AB{ff0}:AB{ff1}"
    voce("pbt_attualizzato", "Tempo di ritorno attualizzato", "anni", e(_pbt(f"AD{ff0 + 1}:AD{ff1}", f"AB{ff1}")), "0.0")
    f.metti(f"AD{ff0 - 1}", "Incrocio attual.", p.testa)
    for r in range(ff0 + 1, ff1 + 1):
        f.metti(f"AD{r}", f'=IF(AND(AB{r}>=0,AB{r - 1}<0),B{r}-1-AB{r - 1}/AA{r},"")', p.num("0.0"))
    voce("lcoe", "Costo dell'energia prodotta (LCOE)", "€/kWh", e(B("lcoe")), "0.000", "Da confrontare con il prezzo del prelievo.")
    voce("dscr", "Copertura minima della rata (DSCR)", "-", f'=IF(OR(a_errori>0,COUNT(AC{ff0 + 1}:AC{ff1})=0),"",MIN(AC{ff0 + 1}:AC{ff1}))', "0.00")
    # altri indicatori, dalle voci anno per anno
    zf, an, rn = f"Y{ff0}:Y{ff1}", f"B{ff0}:B{ff1}", B("rn")
    zd = lambda c, d=None: f"{c}{ff0 + 1}:{d or c}{ff1}"       # noqa: E731
    att = f"(1+{rn})^{zd('B')}"
    voce("tirm", "TIR modificato (MIRR)", "%", e(f'IF(OR(SUMPRODUCT(({zf}>0)*{zf})=0,SUMPRODUCT(({zf}<0)*{zf})=0),"",100*((-SUMPRODUCT(({zf}>0)*{zf}*(1+{rn})^(d_vita-{an}))/SUMPRODUCT(({zf}<0)*{zf}/(1+{rn})^{an}))^(1/d_vita)-1))'), "0.0",
         "Come il TIR, ma i guadagni si reinvestono al tasso di sconto e non al TIR stesso.")
    voce("indice_profitto", "Indice di profitto (VAN / investimento)", "-", e(f'IF({B("i0")}>0,a_van/{B("i0")},"")'), "0.00", "Euro guadagnati per ogni euro investito: serve a confrontare impianti di taglia diversa.")
    voce("benefici_costi", "Rapporto benefici/costi", "-", e(f"SUMPRODUCT(({zd('I')}+{zd('J')}+{zd('K')}+{zd('L')}+{zd('M')}+{zd('N')})/{att})/({B('i0')}+SUMPRODUCT(({zd('O')}+{zd('P')}-{zd('Q')})/{att}))"), "0.00", "Valori di oggi, prima di imposte e debito. Conviene sopra 1.")
    voce("rendita_annua", "Rendita annua equivalente", "€/anno", e("IF(d_tasso_sconto>0,a_van*d_tasso_sconto/100/(1-(1+d_tasso_sconto/100)^-d_vita),a_van/d_vita)"), "#,##0", "Il VAN diviso in rate annue uguali, in euro di oggi.")
    voce("roi", "Guadagno totale sull'investimento (ROI)", "%", e(f'IF({B("i0")}>0,100*SUM({zf})/{B("i0")},"")'), "0", "Somma dei flussi, senza sconto.")
    voce("tir_progetto", "TIR del progetto, prima del debito", "%", e(_tir(f"W{ff0}:W{ff1}", f"W{ff0}")), "0.0", "Senza debito coincide con il TIR.")
    voce("llcr", "Copertura del debito su tutta la durata (LLCR)", "-", e(f'IF(N(d_quota_debito)>0,SUMPRODUCT(({zd("B")}<=d_durata_debito)*{zd("W")}/(1+N(d_tasso_debito)/100)^{zd("B")})/({B("i0")}*d_quota_debito/100),"")'), "0.00")
    voce("co2_1", "CO₂ evitata, anno 1", "t", "=a_co2_evitata", "#,##0.0")
    fine_sintesi = p.r
    # ---------------- avvisi
    p.r = L["riga_avvisi"]
    p.testata(["Riguarda", "Tipo", "1 = attivo", "Avviso"], 14)
    L2 = {"van": B("van"), "base": B, "m0": L["m0"], "fa0": L["fa0"], "costo_tab": f"IF(d_posa=\"terra\",{_tab('d_tab_costo_terra', 'a_kwp/d_n_impianti', 2, 3)},{_tab('d_tab_costo_copertura', 'a_kwp/d_n_impianti', 2, 4)})", "ff0": ff0, "ff1": ff1}
    av = _avvisi(L2)
    s_err, s_avv = p.X(rientro=1, a_capo=False, colore="FF9C0006"), p.X(rientro=1)
    a0 = p.r
    for liv, sigla, cond, testo in av:
        f.metti(f"A{p.r}", sigla[0].upper() + sigla[1:], s_err if liv == "errore" else s_avv)
        f.metti(f"D{p.r}", testo, s_err if liv == "errore" else s_avv)
        f.metti(f"B{p.r}", None, p.nota)
        f.metti(f"C{p.r}", f"=IF({cond},1,0)", p.num("0"))
        f.metti(f"B{p.r}", f'=IF(C{p.r}=1,"{liv.upper()}","")', p.X(grassetto=True, colore="FFC00000", corpo=8))
        p.r += 1
    n_err = sum(1 for a in av if a[0] == "errore")
    if p.r > L["riga_avvisi"] + 43:
        raise SystemExit("troppi avvisi")
    f.metti("A6", "Errori: dati indispensabili che mancano", p.nome)
    f.metti("C6", f"=SUM(C{a0}:C{a0 + n_err - 1})", p.num("0", True))
    f.metti("A7", "Avvisi", p.nome)
    f.metti("C7", f"=SUM(C{a0 + n_err}:C{p.r - 1})", p.num("0", True))
    p.cartella.nome("a_errori", "Analisi!$C$6")
    p.cartella.nome("a_avvisi", "Analisi!$C$7")
    f.condizionali.append(f'<conditionalFormatting sqref="A{a0}:L{p.r - 1}"><cfRule type="expression" dxfId="{p.cartella.stili.dxf("FF9C0006", "FFFFEB9C")}" priority="1"><formula>$C{a0}=1</formula></cfRule></conditionalFormatting>')

    # ---------------- valori per il foglio PV e capacità suggerita (nelle righe lasciate libere sotto i confronti)
    ultima = len(COLONNE)
    g1, g2 = lettera(ultima + 2), lettera(ultima + 3)
    f.metti(f"C{L['riga_sugg']}", f"=MIN(MEDIAN(${g1}${RIGA_ORE}:${g1}${RIGA_ORE + 364}),MEDIAN(${g2}${RIGA_ORE}:${g2}${RIGA_ORE + 364}))/a_eta", p.num("#,##0"))
    g3, g4 = lettera(ultima + 4), lettera(ultima + 5)
    g = lambda n, r: f"{LETTERE[n]}{RIGA_ORE + (r - RIGA_ORE) * 24}:{LETTERE[n]}{RIGA_ORE + (r - RIGA_ORE) * 24 + 23}"
    p.intervallo("giorni", f"{g1}{RIGA_ORE}:{g4}{RIGA_ORE + 364}")
    for r in range(RIGA_ORE, RIGA_ORE + 365):
        f.metti(f"{g1}{r}", f"=SUM({g('s1', r)})", 0)
        f.metti(f"{g2}{r}", f"=SUMIF({g('ac', r)},0,{g('nn', r)})", 0)
        f.metti(f"{g3}{r}", f"=IF(d_quota_spostabile>0,SUM({g('us', r)}),0)", 0)
        f.metti(f"{g4}{r}", f"=IF(d_quota_spostabile>0,SUM({g('es', r)}),0)", 0)

    # cumulati attualizzati per PV: non attualizzato, base, tre scenari (righe = anni)
    cu = lettera(A0 + ANNI + 3)
    c0 = ff0
    testa_cu = ["non attualizzato", "caso base", "scenario 1", "scenario 2", "scenario 3"]
    for j, t in enumerate(testa_cu):
        k = lettera(numero("AF") + j)
        f.metti(f"{k}{ff0 - 1}", f"Per PV: {t} €", p.testa)
        for n in range(ANNI + 1):
            r = c0 + n
            if j == 0:
                x = f"Z{r}"
            elif j == 1:
                x = f"AB{r}"
            else:
                K = lambda c, j=j: f"${KC[c]}${righe[f'sc{j - 1}']}"
                fl = f"INDEX(${lettera(A0)}${riga_di[f'fsc{j - 1}']}:${FINE_ANNI}${riga_di[f'fsc{j - 1}']},{n + 1})"
                x = f"{fl}/(1+{K('rn')})^{n}" + (f"+N({k}{r - 1})" if n else "")
            f.metti(f"{k}{r}", f'=IF(a_errori>0,"",{x})', p.num())
    p.intervallo("cumulati", f"AF{c0}:AJ{c0 + ANNI}")
    p.intervallo("calo", f"C{ff0 + 1}:C{ff1}")
    p.intervallo("calo_anni", f"B{ff0 + 1}:B{ff1}")

    # ---------------- valori per PV, in un angolo della sezione 1 (colonne AF-AH)
    r0 = L["riga_sintesi"]
    per_pv = [("ricavo_anno", f"N({ric.split('+')[0]})+N({ric.split('+')[1]})+N({ric.split('+')[2]})"),
              ("vendita_f1", 'IF(a_scenario="mercato",a_mercato_f1,IF(a_immissione>0,a_ricavo_anno/a_immissione,0))'), ("vendita_f2", 'IF(a_scenario="mercato",a_mercato_f2,IF(a_immissione>0,a_ricavo_anno/a_immissione,0))'),
              ("vendita_f3", 'IF(a_scenario="mercato",a_mercato_f3,IF(a_immissione>0,a_ricavo_anno/a_immissione,0))'),
              ("altri_costi", f"{B('i0')}-a_costo_kwp*a_kwp-N(d_costo_copertura_m2)*a_kwp*a_superficie_moduli"), ("bolletta_fissa", f"N(d_quota_fissa)+N(d_quota_potenza)*IF(d_potenza_impegnata=\"\",0,d_potenza_impegnata)"),
              ("bolletta_fissa_post", f"a_bolletta_fissa-{B('rispot')}/a_ivab"), ("costi_fissi_anno", f"a_costi_fissi+N(d_pulizia)+N(d_accantonamento_guasti)*a_kwp+IF(a_scenario=\"cer\",N(d_costi_cer),0)+{B('ccer')}/a_ivasv"),
              ("costo_assicurazione", f"N(d_assicurazione)/100*({B('cfv')}+{B('cbat')})"), ("revisione", f"IF(N(d_anno_inverter)>0,{B('sosti')},0)")]
    f.metti(f"AF{r0 - 1}", "Valori richiamati da PV", p.gr)
    for i, (n, x) in enumerate(per_pv):
        f.metti(f"AF{r0 + i}", n.replace("_", " "), p.nota)
        f.metti(f"AH{r0 + i}", "=" + x, p.num("#,##0.0000" if "vendita" in n else "#,##0.00"))
        p.cartella.nome("a_" + n, f"Analisi!$AH${r0 + i}")

    # ---------------- grafici
    G = p.grafici
    ff25 = ff0 + 25
    A = "Analisi!"
    v = lambda c, a, b: f"{A}${c}${a}:${c}${b}"
    m0, m1 = L["m0"], L["m0"] + 11
    rs = L["riga_sintesi"] - 1
    def g_(col, riga, larg, alt, xml):
        G.append((col, riga, col + larg, riga + alt, xml))
        f.metti(f"{lettera(col + 1)}{riga + alt + 1}", FONTE + " (CC BY 4.0)", p.nota)
    se = lambda n, y, col, **k: {"nome": n, "y": y, "colore": col, **k}
    mesi = v("A", m0, m1)
    bil = [se("Autoconsumo diretto", v("E", m0, m1), VERDE), se("Dalla batteria", v("G", m0, m1), VIOLA), se("Scaldacqua", v("F", m0, m1), GIALLO), se("Immessa in rete", v("H", m0, m1), BLU), se("Tagliata", v("I", m0, m1), GRIGIOS)]
    anni = v("B", ff0, ff25)
    g_(8, rs, 9, 19, grafico("barre", "Dove va l'energia prodotta", [{**s, "x": mesi, "x_testo": 1} for s in bil], "", "kWh", impilato=True))
    g_(18, rs, 9, 19, grafico("linee", "Flusso di cassa cumulato (primi 25 anni)", [se("Euro correnti", v("Z", ff0, ff25), BLU, x=anni), se("Attualizzato", v("AB", ff0, ff25), VERDE, x=anni, tratteggio="dash")], "anno", "€"))
    gm = L["g_mesi"] - 1
    g_(0, gm, 6, 19, grafico("barre", "Produzione e consumo, mese per mese", [se("Produzione", v("C", m0, m1), VERDE, x=mesi, x_testo=1), se("Consumo", v("D", m0, m1), GRIGIOS, x=mesi, x_testo=1)], "", "kWh"))
    g_(7, gm, 8, 19, grafico("barre", "Da dove viene l'energia consumata", [{**s, "x": mesi, "x_testo": 1} for s in (*bil[:3], se("Prelevata dalla rete", v("J", m0, m1), ROSSO))], "", "kWh", impilato=True))
    gf = L["g_flussi"] - 1
    g_(0, gf, 9, 19, grafico("barre", "Benefici di ogni anno (primi 25, euro correnti)", [se("Risparmio", v("I", ff0 + 1, ff25), VERDE, x=v("B", ff0 + 1, ff25)), se("Vendita", v("J", ff0 + 1, ff25), BLU, x=v("B", ff0 + 1, ff25)),
       se("Tariffa premio", v("K", ff0 + 1, ff25), VIOLA, x=v("B", ff0 + 1, ff25)), se("Valorizzazione", v("L", ff0 + 1, ff25), GIALLO, x=v("B", ff0 + 1, ff25)), se("Detrazione", v("M", ff0 + 1, ff25), GRIGIOS, x=v("B", ff0 + 1, ff25))], "anno", "€", impilato=True))
    g_(10, gf, 8, 19, grafico("barre", "Flusso di ogni anno (primi 25)", [se("Flusso", v("Y", ff0, ff25), BLU, x=anni)], "anno", "€"))
    gc = L["g_conf"] - 1
    t0, t1, b0, b1, d0, d1, s0, s1 = (L[k] for k in ("t0", "t1", "b0", "b1", "d0", "d1", "s0", "s1"))
    g_(0, gc, 6, 18, grafico("punti", "Taglia: autoconsumo e autosufficienza", [se("Autoconsumo", v("E", t0, t1), VERDE, x=v("C", t0, t1), segno="circle"), se("Autosufficienza", v("F", t0, t1), BLU, x=v("C", t0, t1), segno="diamond")], "kWp", "%", minimo=0, formato_x="#,##0"))
    g_(7, gc, 7, 18, grafico("punti", "Taglia: VAN", [se("VAN", v("I", t0, t1), BLU, x=v("C", t0, t1), segno="circle")], "kWp", "€", formato_x="#,##0"))
    g_(15, gc, 7, 18, grafico("punti", "Batteria: VAN con capacità diverse", [se("VAN", v("K", b0, b1), VIOLA, x=v("C", b0, b1), segno="circle")], "kWh", "€", formato_x="#,##0"))
    g_(0, gc + 20, 6, 18, grafico("punti", "DC/AC: energia tagliata", [se("Tagliata", v("F", d0, d1), ROSSO, x=v("B", d0, d1), segno="circle")], "potenza dei moduli / potenza dell'inverter", "%", minimo=0, formato_y="0.0", formato_x="0.0"))
    g_(7, gc + 20, 7, 18, grafico("barre", "Sensibilità: quanto cambia il VAN", [se("Valore più basso", v("E", s0, s1), ROSSO, x=v("A", s0, s1), x_testo=1), se("Valore più alto", v("F", s0, s1), BLU, x=v("A", s0, s1), x_testo=1)], "", "€"))
    g_(15, gc + 20, 7, 18, grafico("punti", "Batteria: energia resa in un anno", [se("Dalla batteria", v("D", b0, b1), VIOLA, x=v("C", b0, b1), segno="circle")], "kWh di capacità", "kWh", formato_x="#,##0"))
    f.disegno = disegno([x[:4] for x in G], [re.search(r"<a:t>(.*?)</a:t>", x[4])[1] for x in G])
    f.grafici = [x[4] for x in G]

    # ---------------- colonne orarie
    p.intervallo("cap_kwh", f"C{L['b0']}:C{L['b1']}")
    qui = {n: d.split("!")[1] for n, d, foglio in p.cartella.nomi if n.startswith("a_") and d.startswith("Analisi!")} | p.copie

    def diretta(x: str) -> str:
        return re.sub(r"\b[ad]_\w+\b", lambda m: qui.get(m[0], m[0]), x)
    st = p.X
    s_t, s_u, s_v = st(grassetto=True, corpo=8, fondo=MEDIO, a_capo=True, oriz="center"), st(corpo=8, colore="FF595959", oriz="center"), st(corpo=8, formato="General")
    for k in range(1, len(COLONNE) + 6):
        f.metti(f"{lettera(k)}{RIGA_ORE - 4}", "13 Calcolo ora per ora, con i quattro quarti d'ora (8.760 righe: apri il gruppo con il + a sinistra)" if k == 1 else None, p.gr)
    f.riga(RIGA_ORE - 4, ht=16, chiusa=True)
    f.riga(RIGA_ORE - 3, ht=48, livello=1, hidden=True)
    for i, (n, titolo, unita, formula) in enumerate(COLONNE):
        c = lettera(i + 1)
        f.metti(f"{c}{RIGA_ORE - 3}", titolo, s_t)
        f.metti(f"{c}{RIGA_ORE - 2}", unita or None, s_u)
        iniziale = {"soc": "=IF(d_capacita>0,d_capacita*a_soc_iniziale,0)", "cal": 0}.get(n)
        if n[:2] == "sb":
            iniziale = f"=INDEX(a_cap_kwh,{n[2]})*a_soc_iniziale"
        f.metti(f"{c}{RIGA_ORE - 1}", iniziale, s_v)
        f.colonna(c, RIGA_ORE, U, diretta(_oraria(formula)), s_v)
    f.metti(f"{g1}{RIGA_ORE - 3}", "Eccedenza di ogni giorno kWh", s_t)
    f.metti(f"{g2}{RIGA_ORE - 3}", "Prelievo senza sole di ogni giorno kWh", s_t)
    f.metti(f"{g3}{RIGA_ORE - 3}", "Spostabile di ogni giorno kWh", s_t)
    f.metti(f"{g4}{RIGA_ORE - 3}", "Spazio nelle ore di sole di ogni giorno kWh", s_t)
    for r in range(RIGA_ORE - 2, U + 1):
        f.riga(r, livello=1, hidden=True)
    for r in range(p.r_fine if hasattr(p, "r_fine") else L["blocchi0"] + len(FASI) * len(L["elenco"]) + 1, RIGA_ORE - 4):
        f.riga(r, hidden=True)

    # ---------------- aspetto
    f.colonne_xml = '<cols><col min="1" max="1" width="46" customWidth="1"/><col min="2" max="2" width="15" customWidth="1"/><col min="3" max="230" width="11.5" customWidth="1"/></cols>'
    f.formato_righe = '<sheetFormatPr defaultRowHeight="12.75" outlineLevelRow="1"/>'
    f.pr = '<sheetPr><tabColor rgb="FF2E8B57"/><outlinePr summaryBelow="0"/><pageSetUpPr fitToPage="1"/></sheetPr>'
    f.vista = '<sheetViews><sheetView showGridLines="0" workbookViewId="0"><pane xSplit="1" ySplit="2" topLeftCell="B3" activePane="bottomRight" state="frozen"/><selection pane="topRight" activeCell="B1" sqref="B1"/><selection pane="bottomLeft" activeCell="A3" sqref="A3"/><selection pane="bottomRight" activeCell="C9" sqref="C9"/></sheetView></sheetViews>'
    f.stampa = '<pageMargins left="0.4" right="0.4" top="0.55" bottom="0.6" header="0.3" footer="0.3"/><pageSetup paperSize="8" orientation="landscape" fitToWidth="1" fitToHeight="0"/>'
    f.intestazione = f"<headerFooter><oddHeader>&amp;LCalcolo FV in autoconsumo – Analisi&amp;R&amp;P/&amp;N</oddHeader><oddFooter>&amp;L&amp;8{FONTE} ({LICENZA})&amp;R&amp;8&amp;D</oddFooter></headerFooter>"
    sez = [r for r, x in f.celle.items() if x.get(1, (0, "", ""))[2] and str(x[1][2])[:2].strip().isdigit() and r > 60 and r < L["ranni"]]
    f.interruzioni = f'<rowBreaks count="{len(sez)}" manualBreakCount="{len(sez)}">' + "".join(f'<brk id="{r - 1}" max="16383" man="1"/>' for r in sez) + "</rowBreaks>"
    p.cartella.nome("_xlnm.Print_Area", f"Analisi!$A$1:$AB${L['ranni'] - 2}", 2)
    p.cartella.nome("_xlnm.Print_Titles", "Analisi!$1:$2", 2)
    risultati = {n: "a_" + n for n in ("produzione", "consumo", "autoconsumo", "da_batteria", "immissione", "prelievo", "tagliata", "investimento", "van", "tir", "pbt", "lcoe")}
    usati = {k: "a_" + v for k, v in {"iva_detraibile": "iva_detraibile", "imposte": "imposte", "tip_tassata": "tip_tassata", "iva_bolletta": "iva_bolletta", "detrazione_aliquota": "detrazione", "prezzo_f1": "prezzo_f1",
             "prezzo_f2": "prezzo_f2", "prezzo_f3": "prezzo_f3", "prezzo_mercato_f1": "mercato_f1", "prezzo_mercato_f2": "mercato_f2", "prezzo_mercato_f3": "mercato_f3", "zona_incentivi": "zona", "costo_kwp": "costo_kwp",
             "costo_batteria": "costo_batteria", "costi_fissi": "costi_fissi", "potenza_minima": "p0", "potenza_ac": "potenza_ac", "potenza_batteria": "potenza_batteria", "tip_base": "tip_base", "tip_tetto": "tip_tetto", "tip_zona": "tip_zona",
             "ferx_prezzo": "ferx", "temperatura_minima": "t_min"}.items()}
    return f, risultati, usati
