# Ulteriori contesti paesaggistici (UCP) del PPTR Puglia e fotovoltaico a terra (02/12/2026)

Decisione di Paolo del 02/12/2026: gli UCP (art. 143 c. 1 lett. e D.Lgs. 42/2004) non si trattano più tutti come
«condiziona» (strato unico `pug_pptr_ucp` della tappa 3b), ma per **tipo di contesto**, secondo le misure di
salvaguardia e utilizzazione delle NTA del PPTR e l'elaborato 4.4.1 (linee guida sugli impianti FER):

| Caso nelle NTA | Effetto «norma» | Effetto «prudente» | Strato del registro |
|---|---|---|---|
| impianti FER (FV a terra) dichiarati **non ammissibili** | esclude | esclude | `pug_pptr_ucp_esclude` |
| ammessi **a condizioni** o solo con l'accertamento di compatibilità | condiziona | esclude | `pug_pptr_ucp_condiziona` |
| **nessun limite specifico** per gli impianti | segnala | segnala | `pug_pptr_ucp_segnala` |

Codice: `fv_vincoli/regioni/puglia.py` (tabella `UCP_CONTESTI`, funzioni `contesto_ucp`, `dividi_ucp`, `ripartisci_ucp`);
prove: `tests/test_ucp_puglia.py`.

## 1. Fonti lette

| Fonte | Indirizzo | Note |
|---|---|---|
| NTA del PPTR (elaborato 2) | https://www.sit.puglia.it/ProcedimentiAmministrativi/DownloadFilePPTRApprovato?idFile=2 (stesso file su https://pugliacon.regione.puglia.it/documents/96721/884901/02_Norme+tecniche+di+attuazione.pdf/f58a8842-c260-51ad-d7c9-fcedfbb962a5) | 81 pagine, file del 11/03/2015 (stessa impronta MD5 sui due siti, letto il 02/12/2026). È il testo che il SIT pubblica fra gli elaborati del «PPTR approvato». |
| Elaborato 4.4.1 parte seconda «Componenti di paesaggio e impianti di energie rinnovabili» | https://www.sit.puglia.it/ProcedimentiAmministrativi/DownloadFilePPTRApprovato?idFile=131 | Tabelle «tipologia FER → impianti ammissibili» per ogni componente (22 MB). Parte prima: `idFile=130`. |
| Servizio SIT del PPTR | https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/PPTR_APPROVATO/MapServer | Gruppo più recente «PPTR aggiornato alla DGR 1155/2026» (strati 2–64), letto il 02/12/2026. |
| Aggiornamenti del PPTR (art. 104 NTA) | es. DGR 1112/2025: https://pugliacon.regione.puglia.it/documents/96721/797101/DEL_1112_2025.pdf/932638c9-3230-7bbf-a792-23a27d668d6e | Rettifiche e aggiornamenti **cartografici** (fino alla DGR 1155/2026 del servizio); nessuna modifica del testo delle NTA trovata. |
| L.R. Puglia 24/11/2026 n. 26 | https://burp.regione.puglia.it/documents/20135/2860041/LR_26_2026.pdf/89dcebb7-d137-7582-0bcc-0d834d741df8?version=1.0&t=1795707548865 | Art. 1 c. 12: le disposizioni del PPTR prevalgono sugli strumenti urbanistici (art. 145 c. 3 del Codice); art. 1 c. 2: aree idonee «compatibili con il PPTR». Non cambia gli UCP. |
| TAR Puglia, Bari, sent. 992/2024 | https://www.osservatorioagromafie.it/wp-content/uploads/sites/40/2024/09/tar-bari-992-2024.pdf | Diniego confermato: l'impianto FV «non rientra tra gli impianti fotovoltaici ammissibili» negli UCP «Paesaggi rurali» secondo l'elaborato 4.4.1 parte seconda. |
| TAR Puglia, Lecce, ord. cautelare 06/03/2025 (Matino) | https://www.doctrine.it/decisions/ittar8m9rpq30coi57y | PAS per FV a terra da 4 MWp in UCP «Paesaggi rurali»: per la 4.4.1 sono ammissibili solo impianti FV sugli edifici. |
| TAR Puglia, Lecce, sent. 248/2022 | citata in https://va.mite.gov.it/File/Documento/644457 | La 4.4.1 riguarda il FV «tradizionale», non l'agrivoltaico: orientamento poi rivisto da altre sezioni (vedi https://cris.unibo.it/retrieve/276f797c-a1ba-4fdf-b4fc-ef7380b3b606/GIOIA_PNRR-agrivoltaico-e-uso-ibrido-della-terra_DEF.pdf). Giurisprudenza non univoca sull'agrivoltaico. |

**Come leggere la formula ricorrente.** Quasi tutte le misure di salvaguardia degli UCP elencano fra gli interventi «non
ammissibili» la realizzazione e l'ampliamento di impianti per la produzione di energia, «fatta eccezione per gli
interventi indicati nella parte seconda dell'elaborato del PPTR 4.4.1». Per il fotovoltaico la parte seconda ammette,
per ogni componente: impianti **sugli edifici** (integrati, su tetti piani, senza nuove opere di connessione in molti
contesti) e, **solo in alcuni contesti e siti**, moduli a terra fino a 3 kW, 20 kW (coni visuali, fascia B) o 200 kW
(coni visuali, fascia C; alcuni siti di rilevanza naturalistica, fra cui «Murgia Alta», solo in aree agricole e con un
piano di miglioramento aziendale approvato). Nella maggior parte dei contesti (versanti, lame, grotte, boschi, aree
umide, prati e pascoli, stratificazione insediativa, paesaggi rurali…) **nessun FV a terra**, nemmeno piccolissimo:
dettaglio contesto per contesto nel § 2-bis (ricontrollato sull'elaborato il 02/12/2026, decisione DI). Un impianto FV a terra di primo controllo (centinaia di kWp o più) non
rientra in nessuna eccezione → **esclude** in tutte e due le letture.

Tutti gli UCP richiedono comunque l'**accertamento di compatibilità paesaggistica** per gli interventi che modificano lo
stato dei luoghi (NTA art. 89 c. 1 lett. b.1; art. 91: parere obbligatorio e vincolante, 60 giorni).

## 2. Tabella per tipo (strati UCP del gruppo «PPTR aggiornato alla DGR 1155/2026»)

Testo parafrasato; fra virgolette solo frasi brevi. «4.4.1 p. 2» = elaborato 4.4.1 parte seconda.

| Strato SIT (id) | Tipo (`contesto`) | Articolo NTA | Cosa dicono NTA e 4.4.1 p. 2 per il FV a terra | Effetto | Certezza |
|---|---|---|---|---|---|
| Versanti (14) | versanti | art. 53 c. 2 lett. a5 | impianti di energia non ammissibili salvo 4.4.1 p. 2; la 4.4.1 ammette solo FV sugli edifici | esclude | alta |
| Lame e gravine (8) | lame_gravine | art. 54 c. 2 lett. a6 | come sopra; 4.4.1: solo FV sugli edifici | esclude | alta |
| Grotte (13) | grotte | art. 55 c. 2 lett. a5 | come sopra (fascia di 100 m); 4.4.1: solo FV sugli edifici | esclude | alta |
| Geositi (fascia tutela) (10) | geositi | art. 56 c. 2 lett. a5 | impianti di energia non ammissibili, **senza eccezioni**; 4.4.1: «non è ammessa» nessuna tipologia | esclude | alta |
| Inghiottitoi (11) | inghiottitoi | art. 56 c. 2 lett. a5 | come i geositi | esclude | alta |
| Cordoni dunari (12) | cordoni_dunari | art. 56 c. 2 lett. a5 | come i geositi | esclude | alta |
| Doline (9) | doline | artt. 50 c. 3, 52 c. 2; 89, 91 | definite UCP, ma **nessuna misura di salvaguardia propria**: l'art. 52 estende la disciplina dei geositi solo alle «ulteriori doline» proposte dagli enti locali; resta l'accertamento | condiziona | bassa |
| Sorgenti (21) | sorgenti | art. 48 c. 2 lett. a6 | impianti di energia non ammissibili, senza eccezioni; 4.4.1: nessuna tipologia | esclude | alta |
| Reticolo idrografico di connessione della R.E.R. (22) | reticolo_rer | art. 47 c. 2–3 lett. b3 | nessun divieto esplicito: sono **ammissibili**, con accertamento, gli impianti «così come indicati» nella 4.4.1 p. 2 (per il FV: sugli edifici); il FV a terra non è fra quelli indicati | condiziona | media |
| Aree di rispetto dei boschi (29) | rispetto_boschi | art. 63 c. 2 lett. a5 | non ammissibili salvo 4.4.1 p. 2 (solo FV sugli edifici) | esclude | alta |
| Aree umide (30) | aree_umide | art. 65 c. 2 lett. a8 | come sopra | esclude | alta |
| Prati e pascoli naturali (31) | prati_pascoli | art. 66 c. 2 lett. a6 | come sopra (in tutte le zone omogenee rurali, c. 5) | esclude | alta |
| Formazioni arbustive in evoluzione naturale (32) | formazioni_arbustive | art. 66 c. 2 lett. a6 | come sopra | esclude | alta |
| Siti di rilevanza naturalistica (37) | siti_rilevanza_naturalistica | art. 73 c. 4 lett. a2 | non ammissibili salvo 4.4.1 p. 2: FV sugli edifici; a terra ≤ 3 kW **solo in alcuni siti**, ≤ 200 kW in altri (es. Murgia Alta, solo in aree agricole con piano di miglioramento aziendale), nessuno in altri ancora (§ 2-bis) | esclude | alta |
| Aree di rispetto dei parchi e delle riserve regionali (38) | rispetto_parchi | art. 72 c. 2 lett. a2 | non ammissibili salvo 4.4.1 p. 2 (fascia di 100 m se non c'è l'area contigua): a terra ≤ 3 kW solo per alcuni parchi regionali (§ 2-bis) | esclude | alta |
| a – siti interessati da beni storico culturali (47) | stratificazione_siti | art. 81 c. 2 lett. a2, a4 | non ammissibili nuove costruzioni e impianti «di qualsiasi specie» e impianti di energia salvo 4.4.1 (solo FV sugli edifici); vale nelle zone omogenee rurali | esclude | alta |
| b – aree appartenenti alla rete dei tratturi (48) | stratificazione_tratturi | art. 81 c. 2 lett. a2, a4 | come sopra | esclude | alta |
| c – aree a rischio archeologico (49) | rischio_archeologico | art. 81 c. 3 bis–3 ter | nessun divieto per gli impianti: prima di scavi e movimenti di terra servono **saggi archeologici** con nulla osta della Soprintendenza | condiziona | alta |
| Rete tratturi (51) – area di rispetto | rispetto_tratturi | art. 82 c. 2 lett. a2, a4 | come l'art. 81 (fascia 100 m reintegrati / 30 m non reintegrati) | esclude | alta |
| Siti storico culturali (52) – area di rispetto | rispetto_siti_storico_culturali | art. 82 c. 2 lett. a2, a4 | come sopra (fascia 100 m) | esclude | alta |
| Zone interesse archeologico (53) – area di rispetto | rispetto_zone_archeologiche | art. 82 c. 2 lett. a2, a4 | come sopra (attorno alle zone archeologiche art. 142 lett. m) | esclude | alta |
| Città consolidata (54) | citta_consolidata | artt. 76 c. 1, 77, 78 | solo indirizzi e direttive per gli enti locali | condiziona (DF: accertamento art. 89) | alta |
| Paesaggi rurali (55) | paesaggi_rurali | art. 83 c. 2 lett. a4 | non ammissibili salvo 4.4.1 p. 2 (solo FV sugli edifici); confermato da TAR Bari 992/2024 e TAR Lecce 2025 | esclude | alta |
| Luoghi panoramici (poligoni) (59) | luoghi_panoramici | artt. 85 c. 3, 86, 87 | solo indirizzi e direttive: le misure dell'art. 88 valgono per i soli coni visuali | condiziona (DF: accertamento art. 89) | media |
| Strade a valenza paesaggistica (poligoni) (61) | strade_valenza_paesaggistica | artt. 85 c. 1, 86, 87 | come sopra | condiziona (DF: accertamento art. 89) | media |
| Strade panoramiche (poligoni) (63) | strade_panoramiche | artt. 85 c. 2, 86, 87 | come sopra | condiziona (DF: accertamento art. 89) | media |
| Coni visuali (64) | coni_visuali | artt. 85 c. 4, 88 c. 2 lett. a4 | non ammissibili salvo 4.4.1 p. 2, che distingue tre fasce di intervisibilità: A (FV a terra ≤ 3 kW), B (≤ 20 kW), C (≤ 200 kW). Il servizio non distingue le fasce | esclude | media |
| Vincolo idrogeologico (23) | — | — | resta nello strato a parte `pug_pptr_vincolo_idrogeologico` (gruppo rischi, condiziona) | — | — |

Strati di punti e linee (luoghi panoramici, strade) non si usano: si usano i poligoni. Un contesto nuovo che compaia in un
aggiornamento del servizio (nome non in tabella) va nell'archivio «condiziona» con `contesto = "altro"` e un avviso nel
registro di costruzione (`contesti_non_classificati` nella tabella `info`): scelta prudente fino alla lettura delle NTA.

## 2-bis. Soglie della 4.4.1 parte seconda per il FV a terra (ricontrollate il 02/12/2026, decisione DI)

Elaborato 4.4.1 «Componenti di paesaggio e impianti di energie rinnovabili», parte seconda (febbraio 2015, 37 pagine),
scaricato il 02/12/2026 dal SIT (`DownloadFilePPTRApprovato?idFile=131`, 22 MB) e letto pagina per pagina (testo estratto
con pdftotext). «p.» = pagina del PDF; il numero stampato in fondo alla pagina è uno in meno. Per ogni componente la
tabella «tipologia FER → impianti ammissibili»; qui solo la riga **fotovoltaico con moduli ubicati al suolo**. Il codice
(`regioni/puglia.py`, `SOGLIE_UCP_KW` e `SOGLIE_UCP_SITI`, funzione `soglia_ucp_kw`) segue questa tabella.

| Componente (paragrafo dell'elaborato) | p. | FV a terra ammesso | Prima (D19.4) | Ora |
|---|---|---|---|---|
| 6.1.1 UCP Versanti; Lame e gravine; Grotte (100 m) | 3–4 | nessuno (solo edifici) | 0 | 0 |
| 6.1.1 UCP Geositi, Inghiottitoi, Cordoni dunari | 4 | nessuna tipologia di impianto | 0 | 0 |
| 6.1.2 BP costa, laghi, fiumi; UCP Reticolo RER (100 m) | 5 | nessuno (solo edifici) | 0 | 0 |
| 6.1.2 UCP Sorgenti | 5 | nessuna tipologia di impianto | 0 | 0 |
| 6.2.1 BP Boschi e UCP Area di rispetto dei boschi | 6 | nessuno (solo edifici) | 0 | 0 |
| 6.2.1 UCP Zone umide, Prati e pascoli, Formazioni arbustive | 7 | nessuno (solo edifici) | 0 | 0 |
| 6.2.2 BP Parchi nazionali (A Gargano, B Alta Murgia) | 8–9 | ≤ 3 kW | (BP, non UCP) | (BP, non UCP) |
| 6.2.2 Riserve naturali statali (C) | 10 | nessuno | — | — |
| 6.2.2 Parchi e riserve regionali e **UCP area di rispetto (100 m)**: D Palude del Conte, Lama Balice, Fiume Ofanto, Dune costiere, Porto Selvaggio, Punta della Contessa | 10 | nessuno | 3 | **0** |
| idem, E Isola di S. Andrea e Punta Pizzo, Costa Otranto–S. Maria di Leuca e Bosco di Tricase, Litorale di Ugento, Bosco delle Pianelle, Litorale tarantino orientale | 11 | ≤ 3 kW | 3 | 3 |
| idem, F Medio Fortore | 11 | ≤ 3 kW | 3 | 3 |
| idem, G Terra delle Gravine | 12 | ≤ 3 kW | 3 | 3 |
| idem, H Bosco Incoronata; I Bosco e Paludi di Rauccio | 13 | nessuno | 3 | **0** |
| idem, L Bosco di Cerano, Bosco di Santa Teresa e Lucci, Laghi di Conversano e Gravina di Monsignore, Palude la Vela | 14 | nessuno | 3 | **0** |
| 6.2.2 **UCP Siti di rilevanza naturalistica – SIC**: A Isola e Lago di Varano, Valle Fortore–Occhito, Valle del Cervaro e Bosco dell'Incoronata, Valle Ofanto–Capaciotti, Torre Colimena | 14 | ≤ 3 kW | 3 | 3 |
| SIC B Monte Cornacchia–Bosco Faeto, Monte Sambuco, Murgia dei Trulli, Mar Piccolo, Litorale di Ugento, Alimini, Palude del Conte e Punta Prosciutto, Porto Cesareo, Litorale Gallipoli, Isola Sant'Andrea, Manacore del Gargano | 15 | ≤ 3 kW; ≤ 200 kW su aree agricole con piano di miglioramento aziendale | 3 | **200** (con la condizione nella nota) |
| SIC C Monte Saraceno, Lesina e Foce del Fortore, Monte Calvo–Piana di Montenero, Bosco Quarto–Monte Spigno, Bosco Difesa Grande, Valloni e Steppe Pedegarganiche | 15–16 | ≤ 3 kW | 3 | 3 |
| SIC D Valloni di Mattinata–Monte Sacro, Isole Tremiti, Bosco di Mesola, Masseria Torre Bianca, Punta della Contessa | 16 | ≤ 3 kW | 3 | 3 |
| SIC E Testa del Gargano, Torre Uluzzo | 17 | nessuno (solo edifici) | 3 | **0** |
| SIC F (lungo elenco di boschi e siti costieri del Salento e del Brindisino: Pineta Marzini, Bosco Jancuglia, Rauccio, Le Cesine, Torre Guaceto…) | 17 | nessuno (solo edifici) | 3 | **0** |
| SIC G Zone umide della Capitanata | 18 | ≤ 3 kW | 3 | 3 |
| SIC H Accadia–Deliceto; I Grotte di Castellana, Montagna Spaccata e Rupi di San Mauro | 19–20 | ≤ 3 kW; ≤ 200 kW con piano aziendale | 3 | **200** |
| SIC L Murgia Alta | 21 | ≤ 3 kW; ≤ 200 kW con piano aziendale | 200 | 200 |
| SIC M Murgia di Sud Est | 22 | ≤ 3 kW; ≤ 200 kW con piano aziendale | 3 | **200** |
| SIC N Costa Otranto–S. Maria di Leuca, Palude dei Tamari, Torre Inserraglio, Bosco Curtiprezzi | 23 | ≤ 3 kW | 3 | 3 |
| SIC O Area delle Gravine | 24 | ≤ 3 kW; ≤ 200 kW con piano aziendale | 3 | **200** |
| SIC P Foresta Umbra | 25 | nessuno (solo edifici) | 3 | **0** |
| **UCP Siti di rilevanza naturalistica – ZPS**: A Laghi di Lesina e Varano, Paludi del Golfo di Manfredonia, Isole Tremiti | 26 | ≤ 3 kW | 3 | 3 |
| ZPS B Le Cesine, Punta della Contessa, Torre Guaceto | 26 | nessuno (solo edifici) | 3 | **0** |
| ZPS C Promontorio del Gargano, Alta Murgia | 27 | ≤ 3 kW; ≤ 200 kW con piano aziendale | 3 (200 per Alta Murgia) | **200** |
| ZPS D Area delle Gravine | 28 | ≤ 3 kW; ≤ 200 kW con piano aziendale | 3 | **200** |
| ZPS E Litorale di Gallipoli, Isola di Sant'Andrea | 29 | ≤ 3 kW | 3 | 3 |
| 6.3.1 BP Immobili e aree di notevole interesse pubblico | 30 | nessuno (solo edifici) | — | — |
| 6.3.1 UCP Testimonianze della stratificazione insediativa e aree di rispetto; BP zone di interesse archeologico | 31 | nessuno (solo edifici) | 0 | 0 |
| 6.3.1 UCP Paesaggi rurali | 32 | nessuno (solo edifici) | 0 | 0 |
| 6.3.2 **UCP Coni visuali**, fascia A (tutti i coni) | 33 | ≤ 3 kW | 3 | 3 |
| coni visuali, fascia B (A Castel del Monte; B Canne della Battaglia, Lucera, Castel Fiorentino, … Castello di Oria) | 34 | ≤ 20 kW | (fasce non distinte) | 3 (la più severa, D19.5) |
| coni visuali, fascia C (stessi coni) | 35–36 | ≤ 200 kW | (fasce non distinte) | 3 (la più severa) |

**Correzioni rispetto al 02/12 mattina (D19.4)**: prima 3 kW per **tutti** i siti di rilevanza naturalistica e per
**tutte** le aree di rispetto dei parchi (200 kW solo per «Murgia Alta»). Ora la soglia dipende dal sito: **0** (solo FV
sugli edifici) nei SIC E, F, P, nella ZPS B e nelle aree di rispetto dei parchi regionali D, H, I, L; **200 kW** (con
la condizione del piano di miglioramento aziendale) anche nei SIC B, H, I, M, O e nelle ZPS C, D; 3 kW negli altri.
Un sito che non si riconosce dal nome dell'elemento (campo `DENOMINAZI` del SIT, dopo «:») ha soglia 0, per prudenza;
se il nome compare in più tabelle (un SIC e una ZPS dello stesso luogo) vale la soglia più bassa. Nei contesti non
elencati nella tabella del codice (tutti gli altri UCP che escludono) la soglia è 0, come già prima. Città consolidata,
luoghi panoramici e strade a valenza paesaggistica o panoramiche (contesti senza misure di salvaguardia sugli impianti)
non hanno una tabella nella 4.4.1: per loro vale DF (condiziona).

Limiti: l'abbinamento si fa sul nome (i nomi del SIT sono quelli di Natura 2000, es. «Murgia Alta» IT9120007, «Bosco
Difesa Grande» IT9120008); i nomi dei parchi nelle aree di rispetto del SIT non sono stati visti nei campioni (archivio
di prova solo nella Murgia): da controllare sul server con un terreno vicino a un parco regionale.

## 3. Archivi

Un solo scarico del gruppo PPTR più recente (`righe_pptr("ucp")`), poi tre archivi `pug_pptr_ucp_esclude.sqlite`,
`pug_pptr_ucp_condiziona.sqlite`, `pug_pptr_ucp_segnala.sqlite` (formato del CONTRATTO § 2). Ogni elemento ha negli
attributi `contesto`, `articolo_nta`, `effetto_nta`, `certezza` (oltre a comune, norma, codice). `--solo pug_pptr_ucp`
vale ancora e costruisce i tre archivi. `python -m fv_vincoli.regioni.puglia ripartisci-ucp --dest DIR` costruisce i tre
archivi dal vecchio `pug_pptr_ucp.sqlite` senza rete.

Prova sul riquadro della tappa 3b (16,40–16,65 E × 40,75–40,95 N, 1.605 elementi): esclude 1.509, condiziona 94
(doline 70, reticolo RER 24), segnala 2 (città consolidata di Altamura e Gravina).

## 4. Prova sul terreno della Murgia (02/12/2026)

Altamura A225 Fg. 123 p.lla 15 (3,17 ha), 900 kWp, CER; archivi della Puglia della tappa 3b (strati nazionali assenti),
codice di questo ramo; «prima» = registro con lo strato unico `pug_pptr_ucp` (condiziona/condiziona), «dopo» = tre strati.
Esiti in `/home/claude/dati_tappe/UCP/prove/` (fuori dal repository).

| | Prima | Dopo |
|---|---|---|
| Strato UCP che tocca il terreno | `pug_pptr_ucp` interferenza 100 %, condiziona / condiziona | `pug_pptr_ucp_esclude` interferenza 100 %, esclude / esclude (Siti di rilevanza naturalistica «Murgia Alta», NTA art. 73; Aree di rispetto dei boschi, NTA art. 63) |
| Superficie utilizzabile (norma / prudente) | 25.412 / 25.412 m² | 0 / 0 m² |
| Potenza installabile | 1.815 kWp | 0 kWp |
| Giudizio (norma / prudente) | da verificare / da verificare | non fattibile / non fattibile |
| Classe di idoneità | da verificare | da verificare |

Coerente con il dato di fatto: il sito «Murgia Alta» (IT9120007) è anche ZSC/ZPS di Natura 2000, che EuGEnio esclude già
quando l'archivio nazionale c'è.

## 5. Decisioni aperte per Paolo

**Decise il 02/12/2026 (D19)**: 1 doline «esclude» sempre; 2 reticolo RER «esclude» sempre; 3 contesti senza misure
segnala / prudente condiziona, poi (12:14–12:23, **DF**) «condiziona» in tutte e due le letture, minimo di legge
(accertamento art. 89); 4 potenza dell'utente con le soglie della 4.4.1 (`puglia.SOGLIE_UCP_KW`, per sito
`SOGLIE_UCP_SITI` dopo il ricontrollo **DI**, § 2-bis); 5–7 esclude con la nota (allegato 2); 8 in DA_FARE. Il testo
sotto è quello della ricerca, prima delle decisioni.

1. **Doline** (nessuna misura di salvaguardia propria): messe in «condiziona» (prudente «esclude») per l'accertamento
   obbligatorio; in alternativa «segnala» o, più severo, «esclude» come i geositi (art. 52 c. 2).
2. **Reticolo idrografico della RER** (art. 47): nessun divieto esplicito, ma la 4.4.1 per questo contesto elenca solo il
   FV sugli edifici. Messo in «condiziona» / prudente «esclude»; si può portare a «esclude».
3. **Contesti senza misure** (città consolidata, luoghi panoramici, strade): «segnala» come da decisione, ma
   l'accertamento di compatibilità (art. 89 c. 1 lett. b.1) resta obbligatorio: valutare «segnala / condiziona».
4. **Impianti piccolissimi**: le eccezioni della 4.4.1 (a terra ≤ 3 kW; ≤ 20 kW coni fascia B; ≤ 200 kW coni fascia C e
   alcuni siti naturalistici con piano aziendale) sono solo nella nota. Si potrebbe passare a «condiziona» sotto una soglia
   di potenza; con le potenze tipiche della pagina non serve.
5. **Coni visuali**: il servizio non distingue le fasce A, B, C (certezza media).
6. **Agrivoltaico**: alcune sentenze del TAR Lecce (2022) hanno escluso l'agrivoltaico dalla 4.4.1; orientamento poi
   rivisto. Oggi «esclude» anche con la casella agrivoltaico: confermare.
7. **Artt. 81–82** valgono nelle zone omogenee a destinazione rurale alla data del PPTR: in zona urbanistica non rurale
   l'esclusione può non valere (EuGEnio non legge le zone dei PRG/PUG).
8. **Testo delle NTA**: letto il file del 2015 pubblicato dal SIT come elaborato del PPTR approvato; non ho trovato
   varianti del testo (gli aggiornamenti dell'art. 104 sono cartografici). Da ricontrollare se la Regione pubblica un testo
   coordinato.
