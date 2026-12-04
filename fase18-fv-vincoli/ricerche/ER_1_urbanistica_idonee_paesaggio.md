# Emilia-Romagna: urbanistica, aree idonee, paesaggio, suoli (ricerca del 30/11/2026)

Ambito: destinazione urbanistica, aree idonee regionali, PTPR e paesaggio (artt. 136, 142, 143, beni culturali),
capacità d'uso dei suoli e colture di pregio. Nessuna modifica al codice. File scritto man mano.

## Tabella riassuntiva

| Controllo (piano § 3) | Prima | Ora (ER) | Fonte | Licenza (letta) |
|---|---|---|---|---|
| Destinazione urbanistica (PRG/CDU) | No | **Parziale** | TU dei PUG (36 Comuni, SHP) + mosaico PSC `S_TER_PL`/`S_ASS_PL` (WMS con GetFeatureInfo, ~1/3 dei Comuni); banca dati PUG solo WebGIS | CC BY / CC BY 4.0 (catalogo RER) |
| Tavola dei vincoli (art. 37 L.R. 24/2017) | — | **No** | solo nel MapServer interno della banca dati PUG | — |
| Aree idonee regionali | Parziale | **Parziale** | L.R. 5/2026 coordinata con L.R. 15/2026 (Demetra): regole sì; mappatura art. 8 e monitoraggio SAU **non pubblicati** al 30/11/2026 | testo di legge |
| Art. 136 | Parziale | **Sì** | catalogo RER, ricognizione assunta con DGR 1018/2026 (con il MiC) | CC BY |
| Art. 142 a, b, c, d, e, f, g, i, m | Parziale | **Sì** | catalogo RER, stessa ricognizione (24/06/2026); anche WFS Patrimonio culturale | CC BY |
| Art. 142 h usi civici | No / parziale | **Sì** | 286 aree accertate + 194 punti incerti + presenza per tutti i 330 Comuni (67 SI) | CC BY |
| Art. 142 c. 2 (zone escluse) | — | **No** | dataset senza file; «competenza comunale» | — |
| Art. 143 / tutele PTPR | Parziale | **Sì** (ricognitivo) | mosaico PTPR/PTCP (artt. 9-29), alberi monumentali, geositi | CC BY / CC BY 4.0 |
| Siti UNESCO (core + buffer) | — | **Parziale** | solo Allegato 1.7 PTPR (PDF) e livello WMS PRIT2025 senza risposta | CC BY (PRIT) |
| Beni culturali, tutela diretta e indiretta | Parziale | **Parziale** | WFS Patrimonio culturale: archeologici (diretta 285, indiretta 20) **Sì**; architettonici 10.448 **punti**, senza indiretta | archeologici CC BY; architettonici **non dichiarata** |
| Capacità d'uso dei suoli | — | **Sì** | carta 1:50.000 ed. 2021, SHP + WMS | CC BY 4.0 |
| Colture in atto (frutteti, vigneti…) | — | **Sì** | Arpae iCOLT 2008-2026, SHP + REST | CC BY 4.0 |
| Colture certificate (bio, SQNPI, DOP) | — | **No** | dato aziendale CAA/AGREA | — |

## 1. Destinazione urbanistica

### 1.1 Banca dati dei PUG (L.R. 24/2017) — app «moka»

- Catalogo: https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/banca-dati-dei-piani-urbanistici-generali-pug
  (licenza dichiarata nel catalogo: **CC BY** «Creative Commons Attribuzione», metadati 24/04/2026).
- Unica risorsa: la mappa web https://servizimoka.regione.emilia-romagna.it/mokaApp/apps/PUGH5 (Web AppBuilder di Esri).
- **Servizio**: il `config.json` dell'app punta a un MapServer su un server **interno** della Regione
  (`vm448srv.ente.regione.emr.it:9474/.../published_moka/PUG_926/MapServer`), raggiungibile solo attraverso il proxy
  `/mokaApp/Proxy` dell'app. Chiamato direttamente dal workspace il proxy risponde **«Accesso non consentito»** (HTTP 500).
  Non ho provato ad aggirarlo (sarebbe imitare il browser): **non c'è un servizio pubblico interrogabile** (né WMS/WFS né
  REST). La cartella `public_moka` del server pubblico ArcGIS (https://servizigis.regione.emilia-romagna.it/arcgis/rest/services/public_moka?f=json)
  è vuota.
- Il **modello dati** (DGR 371/2020) c'è come zip con strutture e domini, senza dati:
  https://mappegis.regione.emilia-romagna.it/moka/ckan/PUG/strutture_domini_mod_dati_PUG_2023.zip (CC BY).
- Esito: la zonizzazione/disciplina del PUG si **vede** sul WebGIS ma **non si può interrogare né scaricare** in modo
  automatico. Da chiedere alla Regione (vedi in fondo).

### 1.2 Territorio urbanizzato al 1/1/2018 individuato dal PUG

- Catalogo: https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/territorio-urbanizzato-individuato-alla-data-di-approvazione-del-pug
  — licenza **CC BY** (catalogo), metadati 24/04/2026, file del 20/01/2026.
- Download (provato, 1,3 MB): https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/11bbff7a-b255-4257-bae5-80b96b582828/resource/9f1883fa-3e75-478d-a5c4-831f3f67df83/download/uur3plrer-12-25.zip
  → `U_UR3_PL_RER.shp` (ETRS89/UTM 32N), campi `COD_ISTAT, ENTE, PROV, N_DEL_APP, DT_DEL_APP, STER_TU`.
- **Copertura: 34 enti** con PUG approvato al 12/2025 (33 Comuni + Unione Valli e Delizie = Argenta, Ostellato,
  Portomaggiore → circa **36 Comuni su 330**). Tra gli altri: Bologna, Modena, Reggio Emilia, Cesena, Cervia,
  Cesenatico, Carpi, Misano Adriatico, San Giovanni in Persiceto (30/10/2025). **Rimini non c'è.**
- Valore: ufficiale (strato del PUG approvato), ma copre solo il TU, non la disciplina del territorio rurale.

### 1.3 Mosaico dei PSC (L.R. 20/2000) — Comuni non ancora a PUG

- Catalogo (7 dataset, **CC BY 4.0** dichiarata): es.
  https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/r_emiro_2014-12-09t113202 (S_TER_PL, macroclassificazione
  urbanizzato/urbanizzabile/rurale, metadati 29/10/2026) e https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/r_emiro_2014-12-09t112705
  (S_ASS_PL, ambiti).
- **WMS pubblico** (provato): http://servizigis.regione.emilia-romagna.it/wms/piani_strutturali_comunali?service=WMS&version=1.3.0&request=GetCapabilities
  — livelli `S_TER_PL, S_ASS_PL, S_MOB_*, S_DOT_*`; **GetFeatureInfo funziona** con `INFO_FORMAT=application/geojson`
  (`text/plain` dà 400). Prove: Budrio (11.55, 44.56) → «Territorio rurale», PSC approvato 15/12/2010; Bologna
  (11.34, 44.49) → «Territorio urbanizzato», PSC 2008 (**superato dal PUG 2021**: il WMS non lo dice); Busseto → rurale.
  **Nessun dato** in tre punti del Comune di Rimini e a (11.10, 44.75) (Modenese): copertura **parziale**.
  Una GetMap di tutto `S_TER_PL` (1200×480 px, salvata in `/home/claude/ricerche_er/tmp/psc_map.png`) mostra la
  copertura: piena nella Città metropolitana di Bologna e nell'Imolese/Ravennate/Forlivese interno, a macchie in
  Piacenza, Parma e Reggio Emilia, **vuota** su Ferrara, Modena e quasi tutto il Riminese e la costa (stima a vista:
  circa un terzo dei Comuni).
- WFS: `.../wfs/piani_strutturali_comunali` risponde **401**. Nessun download.
- La copertura esatta (quanti Comuni) non è dichiarata nel catalogo; il metadato ISO è su metasfera (app JS, non letta).
- Valore: **ricognitivo** (banca dati di interscambio; i PSC non conformano la proprietà: è il RUE che lo fa).
  Il RUE (zone agricole, disciplina) non è nel mosaico.

### 1.4 «Sintesi PRG» (L.R. 47/1978), edizioni 2003-2005

- Catalogo: https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/sintesi-prg-zone-urbanistiche-zonurb-1496994479913-6587
  (CC BY, metadati 08/03/2024). Download https://mappegis.regione.emilia-romagna.it/moka/ckan/PRG/zonurb.zip (128 MB, file del 2018,
  raggiungibile). Lo dice il catalogo stesso: «valore di tipo conoscitivo e non giuridico». **Troppo vecchio**: solo
  come ultimo ripiego storico, non per la destinazione attuale.

### 1.5 Stato dei piani per Comune (PUC online)

- https://wwwservizi.regione.emilia-romagna.it/territorio/pianiurbanisticicomunali/StatoVigenza.aspx (catalogo CC BY,
  dataset `puc-online-piani-urbanistici-comunali-1496228620007-654`): quadro sinottico PUG/PSC/RUE/PRG per Comune.
  Pagina ASP.NET con moduli, **nessun file**: utile a mano, per sapere quale piano vale; non automatizzabile senza
  imitare il modulo.

### 1.6 Tavola dei vincoli (art. 37 L.R. 24/2017)

- È un elaborato **comunale** del PUG (e di ogni variante). Nel catalogo regionale **non esiste** un dataset «tavola
  dei vincoli» (ricerca «tavola dei vincoli»: solo strati PTPR/PTCP e 142). Nel modello dati PUG ci sono le classi,
  ma i dati stanno solo nel MapServer interno della banca dati PUG (1.1). Esito: **No** (chiedere al Comune o la
  pubblicazione del servizio PUG).

### 1.7 Ambiti produttivi / APEA, zone agricole

- Catalogo: **0 risultati** per «APEA»; «aree produttive» trova solo elementi esposti della Direttiva Alluvioni. Gli
  ambiti produttivi stanno in `S_ASS_PL` del PSC (WMS, copertura parziale) e nel PUG (non pubblico). Le zone
  agricole come zona E/«territorio rurale» solo da `S_TER_PL` (PSC) o, per i Comuni a PUG, dal complemento del TU.

### Esito «Destinazione urbanistica»: **No → Parziale**

Si può dire, con un clic, «territorio urbanizzato / rurale secondo il PUG (36 Comuni) o il PSC (dove c'è nel mosaico)»,
con licenza CC BY e valore ricognitivo; non si può dare la destinazione di zona del RUE/PUG né sostituire il CDU.

## 2. Aree idonee regionali (L.R. 5/2026 e L.R. 15/2026)

### 2.1 Le leggi (lette)

- **L.R. 29 maggio 2026, n. 5** «Individuazione delle aree idonee e disciplina dell'installazione degli impianti alimentati
  a fonti rinnovabili nel territorio regionale», BURERT n. 135 del 29/05/2026 (parte prima):
  https://bur.regione.emilia-romagna.it/area-bollettini/n-135-del-29-05-2026-parte-prima/bollettino_view/++widget++form.widgets.pdf_firmato/@@download
  (scaricato e letto). Testo coordinato su Demetra:
  https://demetra.regione.emilia-romagna.it/al/articolo?urn=er%3Aassemblealegislativa%3Alegge%3A2026%3B5
  — «Testo coordinato con le modifiche apportate da: **L.R. 27 ottobre 2026, n. 15**» (artt. 1 c. 6, 3 c. 2, 4 cc. 1 e 5,
  7, 10, 12, 20 modificati; **art. 8 non modificato**). Testo del progetto di legge poi L.R. 15/2026 letto qui:
  https://www.rinnovabili.it/wp-content/uploads/2026/10/ss-52-pdl.pdf (testo del PdL, non quello finale: per i dettagli
  vale Demetra).
- Cosa serve alla pagina:
  - **art. 3 c. 1**, ulteriori aree idonee regionali: entro 100 m da siti in bonifica (nella disponibilità del
    richiedente non responsabile), entro 50 m da data center e impianti del SII (solo autoconsumo), interporti,
    **aree ecologicamente attrezzate (APEA) e poli funzionali produttivi esistenti nel TU**, cave ripristinate, rotatorie,
    ambiti produttivi del PUG (solo biogas/biometano), aree con risorsa geotermica, aree dell'Autorità portuale.
  - **art. 3 c. 2** (come modificato dalla L.R. 15/2026): fuori dalle aree idonee l'installazione «deve tenere conto
    delle» previsioni localizzative e dei vincoli dell'**art. 37 L.R. 24/2017** (tavola dei vincoli).
  - **art. 4**: aree agricole idonee tra lo **0,8 % e l'1,5 % della SAU regionale 2020** (c. 1 sostituito dalla
    L.R. 15/2026); **2,5 % della SAU comunale 2020** per Comune (c. 2, derogabile in aumento con delibera comunale);
    raggiunte le soglie e passati 60 giorni dalla pubblicazione sul sito della Regione, le aree agricole perdono lo
    status di idonee (c. 5 nuovo).
  - **art. 1 c. 5**: nelle aree agricole idonee con **colture certificate** (art. 2 c. 1 a: biologico, SQNPI, DOP/IGP
    vegetali, foraggi della zona del Parmigiano Reggiano) solo agrivoltaico (art. 11) e geotermia.
  - **art. 10 c. 7** (come modificato): FV a terra nelle altre aree agricole ammesso per impianti di CER (senza più il
    limite di 1 MW del testo originario) e PNRR/PNC; **c. 9**: attestazione di un agronomo sull'assenza di colture
    certificate nel triennio, redatta sui fascicoli aziendali dei CAA.
  - **art. 2 c. 1 e**: zone di protezione dei siti UNESCO = core + buffer.
  - **art. 8 c. 2-4**: entro **90 giorni** dall'entrata in vigore la Giunta definisce (2) il sistema di monitoraggio
    della SAU «corredato della cartografia», verifica semestrale per Comune; (3) il **sistema di mappatura delle aree
    idonee**, «rappresentazione ricognitiva e non conformativa»; (4) la struttura urbanistica indica i criteri di
    aggiornamento della **tavola dei vincoli**; (5) la Regione ne assicura la pubblicazione. I 90 giorni scadevano
    a fine agosto 2026.

### 2.2 Delibere attuative e cartografia

- Cercato (30/11/2026) nei siti energia, ambiente, territorio e agricoltura della Regione (API di ricerca dei siti
  Plone, parole «aree idonee», «mappatura aree idonee», «monitoraggio SAU», «legge regionale 5/2026», atti dopo il
  1/6/2026), nel catalogo dei dati (0 risultati per «aree idonee» in tema energia, 0 per «fotovoltaico») e sul web:
  **nessuna delibera di Giunta sulla mappatura né sul monitoraggio SAU trovata, nessuna cartografia pubblicata o
  annunciata con un indirizzo**. Ultima notizia regionale: 18/08/2026 (ambiente.regione.emilia-romagna.it, solo
  rimando alla legge). **Non verificato** sul BURERT parte seconda numero per numero (la ricerca del BUR via API non
  è utilizzabile): può esistere una DGR che non ho trovato.
- **Monitoraggio SAU 2,5 %**: nessun dato pubblicato trovato. Le basi che la legge usa (SAU da AGEA/SIPA, impianti dai
  titoli abilitativi) **non sono aperte**; i dati AGREA per decisione di Paolo non si chiedono/cedono.

### 2.3 Cosa EuGEnio può ricostruire da solo (ricognitivo, da dire nella relazione)

- Aree idonee **statali** dell'art. 11-bis d.lgs. 190/2024: già nelle regole dell'agente C.
- Aree idonee **regionali art. 3 c. 1**: interporti, cave, siti in bonifica, SII, porti → all'agente
  «infrastrutture/siti/impianti/suolo»; APEA e poli funzionali: **nessun dataset regionale** (APEA: 0 risultati nel
  catalogo; poli funzionali solo nei PSC/PUG, vedi 1.3 e 1.1).
- Colture certificate: **No** (dato aziendale CAA/AGREA); la pagina può solo segnalare la zona d'origine del
  Parmigiano Reggiano (province di Parma, Reggio Emilia, Modena e Bologna a sinistra del Reno, più Mantova a destra del Po: da ricontrollare sul disciplinare, **non
  riletto qui**) come
  «possibile coltura certificata: serve l'attestazione dell'agronomo».

### Esito «Aree idonee regionali» (ER): **Parziale → Parziale**

Le regole regionali sono ora scritte e lette (L.R. 5/2026 coordinata con L.R. 15/2026) e si possono applicare come
regole; manca la **cartografia ufficiale** dell'art. 8 (non pubblicata al 30/11/2026) e il contatore SAU per Comune.

## 3. PTPR e paesaggio

### 3.0 Novità che cambia tutto: adeguamento cartografico del PTPR (DGR 1018 del 22/06/2026)

- Pagina: https://territorio.regione.emilia-romagna.it/paesaggio/adeguamento-ptpr/ad_carto_ptpr_dlgs42 (aggiornata 31/07/2026).
  DGR 1018/2026 letta: https://territorio.regione.emilia-romagna.it/paesaggio/adeguamento-ptpr/ad_carto_ptpr_dlgs42/assunzione/dgr-1018_2026.pdf
  (copia identica su serviziambiente: https://serviziambiente.regione.emilia-romagna.it/viavasweb/osservazioniPiano/scaricaAllegato/113054/6980).
- La Giunta ha **assunto** (art. 45 L.R. 24/2017) la proposta di adeguamento cartografico del PTPR al Codice, fatta con il
  MiC (Comitato tecnico-scientifico paritetico, intesa del 26/02/2024): ricognizione, delimitazione e rappresentazione
  dei **beni degli artt. 136 e 142** (art. 143 c. 1 lett. b, c, d). Deposito dal BURERT n. 183 del 15/07/2026,
  osservazioni fino al **12/11/2026**; **salvaguardia solo dall'adozione** (non ancora avvenuta al 30/11/2026; la
  sottopagina «Adozione» esiste ma non ho trovato atti).
- Mappa navigabile dell'Elaborato 1: https://servizimoka.regione.emilia-romagna.it/mokaApp/apps/PTPRBPAS/ (MapServer
  interno, come per il PUG: non interrogabile dall'esterno). **Gli stessi strati sono nel catalogo come shapefile
  CC BY** (la pagina dell'adeguamento rimanda proprio al catalogo: «Beni paesaggistici 142 - dati vettoriali» →
  https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset?q=142). Tutti i dataset 136/142 del catalogo sono stati
  aggiornati il **24/06/2026** con la nota: «Le perimetrazioni presentano gli esiti della ricognizione cartografica
  assunta con DGR n.1018 del 2026 … acquisirà efficacia giuridica sul territorio solo a seguito della sua adozione» e
  «non tengono conto delle aree da escludere … ai sensi del comma 2 dell'art. 142».
- Conseguenza per EuGEnio: i file che `vincoli.py` scarica sono **già** quelli della proposta assunta (stessi nomi di
  pacchetto). Valore: **ricognitivo, concordato con il MiC**, il migliore disponibile; il vincolo per legge esiste a
  prescindere dalla carta. Basta aggiornare l'attribuzione e la frase della relazione.

### 3.1 Art. 136 (notevole interesse pubblico)

- https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/copertura-vettoriale-dei-vincoli-articolo-136-del-dlgs-42-2004-1496228620081-664
  — **CC BY** (catalogo), 24/06/2026, zip `asimm.zip` (aree e punti). Già usato (`art136`). Archivio dei decreti:
  https://territorio.regione.emilia-romagna.it/paesaggio/beni-paesaggistici/arch_beni136 (pagina). Anche sul WFS del
  Patrimonio culturale (`rer_bp_imm_pl`, `rer_bp_imm_pt`). Copertura: tutta la regione. **Sì.**

### 3.2 Art. 142, lettera per lettera (catalogo, tutti **CC BY**, aggiornati 24/06/2026, intera regione)

| Lettera | Dataset (nome nel catalogo) | File | In EuGEnio |
|---|---|---|---|
| a) costa | `aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620144-6772` | SHP | sì |
| b) laghi | `…-1496228620141-6746` | SHP | sì |
| c) fiumi 150 m | `…-1496228620137-6746` → `aspcacfrf.zip` (lineari + poligonali + fascia 150 m; il catalogo dice che servono **tutti e tre**) | SHP | sì |
| d) oltre 1.200 m | `…-1496228620139-6746` → `aspmon.zip` | SHP | no (scelta: non tocca la pianura) |
| e) circhi glaciali | `aree-tutelate-per-legge-dlgs42-04-art-142-comma-1-lett-e` | ZIP | no (idem) |
| f) parchi e riserve | `aree-tutelate-per-legge-dlgs42-04-art-142-comma-1-lett-f-parchi-1496228620140-6746` → `asppar.zip` (comprende le aree di **protezione esterna** dei parchi) | SHP | no: EuGEnio usa EEA/WFS Natura; questo è il **vincolo paesaggistico** f), da aggiungere |
| g) boschi | `…-1496228620142-6746` | SHP | sì |
| h) usi civici | vedi 3.3 | SHP | sì (segnalato) |
| i) zone umide | **ora c'è nel catalogo**: `aree-tutelate-per-legge-dlgs42-04-art-142-comma-1-lett-i-zone-umide` → `aspzum.zip` | SHP | sì, ma dal WFS del Patrimonio culturale: si può passare al catalogo |
| l) vulcani | non pertinente in ER | — | — |
| m) archeologia | `…-1496228620145-6772` | SHP | sì |

Il WFS del Patrimonio culturale (https://www.patrimonioculturale-er.it/wfs?REQUEST=GetCapabilities&SERVICE=WFS&VERSION=1.0.0, provato
30/11/2026: 25 strati, `Fees`/`AccessConstraints` = none) ripubblica gli stessi beni come `rer_bp_*` (a, b, c, d, e, f,
h aree/punti/comuni, i). **Esito artt. 136-142 per l'ER: Parziale → Sì** (licenza aperta letta, intera regione,
valore ricognitivo della proposta assunta).

### 3.3 Art. 142 lett. h — usi civici e università agrarie

- https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620148-6772
  — **CC BY**, 24/06/2026. Risorse (scaricate e lette):
  - `aspusc.zip` https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/0553ad34-8fa4-41f8-b528-2b9690214fda/resource/98288b2f-6a90-4ece-bd91-575b4edec08e/download/aspusc.zip
    → `AS_P_USC_PL` **286 poligoni** con esistenza e consistenza accertate (`TIPO_ACC=1`; decreto commissariale,
    link alla nota PDF di ognuno) e `AS_USC_PT` **194 punti** per i casi incerti: 31 «accertata esistenza ma assenza
    di mappe», 107 «accertata esistenza e non ufficiale consistenza», 34 «integrazioni successive alla chiusura»,
    22 «esistenza e consistenza da accertare».
  - `pres_usi_civici_comuni.zip` https://mappegis.regione.emilia-romagna.it/moka/ckan/ADEGUAMENTO_PTPR/USICIVICI/pres_usi_civici_comuni.zip
    → `P_COMUSC_PL`: **tutti i 330 Comuni** con `USC_PRESEN` = SI (**67**) / NO (**263**), 25/07/2023.
  - schede descrittive e rapporti per provincia (zip di PDF, stessa cartella).
- Anche sul WFS del Patrimonio culturale: `rer_bp_usc_pl`, `rer_bp_usc_pt`, `rer_bp_usccom_pl`.
- Regola proposta per la pagina: particella in un poligono → «gravata da uso civico (ricognizione regionale)»;
  Comune NO → «nessun uso civico censito nel Comune»; Comune SI ma particella fuori dai poligoni, o vicino a un
  punto incerto → «uso civico possibile: chiedere al Comune/Regione (ufficio usi civici)».
- **Esito: No/Parziale → Sì** (con il terzo caso dichiarato come verifica).

### 3.4 Art. 142 c. 2 (zone escluse dal vincolo)

- https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620146-6772
  — ancora **senza risorse** (letto via API il 30/11/2026, metadati 19/11/2025). Il testo: l'individuazione è «di
  competenza dell'Amministrazione Comunale». Tutti gli strati 142 la ignorano (nota del catalogo).
- Ripiego possibile: le zone A e B al 6/9/1985 non esistono come dato regionale; il TU dei PUG (1.2) **non** è la
  stessa cosa. **Esito: No** (resta «chiedere al Comune»; effetto prudente: il vincolo vale).

### 3.5 Art. 143 / tutele proprie del PTPR («ulteriori contesti»)

- L'ER non ha ancora un piano paesaggistico «ex art. 143» completo: il PTPR è del 1993 (DCR 1338/1993); l'adeguamento
  2026 tocca solo i beni 136/142 e il Titolo V. Le tutele del PTPR (che svolgono il ruolo degli «ulteriori contesti»)
  stanno nel **mosaico PTPR/PTCP** del catalogo, tutti **CC BY**, metadati 24/04/2026, file del 2018-2019, intera
  regione, «valore istruttorio, non giuridico» (lo dice il catalogo). Download provati (HTTP 206 su richiesta parziale),
  es. art. 19 https://mappegis.regione.emilia-romagna.it/moka/ckan/PTCP/PTCP_art19_2019.zip, art. 17
  https://mappegis.regione.emilia-romagna.it/moka/ckan/PTCP/PTCP_art17_2019.zip. Articoli disponibili: 9 (sistema dei
  crinali, collinare), 10 (forestale), 12-16 (costa), 17 e 18 (corsi d'acqua), 19 (particolare interesse
  paesaggistico), 20 (crinali, calanchi, dossi), 21 a/b1/b2/c/d (archeologia, centuriazione), 22-24 (storico-
  testimoniale, viabilità storica), 25 (tutela naturalistica), 28 (corpi idrici), 29 (abitati da consolidare).
  Ci sono anche le versioni «PTPR (storico)» e la scansione delle tavole 1993 (WMS
  http://servizigis.regione.emilia-romagna.it/wms/ptpr93_tutele?service=WMS&version=1.3.0&request=GetCapabilities, CC BY 4.0).
- Altri contesti con dato aperto: **alberi monumentali** (https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/r_emiro_alberi_monumentali,
  CC BY 4.0, 01/10/2026; estrazione https://servizimoka.regione.emilia-romagna.it/download/d/dynamic?id=r_emiro:alberi_monumentali
  risponde con HTML, cioè una pagina di download, non il file; anche `am_v_alberi_pt` sul WFS del Patrimonio culturale);
  **geositi** (aree e punti, CC BY 4.0, https://mappegis.regione.emilia-romagna.it/moka/ckan/patrimonio_geologico/Geositi_catasto_aree.zip,
  raggiungibile; WMS https://servizigis.regione.emilia-romagna.it/wms/geositi?service=WMS&version=1.3.0&request=GetCapabilities).
- **Siti UNESCO** (L.R. 5/2026 art. 2 e: core + buffer): Allegato 1.7 dell'adeguamento PTPR (PDF); nel WMS del PRIT 2025
  (http://servizigis.regione.emilia-romagna.it/wms/prit2025, livello `Siti_UNESCO`, catalogo CC BY) GetFeatureInfo in tre
  punti del Ferrarese/Ravennate non restituisce nulla: forse sono punti. **Perimetri core/buffer come dato aperto: non
  trovati.**
- **Esito art. 143: Parziale → Sì** per le tutele del PTPR (mosaico CC BY, ricognitivo) e per alberi/geositi;
  UNESCO resta Parziale.

### 3.6 Beni culturali (tutela diretta art. 10 e indiretta art. 45)

- WFS del Patrimonio culturale dell'Emilia-Romagna (Segretariato regionale MiC + Regione), provato il 30/11/2026:
  - `ba_v_vincoli_pl` beni **archeologici**: 305 poligoni, campo `tutela` = **Diretto 285 / Indiretto 20**
    (`vincolo`: diretto 231, bene demaniale 38, indiretto 19, dichiarazione del soprintendente 12, in verifica 5).
    Licenza: dataset del catalogo https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/beni-archeologici-immobili-tutelati-dell-emilia-romagna-1496228620012-656
    → **CC BY** (protocollo Regione-MiC del 29/06/2016). Già usato.
  - `bt_v_complessi_pt` beni **architettonici**: **10.448 punti** (tipo_tutela: Provvedimento 7.163, Ope legis 2.701,
    Declaratoria 455, da rivedere 124), **solo punti, senza perimetro e senza tutela indiretta**. Licenza: **non
    dichiarata** (GetCapabilities: none/none; scheda https://www.patrimonioculturale-er.it/metadati senza licenza; la
    pagina MiC https://emiliaromagna.cultura.gov.it/il-webgis/utilizzo-degli-open-data/ **non raggiungibile** dal
    workspace). Il WebGIS li chiama «open data» (pagina con link a CSV, GeoJSON, GPX, WFS).
  - `bt_v_complessi_notutela_pt` edifici verificati **non** di interesse: utile per dire «verificato: non tutelato».
- **Vincoli in Rete**: https://vincoliinrete.cultura.gov.it/VincoliInRete/ **non raggiungibile** (000), il vecchio
  http://vincoliinrete.beniculturali.it risponde **503**. Confronto non fatto.
- **Esito beni culturali: Parziale → Parziale** (archeologici Sì con CC BY e diretta/indiretta; architettonici solo
  punti e licenza da chiarire; tutela indiretta architettonica assente). Uso possibile: fascia di 500 m (art. 11-bis
  c. 4) calcolata dai punti, come segnalazione.

## 4. Capacità d'uso dei suoli e colture di pregio

### 4.1 Carta della capacità d'uso dei suoli 1:50.000, edizione 2021

- https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/r_emiro_2013-11-18t131938 — **CC BY 4.0** (catalogo),
  metadati 24/08/2026, intera regione.
- Download (provato, 70 MB, file del 18/07/2022): https://mappegis.regione.emilia-romagna.it/moka/ckan/suolo/Capacita_uso_suoli.zip
- WMS (provato): https://servizigis.regione.emilia-romagna.it/wms/suoli?service=WMS&version=1.3.0&request=GetCapabilities,
  livello `Capacita_uso_suoli`, GetFeatureInfo in GeoJSON: Budrio → **classe II**, limitazione s2; Rimini collina
  (12.50, 44.03) → **IV/VI**, e3. Campi `Classe`, `Limitazioni`, link alla legenda e alle note illustrative
  (https://mappegis.regione.emilia-romagna.it/gstatico/documenti/dati_pedol/CAPACITA_USO.pdf).
- Valore: tecnico (non è un vincolo). Uso: segnalare «suolo di classe I-II: alta capacità agricola» come il webinar.
- **Sì.**

### 4.2 Colture in atto (Arpae, iCOLT)

- https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/arpa_suo_classcoltureteleril_colt2025_2026-08-31-220018
  — **CC BY 4.0**, Arpae, 31/08/2026. Macro-gruppi da satellite (erbacee estive, autunno-vernine, medica e prati,
  risaie) e **frutteti e vigneti** (questi «derivanti da colture prevalenti Agrea 2024», lo dice la scheda).
- Download 2025 (provato, 14 MB): https://servizi-gis.arpae.it/geovistasl/documenti/dwn/SUOLO/COLT2025_E32.zip
- REST (provato, query su punto funziona; layer 0 = **anno 2026**, 1 = 2025 … 18 = 2008):
  https://servizi-gis.arpae.it/server/rest/services/Geoportal/SUOLOcolture/MapServer — Budrio 2025 → «Colture estive».
- Uso: «vigneto/frutteto rilevato» come indizio di coltura di pregio. **Non** dice se è DOP/bio.

### 4.3 Colture certificate (L.R. 5/2026 art. 2 c. 1 a) e zone DOP/IGP

- Biologico, SQNPI, DOP/IGP per particella: dato aziendale (fascicoli CAA/AGREA), **non pubblico**; la legge stessa
  chiede l'attestazione di un agronomo (art. 10 c. 9). Catalogo: 0 risultati per «biologico» (in tema), «denominazione»,
  «coltura».
- Perimetri delle zone DOP/IGP/DOC: **non trovati** come dato aperto (solo nei disciplinari, testo).
- **Esito: No** (per la particella) → la pagina scrive «possibile coltura certificata: serve l'attestazione».

### Esito «Capacità d'uso e colture»: **Sì** per capacità d'uso e colture in atto (CC BY 4.0), **No** per le colture certificate.

## 5. Cosa resta impossibile e a chi chiederlo

| Cosa manca | Perché | A chi chiederlo |
|---|---|---|
| Zonizzazione del **PUG** (disciplina, tavola dei vincoli) come servizio | il MapServer `published_moka/PUG_926` è interno, raggiungibile solo dal proxy dell'app (risponde «Accesso non consentito»); nel catalogo c'è solo la mappa web | Regione Emilia-Romagna, Area Territorio, Città, Paesaggio – banca dati PUG/moka (chiedere un WMS/WFS pubblico o lo zip per Comune, CC BY come già dichiarato nel catalogo) |
| **RUE/PSC** completi e Comuni mancanti | mosaico PSC parziale; WFS 401; RUE non regionale | stessa struttura; in alternativa i Comuni (portali cartografici comunali) |
| **Art. 142 c. 2** | dataset senza file; competenza comunale | Comuni (zone A e B al 6/9/1985); Regione per un eventuale censimento |
| **Mappatura aree idonee** (art. 8 c. 3) e **monitoraggio SAU** (art. 8 c. 2, 2,5 % per Comune) | termini di 90 giorni scaduti, nulla pubblicato | Regione, struttura energia (mappatura) e struttura agricoltura (SAU); chiedere data e licenza |
| **Criteri della tavola dei vincoli** (art. 8 c. 4) | non pubblicati | Regione, struttura urbanistica |
| **Beni architettonici**: perimetri, tutela indiretta, licenza | WFS solo punti, licenza non dichiarata; Vincoli in Rete non raggiungibile | Segretariato regionale MiC Emilia-Romagna (WebGIS: sabap-bo.webgis@cultura.gov.it, indirizzo pubblicato nella pagina del WebGIS) — da unire alla lettera al MiC già prevista (V10) |
| **Perimetri UNESCO** core/buffer | solo PDF | Regione (adeguamento PTPR, AdeguamentoPTPR@regione.emilia-romagna.it) |
| **Colture certificate** | dato aziendale | nessuno: resta l'attestazione dell'agronomo (art. 10 c. 9); niente AGREA per decisione di Paolo |

### Note per chi scrive il codice (nessuna modifica fatta)

- `vincoli.py` scarica già i pacchetti aggiornati al 24/06/2026; i nomi degli shapefile restano compatibili
  (`AS_P_IMM_PL` in `AS_IMM/AS_P_IMM_PL/`, `AS_P_CAC_pl` e `AS_P_FRF_pl` in `AS_P_CAC_FRF/`, `AS_P_USC_PL` in `AS_P_USC/`).
  Da aggiungere eventualmente: lett. f (`asppar.zip`), i dal catalogo (`aspzum.zip`) al posto del WFS, punti usi civici
  `AS_USC_PT` e `pres_usi_civici_comuni.zip`.
- Attribuzione da aggiornare: «ricognizione cartografica assunta con DGR 1018/2026 (proposta di adeguamento del PTPR,
  con il MiC); efficacia giuridica solo dopo l'adozione».
- File scaricati per la prova (non nel repository): `/home/claude/ricerche_er/dl_tu`, `dl_uc`, `dl_136`, `dl_ptpr`,
  `dl_idonee`; script di prova in `/home/claude/ricerche_er/script`.
