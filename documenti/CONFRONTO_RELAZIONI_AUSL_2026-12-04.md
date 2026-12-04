# Confronto con le relazioni professionali – AUSL Romagna, Coriano e Ravenna (04/12/2026)

È il passo 1 della pubblicazione della fase 18 (`DA_FARE.md`). Paolo ha consegnato due studi di fattibilità del
Consorzio Servizi Integrati (CSI) per AUSL Romagna, entrambi in configurazione di autoconsumo individuale a distanza e
datati 12/11/2024 (prima emissione):

- **Coriano (RN)**, via Bruscheto: 595,08 kWp. Il punto di consumo è l'Ospedale Ceccarini di Riccione (POD
  IT001E00110550).
- **Ravenna (RA)**, via Benaco: 999,9 kWp. Il punto di consumo è l'Ospedale Santa Maria delle Croci (POD
  IT001E00111353).

I due terreni sono stati analizzati con la riga di comando della fase 18 del ramo `claude/2026-11-30-fv-vincoli`. Le
particelle sono state lette dal WFS catastale nel punto delle schermate PVGIS delle relazioni:

| Terreno | Particella | Superficie |
|---|---|---|
| Coriano | foglio 20, particella 94 | 3,42 ha |
| Ravenna | sezione A, foglio 101, particella 839 | 3,57 ha |

Gli archivi sono stati scaricati per un riquadro Rimini–Ravenna (12,05–12,80 E, 43,85–44,50 N). Sono stati
usati gli strati regionali dell'Emilia-Romagna, ambiente, paesaggio e beni culturali, i rischi nazionali e
OpenStreetMap per le infrastrutture. Restano **11 strati non disponibili**:
- servizi esterni fermi il 04/12: IBA e Ramsar del MASE, SIN di ISPRA (503);
- archivi che stanno solo sul server: Econnextion, impianti OSM e TZ-SAM, progetti VIA, anagrafe FER della Puglia;
- `vincolo_idrogeologico` e `suolo_consumato`.

Le relazioni EuGEnio sono `EuGEnio_vincoli_FV_AUSL_coriano.pdf` e `EuGEnio_vincoli_FV_AUSL_ravenna.pdf`, consegnate
nella conversazione. Non stanno nel repository.

## 1. Cosa contengono le relazioni CSI

Sono **studi economici**: dimensionamento, produzione PVGIS, condivisione con il POD dell'ospedale, incentivi CACER,
costi. **Non sono analisi vincolistiche.** Gli unici vincoli disegnati nel layout sono la fascia di rispetto
dell'elettrodotto MT («tralicci MT») e la fascia di rispetto stradale. Autorizzazioni, permessi urbanistici e relazioni
paesaggistiche sono messi tra le «esclusioni» e le «verifiche e riserve». Per questo il confronto è **esito per esito
solo su quello che CSI considera**. Per il resto si confronta quello che EuGEnio trova e CSI non dice.

## 2. Confronto esito per esito

### Coriano – foglio 20, particella 94

| Tema | CSI | EuGEnio | Esito |
|---|---|---|---|
| Fascia stradale | disegnata lungo via Bruscheto (lato SE) e lungo la strada che taglia l'angolo NE | 11 % del terreno escluso (DBTR, via Bruscheto, fascia 20 m, classifica non assegnata) | **concorde** |
| Elettrodotto | fascia di rispetto «tralicci MT» sull'angolo NE | DBTR «oltre 20 kV» senza tensione: DPA indicativa 46 m (68 m nella lettura prudente), 22 % del terreno, effetto «segnala» | **concorde sulla presenza**, EuGEnio molto più largo: per una linea MT la DPA è di pochi metri. Vedi § 4, punto 3 |
| Potenza | 595,08 kWp (1.026 moduli, 57 vele) in un blocco a SO | area utile 2,15 ha (63 %), 1,53 MWp a terra; la potenza di riferimento ci sta | **concorde** |
| Produzione | PVGIS SARAH3, 20°, perdite 10 %: 1.396 kWh/kWp, 1.400 ore usate | PVGIS SARAH3, angoli ottimali (36°), perdite 14 %: 1.377 kWh/kWp | **concorde** (−1,4 %, per le perdite più alte) |
| Stessa cabina primaria terreno–ospedale | requisito elencato, non verificato | terreno e Ospedale Ceccarini nella stessa area convenzionale del GSE **AC001E00771** (verifica fatta a parte con il servizio del GSE) | **conferma** di EuGEnio |
| Alluvioni | non citate | **PGRA P2** (vigente e III ciclo, reticolo secondario «Canali vari») sul 21 % del terreno, striscia lungo il lato SO: esclusa nella lettura prudente, «condiziona» nella norma | **solo EuGEnio**. Dalle due figure il blocco dei moduli CSI sembra cadere in parte nella striscia P2: da controllare sovrapponendo il layout |
| Paesaggio | non citato | bosco (art. 142 c. 1 g, ricognizione DGR 1018/2026) a 3 m dal confine; PTPR/PTCP artt. 10 e 12 (sistema forestale e costiero) su tutto il terreno, da verificare | **solo EuGEnio** |
| Altro | non citato | aeroporto di Rimini a 3,6 km (mappe di vincolo ENAC); 18 % del terreno esposto a nord; suolo di capacità d'uso II; zona agricola, FV ammesso perché finalizzato a una CER | **solo EuGEnio** |
| Giudizio | fattibile (studio economico) | **fattibile con condizioni** (norma e prudente); aree idonee «da verificare» | **concorde** |

### Ravenna – sezione A, foglio 101, particella 839

| Tema | CSI | EuGEnio | Esito |
|---|---|---|---|
| Fascia stradale | disegnata lungo la strada a sud | 18 % del terreno escluso (DBTR, via Savini e via Benaco) | **concorde** |
| Elettrodotto | fascia «tralicci MT» lungo il lato nord | **nessun esito**: il DBTR non ha la linea e EuGEnio non considera le linee MT; in OpenStreetMap ci sono tre `power=minor_line` sul lato nord | **mancanza di EuGEnio** (§ 4, punto 4) |
| Potenza | 999,9 kWp (1.724 moduli) nel pentagono orientale della particella | **0 kWp**: tutto il terreno è escluso | **discorde** |
| Alluvioni | non citate | tutto il terreno in **PGRA P2 vigente** (area allagabile e reticolo secondario di pianura), **P2 e P3 del PGRA III ciclo** in salvaguardia (Lamone e Montone), **fascia C della variante PAI 2025**; rischio R2–R3 sul 95 % | **solo EuGEnio**: è il motivo del «non fattibile» |
| Sismica | non citata | microzonazione: zona di attenzione e di rispetto per liquefazione su tutto il terreno | **solo EuGEnio** (condizione progettuale, NTC 2018) |
| Paesaggio e beni | non citati | bosco a 80 m; usi civici censiti nel Comune (da chiedere); bene catalogato a 370 m | **solo EuGEnio** |
| Stessa cabina primaria | requisito elencato, non verificato | terreno e Ospedale S. Maria delle Croci nella stessa area **AC001E00797** | **conferma** di EuGEnio |
| Produzione | 1.404 kWh/kWp (20°, perdite 10 %) | 1.389 kWh/kWp (ottimali, perdite 14 %) | **concorde** |
| Giudizio | fattibile (studio economico) | **non fattibile** in tutte e due le letture | **discorde**: vedi § 3 |

## 3. Il punto da decidere: P3 del PGRA III ciclo

A Ravenna il «non fattibile» **non viene da un divieto di legge**, ma da una scelta di EuGEnio. Nel registro,
`er_alluvioni_pgra3_p3` ha queste impostazioni (decisione DA del 02/12, come per `er_alluvioni_p3`):

- effetto «esclude» in tutte e due le letture, con `origine_effetto = "decisione"`;
- minimo di legge «condiziona»: l'impianto, opera di pubblica utilità ai sensi dell'art. 12 del D.Lgs. 387/2003, è
  ammesso con lo **studio di compatibilità idraulica approvato dall'Autorità di bacino**.

Nella lettura «norma» le P2 passano a «condiziona», ma la P3 resta «esclude», quindi il giudizio resta «non
fattibile».

Il caso reale mostra il prezzo di questa scelta. Dopo le alluvioni del 2023 le mappe del PGRA III ciclo coprono gran
parte della pianura romagnola in P3. Con la scelta attuale quasi ogni terreno di pianura in Romagna risulterebbe «non
fattibile», mentre un professionista lo considera fattibile, salvo lo studio di compatibilità. Le strade possibili
sono tre:

- **A (invariata)**: P3 esclude. È prudente, ma in Romagna dà «non fattibile» quasi ovunque.
- **B**: P3 del PGRA III ciclo in salvaguardia «condiziona» nella lettura «norma» ed «esclude» nella «prudente».
  Il giudizio diventa «fattibile con condizioni», con lo studio di compatibilità in evidenza.
- **C**: come B, e in più la relazione elenca le misure di salvaguardia (Delibere CIP AdBPo 10 e 11/2025, DSG 4/2026)
  che valgono per la P3, da verificare sul testo.

Proposta: **B**. Non è cambiato nulla nel codice: la decisione spetta a Paolo.

**Decisione di Paolo (04/12/2026): oltre la C.** Le P3 (e le P2 e le fasce PAI B e C) **condizionano in tutte e due
le letture**, e la relazione elenca le misure temporanee di salvaguardia del PGRA III ciclo (Delibera CIP AdBPo
11/2025, Decreto SG 4/2026 artt. 6–10). La fascia A continua a escludere. Rifatta l'analisi: Ravenna è ora
«fattibile con condizioni» in tutte e due le letture, come la relazione CSI.

## 4. Difetti di EuGEnio trovati e corretti (ramo della fase 18, 04/12)

1. **Uso del suolo regionale troncato.** Il WFS `uso_del_suolo` restituisce al massimo 30.000 poligoni per richiesta,
   senza dirlo (`numberMatched="unknown"`). Nel riquadro di prova una sola tessera dava 0 cave, 0 impianti FV e metà
   dell'uso agricolo. Ora una tessera piena si divide in quattro e si riscarica (`_tessera_uso_suolo`). Dopo la
   correzione: 87 cave, 246 impianti FV, 1.269 elementi agricoli (prima 363). Sul server le tessere sono di 10 km:
   probabilmente sotto il tetto, ma prima non c'era nessun controllo.
2. **Stabilimenti RIR (ARPAE) vuoti.** Lo strato dei perimetri restituisce solo gli attributi, senza geometria. Ora si
   usano le posizioni dello strato 0, cioè i punti, con «vicino» a 500 m: 29 stabilimenti nel riquadro, prima 0.
   `geojson_arcgis` ora legge anche i punti.
3. **Boschi regionali non costruiti.** `clip_by_rect` di GEOS crea da sé un anello di 3 punti su poligoni validi ma
   quasi degeneri. In quel caso ora si usa l'intersezione normale con il rettangolo; anche `dissolvi` ripara il
   risultato della semplificazione. Prima l'errore, ora 592 elementi.
4. **Fascia costiera.** Sulla costa romagnola terra e mare proiettati risultavano non validi («side location
   conflict») e fermavano tutta la costruzione di ambiente e paesaggio. Ora si riparano.
5. **IFFI non costruito.** Il file di ISPRA dichiara la codifica ISO-8859-1 in un `.cst`, che GDAL non legge, e un
   nome con «ö» fermava la lettura. Ora la codifica si prende dal `.cst` quando manca il `.cpg`: 498.246 frane.
6. **Rete Natura 2000.** Il servizio europeo (EEA) rispondeva 503 e il WFS del MASE con un errore, quindi lo strato
   nazionale restava «non disponibile». È stato aggiunto **`er_natura2000`**, che prende i siti dal WFS della Regione
   (CC BY 4.0) e dentro l'Emilia-Romagna sostituisce il nazionale: 56 siti nel riquadro. Effetto «esclude» come il
   nazionale (decisione V5).
7. **Pagina CER online (difetto già in produzione).** La Regione ha rinominato lo strato `SIC_ZPS_regionali` in
   `Siti_regionali`. Il WFS risponde 200 con un ExceptionReport XML, quindi **la pagina CER – Sviluppo impianti FV
   oggi non riesce a leggere le aree non idonee**. Corretto in `fv_cer.js`: prova il nome nuovo e poi il vecchio e
   riconosce la risposta XML. Questa correzione conviene pubblicarla presto.
8. **Foglio e particella vuoti nella relazione** quando il terreno arriva da un GeoJSON con proprietà piatte. Corretto
   in `_riga_particella`.

Prove: `fase18-fv-vincoli/tests/test_prova_ausl_2026_12_04.py` (8 prove) e `test_er.py` aggiornata (52 strati
regionali); per la pagina CER `fase5-sito/tests/test_fv_cer.py`.

## 5. Mancanze di EuGEnio emerse dal confronto (proposte 1–4 fatte il 04/12, la 5 cercata)

1. **Linee MT.** CSI segna la fascia dei tralicci MT a Ravenna, EuGEnio non la vede. Proposta: usare le
   `power=minor_line` e le linee senza tensione di OpenStreetMap come «segnala», con una DPA indicativa MT da fissare
   (pochi metri per lato) e la nota «la fascia vera la dà il gestore».
2. **Linee DBTR senza tensione.** A Coriano EuGEnio usa la DPA di una linea AT (46 m) su una linea che CSI indica come
   MT. Il dato DBTR viene dalla CTR5 del 1977–1998. Proposta: dove OpenStreetMap ha la linea con `voltage`, usare
   quella; senza tensione, dire nella relazione che 46 m è il caso peggiore.
3. **Verifica «stessa cabina primaria»** con il punto di consumo. È il primo requisito CACER elencato da CSI e EuGEnio
   lo sa già fare con il servizio del GSE. Proposta: campo facoltativo «indirizzo o POD del consumatore» nella pagina,
   con la risposta «stessa area convenzionale sì/no».
4. **Cabina primaria più vicina.** Senza il raccordo delle cabine, che sta solo sul server, la relazione ha preso da
   OpenStreetMap «Hera Coriano» a 277 m, una stazione che probabilmente non è una cabina primaria di e-distribuzione (da verificare). Sul
   server si usa il raccordo, ma conviene escludere le stazioni OSM senza `operator` di un distributore.
5. **Carte nazionali di ISPRA (fase 16 e `strati_suolo`).** La pagina
   `groupware.sinanet.isprambiente.it/uso-copertura-e-consumo-di-suolo/library/consumo-di-suolo` risponde 404: lo
   scarico automatico dell'uso del suolo e del consumo di suolo di ISPRA non funziona più. Va trovato il nuovo
   indirizzo, che riguarda anche l'aggiornamento annuale della fase 16 sul server.

**Come sono state fatte (04/12/2026, sera)**, dettagli nel README della fase 18:

1. Nuovo strato `linee_elettriche_mt` da OpenStreetMap, «segnala», DPA indicativa 7 m (Linee guida di e-distribuzione,
   Allegato B: 4–7 m a semplice terna, 8–11 m a doppia; elicord e cavi interrati senza fascia). A Ravenna la linea MT
   di OSM attraversa il terreno.
2. Le linee DBTR senza tensione si confrontano con OSM entro 20 m: MT → 7 m (prudente 11 m); AT → 46/68 m; nessuna →
   nota «46 m è il caso peggiore, la linea può non esistere più». A Coriano la linea DBTR non ha corrispondenza in OSM.
3. Campo facoltativo «Punto di consumo» (indirizzo e comune) con la CER: «stessa area convenzionale sì/no» nella
   pagina e nella relazione; dalla riga di comando `--consumo lon,lat`. Coriano e Ceccarini: AC001E00771; terreno di
   Ravenna e S.M. delle Croci: AC001E00797. Il POD non basta: non dice dove sta l'utenza.
4. Nel ripiego OSM le stazioni di un gestore che non è un distributore sono escluse: a Coriano la cabina più vicina è
   ora Riccione (e-distribuzione, 1,6 km) invece di «Hera Coriano».
5. ISPRA: nessun indirizzo nuovo; l'area del groupware non esiste più. Ripiego per la fase 16: il file xlsx dei dati
   principali di SNPA (serve un adattatore); per le carte raster scrivere a consumosuolo@isprambiente.it.

## 6. Note sulle relazioni CSI (da sapere, fuori dal tema vincoli)

- **Coriano**: nel testo «sito di Ravenna» e nel layout «FV – RAVENNA»: sono copie della relazione di Ravenna.
- **Ravenna**: la tabella 8 è intitolata «595 kWp». La «quota eccedente il 55 %» è «€ 32.764», la stessa cifra di
  Coriano. Con i numeri della relazione stessa (1.399.860 kWh immessi, 769.923 incentivati, 110 €/MWh) viene circa
  **€ 69.300**.
- Le relazioni non dicono le pendenze, le alluvioni o il paesaggio. Le verifiche autorizzative sono tutte rimandate
  («eventuale autorizzazione… relazioni paesaggistiche se richieste»).
