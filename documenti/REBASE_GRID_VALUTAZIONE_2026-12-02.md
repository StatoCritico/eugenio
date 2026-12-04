# Rebase Grid: valutazione per EuGEnio (02/12/2026)

Richiesta di Paolo del 02/12/2026. È solo una ricerca: il repository non è stato toccato.
Pagine lette: la guida di Rebase Grid (introduzione, uso senza chiave, autenticazione, entità, impianti, nomi delle serie,
metadati, limiti, fonti), `llms.txt` e `llms-full.txt`, la pagina del prodotto `rebase.energy/grid-API` e i termini di
servizio di Rebase. Per vedere cosa c'è davvero per l'Italia ho fatto alcune interrogazioni anonime all'API (livello
gratuito, nessuna registrazione). Ho poi aperto le pagine delle fonti originali.

## Sintesi

1. **Rebase Grid non ha quasi nulla sulla rete italiana.** Per l'Italia non ci sono sottostazioni, linee, capacità di
   connessione o hosting capacity, code di connessione, rete di distribuzione né meteo. Le uniche linee stanno sulla sua
   mappa e sono quelle di OpenStreetMap, che EuGEnio ha già (linee AT della fase 18). Non sostituisce né completa
   e-distribuzione o Econnextion.
2. **Per l'Italia ci sono 378 serie a livello nazionale più 157–200 per ciascuna delle 7 zone.** Vengono da ENTSO-E,
   Terna (API e Download Center) ed Ember. Ci sono anche 1.897 impianti, presi da ENTSO-E e Global Energy Monitor (GEM).
   Rebase non aggiunge dati suoi, quindi conviene prendere tutto dalla fonte originale.
3. **Il dato nuovo più utile è la produzione per fonte di ogni zona di mercato ogni 15 minuti (ENTSO-E A75, dal 2015).**
   Il Download Center di Terna, usato dalla fase 15, ha la produzione per fonte solo per l'Italia intera. Dalla stessa
   piattaforma arrivano anche le previsioni del giorno prima di fotovoltaico, eolico e carico per zona, e la potenza
   installata per fonte e per zona. Si scarica dall'API ENTSO-E con un token gratuito. Il proprietario primario dei dati
   italiani è Terna, quindi per prudenza valgono le stesse regole di Terna: solo numeri elaborati.
   **Utilità alta per la fase 15, media per le fasi 1/4 (previsioni).**
4. **GEM per la fase 18.** GEM ha i parchi eolici e gli impianti FV sopra 1 MW con stato e posizione. I progetti FV
   «announced/pre-construction» sopra 20 MW sono un dato di concorrenza indipendente da Econnextion. La licenza è
   CC BY 4.0, tranne le righe con «TZ ID», che derivano da TZ-SAM e sono CC BY-NC. Si scarica da GEM dopo aver compilato
   un modulo. **Utilità media.**
5. **Ember** pubblica mensilmente produzione, emissioni e capacità dell'Italia con licenza CC BY 4.0. Serve come
   confronto aperto e scaricabile per le pagine Terna della fase 15, che invece non si possono scaricare.
   **Utilità media-bassa.**
6. **Prezzi del giorno prima per zona.** Su ENTSO-E sono dati GME, quindi **solo per uso interno**, e EuGEnio li ha
   già. Le capacità di JAO hanno una licenza restrittiva. Sbilanciamento, MSD e limiti di transito di Terna sono di
   nicchia. **Utilità bassa.**
7. **Non usare il servizio Rebase in produzione.** I suoi termini parlano di solo uso interno e vietano la
   redistribuzione esterna, si applica il diritto svedese, e i dati restano sotto la licenza di chi li pubblica.
   Rebase va bene solo come catalogo per sapere che cosa esiste e con quale nome.

## Tabella: dataset → fonte originale → licenza → scaricabile → utilità

| Dataset in Rebase (Italia) | Fonte originale | Licenza della fonte | Scaricabile dalla fonte senza Rebase? | Già in EuGEnio? | Utilità / fase |
|---|---|---|---|---|---|
| Produzione per fonte (A75), Italia e **7 zone**, 15 min dal 12/2024 (oraria dal 2015) | ENTSO-E Transparency Platform (dati di Terna) | Termini ENTSO-E TP: riuso «per qualsiasi scopo» citando la piattaforma; possibili diritti del proprietario primario | Sì: API REST con token gratuito (`web-api.tp.entsoe.eu`) | Solo nazionale (Terna Download Center, fase 15) | **Alta**, fase 15 (carichi e produzione per zona) |
| Carico effettivo e previsto (A65), per zona | ENTSO-E (Terna) e Terna API/Download Center | Come sopra; Terna: termini dell'API | Sì | Sì (Terna `TotalLoad`, fase 15) | Bassa: doppione; utile solo la previsione del carico come confronto |
| Previsioni FV ed eolico (day-ahead, intraday) per zona | ENTSO-E (Terna); eolico MSD da Terna | Come sopra | Sì | No | **Media**, fasi 1/4 (covariate, confronto previsioni), fase 15 |
| Potenza installata per fonte (A68), Italia e zone, annuale | ENTSO-E (Terna) | Come sopra | Sì | In parte (Terna/GSE annuali) | Media, fasi 15/18 |
| Potenza installata per unità ≥100 MW (A71), 239 impianti con serie | ENTSO-E | Come sopra | Sì | No | Bassa |
| Registro impianti: 1.897 impianti (1.225 FV, 334 eolici, 146 idro…), 53 % con coordinate «placeholder» | GEM (Global Integrated/Solar/Wind Power Tracker) + ENTSO-E | GEM **CC BY 4.0**; righe con «TZ ID» **CC BY-NC 4.0** (da TZ-SAM) | Sì: file Excel da GEM dopo un modulo | FV sì (OSM + TZ-SAM); eolico e progetti GEM no | **Media**, fase 18 (eolico vicino, progetti FV >20 MW per stato) |
| Prezzi del giorno prima per zona (A44) | ENTSO-E, ma i dati sono del **GME** | GME: solo uso interno per EuGEnio | Sì (ENTSO-E o GME) | Sì (GME, fase 6) | Bassa; **mai mostrati né esportati** |
| Prezzi e volumi di sbilanciamento, MSD, offerte di bilanciamento, aFRR/mFRR | Terna API, ENTSO-E | Termini dell'API Terna; ENTSO-E | Sì (account developer Terna già fatto) | No | Bassa (fase 6, solo interno) |
| Limiti e margini di transito tra zone (MGP/MSD) | Terna API | Termini dell'API Terna | Sì | No | Bassa |
| NTC/TTC sulle frontiere italiane | JAO | Termini JAO: uso legittimo interno, **redistribuzione vietata** senza permesso scritto | Sì (account JAO) | No | Bassa |
| Produzione, emissioni e capacità annuali/mensili; intensità di CO2 | **Ember** | **CC BY 4.0** | Sì: Data Explorer, file, API | No (EuGEnio usa Terna e ISPRA) | Media-bassa, fase 15 (confronto aperto e scaricabile) |
| Riempimento dei bacini (A72) | ENTSO-E (Terna) | Termini ENTSO-E | Sì | No | Bassa |
| Linee elettriche ≥35 kV (solo sulla mappa, non nell'API) | **OpenStreetMap** | **ODbL 1.0** | Sì (Geofabrik/Overpass) | **Sì** (linee AT e stazioni da OSM, fase 18) | Nessuna novità |
| Rete AT 220–750 kV con nodi (vista «PyPSA-EUR» della mappa) | PyPSA-Eur, rete precostruita da OSM (Zenodo) | **ODbL 1.0** (codice MIT) | Sì: Zenodo, `buses.csv`/`lines.csv` (versione dell'11/02/2026) | No (solo i tratti OSM grezzi) | Bassa-media, fase 18 (distanza da un nodo AT «topologico») |
| «Flussi illustrativi» sulle linee (mappa) | Scenario di Rebase, non misure | — | — | — | Nessuna |
| Sottostazioni, hosting capacity, code di connessione, rete MT/BT, meteo | **Assenti per l'Italia** | — | — | e-distribuzione, Econnextion e Open-Meteo sono già in EuGEnio | — |

## Dettagli

### Rebase Grid: che cos'è e a quali condizioni

- È un'API REST con dati elettrici europei, all'indirizzo `https://grid.rebase.energy/api/v1`, più una mappa su
  `grid.rebase.energy`. Ogni serie si identifica con un'entità (paese, zona, frontiera, impianto…), un nome
  (`categoria.sottocategoria.definizione[.componente]`) e un *provider*. I valori sono conservati come li pubblica la
  fonte, con `knowledge_time`. Le versioni storiche (`as_of`) esistono dal 3/9/2026.
- **Accesso.** Senza chiave il limite è di 20 serie al minuto per IP. Con una chiave gratuita, ottenuta inviando
  un'email, sale a 240 richieste al minuto. La pagina del prodotto dichiara però numeri diversi (30 al minuto e
  «47 fonti» contro le 38 della documentazione) e annuncia piani Premium ed Enterprise a pagamento. Non ho chiesto
  nessuna chiave: la registrazione richiede un'email e quindi un consenso di Paolo.
- **Licenze dei dati.** Secondo la pagina Sources, i dati restano sotto le condizioni di chi li pubblica. Ogni risposta
  porta un campo `licence` con nome, URL e attribuzione richiesta (verificato sulle serie italiane: «ENTSO-E
  Transparency Platform Terms of Use»). Per Terna Rebase indica «no published terms» per il Download Center e «Terna API
  Terms of Use» per l'API.
- **Termini di Rebase** (`rebase.energy/terms-of-service`, senza data). Valgono per la «Platform» in generale e non
  nominano la Grid API. Concedono un uso non esclusivo, limitato all'organizzazione e all'uso interno, e vietano la
  redistribuzione esterna e lo scraping. Si applica il diritto svedese (Tribunale di Stoccolma). Non c'è nessuna
  clausola di attribuzione per Rebase. Per un servizio pubblico come EuGEnio questi termini sono incompatibili con la
  ripubblicazione, o almeno incerti.
- Il repository `github.com/rebase-energy/rebase-grid`, citato nella documentazione, **non si è aperto**: la pagina
  GitHub ha dato errore e l'accesso via API non è abilitato in questa sessione. Non ho quindi verificato la licenza del
  codice.

### Cosa c'è per l'Italia (verificato sull'API il 02/12/2026)

- Entità: `Italy`, con 7 zone (`IT-NO`, `IT-CNO`, `IT-CSO`, `IT-SO`, `IT-CAL`, `IT-SIC`, `IT-SAR`) e le frontiere con
  AT, FR, CH, SI e tra le zone. Non ci sono `substation`, `interconnector` né `area` sotto l'Italia.
- Serie nazionali, 378 in tutto: Terna API 144, ENTSO-E 112, Ember 111, Terna Download Center 11. Per categoria:
  produzione 116, capacità 98, vincoli 48, consumo 35, emissioni 35, bilanciamento 26, prezzi 17.
  La categoria `weather` esiste ma non ha nulla per l'Italia.
- Per zona (esempio IT-NO, 186 serie):
  - produzione per fonte ENTSO-E, 15 voci;
  - previsioni FV ed eolico ENTSO-E (day-ahead e intraday) ed eolico Terna per sessione MSD;
  - carico effettivo e previsto (ENTSO-E e Terna);
  - prezzo del giorno prima (ENTSO-E/GME);
  - prezzi e volumi di bilanciamento (ENTSO-E e Terna);
  - TTC di JAO sulle frontiere.
  
  Per la Sicilia la produzione FV per zona è disponibile dal 5/1/2015, ogni 15 minuti, con copertura 1,0.
- Impianti: 1.897, per circa 86 GW.
  - FV: 1.225 impianti per 8,9 GW. 1.121 vengono da GEM, di cui 989 con posizione «placeholder», cioè il centroide del
    comune o del paese. La mediana è 2,6 MW.
  - Eolico: 334 impianti per 10,3 GW, quasi tutti GEM con posizione esatta o approssimata.
  - Solo 239 impianti hanno serie proprie, cioè la potenza ENTSO-E per unità.
  
  Per la fase 18 il FV di Rebase vale meno di OSM + TZ-SAM che EuGEnio ha già. L'eolico e i progetti GEM sono invece
  una novità.

### Fonti originali verificate

- **ENTSO-E Transparency Platform** (`transparency.entsoe.eu`). Sui termini ho aperto il PDF ufficiale:
  - i dati si possono usare «for any purpose whatsoever», menzionando la piattaforma come fonte;
  - possono però essere soggetti ai diritti del «Primary Owner», cioè Terna per l'Italia;
  - ENTSO-E tiene una «List of data available for free re-use», che va controllata prima di ogni riuso.
  
  Dal 2019, grazie a un accordo con i TSO, gran parte dei dati dei TSO è riusabile senza chiedere permesso.
  L'accesso API è gratuito e si ottiene così:
  1. registrarsi sulla piattaforma;
  2. scrivere a `transparency@entsoe.eu` con oggetto «RESTful API access»;
  3. aspettare l'abilitazione, entro 3 giorni lavorativi;
  4. generare il token dal proprio account.
  
  **Consiglio:** trattare i dati italiani di ENTSO-E come quelli di Terna (solo numeri elaborati, niente file
  scaricabili dal sito), finché non si verifica che le voci A75/A69/A65 per l'Italia sono nella lista di riuso libero.
- **Terna**.
  - API pubblica (`developer.terna.it`): i termini letti sono solo un estratto sugli «usi consentiti». L'utenza è
    personale e il portale si usa «esclusivamente per la fruizione dei servizi». Non c'è una licenza esplicita dei dati.
  - Note legali di `terna.it`: la pagina **non si è letta**, perché il contenuto non viene servito allo strumento,
    né in inglese né in italiano.
  
  Resta valida la decisione di EuGEnio: solo numeri elaborati.
- **Global Energy Monitor** (`globalenergymonitor.org`).
  - Licenza CC BY 4.0, «unless otherwise noted»; i file contengono già gli elementi per l'attribuzione.
  - Sulla pagina del Global Solar Power Tracker, le righe con «TZ ID» derivano dal Solar Asset Mapper di TransitionZero
    e sono **CC BY-NC 4.0**.
  - FV: tutti gli impianti in esercizio sopra 1 MW, e i progetti annunciati, in pre-costruzione o in costruzione sopra
    20 MW.
  - Eolico «utility-scale» ≥10 MW.
  - L'ultima versione del FV è di febbraio 2026.
  - Per scaricare serve un modulo; dalla pagina non risulta se il link arrivi via email.
- **Ember** (`ember-energy.org`). Contenuti CC BY 4.0 secondo il piè di pagina del sito. La pagina della licenza ha dato
  404, quindi la licenza va confermata sulla pagina «Creative Commons» del sito. Dati annuali e mensili, prezzi europei
  e API (`ember-energy.org/data/api`).
- **JAO** (`jao.eu/terms-conditions`). È ammesso solo l'uso legittimo, interno o di ricerca. Diffusione e uso
  commerciale sono vietati senza autorizzazione scritta, così come lo scraping e l'addestramento di modelli di
  apprendimento automatico. Bisogna citare la fonte. **Da non usare sul sito.**
- **OpenStreetMap**: ODbL, attribuzione «© OpenStreetMap contributors». È già in uso nella fase 18.
- **PyPSA-Eur, rete precostruita da OSM** (Zenodo, record 14144752; versione aggiornata all'11/02/2026 nel record
  18619025).
  - Rete AT 220–750 kV topologicamente connessa, con nodi e linee e l'ID OSM conservato.
  - Licenza del dataset ODbL 1.0, codice MIT.
  - Articolo: Xiong et al., *Sci Data* 12, 277 (2025).

## Passi proposti

1. **ENTSO-E per la fase 15 (priorità alta).**
   - Chiedere il token API di ENTSO-E. Paolo deve registrarsi di persona; il token va nei segreti del server, non nel
     codice.
   - Aggiungere uno scaricatore A75 per zona (documentType A75, processType A16, EIC delle 7 zone), che scriva
     nell'archivio dei carichi con colonne compatibili con `ActualGeneration`.
   - Nella pagina «Carichi elettrici», mostrare la produzione per fonte anche per la zona scelta.
   - Prima di pubblicare, controllare la lista ENTSO-E di riuso libero e applicare la regola Terna.
2. **Previsioni ENTSO-E (fasi 1/4, media).**
   - Scaricare le previsioni del giorno prima di FV, eolico (A69) e carico (A65) per zona.
   - Confrontarle con le previsioni di EuGEnio ed eventualmente usarle come covariate di TiRex-2.
   - Solo uso interno finché la licenza non è chiarita.
3. **GEM per la fase 18 (media).**
   - Scaricare il Global Integrated Power Tracker (oppure i tracker Solar e Wind) dalla fonte.
   - Tenere in un archivio separato le righe con «TZ ID» (NC), come già si fa per TZ-SAM.
   - Usare l'eolico per il contesto e i progetti FV sopra 20 MW per stato come seconda fonte di concorrenza accanto a
     Econnextion e VIA.
   - Scartare le posizioni «placeholder».
4. **Ember (bassa priorità).** Valutare una riga «fonte aperta CC BY» nelle pagine della fase 15 (emissioni, mix
   mensile), così che almeno questi numeri siano scaricabili.
5. **PyPSA-Eur (facoltativo).** Valutare la distanza dal nodo AT più vicino della rete topologica come indicatore in più
   accanto alla cabina primaria, senza sostituirla.
6. **Rebase.** Non integrarlo. Se serve, usarlo a mano come catalogo (le interrogazioni anonime bastano). Non
   registrare email senza il consenso di Paolo.

Nessun dato GME o EEX deve uscire dall'uso interno. I numeri Terna ed ENTSO-E per l'Italia si pubblicano solo come
elaborazioni.
