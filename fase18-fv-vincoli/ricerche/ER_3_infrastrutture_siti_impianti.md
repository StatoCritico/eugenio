# Emilia-Romagna – infrastrutture, siti contaminati, impianti FER, uso del suolo (30/11/2026)

Ricerca per la pagina «Valutazione vincoli per fotovoltaico a terra». Solo lettura, nessuna modifica al codice.
Stato: **COMPLETATO** (30/11/2026). Tutte le prove sono state fatte dal workspace; dove non c'è prova è scritto «non verificato».

## Tabella riassuntiva

| Controllo | Prima | Ora (ER) | Fonte ER | Licenza (letta) |
|---|---|---|---|---|
| Uso del suolo rilevato | Sì (ISPRA 10 m) | **Sì, migliore** | Uso del suolo di dettaglio **2023** (ed. 2025), 1:10.000, WFS `servizigis…/wfs/uso_del_suolo` | CC BY 4.0 (CSW) |
| Linee AT/AAT (tracciato) | Sì solo OSM | **Sì** | DBTR `TEA` tratta di elettrodotto aereo > 20 kV + `TRL` tralicci, WMS `servizigis…/wms/dbtr` (solo GetFeatureInfo; WFS 401, download con credenziali) | CC BY 4.0 (CSW) |
| Tensione / fascia di rispetto AT | No | **Parziale** | DPA indicative regionali (PG 2009/41570: 380 kV 46/68 m, 220 kV 26–32 m, 132 kV 16–28 m, 15 kV 8 m); TEA senza tensione → DPA prudente o tensione da OSM | atto pubblico; sito CC BY 4.0 |
| Linee MT/BT | No | **No** | catasto CEM ARPAE e mappe dei gestori (L.R. 8/2023) non pubblicati | — |
| Gasdotti | No | **No** | elenco MASE senza geometrie; DBTR `TCF` non pubblicato; solo impianti di stoccaggio/idrocarburi ARPAE | CC BY 4.0 (ARPAE) |
| Acquedotti, fognature | No | **No** | nessun tracciato pubblico (Atersir/gestori) | — |
| Fasce comunali (stradali, ferroviarie, cimiteriali, elettrodotti, gasdotti, pozzi, aeroporti) | — | **No (esistono, non accessibili)** | PUG, Tavola dei vincoli `V_ZRI_*` (`STR, FER, CIM, ELE, GAS, IDR, AER, BON, RIF`) — banca dati non interrogabile | CC BY (catalogo) |
| Strade e classifica CdS | Sì (OSM, dedotta) | **Sì, migliore** | DBTR `STR_PA` con `St_amm` e **`Cf_es` classifica funzionale** (A…F) e `STR_AP` area di pertinenza (confine stradale) | CC BY 4.0 |
| Centro abitato (art. 4 CdS) | — | **No** | delibere comunali; DBTR ha solo località ISTAT | — |
| Ferrovie | Sì (OSM) | **Sì** | DBTR `SIR` piattaforma + `ITS_FER`; PRIT 2025 archi (RFI/FER, binari, trazione) | CC BY 4.0 / cc-by |
| Aeroporti | Sì (OSM, segnalazione) | **Sì (segnalazione)** | DBTR `ITS_AER`; uso del suolo `Fc/Fm/Fs`; vincoli ENAC non verificati | CC BY 4.0 |
| Cimiteri (200 m) | Sì (OSM) | **Sì** | DBTR `SUB` `TY_SUB = 8` «area cimiteriale» (provato: Certosa BO) | CC BY 4.0 |
| Siti contaminati | Parziale (SIN) | **Sì (punti)** | Anagrafe regionale: 1.455 siti con stato e coordinate (CSV) | cc-by (CKAN) |
| SIN | Sì | **Sì** | Fidenza, OGR Bologna (ramo fv18-b); Sassuolo–Scandiano regionale | come prima |
| Cave | Sì (ISPRA) | **Sì** | uso del suolo 2023 `Qa/Qi/Qq`; DBTR `SSD` (datato); poli PIAE/PAE **No** | CC BY 4.0 |
| Discariche e impianti rifiuti | Sì (OSM) | **Sì** | ARPAE REST/zip annuali 2016–2024 (punti) + uso del suolo `Qu` (poligoni) | CC BY 4.0 (CKAN) |
| Stabilimenti RIR / AIA | Sì (OSM) | **Sì / Parziale** | ARPAE RIR perimetri agg. 01/2026; AIA 1.187 punti (licenza del servizio non letta) | CC BY 4.0 / da verificare |
| FV a terra esistente (cumulo) | Parziale (OSM, TZ-SAM) | **Sì (fino al 2023)** | uso del suolo 2023 classe `Ro`: 1.043 poligoni, 1.997 ha | CC BY 4.0 |
| FV in VIA/screening/PAUR | Parziale | **Parziale** | ViaVas regionale: 150 procedure «fotovoltaico», con Comune, senza geometrie né export | non dichiarata |
| FV autorizzato (AU/PAS) senza VIA | Parziale (Econnextion) | **No** | determinazioni ARPAE solo come atti; layer FC 2010–2019 | — |
| Altre FER (bio, eolico, idro) | — | **Sì (punti)** | ARPAE `ENERGIAImpianti` (bioenergie 330, agg. 07/2025; eolici 48) | CC BY 4.0 |

## Metodo e servizi trovati (validi per più voci)

- **Catalogo CKAN regionale** (`https://datacatalog.regione.emilia-romagna.it/catalogCTA/api/3/action/`): ricerche su elettrodotti, gasdotti, metanodotti, rete gas, cave, PIAE, fotovoltaico, fonti rinnovabili → **0 risultati**. Molti strati utili (DBTR, uso del suolo 2023) **non sono nel CKAN** ma solo nel geoportale e nel CSW.
- **CSW regionale** (metadati con licenza): `https://servizimoka.regione.emilia-romagna.it/geoportalEsri/csw` (GetRecordById, ISO 19139). **Funziona dal workspace.** Licenze sotto lette da qui.
- **WMS DBTR** (Database Topografico Regionale, 100 strati, GetFeatureInfo in `application/geojson`): `https://servizigis.regione.emilia-romagna.it/wms/dbtr` → **risponde** (GetCapabilities 431 kB, AccessConstraints «none»). Il **WFS** `https://servizigis.regione.emilia-romagna.it/wfs/dbtr` risponde **401 Autorizzazione negata**. Il download vettoriale del DBTR (`https://geoportale-iam.regione.emilia-romagna.it/download/download-data?type=dbtopo`) richiede **accesso con credenziali** (redirect SAML a `sts.regione.emilia-romagna.it`). Grandi aree: richiesta all'Archivio cartografico (archiviocart@regione.emilia-romagna.it), formati shape/FGDB/PostGIS.
  - Attenzione alle scale massime dei layer WMS (GetMap vuota oltre): TEA/TRL 1:23.600; CDT 1:14.200; EST/TRS/EFE/STR_AP 1:4.700; SSD/ITS/SUB 1:47.000; STR_PA 1:189.000. Per una particella basta GetFeatureInfo su un riquadro piccolo.
  - Edizione: aggiornamento continuo; ultima edizione documentata **novembre 2023** (viabilità e civici); singoli oggetti con `Data_agg` fino al **25/09/2025** (provato su SS 72 a Rimini). Primo impianto 2008–2011 (ortofoto AGEA 2008), scala 1:5.000.
  - Licenza: **CC BY 4.0** («Nessuna limitazione all'accesso pubblico», «Non in vendita»), letta nel CSW per `r_emiro:2017-11-24T134821` (TEA) e nelle schede DBTR del geoportale INSPIRE.
- **ArcGIS REST ARPAE** (`https://servizi-gis.arpae.it/server/rest/services/Geoportal/…/MapServer`, capability Query): **risponde**, query per punto funzionano. Servizi utili: `ENERGIAImpianti`, `RIFIUTIgestione`, `AIAImpianti`, `PIANIterritoriali`, `SUOLOCartaUsi`, `SUOLOConsumo`, `RIRImpianti`.
- **ArcGIS REST regionale** `https://servizigis.regione.emilia-romagna.it/arcgis/rest/services` → solo servizi immagine (ortofoto, DTM, CTR); i vettori non sono esposti in REST pubblico (cartella `public_moka` vuota).
- Script di prova (fuori dal repository): `/home/claude/ricerche_er/script03/probe.py` (GetMap → pixel disegnati → GetFeatureInfo) e `/home/claude/ricerche_er/script03/csw.py` (licenza dal CSW).

## 6. Uso del suolo ER  [VERIFICATO]

**Prima: Sì (ISPRA 2023, 10 m) → ora per l'ER: Sì, migliore (vettoriale regionale 1:10.000, anno 2023, CC BY 4.0, WFS aperto).**

| Voce | Valore |
|---|---|
| Dataset | «Uso del suolo – 2023 – Coperture vettoriali di dettaglio – ultima edizione» (edizione 2025), id metadato `r_emiro:2026-03-04T171246` |
| Ente | Regione Emilia-Romagna, Settore innovazione digitale, dati, tecnologia e polo archivistico (Archivio cartografico) |
| Pagina | https://geoportale.regione.emilia-romagna.it/approfondimenti/database-uso-del-suolo ; scheda https://geoportale.regione.emilia-romagna.it/read_metadata?id=r_emiro:2026-03-04T171246 |
| WFS | `https://servizigis.regione.emilia-romagna.it/wfs/uso_del_suolo` (WFS 2.0.0), typeName `portale_uso_del_suolo:_023_uso_suolo_ed2025`. **Provato**: bbox Bologna nord `44.59,11.38,44.61,11.42,urn:ogc:def:crs:EPSG::4326` (attenzione: **ordine lat,lon**; in lon,lat restituisce 0) → 200 poligoni (Seminativi semplici irrigui, Frutteti, Vigneti, Insediamenti agro-zootecnici…). Geometrie in EPSG:25832. Campi `SIGLA`, `COD_1..4`, `COD_TOT` (codice CLC a 4 livelli), `DESCR`, `HECTARES`. Nello stesso WFS: 2020 ed. 2023, 2017, 2014, 2008, 2003, 1994, 1976-78, 1853. |
| WMS | `https://servizigis.regione.emilia-romagna.it/wms/uso_del_suolo`, layer `2023_uso_suolo_ed2025` |
| Download | https://geoportale.regione.emilia-romagna.it/download/dati-e-prodotti-cartografici-preconfezionati/pianificazione-e-catasto/uso-del-suolo/2023-coperture-vettoriali-uso-suolo-dettaglio (shapefile; pagina con **captcha**, non scaricabile da script; la cartella `mappegis…/download_geoportale/uso_del_suolo/uso_2023/` dà 403). Documentazione: https://mappegis.regione.emilia-romagna.it/archiviogis/download_geoportale/uso_del_suolo/uso_2023/Documentazione_uso_del_suolo_di_dettaglio_2023.pdf ; legende: …/uso_pluriennali/Legende.zip |
| Formato / scala | vettoriale, **1:10.000**, area minima 0,16 ha, elementi lineari ≥ 7 m; fotointerpretazione AGEA 2023 RGB+IR |
| Data | anno 2023, pubblicazione/revisione 31/12/2025 (metadato) |
| Licenza | **CC BY 4.0** («Nessuna limitazione all'accesso pubblico») — **letta** nel CSW |
| Copia ARPAE | `https://servizi-gis.arpae.it/server/rest/services/Geoportal/SUOLOCartaUsi/MapServer/0` «anno 2023 – edizione 2026», 321.764 poligoni ma **incompleta** (nessuna classe S*, T*, U*, V*, Z*: mancano i seminativi; due punti agricoli di prova senza risultato). Il layer 1 (2020 ed. 2023, 426.145 poligoni) è completo. **Usare il WFS regionale.** |
| Classi utili al FV | `Ro` **Impianti fotovoltaici** (classe propria: utile anche al **cumulo**), `Re` reti energia, `Qa`/`Qi` aree estrattive attive/inattive, `Qu` discariche RSU, `Qq` discariche/depositi di cave, `Ra` autostrade, `Rf` ferrovie, `Fc`/`Fm`/`Fs` aeroporti, `Ia` insediamenti produttivi, `Iz` agro-zootecnici, `S*` seminativi, `C*` colture permanenti |
| Valore | uso **rilevato** (non zonizzazione urbanistica). Più fine dell'ISPRA 10 m e con classi «aree estrattive», «discariche», «impianti fotovoltaici» utili per le aree idonee (art. 11-bis D.Lgs. 190/2024: cave e discariche) e per il cumulo |

## 1. Elettrodotti AT/MT e fasce di rispetto  [VERIFICATO in parte]

**Prima: AT da OSM / MT-BT «No» → ora per l'ER: tracciati AT/AAT «Sì» (DBTR, CC BY 4.0, solo WMS); tensione e DPA «Parziale»; MT/BT ancora «No».**

### 1.1 DBTR – «Tratta di elettrodotto aereo» (TEA) e «Sostegno a traliccio» (TRL)

| Voce | Valore |
|---|---|
| Dataset | DBTR – Tratta di elettrodotto aereo (TEA_GLI), metadato `r_emiro:2017-11-24T134821`; Sostegno a traliccio (TRL) |
| Ente | Regione Emilia-Romagna (Archivio cartografico, archiviocart@regione.emilia-romagna.it) |
| Definizione | «Linea elettrica aerea con **tensione superiore a 20 kV**», rappresentata sull'asse del cavo o del fascio (specifiche DBTR, classe 070301) → in pratica AT 132/150 kV e AAT 220/380 kV, più l'eventuale MT oltre 20 kV; **le linee MT a 15 kV e le linee in cavo interrato non ci sono** |
| Servizio | WMS `https://servizigis.regione.emilia-romagna.it/wms/dbtr`, layer `TEA_Tratta_di_elettrodotto_aereo`, `TRL_Sostegno_a_traliccio` (visibili fino a 1:23.600) |
| Prova | Bologna, riquadri 0,01° a San Lazzaro / Casalecchio (11.33–11.41 E, 44.52–44.54 N): GetMap con 37–211 pixel disegnati, GetFeatureInfo → oggetti TEA con `Tipo_fonte: SIT (da impianto)`, `Data_a: 31/03/2012`, `Data_agg: 29/12/2015`. Rimini (12.53–12.56 E, 44.02–44.04 N): nessuna linea nei riquadri provati. |
| Attributi | **solo metadati di istanza** (fonte, date, `SHAPE.LEN`): **nessuna tensione, nessun gestore, nessun numero di terne** |
| Download | vettoriale solo con credenziali (download DBTR) o su richiesta all'Archivio cartografico; il WFS DBTR dà 401 |
| Data | revisione metadato 31/08/2025; geometrie in gran parte da primo impianto (2008–2012) |
| Licenza | **CC BY 4.0**, letta nel CSW (`Use limitation` e `Use constraints`) |
| Valore | tracciato topografico ricognitivo (restituzione da ortofoto), non il catasto del gestore. Utile per «c'è una linea AT entro X m?» |

### 1.2 Fasce: DPA indicative della Regione

- Documento: Regione Emilia-Romagna, Servizio Risanamento atmosferico acustico elettromagnetico, PG 2009/41570 del 18/02/2009, «DM 29 maggio 2008 … Prime indicazioni esemplificative»: https://ambiente.regione.emilia-romagna.it/it/aria-rumore-elettrosmog/normativa/norme-inquinamento-elettromagnetico/norme-regionali/indic_fasce_risp.pdf/@@download/file (**letto**).
- Tabella 1 (casi semplici, **DPA per lato** dall'asse): Terna 380 kV semplice terna **46 m**, doppia terna **68 m**; 220 kV semplice terna **27 m** (o 26 m secondo il sostegno), doppia **32 m**; 132 kV doppia terna (Terna/Enel/RFI) **26 m**, semplice terna **19 m**; 132 kV su sostegno 220 kV declassato **28 m**; RFI 132 kV semplice **16 m**; Enel 15 kV semplice terna **8 m**. Cabine MT/BT: tipicamente **entro 3 m** dalle pareti.
- Avvertenza dello stesso documento: per linee parallele, incroci, angoli, campate con forte dislivello le DPA non valgono e serve il calcolo esatto del gestore.
- Uso possibile: poiché TEA non ha la tensione, applicare **la DPA prudente di 46 m (o 68 m)** come «da verificare», oppure incrociare con la tensione di OSM (`power=line`, `voltage`, ODbL) quando la geometria coincide. La fascia di rispetto vera (3 µT) la fornisce solo il gestore.
- Licenza del documento: contenuti del sito ambiente regionale (note legali CC BY 4.0 salvo diversa indicazione, come letto dall'altro agente per lo stesso sito); è comunque un atto pubblico citabile.

### 1.3 Catasto regionale CEM (ARPAE) e PUG

- Il catasto regionale CEM (Regione + ARPAE, «Programma CEM» DGR 2368/2016 e 948/2017) gestisce SRB, radio-TV ed **elettrodotti fino all'AT non RTN** e la **rete MT** (Ecoscienza 4/2019: https://aggiornati.arpae.it/it/ecoscienza/numeri-ecoscienza/anno-2019/numero-4-2019/campi-elettromagnetici/un-unico-catasto-per-lemilia-romagna). Nel catalogo aperto c'è **solo** «Campi elettromagnetici: stazioni radio base» (CSV, cc-by). **Nessun servizio pubblico** delle linee trovato (CKAN 0 risultati; ARPAE REST `Geoportal` senza un servizio CEM). → **non disponibile**.
- La L.R. 8/2023 e la direttiva del 13/03/2024 prevedono che i gestori trasmettano ad ARPAE «la mappa completa dello sviluppo delle reti di distribuzione»: il dato **esiste presso ARPAE**, non è pubblicato.
- Il modello dati del **PUG** (Tavola dei vincoli, livello `V_ZRI_PL/PT`, campo `ZRI_RER`) ha i codici **ELE** (rispetto elettromagnetico), **GAS** (gasdotti, depositi metano e GPL), **STR**, **FER**, **CIM**, **IDR**, **AER**, **BON** (siti bonificati con limitazioni), **RIF** (zone non idonee ai rifiuti) — documento https://territorio.regione.emilia-romagna.it/urbanistica/modello-dati/modello-dati-pug-e-interscambio/documenti/pug_formato_di_scambio_def.pdf/@@download/file (letto). È **la fonte ufficiale** delle fasce comunali, ma la banca dati PUG **non è interrogabile** dall'esterno (MapServer interno, vedi parte 01) e copre ~36 Comuni.

### 1.4 e-distribuzione e Terna

- Terna: nessun dataset geografico aperto della RTN trovato (solo PdS in PDF). e-distribuzione: nessun tracciato MT/BT pubblico. EuGEnio ha già le cabine primarie: restano **i tracciati MT/BT** → «Disegna un vincolo» + «chiedere al gestore».

## 2. Gasdotti, acquedotti, altre reti  [VERIFICATO: non disponibili]

**Prima: «No» → ora per l'ER: resta «No» per i tracciati; solo indizi.**

| Rete | Cosa c'è | Esito |
|---|---|---|
| Gasdotti Snam (rete nazionale) | Elenco MASE «gasdotti della Rete Nazionale al 1/1/2023» (PDF, nome, diametro, km, regioni; es. Cortemaggiore–S. Stefano Magra, Castelbolognese–Minerbio, nodo di Poggio Renatico): https://mase.gov.it/sites/default/files/Archivio_Energia/Archivio_Normativa/elenco_gasdotti-RNG-01.01.2023.pdf — **senza geometrie** | No (geometrie non pubbliche) |
| Gasdotti nel DBTR | La specifica DBTR prevede la classe «Tratta di condotta per fluidi» (TCF 070601, `TY_COND` 1 = metanodotto, 2 = oleodotto) «solo opere importanti, visibili»; **non è pubblicata** nel WMS DBTR (100 layer elencati, TCF assente). C'è solo `CDT_Conduttura` (manufatto visibile, scala 1:14.200), non il tracciato interrato | No |
| Catasto regionale/provinciale | CKAN regionale: «gasdotti», «metanodotti», «rete gas», «metano» → 0 dataset pertinenti | No |
| ARPAE (energia) | REST `ENERGIAImpianti`: centrali e concessioni di **stoccaggio** gas, concessioni di coltivazione e permessi di ricerca idrocarburi, pozzi storici, centrali di raccolta (CC BY 4.0). Utili come segnalazione, **non** sono i gasdotti | Parziale (solo impianti puntuali/areali) |
| Fasce comunali | PUG, Tavola dei vincoli, `ZRI_RER = GAS` (rispetto gasdotti, depositi metano e GPL) e `IDR` (rispetto risorse idriche) — banca dati non interrogabile | No (da chiedere alla Regione) |
| Acquedotti / fognature (Atersir, Hera, Iren, AIMAG…) | CKAN: «acquedotto», «rete idrica», «ATERSIR» → solo dati finanziari/tariffari. Nessun tracciato pubblico trovato | No |
| Captazioni idropotabili (rispetto 200 m, art. 94 D.Lgs. 152/2006) | Regione: «Zone di protezione delle acque sotterranee destinate al consumo umano nel territorio di pedecollina-pianura – Tav. 1» (`r_emiro_2025-03-24t141524`, CC BY 4.0) e «Zone di protezione delle acque sotterranee: aree di ricarica» (cc-by): sono **zone di protezione** del PTA, non le zone di rispetto dei singoli pozzi. Non verificato oltre (ambito acque) | Parziale, da approfondire |

→ Restano «Disegna un vincolo» + «chiedere al gestore». Gestori: Snam Rete Gas (trasporto), distributori locali gas (INRETE/Hera, Iren, AIMAG…), servizio idrico integrato (Atersir per l'elenco dei gestori).

## 3. Strade, ferrovie, aeroporti, cimiteri  [VERIFICATO]

**Prima: «Sì» con OSM (asse, classificazione dedotta) → ora per l'ER: «Sì», migliore: DBTR con classificazione amministrativa e funzionale ufficiale e area di pertinenza (confine stradale), CC BY 4.0, via WMS.**

### 3.1 Strade – DBTR «Strada» (STR) e «Area di pertinenza»

| Voce | Valore |
|---|---|
| Dataset | DBTR, classe «Strada» (STR 030301), «finalizzata all'istituzione del Catasto delle strade secondo il Nuovo Codice della Strada»; layer WMS `STR_PA_Strada_percorso_analitico` (asse), `STR_AP_Strada_area_di_pertinenza` (piattaforma = **confine stradale** ricostruibile), `EST_Elemento_stradale`, `TRS_Tratto_stradale`, `AST_Area_stradale` |
| Attributi | `St_amm`/`D_st_amm` (1 autostrada, 2 statale, 3 regionale, 4 provinciale, 5 comunale, 6 militare, 7 privata, 8 forestale, 9 vicinale ad uso pubblico), **`Cf_es`/`D_cf_es` classifica funzionale CdS** (1 A autostrada, 2 B extraurbana principale, 3 C extraurbana secondaria, 4 D urbana di scorrimento, 5 E urbana di quartiere, 6 F locale; 97/98 non conosciuto/non assegnato), `St_num`, `St_nom`, `Id_str` (codice dell'ente) |
| Prova (Rimini) | riquadro 12.50–12.56 E, 44.00–44.05 N → «S.S. 72 Consolare Rimini–San Marino», `St_amm 2` statale, `Cf_es 3` «C (strada extraurbana secondaria)», `Data_agg 25/09/2025`; Via Marecchiese / Via Montefiorino / Via Piana: comunali con `Cf_es 98` «Non assegnato» |
| Servizio | WMS `https://servizigis.regione.emilia-romagna.it/wms/dbtr` (STR_PA fino a 1:189.000; STR_AP/EST/TRS fino a 1:4.700) |
| Licenza | CC BY 4.0 (metadati DBTR, CSW) |
| Limite | la classifica funzionale manca spesso sulle comunali → usare la regola prudente (F, 20 m fuori dal centro abitato; 10 m per le vicinali) e dirlo. Il **perimetro del centro abitato** (art. 4 CdS, delibera comunale) **non** è nel DBTR (`LAB_Localita_abitata` è la località ISTAT, non il centro abitato) |
| Altre fonti | Archivio Regionale delle Strade (ARS), CKAN `limiti-1496228834822-0876`, cc-by, applicazione https://servizissiir.regione.emilia-romagna.it/ARS/ (ora reindirizza a https://serviziambiente.regione.emilia-romagna.it/portaleviabilita/, applicazione web senza API documentata, non provata). PRIT 2025 (CKAN `prit2025-cartografia`, cc-by, SHP + WMS `http://servizigis.regione.emilia-romagna.it/wms/prit2025`): grande rete, rete di base, rete provinciale — **schematico**, non per misurare fasce |

### 3.2 Ferrovie

| Fonte | Valore |
|---|---|
| DBTR `EFE_Elemento_ferroviario`, `SIR_Piattaforma_di_infrastruttura_di_trasporto_su_ferro`, `ITS_FER_Area_a_servizio_del_trasporto_su_ferro` | geometria topografica della sede e delle aree ferroviarie (scala 1:5.000), CC BY 4.0. **Provato** a Bologna Centrale (11.339–11.343 E, 44.5045–44.507 N): `SIR` piattaforma ferroviaria (poligono) e `ITS_FER` «ferroviario» rispondono; `EFE` (asse dei binari) con GetMap vuota in 4 riquadri tra Bologna e Rimini → **non confermato**. Per la fascia di 30 m basta il bordo della piattaforma `SIR`. |
| PRIT 2025 – «Carte_C1 Archi ferroviari RER PRIT2025» | **scaricato e letto**: https://mappegis.regione.emilia-romagna.it/moka/ckan/PRIT/2025/Carte_C1/Carte_C1%20Archi%20ferroviari%20RER%20PRIT2025.zip → `Archi_ferroviari_RER.shp`, **403 archi**, RDN2008/UTM 32N; campi `BINARI` (1/2), `TRAZIONE` (TE/TD), `TIPO_ARCO` (Regionale 1B 144, Nazionale 1B/2B/4B, Alta Velocità, Scalo o Raccordo merci), `VISUALIZZA` (tratta). Distingue **rete regionale (FER) / nazionale (RFI)**, ma è schematico (archi tra stazioni) | 
| Fascia | DPR 753/1980 art. 49: 30 m dalla rotaia più vicina — dal DBTR si misura bene; dal PRIT solo indicativa |
| Licenza | PRIT: cc-by (CKAN); DBTR: CC BY 4.0 |

### 3.3 Aeroporti

- DBTR `ITS_AER_Area_a_servizio_aeroportuale` (Rimini, riquadro 12.60–12.63 E: `D_ty_its: aeroportuale`, fonte «DB Uso del Suolo 2003») e uso del suolo 2023 classi `Fc` aeroporti commerciali, `Fm` militari, `Fs` volo sportivo ed eliporti (CC BY 4.0).
- Vincoli veri (art. 707 Codice della navigazione, mappe di vincolo e piani di rischio): ENAC per aeroporto e PUG (`ZRI_RER = AER`). **Non verificato** un servizio ENAC aperto: resta «segnalazione, verifica ENAC» (le procedure di valutazione ostacoli/abbagliamento sono online ENAC).

### 3.4 Cimiteri (fascia 200 m, art. 338 R.D. 1265/1934)

- DBTR `SUB_Area_ricreativa_o_servizio` con `TY_SUB = 8` «**area cimiteriale**». **Provato**: Certosa di Bologna (riquadro 11.305–11.318 E, 44.494–44.503 N) → 16 risposte «area cimiteriale». CC BY 4.0, WMS (fino a 1:47.000).
- La fascia può essere ridotta dal Consiglio comunale (fino a 50 m): la fascia vigente è nel PUG/PSC (`ZRI_RER = CIM`). Da OSM a DBTR cambia la fonte, non la natura: «segnalazione, verificare la fascia approvata dal Comune».

## 4. Siti contaminati, SIN, cave, discariche e impianti di rifiuti  [VERIFICATO]

**Prima: SIN nazionali + cave ISPRA → ora per l'ER: «Sì» per anagrafe siti (punti), discariche/impianti (punti), cave e discariche (poligoni, da DBTR e uso del suolo); «Parziale» per i perimetri dei siti regionali e per i poli PIAE/PAE.**

### 4.1 Anagrafe regionale dei siti contaminati

| Voce | Valore |
|---|---|
| Dataset | «Elenco dei siti contaminati della Regione Emilia-Romagna» (estratto dall'Anagrafe regionale, GSI 1.1), CKAN `elenco-dei-siti-contaminati-della-regione-emilia-romagna-1523632340215-121` |
| Ente | Regione Emilia-Romagna, DG Cura del territorio e dell'ambiente (CKAN org «DG CTA – Ambiente») |
| Download | https://rernitdatahub.blob.core.windows.net/open-datahub/DS-681/Elenco%20dei%20siti%20contaminati%20della%20Regione%20Emilia-Romagna.csv — **scaricato e letto**: 1.455 siti, CSV `;`, campi `CODICE_REGIONALE, DENOMINAZIONE, STATO, PROVINCIA, COMUNE, ENTE_RESPONSABILE_PROCEDIMENTO, ETRS89_32N_LON, ETRS89_32N_LAT` (coordinate UTM 32N, tutte presenti) |
| Stati | Certificato 468 · Non contaminato 381 · Potenzialmente contaminato 249 · Attivata la bonifica 199 · Contaminato 70 · Da monitorare 59 · Bonificato 15 · Monitoraggio bonifica 14. Rimini: 45 siti (in gran parte distributori carburanti) |
| Data | file `Last-Modified` 29/11/2026 (aggiornamento automatico); metadati CKAN 13/03/2026 |
| Licenza | **cc-by** («Creative Commons Attribuzione») dichiarata nel CKAN — letta |
| Limite | **solo un punto per sito, nessun perimetro**. Utile per «sito in anagrafe entro X m» e per l'idoneità (art. 11-bis: siti bonificati/da bonificare) come «da verificare». Il PUG ha `ZRI_RER = BON` (siti bonificati con limitazioni d'uso) ma non è interrogabile |
| Indicatori | CKAN `indicatori-ambientali-rappresentativi-dello-stato-1523632340216-121` (CSV, cc-by): aggregati, non geografici |

### 4.2 SIN in Emilia-Romagna

- **Fidenza** (D.M. 468/2001; perimetrazione D.M. 16/10/2002, riperimetrato) e **Officina Grande Riparazione ETR di Bologna** (L. 205/2017). **Sassuolo–Scandiano** è stato trasferito alla Regione con D.M. 11/01/2013 (ora sito regionale). Fonte: ISPRA, «Riferimenti normativi per i SIN – dicembre 2025» (https://www.isprambiente.gov.it/it/attivita/suolo-e-territorio/siti-contaminati/riferimenti-normativi-per-sin_dicembre_2025.pdf, letto nella sintesi).
- Perimetri: già nel ramo `claude/fv18-b-rischi` (SIN nazionali). Il portale ISPRA MOSAICO (https://mosaicositicontaminati.isprambiente.it/) **non risponde** dal workspace oggi. Non ho trovato un perimetro regionale del sito Sassuolo–Scandiano: **non verificato**.

### 4.3 Cave (attività estrattive)

| Fonte | Valore |
|---|---|
| DBTR `SSD_Area_estrattiva_o_discarica` (`Ty_ssd` 1 = cava, …) | poligoni, CC BY 4.0, WMS fino a 1:47.000. **Provato** a nord di Bologna (11.30–11.32 E, 44.60–44.62 N): 3 poligoni «cava», fonte «DB Uso del Suolo 2003» (`Data_agg` 31/12/2010) → **datato** |
| Uso del suolo 2023 (sez. 6) | `Qa` aree estrattive attive, `Qi` inattive, `Qq` discariche e depositi di cave, miniere, industrie, `Qc` cantieri e scavi — **anno 2023**, CC BY 4.0, WFS → **fonte migliore per «cava» rilevata** |
| Catasto regionale delle attività estrattive | esiste (L.R. 17/1991; alimentato dall'Agenzia per la sicurezza territoriale e la protezione civile), **non pubblicato** come open data (CKAN «cave», «PIAE», «attività estrattive» → solo idrocarburi) |
| PIAE/PAE (poli estrattivi pianificati) | piani provinciali/comunali in PDF (es. varianti nel portale VIA). **Nessun dataset geografico regionale** trovato → «Parziale/No» |
| Idrocarburi (ARPAE) | REST `ENERGIAImpianti` 11–18: concessioni di coltivazione e stoccaggio, permessi di ricerca, pozzi storici, centrali (CC BY 4.0, agg. 2023) — interferenza mineraria, segnalazione |

### 4.4 Discariche e impianti di gestione rifiuti (ARPAE)

| Voce | Valore |
|---|---|
| Servizio | ArcGIS REST `https://servizi-gis.arpae.it/server/rest/services/Geoportal/RIFIUTIgestione/MapServer` (Query attiva). Layer anno 2024: **18 Discariche (8 punti)**, 0 TMB (5), 9 compostaggio/digestione (23), 27 inceneritori (9), 36 stazioni ecologiche; serie 2016–2024. Campi discariche: `NOME, GESTORE, COMUNE, TIPOLOGIA, AIA, VOL_AUT_MC, TOT_AUT_T, TOT_SMAL_T, STATO, ANNO, X_E32, Y_E32, LONG_WGS84, LAT_WGS84` |
| Download | es. https://servizi-gis.arpae.it/geovistasl/documenti/dwn/RIFIUTI/Discariche_24_E32.zip (e `Trattamento_24`, `Compostaggio_24`, `Inceneritori_23`, `Stazioni_eco_24`) |
| Licenza | **CC BY 4.0** nel CKAN per le serie annuali 2016–2024 (letta); le vecchie schede «aggiornamento 2020» sono «Other (Not Open)» → **usare le serie annuali** |
| AIA | REST `AIAImpianti/MapServer/0` «Impianti autorizzati RER» (**1.187 punti**, categoria IPPC, stato) e `/1` autorizzazione statale (21, dic. 2014). Licenza: non letta per questo servizio (le schede ARPAE dello stesso portale sono CC BY 4.0) → **da verificare** |
| Stabilimenti a rischio di incidente rilevante | CKAN `arpa_rir_impianti_alto_rischio_rer_2026-08-31-220018`: **perimetri** degli stabilimenti (agg. 01/2026), CC BY 4.0, https://servizi-gis.arpae.it/geovistasl/documenti/dwn/RIR/Alto_rischio_rer_01_2026_E32.zip — utile per le aree idonee «stabilimenti» se la regola lo prevede |
| Limite | discariche e impianti sono **punti**; il perimetro delle discariche viene da DBTR `SSD` / uso del suolo `Qu` |
| Altro | «Impianti per i rifiuti urbani» (CKAN `impianti-per-i-rifiuti-urbani-1514911707044-0984`, SHP, cc-by, 2021): più vecchio |

## 5. Impianti FER esistenti, autorizzati o in VIA/PAUR/screening (cumulo)  [VERIFICATO in parte]

**Prima: «Parziale» (Econnextion per comune, portali VIA diversi) → ora per l'ER: FV esistente «Sì» (poligoni 2023 dall'uso del suolo); procedure VIA/screening regionali «Parziale» (elenco con Comune, senza geometrie); FV autorizzato non in VIA «No».**

### 5.1 FV a terra esistente: uso del suolo 2023, classe `Ro` «Impianti fotovoltaici»

- WFS `https://servizigis.regione.emilia-romagna.it/wfs/uso_del_suolo`, `portale_uso_del_suolo:_023_uso_suolo_ed2025`, filtro FES `SIGLA = 'Ro'` → **provato: 1.043 poligoni, 1.997 ha** in tutta la regione (anno 2023; area minima 0,16 ha). CC BY 4.0 (sez. 6).
- Valore: impianti **realizzati** e visibili nell'ortofoto AGEA 2023, con il loro perimetro. Per il cumulo è la base migliore per l'ER (meglio di OSM/TZ-SAM per completezza ufficiale; da tenere **separato** dagli altri archivi come da decisione sul cumulo). Mancano gli impianti costruiti dopo il 2023.

### 5.2 Procedure VIA / screening / PAUR regionali

| Voce | Valore |
|---|---|
| Banca dati | «Banca dati delle Valutazioni ambientali regionali» (ViaVas), Regione Emilia-Romagna, Area VIA e autorizzazioni: https://serviziambiente.regione.emilia-romagna.it/viavasweb/ ; ricerca https://serviziambiente.regione.emilia-romagna.it/viavasweb/ricerca ; scheda `…/viavasweb/ricerca/dettaglio/{id}` |
| Prova | ricerca per titolo «fotovoltaico» (POST con token CSRF di sessione) → **150 procedure** (15 pagine): VIA, screening, «Art. 6 c. 9 – valutazione preliminare», PAUR; es. scheda 6866 «Impianto fotovoltaico "Lugo" 23 MW … Argenta e Portomaggiore (FE)», stato «in corso», protocollo PG.2026.261309 del 17/03/2026, **Comune e Provincia**, 118 elaborati (tavole, anche catastali) |
| Formato | pagine HTML; **nessuna esportazione** CSV/JSON e **nessuna geometria** (la localizzazione è il Comune; le tavole sono PDF) |
| Licenza | **non dichiarata** sulle pagine ViaVas (nessun link a note legali trovato nell'HTML): atti pubblici consultabili; per il riuso dei dati → «non verificato», usare solo conteggi per Comune e link alla scheda |
| Valore | utile per «procedure in corso/concluse nel Comune» nel cumulo (ripartizione per Comune come Econnextion). Le procedure statali (> soglie) sono su https://va.mite.gov.it/ (non verificate qui) |
| Nota | per estrarle serve uno scraping leggero e cortese della lista (15 pagine) e delle schede: da decidere |

### 5.3 Impianti autorizzati (Autorizzazione Unica ARPAE) e altri archivi ARPAE

| Fonte | Valore |
|---|---|
| ARPAE REST `ENERGIAImpianti` | bioenergie (**330 punti**, `AGG_DATI` «luglio 2025», `TIPO_AUTOR` AU D.Lgs. 387/2003, PAS, DIA, AIA; fonte GSE/ARPAE), eolici (48, agg. 2025), idroelettrici, geotermici, termovalorizzatori. **Nessun layer fotovoltaico.** CC BY 4.0 (CKAN, letta); idroelettrici–condotte CC BY-NC 4.0 |
| ARPAE REST `PIANIterritoriali/MapServer/13` «Impianti_fonti_rinn_FC» | **127 impianti** della sola provincia di **Forlì-Cesena** (97 fotovoltaici), AU D.Lgs. 387/2003, atti 2010–2019, stato realizzato/non realizzato → **vecchio e parziale**; licenza non letta |
| Determinazioni AU di ARPAE | pubblicate come atti singoli (https://apps.arpae.it/documento/…), **nessun elenco strutturato** trovato → «No» |
| CKAN «Potenza installata – produzione comunale» (ARPAE) | potenza per Comune e fonte, anno 2020, **CC BY-SA** (attenzione: condivisione allo stesso modo), Google Sheets → aggregato comunale |

→ Per l'ER il cumulo si compone così: **FV realizzato** = uso del suolo 2023 `Ro` (poligoni) + OSM/TZ-SAM per gli anni successivi; **in iter** = ViaVas (conteggio per Comune) + Econnextion; **altre FER** = ARPAE (punti). Nessuna fonte aperta per gli impianti FV autorizzati con PAS/AU senza VIA.


## Cosa resta impossibile (o non aperto) e a chi chiederlo

| Dato | Perché | A chi chiederlo |
|---|---|---|
| Tracciati **MT/BT** e fasce di rispetto calcolate | non pubblicati; i gestori li trasmettono ad ARPAE (L.R. 8/2023, direttiva 13/03/2024) per il catasto CEM | **ARPAE** – catasto regionale CEM (Direzione tecnica, CTR Radiazioni non ionizzanti); **e-distribuzione** per i tracciati; **Terna** per DPA/fasce RTN |
| Tensione delle linee AT del DBTR | attributo non previsto nella classe TEA | Regione, Archivio cartografico (archiviocart@regione.emilia-romagna.it) – o incrocio con OSM |
| Download vettoriale DBTR (TEA, STR, SUB, SSD…) senza credenziali / WFS DBTR | WFS 401; download con login regionale; grandi aree su richiesta | **Archivio cartografico regionale** (estrazione regionale shape/FGDB/PostGIS; la licenza è già CC BY 4.0) |
| Gasdotti (trasporto e distribuzione) | geometrie non pubbliche; classe DBTR TCF non pubblicata | **Snam Rete Gas** (trasporto), distributori locali; Regione per TCF |
| Acquedotti, fognature, zone di rispetto dei pozzi | nessun dato aperto | **Atersir** (elenco gestori), gestori (Hera, Iren, AIMAG…), Regione – Servizio tutela acque |
| Fasce comunali vigenti (Tavola dei vincoli PUG/PSC: `STR, FER, CIM, ELE, GAS, IDR, AER, BON, RIF`) e perimetri dei centri abitati | banca dati PUG su server interno; ~36 Comuni a PUG | **Regione, Settore governo e qualità del territorio** (banca dati PUG, art. 49 L.R. 24/2017) – richiesta di servizio WMS/WFS pubblico |
| Perimetri dei siti contaminati regionali | l'anagrafe è pubblicata solo come punti | **Regione, Settore tutela dell'ambiente ed economia circolare** (anagrafe siti) / ARPAE |
| Poli estrattivi PIAE/PAE e catasto attività estrattive | solo PDF provinciali/comunali | **Agenzia regionale per la sicurezza territoriale e la protezione civile** (catasto) e Province |
| Impianti FV autorizzati (AU, PAS) e procedure VIA con geometria | ViaVas senza export né geometrie; AU solo come atti | **Regione, Area VIA e autorizzazioni** (export ViaVas con Comune, potenza, stato; magari i perimetri) e **ARPAE SAC** (elenco AU FER) |
| Vincoli aeroportuali (art. 707 Cod. nav.) | non verificato un servizio aperto ENAC | **ENAC** / gestori aeroportuali (Bologna, Rimini, Parma, Forlì) |
