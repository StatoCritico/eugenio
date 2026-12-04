# Valutazione vincoli per fotovoltaico a terra – piano di implementazione e fattibilità (30/11/2026)

Richiesta di Paolo del 30/11/2026, 20:47: «qui hai la trascrizione del webinar, il programma del corso e alcuni screenshot
dei momenti più rilevanti. studia un piano di implementazione (per il momento senza implementarlo, facciamo solo
valutazioni di fattibilità)». Prima richiesta delle 18:21: inserire i dati catastali di un terreno o sceglierlo sulla mappa,
fare le analisi del post «Radar GIS» e del webinar, vedere e scaricare una **relazione di fattibilità** per una potenza di
riferimento; sotto 1 MWp la casella **CER**, che fa valutare le aree idonee. Pagina **Fotovoltaico › Valutazione vincoli
per fotovoltaico a terra**; «Carichi» diventa **«Carichi elettrici nazionali»**; pull request separata, online dopo quella
delle altezze.

Risposte di Paolo già date (18:30–20:00):
- relazione con **giudizio sintetico e motivi**, copertura **tutta Italia**, progetti in iter di Terna **solo come numeri
  elaborati**;
- **cumulo**: due archivi separati (OSM e TZ-SAM), **numeri aggregati sommati**; nessun «radar» come quello del post: le
  **distanze in km le imposta l'utente**, gli impianti nel cerchio sono uno **strato accendibile**; la valutazione dà
  numeri aggregati **per fascia** e la **distanza dalla cabina primaria più vicina**.

Fonti di questo piano: trascrizione del webinar «Analisi vincolistica in QGIS per impianti fotovoltaici e agrivoltaici»
(GIS specialist, A. Duque e ing. R. Amore, 25/11/2026), programma del corso in otto sezioni (`qcis_vincoli_fv.docx`),
14 screenshot (progetto QGIS «Webinar PPR Basilicata RDN2008», particella di Ferrandina Fg. 66 p.lla 220), e le ricerche
degli agenti del 30/11 (§ 8).

## 1. Il metodo del webinar, tradotto in EuGEnio

L'ing. Amore riduce l'analisi a **tre domande, in quest'ordine**, dopo aver preparato il **piano particellare**
(perimetro corretto sul catasto: «senza un poligono corretto ogni sovrapposizione perde valore»):

1. **Si può fare?** Uso del suolo (agricolo o produttivo), destinazione urbanistica, aree idonee, divieto del FV a terra in
   area agricola → resta l'agrivoltaico.
2. **Dove sono i vincoli?** Paesaggio (artt. 10, 45, 136, 142, 143 del D.Lgs. 42/2004, Vincoli in Rete), ambiente (Natura
   2000, IBA, parchi), pericolosità (PAI frane e alluvioni, vincolo idrogeologico, IFFI), aree percorse dal fuoco,
   reticolo idrografico.
3. **Cosa c'è intorno?** Effetto cumulo, concorrenza sulla rete, connessione («senza una connessione ragionevole un terreno
   pulito non serve»), vincoli infrastrutturali (strade, ferrovie, linee BT/MT/AT, gasdotti: «molti dati non sono open»).

Il risultato è l'**area utile**: il terreno meno le parti escluse, con i pezzi troppo piccoli scartati (nell'esempio una
porzione di 2.000 m² «non verrà mai utilizzata» e una di 3 ettari), in **due scenari**: FV a terra e agrivoltaico. Ogni
esclusione è **motivata**: per ogni vincolo norma, fonte, data ed effetto (sezione 7 del corso). Il corso distingue tre
effetti: **esclusione, condizione e criterio dell'analista**.

Due indicazioni pratiche che cambiano il disegno della pagina:
- **criterio dell'analista**: per legge il vincolo paesaggistico non vieta (serve l'autorizzazione paesaggistica, parere
  vincolante della Soprintendenza fuori dalle aree idonee), ma il relatore «scarta sempre» le aree degli artt. 136, 142 e
  143, perché dal 2019 non ha mai visto autorizzare un impianto dentro un vincolo. Proposta: due letture nella stessa
  analisi, **«norma»** (condiziona) e **«prudente»** (esclude), con l'area utile calcolata in entrambe (decisione V1);
- **dati da incrociare**: beni culturali regionali **e** Vincoli in Rete del MiC, perché spesso uno ha punti che l'altro
  non ha; usi civici quasi mai cartografati (solo il PTPR dell'Emilia-Romagna, secondo il relatore): **chiederli al Comune
  subito**.

## 2. Che cosa fa la pagina (proposta)

1. **Terreno**: dati catastali (comune, sezione, foglio, particella; più particelle), oppure clic sulla mappa (Maiuscolo +
   clic aggiunge). Particelle dal download massivo AdE già sul server (fase 7) o dal WFS catastale dal vivo (CC BY 4.0).
2. **Scelte**: potenza di riferimento; casella **CER** attiva solo sotto 1 MWp; casella **agrivoltaico**; lettura «norma»
   / «prudente»; **fasce del cumulo in km** scritte dall'utente (predefinite 1, 3, 5, 10, 20; massimo 50); margine dai
   confini (5 m) e pezzo minimo utile (proposta 5.000 m², modificabile).
3. **Mappa** con la struttura delle altre pagine: ortofoto, particelle, strati dei vincoli **mostrabili** (§ 5), **area
   utile** nei due scenari, cerchi delle fasce e **impianti FV esistenti** come strati accendibili (OSM e TZ-SAM separati),
   cabina primaria più vicina, righello. Pulsante «**Disegna un vincolo**»: l'utente traccia una linea MT, un gasdotto o un
   altro elemento che vede sull'ortofoto, sceglie la fascia, e l'area utile si ricalcola (nel webinar le linee MT si
   disegnano a mano proprio così).
4. **Esiti** in tre blocchi come le tre domande, con un semaforo per vincolo; **tabella per particella** (superficie,
   esclusa con motivo, condizionata, utile nei due scenari).
5. **Relazione PDF**: copertina con giudizio e motivi (fattibile / con condizioni / critico / non fattibile), mappa con i
   soli strati aperti, una sezione per domanda, tabella per particella, iter autorizzativo atteso, cumulo per fascia,
   connessione, fonti con licenza e data di ogni strato, cosa **non** è stato verificato (CDU, usi civici, linee MT,
   gasdotti) e l'avvertenza «primo controllo indicativo».

## 3. Fattibilità controllo per controllo

Legenda: **Sì** = dato nazionale aperto e già provato; **Parziale** = solo alcune regioni o licenza da chiarire; **No** =
non c'è un dato pubblico, la pagina lo dice e la relazione lo mette tra le verifiche da fare.

### 3.1 Piano particellare

| Controllo | Fonte | Fattibilità | Note |
|---|---|---|---|
| Particella da dati catastali | Download massivo AdE (fase 7, sul server), WFS AdE dal vivo | **Sì** | già fatto sul ramo dell'agente E (`particelle.py`) |
| Particella dal clic | WFS AdE | **Sì** | come la ricerca degli indirizzi |
| Geometrie valide, superficie | shapely, EPSG:3035 | **Sì** | |

### 3.2 «Si può fare?»

| Controllo | Fonte | Fattibilità | Note |
|---|---|---|---|
| Uso del suolo rilevato (agricolo o no) | Carta nazionale di uso del suolo ISPRA 2023, 10 m, CC BY 4.0 (già scaricata dalla fase 16) | **Sì** | il webinar usa il CLC 2018 della regione; l'ISPRA lo integra a 10 m. È l'uso **rilevato**, non la zona E del PRG |
| Destinazione urbanistica (PRG, CDU) | Comuni | **No** | sempre tra le verifiche: «chiedere il CDU». Il corso la mette al primo posto |
| Aree idonee statali (art. 11-bis c. 1 D.Lgs. 190/2024) | regole dell'agente C + strati OSM (autostrade 300 m, zone produttive, stabilimenti 350 m, FS, aeroporti, discariche) + ISPRA (cave, consumo di suolo) + SIN | **Sì, con prudenza** | da OSM mai «idonea»: «da verificare» (decisione V4) |
| Aree idonee regionali | leggi in vigore: Piemonte, Lombardia, Emilia-Romagna, Liguria, Abruzzo, Sicilia; Sardegna in parte; Puglia e Toscana approvate e non pubblicate | **Parziale** | **Umbria**: unica regione con la **cartografia ufficiale** di aree idonee e zone di accelerazione (dal webinar): primo adattatore regionale da fare, da verificare la licenza |
| Divieto del FV a terra in area agricola e deroghe (art. 11-bis c. 2), agrivoltaico | regole dell'agente C | **Sì** | il divieto non vale per CER e PNRR; agrivoltaico elevato sempre ammesso con asseverazione |
| Iter atteso (attività libera, PAS, AU, VIA) | regole dell'agente C | **Sì** | indicativo |

### 3.3 «Dove sono i vincoli?»

| Controllo | Fonte | Fattibilità | Note |
|---|---|---|---|
| Natura 2000 | EEA end 2024, CC BY 4.0 | **Sì** | effetto: condiziona (VINCA), segnalato entro 2 km |
| Parchi e riserve | EEA NatDA, CC BY 4.0 | **Sì** | effetto: esclude (prudenza, zone A e B) |
| IBA, Ramsar | WFS del Geoportale nazionale (MASE) | **Parziale** | licenza non dichiarata, il ripiego del MASE vieta la distribuzione: solo elaborazioni |
| Art. 136 (notevole interesse pubblico) | SITAP del MiC + strati dei PPR regionali | **Parziale** | SITAP senza licenza dichiarata e «ricognitivo, non certificativo»: solo elaborazioni, mai geometrie servite (§ 5) |
| Art. 142 (fasce di coste, laghi, fiumi 150 m, montagne 1.200/1.600 m, boschi, zone umide, vulcani, archeologia) | SITAP + 33 strati regionali | **Parziale** | come sopra. Fiumi: vale l'elenco delle acque pubbliche, non il reticolo |
| Art. 142 lett. h, usi civici | SITAP (1.109 punti) + 7 regioni | **No / parziale** | quasi sempre «chiedere al Comune» |
| Art. 143 (ulteriori contesti dei PPR: sorgenti, alberi monumentali, geositi…) | PPR regionali | **Parziale** | regione per regione |
| Beni culturali, tutela diretta (art. 10) e indiretta (art. 45), tratturi | Vincoli in Rete + PPR regionali | **Parziale** | incrociati come chiede il relatore; licenza non dichiarata |
| Fascia di rispetto dai beni tutelati (art. 11-bis c. 4: 500 m per il FV) | calcolata | **Sì** | sugli stessi strati |
| PAI frane | ISPRA mosaicatura v5.0 2024, CC BY 4.0 | **Sì** | **valore tecnico**: per la legge valgono le carte delle Autorità di bacino distrettuali (tappa 3) |
| PAI alluvioni (Tr 30, 200, 500), IFFI | ISPRA, **CC BY-SA 4.0** | **Sì** | la relazione diventa CC BY-SA, come i file con il radar del DPC |
| Rischio R1–R4 | Autorità di bacino distrettuali | **Parziale** | il mosaico ISPRA ha la pericolosità, non il rischio |
| Vincolo idrogeologico (R.D. 3267/1923) | regioni: Piemonte, Puglia, FVG già provati; Toscana, Basilicata, Veneto dal server | **Parziale** | altrove «non disponibile», mai «nessuno» |
| Aree percorse dal fuoco (L. 353/2000) | catasti comunali e regionali (la Basilicata pubblica gli anni 2005–2025); EFFIS (CC BY 4.0) come ripiego | **Parziale** | EFFIS ha solo incendi di almeno ~30 ha e solo dal 2016. Durata dei vincoli da ricontrollare sulla legge: il relatore dice 10 anni, l'art. 10 distingue 15 anni per la destinazione e 10 per gli edifici, su boschi e pascoli |
| Reticolo idrografico, fascia di 3 m | DBSN dell'IGM (già sul server, ODbL), reticoli regionali | **Sì** | fascia operativa del relatore, non una norma: «criterio dell'analista» |
| Microzonazione sismica (domanda del pubblico) | studi comunali di MS | **Da verificare** | c'è un portale nazionale degli studi del DPC: licenza e formato da controllare |
| Pendenza, esposizione | DTM del progetto (regionali → HR-DTM-5m → Copernicus) | **Sì** | già fatto dall'agente B |

### 3.4 «Cosa c'è intorno?»

| Controllo | Fonte | Fattibilità | Note |
|---|---|---|---|
| Impianti FV esistenti, per fascia | OSM (ODbL) e TZ-SAM Q1 2024 (**CC BY-NC 4.0**), **due archivi separati** | **Sì** | come chiesto da Paolo: fasce in km dell'utente, strati accendibili, numeri aggregati. In Murgia (30 km): 148 impianti e 207 MWp (post: 141 e ≈205) |
| Somma senza doppioni | al momento della domanda: un impianto TZ-SAM che si sovrappone a uno OSM si conta una volta | **Sì** | gli archivi restano separati; la somma è un numero derivato, con la licenza NC accanto (decisione V6) |
| Impianti autorizzati o in VIA | Econnextion di Terna per comune (solo numeri), portali VIA (MASE e regioni) | **Parziale** | Econnextion non ha coordinate: si ripartisce per comune; i portali VIA sono 21 e diversi tra loro (tappa 4) |
| Connessione: cabina primaria più vicina, distanza, saturazione, codice dell'area GSE | raccordo delle cabine e saturazione di e-distribuzione (già in EuGEnio) | **Sì** | aree GSE solo come codice nei file. Fuori da e-distribuzione solo la posizione OSM |
| Stazioni Terna e linee AT | OSM `power=substation`, `power=line` | **Sì** | in Italia OSM ha buona copertura AT; DPA indicative (15 m per lato nel webinar) |
| Linee MT e BT, gasdotti, acquedotti | non aperti | **No** | «Disegna un vincolo» + «chiedere al gestore» |
| Strade, ferrovie, fasce di rispetto | OSM + Codice della strada (art. 26 Reg., fuori dai centri abitati 60/40/30/20 m) e DPR 753/1980 (30 m) | **Sì** | misurate dal confine stradale ricavato dall'asse: indicativo (il corso: «misurate dal limite corretto») |
| Aeroporti (verifica ENAC), cimiteri (200 m) | OSM | **Sì** | segnalazione, non esclusione |

### 3.5 Area utile e relazione

| Controllo | Fattibilità | Note |
|---|---|---|
| Unione delle esclusioni senza contarle due volte | **Sì** | unione geometrica, poi differenza dal terreno |
| Due scenari (FV a terra, agrivoltaico) | **Sì** | cambia cosa esclude l'uso agricolo |
| Pezzi minimi e margine | **Sì** | parametri |
| Motivo per ogni esclusione, per particella | **Sì** | tabella e strato dell'area esclusa con il motivo |
| Area utile scaricabile (GeoJSON) | **Sì, con limiti** | solo se i vincoli che la tagliano sono aperti; altrimenti solo il disegno nel PDF (V3) |
| Simbologia dei geoportali regionali | **No** in generale | una legenda unica di EuGEnio; si possono imitare i colori dei PPR principali, ma non è un obiettivo |

## 4. Licenze: il nodo principale

| Fonte | Licenza | Uso proposto |
|---|---|---|
| EEA Natura 2000 e NatDA, ISPRA frane, uso del suolo, EFFIS, AdE, HR-DTM-5m | CC BY 4.0 | tutto: elaborazioni, strati in mappa, file |
| ISPRA alluvioni e IFFI | CC BY-SA 4.0 | tutto, con relazione e file in CC BY-SA (come il radar del DPC) |
| OSM (infrastrutture, impianti), DBSN | ODbL | archivio `odbl/`, strati con attribuzione |
| TZ-SAM | CC BY-NC 4.0 | archivio separato, uso non commerciale; numeri derivati con la nota NC; strato accendibile con attribuzione |
| SITAP, Vincoli in Rete, Geoportale nazionale (IBA, Ramsar), alcuni PPR | **non dichiarata** o restrittiva | **solo elaborazioni** (esiti, quote, distanze, nomi dei vincoli), mai geometrie servite né disegnate nel PDF; lettera al MiC e al MASE per la licenza |
| Econnextion (Terna) | dati Terna | solo numeri elaborati (decisione del 20/11) |
| Atlaimpianti (GSE) | banca dati, download limitati | non usato |

Conseguenza pratica: senza una licenza aperta del SITAP la mappa **non può mostrare** proprio i vincoli paesaggistici,
cioè il cuore del webinar. Si vede l'**area esclusa o condizionata** (calcolata da EuGEnio, con il motivo), non il
perimetro del vincolo. Per vedere il vincolo vero, collegamento al visualizzatore del MiC o al geoportale della regione.
Dove la regione pubblica il PPR in CC BY (Emilia-Romagna, e da verificare Puglia, Toscana, Piemonte…), lo strato si mostra.

## 5. Dati sul server: spazio e tempi

| Gruppo | Grezzi temporanei | Archivi | Aggiornamento |
|---|---|---|---|
| Ambiente (EEA, MASE) | ~2 GB | ~150 MB | annuale |
| Paesaggio e beni culturali (SITAP, Vincoli in Rete, PPR) | ~2 GB | ~1,5 GB | semestrale |
| Pericolosità ISPRA (frane, alluvioni, IFFI) | ~2,1 GB | ~0,8 GB | alla nuova mosaicatura (alluvioni attese nel 2026) |
| Uso del suolo e consumo ISPRA (COG) | già sul server | +0,7 GB | annuale |
| Infrastrutture e impianti da OSM (estratto Italia) | ~1,9 GB | ~0,3 GB | mensile |
| TZ-SAM (ritaglio Italia) | ~0,5 GB | ~30 MB | a ogni rilascio pubblico |
| Econnextion | – | pochi MB | mensile |
| **Totale** | **~8 GB** in `/srv/lavoro`, cancellati | **~3,5 GB** in `/srv/energia/dati/fv_vincoli` | |

Spazio del 30/11: 29 GB liberi su `/`, 44 GB su `/srv/lavoro`, da cui togliere ~5–8 GB per il piano altezze: **ci sta**.
Tempo di un'analisi: R*Tree per strato (centesimi di secondo), statistiche del raster sulla particella, PVGIS (1–3 s, con
copia): **2–5 secondi**. Relazione PDF con la mappa: 5–10 secondi.

## 6. Cosa c'è già sui rami (lavoro degli agenti del 30/11, **non unito, non pubblicato**)

| Ramo | Contenuto | Stato |
|---|---|---|
| `claude/fv18-a-ambiente` (8ba404b) | Natura 2000, aree protette, IBA, Ramsar, artt. 136 e 142 (SITAP + strati regionali), beni culturali, UNESCO; 16 strati, 19 prove | agente fermato prima del resoconto; salvato com'era |
| `claude/fv18-b-rischi` (c0e3c33) | PAI ISPRA, IFFI, vincolo idrogeologico (3 regioni), uso del suolo ISPRA, EFFIS, SIN, cave, pendenza, PVGIS; 16 prove | come sopra |
| `claude/fv18-c-idonee` (26776b0) | ricerca normativa al 30/11/2026, `idonee.py` con 45 regole, 9 strati OSM; 18 prove | finito |
| `claude/fv18-d-cumulo` (fcb2eca) | impianti OSM, TZ-SAM, radar, Econnextion, IPC Puglia indicativo; 15 prove | finito; **da rifare il cumulo** come chiesto alle 20:00 (fasce dell'utente, due archivi, cabina) |
| `claude/fv18-e-pagina` (d36efd2) | pacchetto, particelle, analisi, rotte `/api/fv-vincoli`, relazione PDF, pagina con `?prova=1`, «Carichi elettrici nazionali» | agente fermato prima del resoconto; commit fatto |

Il piano sotto riparte da questi rami: la struttura del contratto (`fase18-fv-vincoli/CONTRATTO.md`) regge. Vanno aggiunti
il campo `fasce` negli esiti (proposta dell'agente C), le due letture «norma» e «prudente», l'area utile in due scenari e
la tabella per particella.

## 7. Tappe proposte (una pull request ciascuna, dopo le altezze)

1. **Tappa 1 – il nucleo, solo dati aperti** (2–3 giorni di lavoro degli agenti):
   - particelle, piano particellare, uso del suolo;
   - aree idonee statali e divieto agricolo, iter atteso;
   - Natura 2000 e parchi (EEA), frane PAI (ISPRA, CC BY), infrastrutture OSM, pendenza, producibilità;
   - cumulo con fasce dell'utente (OSM e TZ-SAM separati, somme senza doppioni), cabina primaria più vicina con distanza,
     saturazione e codice GSE;
   - area utile nei due scenari, giudizio, relazione PDF;
   - pagina sperimentale, rinomina di Carichi.
   Già con questa tappa la relazione dichiara che i vincoli paesaggistici e culturali **non sono ancora verificati**: il
   giudizio non può essere «fattibile» (al più «da verificare»).
2. **Tappa 2 – paesaggio e beni culturali, ad uso interno**: SITAP, Vincoli in Rete, IBA, Ramsar usati solo per le
   elaborazioni; alluvioni e IFFI ISPRA (CC BY-SA); lettere al MiC e al MASE per la licenza.
3. **Tappa 3 – regioni**, una alla volta, cominciando da Basilicata e Puglia (il caso del webinar e del post), poi Emilia-
   Romagna (riuso della fase 17), Umbria (aree idonee ufficiali): PPR, vincolo idrogeologico, aree percorse dal fuoco, PAI
   distrettuali con il rischio, aree idonee regionali.
4. **Tappa 4 – iter e concorrenza**: progetti in VIA (portale del MASE, poi i portali regionali), Econnextion per comune,
   impianti autorizzati dal SIT Puglia; IPC della DGR Puglia 2122/2012 indicativo.
5. **Tappa 5 – strumenti dell'analista**: «Disegna un vincolo», scelta di quali strati escludono, area utile in GeoJSON
   dove le licenze lo permettono, confronto tra particelle.

## 8. Decisioni per Paolo

**Risposte di Paolo del 30/11 alle 21:16** (prevalgono sulle proposte qui sotto):
- **V1**: l'utente **sceglie** la lettura, **«prudente» predefinita**.
- **V2**: dopo tutte le elaborazioni EuGEnio mostra l'**area vincolata esclusa con un unico retino cumulativo**, così non si
  risale ai dati dei singoli strati.
- **V3**: ok.
- **V4**: da discutere. Proposta: una classe dedicata **«idonea, da confermare»** (criterio soddisfatto secondo i dati
  disponibili, ma la fonte va controllata, es. OSM o assenza del CDU), distinta da «da verificare» (dati mancanti).
- **V5**: anche **Natura 2000 esclude**, oltre ai parchi; entrambi «non idonea».
- **V6**: ok.
- **V7**: il pezzo minimo utile **dipende dalla potenza indicata**. Proposta da confermare: 10 % della superficie
  necessaria per la potenza (1,4 ha/MWp a terra, 2,5 ha/MWp agrivoltaico), tra 1.000 e 10.000 m²; margine 5 m.
- **V8**: Paolo chiede cosa sono P1, P2 e AA (spiegazione nella risposta del 30/11 sera); decisione aperta.
- **V9**: prima **ricerche per togliere tutti i «parziale» e «no» in Emilia-Romagna** (agente lanciato il 30/11, 21:20);
  poi, risolte tutte le domande e **al via di Paolo**, agenti secondo le tappe 1–4; la tappa 5 si fa **senza** «Disegna un
  vincolo», che diventa una **tappa 6** eventuale.
- **V10**: ok; un agente prepara le lettere (MiC, MASE, TransitionZero).

**Risposte di Paolo del 30/11 alle 21:31**:
- **V4**: ok, classi «idonea», **«idonea, da confermare»** (fonte non ufficiale come OSM, o dipendente dal PRG; effetti al
  condizionale), «da verificare» (dati mancanti o norma incerta), «non idonea», «ordinaria».
- **V7**: pezzo minimo utile predefinito = **20 % della superficie necessaria per la potenza** indicata, e **almeno
  2.000 m²**; margine dai confini **5 m**; l'utente può modificare i valori predefiniti.
- **V8**: ok (frane P4–P3 e alluvioni P3 escludono; P2, P1 e AA condizionano; nella lettura prudente escludono anche P2 e
  AA).
- **Pendenza**: nella lettura «norma» esclude **dal 20 %**, nella «prudente» **dal 15 %**.
- **Incendi** (aree percorse dal fuoco, boschi e pascoli, L. 353/2000 art. 10): **escludono sempre**.
- **Siti potenzialmente inquinati** (anagrafi regionali): **«da verificare»** (terza classe), non idonea; i SIN restano
  idonei.
- **Lettere**: prima si mette tutto insieme; poi Paolo porta **due relazioni di un professionista** su due terreni da
  confrontare con gli esiti di EuGEnio; verificato tutto, le lettere partono **via PEC** dove c'è la PEC.

**Decisioni di Paolo del 30/11 alle 22:37 e dell'01/12 alle 07:54**: il GeoJSON dell'area utile è **CC BY 4.0**, ma
diventa **CC BY-SA 4.0** quando l'area è tagliata da strati CC BY-SA (alluvioni ISPRA, IFFI), come ha proposto l'agente
della tappa 5 («è più corretto»); i **parchi escludono anche nella lettura «norma»** (registro corretto, commit
`a9f7ffd`).

**Richiesta di Paolo del 30/11 alle 21:38**: tra i **parametri modificabili dall'utente** anche la casella «Considera i
SIN aree idonee» (predefinita sì) e le **soglie di pendenza** delle due letture (predefinite 20 % e 15 %), oltre a pezzo
minimo e margine; tutti nel collegamento salvabile e nella relazione.

Proposte originali:

- **V1 – Criterio dell'analista**: due letture «norma» e «prudente», con l'area utile in entrambe (proposta), oppure una
  sola lettura (quale?).
- **V2 – Strati senza licenza dichiarata** (SITAP, Vincoli in Rete, IBA, Ramsar, alcuni PPR): solo elaborazioni, mai
  geometrie (proposta, come per Terna e AGREA), oppure non usarli finché il MiC e il MASE non rispondono.
- **V3 – PDF e file**: mappa del PDF con i soli strati aperti e l'area esclusa disegnata da EuGEnio (proposta); area utile
  scaricabile in GeoJSON solo quando i vincoli che la tagliano sono aperti.
- **V4 – Aree idonee da OSM**: sempre «da verificare», mai «idonea» (proposta dell'agente C).
- **V5 – Natura 2000 e parchi** «non idonea» anche fuori dalla CER, e Natura 2000 «condiziona» nell'area utile (VINCA),
  parchi «esclude» (proposte degli agenti A e C).
- **V6 – TZ-SAM CC BY-NC**: numeri sommati con la nota «include dati TZ-SAM, CC BY-NC 4.0» e strato accendibile con
  l'attribuzione; i file scaricabili restano CC BY con i soli numeri OSM, oppure diventano CC BY-NC.
- **V7 – Pezzo minimo utile e margine**: 5.000 m² e 5 m predefiniti, modificabili.
- **V8 – Classi PAI**: frane P3–P4 e alluvioni P3 escludono, P1–P2 e AA condizionano (proposta dell'agente B).
- **V9 – Tappa 1 come prima pull request**, con il giudizio limitato a «da verificare» finché la tappa 2 non c'è.
- **V10 – Lettere**: al MiC (licenza del SITAP e di Vincoli in Rete), al MASE (Geoportale), a TransitionZero (uso dei
  rilasci 2025–2026).


### 8.1 Decisioni del 01–02/12/2026 (dopo le tappe 1–5)

Valgono per tutti gli agenti. Ogni scelta va citata nel codice e nei README come «decisione di Paolo, 02/12/2026 (Dn)».

- **D0 – Limite**: al massimo 10 valutazioni all'ora per IP (già fatto: `fv_vincoli_valutazioni`).
- **D1 – Concorrenza, niente stima pesata**: togliere i pesi di maturità (VIA preliminare 0,10 / in corso 0,20 /
  favorevole 0,35; Puglia in valutazione 0,20 / autorizzato 0,60) e ogni «stima pesata». Si mostrano solo i **totali lordi
  divisi per stato** del progetto (preliminare, in corso, favorevole; Puglia in valutazione, autorizzato; Econnextion).
- **D2 – Righe a parte, fuori dal totale**: «VIA favorevoli scadute (più di 5 anni)» e «esito non noto» (procedure
  concluse senza esito). Numero di progetti e MW, per fascia.
- **D3 – Licenze VIA**: lettere a MASE (integrata nella lettera esistente), Regione Emilia-Romagna (ViaVas), Regione
  Puglia (anagrafe FER); Piemonte (SIVIA) e Liguria in DA_FARE.
- **D4 – CSV**: la concorrenza va nel CSV, solo numeri aggregati per fascia (colonne per stato, righe a parte D2,
  Econnextion, fonte prevalente) più una riga cabina primaria (distanza, saturazione). Nota di licenza nell'intestazione.
- **D5 – PPTR Puglia UCP**: per tipo (fatto, ramo claude/fv18-pptr-ucp unito).
- **D6 – R.R. Puglia 24/2010**: segnala nella lettura norma, condiziona nella prudente (com'è).
- **D7 – PAI Puglia + ISPRA**: entrambi, vince il più severo (com'è).
- **D8 – Umbria**: al più «idonea da confermare» (com'è); DA_FARE: sentenza Corte cost. sulla L.R. 7/2025 e prova del WebGIS dal server.
- **D9 – Allegati della relazione** (ogni PDF, in fondo):
  - **Allegato 1 – Nota sulla legislazione regionale**: diversa per regione del terreno (legge aree idonee, piani
    paesaggistici e di bacino vigenti/adottati in salvaguardia, ricorsi pendenti, valore legale delle cartografie).
  - **Allegato 2 – Verifiche non fatte automaticamente**: elenco dei controlli non eseguiti perché mancano dati aperti
    (o servizio non raggiungibile, copertura parziale, criterio che dipende da progetto/proprietà/zonizzazione), diverso
    per regione e per quello che è davvero mancato nell'analisi, con a chi chiedere.
  - **Allegato 3 – Nota sulle licenze**: quali dati sono mostrati, quali solo come aggregati (e perché: licenza non
    dichiarata, NC), quali usati nei calcoli e non mostrati affatto; licenza della relazione e obblighi per chi riusa.
- **D10 – PGRA Emilia-Romagna**: vigente e III ciclo insieme, vince il più severo (com'è).
- **D11 – PS267**: zona 1 e zona 2 escludono sempre (com'è; togliere «da confermare»).
- **D12 – Fasce PAI Po**: A esclude/esclude; B condiziona/esclude; **C segnala/esclude** (prima segnala/condiziona).
  Lettera all'AdBPo: chiedere i vettori delle fasce della variante PAI 2025 (Reno, Romagnoli, Marecchia-Conca).
- **D13 – Strade (DBTR)**: classifica mancante → 20 m sempre, **parametro modificabile dall'utente** (come confini e
  pendenza). Fasce extraurbane applicate sempre; nota nell'allegato 2 (perimetro dei centri abitati non disponibile).
- **D14 – Siti contaminati ER**: contano solo i procedimenti aperti (potenzialmente contaminato, contaminato, attivata
  la bonifica, da monitorare, monitoraggio della bonifica). Fuori: non contaminato, certificato, bonificato.
- **D15 – PTPR ER**: artt. 9–12 (sistemi) e art. 28 (corpi idrici) come «segnala» con l'invito a controllare PTCP/PUG;
  **art. 29** (abitati da consolidare) condiziona / esclude.
- **D16 – Licenze**:
  - la relazione (e pagina, CSV, GeoJSON dell'area utile) diventa CC BY-SA 4.0 **solo se uno strato CC BY-SA trova
    qualcosa** (interferenza o vicinanza), non se è solo letto con esito «nessuna interferenza»;
  - la tabella del cumulo con dati TZ-SAM ha la sua nota di licenza sotto (CC BY-NC 4.0, uso non commerciale);
  - nel piè di pagina, quando ci sono dati TZ-SAM, solo un asterisco dopo la licenza («CC BY 4.0*»); la nota TZ-SAM
    spiega l'asterisco.
- **D17 – Personalizza**: gli effetti **imposti dalla legge** non sono modificabili (lucchetto con la norma nella
  pagina; la rotta rifiuta o ignora con avviso); **le decisioni di Paolo/EuGEnio** (letture prudenti, Natura 2000 e
  parchi V5, soglie, ecc.) sono modificabili e compaiono nella sezione «Scelte dell'analista» con la nota. Togliere la
  regola «al più critico» (non serve più). Serve un campo per strato (e per lettura se diverso) che dica se l'effetto è
  di legge o di decisione, con la norma.
- **D18 – Densità impianti esistenti**: 0,45 / 0,65 / 0,50 MWp/ha restano; indagine su Brindisi (agente a parte);
  nella relazione e nell'allegato 3 «MWp degli impianti esistenti stimati dalla superficie».
- **D19 – UCP Puglia, dubbi**:
  1. doline: **esclude sempre**;
  2. reticolo RER: **esclude sempre**;
  3. città consolidata, luoghi e strade panoramiche: segnala / **condiziona** nella prudente;
  4. impianti piccolissimi: **usare la potenza inserita dall'utente** (soglie della 4.4.1 parte seconda: sotto soglia nei
     contesti dove l'eccezione vale, «condiziona» invece di «esclude»), lasciando comunque la nota;
  5. coni visuali: esclude, nota nell'allegato 2 (fasce A/B/C non distinguibili);
  6. agrivoltaico: esclude, nota sulla giurisprudenza non univoca;
  7. artt. 81–82: esclude, nota nell'allegato 2 (zona omogenea rurale da verificare nel PUG/PRG);
  8. DA_FARE: ricontrollare se esce un testo coordinato delle NTA del PPTR.
  Alias per i collegamenti salvati con il vecchio id `pug_pptr_ucp`.

### 8.2 Decisioni del 02/12/2026, 11:45–13:00

- **Fasce della variante PAI 2025 (AdBPo)**: il GeoPackage `PAI_Po_FasceFluviali.gpkg` si usa subito, solo per
  elaborazioni (licenza non dichiarata, chiesta con la lettera all'AdBPo); lettera all'AdBPo approvata così.
- **PAI pugliese**: l'Autorità di bacino distrettuale dell'Appennino meridionale (protocollo@pec.distrettoappenninomeridionale.it)
  va nella stessa lettera della Regione Puglia, in indirizzo per competenza.
- **Brindisi (D18)**: confermata la correzione (un impianto OSM senza anno prende l'anno della sagoma TZ-SAM che lo
  copre, anche nel ripiego del cumulo) e le densità 0,45 / 0,65 / 0,50 MWp/ha senza valori speciali. Atlaimpianti del
  GSE «non disponibile, in aggiornamento» (02/12): verifica da rifare quando torna.
- **Classificazione legge/decisione (D17)**:
  - **DA** PAI P3 e P4: minimo di legge «condiziona» (studio di compatibilità; FER di pubblica utilità, art. 12 D.Lgs.
    387/2003); l'esclusione resta decisione, modificabile fino a «condiziona»;
  - **DB** PS267 diviso per zona: zona 1 esclude bloccata, zona 2 esclusione per decisione con minimo «condiziona»;
  - **DC** fasce stradali: minimo «condiziona», nota sugli artt. 26 e 28 del Regolamento del Codice della strada;
  - **DD** P1: minimo «condiziona» (nessuna area PAI sotto «condiziona»);
  - **DE** parchi: decisione con minimo «condiziona», nota sulla zona A; DA_FARE zonizzazioni aperte dei parchi;
  - **DF** UCP pugliesi senza misure specifiche: «condiziona» in entrambe le letture (accertamento art. 89 NTA);
  - **DG** mosaico PTPR ER: legge, minimo «condiziona», nota sul perimetro indicativo;
  - **DH** bosco dall'uso del suolo: minimo «segnala», nota sul D.Lgs. 34/2018;
  - **DI** soglie della linea guida 4.4.1 ricontrollate sito per sito (molti siti: solo edifici).
  - **Fasce PAI Po (risposta 3A)**: A bloccata su «esclude» (la deroga per opere «non altrimenti localizzabili» non regge
    per un FV); B minimo «condiziona»; C «condiziona» nella lettura norma ed «esclude» nella prudente.
- **Allegati**: allegato 1 con la verifica sulle fonti ufficiali delle 16 regioni senza modulo e della Basilicata
  (risposta B); allegato 2 nel PDF **raggruppato per ufficio da interpellare** (risposta B), per voce nella pagina e nel CSV.
- **Rebase Grid** (valutazione del 02/12, `REBASE_GRID_VALUTAZIONE_2026-12-02.md`): niente da prendere sulla rete
  italiana; dalle fonti originali eventualmente ENTSO-E (produzione per zona, token da chiedere), GEM e Ember (CC BY 4.0).

## 9. Limiti dichiarati (vanno nella pagina e nella relazione)

- Non sostituisce il certificato di destinazione urbanistica, il parere della Soprintendenza, dell'Autorità di bacino,
  del gestore di rete, né la relazione del geologo.
- La cartografia nazionale del paesaggio è ricognitiva; la mosaicatura ISPRA ha valore tecnico-scientifico.
- Usi civici, linee MT/BT, gasdotti, acquedotti, microzonazione: non verificati se non dove indicato.
- Le norme sulle aree idonee stanno cambiando (Corte cost. 197/2026, leggi di Puglia e Toscana non ancora pubblicate):
  data di verifica di ogni regola nella relazione.
