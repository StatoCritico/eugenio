# Tappa 1 – prove su dati veri (Murgia e Rimini, 01/12/2026)

Prima prova della fase 18 su **archivi veri** invece dei campioni sintetici. Archivi costruiti nel workspace con i comandi
dei moduli, ritagliati su due zone di prova (riquadro di ±0,45° di longitudine e ±0,33° di latitudine, ~36 km, così il
cumulo arriva a 30 km dal bordo del terreno): **Murgia** attorno a 40,80 N 16,45 E (Gravina in Puglia, Altamura) e
**Rimini/Valmarecchia** attorno a 44,02 N 12,45 E. Dati, JSON e PDF delle analisi stanno fuori dal repository
(`/home/claude/dati_tappe/T1/`); qui solo il riepilogo, senza geometrie.

## 1. Che cosa si è potuto costruire dal workspace

| Strato | Fonte usata | Esito |
|---|---|---|
| particelle | WFS INSPIRE dell'Agenzia delle Entrate | **ok** (10–15 s per particella dal punto; due «non risponde come dovrebbe» su ~10 chiamate, riprovando passa) |
| `natura2000`, `aree_protette` | EEA (sdi.eea.europa.eu, CC BY) | **non raggiungibile** dal workspace (connessione chiusa dal proxy); il ripiego MASE risponde «Access Denied». Da fare sul server |
| `frane_pai_p4…aa` | ISPRA IdroGEO, mosaicatura 2024 (CC BY, 789 MB) | **ok** (zip scaricato, FileGDB letto) |
| `uso_suolo_*`, `suolo_consumato`, `cave_miniere` | groupware ISPRA (carta d'uso 2023, carta del consumo) | **non raggiungibile** (404 dal workspace, come già notato dall'agente B; `sdi.isprambiente.it` 503). Sul server la carta d'uso c'è già (fase 16) |
| infrastrutture OSM (autostrade, strade, ferrovie, zone industriali, stabilimenti, aeroporti, discariche, servizio idrico, stazioni e **linee AT**) | estratti regionali di openstreetmap.fr (Geofabrik e Overpass principale non raggiungibili) | **ok**: Puglia, Basilicata, Emilia-Romagna, Marche (dati del 29/11/2026) |
| `impianti_fv_osm` | stessi estratti | **ok** |
| `impianti_fv_tzsam` | Zenodo, rilascio Q1 2024 (CC BY-NC 4.0) | **ok**, tutta Italia |
| `sin`, `siti_bonifica` | geoserver ISPRA (503), SIT Puglia | non costruiti in questa tappa (non nel nucleo aperto) |
| pendenza ed esposizione | HR-DTM-5m CNR-IRPI letto a distanza da Zenodo (`servizio.terreno`) | **ok** |
| producibilità | PVGIS 5.3 | **ok** (un «connection reset» isolato: aggiunto un secondo tentativo) |
| cabina primaria più vicina | archivio `stazioni_elettriche` (OSM) dalla riga di comando; sul server la tabella di raccordo | **ok** |
| relazione PDF | `servizio.fv_vincoli_relazione` (fase 4), ortofoto AGEA | **ok** (16–17 pagine, 0,5–1,1 MB) |

Controllo a mano della Natura 2000 in Puglia (solo verifica, nessun archivio: SIT Puglia, licenza non dichiarata):
la particella M2 è **dentro** la ZSC/ZPS IT9120007 «Murgia Alta», la M1 ne dista ~1 km. Nell'analisi del workspace lo
strato è «non disponibile» e il giudizio resta «da verificare»: il caso mostra perché un archivio mancante non va mai
letto come «nessun vincolo». Sul server la M2 risulterà «non idonea» e, nella lettura prudente, esclusa.

## 2. Le particelle provate

Scelte dal WFS catastale con un punto (`--punto` o lo strumento `particella_nel_punto`):

| Sigla | Particella | Comune | Superficie | Perché |
|---|---|---|---|---|
| M1 | E155 foglio 136 part. 884 | Gravina in Puglia | 42,80 ha | agricola «pulita» negli strati aperti (impianti FV a 315 m) |
| M2 | E155 foglio 107 part. 510 | Gravina in Puglia | 0,40 ha | a 82 m dalla zona artigianale P.I.P. di Gravina, dentro la ZSC/ZPS Murgia Alta |
| R1 | L797 foglio 5 part. 1288 | Verucchio | 0,97 ha | agricola in Valmarecchia, nessun vincolo aperto |
| R2 | H294 foglio 42 part. 701 | Rimini | 5,49 ha | a 30 m dall'A14 (97 % entro 300 m), dentro un'area commerciale OSM al 99 % |
| R3 | L797 foglio 18 part. 1004 | Verucchio | 1,08 ha | in più: metà in frana P3 (per provare l'area esclusa) |

## 3. Risultati (lettura «prudente»; la «norma» dà gli stessi giudizi e le stesse aree su queste particelle)

| Terreno | Potenza | Giudizio | Area utile a terra | Installabile | Idoneità / zona agricola / procedura | kWh/kWp (PVGIS) | Impianti FV 1 / 5 / 20 km (n, MWp) | Cabina primaria più vicina |
|---|---|---|---|---|---|---|---|---|
| M1 | 800 kWp CER | da verificare | 41,22 ha | 29,4 MWp | da verificare / ammesso (CER) / PAS | 1.463 | 2 (2,6) / 4 (5,0) / 68 (97,7) | Gravina, 2,4 km |
| M1 | 5 MWp | da verificare | 41,22 ha | 29,4 MWp | da verificare / da verificare / AU | 1.463 | idem | idem |
| M2 | 800 kWp CER | critico | 2.692 m² | 192 kWp | da verificare / ammesso (CER) / PAS | 1.472 | 0 / 3 (4,9) / 61 (88,0) | Gravina, 1,1 km |
| M2 | 5 MWp | non fattibile | 0 (pezzo minimo 1,4 ha) | 0 | da verificare / da verificare / AU | 1.472 | idem | idem |
| R1 | 800 kWp CER | critico | 6.680 m² | 477 kWp | da verificare / ammesso (CER) / PAS | 1.357 | 0 / 3 (0,9) / 90 (57,4) | Sant'Arcangelo, 6,1 km |
| R1 | 5 MWp | non fattibile | 0 (pezzo minimo 1,4 ha) | 0 | da verificare / da verificare / AU | 1.357 | idem | idem |
| R2 | 800 kWp CER | da verificare | 4,99 ha | 3,56 MWp | da verificare / ammesso (CER) / PAS | 1.378 | 0 / 4 (1,5) / 78 (46,3) | Sant'Arcangelo, 2,3 km |
| R2 | 5 MWp | critico | 4,99 ha | 3,56 MWp | da verificare / da verificare / AU | 1.378 | idem | idem |
| R3 | 800 kWp CER | non fattibile | 0 (P3 sul 54 %, resto in pezzi < 2.240 m²) | 0 | da verificare / ammesso (CER) / PAS | 1.339 | 0 / 2 (0,7) / 77 (52,8) | Cailungo (San Marino), 4,0 km |
| R3 | 5 MWp | non fattibile | 0 | 0 | da verificare / da verificare / AU | 1.339 | idem | idem |

Tutti i giudizi sono al più «da verificare» perché paesaggio e beni culturali non ci sono (tappa 2), e l'idoneità è
«da verificare» perché mancano Natura 2000, aree protette e UNESCO: è il comportamento voluto. Tempi di un'analisi
dalla riga di comando (processo nuovo ogni volta, con DTM remoto e PVGIS): 6–14 s senza PDF, 14–34 s con il PDF e le
ortofoto.

## 4. Controlli a mano (script indipendente: superfici geodetiche e in UTM, distanze in UTM, cumulo ricontato)

- **Superfici**: identiche alla superficie geodetica (EPSG:3035 è equivalente); margine di 5 m uguale al calcolo in UTM
  (±10 m² su 1,6 ha).
- **Sovrapposizioni**: R3 frana P3 5.807 m² contro 5.808 in UTM; R2 area commerciale 54.407 contro 54.418 m².
- **Distanze dagli strati**: uguali in UTM entro 0,2–2 m (A14 30,2 m, linea AT 96 m, zona P.I.P. 82 m, P4 46,6 m).
- **Classe d'idoneità**: «da verificare» in tutti i casi per i dati mancanti; i criteri A14 (97 % entro 300 m) e area
  commerciale (99 %) risultano giustamente **non pieni** (serve il terreno intero, art. 11-quater c. 3).
- **Cumulo per fasce**: conteggi, ettari e MWp uguali al ricalcolo, salvo impianti a cavallo del limite di una fascia
  (±1 impianto su 5 casi su 25). Causa: le distanze in EPSG:3035 hanno un errore di scala dello 0,2–0,6 % in Italia
  (R3, 5 km: 4.993 m contro 5.006 geodetici; M2, 10 km: 10.043 contro 9.998) → proposta per il contratto.
- **Cabina più vicina**: stessa cabina; distanza 30–70 m più lunga perché si misura fino al **punto** della cabina e non
  al recinto (anche sul server, dove la tabella di raccordo ha solo i punti).
- **Pendenza**: Murgia 4 % in media, nessuna esclusione; Verucchio parti oltre il 15–20 % piccole (0,2–0,9 %), tolte.

## 5. Difetti trovati e corretti

1. `scaricatori.leggi_vettoriale`: con un filtro (`where`, `bbox`) un blocco vuoto non fermava la lettura, che andava
   avanti fino al numero totale di elementi del file: 53 letture complete del FileGDB delle frane (875 MB) per classe,
   la costruzione delle frane di tutta Italia non finiva in oltre 10 minuti. La prima correzione (fermarsi al primo
   blocco incompleto) ha scoperto un difetto più grave, corretto il 02/12/2026: vedi § 7.
2. `strati_infrastrutture`: le aree di servizio (`highway=services`) diventavano «area autostradale» anche sulle strade
   statali (due sulla SS 96 ad Altamura, a 9 km dalla prima autostrada): ora solo entro 100 m da un'autostrada o uno
   svincolo.
3. Nuovo strato `linee_elettriche_at` (OSM, «segnala», classe per tensione: le linee a 132 kV di Terna non sono «AAT»).
4. Costruzione delle infrastrutture da **più estratti** PBF (regionali) senza doppioni ai confini.
5. `regole_idonee.toml`: il ruolo `impianti_fv` cercava uno strato che non esiste più (gli impianti stanno in due
   archivi): la lettera a) risultava sempre «strato non presente nell'analisi».
6. Strati CC BY derivati da raster (pendenza, uso e consumo di suolo, cave) erano `mostrabile = false`: la superficie
   utile di quasi ogni terreno in collina risultava «non disegnata perché la tagliano strati con licenza chiusa».
7. `sole._pvcalc`: un secondo tentativo dopo un errore di rete di PVGIS (prima la producibilità cadeva sulla stima per
   latitudine).
8. Riga di comando `analizza`: usa i moduli del server (DTM, PVGIS con copia, raccordo delle cabine) se ci sono, passa
   le cabine, ricava comune e regione dal punto, scrive la relazione PDF (`--pdf`), accetta `--punto`, le soglie di
   pendenza e «SIN non idonei»; prima non passava né le cabine né la tabella per particella.

## 6. Da decidere (per Paolo)

- **Fasce di rispetto stradali e ferroviarie** (60 m dalle autostrade, 30 m dai binari): oggi solo informative; R2 ha
  l'8 % del terreno entro 60 m dall'A14. Proposta: escluderle nella lettura «prudente».
- **Pezzo minimo con 5 MWp** (20 % di 7 ha = 1,4 ha): su terreni sotto 1,4 ha l'area utile è zero e il giudizio «non
  fattibile» anche dove starebbero 300–500 kWp; proposta: il motivo dica «terreno più piccolo del pezzo minimo per
  questa potenza».
- **Area idonea per una differenza di bordo**: R2 è al 99,1 % in un'area commerciale OSM; la regola chiede il 99,9 %. Con
  OSM la differenza è quasi sempre di disegno: proposta di una tolleranza (es. 2 %) solo per la classe «idonea da
  confermare».

## 7. Difetto della lettura filtrata e frane di tutta Italia ricostruite (02/12/2026)

**Difetto.** `leggi_vettoriale` leggeva a pagine di 20.000 con `skip_features` e `max_features`. Sul FileGDB della
mosaicatura frane, con il filtro sulla classe (`where per_fr_ita LIKE '%P4'`), il driver OpenFileGDB di GDAL 3.12 ridava
**sempre la stessa pagina** (fid 911.630, 911.631, … per skip 0, 20.000, …, 140.000). Con il FileGDB sintetico delle prove,
invece, `skip_features` conta gli elementi **non** filtrati: in entrambi i casi doppioni e poligoni persi. Rifatta la
lettura vecchia sul file vero, poligoni letti e distinti per classe:

| Classe | Poligoni nel FileGDB | Lettura di prima: letti / distinti | Persi | Dopo la correzione: letti (= distinti) |
|---|---|---|---|---|
| P4 | 148.294 | 160.000 / 20.000 | 128.294 | 148.294 |
| P3 | 267.808 | 280.000 / 246.912 | 20.896 | 267.808 |
| P2 | 387.312 | 400.000 / 99.259 | 288.053 | 387.312 |
| P1 | 223.582 | 240.000 / 20.000 | 203.582 | 223.582 |
| AA | 33.088 | 33.088 / 33.088 | 0 | 33.088 |

I ritagli delle zone di prova (§ 1–4) **non** erano toccati: meno di 20.000 poligoni per classe, un blocco solo. Erano
sbagliati solo gli archivi di tutta Italia e le misure di tempo prese con loro (14 minuti per il P4).

**Correzione** (`scaricatori._blocchi_vettoriali`): una sola passata sul file con il flusso Arrow di GDAL
(`pyogrio.raw.open_arrow`, blocchi di 20.000, filtro e riquadro passati a GDAL); senza pyarrow si legge tutto in una volta.
Prove di regressione in `tests/test_tappa1.py`: `test_regressione_filegdb_filtrato_a_piu_blocchi` (FileGDB sintetico con
42.000 elementi, 21.000 filtrati, quindi due blocchi anche con il blocco vero: il codice di prima ne leggeva 31.000 con
doppioni) e `test_regressione_frane_pai_blocco_piccolo` (costruzione delle frane con blocchi di 7 elementi: ogni poligono
una volta sola nell'archivio della sua classe).

**Ricostruzione** con `strati_rischi.costruisci_frane_pai` dal FileGDB già estratto: poligoni per classe (riga di log
`frane PAI: elementi per classe`) **uguali** al conteggio del FileGDB con lo stesso filtro, nessun WKB ripetuto negli
archivi. Due ricostruzioni di fila danno archivi identici (stesso hash dei WKB).

| Archivio | Elementi (pezzi) | Peso | Tempo |
|---|---|---|---|
| `frane_pai_p4` | 149.106 | 157 MB | 1,5 min |
| `frane_pai_p3` | 269.088 | 330 MB | 2 min |
| `frane_pai_p2` | 388.972 | 357 MB | 2 min |
| `frane_pai_p1` | 225.372 | 268 MB | 1,7 min |
| `frane_pai_aa` | 33.769 | 49 MB | 0,5 min |
| totale | 1.066.307 | 1,16 GB | 7–7,5 min, memoria al massimo 1,05 GB |

**Prove V16 rifatte** con questi archivi (e con infrastrutture e impianti delle quattro regioni), dalla riga di comando
con `--wfs`, 800 kWp con CER, lettura prudente:

| Prova | Particella | Superficie | Area utile | Installabile | Giudizio / idoneità | Esiti non nulli | Tempo |
|---|---|---|---|---|---|---|---|
| Rimini, `--punto 12.475407,44.079422` | H294_004200.701 | 54.880 m² | 49.870 m² | 3.562 kWp | da verificare / da_verificare | A14 a 30,2 m, linea AT a 96 m, zona industriale (interferenza) | 19 s con il PDF (1,1 MB) |
| Gravina, `--punto 16.45426,40.82383` | E155_010700.510 | 3.985 m² | 2.692 m² | 192 kWp | critico / da_verificare | zona P.I.P. a 82 m, ferrovia a 339 m, strada a 460 m | 10 s |
| R3 (Verucchio, dal GeoJSON) | L797 foglio 18 part. 1004 | 10.761 m² | 0 | 0 | non fattibile | frana P3 5.807 m² (54 %), P4 a 46,6 m | 4 s |

Risultati identici a quelli delle prove sui ritagli (§ 3): nessuna frana su R2 e M2, la frana P3 e la P4 vicina su R3.
Natura 2000 resta «non disponibile» a Gravina (EEA non raggiungibile dal workspace): sul server la M2 deve risultare
`non_idonea` (passo V16 della procedura).
