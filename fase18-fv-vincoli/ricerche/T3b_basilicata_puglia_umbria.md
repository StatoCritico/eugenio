# Tappa 3b – Basilicata, Puglia, Umbria: fonti regionali per i vincoli del FV a terra (ricerca del 01/12/2026)

Agente della tappa 3b, ramo `claude/fv18-tappa-t3b`. Caso del webinar: Ferrandina (MT), Fg. 66 p.lla 220; caso del post
del Radar GIS: Murgia (Altamura/Gravina). Codice: `fv_vincoli/regioni/{__init__,puglia,basilicata,umbria}.py`; strati in
fondo a `registro.toml` (blocco «tappa 3b»); regole in `regole_idonee.toml`. Raggiungibilità = prova dal workspace del
01/12/2026 (proxy dell'agente): «sì» vuol dire che il servizio ha risposto con dati.

## 1. Convenzione `regione` / `sostituisce` del registro

L'agente dell'Emilia-Romagna usa (o userà) lo stesso campo; nel codice comune non c'era ancora, l'ho definito così:

| campo | significato |
|---|---|
| `regione = "Puglia"` | strato regionale: pertinente solo per i terreni di quella regione. Fuori si **toglie** dagli esiti (non è «non disponibile» e non abbassa il giudizio); con la regione ignota restano solo gli esiti che trovano qualcosa |
| `sostituisce = ["paesaggio_136", …]` | dentro la regione, se l'archivio regionale c'è, gli esiti degli strati nazionali elencati si tolgono e l'esito regionale lo dice (`sostituisce`, nota «prevale sugli strati nazionali …»); se l'archivio regionale manca restano quelli nazionali (ripiego) |
| `modulo = "regioni.puglia"` | moduli nel sottopacchetto `fv_vincoli/regioni/`: `fv_vincoli.modulo()` ora accetta nomi con il punto |

`regioni.applica(esiti, strati, ctx)` è chiamata alla fine di `analisi.esiti_strati` (riga aggiunta, protetta da
try). La regione del terreno viene da `ctx["regione"]` o dal codice ISTAT del comune (`idonee.regione`). Ogni tema
nazionale è sostituito da **una sola** fonte regionale per regione (prova `test_registro_regionale_coerente`).

## 2. Puglia

Servizi del SIT: https://webapps.sit.puglia.it/arcgis/rest/services (ArcGIS 10.11, cartelle Operationals,
Operationals2, Operationals3): **raggiungibili** (a tratti il proxy chiude la connessione: le chiamate si ripetono).

| Tema | Servizio (URL intero) | Licenza (dove letta) | Esito |
|---|---|---|---|
| PPTR (beni paesaggistici artt. 136 e 142, ulteriori contesti art. 143, vincolo idrogeologico UCP) | https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/PPTR_APPROVATO/MapServer – gruppi «PPTR aggiornato alla DGR …»: il più recente è **DGR 1155/2026** (strati 2–64); poi DGR 328/2026, 1112/2025 … | **IODL 2.0** (metadato RNDT/INSPIRE r_puglia:96cc1031-ba4c-43a4-9aab-b2afd8da4545: useLimitation e otherConstraints «Italian Open Data License (IODL 2.0)»; letto su data.europa.eu, https://data.europa.eu/api/hub/repo/datasets/r_puglia-96cc1031-ba4c-43a4-9aab-b2afd8da4545.ttl) | **fatto**: `pug_pptr_bp_136` (sostituisce `paesaggio_136`), `pug_pptr_bp_142` (sostituisce `paesaggio_142_acque/boschi/umide/usi_civici/archeo`), `pug_pptr_ucp` (dal 02/12/2026 diviso in `pug_pptr_ucp_esclude`, `_condiziona`, `_segnala`: vedi `UCP_PPTR_Puglia.md`), `pug_pptr_vincolo_idrogeologico` (sostituisce `vincolo_idrogeologico` di B, che ha licenza non dichiarata). Mostrabili |
| Aree non idonee FER (R.R. 30/12/2010 n. 24) | https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/FERAreeNonIdonee/MapServer (aree protette, Ramsar, SIC/ZPS, IBA, REB, UNESCO, 136, beni culturali + 100 m, 142 con fasce, PUTT, coni visuali 4/6/10 km, grotte, lame, versanti; gruppo P.A.I.) | **nessuna** (metadato r_puglia-13af9210-2f6a-4c75-8923-568bbec48f58: licenza «Nessuno») | **fatto** `pug_rr24_non_idonee` (senza il gruppo PAI), segnala / prudente condiziona, non mostrabile. Regola `pug_rr24_informa` |
| PAI (UoM Puglia: AP/MP/BP idraulica, PG1–PG3 frane, R2–R4 rischio; Bradano: fasce Tr 30/200/500, rischio R1–R4 e ASV; Fortore) | stesso servizio, strati 20–34 (date: idraulica 15/02/2022, frane 01/04/2022, rischio 19/11/2019) | nessuna | **fatto** `pug_pai_alluvioni_ap/mp/bp` e `pug_pai_rischio` (non mostrabili). Si **sommano** alla mosaicatura ISPRA (nessuna sostituzione: la copia del SIT è del 2022, il Fortore ha classi diverse, le frane ISPRA v5.0 del 2024 sono più recenti) |
| Censimento impianti FER (DGR 2122/2012) | https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/ImpiantiFERDGR2122/MapServer (0 biomasse 51, 1 eolico 1.450, 2 FV 3.719 poligoni; campi STATO_IMPIANTO, STATO_PRATICA_AUTORIZZAZIONE, IMPATTO, TIPO_AUTORIZZAZIONE); anche `ImpiantiFER` (AU telematica/pre-telematica, DIA, annullamenti) e `ImpiantiFERNotDGR2122` | nessuna (metadato r_puglia-f7189d9b-d639-4594-9b15-8ad06eb14435: «Nessuno») | **fatto** `pug_impianti_fer_2122` (gruppo cumulo, informa, non mostrabile) e `puglia.impianti_autorizzati(terreno, ctx, fasce_km)`: numeri e ettari per fascia e per stato (realizzato, autorizzato, in iter, non noto; decaduti a parte) **per la tappa 4** |
| Siti di interesse nazionale | https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/SIN/MapServer/0 (18 poligoni) | nessuna | **fatto** `pug_sin` (fonte ufficiale regionale; sostituisce `sin`, che non ha ancora un archivio) |
| Aree percorse dal fuoco | nessun perimetro aperto (agente B). Su dati.puglia.it: «Eventi incendi 2017-2024», 3.853 punti (bosco, macchia, canneti) https://dati.puglia.it/ckan/dataset/eventi-incendi-2017-2024 | **CC BY 4.0** (scheda CKAN) | **fatto** `pug_incendi_eventi`: punti, «segnala» entro 500 m |
| Vincolo idrogeologico | agente B: `Operationals2/AreeVincoloIdrogeologico` (licenza non dichiarata) | – | in Puglia prevale `pug_pptr_vincolo_idrogeologico` (IODL 2.0) |
| Siti da bonificare | agente B: `Operationals/SitiContaminati` | non dichiarata | invariato |
| Altri servizi utili trovati | `Operationals2/HabitatDGR2442` (habitat della DGR 2442/2018, citati dall'art. 2 c. 2 della L.R. 26/2026), `Operationals/UliviMonumentali`, `Operationals3/AreeProduzioneDOPIGPAgroalimentari` (art. 5 c. 1 L.R. 26/2026), `Operationals/UsiCivici`, `Operationals/PPTR_ADOTTATO` | da leggere | **da fare** (proposta: habitat come «verifica» delle aree idonee regionali; DOP/IGP e ulivi come informazione agricola) |

### Legge sulle aree idonee (approvata il 10/11/2026)

**Pubblicata**: L.R. Puglia 24 novembre 2026, n. 26, BURP n. 94 del 26/11/2026, in vigore lo stesso giorno (art. 12,
legge urgente). Testo letto: https://burp.regione.puglia.it/documents/20135/2860041/LR_26_2026.pdf/89dcebb7-d137-7582-0bcc-0d834d741df8?version=1.0&t=1795707548865
e https://bussolanormativa.consiglio.puglia.it/public/Leges/LeggeNavscroll.aspx?id=14358 (stato «vigente dal 26/11/2026»).
Cosa cambia per il FV a terra:
- art. 2 c. 1: valgono le aree idonee statali (art. 11-bis c. 1);
- art. 2 c. 2: aree idonee **ulteriori**, purché non nelle aree dell'art. 11-bis c. 4 lett. b e m (500 m dai beni) e
  non negli **habitat fuori Natura 2000 della DGR 2442/2018**: lett. d **300 m da stazioni AT della RTN e cabine AT/MT**
  (compatibilmente con la pianificazione del gestore e gli stalli) → regola `pug_stazioni_300` ora **vigente**
  (affidabilità media: al più «idonea da confermare»); lett. e impianti del servizio idrico (350/100 m, nella
  disponibilità del gestore); lett. c ricarica (500 m, solo per la ricarica); lett. f data center/idrogeno (350 m,
  asserviti); lett. g siti di enti pubblici e ricerca (autoconsumo prevalente); lett. i agrivoltaico di imprese
  agricole entro 300 m da fabbricati D7/D10 o 150 m da pozzi → regola informativa `pug_lr26_altre`;
- art. 5: ulivi, DOP/IGP/STG/DOC/DOCG/De.Co., biologico, paesaggi rurali storici = di norma «prove evidenti di effetti
  negativi» sull'agricoltura (anche 5 anni dopo sostituzione o espianto per Xylella); nelle aree agricole idonee per la
  legge regionale **solo agrivoltaico avanzato**; limite dello **0,8 % della SAU** regionale → regola `pug_lr26_agricolo`;
- art. 1 c. 7–10: impatti cumulativi in VIA, linee guida entro 180 giorni (collegamento con la tappa 4);
- art. 7: non si applica alle procedure in corso (salvo scelta del proponente);
- R.R. 24/2010 (aree non idonee): la legge **non** lo richiama né lo abroga; dopo l'art. 11-bis e la Corte cost.
  156/2026 resta solo come indicazione → strato «segnala».
Non ancora esaminata dal Consiglio dei ministri (termine di 60 giorni dalla pubblicazione).

## 3. Basilicata

RSDI: http://rsdi.regione.basilicata.it/rbgeoserver2016 – **non raggiungibile** dal workspace (503 «upstream connect
error … connection timeout» il 30/11 e il 01/12/2026 alle 00:30 e alle 07:46; anche https, www.regione.basilicata.it e
dati.regione.basilicata.it). I nomi dei servizi e le licenze sono stati letti nel catalogo nazionale RNDT
(https://geodati.gov.it, CSW https://geodati.gov.it/RNDT/csw), che rispecchia il catalogo della RSDI.

| Tema | Servizio (dal catalogo RNDT) | Licenza | Esito |
|---|---|---|---|
| PPR – art. 136 | http://rsdi.regione.basilicata.it/rbgeoserver2016/b_paes_136/wfs?request=GetCapabilities&service=WFS&version=2.0.0 (layer `ppr:beni_paesaggistici_136`); viali e parchi della rimembranza art. 136 `ppr:beni_parchi_rimembranza_art136` | **IODL 2.0** (schede r_basili:7ccb5ec5:15f2438228e:-7ab4 e altre: «Licenza IODL 2.0») | adattatore **fatto** `bas_ppr_136`, da provare dal server |
| PPR – art. 142 lett. a, b, c (fasce) | `ppr:beni_paesaggistici_art_142a_buffer`, `_art_142b_buffer`, `beni_paesaggistici_142c_buffer` | IODL 2.0 | `bas_ppr_142_acque` |
| PPR – lett. d, g, i, l, m | `ppr:beni_paesaggistici_142d_montagne`, `_art142_g`, `_art142_i`, `_art142_l_vulcani`, `_art142m_ope_legis` | IODL 2.0 | `bas_ppr_142_montagne/boschi/umide/vulcani/archeo` (sostituiscono i nazionali) |
| PPR – lett. f parchi | `b_paes_142_let_f` | IODL 2.0 | non usato: restano le aree protette dell'EEA |
| Beni culturali art. 10 (monumentali, archeologici, **tratturi**, parchi della rimembranza) | `ppr:beni_monumentali_art_10`, `ppr:beni_interesse_archeologico_art_10`, `ppr:beni_archeologici_tratturi_art10`, `ppr:beni_parchi_rimembranza_art10` | IODL 2.0 | `bas_ppr_beni_culturali` (si somma a Vincoli in Rete) |
| Art. 45 (tutela indiretta) | nessuna scheda separata nel catalogo | – | resta Vincoli in Rete (agente A) |
| Art. 143 | `ppr:beni_paesaggistici_art_143_geositi`, `ppr:beni_paesaggistici_art143_alberi_monumentali` | IODL 2.0 | `bas_ppr_143` |
| SIN Val Basento (Ferrandina–Pisticci, Salandra–Ferrandina), Tito | solo WMS nel catalogo: http://rsdi.regione.basilicata.it/rbgeoserver2016/sin/ferrandina_pisticci/wms?… | non indicata | `bas_sin` (WFS del workspace `sin` da provare; non mostrabile). **Rilevante per Ferrandina** |
| Aree percorse dal fuoco 2005–2025 | `aree_percorse_dal_fuoco/incendi_<anno>` (schede RNDT per anno) | IODL 2.0 (agente B) | adattatore di B **provato**: la RSDI non risponde (timeout); da provare sul server |
| Uso del suolo regionale 2013 | http://rsdi.regione.basilicata.it/rbgeoserver2016/uso_territorio/uso_suolo_basilicata/wfs?request=GetCapabilities&service=WFS&version=2.0.0 | non letta | **non fatto**: la carta ISPRA 2023 a 10 m (agente B) è più recente |
| Capacità d'uso dei suoli | nessuna scheda «capacità d'uso» nel catalogo; c'è il servizio «Carte Suolo» http://rsdi.regione.basilicata.it/rbgeoserver2016/carte_suolo/wfs?request=GetCapabilities&service=WFS&version=2.0.0 (granulometria, reazione…) | non letta | `bas_capacita_uso_suoli`: scelta per parola chiave «capacit», informa, non mostrabile |
| PAI AdB Basilicata (ora Distretto dell'Appennino meridionale: frane, alluvioni Tr 30/200/500, rischio) | nessun WFS nel catalogo RNDT né sul sito del Distretto (https://www.distrettoappenninomeridionale.it, raggiungibile a tratti); webGIS dell'ex AdB | – | **non fatto**: resta la mosaicatura ISPRA (valore tecnico). Proposta: chiedere al Distretto i servizi o gli shapefile |
| Vincolo idrogeologico | webGIS dell'Ufficio Foreste (digitalizzazione 2023–2024), nessuna scheda RNDT | – | **non fatto** (resta «non disponibile», agente B) |
| Legge sulle aree idonee | nessuna legge al 01/12/2026 (regola `nessuna_legge_basilicata` invariata) | – | – |

## 4. Umbria

- **Legge**: L.R. Umbria 16/10/2025 n. 7 «Misure urgenti per la transizione energetica e la tutela del paesaggio umbro»
  (BUR n. 51 del 17/10/2025, testo letto: https://consiglio.regione.umbria.it/sites/default/files/2026-02/legge-regionale-16-10-2025-n-7-umbria_0.pdf),
  mod. L.R. 7/04/2026 n. 4. Art. 3 c. 1: aree idonee lett. a–y (fra cui lett. e: insediamenti produttivi con buffer di
  500 m anche nello spazio rurale; lett. n: 300 m da A1, E45, raccordi Terni-Orte e Perugia-Bettolle; lett. o: 300 m
  dalle ferrovie; lett. y: Allegato A). **Art. 3 c. 4: cartografia «ai fini ricognitivi»**, liberamente consultabile sul
  WebGIS. Art. 4: aree non idonee (beni tutelati con 500 m per il FV, Natura 2000, PAI fasce A e B e R3–R4…).
- **Contenzioso**: ricorso 48/2025 (artt. 1 c. 2, 3 c. 1 lett. y e All. A, 4 c. 1, 5 c. 1) e ricorso 11/2026 (L.R.
  4/2026); ordinanza 189/2026 (intervento di terzi inammissibile, https://www.cortecostituzionale.it/scheda-pronuncia/2026/189);
  udienza pubblica del 17/11/2026: **sentenza non trovata al 01/12/2026**. La Regione (nota prot. 67913/2025 citata
  dall'Ordine degli ingegneri di Perugia) considera disapplicati gli artt. 4 e 5.
- **Cartografia**: WebGIS «Impianti a Fonti Rinnovabili – Aree di Accelerazione e Aree Idonee»,
  https://siat.regione.umbria.it/webgisimpfer, online dal 01/06/2026 (aree idonee per fonte, zone di accelerazione del
  PRIZAT preadottato con DGR 473/2026, vincoli). **Non raggiungibile** dal workspace (siat, umbriageo, www e dati
  .regione.umbria.it: connessione chiusa); la pagina richiesta con WebFetch è stata bloccata dal sistema dei permessi.
  Servizio, campi e **licenza non verificati**: nessuna fonte secondaria cita WMS/WFS, download o licenza.
- **Implementazione**: `umb_aree_idonee` (effetto «idonea», non mostrabile, licenza «da verificare») e
  `umb_zone_accelerazione` (informa). Adattatore configurabile (`FV_UMBRIA_URL`, ArcGIS REST o WFS, strati scelti per
  parola chiave «idone»/«accelera», «non idonee» escluse). Regola `umb_cartografia_idonee`: tipo idonea, affidabilità
  **media**, quindi al più **«idonea da confermare»** e non «idonea»: (1) cartografia per legge solo ricognitiva,
  (2) criteri legati a destinazione urbanistica, titolarità o progetto (CER, impianti esistenti), (3) legge impugnata
  con sentenza pendente, (4) licenza non letta. Regola informativa `umb_lr7_informa` (stato «incerta»).
- **PPR e PAI dell'Umbria**: PPR solo preadottato (2012): restano SITAP e strati regionali dell'agente A; PAI del Tevere
  (Distretto dell'Appennino centrale): resta la mosaicatura ISPRA. Non implementati.

## 5. Prove dal vivo (workspace, 01/12/2026)

File in `/home/claude/dati_tappe/T3b/` (fuori dal repository): `prove/ferrandina.geojson` (D547 Fg. 66 p.lla 220, dal
WFS catastale), `prove/murgia.geojson` (Altamura A225 Fg. 123 p.lla 15), archivi della Puglia sul riquadro 16,40–16,65
E × 40,75–40,95 N in `archivi/`, esiti in `prove/esiti_*.json`. Vedi il resoconto (README, sezione della tappa 3b).

Risultati (01/12/2026, archivi della Puglia costruiti dal vivo su riquadro; strati nazionali assenti nel workspace):
- archivi: PPTR 136 2 elementi, PPTR 142 503, UCP 1.605, vincolo idrogeologico 53, R.R. 24/2010 3.250 (uno strato
  raster dei coni visuali saltato), PAI AP 8, MP 5, BP 5, rischio 68, incendi 80 punti, censimento FER 241 (il servizio
  rifiuta il parametro `objectIds`: l'adattatore passa da sé a `where OBJECTID IN (…)`), SIN 0 nel riquadro;
- **Murgia** (Altamura, A225 Fg. 123 p.lla 15, 3,17 ha, 900 kWp, CER): UCP «Siti di rilevanza naturalistica: Murgia
  Alta» e area di rispetto dei boschi su tutto il terreno; bosco del PPTR a 12 m; incendio di bosco del 28/06/2022 a
  163 m; aree non idonee R.R. 24/2010 (SIC/ZPS, IBA, sistema di naturalità) su tutto il terreno; nessun PAI; impianti del
  censimento entro 20 km: FV 51 realizzati (165 ha), 4 autorizzati (53 ha), 4 in iter (155 ha), 5 decaduti; eolico 47
  realizzati; il più vicino a 3,8 km. Idoneità «da verificare» (mancano gli altri archivi), regola `pug_stazioni_300`
  valutata. Giudizio «da verificare». (02/12/2026: con gli UCP divisi per tipo i due contesti escludono, superficie
  utile 0 e giudizio «non fattibile»: `UCP_PPTR_Puglia.md`, § 4.)
- **Ferrandina** (D547 Fg. 66 p.lla 220, 6,05 ha): gli strati `bas_*` sono «non disponibili» (RSDI non raggiungibile);
  nessun esito `pug_*` (tolti fuori regione).
Esiti completi in `/home/claude/dati_tappe/T3b/prove/esiti_murgia.json` e `esiti_ferrandina.json`.
