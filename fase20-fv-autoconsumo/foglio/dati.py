"""Foglio «Dati»: l'unico punto in cui si scrive. La disposizione viene da campi.json (campi.py), la stessa della pagina."""
from __future__ import annotations

import re

from xl import Foglio, Stili, lettera, numero, rif

FONTE = "Fonte: EuGEnio – eugenio.statocritico.it"
LICENZA = "software AGPL-3.0, dati elaborati CC BY 4.0"
GIALLO, AZZURRO, ARANCIO, GRIGIO = "FFFFFFCC", "FFDDEBF7", "FFFCE4D6", "FFF2F2F2"
SCURO, MEDIO, BORDO, BLU = "FF1F3864", "FFD9E1F2", "FFBFBFBF", "FF0000FF"
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
RIGA_ORE, ORE = 1001, 8760
OBBLIGATORI = {"prezzo_f1"}
# intestazioni di colonna sulla riga del sottogruppo, dove le colonne non sono i mesi
TESTATE = {"Profili": ["costante", "abitazione", "albergo", "commercio", "cinema", "industria", "ospedale", "scuola", "ufficio", "universita", "personale"],
           "Terzo investitore": []}


def _assoluto(z: str) -> str:
    return re.sub(r"([A-Z]+)(\d+)", r"$\1$\2", z)


def costruisci(cartella, campi: dict, valori: dict, serie: dict, testi: dict, usati: dict, risultati: dict) -> Foglio:
    st: Stili = cartella.stili
    f = Foglio("Dati")
    X = lambda **k: st.xf(**k)
    s_tit, s_cit = X(grassetto=True, corpo=14, colore=SCURO), X(corpo=8, corsivo=True, colore="FF595959")
    s_testa = X(grassetto=True, colore="FFFFFFFF", fondo="FF595959", a_capo=True)
    s_gr, s_so = X(grassetto=True, corpo=10, colore="FFFFFFFF", fondo=SCURO), X(grassetto=True, fondo=MEDIO)
    s_soc = X(grassetto=True, fondo=MEDIO, oriz="center")
    s_nome, s_base = X(rientro=1), X(rientro=1, grassetto=True)
    s_un, s_nota, s_fonte, s_cod = X(colore="FF595959"), X(corpo=8, colore="FF404040", rientro=1), X(corpo=8, colore="FF595959"), X(corpo=8, colore="FF7F7F7F")
    s_usato = X(corpo=8, corsivo=True, colore="FF595959", oriz="center", formato="#,##0.####;-#,##0.####;0;@")
    s_ver, s_ok = X(corpo=8, colore="FFC55A11", grassetto=True), X(corpo=8, colore="FF548235")
    inser = lambda **k: X(fondo=GIALLO, bordo=BORDO, colore=BLU, **k)
    s_num, s_txt, s_tab = inser(oriz="right", formato="General"), inser(oriz="left", formato="@"), inser(oriz="right", formato="General", corpo=8)
    s_tabt = inser(oriz="center", formato="@", corpo=8)
    s_ora = X(fondo=AZZURRO, bordo=BORDO, colore=BLU, corpo=8, formato="0.0##")
    s_dat, s_h, s_gra = X(corpo=8, formato="dd/mm/yyyy"), X(corpo=8, formato="0", oriz="center"), X(fondo=GRIGIO, bordo=BORDO, formato="#,##0.###", oriz="right")
    s_pct = X(fondo=GRIGIO, bordo=BORDO, formato="0.000%", oriz="right")
    s_pag, s_pagt = X(fondo=AZZURRO, bordo=BORDO, colore=BLU, formato="#,##0.###", oriz="right"), X(fondo=AZZURRO, bordo=BORDO, colore=BLU, oriz="left", formato="@")

    # --- testata (righe 1-5)
    f.metti("A1", "Calcolo FV in autoconsumo – Dati", s_tit)
    f.metti("A2", f"{FONTE} ({LICENZA}). Foglio di partenza: Paolo Bianco. {testi['esempio']}", s_cit)
    f.metti("A3", "Colori", X(grassetto=True))
    f.metti("B3", "da scrivere", inser(oriz="center"))
    f.metti("C3", "da incollare", X(fondo=AZZURRO, bordo=BORDO, colore=BLU, oriz="center"))
    f.metti("D3", "calcolato", X(fondo=GRIGIO, bordo=BORDO, oriz="center"))
    f.metti("E3", "Si scrive solo qui: PV e Analisi leggono da questo foglio. In grassetto le voci di base; le altre hanno già un valore di partenza. Vuoto = automatico o «non lo so», mai zero.", s_nota)
    f.metti("A4", '=IF(Analisi!$C$6>0,"ERRORI: "&Analisi!$C$6&" – vedi Analisi, sezione Avvisi",IF(Analisi!$C$7>0,"Avvisi: "&Analisi!$C$7&" – vedi Analisi, sezione Avvisi","Nessun avviso"))', X(grassetto=True, colore="FFC00000"))
    f.metti("E4", "I segni + e − a sinistra aprono e chiudono i gruppi; le serie orarie sono in fondo, dalla riga 1001.", s_nota)
    for c, t in (("A5", "Voce"), ("B5", "Unità"), ("C5", "Riga / valore usato"), ("D5", "Valore"), ("E5", "Nota, oppure valori successivi")):
        f.metti(c, t, s_testa if c != "E5" else X(grassetto=True, colore="FFFFFFFF", fondo="FF595959", rientro=1))
    f.riga(5, ht=26)
    for k in range(6, 24):
        f.metti(f"{lettera(k)}5", {19: "Nota delle tabelle", 20: "Fonte e data", 21: "Stato", 22: "Nome in Excel", 23: "Valore di partenza"}.get(k), s_testa)

    # --- gruppi, sottogruppi e voci
    voci = [c for c in campi["campi"] if c["tipo"] != "oraria"]
    orarie = [c for c in campi["campi"] if c["tipo"] == "oraria"]
    gruppo = sotto = None
    prima_libera = 6
    for c in voci:
        prima = re.match(r"([A-Z]+)(\d+)", c["cella"])
        r0 = int(prima[2])
        if c["gruppo"] != gruppo or c["sottogruppo"] != sotto:
            if c["gruppo"] != gruppo:
                for k in range(1, 24):
                    f.metti(f"{lettera(k)}{r0 - 2}", c["gruppo"] if k == 1 else None, s_gr)
                f.riga(r0 - 2, ht=16)
                gruppo = c["gruppo"]
            sotto = c["sottogruppo"]
            testa = MESI if any(v["colonne"] == 12 for v in voci if (v["gruppo"], v["sottogruppo"]) == (gruppo, sotto)) else TESTATE.get(sotto, [])
            for k in range(1, 24):
                f.metti(f"{lettera(k)}{r0 - 1}", sotto if k == 1 else (testa[k - 4] if 4 <= k < 4 + len(testa) else None), s_so if k == 1 else s_soc)
            f.riga(r0 - 1, livello=1)
        scalare = c["righe"] == c["colonne"] == 1
        base = c["livello"] == "base"
        fonte = c["fonte"] + (f" ({c['data_fonte']})" if c["data_fonte"] else "")
        for i in range(c["righe"]):
            r = r0 + i
            f.riga(r, livello=2)
            f.metti(f"A{r}", c["nome"] if i == 0 else None, s_base if base else s_nome)
            f.metti(f"B{r}", c["unita"] if i == 0 else None, s_un)
            f.metti(f"C{r}", c["etichette_righe"][i] if i < len(c["etichette_righe"]) else None, s_un)
            f.metti(f"T{r}", fonte if i == 0 else None, s_fonte)
            f.metti(f"U{r}", c["stato"] if i == 0 else None, s_ver if c["stato"] != "verificato" else s_ok)
            f.metti(f"V{r}", c["nome_excel"] if i == 0 else None, s_cod)
        if c["url"]:
            f.collegamenti.append((f"T{r0}", c["url"]))
        v = valori.get(c["id"], c["predefinito"])
        if scalare:
            testo = c["tipo"] in ("scelta", "si_no", "data")
            f.metti(f"D{r0}", v, s_txt if testo else s_num)
            f.metti(f"E{r0}", c["nota"], s_nota)
            p = c["predefinito"]
            f.metti(f"W{r0}", "automatico" if p is None else p, s_cod)
            if c["id"] in usati:
                f.metti(f"C{r0}", f"={usati[c['id']]}", s_usato)
        else:
            v = v or [[None] * c["colonne"]] * c["righe"]
            v = [v] if not isinstance(v[0], (list, tuple)) else v         # una serie può arrivare come vettore
            for i in range(c["righe"]):
                for j in range(c["colonne"]):
                    x = v[i][j] if v[i] is not None else None
                    f.metti(f"{lettera(4 + j)}{r0 + i}", x, s_tabt if isinstance(x, str) or c["id"] in ("festivi", "giornate_tipo") else s_tab)
            f.metti(f"S{r0}", c["nota"], s_nota)
        # convalide
        if c["tipo"] == "si_no":
            f.convalida_elenco(c["cella"], ["si", "no"], titolo=c["nome"], testo="Scegli si o no; vuoto = automatico.")
        elif c["scelte"]:
            f.convalida_elenco(c["cella"], c["scelte"], titolo=c["nome"], testo="Scegli dall'elenco.")
        elif c["id"] == "mesi_chiusi":
            f.convalida_elenco(c["cella"], ["1"], titolo=c["nome"], testo="Scrivi 1 nei mesi di chiusura, vuoto negli altri.")
        elif c["tipo"] != "data" and c["min"] is not None and not c["id"].startswith("tab_"):
            f.convalida_numero(c["cella"], c["min"], c["max"], f"{c['nome']}: da {c['min']} a {c['max']} {c['unita']}".replace(".", ","))
        cartella.nome(c["nome_excel"], f"Dati!{_assoluto(c['cella'])}")
        prima_libera = max(prima_libera, r0 + c["righe"])
        # gli ingressi senza cui non c'è economia si colorano finché mancano
        if c["id"] in OBBLIGATORI:
            f.condizionali.append(f'<conditionalFormatting sqref="D{r0}"><cfRule type="expression" dxfId="{st.dxf("FF9C0006", "FFFFC7CE")}" priority="{len(f.condizionali) + 1}">'
                                  f'<formula>ISBLANK($D${r0})</formula></cfRule></conditionalFormatting>')

    # --- 12 Controllo
    ctr = campi["controllo"]
    r0 = int(re.sub(r"\D", "", ctr[0]["cella"]))
    for k in range(1, 24):
        f.metti(f"{lettera(k)}{r0 - 3}", "12 Controllo tra pagina e foglio" if k == 1 else None, s_gr)
        f.metti(f"{lettera(k)}{r0 - 2}", "Risultati" if k == 1 else None, s_so)
    f.riga(r0 - 3, ht=16)
    f.riga(r0 - 2, livello=1)
    f.riga(r0 - 1, livello=2)
    for c, t in zip("ABCDEFG", ("Voce", "Unità", None, "Pagina", "Foglio", "Scarto", "Esito")):
        f.metti(f"{c}{r0 - 1}", t, s_testa)
    f.metti(f"H{r0 - 1}", "La pagina scrive qui i suoi risultati; accanto c'è lo stesso numero calcolato da questo foglio. Se cambi un dato, lo scarto è normale: la colonna Pagina resta com'era.", s_nota)
    for c in ctr:
        r = int(c["cella"][1:])
        f.riga(r, livello=2)
        f.metti(f"A{r}", c["nome"], s_nome)
        f.metti(f"B{r}", c["unita"], s_un)
        f.metti(c["cella"], valori.get(c["nome_excel"]), s_pag if c["tipo"] == "numero" else s_pagt)
        if c["cella_foglio"]:
            f.metti(c["cella_foglio"], f"={risultati[c['id']]}", s_gra)
            f.metti(f"F{r}", f'=IF(OR(D{r}="",E{r}=""),"",IF(E{r}=0,IF(D{r}=0,0,1),D{r}/E{r}-1))', s_pct)
            f.metti(f"G{r}", f'=IF(F{r}="","",IF(ABS(F{r})<=0.001,"uguale","diverso"))', X(oriz="center"))
        cartella.nome(c["nome_excel"], f"Dati!{_assoluto(c['cella'])}")
    fine = r0 + len(ctr)

    # --- 11 Serie orarie
    for k in range(1, 24):
        f.metti(f"{lettera(k)}{RIGA_ORE - 3}", "11 Serie orarie (8.760 righe: apri il gruppo con il + a sinistra)" if k == 1 else None, s_gr)
    f.riga(RIGA_ORE - 3, ht=16)
    f.metti(f"A{RIGA_ORE - 2}", "Data", s_so)
    f.metti(f"B{RIGA_ORE - 2}", "Ora da", s_soc)
    f.metti(f"C{RIGA_ORE - 2}", "Dal 1/1", s_soc)
    f.riga(RIGA_ORE - 2, ht=38)
    s_cap = X(grassetto=True, fondo=MEDIO, oriz="center", a_capo=True, corpo=8)
    s_capu = X(corpo=8, colore="FF595959", oriz="center")
    for c in orarie:
        k = c["cella"][0]
        f.metti(f"{k}{RIGA_ORE - 2}", c["nome"], s_cap)
        f.metti(f"{k}{RIGA_ORE - 1}", c["unita"], s_capu)
        f.convalida_numero(c["cella"], c["min"], c["max"], f"{c['nome']}: da {c['min']} a {c['max']} {c['unita']}. Vuoto = manca.")
        cartella.nome(c["nome_excel"], f"Dati!{_assoluto(c['cella'])}")
        v = serie.get(c["id"])
        kk = numero(k)
        for i in range(ORE):
            x = v[i] if v is not None else None
            f.celle.setdefault(RIGA_ORE + i, {})[kk] = (s_ora, "", None) if x is None else (s_ora, "n", x)
    f.metti(f"I{RIGA_ORE - 2}", "Consumi e membri: kWh in ogni ora civile (ora legale compresa). Meteo: media dell'ora che comincia, nell'orario scritto in «Ora dei dati meteo del tuo file» "
                                "(solare = UTC+1 tutto l'anno). Senza 29 febbraio.", X(corpo=8, colore="FF404040", vert="top"))
    f.metti(f"A{RIGA_ORE - 1}", "Un incolla di 8.760 valori alla volta, in verticale.", s_capu)
    f.colonna("A", RIGA_ORE, RIGA_ORE + ORE - 1, "DATE(d_anno,1,1)+C{r}+IF(AND(C{r}>=59,DAY(DATE(d_anno,3,0))=29),1,0)", s_dat)
    f.colonna("B", RIGA_ORE, RIGA_ORE + ORE - 1, f"MOD(ROW()-{RIGA_ORE},24)", s_h)
    f.colonna("C", RIGA_ORE, RIGA_ORE + ORE - 1, f"INT((ROW()-{RIGA_ORE})/24)", s_h)
    for r in range(RIGA_ORE - 2, RIGA_ORE + ORE):
        f.riga(r, livello=1, hidden=True)
    f.riga(RIGA_ORE - 3, chiusa=True)
    f.riga(RIGA_ORE - 1, livello=1, hidden=True)
    for r in range(fine + 1, RIGA_ORE - 3):         # righe libere: nascoste, così le serie seguono subito il controllo
        f.riga(r, hidden=True)

    # --- aspetto e stampa
    larghezze = {1: 40, 2: 15, 3: 13, **{k: 9.5 for k in range(4, 19)}, 4: 13, 19: 60, 20: 60, 21: 13, 22: 24, 23: 15}
    f.colonne_xml = "<cols>" + "".join(f'<col min="{k}" max="{k}" width="{w}" customWidth="1"/>' for k, w in sorted(larghezze.items())) + "</cols>"
    f.formato_righe = '<sheetFormatPr defaultRowHeight="12.75" outlineLevelRow="2"/>'
    f.pr = '<sheetPr><tabColor rgb="FFFFC000"/><outlinePr summaryBelow="0"/><pageSetUpPr fitToPage="1"/></sheetPr>'
    f.vista = ('<sheetViews><sheetView showGridLines="0" tabSelected="1" zoomScale="100" workbookViewId="0"><pane xSplit="1" ySplit="5" topLeftCell="B6" activePane="bottomRight" state="frozen"/>'
               '<selection pane="topRight" activeCell="B1" sqref="B1"/><selection pane="bottomLeft" activeCell="A6" sqref="A6"/><selection pane="bottomRight" activeCell="D8" sqref="D8"/></sheetView></sheetViews>')
    f.stampa = ('<pageMargins left="0.4" right="0.4" top="0.55" bottom="0.6" header="0.3" footer="0.3"/><pageSetup paperSize="9" orientation="landscape" fitToWidth="1" fitToHeight="0"/>')
    f.intestazione = f"<headerFooter><oddHeader>&amp;LCalcolo FV in autoconsumo – Dati&amp;R&amp;P/&amp;N</oddHeader><oddFooter>&amp;L&amp;8{FONTE} ({LICENZA})&amp;R&amp;8&amp;D</oddFooter></headerFooter>"
    cartella.nome("_xlnm.Print_Area", f"Dati!$A$1:$Q${fine}", 0)
    cartella.nome("_xlnm.Print_Titles", "Dati!$5:$5", 0)
    return f
