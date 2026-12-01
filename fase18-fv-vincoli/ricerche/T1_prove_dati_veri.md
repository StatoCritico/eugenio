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
   la costruzione delle frane di tutta Italia non finiva in oltre 10 minuti. Ora si ferma al primo blocco incompleto.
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
