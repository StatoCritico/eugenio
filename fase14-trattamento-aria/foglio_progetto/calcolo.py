"""Fogli «Calcolo» e «Stati»: tutto il calcolo di FORMULE_PROGETTO.md in formule, un passaggio per riga.

«Stati» tiene le proprietà dell'aria in ogni punto e le inversioni (rugiada, saturazione da entalpia) con un numero fisso di passi
di Newton; la superficie della batteria e il bulbo umido sono righe raggruppate di «Calcolo». Quando una stagione non è realizzabile i
passaggi continuano con valori innocui, così nessuna cella va in errore; i fogli dei risultati guardano `S.ok`, `A.ok`, `B.ok`,
`i.ok` e scrivono «—».
"""
from __future__ import annotations

import sys

from base import CAMPO, GRIGIO, MEDIO, QUI, ROSSO, TENUE, L, Modello, cifre, cp, dlnps, dlnps_ramo, ent, frase, lnps, lnps_ramo, media_log, num, psat, pw_x, scelto, stringa, t_hx, x_di, xsat

sys.path.insert(0, str(QUI.parent))
from aria import batterie as B, psicro as P  # noqa: E402 - solo costanti e polinomi

PASSI_RUGIADA, PASSI_SAT, PASSI_ADP, PASSI_BULBO = 5, 10, 5, 28
R0, HV = "2501", "2676"
F = {"t": "0.00", "x": "0.000000", "kw": "0.000", "v": "#,##0.0"}


class Calcolo:
    def __init__(self, M: Modello):
        self.M = M
        self.ws = M.foglio("Calcolo", "Calcolo passo per passo", [50, 9, 14, 14, 14, 14, 14, 78], "7F7F7F", ripeti="1:4")
        self.st = M.foglio("Stati", "Proprietà dell'aria nei punti", [38] + [11] * 14, "7F7F7F", ripeti="1:2")
        self.ws.sheet_properties.outlinePr.summaryBelow = True
        self.r, self.rs = 5, 2
        self.colonne: list[str] = []

    # ------------------------------------------------------------ righe di Calcolo
    def blocco(self, titolo, colonne=("",), testate=("Valore",), nota="Come si calcola"):
        self.colonne = list(colonne)
        self.M.fascia(self.ws, self.r, [titolo], 8)
        self.r += 1
        self.M.fascia(self.ws, self.r, ["Grandezza", "Unità", *testate], 8, MEDIO, "000000", "center", 26)
        self.M.metti(self.ws, f"H{self.r}", nota, b=True, fondo=MEDIO, a_capo=True, rientro=1)
        self.r += 1

    def riga(self, chiave, etichetta, unita, formule, nota="", formato=None, scelta=False, passo=False):
        """formule: una stringa (blocco a colonna unica) o {colonna: formula}. scelta: ultima colonna = sequenza usata."""
        M, ws, r = self.M, self.ws, self.r
        formato = formato or ("0.0000" if unita else "General")
        M.metti(ws, f"A{r}", etichetta, rientro=1, a_capo=True)
        M.metti(ws, f"B{r}", unita, colore=TENUE)
        if not isinstance(formule, dict):
            formule = {self.colonne[0]: formule}
        if scelta:
            sc = f"IF([selB],[B.{chiave}],[A.{chiave}])"
            formule = {**formule, "S": f"=AND({sc})" if chiave in ("ok", "h") else f"={sc}"}          # AND: resta un valore logico
        for i, c in enumerate(self.colonne):
            if c in formule:
                M.metti(ws, f"{L(3 + i)}{r}", formule[c], f"{c}.{chiave}" if c else chiave, formato=formato, fondo=GRIGIO, bordo=True, oriz="right", a_capo=chiave == "nome")
        if nota:
            M.metti(ws, f"H{r}", nota, colore=TENUE, corpo=8, a_capo=True, rientro=1)
        n = max(-(-len(nota) // 92), -(-len(etichetta) // 52), 3 if chiave == "nome" else 1)
        if n > 1:
            ws.row_dimensions[r].height = 12.5 * n
        if passo:
            ws.row_dimensions[r].outlineLevel, ws.row_dimensions[r].hidden = 1, True
        self.r += 1

    def vuota(self):
        self.r += 1

    # ------------------------------------------------------------ righe di Stati
    def testa_stati(self, titolo, testate, nota=None):
        self.rs += 2
        self.M.fascia(self.st, self.rs, [titolo], 15)
        self.rs += 1
        if nota:
            self.M.metti(self.st, f"A{self.rs}", nota, colore=TENUE, corpo=8)
            self.rs += 1
        self.M.fascia(self.st, self.rs, testate, 15, MEDIO, "000000", "center", 26)
        self.rs += 1

    def _c(self, k, v, nome=None, formato="0.0000"):
        return self.M.metti(self.st, f"{L(k)}{self.rs}", v, nome, formato=formato)

    def _rugiada(self, id, k):
        """T di rugiada dalla pressione di vapore [id.pw]: partenza di Magnus, poi passi di Newton; colonne k…k+PASSI, risultato in fondo."""
        r = self.rs
        g = f"LN([{id}.pw]/611.2)"
        self._c(k, f"=IF([{id}.pw]>=611.2,243.12*{g}/(17.62-{g}),272.62*{g}/(22.46-{g}))")
        for i in range(1, PASSI_RUGIADA + 1):
            t = f"{L(k + i - 1)}{r}"
            self._c(k + i, f"={t}-({lnps(t)}-LN([{id}.pw]))/{dlnps(t)}", f"{id}.tdew" if i == PASSI_RUGIADA else None)

    def stato(self, id, nome, t, x):
        T, X = f"[{id}.t]", f"[{id}.x]"
        self._c(1, nome)
        self._c(2, f"=MAX(-100,MIN(200,{t}))", f"{id}.t", "0.000")
        self._c(3, f"={x}", f"{id}.x", "0.0000000")
        self._c(4, f"={ent(T, X)}", f"{id}.h", "0.000")
        self._c(5, f"={pw_x(X)}", f"{id}.pw", "0.00")
        self._c(6, f"={psat(T)}", f"{id}.ps", "0.00")
        self._c(7, f"=[{id}.pw]/[{id}.ps]*100", f"{id}.ur", "0.00")
        self._c(8, f"={X}*1000", f"{id}.xg", "0.000")
        self._c(9, f"=0.287042*({T}+273.15)*(1+1.607858*{X})/([p]/1000)", f"{id}.v")
        self._rugiada(id, 10)
        self.rs += 1

    def rugiada(self, id, nome, pw):
        self._c(1, nome)
        self._c(5, f"=MAX({pw},0.001)", f"{id}.pw", "0.00")
        self._rugiada(id, 10)
        self.rs += 1


def costruisci(M: Modello) -> Calcolo:
    C = Calcolo(M)
    _aria(C)
    _acqua(C)
    _trattamento(C)
    _punti(C)
    _messaggi(C)
    _stati(C)
    return C


def _aria(C):
    riga, blocco = C.riga, C.blocco
    eps, epsl, dtv, bf = "(u_rec_eps_s/100)", "(u_rec_eps_l/100)", "u_dt_ventilatore", "u_bf"

    # ================================================================ 1 portata
    blocco("1 Luogo e portata")
    riga("dati_ok", "Ingressi validi", "", "=[n_errori]=0", "Se un dato è fuori dai limiti i risultati non si mostrano, finché non lo correggi in Dati.")
    riga("p", "Pressione dell'aria", "Pa", "=101325*(1-0.0000225577*u_quota)^5.2559", "Atmosfera standard alla quota del luogo.", F["v"])
    riga("vref", "Volume specifico di riferimento", "m³/kg", "=0.287042*293.15/([p]/1000)", "Aria a 20 °C alla pressione del luogo: le portate in m³/h sono tutte riferite a quest'aria.", "0.00000")
    riga("kV", "Portata per ogni kg/s", "m³/h", "=3600*[vref]", formato=F["v"])
    riga("volume", "Volume dell'ambiente", "m³", "=u_superficie*u_altezza", formato=F["v"])
    riga("Aest.xr", "Umidità specifica dell'ambiente, estate", "kg/kg", f"={x_di('(u_est_ura/100*' + psat('u_est_ta') + ')')}", "Dalla temperatura e dall'UR volute.", F["x"])
    riga("Ainv.xr", "Umidità specifica dell'ambiente, inverno", "kg/kg", f"={x_di('(u_inv_ura/100*' + psat('u_inv_ta') + ')')}", formato=F["x"])
    riga("primaria", "Aria primaria con terminali", "", f"={scelto('modo', 'primaria')}")
    riga("calcolo", "Aria esterna calcolata", "", f"=OR([primaria],{scelto('oa_modo', 'calcolo')})", "Sempre con l'aria primaria; con tutt'aria se lo hai scelto.")
    riga("V_est", "Portata per il carico sensibile estivo", "m³/h", f"=IF([primaria],0,u_est_qs/({cp('[Aest.xr]')}*u_est_dt)*[kV])", "Carico ÷ (calore specifico × ΔT di immissione). Con l'aria primaria il carico va ai terminali.", F["v"])
    riga("V_inv", "Portata per le dispersioni invernali", "m³/h", f"=IF([primaria],0,u_inv_qs/({cp('[Ainv.xr]')}*u_inv_dt)*[kV])", formato=F["v"])
    riga("r_persone", "Rinnovo per le persone", "m³/h", "=u_persone*u_oa_persona", formato=F["v"])
    riga("r_ricambi", "Rinnovo per i ricambi orari", "m³/h", "=u_oa_ricambi*[volume]", formato=F["v"])
    riga("r_co2", "Rinnovo per la CO₂", "m³/h", "=IF(AND(u_co2_max>0,u_co2_max>u_co2_esterna),u_persone*u_co2_persona*1000/(u_co2_max-u_co2_esterna),0)", "CO₂ prodotta ÷ differenza ammessa tra dentro e fuori.", F["v"])
    riga("rin", "Rinnovo richiesto", "m³/h", "=MAX([r_persone],[r_ricambi],[r_co2])", "Il maggiore dei tre criteri.", F["v"])
    riga("rin_c", "Criterio che decide il rinnovo", "", '=IF([rin]<=0,"nessuno",IF([r_persone]=[rin],"persone",IF([r_ricambi]=[rin],"ricambi","co2")))')
    riga("V0", "Portata di mandata", "m³/h", "=IF(ISNUMBER(u_v_imposta),u_v_imposta,MAX([V_est],[V_inv],IF([calcolo],[rin],0)))", "Quella scritta a mano, altrimenti la maggiore tra i carichi e il rinnovo.", F["v"])
    riga("comanda", "Chi comanda", "", '=IF(ISNUMBER(u_v_imposta),"imposta",IF(AND([calcolo],[rin]>MAX([V_est],[V_inv])),"rinnovo_"&[rin_c],IF([V_est]>=[V_inv],"carico_estate","carico_inverno")))')
    riga("ok", "La portata si può ricavare", "", "=AND([dati_ok],[V0]>0)")
    riga("V", "Portata usata nei passaggi", "m³/h", "=IF([V0]>0,[V0],[kV])", "Uguale alla portata di mandata; se questa manca è un valore di comodo e i risultati restano «—».", F["v"])
    riga("VOA", "Aria esterna", "m³/h", "=IF([primaria],[V],IF([calcolo],MIN([V],[rin]),[V]*u_oa_percento/100))", formato=F["v"])
    riga("f", "Quota di aria esterna", "", "=[VOA]/[V]", formato="0.0000")
    riga("m", "Portata in massa", "kg/s", "=[V]/[kV]", formato="0.00000")
    riga("mOA", "Portata in massa di aria esterna", "kg/s", "=[VOA]/[kV]", formato="0.00000")
    riga("mista", "C'è ricircolo", "", "=[f]<1")
    riga("selB", "Si usa la sequenza B", "", f"=AND({scelto('sequenza', 'B')},[f]<1-0.000000001)", "Sequenza A = miscela e poi batteria; B = batteria sull'aria esterna e poi miscela. Con tutta aria esterna sono la stessa e si usa la A.")
    C.vuota()

    # ================================================================ 2 immissione estiva e recuperatore
    blocco("2 Estate: immissione e recuperatore")
    riga("e.dlat", "Salto di umidità chiesto dal carico latente", "kg/kg", f"=u_est_ql/([m]*{R0})", formato=F["x"])
    riga("e.timm", "Temperatura di immissione richiesta", "°C", f"=IF([primaria],IF({scelto('prim_immissione', 'fredda')},u_prim_t_est,u_est_ta),u_est_ta-u_est_qs/([m]*{cp('[AE.x]')}))",
         "Tutt'aria: ambiente meno carico ÷ (portata × calore specifico). Aria primaria: neutra o quella scritta.", F["t"])
    riga("e.ximm", "Umidità specifica di immissione richiesta", "kg/kg", "=[AE.x]-[e.dlat]*IF([primaria],u_prim_latente/100,1)", formato=F["x"])
    riga("e.fatt", "L'immissione è realizzabile", "", "=AND([ok],[e.ximm]>0,[e.timm]>0)", "Serve una temperatura sopra 0 °C e un'umidità positiva.")
    riga("e.ts", "Temperatura di immissione usata nei passaggi", "°C", "=IF([e.fatt],[e.timm],u_est_ta)", "Se non è realizzabile i passaggi seguono con l'aria dell'ambiente, ma non sono risultati.", F["t"])
    riga("e.xs", "Umidità specifica usata nei passaggi", "kg/kg", "=IF([e.fatt],[e.ximm],[AE.x])", formato=F["x"])
    riga("e.tob", "Temperatura da avere prima del ventilatore", "°C", f"=[e.ts]-{dtv}", "Il ventilatore è l'ultimo componente e scalda l'aria.", F["t"])
    riga("e.rec", "Il recuperatore lavora", "", "=AND(OR(u_rec_eps_s>0,u_rec_eps_l>0),[mOA]>0,IF(u_rec_eps_l>0,[EE.h]>[AE.h],[EE.t]>[AE.t]))", "Solo se l'aria esterna è più calda dell'ambiente (con il recupero latente: se ha più entalpia); altrimenti bypass.")
    riga("e.xx", "Aria espulsa: umidità specifica prima della condensa", "kg/kg", "=[AE.x]-([RE.x]-[EE.x])", "Il recuperatore toglie all'aria espulsa quello che dà all'aria esterna.", F["x"])
    riga("e.hx", "Aria espulsa: entalpia", "kJ/kg", "=[AE.h]-([RE.h]-[EE.h])", formato=F["kw"])
    riga("e.tx", "Aria espulsa: temperatura prima della condensa", "°C", f"={t_hx('[e.hx]', '[e.xx]')}", formato=F["t"])
    riga("e.condx", "L'aria espulsa condensa", "", f"=AND([e.rec],[e.xx]>{xsat('[e.tx]')})")
    C.vuota()

    # ================================================================ 3 batteria fredda («~» = stato in ingresso, «@» = colonna)
    cc = ["a", "b1", "b2"]
    ing = {"a": "MA", "b1": "RE", "b2": "MB"}
    per = lambda f: {c: "=" + f.replace("~", ing[c]).replace("@", c + ".") for c in cc}
    blocco("3 Estate: batteria fredda", cc, ["Sequenza A", "Seq. B, aria esterna", "Seq. B, miscela"], "La batteria sceglie da sola come lavorare: umidità, temperatura, solo sensibile, nessun freddo")
    riga("m", "Portata in massa", "kg/s", {"a": "=[m]", "b1": "=[mOA]", "b2": "=[m]"}, formato="0.00000")
    riga("tob", "Temperatura da raggiungere", "°C", {"a": "=[e.tob]", "b1": "=1000", "b2": "=[e.tob]"}, "Sulla sola aria esterna si guarda solo l'umidità: 1000 vuol dire «nessun limite».", F["t"])
    riga("xob", "Umidità specifica da raggiungere", "kg/kg", {"a": "=[e.xs]", "b1": "=IF([f]>0,([e.xs]-(1-[f])*[AE.x])/[f],[AE.x])", "b2": "=[e.xs]"}, "Sull'aria esterna: quella che, dopo la miscela, dà l'umidità di immissione.", F["x"])
    riga("eps", "Efficienza della batteria doppia", "", {"a": f"=IF({scelto('post_recupero', 'doppia')},u_doppia_eps/100,0)", "b1": "=0", "b2": "=0"}, "Solo con la sequenza A.", formato="0.0000")
    riga("umi", "L'aria va deumidificata", "", per("[~.x]>[@xob]+0.0000001"))
    riga("xadp", "Umidità specifica della superficie (ADP)", "kg/kg", per(f"([@xob]-{bf}*[~.x])/(1-{bf})"), "Dal fattore di bypass.", F["x"])
    riga("imp", "Impossibile", "", per("AND([@umi],[@xadp]<=0.00001)"), "Servirebbe una superficie senza vapore.")
    riga("ts", "Rugiada dell'umidità da raggiungere", "°C", per("[@rts.tdew]"), "Dal foglio Stati.", F["t"])
    riga("lin", "Uscita sulla retta ingresso–superficie", "°C", per(f"[@rad.tdew]+{bf}*([~.t]-[@rad.tdew])"), formato=F["t"])
    riga("t1", "Temperatura di uscita se comanda l'umidità", "°C", per("MAX([@lin],[@ts])"), "Se la retta finisce oltre la saturazione l'aria esce satura.", F["t"])
    riga("man", "Riscaldamento che manca dopo", "K", per("[@tob]-[@t1]"), formato=F["t"])
    riga("um", "Comanda l'umidità", "", per("AND([@umi],NOT([@imp]),[@man]>=-0.000000001)"))
    riga("k", "Rapporto tra i calori specifici, uscita/ingresso", "", per(f"{cp('[@xob]')}/{cp('[~.x]')}"), formato="0.000000")
    riga("lim", "Pre-raffreddamento massimo senza condensa", "K", per("MAX(0,[~.t]-[~.tdew])/[@k]"), formato=F["t"])
    riga("q0", "Batteria doppia: primo valore del calore spostato", "K",
         per(f"IF([@lin]>=[@ts],MIN([@man]/(1-{bf}*[@k]),[@eps]*([~.t]-[@t1])/(1-[@eps]*{bf}*[@k]),[@lim]),MIN([@man],[@eps]*([~.t]-[@t1]),[@lim]))"),
         "Il minore tra quanto manca, quanto permette l'efficienza e il limite senza condensa, in gradi sull'aria che esce.")
    riga("q", "Batteria doppia: calore spostato", "K",
         per(f"IF(AND([@um],[@eps]>0,[@man]>0.000001),MAX(0,IF(AND([@lin]>=[@ts],[@lin]-{bf}*[@k]*[@q0]<[@ts]),MIN([@tob]-[@ts],[@eps]*([~.t]-[@ts]),[@lim]),[@q0])),0)"))
    riga("cal", "Comanda la temperatura", "", per("AND(NOT([@imp]),NOT([@um]),[~.t]>[@tob]+0.000000001)"))
    riga("tadp2", "Superficie se comanda la temperatura", "°C", per(f"IF([@cal],([@tob]-{bf}*[~.t])/(1-{bf}),0)"), "0 se questo caso non vale.", F["t"])
    riga("xadp2", "Umidità satura a quella temperatura", "kg/kg", per(xsat("[@tadp2]")), formato=F["x"])
    riga("modo", "Come lavora la batteria", "", per('IF([@imp],"impossibile",IF([@um],"umidita",IF(NOT([@cal]),"nessuno",IF([@xadp2]>=[~.x],"sensibile","temperatura"))))'))
    riga("tin", "Temperatura in ingresso alla batteria", "°C", per("[~.t]-[@k]*[@q]"), "Dopo l'eventuale pre-raffreddamento.", F["t"])
    riga("tout", "Temperatura in uscita", "°C", per(f"IF([@um],IF([@q]>0,MAX([@lin]-{bf}*[@k]*[@q],[@ts]),[@t1]),IF([@cal],[@tob],[~.t]))"), formato=F["t"])
    riga("xout", "Umidità specifica in uscita", "kg/kg", per(f'IF([@um],[@xob],IF([@modo]="temperatura",MIN([@xadp2]+{bf}*([~.x]-[@xadp2]),{xsat("MIN([@tob],80)")}),[~.x]))'), formato=F["x"])
    riga("tadp", "Temperatura della superficie (ADP)", "°C", per('IF([@um],[@rad.tdew],IF([@modo]="temperatura",[@tadp2],""))'), "Vuota se la batteria lavora asciutta.", F["t"])
    fuori = {"a": ("PA", "CA"), "b1": ("RE", "CB"), "b2": ("MB", "C2B")}
    riga("Qt", "Potenza frigorifera", "kW", {c: f"=[{c}.m]*([{i}.h]-[{u}.h])" for c, (i, u) in fuori.items()}, "Portata × differenza di entalpia.", F["kw"])
    riga("Ql", "di cui latente", "kW", {c: f"=[{c}.m]*([{i}.x]-[{u}.x])*{R0}" for c, (i, u) in fuori.items()}, formato=F["kw"])
    riga("cond", "Condensa", "kg/h", {c: f"=[{c}.m]*([{i}.x]-[{u}.x])*3600" for c, (i, u) in fuori.items()}, formato=F["kw"])
    riga("c", "La batteria serve", "", per("[@Qt]>0.000000001"))
    riga("tsup", "Superficie, o uscita se asciutta", "°C", per("IF([@c],IF(ISNUMBER([@tadp]),[@tadp],[@tout]),1000)"), "1000 se la batteria non serve.", F["t"])
    C.vuota()

    # ================================================================ 4 fine dell'estate, A e B
    AB = ["A", "B", "S"]
    ab = lambda f: {k: "=" + f.replace("@", k) for k in "AB"}
    blocco("4 Estate: post-riscaldamento, ventilatore e bilancio", AB, ["Sequenza A", "Sequenza B", "Usata"])
    riga("ok", "Si arriva alle condizioni richieste", "", {"A": "=AND([e.fatt],NOT([a.imp]))", "B": "=AND([e.fatt],[f]>0,NOT([b1.imp]),NOT([b2.imp]))"}, scelta=True)
    riga("modo", "Come lavora la batteria", "", {"A": "=[a.modo]", "B": '=IF([b1.modo]="nessuno",[b2.modo],[b1.modo])'}, scelta=True)
    riga("tcur", "Temperatura dopo il freddo", "°C", {"A": "=[DA.t]", "B": "=[C2B.t]"}, "Con la sequenza A anche dopo la batteria doppia.", F["t"], True)
    riga("tpost", "Temperatura prima del ventilatore da raggiungere", "°C", ab(f'IF([@.modo]="nessuno",MIN([e.tob],u_t_imm_min-{dtv}),[e.tob])'), "Se il freddo non serve si scalda solo fino al minimo di immissione.", F["t"], True)
    riga("h", "Serve post-riscaldamento", "", ab("AND([@.ok],[@.tcur]<[@.tpost]-0.000001)"), scelta=True)
    riga("post", "Post-riscaldamento", "kW", {"A": "=[m]*([HA.h]-[DA.h])", "B": "=[m]*([HB.h]-[C2B.h])"}, formato=F["kw"], scelta=True)
    riga("frigo", "Potenza frigorifera", "kW", {"A": "=IF([a.c],[a.Qt],0)", "B": "=IF([b1.c],[b1.Qt],0)+IF([b2.c],[b2.Qt],0)"}, formato=F["kw"], scelta=True)
    riga("lat", "di cui latente", "kW", {"A": "=IF([a.c],[a.Ql],0)", "B": "=IF([b1.c],[b1.Ql],0)+IF([b2.c],[b2.Ql],0)"}, formato=F["kw"], scelta=True)
    riga("cond", "Condensa", "kg/h", {"A": "=IF([a.c],[a.cond],0)", "B": "=IF([b1.c],[b1.cond],0)+IF([b2.c],[b2.cond],0)"}, formato=F["kw"], scelta=True)
    riga("doppia", "Calore spostato dalla batteria doppia", "kW", {"A": "=IF([a.q]>0,[m]*([MA.h]-[PA.h]),0)", "B": "=0"}, formato=F["kw"], scelta=True)
    riga("disp", "Calore di condensazione disponibile", "kW", ab(f"IF({scelto('post_recupero', 'condensazione')},[@.frigo]*(1+1/u_cond_eer)*u_cond_quota/100,0)"), "Potenza frigorifera × (1 + 1/EER) × quota recuperabile.", F["kw"], True)
    riga("pcond", "Post-riscaldamento coperto dalla condensazione", "kW", ab("MIN([@.post],[@.disp])"), formato=F["kw"], scelta=True)
    riga("netto", "Post-riscaldamento da fornire", "kW", ab("[@.post]-[@.pcond]"), formato=F["kw"], scelta=True)
    riga("tot", "Riscaldamento dopo il freddo", "kW", ab("[@.post]+[@.doppia]"), "Post-riscaldamento più batteria doppia.", F["kw"], True)
    riga("vent", "Calore del ventilatore", "kW", ab("[m]*([I@.h]-[H@.h])"), formato=F["kw"], scelta=True)
    riga("tsup", "Superficie più fredda", "°C", {"A": "=[a.tsup]", "B": "=MIN([b1.tsup],[b2.tsup])"}, formato=F["t"], scelta=True)
    riga("dt", "Ambiente meno immissione", "K", ab("[AE.t]-[I@.t]"), formato=F["t"], scelta=True)
    ric = f"([f]*(1-IF([e.rec],{epsl},0)))"
    riga("xamb", "Umidità specifica che si ottiene in ambiente", "kg/kg", ab(
        f'IF(ABS([I@.x]-[e.xs])<0.000001,[AE.x],IF(AND(OR([@.modo]="nessuno",[@.modo]="sensibile"),{ric}>0.000001),[EE.x]+[e.dlat]/{ric},[I@.x]+[e.dlat]))'),
        "Quella voluta se la macchina la raggiunge, altrimenti quella a cui il locale si assesta.", F["x"], True)
    riga("ur", "UR che si ottiene in ambiente", "%", ab(f"{pw_x('[@.xamb]')}/[AE.ps]*100"), formato=F["t"], scelta=True)
    riga("qs", "Sensibile coperto dall'aria", "kW", ab(f"[m]*{cp('[AE.x]')}*([AE.t]-[I@.t])"), formato=F["kw"], scelta=True)
    riga("ql", "Latente coperto dall'aria", "kW", ab(f"[m]*([AE.x]-[I@.x])*{R0}"), formato=F["kw"], scelta=True)
    riga("oa", "Origine della potenza: ambiente", "kW", ab("[m]*([AE.h]-[I@.h])"), "Con le entalpie: può differire di qualche centesimo dal carico scritto.", F["kw"], True)
    C.vuota()
    blocco("5 Estate: aria esterna e recuperatore nel bilancio", ["et", "el"], ["Totale", "Latente"])
    riga("est", "Aria esterna", "kW", {"et": "=[mOA]*([EE.h]-[AE.h])", "el": f"=[mOA]*([EE.x]-[AE.x])*{R0}"}, "Quello che serve per portarla alle condizioni dell'ambiente.", F["kw"])
    riga("rec", "Recuperatore", "kW", {"et": "=[mOA]*([RE.h]-[EE.h])", "el": f"=[mOA]*([RE.x]-[EE.x])*{R0}"}, "Negativo: toglie carico.", F["kw"])
    C.vuota()

    # ================================================================ 6 inverno
    blocco("6 Inverno")
    riga("i.dlat", "Salto di umidità dato dall'apporto latente", "kg/kg", f"=u_inv_ql/([m]*{R0})", formato=F["x"])
    riga("i.timm", "Temperatura di immissione richiesta", "°C", f"=IF([primaria],IF(ISNUMBER(u_prim_t_inv),u_prim_t_inv,u_inv_ta),u_inv_ta+u_inv_qs/([m]*{cp('[AI.x]')}))", formato=F["t"])
    riga("i.ximm", "Umidità specifica di immissione richiesta", "kg/kg", "=[AI.x]-[i.dlat]", formato=F["x"])
    riga("i.ok", "Si arriva alle condizioni richieste", "", "=AND([ok],[i.timm]<=60)", "Oltre 60 °C l'immissione non è realizzabile.")
    riga("i.tob", "Temperatura da avere prima del ventilatore", "°C", f"=IF([i.ok],[i.timm],u_inv_ta)-{dtv}", formato=F["t"])
    riga("i.tipo", "Umidificazione", "", f'=IF([i.ximm]<=0,"nessuna",IF({scelto("umidificazione", "vapore")},"vapore",IF({scelto("umidificazione", "adiabatica")},"adiabatica","nessuna")))')
    riga("i.h9", "Entalpia da avere prima dell'umidificatore adiabatico", "kJ/kg", f"={ent('[i9.tdew]', 'MAX([i.ximm],0.000001)')}", "Dell'aria all'umidità richiesta e all'UR di uscita dell'umidificatore.", F["kw"])
    riga("i.puo", "Il recuperatore può lavorare", "", "=AND([EI.t]<[AI.t],[mOA]>0,OR(u_rec_eps_s>0,u_rec_eps_l>0))")

    def prima(x):          # temperatura prima dell'umidificatore, data la x in ingresso
        dx = f"MAX(0,[i.ximm]-{x})"
        vap = t_hx(f"({ent('[i.tob]', f'({x}+{dx})')}-{dx}*{HV})", x)
        return f'IF(OR([i.tipo]="nessuna",{dx}<=0.0000001),[i.tob],IF([i.tipo]="vapore",{vap},MAX({t_hx("[i.h9]", x)},0)))'
    riga("i.x1", "Umidità della miscela con il recuperatore a pieno", "kg/kg", f"=[f]*([EI.x]+IF([i.puo],{epsl},0)*([AI.x]-[EI.x]))+(1-[f])*[AI.x]", formato=F["x"])
    riga("i.tlim", "Temperatura oltre cui il recupero è di troppo", "°C", f"=MAX([i.tob],{prima('[i.x1]')})", formato=F["t"])
    riga("i.g", "Parte del recuperatore che lavora", "", f"=IF([i.puo],IF(u_rec_eps_s>0,MAX(0,MIN(1,(([i.tlim]-(1-[f])*[AI.t])/[f]-[EI.t])/({eps}*([AI.t]-[EI.t])))),1),0)", "1 = a pieno; meno di 1 = parte dell'aria passa dal bypass.", formato="0.0000")
    riga("i.tp", "Temperatura da raggiungere con la batteria calda", "°C", f"={prima('[MI.x]')}", "Prima dell'umidificatore, se c'è.", F["t"])
    riga("i.p", "Serve la batteria calda", "", "=[i.tp]>[MI.t]+0.000001")
    riga("i.dx0", "Umidità da aggiungere", "kg/kg", '=IF([i.tipo]="nessuna",0,MAX(0,[i.ximm]-[MI.x]))', formato=F["x"])
    riga("i.u", "Si umidifica", "", "=[i.dx0]>0.0000001")
    riga("i.dx", "Umidità aggiunta", "kg/kg", "=IF([i.u],[i.dx0],0)", formato=F["x"])
    riga("i.pre", "Batteria calda", "kW", "=[m]*([PI.h]-[MI.h])", formato=F["kw"])
    riga("i.vap", "Potenza del vapore", "kW", f'=IF([i.tipo]="vapore",[m]*[i.dx]*{HV},0)', "Vapore a 2676 kJ/kg.", F["kw"])
    riga("i.acqua", "Acqua aggiunta", "kg/h", "=[m]*[i.dx]*3600", formato=F["kw"])
    riga("i.h", "Serve post-riscaldamento", "", '=AND([i.u],[i.tipo]="adiabatica",[i.tob]>[UI.t]+0.000001)')
    riga("i.post", "Post-riscaldamento", "kW", "=[m]*([HI.h]-[UI.h])", formato=F["kw"])
    riga("i.caldo", "Potenza delle batterie calde", "kW", "=[i.pre]+[i.post]", formato=F["kw"])
    riga("i.vent", "Calore del ventilatore", "kW", "=[m]*([II.h]-[HI.h])", formato=F["kw"])
    riga("i.dt", "Immissione meno ambiente", "K", "=[II.t]-[AI.t]", formato=F["t"])
    riga("i.qs", "Dispersioni coperte dall'aria", "kW", f"=[m]*{cp('[AI.x]')}*([II.t]-[AI.t])", formato=F["kw"])
    ric = f"([f]*(1-[i.g]*{epsl}))"
    riga("i.xamb", "Umidità specifica che si ottiene in ambiente", "kg/kg", f"=IF(ABS([II.x]-[i.ximm])<0.000001,[AI.x],IF(AND(NOT([i.u]),{ric}>0.000001),[EI.x]+[i.dlat]/{ric},[II.x]+[i.dlat]))", formato=F["x"])
    riga("i.ur", "UR che si ottiene in ambiente", "%", f"={pw_x('[i.xamb]')}/[AI.ps]*100", formato=F["t"])
    riga("i.xx", "Aria espulsa: umidità specifica prima della condensa", "kg/kg", "=[AI.x]-([RI.x]-[EI.x])", formato=F["x"])
    riga("i.hx", "Aria espulsa: entalpia", "kJ/kg", "=[AI.h]-([RI.h]-[EI.h])", formato=F["kw"])
    riga("i.tx", "Aria espulsa: temperatura prima della condensa", "°C", f"={t_hx('[i.hx]', '[i.xx]')}", formato=F["t"])
    riga("i.condx", "L'aria espulsa condensa", "", f"=AND([i.g]>0,[i.xx]>{xsat('[i.tx]')})")
    C.vuota()
    blocco("7 Inverno: da dove viene la potenza", ["it", "il"], ["Totale", "Latente"])
    riga("amb", "Ambiente", "kW", {"it": "=[m]*([II.h]-[AI.h])", "il": f"=[m]*([II.x]-[AI.x])*{R0}"}, formato=F["kw"])
    riga("est", "Aria esterna", "kW", {"it": "=[mOA]*([AI.h]-[EI.h])", "il": f"=[mOA]*([AI.x]-[EI.x])*{R0}"}, formato=F["kw"])
    riga("rec", "Recuperatore", "kW", {"it": "=[mOA]*([EI.h]-[RI.h])", "il": f"=[mOA]*([EI.x]-[RI.x])*{R0}"}, "Negativo: toglie carico.", F["kw"])
    C.vuota()


def _acqua(C):
    """8-10: fluido e batterie lato acqua, stesse formule e polinomi di aria/batterie.py."""
    riga, blocco, G = C.riga, C.blocco, B.GLICOLI
    nessuno, eti = f"({scelto('glicole', 'nessuno')})", scelto("glicole", "etilenico")
    blocco("8 Acqua delle batterie", ["wf", "wc"], ["Fredda", "Calda"], "Densità e calore specifico: polinomi ricavati da CoolProp (dati ASHRAE), glicole in % di volume")
    due = lambda f: {k: "=" + f.replace("@", k) for k in ("wf", "wc")}
    riga("tm", "Temperatura media", "°C", {"wf": "=(u_fredda_in+u_fredda_out)/2", "wc": "=(u_calda_in+u_calda_out)/2"}, formato=F["t"])
    riga("dw", "Salto dell'acqua", "K", {"wf": "=u_fredda_out-u_fredda_in", "wc": "=u_calda_in-u_calda_out"}, formato=F["t"])
    riga("ck", "Glicole nel polinomio", "%", due("MAX(10,u_glicole_percento)"), "I polinomi valgono dal 10 %: sotto si interpola con l'acqua pura.", "0.0")
    riga("peso", "Peso del polinomio del glicole", "", due(f"IF({nessuno},0,MIN(1,u_glicole_percento/10))"), formato="0.00")
    gelo = lambda g: "([@.ck]*(" + f"{num(G[g]['gelo'][0])}+[@.ck]*({num(G[g]['gelo'][1])}+[@.ck]*{num(G[g]['gelo'][2])})))"
    riga("gk", "Congelamento a quella concentrazione", "°C", due(f"IF({eti},{gelo('etilenico')},{gelo('propilenico')})"), formato=F["t"])
    riga("tg", "Congelamento del fluido", "°C", due("[@.peso]*[@.gk]"), formato=F["t"])
    riga("tp", "Temperatura nel polinomio dell'acqua", "°C", due("MAX(0,MIN(100,[@.tm]))"), formato=F["t"])
    riga("tq", "Temperatura nel polinomio del glicole", "°C", due("MAX([@.gk],MIN(100,[@.tm]))"), formato=F["t"])

    def pura(k):
        s = num(k[-1])
        for v in reversed(k[:-1]):
            s = f"({num(v)}+[@.tp]*{s})"
        return s

    def mix(k):
        c, t = "[@.ck]", "[@.tq]"
        return "(" + "+".join(f"{num(v)}{z}" for v, z in zip(k, ("", f"*{c}", f"*{c}^2", f"*{t}", f"*{t}^2", f"*{c}*{t}", f"*{c}^2*{t}", f"*{c}*{t}^2"))) + ")"
    for k, nome, un, fo in (("rho", "Densità", "kg/m³", "0.00"), ("cp", "Calore specifico", "kJ/(kg K)", "0.0000")):
        riga(k + "0", nome + " dell'acqua pura", un, due(pura(B.H2O[k])), formato=fo)
        riga(k, nome + " del fluido", un, due(f"[@.{k}0]+[@.peso]*(IF({eti},{mix(G['etilenico'][k])},{mix(G['propilenico'][k])})-[@.{k}0])"), formato=fo)
    C.vuota()

    bb = ["q1", "q2", "q3", "q4", "q5"]
    fr, ca = bb[:2], bb[2:]
    blocco("9 Batterie lato acqua (macchina usata)", bb, ["Fredda", "Fredda, sulla miscela", "Post, estate", "Calda, inverno", "Post, inverno"], "Celle vuote: la batteria non serve o la grandezza non si può calcolare")
    s = lambda a, b: f"IF([selB],{b},{a})"
    riga("c", "La batteria serve", "", {"q1": f"=AND([S.ok],{s('[a.c]', '[b1.c]')})", "q2": "=AND([S.ok],[selB],[b2.c])", "q3": "=AND([S.ok],[S.h])", "q4": "=AND([i.ok],[i.p])", "q5": "=AND([i.ok],[i.h])"})
    se = lambda f: {k: f"=IF([{k}.c],{v}," + '"")' for k, v in f.items()}
    ovunque = lambda f, dove=bb: se({k: f.replace("@", k) for k in dove})
    riga("nome", "Batteria", "", {"q1": '=IF([selB],"Batteria sull\'aria esterna","Batteria fredda")&", estate"', "q2": "Batteria sulla miscela, estate", "q3": "Post-riscaldamento, estate",
                                 "q4": '=IF(AND([i.u],[i.tipo]="adiabatica"),"Preriscaldamento","Batteria calda")&", inverno"', "q5": "Post-riscaldamento, inverno"})
    coppie = {"q1": (s("[PA.@]", "[RE.@]"), s("[CA.@]", "[CB.@]")), "q2": ("[MB.@]", "[C2B.@]"), "q3": (s("[DA.@]", "[C2B.@]"), s("[HA.@]", "[HB.@]")), "q4": ("[MI.@]", "[PI.@]"), "q5": ("[UI.@]", "[HI.@]")}
    for j, dove in ((0, "ingresso"), (1, "uscita")):
        for g, un, fo in (("t", "°C", F["t"]), ("x", "kg/kg", F["x"])):
            riga(f"{g}{j + 1}", f"Aria: {'temperatura' if g == 't' else 'umidità specifica'} in {dove}", un, se({k: v[j].replace("@", g) for k, v in coppie.items()}), formato=fo)
    riga("m", "Portata d'aria", "kg/s", se({"q1": s("[m]", "[mOA]"), **{k: "[m]" for k in bb[1:]}}), formato="0.00000")
    riga("Q", "Potenza sull'aria", "kW", se({"q1": s("[a.Qt]", "[b1.Qt]"), "q2": "[b2.Qt]", "q3": "[S.post]", "q4": "[i.pre]", "q5": "[i.post]"}), formato=F["kw"])
    riga("Qw", "Potenza dall'acqua", "kW", se({**{k: f"[{k}.Q]" for k in bb}, "q3": "[S.netto]"}), "Il calore preso dalla condensazione non passa dall'acqua calda.", F["kw"])
    w = {k: "wf" if k in fr else "wc" for k in bb}
    riga("acqua", "Portata d'acqua", "l/h", se({k: f'IF([{w[k]}.dw]>0,[{k}.Qw]/[{w[k]}.dw]/[{w[k]}.cp]/[{w[k]}.rho]*3600000,"")' for k in bb}), formato=F["v"])
    wi = {k: "u_fredda_in" if k in fr else "u_calda_in" for k in bb}
    wo = {k: "u_fredda_out" if k in fr else "u_calda_out" for k in bb}
    riga("inc", "Aria e acqua si incrociano", "", se({k: (f"OR([{k}.t1]<={wo[k]},[{k}.t2]<={wi[k]})" if k in fr else f"OR({wi[k]}<=[{k}.t2],{wo[k]}<=[{k}.t1])") for k in bb}))
    segno = lambda k: f"IF([{k}.t1]+[{k}.t2]>={wi[k]}+{wo[k]},1,-1)"
    riga("d1", "Differenza lato ingresso aria", "K", se({k: f"{segno(k)}*([{k}.t1]-{wo[k]})" for k in bb}), "Acqua in controcorrente.", F["t"])
    riga("d2", "Differenza lato uscita aria", "K", se({k: f"{segno(k)}*([{k}.t2]-{wi[k]})" for k in bb}), formato=F["t"])
    riga("L", "Differenza media logaritmica", "K", se({k: f'IF([{k}.inc],"",{media_log(f"[{k}.d1]", f"[{k}.d2]")})' for k in bb}), "Vuota se le temperature si incrociano.", "0.000")
    riga("si", "Lo scambio è possibile", "", se({k: f"AND(ISNUMBER([{k}.L]),[{w[k]}.dw]>0)" for k in bb}))
    riga("bag", "La batteria condensa", "", ovunque("([@.x1]-[@.x2]>0.000001)", fr))
    riga("sat", "L'aria esce satura", "", ovunque(f"([@.x2]>={xsat('[@.t2]')}*0.9999)", fr))
    pen = "(([@.x1]-[@.x2])/([@.t1]-[@.t2]))"
    minimo = {"q1": s("[a.tadp]", "[b1.tadp]"), "q2": "[b2.tadp]"}
    riga("tdes", "Superficie (ADP) usata per la potenza", "°C", se({k: f'IF([{k}.bag],{v},"")' for k, v in minimo.items()}), "Sta sulla retta ingresso–uscita, ma la retta può incontrare la saturazione anche prima.", F["t"])
    cerca = lambda f: ovunque(f'IF([@.bag],IF([@.sat],[@.t2],{f}),"")', fr)
    # due rami, perché la curva di saturazione ha uno spigolo a 0 °C: prima sull'acqua, poi sul ghiaccio
    for ramo, nome, inizio in (("n", "acqua", "[@.t2]"), ("g", "ghiaccio", "MIN([@.t2],0.01)")):
        acqua = ramo == "n"
        riga(f"{ramo}0", f"Superficie, ramo {nome}: partenza", "°C", cerca(inizio), f"Primo incontro della retta con la saturazione sopra {nome}: {PASSI_ADP} passi con la parabola che approssima la differenza." if acqua else "Serve solo se sull'acqua non c'è incontro.", F["t"])
        for i in range(PASSI_ADP + 1):
            t = f"[@.{ramo}{i}]"
            riga(f"{ramo}p{i}", f"Superficie, ramo {nome}, passo {i}: saturazione", "Pa", cerca(f"EXP({lnps_ramo(t, acqua)})"), passo=True)
            riga(f"{ramo}x{i}", f"Superficie, ramo {nome}, passo {i}: umidità satura", "kg/kg", cerca(f"0.621945*[@.{ramo}p{i}]/([p]-[@.{ramo}p{i}])"), formato=F["x"], passo=True)
            riga(f"{ramo}d{i}", f"Superficie, ramo {nome}, passo {i}: pendenza della saturazione", "1/K", cerca(f"[@.{ramo}x{i}]*[p]*{dlnps_ramo(t, acqua)}/([p]-[@.{ramo}p{i}])"), formato="0.00E+00", passo=True)
            riga(f"{ramo}c{i}", f"Superficie, ramo {nome}, passo {i}: curvatura", "1/K²", cerca(f"[@.{ramo}d{i}]*({dlnps_ramo(t, acqua)}*(1+2*[@.{ramo}p{i}]/([p]-[@.{ramo}p{i}]))-2/({t}+273.15))"), formato="0.00E+00", passo=True)
            riga(f"{ramo}s{i}", f"Superficie, ramo {nome}, passo {i}: distanza dalla retta", "kg/kg", cerca(f"[@.x2]+{pen}*({t}-[@.t2])-[@.{ramo}x{i}]"), formato="0.00E+00", passo=True)
            if i < PASSI_ADP:
                g, g1, c = f"[@.{ramo}s{i}]", f"({pen}-[@.{ramo}d{i}])", f"[@.{ramo}c{i}]"
                riga(f"{ramo}q{i}", f"Superficie, ramo {nome}, passo {i}: discriminante", "", cerca(f"{g1}*{g1}+2*{g}*{c}"), formato="0.00E+00", passo=True)
                q = f"[@.{ramo}q{i}]"
                riga(f"{ramo}{i + 1}", f"Superficie, ramo {nome}: passo {i + 1}", "°C", cerca(
                    f"MAX(-90,MIN([@.t2],{t}+IF({q}<0,{g1}/{c},IF({g1}-SQRT(ABS({q}))<-1E-15,-2*{g}/({g1}-SQRT(ABS({q}))),0))))"), formato="0.000000", passo=True)
    k = PASSI_ADP
    riga("adp", "Superficie (ADP)", "°C", cerca(f"IF(AND([@.t2]>0.01,[@.n{k}]>0.01,[@.ns{k}]>=-1E-10),MAX([@.n{k}],[@.tdes]),IF([@.tdes]>0.01,[@.tdes],MAX([@.g{k}],[@.tdes])))"), "Primo incontro con la saturazione della retta ingresso–uscita.", "0.000")
    hs = lambda t: ent(t, xsat(t))
    d = lambda k, j, a: f"({ent(f'[{k}.t{j}]', f'[{k}.x{j}]')}-[hs.{a}])"
    riga("hl", "Differenza media logaritmica di entalpia", "kJ/kg", se({k: f'IF([{k}.bag],{media_log(d(k, 1, "o"), d(k, 2, "i"))},"")' for k in fr}), "Tra l'aria e l'aria satura alla temperatura dell'acqua: vale per la batteria che condensa.", "0.000")
    cpm = lambda k: cp(f"(([{k}.x1]+[{k}.x2])/2)")
    riga("UA", "Capacità di scambio UA", "kW/K", {**se({k: f'IF([{k}.si],IF([{k}.bag],IF(ISNUMBER([{k}.hl]),[{k}.Q]/[{k}.hl]*({cpm(k)}*2/3+[hs.c]/3),""),[{k}.Q]/[{k}.L]),"")' for k in fr}),
                                                  **se({k: f'IF([{k}.si],[{k}.Q]/[{k}.L],"")' for k in ca})}, "Batteria che condensa: due terzi della resistenza sul lato aria.")
    riga("vel", "Velocità frontale dell'aria", "m/s", ovunque('IF(ISNUMBER(u_sup_frontale),[@.m]*0.287042*([@.t1]+273.15)*(1+1.607858*[@.x1])/([p]/1000)/u_sup_frontale,"")'), "Solo se hai scritto la superficie frontale.", "0.00")
    C.vuota()
    blocco("10 Aria satura alla temperatura dell'acqua fredda")
    riga("hs.i", "Entalpia alla mandata", "kJ/kg", "=" + hs("u_fredda_in"), formato="0.000")
    riga("hs.o", "Entalpia al ritorno", "kJ/kg", "=" + hs("u_fredda_out"), formato="0.000")
    largo = "ABS(u_fredda_out-u_fredda_in)>0.01"
    riga("hs.c", "Pendenza media", "kJ/(kg K)", f"=IF({largo},([hs.o]-[hs.i])/(u_fredda_out-u_fredda_in),({hs('(u_fredda_in+0.05)')}-{hs('(u_fredda_in-0.05)')})/0.1)")
    C.vuota()


def _trattamento(C):
    """11: i quattro trattamenti singoli, come i tipi 12–15 di aria/psicro.py. Leggono solo il proprio gruppo di Dati e la quota."""
    riga, blocco, T = C.riga, C.blocco, P.TIPICI
    tipo = [f"u_s_tipo={stringa(t)}" for t in P.TIPI[11:15]]
    val = lambda i, k, d: f"IF(AND({tipo[i]},ISNUMBER(u_s_p{k})),u_s_p{k},{num(d)})"
    ha = lambda i, k: f"AND({tipo[i]},ISNUMBER(u_s_p{k}))"
    blocco("11 Trattamento singolo (indipendente dalla macchina)")
    riga("s.dati", "Dati del trattamento validi", "", "=[n_errori_s]=0", "Conta anche l'altitudine, l'unico dato in comune con la macchina.")
    riga("s.m", "Portata in massa", "kg/s", "=u_s_v/[kV]", "Portata riferita ad aria a 20 °C alla pressione del luogo.", "0.00000")
    # --- evaporativo
    riga("w.eff", "Evaporativo: efficienza", "", f"=MAX(0,MIN(1,{val(0, 1, T['effEvaporativo'])}))", "Vuoto = valore tipico; limitata tra 0 e 1.", "0.00")
    riga("w.cicli", "Evaporativo: cicli di concentrazione", "", f"={val(0, 3, T['cicliConcentrazione'])}")
    riga("w.b0", "Bulbo umido: partenza", "°C", "=([SI.tdew]+[SI.t])/2", f"Bisezione tra la rugiada e la temperatura: {PASSI_BULBO} passi, nelle righe raggruppate. Sotto 0 °C vale la formula sul ghiaccio.", F["t"])
    for i in range(1, PASSI_BULBO + 1):
        w = f"[w.b{i - 1}]"
        ws = xsat(w)
        xb = (f"IF({w}>=0,((2501-2.326*{w})*{ws}-1.006*([SI.t]-{w}))/(2501+1.86*[SI.t]-4.186*{w}),"
              f"((2830-0.24*{w})*{ws}-1.006*([SI.t]-{w}))/(2830+1.86*[SI.t]-2.1*{w}))")
        riga(f"w.b{i}", f"Bulbo umido: passo {i}", "°C", f"={w}+IF({xb}>MAX([SI.x],0.0000001),-1,1)*([SI.t]-[SI.tdew])/2^{i + 1}", formato="0.000000", passo=True)
    riga("w.tw", "Bulbo umido", "°C", f"=[w.b{PASSI_BULBO}]", formato="0.000")
    riga("w.gelo", "Evaporativo: bulbo umido a 0 °C o sotto", "", "=[w.tw]<=0")
    riga("w.t0", "Evaporativo: uscita secondo l'efficienza", "°C", "=[SI.t]-[w.eff]*MAX(0,[SI.t]-[w.tw])", formato=F["t"])
    riga("w.t", "Evaporativo: temperatura di uscita", "°C", f"=IF([w.gelo],[SI.t],IF({ha(0, 2)},MIN([SI.t],MAX([w.t0],u_s_p2)),[w.t0]))", "Non scende sotto la temperatura minima, se l'hai scritta.", F["t"])
    riga("w.x", "Evaporativo: umidità specifica di uscita", "kg/kg", "=IF([w.t]<[SI.t],MAX([SI.x],([SI.h]-[SI.x]*4.186*[w.tw]-1.006*[w.t])/(2501+1.86*[w.t]-4.186*[w.tw])),[SI.x])", "Bilancio di entalpia con l'acqua a temperatura di bulbo umido.", F["x"])
    riga("w.acqua", "Evaporativo: acqua consumata con lo spurgo", "kg/h", "=[s.m]*([w.x]-[SI.x])*3600*IF([w.cicli]>1,[w.cicli]/([w.cicli]-1),1)", "Acqua evaporata × C/(C − 1), con C cicli.", F["kw"])
    # --- deumidificatore
    riga("d.xt", "Deumidificatore: umidità di uscita richiesta", "kg/kg", f"=IF({ha(1, 1)},u_s_p1/1000,-1)", "−1 se manca.", F["x"])
    riga("d.xadp", "Deumidificatore: umidità della superficie", "kg/kg", "=IF([d.xt]>0,([d.xt]-0.1*[SI.x])/0.9,-1)", "Fattore di bypass 0,10.", F["x"])
    riga("d.k", "Deumidificatore: resa o COP usati", "", f"=IF({ha(1, 2)},u_s_p2,{val(1, 3, T['copDeumidificatore'])})", "La resa [kg/kWh], se scritta, vale più del COP.")
    riga("d.ok", "Deumidificatore: dati validi", "", "=AND([d.xadp]>0,[d.k]>0)")
    riga("d.no", "Deumidificatore: aria già abbastanza secca", "", "=[d.xt]>=[SI.x]")
    riga("d.si", "Deumidificatore: lavora", "", "=AND([d.ok],NOT([d.no]))")
    riga("d.dx", "Deumidificatore: acqua tolta per kg d'aria", "kg/kg", "=IF([d.si],[SI.x]-[d.xt],0)", formato=F["x"])
    riga("d.te", "Deumidificatore: uscita dall'evaporatore", "°C", '=IF([d.si],[sd.tdew]+0.1*([SI.t]-[sd.tdew]),"")', formato=F["t"])
    riga("d.hw", "Deumidificatore: entalpia della condensa", "kJ/kg", "=4.186*MAX(0,[sd.tdew])", formato=F["kw"])
    riga("d.qe", "Deumidificatore: calore tolto dall'evaporatore", "kJ/kg", f"=IF([d.si],[SI.h]-{ent('[d.te]', '[d.xt]')}-[d.dx]*[d.hw],0)", formato=F["kw"])
    riga("d.pel", "Deumidificatore: elettricità", "kJ/kg", f"=IF([d.si],IF({ha(1, 2)},[d.dx]*3600/u_s_p2,[d.qe]/[d.k]),0)", formato=F["kw"])
    riga("d.t", "Deumidificatore: temperatura di uscita", "°C", f"=IF([d.si],{t_hx('([SI.h]-[d.dx]*[d.hw]+[d.pel])', '[d.xt]')},[SI.t])", "Tutta l'elettricità finisce nell'aria.", F["t"])
    # --- espansione diretta
    riga("x.bf", "Espansione diretta: fattore di bypass", "", f"={val(2, 2, T['bfDx'])}")
    riga("x.eer", "Espansione diretta: EER", "", f"={val(2, 3, T['eerDx'])}")
    riga("x.ok", "Espansione diretta: dati validi", "", f"=AND({ha(2, 1)},[x.bf]>=0,[x.bf]<1,[x.eer]>0)")
    riga("x.si", "Espansione diretta: lavora", "", "=IF([x.ok],u_s_p1<[SI.t],FALSE)", "La superficie deve essere più fredda dell'aria.")
    riga("x.xe", "Espansione diretta: umidità satura della superficie", "kg/kg", f"=IF([x.si],{xsat('u_s_p1')},0)", formato=F["x"])
    riga("x.t", "Espansione diretta: temperatura di uscita", "°C", "=IF([x.si],u_s_p1+[x.bf]*([SI.t]-u_s_p1),[SI.t])", formato=F["t"])
    riga("x.x", "Espansione diretta: umidità specifica di uscita", "kg/kg", "=IF(AND([x.si],[x.xe]<[SI.x]),[x.xe]+[x.bf]*([SI.x]-[x.xe]),[SI.x])", formato=F["x"])
    # --- ruota
    riga("r.xt", "Ruota: umidità di uscita richiesta", "kg/kg", f"=IF({ha(3, 1)},u_s_p1/1000,-1)", "−1 se manca.", F["x"])
    riga("r.k", "Ruota: calore di adsorbimento ÷ latente", "", f"={val(3, 2, T['adsorbimento'])}")
    riga("r.er", "Ruota: calore di rigenerazione per kg d'acqua", "kWh/kg", f"={val(3, 3, T['rigenerazione'])}")
    riga("r.ok", "Ruota: dati validi", "", "=AND([r.xt]>0,[r.k]>=1,[r.er]>0)")
    riga("r.no", "Ruota: aria già abbastanza secca", "", "=[r.xt]>=[SI.x]")
    riga("r.si", "Ruota: lavora", "", "=AND([r.ok],NOT([r.no]))")
    riga("r.t", "Ruota: temperatura di uscita", "°C", f"=IF([r.si],[SI.t]+[r.k]*{R0}*([SI.x]-[r.xt])/{cp('[r.xt]')},[SI.t])", "Il calore di adsorbimento resta nell'aria.", F["t"])
    # --- quello scelto
    sc = lambda a, b, c, d: f"IF({tipo[0]},{a},IF({tipo[1]},{b},IF({tipo[2]},{c},{d})))"
    riga("s.t", "Uscita: temperatura", "°C", "=" + sc("[w.t]", "[d.t]", "[x.t]", "[r.t]"), "Del trattamento scelto.", F["t"])
    riga("s.x", "Uscita: umidità specifica", "kg/kg", "=" + sc("[w.x]", "IF([d.si],[d.xt],[SI.x])", "[x.x]", "IF([r.si],[r.xt],[SI.x])"), formato=F["x"])
    riga("s.manca", "Manca il primo parametro", "", f"=AND(NOT({tipo[0]}),NOT(ISNUMBER(u_s_p1)))")
    riga("s.ok", "Il trattamento si può calcolare", "", f"=AND([s.dati],NOT([s.manca]),{sc('NOT([w.gelo])', '[d.ok]', '[x.si]', '[r.ok]')})")
    riga("s.no", "Il trattamento non serve", "", f"=AND([s.ok],{sc('FALSE', '[d.no]', 'FALSE', '[r.no]')})", "L'aria in ingresso è già più secca di quella chiesta.")
    riga("s.Qt", "Potenza totale sull'aria", "kW", "=[s.m]*([SU.h]-[SI.h])", "Negativa: calore tolto all'aria.", F["kw"])
    riga("s.Ql", "di cui latente", "kW", f"=[s.m]*([SU.x]-[SI.x])*{R0}", formato=F["kw"])
    riga("s.Qs", "di cui sensibile", "kW", "=[s.Qt]-[s.Ql]", formato=F["kw"])
    riga("s.acqua", "Acqua data all'aria", "kg/h", "=[s.m]*([SU.x]-[SI.x])*3600", "Negativa: acqua tolta.", F["kw"])
    riga("s.pel", "Potenza elettrica", "kW", "=[s.m]*" + sc("0", "[d.pel]", "IF([x.si],([SI.h]-[SU.h])/[x.eer],0)", "0"), formato=F["kw"])
    riga("s.qrig", "Calore di rigenerazione", "kW", "=" + sc("0", "0", "0", "-[s.acqua]*[r.er]"), formato=F["kw"])
    C.vuota()
    C.tipo_s = tipo


# punti nell'ordine dell'aria: (c'è, nome, stato A, stato B, portata); per l'estate i due casi A e B stanno sulla stessa riga
def _punti(C):
    s, q = (lambda a, b: f"IF([selB],{b},{a})"), stringa
    adia = 'AND([i.u],[i.tipo]="adiabatica")'
    gruppi = {"pe": [("TRUE", q("aria esterna"), "EE", None, "[mOA]"), ("[e.rec]", q("dopo il recuperatore"), "RE", None, "[mOA]"),
                     (s("[mista]", "[b1.c]"), s(q("miscela con il ricircolo"), q("dopo la batteria sull'aria esterna")), "MA", "CB", s("[m]", "[mOA]")),
                     (s("[a.q]>0", "[mista]"), s(q("dopo il pre-raffreddamento"), q("miscela con il ricircolo")), "PA", "MB", "[m]"),
                     (s("[a.c]", "[b2.c]"), s(q("dopo la batteria fredda"), q("dopo la batteria sulla miscela")), "CA", "C2B", "[m]"),
                     (s("[a.q]>0", "FALSE"), q("dopo la batteria doppia"), "DA", "C2B", "[m]"), ("[S.h]", q("dopo il post-riscaldamento"), "HA", "HB", "[m]"),
                     ("TRUE", q("immissione"), "IA", "IB", "[m]"), ("TRUE", q("ambiente (ripresa)"), "AE", None, "[m]"), ("TRUE", q("aria espulsa"), "XE", None, "[mOA]")],
              "pi": [("TRUE", q("aria esterna"), "EI", None, "[mOA]"), ("[i.g]>0", q("dopo il recuperatore"), "RI", None, "[mOA]"), ("[mista]", q("miscela con il ricircolo"), "MI", None, "[m]"),
                     ("[i.p]", f"IF({adia},{q('dopo il preriscaldamento')},{q('dopo la batteria calda')})", "PI", None, "[m]"),
                     ("[i.u]", f"IF([i.tipo]=\"vapore\",{q('dopo il vapore')},{q('dopo l' + chr(39) + 'umidificatore')})", "UI", None, "[m]"), ("[i.h]", q("dopo il post-riscaldamento"), "HI", None, "[m]"),
                     ("TRUE", q("immissione"), "II", None, "[m]"), ("TRUE", q("ambiente (ripresa)"), "AI", None, "[m]"), ("TRUE", q("aria espulsa"), "XI", None, "[mOA]")]}
    C.n_punti = {}
    for k, righe in gruppi.items():
        C.testa_stati(f"Punti della macchina, nell'ordine dell'aria: {'estate' if k == 'pe' else 'inverno'}", ["Punto", "Numero", "T [°C]", "x [g/kg]", "UR [%]", "h [kJ/kg]", "Rugiada [°C]", "Aria [m³/h]", "C'è"],
                      "Da qui leggono la tabella e il diagramma. Il numero cresce solo per i punti che la macchina ha davvero.")
        r0 = C.rs
        for i, (ce, nome, a, b, m) in enumerate(righe):
            g = lambda c: f"[{a}.{c}]" if b is None else s(f"[{a}.{c}]", f"[{b}.{c}]")
            C._c(1, "=" + nome, f"{k}{i}.nome")
            C._c(2, f"=COUNTIF(I${r0}:I{C.rs},TRUE)", f"{k}{i}.n", "0")
            for j, (c, fo) in enumerate((("t", "0.000"), ("xg", "0.000"), ("ur", "0.00"), ("h", "0.000"), ("tdew", "0.000"))):
                C._c(3 + j, "=" + g(c), f"{k}{i}.{c}", fo)
            C._c(8, f"={m}*{g('v')}*3600", f"{k}{i}.V", "0.0")
            C._c(9, f"={ce}", f"{k}{i}.c", "General")
            C.rs += 1
        C.n_punti[k] = (r0, C.rs - 1, len(righe))


def _messaggi(C):
    """12: ogni avviso possibile con la sua condizione; Risultati mostra solo quelli veri."""
    T = lambda x: cifre(x) + '&" °C"'
    out: list[tuple] = []

    def m(codice, dove, livello, cond, modello, **parti):
        out.append((codice, dove, livello, cond, frase(modello, **parti)))
    e = lambda c: f"AND([S.ok],{c})"
    i = lambda c: f"AND([i.ok],{c})"
    fermo = '[S.modo]="nessuno"'
    m("dati", "Dati", "errore", "NOT([dati_ok])", "Dati non validi: {n}. Sono in rosso nel foglio Dati; i risultati tornano quando li correggi.", n=cifre("[n_errori]", 0))
    m("carichi_nulli", "Portata", "errore", "AND([dati_ok],[V0]<=0,NOT([primaria]))", "Con i carichi sensibili a zero la portata non si può ricavare: scrivi un carico, calcola l'aria esterna oppure scrivi la portata a mano.")
    m("rinnovo_nullo", "Portata", "errore", "AND([dati_ok],[V0]<=0,[primaria])", "Per l'aria primaria serve almeno un criterio di rinnovo (persone, ricambi o CO₂) o la portata scritta a mano.")
    m("co2_non_valida", "Portata", "attenzione", "AND([dati_ok],u_co2_max>0,u_co2_max<=u_co2_esterna)", "La CO₂ massima deve essere più alta di quella esterna: il criterio della CO₂ non è usato.")
    m("portata_sotto_rinnovo", "Portata", "attenzione", "AND([ok],[calcolo],[V0]<[rin]-0.000001)", "La portata scritta a mano ({v} m³/h) non basta per il rinnovo richiesto ({r} m³/h).", v=cifre("[V]", 0), r=cifre("[rin]", 0))
    # estate
    troppo_poca = "Con questa portata l'aria andrebbe immessa a {t}: non è realizzabile. Aumenta la portata o affida una parte del carico ai terminali."
    m("portata_insufficiente", "Estate", "errore", "AND([ok],[e.timm]<=0)", troppo_poca, t=T("[e.timm]"))
    m("x_impossibile", "Estate", "errore", "AND([ok],[e.timm]>0,OR([e.ximm]<=0,AND(NOT([selB]),[a.imp])))", "Il carico latente è troppo alto per questa portata: servirebbe aria quasi senza vapore. Aumenta la portata, riduci il latente da coprire o il fattore di bypass.")
    m("b_senza_esterna", "Estate", "attenzione", "AND([ok],[selB],[f]<=0)", "Senza aria esterna la batteria sulla sola aria esterna non può lavorare.")
    m("b_senza_doppia", "Estate", "info", f"AND([ok],[selB],{scelto('post_recupero', 'doppia')})", "La batteria doppia è calcolata solo con la miscela prima della batteria: qui non è considerata.")
    m("b_impossibile", "Estate", "attenzione", "AND([selB],[e.fatt],[f]>0,OR([b1.imp],[b2.imp]))", "Con così poca aria esterna la batteria dovrebbe seccarla troppo: questa sequenza non arriva all'umidità richiesta.")
    m("freddo_non_serve", "Estate", "info", e(fermo), "Non serve freddo: nelle condizioni di progetto l'aria che arriva alla batteria ({a}) è già abbastanza fresca e asciutta.{b}", a=T("([IS.t]-u_dt_ventilatore)"),
      b='IF([primaria],"",' + frase(" L'immissione è a {i}, contro i {r} richiesti dal carico.", i=T("[IS.t]"), r=T("[e.timm]")) + ")")
    m("freddo_sensibile", "Estate", "info", e('[S.modo]="sensibile"'), "Basta il raffreddamento sensibile: l'aria che arriva alla batteria è già più secca di quella di immissione, quindi la batteria lavora asciutta e non serve post-riscaldamento.")
    m("comanda_temperatura", "Estate", "info", e('[S.modo]="temperatura"'), "Comanda la temperatura: per arrivare a {t} la batteria toglie più umidità del necessario e il post-riscaldamento non serve.", t=T("[e.timm]"))
    m("acqua_non_basta", "Estate", "attenzione", e("[S.tsup]<=u_fredda_in"), "L'acqua a {w} non è abbastanza fredda: la superficie della batteria dovrebbe stare a {t}. Aumenta la portata, abbassa l'acqua o accetta più umidità.", w=T("u_fredda_in"), t=T("[S.tsup]"))
    m("brina_batteria", "Estate", "attenzione", e("[S.tsup]<1"), "La batteria fredda lavorerebbe vicino a 0 °C: rischio di brina.")
    m("est_dt_max", "Estate", "attenzione", e("[S.dt]>u_est_dt_max+0.005"), "Immissione più fredda dell'ambiente di {d} K, oltre il limite di {l} K: rischio di correnti fredde. {c}", d=cifre("[S.dt]"), l=cifre("u_est_dt_max"),
      c=f'IF({fermo},"Scalda l\'aria con il recuperatore o riduci l\'aria esterna.","Aumenta la portata.")')
    m("t_imm_min", "Estate", "attenzione", e("[IS.t]<u_t_imm_min-0.005"), "Immissione a {t}, sotto il minimo di {l}: {c}.", t=T("[IS.t]"), l=T("u_t_imm_min"),
      c=f'IF({fermo},"scalda l\'aria con il recuperatore o riduci l\'aria esterna","aumenta la portata o usa diffusori adatti")')
    m("radiante_deumidifica", "Estate", "attenzione", e(f"[primaria],{scelto('terminale', 'radiante')},u_est_ql-[S.ql]>0.01"),
      "Restano {q} kW di latente ai pannelli radianti, che non possono togliere umidità: aumenta la portata o la quota coperta dall'aria. La superficie dei pannelli deve restare sopra la rugiada dell'ambiente, {r}.", q=cifre("(u_est_ql-[S.ql])", 2), r=T("[AE.tdew]"))
    m("ur_estate", "Estate", "attenzione", e("[S.ur]>100"), "Il vapore prodotto nel locale non viene portato via: l'UR calcolata supera il 100 %, cioè l'umidità condensa sulle superfici. Serve più aria esterna.")
    m("b_no", "Estate", "info", "AND([A.ok],NOT([selB]),[f]<1-0.000000001,NOT([B.ok]))", "L'altra sequenza, con la batteria sull'aria esterna, qui non è possibile: {c}.",
      c='IF([f]<=0,"manca l\'aria esterna","con così poca aria esterna la batteria dovrebbe seccarla troppo")')
    # inverno
    m("portata_insufficiente", "Inverno", "errore", "AND([ok],[i.timm]>60)", troppo_poca, t=T("[i.timm]"))
    m("inv_troppo_caldo", "Inverno", "attenzione", i("[HI.t]>[i.tob]+0.1"), "L'aria arriva all'immissione a {a}, più calda dei {b} richiesti, anche senza scaldarla: serve più aria esterna o un raffreddamento.", a=T("[II.t]"), b=T("[i.timm]"))
    m("inv_umido", "Inverno", "info", i("NOT([i.u]),[MI.x]>[i.ximm]+0.00001"), "Non serve umidificare: l'aria contiene già abbastanza vapore. In ambiente l'umidità può arrivare al {u} %.", u=cifre("[i.ur]", 0))
    m("inv_secco", "Inverno", "attenzione", i('[i.tipo]="nessuna",[MI.x]<[i.ximm]-0.00001'), "Senza umidificazione l'ambiente scende al {u} % di umidità, contro il {r} % richiesto.", u=cifre("[i.ur]", 0), r=cifre("u_inv_ura", 0))
    m("rec_parzializzato", "Inverno", "info", i("[i.g]>0,[i.g]<1"), "Il recuperatore lavora al {g} % con il bypass: a pieno scalderebbe più del necessario.", g=cifre("([i.g]*100)", 0))
    m("inv_dt_max", "Inverno", "attenzione", i("[i.dt]>u_inv_dt_max+0.005"), "Immissione più calda dell'ambiente di {d} K, oltre il limite di {l} K: l'aria calda tende a restare in alto.", d=cifre("[i.dt]"), l=cifre("u_inv_dt_max"))
    m("rec_brina", "Inverno", "attenzione", i("[i.g]>0,[XI.t]<0"), "L'aria espulsa esce dal recuperatore a {t}: rischio di brina, prevedi lo sbrinamento o un preriscaldamento dell'aria esterna (non compreso nelle potenze).", t=T("[XI.t]"))
    m("ur_inverno", "Inverno", "attenzione", i("[i.ur]>100"), "Il vapore prodotto nel locale non viene portato via: l'UR calcolata supera il 100 %, cioè l'umidità condensa sulle superfici. Serve più aria esterna.")
    # batterie lato acqua: stesse frasi di aria/batterie.py
    z = cifre
    for q in ("q1", "q2", "q3", "q4", "q5"):
        fr = q in ("q1", "q2")
        w, wi, wo = ("wf", "u_fredda_in", "u_fredda_out") if fr else ("wc", "u_calda_in", "u_calda_out")

        def a(codice, cond, modello, **parti):
            m(codice, f"=[{q}.nome]", "attenzione", f"IF([{q}.c],{cond},FALSE)", modello, **parti)
        a("w_salto", f"[{w}.dw]<=0", "L'acqua di una batteria fredda deve uscire più calda di come entra: controlla le temperature." if fr else "L'acqua di una batteria calda deve uscire più fredda di come entra: controlla le temperature.")
        if fr:
            a("w_calda", f"IF([{q}.bag],{wi}>=[{q}.adp],FALSE)", "Acqua troppo calda per deumidificare: entra a {w} °C ma la superficie dovrebbe stare in media a {t} °C (ADP).", w=z(wi), t=z(f"[{q}.adp]"))
            a("w_margine", f"IF([{q}.bag],AND({wi}<[{q}.adp],{wi}>[{q}.adp]-1.5),FALSE)", "Margine stretto per deumidificare: l'acqua entra a {w} °C e l'ADP è {t} °C. Di solito servono almeno 2 K.", w=z(wi), t=z(f"[{q}.adp]"))
            a("w_brina", f"IF([{q}.bag],[{q}.adp]<0,FALSE)", "ADP sotto 0 °C: sulla batteria si forma brina.")
        a("w_incrocio", f"[{q}.inc]", "Le temperature di aria e acqua si incrociano (aria {a} → {b} °C, acqua {c} → {d} °C): la batteria non può funzionare così.", a=z(f"[{q}.t1]"), b=z(f"[{q}.t2]"), c=z(wi), d=z(wo))
        if fr:
            a("w_entalpia", f"AND([{q}.si],[{q}.bag],NOT(ISNUMBER([{q}.hl])))", "L'entalpia dell'aria è più bassa di quella dell'aria satura alla temperatura dell'acqua: acqua troppo calda per questa trasformazione.")
            ts, tr = f"({wi}+([{q}.t2]-{wi})/3)", "IF([selB],[RE.tdew],[PA.tdew])" if q == "q1" else "[MB.tdew]"
            a("w_condensa", f"IF(AND([{q}.si],NOT([{q}.bag])),{ts}<{tr},FALSE)", "Con acqua a {w} °C la superficie scende a circa {t} °C, sotto la rugiada dell'aria ({r} °C): si formerà condensa, il calcolo «asciutto» è ottimistico sull'umidità.", w=z(wi), t=z(ts), r=z(tr))
            a("w_gocce", f"AND(ISNUMBER([{q}.vel]),[{q}.bag],[{q}.vel]>2.5)", "Velocità frontale {v} m/s con batteria che condensa: oltre circa 2,5 m/s le gocce vengono trascinate. Serve un separatore di gocce o una batteria più grande.", v=z(f"[{q}.vel]"))
        a("w_veloce", f"AND(ISNUMBER([{q}.vel]),{f'NOT([{q}.bag]),' if fr else ''}[{q}.vel]>3.5)", "Velocità frontale {v} m/s: alta anche per una batteria asciutta (perdite di carico).", v=z(f"[{q}.vel]"))
        a("w_gela", f"{wi}<=[{w}.tg]", "Acqua a {w} °C: è alla temperatura di congelamento del fluido ({g} °C) o sotto.", w=z(wi), g=z(f"[{w}.tg]"))
        a("w_gelo", f"AND({wi}>[{w}.tg],{wi}<[{w}.tg]+3)", "Acqua a {w} °C, a meno di 3 K dal congelamento del fluido ({g} °C): rischio di gelo.", w=z(wi), g=z(f"[{w}.tg]"))
        a("w_ferma", f"[{q}.t1]<[{w}.tg]+2", "Aria in ingresso a {t} °C e fluido che gela a {g} °C: se l'acqua si ferma la batteria può gelare. Servono antigelo, preriscaldamento o glicole.", t=z(f"[{q}.t1]"), g=z(f"[{w}.tg]"))

    M, ws = C.M, C.ws
    M.fascia(ws, C.r, ["12 Avvisi possibili della macchina"], 8)
    M.fascia(ws, C.r + 1, ["Dove", "Numero", "Livello", "Vale", "Codice", None, None, "Testo"], 8, MEDIO, "000000")
    C.r += 2
    r0 = C.r
    for codice, dove, livello, cond, testo in out:
        r = C.r
        M.metti(ws, f"A{r}", dove, rientro=1)
        M.metti(ws, f"D{r}", f"=AND({cond})", fondo=GRIGIO, bordo=True, oriz="right")
        M.metti(ws, f"B{r}", f"=IF(D{r},COUNTIF(D${r0}:D{r},TRUE),0)", fondo=GRIGIO, bordo=True, oriz="right", formato="0")
        M.metti(ws, f"C{r}", livello, colore=TENUE)
        M.metti(ws, f"E{r}", codice, corpo=8, colore=TENUE)
        M.metti(ws, f"H{r}", f'=IF(D{r},{testo},"")', corpo=8, a_capo=True, rientro=1)
        ws.row_dimensions[r].height = 24
        C.r += 1
    C.messaggi = (r0, C.r - 1)
    for nome, testo, f in (("n_avvisi", "Avvisi in tutto", f"COUNTIF(D{r0}:D{C.r - 1},TRUE)"), ("n_gravi", "di cui errori", f'COUNTIFS(D{r0}:D{C.r - 1},TRUE,C{r0}:C{C.r - 1},"errore")')):
        M.metti(ws, f"A{C.r}", testo, b=True, rientro=1)
        M.metti(ws, f"B{C.r}", f"={f}", nome, fondo=GRIGIO, bordo=True, formato="0")
        C.r += 1
    M.metti(ws, "A3", '=IF(NOT([ok]),"Risultati non disponibili: vedi gli avvisi in Risultati. I passaggi qui sotto usano valori di comodo.",IF(AND([S.ok],[i.ok]),"Qui non si scrive niente: gli ingressi sono solo in Dati.",'
                      'IF([S.ok],"Inverno non realizzabile",IF([i.ok],"Estate non realizzabile","Estate e inverno non realizzabili"))&": i passaggi di quella parte usano valori di comodo e non sono risultati."))', b=True, colore=ROSSO)


def _stati(C):
    f, epss, epsl = "[f]", "(u_rec_eps_s/100)", "(u_rec_eps_l/100)"
    passi = [f"passo {i}" for i in range(1, PASSI_RUGIADA)]
    C.testa_stati("Stati dell'aria", ["Stato", "T [°C]", "x [kg/kg]", "h [kJ/kg]", "Vapore [Pa]", "Saturazione [Pa]", "UR [%]", "x [g/kg]", "Volume [m³/kg]", "Rugiada: inizio", *passi, "Rugiada [°C]"],
                  f"Formule di Hyland–Wexler (ASHRAE Fundamentals). La rugiada si trova dalla pressione di vapore con una prima stima e {PASSI_RUGIADA} passi di Newton.")
    st = C.stato
    ur = lambda t, u: x_di(f"({u}/100*{psat(t)})")
    mix = lambda i, r, a: (t_hx(f"({f}*[{r}.h]+(1-{f})*[{a}.h])", f"[{i}.x]"), f"{f}*[{r}.x]+(1-{f})*[{a}.x]")
    st("AE", "Estate: ambiente", "u_est_ta", "[Aest.xr]")
    st("EE", "Estate: aria esterna", "u_est_t", ur("u_est_t", "u_est_ur"))
    st("RE", "Estate: dopo il recuperatore", f"IF([e.rec],[EE.t]+{epss}*([AE.t]-[EE.t]),[EE.t])", f"IF([e.rec],[EE.x]+{epsl}*([AE.x]-[EE.x]),[EE.x])")
    st("XE", "Estate: aria espulsa", "IF([e.rec],IF([e.condx],[te.sat],[e.tx]),[AE.t])", f"IF([e.rec],IF([e.condx],{xsat('[te.sat]')},[e.xx]),[AE.x])")
    st("MA", "Estate A: miscela", *mix("MA", "RE", "AE"))
    st("PA", "Estate A: ingresso batteria", "[a.tin]", "[MA.x]")
    st("CA", "Estate A: uscita batteria", "[a.tout]", "[a.xout]")
    st("DA", "Estate A: dopo la batteria doppia", "[a.tout]+[a.q]", "[a.xout]")
    st("HA", "Estate A: dopo il post-riscaldamento", "IF([A.h],[A.tpost],[DA.t])", "[DA.x]")
    st("IA", "Estate A: immissione", "[HA.t]+u_dt_ventilatore", "[HA.x]")
    st("CB", "Estate B: uscita batteria aria esterna", "[b1.tout]", "[b1.xout]")
    st("MB", "Estate B: miscela", *mix("MB", "CB", "AE"))
    st("C2B", "Estate B: uscita batteria miscela", "[b2.tout]", "[b2.xout]")
    st("HB", "Estate B: dopo il post-riscaldamento", "IF([B.h],[B.tpost],[C2B.t])", "[C2B.x]")
    st("IB", "Estate B: immissione", "[HB.t]+u_dt_ventilatore", "[HB.x]")
    st("IS", "Estate: immissione usata", "IF([selB],[IB.t],[IA.t])", "IF([selB],[IB.x],[IA.x])")
    st("AI", "Inverno: ambiente", "u_inv_ta", "[Ainv.xr]")
    st("EI", "Inverno: aria esterna", "u_inv_t", ur("u_inv_t", "u_inv_ur"))
    st("RI", "Inverno: dopo il recuperatore", f"[EI.t]+[i.g]*{epss}*([AI.t]-[EI.t])", f"[EI.x]+[i.g]*{epsl}*([AI.x]-[EI.x])")
    st("MI", "Inverno: miscela", *mix("MI", "RI", "AI"))
    st("PI", "Inverno: dopo la batteria calda", "IF([i.p],[i.tp],[MI.t])", "[MI.x]")
    st("UI", "Inverno: dopo l'umidificatore", t_hx(f'([PI.h]+IF([i.tipo]="vapore",[i.dx]*{HV},0))', "[UI.x]"), "[PI.x]+[i.dx]")
    st("HI", "Inverno: dopo il post-riscaldamento", "IF([i.h],[i.tob],[UI.t])", "[UI.x]")
    st("II", "Inverno: immissione", "[HI.t]+u_dt_ventilatore", "[HI.x]")
    st("XI", "Inverno: aria espulsa", "IF([i.g]>0,IF([i.condx],[ti.sat],[i.tx]),[AI.t])", f"IF([i.g]>0,IF([i.condx],{xsat('[ti.sat]')},[i.xx]),[AI.x])")
    st("SI", "Trattamento singolo: ingresso", "u_s_t", ur("u_s_t", "u_s_ur"))
    st("SU", "Trattamento singolo: uscita", "[s.t]", "[s.x]")
    C.testa_stati("Altre temperature di rugiada", ["Per che cosa", None, None, None, "Vapore [Pa]", None, None, None, None, "Inizio", *passi, "Rugiada [°C]"])
    for c, n in (("a", "sequenza A"), ("b1", "sequenza B, aria esterna"), ("b2", "sequenza B, miscela")):
        C.rugiada(f"{c}.rad", f"Superficie, {n}", pw_x(f"MAX([{c}.xadp],0.000001)"))
        C.rugiada(f"{c}.rts", f"Uscita richiesta, {n}", pw_x(f"MAX([{c}.xob],0.000001)"))
    C.rugiada("i9", "Umidificatore adiabatico", f"{pw_x('MAX([i.ximm],0.000001)')}/(u_umid_ur/100)")
    C.rugiada("sd", "Superficie del deumidificatore singolo", pw_x("MAX([d.xadp],0.000001)"))
    C.testa_stati("Aria espulsa satura: temperatura dall'entalpia", ["Stagione", "h [kJ/kg]", "Inizio", *[f"passo {i}" for i in range(1, PASSI_SAT)], "Risultato [°C]"],
                  f"{PASSI_SAT} passi di Newton sull'entalpia dell'aria satura; serve solo se nel recuperatore si forma condensa.")
    for id, n, h in (("te", "Estate", "[e.hx]"), ("ti", "Inverno", "[i.hx]")):
        C._c(1, n)
        C._c(2, f"={h}", f"{id}.h")
        C._c(3, f"=[{id}.h]/2.5")
        for i in range(1, PASSI_SAT + 1):
            t = f"{L(2 + i)}{C.rs}"
            dxs = f"0.621945*[p]*{psat(t)}*{dlnps(t)}/([p]-{psat(t)})^2"
            C._c(3 + i, f"={t}-({ent(t, xsat(t))}-[{id}.h])/(1.006+1.86*{xsat(t)}+(2501+1.86*{t})*{dxs})", f"{id}.sat" if i == PASSI_SAT else None)
        C.rs += 1
