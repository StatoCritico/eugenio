# Valutazione vincoli FV a terra – fonti dell'Emilia-Romagna (30/11/2026)

Richiesta di Paolo (30/11, 21:16, decisione V9 del piano `PIANO_VINCOLI_FV_2026-11-30.md`): «fai ricerche per rimuovere
tutti i "parziale" e "no" dall'Emilia-Romagna». Tre agenti in parallelo, solo ricerca, nessuna modifica al codice. I
dettagli completi (URL interi, nomi degli strati, prove fatte dal workspace, licenze lette) sono nel repository, sul ramo
`claude/2026-11-30-fv-vincoli` (commit `8f8cd3c`):
`fase18-fv-vincoli/ricerche/ER_1_urbanistica_idonee_paesaggio.md`, `ER_2_rischi_incendi_sismica.md`,
`ER_3_infrastrutture_siti_impianti.md`.

## 1. In sintesi

- Sui 37 controlli delle tabelle sotto, per l'Emilia-Romagna **20 sono «Sì»**, 2 «Sì in parte», 6 **«Parziale»** e
  9 **«No»** (quasi tutti dati che stanno solo presso Comuni, gestori di reti o nel servizio interno dei PUG).
- **Paesaggio**: con la **DGR 1018 del 22/06/2026** la Regione ha assunto, insieme al MiC, la proposta di adeguamento
  cartografico del PTPR, con la ricognizione di tutti i beni degli artt. 136 e 142 (deposito dal BURERT 183 del
  15/07/2026, osservazioni chiuse il 12/11/2026). Gli shapefile del catalogo regionale (CC BY, aggiornati al
  24/06/2026) sono quelli di questa proposta e `fase17-cer-fv/cer_fv/vincoli.py` li scarica già. **Efficacia giuridica
  solo dopo l'adozione**: la relazione deve dirlo. Usi civici (art. 142 lett. h) mappati per tutti i 330 Comuni.
- **Pericolosità**: il GeoNode dell'Autorità di bacino distrettuale del fiume Po ha 290 strati in **CC BY 4.0**
  (pericolosità e **rischio R1–R4**, PGRA vigente e III ciclo, dissesti della variante PAI 2025) e risponde dal workspace:
  ufficiale, meglio del mosaico ISPRA.
- **Incendi**: catasto regionale delle aree percorse dal fuoco **2003–2025**, CC BY 4.0, con bosco/pascolo/altro.
- **Infrastrutture e suolo**: **DBTR** regionale (CC BY 4.0: linee AT, strade con classifica del Codice della strada e
  confine stradale, ferrovie, aeroporti, cimiteri, cave) solo via WMS punto per punto; **uso del suolo 2023 1:10.000**
  (CC BY 4.0, WFS aperto) con la classe «Impianti fotovoltaici» (1.043 poligoni, 1.997 ha) utile anche al cumulo.

## 2. Tabella controllo per controllo (Emilia-Romagna)

### «Si può fare?»

| Controllo | Prima | Ora | Fonte | Licenza |
|---|---|---|---|---|
| Destinazione urbanistica | No | **Parziale** | territorio urbanizzato dei PUG (~36 Comuni su 330); mosaico PSC con GetFeatureInfo (~1/3 dei Comuni); banca dati PUG solo web, servizio interno | CC BY |
| Tavola dei vincoli (art. 37 L.R. 24/2017) | – | **No** | solo nel servizio interno dei PUG | – |
| Aree idonee regionali | Parziale | **Parziale** | L.R. 5/2026 e testo coordinato con la L.R. 15/2026: regole applicabili (aree agricole idonee tra 0,8 % e 1,5 % della SAU regionale, 2,5 % della SAU comunale); mappatura dell'art. 8 c. 3 e monitoraggio SAU **non pubblicati** al 30/11 | testo di legge |
| Uso del suolo | Sì (ISPRA 10 m) | **Sì, migliore** | uso del suolo 2023 (ed. 2025) 1:10.000, WFS regionale | CC BY 4.0 |
| Capacità d'uso dei suoli | – | **Sì** | carta 1:50.000 ed. 2021 (SHP + WMS) | CC BY 4.0 |
| Colture in atto | – | **Sì** | Arpae iCOLT 2008–2026 | CC BY 4.0 |
| Colture certificate | – | **No** | dato aziendale (AGREA non ceduto, decisione del 24/11) | – |

### «Dove sono i vincoli?»

| Controllo | Prima | Ora | Fonte | Licenza |
|---|---|---|---|---|
| Art. 136 | Parziale | **Sì** | catalogo RER, ricognizione DGR 1018/2026 | CC BY |
| Art. 142 lett. a–g, i, m | Parziale | **Sì** | catalogo RER (lett. f con le aree di protezione esterna dei parchi da aggiungere; lett. i ora nel catalogo) | CC BY |
| Art. 142 lett. h, usi civici | No / parziale | **Sì** | 286 aree accertate, 194 punti incerti, presenza per tutti i 330 Comuni | CC BY |
| Art. 142 c. 2 (zone escluse) | – | **No** | competenza comunale, nessun file | – |
| Art. 143 / tutele PTPR | Parziale | **Sì**, ricognitivo | mosaico PTPR/PTCP, alberi monumentali, geositi | CC BY / CC BY 4.0 |
| Siti UNESCO | – | **Parziale** | solo PDF del PTPR | – |
| Beni culturali | Parziale | **Parziale** | archeologici Sì (305 poligoni, diretta e indiretta); architettonici solo punti (10.448), senza perimetri né tutela indiretta, licenza non dichiarata | CC BY / non dichiarata |
| PAI alluvioni / PGRA | Sì (ISPRA, tecnico) | **Sì, ufficiale** | AdBPo: PGRA vigente + III ciclo 2027–2033 (in salvaguardia) | CC BY 4.0 |
| Fasce fluviali PAI | – | **Sì in parte** | PAI Po vigente; variante 2025 Reno/Romagnoli/Conca-Marecchia solo PDF | CC BY 4.0 |
| PAI frane P1–P4 | Sì (ISPRA) | **Sì, ufficiale** | dissesti della variante PAI 2025 (Delibera CIP 13/2025); nella parte Po PAI 2001 + carta inventario | CC BY 4.0 |
| Rischio R1–R4 alluvioni | Parziale | **Sì** | AdBPo, classi di rischio del distretto | CC BY 4.0 |
| Rischio R1–R4 frane | Parziale | **Sì in parte** | zone PS267 a rischio molto elevato su tutta l'ER; R1–R4 completo solo nel Reno | CC BY 4.0 |
| Inventario frane | Sì (IFFI, CC BY-SA) | **Sì, regionale** | carta inventario 1:10.000 (179.072 poligoni) e frane maggio 2023 (74.702) | CC BY 4.0 |
| Vincolo idrogeologico | Parziale | **No** | nessun perimetro aperto (né Regione, né Province, né Comuni) | – |
| Aree percorse dal fuoco | Parziale | **Sì** | catasto regionale 2003–2025 (valore legale: catasto comunale) | CC BY 4.0 |
| Microzonazione sismica | Da verificare | **Sì dove c'è lo studio** | WebMS nazionale (CNR-IGAG per il DPC): 277 Comuni con MS2/MS3, 84 senza | CC BY 4.0 |
| Reticolo e fascia di 10 m (R.D. 523/1904) | Sì (DBSN) | **Sì** | DBTR 1:5.000 (fascia calcolata, indicativa) | CC BY 4.0 |
| Demanio idrico e reticolo dei Consorzi | – | **No** | nessun dato aperto | – |

### «Cosa c'è intorno?»

| Controllo | Prima | Ora | Fonte | Licenza |
|---|---|---|---|---|
| Linee AT/AAT | Sì (OSM) | **Sì** | DBTR (tratte e tralicci, WMS) | CC BY 4.0 |
| Fasce AT (DPA) | No | **Parziale** | DPA indicative della Regione (nota del 18/02/2009); il DBTR non ha la tensione | atto pubblico |
| Linee MT/BT, gasdotti, acquedotti | No | **No** | non pubblicati | – |
| Fasce comunali (strade, ferrovie, cimiteri, pozzi…) | – | **No** | esistono nella Tavola dei vincoli del PUG, non accessibile | – |
| Strade e classifica CdS | Sì (OSM, dedotta) | **Sì, migliore** | DBTR (classifica A…F, confine stradale) | CC BY 4.0 |
| Centri abitati (art. 4 CdS) | – | **No** | solo delibere comunali | – |
| Ferrovie, aeroporti, cimiteri | Sì (OSM) | **Sì** | DBTR, PRIT 2025 | CC BY 4.0 |
| Siti contaminati | Parziale (SIN) | **Sì (punti)** | anagrafe regionale, 1.455 siti in CSV; SIN Fidenza e OGR Bologna | cc-by |
| Cave, discariche, RIR | Sì (ISPRA/OSM) | **Sì** | uso del suolo 2023, ARPAE (RIR aggiornati a 01/2026) | CC BY 4.0 |
| FV a terra esistente (cumulo) | Parziale | **Sì fino al 2023** | uso del suolo 2023, classe «Impianti fotovoltaici» | CC BY 4.0 |
| FV in VIA, screening, PAUR | Parziale | **Parziale** | ViaVas: 150 procedure con il Comune, senza geometrie né export | non dichiarata |
| FV autorizzato senza VIA (AU/PAS) | Parziale | **No** | solo atti singoli ARPAE | – |

## 3. Cosa resta e a chi chiederlo (proposta di lettere, dopo la riunione dei rami)

| Dato | A chi |
|---|---|
| Servizio pubblico della banca dati PUG con la **Tavola dei vincoli** (strati `V_*`: vincolo idrogeologico, fasce di rispetto comunali, centri abitati) | Regione ER, Area Territorio, Città, Paesaggio |
| Mappatura delle aree idonee (art. 8 L.R. 5/2026) e monitoraggio SAU | Regione ER, strutture energia, agricoltura e urbanistica |
| Art. 142 c. 2 | Comuni |
| Beni architettonici (perimetri, tutela indiretta, licenza) | Segretariato regionale MiC (si può unire alla lettera al MiC già pronta) |
| Perimetri UNESCO | Regione ER, adeguamento PTPR |
| Vettori delle fasce della variante PAI 2025 | Autorità di bacino del Po |
| Dissesto vigente dei PTCP nella parte Po | Province e Regione |
| Demanio idrico e reticolo dei Consorzi | Agenzia regionale per la sicurezza territoriale, Consorzi di bonifica / ANBI ER |
| Estrazione completa del DBTR | Archivio Cartografico regionale (lettera già in attesa) |
| Linee MT/BT; fasce della rete nazionale | ARPAE (catasto CEM), e-distribuzione, Terna |
| Gasdotti; acquedotti e pozzi | Snam e distributori; Atersir e gestori |
| Export di ViaVas; elenco delle AU FER | Regione ER Area VIA; ARPAE |
| Vincoli aeroportuali | ENAC |

## 4. Avvertenze per l'implementazione

- PGRA III ciclo e variante PAI 2025 sono **adottati, non approvati**: si mostrano «in salvaguardia» accanto al vigente.
- Il WFS `geologia10k` non filtra per riquadro: si usa lo zip. Lo zip PSAI dà 404 (sostituito da `ps267_20260127`
  dell'AdBPo). Il download del DBTR dà HTTP 500 dal workspace (il WMS risponde). La copia ARPAE dell'uso del suolo 2023
  non ha i seminativi: si usa il WFS regionale.
- Le aree allagate di maggio 2023 sono «a utilizzo riservato»: solo collegamento.
- Catasto incendi regionale: base; il valore legale è nel catasto comunale («verificare il catasto comunale»).
- Non verificati: il testo finale della L.R. 15/2026 sul BUR del 27/10/2026, la parte del Forlivese nel bacino del Tevere,
  i dati delle Unioni di Comuni.
