# Emilia-Romagna – rischi idrogeologici, vincolo idrogeologico, incendi, sismica, reticolo (30/11/2026)

Ricerca per la pagina «Valutazione vincoli per fotovoltaico a terra». Solo lettura, nessuna modifica al codice.
Stato: completato il 30/11/2026.

## Tabella riassuntiva (Emilia-Romagna)

| Controllo (§ 3.3 del piano) | Prima | Ora per l'ER | Fonte principale | Licenza (letta) |
|---|---|---|---|---|
| PAI alluvioni / PGRA pericolosità P1–P3 | Sì (ISPRA, valore tecnico) | **Sì, ufficiale**: PGRA vigente per UoM e ambito + **III ciclo 2027–2033** (DSG 4/2026, in salvaguardia) | AdBPo GeoNode, WFS `https://webgis.adbpo.it/geoserver/ows` (`<uom>_p{1,2,3}_<ambito>_vigente`, `*_pda2025`); zip `AA_pda2025_DSGn4_2026.zip` | CC BY 4.0 |
| Fasce fluviali PAI (A, B, C) | – | **Sì**: PAI Po vigente e agg. 15/07/2026; Reno/Romagnoli/Conca-Marecchia nella variante PAI 2025 (tavole PDF; vettori delle fasce **non trovati**), PAI regionali vigenti nel CKAN | AdBPo (`paipo_fascia*`), CKAN ER | CC BY 4.0 / cc-by |
| PAI frane (pericolosità) | Sì (ISPRA mosaico) | **Sì, ufficiale** per Reno, Romagnoli, Conca-Marecchia: dissesti variante PAI 2025 con **P1–P4** e stato attivo/quiescente; UoM Po: PAI 2001 (Fa/Fq/Fs) + carta inventario 10k (il vigente è nei PTCP: non aperto in un solo strato) | AdBPo `dissesto_versante_20260127`, `ZZZ01_DIS_AREEFRANAPAI_*` | CC BY 4.0 |
| Rischio R1–R4 alluvioni | Parziale | **Sì**: classi R1–R4 del distretto (2020, II ciclo); per UoM anche nel CKAN ER | AdBPo `aaa02_f_itb2018_classrisk`; CKAN «Direttiva Alluvioni 2019 … rischio» | CC BY 4.0 |
| Rischio frane R1–R4 | Parziale | **Sì in parte**: R4/zone PS267 aggiornate 2025 su tutta l'ER; R1–R4 completo solo Reno (+ art. 13 Romagnoli, Marecchia-Conca) | AdBPo `ps267_20260127`; CKAN PAI Reno `abrperimpai*` | CC BY 4.0 / cc-by |
| Inventario frane (attive/quiescenti) | Sì (IFFI, CC BY-SA) | **Sì, regionale 1:10.000** (179.072 poligoni, classi a1* attive / a2* quiescenti) | CKAN `r_emiro_2017-06-14t131444`, zip 158 MB; WFS `geologia10k` (filtro bbox non funziona: usare lo zip) | CC BY 4.0 |
| Frane maggio 2023 | – | **Sì** (74.702 poligoni, agg. nov. 2025) | CKAN `r_emiro_2025-11-26t103728`, zip 43 MB | CC BY 4.0 |
| Aree con indirizzi normativi/salvaguardia frane 2023 (+20 m) | – | **Parziale**: metadato CC BY 4.0 ma **nessun file** scaricabile; ricostruibile (frane > 100 m² + 20 m) | CKAN `r_emiro_2025-11-26t103744` | CC BY 4.0 (metadato) |
| Vincolo idrogeologico R.D.L. 3267/1923 | Parziale («non disponibile» per l'ER) | **No** (resta): nessun perimetro aperto a livello regionale, provinciale, metropolitano o comunale trovato; il modello dati PUG ha il campo `VIN_IDG` in `V_RNS_PL`, ma la banca dati PUG non pubblica la Tavola dei vincoli | – (chiedere al Comune/Unione) | – |
| Aree percorse dal fuoco (L. 353/2000) | Parziale (EFFIS ≥ 30 ha, dal 2016) | **Sì**: catasto regionale **2003–2025**, 2.441 + 59 poligoni, con `MACRO_UDS` BOSCO/PASCOLO/ALTRO e campo `VINCOLI` | CKAN `catasto-regionale-delle-aree-percorse-dal-fuoco`; `AreePercorseDalFuoco.zip` + zip annuale 2025 | CC BY 4.0 (CKAN `cc-by` + note legali del sito) |
| Microzonazione sismica | Da verificare | **Sì** dove c'è lo studio: WFS nazionale WebMS (zone stabili/instabili L1–L3, fattori FA/FH); ER: 277 Comuni con MS2/3, 84 senza | `http://150.146.31.58/geoserver/ms_cle/ows` (CNR-IGAG per DPC); elenco ER `servizigis.../wfs/sismica` | CC BY 4.0 (WebMS e CKAN ER) |
| Reticolo idrografico e fascia R.D. 523/1904 (10 m) | Sì (DBSN, fascia 3 m del relatore) | **Sì**: DBTR regionale 1:5.000 (corsi d'acqua, canali, alvei, argini) → fascia 10 m calcolata, indicativa | DBTR (download geoportale; WMS `wms/dbtr`) | CC BY 4.0 (metadato INSPIRE) |
| Demanio idrico, reticolo e fasce dei Consorzi di bonifica | – | **No**: nessun dato aperto | – (chiedere ad Agenzia sicurezza territoriale / Consorzio) | – |

## 1. PAI e PGRA in ER  [VERIFICATO]

**Prima: PAI frane/alluvioni «Sì» dal mosaico ISPRA (valore tecnico); Rischio R1–R4 «Parziale» → ora per l'ER: Sì, con i dati ufficiali dell'Autorità di bacino distrettuale del fiume Po (GeoNode, WFS, CC BY 4.0): pericolosità P1–P3 vigente e III ciclo, rischio R1–R4, dissesti del progetto di variante PAI 2025 con pericolosità P1–P4, PS267.**

Quadro: dal 2017 tutta l'ER (Po, Reno, Bacini romagnoli, Marecchia-Conca) sta nel **distretto del Po** (UoM ITN008 Po,
ITI021 Reno, ITR081 Regionali romagnoli, ITI01319 Marecchia-Conca; ITI026 compare nel reticolo secondario di pianura).
Con la **Delibera CIP n. 13 del 18/12/2025** l'AdBPo ha adottato il «Progetto di Variante al PAI Po» che estende il PAI Po
a Reno, Romagnoli, Conca-Marecchia (e Fissero-Tartaro-Canalbianco): nuove fasce fluviali sul reticolo principale e nuova
carta dei dissesti di versante, con **misure temporanee di salvaguardia** (pagina https://www.adbpo.it/progetto-variante-pai-po-2025/).
Con le **Delibere CIP n. 10 e 11/2025** e il **DSG n. 4 del 19/01/2026** sono pubblicate le mappe di pericolosità del
**PGRA III ciclo (2027–2033)**, anch'esse con misure temporanee di salvaguardia (osservazioni fino al 31/05/2026).
Piccole parti del Forlivese (alta valle del Savio/Tevere, Verghereto) ricadono nel bacino del Tevere (Appennino centrale): **non verificato**.

### 1.1 Geoportale AdBPo (fonte principale)
| Voce | Valore |
|---|---|
| Portale | GeoNode https://webgis.adbpo.it/catalogue/ (mappa PGRA 2027: https://webgis.adbpo.it/catalogue/#/map/2132 ; tiranti: `#/map/2298`); API https://webgis.adbpo.it/api/v2/datasets |
| Servizi | **WFS/WMS** `https://webgis.adbpo.it/geoserver/ows` (GetCapabilities 825 KB, **290 strati**, Fees/AccessConstraints NONE; GeoJSON `outputFormat=application/json`, `SHAPE-ZIP` per lo scarico intero, EPSG:7791 nativo). **Raggiungibile**, prove sotto. |
| Licenza | campo `constraints_other` di ogni dataset GeoNode = **https://creativecommons.org/licenses/by/4.0** (letto per: `itn008_p3_rp_vigente`, `iti021_h_rp_pda2025`, `dissesto_versante_20260127`, `ps267_20260127`, `ZZZ01_DIS_AREEFRANAPAI_FA`, `aaa02_f_itb2018_classrisk`, `aaa03_f_t3_dissesto`) |
| Valore | **ufficiale** (strati di piano dell'Autorità; per il PGRA III ciclo e la variante PAI 2025: adottati/in salvaguardia, «oggetto di osservazioni») |

| Strato (prefisso `geonode:`) | Contenuto | Prova (riquadri Rimini 12,45–12,65 E / 43,95–44,10 N; Bologna 11,20–11,45 E / 44,35–44,55 N) |
|---|---|---|
| `<uom>_p1/_p2/_p3_<ambito>_vigente` (+ `_20251028`) – UoM itn008, iti021, itr081, iti01319, iti026; ambiti `rp` reticolo principale, `rscm` secondario collinare-montano, `rsp` secondario di pianura, `acl`/`acm` laghi | **PGRA vigente** (II ciclo con aggiornamenti; P3 = H, P2 = M, P1 = L; campi `p`, `scen`, `tr`, `nomeelidr`, `uom`, `ambito`) | `iti01319_p3_rp_vigente` Rimini: 3 elementi (Uso, Tr 50); `iti021_p3_rp_vigente` Bologna: 3 (Rio Laurenzano); `itn008_p2_rp_vigente` Bologna: 1 (Panaro, Tr 200) |
| `<uom>_h/_m/_l_<ambito>_pda2025` | **PGRA III ciclo** (DSG 4/2026; campi INSPIRE `returnperiod`, `mechanismofflooding`, `legenda` es. «M – P2 Aree allagabili (rottura arginale)») | `iti01319_m_rp_pda2025` Rimini: 3 (Torrente Uso, Tr 200) |
| `aaa02_f_itb2018_classrisk` | **Rischio R1–R4** (D.Lgs. 49/2010) di tutto il distretto, 2020 (II ciclo); campi `riskclass`, `rcdescript`, `uomcode` | Rimini: R3 (ITI01319); Bologna: R2 (ITI021) |
| `dissesto_versante_20260127` | **Dissesti di versante della variante PAI 2025** (Reno, Romagnoli, Conca-Marecchia): `stato` (Attivo/Quiescente…), `nome_tipo`, `tipo_iffi`, `f` (frequenza), `vp` (velocità), **`p` e `pai_leg` = pericolosità P1–P4**, `origine` (es. `dissesto_rer`) | Rimini: «Frana quiescente complessa» P3; Bologna: «Frana attiva per colamento di detrito» P4 |
| `ps267_20260127` | Aree a **rischio molto elevato** (PS 267) aggiornate 2025, `pai_leg` (es. «PS267 Zona 2»), `articolo`, `origine` (PAI Reno, PAI Marecchia-Conca…) | Rimini e Bologna: 3 elementi ciascuno |
| `l445_20260127` | abitati da consolidare/trasferire (L. 445/1908) | non provato |
| `ZZZ01_DIS_AREEFRANAPAI_FA/FQ/FS`, `ZZZ01_DIS_AREEESONDAPAI_EE/EB/EM`, `ZZZ01_DIS_CONOIDIPAI_*`, `ZZZ01_PS267` | **PAI Po 2001** (UoM Po: Piacenza–Modena): frane attive/quiescenti/stabilizzate, esondazioni, conoidi | non provato (stessa licenza) |
| `paipo_fascia{a,b,c}_dis_fiume_vigente` / `_20260715`, `paipo_limitefascia*`, `paidelta_*`, `ZZZ01_AREAFAS_A/B/C` | **Fasce fluviali PAI Po** vigenti e aggiornate al 15/07/2026; PAI Delta | non provato |
| `aaa03_f_t3_*` (dissesto, aree_pericolosita, perimetrazioni_adb, calanchi, abitati_da_consolidare…), `aaa03_f_t2_*` (alveo, Q200, aree a rischio idraulico) | **PAI Marecchia-Conca** vigente | non provato |

Download in blocco: aree allagabili PGRA III ciclo https://www.adbpo.it/PDGA_Documenti_Piano/PGRA2027/Mappe_Pericolosita_Rischio/AA_pda2025_DSGn4_2026.zip
(172 MB, 20/01/2026; intestazioni lette); dissesti variante PAI: https://www.adbpo.it/PAI/PAI_PROG_VARIANTE_2026/Cartografia_vettoriale_dissesti/
(cartella raggiungibile); relazione: https://www.adbpo.it/PAI/PAI_PROG_VARIANTE_2026/Relazione_tecnica_dissesti_di_versante.pdf .

### 1.2 Copie regionali (CKAN ER, tutte CC BY 4.0 o «cc-by», lette)
| Dataset CKAN | Contenuto | Stato |
|---|---|---|
| «Direttiva Alluvioni 2019 II Ciclo – Ambito Regione ER – …» (≈ 60 dataset: per UoM Po/Reno/Romagnoli/Marecchia-Conca × ambito RP/RSCM/RSP/costa × P1/P2/P3, più **«rischio, geometria poligonale/lineare/puntuale»** ed «elementi esposti»), es. `r_emiro_2020-05-31t194509` (Reno, rischio) | PGRA II ciclo, mod. 26/08/2026; zip `https://mappegis.regione.emilia-romagna.it/moka/ckan/direttiva_alluvioni/direttiva_alluvioni_2019/RUOM_Reticolo_Principale_ITI021FRMRERPOLY_2019.zip` (118 MB, raggiungibile); WMS `http://servizigis.regione.emilia-romagna.it/wms/direttiva_alluvioni_2019` (raggiungibile; il WFS omonimo risponde **401**) | superato dalle versioni «vigente» del GeoNode AdBPo (aggiornate al 2024–2025) |
| `pai-bacino-reno-rischio-frana-e-assetto-versanti-...` | PAI Reno frane: **R1–R2** `abrperimpaia1a41etrs89utm32n.zip`, **R3–R4** `https://mappegis.regione.emilia-romagna.it/moka/ckan/abrperimpai1178etrs89utm32n.zip` (1,9 MB, raggiungibile), UIE, art. 14 c. 5-bis | vigente fino all'approvazione della variante 2025 |
| `pai-bacfiumiromagn-rischio-idraulico-assetto-rete-idrografica` | PAI Romagnoli (testo coordinato con la variante PAI-PGRA 2016): art. 2ter, 3–4 (Tr30/Tr200), 6, 10 (distanze dagli argini), 13 aree a rischio di frana (`rischiofrana2016.zip`), perimetrazioni | idem |
| `pai-bacino-marecchia-conca`, `...-fasce-fluviali` | PAI Marecchia-Conca (vigente al 12/2017): pericolosità, perimetrazioni, calanchi, aree da verificare | idem |
| `pai-bacino-fiume-po-quadro-dei-dissesti-2001`, `pai-bacino-fiume-po-fasce-fluviali`, `pai-delta-del-fiume-po-fasce-fluviali`, `pai-bacinoreno-variantepianistralciocoordpgra` | PAI Po 2001 (Fa/Fq/Fs, Ee/Eb, conoidi), fasce 2014, Delta, variante di coordinamento Reno | il CKAN avverte: in area emiliana i **PTCP hanno valore di PAI** (dissesto e fasce aggiornati) |
| `r_emiro_2011-12-05t164541` «Aree a rischio elevato e molto elevato – PSAI» | mosaico R3–R4 frana di Po, Reno, Romagnoli, Conca-Marecchia, Tevere | **zip 404** (`.../fenomeni_franosi/PSAI_Aree_rischio_elevato_molto_elevato.zip`); WMS `wms/frane` ok. Sostituito da `ps267_20260127` AdBPo |

### 1.3 Cosa resta scoperto
- **UoM Po (Piacenza, Parma, Reggio Emilia, Modena)**: il dissesto **vigente** è quello dei PTCP con valore di PAI, che non
  ho trovato in un dataset unico aperto. Ripiego: PAI Po 2001 (AdBPo, CC BY) + carta inventario regionale 10k (§ 2, base
  dei PTCP). Da dire nella relazione.
- La variante PAI 2025 e il PGRA III ciclo sono **adottati, non approvati**: mostrarli come «in salvaguardia» accanto al vigente.
- Il **rischio frane R1–R4** completo esiste solo per il Reno (R1–R4) e nei PAI romagnoli/Marecchia; altrove solo R3–R4 (PS267).

## 2. Inventario del dissesto ER e frane del maggio 2023  [VERIFICATO]

**Prima: PAI frane «Sì» solo come mosaico ISPRA (valore tecnico) e IFFI → ora per l'ER: Sì con i dati regionali a 1:10.000 (CC BY 4.0), con classe attiva/quiescente e tipo; frane 2023 sì; «aree con indirizzi normativi» solo metadato (manca il file).**

### 2.1 Carta inventario delle frane – Banca dati geologica 1:10.000, «Frane e depositi di versante»
| Voce | Valore |
|---|---|
| Dataset | CKAN `r_emiro_2017-06-14t131444`, mod. 19/10/2026; integra già le frane del maggio 2023 |
| Ente | Regione ER, Area Geologia, suoli e sismica |
| Pagine | https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/r_emiro_2017-06-14t131444 ; https://ambiente.regione.emilia-romagna.it/it/geologia/cartografia-e-banche-dati/cartografie-webgis/cartografia-geologica-1 |
| Download | https://mappegis.regione.emilia-romagna.it/moka/ckan/fenomeni_franosi/Inventario_fenomeni_franosi_Depositi_di_versante.zip (**158 MB**, Last-Modified 29/09/2026; intestazioni lette, non scaricato) |
| WFS | https://servizigis.regione.emilia-romagna.it/wfs/geologia10k?service=WFS&version=2.0.0&request=GetCapabilities → `portale_geologia10k:Frane_depositi_versante_10k` (**179.072 elementi**; GML, EPSG:7791 con assi N,E). GetFeature senza filtro **funziona**; con `bbox` (4326 o 7791, in tutti e due gli ordini) restituisce **0 elementi**: per l'uso servono lo zip o un filtro diverso (da provare dal server). Stesso servizio: `Depositi_alluvionali_10k`, `Unita_geol_10k`… |
| WMS | https://servizigis.regione.emilia-romagna.it/wms/frane (strati `Inventario_fenomeni_franosi_Depositi_di_versante`, `Frane_storicamente_documentate_areali/puntuali`, `PSAI_Aree_rischio_elevato-molto_elevato`) e https://servizigis.regione.emilia-romagna.it/wms/geologia10k — raggiungibili |
| Classi (campi `SIGLA`, `LEGENDA`; campione di 5.000) | **a1*** = frana **attiva** (a1 indeterminata, a1a crollo/ribaltamento, a1b scivolamento, a1c1/a1c2 colamento di fango/detrito, a1d scivolamento in blocco o DGPV, a1f complessa); **a2*** = frana **quiescente** (stesse sottoclassi); a0 stabilizzata/relitta; a3 depositi di versante; a4 eluvio-colluviale; a6 detrito di falda; c3 glaciale; d1 eolico; f1 palustre |
| Licenza | **CC BY 4.0** (CKAN, letta) |
| Valore | tecnico-conoscitivo (base del PTPR art. 26 e dei PTCP che hanno valore di PAI). Per la norma vale il PAI/PTCP (§ 1). |

### 2.2 Frane del maggio 2023 – inventario aggiornato a novembre 2025
| Voce | Valore |
|---|---|
| Dataset | CKAN `r_emiro_2025-11-26t103728` (versioni precedenti `r_emiro_2025-05-27t105229`, `r_emiro_2024-08-08t114841`, `r_emiro_2024-03-26t095445`), mod. 24/08/2026 |
| Download | https://mappegis.regione.emilia-romagna.it/moka/ckan/fenomeni_franosi/Frane_maggio_2023_agg_nov25.zip (43 MB, **scaricato e letto**): `Frane_202305_agg.shp`, **74.702 poligoni**, campi `TIPOLOGIA`, `N_TIPO`, `D_TIPO`, `D_CLASSE`; tipi A 37.323 (scivolamenti rapidi), F 9.712, R 9.166, C 8.973, B 8.622, SCST 300, CMPL 273, SCSTI 190, CR 143. EPSG:7791. |
| WMS | https://servizigis.regione.emilia-romagna.it/wms/emg202305 (strato `Frane_202305_agg`; anche aree allagate 3 e 16 maggio 2023 «Vers7 Decr SG 88/2025 AdBPo») — raggiungibile |
| Metodo | https://mappegis.regione.emilia-romagna.it/gstatico/documenti/Frane_maggio_2023/Metodologia_Legenda.pdf |
| Licenza | **CC BY 4.0** (CKAN, letta) |

### 2.3 «Aree interessate da indirizzi normativi e misure temporanee di salvaguardia» (frane maggio 2023 + intorno di 20 m)
| Voce | Valore |
|---|---|
| Dataset | CKAN `r_emiro_2025-11-26t103744` (agg. novembre 2025; frane > 100 m² + 20 m) e `r_emiro_2024-08-08t121416` (2024); riferimento: § 7.2.4 del Piano speciale preliminare del Commissario e Decreti del Segretario generale AdBPo n. 32/2024 e n. 13/2025 (misure di salvaguardia) |
| Licenza | **CC BY 4.0** (CKAN, letta) |
| Download | **nessuna risorsa nel CKAN** (0 risorse; il testo rimanda al «Portale minERva»; scheda metadati https://servizigis.regione.emilia-romagna.it/ctwmetadatiRER/metadatoISO.ejb?stato_FileIdentifier=iOrg01iEnP1fileIDr_emiro:2025-11-26T103744 → metasfera, senza collegamento al file). **Non scaricabile dal workspace.** |
| Ripiego | ricostruibile esattamente con la regola dichiarata: frane di 2.2 con area > 100 m², buffer esterno di 20 m. Va detto nella relazione che è una ricostruzione. |
| Attenzione | la nota «informazioni sui dati trasmessi» delle **aree allagate** 2023 (geoportale, `informazioni_sui_dati_trasmessi_perimetrazioni_2023_v6.pdf`) indica «Utilizzo riservato per scopi inerenti alla gestione dell'emergenza»: le aree allagate del WMS `emg202305` **non** sono aperte, solo da collegare. |

### 2.4 Altri strati
- **Frane storicamente documentate** (poligoni `r_emiro_2026-01-28t105714`, punti `r_emiro_2022-09-28t102905`), CC BY 4.0, WMS `wms/frane`.
- **Carta del dissesto del PTPR 1993** (`r_emiro_2014-07-31t165900`), CC BY 4.0, solo WMS: superata.

## 3. Vincolo idrogeologico (R.D.L. 3267/1923) in ER  [CERCATO A FONDO: NON APERTO]

**Prima: Parziale («non disponibile» per l'ER) → ora: resta No per l'ER (nessun perimetro aperto trovato); si può solo segnalare «probabile» con indizi e chiedere al Comune.**

Chi lo gestisce: in ER le funzioni sono delegate a Comuni e Unioni (L.R. 3/1999 e L.R. 13/2015, artt. 148–151; direttiva
DGR 1117/2000). Il perimetro deve stare nella **Tavola dei vincoli** del PUG (art. 37 L.R. 24/2017).

| Dove ho cercato | Esito |
|---|---|
| CKAN regionale `datacatalog.regione.emilia-romagna.it` – ricerche «vincolo idrogeologico», «3267», «forestale vincolo», «idrogeologica», «tavola dei vincoli» | **0 dataset** sul vincolo (i risultati sono PTPR/PTCP, art. 142, PAI). |
| **Modello dati PUG** (CKAN `modello-dati-pug`, CC BY, zip https://mappegis.regione.emilia-romagna.it/moka/ckan/PUG/strutture_domini_mod_dati_PUG_2023.zip, scaricato) | Lo strato **`V_RNS_PL`** («Rischi naturali, industriali e sicurezza» della Tavola dei vincoli) ha l'attributo booleano **`VIN_IDG` = «Vincolo idrogeologico – RD 3267/23»** (§ 5.4 di `Modello_PUG_Finale.pdf`). Il dato quindi esiste, nel formato regionale, per ogni Comune con PUG approvato. |
| **Banca dati PUG** (CKAN `banca-dati-dei-piani-urbanistici-generali-pug`, CC BY; WebGIS https://servizimoka.regione.emilia-romagna.it/mokaApp/apps/PUGH5) | Il WebGIS pubblica solo Strategia, Dotazioni, Griglia, Territorio urbanizzato, monitoraggio: **la Tavola dei vincoli (strati `V_*`) non è pubblicata**. Il servizio ArcGIS dietro (`http://vm448srv.ente.regione.emr.it:9474/arcgis/rest/services/published_moka/PUG_926/MapServer`) è un indirizzo **interno**, non raggiungibile. `servizigis.regione.emilia-romagna.it/wms/pug` → 401. |
| Città metropolitana di Bologna (PTM), Province (PTCP Modena, Reggio Emilia, Parma, Piacenza, Forlì-Cesena, Ravenna, Rimini) | nessun dataset aperto del vincolo trovato; il server dei PTCP di Reggio Emilia (`ftpp.provincia.re.it`) **non raggiungibile** dal workspace (tunnel chiuso). I PTCP coordinati contengono il dissesto, non il vincolo 3267. **Non verificato** oltre. |
| Comune di Bologna | Regolamento del vincolo idrogeologico (allegato al RE, 2024): «la perimetrazione… è consultabile nella Tavola dei Vincoli» del PUG, in PDF su `sit.comune.bologna.it/alfresco/...`; open data comunale (Opendatasoft, `opendata.comune.bologna.it`): **nessun dataset** sul vincolo (cercati «idrogeologico», «vincol», «PUG»: c'è solo «Siti oggetto di bonifica» della Scheda dei vincoli, CC BY 4.0). Il vecchio WebGIS `sitmappe.comune.bologna.it/PUG/` dà 404. |
| Unioni di Comuni | non trovato nulla di aperto (ricerche web); **non verificato** caso per caso |

Conclusione: per l'ER il controllo resta **«non disponibile – chiedere al Comune/Unione (Tavola dei vincoli del PUG o
certificato)»**. Indizi utili che si possono mostrare (sono aperti): area collinare-montana del PTPR (art. 9, CKAN
`ptcp-art9-sistema-collinare-...`, CC BY, compito dell'agente paesaggio), boschi (art. 142 lett. g, CC BY), frane della
carta inventario (§ 2). **Richiesta da fare**: alla Regione (Settore governo e qualità del territorio, banca dati PUG)
di pubblicare in CC BY anche gli strati `V_RNS_PL` della Tavola dei vincoli, come già fa per gli strati `U_*`.

## 4. Aree percorse dal fuoco (L. 353/2000) – catasto regionale  [VERIFICATO]

**Prima: Parziale (EFFIS, ≥ 30 ha, dal 2016) → ora per l'ER: Sì (dato regionale aperto, 2003–2025, con il vincolo per poligono).**

| Voce | Valore |
|---|---|
| Dataset | «Catasto regionale delle aree percorse dal fuoco» (CKAN `catasto-regionale-delle-aree-percorse-dal-fuoco`) |
| Ente | Regione Emilia-Romagna, Settore Aree protette, foreste e sviluppo zone montane, su rilievi dei Carabinieri forestali (prima CFS); i Comuni lo adottano (albo 30 gg + approvazione entro 60) |
| Pagina | https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/catasto-regionale-delle-aree-percorse-dal-fuoco ; https://ambiente.regione.emilia-romagna.it/it/parchi-natura2000/foreste/gli-incendi-boschivi/il-catasto-regionale-delle-aree-percorse-dal-fuoco (agg. 11/05/2026) |
| Download cumulato | https://mappegis.regione.emilia-romagna.it/moka/ckan/foreste/AreePercorseDalFuoco.zip → `INCENDI_POL.shp`, **2.441 poligoni, anni 2003–2024**, ETRS89 UTM 32N (EPSG:25832), file datato 10/04/2025, 1,7 MB. **Scaricato e letto.** |
| Download annuale | pagina https://ambiente.regione.emilia-romagna.it/it/parchi-natura2000/foreste/gli-incendi-boschivi/il-catasto-regionale-delle-aree-percorse-dal-fuoco/shape-incendi : uno zip per anno 2003–2025. **2025**: https://ambiente.regione.emilia-romagna.it/it/parchi-natura2000/foreste/gli-incendi-boschivi/il-catasto-regionale-delle-aree-percorse-dal-fuoco/shape-incendi/incendi_rer2025_dati_ccfor.zip/@@download/file → 59 poligoni (34 BOSCO, 25 ALTRO), **Monte Mario / Italy 1 (Gauss-Boaga ovest, EPSG:3003)**, file del 13/04/2026. **Scaricato e letto.** |
| Servizi | ArcGIS REST nei metadati `http://vm437srv.ente.regione.emr.it:9474/arcgis/rest/services/published_moka/Sistema_Informativo_Forestale_340/MapServer/22` = indirizzo **interno** della rete regionale, non raggiungibile (timeout). Visualizzatore: https://servizimoka.regione.emilia-romagna.it/mokaApp/applicazioni/CIBH5 (non provato). Servono i file. |
| Campi utili | `ANNO_RIF`, `DATA_INC`, `NOME_COM`, `COM` (ISTAT), `LOCALITA`, `MACRO_UDS` (BOSCO 1.477 / PASCOLO 54 / ALTRO 814 / N.D. 96 nel cumulato), **`VINCOLI`** («Vincolo derivante da uso del suolo di tipo Bosco/Pascolo», «Uso del suolo diverso da Bosco o Pascolo», «Dato non disponibile») |
| Poligoni per anno (cumulato) | 2003: 67 · 2004: 41 · 2005: 68 · 2006: 70 · 2007: 184 · 2008: 169 · 2009: 140 · 2010: 26 · 2011: 184 · 2012: 275 · 2013: 47 · 2014: 36 · 2015: 72 · 2016: 78 · 2017: 178 · 2018: 14 · 2019: 70 · 2020: 103 · 2021: 212 · 2022: 265 · 2023: 89 · 2024: 53 (+ 2025: 59 nel file annuale) |
| Licenza | CKAN: **CC BY** («Creative Commons Attribution», `cc-by`); pagina «Note legali» del sito ambiente: contenuti in **CC BY 4.0** salvo diversa indicazione. Metadati del file 2025 (`.shp.xml`): nessuna licenza. → CC BY 4.0, letta. |
| Copertura | tutta la regione; 2003–2004 solo alcune province (PC, BO; RE, FC, RN); Valmarecchia (7 Comuni ex Marche) 2005–2008 a parte |
| Valore | **ricognitivo**: base per i catasti comunali; vale il catasto **approvato dal Comune**. La relazione deve dire «verificare il catasto comunale». |

Uso proposto: cumulato 2003–2024 + file annuale 2025 (riproiettato da EPSG:3003), filtro `MACRO_UDS in (BOSCO, PASCOLO)` per i
vincoli dell'art. 10 (15 anni destinazione, 10 anni edificazione); `ALTRO` mostrato solo come informazione. Aggiornamento:
annuale (aprile). Il SIM (www.simontagna.it) ha le schede e l'elenco dei mappali catastali ma ad **accesso riservato**.

## 5. Microzonazione sismica (MS)  [VERIFICATO]

**Prima: Da verificare → ora: Sì per i Comuni con studio (WFS nazionale CNR-IGAG/DPC, CC BY 4.0); elenco regionale per sapere chi ha MS2/MS3.**

### 5.1 WebMS – dato armonizzato nazionale (DPC, pubblicato da CNR-IGAG)
| Voce | Valore |
|---|---|
| Pagina | https://www.webms.it/ (catalogo servizi: https://www.webms.it/servizi/catalog.php) |
| Ente | DPC titolare del dato armonizzato; Regioni titolari dei dati; pubblica CNR-IGAG (accordo DPC–CNR IGAG, OCDPC 532/2018) |
| Licenza | home page: «I dati sono rilasciati secondo licenza» con il collegamento a **CC BY 4.0** (https://creativecommons.org/licenses/by/4.0/deed.it). GetCapabilities: Fees/AccessConstraints = NONE. **Letta.** |
| Servizio | GeoServer **solo http**: `http://150.146.31.58/geoserver/ms_cle/ows` (WFS 1.0/2.0, GeoJSON con `outputFormat=application/json`, CQL_FILTER ok); WMS `http://150.146.31.58/geoserver/ms_cle/wms`. Indirizzo IP nudo, preso dal JS del catalogo (`js/costanti/info.js`). |
| Strati | `ms_cle:Stab_Livello_1/2/3` (zone stabili suscettibili di amplificazione, `tipo_z`, fattori `fpga`, `fh0105`, `fh0510`, `fh0515`, `fa0105`, `fa0408`, `fa0711`), `ms_cle:Instab_Livello_1/2/3` (zone di attenzione/suscettibilità/rispetto per instabilità: `tipo_i` 30xx frane, 3050 liquefazione, 3060 faglie, 3080 cedimenti differenziali…), `Forme`, `Elementi_Lineari/Puntuali`, `Indagini_*`, `Stato_attuazione` (per Comune: `livello_ms`, `cle`), CLE (non servono) |
| Prova | riquadro **Bologna** (44,47–44,52 N; 11,30–11,40 E): Stab_L2 e Instab_L2 rispondono (Comune 037006, liquefazione `tipo='lq'`); L3 vuoto. Riquadro **Rimini** (44,03–44,08 N; 12,52–12,60 E): Stab_L1/L2 e Instab_L2 rispondono (099014). **Raggiungibile.** EPSG:25833 nativo. |
| Copertura ER | `Stato_attuazione` con `cod_reg=8`: 363 Comuni (confini storici): **277 «2_3»** (MS di livello 2 e/o 3), 2 solo livello 1, **84 «Assente»** |
| Valore | tecnico (studi validati dalla Commissione tecnica); per la pianificazione vale lo studio recepito nel PUG/PSC del Comune |

### 5.2 Regione ER – elenco Comuni e archivi degli studi
| Voce | Valore |
|---|---|
| Dataset CKAN | «Rischio sismico – Elenco dei Comuni Studi Microzonazione Sismica di secondo e terzo livello» (`r_emiro_2017-11-21t121432`), mod. 24/08/2026, **CC BY 4.0** (letta nel CKAN) |
| Servizi | WFS https://servizigis.regione.emilia-romagna.it/wfs/sismica?service=WFS&version=2.0.0&request=GetCapabilities (strati `portale_sismica:Microzonazione_sismica_liv_2` = **266 Comuni**, `..._liv_3` = **200 Comuni**; anche `Classificazione_sismica`, `CLE`); WMS https://servizigis.regione.emilia-romagna.it/wms/sismica ; zip https://mappegis.regione.emilia-romagna.it/moka/ckan/sismica/Microzonazione_sismica_liv_2.zip e `..._liv_3.zip`. WFS **raggiungibile** (GML, niente GeoJSON, EPSG:7791). Campi: `ID_COMUNE`, `NOME`, `ORDINANZA`, `LIVELLO`, `URL` della scheda. |
| Schede ed elaborati | https://geo.regione.emilia-romagna.it/schede/pnsrs/ (scheda per Comune `index.jsp?id=<ISTAT>`): PDF delle carte (MOPS, FA, FH, Vs) e archivi `.7z` per studio, es. https://mappegis.regione.emilia-romagna.it/gstatico/documenti/pnsrs/zip/037006_0532MZS.7z . L'archivio del PSC di Rimini (`099014_0PSCMZS.7z`, 460 MB) contiene **solo PDF**: i vettori si prendono dal WFS nazionale. Licenza della pagina schede: **non dichiarata** (vale il CC BY 4.0 del dataset regionale per l'elenco). |
| Altro | «Indirizzi per gli studi di MS» (DGR 476/2021 e 564/2021): CKAN `microzonazionesismica`, licenza **other-nc**: sono documenti, non servono alla pagina. |

Uso proposto: interrogazione per particella sul WFS nazionale (Instab L3 → L2 → L1, poi Stab), esito «zona di attenzione/
suscettibilità per liquefazione/frana/faglia» o «zona stabile suscettibile di amplificazione, FPGA = x»; se il Comune è
«Assente», dirlo. Non è un vincolo di esclusione: è una informazione per la progettazione (NTC 2018) e per il PUG.

## 6. Reticolo idrografico, fasce di rispetto idrauliche (R.D. 523/1904) e demanio idrico  [VERIFICATO IN PARTE]

**Prima: Sì con DBSN IGM (ODbL) e «fascia di 3 m» come criterio dell'analista → ora per l'ER: Sì con il DBTR regionale (CC BY 4.0, 1:5.000) per il reticolo; la fascia di 10 m del R.D. 523/1904 art. 96 lett. f) si calcola; demanio idrico e reticolo consortile restano No (nessun perimetro aperto).**

| Dato | Ente / URL | Formato, data | Licenza | Raggiungibile | Note |
|---|---|---|---|---|---|
| **DBTR – Corso d'acqua naturale (`FIU_GLI`)**, Canale (`CAN`), Canale di scolo/canaletta irrigua (`CSR`), Alveo (`AAI`), Area bagnata (`ABA`), Argine (`ARG`), Specchio d'acqua (`SDA`), Opera idraulica (`OIR`) | Regione ER, Database topografico regionale; download https://geoportale.regione.emilia-romagna.it/download/download-data?type=dbtopo ; WMS https://servizigis.regione.emilia-romagna.it/wms/dbtr | shapefile/gdb per area; revisione metadati 31/08/2025; scala 1:5.000 | **CC BY 4.0** (metadato INSPIRE `r_emiro:2017-11-24T130433`, «Use limitation», letto con WebFetch) | WMS **sì** (200 strati, quelli idrici elencati); pagina di download → **HTTP 500** dal workspace; WFS `wfs/dbtr` → 404 | è il reticolo migliore per misurare distanze da sponde e piede degli argini (gli argini ci sono come oggetto) |
| Reticolo idrografico regionale D.Lgs. 152/99 | CKAN `reticolo-idrografico-regionale-come-da-dlgs152-99-...`, https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/a5cf356f-0f3c-43f4-974a-5dd1c164c190/resource/1f511c17-bcfc-47bd-a118-12971257094b/download/idrografia.zip | shp, **739 aste**, file del 2008 (scaricato e letto: campi `NOME`, `TIPO_`, `ORDINE`, `COD`) | cc-by (CKAN) | sì | troppo grossolano per le fasce; utile solo per i nomi |
| Corpi idrici fluviali PdG 2021 | CKAN `r_emiro_2024-02-26t112124`, zip https://mappegis.regione.emilia-romagna.it/moka/ckan/PdG_Acque/PdG_2021/CI_fluviali_sintesi.gdb.zip | gdb, aste ≥ 3 km | CC BY 4.0 | non provato | come sopra |
| Corsi d'acqua pubblici (elenchi R.D. 1775/1933) e fascia 150 m | CKAN `aree-tutelate-per-legge-dlgs42-04-art-142-comma-1496228620137-6746` | shp | cc-by | – | **ambito dell'agente paesaggio**; serve anche qui per sapere quali corsi d'acqua sono «acque pubbliche» (art. 96 R.D. 523/1904) |
| Distanze di rispetto dai corpi arginali (PAI Romagnoli art. 10) | CKAN `pai-bacfiumiromagn-...`, `art10.zip` | shp | cc-by | non provato | norma di piano, non solo criterio |
| Alveo di piena ordinaria (PAI Romagnoli art. 2ter), alvei PAI Marecchia (`aaa03_f_t2_alveo`, AdBPo, CC BY 4.0), fasce A PAI Po | § 1 | | | | l'alveo/fascia A sostituisce in parte il demanio |
| **Demanio idrico** (aree demaniali, concessioni) | Agenzia per la sicurezza territoriale e la protezione civile (gestione), Regione | – | – | – | **nessun dataset aperto** nel CKAN («demanio»: 0 risultati pertinenti). Nella mappa catastale le «acque» non hanno numero di particella: un indizio, non un perimetro. |
| **Reticolo dei Consorzi di bonifica** (≈ 20.000 km di canali; fasce dei regolamenti consortili / R.D. 368/1904 art. 133) | 8 Consorzi + ANBI ER | – | – | – | nessun dato aperto trovato; il DBTR ha i canali (`CAN`, `CSR`) ma non chi li gestisce né la fascia. Le mappe PGRA RSP indicano il reticolo secondario di pianura. |

Regola da mostrare: **R.D. 523/1904, art. 96 lett. f)**: divieto di fabbriche e scavi a meno di **10 m** (piantagioni e
movimenti di terreno a meno di 4 m) dal piede degli argini o, dove non ci sono argini, dal ciglio della sponda delle acque
pubbliche; i regolamenti locali/PAI possono dare distanze diverse. La sponda/piede d'argine si ricava dal DBTR (alveo,
area bagnata, argine) → esito «fascia di 10 m calcolata, indicativa: la misura vale dal limite demaniale accertato».
Per il FV a terra (strutture infisse) la fascia di 10 m va trattata come **esclusione**; la fascia di 4 m per i movimenti di terra come condizione.

## Cosa resta impossibile e a chi chiederlo

| Dato mancante | Perché | A chi chiederlo | Cosa chiedere |
|---|---|---|---|
| **Vincolo idrogeologico** (perimetri) | delegato a Comuni/Unioni; esiste nel formato PUG (`V_RNS_PL.VIN_IDG`) ma non è pubblicato | Regione ER, Settore governo e qualità del territorio (banca dati PUG); in subordine Comuni/Unioni | pubblicare in CC BY gli strati `V_*` della Tavola dei vincoli già raccolti con il modello dati PUG (DGR 2134/2019) |
| Aree con indirizzi normativi frane 2023 (file) | dataset con solo metadato | Regione ER, Area geologia, suoli e sismica (segrgeol@regione.emilia-romagna.it, contatto dei metadati geologici) | collegare lo zip nel CKAN, come per l'inventario |
| Dissesto vigente nella UoM Po (PTCP con valore di PAI) | sparso nelle tavole dei PTCP provinciali | Province PC, PR, RE, MO e Regione | un mosaico vettoriale aperto; in alternativa conferma che la carta inventario 10k è la base usata |
| Vettori delle **fasce fluviali** della variante PAI 2025 per Reno/Romagnoli/Conca-Marecchia | pubblicate come tavole PDF; nel GeoNode ci sono solo le fasce PAI Po | AdBPo (protocollo@postacert.adbpo.it) | gli shapefile delle fasce adottate con Delibera CIP 13/2025 |
| Aree allagate maggio 2023 | nota d'uso «utilizzo riservato… gestione dell'emergenza» | Agenzia per la sicurezza territoriale e la protezione civile | chiarire la licenza (oggi solo da collegare via WMS) |
| Demanio idrico e reticolo consortile con fasce | nessun dato aperto | Agenzia sicurezza territoriale (demanio); 8 Consorzi di bonifica/ANBI ER | perimetri demaniali e reticolo gestito con la fascia di rispetto del regolamento |
| Catasto incendi **approvato dai Comuni** | il dato regionale è la base; il valore legale è nel catasto comunale | Comuni (e SIM, accesso riservato con l'elenco dei mappali) | nessuna azione: la relazione dice «verificare il catasto comunale» |
| Parte del Forlivese nel bacino del Tevere | non verificato | AdB distrettuale dell'Appennino centrale | – |
| Servizi interni regionali (`vm437srv`, `vm448srv`) | indirizzi della rete interna nei metadati | Regione ER | nessuna: si usano i file |

Prove fatte dal workspace il 30/11/2026: CKAN ER (API), `servizigis.regione.emilia-romagna.it` (WMS frane, direttiva_alluvioni_2019,
emg202305, dbtr, geologia10k; WFS sismica e geologia10k), `mappegis.regione.emilia-romagna.it` (zip), sito ambiente ER,
`webgis.adbpo.it` (GeoServer e API GeoNode), `www.adbpo.it`, `pianoalluvioni.adbpo.it`, WebMS (`www.webms.it`, GeoServer
`150.146.31.58`), Opendatasoft del Comune di Bologna. Non raggiungibili: `ftpp.provincia.re.it`, server ArcGIS interni,
geoportale INSPIRE UE (solo via WebFetch), pagina di download del DBTR (HTTP 500). File scaricati in
`/home/claude/ricerche_er/scarichi/` (incendi, inc2025, frane2023, idro, pug).
