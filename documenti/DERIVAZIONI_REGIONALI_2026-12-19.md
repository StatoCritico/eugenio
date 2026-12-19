# Derivazioni e centraline idroelettriche nei portali regionali – 19/12/2026

Ricerca svolta il 19/12/2026 (fase 19, Opportunità idroelettriche) da quattro agenti sui portali SIT, sui cataloghi open
data regionali, su RNDT e dati.gov.it. Conteggi e campi sono presi interrogando i servizi; quello che non si è potuto
controllare è segnato «non verificato». **Titolari, concessionari e riferimenti catastali non vanno mai importati.**

## Sintesi e ordine di integrazione proposto

| # | Territorio | Strato | Idroelettrico | Dati utili | Licenza | Stato |
|---|---|---|---|---|---|---|
| – | Emilia-Romagna | Arpae ENERGIAImpianti (impianti, derivazioni, condotte) | 240 impianti, 281 derivazioni | potenza, salto, portate, producibilità | CC BY 4.0 | **integrato (#70)**; condotte da aggiungere |
| – | Italia | RSE Atlante Integrato, impianti 2024 | 1.263 impianti | potenza, salto, portata, turbina | CC BY 4.0 | **integrato (#70)** |
| 1 | Bolzano | `p_bz-Hydrology:WaterDerivations` | 941 pratiche (1.043 prese, 905 restituzioni) | corpo idrico, bacino sotteso; niente potenza | CC0 | da fare |
| 2 | Liguria | M1916 (grandi, piccole derivazioni, restituzioni) | 33 grandi + 296 piccole, 192 restituzioni | potenza media (mediana ~50 kW), portata, stato | CC BY 4.0 | da fare |
| 3 | Piemonte | SIRI derivazioni (WFS) | 1.052 a uso energetico (962 piccole) | potenza kW, portate, corpo idrico; punto = baricentro | CC BY 4.0 | da fare (servizio lento, GML) |
| 4 | Trento | grandi derivazioni + condotte; P017; derivazioni attive | 43 + 39 centrali; ~316 pratiche stimate con salto > 20 m | portate l/s; uso assente nelle derivazioni attive | CC BY 4.0 / CC0 | da fare |
| 5 | Calabria | Derivazioni superficiali | 37 punti (23 concessioni), soprattutto CZ | potenza kW (testo da normalizzare), quote | CC BY 4.0 o pubblico dominio | da fare |
| 6 | Basilicata | `pprb:impianti_idroelettrici`, `energia:impianti_presa` | ~92 impianti, 54 prese | stato; portate, kW, salto (molti vuoti) | non verificata (IODL 2.0?) | chiedere conferma licenza |
| 7 | Friuli Venezia Giulia | Catasto utilizzazioni d'acqua (IDROGRAF) | non verificato | non verificato | ambigua | riprovare dal server; scrivere a irdat@regione.fvg.it |
| 8 | Valle d'Aosta | visualizzatore concessioni | non verificato | non verificato | CC BY 4.0 (scheda) | riprovare dal server |
| – | Lombardia | solo prese della Città metropolitana di Milano | 42 prese | – | CC0 | richiesta formale estratto CUI |
| – | Toscana | BDSRI 2007–2010 | 56 prese (solo Massa-Carrara) | – | CC BY 4.0 | poco utile |
| – | Veneto | PTRC 2020 | 17 centrali > 10 MW | – | IODL 2.0 | richiesta a Regione e Provincia di Belluno |
| – | Lazio | elenco grandi derivazioni | ~20, senza coordinate | – | CC BY 4.0 | poco utile |
| – | Marche, Umbria, Puglia, Sardegna, Sicilia, Abruzzo, Molise, Campania | – | nulla di utilizzabile | – | – | fonti nazionali o accesso civico |

Spunti per siti potenziali: Arpae «Briglie, soglie e traverse» (servizio e licenza non verificati) e Basilicata
`energia:briglie` (75 punti).

Atlaimpianti GSE: ancora «in aggiornamento» il 19/12/2026. RESTOR Hydro: solo mappa, senza licenza né scarico.


---

### Strati GIS su derivazioni idriche e impianti idroelettrici: Nord-Ovest

Regioni: Piemonte, Valle d'Aosta, Liguria, Lombardia. Verifiche fatte il 19/12/2026 interrogando direttamente i servizi (WFS GetCapabilities, `resultType=hits`, filtri CQL, API Socrata/CKAN, ArcGIS REST `?f=json`).
Dove un dato non è stato controllato sul servizio c'è scritto «non verificato».

---

### 1. Piemonte

### 1.1 SIRI – «Derivazioni idriche» (Regione Piemonte, dati caricati dalle Province)
- **Scheda**: RNDT/INSPIRE `r_piemon:a95f28fe-3645-4ce2-833e-3c52bd14d845` (geoportale.piemonte.it, CSW `GetRecordById` letto).
- **Ente**: Regione Piemonte, Settore A1604C Tutela e uso sostenibile delle acque. I dati li caricano e aggiornano le Province, ognuna per il suo territorio. Secondo la scheda la frequenza di aggiornamento è «variabile».
- **Licenza**: **CC BY 4.0** (`https://creativecommons.org/licenses/by/4.0/deed.it` nella scheda). Accesso: «no limitations to public access».
- **Accesso**:
  - **WFS 2.0 (Complex Feature, GeoServer app-schema)**: `https://gisserver.territorio.csi.it/geoserver/decsiraogc_derivazioni/wfs`, con i tipi `decsiraogc_derivazioni:Derivazione` e `decsiraogc_derivazioni:Restituzione`. Nel GetCapabilities: Fees NONE, AccessConstraints NONE.
  - WMS: stesso workspace (`.../decsiraogc_derivazioni/wms`), layer `Derivazione` e `Restituzione`.
  - Workspace collegati, anch'essi WFS pubblici: `decsiraogc_operecaptazione` (Presa, Pozzo, Sorgente, Fontanile, TrinceaDrenante) e `decsiraogc_impianti` (Impianto).
  - Webgis SIRI con scarico shapefile: `http://www.regione.piemonte.it/siriw/cartografia/mappastart.do` (risponde 200; lo scarico vero e proprio non l'ho provato).
  - Su dati.gov.it ci sono le schede dei singoli dataset SIRI («Prese da acque superficiali», «Fontanili», «Trincee drenanti»…), con licenza CC BY 4.0 e campi CODICE_ROC, S_PRATICA, Q_MAX, Q_MEDIA, coordinate.
- **Numeri verificati (WFS, `resultType=hits`)**:
  - `Derivazione`: **17.325** derivazioni in tutto (il WMS/WFS pubblico espone **solo quelle in stato AUTORIZZATA**, come dice la scheda).
  - `flgUsoEnergetico='SI'`: **1.052**, di cui **77 GRANDE** e **962 PICCOLA**. I 13 restanti hanno un tipo diverso, non verificato.
- **Campi utili (verificati su un record reale)**: `desTipoDeriv` (GRANDE/PICCOLA), `desStatoDeriv`, `desAutoritaCompetente` (Provincia), `portataMaxDeriv`, `portataMedDeriv` (probabilmente l/s: per la centrale di Fara Novarese 5.120 di media con 451,76 kW), `flgUsoEnergetico` e gli altri flag d'uso, `elencoUsiLegge`, **`potenzaNmaEner`** (potenza nominale media in kW, dentro `datiSpecificiUsoDerivazione`), `denomCidrsupPresa` (corpo idrico della presa), `denomTitDeriv` (titolare), il collegamento all'«Impianto autorizzato» (`nomeStabColl` = nome della centrale, `comuneStabColl`), i periodi d'uso con `qMaxPeriodoUso`/`qMedPeriodoUso`. Il salto non c'è come campo (non verificato su altri record).
  - `Presa` (operecaptazione): `denominazionePresa`, `desComunePresa`, `qMaxDerivPresa`, `qMedDerivPresa`, `desStatoEserPresa` (IN USO…), `fkTipoSbarrPresa`, `flgDMVPresa`, coordinate puntuali. Il conteggio delle prese è andato in timeout: non verificato.
- **Geometria**: EPSG:32632. Attenzione: per la `Derivazione` la scheda dice che è un **baricentro sintetico** dei punti di presa, restituzione e opere di trasporto. Per avere la posizione vera della presa bisogna usare `decsiraogc_operecaptazione:Presa`; il legame è `nomeWFS` / `codiceRilCaptColl`.
- **Limiti**: il WFS è Complex Feature in GML annidato, lento (una richiesta di 1 elemento richiede decine di secondi) e non offre un GeoJSON semplice: va scaricato a pagine e appiattito. Le pratiche «proposte» o «cessate» sono visibili solo alla PA. Contiene **i nomi dei titolari**: per lo più società, ma possono esserci persone fisiche. In EuGEnio non vanno esposti.
- **Giudizio**: **ottimo**. È la fonte più completa delle quattro regioni: copre anche le piccole derivazioni, l'uso energetico si filtra, c'è la potenza in kW e la licenza è CC BY 4.0.

### 1.2 Arpa Piemonte – servizi ArcGIS
- `https://webgis.arpa.piemonte.it/server/rest/services/energia`: ci sono **solo** `impianti_biogas` e `radiazione_solare_50m`. **Nessun layer idroelettrico.**
- `acqua/monitoraggio_acque_pressioni/MapServer`: pressioni del PTA sui corpi idrici («Prelievi/diversione di portata», «Dighe, barriere e chiuse», «Alterazioni idrologiche»). Sono dati aggregati per corpo idrico, non punti di impianto. Possono servire come indicatore di tratti già sfruttati. Licenza Arpa Piemonte CC BY 4.0 (dichiarata nelle schede RNDT Arpa; per questo servizio non l'ho verificata).
- Elenco ufficiale delle **66 grandi derivazioni idroelettriche** (D.D. 827/2021, aggiornato con D.D. 583/2022 e D.D. 997/2024): è un PDF nel BURP, non uno strato GIS.

---

### 2. Valle d'Aosta

### 2.1 «Applicazione – Concessioni di derivazione d'acqua»
- **Scheda**: INSPIRE `r_vda:04372-META:20230825:113000` (servizio, 25/08/2023). Ente: RAVDA – Gestione demanio idrico, Ufficio cartografico.
- **Licenza**: **CC BY 4.0**, nessuna limitazione all'accesso (letto dalla scheda).
- **Accesso**: geonavigatore `https://mappe.partout.it/pub/derivazioniH2O/`; GetMap/WMS indicato come `https://mappe.partout.it/pa/geodighe/`.
- **Verifica**: **non riuscita**. `mappe.partout.it` chiude la connessione TLS dal nostro ambiente e `geoservizi.regione.vda.it/geoserver` risponde **503 «Server-unavailable»** su tutti i workspace provati (`sctIdrografia`…). La scheda **non elenca dataset scaricabili né WFS**. Campi, conteggi e filtrabilità per uso: **non verificati**.
- Su dati.gov.it non risultano dataset VdA su derivazioni o centrali. Il consorzio BIM Dora Baltea pubblica solo conteggi di pozzi, sorgenti e depuratori.
- **Giudizio**: per ora **solo visualizzazione**. Bisogna riprovare dalla VM del server (che è in Italia) e, se il WMS supporta GetFeatureInfo/WFS, valutare l'uso. Altrimenti si fa richiesta formale all'Ufficio gestione demanio idrico, citando la licenza CC BY già dichiarata.

---

### 3. Liguria

### 3.1 «Derivazioni Idriche» (Regione Liguria)
- **Scheda**: INSPIRE/RNDT `r_liguri:D.1916`. Revisione 2018-01-01, metadati 2022-05-19. La scheda dice che l'aggiornamento è «dinamico» e lo fanno gli uffici territoriali Difesa del Suolo.
- **Licenza**: **CC BY 4.0**, «nessuna limitazione al pubblico accesso».
- **Accesso**:
  - **WFS** `https://geoservizi.regione.liguria.it/geoserver/M1916/ows?service=WFS`, con **GeoJSON** (`outputFormat=application/json`) e filtri CQL funzionanti. Fees/AccessConstraints NONE.
  - WMS `https://geoservizi.regione.liguria.it/geoserver/M1916/wms`.
  - Download (MapInfo, Shapefile, GML2/3, KML, GeoPackage): `https://srvcarto.regione.liguria.it/geoservices/apps/viewer/pages/apps/download/index.html?id=1916`.
- **Layer e numeri verificati**:

  | layer | contenuto | elementi | uso «IDROELETTRICO E F. E. M.» |
  |---|---|---|---|
  | `M1916:L6303` | Grandi derivazioni | 181 | 33 (tutte IN ESERCIZIO) |
  | `M1916:L6304` | Piccole derivazioni | 12.796 | **296 punti / 243 pratiche** (139 IN ESERCIZIO) |
  | `M1916:L6305` | Restituzioni | 254 | 192 (109 IN ESERCIZIO, 73 NON IN ESERCIZIO, 10 IN ISTRUTTORIA) |

  Tra le piccole idroelettriche, 182 punti hanno `potenza_media` > 0, con mediana circa **50 kW** e massimo circa 2,85 MW. Sono quindi proprio i piccoli impianti che mancano a JRC/GEM/OSM.
  Nota: il server restituisce al massimo 5.000 elementi per richiesta, quindi per scaricare tutto serve la paginazione (`startIndex`).
- **Campi**: `codice_pratica`, `tipo_presa` (PRESA SUPERFICIALE, POZZO…), `tipo_uso`, `altri_usi`, `nome_comune_punto`, `desc_bacino_punto`, `desc_corso_acqua_punto`, `portata_max`, `portata_media` (l/s presunti), **`potenza_media`** (kW presunti), `volume_der_anno`, `restituzione` (SI/NO), `oggetto` (descrizione testuale), **`descrizione_stato_prat`** (IN ESERCIZIO / NON IN ESERCIZIO / IN ISTRUTTORIA), `inizio_concessione`, `scadenza_concessione`, `concessionari`, `rif_catastali_punto`. Il salto non c'è.
- **Limiti**: **`concessionari` contiene nomi di persone fisiche** (verificato su record irrigui) e ci sono anche i riferimenti catastali. Vanno scartati in importazione. Molti record hanno `portata`/`potenza` = 0, cioè non compilati.
- **Giudizio**: **ottimo e subito usabile**. GeoJSON diretto, uso idroelettrico filtrabile, stato di esercizio, potenza, prese e restituzioni separate (utile per ricostruire il tratto sotteso), licenza CC BY 4.0.

---

### 4. Lombardia

### 4.1 CUI / SIPIUI – Catasto Utenze Idriche
- Il SIPIUI (Sistema Integrato di Polizia Idraulica e Utenze Idriche) è la banca dati regionale delle utenze di acqua pubblica (fonte: regione.lombardia.it). **Non ho trovato nessuna pubblicazione open regionale del CUI** (né su dati.lombardia.it, né su dati.gov.it, né come servizio sul server cartografico regionale).
- Sul server ArcGIS regionale `https://www.cartografia.servizirl.it/arcgis/rest/services/sipiui` ci sono tre GPServer pubblici: `SelezionePratiche`, `SelezioneDomande` e `Dighedownload`. Ho eseguito `Pratiche_download` per la Provincia di Sondrio: restituisce shapefile (821 punti, 2.147 linee, 1.075 poligoni), ma si tratta di **pratiche di polizia idraulica** (concessioni del demanio, attraversamenti; campi TIPOLOGIA_, NOME_RIP, COMPETENZA UTR), **non di utenze idriche**. Contengono anche **codici fiscali e nomi di persone**, e non c'è licenza dichiarata. **Non adatto.**
- La Regione dichiara «oltre 800 concessioni idroelettriche, di cui 74 grandi derivazioni» per circa 1.200 MW (presentazione al workshop GDI con Legambiente, 24/07/2025). Gli elenchi delle grandi derivazioni scadute o in scadenza sono negli allegati alle DGR, in PDF e non in GIS.

### 4.2 Città metropolitana di Milano – «Dati Pozzi, Piezometri e Punti di presa – con geometria»
- **Scheda**: dati.lombardia.it `m5zu-hgeh` (c'è anche la versione senza geometria `rpew-c99d`). Fonte: punti di presa SIPIUI e piezometri SIF. Dati aggiornati al 12/03/2026.
- **Licenza**: **CC0 1.0**.
- **Accesso**: API Socrata `https://www.dati.lombardia.it/resource/m5zu-hgeh.json` (SoQL) e CSV/JSON.
- **Numeri**: 35.376 punti in tutto; `uso='Idroelettrico(prev)'` con `tipo_punto='PPS'` (presa superficiale): **42**.
- **Campi**: `id_pratica`, `tipo_punto`, `uso`, `comune`, `lat`/`lng`, `portata`, `foglio`/`mappale`. Mancano potenza e titolare.
- **Giudizio**: utile solo per l'area metropolitana di Milano, che conta poco per l'idroelettrico (canali e Navigli). Si può importare facilmente.

### 4.3 Altri
- Geoportale Lombardia: il servizio `ambiente/geoenergetica` contiene solo dati geotermici. Una ricerca nel catalogo (CSW non raggiungibile in modo diretto) non ha dato strati su derivazioni o centrali. Una scheda INSPIRE Lombardia emersa dalla ricerca (`r_lombar:e563b212-…`, shapefile) non sono riuscito ad aprirla (geoportale INSPIRE irraggiungibile al momento): **non verificata**.
- Province (Sondrio, Brescia, Bergamo): pubblicano solo avvisi e PDF delle domande e concessioni, nessuno strato aperto trovato.
- **Giudizio**: per la Lombardia **non c'è una fonte aperta regionale delle piccole derivazioni**. Strade possibili: (a) richiesta di accesso civico o riuso alla DG Enti locali, Montagna, Risorse energetiche, Utilizzo risorsa idrica per un estratto del CUI con uso idroelettrico, coordinate della presa, kW e portata, senza dati personali; (b) usare intanto GSE/Terna aggregati e OSM.

---

### 5. Tabella riassuntiva

| regione | strato | accesso | licenza | idroelettrico filtrabile | n. elementi | giudizio d'uso per EuGEnio |
|---|---|---|---|---|---|---|
| Piemonte | SIRI Derivazioni idriche (`decsiraogc_derivazioni:Derivazione`) | WFS 2.0 complex (GML), WMS, webgis SIRI con shp | CC BY 4.0 | Sì (`flgUsoEnergetico='SI'`), con `potenzaNmaEner` kW | 17.325 autorizzate; **1.052 energetiche** (77 grandi, 962 piccole) | **Ottimo**: importare con paginazione, posizione da `Presa`, togliere i titolari |
| Piemonte | SIRI Prese (`decsiraogc_operecaptazione:Presa`) + Restituzione | WFS 2.0 complex | CC BY 4.0 | Indiretto (collegamento alla derivazione) | non verificato (timeout) | Ottimo per la posizione della presa |
| Piemonte | Arpa `energia/*` | ArcGIS REST | CC BY 4.0 (Arpa, non verificata per il servizio) | — | nessun layer idro | Inutile |
| Piemonte | Arpa `acqua/monitoraggio_acque_pressioni` | ArcGIS REST | CC BY 4.0 (non verificata) | No (pressione aggregata «prelievi») | — | Secondario (indice di tratti già derivati) |
| Valle d'Aosta | Concessioni di derivazione d'acqua (`r_vda:04372`) | Solo geonavigatore/WMS partout.it | CC BY 4.0 (scheda) | non verificato | non verificato | Da riprovare dalla VM; probabilmente solo visualizzazione |
| Liguria | Derivazioni Idriche `M1916` (L6303 grandi, L6304 piccole, L6305 restituzioni) | WFS con GeoJSON, WMS, download shp/gpkg | CC BY 4.0 | Sì (`tipo_uso LIKE 'IDRO%'`), con `potenza_media`, stato di esercizio | 181 + 12.796 + 254; **idro: 33 + 296 + 192** | **Ottimo, subito** (togliere `concessionari` e dati catastali) |
| Lombardia | SIPIUI GPServer `SelezionePratiche/Domande` | ArcGIS GP → zip shp | non dichiarata | No (sono pratiche di polizia idraulica) | Sondrio: 821 pt / 2.147 linee / 1.075 poligoni | **Non adatto** (contiene anche dati personali) |
| Lombardia | CM Milano pozzi e punti di presa (`m5zu-hgeh`) | API Socrata, CSV/JSON | CC0 1.0 | Sì (`uso='Idroelettrico(prev)'`) | 35.376; **idro 42** | Marginale, ma importabile |
| Lombardia | CUI regionale | nessun open data trovato | — | — | circa 800 concessioni idro dichiarate | Richiesta formale di estratto |

---

### Derivazioni idriche e impianti idroelettrici: strati GIS aperti del Nord-Est

Ricerca del 19/12/2026 per la pagina «Opportunità idroelettriche» di EuGEnio.
Territori: Provincia autonoma di Trento, Provincia autonoma di Bolzano, Friuli Venezia Giulia, Veneto.

Come ho verificato: metadati letti dai cataloghi CSW (SIAT Trento, geonetwork Bolzano, RNDT geodati.gov.it, idt2 Veneto), API CKAN di dati.gov.it, dati.trentino.it, data.civis.bz.it e dati.veneto.it. Ho **scaricato e contato** i dati di Trento (zip), Bolzano (WFS) e Veneto (WFS).

Due limiti di rete al momento della ricerca:
- **Friuli Venezia Giulia**: i server della Regione (irdat.regione.fvg.it, serviziogc.regione.fvg.it, www.regione.fvg.it) non erano raggiungibili da qui, né con curl né con WebFetch. Per l'FVG ho quindi letto solo i metadati RNDT: **campi e numero di elementi non verificati**.
- **INSPIRE Geoportal** (inspire-geoportal.ec.europa.eu): irraggiungibile (HTTP 502). Ho usato il CSW RNDT, che riporta gli stessi record.

---

### 1. Provincia autonoma di Trento

Catalogo: GeoCatalogo SIAT, https://siat.provincia.tn.it/geonetwork/ (CSW: `https://siat.provincia.tn.it/geonetwork/srv/ita/csw`).
Download diretto di ogni strato: `https://siatservices.provincia.tn.it/idt/vector/p_TN_<uuid>.zip`. Lo zip contiene shapefile, GeoPackage, stile QML e un file html con la descrizione dei campi.

### 1.1 «Derivazioni idriche attive» (p_TN:0ee6892f-280f-4119-924b-2c37dd71e275)
- Ente: PAT, Servizio Gestione Risorse Idriche ed Energetiche (tabella SIAT `pdi_derivazioni`).
- Contenuto: le derivazioni che hanno un titolo di concessione attivo, **escluse le grandi derivazioni idroelettriche (GDI)**, che hanno uno strato a parte.
- Accesso: https://siatservices.provincia.tn.it/idt/vector/p_TN_0ee6892f-280f-4119-924b-2c37dd71e275.zip (2,4 MB; SHP + GPKG; punti MultiPoint, EPSG:25832).
- Licenza: **CC0 1.0** (dal campo useLimitation del metadato). Accesso libero.
- Aggiornamento: nei dati `dataagg` = 2026-12-17 e la data di revisione del metadato è la stessa, quindi l'aggiornamento è di fatto periodico. Il metadato però dice «notPlanned».
- **Elementi: 16.231 punti, 13.221 pratiche distinte** (numero_pratica: 15.027 con prefisso C/, 1.183 con R/, poche altre).
- Campi utili:
  - stato_istruttoria_desc: VALIDA 15.898, VALIDA-SCADUTA 333;
  - stato_opera_desc: ATTIVO 16.058, RICHIESTO, SOCCORSO/SOTTESA;
  - flag attingimento, prelievo e restituzione;
  - quota (m s.l.m.);
  - **portata_max e portata_media (l/s)**: la media è valorizzata in 11.009 punti;
  - data_esec (inizio esercizio), dmv;
  - origine e attendibilità della posizione: Catastale, CTP, GPS, ecc.;
  - idgdi (collegamento GDI): vuoto in tutti i record.
- **Uso (idroelettrico, irriguo…): NON presente.** Mancano anche potenza, salto, corpo idrico e titolare. Quindi niente dati personali, ma l'idroelettrico non si può filtrare direttamente.
- Per approssimare l'idroelettrico si possono usare le pratiche con restituzione: 756 hanno il flag restituzione = SI. Incrociando con lo strato 1.2 e misurando il dislivello presa − restituzione, ho ottenuto **404 pratiche con salto > 5 m, 316 con salto > 20 m e 173 con salto > 100 m**. Il risultato è una mia stima, perché vi rientrano anche piscicolture e altri usi non consuntivi. Non è un conteggio ufficiale.
- Consultazione libera dell'elenco concessioni (applicazione web, non GIS): https://secure.provincia.tn.it/gcopresenter/presenterShow.json?task=play&id=421. È un'applicazione dinamica: colonne e presenza dell'uso **non verificate**.

### 1.2 «Restituzioni di derivazioni idriche attive» (p_TN:25210d0d-dbb3-4cdb-bc6d-36de01daa8ca)
- Accesso: https://siatservices.provincia.tn.it/idt/vector/p_TN_25210d0d-dbb3-4cdb-bc6d-36de01daa8ca.zip (SHP + GPKG).
- Licenza: **CC0 1.0**. Metadato del 2023-07-05; dati aggiornati al 2026-12-17.
- **Elementi: 971 punti di restituzione, 741 pratiche.** I campi sono gli stessi dello strato 1.1, quindi anche qui manca l'uso.

### 1.3 «Grandi Derivazioni Idroelettriche – Impianti» (p_TN:7d4427f4-7002-41ca-9da5-cf7890b7fd6f)
- È il «catalogo digitale delle grandi derivazioni idroelettriche» (comunicato PAT n. 1179 del 2/5/2022: 21 GDI, 50 impianti).
- Accesso: https://siatservices.provincia.tn.it/idt/vector/p_TN_7d4427f4-7002-41ca-9da5-cf7890b7fd6f.zip (113 kB).
- Licenza: **CC BY 4.0**. Pubblicato il 2022-07-01; dati del 2024-05-13. Metadato: «notPlanned».
- **Elementi: 290 punti** (43 Centrale, 204 Opera di presa, 43 Restituzione), 224 codici di pratica. Il campo `pratica` si chiama GDIxxNN; per le prese esistono sottocodici.
- Campi: tipo, pratica, descrizione, dataagg, datafine. **Niente potenza né portata**: vanno prese dallo strato 1.5.
- Copertura: solo le grandi derivazioni (> 3 MW di potenza nominale media).

### 1.4 «Grandi Derivazioni Idroelettriche – condotte» (p_TN:d26f7ae1-664a-478f-b2fb-2d2148cade1c)
- Accesso: https://siatservices.provincia.tn.it/idt/vector/p_TN_d26f7ae1-664a-478f-b2fb-2d2148cade1c.zip
- Licenza: **CC BY 4.0**. **416 linee** (canali, condotte, gallerie). Campi: pratica, dataagg, datafine.
- Serve per escludere dai tratti candidati quelli già sottesi da una GDI.

### 1.5 «P017_N_PUP – Centrali idroelettriche» del Piano Urbanistico Provinciale (p_TN:8dc87b77-bad3-4279-a58a-6cd1a18534f1)
- Accesso: https://siatservices.provincia.tn.it/idt/vector/p_TN_8dc87b77-bad3-4279-a58a-6cd1a18534f1.zip
- Licenza: **CC BY 4.0**. **39 centrali**. Il campo `note` contiene `Q_media | Q_max | kw_nom | Titolare`, per esempio «Q_media=7436 | Q_max=34050 | kw_nom=52984 | Titolare=ENEL»; dataini 2017-03-23.
- Sono solo grandi centrali, con potenza nominale (kW) e titolare (una società, non una persona fisica).

### Altri strati PAT collegati (non scaricati)
- «Bilancio idrico provinciale» (poligoni e linee), CC BY 4.0.
- Carte del PGUAP sul DMV.
- «Catasto Sorgenti».

---

### 2. Provincia autonoma di Bolzano

### 2.1 «Derivazioni / Ableitungen» (p_bz:Hydrology:WaterDerivations)
- Ente: Provincia autonoma di Bolzano, Agenzia per l'ambiente (Ufficio gestione risorse idriche). Metadato nel geocatalogo https://geonetwork1.civis.bz.it (ultimo dateStamp 2024-06-06). Scheda open data: https://data.civis.bz.it/dataset/derivazioni (anche su dati.gov.it come «derivazioni1»).
- Accesso:
  - **WFS 2.0**: `https://geoservices1.civis.bz.it/geoserver/p_bz-Hydrology/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames=p_bz-Hydrology:WaterDerivations&outputFormat=application/json&srsName=EPSG:4326` (9,6 MB GeoJSON, scaricato in un'unica richiesta);
  - WMS sullo stesso endpoint.
- Licenza: **CC0 1.0** (useLimitation e otherConstraints; licenza «Creative Commons CCZero» anche nella scheda CKAN). Nessuna limitazione d'accesso.
- Aggiornamento: nella scheda indicato come giornaliero (indizio già noto). Nel metadato CSW il campo frequenza è vuoto: **non verificato**.
- **Elementi: 13.317 punti** (numberMatched del WFS): 12.362 prese (P) e 955 restituzioni (R).
- Campi:
  - DER_TYPE (P/R) e DER_TEXT_I (presa da acqua corrente / sotterranea / sorgente, restituzione…);
  - WB_TYPE, WB_CODE e **WB_NAME_I/D (corpo idrico)**;
  - **BASIN_AREA**: area del bacino sotteso, probabilmente in km² (unità non verificata);
  - **DER_USE_I/D (uso)**;
  - PLA_CODE (codice pratica) e DOCUMENT (es. D/771/0);
  - comune, comune catastale e particella;
  - DER_AMOUNT: contro le attese **non è una portata ma la quota in m s.l.m.** L'ho verificato con le mediane per comune: Bolzano 241 m, Curon Venosta 1.880 m.
- Mancano portata, potenza, salto, titolare e stato della concessione. Non ci sono dati personali.
- **Uso idroelettrico filtrabile: sì** (`DER_USE_I = 'idroelettrico'`). Ci sono **1.948 punti (1.043 prese, 905 restituzioni) relativi a 941 pratiche (PLA_CODE)**. A queste si aggiungono 180 punti / 164 pratiche ad uso «forza motrice», che possono essere vecchi impianti meccanici o idroelettrici.
- Copertura: tutte le derivazioni concesse, quindi anche le piccole e le piccolissime. La legge provinciale 2/2015 distingue: piccole ≤ 220 kW, medie fino a 3 MW, grandi > 3 MW. Non ci sono campi per lo stato o la data della concessione: **non verificato** se lo strato contenga anche concessioni scadute.
- Lo strato INSPIRE «ER.RenewableAndWasteResource» di Bolzano (geoservices8, p_bz-Inspire) risulta **vuoto**: il WFS restituisce numberMatched = 0.

---

### 3. Friuli Venezia Giulia

Il Catasto regionale delle utilizzazioni d'acqua è previsto dall'art. 35 della L.R. 11/2015. È gestito con l'applicativo «Idriche» ed è pubblicato su IRDAT a seguito del decreto 2459/AMB del 28/12/2015. **Sono escluse le utenze ad uso acquedottistico.**
Metadati letti dal CSW RNDT (https://geodati.gov.it/RNDT/csw). **Non ho potuto aprire i servizi**, perché i server regionali non erano raggiungibili da qui: campi, numero di elementi e possibilità di filtrare l'idroelettrico sono **non verificati**.

| Strato (id RNDT) | Contenuto | Accesso dichiarato nel metadato | Aggiornamento |
|---|---|---|---|
| **Impianti ad esclusione degli usi acquedottistici** (r_friuve:m5883-cc-i1313; varianti -i9433 WFS e -i9486 WMS) | impianti di derivazione (è il record indicato come «Catasto regionale delle utilizzazioni d'acqua») | download WFS `https://irdat.regione.fvg.it/Distributore/download?idDset=1313&idFmt=383&type=wfs&path=IDROGRAF:IDR_GIS_IMPIANTI`, KML (idFmt=1901/1902); WFS diretto `https://serviziogc.regione.fvg.it/geoserver/IDROGRAF/wfs?version=1.0.0&service=wfs&request=GetFeature&typeName=IDROGRAF:IDR_GIS_IMPIANTI` | mensile (metadato del 2024-06-12) |
| **Prese superficiali ad esclusione degli usi acquedottistici** (r_friuve:m4961-cc-i1309) | punti di presa da acque superficiali | `.../Distributore/download?idDset=1309&idFmt=1901&type=kml&path=IDROGRAF:IDR_GIS_PRESE_SUPERFICIALI` (KML/KMZ; dovrebbe esistere anche il WFS IDROGRAF:IDR_GIS_PRESE_SUPERFICIALI, non verificato) | giornaliero (2024-06-12) |
| **Restituzioni superficiali** (r_friuve:m10845-cc-i11620 WFS, -i11621 WMS, -i11622 dataset) | punti di restituzione | `https://serviziogc.regione.fvg.it/geoserver/IDROGRAF/wfs?version=1.0.0&service=wfs&request=GetFeature&typeName=IDROGRAF:IDR_GIS_RESTITUZIONI_SUPERFICIALI` | continuo/giornaliero (2019-11-14) |
| Rete di adduzione e distribuzione (r_friuve:m5902-cc-i1312) | condotte e canali delle derivazioni | `.../Distributore/download?idDset=1312&idFmt=383&type=wfs&path=IDROGRAF:IDR_GIS_COLLEGAMENTI` | giornaliero |
| Nodi delle derivazioni (r_friuve:m5901-cc-i1311 / -i9484) | nodi dello schema delle derivazioni | `.../path=IDROGRAF:IDR_GIS_NODI` (KML); WMS `serviziogc.../IDRICHE/wms` | mensile |
| Sorgenti captate esclusi usi acquedottistici (r_friuve:m9041-cc-i7501) | sorgenti derivate | `.../path=IDROGRAF:IDR_GIS_SORGENTI_CAPTATE` (WFS/KML) | giornaliero |
| Prese sotterranee (r_friuve:m5882-cc-i9483) | pozzi | servizio WMS/WFS (non aperto) | – |
| Bacini sottesi dalle prese superficiali (r_friuve:m9001-cc-i9705) | bacini sottesi dalle prese | WMS/WFS (non aperto) | edizione 2010 |
| Derivazioni da canali (r_friuve:m7261-cc-i1719), Centrali di pompaggio (m7221-cc-i1718) | opere dei Consorzi di bonifica, uso irriguo | `ASSEGNA_WORKSPACE:DERIVAZIONI_CANALI`, `CENTRALI_POMPAGGIO` | 2008, utilità scarsa per l'idroelettrico |

- Licenza: **ambigua**.
  - Nei metadati RNDT: useLimitation «Non indicato», otherConstraints «Dato pubblico – Nessun vincolo all'accesso pubblico».
  - Su dati.gov.it gli stessi dataset (es. «restituzioni-superficiali», «rete-di-adduzione…») compaiono con **CC BY 4.0**, ma potrebbe essere il valore predefinito applicato quando il metadato RNDT viene convertito per dati.gov.it.
  - Il portale IRDAT dichiara una «licenza standard regionale» (L.R. 7/2014, DGR 2626/2014). Fonti del 2016 la indicano come IODL 2.0.
  - **Da confermare con irdat@regione.fvg.it prima del riuso.**
- Uso idroelettrico: dai metadati non risulta se gli strati contengano l'uso. **Non verificato.** Copertura: piccole e grandi derivazioni, licenze di attingimento e pratiche in istruttoria pubblicabili (dall'abstract).
- Non ho trovato strati FVG specifici per le centrali idroelettriche. Il portale open data www.dati.friuliveneziagiulia.it (Socrata) non dà risultati per «derivazioni» o «idroelettrico».

---

### 4. Veneto

- **Derivazioni / concessioni: nessuno strato aperto trovato.**
  - CSW idt2 (`https://idt2.regione.veneto.it/geoportal/csw`): 0 record per «derivazion», «prelievi» e «centrali».
  - WFS idt2 (`https://idt2-geoserver.regione.veneto.it/geoserver/ows`, 1.075 strati): nessuno strato di derivazioni.
  - dati.veneto.it (CKAN): 0 risultati per «derivazion» e «idroelettric».
  - La pagina regionale «Demanio idrico» offre solo moduli, la circolare sulla DGR 1988/2015 (Direttiva Derivazioni) e lo shapefile dei sottobacini.
  - Le concessioni le rilasciano i Geni civili; per l'idroelettrico nel Bellunese è competente la Provincia di Belluno. Da un rapporto del Servizio Acque (2020) risulta una «mappatura informatica delle derivazioni idroelettriche» **non pubblicata**.
- **Unico strato utile: «Centrale idroelettrica autorizzata. PTRC 2020»** (r_veneto:c1103015338_CentraleIdroAut.shp).
  - Ente: Regione del Veneto, Direzione Pianificazione territoriale. Il dato è stato digitalizzato dai dati di Enel Green Power.
  - Scheda: https://idt2.regione.veneto.it/geoportal/rest/document?id=r_veneto:c1103015338_CentraleIdroAut.shp
  - WFS: `https://idt2-geoserver.regione.veneto.it/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=rv:c1103015338_centraleidroaut&outputFormat=application/json`; c'è anche SHAPE-ZIP.
  - Licenza: **IODL 2.0**.
  - **17 punti**, solo centrali > 10 MW. Campi: impianto, link alla scheda EGP, potenza MW. Data 2020-08-01.
- Per il Veneto non esiste un dato aperto sulle piccole derivazioni. Restano due strade: chiedere i dati alla Regione (Direzione Difesa del Suolo e Geni civili) e alla Provincia di Belluno, oppure verificare se l'Autorità di bacino distrettuale delle Alpi Orientali ha un catasto delle derivazioni usato per il Piano di gestione (**non verificato**).

---

### 5. Tabella riassuntiva

| Ente | Strato | Accesso | Licenza | Idroelettrico filtrabile | N. elementi | Giudizio d'uso per EuGEnio |
|---|---|---|---|---|---|---|
| PA Trento | Derivazioni idriche attive (pdi_derivazioni) | zip SHP/GPKG diretto | CC0 1.0 | **No** (manca l'uso). Si può approssimare con restituzione + salto: circa 316 pratiche con salto > 20 m | 16.231 punti / 13.221 pratiche | **Buono come strato «già derivato»** (tutte le prese, con portate). Per l'idroelettrico serve la stima o una richiesta dell'uso alla PAT |
| PA Trento | Restituzioni di derivazioni attive | zip SHP/GPKG | CC0 1.0 | No (stessi campi) | 971 punti / 741 pratiche | Utile insieme al precedente per individuare i tratti sottesi (presa → restituzione) |
| PA Trento | GDI – Impianti (centrali, prese, restituzioni) | zip SHP/GPKG | CC BY 4.0 | Sì (è tutto idroelettrico) | 290 punti (43 centrali) | **Ottimo** per le grandi derivazioni (> 3 MW) |
| PA Trento | GDI – condotte | zip SHP/GPKG | CC BY 4.0 | Sì | 416 linee | Utile per escludere i tratti già sottesi |
| PA Trento | PUP P017 Centrali idroelettriche | zip SHP | CC BY 4.0 | Sì | 39 centrali (con kW, Q, titolare) | Buono per la potenza delle grandi centrali; dato del 2017 |
| PA Bolzano | Derivazioni (WaterDerivations) | WFS 2.0 / WMS (GeoJSON) | CC0 1.0 | **Sì** (DER_USE_I) | 13.317 punti; **1.948 punti idroelettrici / 941 pratiche** | **Ottimo**: anche le piccole, con corpo idrico e bacino sotteso. Mancano potenza e portata |
| PA Bolzano | INSPIRE ER.RenewableAndWasteResource | WFS | CC0 1.0 | – | 0 (vuoto) | Inutile |
| FVG | Impianti ad esclusione degli usi acquedottistici (Catasto utilizzazioni d'acqua) | WFS IDROGRAF:IDR_GIS_IMPIANTI, KML | «Non indicato» in RNDT; CC BY 4.0 su dati.gov.it; licenza standard regionale | Non verificato | Non verificato | Promettente, piccole e grandi. **Da provare da un'altra rete** e confermare la licenza |
| FVG | Prese superficiali / Restituzioni superficiali / Rete di adduzione | WFS/KML IRDAT | come sopra | Non verificato | Non verificato | Promettente per presa → restituzione; da verificare |
| Veneto | Derivazioni / concessioni | – | – | – | Nessuno strato aperto | **Assente**: serve una richiesta alla Regione / Provincia di Belluno |
| Veneto | Centrale idroelettrica autorizzata PTRC 2020 | WFS / SHAPE-ZIP | IODL 2.0 | Sì | 17 (solo > 10 MW) | Scarso: solo grandi centrali Enel |

### 6. Indicazioni operative
1. **Bolzano**: va integrato subito (WFS, CC0, uso filtrabile). Per i tratti sottesi conviene collegare prese e restituzioni con lo stesso PLA_CODE.
2. **Trento**: usare le GDI (impianti e condotte, CC BY 4.0: attribuzione «Provincia autonoma di Trento») e le derivazioni attive con le restituzioni (CC0). Per isolare l'idroelettrico si può usare la regola «pratica con restituzione e salto > 20 m», dichiarandola come stima, oppure chiedere alla PAT (serv.acquenergia@provincia.tn.it) di aggiungere il campo «uso» allo strato open data.
3. **FVG**: ripetere il download del WFS `IDROGRAF:IDR_GIS_IMPIANTI` e `IDR_GIS_PRESE_SUPERFICIALI` dal server (la rete di questo ambiente non li raggiungeva). Poi controllare se c'è un campo uso e chiarire la licenza con irdat@regione.fvg.it.
4. **Veneto**: nessun dato aperto sulle derivazioni. Serve una richiesta di accesso civico o di open data alla Regione (Difesa del Suolo) e alla Provincia di Belluno (Servizio Acque).

---

### Strati GIS regionali su derivazioni e impianti idroelettrici: Emilia-Romagna, Toscana, Marche, Umbria, Lazio

Ricerca del 19/12/2026 per la pagina «Opportunità idroelettriche» di EuGEnio.
Verifiche fatte interrogando direttamente i servizi (ArcGIS REST `?f=json`, `query`, API CKAN, API GeoNode, ricerca nel catalogo RNDT con `geodati.gov.it/geoportal-catalog/opensearch` e lettura dei metadati XML) e scaricando i file, quando possibile.
«Non verificato» = non sono riuscito a confermarlo con una risposta del servizio o con una pagina ufficiale.

Note di metodo
- Il portale INSPIRE (`inspire-geoportal.ec.europa.eu`) oggi reindirizza a data.europa.eu e dalla rete di lavoro non risponde. Per questo i metadati sono stati letti dal **catalogo nazionale RNDT** (`geodati.gov.it`), che contiene gli stessi record regionali (`arpa:…`, `r_emiro:…`, `r_toscan:…`, `r_lazio:…`).
- Dalla rete di lavoro non erano raggiungibili `dati.regione.umbria.it`, `dati.regione.marche.it`, `siat.regione.umbria.it` e `wms.cartografia.marche.it` (connessione rifiutata). Per Marche e Umbria la ricerca si basa quindi su RNDT, dati.gov.it, ricerche web e il server ArcGIS di `map.regione.marche.it`.

---

### 1. Emilia-Romagna (priorità massima)

### 1.1 Arpae – «Impianti Energia – Impianti idroelettrici» (impianti, condotte, derivazioni) — **TROVATO, FUNZIONA, OPEN**

È l'erede del vecchio dataset `arpa_ene_impianti_idroelettrici` («aggiornamento 2020»). Non c'è più su dati.arpae.it (oggi piattaforma Huwise, senza dataset idroelettrici) né su minERva/catalogCTA: la ricerca CKAN `package_search?q=idroelettrici` dà 0 risultati, e `package_show` della vecchia scheda dà 404. Il dato però **è vivo e servito dall'ArcGIS REST di Arpae**, ed è catalogato in RNDT in tre schede del 2024.

- **Ente**: Arpae Emilia-Romagna (Osservatorio Energia e Servizio Gestione Demanio idrico; il metadato rimanda a `arpae.it/it/sedi-e-contatti/servizio-gestione-demanio-idrico`).
- **Servizio**: `https://servizi-gis.arpae.it/server/rest/services/Geoportal/ENERGIAImpianti/MapServer` (ArcGIS 10.91, capacità `Map,Query,Data`, maxRecordCount 1000, SR nativo EPSG:25832; `outSR=4326` e `f=geojson` funzionano).
  - layer 5 «Impianti idroelettrici» (gruppo)
  - **layer 6 «Impianti»** (punti) → **240 elementi**
  - **layer 7 «Condotte»** (linee) → **254 elementi**
  - **layer 8 «Derivazioni»** (punti di presa) → **281 elementi**
  - Gli altri layer dello stesso servizio sono bioenergie, fossili, eolico, geotermia, termovalorizzatori e idrocarburi.
- **Schede RNDT** (metadati XML letti):
  - `arpa:2024-09-02T101802` «Impianti Energia – Impianti idroelettrici»: «Localizzazione puntuale degli impianti ad uso idroelettrico della regione Emilia-Romagna». https://geodati.gov.it/geoportal-catalog/rest/metadata/item/arpa%3A2024-09-02T101802/html
  - `arpa:2024-09-02T123902` «… – Condotte»
  - `arpa:2024-09-02T152040` «… – Derivazioni»: «Localizzazione puntuale delle derivazioni d'acqua ad uso idroelettrico». https://geodati.gov.it/geoportal-catalog/rest/metadata/item/arpa%3A2024-09-02T152040/html
  - Scheda madre `arpa:2025-10-17T115538` «Impianti Energia».
  - Date: creazione 31/12/2020, pubblicazione 22/08/2024, dateStamp 17/10/2025, frequenza di aggiornamento «Continua». Lineage: georeferenziazione su ortofoto AGEA 1:5.000.
- **Licenza**: **CC BY 4.0** («CC BY 4.0 (Creative Commons – Attribuzione)»). Vincoli di accesso: «Nessuna limitazione all'accesso pubblico» e «Dato pubblico (cfr. art. 1 CAD)». Il servizio REST non riporta licenza (`copyrightText` e `licenseInfo` vuoti), quindi va citato il metadato RNDT.
- **Campi del layer 6 «Impianti»**: TIPO, COD_OE, **ID_GSE** (valorizzato in 217 casi su 240, utile per collegarsi al GSE), SISTEB (codice pratica della concessione), IMPIANTO, TITOLARE, LOCALITA, COMUNE, PROVINCIA, SIGLA, COD_COM, **STATO**, **ANNO**, **P_NOM** (potenza nominale di concessione, kW), **H_NOM** (salto, m), **Q_MED** e **Q_MAX** (m³/s), **P_INST** (potenza installata, kW), QUOTA (m s.l.m.), **PRODUCIB** (kWh/anno), **CORSI_ACQU**, **BACINO**, **TIPOL** (codici L/P/S/D/C, legenda non pubblicata), NOTE, LONG/LAT WGS84 e X/Y UTM32.
  - Completezza: salto, Q media, producibilità e anno valorizzati in 240 casi su 240; coordinate in 238 su 240; P_INST mancante in 25 casi.
  - STATO: circa 235 «attivo» (scritto in vari modi), 4 in costruzione o assentiti e non costruiti.
  - **Copertura piccoli impianti**:
    - P_NOM < 50 kW: **79**; 50–100 kW: 37; 100–1000 kW: 100; 1–10 MW: 22; > 10 MW: 1; 1 senza valore.
    - **216 impianti su 240 sotto 1 MW nominale.**
    - Per P_INST: < 50 kW 67, 50–100 kW 28, 100–1000 kW 77, 1–10 MW 35, > 10 MW 8.
  - Totali: P_INST circa 665 MW, P_NOM circa 163 MW, producibilità circa 1.422 GWh/anno.
  - Anni: dal 1900 al 2025 (un valore anomalo «6»); la maggior parte tra il 2005 e il 2019.
  - Province: MO 54, PR 51, FC 36, BO 35, RE 24, PC 16, RN 12, RA 10, FE 1, più 1 con sigla «DT».
- **Campi del layer 8 «Derivazioni»**: NOME, LOCALITA, COMUNE (codice ISTAT), SIGLA, **CIS** (codice del corpo idrico del Piano di gestione, es. `IT081301010000001_2ER`, valorizzato in 280 casi su 281), BACINO, PROC (codice pratica, che si collega a SISTEB del layer 6: **202 pratiche in comune**), **STATO** (279 ASSENTITA, 2 IN ISTRUTTORIA), PROVVEDIM (testo degli atti) e **SCADENZA** (data, dal 2005 al 2046).
  - Il dato è aggiornato di recente: i provvedimenti citati arrivano al 2026 (76 citazioni del 2026 e 22 del 2025).
  - Comprende anche 4 punti con sigla MC, cioè interregionali.
- **Campi del layer 7 «Condotte»**: NOME, PROC, STATO (251 ASSENTITA, 3 IN ISTRUTTORIA). Con le condotte si ricostruisce il **tratto sotteso** tra presa e restituzione.
- **Limiti**:
  - Contiene solo le concessioni a uso idroelettrico gestite dal demanio regionale (240 impianti contro i 225 censiti da Terna: copertura di fatto completa).
  - Il campo TITOLARE contiene in circa 35 casi nomi che sembrano persone fisiche. Per la pubblicazione su EuGEnio conviene **non mostrare il titolare** (minimizzazione GDPR) e tenere solo i dati tecnici.
  - I valori testuali (TIPO, STATO, PROVINCIA) vanno normalizzati.
  - Non c'è un file da scaricare: si legge via REST con `query` (meno di 1000 elementi, quindi basta una sola chiamata per layer).
- **Query pronte**:
  - `…/MapServer/6/query?where=1%3D1&outFields=*&outSR=4326&f=geojson`
  - `…/MapServer/8/query?where=1%3D1&outFields=*&outSR=4326&f=geojson`
  - `…/MapServer/7/query?where=1%3D1&outFields=*&outSR=4326&f=geojson`
- **Giudizio**: **è lo strato chiave**. Copre tutti gli impianti ER, anche i micro (79 sotto 50 kW), con potenza, salto, portata, producibilità, corso d'acqua, presa e condotta. Sostituisce JRC, GEM e OSM per l'ER: si passa dal 24 % a circa il 100 % di copertura. Licenza CC BY 4.0 compatibile con EuGEnio (attribuzione «Arpae Emilia-Romagna»).

### 1.2 Concessioni del demanio idrico (tutti gli usi, SISTEB → Genioweb)
- Il catasto completo delle concessioni (tutti gli usi, pratiche SISTEB, dal 2022 migrato su **Genioweb 2.0**) è gestito da Arpae (Area Demanio Idrico / SAC). **Non è stato trovato nessuno strato pubblico** con le derivazioni di tutti gli usi.
- Sul server ArcGIS di Arpae ci sono `CatastoTerreni/BASECatasto_demanio` (Demanio idrico regionale, consortile, marittimo e particelle): sono **aree demaniali, non prese**.
- I singoli atti (determine DET-AMB con codice pratica, es. BOPPA0898 idroelettrico sul Reno a Vergato) sono pubblici su `apps.arpae.it/documento/…`, ma non come dato strutturato.
- RNDT `r_emiro:2010-12-13T151548` «Demanio idrico» (Regione ER, Servizio Geologico): serve alla «gestione delle concessioni sulle aree del demanio idrico», cioè aree e non prese. Aggiornamento «Not planned». Licenza non verificata.
- **Giudizio**: per l'idroelettrico non serve, perché basta 1.1. Per gli altri usi (irriguo, potabile) servirebbe una richiesta ad Arpae.

### 1.3 Altri strati ER utili collegati (segnalati, non approfonditi)
- RNDT `arpa:2014-02-11T125000` **«Briglie, soglie e traverse del reticolo idrografico naturale tipizzato»** (Arpae). Interessa EuGEnio perché i salti esistenti sono siti candidati per il mini-idro. Servizio e licenza non verificati.
- DBTR «Diga» (`r_emiro:2017-11-24T130648`).
- Corpi idrici PdG 2021 (Arpae `ACQUESuperficiali/MapServer` layer 18): servono per collegare il campo CIS delle derivazioni.
- catalogCTA (minERva) è ancora attivo come API CKAN (`datacatalog.regione.emilia-romagna.it/catalogCTA/api/3/action/…`, 605 dataset). Contiene «Energia – Impianti geotermici 2022» (CC BY 4.0) ma **nessun dataset idroelettrico**.

---

### 2. Toscana

### 2.1 Regione Toscana – BDSRI «Banca dati Sottosuolo e Risorsa Idrica»
- **Schede**: https://www.regione.toscana.it/-/banche-dati-sottosuolo e RNDT `r_toscan:a04fc55d-0bca-4608-af52-c2613932971d`.
- **Download**: `https://www502.regione.toscana.it/geoscopio/download/geologia/bd_sri/bdsri.zip` (26 MB, SpatiaLite `bdsri.sqlite` più progetto QGIS; versione del 20/11/2020).
- **Licenza**: **CC BY 4.0** (PDF `licenza_ccby_40.pdf` dentro lo zip, Regione Toscana – SITA).
- **Contenuto** (verificato aprendo il database):
  - 201.965 punti, quasi tutti pozzi (193.057).
  - Codici utili per i tipi di punto: «Derivazione» (cpt 8) 1.408, «Attingimenti» (7) 1.793, «Captazione superficiale non definita» (10) 1.479.
  - Attributi in tabella chiave-valore (`bdsri_tab_val`), tra cui:
    - uso: USO, US2, US3 (manca un codice idroelettrico; gli usi sono domestico, irriguo, industriale ecc.);
    - **TID «Tipologia idroelettrica»**: 46 «Centrale idroelettrica» e 10 «Mulino»;
    - SAL salto (116 valori), PME potenza nominale (54), KWC kW medi in concessione (38), QCO portata concessa (11.628), DMV (14).
  - Date dei dati: dal 2007 al 2010.
- **Limiti**:
  - I 56 punti con tipologia idroelettrica sono **tutti in provincia di Massa-Carrara**: le altre ex Province non hanno compilato il campo.
  - Il dato è fermo al 2010.
  - Le derivazioni superficiali non distinguono l'uso idroelettrico fuori da MS.
- **Giudizio**: **marginale**. Si può usare solo come strato «derivazioni superficiali esistenti» (circa 4.700 punti di presa superficiale e attingimenti, di qualunque uso) per segnalare tratti già sfruttati, più 46 centrali in Lunigiana. Licenza ok.

### 2.2 Catasto concessioni (SIDIT, Genio Civile)
- Le pratiche di concessione sono gestite nel sistema **SIDIT** (citato negli avvisi «Avvisi istruttoria risorse idriche», https://www.regione.toscana.it/it/-/avvisi-istruttoria-risorse-idriche). **Non c'è nessuno strato pubblico**.
- Il catalogo GeoNetwork regionale (`www502.regione.toscana.it/geonetwork`, CSW) cercato con «derivazion» restituisce solo la BDSRI; con «idroelettric» restituisce 0 risultati.
- dati.toscana.it (CKAN): 0 dataset idroelettrici o di concessioni.
- **Giudizio**: non disponibile. Servirebbe una richiesta ai Geni Civili o alla Direzione Difesa del suolo.

### 2.3 Altro
- ARPAT (RNDT `ARPAT:…`): nessuno strato sulle derivazioni o sull'idroelettrico; ci sono solo centrali geotermiche e impianti a biocombustibile.
- Alcuni Piani strutturali comunali (Bagno a Ripoli, Sesto Fiorentino, Grosseto) hanno strati «captazioni idriche», solo idropotabili: non utili.

---

### 3. Marche

- **Catasto derivazioni SIAR-DAP**: è il catasto regionale delle derivazioni, citato nelle relazioni del Piano di Bilancio Idrico 2022 e 2025 («Nicola Coppari (catasto derivazioni SIAR-DAP)»), https://www.regione.marche.it/portals/0/Ambiente/TDA/BI/Anno25/2_Relazione%20Piano%20Bilancio%20idrico_2025_V1-1.pdf. È un **sistema gestionale interno**: **non è stato trovato nessuno strato pubblico** (WMS, WFS o download).
- Server ArcGIS `https://map.regione.marche.it/arcgis/rest/services` (47 MapServer verificati): **nessun servizio** su derivazioni, energia o idroelettrico (contiene catasto, REM, BUL, sisma, caccia…).
- RNDT e dati.gov.it: nessun dataset su derivazioni o centrali per `r_marche`.
- I documenti del PTA (Sezione A.2.2 «Derivazioni idriche nella Regione Marche») e del Bilancio idrico contengono elenchi e mappe in PDF, non dati GIS.
- **Giudizio**: non disponibile come open data. Per l'idroelettrico marchigiano restano le fonti nazionali o una richiesta formale alla Direzione Ambiente e risorse idriche (PEC regione.marche.acquasuolocosta@emarche.it).

### 4. Umbria

- Non è stato trovato nessuno strato pubblico di derivazioni o centrali.
  - La Regione pubblica solo i moduli per le concessioni (Scheda D «uso idroelettrico») e gli atti sulle grandi derivazioni: 9 grandi impianti, circa 251,5 MW di potenza di concessione (relazione alla L.R. 1/2023).
  - Il nuovo WebGIS `siat.regione.umbria.it/webgisimpfer` riguarda **aree idonee e di accelerazione FER**, non gli impianti esistenti. Il contenuto non è verificato perché il sito non era raggiungibile dalla rete di lavoro.
- RNDT e dati.gov.it: nessun dataset su derivazioni o idroelettrico per `r_umbria`.
- **Giudizio**: non disponibile. Eventualmente si può chiedere alla Regione (Servizio Risorse idriche), che ha l'elenco delle concessioni.

### 5. Lazio

### 5.1 «Concessioni grandi derivazioni d'acqua» (dati.lazio.it)
- Schede: https://dati.lazio.it/dataset/concessioni-grandi-derivazioni-d-acqua-dell-area-concessioni (risorsa `d006e38e-…`, 105 righe) e `…-della-direzione-regionale` (risorsa `aca34ba8-…`, 106 righe, monitoraggio 2018).
- **Licenza**: **CC BY 4.0** (`cc-by4`). Ultima modifica dei metadati: 23/09/2020.
- **Accesso**: i link di download CSV e XLS danno **errore 500**. I dati si leggono solo via API `datastore_search` (verificato).
- **Campi**: PROVINCIA, INTESTATARIO, RIFERIMENTO (descrizione testuale della presa, es. «Fiume Melfa … a servizio della centrale Grotta Campanaro»), USO.
- Uso idroelettrico: 18 righe «IDROELETTRICO» più 2 miste, quindi **circa 20 grandi derivazioni idroelettriche**.
- **Limiti**: **nessuna coordinata**, nessuna potenza né portata, solo grandi derivazioni, dati fermi al 2018–2020.
- **Giudizio**: utile solo come controllo incrociato dei nomi dei grandi impianti, non come strato GIS.

### 5.2 SICONDIR – Catasto regionale delle derivazioni
- https://regione.lazio.it/cittadini/lavori-pubblici-infrastrutture/derivazioni-idriche-canoni-demaniali/sicondir. È un sistema gestionale con accesso SPID/CIE riservato a concessionari e professionisti, e la pagina lo indica come «temporaneamente interrotto». **Non c'è un webGIS pubblico** e non ci sono open data.
- Geoportale regionale (GeoNode, `geoportale.regione.lazio.it`, API `api/v2/resources`): con «deriv» e «idroel» dà **0 layer**. Ci sono solo «Concessioni acque termali e minerali VT» e «Geotermia – Concessioni e permessi».
- Su dati.lazio.it ci sono anche «Concessioni fluviali e lacuali» e «Concessioni del demanio fluviale e lacuale» (CC BY 4.0): riguardano l'occupazione del demanio, non i prelievi. Non approfonditi.
- **Giudizio**: non disponibile come strato.

### 6. Livello di distretto (riguarda Toscana, Marche, Umbria e Lazio)
- AdB distrettuale **Appennino Centrale** (Lazio, Umbria, Marche meridionali, Abruzzo): le Regioni le trasmettono le basi dati delle derivazioni per la «Direttiva derivazioni» (delibera CIP 3/2017), con aggiornamento triennale. **Nessun servizio pubblico trovato.** Un documento della Regione Abruzzo conferma che il database ReSTART del distretto non contiene restituzioni né tratti sottesi idroelettrici.
- AdB distrettuale **Appennino Settentrionale** (Toscana, Marche settentrionali, Liguria): pubblica bollettini sugli utilizzi idrici. **Nessuno strato pubblico delle derivazioni trovato.**
- Per confronto: Liguria (`geoservizi.regione.liguria.it/geoserver/M1916`, WMS e WFS), Piemonte (SIRI), Friuli Venezia Giulia (IRDAT), P.A. Trento e P.A. Bolzano pubblicano le derivazioni come WFS open. Nessuna delle cinque regioni richieste lo fa, **tranne l'Emilia-Romagna per l'uso idroelettrico**.

---

### Tabella riassuntiva

| Regione | Strato | Accesso | Licenza | Idroelettrico filtrabile | N. elementi | Giudizio d'uso per EuGEnio |
|---|---|---|---|---|---|---|
| Emilia-Romagna | Arpae «Impianti idroelettrici – Impianti» (ENERGIAImpianti layer 6) | ArcGIS REST pubblico, query e GeoJSON | CC BY 4.0 (RNDT `arpa:2024-09-02T101802`) | Sì (contiene solo idroelettrico) | 240 (79 < 50 kW, 216 < 1 MW) | **Da usare subito**: sostituisce JRC, GEM e OSM per l'ER; ha P, salto, Q, producibilità e ID_GSE; nascondere TITOLARE |
| Emilia-Romagna | Arpae «… – Derivazioni» (layer 8) | ArcGIS REST pubblico | CC BY 4.0 (RNDT `arpa:2024-09-02T152040`) | Sì | 281 (279 assentite, 2 in istruttoria) | **Da usare**: punti di presa con codice CIS e scadenza; aggiornato al 2026 |
| Emilia-Romagna | Arpae «… – Condotte» (layer 7) | ArcGIS REST pubblico | CC BY 4.0 (RNDT `arpa:2024-09-02T123902`, licenza della serie, scheda non letta) | Sì | 254 | **Da usare** per ricostruire i tratti sottesi |
| Emilia-Romagna | Catasto concessioni demanio idrico (SISTEB/Genioweb, tutti gli usi) | Non pubblico (solo atti singoli su apps.arpae.it) | – | – | – | Non disponibile; inutile per l'idroelettrico grazie ai layer 6–8 |
| Emilia-Romagna | Arpae «Briglie, soglie e traverse» | RNDT `arpa:2014-02-11T125000`; servizio non verificato | non verificata | No (opere trasversali) | non verificato | Da approfondire: salti esistenti come siti candidati |
| Toscana | BDSRI (Banca dati sottosuolo e risorsa idrica) | Download SpatiaLite (zip) | CC BY 4.0 | Solo in prov. MS (campo TID) | 201.965 punti; circa 4.700 prese superficiali o attingimenti; 56 idroelettrici (46 centrali, 10 mulini) | Marginale: segnala prelievi esistenti, quasi nulla sull'idroelettrico; dati 2007–2010 |
| Toscana | SIDIT (concessioni del Genio Civile) | Non pubblico | – | – | – | Non disponibile |
| Marche | Catasto derivazioni SIAR-DAP | Non pubblico | – | – | – | Non disponibile; richiesta formale |
| Umbria | Concessioni di derivazione | Non pubblico | – | – | (9 grandi idroelettriche, circa 251,5 MW, da documenti) | Non disponibile |
| Lazio | «Concessioni grandi derivazioni d'acqua» (dati.lazio.it) | Solo CKAN datastore API (download in errore 500) | CC BY 4.0 | Sì (campo USO) | 105–106 righe, circa 20 idroelettriche | Solo controllo incrociato: niente coordinate né potenza |
| Lazio | SICONDIR (catasto regionale derivazioni) | Riservato (SPID), sospeso | – | – | – | Non disponibile |

---

### Derivazioni idriche e impianti idroelettrici: strati GIS aperti di Sud e Isole

Ricerca del 19/12/2026 per la pagina «Opportunità idroelettriche» di EuGEnio.
Regioni: Abruzzo, Molise, Campania, Puglia, Basilicata, Calabria, Sicilia, Sardegna.

**Come ho cercato.** Ho interrogato direttamente le fonti:
- RNDT (CSW `https://geodati.gov.it/RNDT/csw`), con molte parole chiave: derivazion*, idroelettric*, concession*, prelievi, captazion*, dighe, invasi, centrali, FER, «acqua pubblica»;
- dati.gov.it (API CKAN `package_search` e `package_show`), anche filtrato per ente titolare;
- i CKAN regionali raggiungibili (Calabria, Puglia);
- i servizi dei geoportali: GeoServer WFS di Basilicata e Sardegna, ArcGIS REST di Puglia, Sardegna SIRA e Sicilia SITR;
- ricerche web mirate.

Ho letto i dati scaricandoli (GeoJSON, WFS GetFeature, ArcGIS `query`) e ho contato gli elementi. Il geoportale INSPIRE dell'UE non è raggiungibile da qui (errore 502 del proxy). Però i record italiani dell'INSPIRE vengono dall'RNDT, quindi la ricerca RNDT li copre.

«Non verificato» vuol dire che il dato non è stato confermato leggendo la fonte.

---

### Abruzzo

**Non ho trovato nessuno strato aperto** di derivazioni o di impianti idroelettrici.
- **RNDT:** i record `r_abruzz` sono quasi solo servizi WMS del 2012 (ortofoto, CTR, carte tematiche). Nessuno riguarda le derivazioni.
- **dati.gov.it:** 0 risultati per l'ente «Regione Abruzzo» con le parole impianti, dighe, derivazioni, energia e acque.
- **opendata.regione.abruzzo.it:** l'API CKAN non risponde (non è JSON).
- **Cosa esiste ma non è pubblicato:**
  - il catasto delle utenze sta in **Genioweb**, il gestionale del Demanio idrico (DPC017), ed è interno;
  - il DB del progetto **ReSTART** sui prelievi è georeferenziato. Il piano di lavoro FSC «Azione A 2.1» dice però che *il DB non contiene i punti di restituzione e i tratti sottesi delle derivazioni idroelettriche*. Il censimento è in corso e non è pubblicato. Fonte: [piano di lavoro](https://regione.abruzzo.it/system/files/bandi-di-gara-e-contratti/delibere-contrarre/all2-azione-2-1-piano-di-lavoro-di-dettaglio-def.pdf);
  - il catasto degli sbarramenti è stato istituito con la DGR 719/2023, con accesso regolato. Non ho trovato un servizio pubblico.
- **Unica fonte pubblica utile:** PDF con l'elenco delle **grandi derivazioni idroelettriche scadute** (L.R. 9/2022, DGR 505/2023 e DGR 899/2023). Contengono codice univoco (es. AQ/D/1501, CH/D/42, PE/D/92), nome della centrale, corso d'acqua e portata concedibile, ma **non le coordinate**. Le schede dell'Allegato B della DGR 505/2023 riportano i comuni di presa e di restituzione. Fonte: [allegato portate concedibili](https://bura.regione.abruzzo.it/sites/bura.regione.abruzzo.it/files/bollettini/2024-01-23/all-2-portate-concedibili-lr-9.pdf), verificato. Licenza: atto pubblico (BURA), senza licenza open esplicita.
- **Giudizio:** inutilizzabile come strato GIS. Si può solo controllare a mano le poche grandi derivazioni.

### Molise

**Non ho trovato niente, e i server regionali non sono raggiungibili da qui.** `www.regione.molise.it`, `servizi.geo.regione.molise.it` e `geoportale.regione.molise.it` chiudono la connessione TLS (connection reset).
- **RNDT:** ci sono solo servizi WMS del 2012. Il più vicino al tema è «Servizio WMS – Acque superficiali» (`r_molise:00006:20120412:094415`), che però mostra il **solo reticolo idrografico** da CTR 1:5.000. Esiste anche «Acque interne marine» (pozzi, sorgenti, bacini, linea di costa). Nessuno dei due riguarda le derivazioni. Le schede dicono «Nessuna limitazione d'uso». Endpoint: `http://servizi.geo.regione.molise.it/arcgis/services/.../wmsserver` (non verificato perché irraggiungibile).
- **dati.gov.it:** 0 risultati per «Regione Molise».
- **Web:** nessun elenco pubblico di concessioni idroelettriche.
- **Giudizio:** niente da usare. Si può riprovare da un'altra rete, ma i metadati RNDT non annunciano strati sulle derivazioni.

### Campania

**Non ho trovato nessuno strato aperto, e il SIT regionale non è raggiungibile.**
- **SIT regionale:** `sit2.regione.campania.it` (geoportale, geoserver, catalogo) non risponde. WebFetch dà «robots.txt unreachable».
- **Open data:** `dati.regione.campania.it` rimanda a una pagina di manutenzione («manutenzioneopendata»).
- **dati.gov.it:** per «Regione Campania» ci sono in tema solo «Elenco Istanze Eolico» e i distributori di carburante. Nessun dataset su derivazioni, dighe o idroelettrico.
- **RNDT:** i record `r_campan` presenti non riguardano il tema.
- **Copie del catalogo SIT:** il catalogo GeoNetwork FEAMP (Stazione Zoologica) ripropone alcuni metadati del SIT con licenza «SIT Campania data policy». Riguardano laghi e idrografia, non le derivazioni.
- **Giudizio:** niente da usare. Le concessioni le gestiscono gli uffici del Genio civile e non sono pubblicate come strato.

### Puglia

**C'è un'anagrafe FER, ma non comprende l'idroelettrico (verificato).**

**1. Censimento degli Impianti – FER (DGR 2122/2012)**
- Ente: Regione Puglia / InnovaPuglia.
- Scheda RNDT: `r_puglia:f7189d9b-d639-4594-9b15-8ad06eb14435`. Su dati.gov.it la licenza è **CC BY 4.0**; nell'RNDT è «Dato pubblico, nessuna limitazione».
- Servizi: ArcGIS REST `https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/ImpiantiFERDGR2122/MapServer`, più i servizi `ImpiantiFER` e `ImpiantiFERNotDGR2122`.
- Contenuto: ho letto l'elenco degli strati. Ci sono **solo BIOMASSE, EOLICO e FOTOVOLTAICO**, divisi in AU telematica, AU pre-telematica, DIA e permessi di costruire. **Nessuno strato idroelettrico.**

**2. Altre fonti controllate**
- Il servizio `Operationals/PTA` contiene vincoli sugli acquiferi e nessun prelievo.
- Su dati.puglia.it la ricerca dà 0 risultati per idroelettrico, derivazioni e dighe. Ci sono solo le concessioni di acque minerali e termali e le «Richieste di connessione FER», che sono dati Terna senza geometria.

**Giudizio:** niente di utile per l'idroelettrico. Va detto che in Puglia l'idroelettrico è marginale.

### Basilicata (RSDI): la fonte migliore del Sud

Servizio: `https://rsdi.regione.basilicata.it/rbgeoserver2016/ows` (WFS 1.0/1.1/2.0 in https, GetFeature anche in `application/json` e `SHAPE-ZIP`). La GetCapabilities elenca 554 strati; dichiara Fees «NONE» e AccessConstraints «NONE».

**Licenza:** le schede RSDI che ho letto, per altri strati (es. Rete Natura 2000 e DBGT), riportano **IODL 2.0**. I tre strati qui sotto **non hanno una scheda di metadati** nel catalogo RSDI (`/geonetwork/srv/ita/csw`, ricerca senza risultati) né nell'RNDT. La loro licenza è quindi **non verificata**: va chiesta o confermata alla Regione.

**1. `pprb:impianti_idroelettrici`: «Impianti idroelettrici in esercizio e in corso di autorizzazione»**
- Origine: strato del Piano Paesaggistico Regionale. Abstract: «Layer pubblicato nell'ambito del Piano Paesaggistico della Regione Basilicata».
- Elementi: **160 punti** (MultiPoint, EPSG:25833), circa 92 impianti.
  - Stato: 36 «IN ESERCIZIO» (18 prese e 18 restituzioni) e 124 «IN ISTRUTTORIA».
- Campi: `cod_r` (es. Idro_E001p), `corpo_idri` (es. Fiume Noce 28, Sinni 11, Ficocchia/Guana 8, Melandro 6, Racanello 6), `stato`, `tipologia` (presa, centrale-restituzione, salto concentrato, su condotta), `x`, `y`, `simbolo`.
- Mancano potenza, portata e salto.
- Data: non indicata (non verificata).

**2. `energia:impianti_presa`: «Opere di presa degli impianti idroelettrici»**
- Origine: accordo Regione–UNIBAS sullo studio del potenziale da pico, micro e mini idroelettrico.
- Elementi: **54 punti**, tutti con uso idroelettrico.
- Campi molto ricchi:
  - pratica, società, data di presentazione (2011–2015), comune;
  - `qmed_mc_s_`, `qmax`, `qmin`, `dmv`, periodo stagionale, volume concesso;
  - `potenza_no` (potenza nominale, kW), `salto_nett`, `tipo_di_tu` (Pelton, Francis, Kaplan, Banki), `n_turbine`, `producibil`;
  - stato del procedimento, numero e data della concessione, numero e data dell'AU.
- Limiti: molti campi valgono 0 o null; testi con codifica rovinata («nÃƒÂ¸»); il campo `stato` è libero. Lo strato fotografa le istanze del 2011–2015, non le concessioni attuali.

**3. `energia:briglie` (75 punti) e `energia:bacini`**
- Sono briglie dei fiumi Agri, Basento, Bradano, Cavone, Sinni e Noce con area drenata, volume, producibilità annua e `p_teor_kw`.
- Indicano un **potenziale**, non impianti esistenti. Servono per confrontare i risultati di EuGEnio.

**4. Altri strati**
- `dbgt_0205:diga_diga_sup`: dighe del DBGT, 67 poligoni senza attributi d'uso.
- `idrografia:invasi`: 62 poligoni, con nome.
- Gli strati DBGT riportano IODL 2.0 su dati.gov.it.
- Utili solo come contesto.

**Giudizio:** **da usare subito.** Lo strato 1 serve a marcare prese e restituzioni esistenti o in istruttoria. Lo strato 2 aggiunge potenza, salto e portata per circa 54 istanze. Prima di ripubblicare i dati serve la conferma della licenza.

### Calabria

**1. «Derivazioni Superficiali» (Regione Calabria): verificato**
- Scheda: <https://dati.regione.calabria.it/catalogo/derivazioni-superficiali>, ripresa su dati.gov.it (`derivazioni-superficiali`).
- Accesso: GeoJSON `https://dati.regione.calabria.it/opendata/dataset/aa983880-68be-4c0e-bdb7-2644dbb8d1c1/resource/a4fcf2ec-e2ba-42a4-a0e5-2b87818c43e0/download/derivazioni_superficiali.geojson`, più SHP, DBF e ZIP.
- **Licenza:** il CKAN regionale indica **CC-BY-4.0**; dati.gov.it indica «Pubblico Dominio» (A1_PublicDomain). Le due schede non coincidono. Per prudenza conviene attribuire la fonte (CC BY 4.0).
- Elementi: **121 punti** (CRS84).
  - **37 a uso idroelettrico**, cioè 23 concessioni distinte.
  - Gli altri: 78 irrigui, 2 forza motrice, 2 ittici, 1 industriale, 1 misto.
  - Tipo di punto: opera di presa, restituzione, coclea, superficiale.
- Campi: `INTESTAZIO` (titolare, a volte persona fisica), `CONCESSION` (decreto e data), `DISCIPLINA`, `COMUNE`, `TIPO`, `QUOTA` (m s.l.m., da cui si ricava il salto presa–restituzione), `FOGLIO`/`PARTICELLA`, `USO`, `PORTATA_CO` (probabilmente l/s: non verificato), `POTENZA` (kW, testo con virgola o punto decimale), `VOLUME_CON`, `ID`.
- Copertura: **parziale**. Ci sono soprattutto le pratiche di Catanzaro (CZ), poi Crotone (KR), Cosenza (CS) e Vibo (VV). Mancano Reggio Calabria e le concessioni storiche. I decreti vanno dal 2002 al 2020.
- Data: dato modificato il 04/12/2023; aggiornamento dichiarato annuale.
- Esempi di potenza: 38,56 kW, 49,45 kW, 55,93 kW, 98,59 kW, 134 kW, 999 kW, 2.327 kW.

**2. «Impianti da Fonti Rinnovabili sul Territorio Regionale» (CC-BY-4.0)**
- CSV: `.../a822e65c-7deb-4c21-b261-e351be84bd08/resource/61e4d1d6-b7d9-40a3-8e8d-400a5f8bcfd4/download/impianti_da_fonti_rinnovabili2017_2023.csv`.
- 56 righe, **26 idroelettriche**: istanze di Autorizzazione Unica 2017–2023 con potenza (MW), comune, stato del procedimento e decreto. **Senza coordinate.**
- Una versione precedente (2017–2021, 35 righe, 19 idroelettriche) è nel dataset `impianti-di-produzione-energia-da-fonti-rinnovabili`.

**3. Altri dataset**
- «Sorgenti Acque Pubbliche» e «Pozzi Acque Pubbliche» (Regione Calabria, Pubblico Dominio su dati.gov.it): non riguardano l'idroelettrico.
- Il geoportale `geoportale.regione.calabria.it` non espone un GeoServer pubblico (`/geoserver/ows` restituisce una pagina Drupal). Nell'RNDT non ci sono strati Calabria sulle derivazioni.

**Giudizio:** **da usare**, perché aggiunge presa e restituzione con potenza e quota a una ventina di piccoli impianti, quasi tutti sotto 1 MW. È incompleto. Va mostrato senza il nome del titolare quando è una persona fisica.

### Sicilia

**Non ho trovato nessuno strato aperto** di derivazioni o di impianti idroelettrici.
- **SITR (`map.sitr.regione.sicilia.it/gis/rest/services`):** ci sono le cartelle tematismi, pai, rischio_alluvione, piani_paesaggistici, ctr e altre. Ho elencato i servizi: nessuno riguarda derivazioni, concessioni, centrali o dighe. L'unico strato energetico è `tematismi/TERNA_Elettrodotto_CHG_CIM`.
- **Catasto delle derivazioni:** lo tiene l'**Autorità di Bacino del Distretto Idrografico della Sicilia** con il software «idrocap», che **non è pubblico**. A dicembre 2025 l'Autorità ha aperto una consultazione di mercato per un nuovo sistema (SIPS) che dovrebbe completare il catasto. Esiste anche una «banca dati autorizzazioni uniche e concessioni ADB», per la quale esiste solo un'informativa privacy. Fonti: [avviso SIPS](https://www.regione.sicilia.it/sites/default/files/2025-12/4_Consultazione%20art.%2077%20-%20SIPS%20-%20Avviso_signed_0.pdf) e [informativa](https://www.regione.sicilia.it/sites/default/files/2026-07/banca_dati_su_autorizzazione_uniche_concessioni_adb.pdf).
- **dati.gov.it (Regione Siciliana):** c'è solo «**Volumi invasati nelle dighe**» (CC BY 4.0, CSV, JSON e GeoJSON con anagrafica degli invasi, aggiornato al 25/11/2021).
  - Riguarda i volumi dei principali invasi, non gli usi idroelettrici.
  - Il download da `dati.regione.sicilia.it` si è interrotto (tunnel chiuso), quindi campi e numero di elementi sono **non verificati**.
- **Licenza SITR:** per gli shapefile tematici dell'Autorità di Bacino esiste una licenza propria («Licenza sulle condizioni di utilizzo e diffusione dei dati tematici originari in formato ESRI SHAPE», 2023), non verificata nel dettaglio.
- **Giudizio:** niente di utile per localizzare gli impianti. Restano Terna, GSE e OSM, oppure una richiesta di accesso all'Autorità di Bacino.

### Sardegna

**1. SIRA (ARPAS / Regione), ArcGIS REST `https://www.sardegnasira.it/arcgiswa/rest/services/`**
- **«Imp.prod.ene.fon.rinno.[Idroelettrico]»**: `SIRA3/Energia/MapServer/22` e `siraext/Energia/MapServer/22`.
  - È la versione cartografica del «Catasto oggetti Impianti di Produzione di Energia Elettrica da Fonti Rinnovabili» (RNDT `r_sardeg:20200228:143314`, **CC BY 4.0**).
  - Il catalogo annuncia anche l'idroelettrico, ma interrogando gli strati ho trovato **1 solo record segnaposto** in SIRA3 (`denominazioneEE_IDROELETTRICO`, Arzana, campi vuoti) e **0 record** in siraext.
  - **Vuoto.**
- **«Opere di captazione idrica»**: `siraext/Acqua/MapServer/39`, 834 punti.
  - Catasto delle captazioni, ricavato dagli archivi del Genio civile di Cagliari, Oristano, Sassari e Nuoro. RNDT `r_sardeg:20200228:143005`, **CC BY 4.0**, aggiornato al 2019.
  - Campi: denominazione (es. «DERIVAZIONE DA CORPO IDRICO SUPERFICIALE – RIU …», «DERIVAZIONE DA INVASO …», sorgenti, pozzi), intestatario, comune, data di inizio e stato.
  - **Non c'è un campo «uso»** e nessuna denominazione contiene «idroelettric». Quindi l'idroelettrico **non si può filtrare**.
- **«Dighe e sbarramenti»**: `siraext/Acqua/MapServer/42`, 144 poligoni, catasto sbarramenti (RNDT `r_sardeg:20200228:143330`, CC BY 4.0). Gli attributi non indicano l'uso.

**2. PPR 2006 – «Centrale elettrica»**
- Scheda RNDT: `R_SARDEG:VRLWM`, **CC BY 4.0**.
- Accesso: WFS `https://webgis2.regione.sardegna.it/geoserver/dbu/ows`, `typeName=dbu:centraleelettrica`, oppure lo ZIP `https://webgis.regione.sardegna.it/scaricocartografiaETL/ppr/centraleElettrica.zip`.
- Elementi: 106 punti, di cui **7 «Centrale Idroelettrica»** (campi `nome`, `tipodescr`, `categoria`).
- Sono le grandi centrali, aggiornate al 2005/2014. Utili come controllo.

**3. Concessioni idroelettriche**
- Le concessioni (Tirso, Taloro, Flumendosa: ENAS, Enel, Consorzi di bonifica) si trovano solo in delibere e PDF dell'ADIS e della Regione.
- Non ho trovato un catasto delle derivazioni pubblicato come strato.

**Giudizio:** poco utile. Ci sono 7 grandi centrali (PPR) e le captazioni senza uso. Lo strato FER idroelettrico del SIRA esiste ma è vuoto.

### Fonti di distretto

- **Autorità di bacino distrettuale dell'Appennino Meridionale** (Abruzzo meridionale, Molise, Campania, Puglia, Basilicata, Calabria): la pagina «GeoPortale» del sito <https://www.distrettoappenninomeridionale.it/geoportale/> è un **modello in costruzione**, senza servizi. Nessun record nell'RNDT. Non ho trovato un catasto distrettuale delle derivazioni pubblicato.
- **Autorità di bacino della Sicilia** e **ADIS Sardegna:** vedi le sezioni regionali.

---

### Tabella riassuntiva

| Regione | Strato | Accesso | Licenza | Idroelettrico filtrabile | N. elementi | Giudizio d'uso per EuGEnio |
|---|---|---|---|---|---|---|
| Abruzzo | nessuno strato; PDF delle grandi derivazioni idroelettriche scadute (L.R. 9/2022) | PDF su BURA | atto pubblico, nessuna licenza open | sì (sono tutte idroelettriche) | 3 centrali, nessuna coordinata | solo controllo manuale; Genioweb e ReSTART non pubblici |
| Molise | nessuno (WMS 2012 con solo reticolo idrografico) | server irraggiungibile | «nessuna limitazione» (metadati RNDT) | no | – | niente da usare |
| Campania | nessuno | SIT2 irraggiungibile; open data in manutenzione | – | – | – | niente da usare |
| Puglia | Censimento impianti FER (DGR 2122) | ArcGIS REST `webapps.sit.puglia.it/.../ImpiantiFERDGR2122` | CC BY 4.0 | **no, l'idroelettrico non c'è** | – (solo eolico, FV e biomasse) | inutile per l'idroelettrico |
| Basilicata | `pprb:impianti_idroelettrici` | WFS RSDI https (JSON, SHP) | **non verificata** (la RSDI usa di solito IODL 2.0) | sì (sono tutte idroelettriche) | 160 punti, circa 92 impianti (36 punti in esercizio) | **da usare**: prese e restituzioni esistenti o in istruttoria |
| Basilicata | `energia:impianti_presa` (studio UNIBAS) | WFS RSDI https | non verificata | sì | 54 | **da usare** per potenza, salto e portata delle istanze 2011–2015 |
| Basilicata | `energia:briglie` / `bacini` | WFS RSDI https | non verificata | – (potenziale) | 75 | confronto con il potenziale calcolato da EuGEnio |
| Calabria | Derivazioni Superficiali | GeoJSON/SHP su dati.regione.calabria.it | CC BY 4.0 (CKAN regionale) / Pubblico dominio (dati.gov.it) | **sì** (campo `USO`) | 121, di cui 37 idroelettriche (23 concessioni) | **da usare**: presa, restituzione, kW e quota; copertura parziale |
| Calabria | Impianti FER 2017–2023 (AU) | CSV | CC BY 4.0 | sì (campo `FONTE`) | 56, di cui 26 idroelettriche | solo a livello di comune: per controlli e conteggi |
| Sicilia | nessuno strato; Volumi invasati nelle dighe | CSV, JSON, GeoJSON (dati.regione.sicilia.it) | CC BY 4.0 | no | non verificato | non serve per gli impianti |
| Sardegna | SIRA FER [Idroelettrico] | ArcGIS REST SIRA3/siraext Energia/22 | CC BY 4.0 | sì | **1 segnaposto / 0** | vuoto, inutile |
| Sardegna | SIRA Opere di captazione idrica | ArcGIS REST siraext/Acqua/39 | CC BY 4.0 | **no** (manca il campo uso) | 834 | al massimo come contesto delle derivazioni superficiali |
| Sardegna | PPR Centrale elettrica | WFS `dbu:centraleelettrica` / ZIP | CC BY 4.0 | sì (`tipodescr`) | 106, di cui 7 idroelettriche | controllo delle grandi centrali |
| Sardegna | SIRA Dighe e sbarramenti | ArcGIS REST siraext/Acqua/42 | CC BY 4.0 | no | 144 | contesto |

### Note per l'integrazione

- **Basilicata:** WFS in EPSG:25833; si può chiedere `srsName=EPSG:4326`. Prima della pubblicazione va chiesta conferma scritta della licenza (IODL 2.0 o CC BY 4.0) all'ufficio RSDI, perché i due strati non hanno una scheda di metadati.
- **Calabria:** il campo `POTENZA` è testo con separatori misti (es. «2.327,74» e «248.44»), quindi va normalizzato. `INTESTAZIO` contiene persone fisiche: non va mostrato, oppure va mostrato solo per le società.
- **Copertura reale ottenibile:**
  - Basilicata: buona per le istanze dal 2010 in poi;
  - Calabria: circa 23 piccoli impianti in più rispetto alle fonti nazionali;
  - le altre sei regioni restano scoperte. Lì servono richieste FOIA/accesso civico ai Geni civili e alle Autorità di bacino, oppure le fonti nazionali (GSE Atlaimpianti, Terna, OSM).
