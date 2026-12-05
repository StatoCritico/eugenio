# Decisioni di Paolo del 01–02/12/2026 (fase 18, vincoli FV a terra)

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

## Decisioni di Paolo del 02/12/2026 (12:14–12:23) sulla classificazione legge/decisione (D17)

- **DA – PAI P3 e P4** (frane e alluvioni, ISPRA e regionali): minimo di legge «condiziona» (ammesse solo con studio di
  compatibilità approvato dall'Autorità di bacino; impianti FER di pubblica utilità, art. 12 D.Lgs. 387/2003);
  l'esclusione resta decisione predefinita, modificabile fino a «condiziona», con la nota in relazione.
- **DB – PS267**: dividere per zona (campo `pai_leg` dell'AdBPo): zona 1 esclude, bloccata per legge (inedificabile);
  zona 2 minimo di legge «condiziona», esclusione per decisione (modificabile), nota «solo con studio di compatibilità».
- **DC – Fasce stradali** (DBTR e OSM): minimo di legge «condiziona»; nota quando l'analista le riduce: «fascia di
  rispetto stradale ridotta dall'analista: verificare il confine stradale e il perimetro del centro abitato (artt. 26 e
  28 del Regolamento del Codice della strada)».
- **DD – PAI P1**: minimo di legge «condiziona» (come P2 e AA): nessuna area PAI può scendere a «segnala».
- **DE – Parchi**: restano decisione (V5) con minimo «condiziona»; quando l'analista li abbassa, nota «in zona A
  (riserva integrale) gli impianti non sono ammessi: verificare la zonizzazione del piano del parco»; voce
  nell'allegato 2; DA_FARE: cercare le zonizzazioni aperte dei parchi (prima ER, Puglia, Basilicata, Umbria).
- **DF – UCP Puglia senza misure specifiche** (città consolidata, luoghi e strade panoramiche): minimo di legge
  «condiziona» (accertamento art. 89 NTA): «condiziona» in entrambe le letture (sostituisce D19.3).
- **DG – `er_tutele_ptpr`**: resta legge con minimo «condiziona»; nota in relazione e allegato 1: perimetro del mosaico
  indicativo, da verificare su PTCP e PUG.
- **DH – `er_uso_suolo_bosco`**: resta minimo «segnala»; nota «la carta dell'uso del suolo rileva un bosco: se lo è ai
  sensi del D.Lgs. 34/2018 servono l'autorizzazione alla trasformazione e la compensazione (art. 8)».
- **DI – Soglie della 4.4.1 parte seconda (D19.4)**: verificare contesto per contesto sull'elaborato 4.4.1 (molti
  contesti ammettono solo FV sugli edifici: lì nessuna soglia per il FV a terra).
