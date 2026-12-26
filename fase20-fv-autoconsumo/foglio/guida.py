"""Foglio «Guida»: istruzioni, ipotesi, limiti, glossario, registro delle correzioni, fonti e licenze."""
from __future__ import annotations

from dati import BORDO, FONTE, LICENZA, MEDIO, SCURO
from xl import Foglio

USO = [
    ("1", "Apri il foglio Dati e premi «Abilita modifica» se Excel lo chiede: in Visualizzazione protetta i calcoli non si aggiornano."),
    ("2", "Scrivi solo nelle celle gialle di Dati (azzurre per le serie da incollare). Le voci in grassetto bastano per un primo risultato; le altre hanno già un valore di partenza."),
    ("3", "Una cella vuota vuol dire «automatico» oppure «non lo so», non zero: accanto, in «Riga / valore usato», c'è il valore che il calcolo usa davvero."),
    ("4", "Consumi: scegli in «Come dai i consumi» tra consumo annuo, mesi e fasce delle bollette, curva oraria. La curva e i dati meteo si incollano nelle righe da 1001 in poi."),
    ("5", "Leggi i risultati in PV (il quadro generale) e in Analisi (batteria, taglie, incentivi, tasse, sensibilità). Controlla prima la sezione «Avvisi» di Analisi."),
    ("6", "Se il file viene dalla pagina «Calcolo FV in autoconsumo» di EuGEnio, il gruppo 12 di Dati confronta i numeri della pagina con quelli del foglio."),
    ("7", "Dopo una modifica Excel ricalcola tutto da solo: servono alcuni secondi. Se il calcolo è manuale, premi F9."),
]
FOGLI = [
    ("Dati", "L'unico foglio in cui si scrive. Righe raggruppate per argomento; in fondo le serie di 8.760 ore."),
    ("PV", "Il foglio originale di Paolo Bianco, con la stessa disposizione, la stessa grafica e gli stessi grafici. Non ci si scrive: ogni ingresso è un collegamento a Dati."),
    ("Analisi", "I calcoli che il foglio originale non aveva. Le colonne orarie sono in fondo, dalla riga 1001, in un gruppo chiuso."),
    ("Guida", "Questo foglio."),
]
IPOTESI = [
    ("Sole", "Posizione del sole a metà di ogni ora (formule NOAA); radiazione su ogni piano con diretta, diffusa di Perez e riflessa dal terreno. Se manca la diffusa si ricava dalla globale (Erbs)."),
    ("Perdite", "Come PVGIS: vetro, spettro, poco sole e temperatura si calcolano ora per ora; il 14 % riguarda solo cavi, inverter, differenze tra moduli e sporco."),
    ("Inverter", "Rendimento secondo il carico; oltre la sua potenza l'energia si taglia."),
    ("Consumi", "Dalla curva oraria; se mancano ore, dalle bollette (quando sono più alte del misurato) o dalla media di mese, fascia e ora. Senza curva, dal profilo scelto."),
    ("Ordine di ogni ora", "Consumi, scaldacqua, batteria, immissione fino al limite, taglio. La batteria non si carica mai dalla rete."),
    ("Vendita", "Prezzo minimo garantito fino a 1.000 kW per impianti senza incentivi, 100 kW per quelli con incentivi in tariffa (delibera ARERA 280/07, allegato A, art. 7.1)."),
    ("Energia condivisa", "Con la curva dei membri si calcola ora per ora; altrimenti il 60 % dell'immessa, da cambiare se conosci la tua comunità."),
    ("Euro", "Flussi in euro correnti: prezzi e costi crescono con l'inflazione; il tasso di sconto scritto è al netto dell'inflazione. VAN e TIR sono nominali."),
    ("Sostituzioni", "Inverter e batteria si cambiano alla scadenza, ma non se resta meno di un quarto della loro durata."),
    ("Confronti", "Taglie e DC/AC si confrontano senza batteria né scaldacqua; le capacità con potenza pari a metà della capacità."),
]
LIMITI = [
    ("Passo orario", "I picchi di pochi minuti si perdono: con carichi brevi (cucine, motori, ricarica) l'autoconsumo vero è un po' più basso di quello calcolato."),
    ("Un anno solo", "Il bilancio orario si fa sul primo anno; negli anni seguenti cambiano solo i fattori annui (calo dei moduli, prezzi, costi)."),
    ("Meteo", "Un anno tipo descrive il clima medio, non il prossimo anno: la produzione di un anno vero può scostarsi di circa il 5 %."),
    ("Prezzi", "Nel file non ci sono prezzi di borsa: li scrive chi lo usa, e il risultato economico dipende soprattutto da quelli."),
    ("Colonna «Picco» di PV", "È la produzione a cielo sereno con il modello semplice dell'originale. Serve solo come paragone: i risultati usano la colonna «Reale»."),
    ("Uso", "È uno strumento di studio: non sostituisce il progetto, la verifica con il distributore e il parere fiscale. I valori «da verificare» non hanno una fonte ufficiale."),
]
GLOSSARIO = [
    ("Autoconsumo", "La parte dell'energia prodotta che si usa sul posto, subito o passando dalla batteria."),
    ("Autosufficienza", "La parte dei consumi coperta dall'impianto."),
    ("CER", "Comunità energetica rinnovabile: chi produce e chi consuma nella stessa cabina primaria condivide l'energia ora per ora e riceve una tariffa premio."),
    ("DC/AC", "Potenza dei moduli divisa per la potenza dell'inverter. Sopra 1 l'inverter taglia qualche ora di punta."),
    ("DSCR", "Quante volte il flusso di cassa dell'anno copre la rata del debito. Sotto 1 i soldi non bastano."),
    ("Fasce F1, F2, F3", "Le fasce orarie dell'elettricità: F1 giorni feriali 8-19; F2 feriali 7-8 e 19-23, sabato 7-23; F3 notte, domeniche e festivi."),
    ("FER X", "Tariffa per l'energia immessa dai nuovi impianti rinnovabili, alternativa al ritiro dedicato."),
    ("LCOE", "Costo medio di un kWh prodotto in tutta la vita dell'impianto."),
    ("PBT", "Tempo di ritorno: gli anni necessari a riprendere la spesa."),
    ("PMG", "Prezzo minimo garantito nel ritiro dedicato ai piccoli impianti."),
    ("PPA, terzo investitore", "Un'altra impresa paga l'impianto e vende al cliente l'energia sul posto a un prezzo concordato."),
    ("PR", "Resa dell'impianto rispetto a quella ideale con lo stesso sole (performance ratio): di solito 0,75-0,85."),
    ("RID", "Ritiro dedicato: il GSE compra l'energia immessa al prezzo di mercato della zona."),
    ("SSP", "Scambio sul posto: chiuso ai nuovi impianti, resta per le convenzioni in corso."),
    ("TIR, VAN", "Rendimento annuo dell'investimento; guadagno totale riportato a oggi con il tasso di sconto."),
]
REGISTRO = [
    ("Tutto il foglio", "Celle da scrivere sparse; fogli «auto» e «rad» con i dati", "Ogni ingresso è un collegamento a Dati, con le conversioni di unità; stessa cella, stesso aspetto"),
    ("I254, I255", "Tasso di sconto e crescita dei prezzi letti da una cella vuota: VAN non attualizzato", "Collegati a Dati"),
    ("O242:O267", "Riferimenti persi in tutte le righe", "Flusso cumulato non attualizzato (colonna nascosta, come prima)"),
    ("Nomi definiti", "18 nomi su 22 puntavano a celle cancellate", "Tolti, con le convalide che li usavano"),
    ("AW", "Dove mancava la temperatura prendeva una colonna vuota: 0 °C", "Media del mese con l'escursione giornaliera"),
    ("E11, E12, C18", "Comune e coordinate scollegati (Rimini con la longitudine di Pisa)", "Dal foglio Dati: la pagina li riempie insieme"),
    ("AF", "Ora legale ignorata: sole in anticipo di un'ora da marzo a ottobre", "L'ora solare tiene conto dell'ora legale"),
    ("Z", "Festività infrasettimanali contate in F1 e F2", "In F3, con Pasquetta calcolata e il 4 ottobre dal 2026"),
    ("AZ", "Numero casuale: risultati diversi a ogni ricalcolo", "Produzione calcolata dalla radiazione oraria"),
    ("AS", "Radiazione caricata e mai usata", "È la base del calcolo, in Analisi"),
    ("D108:F119", "Confronto tra radiazione orizzontale e radiazione su un piano a 10°; unità kWh con valori in Wh", "Tutto sull'orizzontale; unità corretta in Wh/m2"),
    ("AT, AU", "Un solo tipo di radiazione, senza diffusa né riflessa", "Calcolo con diretta, diffusa (Perez) e riflessa in Analisi; AT e AU restano per il «Picco»"),
    ("AN", "Massa d'aria 1/sen(h), infinita all'alba", "Formula di Kasten e Young"),
    ("AX", "Correzione della temperatura con un termine empirico legato a gennaio", "Termine tolto"),
    ("AC", "Consumi ricostruiti che non tornavano con le bollette", "Riportati al totale di ogni mese e fascia; ore mancanti segnalate"),
    ("AB", "0 voleva dire sia «zero» sia «manca»", "Vuoto = manca"),
    ("I163:K174", "Le tre fasce leggevano tutte i consumi della F2", "Ciascuna legge la sua"),
    ("F36, E38", "«Copertura» = produzione su consumo; «residuo» = consumo meno produzione", "Autoconsumo su consumo; consumo meno autoconsumo"),
    ("O206:O209", "Le tre righe sommavano tutte la F1", "Ciascuna la sua fascia"),
    ("I207, I221", "Tasse del 2014 (31,4 %) scritte nelle formule e tolte due volte; bolletta minima di 1.000 €", "Aliquote da Dati, solo per le imprese; quota fissa e potenza da Dati"),
    ("I209", "IVA del 10 % applicata su importi che avevano già il 22 %: risparmio gonfiato del 10 %", "Nessuna seconda IVA"),
    ("I225", "Ritorno del produttore senza costi di esercizio", "Ricavo meno costi annui"),
    ("I248", "Revisione = percentuale dell'investimento intero, non attualizzata", "Costo dell'inverter più la quota scelta, attualizzato"),
    ("N242:R267", "Flusso senza calo dei moduli, inflazione, imposte e fine vita", "Flussi completi di Analisi, con gli stessi quattro scenari"),
    ("I256:L256", "Crescita degli oneri di sistema sull'autoconsumo", "Resta visibile ma non entra nei flussi: gli oneri sono zero dal 2017 (si possono scrivere in Dati)"),
    ("I243", "Solo sviluppo e autorizzazione", "Tutti i costi fuori dal prezzo per kWp: accessori, batteria e IVA, meno il contributo; I245 è l'investimento vero"),
    ("E29", "Perdite e inverter contati a parte in modo diverso da PVGIS", "Perdite di Dati meno la parte dell'inverter, che resta in E27"),
    ("I205, N214, M228, N241 e titoli dei grafici", "«k€» con valori in €", "«€»"),
    ("Frasi in B165:B202", "TEXT con formati che cambiano con la lingua di Excel; B180, B199 e B202 vuote", "Numeri scritti con i separatori di chi apre il file; frasi completate"),
    ("Righe 283-481, medie mensili", "INDIRECT e OFFSET: ricalcolo lento a ogni modifica", "INDEX e AVERAGEIF"),
    ("Grafici", "Due grafici doppi sovrapposti in G102 e M102; consumi presi solo dalla curva misurata", "Tolti i doppi (23 grafici); i grafici annuali usano i consumi del calcolo"),
    ("I246 (nota)", "«Costo del solo cogeneratore»", "«Costo del solo inverter»"),
]
FONTI = [
    ("Foglio originale", "Paolo Bianco, «programma PV RN»", "ripreso con il suo consenso", None),
    ("Software e formule", "EuGEnio, github.com/statocritico/eugenio", "AGPL-3.0 con termini aggiuntivi", "https://github.com/statocritico/eugenio"),
    ("Modello di Perez", "Perez, Ineichen, Seals, Michalsky, Stewart, Solar Energy 44(5), 1990; coefficienti di pvlib-python", "BSD-3-Clause", "https://pvlib-python.readthedocs.io"),
    ("Profili orari di carico", "profili indicativi del foglio originale", "da verificare con i tuoi consumi", None),
    ("Dati meteo", "quelli scritti in Dati, gruppo 12, riga «Fonte e licenza dei dati meteo»", "vedi la riga", None),
    ("Valori di legge, tariffe e costi", "fonte e data accanto a ogni riga di Dati", "documenti pubblici", None),
]


def costruisci(cartella, testi: dict) -> Foglio:
    st, f = cartella.stili, Foglio("Guida")
    X = st.xf
    f.metti("A1", "Calcolo FV in autoconsumo – Guida", X(grassetto=True, corpo=14, colore=SCURO))
    f.metti("A2", f"{FONTE} ({LICENZA}). Foglio di partenza: Paolo Bianco. {testi['esempio']}", X(corpo=8, corsivo=True, colore="FF595959"))
    s_gr, s_t = X(grassetto=True, corpo=10, colore="FFFFFFFF", fondo=SCURO), X(grassetto=True, fondo=MEDIO, bordo=BORDO)
    s_a, s_b = X(grassetto=True, a_capo=True, vert="top", bordo=BORDO), X(a_capo=True, vert="top", bordo=BORDO)
    r = 4

    def sezione(titolo, testa, righe):
        nonlocal r
        for c in "ABC":
            f.metti(f"{c}{r}", titolo if c == "A" else None, s_gr)
        f.riga(r, ht=16)
        r += 1
        if testa:
            for c, t in zip("ABC", testa):
                f.metti(f"{c}{r}", t, s_t)
            r += 1
        for x in righe:
            url = x[3] if len(x) > 3 else None
            largo = len(x) == 2
            for c, t in zip("ABC", (list(x[:3]) + [None])[:3]):
                f.metti(f"{c}{r}", t, s_a if c == "A" else s_b)
            if largo:
                f.unioni.append(f"B{r}:C{r}")
            if url:
                f.collegamenti.append((f"B{r}", url))
            n = max(-(-len(str(x[0])) // 26), -(-len(str(x[1])) // (150 if largo else 72)), 1 if largo else -(-len(str(x[2] or "")) // 72))
            f.riga(r, ht=round(12.5 * n + 2, 1))
            r += 1
        r += 1
    sezione("Come si usa", None, USO)
    sezione("Fogli", None, FOGLI)
    sezione("Colori", None, [("Giallo", "da scrivere"), ("Azzurro", "da incollare (serie orarie) o scritto dalla pagina (controllo)"), ("Grigio o bianco", "calcolato: non scrivere"),
                             ("Rosso chiaro", "dato indispensabile che manca")])
    sezione("Come calcola", None, IPOTESI)
    sezione("Limiti", None, LIMITI)
    sezione("Glossario", None, GLOSSARIO)
    sezione("Registro delle correzioni al foglio originale (PV)", ("Celle", "Prima", "Adesso"), REGISTRO)
    sezione("Fonti e licenze", ("Che cosa", "Fonte", "Licenza o nota"), FONTI)
    for riga in list(f.celle):
        for k, c in list(f.celle[riga].items()):
            if c[1] == "t" and c[2] in ("Giallo", "Azzurro", "Rosso chiaro"):
                f.celle[riga][k] = (X(grassetto=True, vert="top", bordo=BORDO, fondo={"Giallo": "FFFFFFCC", "Azzurro": "FFDDEBF7", "Rosso chiaro": "FFFFC7CE"}[c[2]]), *c[1:])
    f.colonne_xml = '<cols><col min="1" max="1" width="28" customWidth="1"/><col min="2" max="3" width="62" customWidth="1"/></cols>'
    f.pr = '<sheetPr><tabColor rgb="FF7F7F7F"/><pageSetUpPr fitToPage="1"/></sheetPr>'
    f.vista = '<sheetViews><sheetView showGridLines="0" workbookViewId="0"><pane ySplit="2" topLeftCell="A3" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="A4" sqref="A4"/></sheetView></sheetViews>'
    f.stampa = '<pageMargins left="0.4" right="0.4" top="0.55" bottom="0.6" header="0.3" footer="0.3"/><pageSetup paperSize="9" orientation="portrait" fitToWidth="1" fitToHeight="0"/>'
    f.intestazione = f"<headerFooter><oddHeader>&amp;LCalcolo FV in autoconsumo – Guida&amp;R&amp;P/&amp;N</oddHeader><oddFooter>&amp;L&amp;8{FONTE} ({LICENZA})&amp;R&amp;8&amp;D</oddFooter></headerFooter>"
    cartella.nome("_xlnm.Print_Area", f"Guida!$A$1:$C${r - 2}", 3)
    return f
