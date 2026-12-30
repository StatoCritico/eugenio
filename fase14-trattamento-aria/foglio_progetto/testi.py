"""Testi del foglio «Guida» e note del foglio «Dati». Testi pubblici: si cita solo EuGEnio."""

AVVERTENZA = ("Calcolo di massima: serve a confrontare le soluzioni e non sostituisce il progetto firmato da un tecnico. I valori di partenza sono indicativi, non di norma. "
              "Le condizioni esterne le scrivi tu o le copi dalla pagina: non sono i valori delle norme UNI 10349 e UNI EN 12831.")

GRUPPI = {"luogo": "Luogo e clima", "ambiente": "Ambiente e carichi", "impianto": "Impianto", "esterna": "Aria esterna", "portata": "Portata", "trattamento": "Trattamento", "acqua": "Acqua delle batterie"}
NOTE_GRUPPI = {
    "luogo": "Il foglio non scarica il clima: celle vuote = valori generici, uguali per tutta Italia. Copia le condizioni del tuo comune dalla pagina Progetto UTA.",
    "ambiente": "I carichi non comprendono l'aria esterna di rinnovo, che il foglio calcola a parte.",
    "portata": "I m³/h sono sempre di aria a 20 °C alla pressione del luogo.",
}
NOTA_SINGOLO = "Facoltativo e indipendente: non cambia i risultati della macchina. Usa solo questi dati e l'altitudine. I valori tipici sono indicativi, di uso comune, senza una fonte citata: metti quelli del costruttore."

USO = [
    ("1", "Apri il foglio Dati e premi «Abilita modifica» se Excel lo chiede: in Visualizzazione protetta i calcoli non si aggiornano."),
    ("2", "Scrivi solo nelle celle gialle di Dati. Una cella vuota vuol dire «valore di partenza» o «automatico», mai zero: in «Valore usato» c'è il numero che il calcolo usa davvero."),
    ("3", "Le righe grigie non servono con le scelte fatte: si possono lasciare come sono."),
    ("4", "Per partire dalla pagina Progetto UTA (eugenio.statocritico.it/aria-progetto.html) premi lì «Copia gli ingressi per Excel», poi qui scegli la cella D7 di Dati, la prima gialla, e incolla: i valori vanno al loro posto, uno per riga, e i menu restano. Se Excel lo propone, scegli di incollare solo il testo."),
    ("5", "Leggi Risultati: prima le potenze, poi gli avvisi in fondo al foglio. Il percorso dell'aria è in Diagramma, con gli stessi numeri della tabella dei punti."),
    ("6", "Se un dato è fuori dai limiti la cella diventa rossa e i risultati restano «—» finché non lo correggi."),
]
FOGLI = [
    ("Dati", "L'unico foglio in cui si scrive. In fondo c'è un gruppo a parte per il trattamento singolo."),
    ("Risultati", "Portata, potenze estive e invernali, confronto tra le due sequenze, batterie lato acqua, avvisi."),
    ("Diagramma", "Il percorso dell'aria d'estate e d'inverno e la tabella dei punti."),
    ("Trattamento", "Il trattamento singolo: evaporativo diretto, deumidificatore, espansione diretta o ruota essiccante. Non c'entra con la macchina degli altri fogli."),
    ("Calcolo", "Tutti i passaggi, una grandezza per riga. Le righe dei passi ripetuti sono raggruppate: il + a sinistra le apre."),
    ("Stati", "Temperatura, umidità, entalpia, volume e rugiada in ogni punto; dati del diagramma; elenchi dei menu."),
    ("Guida", "Questo foglio."),
]
METODO = [
    ("Portata", "La maggiore tra il carico sensibile estivo, le dispersioni invernali e, se richiesto, il rinnovo per persone, ricambi o CO₂. Oppure quella scritta a mano."),
    ("Batteria fredda", "Descritta con il fattore di bypass: una parte dell'aria non tocca la superficie. La batteria sceglie da sola se comanda l'umidità, la temperatura o se basta raffreddare senza condensa."),
    ("Due sequenze estive", "A: miscela con il ricircolo e poi batteria. B: batteria sulla sola aria esterna e poi miscela. Il foglio le calcola sempre tutte e due e le confronta."),
    ("Batteria doppia", "Un anello d'acqua pre-raffredda l'aria prima della batteria e la riscalda dopo. Solo con la sequenza A."),
    ("Condensazione", "Il calore ceduto dal gruppo frigo copre il post-riscaldamento, fino alla quota recuperabile. La potenza frigorifera non cambia."),
    ("Inverno", "Recuperatore (con bypass se scalderebbe troppo), miscela, batteria calda, umidificazione a vapore o con acqua, eventuale post-riscaldamento, ventilatore."),
    ("Aria umida", "Formule di Hyland–Wexler e ASHRAE Handbook – Fundamentals 2017, cap. 1. Rugiada, superficie della batteria e aria satura si trovano con un numero fisso di passi scritti nelle celle: non serve il calcolo iterativo di Excel."),
    ("Acqua e glicole", "Densità e calore specifico da polinomi ricavati da CoolProp con dati ASHRAE. Batteria che condensa: differenza media logaritmica di entalpia."),
]
LIMITI = [
    ("Condizioni di progetto", "Il foglio calcola solo le due condizioni di progetto, estate e inverno. La potenza ora per ora nella giornata tipo non c'è: si vede nella pagina."),
    ("Valori di partenza", "Aria per persona, ricambi, CO₂, efficienze, bypass e limiti di temperatura sono indicativi e modificabili: non sono valori di norma."),
    ("Che cosa manca", "Trafilamenti, dispersioni dei canali, calore del ventilatore di ripresa, sbrinamento del recuperatore, velocità dell'aria sulle persone, rumore e perdite di carico."),
    ("Batterie", "UA e ADP servono per il confronto con i dati del costruttore: la prestazione vera va chiesta a lui."),
    ("Trattamento singolo", "Modelli semplici, con bilanci di massa e di energia chiusi: niente carico parziale, sbrinamento o prestazioni variabili. Per la ruota non è controllato quanto può scendere l'umidità."),
    ("Uso", "È un dimensionamento di massima: non sostituisce il progetto firmato da un tecnico."),
]
GLOSSARIO = [
    ("ADP", "Temperatura media della superficie della batteria fredda."),
    ("Aria primaria", "L'aria tratta solo rinnovo e umidità; il resto del carico va ai terminali in ambiente."),
    ("Bypass (BF)", "Parte dell'aria che attraversa la batteria senza toccarla."),
    ("COP, EER", "Calore tolto diviso per l'elettricità consumata."),
    ("Entalpia", "Energia contenuta nell'aria: calore più vapore."),
    ("Latente, sensibile", "Latente: energia legata al vapore. Sensibile: energia che cambia la temperatura."),
    ("Rugiada", "Temperatura a cui il vapore dell'aria comincia a condensare."),
    ("UA", "Capacità di scambio di una batteria, in kW per grado."),
    ("Umidità specifica (x)", "Grammi di vapore per ogni kg di aria secca."),
]
FONTI = [
    ("Software e formule", "EuGEnio, github.com/statocritico/eugenio – AGPL-3.0 con termini aggiuntivi. Dati elaborati e risultati: CC BY 4.0, citando «Fonte: EuGEnio – eugenio.statocritico.it»."),
    ("Aria umida", "ASHRAE Handbook – Fundamentals 2017, cap. 1 (formule di Hyland–Wexler): si usano solo le formule."),
    ("Acqua glicolata", "Polinomi ricavati da CoolProp (licenza MIT)."),
]

# trattamento singolo: per ogni tipo i tre parametri (etichetta, unità, limiti, valore tipico, nota)
PARAMETRI = [
    [("Efficienza", "–", "da 0 a 1", "effEvaporativo", "Quanto ci si avvicina al bulbo umido. Vuoto = valore tipico."),
     ("Temperatura minima di uscita", "°C", "libera", None, "Facoltativa: sotto questa l'aria non scende."),
     ("Cicli di concentrazione", "–", "più di 1", "cicliConcentrazione", "Quante volte si concentrano i sali prima dello spurgo. Vuoto = valore tipico.")],
    [("Umidità specifica di uscita", "g/kg", "più di 0", None, "Da scrivere sempre: senza questo dato il trattamento non si calcola."),
     ("Resa", "kg/kWh", "più di 0", None, "Acqua tolta per kWh elettrico, dal costruttore. Se la scrivi vale al posto del COP."),
     ("COP", "–", "più di 0", "copDeumidificatore", "Usato solo se la resa è vuota. Vuoto = valore tipico.")],
    [("Temperatura di evaporazione", "°C", "sotto l'aria", None, "Da scrivere sempre: senza questo dato il trattamento non si calcola."),
     ("Fattore di bypass", "–", "da 0 a meno di 1", "bfDx", "Riferito alla temperatura di evaporazione. Vuoto = valore tipico."),
     ("EER", "–", "più di 0", "eerDx", "Freddo prodotto diviso elettricità. Vuoto = valore tipico.")],
    [("Umidità specifica di uscita", "g/kg", "più di 0", None, "Da scrivere sempre: senza questo dato il trattamento non si calcola."),
     ("Calore di adsorbimento ÷ latente", "–", "almeno 1", "adsorbimento", "Vuoto = valore tipico."),
     ("Calore di rigenerazione", "kWh/kg", "più di 0", "rigenerazione", "Calore da dare all'aria di rigenerazione per ogni kg d'acqua tolta. Vuoto = valore tipico.")],
]
