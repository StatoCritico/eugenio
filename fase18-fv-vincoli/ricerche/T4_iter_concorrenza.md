# Tappa 4 – iter e concorrenza: ricerca (01/12/2026)

Domande: dove si trovano, in forma riusabile, i progetti FV e agrivoltaici **in VIA** (statale e regionale) e quelli
**autorizzati**; come metterli insieme a Econnextion per comune **senza doppi conteggi**; se la formula dell'**IPC** della
Puglia usata in `cumulo.py` è giusta. Prove fatte dal workspace il 01/12/2026 (alcuni siti regionali qui non rispondono:
vanno riprovati dal server).

## 1. Portale Valutazioni ambientali del MASE

| Voce | Esito |
|---|---|
| Indirizzo | https://va.mite.gov.it (il nome `va.mase.gov.it` il 01/12/2026 non risolve dal workspace: errore di connessione) |
| Ricerca | `/it-IT/Ricerca/ViaTipologia?tipologiaID=38` «Fotovoltaici» (**377 progetti**) e `tipologiaID=41` «Agrivoltaici» (**1.351**); 10 righe per pagina, `&pagina=N`; anche `ViaLibera?Testo=…`, `ViaProcedura`, `ViaTerritorio` e l'elenco delle procedure in corso `/it-IT/Procedure/ViaElenco/<procedura>/…` |
| Scheda | `/it-IT/Oggetti/Info/<id>`: titolo (con la potenza nel testo), tipologia, **Regioni, Province, Comuni**, tabella delle procedure (tipo, codice, **data di avvio, stato**) con i dettagli (date, **esito**, numero del decreto, responsabile del procedimento) |
| API, CSV, open data | **nessuna** (né API né esportazione; su dati.gov.it nessun dataset del MASE sulle procedure VIA, ricerca del 01/12). Le «Statistiche» sono pagine riassuntive |
| Geometrie | **nessuna** nel portale (le tavole e talvolta gli shapefile sono tra i documenti dei singoli progetti, file per file) |
| Licenza | nessuna licenza dichiarata; nel piè di pagina «Copyright M.A.T.T.M 2017. Tutti i diritti riservati» → **solo elaborazioni**, `mostrabile = false`, nessuna riga mostrata (vedi § 7 per il CAD) |
| Potenza | solo nel titolo (MW, MWp, kWp, «potenza in immissione»…): `progetti_via.potenza_da_testo` prende la prima potenza che non riguarda accumuli, idrogeno o aerogeneratori |
| Ripubblicazione aperta | la **Regione Puglia** ripubblica in CC BY 4.0 l'elenco delle procedure statali FER nel suo territorio (dati.puglia.it, dataset `impianti-proposti-via-fer`, XLSX, 670 righe: provincia, comune, stato «Aperto/Trasmesso/Chiuso», fonte, MW; agg. 28/11/2025): utile come controllo, non usato (doppione del MASE) |

Implementato: `python -m fv_vincoli.progetti_via mase` → `progetti_via_mase.sqlite` (~1.730 schede, ~1 ora con 1 s di
pausa). Nessun nome di persona e nessun proponente negli archivi.

## 2. Portali VIA delle regioni e province autonome (censimento)

«Provato» = raggiunto dal workspace il 01/12/2026; «non raggiungibile» = errore di rete dal workspace (riprovare dal server).

| Regione | Portale | Formato | Elenco scaricabile | Licenza | Stato |
|---|---|---|---|---|---|
| Piemonte | **SIVIA** (Sistema informativo VIA) | schede + **servizio WMS/WFS «VIA – geometrie di dettaglio (SIVIA)»** con i progetti di competenza regionale, provinciale e statale (L.R. 40/1998) | sì (WFS, da provare) | scheda RNDT su dati.gov.it: «Progetti sottoposti a VIA e Valutazione d'incidenza (SIVIA)»; CC BY 4.0 indicata come licenza del catalogo, da confermare | **candidato migliore** con geometrie; servizio non ancora provato |
| Valle d'Aosta | appweb.regione.vda.it (banca dati VIA) | pagine | no | non dichiarata | non raggiungibile |
| Lombardia | **SILVIA** (https://www.silvia.servizirl.it) | applicazione web (Angular) | no; nessun dataset VIA su dati.lombardia.it | non dichiarata | provato (risponde), da studiare |
| P.A. Bolzano | ambiente.provincia.bz.it, progetti in corso | pagine | no | non dichiarata | provato |
| P.A. Trento | provincia.tn.it, Servizio autorizzazioni e valutazioni ambientali | pagine | no | non dichiarata | indirizzo cambiato (410) |
| Veneto | regione.veneto.it/web/vas-via-vinca-nuvv, pagine «Progetti <anno>» e «Progetti statali» | pagine annuali (testo) | no | non dichiarata | provato; comune nel testo, raschiabile |
| Friuli Venezia Giulia | regione.fvg.it, valutazione ambientale | pagine | no | non dichiarata | provato |
| Liguria | ambienteinliguria.it; carta «Progetti sottoposti a PAUR, VIA nazionale, VIA regionale e verifica di assoggettabilità» (geometrie dei procedimenti) | servizio cartografico (RNDT) | sì (da provare) | scheda RNDT: CC BY 4.0 del catalogo, da confermare | candidato con geometrie; non provato |
| **Emilia-Romagna** | **ViaVas** (https://serviziambiente.regione.emilia-romagna.it/viavasweb/) | ricerca (POST con token CSRF) + schede | no export | non dichiarata | **implementato** |
| Toscana | sistema GeA, avvisi pubblici (servizi.patti.regione.toscana.it/star-info) e pagine «Verifica di assoggettabilità», «VIA» | pagine | no | non dichiarata | provato |
| Umbria | regione.umbria.it/ambiente/valutazioni-ambientali | pagine | no | non dichiarata | non raggiungibile |
| Marche | regione.marche.it, Valutazioni e autorizzazioni ambientali | pagine | no | non dichiarata | provato |
| Lazio | regione.lazio.it, VIA (registro dei progetti) | pagine e PDF | no | non dichiarata | provato |
| Abruzzo | SRA – Sportello regionale ambiente (sra.regione.abruzzo.it) | applicazione web | no | non dichiarata | non raggiungibile |
| Molise | regione.molise.it, VIA | pagine | no | non dichiarata | non raggiungibile |
| Campania | **viavas.regione.campania.it** (archivio procedure) | ricerca + schede | no | non dichiarata | provato (risponde), candidato per la prossima volta |
| **Puglia** | Portale ambientale (sit.puglia.it) + **anagrafe FER del SIT** (servizio ArcGIS `ImpiantiFERDGR2122`); su dati.gov.it anche «Procedure di VIA e VAS» (CSV CC BY 4.0, ma del Comune di Lecce, solo procedure comunali) | **servizio ArcGIS con geometrie e stato** | sì, via query (1.000 per chiamata) | anagrafe: non dichiarata nel servizio (scheda RNDT «Censimento degli Impianti – FER»: CC BY 4.0 solo come licenza del catalogo); CKAN VIA_FER: CC BY 4.0 | **implementato** (anagrafe) |
| Basilicata | valutazioneambientale.regione.basilicata.it; geoportale RSDI | pagine; RSDI WMS/WFS | da verificare | non dichiarata | **non raggiungibile** (503 / errore) dal workspace |
| Calabria | regione.calabria.it, settore VIA | pagine | no | non dichiarata | indirizzo cambiato (404) |
| Sicilia | **SI-VVI** (si-vvi.regione.sicilia.it) | ricerca + schede | da verificare | non dichiarata | **non raggiungibile** dal workspace |
| Sardegna | portal.sardegnasira.it (procedure VIA) | pagine | no | non dichiarata | provato (home), pagina delle procedure cambiata (404) |

Elenchi in forma riusabile: Puglia (procedure statali in CC BY 4.0 su CKAN; anagrafe FER con geometrie, licenza non
dichiarata), **Piemonte** (SIVIA, servizio WMS/WFS con le geometrie dei progetti in VIA, scheda RNDT) e **Liguria** (carta
dei procedimenti VIA/PAUR, scheda RNDT): per questi due la licenza del dato va confermata (su dati.gov.it la CC BY 4.0 è
quella del catalogo) e i servizi vanno provati; sono i prossimi da implementare perché hanno anche le geometrie. Le altre
regioni pubblicano solo pagine.
Implementati: **MASE**, **ViaVas Emilia-Romagna**, **anagrafe FER Puglia**. Basilicata e Sicilia non erano raggiungibili:
le loro procedure statali (la maggior parte dei grandi FV) sono comunque nel MASE. Prossimi candidati: Campania (ViaVas
campano), Veneto (pagine annuali), Sicilia (SI-VVI, dal server).

## 3. Emilia-Romagna, ViaVas

- `GET /viavasweb/ricerca` (token CSRF e cookie di sessione), `POST` del modulo con `TITOLODESC=voltaic` (prende
  fotovoltaico, agrivoltaico, agrofotovoltaico) → 302 → pagina dei risultati (10 per pagina; il 01/12: **29 pagine**).
- Paginazione: `POST` con `PAGINAZIONE=S`, `PAGINA`, `DAL`, `AL` **e i campi `PAG_*`** (la ricerca si rilegge da
  `PAG_TITOLODESC`, non da `TITOLODESC`: senza, torna il modulo vuoto).
- Scheda `/viavasweb/ricerca/dettaglio/<id>`: Titolo, Stato («in corso», «chiusa», «archiviata»), Tipo procedura,
  Comune, Provincia, «Altre localizzazioni» (`prov. X : A, B, prov. Y : C`), protocollo di attivazione, «Decisioni» con
  l'esito (es. «da assoggettare a screening/VIA», «Archiviazione»). Alcune schede rispondono 500: si ritenta e poi si salta.
- ViaVas elenca **procedure**, non progetti: `unisci_procedure` le riunisce (un comune in comune e potenza entro il 2 %).

## 4. Puglia, anagrafe FER (D.G.R. 2122/2012)

- `https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/ImpiantiFERDGR2122/MapServer/2` «FOTOVOLTAICO – Area
  Impianti»: **3.719** poligoni; campi `ID_AUTOR`, `TIPO_AUTORIZZAZIONE` (DIA, AU_PRE, AU_POST), `STATO_PRATICA_AUTORIZZAZIONE`,
  `STATO_IMPIANTO`, `TIPO/STATO_PROCEDIMENTO_VIA`, `IMPATTO` (REALIZZATO, AUTORIZZATO, CANTIERIZZATO, VALUTAZIONE…).
  Il 01/12: realizzati 3.228, autorizzati o in cantiere 295, in valutazione 158, annullati 37.
- Il servizio **ignora `resultOffset`** (rimanda sempre la prima pagina): si scarica a pagine per `OBJECTID` crescente.
  Il server chiude a volte la connessione: 4 tentativi per pagina.
- Altri servizi utili non usati: `ImpiantiFER` (AU telematica e pre-telematica con cavidotti, DIA), `ImpiantiFERNotDGR2122`,
  `FERAreeNonIdonee` (aree non idonee del R.R. 24/2010: servirebbero per togliere le aree non idonee dall'AVA dell'IPC).
- Licenza: il servizio non la dichiara; la scheda RNDT «Censimento degli Impianti – FER» (r_puglia:f7189d9b-…) su
  dati.gov.it riporta CC BY 4.0 come `source_catalog_license` (licenza del **catalogo** dei metadati, non del dato) →
  per prudenza **solo elaborazioni**. Altri dati del SIT Puglia sono IODL 2.0: **da chiedere** alla Regione.

## 5. Econnextion e doppi conteggi

Econnextion (Terna) dà, per comune e stato dell'iter di connessione, i MW di **tutte** le richieste FER (anche dei piccoli
impianti senza VIA); i progetti in VIA ne sono in larga parte un sottoinsieme (per la VIA serve già la soluzione di
connessione: STMG accettata). Gli autorizzati pugliesi sono in Econnextion come STMD/contratti o nulla osta. Regola scelta
(`concorrenza.py`): **per comune il massimo tra le fonti** (Econnextion, VIA, anagrafe Puglia), non la somma; i comuni
contano per la quota della superficie dentro la fascia; un progetto VIA su più comuni si divide in parti uguali; un progetto
nel MASE e in un portale regionale (stesso comune, potenza ±2 %) conta una volta; VIA favorevoli da più di 5 anni non
contano (efficacia del provvedimento, art. 25 c. 5 D.Lgs. 152/2006: probabilmente realizzati o decaduti). È una stima per
difetto. Pesi di maturità indicativi (Econnextion: quelli di `econnextion.PESI_STATO`; VIA in corso 0,20, preliminare
0,10, favorevole 0,35; Puglia in valutazione 0,20, autorizzato 0,60).

## 6. IPC della D.G.R. Puglia 2122/2012 e D.D. 162/2014

- Il **testo ufficiale sul BURP non l'ho trovato** (ricerche sul sito del BURP e in rete senza risultato utile).
- Letti invece tre stralci della D.D. 162/2014 riprodotti in relazioni di VIA sul portale del MASE (documenti
  https://va.mite.gov.it/File/Documento/756742, …/775866, …/1012963): Criterio A «impatto cumulativo tra impianti
  fotovoltaici», S_i superficie dell'impianto in valutazione, R = (S_i/π)^½, **R_AVA = 6 R dal baricentro dell'impianto**,
  AVA = π R_AVA² − aree non idonee (R.R. 24/2010), **IPC = 100 × S_IT / AVA**, S_IT = Σ superfici degli impianti FV
  appartenenti al dominio (par. 2: realizzati, autorizzati, in corso di autorizzazione), soglia 3.
- In tutte e tre le relazioni S_IT **non comprende l'impianto in valutazione** (es. S_i = 544.726 m², S_IT = 73.160 m²,
  IPC 0,38). `cumulo.py` lo sommava: **corretto** (`valore` senza, `valore_con_progetto` con l'impianto, come lettura
  prudente).
- Dove c'è l'archivio `impianti_fer_puglia.sqlite` S_IT comprende anche gli autorizzati e quelli in valutazione
  dell'anagrafe (unione delle superfici con OSM e TZ-SAM, senza la parte sul terreno): l'IPC diventa molto più vicino a
  quello delle relazioni. Le aree non idonee non si tolgono ancora dall'AVA (l'IPC vero è più alto): con il servizio
  `FERAreeNonIdonee` si potrebbe fare.
- **Solo in Puglia** nella pagina e nella relazione: è una regola pugliese; altrove un numero con una «soglia 3»
  sembrerebbe un limite che non esiste. Nella risposta JSON resta per tutti con `applicabile = false`.

## 7. Da decidere con Paolo

1. **Licenze**: MASE («tutti i diritti riservati»), ViaVas e anagrafe Puglia (non dichiarate) usati solo per numeri.
   L'art. 52 c. 2 del CAD (D.Lgs. 82/2005) dice che i dati pubblicati dalle PA senza licenza espressa sono aperti; il
   MASE però scrive «tutti i diritti riservati». Proposta: lettere al MASE (DG Valutazioni ambientali), alla Regione
   Emilia-Romagna (Area VIA) e alla Regione Puglia (SIT/Sezione Transizione energetica) per una licenza aperta (CC BY 4.0);
   la Puglia ripubblica già in CC BY 4.0 le procedure statali.
2. **Pesi di maturità** di VIA e anagrafe (sopra) e la regola dei 5 anni.
3. Se esportare i numeri della concorrenza anche nel CSV (ora solo pagina e PDF).

## 8. Prove con i dati veri (workspace, 01/12/2026; archivi in `/home/claude/dati_tappe/T4/`, non nel repository)

- **ViaVas ER**: 29 pagine di risultati per «voltaic» (~290 procedure, tolte le «VIA ministeriali» che sono pareri sulle
  procedure statali), riunite in **222 progetti**: in corso 32, favorevoli 123, solo fase preliminare 26, negativi o
  archiviati 41; 116 senza potenza nel titolo (soprattutto i più vecchi: contano nel numero, non nei MW); 101 comuni,
  4 nomi di comuni fusi poi aggiunti alla tabella `FUSI`.
- **MASE**: prova su 737 schede (il resto si stava scaricando: il sito risponde in 1–6 s): in corso 237, favorevoli 309,
  preliminari 2, negativi/archiviati 126, **sconosciuti 63** (VIA «Conclusa» con il numero del decreto ma senza il campo
  «Esito»: non si contano); 5 senza potenza; 423 comuni, tutti abbinati ai codici ISTAT.
- **Anagrafe FER Puglia**: 3.750 elementi (3.719 poligoni, alcuni spezzati sulla griglia): realizzati 3.228, autorizzati o
  in cantiere 295, in valutazione 158, annullati 37.
- **Econnextion**: 2.739 righe, 1.520 del solare (138 GW), aggiornamento del 31/10/2026.
- Concorrenza attorno a Lugo (ER, 11,80 E 44,42), fasce 1–20 km: entro 20 km 26 comuni, stima 956 MW (Econnextion
  prevale in 9 comuni, la VIA in 4), 29 progetti in VIA. Attorno a Cerignola (FG): entro 20 km 20 comuni, stima 3.826 MW
  (tutta da Econnextion: in Puglia le richieste di connessione superano di molto i progetti in VIA), 85 progetti in VIA
  per 807 MW, 23 poligoni autorizzati o in valutazione dell'anagrafe (984 MW stimati). Tempo: ~0,5 s.

**Aggiornamento 02/12/2026 (decisioni di Paolo D1, D2, D4)**: tolti i pesi di maturità e la stima pesata (solo totali
lordi per stato); VIA favorevoli di più di 5 anni ed esito non noto in righe a parte, fuori dal totale; concorrenza nel
CSV con i soli numeri aggregati.
