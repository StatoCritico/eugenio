# Materiale per gli allegati della relazione (D9) – raccolto dall'agente delle decisioni (02/12/2026)

Note che il codice e le decisioni D1–D19 rimandano agli allegati 2 («Verifiche non fatte automaticamente») e 3 («Nota
sulle licenze»), più le verifiche non automatiche incontrate, **per regione**. Le userà l'agente che scrive gli allegati
(D9): qui solo il materiale, nessun testo definitivo. Ogni voce dice da dove viene (decisione o file del codice) e, per
l'allegato 2, a chi chiedere.

## Allegato 2 – Verifiche non fatte automaticamente

### Tutte le regioni
- **Destinazione urbanistica, usi civici, linee MT/BT, gasdotti, acquedotti**: già in `analisi.VERIFICHE_NON_FATTE`
  (Comune, Regione, gestori).
- **Effetti di legge e decisioni (D17)**: la relazione dice quali effetti sono di legge e quali decisioni di
  Paolo/EuGEnio (campo `origine_effetto` del registro); le scelte dell'analista sotto il minimo di legge sono ignorate o
  applicate solo fino alla legge (`avvisi_scelte`). Non è una verifica mancata, ma va ricordato che il «minimo di legge»
  è una lettura di EuGEnio delle norme, non un parere.
- **Strati «non disponibili»**: archivio non ancora sul server o servizio non raggiungibile (esito `non_disponibile`):
  elencarli per nome nell'allegato 2 con la fonte da consultare.
- **Impianti esistenti**: MWp **stimati dalla superficie** (0,45 / 0,65 / 0,50 MWp/ha per epoca, D18), non potenze
  dichiarate; per i numeri veri: GSE (Atlaimpianti, solo consultazione) e Terna.
- **Concorrenza**: totali lordi per stato (D1); VIA favorevoli di più di 5 anni ed esito non noto a parte (D2): se il
  provvedimento è scaduto o l'impianto realizzato va visto sul portale VIA (MASE, ViaVas ER) – chiedere all'Autorità
  competente.

### Emilia-Romagna
- **Strade senza classifica (D13)**: fascia di 20 m (parametro dell'utente) come le strade di tipo F; **fasce extraurbane
  applicate sempre** perché il perimetro dei centri abitati (delibera comunale, art. 4 D.Lgs. 285/1992) non è disponibile:
  dentro il centro abitato le fasce sono minori. Chiedere al Comune (delibera di delimitazione del centro abitato) e
  all'ente proprietario della strada. Fonte: `regioni/er_dbtr.py`.
- **Fasce della variante PAI 2025 (aggiunta del 02/12/2026)**: il GeoPackage dell'AdBPo copre solo le UoM di Reno, Bacini
  romagnoli e Marecchia-Conca (~30 corsi d'acqua); **fuori da queste UoM resta il vigente** (fasce del PAI Po). Il
  progetto di variante è in salvaguardia: verificare presso l'AdBPo lo stato dell'approvazione. Strati
  `er_fasce_pai_var_a/b/c`.
- **PTPR, sistemi e corpi idrici (D15)**: artt. 9–12 e 28 solo «da verificare»: controllare le norme del PTCP/PTAV della
  Provincia/Città metropolitana e il PUG del Comune (il mosaico regionale è ricognitivo).
- **PTPR art. 29 (abitati da consolidare)**: perimetro vigente nel PTCP/PTAV e nel piano comunale.
- **Siti contaminati (D14)**: contano solo i procedimenti aperti; dell'anagrafe c'è solo un punto per sito, il perimetro va
  chiesto al Comune o ad ARPAE.
- **PS267 (D11)**: zona 2 esclusa sempre anche se alcune opere sono ammesse con studio di compatibilità: per un progetto
  vero chiedere all'AdBPo/Regione.
- **Fasce PAI Po vigenti**: solo asta del Po e affluenti del PAI Po (vedi la variante sopra per gli altri bacini).

### Puglia (UCP del PPTR, D19)
- **Coni visuali (D19.5)**: le fasce di intervisibilità A, B, C non si distinguono nei dati del SIT: si applica la più
  severa (soglia 3 kW della fascia A). Verificare la fascia sulla cartografia del PPTR (elaborato 4.4.1, tavole dei coni) o
  chiedere alla Regione (Sezione Tutela e valorizzazione del paesaggio).
- **Artt. 81–82 (D19.7)**: le misure valgono nelle zone omogenee a destinazione rurale alla data del PPTR: verificare la
  zona nel PUG/PRG (CDU del Comune).
- **Agrivoltaico (D19.6)**: escluso come il FV a terra; giurisprudenza non univoca (TAR Lecce 248/2022 contro TAR Bari
  992/2024 e TAR Lecce 2025): per un progetto agrivoltaico chiedere un parere legale o la posizione della Regione.
- **Soglie della 4.4.1 parte seconda (D19.4)**: lette solo dove la ricerca ha trovato una soglia per il FV a terra
  (siti di rilevanza naturalistica, aree di rispetto dei parchi, coni visuali: 3 kW; «Murgia Alta»: 200 kW con piano di
  miglioramento aziendale). Il § 1 della ricerca UCP dice «moduli a terra fino a 3 kW» per ogni componente, la tabella per
  molti contesti «solo FV sugli edifici»: **da ricontrollare contesto per contesto sull'elaborato 4.4.1** (idFile=131).
  La condizione del piano aziendale non è verificabile da EuGEnio.
- **Doline e reticolo RER (D19.1–2)**: escludono per decisione di Paolo; per le NTA serve l'accertamento di compatibilità
  (artt. 89, 91).
- **Testo delle NTA (D19.8)**: letto il testo del 2015; ricontrollare se esce un testo coordinato.
- **Contesti nuovi** del servizio non ancora classificati: «condiziona» con la nota (prudenza).

## Allegato 3 – Nota sulle licenze

- **Licenza dei risultati (D16)**: relazione, pagina, CSV e GeoJSON dell'area utile sono CC BY 4.0; diventano CC BY-SA 4.0
  **solo se uno strato CC BY-SA trova qualcosa** (interferenza, fascia o vicino: alluvioni ISPRA, IFFI). Testo in
  `avvisi.licenze()["testo"]`, elenco degli strati in `strati_sa`.
- **TZ-SAM (D16)**: i numeri del cumulo che includono dati TZ-SAM (CC BY-NC 4.0) hanno la nota sotto la tabella del cumulo;
  nel piè di pagina la licenza ha l'asterisco («CC BY 4.0*»), spiegato dalla nota (`avvisi.NOTA_NC`). La licenza dei
  risultati non cambia.
- **MWp degli impianti esistenti stimati dalla superficie (D18)**: 0,45 / 0,65 / 0,50 MWp/ha; scriverlo accanto ai numeri
  OSM/TZ-SAM.
- **Solo elaborazioni, mai geometrie**: strati con `mostrabile = false` (licenza non dichiarata o chiusa). Nuovi del
  02/12/2026: **fasce della variante PAI 2025 dell'AdBPo** (`er_fasce_pai_var_a/b/c`): GeoPackage senza licenza nella
  cartella di pubblicazione → solo elaborazioni, licenza chiesta all'AdBPo con lettera del 02/12/2026; entrano nel retino
  unico della parte esclusa, non nel GeoJSON (l'area utile tagliata da loro non si scarica, V3).
- **Concorrenza (D1, D4)**: solo numeri aggregati per fascia (MASE, ViaVas, SIT Puglia: licenza non dichiarata; Terna:
  decisione del 20/11), anche nel CSV con la nota di licenza nell'intestazione.

## Aggiunte del 02/12, classificazione (decisioni di Paolo DA–DI, 12:14–12:23)

Scritte dall'agente della classificazione (ramo `claude/fv18-classificazione`) per l'agente degli allegati o il
coordinatore. Testi già nel codice: `nota_scelta` del registro (righe «Scelte dell'analista», `note_scelte` della risposta,
nota dell'esito quando l'analista abbassa l'effetto), `emilia_romagna.NOTA_MOSAICO_PTPR`, `strati_suolo.NOTA_BOSCO`.

### Allegato 1 – Nota sulla legislazione regionale

- **Tutte le regioni (DA, DD)**: nelle aree a pericolosità del PAI (frane P4, P3, P2, P1, AA; alluvioni P3, P2, P1; AP,
  MP, BP della Puglia; variante PAI 2025 e PGRA III ciclo dell'Emilia-Romagna) il minimo di legge è «condiziona»: gli
  impianti FER sono opere di pubblica utilità (art. 12 D.Lgs. 387/2003) e i PAI li ammettono solo con lo studio di
  compatibilità approvato dall'Autorità di bacino. Nelle P4/P3 (e AP) l'esclusione è una scelta prudente di EuGEnio,
  che l'analista può abbassare fino a «condiziona» (con la nota); nessuna area PAI scende a «segnala».
- **Emilia-Romagna – PS267 (DB)**: aree a rischio idrogeologico molto elevato divise per zona (campo `pai_leg` dell'AdBPo):
  **zona 1** inedificabile, esclusione di legge non modificabile (`er_ps267_z1`); **zona 2** esclusa per decisione (D11),
  per legge ammessa solo con studio di compatibilità (`er_ps267_z2`). Nel PAI Marecchia-Conca: art. 14 (zona 1) e art.
  16 (zona 2).
- **Emilia-Romagna – mosaico PTPR/PTCP (DG)**: `er_tutele_ptpr` resta di legge con minimo «condiziona», ma il perimetro
  del mosaico è **indicativo** (cartografia ricognitiva del catalogo regionale): verificare le tavole del PTCP (o PTAV) e
  del PUG del Comune.
- **Emilia-Romagna – fasce stradali (DC)**: le fasce del DBTR sono di legge solo come minimo «condiziona»; l'esclusione
  è una decisione (fasce extraurbane applicate anche dove il centro abitato non si conosce, D13).
- **Puglia – UCP senza misure specifiche (DF)**: città consolidata, luoghi panoramici, strade a valenza paesaggistica e
  panoramiche: «condiziona» in tutte e due le letture, per legge (accertamento di compatibilità, NTA art. 89 c. 1 lett.
  b.1), al posto della lettura «segnala / condiziona» di D19.3.
- **Puglia – soglie della 4.4.1 parte seconda (DI)**: ricontrollate contesto per contesto e sito per sito (tabella in
  `ricerche/UCP_PPTR_Puglia.md` § 2-bis): FV a terra fino a 3 kW solo in alcuni siti di rilevanza naturalistica, nelle
  aree di rispetto di alcuni parchi regionali e nei coni visuali (fascia A); fino a 200 kW in alcuni siti (Murgia Alta,
  Murgia di Sud Est, Area delle Gravine, Promontorio del Gargano…) solo su aree agricole con un piano di miglioramento
  aziendale approvato; negli altri contesti solo FV sugli edifici.

### Allegato 2 – Verifiche non fatte automaticamente

- **Parchi (DE)**: i dati delle aree protette non distinguono le zone dei piani dei parchi. Quando l'analista abbassa i
  parchi sotto l'esclusione: «in zona A (riserva integrale) gli impianti non sono ammessi: verificare la zonizzazione del
  piano del parco» (a chi chiedere: Ente parco; piano del parco). Voce da mostrare quando `aree_protette` ha un esito
  d'interferenza o è fra le scelte abbassate. DA_FARE: cercare le zonizzazioni aperte dei parchi (prima Emilia-Romagna,
  Puglia, Basilicata, Umbria).
- **Bosco dell'uso del suolo (DH)**: «la carta dell'uso del suolo rileva un bosco: se lo è ai sensi del D.Lgs. 34/2018
  servono l'autorizzazione alla trasformazione e la compensazione (art. 8)» (a chi chiedere: Regione, servizio
  forestale; carta forestale regionale). Strati `uso_suolo_bosco` e `er_uso_suolo_bosco`, minimo «segnala».
- **Mosaico PTPR/PTCP (DG)**: perimetro da verificare su PTCP/PTAV e PUG (Provincia o Città metropolitana, Comune).
- **PS267 zona 2 (DB)** e **aree PAI abbassate (DA)**: lo studio di compatibilità idraulica o geologica non è valutato
  da EuGEnio (a chi chiedere: Autorità di bacino distrettuale, Regione).
- **Fasce stradali ridotte (DC)**: «verificare il confine stradale e il perimetro del centro abitato (artt. 26 e 28 del
  Regolamento del Codice della strada)» (a chi chiedere: ente proprietario della strada, Comune per il centro abitato).
- **Puglia – siti e parchi non riconosciuti (DI)**: la soglia della 4.4.1 si abbina al sito dal nome dell'elemento del
  SIT; un sito non riconosciuto non ha soglia (esclude): verificare l'elenco della 4.4.1 parte seconda.
