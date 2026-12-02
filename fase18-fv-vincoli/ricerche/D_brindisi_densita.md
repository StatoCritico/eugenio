# Brindisi: perché la potenza stimata a terra sembrava troppo alta (02/12/2026)

Decisione di Paolo D18 (02/12/2026): la potenza degli impianti FV a terra esistenti si stima dalla superficie (0,45 MWp/ha
entro il 2017, 0,65 dal 2018, 0,50 se l'anno non si sa). Nel confronto per provincia (`impianti_fv province`, § 3 di
`D_impianti_cumulo.md`) Brindisi dava **0,95** della potenza FV totale di Terna (tetti compresi), le altre province
0,1–0,7. Questa ricerca cerca le cause, impianto per impianto dove si può, e misura l'effetto della correzione fatta.

Regole rispettate: dati Terna solo come rapporti (nessun valore o file Terna qui); TZ-SAM CC BY-NC 4.0; l'anagrafe FER
della Puglia ha licenza non dichiarata, quindi qui ci sono solo numeri elaborati; gli script e i dati di lavoro stanno
fuori dal repository (`/home/claude/dati_tappe/BR/`).

## 1. Dati usati

| Dato | Che cosa dà | Uso |
|---|---|---|
| Archivio `impianti_fv_osm.sqlite` (30/11/2026, estratti OSM di Puglia, Basilicata e Lazio) | recinti e file di pannelli, quasi mai anno e potenza | oggetto della verifica |
| Archivio `impianti_fv_tzsam.sqlite` (TZ-SAM Q1 2024, eroso di 10 m) | sagome Sentinel-2 e `constructed_before` | doppioni ed epoca |
| Estratto OSM Puglia (tag originali di 7.502 aree solari) | tipo (`plant`/`generator`), tag | ipotesi «oggetti non FV» e «file dentro i recinti» |
| **Anagrafe FER della Puglia** (SIT Puglia, `ImpiantiFERDGR2122/MapServer`: strato 2 «Area impianti» già scaricato dalla tappa 4, più le tabelle 3, 6, 8 con `MW_DICHIARATI`/`MW_AUTORIZ` e 5, 7, 9 con i comuni, scaricate ora) | poligono dell'area d'impianto e **potenza dichiarata o autorizzata** (DIA, PC, AU 2007–2011) | densità reale impianto per impianto |
| GSE, *Solare fotovoltaico – Rapporto statistico 2025* (e 2024) | numero e potenza per provincia, quota a terra per regione, superficie a terra per regione, ha/MW mediani per anno | controlli regionali (dati pubblici) |

Non raggiungibili da qui: **Atlaimpianti** del GSE (`atla.gse.it`: il proxy risponde 502, la pagina non si apre) e il
sito `www.gse.it` (403 di Akamai); i rapporti statistici sono stati letti da copie pubbliche (rinnovabili.it,
infobuildenergia.it). La nota legale di Atlaimpianti parla di dati «elaborati a fini pubblicistici», senza licenza aperta:
in ogni caso andrebbe usato solo per verifiche interne. Il rapporto *Comuni Rinnovabili* di Legambiente non dà le
superfici: non serve a questo controllo.

Le tabelle dell'anagrafe: 4.196 righe DIA (di cui 2.982 «CS», impianti **osservati sull'ortofoto 2015** senza potenza),
24 PC, 224 AU (anche eolico e biomasse). Su 3.228 poligoni «realizzati» solo 232 hanno la potenza (le pratiche DIA e AU del
2007–2011); una pratica AU può avere più poligoni (36 casi): la potenza si divide per area. Il servizio ArcGIS ignora
`resultOffset`: si scarica a pagine per `OBJECTID`.

## 2. Ipotesi verificate (Puglia, provincia per provincia)

| Provincia | Impianti OSM | ha OSM | Sovrapposizioni tra impianti OSM | Superficie OSM confermata dall'anagrafe | … da TZ-SAM | Impianti OSM non confermati da nessuno | Solo TZ-SAM (non doppioni) | OSM senza anno con epoca TZ-SAM ≤ 2017 |
|---|---|---|---|---|---|---|---|---|
| Brindisi | 305 | 1.121 | 0 % | 83 % | 90 % | 3 (11 ha) | 9 (14,8 MWp) | 269 su 305 |
| Lecce | 485 | 1.287 | 0 % | 76 % | 85 % | 8 (19 ha) | 20 (47,4 MWp) | 431 su 485 |
| Foggia | 215 | 974 | 0 % | 63 % | 90 % | 7 (18 ha) | 31 (42,1 MWp) | 187 su 215 |
| Bari | 268 | 679 | 0 % | 69 % | 81 % | 10 (22 ha) | 21 (22,8 MWp) | 228 su 268 |
| Taranto | 175 | 585 | 0 % | 79 % | 90 % | 0 | 22 (41,3 MWp) | 165 su 175 |
| Barletta-Andria-Trani | 91 | 262 | 0 % | 88 % | 86 % | 1 (2 ha) | 19 (21,6 MWp) | 86 su 91 |

«Confermata»: quota dell'area dei recinti OSM coperta dai poligoni realizzati dell'anagrafe o dalle sagome TZ-SAM.
«Non confermati»: impianti OSM coperti per meno del 30 % sia dall'anagrafe sia da TZ-SAM.

- **Recinti OSM troppo larghi**: no. A Brindisi il 90 % dell'area dei recinti è dentro le sagome TZ-SAM (come nelle altre
  province, 0,81–0,90) e l'83 % dentro le aree dichiarate all'anagrafe. TZ-SAM in provincia vede addirittura più superficie
  di OSM (1.491 ha erosi contro 1.121). Solo pochi recinti (Lecce, Foggia, Bari) hanno le file di pannelli mappate dentro:
  la copertura del suolo è 0,37–0,43, in linea con gli impianti del Conto Energia; a Brindisi nessuno, quindi non si può
  usare come correzione generale.
- **Doppioni OSM–TZ-SAM non tolti**: no. Restano «solo TZ-SAM» 9 impianti e 14,8 MWp (2,6 % della stima). I poligoni TZ-SAM
  di Brindisi sono spesso «grappoli» di più impianti (mediana recinto/sagoma 0,23 contro 0,5–0,9 altrove), ma `doppioni`
  li riconosce perché gli impianti OSM ne coprono ≥ 30 %.
- **Sovrapposizioni tra impianti OSM**: nessuna (l'archivio unisce già i poligoni sovrapposti).
- **Oggetti non FV etichettati FV**: trascurabili (3 impianti, 11 ha a Brindisi).
- **Agrivoltaico o impianti radi recenti**: no. Gli impianti di Brindisi nell'anagrafe sono tutti del 2007–2010; TZ-SAM ne
  vede uno solo costruito dopo il 2017.
- **Impianti vecchi più radi di 0,45**: in parte (§ 3): la densità reale media è 0,43–0,45, ma **la stima usava 0,50**
  perché gli impianti OSM non hanno l'anno. È questa la causa correggibile.
- **Provincia di connessione diversa da quella dell'impianto**: non verificabile impianto per impianto senza Atlaimpianti o
  Gaudì; Terna e GSE danno per Brindisi la stessa potenza (610 MW a fine 2025 nel rapporto GSE) e il GSE attribuisce gli
  impianti al comune dove sono. Non c'è alcun indizio in questo senso.

## 3. Densità reale: anagrafe FER contro recinti OSM

Componenti «impianti OSM + poligoni dell'anagrafe» che si toccano (intersezione ≥ 30 % del più piccolo), tenute solo se
tutti i poligoni hanno la potenza e se le due superfici si coprono a vicenda per almeno il 60 %. Densità = MW dichiarati o
autorizzati / ha del recinto OSM.

| Provincia | Componenti | MW reali | ha OSM | MW/ha complessivo | mediana | stimati/reali prima | stimati/reali dopo |
|---|---|---|---|---|---|---|---|
| Brindisi | 68 | 172,7 | 403,6 | **0,428** | 0,41 | 1,17 | **1,06** |
| Lecce | 10 | 55,1 | 124,9 | 0,441 | 0,44 | 1,13 | 1,02 |
| Taranto | 27 | 69,1 | 135,3 | 0,511 | 0,49 | 0,98 | 0,88 |
| Bari | 12 | 17,7 | 41,4 | 0,429 | 0,46 | 1,17 | 1,07 |
| Foggia | 4 | 27,1 | 47,4 | 0,571 | 0,55 | 0,88 | 0,79 |
| **Puglia** | **122** | **348,6** | **780,3** | **0,447** | 0,46 (q1 0,35, q3 0,53) | **1,12** | **1,01** |

«Prima»: potenza dell'archivio (0,50 perché manca l'anno); «dopo»: con l'epoca presa da TZ-SAM (§ 4). Tutti gli impianti
del campione sono del 2007–2011. Il valore **0,45 per gli impianti entro il 2017 è confermato** (0,447 in Puglia); per
dimensione non c'è una tendenza netta (< 3 ha 0,47; 3–10 ha 0,41; ≥ 10 ha 0,455), quindi nessuna densità per classe di
dimensione. A Brindisi la densità misurata (0,43) è appena sotto 0,45 e la classe 3–10 ha è più rada (0,35 su 21
componenti, spesso più impianti DIA da 1 MW nello stesso recinto): il resto della differenza.

Grandi impianti autorizzati (AU) della provincia di Brindisi ritrovati in OSM (potenza autorizzata, che può essere un po'
più alta di quella realizzata):

| Comune | MW autorizzati | ha OSM | MW/ha | MWp stimati prima (0,50) | dopo (0,45) |
|---|---|---|---|---|---|
| Cellino San Marco / Brindisi (3 recinti) | 43,0 | 92,8 | 0,46 | 46,4 | 41,8 |
| Brindisi | 10,0 | 27,0 | 0,37 | 13,5 | 12,2 |
| Francavilla Fontana (2 recinti) | 8,0 | 18,4 | 0,43 | 9,2 | 8,3 |
| Torre Santa Susanna (2 recinti) | 7,56 | 23,1 | 0,33 | 11,6 | 10,4 |
| Torchiarolo | 8,0 | 17,3 | 0,46 | 8,6 | 7,8 |
| Brindisi | 10,8 | 22,2 | 0,49 | 11,1 | 10,0 |
| Brindisi (2 recinti) | 8,46 | 13,5 | 0,63 | 6,8 | 6,1 |
| San Donaci | 14,97 | 26,6 | 0,56 | 13,3 | 12,0 |
| Francavilla Fontana | 3,70 | 6,1 | 0,61 | 3,1 | 2,7 |
| **Totale** | **114,5** | **247,0** | **0,46** | **123,6 (1,08)** | **111,2 (0,97)** |

## 4. Causa e correzione

**Causa principale (correggibile)**: gli impianti OSM non hanno quasi mai `start_date`, quindi prendevano la densità
«anno ignoto» (0,50). Con gli archivi separati (decisione del 30/11), l'anno di TZ-SAM non arrivava più agli impianti OSM:
nell'unione al volo il poligono TZ-SAM doppione veniva solo scartato. In Puglia (e a Brindisi in particolare) quasi tutti
gli impianti a terra sono del Conto Energia: densità reale 0,43–0,45, quindi una sovrastima del 10–12 %.

**Correzione fatta** (generale, nessun valore di densità cambiato): `impianti_fv.epoca_da_tzsam(osm, tz, anni_tz)` dà a
ogni impianto OSM senza anno l'anno più vecchio dei poligoni TZ-SAM che lo ricoprono (stesso criterio di `doppioni`,
intersezione ≥ 30 % del più piccolo). La usano `cumulo._impianti` (la potenza dell'impianto OSM si ricalcola,
`anno_fonte = "tzsam"`; se succede, licenza e nota NC di TZ-SAM compaiono anche senza impianti «solo TZ-SAM») e
`impianti_fv.confronta_province` (colonna `n_osm_epoca_tzsam`). Prove: `test_epoca_da_tzsam`,
`test_cumulo_epoca_osm_da_tzsam`. Il ripiego `intorno.cumulo_fasce` (usato solo se manca il modulo `cumulo`) non lo fa.

Effetto (rapporto MWp stimati a terra / potenza FV Terna 2025, tetti compresi):

| Provincia | Prima | Dopo | MWp stimati prima → dopo |
|---|---|---|---|
| **Brindisi** | 0,95 | **0,86** | 577 → 526 |
| Lecce | 0,71 | 0,65 | 691 → 632 |
| Barletta-Andria-Trani | 0,64 | 0,59 | 152 → 140 |
| Taranto | 0,64 | 0,58 | 334 → 306 |
| Foggia | 0,58 | 0,58 | 529 → 526 |
| Bari | 0,44 | 0,40 | 362 → 332 |
| Matera | 0,54 | 0,51 | 175 → 165 |
| Potenza | 0,41 | 0,39 | 149 → 141 |
| Viterbo | 0,61 | 0,62 | (impianti recenti: 0,65) |
| Latina | 0,48 | 0,54 | (impianti recenti: 0,65) |
| Frosinone | 0,28 | 0,26 | |

Le province senza OSM nell'archivio di prova (tutte tranne Puglia, Basilicata e Lazio) non cambiano.

**Controllo regionale (GSE, dati pubblici)**: in Puglia a fine 2025 il 61 % dei 4.082 MW è a terra, cioè ~2.490 MW; la
somma delle stime pugliesi passa da **2.646 MWp (1,06)** a **2.462 MWp (0,99)**. Il GSE stima 4.372 ha a terra in Puglia
(superficie lorda, mediana regionale 1,9 ha/MW = 0,53 MW/ha; nazionale 2009–2011 1,75 ha/MW); OSM + solo TZ-SAM danno
5.310 ha, ma con definizioni diverse (recinto contro superficie lorda stimata) il confronto delle aree è solo indicativo.

## 5. Perché Brindisi resta la più alta (0,86)

- È davvero la provincia pugliese con più potenza a terra rispetto al totale: impianti medi di 49 kW (Lecce 25, Taranto 32;
  GSE 2025), **1.412 ore equivalenti** nel 2025 (861 GWh su 610 MW) contro 1.240–1.260 di Lecce, Foggia e Taranto (gli
  impianti a terra producono di più), e il boom del 2009–2011 di impianti da 1 MW e di grandi AU (§ 3).
- Una stima grezza della quota a terra dal numero di impianti (potenza non a terra = numero × media pugliese di ~13 kW per
  impianto non a terra) dà Brindisi ~0,74, Lecce ~0,49, Foggia ~0,83, Taranto ~0,60: indicativa, perché la taglia media
  dei tetti cambia da provincia a provincia; vuol dire che a Brindisi può restare una sovrastima del 5–15 %, coerente con
  la densità misurata (0,43 invece di 0,45) e con la classe 3–10 ha più rada.
- Foggia è sotto (0,58) perché ha molti impianti nuovi (da 737 MW a fine 2024 a 906 MW a fine 2025, GSE) che TZ-SAM Q1 2024
  non vede e OSM non ha ancora disegnato: la regione torna in pari (0,99) anche perché i due errori si compensano.
- Altre anomalie da guardare: **Enna 0,93** (solo TZ-SAM, nessun OSM siciliano nell'archivio di prova).

## 6. Da decidere (Paolo)

1. Confermare la correzione «epoca da TZ-SAM» nell'unione al volo (fatta nel codice, nessun valore di densità cambiato).
2. Lasciare 0,45 per gli impianti entro il 2017: la verifica sull'anagrafe pugliese (122 impianti, 349 MW) dà 0,447. Non
   proporre una densità per classe di dimensione né una specifica per Brindisi (0,43): differenza piccola, campione piccolo.
3. Fare lo stesso controllo con Atlaimpianti quando sarà raggiungibile (da un PC: la nota legale non è una licenza aperta,
   quindi solo verifica interna) e ripetere il confronto per provincia sull'archivio nazionale costruito sul server.
4. Eventuale: portare l'epoca da TZ-SAM anche nel ripiego `intorno.cumulo_fasce`.

## 7. Come rifare la verifica (script fuori dal repository)

In `/home/claude/dati_tappe/BR/script/`: `tag_osm.py` (tag delle aree solari dal PBF della Puglia), `copertura.py` (file
di pannelli nei recinti), `osm_tz.py` (recinti contro sagome TZ-SAM), scarico delle tabelle dell'anagrafe a pagine per
`OBJECTID` (`curl …/MapServer/<n>/query?where=OBJECTID>…&orderByFields=OBJECTID`), `unisci_sit.py`, `densita_reale.py`
(componenti e densità reale), `ipotesi.py` (tabella del § 2), `caso.py <codice pratica>` (singolo impianto),
`effetto.py` (rapporti prima/dopo dal CSV interno di Terna).
