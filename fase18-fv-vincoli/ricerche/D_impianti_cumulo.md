# Impianti FV a terra esistenti e impatti cumulativi – ricerca (agente D, 30/11/2026)

Obiettivo: fare per tutta Italia quello che fa il «Radar GIS» visto da Paolo (censimento in pochi secondi degli impianti FV
già realizzati entro 30 km da un punto, con distanza, superficie e potenza stimata dalla superficie; prova sulla Murgia:
radar nord 141 impianti ≈ 205 MWp, radar sud 136 impianti ≈ 200 MWp, ~1,45 MWp in media), dentro la valutazione degli
impatti cumulativi della fase 18.

## 1. Fonti degli impianti

| Fonte | Che cosa dà | Licenza | Uso |
|---|---|---|---|
| **OpenStreetMap** – estratto Italia di Geofabrik https://download.geofabrik.de/europe/italy-latest.osm.pbf (~2 GB, giornaliero); specchio https://download.openstreetmap.fr/extracts/europe/italy-latest.osm.pbf ed estratti regionali https://download.openstreetmap.fr/extracts/europe/italy/ | aree `power=plant` + `plant:source=solar` (recinti) e `power=generator` + `generator:source=solar` (file di pannelli); `start_date`, `name`, `operator`; la potenza (`plant:output:electricity`) è quasi sempre `yes` | ODbL 1.0, «© OpenStreetMap contributors» (https://www.openstreetmap.org/copyright) | base dell'archivio pubblico |
| **TransitionZero Solar Asset Mapper (TZ-SAM)** – Zenodo https://zenodo.org/records/11368204 (DOI 10.5281/zenodo.11368204; su Zenodo c'è **solo il rilascio Q1 2024**, `2024Q1_final_analysis_polygons.gpkg`, 33 MB); i rilasci trimestrali successivi (fino a Q1 2026, maggio 2026) si scaricano dal modulo con registrazione di https://www.transitionzero.org/products/solar-asset-mapper | poligoni (cluster) da Sentinel-2 + apprendimento automatico, `capacity_mw` stimata, `constructed_before` / `constructed_after` | **CC BY-NC 4.0** (Zenodo e condizioni d'uso https://www.transitionzero.org/terms/tz-sam-terms-of-use), non CC BY 4.0; licenze commerciali a richiesta | archivio **separato** `impianti_fv_tzsam.sqlite` (decisione di Paolo del 30/11/2026), mai unito a OSM in un file; nota NC e modifiche in ogni uso |
| **ISPRA/SNPA, carta nazionale del consumo di suolo** – carta dei cambiamenti a 10 m della fase 16 (`consumo_suolo_<a>-<b>.tif`) | pixel passati alla classe **125 «fotovoltaico a terra ad alta densità»** (codici 2125 e xxx125) nell'ultimo anno | CC BY 4.0 | facoltativo (`--ispra-cambi`): gli impianti più nuovi. Il 30/11/2026 il groupware ISPRA (https://groupware.sinanet.isprambiente.it/uso-copertura-e-consumo-di-suolo/library) risponde 404 dal workspace (pagina di Google Sites): da verificare anche per la fase 16 |
| GSE Atlaimpianti | solo punti, solo impianti incentivati, banca dati con download limitati | banca dati GSE | **non usato** (contratto § 9) |
| Overpass API | campioni | ODbL | non raggiungibile dal workspace; non serve (estratti) |

Numeri delle fonti sul campione Puglia + Basilicata + Lazio (estratti OSM del 29/11/2026): 32.791 aree FV OSM (1.821 recinti
`power=plant`, il resto generatori, molti sui tetti nel Lazio); TZ-SAM Q1 2024: 4.930 poligoni nel riquadro dell'Italia
(381 fuori dai confini). Nei recinti OSM la potenza c'è in 6 casi su 1.821 (gli altri `yes` o niente).

## 2. Costruzione degli archivi (`fv_vincoli/impianti_fv.py`)

Decisione di Paolo (30/11/2026, 20:00 e 21:16): **due archivi separati**, `impianti_fv_osm.sqlite` (ODbL, con ISPRA
CC BY 4.0 se usata) e `impianti_fv_tzsam.sqlite` (CC BY-NC 4.0); l'unione senza doppioni si fa al momento della domanda.
Motivo: un archivio unico che contiene OSM è una banca dati derivata che l'ODbL obbliga a condividere con l'ODbL, cioè
anche per usi commerciali, cosa che la licenza NC di TZ-SAM vieta.

1. OSM: aree FV; via le aree sui tetti (`location=roof|rooftop`, `generator:place=roof`, `building=*`); i generatori che
   stanno per più di metà in un recinto si scartano, gli altri si raggruppano con una chiusura di 10 m (un gruppo = un
   impianto); seconda lettura degli edifici OSM: via i candidati coperti per più di metà da edifici (Puglia 13, Lazio 14).
2. Dentro ciascun archivio, poligoni sovrapposti per ≥ 30 % dell'area del più piccolo sono lo stesso impianto (a catena);
   nell'archivio OSM i poligoni ISPRA confermano o aggiungono impianti.
3. TZ-SAM: poligoni erosi di 10 m (alone Sentinel-2: TZ-SAM/OSM sullo stesso impianto in Puglia, 919 coppie: mediana 1,28
   senza erosione, 1,14 con 5 m, 1,06 con 8 m, **1,01 con 10 m**).
4. Soglia: impianti ≥ **2.000 m²**. Motivo: un impianto a terra da 100 kWp occupa ~2.000 m²; sotto la soglia ci sono quasi
   solo tetti, pensiline e serre; le relazioni sul cumulo considerano impianti «a terra».
5. Comune, provincia e regione dal punto interno dell'impianto nei confini ISTAT generalizzati della mappa del sito
   (entro 2 km dalla costa: comune più vicino; oltre: fuori Italia, scartato).
6. Unione al volo (`doppioni`): un impianto TZ-SAM è già in OSM se si sovrappone a un impianto OSM per ≥ 30 % dell'area del
   più piccolo o se gli impianti OSM ne coprono ≥ 30 %; conta una volta, con area e potenza OSM.

Modifiche ai dati TZ-SAM da dichiarare (condizioni d'uso: «You must also clearly indicate if you have made any changes»):
ritaglio sull'Italia, poligoni erosi di 10 m, comune ISTAT aggiunto, potenza ristimata dalla superficie (la capacità
originale resta in `mwp_tzsam`), impianti già in OpenStreetMap esclusi dai conteggi.

## 3. Potenza stimata dalla superficie

Densità (MWp per ettaro di recinto/sagoma), per epoca: **0,45** entro il 2017 · **0,65** dal 2018 · **0,50** anno ignoto.

Verifiche e calibrazione:
- OSM: inutilizzabile per la calibrazione (6 potenze su 1.821 recinti).
- TZ-SAM: `capacity_mw / superficie` = mediana **0,545** MW/ha (q1 0,519, q3 0,556 su 4.930 poligoni): è la loro stima
  globale dalla superficie (quasi una costante), sulla sagoma Sentinel-2 non erosa (≈ 0,70 MW/ha sulla sagoma erosa).
- Valori tipici: impianti del Conto Energia 2010–2013 (moduli 230–250 Wp, file distanziate) 2–2,5 ha/MWp, cioè 0,40–0,50
  MWp/ha; impianti recenti (moduli 400–600 Wp) 1,4–1,6 ha/MWp (0,62–0,71; il contratto usa 1,4 ha/MWp per il nuovo).
- Totali per provincia (Terna, potenza efficiente lorda FV 2025, **tetti compresi**; numeri solo interni, CSV fuori dal
  repository): rapporto MWp stimati a terra / potenza Terna totale. Con un solo archivio unito (prima versione, OSM +
  TZ-SAM fusi): Viterbo 0,63, Lecce 0,69, Matera 0,67, Taranto 0,62, Barletta-Andria-Trani 0,61, Foggia 0,60, Latina 0,57,
  Bari 0,45, Potenza 0,42, Frosinone 0,26, Roma 0,19, Rieti 0,11, **Brindisi 1,12** (anomalia). Con i due archivi e
  l'unione al volo (OSM ha la precedenza, densità 0,50 dove OSM non ha l'anno): Viterbo 0,61, Lecce 0,71, Matera 0,54,
  Taranto 0,64, Barletta-Andria-Trani 0,64, Foggia 0,58, Latina 0,49, Bari 0,44, Potenza 0,41, Frosinone 0,28, Roma 0,19,
  Rieti 0,11, Brindisi 0,95. Compatibile con la quota a terra di queste province (alta al Sud e nel Viterbese, bassa
  attorno a Roma); Brindisi resta alta: da guardare (recinti OSM larghi, impianti vecchi molto radi, o provincia di
  connessione diversa).
  **Verifica del 02/12/2026** (`D_brindisi_densita.md`): recinti, doppioni e oggetti non FV sono a posto; la causa era la
  densità «anno ignoto» (0,50) data agli impianti OSM senza anno, quasi tutti del Conto Energia (densità reale 0,447 su 122
  impianti dell'anagrafe FER pugliese). Con l'epoca presa da TZ-SAM nell'unione al volo: Brindisi 0,86, Lecce 0,65, Puglia
  2.462 MWp contro ~2.490 MW a terra del GSE.
- Comuni con impianti noti (Legambiente, Comuni Rinnovabili 2025): **Montalto di Castro** 61 impianti, 974 ha, **461 MWp
  stimati contro 455,7 MW**; **Tuscania** 34 impianti, 393 ha, **202 MWp contro 400,8 MW** (sottostima: impianti del
  2024–2026 che TZ-SAM Q1 2024 non ha e che OSM non ha ancora disegnato; con il rilascio TZ-SAM più recente e la carta ISPRA
  dei cambiamenti dovrebbe migliorare).

## 4. Cumulo per fasce (`fv_vincoli/cumulo.py`)

Decisione di Paolo: niente «radar» come quello del post, ma fasce scelte dall'utente (predefinite 1, 3, 5, 10, 20 km,
massimo 50), distanza minima dal bordo del terreno; per ogni fascia numero, ettari e MWp stimati separati per fonte
(OpenStreetMap, solo TZ-SAM) e sommati, con il campo `licenza` dei numeri e la nota «include dati TZ-SAM, CC BY-NC 4.0»
quando ci sono numeri TZ-SAM. Per la mappa `strato_mappa` dà un GeoJSON per fonte, con attribuzione (TZ-SAM con nota NC e
modifiche). `distanza_cabina(terreno, cabine)` trova la cabina primaria più vicina da un elenco passato dall'agente E.

**IPC (Criterio A, Puglia)** – D.G.R. Puglia 23/10/2012 n. 2122 e Determinazione del Dirigente del Servizio Ecologia
06/06/2014 n. 162 («Indirizzi applicativi per la valutazione degli impatti cumulativi di impianti di produzione di energia
da fonti rinnovabili nella VIA»): IPC = 100 × S_IT / AVA; S_i superficie dell'impianto in valutazione; R = (S_i/π)^½;
R_AVA = 6·R; AVA = π·R_AVA² − aree non idonee (R.R. 24/2010); S_IT = somma delle superfici degli impianti FV realizzati,
autorizzati e in corso di autorizzazione nell'AVA; sostenibile se IPC ≤ 3 (3 % di sottrazione di suolo agricolo). Formula
ricostruita da relazioni VIA che la applicano (es. https://va.mite.gov.it/File/Documento/1012963 e
https://va.mite.gov.it/File/Documento/824542): **il testo della D.D. 162/2014 sul BURP non è stato letto**, da verificare.
Nel calcolo è indicativa (solo impianti realizzati + terreno, AVA senza togliere le aree non idonee: l'IPC vero è più
alto) e `applicabile` solo in Puglia. Il Criterio B (FV–eolico, buffer di 2 km dagli aerogeneratori) richiede gli
aerogeneratori: non fatto.

## 5. Progetti in iter: Terna Econnextion (`fv_vincoli/econnextion.py`)

Download Center di Terna, «Connessioni» → «FER», vista per Comune: https://dati.terna.it/download-center#/connessioni/fer.
Raggiungibile dal workspace e dal server senza chiave con la stessa richiesta della pagina:
`POST https://dati.terna.it/api/sitecore/dati/downloadcenter/recordsv2`,
`{"filterDataset": "FER", "filterViewBy": "Municipality", "db": "enti", "pageSize": "5000", "pageIndex": "0"}` (filtri
facoltativi `filterSource`, `filterRegion`, `filterProvince`, `filterMunicipality`, `filterConnectionState`). Colonne:
Regione, Provincia, Comune, Tipo Impianto, Fonte, Stato Connessione, Potenza (MW); la vista per comune non ha il numero di
pratiche. Il 30/11/2026: 2.739 righe (1.520 del solare), aggiornamento del 31/10/2026; tutti i comuni abbinati ai codici
ISTAT (regione + nome normalizzato). Stati e pesi indicativi della maturità: STMG da accettare 0,05, STMG accettate 0,10,
Progetti in valutazione 0,20, Progetti con nulla osta 0,35, STMD/Contratti 0,60 (da confermare). Nel cumulo: comuni toccati
dal cerchio, quota della loro superficie dentro il cerchio, MW per stato ripartiti per quota, somma pesata. Dati Terna:
solo elaborazioni, archivio solo sul server, nessuna riga nella risposta.

## 6. Confronto con il Radar GIS (Murgia) e altri punti

Archivi di prova: OSM (Puglia, Basilicata, Lazio, 29/11/2026) e TZ-SAM Q1 2024, separati, unione al volo; fasce fino a
30 km da un terreno di ~0,8 ha. Impianti / MWp stimati (OSM + solo TZ-SAM = totale):

| Punto | 10 km | 20 km | 30 km | Radar GIS (30 km) |
|---|---|---|---|---|
| Murgia nord, 40,80 N 16,45 E (tra Gravina e Altamura) | 15/23 + 0/0 = 15/23 | 59/84 + 3/5 = 62/89 | 121/171 + 17/29 = **138/200** (407 ha) | 141 ≈ 205 MWp |
| Murgia sud, 40,65 N 16,35 E (verso Matera/Irsina) | 10/12 + 0/0 = 10/12 | 50/69 + 9/16 = 59/85 | 112/150 + 15/29 = **127/179** (358 ha) | 136 ≈ 200 MWp |
| Montalto di Castro, 42,35 N 11,61 E | 63/604 | 110/871 + 1/1 | 149/1.020 + 6/17 = 155/1.038 | – |
| Tuscania, 42,42 N 11,87 E | 35/270 + 1/11 | 89/573 + 2/11 | 203/1.182 + 2/11 = 205/1.193 | – |

I punti esatti del Radar GIS non sono noti, quindi il confronto è d'ordine di grandezza: −2 % / −7 % di impianti e
−2 % / −11 % di potenza. Con la prima versione (archivio unico, potenza per epoca anche dagli anni di TZ-SAM) erano 148/207 e
138/222. Per comune, contro Legambiente (Comuni Rinnovabili 2025): Montalto di Castro 461 MWp stimati contro 455,7 MW;
Tuscania 202 contro 400,8 (mancano gli impianti del 2024–2026).

Tempi del cumulo a 30 km con i due archivi: 0,02–0,09 s (0,6 s il primo, con l'avvio di Python e degli import); prova con
30.000 impianti sintetici (20.000 OSM, 10.000 TZ-SAM) < 2 s. Costruzione: ~2 minuti per l'archivio OSM di Puglia +
Basilicata + Lazio (con la rilettura degli edifici), ~10 s per TZ-SAM; Italia ~15 minuti.

## 7. Limiti

- OSM è completo dove i mappatori hanno lavorato (Puglia e Viterbese bene); gli impianti degli ultimi mesi mancano finché
  non li disegna qualcuno: la carta ISPRA dei cambiamenti e il rilascio TZ-SAM più recente servono a questo.
- La potenza è una stima dalla superficie (±30 % sul singolo impianto); l'anno di costruzione c'è solo con TZ-SAM
  (`constructed_before`, che vale 2017 per tutto ciò che si vedeva nelle prime immagini) o con `start_date` di OSM (raro).
- Tetti grandi disegnati in OSM senza edificio sotto e serre scambiate per FV da TZ-SAM possono restare.
- Agrivoltaico: non distinto (né OSM né TZ-SAM lo dicono in modo affidabile).
