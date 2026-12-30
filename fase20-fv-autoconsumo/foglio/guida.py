"""Foglio «Guida»: istruzioni, ipotesi, limiti, glossario, fonti e licenze."""
from __future__ import annotations

from dati import BORDO, FONTE, LICENZA, MEDIO, SCURO
from xl import Foglio

USO = [
    ("1", "Apri il foglio Dati e premi «Abilita modifica» se Excel lo chiede: in Visualizzazione protetta i calcoli non si aggiornano."),
    ("2", "Scrivi solo nelle celle gialle di Dati (azzurre per le serie da incollare). Le voci in grassetto bastano per un primo risultato; le altre hanno già un valore di partenza."),
    ("3", "Una cella vuota vuol dire «automatico» oppure «non lo so», non zero: accanto, in «Riga / valore usato», c'è il valore che il calcolo usa davvero."),
    ("4", "Consumi: con «automatico» il foglio usa la curva oraria se c'è, altrimenti le bollette divise nelle ore con il profilo del tipo di edificio, altrimenti il consumo annuo. Nella curva scrivi 0 dove il consumo è zero: le celle vuote sono ore mancanti e vengono stimate. Curva e meteo si incollano nelle righe da 1001 in poi."),
    ("5", "Leggi i risultati in PV (il quadro generale) e in Analisi (batteria, taglie, incentivi, tasse, sensibilità). Controlla prima la sezione «Avvisi» di Analisi."),
    ("6", "Se il file viene dalla pagina «Calcolo FV in autoconsumo» di EuGEnio, il gruppo 12 di Dati confronta i numeri della pagina con quelli del foglio."),
    ("7", "Dopo una modifica Excel ricalcola tutto da solo: servono alcuni secondi. Se il calcolo è manuale, premi F9."),
]
FOGLI = [
    ("Dati", "L'unico foglio in cui si scrive. Righe raggruppate per argomento; in fondo le serie di 8.760 ore."),
    ("PV", "Il quadro generale dell'impianto, con tabelle e grafici. Non ci si scrive: ogni ingresso è un collegamento a Dati."),
    ("Analisi", "I calcoli di dettaglio: batteria, taglie, incentivi, tasse, sensibilità. Le colonne orarie sono in fondo, dalla riga 1001, in un gruppo chiuso."),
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
    ("Quarti d'ora", "Inverter, autoconsumo diretto, immissione e picchi si calcolano a quarti d'ora. Il sole è orario: dentro l'ora si stima la variabilità tipica delle nuvole, da misure al minuto. Con la curva quartoraria (colonne I-L di Dati, dalla riga 1001) anche i consumi sono a quarti d'ora; senza, il consumo dell'ora è costante."),
    ("Che cosa resta a ore", "Batteria, scaldacqua e prezzi si calcolano ora per ora. Gli sbalzi più brevi di un quarto d'ora non si vedono: l'inverter vero taglia ancora un po' di più."),
    ("Un anno solo", "Il bilancio orario si fa sul primo anno; negli anni seguenti cambiano solo i fattori annui (calo dei moduli, prezzi, costi)."),
    ("Meteo", "Un anno tipo descrive il clima medio, non il prossimo anno: la produzione di un anno vero può scostarsi di circa il 5 %."),
    ("Prezzi", "Nel file non ci sono prezzi di borsa: li scrive chi lo usa, e il risultato economico dipende soprattutto da quelli."),
    ("Colonna «Picco» di PV", "È la produzione a cielo sereno con un modello semplificato. Serve solo come paragone: i risultati usano la colonna «Reale»."),
    ("Uso", "È uno strumento di studio: non sostituisce il progetto, la verifica con il distributore e il parere fiscale. I valori «da verificare» non hanno una fonte ufficiale."),
]
GLOSSARIO = [
    ("Autoconsumo", "La parte dell'energia prodotta che si usa sul posto, subito o passando dalla batteria."),
    ("Autosufficienza", "La parte dei consumi coperta dall'impianto."),
    ("CER", "Comunità energetica rinnovabile: chi produce e chi consuma nella stessa cabina primaria condivide l'energia ora per ora e riceve una tariffa premio."),
    ("DC/AC", "Potenza dei moduli divisa per la potenza dell'inverter. Sopra 1 l'inverter taglia qualche ora di punta. Con «ottimizzata» il foglio prende il rapporto con il VAN più alto tra quelli del gruppo 10."),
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
    ("TIR modificato (MIRR)", "Come il TIR, ma i guadagni si reinvestono al tasso di sconto."),
    ("Indice di profitto", "VAN diviso per l'investimento: serve a confrontare impianti di taglia diversa."),
    ("Rendita annua equivalente", "Il VAN diviso in rate annue uguali, in euro di oggi."),
]
FONTI = [
    ("Software e formule", "EuGEnio, github.com/statocritico/eugenio", "AGPL-3.0 con termini aggiuntivi", "https://github.com/statocritico/eugenio"),
    ("Modello di Perez", "Perez, Ineichen, Seals, Michalsky, Stewart, Solar Energy 44(5), 1990; coefficienti di pvlib-python", "BSD-3-Clause", "https://pvlib-python.readthedocs.io"),
    ("Profili orari di carico", "profili indicativi di EuGEnio", "da verificare con i tuoi consumi", None),
    ("Dati meteo", "quelli scritti in Dati, gruppo 12, riga «Fonte e licenza dei dati meteo»", "vedi la riga", None),
    ("Valori di legge, tariffe e costi", "fonte e data accanto a ogni riga di Dati", "documenti pubblici", None),
]


def costruisci(cartella, testi: dict) -> Foglio:
    st, f = cartella.stili, Foglio("Guida")
    X = st.xf
    f.metti("A1", "Calcolo FV in autoconsumo – Guida", X(grassetto=True, corpo=14, colore=SCURO))
    f.metti("A2", f"{FONTE} ({LICENZA}). {testi['esempio']}", X(corpo=8, corsivo=True, colore="FF595959"))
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
