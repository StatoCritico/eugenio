# Fase 18 – Valutazione vincoli per fotovoltaico a terra (30/11/2026, sperimentale)

Contratto tra gli agenti: [`CONTRATTO.md`](CONTRATTO.md) (dove sta cosa, formato degli archivi, registro, esiti, rotte).

## Scopo

Pagina **Fotovoltaico › Valutazione vincoli per fotovoltaico a terra** (`fase5-sito/sito/fv-vincoli.html`): l'utente indica
un terreno con i **dati catastali** (comune, sezione, foglio, particella; più particelle insieme) o lo sceglie sulla mappa,
scrive una **potenza di riferimento** e ottiene un primo controllo dei vincoli per un impianto FV a terra o agrivoltaico:
esiti in **tre blocchi come le tre domande** del webinar dell'ing. Amore («Si può fare?», «Dove sono i vincoli?», «Cosa
c'è intorno?»), **aree idonee** (in evidenza con la casella **CER**, che vale solo sotto 1 MWp, insieme all'area convenzionale
del GSE letta dal browser), **area utile** in due letture e due scenari con la tabella **per particella**, potenza
installabile, producibilità, impianti FV già realizzati **per le fasce in km scelte dall'utente**, cabina primaria più vicina
e un **giudizio sintetico** («fattibile», «fattibile con condizioni», «da verificare», «critico», «non fattibile») con i
motivi; poi la **relazione di fattibilità** in PDF (dall'08/12/2026 anche in Word) e i file (numeri in CSV, area utile in GeoJSON). È un primo controllo
indicativo: non sostituisce il certificato di destinazione urbanistica, la consultazione degli strumenti di pianificazione e
il parere degli enti; le verifiche che **non** fa (CDU, usi civici, linee MT/BT, gasdotti, acquedotti) sono sempre elencate.
Dal 10/12/2026 (richiesta di Paolo) anche **scheda riassuntiva per tema** in cima ai risultati e in prima pagina della
relazione, **pendenza per fasce**, **producibilità stimata dallo storico meteo del comune** e **Allegato 4 – Registro dei
rischi**: vedi § «[Scheda riassuntiva, pendenza per fasce, producibilità e registro dei rischi (10/12/2026)](#scheda-riassuntiva-pendenza-per-fasce-producibilità-e-registro-dei-rischi-10122026)».

## Decisioni di Paolo applicate (30/11/2026, 20:00–21:38)

| | Decisione | Dove |
|---|---|---|
| V1 | l'utente sceglie la lettura «norma» o «prudente», **predefinita «prudente»**; area utile, giudizio e PDF seguono la lettura scelta (il PDF la dice). Prudente = `letture`/`effetto_prudente` degli esiti e `_geom_prudente` quando c'è (pendenza dal 15 %), altrimenti `_geom` | `analisi.effetto_letto`, `_parte`, `esiti_letti` |
| V2 | parte esclusa come **unico retino cumulativo** (unione delle parti escluse, senza distinguere gli strati) in mappa e PDF; `/strati` rispetta `mostrabile` del registro **e** dell'archivio; chiavi private `_…` mai fuori (`senza_private`, a ogni livello) | `analisi._scenario`, `servizio/fv_vincoli.py` |
| V3 | mappa del PDF con soli strati aperti + retino; area utile in GeoJSON solo se i vincoli che la tagliano sono tutti aperti | `geometria_riservata`, pagina |
| V4 | classi «idonea», «idonea_da_confermare», «da_verificare», «non_idonea», «ordinaria» con testi e colori distinti (pagina e PDF); «idonea da confermare» ed eccezione agricola da confermare sono **condizioni**, mai un via libera | `analisi.giudizio`, `stile.css`, `fv_vincoli_relazione.cartellini` |
| V5–V8 | Natura 2000 e parchi escludono («non idonea»), PAI come nel registro di B, incendi escludono sempre, siti potenzialmente inquinati «da_verificare»: nei registri e nei moduli di A, B e C; qui si leggono gli esiti |  |
| V6 | numeri del cumulo sommati con la nota «include dati TZ-SAM, CC BY-NC 4.0»; strato TZ-SAM accendibile con attribuzione e modifiche ai dati; CSV CC BY o CC BY-NC dichiarata | `intorno.py`, pagina, PDF |
| V7 | pezzo minimo utile predefinito = **20 % della superficie necessaria** per la potenza (1,4 ha/MWp a terra, 2,5 agrivoltaico), **almeno 2.000 m²**, senza tetto; margine 5 m; modificabili | `analisi.pezzo_minimo`, `REGOLA_PEZZO` |
| cumulo | niente radar: fasce in km dell'utente (1, 3, 5, 10, 20; al più 8 e 50 km), impianti come strati accendibili (OSM e TZ-SAM distinti), numeri per fascia (numero, ettari, MWp) e **distanza dalla cabina primaria più vicina** | `intorno.cumulo_fasce` (adattatore per `cumulo.cumulo` di D), `impianti_mappa` |
| 21:38 | **SIN idonei** (casella, predefinita sì → `ctx["sin_idonei"]`) e **soglie di pendenza** delle due letture (20 % e 15 %) modificabili: in ctx `soglia_pendenza_norma_pct` e `soglia_pendenza_prudente_pct`; `soglia_pendenza_pct` (che B applica a tutte e due le geometrie) solo se l'utente cambia la soglia della lettura scelta | `analisi.analizza`, pagina, PDF |

## Decisioni di Paolo del 02/12/2026 (D1–D19)

Testo delle decisioni: `DECISIONI_PAOLO_2026-12-02.md` (fuori dal repository). Ogni scelta è citata nel codice come
«decisione di Paolo, 02/12/2026 (Dn)». Ramo `claude/fv18-decisioni`.

| | Decisione | Dove |
|---|---|---|
| D1 | concorrenza senza pesi né stime pesate: totali lordi per stato | `concorrenza.py`, `econnextion.py` (tolto `PESI_STATO`), `cumulo.progetti_iter`, pagina, PDF |
| D2 | righe a parte, fuori dal totale: «VIA favorevoli scadute (più di 5 anni)» e «esito non noto» (n e MW per fascia) | `concorrenza.concorrenza` (`via.a_parte`), pagina, PDF (colonne con l'asterisco) |
| D4 | concorrenza nel CSV, solo numeri aggregati (colonne per stato, righe a parte, Econnextion, fonte prevalente) e riga della cabina primaria; nota di licenza nell'intestazione | `fv_vincoli.js` (`sezioniConcorrenza`) |
| D11 | PS267: zona 1 e 2 escludono sempre (dal 02/12 pomeriggio diviso per zona: DB) | registro `er_ps267_z1`, `er_ps267_z2` |
| D12 | fasce PAI Po: A esclude/esclude (bloccata), B condiziona/esclude, C **condiziona**/**esclude** (risposta 3A); in più (11:45) le fasce della variante PAI 2025 dal GeoPackage AdBPo, solo elaborazioni | registro, `er_fasce_pai_var_a/b/c`, `regioni/emilia_romagna.py` |
| D13 | strade DBTR senza classifica: 20 m, **parametro dell'utente** (`fascia_strade_senza_classifica_m`, collegamento `fs`); fasce extraurbane sempre | `regioni/er_dbtr.py`, `analisi.analizza`, rotta, pagina, PDF («Parametri»), CSV |
| D14 | siti contaminati ER: solo procedimenti aperti | `regioni/emilia_romagna.sito_aperto`, filtro in `archivio.valuta_strato` e `strati_rischi.fasce_archivio` |
| D15 | PTPR ER: artt. 9–12 e 28 «segnala» con l'invito a controllare PTCP/PUG; art. 29 condiziona/esclude | `er_tutele_ptpr_sistemi`, `er_tutele_ptpr_29` |
| D16 | CC BY-SA solo se uno strato CC BY-SA trova qualcosa; GeoJSON allineato; nota TZ-SAM sotto la tabella del cumulo; «CC BY 4.0*» nel piè di pagina | `avvisi.licenze`, `analisi.licenza_area_utile`, `report.Documento.asterisco_licenza`, relazione, pagina, CSV |
| D17 | effetti di legge non modificabili, decisioni modificabili fino al minimo di legge; tolta la regola «al più critico» | registro (`origine_effetto`, `effetto_legge`, `norma_effetto`), `fv_vincoli.legge`, `analisi.minimo_legge`/`applica_scelte`/`bloccato`, rotta `/info`, pagina (lucchetto), PDF |
| D18 | nella relazione «MWp degli impianti esistenti stimati dalla superficie» | `fv_vincoli_relazione.py`, pagina |
| D9 | ogni relazione PDF termina con tre allegati: legislazione regionale, verifiche non fatte automaticamente, licenze | `allegati.py`, `allegati.toml`, `analisi.calcola_allegati`, `fv_vincoli_relazione.sezioni_allegati`, pagina (riquadro a scomparsa), CSV (allegato 2) |
| D19 | UCP Puglia: doline e reticolo RER escludono (decisione), città consolidata e strade/luoghi panoramici segnala/condiziona, soglie della 4.4.1 con la potenza dell'utente, note su coni visuali, agrivoltaico, artt. 81–82; alias `pug_pptr_ucp` | `regioni/puglia.py`, registro, `analisi.ALIAS_STRATI`, pagina |

Procedura per il server (UCP ripartiti, strati nuovi dell'Emilia-Romagna, prove): [`../AGGIORNAMENTO_2026-12-04.md`](../AGGIORNAMENTO_2026-12-04.md) (parte B, gruppo B7).
Prove: fase 18 tutte passate (`tests/test_strumenti_analista.py`, `test_ucp_puglia.py`, `test_er.py`, `test_concorrenza.py`,
`test_tappa2.py` adattate e ampliate); fase 4 `test_fv_vincoli*.py`, `test_report.py`; fase 5 `test_fv_vincoli_browser.py`,
`test_fv_vincoli_t5_browser.py`, `test_fv_cer.py`.

Allegati della relazione (D9): fatti il 02/12/2026, ramo `claude/fv18-allegati`, sezione
«[Allegati della relazione (D9)](#allegati-della-relazione-d9)» qui sotto; il materiale raccolto per regione è in
[`ricerche/ALLEGATI_MATERIALE.md`](ricerche/ALLEGATI_MATERIALE.md).

### Effetti di legge e decisioni (D17)

**Legge** = l'effetto della lettura «norma» è imposto da una norma (divieto, fascia di rispetto, autorizzazione o verifica
obbligatoria): non si allenta. **Decisione** = scelta di Paolo/EuGEnio (Natura 2000 e parchi per V5, letture prudenti,
soglie, criteri tecnici, segnalazioni di fonti non ufficiali): si cambia fino al minimo di legge (colonna «minimo»; «—» =
nessuno). La parte in più della lettura «prudente» è sempre una decisione. Per gli strati «idonea» e «informa» il campo è
solo documentario (non si personalizzano). Un esito può dichiarare un minimo diverso da quello del registro quando dipende
dagli elementi trovati (UCP del PPTR: doline e reticolo RER per decisione, gli altri contesti per legge; contesti sotto la
soglia della 4.4.1).

Righe aggiornate con la **decisione di Paolo, 02/12/2026 (DA…DI)**: aree PAI di pericolosità con il minimo di legge «condiziona» (art. 12 D.Lgs. 387/2003
e norme dei PAI, studio di compatibilità; P4/P3 e AP escludono per decisione, DA; anche P1, DD); PS267 diviso per zona
(`er_ps267_z1` bloccata, `er_ps267_z2` decisione; alias `er_ps267`, DB); fasce stradali del DBTR esclusione per decisione
con minimo «condiziona» (DC); parchi con la nota sulla zona A (DE); UCP della Puglia senza misure specifiche
«condiziona» per legge in tutte e due le letture (DF); note del mosaico PTPR (DG) e del bosco (DH); soglie della 4.4.1
per sito (DI, `ricerche/UCP_PPTR_Puglia.md` § 2-bis). Il campo `nota_scelta` del registro è la nota che compare quando
l'analista abbassa l'effetto (riga delle scelte `nota_scelta`, risposta `note_scelte`, nota dell'esito; relazione e
pagina: «Effetti abbassati dall'analista»). Gli strati OSM delle strade (`autostrade` idonea, `strade_principali`
informa) non hanno effetti personalizzabili: la fascia di 60 m resta un'informazione delle regole delle aree idonee
(nessun cambio per DC).

| Strato | Gruppo | norma / prudente | Origine | Minimo di legge | Motivo |
|---|---|---|---|---|---|
| `autostrade` | idonee | idonea / idonea | legge | — | area idonea per l'art. 11-bis c. 1 D.Lgs. 190/2024 |
| `strade_principali` | idonee | informa / informa | decisione | — | informativo: scelta di EuGEnio di riportarlo |
| `ferrovie` | idonee | idonea / idonea | legge | — | area idonea per l'art. 11-bis |
| `zone_industriali` | idonee | idonea / idonea | legge | — | area idonea per l'art. 11-bis |
| `stabilimenti` | idonee | idonea / idonea | legge | — | area idonea per l'art. 11-bis |
| `aeroporti` | idonee | idonea / idonea | legge | — | area idonea per l'art. 11-bis |
| `discariche` | idonee | idonea / idonea | legge | — | area idonea per l'art. 11-bis |
| `servizio_idrico` | idonee | idonea / idonea | legge | — | area idonea per l'art. 11-bis |
| `stazioni_elettriche` | idonee | informa / informa | decisione | — | informativo (leggi regionali diverse): scelta di EuGEnio |
| `impianti_fv_osm` | cumulo | informa / informa | decisione | — | informativo (cumulo) |
| `impianti_fv_tzsam` | cumulo | informa / informa | decisione | — | informativo (cumulo) |
| `econnextion` | cumulo | informa / informa | decisione | — | informativo (concorrenza) |
| `natura2000` | ambiente | esclude / esclude | decisione | condiziona | V5: l'esclusione è una decisione; per legge serve la VIncA |
| `aree_protette` | ambiente | esclude / esclude | decisione | condiziona | V5: l'esclusione è una decisione; per legge serve il nulla osta; nota «zona A» quando l'analista li abbassa (DE) |
| `iba` | ambiente | segnala / condiziona | decisione | — | nessun vincolo proprio: scelta prudente di EuGEnio |
| `ramsar` | ambiente | condiziona / esclude | legge | condiziona | bene paesaggistico art. 142 c. 1 i: autorizzazione paesaggistica |
| `paesaggio_136` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `paesaggio_142_acque` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `paesaggio_142_boschi` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica e trasformazione del bosco autorizzata |
| `paesaggio_142_montagne` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `paesaggio_142_umide` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `paesaggio_142_usi_civici` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica e mutamento di destinazione autorizzato |
| `paesaggio_142_vulcani` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `paesaggio_142_archeo` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica con parere della Soprintendenza |
| `beni_culturali_vincolati` | beni_culturali | condiziona / esclude | legge | condiziona | autorizzazione della Soprintendenza (artt. 21, 45) |
| `beni_culturali_schedati` | beni_culturali | segnala / condiziona | legge | segnala | verifica dell'interesse culturale (art. 12): da verificare |
| `aree_archeologiche` | beni_culturali | condiziona / esclude | legge | condiziona | autorizzazione della Soprintendenza |
| `unesco` | beni_culturali | segnala / condiziona | decisione | — | le zone UNESCO non sono un vincolo di per sé: scelta di EuGEnio |
| `frane_pai_p4` | rischi | esclude / esclude | decisione | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità; l'esclusione è una decisione (DA) |
| `frane_pai_p3` | rischi | esclude / esclude | decisione | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità; l'esclusione è una decisione (DA) |
| `frane_pai_p2` | rischi | condiziona / esclude | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DA) |
| `frane_pai_p1` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità: nessuna area PAI scende a «segnala» (DD) |
| `frane_pai_aa` | rischi | condiziona / esclude | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DA) |
| `alluvioni_p3` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `alluvioni_p2` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `alluvioni_p1` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DD) |
| `iffi_frane` | rischi | segnala / condiziona | decisione | — | inventario conoscitivo, non vincolante |
| `vincolo_idrogeologico` | rischi | condiziona / condiziona | legge | condiziona | R.D.L. 3267/1923: autorizzazione ai movimenti di terreno |
| `incendi_regionali` | rischi | esclude / esclude | legge | esclude | L. 353/2000 art. 10 c. 1: divieti per 10 e 15 anni |
| `incendi_effis` | rischi | segnala / condiziona | decisione | — | rilievi satellitari, non il catasto comunale: segnalazione di EuGEnio |
| `sin` | rischi | idonea / idonea | legge | — | area idonea per l'art. 11-bis c. 1 lett. b |
| `siti_bonifica` | rischi | segnala / segnala | legge | segnala | anagrafe dei siti (art. 251 D.Lgs. 152/2006): da verificare |
| `uso_suolo_agricolo` | suolo | informa / informa | legge | — | base del divieto dell'art. 11-bis c. 2 (applicato dalle regole delle aree idonee) |
| `uso_suolo_bosco` | suolo | segnala / esclude | legge | segnala | bosco = bene paesaggistico; nota D.Lgs. 34/2018: autorizzazione alla trasformazione e compensazione (DH) |
| `suolo_consumato` | suolo | informa / informa | legge | — | criteri dell'art. 11-bis c. 1 lett. l |
| `cave_miniere` | suolo | idonea / idonea | legge | — | area idonea per l'art. 11-bis c. 1 lett. c |
| `pendenza_forte` | sole | informa / informa | decisione | — | informativo |
| `pendenza_area_utile` | sole | esclude / esclude | decisione | — | criterio tecnico di EuGEnio con soglia modificabile |
| `esposizione_nord` | sole | segnala / segnala | decisione | — | criterio tecnico di EuGEnio |
| `er_paesaggio_136` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `er_paesaggio_142_acque` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `er_paesaggio_142_montagne` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `er_paesaggio_142_parchi` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `er_paesaggio_142_boschi` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica e trasformazione del bosco autorizzata |
| `er_paesaggio_142_usi_civici` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica e mutamento di destinazione autorizzato |
| `er_paesaggio_142_umide` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `er_paesaggio_142_archeo` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica con parere della Soprintendenza |
| `er_tutele_ptpr` | paesaggio | condiziona / condiziona | legge | condiziona | norme del PTPR/PTCP sugli ulteriori contesti; nota: perimetro del mosaico indicativo, da verificare su PTCP e PUG (DG) |
| `er_alberi_monumentali` | paesaggio | segnala / condiziona | legge | segnala | L. 10/2013 art. 7: abbattimento vietato (da verificare la pertinenza) |
| `er_geositi` | paesaggio | segnala / condiziona | legge | segnala | L.R. 9/2006: tutela della geodiversità, da verificare |
| `er_beni_archeologici` | beni_culturali | condiziona / esclude | legge | condiziona | autorizzazione della Soprintendenza |
| `er_alluvioni_p3` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `er_alluvioni_p2` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `er_alluvioni_p1` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DD) |
| `er_alluvioni_pgra3_p3` | rischi | condiziona / condiziona | legge | condiziona | misure di salvaguardia del III ciclo; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `er_alluvioni_pgra3_p2` | rischi | condiziona / condiziona | legge | condiziona | misure di salvaguardia; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `er_alluvioni_pgra3_p1` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DD) |
| `er_rischio_alluvioni` | rischi | segnala / condiziona | decisione | — | classi di rischio informative |
| `er_frane_p4` | rischi | esclude / esclude | decisione | condiziona | salvaguardia della variante PAI 2025; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DA) |
| `er_frane_p3` | rischi | esclude / esclude | decisione | condiziona | salvaguardia della variante PAI 2025; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DA) |
| `er_frane_p2` | rischi | condiziona / esclude | legge | condiziona | salvaguardia; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DA) |
| `er_frane_p1` | rischi | condiziona / condiziona | legge | condiziona | D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DD) |
| `er_ps267_z1` | rischi | esclude / esclude | legge | esclude | PS267 zona 1 inedificabile: bloccata (DB) |
| `er_ps267_z2` | rischi | esclude / esclude | decisione | condiziona | PS267 zona 2: esclusa per decisione (D11), per legge solo con studio di compatibilità (DB) |
| `er_fasce_pai_a` | rischi | esclude / esclude | legge | esclude | PAI Po NTA art. 29: fascia A, divieti |
| `er_fasce_pai_b` | rischi | condiziona / condiziona | legge | condiziona | PAI Po NTA art. 30: fascia B, condizioni (decisione del 04/12/2026: condiziona anche in «prudente») |
| `er_fasce_pai_c` | rischi | condiziona / condiziona | legge | condiziona | PAI Po NTA art. 31: rinvio ai piani (decisione del 04/12/2026: condiziona anche in «prudente») |
| `er_frane_inventario` | rischi | segnala / condiziona | decisione | — | inventario conoscitivo |
| `er_frane_2023` | rischi | condiziona / esclude | legge | condiziona | indirizzi normativi e misure temporanee dei decreti AdBPo 32/2024 e 13/2025 |
| `er_incendi` | rischi | esclude / esclude | legge | esclude | L. 353/2000 art. 10 c. 1: divieti per 10 e 15 anni |
| `er_microzonazione` | rischi | segnala / condiziona | decisione | — | studi di microzonazione: informazione per il progetto |
| `er_siti_contaminati` | rischi | segnala / segnala | legge | segnala | anagrafe dei siti (art. 251 D.Lgs. 152/2006): da verificare |
| `er_rir` | rischi | segnala / condiziona | legge | segnala | D.Lgs. 105/2015 e D.M. 9/5/2001: compatibilità con le aree di danno, da verificare |
| `er_uso_suolo_agricolo` | suolo | informa / informa | legge | — | base del divieto dell'art. 11-bis c. 2 |
| `er_uso_suolo_bosco` | suolo | segnala / esclude | legge | segnala | come sopra, carta regionale (DH) |
| `er_cave` | suolo | idonea / idonea | legge | — | area idonea (art. 11-bis c. 1 lett. c) |
| `er_discariche` | idonee | informa / informa | decisione | — | informativo |
| `er_capacita_uso` | suolo | informa / informa | decisione | — | informazione agronomica |
| `er_colture` | suolo | informa / informa | decisione | — | informazione (L.R. 5/2026: attestazione dell'agronomo) |
| `er_impianti_fv` | cumulo | informa / informa | decisione | — | informativo (cumulo) |
| `er_dbtr_elettrodotti` | rete | segnala / condiziona | legge | segnala | DPA del D.M. 29/5/2008 e servitù di elettrodotto: da verificare |
| `er_dbtr_strade` | idonee | esclude / esclude | decisione | condiziona | D.Lgs. 285/1992 art. 16, D.P.R. 495/1992 artt. 26 e 28: l'esclusione è una decisione; nota quando l'analista le riduce (DC) |
| `er_dbtr_ferrovie` | idonee | esclude / esclude | legge | esclude | D.P.R. 753/1980 art. 49: 30 m |
| `er_dbtr_cimiteri` | idonee | condiziona / esclude | legge | condiziona | R.D. 1265/1934 art. 338: 200 m riducibili dal Comune |
| `er_dbtr_aeroporti` | idonee | segnala / segnala | legge | segnala | Codice della navigazione art. 707: verifiche ENAC |
| `pug_pptr_bp_136` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146; NTA PPTR art. 79) |
| `pug_pptr_bp_142` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146; NTA PPTR artt. 41–80) |
| `pug_pptr_ucp_esclude` | paesaggio | esclude / esclude | legge | esclude | NTA del PPTR: impianti FER «non ammissibili» salvo la 4.4.1 (doline e reticolo RER: decisione D19, minimo di legge «condiziona») |
| `pug_pptr_ucp_condiziona` | paesaggio | condiziona / esclude | legge | condiziona | NTA del PPTR: accertamento di compatibilità (artt. 89, 91), saggi archeologici (art. 81 c. 3 bis) |
| `pug_pptr_ucp_segnala` | paesaggio | condiziona / condiziona | legge | condiziona | NTA del PPTR art. 89 c. 1 lett. b.1: accertamento di compatibilità (DF, al posto di D19.3) |
| `pug_pptr_vincolo_idrogeologico` | rischi | condiziona / condiziona | legge | condiziona | R.D.L. 3267/1923: autorizzazione |
| `pug_rr24_non_idonee` | idonee | segnala / condiziona | legge | segnala | R.R. 24/2010: non idoneità, non divieto (Corte cost. 156/2026); prudente condiziona: D6 |
| `pug_pai_alluvioni_ap` | rischi | condiziona / condiziona | legge | condiziona | PAI Puglia NTA artt. 6–7; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `pug_pai_alluvioni_mp` | rischi | condiziona / condiziona | legge | condiziona | PAI Puglia NTA art. 8; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (decisione del 04/12/2026: condiziona anche in «prudente») |
| `pug_pai_alluvioni_bp` | rischi | condiziona / condiziona | legge | condiziona | PAI Puglia NTA art. 9; D.Lgs. 387/2003 art. 12 e norme del PAI: studio di compatibilità (DD) |
| `pug_pai_rischio` | rischi | segnala / condiziona | decisione | — | classi di rischio informative |
| `pug_sin` | rischi | idonea / idonea | legge | — | area idonea (art. 11-bis c. 1 lett. b) |
| `pug_impianti_fer_2122` | cumulo | informa / informa | decisione | — | informativo (cumulo) |
| `pug_incendi_eventi` | rischi | segnala / segnala | decisione | — | punti degli incendi, non i perimetri: segnalazione di EuGEnio |
| `bas_ppr_136` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `bas_ppr_142_acque` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `bas_ppr_142_montagne` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `bas_ppr_142_boschi` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `bas_ppr_142_umide` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `bas_ppr_142_vulcani` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `bas_ppr_142_archeo` | paesaggio | condiziona / esclude | legge | condiziona | autorizzazione paesaggistica (art. 146) |
| `bas_ppr_beni_culturali` | beni_culturali | condiziona / esclude | legge | condiziona | autorizzazione della Soprintendenza |
| `bas_ppr_143` | paesaggio | condiziona / condiziona | legge | condiziona | norme del PPR sugli ulteriori contesti: condizioni |
| `bas_sin` | rischi | idonea / idonea | legge | — | area idonea (art. 11-bis c. 1 lett. b) |
| `bas_capacita_uso_suoli` | suolo | informa / informa | decisione | — | informazione agronomica |
| `umb_aree_idonee` | idonee | idonea / idonea | legge | — | L.R. Umbria 7/2025 art. 3 (al più «idonea da confermare»: D8) |
| `umb_zone_accelerazione` | idonee | informa / informa | decisione | — | informativo (PRIZAT preadottato) |
| `progetti_via_mase` | rete | informa / informa | decisione | — | informativo (concorrenza) |
| `progetti_via_er` | rete | informa / informa | decisione | — | informativo (concorrenza) |
| `impianti_fer_puglia` | rete | informa / informa | decisione | — | informativo (concorrenza) |
| `linee_elettriche_at` | idonee | segnala / segnala | legge | segnala | servitù di elettrodotto e DPA: da verificare |
| `linee_elettriche_mt` | idonee | segnala / segnala | legge | segnala | DPA MT 4–11 m (e-distribuzione, Allegato B): da verificare (04/12/2026) |
| `er_tutele_ptpr_sistemi` | paesaggio | segnala / segnala | decisione | — | D15: «segnala» con l'invito a controllare PTCP/PUG |
| `er_tutele_ptpr_29` | rischi | condiziona / esclude | legge | condiziona | PTPR art. 29 e L. 445/1908: interventi limitati (D15: prudente esclude) |
| `er_fasce_pai_var_a` | rischi | esclude / esclude | legge | esclude | PAI Po NTA art. 29 estesa dal progetto di variante (in salvaguardia) |
| `er_fasce_pai_var_b` | rischi | condiziona / condiziona | legge | condiziona | PAI Po NTA art. 30 (variante in salvaguardia) (decisione del 04/12/2026: condiziona anche in «prudente») |
| `er_fasce_pai_var_c` | rischi | condiziona / condiziona | legge | condiziona | PAI Po NTA art. 31 (decisione del 04/12/2026: condiziona anche in «prudente») |

**Casi dubbi**: risolti dalla decisione di Paolo, 02/12/2026 (DA…DI): 1 PAI P3/P4 → DA; 2 PS267 → DB; 3 strade → DC; 4 P1 → DD; 5 parchi → DE
(nota sulla zona A, zonizzazioni in DA_FARE); 6 UCP senza misure → DF; 7 `er_tutele_ptpr` → DG; 8 bosco → DH.
Restano aperti:
1. **Fasce PAI Po** (`er_fasce_pai_*`, anche della variante) – **deciso da Paolo il 02/12/2026 (risposta 3A)**: la
   fascia A resta bloccata su «esclude» per legge (la deroga dell'art. 38 NTA per le opere «non altrimenti
   localizzabili» non regge per un FV); B minimo «condiziona»; C passa a «condiziona» nella lettura norma (minimo di
   legge «condiziona», come DD) ed esclude nella prudente.
2. **`er_frane_2023`** (frane del maggio 2023, misure temporanee AdBPo): già legge con minimo «condiziona», senza la
   nota dello studio di compatibilità (non è un'area PAI di pericolosità in senso stretto).
3. **Rischio** (`er_rischio_alluvioni`, `pug_pai_rischio`): classi di rischio, non di pericolosità: restano decisione
   senza minimo.
4. **DI, siti non riconosciuti**: la soglia della 4.4.1 vale solo se il nome del sito del SIT si abbina a quelli
   dell'elaborato; i nomi delle aree di rispetto dei parchi del SIT non sono stati visti nei campioni.

## Comandi

Sull'host, con il venv della fase (`python -m venv .venv && .venv/bin/pip install -r requirements.txt`), dalla cartella
`fase18-fv-vincoli`:

```bash
python -m fv_vincoli info [--dati /srv/energia/dati/fv_vincoli]       # strati, moduli presenti, archivi pronti
python -m fv_vincoli scarica --gruppo ambiente [--dest DIR]            # scarica(dest) dei moduli del gruppo (o --modulo X)
python -m fv_vincoli costruisci [--gruppo X] [--dest DIR]              # costruisci(dest) dei moduli (tutti se senza gruppo)
python -m fv_vincoli analizza --particella H294:_:73:140 --wfs --centro 12.5657,44.0594 --potenza 900 --cer
python -m fv_vincoli analizza --geojson terreno.geojson --potenza 5000 --agrivoltaico --fasce 1,5,20 --lettura norma
python -m fv_vincoli scarica --gruppo infrastrutture                   # strati OSM dell'agente C (modulo strati_infrastrutture)
python -m fv_vincoli.gem costruisci --sorgente gem-data.zip --dati DIR  # impianti FER di Global Energy Monitor (06/12/2026)
```

I moduli si agganciano **per nome** dal campo `modulo` del registro: `scarica` e `costruisci` li chiamano solo se il modulo
esiste e ha la funzione (altrimenti «modulo assente» o «funzione non presente», senza errore). Gli archivi vanno in
`/srv/energia/dati/fv_vincoli/<id>.sqlite` (proprietario 1000:1000, regola dei comandi del README generale); i file
temporanei in `/srv/lavoro/fv_vincoli_tmp`, da cancellare alla fine.

Prove: `python -m pytest tests` (pacchetto), `fase4-server/tests/test_fv_vincoli.py` (rotte e relazione),
`fase5-sito/tests/test_fv_vincoli_browser.py` (pagina in Chromium con `?prova=1`). Tutte **senza rete**: nelle prove del
pacchetto una fixture spegne i moduli degli altri agenti (`sole.py` chiamerebbe PVGIS), chi ne vuole uno lo mette finto.

## Struttura

| File | Cosa fa |
|---|---|
| `fv_vincoli/__init__.py` | `registro()` (lettura e controllo di `registro.toml`), `modulo(nome)` (import solo se c'è), gruppi ed effetti ammessi, cartelle |
| `fv_vincoli/registro.toml` | registro degli strati: una tabella `[[strato]]` per strato, ognuno aggiunge i suoi **in fondo** sotto un commento col suo gruppo |
| `fv_vincoli/archivio.py` | `scrivi_archivio(percorso, info, elementi)` (WKB EPSG:4326, `make_valid`, pezzi su griglia di 0,05°, R*Tree, scrittura sicura), `cerca(percorso, bbox)`, `valuta_strato(strato, terreno, ctx)` (esito generico del § 4 con fascia e «vicino», aree e distanze in EPSG:3035), `geojson_elementi` per la mappa |
| `fv_vincoli/analisi.py` | `analizza(terreno, potenza_kwp, cer, agrivoltaico, dati, …)` (§ 5): esiti dei moduli (`valuta`) e generici per gli strati senza esito, `idonee.classifica` (con `comune_istat`, `regione`, `sin_idonei` nel ctx), cumulo per fasce, `sole.producibilita` (o stima per latitudine), area utile in due letture × due scenari (margine, parti «esclude» con le fasce, zona agricola nello scenario a terra se vietata, pezzi minimi), tabella per particella, potenza installabile, giudizi nelle due letture, fonti; `riassunto_gruppi` (semafori); `senza_private` |
| `fv_vincoli/allegati.py`, `allegati.toml` | gli allegati della relazione (D9): legislazione regionale (testi per le 20 regioni), verifiche non fatte automaticamente, licenze; dal 10/12/2026 il quarto, registro dei rischi (`registro_rischi`, `[[condizione]]`); vedi § «Allegati della relazione (D9)» |
| `fv_vincoli/intorno.py` | «Cosa c'è intorno?»: `cumulo_fasce` (usa `cumulo.cumulo` dell'agente D con l'adattatore `da_cumulo_d`; ripiego interno sugli archivi `impianti_fv_osm` e `impianti_fv_tzsam`), `impianti_mappa` (strato accendibile: `cumulo.strato_mappa` di D o lettura diretta), `fasce_valide` |
| `fv_vincoli/particelle.py` | particelle dal WFS INSPIRE dell'Agenzia delle Entrate (CC BY 4.0): dai dati catastali (fogli a spirale attorno al punto del comune, poi celle del foglio) e dal punto; senza rete propria (riceve la funzione che chiama il WFS) |
| `fv_vincoli/__main__.py` | riga di comando |
| `tests/` | prove del pacchetto; `tests/campioni/` per gli esempi sintetici degli altri agenti |

Il WFS catastale risponde **solo per riquadro** (filtri sugli attributi e ricerca per identificativo danno errore, prove del
30/11/2026) e con un riquadro troppo grande risponde **vuoto senza errore** (particelle oltre ~0,0002 gradi², fogli oltre
~0,005): per questo la ricerca dai dati catastali passa dai fogli (riquadri di 0,05 × 0,07 gradi, al più due giri attorno al
punto del comune) e poi dalle celle del foglio (0,008 × 0,012 gradi, dal centro verso fuori). Una particella di Rimini in
città: 3–4 chiamate, 10–20 secondi; dopo resta in copia in memoria (24 ore).

## Server

- Rotte in `fase4-server/servizio/fv_vincoli.py` (§ 8), relazione PDF in `fase4-server/servizio/fv_vincoli_relazione.py`;
  limite per IP `fv_vincoli` (300 all'ora; particella e strati 1, analisi 5, relazione 10)); in più **al massimo 10 valutazioni all'ora** per IP
  (`fv_vincoli_valutazioni`, decisione di Paolo del 01/12/2026): ogni analisi nuova conta 1, la relazione e il confronto
  di analisi già fatte nell'ora no; la pagina mostra «Valutazioni rimaste in quest'ora: N di 10» e, all'undicesima,
  «Hai raggiunto le 10 valutazioni dell'ora: riprova tra N minuti».
- Il Dockerfile dell'api copia il pacchetto in `/app/fv_vincoli`; l'api legge gli archivi da `DATI/fv_vincoli`
  (`CARTELLA_FV_VINCOLI` per cambiarla) con sqlite3 + shapely + pyproj.
- Particella: prima il parquet delle particelle della fase 7 (`immobili_pa_<anno>_particelle.parquet` nella cartella degli
  immobili delle PA: solo particelle con beni pubblici), poi il WFS dal vivo con i tetti della ricerca di un luogo
  (`CATASTO_WFS_TETTO_ORA`, al più 4 chiamate insieme).
- Rete: cabine primarie più vicine dalla tabella di raccordo (`RETE_RACCORDO`), area del GSE **solo come codice**,
  saturazione di e-distribuzione se c'è.
- Mappa della relazione: tessere AGEA 2022-2024 (CC BY 4.0) dalla copia del proxy delle ortofoto o dalla fonte, con il
  contorno del terreno e la superficie utilizzabile; se non arrivano entro 25 s, uno schema senza ortofoto.
- `aggiorna_da_github.sh` copia anche `fase18-fv-vincoli`.

## Unione dei rami (30/11/2026, sera)

I cinque rami degli agenti sono stati riuniti in `claude/2026-11-30-fv-vincoli` (unione di E, poi C, D, A, B):
- codice comune (`__init__.py`, `__main__.py`, `analisi.py`, `archivio.py`) quello di E (il ramo B ne aveva copie vecchie);
- `registro.toml`: intestazione di E e blocchi [[strato]] di C, D, A, B (49 strati, id unici, letti da `registro()`);
- README: sezioni generali di E e la sezione di ciascun agente; `requirements.txt` riscritto con tutti i pacchetti;
- due prove adattate al registro unito (`test_frane_pai_da_filegdb`: lo strato di base è una frana, non il primo del
  registro; `test_emilia_romagna_regola_regionale`: con lo strato «sin» dichiarato la regola ER delle bonifiche, legata
  alla disponibilità del terreno, dà «idonea_da_confermare» come vuole la decisione V4).
Prove dopo l'unione: fase 18 112 passate; fase 4 (fv_vincoli, report, aggiorna_da_github, protezione) 65 passate e 11
saltate (servono bash, git, rsync, flock); fase 5 (pagina, menu, home, carichi, costruisci_pagine) 68 passate e 1 saltata.
Prova d'integrazione senza archivi: `analizza` con tutti i moduli in ~2 s, 49 esiti «non_disponibile», giudizio «da
verificare», nessuna chiave `_…` nella risposta.
Ricerche sull'Emilia-Romagna (30/11): `ricerche/ER_1_urbanistica_idonee_paesaggio.md`, `ER_2_rischi_incendi_sismica.md`,
`ER_3_infrastrutture_siti_impianti.md` (sintesi nel Project: `documenti/VINCOLI_FV_EMILIA_ROMAGNA_2026-11-30.md`).

## Strati ambiente e paesaggio

Agente A, 30/11/2026. Moduli `fv_vincoli/strati_ambiente.py` (gruppo «ambiente» e motore comune: scarico, costruzione
degli archivi, valutazione) e `fv_vincoli/strati_paesaggio.py` (gruppi «paesaggio» e «beni_culturali»). Le voci stanno
in `fv_vincoli/registro.toml` (16 strati); le ricerche fatte (cosa risponde, cosa no, cosa manca per Regione) in
[`ricerche/A_ambiente_paesaggio.md`](ricerche/A_ambiente_paesaggio.md).

### Comandi (sull'host, venv della fase 18)

```bash
cd /srv/energia/eugenio/fase18-fv-vincoli          # o dove sta il repository sul server
python3 -m venv /srv/energia/venv-fv18 && /srv/energia/venv-fv18/bin/pip install -r requirements.txt
/srv/energia/venv-fv18/bin/python -m fv_vincoli.strati_ambiente scarica    --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali
/srv/energia/venv-fv18/bin/python -m fv_vincoli.strati_ambiente costruisci --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --pulisci
# prove su un riquadro (lon0 lat0 lon1 lat1), es. la Murgia:
/srv/energia/venv-fv18/bin/python -m fv_vincoli.strati_ambiente scarica    --gruppo paesaggio --bbox 16.3 40.6 16.8 41.0
# un solo strato:
/srv/energia/venv-fv18/bin/python -m fv_vincoli.strati_ambiente scarica    --gruppo ambiente --strati natura2000
```

- Gli stessi comandi: `python -m fv_vincoli.strati_ambiente scarica|costruisci …`. Per il `__main__` dell'agente E i due
  moduli espongono anche `scarica(dest)` e `costruisci(dest)` (ambiente; paesaggio + beni culturali).
- Grezzi in `FV_VINCOLI_TMP` (predefinita `/srv/lavoro/fv_vincoli_tmp/<strato>/<fonte>/`), cancellati da `--pulisci`;
  archivi in `FV_VINCOLI_DATI` o `DATI/fv_vincoli/<id>.sqlite` (predefinita `/srv/energia/dati/fv_vincoli/`), scritti in
  `.tmp` e poi rinominati. Attributi resi JSON semplici (date in ISO), così vanno bene anche con `archivio.py` dell'agente E.
- Un servizio che non risponde non ferma gli altri: finisce in `errori` nell'uscita JSON. Le fonti di **ripiego** si
  scaricano solo se la principale dello strato fallisce; l'archivio lo dice in `info` (`ripiego`, `licenza`,
  `mostrabile`).
- Il Geoportale nazionale (MASE) risponde solo in **http** (in https dà 403) e blocca le raffiche di richieste (403
  dell'Akamai): si scarica a pagine di 500 con 3 s di pausa e 5 tentativi con attesa crescente.
- Il SITAP rifiuta le pagine sulle viste senza chiave primaria («Cannot do natural order without a primary key»): lo
  scaricatore passa da sé a tessere di 1° senza pagine, togliendo i doppioni per `id`.
- Archivi: geometrie riparate (`make_valid`), semplificate a ~1 m (1e-5°), spezzate su una griglia di 0,05°, WKB
  EPSG:4326, indice R*Tree; `nome` e `tipo` leggibili (es. «IT9120007 Murgia Alta», «SIC/ZSC e ZPS»; «art. 142 c. 1 c –
  corsi d'acqua, 150 m (Puglia)»).
- Valutazione: `strati_ambiente.valuta(terreno, ctx)` e `strati_paesaggio.valuta(terreno, ctx)` → un esito per strato
  del modulo (contratto § 4), con aree e distanze in EPSG:3035, sovrapposizioni contate una volta, al più 10 elementi
  (i pezzi della griglia si riuniscono per nome). Archivio mancante → `non_disponibile` con «archivio non ancora
  preparato sul server». `ctx["dati"]` può essere `DATI`, `DATI/fv_vincoli` o `None` (cartella predefinita).
- Oltre al § 4 del contratto ogni esito ha:
  - `effetto_prudente` e `letture = {"norma": {effetto, esclusa_m2, quota_esclusa}, "prudente": {…}}`: le due letture
    del piano del 30/11 (decisione **V1** aperta: il modulo non sceglie; `effetto` resta quello del contratto ed è la
    lettura «norma»);
  - `fasce = [{"m", "tipi", "quota", "area_m2", "distanza_m", "tutto"}]` (proposta dell'agente C): quota del terreno entro
    ogni distanza di `fasce_m` del registro, della fascia di rispetto, di «vicino» e delle regole di `regole_idonee.toml`
    (se c'è; compresa `vincolo_beni_m` per i beni tutelati). `tutto` = quota ≥ 99,9 %;
  - `mostrabile` (registro **e** archivio) e, se `ctx["geometrie_interne"]` non è `False`, la chiave privata `_geom` (parte
    del terreno coperta, per la superficie utilizzabile dell'analisi); `esiti_pubblici(esiti)` toglie le chiavi private.
- Licenze (decisione **V2** aperta): nessuna funzione restituisce geometrie degli elementi tranne
  `elementi_mostrabili(id, bbox, ctx)`, per la mappa, che dà `PermissionError` se lo strato non è mostrabile nel registro o
  nell'archivio (archivio fatto da un ripiego con licenza chiusa).

### Strati, fonti, licenze ed effetti

| id | effetto «norma» / «prudente» | fonte (principale; ripiego) | licenza | mostrabile | peso Italia (stima) |
|---|---|---|---|---|---|
| `natura2000` | condiziona / condiziona (VINCA), vicino 2 km | EEA Natura 2000 end 2024 (https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natura2000_p_2024_v01_r00); ripiego WFS MASE http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/SIC_ZSC_ZPS.map | CC BY 4.0; ripiego: solo non commerciale, vietata la distribuzione | sì; ripiego no | grezzo UE ~0,5–1 GB (da scaricare una volta), archivio Italia ~60–100 MB |
| `aree_protette` | condiziona / esclude, vicino 1 km | EEA Nationally designated areas (NatDA), solo Italia (WebDAV `eea_v_3035_100_k_natda-poly_p_2025-2026_v24_r00`, poi `…2024-2025_v23_r00`); ripiego SITAP `parchi_nazionali` + `parchi_regionali` | CC BY 4.0; ripiego non dichiarata | sì; ripiego no | grezzo Europa ~1 GB, archivio Italia ~40 MB |
| `iba` | segnala / condiziona, vicino 1 km | WFS MASE `IBA.map`, strato `IBA_2025` (240 aree) | non dichiarata | no | ~10 MB |
| `ramsar` | condiziona / esclude, vicino 1 km | WFS MASE `RAMSAR.map` | non dichiarata | no | ~2 MB |
| `paesaggio_136` | condiziona / esclude, vicino 500 m | SITAP `sitap_public:wms_sitap_v1497_pol/lin/pun` (9.831 + 6.398 + 6.681) + 17 strati regionali | non dichiarata | no | ~300 MB |
| `paesaggio_142_acque` | condiziona / esclude | SITAP `sitap_public:aree_di_rispetto` (fiumi 150 m, 16.586) + 33 strati regionali (fiumi, laghi, coste) + costa 300 m ricostruita da OpenStreetMap (https://osmdata.openstreetmap.de/download/land-polygons-split-4326.zip, 930 MB, ODbL) | non dichiarata; costa ODbL | no | ~1,5 GB grezzi SITAP, archivio ~400 MB |
| `paesaggio_142_boschi` | condiziona / esclude | SITAP `sitap_ws:vw_vasvia_boschi` (263.364) + 8 regionali | non dichiarata | no | ~600 MB |
| `paesaggio_142_montagne` | condiziona / esclude | SITAP `sitap_public:zone_altimetriche` (2.364, quote 1.200/1.600) + 11 regionali | non dichiarata | no | ~80 MB |
| `paesaggio_142_umide` | condiziona / esclude, vicino 300 m | SITAP `sitap_ws:vw_vasvia_zone_umide` (94) + 6 regionali | non dichiarata | no | ~5 MB |
| `paesaggio_142_usi_civici` | condiziona / esclude, vicino 500 m | SITAP `sitap_ws:tab_usi_civici` (1.109 punti) + 7 regionali | non dichiarata | no | ~30 MB |
| `paesaggio_142_vulcani` | condiziona / esclude | SITAP `sitap_public:vulcani` (80) + Campania | non dichiarata | no | ~2 MB |
| `paesaggio_142_archeo` | condiziona / esclude, vicino 500 m | SITAP `wms_sitap_v1497_pol_lettera_m` (44) + 7 regionali | non dichiarata | no | ~20 MB |
| `beni_culturali_vincolati` | condiziona / esclude, vicino 500 m | Vincoli in Rete dal SITAP `tab_vir_v_geo_anagrafica_beni` (classe «di interesse culturale») + tutela indiretta + 3 regionali | non dichiarata | no | ~40 MB (191.874 beni in tutto) |
| `beni_culturali_schedati` | segnala / condiziona, vicino 500 m | come sopra, le altre classi | non dichiarata | no | (stesso grezzo) |
| `aree_archeologiche` | condiziona / esclude, vicino 500 m | Vincoli in Rete `tab_vir_geo_aree_archeol_vincolate` (2.357) + 4 regionali | non dichiarata | no | ~15 MB |
| `unesco` | segnala / condiziona, vicino 1 km | SITAP `vw_unesco_sito` (187) e `vw_unesco_buffer` (114) | non dichiarata | no | ~10 MB |

I pesi sono stime dai campioni della Murgia e di Rimini (vedi `ricerche/A_ambiente_paesaggio.md`); tutti gli archivi
insieme ~1,5–2 GB, grezzi temporanei fino a ~4 GB (con le terre di OpenStreetMap e i GeoPackage dell'EEA).

Norme (in breve; il testo completo è nel registro):

- **Natura 2000**: non vieta, richiede la valutazione di incidenza (D.P.R. 357/1997 art. 5), anche per progetti
  esterni che possono incidere sul sito → `condiziona`, segnalato entro 2 km.
- **Aree protette**: L. 394/1991 (regolamento, piano, nulla osta dell'Ente, aree contigue) → per norma `condiziona`;
  nella lettura prudente `esclude` (zone A e B dei piani di regola vietano; nelle zone C e D e nelle aree contigue serve
  il nulla osta).
- **Paesaggio (artt. 136 e 142 D.Lgs. 42/2004)**: non vieta, serve l'autorizzazione paesaggistica (art. 146) e l'area
  non è idonea (art. 11-bis del D.Lgs. 190/2024, introdotto dal D.L. 175/2025 convertito dalla L. 4/2026; fascia di
  500 m per il FV dai beni della Parte seconda e dell'art. 136) → per norma `condiziona`; nella lettura prudente
  (criterio dell'analista del webinar) `esclude`, anche **boschi** (trasformazione del bosco, D.Lgs. 34/2018) e **zone
  umide**, che la fase 17 esclude per l'Emilia-Romagna.
- **Beni culturali**: dichiarati e aree archeologiche vincolate → per norma `condiziona` (art. 21, Soprintendenza), nella
  lettura prudente `esclude`; la fascia di 500 m (art. 11-bis c. 4) sta nelle `fasce`; beni solo catalogati → `segnala`
  / `condiziona`.
- La cartografia del SITAP è **ricognitiva, non certificativa** (lo dice il Ministero): la relazione deve dirlo.

Cosa manca (dettagli in `ricerche/A_ambiente_paesaggio.md`): art. 143 (ulteriori contesti, Regione per Regione); PPR
regionali con licenza aperta come fonti **mostrabili** (Piemonte CC BY 4.0, Basilicata IODL 2.0, Toscana CC BY/CC BY-SA,
Veneto IODL 2.0; FVG, Lazio, Sardegna, Puglia da verificare); usi civici quasi ovunque; i nomi degli strati del SITAP
vanno ricontrollati dall'host (dal workspace il SITAP e l'EEA non rispondono, il MASE dà «Access Denied»).

### Prove

```bash
/home/claude/wt/venvA/bin/python -m pytest -q fase18-fv-vincoli/tests/test_ambiente.py     # 31 prove, nessuna rete
```

Campioni **sintetici** in `tests/campioni/` (forme e attributi che imitano SITAP, Geoportale nazionale ed EEA): area
dell'art. 136 e beni puntuali vicino ad Altamura, zona Ramsar in GML con coordinate lat/lon, siti Natura 2000 italiano e
francese, terra con costa diritta per la fascia di 300 m. Le prove coprono anche le due letture, le `fasce` (con un
`regole_idonee.toml` sintetico), il rifiuto delle geometrie degli strati non mostrabili (anche da ripiego), l'interfaccia
`scarica(dest)`/`costruisci(dest)` dell'agente E e la riga di comando. Provate anche, in una copia a parte, con
`archivio.py` dell'agente E e con `regole_idonee.toml` e `idonee.classifica` dell'agente C: passano.
## Rischi, suolo e sole

Agente B, 30/11/2026 (ripreso la sera, con le decisioni di Paolo delle 21:16 e 21:31). Moduli `fv_vincoli/strati_rischi.py`,
`fv_vincoli/strati_suolo.py`, `fv_vincoli/sole.py` e gli attrezzi comuni per scaricare `fv_vincoli/scaricatori.py` (solo
sull'host). Ricerca completa delle fonti, con indirizzi, licenze, campi e prove:
[`ricerche/B_rischi_suolo_sole.md`](ricerche/B_rischi_suolo_sole.md).

### Strati

Effetto nelle due letture (decisione V1 del 30/11: l'utente sceglie, predefinita «prudente»): `effetto` = lettura «norma»,
`effetto_prudente` = lettura «prudente». Ogni esito porta entrambi.

| id | gruppo | norma / prudente | fonte | licenza | mostrabile | copertura |
|---|---|---|---|---|---|---|
| `frane_pai_p4` | rischi | esclude / esclude | ISPRA, mosaicatura frane PAI v5.0 (2024), classe P4 | CC BY 4.0 | sì | Italia |
| `frane_pai_p3` | rischi | esclude / esclude | idem, P3 | CC BY 4.0 | sì | Italia |
| `frane_pai_p2` | rischi | condiziona / esclude | idem, P2 | CC BY 4.0 | sì | Italia |
| `frane_pai_p1` | rischi | condiziona / condiziona | idem, P1 | CC BY 4.0 | sì | Italia |
| `frane_pai_aa` | rischi | condiziona / esclude | idem, aree di attenzione AA | CC BY 4.0 | sì | Italia |
| `alluvioni_p3` | rischi | esclude / esclude | ISPRA, mosaicatura idraulica v5.0 (2020), scenario elevato | CC BY-SA 4.0 | sì | Italia (manca la ex AdB Marche) |
| `alluvioni_p2` | rischi | condiziona / esclude | idem, scenario medio | CC BY-SA 4.0 | sì | Italia |
| `alluvioni_p1` | rischi | condiziona / condiziona | idem, scenario basso | CC BY-SA 4.0 | sì | Italia |
| `iffi_frane` | rischi | segnala / condiziona | ISPRA e Regioni, inventario IFFI (498.182 frane) | CC BY-SA 4.0 | sì | Italia |
| `vincolo_idrogeologico` | rischi | condiziona / condiziona | Regioni (R.D.L. 3267/1923) | Piemonte CC BY 4.0; Puglia non dichiarata; FVG citazione; Sardegna IODL 2.0 da confermare | no | Piemonte, Puglia, Friuli-Venezia Giulia, Sardegna |
| `incendi_regionali` | rischi | esclude / esclude | Regioni: boschi e pascoli percorsi dal fuoco negli ultimi 15 anni | Sardegna IODL 2.0 da confermare; FVG non indicata; Basilicata IODL 2.0 | no | Sardegna, Friuli-Venezia Giulia, Basilicata (dal server) |
| `incendi_effis` | rischi | segnala / condiziona | Copernicus EMS – EFFIS, aree percorse ≥ ~30 ha, dal 2016 | CC BY 4.0 | sì | Italia |
| `sin` | rischi | idonea, `idoneita` «idonea» (con `fasce`) | perimetri dei Siti di interesse nazionale | da verificare | no | Italia (archivio da preparare) |
| `siti_bonifica` | rischi | segnala; per le aree idonee `idoneita` «da_verificare» (con `fasce`) | Puglia, SIT: 393 siti potenzialmente inquinati | non dichiarata | no | Puglia |
| `uso_suolo_agricolo` | suolo | informa | ISPRA, Carta nazionale di uso del suolo 2023 (10 m) | CC BY 4.0 | no (raster) | Italia |
| `uso_suolo_bosco` | suolo | segnala / esclude | idem, uso forestale (ripiego per i boschi) | CC BY 4.0 | no | Italia |
| `suolo_consumato` | suolo | informa | ISPRA, Carta nazionale del consumo di suolo (10 m) | CC BY 4.0 | no | Italia |
| `cave_miniere` | suolo | idonea (con `fasce`) | uso del suolo 3 + consumo 123–124 | CC BY 4.0 | no | Italia |
| `pendenza_forte` | sole | informa | DTM del server (regionali, HR-DTM-5m CNR-IRPI, Copernicus 90 m) | CC BY 4.0 | no | Italia |
| `pendenza_area_utile` | sole | esclude / esclude | idem: parte oltre il 20 % («norma») o il 15 % («prudente») | CC BY 4.0 | no | Italia |
| `esposizione_nord` | sole | segnala | idem | CC BY 4.0 | no | Italia |

Le licenze **CC BY-SA** (alluvioni, IFFI) obbligano a distribuire con la stessa licenza gli archivi derivati e gli
estratti. Norme ricontrollate il 30/11/2026: l'art. 20 del D.Lgs. 199/2021 è abrogato dal 22/11/2025, le aree idonee
e il divieto agricolo stanno nell'art. 11-bis del D.Lgs. 190/2024 (introdotto dal D.L. 175/2025, conv. L. 4/2026).

### Classi PAI: che cosa vogliono dire (decisione V8 confermata il 30/11)

**Pericolosità** (P) = probabilità che un fenomeno di una data intensità avvenga in un'area in un certo tempo; dice
*quanto è probabile* la frana o l'alluvione, non che cosa c'è sotto. **Rischio** (R) = conseguenze attese:
pericolosità × elementi esposti (persone, edifici, infrastrutture, beni) × loro vulnerabilità. Le classi di rischio
sono quattro, **R1 moderato, R2 medio, R3 elevato, R4 molto elevato** (D.P.C.M. 29/09/1998, richiamato dall'art. 6
c. 5 del D.Lgs. 49/2010). Un terreno agricolo vuoto può avere pericolosità alta e rischio basso: per un impianto conta
la **pericolosità** (i PAI legano a essa i divieti e gli studi di compatibilità), e un impianto nuovo *aumenta* il
rischio perché aggiunge un bene esposto. Le mosaicature ISPRA hanno solo la pericolosità; il rischio è nelle carte delle
Autorità di bacino distrettuali (tappa 3 del piano).

Frane (mosaicatura ISPRA dei PAI, classi armonizzate dalle legende dei singoli PAI; descrizione indicativa, i criteri
cambiano da un PAI all'altro):

| Classe | Significato |
|---|---|
| **P4** molto elevata | frane attive o molto probabili, spesso veloci o con grandi volumi |
| **P3** elevata | frane quiescenti o probabili, con possibile riattivazione |
| **P2** media | aree con indizi di instabilità o frane stabilizzate, pendii predisposti |
| **P1** moderata | aree con bassa probabilità di dissesto |
| **AA** aree di attenzione | aree con indizi di dissesto non ancora studiate e classificate; alcuni PAI le trattano come P4 fino allo studio |

Alluvioni (D.Lgs. 49/2010 art. 6 c. 2, Direttiva 2007/60/CE; testo verificato su Normattiva il 30/11/2026):

| Scenario | Probabilità | Tempo di ritorno |
|---|---|---|
| **P3** alluvioni frequenti | elevata | 20–50 anni |
| **P2** alluvioni poco frequenti | media | 100–200 anni |
| **P1** scarsa probabilità o eventi estremi | bassa | oltre 200 anni (di solito fino a 500, secondo il distretto) |

Gli scenari sono annidati (P3 ⊂ P2 ⊂ P1): la pagina non deve sommarli. Fonti: D.Lgs. 49/2010 art. 6
([Normattiva](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2010-02-23;49~art6!vig=2026-11-30));
D.P.C.M. 29/09/1998 (atto di indirizzo per la perimetrazione del rischio idrogeologico); ISPRA, piattaforma IdroGEO e
rapporto «Dissesto idrogeologico in Italia: pericolosità e indicatori di rischio» (edizione 2024), con le note dei file
delle mosaicature.

**Effetto per classe configurabile**: uno strato per classe, con il campo `classi` del registro. Per cambiare l'effetto di
una classe basta cambiare `effetto` o `effetto_prudente` del suo strato; per raccogliere più classi in uno strato si
spostano in `classi` (es. `classi = ["P3", "P2"]`) e si ricostruisce l'archivio. Ogni classe in un solo strato (altrimenti
`strati_per_classe` dà errore: la stessa area verrebbe contata due volte). Confermato da Paolo (V8, 30/11): frane P4–P3 e
alluvioni P3 escludono; P2, P1 e AA condizionano (nella lettura «prudente» escludono anche frane P2 e AA e alluvioni P2).

### Aree percorse dal fuoco

L. 353/2000 art. 10 c. 1 (testo in vigore dal 9/11/2021, verificato su
[Normattiva](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:2000-11-21;353~art10!vig=2026-11-30)): i vincoli
valgono solo per **zone boscate e pascoli** percorsi dal fuoco; **15 anni** di destinazione invariata; **10 anni** di
divieto di edifici, strutture e infrastrutture per insediamenti civili e attività produttive (salvo previsioni
urbanistiche anteriori all'incendio); 5 anni per rimboschimenti con fondi pubblici, 10 anni di pascolo e caccia (boschi).
I **seminativi** e gli altri soprassuoli non sono vincolati. Fonte ufficiale: il catasto comunale (art. 10 c. 2).

| Regione | Fonte | Stato |
|---|---|---|
| Sardegna | geoserver del Geoportale, `dbu:areeincendiatetipol<anno>` (CFVA, 2005–2025, tipologia BOSCO/PASCOLO/ALTRO) | **fatto**, provato dal workspace |
| Friuli-Venezia Giulia | WFS `ZONE_RISC:SUPERFICIE_BOSCATA_BRUCIATA` e `SUPERFICIE_BRUCIATA_PASCOLO` (2010–2026) | **fatto**, provato |
| Basilicata | RSDI, WFS `aree_percorse_dal_fuoco:incendi_<anno>` (boschi e pascoli 2004–2025, IODL 2.0) | **fatto**, da provare dal server (503 dal workspace) |

> **Basilicata, scarico a pagine (07/12/2026)**: il WFS dei boschi del PPR (`ppr:beni_paesaggistici_art142_g`, 759
> feature, fino a 2,5 MB l'una, 68 milioni di vertici) in una sola risposta faceva uccidere il processo sul server («Killed»,
> server lento per qualche minuto). Ora `regioni.wfs_features_a_pagine` chiede 10 feature alla volta (`maxFeatures` +
> `startIndex`, accettati da GeoServer anche in WFS 1.0.0, pagina ripetuta fino a 4 volte se la RSDI chiude la connessione)
> e ogni geometria si semplifica di 0,000005° (~0,5 m: −3/4 dei vertici, area −0,004 % sui boschi veri).
> **Particella dal clic (08/12/2026)**: per alcuni riquadri il WFS dell'Agenzia risponde sempre «Richiesta non valida» a
> `COUNT=1000` (Forlì, foglio 137) e bene a `COUNT=100`: `_tutte` riprova con pagine da 100 e da 50 prima di dire «non risponde
> come dovrebbe».
> **SIN della Basilicata (08/12/2026)**: il workspace `sin` della RSDI è vuoto; `bas_sin` legge ora
> `sin_tito:sito_di_interesse_nazionale` (perimetro del SIN di Tito, senza le aree «svincolate»). Il SIN della Val Basento non è
> più nel WFS regionale: resta coperto dallo strato nazionale dell'ISPRA (`sin`), quando l'SDI dell'ISPRA torna a rispondere.
| Liguria | WFS annuali del geoportale (es. `M2563:L9976`, 2020) | raggiungibile, adattatore da fare |
| Puglia | nessun servizio aperto (dati dei Carabinieri forestali dalla Protezione civile su richiesta) | non disponibile |
| Sicilia | SIF del Corpo forestale, mappe previa convenzione | non disponibile |
| Calabria | nessun dataset regionale aperto trovato | non disponibile |
| Toscana | dal 2025 nel SIAN (accesso dei Comuni) | non disponibile |
| Piemonte | solo WMS, aree ≥ 10 ha | non scaricabile |

L'archivio `incendi_regionali` tiene **solo boschi e pascoli degli ultimi 15 anni** (effetto «esclude»: la parte coperta
si toglie dall'area utile); la nota dà le scadenze dei due vincoli. Fuori dalle regioni coperte: «non disponibile» con il
motivo, e resta EFFIS (ripiego, «segnala»: incendi ≥ ~30 ha dal 2016, senza distinguere il soprassuolo).

### Fasce, pendenza, letture

- **`fasce`** (proposta dell'agente C) negli esiti di `sin`, `siti_bonifica` e `cave_miniere`: `[{"m", "tipi": null,
  "quota", "distanza_m"}]` per 0 m (dentro), le distanze `fasce_m` del registro (100, 150, 300, 500) e quelle delle regole
  di `regole_idonee.toml` che usano lo strato (direttamente o con i `[ruoli]`), se il file c'è. Per le cave i poligoni
  vengono dai pixel delle carte ISPRA (finestra allargata, `rasterio.features.shapes`); entro `vicino_m` (500 m) l'esito
  è «vicino» con la distanza.
- **`pendenza_area_utile`** (decisione del 30/11, 21:31): soglia per lettura, **20 %** nella «norma» (`soglia_pct`) e
  **15 %** nella «prudente» (`soglia_pct_prudente`); `ctx["soglia_pendenza_pct"]`, se passato, vale per tutte e due. Un
  solo calcolo sul DTM dà le due parti ripide: campi principali e `_geom` = lettura «norma»; `letture` = {"norma":
  {"effetto", "soglia_pct", "esclusa_m2", "quota_esclusa"}, "prudente": {…}} e `_geom_prudente` per la «prudente»
  (proposta all'agente E: nell'area utile «prudente» usare `_geom_prudente` quando c'è). `pendenza_forte` resta come
  statistica (media, 90° percentile).
- **`siti_bonifica`** (decisione del 30/11, 21:31): effetto «segnala» e `idoneita = "da_verificare"` (non «idonea»: un
  sito potenzialmente inquinato non è necessariamente un'area da bonificare, va verificato con l'anagrafe regionale);
  «da_verificare» non è tra gli effetti ammessi da `registro()`, per questo è un campo a parte. `sin` resta «idonea».
- **`incendi_regionali`**: esclude in tutte e due le letture (confermato il 30/11, 21:31).
- **`effetto_prudente`**, `letture` (formato dell'agente A, con la parte esclusa in ciascuna lettura), `classi`,
  `idoneita`, `norma_url` aggiunti a ogni esito da `strati_rischi.letture()`.

### Valutazione (api, solo sqlite3 + shapely + pyproj + rasterio)

- **rischi**: `strati_rischi.valuta(terreno, ctx)` usa la valutazione generica `archivio.valuta_strato` (agente E) e
  aggiunge le note: classi trovate, valore legale, regioni coperte (`copertura_regionale`: fuori dalle regioni coperte
  l'esito è `non_disponibile` con il motivo, mai «nessuna»), anni e scadenze degli incendi, fasce.
- **suolo**: `strati_suolo.valuta` fa statistiche zonali sulle carte raster COG (finestra della particella, maschera del
  poligono, pixel col centro dentro; terreni più piccoli di un pixel: pixel toccati); `strati_suolo.quota_agricola(terreno,
  ctx)` dà all'agente C la quota agricola con le classi. È l'uso **rilevato**, non la zona urbanistica.
- **sole**: `sole.producibilita(terreno, ctx)` è l'oggetto `sole` del § 5 (kWh/kWp, MWh/anno alla potenza di riferimento,
  mesi, inclinazione e orientamento, perdite, anni, metodo, fonte, nota, terreno); `sole.valuta` dà gli esiti di pendenza
  ed esposizione; `sole.pendenza` (10/12/2026) quota, pendenza media e superficie per fasce. Riusa il server: quote con
  `servizio.terreno.quote_punti` (DTM regionali → HR-DTM-5m → Copernicus); producibilità **dal 10/12/2026 prima dallo
  storico giornaliero del comune** (`servizio.meteo.storico_giornaliero`, ERA5, ultimi 10 anni: `sole.da_era5`; ordine
  confermato da Paolo il 10/12 alle 08:13, scelta A, coerente con la decisione T5 della CER), poi, se
  manca, PVGIS con `servizio.pvgis.pvcalc` (copia su disco e ritmo; orizzonte lontano con `servizio.orizzonte.calcola`),
  poi la radiazione globale oraria del comune (`servizio.meteo.storico_orario`) × 0,87. Griglia di al più 2.500 punti (passo ≥ 5 m) in EPSG:3035;
  esposizione nord da NO a NE con pendenza > 5 %.

### Preparazione sul server (host, venv della fase 18 con pyogrio e rasterio)

```bash
cd fase18-fv-vincoli
python -m fv_vincoli scarica --gruppo rischi        # ~2,1 GB scaricati in /srv/lavoro/fv_vincoli_tmp, cancellati alla fine
python -m fv_vincoli scarica --gruppo suolo         # carta d'uso dalla fase 16 (o dal groupware) e carta del consumo, in COG
# una fonte sola (frane, alluvioni, iffi, vincolo, incendi, incendi_regionali, sin, bonifiche) o un id di strato:
python -m fv_vincoli.strati_rischi scarica --solo alluvioni --tieni
python -m fv_vincoli.strati_rischi costruisci --solo alluvioni
python -m fv_vincoli.strati_rischi scarica --solo incendi_regionali   # da rifare ogni anno (i vincoli scadono)
python -m fv_vincoli.strati_suolo scarica --consumo /percorso/carta_consumo_2025.tif     # se il nome non si trova da solo
```

Archivi in `/srv/energia/dati/fv_vincoli/`: `frane_pai_{p4,p3,p2,p1,aa}.sqlite`, `alluvioni_p{1,2,3}.sqlite`,
`iffi_frane.sqlite`, `vincolo_idrogeologico.sqlite`, `incendi_regionali.sqlite`, `incendi_effis.sqlite`, `sin.sqlite`,
`siti_bonifica.sqlite` e le carte `uso_suolo_ispra.tif`, `consumo_suolo_ispra.tif` con le schede `.json`. Tempi: la sola
lettura dello shapefile HPH (344 MB, 21 milioni di vertici) dura ~2,5 minuti nel workspace; i poligoni enormi si tagliano
su griglia prima di ripararli (`scaricatori.pezzi`) e i loro pezzi si semplificano a ~1 m; le frane si leggono con un
filtro per classe (una lettura del FileGDB per strato, memoria limitata a un blocco).

Da fare sul server al primo giro: verificare il nome della carta annuale del consumo di suolo nel groupware ISPRA
(il workspace riceve 404), cercare il servizio dei perimetri dei SIN (`--solo sin`, o file in
`/srv/lavoro/fv_vincoli_tmp/rischi/sin/`), provare la RSDI della Basilicata (incendi e vincolo idrogeologico) e i servizi
di Toscana e Veneto per il vincolo idrogeologico.

### Prove

`python -m pytest -q tests/test_rischi.py` (23 prove, senza rete): registro (effetti nelle due letture, classi PAI uniche,
norme aggiornate), frane da un FileGDB sintetico con classi spostate nel registro, alluvioni annidate (Rimini), vincolo
idrogeologico per regione (anche Sardegna WFS), ArcGIS vecchio con Esri JSON, EFFIS finto, incendi regionali (Sardegna e
FVG finti, Basilicata che non risponde, scadenze), SIN e siti contaminati con `fasce`, distanze dalle regole, carte raster
sintetiche con le classi ISPRA e le fasce delle cave, piano inclinato per pendenza ed esposizione (soglie 20 % e 15 %), area utile ridotta
dalla pendenza nell'analisi dell'agente E, PVGIS finto e ripieghi.
## Aree idonee

Stato al 30/11/2026, sera (agente C, ramo `claude/fv18-c-idonee`): applicate le decisioni di Paolo del 30/11 (21:16 e
21:31: classe «idonea_da_confermare», Natura 2000 e aree protette «non_idonea», siti potenzialmente inquinati «da
verificare»). Motore delle regole, regole nazionali e regionali, strati
delle infrastrutture da OpenStreetMap e prove pronti; archivi da costruire sul server. Quadro normativo completo, con i
link interi e la data di verifica: `ricerche/C_aree_idonee_normativa.md`.

| File | Che cosa fa |
|---|---|
| `fv_vincoli/idonee.py` | `classifica(esiti, ctx)` (§ 6 del contratto): regime, classe, criteri, procedura probabile, vincolo agricolo, note e fonti |
| `fv_vincoli/regole_idonee.toml` | regole: nazionali (art. 11-bis D.Lgs. 190/2024, art. 7, fasce di rispetto) e regionali (Emilia-Romagna, Piemonte, Lombardia, Sicilia, Liguria, Puglia, Sardegna, Toscana, Veneto, Lazio, Campania, Basilicata, Calabria), ognuna con articolo, testo, condizione, affidabilità, stato, fonte e data di verifica |
| `fv_vincoli/strati_infrastrutture.py` | strati `autostrade`, `strade_principali`, `ferrovie`, `zone_industriali`, `stabilimenti`, `aeroporti`, `discariche`, `servizio_idrico`, `stazioni_elettriche` da OpenStreetMap; `valuta()` con le `fasce` |
| `fv_vincoli/registro.toml` | i nove strati sopra (gruppo `idonee`, effetto `idonea` o `informa`, licenza ODbL 1.0) |
| `tests/test_idonee.py` | 24 prove con esiti e campioni OSM **sintetici** (`tests/campioni/`), senza rete |

### Il quadro in breve (30/11/2026)

- L'art. 20 del D.Lgs. 199/2021 è abrogato dal 22/11/2025: le aree idonee sono nell'**art. 11-bis del D.Lgs. 190/2024**
  (DL 175/2025, L. 4/2026; c. 4 modificato dalla L. 202/2026 dal 10/11/2026). Per il FV: tra l'altro siti FS e
  autostradali, sedimi aeroportuali, cave cessate, discariche chiuse, bonifiche, stabilimenti con le aree agricole entro
  350 m, **aree entro 300 m dalla rete autostradale**, aree a destinazione industriale/commerciale.
- **Zone agricole** (art. 11-bis c. 2, ex art. 5 DL 63/2024, legittimo per Corte cost. 127 e 156/2026): FV con moduli a
  terra solo nelle lett. a, c, d, e, f, l n. 1 e 2; non vale per le **CER** e per il PNRR; l'**agrivoltaico** con moduli
  elevati è sempre ammesso (asseverazione: ≥ 80 % della produzione lorda vendibile).
- Corte cost. 197/2026 (12/11/2026): illegittimo l'art. 11-quinquies (UNESCO) e in parte il potere sostitutivo; il resto
  dell'art. 11-bis è legittimo. DM aree idonee 21/06/2024: superato.
- Regimi: attività libera (FV a terra < 5 MW in zone produttive, discariche, cave; agrivoltaico < 5 MW), PAS (fino a 1 MW;
  < 12 MW in area idonea), AU (da 1 MW). Allegati A e B senza VIA (art. 13), resta la VINCA.
- CER: incentivi per impianti ≤ 1 MW sotto la stessa cabina primaria, fino al 31/12/2027 (DM 414/2023); il limite di 1 MW
  non vale per la deroga agricola.

### Come classifica (prudenza)

- `classe` (decisioni V4 e V5 del 30/11/2026):
  - **idonea** solo se un criterio di affidabilità «alta», da una norma vigente, è pieno (terreno **interamente**
    nell'area, art. 11-quater c. 3) **su dati di fonte ufficiale** (oggi: perimetri dei SIN del MASE/ISPRA, strato `sin`;
    domani la cartografia regionale delle aree idonee), senza aree non idonee, verifiche aperte o dati mancanti;
  - **idonea_da_confermare** se il criterio è pieno e la norma vigente, ma la fonte **non è ufficiale** (OpenStreetMap:
    autostrade, zone produttive, stabilimenti, FS, aeroporti, discariche, servizio idrico, cabine; elenco `[fonti]
    non_ufficiali` nelle regole, più ogni strato che cita OpenStreetMap, ODbL o TZ-SAM o non dichiara la fonte) oppure
    dipende da **destinazione urbanistica o titolarità** (affidabilità «media»: FS, aeroporti, cave cessate, discariche
    chiuse, zone produttive, aree idonee regionali). Testo per pagina e relazione (`dichiarazione`): «Il terreno risulta
    in area idonea (art. 11-bis c. 1 lett. …) secondo <fonte>: da confermare con il certificato di destinazione
    urbanistica o con la cartografia ufficiale», seguito dagli effetti **al condizionale** (`effetti`: PAS fino a 12 MW,
    parere paesaggistico non vincolante, verifica di VIA solo oltre 12 MW, FV a terra in zona agricola per le lettere del
    c. 2). La procedura indicata resta quella ordinaria, con la PAS al condizionale nelle note;
  - **da_verificare** per dati mancanti (archivio `non_disponibile`, Natura 2000 o aree protette non controllate, beni
    tutelati non controllati per le regole regionali) o norma incerta (leggi regionali impugnate, non pubblicate o lette
    solo su fonte secondaria; UNESCO; Sardegna), per un terreno solo in parte nell'area e per i **siti potenzialmente
    inquinati** (strato `siti_bonifica` dell'agente B, anagrafi regionali: «un sito potenzialmente inquinato non è
    necessariamente un'area da bonificare»; un'anagrafe non disponibile non blocca, va nelle avvertenze; dentro un SIN
    ufficiale vale il SIN, che resta **idonea**);
  - **non_idonea** per Natura 2000 e aree protette, anche solo in parte e anche se il terreno è in un'area idonea per
    legge (lo dicono i motivi): scelta prudente del progetto (decisioni del 24/11 e del 30/11/2026, V5); la legge statale
    non elenca più aree non idonee e la non idoneità non è un divieto (Corte cost. 156/2026);
  - **ordinaria** quando nessuna regola si applica e tutti i dati ci sono.
- **Prevalenza** (`idonee.CLASSI`): non_idonea > da_verificare > idonea_da_confermare > idonea > ordinaria. Vale per i
  segnali che **limitano**: un'area non idonea vince su tutto, una verifica aperta o un dato mancante vince su qualunque
  idoneità. I criteri di area idonea sono invece **alternativi** (art. 11-bis c. 1: basta una lettera): fra loro conta
  il più solido, quindi un criterio certo dà «idonea» anche se un altro è solo da confermare, e un criterio da
  confermare dà «idonea_da_confermare» anche se un altro è solo parziale. Ogni criterio ha `livello` (`certa`,
  `da_confermare`, `dubbia`), `fonte_dati` e `fonte_ufficiale`.
- **SIN idonei** è un parametro dell'utente (richiesta di Paolo del 30/11, 21:38): `ctx["sin_idonei"]`, predefinito
  `True`. Con `False` la regola dei SIN (art. 11-bis c. 1 lett. b; nel TOML le regole con `parametro = "sin_idonei"`,
  oggi solo `naz_b_bonifiche`) non rende il terreno «idonea»: se il terreno tocca un SIN il criterio compare tra le
  `informazioni` con la nota «esclusa per scelta dell'utente» (`esclusa_utente: true`). Le aree idonee regionali entro
  100 m dai siti di bonifica (Emilia-Romagna, Piemonte) restano: sono altre norme.
- L'idoneità **non dipende dalla lettura** «norma»/«prudente» scelta dall'utente: `effetto_prudente` e `letture` degli
  esiti e `ctx["lettura"]` sono ignorati; delle `fasce` si usa `tutto` quando c'è (altrimenti `quota` ≥ 0,999).
- Uno strato che non esiste proprio nell'analisi (non nel registro) non blocca: finisce nelle `avvertenze`.
- Le aree idonee **regionali** non valgono entro 500 m dai beni tutelati (art. 11-bis c. 4 lett. m) e non aprono al FV a
  terra in zona agricola.
- `agricolo.fv_a_terra`: `ammesso` (nessuna zona agricola negli strati), `ammesso_eccezione` (lett. del c. 2 piena e
  certa), `ammesso_cer`, `ammesso_eccezione_da_confermare` (lett. del c. 2 piena ma da confermare: nota al condizionale), `vietato`, `da_verificare`, `non_pertinente` (agrivoltaico). La zona agricola viene dall'uso del
  suolo (strato `uso_suolo_agricolo` dell'agente B): la classificazione urbanistica va letta nel CDU.
- `procedura` (impianto nuovo): `attività libera`, `PAS`, `AU`, `AU statale` o `non ammesso a terra`, con
  `procedura_dettaglio` (riferimento all'allegato, VIA indicativa, note). Sempre «indicativa».
- `regime`: `cer` con la casella CER e potenza < 1 MWp (`in_evidenza: true`), `aree_idonee` se la classe è idonea,
  altrimenti `ordinario`.
- La regione si prende da `ctx["regione"]` o dalle prime tre cifre del codice ISTAT del comune (`ctx["comune_istat"]`).

Risposta (oltre ai campi del § 6): `classe_testo`, `dichiarazione` e `effetti` (per «idonea» al presente, per
«idonea_da_confermare» al condizionale, con `condizionale: true`), `procedura_dettaglio`, `motivi`, `regione`, `informazioni` (regole «informa» che
valgono: fasce di rispetto, SAU, colture certificate, CER…), `avvertenze`, `fonti` (testo e link), `in_evidenza`,
`versione_regole`. Ogni criterio ha `id`, `codice`, `testo`, `tipo`, `soddisfatto` (true, false o null se parziale o
ignoto), `copertura` (`intera`, `parziale`, `nessuna`, `ignota`, `non_valutata`, `esclusa`), `misura`, `affidabilita`,
`stato`, `eccezione_agricola`, `fonte`, `verificata`, `nota`, `livello`, `fonte_dati`, `fonte_ufficiale`.

### Strati delle infrastrutture (OpenStreetMap, ODbL)

Ogni esito ha, oltre al formato del § 4, `fasce`: per ogni distanza e tipo di elemento usati dalle regole (300 m dalle
autostrade, 60 m di fascia stradale, 350 m da stabilimenti e zone produttive, 150 m dalle superstrade, 30 m dai binari,
500/300/50 m dalle cabine, 5 km dagli aeroporti) la quota del terreno coperta e la distanza minima. Così le regole sanno
se il terreno è **tutto** entro la distanza. Le coppie (distanza, tipi) si leggono da `regole_idonee.toml`.

Sull'host, venv della fase 18 con `shapely`, `pyproj` e `osmium` (pyosmium ≥ 4):

```bash
cd ~/energia/fase18-fv-vincoli
# estratto Geofabrik Italia (~2 GB) scaricato in /srv/lavoro/fv_vincoli_tmp, filtrato e cancellato alla fine
.venv/bin/python -m fv_vincoli scarica --modulo strati_infrastrutture
# oppure da un estratto già presente
FV_VINCOLI_PBF=/percorso/italy-latest.osm.pbf .venv/bin/python -m fv_vincoli costruisci --modulo strati_infrastrutture
# riquadro di prova da Overpass (ovp.dresel.systems)
.venv/bin/python -m fv_vincoli.strati_infrastrutture overpass --bbox 12.50 44.00 12.58 44.05 --dest /tmp/prova
```

Scrive `/srv/energia/dati/fv_vincoli/<id>.sqlite` (formato § 2) e `LEGGIMI_ODbL_infrastrutture.txt`: banca dati derivata
da OpenStreetMap, da citare «© contributori OpenStreetMap (ODbL 1.0)» e ridistribuire con la stessa licenza. Prova del
30/11/2026 su un riquadro vero di Rimini (Overpass, dati del 29/11/2026): 56 tratti dell'A14 e svincoli, 59 zone
produttive, 12 elementi ferroviari, 3 cabine; un terreno a 150 m dall'A14 risulta interamente entro 300 m. L'estratto
di tutta Italia non è ancora stato elaborato (da fare sul server).

### Prove

```bash
python -m pytest -q tests/test_idonee.py   # 24 prove, solo dati sintetici: casi del contratto (fascia autostradale
                                           # < 1 MW con CER, agricolo senza eccezioni, Natura 2000, dato mancante,
                                           # regola regionale dell'Emilia-Romagna), idonea da confermare, siti
                                           # potenzialmente inquinati, prevalenze, letture, Sicilia, Sardegna, procedure,
                                           # strati da Overpass JSON e da OSM XML con pyosmium
```

### Da confermare

- Testi primari delle leggi di Liguria, Abruzzo, Sicilia, Puglia (quando pubblicata), Toscana (approvata il 25/11/2026);
  nel frattempo le loro regole sono `incerta`.
- Sorte dell'art. 11-quinquies dopo la Corte cost. 197/2026 e la L. 202/2026.
- Soglie di VIA per le aree idonee (all. II e II-bis D.Lgs. 152/2006): esito sempre indicativo.
- Finestra del contributo PNRR per le CER (Facility CACER) per i progetti nuovi.
- Allineamento con l'agente A: nel suo registro `natura2000` ha `effetto = "condiziona"` in entrambe le letture, mentre la
  decisione V5 del 30/11 dice che Natura 2000 **esclude** come i parchi. Qui (idoneità) entrambi sono già «non_idonea»;
  l'effetto sull'area utile va corretto nel registro dell'agente A.
- Nuovo valore `agricolo.fv_a_terra = "ammesso_eccezione_da_confermare"` e nuova classe `idonea_da_confermare`: il
  giudizio dell'agente E (`analisi.py`) va controllato perché li tratti come condizioni, non come via libera.
## Impianti esistenti e cumulo

Stato al 30/11/2026, 21:40 (agente D, ramo `claude/fv18-d-cumulo`), con le decisioni di Paolo delle 20:00 e delle 21:16:
costruttori dei due archivi, calcolo del cumulo per fasce, strato per la mappa, distanza dalla cabina primaria,
Econnextion e prove pronti; archivi da costruire sul server. Ricerca, fonti, licenze e confronti:
`ricerche/D_impianti_cumulo.md`.

> **Correzione al § 7 del contratto**: TZ-SAM è **CC BY-NC 4.0** (non commerciale), non CC BY 4.0 (record Zenodo
> 10.5281/zenodo.11368204 e condizioni d'uso di TransitionZero). Per questo OSM e TZ-SAM stanno in due archivi separati e
> non si uniscono mai in un file; non c'è un «radar» come quello del post ma un calcolo per fasce scelte dall'utente.

| File | Che cosa fa |
|---|---|
| `fv_vincoli/impianti_fv.py` | scarica l'estratto OSM Italia (e, a richiesta, TZ-SAM da Zenodo); costruisce `impianti_fv_osm.sqlite` e `impianti_fv_tzsam.sqlite` (formato § 2); `doppioni()` per l'unione al volo; calibrazione MWp/ha; confronto per provincia con Terna (CSV interno) |
| `fv_vincoli/cumulo.py` | `cumulo(terreno, ctx, fasce_km=[1,3,5,10,20])`, `strato_mappa(...)`, `distanza_cabina(terreno, cabine)`, `radar(...)` (compatibilità § 7), `valuta(...)` (esito § 4) |
| `fv_vincoli/econnextion.py` | progetti FV in iter di connessione per comune (Terna Econnextion) → `econnextion.sqlite`, **solo sul server** |
| `fv_vincoli/registro.toml` | strati `impianti_fv_osm` (ODbL), `impianti_fv_tzsam` (CC BY-NC 4.0), `econnextion` (non mostrabile) |
| `tests/test_cumulo.py` | 22 prove con campioni sintetici (unione, fasce, unione al volo, epoca da TZ-SAM, strato in mappa, cabina, IPC, 30.000 impianti < 2 s, Econnextion) |

### I due archivi

- **`impianti_fv_osm.sqlite`** – OpenStreetMap (aree `power=plant` + `plant:source=solar`, aree `power=generator` +
  `generator:source=solar`), ODbL 1.0, «© OpenStreetMap contributors»; a richiesta (`--ispra-cambi`) i poligoni della carta
  ISPRA dei cambiamenti passati alla classe 125 «fotovoltaico a terra» (CC BY 4.0, gli impianti dell'ultimo anno).
- **`impianti_fv_tzsam.sqlite`** – TransitionZero Solar Asset Mapper, CC BY-NC 4.0; nella tabella `info` attribuzione,
  edizione, `modifiche` (ritaglio Italia, erosione di 10 m, comune ISTAT, potenza ristimata, impianti già in OSM esclusi dai
  conteggi) e `nota` («include dati TZ-SAM, CC BY-NC 4.0»). Su Zenodo c'è solo il rilascio Q1 2024; i rilasci trimestrali
  più recenti si scaricano dal modulo di TransitionZero e si passano a `costruisci-tzsam`.
- In entrambi: generatori dentro un recinto scartati, gli altri raggruppati (chiusura di 10 m); poligoni sovrapposti per
  ≥ 30 % del più piccolo uniti; **solo impianti a terra**: ≥ **2.000 m²** (≈ 0,1 MWp; sotto ci sono quasi solo tetti e
  pensiline), niente aree OSM con `location=roof|rooftop`, `generator:place=roof`, `building=*` o coperte per più di metà da
  edifici OSM; poligoni TZ-SAM erosi di 10 m (alone Sentinel-2: in Puglia sono in mediana 1,28 volte il recinto OSM, dopo
  l'erosione 1,01).
- **Potenza stimata** = superficie × densità per epoca: **0,45 MWp/ha** entro il 2017, **0,65** dal 2018, **0,50** se
  l'anno non si sa (in OSM l'anno e la potenza ci sono quasi mai). In `attributi`: `area_m2`, `mwp_stimati`,
  `densita_mwp_ha`, `mwp_osm`, `mwp_tzsam` (capacità TZ-SAM originale), `anno` e `anno_fonte`, `fonti`, `rif`,
  `comune_istat`, `comune`, `prov`, `regione`, `lon`, `lat`. Un impianto = una riga (i poligoni non si spezzano).
- **Epoca da TZ-SAM** (02/12/2026, ricerca `ricerche/D_brindisi_densita.md`): nell'unione al volo un impianto OSM senza
  anno prende l'anno più vecchio dei poligoni TZ-SAM che lo ricoprono (`impianti_fv.epoca_da_tzsam`, stesso criterio dei
  doppioni; 2017 = già visibile nelle prime immagini) e la potenza si ricalcola con quella densità (di solito 0,45 invece
  di 0,50). I valori di densità non cambiano (decisione di Paolo, 02/12/2026). Effetto: Brindisi da 0,95 a 0,86 della potenza Terna, Lecce da 0,71 a 0,65,
  Puglia da 2.646 a 2.462 MWp contro ~2.490 MW a terra del GSE (61 % di 4.082 MW, rapporto statistico 2025).

### Cumulo per fasce (`cumulo.cumulo`)

- Fasce scelte dall'utente (cumulative, distanza minima dal **bordo del terreno**, da 0,1 a 50 km; predefinite 1, 3, 5,
  10, 20). Per ogni fascia: `osm`, `tzsam_solo` e `totale`, ciascuno con numero, ettari e MWp stimati; nel totale anche la
  quota della superficie della fascia coperta da impianti.
- **Unione al volo** (`impianti_fv.doppioni`): un impianto TZ-SAM è un doppione se si sovrappone a un impianto OSM per
  ≥ 30 % dell'area del più piccolo, o se gli impianti OSM ne coprono ≥ 30 %; conta una volta con area OSM. Se l'impianto
  OSM non ha l'anno, prende l'epoca da TZ-SAM (`anno_fonte = "tzsam"` nell'elenco) e la potenza si ricalcola; in quel caso
  i numeri usano dati TZ-SAM e compaiono licenza e nota NC anche senza impianti «solo TZ-SAM». Lo stesso fa il ripiego
  `intorno.cumulo_fasce` (senza il modulo `cumulo`; campo `osm_epoca_tzsam`, prova `test_cumulo_ripiego_epoca_da_tzsam`).
  Decisione di Paolo, 02/12/2026: epoca da TZ-SAM confermata, densità 0,45 / 0,65 / 0,50 senza valori speciali per
  Brindisi, correzione anche nel ripiego.
- `licenza` dei numeri («ODbL 1.0 …» e, se ci sono numeri TZ-SAM, «+ CC BY-NC 4.0 …») e `nota` «include dati TZ-SAM,
  CC BY-NC 4.0 (solo uso non commerciale)» quando ci sono; `fonti` con attribuzione, edizione e modifiche.
- Elenco dei più vicini (al più 300, con `fonte`), indici (area di studio, quota coperta, MWp/km², superficie e MWp
  medi, impianti sovrapposti al terreno) e **IPC indicativo** del Criterio A pugliese (D.G.R. 2122/2012 e D.D. 162/2014:
  IPC = 100·S_IT/AVA, R_AVA = 6·√(S_i/π), soglia 3; senza togliere le aree non idonee e senza gli impianti solo
  autorizzati, quindi è un valore minimo; `applicabile` solo in Puglia).
- `progetti_iter` (se c'è `econnextion.sqlite`): comuni toccati dalla fascia più ampia con la quota di superficie dentro,
  MW per stato dell'iter ripartiti per quella quota (totali lordi per stato, senza pesi: decisione di Paolo, 02/12/2026,
  D1). Solo numeri: nessuna riga del file Terna.
- `cabina_primaria`: se `ctx["cabine"]` c'è, la più vicina con `distanza_m` (vedi sotto).
- Tempo: 0,02–0,09 s a 30 km in Puglia e nel Viterbese; prova con 30.000 impianti sintetici < 2 s.

`radar(terreno, ctx, raggio_km)` resta per compatibilità col § 7: è `cumulo` con le fasce 1, 3, 5, 10, 20, 30 fino al
raggio.

### Strato in mappa (`cumulo.strato_mappa`)

`{"osm": FeatureCollection, "tzsam": FeatureCollection, "fasce_km": [...]}` degli impianti dentro la fascia più ampia,
**separati per fonte**, ciascuno con `licenza`, `attribuzione`, `edizione`; quello TZ-SAM con `nota` (NC) e `modifiche`,
come chiedono le condizioni d'uso, e solo gli impianti che non sono già in OSM. Proprietà: id, nome, distanza, superficie,
MWp stimati, anno, fonte. La rotta generica `/strati` non aggiunge la nota NC: per TZ-SAM usare questa funzione.

### Distanza dalla cabina primaria (`cumulo.distanza_cabina`)

`distanza_cabina(terreno, cabine)` accetta un elenco qualsiasi di cabine (`[{"lon", "lat", "nome"?, "codice"?, …}]`) e
restituisce la più vicina con tutti i suoi campi e `distanza_m` (dal bordo del terreno, EPSG:3035). Le cabine le legge
l'agente E (`servizio/rete.py` e raccordo delle cabine) e le passa in `ctx["cabine"]` o direttamente.

### Comandi sul server

```sh
cd fase18-fv-vincoli                                        # venv della fase 18 (pyosmium, shapely, pyproj, pyogrio, httpx)
python -m fv_vincoli.impianti_fv scarica --cartella /srv/lavoro/fv_vincoli_tmp            # ~2 GB, Geofabrik
python -m fv_vincoli.impianti_fv costruisci --osm /srv/lavoro/fv_vincoli_tmp/italy-latest.osm.pbf \
        --uscita /srv/energia/dati/fv_vincoli/impianti_fv_osm.sqlite                      # ~15 minuti
python -m fv_vincoli.impianti_fv costruisci-tzsam --tzsam <cartella>/<rilascio>_analysis_polygons.gpkg \
        --edizione "Q1 2026" --uscita /srv/energia/dati/fv_vincoli/impianti_fv_tzsam.sqlite  # ~10 s
python -m fv_vincoli.econnextion --uscita /srv/energia/dati/fv_vincoli/econnextion.sqlite  # ~5 s, solo server
python -m fv_vincoli.impianti_fv province --dati /srv/energia/dati/fv_vincoli --anno 2025 \
        --csv /srv/lavoro/fv_vincoli_tmp/province_fv.csv                                   # controllo interno
rm -f /srv/lavoro/fv_vincoli_tmp/italy-latest.osm.pbf
```

Senza il rilascio recente, `scarica --tzsam-zenodo` prende quello di Zenodo (Q1 2024). Con la carta dei cambiamenti ISPRA
già scaricata dalla fase 16 si aggiunge a `costruisci` `--ispra-cambi <raw>/carte/consumo_suolo_2024-2025.tif
--periodo-ispra 2024-2025` (serve rasterio). Aggiornamento consigliato: OSM ed Econnextion una volta al mese, TZ-SAM a ogni
rilascio trimestrale, ISPRA a ogni edizione.

## Altri impianti da fonti rinnovabili – Global Energy Monitor (06/12/2026)

File dei tracker ricevuti da GEM il 06/12/2026 (richiesta del 04/12 col modulo del sito; piano nella valutazione di Rebase
Grid, `documenti/REBASE_GRID_VALUTAZIONE_2026-12-02.md`, passo 3). Paolo, 06/12: «preparazione completa, anche idro bio e
geo energie»; pronto sul ramo `claude/2026-12-06-gem`, **non pubblicato**.

| File | Che cosa fa |
|---|---|
| `fv_vincoli/gem.py` | legge i tracker (zip o cartella di `.xlsx`), tiene le righe dell'Italia, segna le posizioni segnaposto, aggiunge il comune ISTAT e scrive `gem_impianti.sqlite` e `gem_fv_tz.sqlite`; `intorno(...)` (numeri per fascia e i più vicini), `progetti_fv(...)` (per la concorrenza), `valuta(...)` (esito § 4), `strato_mappa(...)` (punti per la mappa) |
| `fv_vincoli/concorrenza.py` | GEM è la quarta fonte dei progetti FV in iter (colonna `gem` di ogni fascia, candidato nel massimo per comune) |
| `fv_vincoli/registro.toml` | strato `gem_impianti` (gruppo «cumulo», effetto «informa», CC BY 4.0, mostrabile) |
| `tests/test_gem.py` | 6 prove su tracker sintetici scritti al volo (zip, segnaposto, TZ ID, binazionale, fasce, concorrenza, mappa) |

**Tracker usati** (cinque; il nucleare dello zip non serve: in Italia solo centrali dismesse o annullate): Global Wind Power
Tracker (febbraio 2026; fogli «Data» e «Below Threshold»), Global Solar Power Tracker (febbraio 2026; «Utility-Scale
(1 MW+)»), Global Hydropower Tracker (marzo 2026; «Data» e «Below Threshold», per gli impianti binazionali la potenza della
parte italiana), Global Bioenergy Power Tracker (settembre 2026), Geothermal Power Tracker (marzo 2026). I file si trovano
per nome (`*wind*power*tracker*.xlsx` …), quindi le edizioni nuove si leggono senza cambiare il codice; l'edizione viene dal
foglio «About».

**Licenze**: tutto **CC BY 4.0** («Global Energy Monitor, <tracker>, <edizione>»), tranne le righe del solare con «TZ ID»
nella colonna «Other IDs (unit/phase)» (dati del Solar Asset Mapper di TransitionZero, **CC BY-NC 4.0**): stanno in
`gem_fv_tz.sqlite`, archivio separato come TZ-SAM (decisione del 30/11). Oggi sono 34 impianti FV in esercizio, già contati
da OSM e TZ-SAM: **fuori dai numeri** e fuori dal registro.

**Posizioni**: GEM dichiara «exact» o «approximate»; EuGEnio segna **«segnaposto»** le posizioni approssimate su cui
cadono progetti diversi dello stesso tracker (centro del comune o della provincia; le fasi dello stesso progetto non
contano). Si scartano da distanze, conteggi e mappa (piano del 02/12) e la risposta dice quante erano nel cerchio. Con i
file del 06/12: 1.094 segnaposto, quasi tutti FV in esercizio (1.048); eolico 43, geotermia 3.

**Cosa entra nell'analisi** (distanza dal **bordo del terreno**, fasce dell'utente):
- `esito["impianti_fer"]` = `gem.intorno`: per fascia eolico in esercizio, in progetto (annunciato, pre-costruzione,
  costruzione; di cui in mare) e «altri» (sospeso, fermo); idroelettrico, bioenergia, geotermia in esercizio e in
  progetto; FV in progetto da 20 MW in su per stato. Numero = **progetti** (le fasi o unità dello stesso progetto si
  contano una volta, per `GEM location ID`), MW = somma delle righe. Più i 15 più vicini (fasi unite), `segnaposto_esclusi`,
  `fonti`, `metodo`. Annullati e dismessi: nell'archivio, fuori dai numeri.
- **FV di GEM**: quello in esercizio **non** si usa (lo misurano meglio OSM e TZ-SAM, con i poligoni); i progetti da
  20 MW in su (soglia di GEM per i progetti) entrano nella **concorrenza sulla rete**: colonna `gem` di ogni fascia
  (numero e MW per stato, per distanza) e candidato «gem» nel **massimo per comune** (comune ISTAT del punto, quota del
  comune nella fascia, come le altre fonti). Senza i confini dei comuni (niente Econnextion né VIA sul server) la stima
  della fascia è la somma dei progetti GEM per distanza.
- Esito dello strato `gem_impianti` (gruppo «cumulo», «informa»): «interferenza» se un impianto è sul terreno, «vicino»
  entro 3 km, con i 10 più vicini e la riga riassuntiva; una riga anche nella risposta «Cosa c'è intorno?».
- Rotta `POST /api/fv-vincoli/impianti-gem` (`{"terreno", "fasce_km"}`): i punti usati nei numeri nel cerchio della fascia
  più lontana, con fonte, stato, MW, distanza, licenza e attribuzione; nella pagina uno strato a cerchi colorati per fonte
  (bordo scuro se in progetto). La rotta generica `/strati` non lo disegna (la pagina disegna aree e linee).
- Relazione PDF: tabella per fascia e i 10 più vicini sotto il cumulo FV, colonna «GEM» nella concorrenza; CSV dei numeri
  con la sezione «Altri impianti da fonti rinnovabili per fascia».

Numeri dei file del 06/12 (Italia): `gem_impianti` 1.895 righe (eolico 434, FV 1.252, idroelettrico 150, bioenergia 27,
geotermia 32), `gem_fv_tz` 34. Eolico in esercizio 10,4 GW; idroelettrico 17,4 GW; geotermia 0,83 GW; bioenergia 0,78 GW.
Prove sui dati veri: Troia (FG) 26 parchi eolici entro 20 km (590 MW) e 2 in progetto; Larderello 24 centrali geotermiche
(715 MW); Brindisi un progetto FV da 90 MW in pre-costruzione a 8,6 km (comune 074016).

### Comandi sul server (host, venv della fase 18 con `openpyxl`)

```sh
mkdir -p /srv/lavoro/fv_vincoli_tmp/gem                       # lo zip di GEM si copia qui a mano (nessuno scaricamento automatico)
cd ~/energia/fase18-fv-vincoli && .venv/bin/pip install "openpyxl>=3.1"
.venv/bin/python -m fv_vincoli.gem costruisci --sorgente /srv/lavoro/fv_vincoli_tmp/gem/gem-data.zip \
        --dati /srv/energia/dati/fv_vincoli                    # ~20 s
# oppure: python -m fv_vincoli costruisci --modulo gem --dest /srv/energia/dati/fv_vincoli  (zip o xlsx in $FV_VINCOLI_TMP/gem/)
```

Aggiornamento: a ogni nuova edizione dei tracker (GEM le annuncia; il file si richiede di nuovo col modulo), rilanciare il
comando; i nomi dei file nuovi si riconoscono da soli.

## Tappa 2 – paesaggio e beni culturali ad uso interno, alluvioni e IFFI in CC BY-SA

01/12/2026, ramo `claude/fv18-tappa-t2`. Procedura per il server (passi W1–W14): [`AGGIORNAMENTO_2026-12-04.md`](../AGGIORNAMENTO_2026-12-04.md) (parte B, gruppo B2).
Nota sui comandi qui sopra: `--bbox`, `--zona` e `--strati` li conosce solo `python -m fv_vincoli.strati_ambiente`, non il
comando comune `python -m fv_vincoli`.

- **Memoria nello scarico a pagine (06/12/2026)**: sul server W10 è stato fermato dal sistema («Killed») sui boschi della
  Basilicata, che hanno un elemento da 130 MB: ogni pagina si leggeva con `json.loads` solo per contarne gli elementi.
  Ora il numero viene da `numberReturned`, che GeoServer scrive in fondo alla risposta (`_numero_elementi`), e la pagina
  si salva così com'è; il JSON si legge solo se quel campo manca. Prova: `test_ambiente.py::test_pagine_contate_senza_leggere_il_json`.
  Lo scarico a tessere (viste del SITAP senza chiave primaria) legge ancora ogni tessera, perché toglie i doppioni per `id`.
- **W11**: per alluvioni e IFFI è già `scarica` a costruire gli archivi; il `costruisci` dopo risponde «nessun file nella
  cartella temporanea: usare scarica», ed è normale.

- **Servizi dal workspace (01/12)**: in mattinata SITAP, EEA, `cultura.gov.it` e Vincoli in Rete chiudevano la
  connessione; più tardi il **SITAP ha risposto**. `verifica` sul GetCapabilities vero (271 strati): **tutti i 121 nomi
  usati dai moduli ci sono** (nessuna correzione). Archivi ritagliati costruiti nel workspace (fuori dal repository) per
  la **Murgia** (paesaggio_136 76 pezzi, boschi 155, archeo 82, umide 4, beni vincolati 267, schedati 380, aree
  archeologiche 33, UNESCO 9, parchi dal ripiego SITAP 12) e per **Rimini** (136: 96, boschi 1.058, usi civici 28, beni
  vincolati 234, schedati 828, aree archeologiche 8, parchi 8): scarico ~10 minuti per zona (i parchi del ripiego si
  leggono per tutta Italia a tessere, ~7 min). Analisi vera su un terreno a Irsina (tutto il comune è vincolato art. 136):
  «interferenza» al 100 %, «da verificare» in lettura norma e «non fattibile» in lettura prudente, area utile non
  disegnata, retino dentro il terreno. **Non raggiunti**: EEA (Natura 2000, NatDA: connessione chiusa) e Geoportale del
  MASE (IBA, Ramsar, Natura 2000 di ripiego: GetCapabilities sì, GetFeature «ExceptionReport» e poi 403 dell'Akamai;
  blocco esplicito, non aggirato): da fare sul server.
- **`verifica`** (`python -m fv_vincoli.strati_ambiente verifica --gruppo …`): legge i GetCapabilities del SITAP e del
  MASE (`strati_ambiente.nomi_capabilities`, uno per servizio, pausa di 2 s), per ogni `layer` delle fonti dice «ok»,
  «corretto» (stesso nome con altre maiuscole o un solo nome con somiglianza ≥ 0,92) o «da decidere» (con i candidati).
  Le correzioni sicure vanno in `<lavoro>/correzioni_nomi.json` (`{"correzioni": {vecchio: nuovo}}`), che `scarica_fonti`
  e `costruisci_fonti` applicano da sole (`leggi_correzioni`, `corretta`); quelle «da decidere» si aggiungono a mano.
- **`--zona murgia|rimini`** (`strati_ambiente.ZONE`): riquadri di ~20 km per gli archivi di prova ritagliati. Vanno in una
  cartella di prova (`--dest`), mai in quella dell'api: fuori dal riquadro direbbero «nessun vincolo».
- **`fv_vincoli/avvisi.py`** (senza rete e senza GDAL, lo usa anche l'api):
  - `arricchisci(esiti, regione)`: negli esiti di paesaggio e beni culturali `avviso` («cartografia ricognitiva, non
    certificativa; per il vincolo vero: visualizzatore del MiC / geoportale regionale») e `collegamenti` (SITAP, Vincoli
    in Rete, geoportale di Emilia-Romagna, Puglia, Basilicata); negli usi civici la nota «da chiedere al Comune» (e
    `da_chiedere = "Comune"`) se l'archivio manca o se la Regione ha solo i punti indicativi del SITAP (perimetri solo in
    Campania, FVG, Lazio, Calabria, Umbria, Veneto);
  - `note_gruppi(esiti, regione)` → `note_gruppi` della risposta (pagina e PDF);
  - `licenze(esiti, strati, cumulo)` → `licenze` della risposta: `relazione` e `numeri` = «CC BY-SA 4.0» se è stato
    letto (esito diverso da «non_disponibile», anche «nessuna») almeno uno strato CC BY-SA (alluvioni, IFFI), altrimenti
    «CC BY 4.0»; `area_utile` sempre «CC BY 4.0» (decisione di Paolo); `strati_sa`, `nc` (TZ-SAM), `testo`, `url`;
  - `solo_elaborazioni(risposta, terreno)`: toglie ogni geometria GeoJSON fuori dalle chiavi `terreno`, `utilizzabile`,
    `esclusa`, `geometria`, `esclusa_geometria` o fuori dal terreno; la chiamano `analisi.analizza` e la rotta (`esegui`).
- **Relazione PDF** (`fv_vincoli_relazione.py`): `Documento.licenza` = `licenze.relazione` (con CC BY-SA cambiano anche i
  testi di licenza e il piè di pagina di `report.py`), avvertenza con il testo della licenza, fonte «Elaborazione:
  EuGEnio» con la licenza giusta (e la parte NC del cumulo), nota ricognitiva sotto le tabelle di paesaggio e beni
  culturali con gli indirizzi interi.
- **Pagina** (`fv_vincoli.js`): nota ricognitiva con i collegamenti sotto i gruppi, «Licenza dei risultati» in «Fonti e
  licenze» (aperto da sé con CC BY-SA), CSV con «Licenza di questo file: CC BY-SA 4.0 …»; GeoJSON dell'area utile CC BY 4.0.

Prove: `tests/test_tappa2.py` (11: capabilities, correzioni applicate, zone e riga di comando, solo elaborazioni nelle due
letture con i vertici degli strati chiusi cercati in tutta la risposta, guardia, CC BY-SA, registro, note);
`fase4-server/tests/test_fv_vincoli_tappa2.py` (5: rotta /analisi nelle due letture, /strati 403, /info, PDF con la mappa
spiata, CC BY-SA e note, relazione senza SA, geometria aggiunta per errore tolta dalla rotta); prova del browser
aggiornata (licenza, note, CSV).

## Emilia-Romagna (tappa 3a)

Tappa 3a, 01/12/2026 (ramo `claude/fv18-tappa-t3a`): adattatori dell'Emilia-Romagna con le fonti trovate il 30/11
(`ricerche/ER_1_*.md`, `ER_2_*.md`, `ER_3_*.md`). Moduli **`fv_vincoli/regioni/emilia_romagna.py`** e
**`fv_vincoli/regioni/er_dbtr.py`** (DBTR dal vivo), con la convenzione della tappa 3 definita dalla tappa 3b
(`regioni/__init__.py`, copiato tale e quale, come la riga in fondo ad `analisi.esiti_strati` e i nomi di modulo con il
punto in `fv_vincoli.modulo`). 45 strati nel registro sotto «tappa 3a: Emilia-Romagna», più 5 aggiunti il 02/12/2026 in
fondo al registro (`er_tutele_ptpr_sistemi`, `er_tutele_ptpr_29`, D15; `er_fasce_pai_var_a/b/c`, variante PAI 2025), tutti
`regione = copertura = "Emilia-Romagna"`, `modulo = "regioni.emilia_romagna"`, id con il prefisso `er_`; licenza **CC BY
4.0** e `mostrabile = true` tranne le fasce della variante (licenza non dichiarata: solo elaborazioni).

### Regionale al posto del nazionale

Campi del registro (convenzione della tappa 3): `regione` (fuori regione l'esito si toglie), `sostituisce = ["<id
nazionale>"]` (dentro la regione l'esito regionale, se disponibile, prende il posto dei nazionali; se è «non_disponibile»
restano i nazionali e la nota dell'esito regionale lo dice); in più qui `valore_legale` («ufficiale», «adottato, in
salvaguardia», «ricognitivo…»), copiato nell'esito. `regioni.applica` fa il resto. Casi propri dell'Emilia-Romagna:
- la variante PAI 2025 copre solo Reno, Romagnoli e Marecchia-Conca: nel bacino del Po (Unità di gestione da
  `er_uom`, o provincia PC/PR/RE/MO) gli esiti `er_frane_p*` sono «non_disponibile» → resta la mosaicatura ISPRA;
- `copre(terreno, ctx)`: Emilia-Romagna sì/no dal codice ISTAT o dai confini dei Comuni di `er_comuni` (usato quando la
  regione non è nel contesto).
In `regole_idonee.toml` (`[ruoli]`) aggiunti gli id `er_*` ai ruoli `agricolo`, `siti_potenzialmente_inquinati`, `cave`,
`impianti_fv`, `beni_tutelati` (`er_paesaggio_142_*`), `beni_culturali`.

### Strati

| id | sostituisce | norma / prudente | fonte |
|---|---|---|---|
| `er_paesaggio_136`, `_142_acque` (a, b, c), `_142_montagne` (d, e), `_142_boschi` (g), `_142_umide` (i), `_142_archeo` (m) | `paesaggio_136`, `paesaggio_142_*` | condiziona / esclude | PTPR adeguato, ricognizione DGR 1018/2026 (zip del catalogo, gli stessi della fase 17; d, e, i dal WFS del Patrimonio culturale) |
| `er_paesaggio_142_parchi` (f, con le aree di protezione esterna) | – | condiziona / esclude | WFS Patrimonio culturale `rer_parchi_riserve_pl` |
| `er_paesaggio_142_usi_civici` | `paesaggio_142_usi_civici` | condiziona / esclude | 286 aree accertate, 194 punti incerti, presenza per i 330 Comuni |
| `er_tutele_ptpr` | – | condiziona / condiziona (ricognitivo) | mosaico PTPR/PTCP, artt. 13, 15, 17–23, 25 |
| `er_tutele_ptpr_sistemi` (artt. 9–12, 28) | – | segnala / segnala, con l'invito a controllare PTCP/PUG (D15) | mosaico PTPR/PTCP |
| `er_tutele_ptpr_29` (abitati da consolidare) | – | condiziona / esclude (D15) | mosaico PTPR/PTCP, art. 29 |
| `er_alberi_monumentali`, `er_geositi` | – | segnala / condiziona | WFS Patrimonio culturale, catasto dei geositi |
| `er_beni_archeologici` (diretta/indiretta nel tipo) | `aree_archeologiche` | condiziona / esclude | WFS Patrimonio culturale `ba_v_vincoli_pl` |
| `er_alluvioni_p3/p2/p1` (PGRA vigente) | `alluvioni_p3/p2/p1` (ISPRA, CC BY-SA) | come gli ISPRA | AdBPo GeoNode, `<uom>_p{n}_<ambito>_vigente` |
| `er_alluvioni_pgra3_p3/p2/p1` (III ciclo, in salvaguardia, accanto al vigente) | – | come sopra | AdBPo `<uom>_{h,m,l}_<ambito>_pda2025` |
| `er_rischio_alluvioni` (R1–R4) | – | segnala / condiziona | AdBPo `aaa02_f_itb2018_classrisk` |
| `er_frane_p4/p3/p2/p1` (variante PAI 2025, in salvaguardia) | `frane_pai_p4…p1` | come gli ISPRA | AdBPo `dissesto_versante_20260127`; solo UoM Reno, Romagnoli, Marecchia-Conca (nel bacino del Po resta ISPRA) |
| `er_ps267_z1`, `er_ps267_z2` (per zona, campo `pai_leg`; alias `er_ps267`) | – | esclude / esclude: zona 1 e zona 2 sempre (D11); zona 1 bloccata, zona 2 modificabile fino a «condiziona» (DB) | AdBPo `ps267_20260127`; `python -m fv_vincoli.regioni.emilia_romagna ripartisci-ps267` dal vecchio archivio, senza rete |
| `er_fasce_pai_a/b/c` | – | A esclude/esclude (bloccata); B condiziona/esclude; C condiziona/**esclude** (D12, risposta 3A) | AdBPo `paipo_fascia{a,b,c}_dis_fiume_vigente` |
| `er_fasce_pai_var_a/b/c` (variante PAI 2025: Reno, Romagnoli, Marecchia-Conca; **solo elaborazioni**) | – | come le vigenti (D12); con le vigenti vince la più severa | AdBPo, GeoPackage `PAI_Po_FasceFluviali.gpkg` (29/01/2026, EPSG:3035) |
| `er_frane_inventario` (a1 attive, a2 quiescenti) | `iffi_frane` (CC BY-SA) | segnala / condiziona | carta inventario 1:10.000 (zip 158 MB) |
| `er_frane_2023` (fascia 20 m ricostruita) | – | condiziona / esclude | frane del maggio 2023, agg. nov. 2025 |
| `er_incendi` (solo bosco e pascolo, ultimi 15 anni) | `incendi_regionali` | esclude / esclude | catasto regionale 2003–2025; nota «verificare il catasto comunale» |
| `er_microzonazione` (zone instabili L1–L3) | – | segnala / condiziona | WebMS (DPC, CNR-IGAG); Comune senza studio → «non disponibile» |
| `er_siti_contaminati` (punti, `idoneita = da_verificare`, `fasce`; **solo procedimenti aperti**, D14) | `siti_bonifica` | segnala | anagrafe regionale (CSV, 1.455 siti) |
| `er_rir` | – | segnala / condiziona | ARPAE, perimetri RIR (REST; lo zip del catalogo dà 404) |
| `er_uso_suolo_agricolo`, `er_uso_suolo_bosco` (dissolti per classe e cella) | `uso_suolo_agricolo`, `uso_suolo_bosco` | informa; segnala / esclude | uso del suolo 2023 1:10.000 (WFS a tessere) |
| `er_cave` (Qa, Qi, Qq) | `cave_miniere` | idonea (con `fasce`) | idem |
| `er_discariche`, `er_impianti_fv` (Ro), `er_capacita_uso`, `er_colture` | – | informa | uso del suolo 2023, ARPAE, carta 1:50.000, iCOLT |
| `er_dbtr_strade`, `_ferrovie`, `_cimiteri`, `_aeroporti`, `_elettrodotti` | – | esclude; esclude; condiziona/esclude; segnala; segnala/condiziona | DBTR via WMS, **al momento dell'analisi** |

SIN di Fidenza e OGR di Bologna: nessun perimetro regionale aperto (catalogo: 0 risultati); restano nello strato
nazionale `sin` dell'agente B. Le discariche ufficiali (`er_discariche`) sono solo informazione: la regola delle aree
idonee usa lo strato OSM `discariche` per id (proposta: un ruolo `discariche`).

Archivi ausiliari (senza voce nel registro): `er_comuni` (Comuni e presenza di usi civici; confine della regione),
`er_uom` (Unità di gestione AdBPo), `er_ms_comuni` (stato della microzonazione).

### DBTR dal vivo (`regioni/er_dbtr.py`)

WFS 401 e scarico con credenziali: si interroga il WMS. Per strato una GetMap in EPSG:25832 (~1 m/pixel, 10 m per gli
aeroporti), i pixel disegnati diventano poligoni, un GetFeatureInfo per pezzo (al più 12) dà classifica e tipo; fasce:
strade A 60, B 40, C 30, D–F 20, vicinali 10 m (classifica mancante → 20 m, **parametro dell'utente** `fascia_strade_senza_classifica_m`:
decisione di Paolo, 02/12/2026, D13; fasce extraurbane sempre) dall'asse più mezza carreggiata indicativa;
ferrovie 30 m dalla piattaforma; cimiteri 200 m (solo `Ty_sub = 8`); elettrodotti DPA 46 m («prudente» 68 m); aeroporti
entro 5 km. Prove dal vivo del 01/12: 3–11 s per terreno (cinque strati in parallelo), copia in memoria per un'ora. Si
spegne con `FV_VINCOLI_DBTR=0` o `ctx["dbtr_dal_vivo"] = False` (esito «non disponibile» con il motivo). Limiti: geometria
dal disegno; niente perimetro dei centri abitati; nessuna tensione delle linee.

### Cumulo: terza fonte CC BY (proposta d'interfaccia)

`er_impianti_fv.sqlite` ha gli attributi degli archivi dell'agente D (`area_m2`, `mwp_stimati` a 0,50 MWp/ha, `anno_fonte`
«≤2023», `fonti`, `lon`, `lat`). `regioni.emilia_romagna.aggiungi_al_cumulo(risultato, terreno, ctx)` prende l'uscita di
`intorno.cumulo_fasce` e aggiunge, per fascia, gli impianti regionali **non** già in OSM o TZ-SAM (sovrapposizione ≥ 30 %
del più piccolo, come `impianti_fv.doppioni`): `n_er`, somme aggiornate, fonte CC BY 4.0 e `nota_er`. Non tocca i due
archivi né le licenze di OSM e TZ-SAM. Per agganciarla basta, in `analisi.analizza` dopo `cumulo_fasce`:
`cumulo = _chiama("regioni.emilia_romagna", "aggiungi_al_cumulo", cumulo, terreno, ctx)[0] or cumulo` (non fatto qui: lo decide il
coordinatore con l'agente D).

### Comandi sul server

Procedura passo passo in [`../AGGIORNAMENTO_2026-12-04.md`](../AGGIORNAMENTO_2026-12-04.md) (parte B, gruppo B3). In breve:
`python -m fv_vincoli.regioni.emilia_romagna scarica --tmp /srv/lavoro/fv_vincoli_tmp/er` (tutto, ~1–2 GB temporanei, 1–2 ore: l'uso
del suolo 2023 si scarica a tessere di 10 km), `--solo <id>…` per uno strato, `--bbox O S E N` per una prova, `elenco`.

### Prove

`tests/test_er.py` (17 prove, senza rete; campioni `tests/campioni/er_siti_contaminati.csv`, `er_uso_suolo.geojson`):
registro, prevalenza dentro/fuori con `regioni.applica`, area utile col regionale dentro e col nazionale fuori, usi civici nei tre casi, variante
PAI fuori dalle UoM, incendi con scadenze, siti contaminati con le fasce, microzonazione assente, costruttori da file
sintetici, DBTR con un WMS finto (PNG disegnato, GetFeatureInfo, copia, errore), cumulo senza doppioni.

### Prove dal vivo (01/12/2026)

Archivi costruiti sui riquadri di Rimini/Valmarecchia (12,38–12,62 E, 43,96–44,08 N) e di Budrio (11,50–11,60 E,
44,52–44,60 N), analisi di tre particelle vere (300 kWp, CER, lettura «prudente», archivi nazionali assenti):
- **Verucchio L797 f. 9 p. 348** (3.256 m²): PGRA vigente P2 e III ciclo P2 su tutto il terreno, capacità d'uso II,
  colture permanenti, strada comunale con fascia (14 %), area aeroportuale a 3,1 km, sito dell'anagrafe a 155 m;
- **Rimini H294 f. 105 p. 1046** (4.598 m²): art. 136 su tutto il terreno (Covignano), PTPR art. 19 (90 %), bosco a 84 m,
  fasce stradali (34 %);
- **Budrio B249 f. 85 p. 14** (7.991 m²): PGRA vigente P2 e P1 su tutto il terreno, P3 vigente a 33 m ma **P3 del III
  ciclo su tutto il terreno**, rischio R2, capacità d'uso II, seminativi.
Tempi dell'analisi 2–7 s (DBTR compreso). Esiti in `/home/claude/dati_tappe/T3a/prove/` (fuori dal repository).

## Tappa 3b – Basilicata, Puglia, Umbria (strati regionali)

**Scarico ArcGIS a blocchi, 07/12/2026**: `regioni.arcgis_features` chiede gli elementi a blocchi di 200 identificativi;
il SIT della Puglia (siti contaminati) risponde 400 «Unable to complete operation» con 200 poligoni e risponde con 20.
Ora un blocco rifiutato si divide a metà finché passa; `where IN (…)` solo se un blocco di al più 10 non passa con
`objectIds`. Lo stesso vale per il secondo scaricatore, `scaricatori.geojson_arcgis` (siti in bonifica, stabilimenti RIR e
altri strati di `strati_rischi`), che la #37 non toccava. Prove: `test_regioni_t3b.py::test_arcgis_blocchi_rifiutati_si_dividono`,
`test_geojson_arcgis_blocchi_rifiutati_si_dividono`. **C4 del 07/12** (strati di
rischio): vincolo idrogeologico 4.802, incendi EFFIS 13.074, incendi regionali 5.646; SIN non scaricato (SDI dell'ISPRA
503, come il groupware); siti in bonifica non scaricati (blocchi rifiutati dalla Puglia, corretto qui).

**Certificati, 07/12/2026**: il SIAT dell'Umbria non manda il certificato intermedio («DigiCert Global G2 TLS RSA SHA256
2020 CA1»): dal browser funziona, da `httpx` e `curl` sul server no («unable to get local issuer certificate», `000`).
Il client della fase 18 (`scaricatori.client`) usa `contesto_ssl()`: radici di `certifi` più gli intermedi pubblici di
`fv_vincoli/certificati/` (elenco, provenienza e impronta in `LEGGIMI.md`); il controllo resta acceso. Prova:
`test_regioni_t3b.py::test_certificato_intermedio_del_siat_umbro`.

**Umbria, 07/12/2026**: il servizio del WebGIS è il MapServer `public/WEBGIS_IMPFER_ETRS89_UTM33N` del SIAT (EPSG:25833,
`Map,Query,Data`, al più 1.000 elementi per richiesta). Le parole «idone» e «accelera» stanno solo nei **gruppi**
(«Aree idonee di cui all'art.11 bis…», «Aree di accelerazione di cui all'art.12…»): `_scelti_arcgis` ora guarda il nome
dello strato e quello dei gruppi che lo contengono, prende solo il gruppo principale «IMPIANTI FOTOVOLTAICI» (eolico,
biometano, altri impianti e tutele hanno gruppi propri), salta i gruppi ancora vuoti (art. 3 L.R. 7/2025, `subLayerIds`
`[]`) e i doppioni a punti («Centroidi», «Rappresentazione puntuale»). Strati presi: aree idonee 10 (impianti AU
installati, 100), 12 (SIN Papigno), 13 (siti contaminati, 59), 16 (cave dismesse, 71), 17 (aree industriali, 2.654);
zone di accelerazione 2 (aree industriali ZAT, 2.281), 3 (SIN Papigno ZAT), 6 (cave ZAT, 11). Prova:
`test_regioni_t3b.py::test_umbria_strati_dai_gruppi_del_siat`. **Basilicata, 07/12/2026**: la RSDI
(`rsdi.regione.basilicata.it/rbgeoserver2016/…`) in **http** non risponde al server (nessuna risposta in 60 s),
in **https** sì (200 in 0,2 s, anche i dati): dal 07/12 tutti gli indirizzi della RSDI nella fase 18 sono in https (lo
dicono anche le capabilities della Regione). Prova: `test_regioni_t3b.py::test_basilicata_rsdi_in_https`.

Agente della tappa 3b, 01/12/2026, ramo `claude/fv18-tappa-t3b`. Ricerca completa (servizi, URL, licenze lette,
raggiungibilità, leggi): [`ricerche/T3b_basilicata_puglia_umbria.md`](ricerche/T3b_basilicata_puglia_umbria.md).
Procedura per il server (passi S1–S6): [`../AGGIORNAMENTO_2026-12-04.md`](../AGGIORNAMENTO_2026-12-04.md) (parte B, gruppo B4).

### Convenzione `regione` / `sostituisce`

- `regione = "<Regione>"` nel registro: strato pertinente solo lì; fuori si toglie dagli esiti (non diventa «non
  disponibile» e non abbassa il giudizio); con la regione ignota restano solo gli esiti che trovano qualcosa.
- `sostituisce = [id nazionali]`: dentro la regione, se l'archivio regionale c'è, gli esiti nazionali elencati si
  tolgono e l'esito regionale porta `sostituisce` e la nota «prevale sugli strati nazionali …»; se manca, restano i
  nazionali (ripiego) e la nota lo dice.
- `regioni.applica(esiti, strati, ctx)` alla fine di `analisi.esiti_strati`; `fv_vincoli.modulo()` accetta nomi con il
  punto (`regioni.puglia`). Una sola fonte regionale per tema nazionale e regione (prova del registro).

### Strati

| id | fonte | licenza | effetto norma / prudente | sostituisce |
|---|---|---|---|---|
| `pug_pptr_bp_136` | SIT Puglia, PPTR (gruppo più recente, DGR 1155/2026) | IODL 2.0, mostrabile | condiziona / esclude | `paesaggio_136` |
| `pug_pptr_bp_142` | idem, art. 142 | IODL 2.0, mostrabile | condiziona / esclude | `paesaggio_142_acque/boschi/umide/usi_civici/archeo` |
| `pug_pptr_ucp_esclude` | idem, ulteriori contesti (art. 143) dove le NTA dichiarano non ammissibili gli impianti FER (02/12/2026, sezione «UCP del PPTR Puglia per tipo») | IODL 2.0, mostrabile | esclude / esclude | – |
| `pug_pptr_ucp_condiziona` | idem, UCP con accertamento e condizioni (reticolo RER, aree a rischio archeologico, doline) | IODL 2.0, mostrabile | condiziona / esclude | – |
| `pug_pptr_ucp_segnala` | idem, UCP senza limiti propri per gli impianti (città consolidata, luoghi e strade panoramiche) | IODL 2.0, mostrabile | condiziona / condiziona (DF) | – |
| `pug_pptr_vincolo_idrogeologico` | idem, UCP vincolo idrogeologico | IODL 2.0, mostrabile | condiziona | `vincolo_idrogeologico` |
| `pug_rr24_non_idonee` | SIT, aree non idonee R.R. 24/2010 | non dichiarata | segnala / condiziona | – |
| `pug_pai_alluvioni_ap/mp/bp` | SIT, copia del PAI (UoM Puglia, Bradano) | non dichiarata | come le classi ISPRA | – (si sommano) |
| `pug_pai_rischio` | idem, R1–R4 | non dichiarata | segnala / condiziona | – |
| `pug_sin` | SIT, SIN | non dichiarata | idonea | `sin` |
| `pug_impianti_fer_2122` | SIT, censimento FER DGR 2122/2012 | non dichiarata (solo numeri) | informa | – |
| `pug_incendi_eventi` | dati.puglia.it, incendi 2017–2024 (punti) | CC BY 4.0 | segnala (500 m) | – |
| `bas_ppr_136`, `bas_ppr_142_*` | RSDI Basilicata, PPR (WFS `ppr:*`) | IODL 2.0, mostrabili | condiziona / esclude | i rispettivi `paesaggio_*` |
| `bas_ppr_beni_culturali`, `bas_ppr_143` | idem (art. 10 con i tratturi; geositi, alberi monumentali) | IODL 2.0 | condiziona / esclude; condiziona | – |
| `bas_sin`, `bas_capacita_uso_suoli` | RSDI (workspace `sin`, `carte_suolo`) | da verificare | idonea; informa | `sin`; – |
| `umb_aree_idonee`, `umb_zone_accelerazione` | WebGIS Umbria «Aree di accelerazione e aree idonee»: `https://siat.regione.umbria.it/arcgis/rest/services/public/WEBGIS_IMPFER_ETRS89_UTM33N/MapServer` (trovato il 07/12/2026) | da verificare (copyright «Regione Umbria Servizio Transizione energetica e sviluppo sostenibile – Elaborazioni SIAT», nessuna licenza) | idonea; informa | – |

`puglia.impianti_autorizzati(terreno, ctx, fasce_km)`: per la tappa 4, impianti FV, eolici e a biomasse del censimento
regionale per fascia e per stato (realizzato, autorizzato, in iter, non noto, decaduto), solo numeri ed ettari.

### Regole (regole_idonee.toml)

- `pug_stazioni_300` ora **vigente**: L.R. Puglia 24/11/2026 n. 26 (BURP n. 94 del 26/11/2026), art. 2 c. 2 lett. d;
  affidabilità media → al più «idonea da confermare». Nuove: `pug_lr26_agricolo`, `pug_lr26_altre`, `pug_rr24_informa`.
- Umbria: `umb_cartografia_idonee` (cartografia «ai fini ricognitivi», art. 3 c. 4 L.R. 7/2025: al più «idonea da
  confermare», mai «idonea»), `umb_lr7_informa` (legge impugnata, sentenza pendente).
- Ruoli: `sin` += `pug_sin`, `bas_sin`; `beni_tutelati` += PPTR e PPR regionali; `beni_culturali` += `bas_ppr_beni_culturali`.

### Prove

`python -m pytest -q tests/test_regioni_t3b.py` (14 prove, senza rete: registro, sostituzioni dentro/fuori/regione
ignota/ripiego, analisi con archivi sintetici, PPTR con l'elenco degli strati finto, CSV degli incendi, stati e fasce del
censimento FER, GetCapabilities della RSDI e nome cambiato, servizio che non risponde, Umbria). Adattate due prove di C
in `test_idonee.py` (ruolo `sin` con i SIN regionali; strati citati dalle regole cercati in tutto il registro).
Prove dal vivo (workspace): vedi la ricerca, § 5.

## Toscana – L.R. 35/2026 sulle aree idonee (10/12/2026)

Richiesta di Paolo del 10/12/2026 (22:35: «anche le regole sulla mappa»). La **L.R. Toscana 3/12/2026 n. 35**
(«Disposizioni in materia di promozione e produzione di energia rinnovabile», [BURT n. 69 del 09/12/2026, parte
prima](https://www.regione.toscana.it/documents/d/guest/parte-i-n-69-del-09-12-2026)) è in vigore dal **10/12/2026** e
abroga la L.R. 11/2011. Testo letto sul bollettino. Prima la regola `tos_legge_nuova` diceva «approvata, non pubblicata».

**Strati** (`fv_vincoli/regioni/toscana.py`, tutti Regione Toscana, **CC BY 4.0**, mostrabili):

| Strato | Fonte | Cosa |
|---|---|---|
| `tos_strade_regionali_doppie` | grafo stradale regionale (Geoscopio, `iternet.zip`, `elem_strad`, dati 2019) | proprietà Regione, `comp_ele` = «carreggiate separate», in esercizio, fuori dalle gallerie: 233 pezzi, in pratica la **S.G.C. FI-PI-LI** (~196 km) e pochi tratti di Cassia, raccordo di Drove, variante di Ponsacco. I ~49 km della FI-PI-LI segnati a carreggiata unica (rotatorie, svincoli) restano fuori (scelta prudente) |
| `tos_ferrovie` | grafo ferroviario regionale (stesso archivio, `elem_ferr`, dati 2019) | `cod_sta` 0200 (in esercizio), fuori dalle gallerie (`cod_sed` 0700): 3.374 pezzi |
| `tos_siti_bonifica` | SISBON (Geoscopio, `siti_bonifiche.zip`, estrazione al 31/12/2024) | solo procedimenti **attivi** (2.228 su 5.460, come la D14): **punti**, non perimetri |

Gli esiti hanno `fasce` alle distanze delle regole (300 m, 200 m), come gli strati delle infrastrutture. Nota: con pyogrio
un `where` su colonne non lette non trova niente (le colonne del filtro si leggono sempre).

**Regole** (`regole_idonee.toml`, prefisso `tos_`, affidabilità «media» come tutte le aree idonee regionali, quindi al più
«idonea da confermare»; mai eccezioni al divieto agricolo, art. 3 c. 1):

| Regola | Articolo | Condizione |
|---|---|---|
| `tos_3g_strade`, `tos_3g_ferrovie` | art. 3 c. 1 lett. g | terreno tutto entro 300 m; fino a 5 MW |
| `tos_3g_strade_oltre5`, `tos_3g_ferrovie_oltre5` | idem | oltre 5 MW: `controllo_manuale` (nessun edificio residenziale entro 150 m: non controllato) → «da verificare» |
| `tos_3j_bonifiche` | art. 3 c. 1 lett. j | tutto entro 200 m da un punto SISBON attivo |
| `tos_3b_cer` | art. 3 c. 1 lett. b | casella CER |
| `tos_5_agrivoltaico` | art. 5 | agrivoltaico fino a 20 MW in area agricola, fuori da 500 m da Natura 2000 e aree protette |
| `tos_5_soglie_sau` | art. 5 cc. 3–9, art. 7 | informazione con le **soglie in ettari** del comune, della provincia e della regione |
| `tos_6_quadro_sau`, `tos_8_fasce`, `tos_3_altre`, `tos_19_23_procedure` | artt. 6, 8, 3–4, 19, 23–24 | informazioni |

Su ogni regola idonea toscana: `vincolo_beni_m = 500` (art. 3 c. 3) e i **`vincoli`** nuovi del motore:
- Cammini Toscani 500 m (art. 8 c. 2): non c'è un dato aperto dei tracciati → al più «da confermare», con la voce nella
  dichiarazione e la verifica `tos_cammini` nell'allegato 2;
- impianti FV esistenti entro 400 m, solo in area agricola (art. 8 c. 1: 200/300/400 m secondo la loro potenza) →
  «da verificare».

**Motore** (`idonee.py`, campi nuovi descritti in testa a `regole_idonee.toml`): `controllo_manuale`, `vincoli` (con
`effetto`, `se_manca`, `solo_agricolo`) e `soglie_sau` (misura delle regole «informa» calcolata con
`sau_istat_2020.csv`: SAU per comune del 7° Censimento ISTAT 2020, flusso `DF_DCAT_CENSAGRIC2020_SURF_ALL`, CC BY 4.0,
attribuita al comune del centro aziendale; province e regione come somme). Anche `er_4_sau` (Emilia-Romagna) ora dà le
soglie in ettari (2,5 % comunale, 0,8–1,5 % regionale). Cascina (050008): SAU 4.386 ha → 3 % = 132 ha; Grosseto 29.747 ha →
892 ha; Toscana 651.434 ha → 5.211–7.817 ha. La guida divulgativa del 10/12 dava 814 ha per Grosseto: base diversa (SAU per
localizzazione dei terreni?), da capire quando la Regione pubblica il metodo (delibera entro 60 giorni).

**Allegati**: Allegato 1 della Toscana riscritto dal BURT (`modulo = "regioni.toscana"`); allegato 2 con `tos_cammini`,
`tos_edifici_residenziali`, `tos_sisbon_perimetro`, `tos_soglie_sau`.

**Sul server** (procedura `../AGGIORNAMENTO_2026-12-10d.md`): `python -m fv_vincoli scarica --modulo regioni.toscana`
(scarica 460 MB di `iternet.zip` e 0,8 MB del SISBON in `FV_VINCOLI_TMP/toscana`, scrive tre archivi per ~2 MB).

**Prove**: `tests/test_toscana.py` (11, su **campioni veri** vicino a Cascina in `tests/campioni/toscana_*`: filtri del
grafo e del SISBON, fascia di 300 m piena e parziale, oltre 5 MW, beni entro 500 m, impianti vicini, agrivoltaico e soglie
SAU, fuori regione); adattate `test_allegati.py` e `test_regioni_t3b.py` (Toscana fra le regioni con modulo).

**Limiti noti**: grafo del 2019; SISBON come punti; Cammini Toscani ed edifici residenziali non controllati; aree
agricole abbandonate o incolte (art. 5 c. 9) non note; interporti (il dataset regionale ha solo due punti del 2013), APEA e
le altre lettere solo elencate (`tos_3_altre`).

## UCP del PPTR Puglia per tipo (02/12/2026)

Decisione di Paolo del 02/12/2026, ramo `claude/fv18-pptr-ucp`. Gli ulteriori contesti paesaggistici del PPTR (art. 143
c. 1 lett. e del Codice) non sono più un solo strato «condiziona» (`pug_pptr_ucp` della tappa 3b): si dividono per tipo
di contesto secondo le misure di salvaguardia delle NTA e l'elaborato 4.4.1 parte seconda. Ricerca, tabella tipo →
articolo → effetto → certezza e fonti: [`ricerche/UCP_PPTR_Puglia.md`](ricerche/UCP_PPTR_Puglia.md). Procedura per il
server: [`../AGGIORNAMENTO_2026-12-04.md`](../AGGIORNAMENTO_2026-12-04.md) (parte B, gruppo B6).

| Strato | Contesti | Norma / prudente |
|---|---|---|
| `pug_pptr_ucp_esclude` | versanti, lame e gravine, grotte, geositi, inghiottitoi, cordoni dunari, sorgenti, aree di rispetto dei boschi, aree umide, prati e pascoli, formazioni arbustive, siti di rilevanza naturalistica, aree di rispetto dei parchi, testimonianze della stratificazione (siti, tratturi) e loro aree di rispetto, paesaggi rurali, coni visuali; **doline** (D19.1) e **reticolo idrografico della RER** (D19.2) per decisione | esclude / esclude |
| `pug_pptr_ucp_condiziona` | aree a rischio archeologico (art. 81 c. 3 bis), contesti nuovi non ancora classificati | condiziona / esclude |
| `pug_pptr_ucp_segnala` | città consolidata, luoghi panoramici, strade a valenza paesaggistica e panoramiche (solo indirizzi e direttive) | **condiziona / condiziona**, per legge: accertamento art. 89 (DF, al posto di D19.3) |

- Perché «esclude» anche nella lettura «norma»: le NTA dichiarano non ammissibili gli impianti di energia «fatta
  eccezione» per quelli della 4.4.1 parte seconda, che per il FV ammette moduli sugli edifici e, solo in alcuni contesti
  e siti, a terra fino a 3, 20 o 200 kW (§ 2-bis della ricerca). È un effetto **di legge** (D17): «Personalizza» non lo allenta, salvo per doline e
  reticolo RER, che escludono per decisione (minimo di legge «condiziona», accertamento degli artt. 89 e 91: l'esito ha
  `_geom_legge`, `effetto_legge`, `norma_legge`).
- **Impianti piccolissimi (D19.4; soglie ricontrollate sull'elaborato, DI)**: con la potenza inserita dall'utente, nei
  contesti e nei siti dove la 4.4.1 ammette il FV a terra (`SOGLIE_UCP_KW`: coni visuali 3 kW, fascia A; `SOGLIE_UCP_SITI`:
  siti di rilevanza naturalistica e aree di rispetto dei parchi regionali **per sito**, 0, 3 o 200 kW con il piano
  aziendale, sito riconosciuto dal nome; tabella con le pagine in `ricerche/UCP_PPTR_Puglia.md` § 2-bis) una potenza
  **fino alla soglia** fa «condiziona» invece di «esclude» (`puglia._ucp_esclude`, `soglia_ucp_kw`); la nota sulle
  soglie c'è sempre. Coni visuali senza fasce A/B/C (D19.5), agrivoltaico escluso con la nota sulla
  giurisprudenza (D19.6), artt. 81–82 con la nota sulle zone rurali (D19.7): note dell'esito e materiale per l'allegato 2.
- Alias: il vecchio id `pug_pptr_ucp` vale nei collegamenti salvati e negli effetti scelti (`analisi.ALIAS_STRATI`, pagina).
- Tabella in `regioni/puglia.py` (`UCP_CONTESTI`, `contesto_ucp`); ogni elemento degli archivi ha negli attributi
  `contesto`, `articolo_nta`, `effetto_nta`, `certezza`; la nota dell'esito elenca i contesti trovati con l'articolo.
- Un solo scarico dal SIT per i tre archivi; `--solo pug_pptr_ucp` vale ancora (costruisce i tre). Senza rete, dal vecchio
  archivio unico **o dai tre archivi già costruiti** (per applicare la tabella di D19: doline e reticolo RER passano a
  «esclude»): `python -m fv_vincoli.regioni.puglia ripartisci-ucp --dest DIR`.
- Nessun riferimento al vecchio id in `regole_idonee.toml` (gli UCP non sono «beni tutelati» per l'art. 11-bis c. 4
  lett. m), in `fase4-server` e in `fase5-sito` (la pagina legge gli strati dal registro).
- Prove: `tests/test_ucp_puglia.py` (24 prove, senza rete: ogni strato UCP del servizio classificato, effetti per tipo,
  contesto ignoto, registro, scarico unico con servizio finto e alias, ripartizione del vecchio archivio, esiti nelle due
  letture, analisi sintetica); adattate 3 prove di `tests/test_regioni_t3b.py`.
- Prova Murgia (Altamura A225 Fg. 123 p.lla 15, 900 kWp, CER, archivi della tappa 3b): prima `pug_pptr_ucp`
  condiziona, 25.412 m² utili, 1.815 kWp, «da verificare»; dopo `pug_pptr_ucp_esclude` (siti di rilevanza naturalistica
  «Murgia Alta», art. 73; aree di rispetto dei boschi, art. 63) su tutto il terreno, 0 m², «non fattibile» in tutte e
  due le letture.

### Decisioni di Paolo (02/12/2026, D19)

Doline e reticolo RER escludono sempre (D19.1–2); città consolidata, luoghi e strade panoramiche segnala / condiziona
(D19.3); impianti piccolissimi con la potenza dell'utente (D19.4); coni visuali, agrivoltaico e artt. 81–82 escludono con
la nota (D19.5–7). Resta in DA_FARE: ricontrollare se esce un testo coordinato delle NTA (D19.8). Pomeriggio del 02/12
(decisione di Paolo, 02/12/2026, DF e DI): contesti senza misure «condiziona» in tutte e due le letture, per legge (art. 89);
soglie della 4.4.1 ricontrollate contesto per contesto e sito per sito sull'elaborato (fatto: vedi sotto e
`ricerche/UCP_PPTR_Puglia.md` § 2-bis).

### Classificazione legge/decisione del 02/12/2026 pomeriggio (DA–DI)

Ramo `claude/fv18-classificazione` (decisione di Paolo, 02/12/2026 (DA…DI); tabella aggiornata in § «Effetti di legge e
decisioni»). Codice: registro (`effetto_legge`, `norma_effetto`, `origine_effetto`, campo nuovo `nota_scelta`),
`analisi.applica_scelte` (nota nella riga `nota_scelta`, nell'esito e in `note_scelte` della risposta),
`analisi.ALIAS_STRATI["er_ps267"]`, `regioni/emilia_romagna.py` (`zona_ps267`, `ripartisci_ps267`, comando
`ripartisci-ps267`, `NOTA_MOSAICO_PTPR`), `strati_suolo.NOTA_BOSCO`, `regioni/puglia.py` (`SOGLIE_UCP_SITI`,
`soglia_ucp_kw`), relazione («Effetti abbassati dall'analista» nella sezione delle scelte), pagina (stessa nota, alias
`er_ps267`, CSV). Materiale per gli allegati 1 e 2: `ricerche/ALLEGATI_MATERIALE.md` § «Aggiunte del 02/12,
classificazione». Prove: `tests/test_decisioni_da_di.py` (46), adattate `test_er.py`, `test_ucp_puglia.py`,
`test_strumenti_analista.py`; fase 4 `test_fv_vincoli_t5.py`; fase 5 `test_fv_vincoli_t5_browser.py`.

Procedura per il server (dopo l'aggiornamento del codice; un'azione per passo):

0. **Server**: codice aggiornato come al passo D0 di `../AGGIORNAMENTO_2026-12-04.md` (parte B, gruppo B7)
   (`~/energia/fase4-server/aggiorna_da_github.sh`, dopo l'unione del coordinatore).
1. **Server**: `cd /srv/energia/eugenio/fase18-fv-vincoli`
2. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.emilia_romagna ripartisci-ps267 --dest /srv/energia/dati/fv_vincoli`
   → compare `{"er_ps267_z1": N1, "er_ps267_z2": N2}` (senza rete, dal vecchio `er_ps267.sqlite`; con l'archivio di
   Rimini della tappa 3a: 8 e 18). Se il vecchio archivio manca: `... emilia_romagna scarica --solo er_ps267_z1
   er_ps267_z2 --tmp /srv/lavoro/fv_vincoli_tmp/er` (con rete).
3. **Server**: `ls -l /srv/energia/dati/fv_vincoli/er_ps267_z*.sqlite` → due file di proprietà 1000:1000 (se no:
   `sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/er_ps267_z*.sqlite`).
4. L'api legge gli archivi a ogni richiesta: non serve riavviarla.
5. **Browser**: https://eugenio.statocritico.it/api/fv-vincoli/info → `er_ps267_z1` con `"bloccato": true`, `er_ps267_z2`
   con `"effetto_legge": "condiziona"`, `"alias_strati"` con `er_ps267`; `frane_pai_p4` con `"origine_effetto":
   "decisione"` e `"effetto_legge": "condiziona"`.
6. **Browser**: pagina «Valutazione vincoli per fotovoltaico a terra», «Personalizza», gruppo Rischi → «PS267, zona 1»
   con il lucchetto, «zona 2» modificabile fino a «condiziona»; un collegamento salvato con `eu=er_ps267.c` funziona.
7. **Server** (facoltativo, dopo la prova): `sudo rm /srv/energia/dati/fv_vincoli/er_ps267.sqlite` (il vecchio
   archivio unico non serve più).

Nessun archivio nuovo per DA, DC–DI (solo registro e codice).

## Iter e concorrenza (tappa 4)

Tappa 4, 01/12/2026 (ramo `claude/fv18-tappa-t4`). Dal corso (sezione 7): «controllare gli altri impianti autorizzati o
in VIA nei dintorni»; dal webinar: «Concorrenza: gli impianti in autorizzazione chiedono la stessa rete nella stessa
zona». Ricerca (portale del MASE, censimento dei 21 portali regionali, ViaVas, anagrafe FER della Puglia, IPC):
[`ricerche/T4_iter_concorrenza.md`](ricerche/T4_iter_concorrenza.md). Procedura per il server: passi C1–C9 di
`AGGIORNAMENTO_2026-12-04.md` (parte B, gruppo B5) (nella radice del repository).

| File | Che cosa fa |
|---|---|
| `fv_vincoli/progetti_via.py` | scaricatori e costruttori: **MASE** (va.mite.gov.it, tipologie «Fotovoltaici» e «Agrivoltaici», scheda di ogni progetto: comuni, procedure, stato, esito) → `progetti_via_mase.sqlite`; **ViaVas Emilia-Romagna** (ricerca «voltaic», procedure riunite per progetto) → `progetti_via_er.sqlite`; **anagrafe FER della Puglia** (SIT Puglia, `ImpiantiFERDGR2122/MapServer/2`, poligoni con categoria realizzato / autorizzato / in valutazione) → `impianti_fer_puglia.sqlite` (formato § 2) |
| `fv_vincoli/concorrenza.py` | `concorrenza(terreno, ctx, fasce_km, rete)`: numeri per fascia; `valuta(terreno, ctx)`: esiti «informa» degli archivi (gruppo «rete»; anche `econnextion`) |
| `fv_vincoli/cumulo.py` | `ipc_puglia(...)`: IPC corretto (vedi sotto) |
| `fv_vincoli/analisi.py` | chiave `concorrenza` nella risposta (dopo la rete, con la cabina primaria) |
| pagina, PDF | blocco «Concorrenza sulla rete» e riga dell'IPC (solo Puglia) nel terzo gruppo; `fv_vincoli.js`, `fv_vincoli_relazione.blocchi_concorrenza`. **Dal 03/12/2026** la colonna e l'esito dell'anagrafe FER della Puglia compaiono solo per un terreno in Puglia o vicino (un comune pugliese nella fascia più ampia, province 071–075 e 110, o un poligono dell'anagrafe entro la fascia): altrove niente colonna a 0 MW |
| `tests/test_concorrenza.py` | 11 prove sintetiche (lettori, stato, archivi, massimo per comune, doppioni, anagrafe, anagrafe solo in Puglia o vicino, IPC, analisi) |

### Archivi `progetti_via_<fonte>.sqlite` (proposta di § 2-bis del contratto)

`info` come § 2 (con `stati`, `non_abbinati`, `mostrabile = false`); `progetti` (id, fonte, codice, titolo, tipologia,
potenza_mw dal titolo, procedura, **stato** normalizzato, stato e esito della fonte, date, url, comuni);
`progetti_comuni` (progetto, istat, comune, quota = 1/n); `comuni` + `comuni_rt` con i confini (ISTAT 2026, ~50 m) **dei
soli comuni con progetti**. Stati: `in_corso`, `positivo` (VIA favorevole, «da non assoggettare», PAUR, ottemperanza),
`preliminare` (scoping, valutazione preliminare, screening che chiede la VIA), `negativo` (negativa, archiviata,
ritirata), `sconosciuto`. Nessun nome di persona né proponente.

### Metodo della concorrenza (senza doppi conteggi)

- Per ogni fascia (distanza dal bordo del terreno) i comuni che la toccano contano per la **quota della loro superficie**
  dentro la fascia.
- Per comune, per fonte: Econnextion = MW del solare in tutti gli stati; VIA = progetti in corso, preliminari o favorevoli
  da meno di 5 anni (art. 25 c. 5 D.Lgs. 152/2006), divisi in parti uguali tra i loro comuni, un progetto presente nel
  MASE e in ViaVas (stesso comune, potenza ±2 %) una volta sola; Puglia = poligoni autorizzati o in valutazione non
  realizzati, 0,65 MWp/ha, nel comune del loro centro.
- **Per comune il massimo tra le fonti**, non la somma (vedono in buona parte gli stessi progetti): stima per difetto.
- **Niente pesi né stime pesate** (decisione di Paolo, 02/12/2026, D1): solo totali lordi divisi per stato (VIA
  preliminare, in corso, favorevole; Puglia in valutazione, autorizzato; Econnextion per stato dell'iter).
- **Righe a parte, fuori dal totale** (D2): «VIA favorevoli scadute (più di 5 anni)» e «esito non noto» (procedure
  concluse senza esito o stato non riconosciuto), numero e MW per fascia (`via.a_parte`).
- **CSV** (D4): la concorrenza entra nel CSV della pagina con i soli numeri aggregati per fascia (colonne per stato, righe
  a parte, Econnextion, fonte prevalente) e una riga per la cabina primaria; nota di licenza nell'intestazione.
- Cabina primaria più vicina con la saturazione di e-distribuzione (dalla rete del server). Solo numeri: per Terna
  decisione del 20/11, per MASE, ViaVas e SIT Puglia perché la licenza non è dichiarata.

### IPC (Criterio A, D.G.R. Puglia 2122/2012 e D.D. 162/2014)

Testo sul BURP non trovato; formula verificata sugli stralci della D.D. in tre relazioni di VIA sul portale del MASE:
IPC = 100 × S_IT / AVA, R_AVA = 6·√(S_i/π) dal baricentro, AVA = π·R_AVA² − aree non idonee, soglia 3, e **S_IT senza
l'impianto in valutazione** (prima `cumulo.py` lo sommava: corretto; `valore_con_progetto` lo aggiunge come lettura
prudente). S_IT = unione delle superfici di OSM/TZ-SAM e, se c'è l'anagrafe, degli autorizzati e in valutazione della
Puglia, senza la parte sul terreno. AVA ancora senza togliere le aree non idonee (IPC vero più alto). Mostrato **solo in
Puglia** (regola pugliese: altrove sembrerebbe un limite che non c'è); nella risposta JSON resta con `applicabile`.

### Comandi (sull'host)

```bash
python -m fv_vincoli.progetti_via mase   --uscita /srv/energia/dati/fv_vincoli/progetti_via_mase.sqlite --cache /srv/lavoro/fv_vincoli_tmp/progetti_via/mase   # ~1 ora
python -m fv_vincoli.progetti_via er     --uscita /srv/energia/dati/fv_vincoli/progetti_via_er.sqlite   --cache /srv/lavoro/fv_vincoli_tmp/progetti_via/er     # ~10 min
python -m fv_vincoli.progetti_via puglia --uscita /srv/energia/dati/fv_vincoli/impianti_fer_puglia.sqlite                                                    # ~1 min
python -m fv_vincoli.concorrenza 15.90 41.27 /srv/energia/dati/fv_vincoli        # prova: numeri attorno a un punto
```

Aggiornamento consigliato: una volta al mese, come Econnextion.

### Decisioni di Paolo (02/12/2026)

1. Pesi di maturità: tolti (D1); VIA favorevoli di più di 5 anni ed esito non noto in righe a parte (D2).
2. Lettere per la licenza: MASE, Regione Emilia-Romagna (ViaVas), Regione Puglia (anagrafe FER) (D3, lettere a parte);
   Piemonte (SIVIA) e Liguria in DA_FARE.
3. Concorrenza nel CSV: sì, solo numeri aggregati (D4).

## Strumenti dell'analista (tappa 5)

Tappa 5, 01/12/2026 (senza «Disegna un vincolo», che diventa una tappa 6 eventuale, decisione di Paolo). Codice in
`fv_vincoli/analisi.py` (funzioni sotto il commento «tappa 5»), rotte in `fase4-server/servizio/fv_vincoli.py`, relazione
in `fase4-server/servizio/fv_vincoli_relazione.py`, pagina in `fase5-sito/sito/fv_vincoli.js` e `fv-vincoli.html`.
Nessun archivio nuovo: **niente da fare sul server** oltre al solito aggiornamento del codice.

### 1. «Personalizza»: effetti scelti dall'utente

- Riquadro «Personalizza gli effetti dei vincoli» (sotto i parametri dell'area utile): per ogni **gruppo** e, aprendo il
  gruppo, per ogni **strato** un menu «come la lettura / come il gruppo», «esclude», «condiziona», «da verificare»
  («segnala»). Si possono cambiare solo gli strati che escludono, condizionano o segnalano in almeno una lettura (non le
  aree idonee né gli strati informativi). Lo strato prevale sul suo gruppo.
- Corpo della richiesta: `effetti_utente = {id strato o gruppo: "esclude" | "condiziona" | "segnala"}` (al più 80; id
  sconosciuto o effetto non cambiabile → 422). Nel contesto dei moduli: `ctx["effetti_utente"]`. Nel collegamento in forma
  compatta: `eu=natura2000.s~paesaggio.e` (`e`, `c`, `s`).
- `analisi.applica_scelte`: si applica **dopo la lettura** e **dopo** `idonee.classifica` (le aree idonee seguono la legge,
  non il criterio dell'analista), a tutte e due le letture, **mai sotto il minimo di legge** (D17, sotto): `effetto`,
  `effetto_prudente` e `letture[*]` diventano quello applicato, l'originale resta in `effetti_originali`. Passando a «esclude» la parte esclusa è quella della lettura che già
  escludeva (o tutta la parte coperta); passando a un effetto più lieve non esclude più niente.
- Risposta: `effetti_utente`, `parametri.effetti_utente`, `scelte_analista` (una riga per strato toccato: chiave usata,
  effetti nelle due letture, scelto, `applicato` e `bloccata` per lettura, `legge` = {origine, effetto, norma},
  `differenza` per lettura e `differenza_lettura`, esito, `avviso`), `avvisi_scelte`. Nella pagina tabella «Scelte
  dell'analista» sotto il giudizio (colonne «Applicata» e «Minimo di legge», avvisi); nel PDF sezione «Scelte
  dell'analista»; nel CSV una sezione.
- **Effetti di legge e decisioni (decisione di Paolo, 02/12/2026, D17)**: tolta la regola «al più critico» (`VIETANO`,
  `SENZA_TETTO`, `TETTO_SCELTE`, `NOTA_TETTO`, `tetto_giudizio`). Ogni strato del registro ha `origine_effetto` («legge» o
  «decisione»; più `effetto_legge` e `norma_effetto` quando il minimo di legge è più lieve dell'effetto della lettura
  «norma»): `fv_vincoli.legge(strato)`, `analisi.minimo_legge(esito, strato)`. Una scelta sotto il minimo di legge vale
  solo fino a quello (con la sua parte esclusa: `_geom` della lettura «norma» o `_geom_legge` dell'esito) o è ignorata,
  sempre con l'avviso; la rotta non dà 422 per questo. Pagina: lucchetto con la norma, opzioni sotto il minimo spente,
  menu spento per gli strati che escludono per legge in tutte e due le letture (`/info`: `origine_effetto`,
  `effetto_legge`, `norma_legge`, `bloccato`). Classificazione di tutti gli strati e casi dubbi: § «Effetti di legge e
  decisioni» qui sotto.

### 2. Area utile scaricabile (GeoJSON)

- Già c'era (agente E) per il solo scenario scelto; ora un **elemento per scenario** (FV a terra, agrivoltaico) della
  lettura scelta, solo dove la geometria si può dare (V3: tutti gli strati che la tagliano mostrabili, senza stime). Ogni
  area ha `tagliata_da` (strato, nome, licenza, attribuzione, mostrabile) e `motivo_non_scaricabile`; la risposta ha
  `proprieta_area_utile` (particelle, parametri, fonti, attribuzione del catasto, avvertenza).
- Proprietà di ogni elemento: scenario, lettura, particelle, superficie del terreno e utile, quota, potenza, ha/MWp, margine,
  pezzo minimo, pendenze, SIN, effetti scelti, strati che la tagliano, fonti, attribuzioni, licenza, avvertenza, versione.
  La FeatureCollection ha `licenza` e `non_inclusi` (scenari tolti con il motivo). `analisi.area_utile_geojson(esito,
  lettura)` (Python, per prove e riga di comando) e `geojsonUtile()` della pagina sono gemelle.
- Licenza **CC BY 4.0** (decisione di Paolo); **CC BY-SA 4.0** quando lo è la relazione, cioè solo se uno strato CC BY-SA
  (alluvioni ISPRA, IFFI) trova qualcosa (decisione di Paolo, 02/12/2026, D16: GeoJSON allineato). Pulsante spento con la spiegazione sotto (`#motivo-utile`, anche nel
  `title`); nel PDF la voce «Area utile in GeoJSON» dice se si scarica e perché no.

### 3. Confronto tra terreni

- Ogni analisi riuscita entra nella tabella «Confronto tra i terreni analizzati» (al più 5, **solo in memoria** finché la
  pagina è aperta: la pagina non usa archivi del browser). La stessa analisi (stesse particelle e parametri) sostituisce la
  vecchia. Colonne: terreno (potenza, scelte dell'analista), superficie, utile a terra, utile agrivoltaico, classe
  d'idoneità, giudizio (nella lettura scelta), impianti nella fascia scelta (menu; predefinita 5 km o la più lontana),
  distanza dalla cabina primaria; «×» toglie una riga, «Svuota il confronto».
- Casella «Aggiungi alla relazione (PDF) l'appendice «Confronto»»: il corpo della relazione porta `confronto` (i corpi delle
  altre analisi, al più 4) e `confronto_fascia_km`; il server **rifà** le analisi (nel PDF mai numeri presi dal browser),
  peso 5 per analisi nel limite per IP; un'analisi che non riesce resta in tabella con l'errore. `analisi.riga_confronto`
  (Python) e `rigaConfronto` della pagina sono gemelle. Più particelle della stessa analisi restano un terreno solo.

### 4. Relazione: le tre domande più chiare

Copertina (giudizio, mappa) → **Indice** con i numeri di pagina e i segnalibri del PDF → **«In breve: le tre domande»**
(una pagina: per ciascuna domanda risposta, semaforo e al più 6 punti, da `analisi.risposte_domande`, anche nella risposta
come `risposte[lettura]` e nella pagina nel riquadro «In breve») → «Scelte dell'analista» (se ci sono) → dettagli
«1. Si può fare?» (pagina nuova), «2.», «3.» → verifiche non fatte, avvertenza → «Appendice – Confronto» (se chiesta).
In `report.py` due campi nuovi di `Sezione`, validi solo nel PDF: `nuova_pagina` e `indice` (segnaposto dell'indice di
fpdf2); gli altri formati li ignorano.

### Prove

```bash
P=/home/claude/wt/venvE/bin/python
$P -m pytest -q fase18-fv-vincoli/tests/test_strumenti_analista.py          # 6 prove
(cd fase4-server && $P -m pytest -q tests/test_fv_vincoli_t5.py tests/test_report.py)
(cd fase5-sito && $P -m pytest -q tests/test_fv_vincoli_t5_browser.py)      # Chromium, ?prova=1
```

### Decisioni di Paolo (02/12/2026)

- Regola prudente «al più critico»: tolta, sostituita dagli effetti di legge non modificabili (D17).
- GeoJSON CC BY-SA 4.0: solo quando lo è la relazione (D16).
- Parchi: `aree_protette` esclude in tutte e due le letture (V5), come decisione con il minimo di legge «condiziona» (D17).

## Allegati della relazione (D9)

Decisione di Paolo, 02/12/2026 (D9), ramo `claude/fv18-allegati`. Ogni relazione PDF termina con tre allegati, ognuno su
una pagina nuova, dopo l'avvertenza e l'eventuale appendice «Confronto» (poi il solo elenco «Fonti e attribuzioni» che
`report.py` mette in fondo a ogni documento). Testi e voci in **`fv_vincoli/allegati.toml`** (dati), logica in
**`fv_vincoli/allegati.py`** (solo libreria standard: lo usa anche l'api). Niente citazioni lunghe di norme (parafrasi),
niente dati GME/EEX.

- `allegati.allegati(esito, strati) -> {"versione", "regione", "legislazione", "verifiche", "licenze", "rischi"}` (`rischi`, Allegato 4, dal 10/12/2026); `analizza` lo
  mette nella risposta come `allegati` (`analisi.calcola_allegati`, protetto: se non riesce l'analisi va avanti) e la rotta
  lo ricompone dopo aver aggiunto comune e particelle (per «Comune di X» in «A chi chiedere»).
- **Allegato 1 – Nota sulla legislazione regionale** (`legislazione`): per la regione del terreno legge sulle aree
  idonee, stato (in vigore, impugnata, approvata non pubblicata, progetto), ricorsi e sentenze, piano paesaggistico,
  piani di bacino vigenti, piani adottati in salvaguardia, Autorità di bacino distrettuale, data di verifica e
  **affidabilità del testo** (fonte primaria letta / fonte secondaria / informazione generale da verificare); tabella del
  **valore legale delle cartografie** usate nell'analisi (ufficiale, adottato in salvaguardia, ricognitivo, tecnico,
  indizio, amministrativo: campo `valore_legale` del registro o regole `[[valore_legale]]` del TOML; nel PDF per nome solo
  gli strati che trovano qualcosa, gli altri contati); parte nazionale in breve (art. 11-bis D.Lgs. 190/2024 e c. 2,
  sentenze 127, 156, 184 e 197/2026, art. 11-quater e regimi, Codice dei beni culturali, PAI/PGRA, L. 353/2000).
  **Regioni con testo specifico: tutte e 20** (`idonee.REGIONI`): Emilia-Romagna, Puglia, Basilicata, Umbria (con modulo
  regionale, dalle ricerche ER_*, T3b, UCP); le altre 16 dalla tabella del § 4 di `ricerche/C_aree_idonee_normativa.md`
  (legge e stato al 30/11/2026). **Verifica del 02/12/2026** (decisione di Paolo, ramo `claude/fv18-regioni-allegato1`,
  `ricerche/REGIONI_ALLEGATO1.md`): per queste 16 regioni e per la Basilicata piano paesaggistico (stato, estremi,
  aggiornamenti, salvaguardia), Autorità di bacino distrettuale e piani vigenti o adottati in salvaguardia, stato delle
  leggi sulle aree idonee riletti sulle fonti ufficiali, con fonti e date; campo **`ancora_da_verificare`** per regione
  (vuoto se tutto è confermato), esposto in `legislazione.ancora_da_verificare`: il PDF non dice più «informazioni
  generali» ma «Da verificare presso la Regione: …» solo per quello che manca. Novità trovate: PAI dissesti
  dell'Appennino settentrionale approvato (DPCM 29/01/2026), PAI distrettuali frane e idraulico dell'Appennino centrale
  adottati in salvaguardia (26/05/2026), variante PAI frane della Sardegna (16/12/2025), D.A. 25/GAB/2026 sui piani
  paesaggistici siciliani, L.R. Marche 4/2024 in vigore; PPR della Basilicata non approvato né adottato. Regione non
  riconosciuta: testo generico onesto (`[generica]`).
- **Allegato 2 – Verifiche non fatte automaticamente** (`verifiche`): dall'esito concreto, per categoria (strati non
  disponibili per questa analisi con il motivo, la fonte e a chi chiedere; dati con copertura parziale; controlli senza
  dati aperti; criteri che dipendono dal progetto o dalla proprietà; letture e stime di EuGEnio da confermare), poi
  «Restano da verificare in ogni caso». Voci `[[verifica]]` del TOML con `regioni`/`escludi` e condizioni `quando`
  (`sempre`, `presente:`, `trovato:`, `non_disponibile:`, `letto:`, `testo:<id>:<parole>`, `agrivoltaico`, `cer`,
  `idonea`, `cumulo`, `via_a_parte`, `senza_modulo`, `legge_regionale`); `strati` = strati «non disponibili» che la voce
  assorbe (li cita invece di ripeterli). Dentro: CDU, usi civici (testo secondo l'esito), MT/BT, gasdotti, acquedotti,
  catasto incendi comunale, art. 142 c. 2, fasce stradali e ferroviarie (fuori ER), DPA, ENAC, perimetri dei siti,
  requisiti dell'area idonea, agrivoltaico, CER, MWp stimati (D18), VIA a parte (D2), minimo di legge (D17); ER: D13
  (centri abitati), variante PAI 2025 (D12) e terreni fuori dalle UoM, PTPR (D15), PS267 (D11), siti aperti (D14),
  colture certificate, mappatura e SAU, tavola dei vincoli, vincolo idrogeologico, demanio idrico; Puglia: coni visuali
  (D19.5), artt. 81–82 (D19.7), agrivoltaico (D19.6), soglie 4.4.1 (D19.4), doline e RER (D19.1–2), NTA 2015 (D19.8),
  contesti nuovi, aree agricole di pregio e habitat (L.R. 26/2026), PAI 2022; Basilicata: PAI e vincolo idrogeologico;
  Umbria: WebGIS e sentenza attesa (D8), PAI del Tevere; regioni senza modulo: piano paesaggistico, PAI del distretto,
  legge regionale non applicata. Nella pagina e nel **CSV** (sezione «Allegato 2 – Verifiche non fatte
  automaticamente»; `allegati.righe_csv` è la gemella Python).
- **Allegato 2 nel PDF per ufficio** (decisione di Paolo, 02/12/2026, risposta B): le voci si raggruppano per ufficio o
  ente da interpellare (`verifiche.uffici`, `allegati.per_ufficio`; righe del PDF `allegati.righe_uffici`): una riga per
  Comune, Provincia, Regione, Ente parco, Soprintendenza, Autorità di bacino, MASE/ISPRA, gestori di reti e
  infrastrutture, ENAC, GSE/Terna, autorità VIA, professionisti (regole `[[ufficio]]` del TOML, in ordine di stampa).
  L'ufficio di una voce è il primo nominato nel suo «a chi chiedere» (`allegati.ufficio_di`: parole a inizio di parola,
  a pari posizione la più lunga); gli altri nominati vanno in «anche: …» (`breve`). Per gruppo: numero e nomi brevi
  delle voci (`nome_breve`: via le parentesi lunghe), **perché** deduplicato col conteggio (per gli strati il motivo
  dell'esito, per le altre voci la categoria in breve, `[categorie_brevi]`; gli strati assorbiti da una voce; le
  decisioni citate), **cosa chiedere** deduplicato (campo `chiedere` di ogni `[[verifica]]`, `chiedere_strati`
  dell'ufficio per gli strati non disponibili). Pagina (riquadro) e CSV restano per voce, con motivo completo, fonte e
  indirizzo. Pagine dell'allegato 2 nei tre casi di prova (Verucchio, Murgia, Tavullia): **5, 5, 4 → 2, 2, 2**.
- **Fonti di altre regioni** (02/12/2026): gli strati nazionali con fonti solo regionali (`copertura` = elenco di
  regioni: vincolo idrogeologico, incendi regionali, siti contaminati del SIT Puglia) hanno nel registro
  `fonte_altrove`; fuori dalle regioni coperte (`allegati.fuori_copertura`) l'allegato 2 cita quella al posto di fonte e
  url, con il motivo «per <regione> EuGEnio non ha ancora un dato aperto di questo strato», e «Fonti e attribuzioni»
  (`analisi._fonti`) non elenca le fonti regionali degli strati non disponibili.
- **Allegato 3 – Nota sulle licenze** (`licenze`): licenza della relazione (CC BY 4.0; CC BY-SA 4.0 solo se uno strato
  CC BY-SA trova qualcosa, D16) con gli obblighi di chi riusa; dati mostrati per licenza (con catasto e ortofoto AGEA);
  dati solo come numeri aggregati e perché (Terna/Econnextion, portali VIA, SIT Puglia; solo se hanno contato qualcosa
  vicino al terreno); dati usati nei calcoli e mai mostrati (`mostrabile = false` del registro o dell'archivio: SITAP,
  Vincoli in Rete, IBA, Ramsar, fasce della variante PAI, SIT Puglia…) con l'esito sul terreno; note: asterisco TZ-SAM
  (CC BY-NC), ODbL, retino unico, MWp stimati dalla superficie (D18).
- Pagina: riquadro a scomparsa «Allegati della relazione» sotto le verifiche non fatte (`allegatiPagina`), CSV con
  l'allegato 2.
- Prove: `tests/test_allegati.py` (7: testi di tutte le regioni con la verifica del 02/12, ER, Puglia, Marche/Piemonte/regione ignota, analisi,
  fonti regionali fuori regione, allegato 2 per ufficio); `fase4-server/tests/test_fv_vincoli_allegati.py` (5: rotta →
  PDF che termina con i tre allegati, PDF ER, Puglia, regione senza modulo, allegato 2 per ufficio);
  `fase5-sito/tests/test_fv_vincoli_browser.py` (riquadro e CSV). PDF di prova con dati veri delle tappe (Verucchio,
  Murgia, Tavullia): `/home/claude/dati_tappe/ALL/relazione_{er,puglia,marche}.pdf`; dopo le rifiniture del 02/12/2026
  `/home/claude/dati_tappe/RIF/dopo/relazione_{er,puglia,marche}.pdf` (prima: `RIF/prima/`; fuori dal repository;
  script `prova_allegati.py`, pagine con `misura.py`).
- **Server**: niente archivi nuovi; basta l'aggiornamento del codice (`aggiorna_da_github.sh`). Prova: «Scarica la
  relazione (PDF)» → le ultime pagine prima di «Fonti e attribuzioni» sono «Allegato 1 – Nota sulla legislazione
  regionale», «Allegato 2 – Verifiche non fatte automaticamente», «Allegato 3 – Nota sulle licenze».
- Da aggiornare a mano quando cambia qualcosa: `allegati.toml` (date `verificata` per regione, stato delle leggi, sentenze
  attese: Umbria, Puglia al Consiglio dei ministri, L.R. ER 15/2026, Toscana da pubblicare; dalla verifica del 02/12:
  Liguria L.R. 12/2026 e Abruzzo L.R. 34/2026 al Consiglio dei ministri, revoca formale del piano paesaggistico di Palermo,
  approvazione della variante PAI frane della Sardegna, DPCM dei PAI distrettuali dell'Appennino centrale, proposte di
  legge di Marche e Veneto, campo `ancora_da_verificare`).
- Il riquadro della pagina (`allegatiPagina` in `fase5-sito/sito/fv_vincoli.js`) non mostra ancora
  `ancora_da_verificare`: proposta per il coordinatore (una riga), non fatta qui.


## Scheda riassuntiva, pendenza per fasce, producibilità e registro dei rischi (10/12/2026)

**Norme delle condizioni controllate** (10/12/2026, Claude su richiesta di Paolo, sulle fonti): art. 11-bis c. 2 D.Lgs.
190/2024 nel testo della L. 4/2026 (eccezioni agrivoltaico art. 4 c. 1 lett. f-bis con l'80 % della produzione lorda
vendibile asseverato, CER art. 31 D.Lgs. 199/2021 con collegamento concreto, PNRR/PNC), art. 5 D.P.R. 357/1997 come
sostituito dal D.P.R. 120/2003, art. 13 L. 394/1991 (aree protette nazionali), art. 10 L. 353/2000 (15 e 10 anni),
artt. 49 e 60 D.P.R. 753/1980 (30 m), art. 338 R.D. 1265/1934 (200 m, modificato dalla L. 199/2025), art. 8 D.Lgs.
34/2018, artt. 21, 45, 142 e 146 D.Lgs. 42/2004. Da ricontrollare a ogni modifica del Testo unico FER.

Richiesta di Paolo del 10/12/2026, ramo `lavoro/vincoli`. **Solo presentazione e calcoli nuovi**: regole, effetti e classi
dei vincoli (decisioni del 30/11 e del 02/12, `CONTRATTO.md`) non cambiano; il giudizio sintetico resta quello di
`analisi.giudizio`. Nessun dato di prezzo o di mercato: la producibilità è solo energia.

### 1. Pendenza per fasce (`sole.fasce_pendenza`, `sole.pendenza`)

- Stessa lettura del DTM degli esiti di pendenza (copia in memoria: nessuna lettura in più). `analisi_terreno` tiene le
  pendenze dei punti della griglia (chiave privata `_pendenze`) e ripartisce la superficie in fasce **0–5, 5–10, 10–15,
  15–20 e oltre 20 %**; i confini delle **soglie scelte** dall'utente (`pendenza_norma_pct`, `pendenza_prudente_pct`,
  predefinite 20 e 15 %) si aggiungono ai confini (es. soglia 12 % → 10–12 e 12–15 %), così la parte oltre la soglia è
  esattamente una somma di fasce. Fascia (da, a]: pendenza maggiore di `da` fino ad `a` compreso, come la parte ripida
  degli esiti (`pendenza > soglia`).
- Nella risposta dell'analisi: chiave `pendenza` = `{disponibile, quota_media_m, quota_min_m, quota_max_m,
  pendenza_media_pct, pendenza_p90_pct, esposizione_prevalente, fasce: [{da, a, etichetta, quota, area_m2, ettari,
  oltre_norma, oltre_prudente, oltre_lettura}], soglia_norma_pct, soglia_prudente_pct, soglia_lettura_pct,
  oltre_lettura_m2, oltre_lettura_quota, …, fonte, licenza, attribuzione, nota}`; attribuzione del DTM dal registro
  (strato `pendenza_area_utile`: «HR-DTM-5m – CNR-IRPI, v1.3 (CC BY 4.0); DTM regionali; Copernicus DEM GLO-90»).
- Pagina: sezione «Si può fare?», «Pendenza del terreno» con barra orizzontale (fasce oltre la soglia della lettura in
  rosso; la pagina ricalcola l'evidenza se l'utente cambia lettura) e tabella. Relazione: sezione 1, tabella «Superficie per
  fasce di pendenza» con le celle in rosso oltre la soglia.

### 2. Scheda riassuntiva per tema (`analisi.scheda_riassuntiva`)

Una riga per ciascuno degli otto temi (`TEMI_SCHEDA`): vincoli paesaggistici e culturali, aree protette e Natura 2000,
rischio idrogeologico/alluvioni/frane, pendenza, uso del suolo e zona agricola, aree idonee, rete e cabina primaria più
vicina, impianti esistenti/concorrenza/cumulo. Esito nelle **classi e coi colori già esistenti** (V4): idonea, idonea da
confermare, da verificare, non idonea, ordinaria, e una frase breve. Regole di presentazione (dagli esiti nella lettura):

| Esito | Quando |
|---|---|
| non idonea | la parte del terreno che resta libera dal tema (o dalla pendenza oltre la soglia) è più piccola del pezzo minimo del giudizio (20 % della superficie necessaria, almeno 2.000 m²): decisione di Paolo del 10/12/2026 (scelta B), così scheda e giudizio non si contraddicono; per tema si prende la quota esclusa più grande fra i suoi strati; zona agricola con FV a terra vietato (scenario a terra); classe «non_idonea» delle aree idonee |
| da verificare | esclusione parziale, condiziona o «da verificare» sul terreno, esclude/condiziona vicino, tutti gli strati del tema non disponibili, saturazione rossa/arancione della cabina, impianti o MW in iter nella fascia più vicina |
| idonea da confermare | nessuna interferenza ma qualche strato non disponibile; eccezione agricola da confermare; classe delle aree idonee |
| idonea | nessuna interferenza con tutti gli strati del tema disponibili |
| ordinaria | solo informazione (rete senza criticità, cumulo senza impianti vicini; classe «ordinaria» delle aree idonee) |

Paesaggio e beni culturali non verificati: al più «da verificare» (come `MOTIVO_PAESAGGIO`). Nella risposta: `scheda` =
`{"norma": [...], "prudente": [...]}` con `{id, tema, classe, classe_testo, frase}`. Pagina: subito sotto il giudizio
sintetico (`#scheda-riassuntiva`); relazione: prima pagina, sotto i cartellini, tabella con la cella dell'esito colorata
(`report.Tabella.colori`, PDF e Word) e la nota «riassume gli esiti e il giudizio sintetico, non li sostituisce».

### 3. Producibilità stimata (`sole.da_era5`, `sole.piano_giornaliero`)

- **Fonte**: storico giornaliero del comune già sul server (`giornaliero.parquet`, `servizio.meteo.storico_giornaliero`:
  ERA5 corretto verso ICON, dal 2015, aggiornato anche da ERA5 su S3 dall'08/12/2026), radiazione globale e diffusa
  giornaliere (`rad_globale_kwh_m2`, `rad_diffusa_kwh_m2`), temperatura media e massima. Media degli **ultimi 10 anni
  completi** (almeno 360 giorni; gli anni con qualche giorno mancante riportati a 365). Licenza: elaborazione EuGEnio su
  dati Open-Meteo.com, CC BY 4.0.
- **Ipotesi dichiarate** (le stesse della fase 17, `cer_fv_calcolo.produzionePerKwp`, che usa il clima del server e non
  PVGIS): impianto fisso a terra, moduli a **30° verso sud**, perdite di sistema **14 %**, coefficiente di temperatura
  −0,29 %/°C, NOCT 43 °C (modulo medio di oggi, dal 30/12/2026; prima −0,37 e 45), albedo 0,2 e coefficiente **0,98** (prima 0,965) per riflessione del vetro, spettro e poco sole come
  PVGIS (`COEFF_VETRO_POCO_SOLE`, prova di coerenza in fase 20). Il calcolo della fase 17 è nel browser e orario (Perez); qui, sul server e su 10
  anni giornalieri, il piano dei moduli si ottiene con il modello isotropo di **Liu e Jordan** e il rapporto giornaliero
  della diretta di **Klein (1977)** (Duffie e Beckman, § 2.19); senza la diffusa, frazione diffusa di Erbs (1982); la
  temperatura delle celle dalla media delle ore di luce (media tra temperatura media e massima del giorno). Ordine di
  grandezza su storici sintetici: 1.215 kWh/kWp a 46° N, 1.590 a 38° N.
- **Ripieghi**: senza lo storico del comune (comune fuori dall'archivio, riga di comando sull'host) PVGIS come prima, poi la
  radiazione oraria × 0,87, poi la stima per latitudine dell'analisi; il metodo lo dice sempre.
- Nella risposta `sole`: `kwh_kwp`, `mwh_anno` e `energia_mwh_riferimento` (potenza di riferimento, predefinita 999 kWp),
  `energia_mwh_installabile`, `kwh_kwp_mensili`, `kwh_kwp_annui`, `variabilita_annua_kwh_kwp`, `ghi_kwh_m2`,
  `irradiazione_piano_kwh_m2`, `inclinazione`, `orientamento`, `perdite_pct`, `anni`, `n_anni`, `metodo`, `fonte`,
  `nota` = «Stima indicativa, non sostituisce un calcolo di producibilità.» (sempre, anche nei ripieghi). Pagina e
  relazione (sezione 3, «Producibilità stimata») mostrano tutto con la nota. Niente prezzi, niente ricavi.

### 4. Allegato 4 – Registro dei rischi (`allegati.registro_rischi`, `allegati.righe_registro`)

- Sul modello dei documenti di due diligence: una riga per ogni strato che **esclude, condiziona o è da verificare** sul
  terreno (o vicino, se esclude o condiziona: stessa regola del giudizio), più le aree idonee (classi «non_idonea»,
  «da_verificare», «idonea_da_confermare») e la zona agricola (FV a terra vietato, eccezione da confermare, da verificare)
  quando sono condizioni. Colonne: **rischio** in parole semplici (nome dello strato, quota coperta o distanza, elementi),
  **fonte** (strato, fonte e licenza), **norma** (campo `norma`/`norma_legge` dell'esito o del registro), **effetto**
  (esclude, condiziona, da verificare), **condizione per procedere** e **ufficio da interpellare**.
- Condizioni in `allegati.toml`, `[[condizione]]` per id di strato (prefissi con «*») o per gruppo (es. autorizzazione
  paesaggistica art. 146, valutazione d'incidenza, nulla osta dell'ente parco, parere dell'Autorità di bacino, vincolo
  idrogeologico, catasto incendi, verifica in loco); per «esclude» la condizione comincia con «Tenere la parte coperta fuori
  dall'impianto (è già tolta dall'area utile)». `[[condizione_idoneita]]` e `[[condizione_agricolo]]` per le righe delle
  aree idonee e della zona agricola. Ufficio con le stesse regole `[[ufficio]]` dell'Allegato 2 («vedi anche Allegato 2»
  quando lo stesso ufficio vi compare); righe ordinate per ufficio e gravità.
- Numerazione: dopo i tre allegati D9, che non cambiano numero; nella risposta `allegati.rischi` = `{titolo, introduzione,
  nessuno, lettura, righe, letture: {norma, prudente}}`. Relazione: pagina nuova dopo l'Allegato 3
  (`fv_vincoli_relazione.sezione_registro`, cella «Effetto» in rosso per «esclude», ambra per gli altri); allegati di una
  versione precedente senza `rischi`: il registro si calcola nella relazione. Pagina: nel riquadro «Allegati della
  relazione», nella lettura scelta.

### Prove

`tests/test_scheda_pendenza_rischi.py` (12: fasce su un DTM sintetico a strisce, confini delle soglie, scheda con tutti i
temi nelle due letture e classi dagli esiti, registro con una riga per elemento e condizione non vuota, righe di aree
idonee e zona agricola, testi del TOML senza dati di mercato, producibilità 1.100–1.700 kWh/kWp a quattro latitudini, storico
prima di PVGIS, anni incompleti e diffusa mancante); `test_allegati.py` (chiave `rischi`); fase 4
`tests/test_fv_vincoli_scheda.py` (scheda in prima pagina del PDF, Allegato 4 dopo il 3, Word con le celle colorate,
`report.Tabella.colori`, blocchi di pendenza e producibilità) e `test_fv_vincoli_allegati.py` (quattro allegati); fase 5
`test_fv_vincoli_browser.py` (scheda sotto il giudizio con otto temi colorati, barra e tabella delle fasce, producibilità con
la nota, registro negli allegati).

**Sul server** non serve nulla di nuovo: lo storico giornaliero (`giornaliero.parquet`) e il DTM ci sono già; nessuna rotta
nuova, limiti invariati (la relazione e il confronto non contano come valutazioni). Il collegamento della pagina non ha
scelte nuove.

## Tappa 1 – nucleo con dati aperti, prove su dati veri (01/12/2026)

Ramo `claude/fv18-tappa-t1`. Prima prova su **archivi veri** (finora solo campioni sintetici): archivi costruiti nel
workspace con i comandi dei moduli e ritagliati su due zone (Murgia, 40,80 N 16,45 E; Rimini/Valmarecchia, 44,02 N
12,45 E), cinque particelle vere dal WFS catastale analizzate con 800 kWp e CER e con 5 MWp senza CER, nelle due letture,
con la relazione PDF. Risultati, controlli a mano e decisioni da prendere:
[`ricerche/T1_prove_dati_veri.md`](ricerche/T1_prove_dati_veri.md). Procedura per il server:
[`../AGGIORNAMENTO_2026-12-04.md`](../AGGIORNAMENTO_2026-12-04.md) (parte B, gruppo B1) (passi V1–V14, **dopo** i passi AI1–AI37 delle altezze).

Correzioni (prove nuove in `tests/test_tappa1.py`):
- `scaricatori.leggi_vettoriale` legge i file vettoriali in **una sola passata** a blocchi di 20.000 (flusso Arrow di GDAL,
  `pyogrio.raw.open_arrow`, funzione `_blocchi_vettoriali`). Prima leggeva a pagine con `skip_features`: senza filtro
  rileggeva il FileGDB delle frane 53 volte per classe; con il filtro (`where`) il driver OpenFileGDB **ridava sempre la
  stessa pagina** (provato sul file vero il 02/12/2026: per P4 8 pagine con gli stessi 20.000 poligoni, 160.000 letti e
  20.000 distinti su 148.294). Gli archivi di tutta Italia costruiti così erano sbagliati (poligoni distinti: P4 20.000
  su 148.294, P3 246.912 su 267.808, P2 99.259 su 387.312, P1 20.000 su 223.582, solo AA completo); i ritagli delle due
  zone di prova no (meno di 20.000 poligoni per classe, un blocco solo). Ricostruiti con la correzione: poligoni letti
  per classe uguali al conteggio del FileGDB con lo stesso filtro, nessun WKB ripetuto; prove di regressione
  `test_regressione_filegdb_filtrato_a_piu_blocchi` (FileGDB sintetico, 21.000 elementi filtrati su 42.000: con il codice
  di prima 31.000 letti con doppioni) e `test_regressione_frane_pai_blocco_piccolo`;
- `strati_infrastrutture`: aree di servizio «autostradali» solo entro 100 m da un'autostrada (`solo_aree_autostradali`);
  nuovo strato **`linee_elettriche_at`** (power=line/cable ≥ 40 kV, «segnala», vicino 100 m: `linea_at`, `linea_aat`
  ≥ 220 kV, `cavo_at`); `costruisci --pbf A B …` legge più estratti (es. regionali) senza doppioni ai confini;
- `regole_idonee.toml`: ruolo `impianti_fv` = `impianti_fv_osm` + `impianti_fv_tzsam` (la lett. a era sempre «strato non
  presente»); i due archivi e le linee AT tra le fonti non ufficiali;
- registro: pendenza, esposizione, uso e consumo di suolo, cave `mostrabile = true` (CC BY 4.0; prima nascondevano la
  superficie utile di quasi ogni terreno in collina come se avessero una licenza chiusa);
- `sole._pvcalc`: secondo tentativo dopo un errore di rete di PVGIS; `intorno.cumulo_fasce` (ripiego senza il modulo
  dell'agente D) dà anche la cabina primaria più vicina;
- `python -m fv_vincoli analizza`: moduli del server della fase 4 se importabili (DTM regionali → HR-DTM-5m → Copernicus,
  PVGIS con la copia su disco, cabine dalla tabella di raccordo e saturazione), altrimenti PVGIS diretto e cabine
  dall'archivio `stazioni_elettriche`; comune e regione dal centro del terreno; `--punto LON,LAT`, `--pdf FILE`,
  `--uscita FILE`, `--pendenza-norma`, `--pendenza-prudente`, `--sin-non-idonei`, `--senza-server`; risposta come la rotta
  (particelle, comune, gruppi, avvertenza). `requirements.txt`: fastapi, fpdf2, pillow (per i moduli del server e il PDF).

Dal workspace **non** rispondono: EEA (Natura 2000, aree protette), MASE (ripiego), groupware e SDI di ISPRA (uso e
consumo di suolo), Geofabrik e overpass-api.de (usati openstreetmap.fr e ovp.dresel.systems): quegli archivi si
costruiscono solo sul server.

### Pesi e tempi misurati (aggiorna il § 5 del piano)

Misure del 01/12/2026 nel workspace (4 CPU); «regioni» = Puglia + Basilicata + Emilia-Romagna + Marche (61.500 km², estratti
OSM di 460 MB contro 2,58 GB dell'Italia: fattore ~5,6); «zone» = i due ritagli di prova (~2 × 5.500 km²).

| Archivio | Elementi (zone / regioni) | Peso zone | Peso regioni o Italia (misurato) | Stima Italia | Tempo di costruzione | Memoria |
|---|---|---|---|---|---|---|
| infrastrutture OSM (10 archivi) | 7.756 / 52.395 | 3,0 MB | 19 MB (regioni) | **~110 MB** | 57 s regioni → **~6 min** Italia (più ~10 min di scarico di 2 GB) | 2,2 GB regioni (Italia 3–4 GB stimati) |
| di cui `ferrovie` / `zone_industriali` / `autostrade` / `linee_elettriche_at` | 2.507 / 1.898 / 626 / 976 | 0,85 / 0,81 / 0,24 / 0,33 MB | 6,2 / 4,8 / 2,1 / 2,2 MB | ~35 / 27 / 12 / 12 MB | | |
| `impianti_fv_osm` | 546 / 3.396 | 0,41 MB | 2,2 MB (regioni) | **~8 MB** | 139 s regioni → **~12–15 min** Italia | 0,9 GB |
| `impianti_fv_tzsam` (Q1 2024) | 343 / 4.549 Italia | 0,27 MB | **3,3 MB (Italia)** | 3,3 MB | **4 s** (grezzo GeoPackage 33 MB) | 0,2 GB |
| `frane_pai_p4` | 5.324 | 6,3 MB | **157 MB (Italia, 149.106 elementi da 148.294 poligoni)** | 157 MB | **1,5 min** (Italia) | ~1,1 GB |
| `frane_pai_p3` / `p2` / `p1` / `aa` | 5.789 / 8.295 / 4.930 / 0 | 7,1 / 9,2 / 4,2 / 0 MB | **330 / 357 / 268 / 49 MB** (Italia; 269.088 / 388.972 / 225.372 / 33.769 elementi) | idem | 2 / 2 / 1,7 / 0,5 min | ~1,1 GB |
| frane PAI, totale | 24.338 | 26,9 MB | **1,16 GB** (Italia); grezzo: zip 789 MB + FileGDB 875 MB | 1,16 GB | **7–7,5 min** (≈ 2.400 poligoni/s) | ~1,1 GB |
| pendenza, producibilità | – | – | nessun archivio (DTM e PVGIS al momento) | – | 3–8 s per analisi | – |

Le frane di tutta Italia sono misurate (ricostruzione del 02/12/2026 dopo la correzione della lettura filtrata: le misure
del 01/12, 14 minuti per il P4, erano prese con la lettura di prima); poligoni per classe del file: P4 148.294, P3 267.808,
P2 387.312, P1 223.582, AA 33.088. Il nucleo della tappa 1 occupa quindi **~1,3 GB** in
`/srv/energia/dati/fv_vincoli` (più Natura 2000 e aree protette dell'EEA, ~0,1–0,15 GB secondo l'agente A) e chiede al
più **~3,5 GB** temporanei in `/srv/lavoro/fv_vincoli_tmp` (estratto OSM 2,6 GB, poi zip e FileGDB delle frane 1,7 GB,
uno dopo l'altro), cancellati alla fine. Rispetto al § 5 del piano (pericolosità ISPRA ~0,8 GB per frane, alluvioni e IFFI)
le sole frane pesano di più: il totale della fase 18 sale da ~3,5 a **~4–4,5 GB**.

Un'analisi completa dalla riga di comando: 6–14 s (DTM remoto e PVGIS), 14–34 s con la relazione PDF e le ortofoto.

Prove di V16 rifatte il 02/12/2026 con le frane di **tutta Italia** ricostruite (e infrastrutture e impianti delle quattro
regioni): Rimini (`--punto 12.475407,44.079422`, particella H294_004200.701, 54.880 m², «da verificare», 19 s con il PDF)
e Gravina (`--punto 16.45426,40.82383`, E155_010700.510, 3.985 m², «critico», 10 s) danno gli stessi risultati delle prove
sui ritagli; anche R3 (Verucchio, metà in frana P3: 5.807 m², 54 %; P4 a 46,6 m). Dettagli in
[`ricerche/T1_prove_dati_veri.md`](ricerche/T1_prove_dati_veri.md), § 7.

## Confronto con le relazioni professionali AUSL (04/12/2026)

Passo 1 della pubblicazione: due studi CSI per AUSL Romagna (Coriano fg. 20 p. 94; Ravenna sez. A fg. 101 p. 839)
confrontati con l'analisi della fase 18 su un riquadro Rimini–Ravenna. Esiti, decisione sulla P3 del PGRA III
ciclo e proposte in **`documenti/CONFRONTO_RELAZIONI_AUSL_2026-12-04.md`**. Difetti trovati e corretti:

| Dove | Difetto | Correzione |
|---|---|---|
| `regioni/emilia_romagna.py`, uso del suolo | il WFS dà al più 30.000 poligoni per richiesta senza dirlo: tessere troncate (0 cave, 0 impianti FV nel riquadro di prova) | `_tessera_uso_suolo`: una tessera con `numberReturned` ≥ 30.000 si divide in quattro (fino a 500 m di lato) |
| `regioni/emilia_romagna.py`, `c_rir` | i perimetri ARPAE arrivano senza geometria: archivio vuoto | ripiego sulle posizioni (strato 0, punti), nome «… – posizione (perimetro non disponibile)»; `scaricatori.geojson_arcgis` legge anche i punti |
| `scaricatori.pezzi`, `dissolvi` | `clip_by_rect` di GEOS crea un anello di 3 punti su poligoni validi quasi degeneri (boschi ER) | intersezione normale col rettangolo quando `clip_by_rect` fallisce; `dissolvi` ripara il risultato semplificato |
| `strati_paesaggio.fascia_costiera` | terra e mare proiettati non validi sulla costa romagnola («side location conflict»): si fermava tutto ambiente/paesaggio | `make_valid` di terre, terra e mare prima delle operazioni |
| `scaricatori._blocchi_vettoriali` | IFFI con la codifica nel `.cst` (ISO-8859-1), che GDAL non legge: UnicodeDecodeError | `codifica_shapefile`: codifica dal `.cst` quando manca il `.cpg` |
| registro, `er_natura2000` (nuovo) | EEA (503) e WFS del MASE in errore: Natura 2000 «non disponibile» | siti regionali dal WFS `areeprotette_natura2000` (strato `Siti_regionali`, già `SIC_ZPS_regionali`), CC BY 4.0, `sostituisce = ["natura2000"]`, ruolo `natura2000` delle aree idonee |
| `__main__._riga_particella` | GeoJSON con proprietà piatte: «foglio  particella» vuoti nella relazione | legge `foglio`, `particella`, `sezione`, `comune` anche al primo livello |

Prove: `tests/test_prova_ausl_2026_12_04.py` (8). Gli strati regionali ER sono ora **52** (`test_er.py`).

Nota sui comandi di prova con `--bbox`: `strati_ambiente costruisci` vuole `--dest` (la predefinita è quella del server);
`strati_rischi` usa `FV_VINCOLI_TMP` per i temporanei. Il WFS catastale dell'Agenzia il 04/12 rispondeva in più di 11
secondi: per rifare un'analisi conviene `--geojson` con le particelle già lette.

### Decisioni e aggiunte del 04/12/2026 (dopo il confronto)

- **Alluvioni (decisione di Paolo).** Le aree a pericolosità di alluvione P3 e P2 (ISPRA, PGRA vigente, PGRA III
  ciclo in salvaguardia, PAI Puglia) e le fasce PAI B e C (anche della variante 2025) **condizionano in tutte e due le
  letture**; la fascia A continua a escludere. Nel registro: `effetto = effetto_prudente = "condiziona"`,
  `origine_effetto = "legge"` e il campo nuovo `decisione` con il testo della scelta. Con questa decisione Ravenna passa
  da «non fattibile» a «fattibile con condizioni», come la relazione CSI.
- **Misure di salvaguardia del PGRA III ciclo.** Campi nuovi del registro `misure_titolo` e `misure` (elenco) su
  `er_alluvioni_pgra3_p1/p2/p3`: Delibera CIP AdBPo 11/2025 e Decreto SG 4/2026 artt. 6–10 (durata fino all'adozione
  del PGRA 2027–2033, DGR 1300/2016 intanto; art. 7 consapevolezza, riduzione della vulnerabilità, protezione civile;
  art. 8 reticolo principale; RSP; art. 9 aree costiere; art. 10 RSCM). La relazione (fase 4,
  `fv_vincoli_relazione.blocchi_misure`) le elenca nella sezione «2. Dove sono i vincoli?» per gli strati che toccano il
  terreno.
- **Linee MT di OpenStreetMap** (proposta 1): nuovo strato `linee_elettriche_mt` (power=minor_line e power=line sotto
  40 kV; i cavi, interrati o elicord, restano fuori perché non hanno fascia). «Segnala», `fascia_m = 7`, vicino 50 m;
  DPA dalle Linee guida di e-distribuzione, Allegato B: 4–7 m a semplice terna, 8–11 m a doppia terna. ODbL.
- **Linee DBTR senza tensione** (proposta 2): `er_dbtr.tensione_da_osm` cerca la stessa linea negli archivi OSM entro
  20 m. Se è MT la DPA diventa 7 m (prudente 11 m) e il nome dice «media tensione secondo OpenStreetMap»; se è AT
  restano 46/68 m; se non c'è, la nota dice che 46 m è il caso peggiore e che la linea (CTR 1977–1998) può non esistere
  più.
- **Stessa cabina primaria** (proposta 3): nella pagina, con la CER, campi facoltativi «Punto di consumo: indirizzo» e
  «Comune»; il browser trova il punto (ricerca del sito, `cerca_luogo.js`) e legge l'area convenzionale del GSE, il
  server (`confronto_consumo`, campo `consumo` di `POST /api/fv-vincoli/analisi`) risponde «stessa area convenzionale
  sì/no» e la relazione lo scrive tra i dati del terreno. Riga di comando: `--cer --consumo lon,lat` (servizio del GSE
  letto con `area_gse_nel_punto`). Il POD da solo non dice dove si trova l'utenza.
- **Cabina primaria più vicina dal ripiego OSM** (proposta 4): `gestore_di_rete` scarta le stazioni con un `operator`
  che non è un distributore o Terna (a Coriano «Hera Coriano», sottostazione di Hera Ambiente); senza `operator` la
  stazione resta, con gestore «non indicato in OpenStreetMap: da verificare».
- **Carte ISPRA** (proposta 5): l'area del groupware SINAnet è stata tolta (404 su tutta l'area, radice vuota) e non
  c'è un indirizzo nuovo; le pagine di ISPRA puntano ancora ai vecchi file. Ripiego possibile per le statistiche della
  fase 16: il file xlsx dei dati principali pubblicato da SNPA (fogli Comuni, Province, Regioni 2006–2025, struttura
  diversa: serve un adattatore). Per le carte raster di `strati_suolo` non c'è ripiego: da chiedere a
  consumosuolo@isprambiente.it.

Rifatte le analisi dei due terreni: Coriano e Ravenna «fattibile con condizioni» in tutte e due le letture; tutti e due
nella stessa area convenzionale del rispettivo ospedale (AC001E00771 Ceccarini, AC001E00797 S.M. delle Croci); a
Ravenna la linea MT di OSM attraversa il terreno («segnala»); a Coriano la cabina più vicina è Riccione
(e-distribuzione, 1,6 km) e la linea DBTR non ha corrispondenza in OSM (nota del caso peggiore). Prove nuove in
`tests/test_prova_ausl_2026_12_04.py` (13 in tutto) e `fase4-server/tests/test_fv_vincoli.py`.

## Abruzzo, Molise, Campania – lacune dei vincoli (18/12/2026)

Agente `sud-adriatico`, ramo `claude/2026-12-18-lac-sud-adriatico`. Le tre regioni non avevano un modulo regionale.
Ricerca del 18/12/2026 dal workspace (servizi provati con curl, licenze lette sulle fonti ufficiali); risultato:

| Regione | Strato (livello) | Fonte e licenza | Esito |
|---|---|---|---|
| Campania | `cam_vincolo_idrogeologico` (L5) | Geoportale Regione Campania, `server/rest/services/SIT/Cartografia_Tematica/MapServer/17` (139 poligoni, ~7.260 km²) | **CC BY 4.0**, mostrabile; condiziona (legge); `sostituisce = ["vincolo_idrogeologico"]` |
| Campania | `cam_reticolo_polizia_idraulica` (L1) | stesso servizio, strato 13 «Reticolo Idrografico» (26.010 tratti, nome o codice) | **CC BY 4.0**; esclude con fascia di 10 m (R.D. 523/1904 art. 96 lett. f, legge); `sostituisce = ["reticolo_polizia_idraulica"]` (strato nazionale da OSM dell'agente `nazionale-reticolo`) |
| Campania | `cam_ctr_elettrodotti` (elettrodotti) | CTR 2020 1:5.000, `federated/rest/services/Amministrativo/CTR2020/MapServer/3`, `tipo` 25130000 (9.651) e 25130200 (261) | **CC BY 4.0**; segnala, fascia 0, vicino 100 m; si somma alle linee OSM |
| Campania | PPR / PTR (L2) | cartella `PPR` del server federato: «Token Required»; `sit2.regione.campania.it` (PTR 2008) non risponde | Allegato 2 `cam_ppr` |
| Campania | siti contaminati (L8) | cartella `ARPAC`: «Token Required»; anagrafe e censimento del Piano regionale di bonifica solo in tabelle PDF (D.G.R. 831/2017 e agg.) | Allegato 2 `cam_siti_contaminati` |
| Campania | aree idonee (L3) | nessuna legge regionale (regola `nessuna_legge_campania`, invariata) | – |
| Abruzzo | PRP ed. 2004, vincoli ex L. 1497/1939 e 431/1985, tratturi, idrografia, linee elettriche (L1, L2, L4) | Geoportale (Cartanet): servizi WMS `catasto.regione.abruzzo.it:6080`, nessun download, «Licenza regionale» = **CC BY-NC 3.0** (PDF `Cartanet/get_license_pdf?tipo_licenza=Licenza regionale`); anche il portale opendata regionale pubblica in CC BY-NC | **NC: nessun archivio**; Allegato 2 `abr_geoportale_nc`, `abr_tratturi` |
| Abruzzo | vincolo idrogeologico (L5), siti contaminati (L8) | nessun perimetro aperto; anagrafe solo come elenchi nelle delibere (D.G.R. 59/2022) | Allegato 2 `abr_vincolo_idrogeologico`, `abr_siti_contaminati` |
| Abruzzo | aree idonee (L3) | L.R. 9/2026 mod. L.R. 34/2026 (già nell'Allegato 1): nessuna cartografia trovata | – |
| Molise | PTPAAV, «vincoli sovraordinati», tratturi (L2, L4) | WMS del 2012 `servizi.geo.regione.molise.it` (RNDT `r_molise:00037:…`): **non raggiungibile** il 18/12/2026, metadati del servizio «nessuna limitazione d'uso» ma nessuna licenza dei dati | Allegato 2 `mol_ptpaav`, `mol_tratturi` |
| Molise | aree idonee (L3) | **L.R. 24/11/2026 n. 14** (BURM n. 75 del 24/11/2026, in vigore dal 25/11/2026): cartografia attesa entro un anno (art. 33 c. 5), non pubblicata | Allegato 1 del Molise aggiornato; regola `mol_lr14_informa`; Allegato 2 `mol_cartografia_idonee` |
| Molise | vincolo idrogeologico (L5), siti contaminati (L8) | nessun dato aperto trovato | Allegato 2 `mol_vincolo_idrogeologico` (con l'art. 25 della L.R. 14/2026), `mol_siti_contaminati` |

**Non usati di proposito**: gli strati «Campania vincoli» su ArcGIS Online
(`services-eu1.arcgis.com/KoT89XiRUIDBzvUB/…/ERPA`, art. 136, fasce fluviali, boschi, PTP, PUT…) sono pubblicati da un
account di Terna, non dalla Regione (V4; e i dati di Terna sono solo per elaborazioni); i servizi `Hosted/*Vincoli*`,
`USI_CIVICI_Confini`, `CAVE_COMUNI`, `Aree_Archeologiche` del Geoportale campano sono confini comunali con collegamenti ai
documenti, non geometrie dei vincoli.

**Tratturi**: in Puglia il PPTR esclude (UCP «rete tratturi», NTA artt. 81–82, area di rispetto 100/30 m), in Basilicata
il PPR li tratta come beni culturali art. 10 (condiziona, «prudente» esclude). In Abruzzo e Molise EuGEnio non ha un
dato utilizzabile (CC BY-NC; servizio giù e senza licenza): le voci dell'Allegato 2 lo dicono con questi effetti come
riferimento. Proposta (da decidere): uno strato `abr_tratturi`/`mol_tratturi` condiziona/esclude, come la Basilicata,
appena c'è un dato aperto (Soprintendenze, PSTT dell'Abruzzo) o la licenza cambia.

**Modulo** `fv_vincoli/regioni/campania.py`: `feature_arcgis` (identificativi, poi blocchi che si dividono a metà se
rifiutati; legge anelli, **percorsi** e punti, che `regioni.arcgis_features` non legge), `spezza_linea` (linee tagliate
sulla griglia di 0,05°), note sugli esiti trovati (fascia misurata dall'asse; «uso studio non probatorio»; DPA dal
gestore). Prova dal vivo sul workspace (18/12/2026): riquadro 14,70–14,72 E, 41,00–41,015 N → 23 pezzi di reticolo e 3 linee
elettriche; riquadro 14,243–14,259 E, 40,538–40,548 N → 7 pezzi di vincolo idrogeologico; un terreno sintetico sul
corso d'acqua «A2617» dà «interferenza» col 28 % nella fascia di 10 m.

**Sul server** (venv della fase 18):

    sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli && cd ~/energia/fase18-fv-vincoli && FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli .venv/bin/python -m fv_vincoli.regioni.campania scarica --dest /srv/energia/dati/fv_vincoli > ~/campania.txt 2>&1; tail -20 ~/campania.txt

oppure uno strato alla volta, con `--solo cam_vincolo_idrogeologico` (idem `cam_reticolo_polizia_idraulica`, `cam_ctr_elettrodotti`). Stima (dalle
statistiche dei servizi): vincolo idrogeologico ~20 MB scaricati (un poligono ha 255.000 vertici, 10 MB di risposta:
blocchi di 2), archivio ~10 MB; reticolo 25.900 km, ~2,6 milioni di vertici, ~100 MB scaricati a blocchi di 200,
archivio ~45 MB; elettrodotti 6.200 km, ~15 MB scaricati, archivio ~6 MB. In tutto ~60 MB di archivi; tempo 15–30 minuti.

**Prove**: `tests/test_sud_adriatico.py` (12, senza rete, su **campioni veri** del Geoportale campano in
`tests/campioni/campania_*.json`: geometrie Esri, nomi e tagli del reticolo, filtro dei codici CTR, blocchi rifiutati,
archivi costruiti con lo scarico del modulo, fascia di 10 m, sostituzione dentro la regione e fuori regione, archivi
mancanti, voci dell'Allegato 2, legge del Molise). Adattata `test_regioni_t3b.py::test_registro_regionale_coerente`
(Campania fra le regioni; `reticolo_polizia_idraulica` ammesso finché lo strato nazionale non è unito).

## Linea AT/AAT e stazione RTN più vicine (18/12/2026)

Decisione di Paolo del 18/12/2026 (opzione B). Nuovo modulo `fv_vincoli/rete_rtn.py`: per il terreno (o un punto)
dà **sempre**, a qualunque distanza, la **linea AT/AAT più vicina** (archivio `linee_elettriche_at`: `linea_at`,
`linea_aat`, `cavo_at`, con tensione dal tag `voltage`, nome se c'è, gestore) e la **stazione RTN più vicina** (archivio
`stazioni_elettriche`, tipo `stazione_rtn`: nome, tensione, gestore), con la distanza in linea d'aria dal bordo del
terreno (EPSG:3035). Prima si vedevano solo entro `vicino_m` (100 m per le linee, 1.000 m per le stazioni).

- **Ricerca per raggi crescenti** (`RAGGI_KM` = 2, 10, 50, 150 km): ci si ferma al primo raggio che ha un elemento entro
  il raggio stesso (con il 2 % di margine per il riquadro calcolato alla latitudine del centro); un elemento trovato nel
  riquadro ma oltre il raggio non basta (prova `test_raggio_esatto_non_sceglie_un_elemento_piu_lontano`). Per molti
  punti insieme (cabine primarie, terreni della CER) `stazioni_rtn_punti` legge e proietta le stazioni RTN una volta
  sola e usa un albero STR; `Cercatore` tiene aperti gli archivi tra una ricerca e l'altra.
- **Solo informazione**: gli effetti degli strati `linee_elettriche_at` («segnala», vicino 100 m) e `stazioni_elettriche`
  («informa», vicino 1.000 m) **non cambiano**; nessun giudizio, nessuna classe nuova. **Niente cavidotto stimato.**
- **Diciture fisse** sempre accanto ai numeri: «Distanza in linea d'aria; posizioni da OpenStreetMap (ODbL), indicative» e
  «Capacità di connessione: non ancora pubblicata da Terna»; attribuzione «© contributori OpenStreetMap (ODbL 1.0),
  www.openstreetmap.org/copyright» in pagina, relazione, CSV e tra le fonti.
- Nell'analisi (`analisi.analizza`): chiave nuova **`rete_rtn`** = `{disponibile, linea, stazione, nota, nota_distanza,
  nota_capacita, attribuzione, licenza, url, raggio_max_km, fonti}` (linea: `tipo`, `tipo_testo`, `nome`, `tensione`,
  `tensioni_kv`, `gestore`, `distanza_m`, `lon`/`lat` del punto della linea più vicino al terreno, `osm`; stazione: `nome`,
  `tensione`, `tensioni_kv`, `gestore`, `distanza_m`, `lon`, `lat`, `osm`); la fonte ODbL entra in `fonti`; una riga nel
  punto «Cosa c'è intorno?» delle risposte brevi; nella scheda riassuntiva (tema «rete») la frase aggiunge la stazione RTN
  più vicina (la classe resta quella di prima); `riga_confronto` ha `linea_at_m`, `stazione_rtn_m` (numeri, metri) e
  `stazione_rtn`. Senza archivi: `disponibile = false` con «archivio non ancora preparato sul server».
- Nessun archivio nuovo da costruire: servono gli archivi già previsti `linee_elettriche_at.sqlite` e
  `stazioni_elettriche.sqlite` (`strati_infrastrutture`, estratto OSM d'Italia).

Nota (non corretta qui): `archivio.spezza` perde una linea che giace **esattamente** su una riga della griglia di 0,05°
(es. un tratto lungo la longitudine 12,55): `clip_by_rect` restituisce pezzi vuoti. Con i dati veri è raro (serve un
tratto esattamente su un meridiano o parallelo multiplo di 0,05°).

Prove: `tests/test_rete_rtn.py` (8; archivi sintetici). In fase 4 `tests/test_fv_vincoli_rtn.py` e
`tests/test_cer_fv.py::test_terreni_con_linea_at_e_stazione_rtn`, in fase 5 `tests/test_rete_rtn_browser.py`, in fase 7
`tests/test_cabine.py::test_stazione_rtn_piu_vicina_nel_raccordo`.

## Infrastrutture da fonte ufficiale: DBSN dell'IGM (18/12/2026)

Richiesta L7: autostrade, strade principali, ferrovie e aeroporti venivano solo da OpenStreetMap (`strati_infrastrutture`),
quindi «da confermare» per la regola V4 (che non cambia). Ricerca delle fonti ufficiali aperte nazionali, verificata il
18/12/2026 sulle pagine degli enti:

| Fonte | Cosa dà | Licenza (dove è scritta) | Esito |
|---|---|---|---|
| **IGM – DataBase di Sintesi Nazionale (DBSN)**, aggiornamento 27/06/2025, zip provinciali del 28/07/2025 | tratti stradali con **classifica funzionale del Codice della strada** (A–F) e sigla (A14, SS16, SP31…), rampe, aree di servizio autostradali; elementi ferroviari (in esercizio, in disuso, in costruzione) e aree ferroviarie; aree aeroportuali con tipo, uso (civile, militare, privato…), ICAO e IATA; metadato di origine di ogni elemento | «resa disponibile con Licenza Open Data Commons Open Database License (ODbL) ver. 1.0», condizioni di servizio di https://igmi.esercito.difesa.it/servizi/database-di-sintesi-nazionale/ (anche per il WFS) | **usata**: strati `igm_*` |
| ENAC – mappe di vincolo (art. 707 Codice della navigazione) | tavole per aeroporto (PDF su Google Drive, decreti di approvazione) | nessuna licenza dichiarata (https://www.enac.gov.it/aeroporti/infrastrutture-aeroportuali/mappe-di-vincolo/; la pagina «Open Data» dell'ENAC ha solo dati di traffico) | **non costruita**: voce `enac_igm` dell'Allegato 2 |
| MIT – «Grafo stradale ANAS» (dati.gov.it, CC BY 4.0) | strade statali | CC BY 4.0, ma consistenza a **dicembre 2015**; `dati.mit.gov.it` risponde 503 il 18/12/2026 | non usata (superata dal DBSN, sigle SS) |
| MIT – «Aeroporti certificati» (CC BY 4.0) | elenco degli aeroporti certificati ENAC, 2019, senza geometrie | CC BY 4.0, `dati.mit.gov.it` 503 | non usata (il DBSN ha ICAO/IATA e uso) |
| ANSFISA – «Rete autostradale ANAS» e «per concedente» (CC BY 4.0) | tabelle delle tratte, senza geometrie | CC BY 4.0 su dati.gov.it; `ansfisa.gov.it` bloccato dal proxy di lavoro | non usata: utile domani per dire se un raccordo è «rete autostradale» |
| MASE – Geoportale nazionale, WFS `Rete_ferroviaria` (CC BY 4.0 nei metadati INSPIRE) | tratte con l'ente gestore | CC BY 4.0, data dei dati non indicata | non usata ora: candidata per la lett. e) (gestore della linea) |
| RFI | nessun dato geografico aperto (la pagina «Open Data» rimanda alla home) | – | – |

Il DBSN è la cartografia ufficiale dello Stato (IGM) e copre tutta Italia: lo si preferisce. È in parte **integrato da
OpenStreetMap** (metadato `meta_ist` 03, 21, 23: a Rimini 37 tratti stradali su 2.048, 0 ferroviari; sì in un tratto della
Firenze–Roma linea lenta a 11,99° E 43,01° N): questi elementi restano non ufficiali.

### Strati (`fv_vincoli/strati_infrastrutture_igm.py`, registro in fondo)

| id | dal DBSN | tipi (gli stessi di OpenStreetMap) | effetto | sostituisce |
|---|---|---|---|---|
| `igm_autostrade` | TR_STR classifica 01; SV_STR tipo 01 | autostrada (A…), raccordo (RA…), altra_autostrada, svincolo, area_autostradale (entro 100 m da un'autostrada) | idonea (legge) | `autostrade` |
| `igm_strade_principali` | TR_STR classifica 02 e 03 | superstrada (tipo B: carreggiate separate, ≥ 2 corsie), svincolo, extraurbana_secondaria (tipo C) | informa | `strade_principali` |
| `igm_ferrovie` | EL_FER, SV_FER | linea, linea_dismessa, linea_in_costruzione, area_ferroviaria | idonea (legge) | `ferrovie` |
| `igm_aeroporti` | SV_AER | aeroporto, militare, aviosuperficie, idroscalo, eliporto | idonea (legge) | `aeroporti` |

Tutti ODbL 1.0, `mostrabile = true`, attribuzione «© Istituto Geografico Militare – DBSN (ODbL 1.0)»; valore legale
«tecnico» (`allegati.toml`). Linee semplificate a ~1 m (scala del DBSN 1:5.000), attributi `dbsn` (globalid),
`origine`, `classifica_cds`, `classifica_amministrativa`, `icao`, `iata`, `uso`.

Meccanismi nuovi (piccoli, generali):
- **`sostituisce` senza `regione`** (`regioni.sostituzioni_nazionali`, chiamata all'inizio di `regioni.applica`): se
  l'esito IGM è disponibile gli esiti di OpenStreetMap si tolgono e l'esito IGM porta `sostituisce` e la nota «Fonte
  ufficiale: prevale…»; se l'archivio IGM non c'è ancora si toglie l'esito IGM e resta OpenStreetMap con la nota «Fonte
  ufficiale … non ancora disponibile» (il controllo non diventa «incompleto» per un archivio nuovo).
- **Regole invariate**: `idonee._esiti_ruolo`, per una condizione `strato = "autostrade"` senza quell'esito, legge
  l'esito che lo sostituisce; `valuta` del modulo IGM calcola le `fasce` anche per le distanze delle regole dello strato
  sostituito (300 m, 60 m, 150 m, 30 m, 5 km, «dentro»).
- **`fonte_ufficiale = true`** nel registro: per `idonee.fonte_strato` la licenza ODbL da sola non vuol più dire
  «OpenStreetMap»; conta la fonte, e l'esito IGM la cambia in «…; elementi integrati da OpenStreetMap» (con la nota)
  quando un elemento di origine OpenStreetMap sta entro la distanza più lunga delle regole. Per tornare indietro basta
  mettere gli id `igm_*` in `[fonti] non_ufficiali`.
- Conseguenza (V4 applicata, non cambiata): un terreno tutto entro 300 m da un'autostrada A… del DBSN di origine non OSM
  è **«idonea»** (criterio certo, affidabilità alta, fonte ufficiale) invece di «idonea da confermare»; ferrovie, aree
  autostradali, raccordi e aeroporti restano «da confermare» (affidabilità media: conta la disponibilità del sito).

Regole nuove (`regole_idonee.toml`, solo «informa»): `naz_fascia_extraurbana_principale` (40 m, tipo B) e
`naz_fascia_extraurbana_secondaria` (30 m, tipo C), D.P.R. 495/1992 art. 26 c. 2 lett. b) e c); la fascia di 60 m delle
autostrade era già `naz_fascia_autostrada`. Valgono fuori dai centri abitati, il cui perimetro non è un dato aperto.
Allegati: `enac_igm` (mappe di vincolo ENAC non aperte), `fasce_strade_igm` (centro abitato e rotaia), tre
`[[condizione]]` del registro dei rischi per gli id `igm_*`.

### Sull'host

```bash
cd ~/energia/fase18-fv-vincoli
# tutta Italia: 107 zip provinciali (~18,6 GB in tutto) scaricati UNO ALLA VOLTA in /srv/lavoro/fv_vincoli_tmp,
# letti con pyogrio (classi tr_str, sv_str, el_fer, sv_fer, sv_aer) e cancellati subito; archivi stimati 250–400 MB
.venv/bin/python -m fv_vincoli scarica --modulo strati_infrastrutture_igm --dest /srv/energia/dati/fv_vincoli
# prova su poche province (o FV_VINCOLI_DBSN_PROVINCE=RN,FC)
.venv/bin/python -m fv_vincoli.strati_infrastrutture_igm scarica --province RN --dest /tmp/prova_igm
# riquadro dal WFS dbsn-simplex (i filtri per attributo del WFS non funzionano: si scarica tutto il riquadro)
.venv/bin/python -m fv_vincoli.strati_infrastrutture_igm wfs --bbox 12.50 44.00 12.65 44.08 --dest /tmp/prova_igm
```

Prova del 18/12/2026 (in locale): zip di Rimini (60 MB) → 246 elementi autostradali, 2.048 stradali, 338 ferroviari,
3 aeroportuali in 3 s, 230 MB di memoria, archivi 1,2 MB; WFS sul riquadro di Rimini → 84 / 187 / 143 / 1. Un terreno a
37 m dall'A14 risulta tutto entro 300 m: «idonea» con l'IGM, «idonea da confermare» con lo stesso esito da OSM.

### Prove

`tests/test_infrastrutture.py` (10): codici del DBSN, campione vero del WFS (`tests/campioni/igm_dbsn_wfs_rimini.json`:
A14, SP31, Bologna–Ancona, aeroporto Fellini LIPR/RMI, stazione di Rimini, due tratti della Firenze–Roma di origine
OpenStreetMap), estratto vero della pagina di download (`igm_dbsn_download_estratto.html`), fasce per le regole dello
strato sostituito, elementi di origine OSM non ufficiali, sostituzione e ripiego, classe «idonea» contro «idonea da
confermare», registro e allegati.

## Calabria, Sicilia e Sardegna (18/12/2026)

Agente `isole-sud`, ramo `claude/2026-12-18-lac-isole-sud`. Lacune dei vincoli nelle tre regioni senza modulo regionale.
Due moduli nuovi, `regioni/sicilia.py` e `regioni/sardegna.py`; la Calabria resta senza modulo (servizi irraggiungibili).
Licenze lette sulle fonti ufficiali il 18/12/2026 (indirizzi anche nel campo `note` del registro):

- **Sicilia**: pagina «Licenza d'uso» del SITR, https://www.sitr.regione.sicilia.it/licenza-duso/ — i dati «presenti,
  pubblicati e scaricabili» dal portale sono rilasciati con **CC BY 4.0** (nota 1752 del 02/02/2021). Servizi ArcGIS
  https://map.sitr.regione.sicilia.it/gis/rest/services.
- **Sardegna**: note legali del Geoportale, https://www.sardegnageoportale.it/documentazione/notelegali/ (CC BY 4.0 per i
  dati con «Nessuna limitazione d'uso») e, strato per strato, il campo `legalConstraints` dei metadati del catalogo
  https://webgis2.regione.sardegna.it/geonetwork = https://creativecommons.org/licenses/by/4.0. WFS
  https://webgis2.regione.sardegna.it/geoserver/dbu/ows.

Tutti gli strati nuovi sono `mostrabile = true`, `licenza = "CC BY 4.0"`, con `regione` e (dove c'è un tema nazionale)
`sostituisce`.

### Strati

| id | fonte | effetto norma / prudente | origine (minimo) | sostituisce |
|---|---|---|---|---|
| `sic_ppr_136` | piani d'ambito, «aree tutelate – art.136» | condiziona / esclude | legge | `paesaggio_136` |
| `sic_ppr_142_acque`, `_montagne`, `_boschi`, `_umide`, `_vulcani`, `_archeo` | piani d'ambito, art. 142 lett. a–c, d, g, i, l, m | condiziona / esclude | legge | `paesaggio_142_*` dello stesso tema |
| `sic_ppr_aree_piano` | piani d'ambito, art. 134 c. 1 lett. c | condiziona / esclude | legge | – |
| `sic_ppr_beni_archeologici` | piani d'ambito, vincoli archeologici art. 10 | condiziona / esclude | legge | – |
| `sic_beni_paesaggistici_altri` | `beni_culturali/beni_paesaggistici` (Enna, Palermo, Messina ambito 8: senza piano) | condiziona / esclude | legge | – |
| `sic_ppr_regimi_normativi` | regimi normativi dei piani (livelli di tutela 1–3, 4 = recupero) | condiziona / esclude | legge | – |
| `sic_regie_trazzere` | componenti del paesaggio (regie trazzere e viabilità storica, solo le trazzere), fascia 18,84 m | condiziona / esclude | legge | – |
| `sic_reticolo_ctr` | CTR 2012-2013, corsi d'acqua C001–C002, fascia 10 m | esclude / esclude | decisione (condiziona) | `reticolo_polizia_idraulica` |
| `sic_elettrodotti_ctr` | CTR 2012-2013, D008 «Elettrodotto» (senza tensione), vicino 150 m | segnala / condiziona | legge | – |
| `sar_ppr_136` | `aree_vincolate_ex_art136` | condiziona / esclude | legge | `paesaggio_136` |
| `sar_ppr_142_acque`, `_montagne`, `_umide`, `_vulcani`, `_archeo` | `art142_*_indic` (dati indicativi) | condiziona / esclude | legge | `paesaggio_142_*` dello stesso tema |
| `sar_usi_civici` | `usi_civici_regionali` (inventari ARGEA) | condiziona / esclude | legge | `paesaggio_142_usi_civici` |
| `sar_ppr_143_beni` | PPR 2006, beni storico-culturali art. 143 (16 aree, 9.164 punti), vicino 100 m | condiziona / esclude | legge | – |
| `sar_vincolo_idrogeologico` | CFVA, R.D.L. 3267/1923 | condiziona / condiziona | legge | `vincolo_idrogeologico` |
| `sar_reticolo` | `elemento_idrico_strahler` (reticolo del PAI), fascia 10 m | esclude / esclude | decisione (condiziona) | `reticolo_polizia_idraulica` |
| `sar_pai_fascia_30ter` | stesso reticolo allargato di `fascia_str` (10–150 m per parte, NTA PAI art. 30-ter) | esclude / esclude | decisione (condiziona, come DA) | – |
| `sar_elettrodotti` | DBGT10K 2022 «Tratto rete elettrica» (con la tensione), vicino 150 m | segnala / condiziona | legge | – |

Scelte da notare:

- **Regie trazzere** (L4) con l'effetto dei tratturi della Basilicata (condiziona / esclude, legge): demanio regionale
  (art. 32 dello Statuto), larghezza legale minima 37,68 m (pagina «Cos'è» del Demanio trazzerale della Regione); le carte
  dei piani hanno l'asse, la fascia di 18,84 m per parte ricostruisce la larghezza. Agrigento, Enna e Messina ambito 9 hanno
  strati delle regie trazzere; negli altri ambiti si prendono le righe «trazzera»/«R.T. n.» della viabilità storica.
  Mancano Palermo, Messina ambito 8 ed Egadi/Pelagie (Allegato 2). Tratturi: né in Calabria né nelle isole.
- **Polizia idraulica** (L1): fascia di 10 m del R.D. 523/1904 dai reticoli regionali, `sostituisce` lo strato nazionale
  `reticolo_polizia_idraulica` (lo fa da OSM l'agente `nazionale-reticolo`). Esclusione per **decisione** con minimo di
  legge «condiziona»: le carte regionali non distinguono le acque pubbliche (CTR siciliana: anche gli impluvi «non
  rappresentabili»). Da allineare con l'effetto dello strato nazionale quando si uniscono i rami.
- **Fasce di prima salvaguardia del PAI sardo** (art. 30-ter): non sono nella mosaicatura ISPRA; trattate come le aree
  Hi4/P4 (DA: esclude per decisione, minimo «condiziona»). Poligoni costruiti allargando ogni tratto della larghezza
  `fascia_str` dichiarata dalla Regione.
- **Livelli di tutela dei piani siciliani**: un solo strato; con il livello 3 la nota dell'esito avverte che i piani
  escludono di regola gli impianti a terra (norme modificate dal D.A. 25/GAB/2026, da leggere caso per caso).
- **Sostituzioni in Sicilia**: gli strati `sic_ppr_142_*` sostituiscono i nazionali in tutta la regione; dove il piano manca
  (Enna, Palermo, Messina ambito 8) li copre `sic_beni_paesaggistici_altri` (beni del Codice senza la categoria).
- Ruoli delle aree idonee: gli strati paesaggistici nuovi sono in `beni_tutelati` (500 m dell'art. 11-bis c. 4) e
  `sic_ppr_beni_archeologici` in `beni_culturali` (`regole_idonee.toml`, [ruoli]).

### Aree idonee (L3) e altro non fatto

- **Sicilia**: la L.R. 21/2026 non ha cartografia; resta la regola `sic_cabine_500` (lett. d) e si aggiunge
  `sic_lr21_esclusioni` (informa: esclusioni del c. 2, fonte secondaria, stato «incerta»).
- **Sardegna**: la cartografia della L.R. 20/2024 è nel catalogo («FER_TOTALE_AREE_IDONEE», «FER_TOTALE_AREE_NON_IDONEE»,
  CC BY 4.0) ma il pacchetto `scaricocartografiaETL/areeTutela/FER/LR_20_del_051224.zip` rispondeva **404** il
  18/12/2026 e il WFS non la espone: regola `sar_lr20_cartografia` (informa) e voce nell'Allegato 2. Quando il pacchetto
  torna, basta un adattatore come `umb_aree_idonee` (al più «idonea da confermare»; non idonee «segnala/condiziona» come
  il R.R. 24/2010 pugliese, D6).
- **Calabria**: il Geoportale cartografico (cartografico.regione.calabria.it, Navigatore SIRV, pr5sit) non rispondeva il
  18/12/2026 (timeout) e la Regione non dichiara una licenza dei dati: nessun archivio. Voci nell'Allegato 2 (QTRP e beni,
  vincolo idrogeologico, siti contaminati, reticolo e demanio idrico, elettrodotti). Restano gli strati nazionali (SITAP
  ha la ricognizione calabrese dei beni, solo elaborazioni).
- **Siti contaminati (L8, D14)**: nessuna anagrafe aperta con lo stato del procedimento in Sicilia, Sardegna (il PPR 2006
  ha solo 10 perimetri senza stato) e Calabria → Allegato 2.
- **Vincolo idrogeologico Sicilia**: il Sistema informativo forestale non risponde (timeout) → Allegato 2.
- In `allegati.toml` le voci Sicilia e Sardegna hanno ora `modulo` (le voci «senza modulo» non compaiono più) e 14 voci
  `[[verifica]]` nuove per le tre regioni. Prossimi passi possibili (dati CC BY 4.0 già pubblicati): PAI regionale della
  Sicilia (servizi `pai/…` del SITR) e della Sardegna (`pai_pericolo_*_rev_72`, revisione di dicembre 2025).

### Comandi sul server (host, venv della fase 18)

```bash
cd ~/energia/fase18-fv-vincoli
.venv/bin/python -m fv_vincoli.regioni.sicilia scarica  --dest /srv/energia/dati/fv_vincoli
.venv/bin/python -m fv_vincoli.regioni.sardegna scarica --dest /srv/energia/dati/fv_vincoli
# oppure: .venv/bin/python -m fv_vincoli scarica --modulo regioni.sicilia --dest /srv/energia/dati/fv_vincoli (idem sardegna)
# controllo dei nomi degli strati dei piani siciliani: .venv/bin/python -m fv_vincoli.regioni.sicilia strati
# prova su un riquadro: ... scarica --dest /tmp/prova --bbox 13.55 37.25 13.65 37.35
```

Pesi stimati dalle prove su un riquadro di 0,1° (Agrigento, Oristano): Sicilia ~400 MB (reticolo CTR ~150 MB, regimi
normativi ~120 MB, beni dei piani ~80 MB), Sardegna ~550 MB (fasce art. 30-ter ~270 MB, reticolo ~125 MB, costa/laghi/fiumi
~40 MB, usi civici ~40 MB); tempi: Sicilia ~20–40 min (circa 1.500 richieste a pagine), Sardegna ~15–30 min. Gli strati
grandi si scrivono a flusso (generatori), senza tenerli in memoria.

### Prove

`tests/test_isole_sud.py` (13 prove, nessuna rete) su campioni veri presi il 18/12/2026: `tests/campioni/sicilia_*.json`
(Esri JSON del SITR: sottostrati dei beni di Agrigento, art. 136, viabilità storica di Caltanissetta e Catania, corsi
d'acqua ed elettrodotti della CTR, regimi normativi di Ragusa, beni senza piano di Enna) e `tests/campioni/sardegna_*.json`
(GeoJSON del WFS: reticolo Strahler, rete elettrica, beni art. 143, vincolo idrogeologico, art. 136 di Guspini). Prova
dal vivo su riquadri piccoli: tutti gli strati costruiti dove il riquadro li contiene. Adattate `test_regioni_t3b.py`
(regioni ammesse: tutte quelle italiane; `reticolo_polizia_idraulica` ammesso in `sostituisce`) e `test_allegati.py`
(moduli regionali: almeno quelli elencati).

## Reticolo idrografico e polizia idraulica; lacune di Emilia-Romagna, Umbria, Basilicata e Puglia (18/12/2026)

Agente `nazionale-reticolo`, ramo `claude/2026-12-18-lac-nazionale-reticolo`. Prove in `tests/test_nazionale_reticolo.py`.

**Strato nazionale `reticolo_polizia_idraulica`** (gruppo rischi, «segnala» nelle due letture, `origine_effetto =
"legge"`, `fascia_m = 10`, vicino 50 m, ODbL 1.0, mostrabile). Norma: R.D. 523/1904 art. 96 lett. f (costruzioni e scavi
a meno di 10 m dal piede degli argini o dal ciglio delle sponde delle acque pubbliche; 4 m per piantagioni e movimenti di
terra, salvo discipline locali), R.D. 368/1904 art. 133 per i canali di bonifica. Si costruisce dallo **stesso estratto
Geofabrik** delle infrastrutture (`strati_infrastrutture.py`, pyosmium): il filtro del PBF ha in più i tag `waterway` e
`water`, un solo giro di lettura, dodicesimo archivio. Scelte:

| OSM | tipo | perché |
|---|---|---|
| `waterway=river`, `stream`, `canal` | `fiume`, `torrente_rio`, `canale` | «fiumi, torrenti, rivi … canali» dell'art. 96; le acque superficiali sono pubbliche (D.Lgs. 152/2006 art. 144) |
| `waterway=drain`, `ditch` **con nome** | `canale_minore` | con nome sono gli scoli dei Consorzi di bonifica (Rimini: 283 drain su 313 hanno nome, es. «Mavone grande», che il DBTR porta come corso d'acqua); senza nome sono quasi sempre fossi interpoderali privati, che riempirebbero la pianura di falsi allarmi |
| `natural=water` + `water=river/canal`, `waterway=riverbank` | `alveo` | la fascia si misura dal bordo dell'alveo, non dall'asse, nei fiumi larghi |
| `tunnel=culvert/yes/flooded`, `location=underground` | esclusi | tratti intubati o sotterranei: niente sponde né argini (la tombinatura resta demaniale: lo dice la nota) |

La nota dell'esito dice che il tracciato OSM è **indicativo** e che la fascia vera dipende dal reticolo ufficiale (Regione,
Consorzio di bonifica) e dal sedime demaniale catastale. La valutazione usa `archivio.valuta_strato` (esito «fascia» e
`_geom`) invece di `_esito_base` del modulo, che guarda solo la distanza (`strati_infrastrutture.CON_FASCIA`). Durante la
costruzione il reticolo resta in memoria come WKB (`COMPATTI`). Comando nuovo: `costruisci --solo <strati>` rifà solo gli
archivi scelti.

Misure del 18/12/2026 (estratto Emilia-Romagna di openstreetmap.fr, 215 MB): 30.589 elementi, **19,3 MB**, 48 s per
tutto il giro (dodici archivi), 2,2 GB di memoria al massimo. Conteggi Overpass di vie river/stream/canal + drain/ditch con
nome: Emilia-Romagna 23.000, Lombardia 97.600, Sicilia 23.400, Basilicata 16.000 (1–4 vie per km²). **Stima Italia:
250–450 MB** (la Lombardia è quattro volte più fitta dell'Emilia-Romagna), ~5–10 minuti in più rispetto al giro di
oggi (il PBF filtrato cresce), +0,5–1 GB di memoria.

**Emilia-Romagna: `er_dbtr_idrografia`** (DBTR dal vivo come gli altri `er_dbtr_*`): WMS
`https://servizigis.regione.emilia-romagna.it/wms/dbtr`, strati `FIU_Corso_di_acqua_naturale`, `CAN_Canale`, `AAI_Alveo`;
fascia di 10 m per pezzo, «segnala» nelle due letture, `sostituisce = ["reticolo_polizia_idraulica"]` (se il DBTR non
risponde resta l'OSM). Licenza **CC BY 4.0** letta il 18/12/2026 nei metadati CSW «DBTR - versione attuale (WMS)»
(r_emiro:2017-11-07T111237, useLimitation:
https://servizimoka.regione.emilia-romagna.it/geoportalEsri/csw?service=CSW&version=2.0.2&request=GetRecordById&id=r_emiro:2017-11-07T111237).
Il WMS disegna anche i **nomi** dei canali (riquadri delle scritte): i pezzi senza attributi nel GetFeatureInfo si
scartano. Nome dall'apposizione e dal nome del DBTR («Fosso Oriale Sarzano»), tipo da `Ty_e`. Il dataset del catalogo
«Reticolo idrografico regionale come da D.Lgs. 152/99» (cc-by) ha solo i corpi idrici significativi: non usato. Campioni
veri: `tests/campioni/er_dbtr_idrografia_getmap.png`, `er_dbtr_idrografia_gfi.json`, `reticolo_overpass_rimini.json`.

**Lacune delle regioni con modulo**

| Regione | Lacuna | Esito |
|---|---|---|
| Emilia-Romagna | L5 vincolo idrogeologico | nessun dato aperto (catalogo CKAN e CSW regionale ricontrollati il 18/12/2026: solo PS267, PAI, PTCP): resta la voce `er_vincolo_idrogeologico` dell'Allegato 2 |
| Umbria | L2 piano paesaggistico | PPR solo preadottato (2012), nessun servizio: voce nuova `umb_piano_paesaggistico` |
| Umbria | L5 vincolo idrogeologico | solo consultazione nel WebGIS del SIAT (scheda RNDT r_umbria-00000-20180530-150000, cartografia storica 1:25.000, nessuna licenza); siat, umbriageo e dati.regione.umbria.it non rispondono: voce `umb_vincolo_idrogeologico` |
| Umbria | L8 siti contaminati | anagrafe non pubblicata come dato aperto: voce `umb_siti_contaminati` |
| Basilicata | L5 vincolo idrogeologico | **fatto** `bas_vincolo_idrogeologico`: WFS RSDI `vincolo_idrogeologico:vincolo_idrogeologico` (572 poligoni per Comune e zona) meno `aree_escluse_vincolo` (358); nessuna scheda di metadati → licenza non dichiarata, `mostrabile = false`; `sostituisce = ["vincolo_idrogeologico"]`, «condiziona» come il nazionale. 8,2 MB, 7 s. La tabella non ha chiave primaria: niente pagine, una richiesta (13 MB); il riquadro va con «,EPSG:4326» (sistema nativo 25833) |
| Basilicata | L8 siti contaminati | **fatto** `bas_siti_bonifica`: WFS RSDI `sin_tito:sito_di_interesse_regionale` (un perimetro, Tito), licenza non dichiarata, `sostituisce = ["siti_bonifica"]`, idoneità «da verificare» (ruolo `siti_potenzialmente_inquinati`); l'anagrafe ARPAB resta nell'Allegato 2 (`bas_siti_contaminati`) |
| Puglia | L5 vincolo idrogeologico | c'è già: `pug_pptr_vincolo_idrogeologico` (PPTR, IODL 2.0) |
| Puglia | L8 siti contaminati | c'è già: lo strato nazionale `siti_bonifica` legge il SIT Puglia (393 siti potenzialmente inquinati, servizio vivo il 18/12/2026, licenza ancora non dichiarata, solo elaborazioni); su dati.puglia.it c'è solo il dataset dei SIN (CC BY 4.0) |

Allegato 2: voce nazionale `reticolo_polizia_idraulica` (quando lo strato OSM o il DBTR trova un corso d'acqua) e le voci
regionali sopra; la voce `bas_vincolo_idrogeologico` ora dice che la digitalizzazione RSDI non ha licenza né valore
certificativo.

Sul server (venv della fase 18, sessione `tmux`):

```bash
cd ~/energia/fase18-fv-vincoli
export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati
# se l'estratto Italia è ancora nei temporanei (V6 del 04/12/2026): solo il reticolo, ~10 minuti
.venv/bin/python -m fv_vincoli.strati_infrastrutture costruisci --pbf $FV_VINCOLI_TMP/italy-latest.osm.pbf --dest $FV_VINCOLI_DATI --solo reticolo_polizia_idraulica
# altrimenti: scarica l'estratto (~2,6 GB), rifà i dodici archivi e cancella l'estratto (~25 minuti)
.venv/bin/python -m fv_vincoli.strati_infrastrutture scarica --dest $FV_VINCOLI_DATI
# Basilicata: vincolo idrogeologico (~8 MB) e sito di interesse regionale
.venv/bin/python -m fv_vincoli.regioni.basilicata scarica --solo bas_vincolo_idrogeologico bas_siti_bonifica --dest $FV_VINCOLI_DATI
```

## Piemonte, Liguria, Valle d'Aosta – strati regionali (18/12/2026)

Agente `nord-ovest`, ramo `claude/2026-12-18-lac-nord-ovest`. Moduli **`fv_vincoli/regioni/piemonte.py`** e
**`fv_vincoli/regioni/liguria.py`** (convenzione `regione` / `sostituisce` della tappa 3b), 23 strati in fondo a
`registro.toml`, 4 regole in fondo a `regole_idonee.toml` (ruoli `beni_tutelati`, `sin`, `siti_potenzialmente_inquinati`
aggiornati), voci `[[verifica]]` in fondo ad `allegati.toml`; nelle voci `[[regione]]` di Piemonte e Liguria ora c'è
`modulo` (le voci generiche «senza modulo» lasciano il posto a quelle regionali) e i testi dicono che cosa si legge.
Licenze lette il 18/12/2026 sui metadati ufficiali: **tutte CC BY 4.0, tutti gli strati mostrabili**.

**Piemonte** (catalogo CSW/RNDT del geoportale, `https://www.geoportale.piemonte.it/geonetwork/srv/ita/csw`):

| Strato | Fonte | Effetto norma / prudente | Sostituisce |
|---|---|---|---|
| `pie_ppr_136` | Ppr tav. P2: ex L. 1497/1939 (poligoni, linee, punti), DD.MM. 1/8/1985, artt. 138–141 (agg. 22/10/2026), alberi monumentali | condiziona / esclude (legge) | `paesaggio_136` |
| `pie_ppr_142_acque` | lett. b laghi e fasce (agg. 04/2026), lett. c fasce fluviali (agg. 09/2026) | condiziona / esclude | `paesaggio_142_acque` |
| `pie_ppr_142_montagne` | lett. d, lett. e ghiacciai (punti) e circhi | condiziona / esclude | `paesaggio_142_montagne` |
| `pie_ppr_142_parchi` | lett. f (REST ARPA, strato 8) | condiziona / esclude | – |
| `pie_ppr_142_boschi` | territori boscati (zip 158 MB, semplificato di 1 m) | condiziona / esclude | `paesaggio_142_boschi` |
| `pie_ppr_142_usi_civici` | lett. h, punti indicativi (REST, strato 10) | condiziona / esclude | `paesaggio_142_usi_civici` |
| `pie_ppr_142_archeo` | lett. m | condiziona / esclude | `paesaggio_142_archeo` |
| `pie_siti_contaminati` | ASCO (zip del 09/12/2026): solo procedimenti ATTIVI (909 su 1.510), punti, con `fasce` | segnala, idoneità «da verificare» | `siti_bonifica` |
| `pie_reticolo_polizia_idraulica` | BDTRE EL_IDR, tratti naturali (no artificiali, fittizi, virtuali), WFS a tessere di 10 km | esclude, fascia 10 m (R.D. 523/1904 art. 96 f) | `reticolo_polizia_idraulica` |

Zip da `www.datigeo-piem-download.it` (quello degli artt. 138–141 ha i nomi dei file con maiuscole diverse e il
dbf dei ghiacciai è in Latin-1 senza `.cpg`: gestiti); parchi, usi civici, alberi dal servizio ArcGIS REST dell'ARPA
`PPR_Tavola_P2/MapServer` (gli zip non ci sono più). Ulteriori contesti cartografati come tali il Ppr non ne ha: la tav.
P4 non si legge (voce `pie_ppr_p4`). **Vincolo idrogeologico**: resta lo strato nazionale (`strati_rischi`), controllato:
l'edizione 2016 1:10.000 è ancora l'ultima, CC BY 4.0, URL dello zip valido. **Aree idonee L.R. 15/2026**: nessuna
cartografia regionale pubblicata (il Piano delle zone di accelerazione è in VAS, D.G.R. 14-2685/2026); nuova regola
`pie_4b_asco_100` (lett. b, 100 m dai siti ASCO attivi, affidabilità media → al più «idonea da confermare»).
**Elettrodotti**: la BDTRE ha TR_ELE, ma con licenza «Condizioni sconosciute» e linee AT di Terna: non scaricati (voce
`pie_elettrodotti`).

**Liguria** (GeoServer `https://geoservizi.regione.liguria.it/geoserver/M<mappa>/wfs`; licenza nel metadato di ogni
mappa `https://srvcarto.regione.liguria.it/geoservices/REST/metadata/scheda_xml/<mappa>`, anche nel RNDT per 1237, 2255,
2542): `lig_ppr_136` (M2109, ricognizione per il PPR in elaborazione, valore ricognitivo, sostituisce `paesaggio_136`),
`lig_ppr_142_acque/montagne/boschi` (M2303 «Analisi paesaggistiche», sostituiscono i nazionali; ci sono anche i laghi
che il SITAP non ha), `lig_ppr_142_parchi`, `lig_ptcp_conservazione` (PTCP 1990, assetto insediativo, regimi CE:
condiziona / esclude, legge), `lig_ptcp_mantenimento` (ANI-MA e IS-MA-CPA: segnala / condiziona, decisione),
`lig_siti_contaminati` (M2255: superamento CSR o progetto di bonifica, non certificati; perimetri solo dei siti aperti,
perché i certificati conservano il perimetro; sostituisce `siti_bonifica`), `lig_sin` (2 SIN e 2 SIR, idonea, sostituisce
`sin`), `lig_reticolo_polizia_idraulica` (M2542, DGR 1280/2023, anche tombinati e ibridi, fascia 10 m),
`lig_ctr_elettrodotti` (CTR 1:5000 2007–2013, linee AT, DPA indicativa 46 m come `er_dbtr_elettrodotti`),
e per la **L.R. 12/2026** art. 3 c. 1 lett. a: `lig_aree_crisi_industriale` (n. 1.2, M2727 solo «complesse»),
`lig_cave_esercizio` (n. 1.3, PTAE regime «Ca», non inattive), `lig_zls` (n. 1.4, Genova, Vado, La Spezia; esclusa la
fase 2 di Savona in istruttoria), con le regole `lig_3a12_crisi`, `lig_3a13_cave`, `lig_3a14_zls` (affidabilità media,
stato «incerta» come `lig_cabine_300`: legge letta su una copia del testo promulgato, BURL da leggere). Il GeoServer
legge il riquadro nel sistema dei dati (EPSG:3003) se manca «,EPSG:4326» in coda: `liguria.pagine` lo aggiunge.
**Vincolo idrogeologico**: nessuna mappa nel Repertorio → voce `lig_vincolo_idrogeologico`.

**Valle d'Aosta**: nessun archivio. Le cartografie del SCT (vincolo idrogeologico, art. 136, 1.600 m, ambiti
inedificabili L.R. 11/1998 artt. 33–37 e fasce dell'art. 41, PTP) sono CC BY 4.0 (`CC_BY_Repertorio_SCT_Outil_v3.pdf`),
ma il 18/12/2026 il WFS `geoservizi.regione.vda.it` rispondeva 503, `servizisct.regione.vda.it` pubblica solo WMS e lo
scarico di SCT-Outil chiede una registrazione con codice fiscale; le linee elettriche sono riservate alla PA. Voci
`vda_cartografie` e `vda_elettrodotti_siti`.

**Comandi sul server** (host, venv della fase 18):

    cd ~/energia/fase18-fv-vincoli && FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp .venv/bin/python -m fv_vincoli.regioni.liguria scarica --dest /srv/energia/dati/fv_vincoli > ~/liguria.txt 2>&1; tail -20 ~/liguria.txt
    cd ~/energia/fase18-fv-vincoli && FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp .venv/bin/python -m fv_vincoli.regioni.piemonte scarica --dest /srv/energia/dati/fv_vincoli --tmp /srv/lavoro/fv_vincoli_tmp > ~/piemonte.txt 2>&1; tail -20 ~/piemonte.txt

Tempi e pesi stimati: Liguria 15–30 min (reticolo ~200.000 tratti, ZLS ~5.300 particelle), archivi ~150 MB in tutto;
Piemonte 30–60 min (BDTRE a ~600 tessere, boschi 158 MB da scaricare), archivi ~400–600 MB (boschi e reticolo i più
grandi). Prove dal vivo del 18/12/2026 su riquadri piccoli (Viverone, Torino, Genova): tutti gli strati costruiti.

**Prove**: `tests/test_nord_ovest.py` (13, senza rete, campioni veri in `tests/campioni/pie_*`, `lig_wfs.json`);
adattate `test_allegati.py` (Piemonte e Liguria hanno un modulo) e `test_regioni_t3b.py` (regioni ammesse;
`reticolo_polizia_idraulica` dell'altro ramo del 18/12 può mancare finché non si uniscono i rami).

## Lombardia e Province autonome di Trento e di Bolzano (18/12/2026)

Agente `nord-est-lombardia`, ramo `claude/2026-12-18-lac-nord-est-lombardia`. Moduli `fv_vincoli/regioni/lombardia.py` e
`fv_vincoli/regioni/trentino_alto_adige.py`; registro, regole e allegati nei blocchi «18/12/2026, agente
nord-est-lombardia». Licenze lette dataset per dataset nei metadati ufficiali (18/12/2026): Geoportale della Lombardia
(CSW `https://www.geoportale.regione.lombardia.it/geoportal/csw`), GeoCatalogo PAT (CSW
`https://siat.provincia.tn.it/geonetwork/srv/ita/csw`), open data della Provincia di Bolzano (`data.civis.bz.it`).

**Province autonome** (campo nuovo `provincia` nel registro): il Trentino-Alto Adige è una regione con fonti diverse a
Trento e a Bolzano. `regioni.pertinenza(s, regione, provincia)` dà «si/no/ignota»; la provincia viene dal codice ISTAT
del comune (022 Trento, 021 Bolzano, `regioni.provincia_ctx`). Uno strato `tn_*` non vale (e non sostituisce i nazionali)
a Bolzano e viceversa; con la provincia ignota vale come la regione ignota (resta solo se trova qualcosa, senza
sostituzioni). `regioni.arcgis_features` ora legge anche le linee (`paths`); `regioni.righe_geometrie` tiene linee e punti.

| id | fonte | licenza (metadato) | effetto norma / prudente | sostituisce |
|---|---|---|---|---|
| `lom_reticolo_polizia_idraulica` | RIRU, archivio open data del 01/08/2024 (RIP, AIPO, RIB, RIM; 70.063 tratti) | CC BY 4.0 (r_lombar:279640CD…) | esclude (10 m, R.D. 523/1904 art. 96 f) | `reticolo_polizia_idraulica` |
| `lom_boschi_carta_forestale` | Carta forestale, MapServer `agricoltura/carta_forestale` (47 tipi, ~316.000 poligoni) | CC BY 4.0 (r_lombar:B46B9DB9…) | condiziona / esclude | `paesaggio_142_boschi` |
| `tn_pup_tutele_paesistiche` | PUP: tutela ambientale Z201, beni ambientali Z322 (punti), oltre 1.600 m P030 | CC BY 4.0 | condiziona / esclude | `paesaggio_136`, `paesaggio_142_acque/_montagne/_umide` |
| `tn_vincolo_idrogeologico` | Servizio foreste (2011) | CC0 | condiziona | `vincolo_idrogeologico` |
| `tn_siti_bonifica` | APPA, perimetri; solo procedimenti aperti (122 su 307) | CC0 | segnala, idoneità da verificare | `siti_bonifica` |
| `tn_reticolo_polizia_idraulica` | PUP, idrografia principale Z104 (113.040 tratti) | CC BY 4.0 | condiziona / esclude (10 m, L.P. 18/1976) | `reticolo_polizia_idraulica` |
| `tn_pup_linee_at` | PUP, linee AT F444 (60/132/220 kV) | CC BY 4.0 | segnala / condiziona (32 m) | – |
| `bz_pp_tutele` | piani paesaggistici comunali (zone di tutela, di rispetto, insiemi; elementi protetti; monumenti naturali; giardini) | CC0 | condiziona / esclude | `paesaggio_136` |
| `bz_vincolo_idrogeologico` | vincolo idrogeologico-forestale, codici 1 e 4 | CC0 | condiziona | `vincolo_idrogeologico` |
| `bz_reticolo_polizia_idraulica` | INSPIRE HY.Network (tratti) | CC0 | esclude (10 m) | `reticolo_polizia_idraulica` |
| `bz_linee_at`, `bz_linee_mt` | piani urbanistici, infrastrutture a rete | CC0 | segnala (32 m / 7 m) | – |

`reticolo_polizia_idraulica` è lo strato nazionale da OpenStreetMap dell'agente `nazionale-reticolo`: finché non c'è,
`applica` ignora la sostituzione (e la prova del registro lo ammette).

**Non costruiti** (Allegato 2): in Lombardia «Vincoli paesaggistici» (SIBA), «Piano paesaggistico regionale», «Carta
delle aree soggette a vincolo idrogeologico» e «Siti bonificati e contaminati» hanno nel metadato la licenza
**CC-BY-NC-SA 3.0** (voce `lom_dati_nc`); l'elenco CC0 dei siti contaminati di dati.lombardia.it non ha coordinate. La
mappatura delle aree idonee della **L.R. Lombardia 21/05/2026 n. 10** (approvata dal Consiglio il 12/05/2026 come PdL 175;
BURL n. 22, suppl. del 25/05/2026, letto su copia del file di NormeLombardia: il sito ufficiale respinge le richieste dal
workspace) e della D.g.r. XII/6874 non è un servizio aperto (`lom_mappa_aree_idonee`). Le linee elettriche del DBT
lombardo (CC BY 4.0) hanno la geometria nascosta nel servizio di mappa (`geometry: null`, come il reticolo minore nel
MapServer del RIRU): restano quelle di OpenStreetMap. Trento: aree idonee della L.P. 4/2022 senza carta
(`tn_aree_idonee`), carta di sintesi della pericolosità non letta (`tn_pericolosita`). Bolzano: siti contaminati non aperti
(`bz_siti_contaminati`), piani delle zone di pericolo aperti ma non ancora letti (`bz_zone_pericolo`). Il Trentino-Alto
Adige ha ora `modulo` nell'Allegato 1 (non stampa più le voci generiche «senza modulo»).

**WFS di Bolzano**: chiesti in EPSG:4326 il GeoServer arrotonda le coordinate a 4 decimali (~10 m): si chiedono in
EPSG:25832 (riquadro con il sistema in coda) e si trasformano qui.

**Sul server** (host, venv della fase 18):

```bash
cd /srv/energia/eugenio/fase18-fv-vincoli
python -m fv_vincoli scarica --modulo regioni.lombardia --dest /srv/energia/dati/fv_vincoli
python -m fv_vincoli scarica --modulo regioni.trentino_alto_adige --dest /srv/energia/dati/fv_vincoli
```

Pesi misurati nel workspace (archivi interi): `lom_reticolo_polizia_idraulica` 44 MB (scarica 105 MB, 16 s),
`tn_reticolo_polizia_idraulica` 42 MB, `tn_pup_tutele_paesistiche` 8,5 MB, `tn_vincolo_idrogeologico` 3,8 MB, gli altri di
Trento < 1 MB. Stimati: `lom_boschi_carta_forestale` 150–300 MB (~1.600 richieste ArcGIS, 30–60 min), Bolzano 20–60 MB in
tutto (WFS a pagine di 1.000).

**Prove**: `tests/test_nord_est_lombardia.py` (9, campioni veri in `tests/campioni/lombardia_*`, `trento_*`, `bolzano_*`);
adattate `test_regioni_t3b.py` (regioni nuove, chiave della sostituzione unica con la provincia) e `test_allegati.py`.

## Registro normativo FER (18/12/2026)

Decisione di Paolo del 18/12/2026 (opzione A). `fv_vincoli/norme.toml` elenca, un `[[atto]]` per atto, **solo estremi e
link** (nessuna interpretazione: le sintesi restano in `allegati.toml`): ente, tipo, numero, data, pubblicazione
(BUR/G.U. con numero), entrata in vigore, titolo ufficiale, link ufficiale (`url_copia` se si ha solo una copia non
ufficiale), `verificato` (data o «da confermare»), stato (in vigore / impugnata / in attesa del BUR / progetto di legge
/ abrogata), prossima scadenza con la fonte, regole collegate (`tos_*`, `pug_*`, `umb_*`…) e voce dell'Allegato 1.
Le regioni senza legge né progetto (Lazio, Campania, Basilicata) stanno in `[[senza_atto]]`.

- Atti nazionali: D.Lgs. 190/2024 (artt. 11-bis e 12), D.L. 175/2025, L. 4/2026, D.Lgs. 178/2025, DM 21/06/2024, DM MASE
  n. 291 dell'08/09/2026 (saturazione delle reti: estremi solo da fonti secondarie, «da confermare»).
- Verificati il 18/12/2026 sulle pagine ufficiali: G.U./Normattiva per gli atti nazionali (tranne il DM 291), BURP per
  la Puglia, Demetra/BURERT per l'Emilia-Romagna (L.R. 15/2026: BURERT n. 281 del 27/10/2026), schede dei ricorsi della
  Corte costituzionale per l'Umbria. Umbria: udienza del 17/11/2026 sui ricorsi 48/2025 e 11/2026, **nessuna sentenza
  depositata al 18/12/2026** (l'ord. 189/2026 riguarda solo l'intervento di un terzo). Marche: PdL 73 approvata il
  15/12/2026, «in attesa del BUR» (sito del Consiglio non raggiungibile da qui: «da confermare»). Liguria: termine per
  l'impugnazione scaduto il 06/12/2026, esito del Consiglio dei ministri da confermare. Il resto mantiene la data delle
  ricerche precedenti o «da confermare».
- Scadenze (art. 127 Cost., 60 giorni dalla pubblicazione): `norme.scadenze()`.
- `norme.py` (solo libreria standard): `atti()`, `per_regione()`, `per_regola()`, `scadenze()`, `per_allegato()`.
- Allegato 1: `allegati.legislazione()` aggiunge la chiave `norme`; i testi verificati non cambiano (prova:
  `legislazione(..., con_norme=False)` dà lo stesso risultato senza la chiave). Nel PDF due tabelle «Atti regionali» e
  «Atti nazionali» dopo «leggi e piani» (`fv_vincoli_relazione.blocchi_norme`; prova sui blocchi in
  `fase4-server/tests/test_fv_vincoli_norme.py`).
- Rotta `GET /api/fv-vincoli/norme?regione=&scadenze=true`; nella pagina la sezione «Norme regionali e scadenze»
  (`fv_vincoli.js`, `normeRegionali`), prima delle verifiche non fatte.
- **Veneto, D.G.R. 1540 del 16/12/2026** (BUR n. 182 del 23/12/2026; aggiunta il 31/12/2026): atto `ven_dgr1540_2026` e regola
  informativa `ven_dgr1540` (SUER, oneri 0,025 %, compensazioni 1–3 % e 1–4 %, garanzia per il ripristino). Le soglie di
  attività libera, PAS e AU restano quelle del D.Lgs. 190/2024: `idonee.procedura` non cambia. La delibera non dà una legge
  sulle aree idonee: disegno di legge ancora in Consiglio, PIZAT ancora in approvazione. Fuori dagli allegati l'idroelettrico.
- Prove: `tests/test_registro_normativo.py` (forma dei dati, tutte le 20 regioni, collegamenti alle regole, Allegato 1).

## Veneto e Friuli-Venezia Giulia (18/12/2026)

Agente `veneto-fvg`, ramo `claude/2026-12-18-lac-veneto-fvg`. Due moduli nuovi: `fv_vincoli/regioni/veneto.py` e
`fv_vincoli/regioni/friuli_venezia_giulia.py` (convenzione `regione` / `sostituisce` della tappa 3b). Licenze lette il
18/12/2026 **dataset per dataset**: Veneto nei metadati del catalogo IDT
(`https://idt2.regione.veneto.it/geoportal/rest/document?id=<id>`), FVG nei metadati RNDT della Regione
(`https://geodati.gov.it/RNDT/csw`, identificativi `r_friuve:…`).

**Veneto** (geoserver `https://idt2-geoserver.regione.veneto.it/geoserver/ows`, workspace `rv`; ARPAV
`https://gaia.arpa.veneto.it/geoserver/ows`). Il PTRC 2020 **non** è un piano paesaggistico (art. 143): gli strati
paesaggistici sono ricognitivi.

| Strato | Fonte | Licenza (metadati) | Effetto | Sostituisce |
|---|---|---|---|---|
| `ven_paesaggio_142_acque` | corsi d'acqua vincolati e parzialmente vincolati per provincia (fascia di 150 m calcolata dall'asse), perimetro di vincolo dei laghi (PTRC 1992), linea di costa (fascia di 300 m) | IODL 2.0; costa CC BY | condiziona / esclude (legge) | `paesaggio_142_acque` |
| `ven_paesaggio_142_montagne` | `c1102031_ambiti1600m` | IODL 2.0 | condiziona / esclude (legge) | `paesaggio_142_montagne` |
| `ven_vincolo_idrogeologico` | `c1102011_vincoloidrogeolog` (266 comuni) | CC BY | condiziona (legge) | `vincolo_idrogeologico` |
| `ven_elettrodotti_at` | `linee_elettriche` della CTR, solo tipologia 010200 (alta tensione, ~30.000 tratti) | IODL 2.0 | segnala (legge) | – (si somma a OSM) |
| `ven_reticolo` | ARPAV, grafo idrografico 1:10.000 (53.689 tratti), fascia di 10 m | CC BY 3.0 | esclude (legge, R.D. 523/1904 art. 96 f) | `reticolo_polizia_idraulica` |

Non costruiti: art. 136, boschi e zone umide (solo PTRC 1992 o fuori dal WFS: resta il SITAP), siti contaminati e
bonifiche (metadati «CCBY NC ND»; i centroidi ARPAV CC BY del 2019 non dicono se il procedimento è aperto, D14), aree
idonee (nessuna legge regionale in vigore). Voci dell'Allegato 2: `ven_paesaggio_136`, `ven_bonifiche`,
`ven_reticolo_demanio`.

**Friuli-Venezia Giulia** (geoserver `serviziogc.regione.fvg.it/geoserver/ows`: in https non rispondeva dal workspace,
in http sì; il modulo prova https e poi http). Strati del **PPR-FVG** (D.P.Reg. 0111/Pres del 24/04/2018, piano
approvato ai sensi dell'art. 143) e reticolo:

| Strato | typeName | Licenza (metadati RNDT) | mostrabile | Sostituisce |
|---|---|---|---|---|
| `fvg_ppr_136` | `PPR:v_paesaggi_delimitazione_art_136` (50), `v_cavita_naturali_art_136` (25 punti) | «Dato pubblico» (cavità CC BY 4.0) | no | `paesaggio_136` |
| `fvg_ppr_142_acque` | fasce della battigia marittima e lagunare, `v_laghi_aree_tutelate`, `v_corsi_acqua_aree_tutelate` | «Dato pubblico» (battigia marittima CC BY 4.0) | no | `paesaggio_142_acque` |
| `fvg_ppr_142_montagne` | `v_montagne_oltre_1600_m`, `v_ghiacciai`, `v_circhi_glaciali` | «Dato pubblico» | no | `paesaggio_142_montagne` |
| `fvg_ppr_142_boschi` | `v_territori_coperti_da_foreste_e_boschi` (18.602) | «Dato pubblico» | no | `paesaggio_142_boschi` |
| `fvg_ppr_142_umide` | `v_aree_umide` (3 zone Ramsar) | «Dato pubblico» | no | `paesaggio_142_umide` |
| `fvg_ppr_142_usi_civici` | `v_usi_civici` (13.477) | «Dato pubblico» | no | `paesaggio_142_usi_civici` |
| `fvg_ppr_142_archeo` | `v_zone_interesse_archeologico` (1.534) | **CC BY 4.0** | sì | `paesaggio_142_archeo` |
| `fvg_reticolo` | `IDROGRAF:COM_V_GIS_P_CORSI_ACQUA` (7.800), fascia di 10 m | non dichiarata | no | `reticolo_polizia_idraulica` |

«Dato pubblico» non è una licenza: il D.P.Reg. 0174/Pres/2008 art. 5 rimanda alla «licenza standard» senza nominarla e
la pagina della Regione sui dati cartografici parla di IODL 2.0 «salvo giustificati motivi». Per la regola del progetto
(licenza non dichiarata → solo elaborazioni) questi strati sono `mostrabile = false` finché la Regione non conferma
(Allegato 2, `fvg_licenza_ppr`). Le viste del geoserver FVG e dell'ARPAV non hanno chiave primaria: le pagine si chiedono
con `sortBy` (`id`, `CODICE_FVG`, `hydroid`), altrimenti la seconda pagina dà un'eccezione. Vincolo idrogeologico e
incendi del FVG erano già negli strati nazionali. Non trovati come dati aperti: siti contaminati, elettrodotti della CTRN,
cartografia delle aree idonee della L.R. 2/2025 (`CER:AUTOSTRADE_AREE_IDONEE` è la fascia statale delle autostrade).
Voci dell'Allegato 2: `fvg_licenza_ppr`, `fvg_bonifiche`, `fvg_elettrodotti`, `fvg_reticolo_demanio`.

**Ruoli** (`regole_idonee.toml`): `beni_tutelati` += `ven_paesaggio_142_*`, `fvg_ppr_136`, `fvg_ppr_142_*` (altrimenti,
tolti i nazionali dalla sostituzione, la regola dei 500 m dai beni non li vedrebbe). Nessuna regola nuova: nessuna
cartografia regionale delle aree idonee pubblicata.

**Dopo l'unione col ramo `nazionale-reticolo`**: `reticolo_polizia_idraulica` entra nel registro; togliere l'eccezione
in `tests/test_regioni_t3b.py::test_registro_regionale_coerente`.

**Sul server** (venv della fase 18):

```bash
cd /srv/energia/eugenio/fase18-fv-vincoli
/srv/energia/venv-fv18/bin/python -m fv_vincoli scarica --modulo regioni.veneto
/srv/energia/venv-fv18/bin/python -m fv_vincoli scarica --modulo regioni.friuli_venezia_giulia
```

Stime: Veneto ~60–90 MB in tutto (reticolo 53.689 linee ~25 MB, elettrodotti AT ~30.000 tratti ~10 MB, fasce dei fiumi
~15 MB, vincolo idrogeologico ~20 MB), 10–20 minuti; FVG ~80–120 MB (boschi 18.602 e usi civici 13.477 poligoni),
10–20 minuti. Prova su un riquadro: `python -m fv_vincoli.regioni.veneto scarica --dest /tmp/prova --bbox 11.65 45.28
11.80 45.38` (18/12/2026 dal workspace: fiumi 42, vincolo idrogeologico 34, elettrodotti 185, reticolo 425; montagne
«nessun elemento», giusto in pianura) e `python -m fv_vincoli.regioni.friuli_venezia_giulia scarica --dest /tmp/prova
--bbox 13.0 45.9 13.2 46.1` (136: 15, acque 63, boschi 259, usi civici 11, archeologia 71, reticolo 298).

**Prove**: `tests/test_veneto_fvg.py` (10, campioni veri in `tests/campioni/veneto_*.json` e `fvg_archeo.json`; per gli
strati FVG senza licenza solo la struttura vera con valori sintetici, `fvg_*_struttura.json`).

## Toscana, Marche e Lazio: lacune dei vincoli FV (18/12/2026)

Agente `centro`, ramo `claude/2026-12-18-lac-centro`. Solo strati (nessuna regola delle aree idonee: quelle delle Marche
stanno nel ramo `claude/2026-12-16-marche-aree-idonee`). Ricerca fatta il 18/12/2026 dai servizi delle Regioni.

| id | fonte | licenza (dove è dichiarata) | effetto norma / prudente | sostituisce |
|---|---|---|---|---|
| `tos_pit_136`, `tos_pit_142_acque` (a, b, c), `tos_pit_142_montagne` (d, e), `tos_pit_142_boschi` (g), `tos_pit_142_umide` (i), `tos_pit_142_archeo` (m) | Geoscopio, archivio unico del PIT con valenza di piano paesaggistico: https://www502.regione.toscana.it/geoscopio/download/piano_paesaggistico/progetto_qgis/INTEGRAZIONE_DEL_PIT_CON_VALENZA_DI_PIANO_PAESAGGISTICO.7z (236 MB; solo gli shapefile vigenti) | **CC BY-SA 4.0** (`licenza_ccbysa.pdf` nell'archivio; la scheda RNDT r_toscan:80e3b644-… dice «CC BY»: vale la più restrittiva), mostrabili | condiziona / esclude (legge) | i rispettivi `paesaggio_*` |
| `tos_vincolo_idrogeologico` | Geoscopio, https://www502.regione.toscana.it/geoscopio/download/tematici/rd3267_1923/rd3267_1923.zip (mosaico provinciale 2007, EPSG:3003 senza .prj: lo scrive l'adattatore) | **CC BY 4.0** (`licenza_ccby_40.pdf` nell'archivio; RNDT r_toscan:ad806fa8-…), mostrabile | condiziona / condiziona | `vincolo_idrogeologico` |
| `mrc_reticolo` | Regione Marche, repertorio: https://static.regione.marche.it/Portals/0/Paesaggio_Territorio_Urbanistica/Cartografia/Banche_dati/Idrografia-2019-Reticolo.zip (99.533 corsi d'acqua, 2.201 canali, EPSG:7792) | **CC BY 4.0** (pagina del repertorio), mostrabile | segnala, fascia 10 m (R.D. 523/1904 art. 96 f) | `reticolo_polizia_idraulica` (da aggiungere all'unione) |
| `lzo_ptpr_136`, `lzo_ptpr_142_acque`, `_montagne`, `_boschi`, `_usi_civici`, `_umide`, `_archeo` | GeoServer del geoportale del Lazio (https://geoportale.regione.lazio.it/geoserver/ows), PTPR Tavola B | **non dichiarata** (GeoNode «not_specified», vincolo d'uso «Unico vincolo: nominare la fonte del dato»): solo elaborazioni | condiziona / esclude | i rispettivi `paesaggio_*` |
| `lzo_ptpr_134c` | idem, beni identitari tipizzati (art. 134 c. 1 lett. c) | idem | condiziona / esclude | – |
| `lzo_acque_pubbliche` | idem, acque pubbliche (linee della Tavola B) | idem | segnala, fascia 10 m | `reticolo_polizia_idraulica` (da aggiungere all'unione) |
| `lzo_dbgt_elettrodotti` | idem, DBGT 2014 «Tratto di linea della rete elettrica» (451.678 tratti, senza tensione) | idem | segnala (vicino 50 m) | – |

Note tecniche: il GeoServer del Lazio arrotonda le coordinate a 4 decimali (in EPSG:4326 ~10 m): si chiede EPSG:25833 e si
trasforma. `static.regione.marche.it` non manda l'intermedio GlobalSign: aggiunto in `fv_vincoli/certificati/`. L'archivio
7z del PIT si apre con `py7zr` (in `requirements.txt`) o, se manca, con il comando `7z`.

**Non fatto, voci nell'Allegato 2** (`allegati.toml`, in fondo): Toscana – reticolo di gestione L.R. 79/2012
(`tos_reticolo_lr79`: pubblicato solo come allegato delle delibere su regione.toscana.it, che risponde 403 ai programmi;
resta lo strato nazionale da OpenStreetMap); Marche – PPAR e beni paesaggistici (`mrc_ppar`), vincolo idrogeologico,
siti contaminati (nessun dato aperto); Lazio – aree idonee (nessuna legge né cartografia regionale il 18/12/2026),
vincolo idrogeologico, siti contaminati; `lzo_licenza_geoportale` spiega perché gli strati del Lazio non si mostrano.
Elettrodotti: Toscana (solo nei DBT provinciali in 7z, non fatto) e Marche (la CTR 2019 ha solo i tralicci) restano
agli strati nazionali.

**Sul server**:

    cd /srv/energia/eugenio/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/pip install 'py7zr>=0.20'
    /srv/energia/venv-fv18/bin/python -m fv_vincoli scarica --modulo regioni.toscana   # anche i tre strati del 10/12
    /srv/energia/venv-fv18/bin/python -m fv_vincoli scarica --modulo regioni.marche
    /srv/energia/venv-fv18/bin/python -m fv_vincoli scarica --modulo regioni.lazio     # elettrodotti: 451.678 tratti, ~1 ora

Prove: `tests/test_centro.py` (11 + 1 saltata finché lo strato nazionale del reticolo non è unito), su campioni veri
(Toscana, Marche) e su risposte del Lazio con struttura vera e valori sintetici. `test_regioni_t3b.py`: Marche e Lazio
fra le regioni ammesse.

## Decisioni di Paolo del 18/12/2026

Applicate dall'agente «decisioni» il 18/12/2026 (prove: `tests/test_decisioni_18_12.py`, più le prove esistenti
aggiornate). Dove le sezioni sopra dicono il contrario, vale questa.

- **18/12/2026 – Polizia idraulica (R.D. 523/1904 art. 96 lett. f).** Reticoli ufficiali regionali «esclude» per legge in
  tutte e due le letture (tolti `effetto_legge`/`nota_scelta` dove era una decisione), con la nota «Fascia misurata
  dall'asse del corso d'acqua, non dalla sponda o dal confine demaniale: da verificare con il gestore (Genio civile,
  Consorzio di bonifica)»: `cam_reticolo_polizia_idraulica`, `sic_reticolo_ctr`, `sar_reticolo`, `er_dbtr_idrografia`,
  `pie_`, `lig_`, `lom_`, `bz_reticolo_polizia_idraulica`, `ven_reticolo`, `fvg_reticolo`, `mrc_reticolo`,
  `lzo_acque_pubbliche` (sono tutti gli strati con `sostituisce = ["reticolo_polizia_idraulica"]`, Trento a parte).
  Trento (`tn_reticolo_polizia_idraulica`, L.P. 18/1976) resta «condiziona» / prudente «esclude». Nazionale da
  OpenStreetMap (`reticolo_polizia_idraulica`): «segnala», prudente «condiziona», origine legge, tracciato indicativo.
- **18/12/2026 – DBSN dell'IGM fonte ufficiale per la V4.** `igm_autostrade`, `igm_strade_principali`, `igm_ferrovie`,
  `igm_aeroporti` tolti da `[fonti] non_ufficiali` di `regole_idonee.toml`; gli elementi che il DBSN ha preso da
  OpenStreetMap (metadato di istanza 03, 21, 23) restano non ufficiali (fonte dell'esito). Il terreno a ~37 m dall'A14
  del campione di Rimini risulta «idonea» (`test_dbsn_fonte_ufficiale_decisione_18_12`).
- **18/12/2026 – Fasce di rispetto del Codice della strada in tutta Italia «condiziona» per decisione** (minimo di
  legge «condiziona»). Nuovo strato `igm_fasce_stradali` (gruppo «idonee» come `er_dbtr_strade`, modulo
  `strati_infrastrutture_igm`) **senza archivio proprio**: legge `igm_autostrade` e `igm_strade_principali` (nuovo campo
  di registro `archivi`) con la fascia per tipo (nuovo campo `fasce_per_tipo`, generale, in `archivio.valuta_strato`;
  una chiave «archivio:tipo» vale solo per quell'archivio, es. gli svincoli): 60 m autostrade, raccordi, svincoli e aree
  autostradali (tipo A), 40 m extraurbane principali e loro svincoli (B), 30 m extraurbane secondarie (C), fuori dai
  centri abitati (D.P.R. 495/1992 art. 26 c. 2). Fasce dall'asse (la legge le misura dal confine stradale: per
  difetto); il perimetro dei centri abitati non è un dato aperto (nota dello strato e voce `fasce_strade_igm`
  dell'Allegato 2). In Emilia-Romagna `er_dbtr_strade` (esclude per decisione, DC) ha ora
  `sostituisce = ["igm_fasce_stradali"]`: dentro la regione le fasce non contano due volte; se il DBTR non risponde
  restano quelle del DBSN. Le due regole «informa» `naz_fascia_extraurbana_principale` e `_secondaria` sono **tolte**
  (al loro posto un commento): lo strato di vincolo dice la stessa cosa con un effetto, tenerle avrebbe ripetuto la
  fascia nella relazione; resta `naz_fascia_autostrada`, che vale anche dove l'archivio IGM manca. Nuovo anche
  `FV.archivi_strato(s)` (lo usa `/info` della fase 4 per «pronto») e i controlli del registro su `fasce_per_tipo`,
  `archivi`, `solo_tipi`, `senza_tipi`; `regioni.costruisci_tutti` salta gli strati con `archivi`.
- **18/12/2026 – Lazio.** Tutti gli strati `lzo_*` `mostrabile = true`, licenza «Regione Lazio – Geoportale: unico
  vincolo d'uso citare la fonte (vincolo dichiarato nei metadati GeoNode)», attribuzione invariata. La voce
  `lzo_licenza_geoportale` dell'Allegato 2 resta come nota (categoria «letture»): licenza non nominata, geometrie
  mostrate con l'attribuzione, fa fede la Tavola B del PTPR.
- **18/12/2026 – Friuli Venezia Giulia.** I sei strati del PPR con «Dato pubblico» (`fvg_ppr_136`, `_142_acque`,
  `_142_montagne`, `_142_boschi`, `_142_umide`, `_142_usi_civici`) `mostrabile = true`, licenza «IODL 2.0 (D.G.R. FVG
  2626/2014: dati regionali in IODL 2.0 salvo giustificati motivi; metadati: «Dato pubblico»)», attribuzione «Regione
  autonoma Friuli Venezia Giulia – Piano paesaggistico regionale (IRDAT, IODL 2.0)». `fvg_reticolo` resta solo per le
  elaborazioni: il suo metadato (r_friuve:m1821-cc-i1299) è registrato come «non dichiarata», senza «Dato pubblico».
  Voce `fvg_licenza_ppr` dell'Allegato 2 trasformata in nota (categoria «letture», solo se un bene del PPR è trovato).
- **18/12/2026 – Sardegna.** `sar_pai_fascia_30ter` «condiziona» in tutte e due le letture, origine «decisione»,
  minimo di legge «condiziona» (tolta la `nota_scelta`).
- **18/12/2026 – Sicilia, livello di tutela 3** «esclude» per legge in tutte e due le letture: nuovo strato
  `sic_ppr_livello_3` **senza archivio né scarico nuovo** (legge `sic_ppr_regimi_normativi`, solo gli elementi di tipo
  «livello di tutela 3»: nuovo campo `solo_tipi`); `sic_ppr_regimi_normativi` con `senza_tipi = ["livello di tutela 3"]`
  resta per i livelli 1, 2 e le aree di recupero (condiziona / prudente esclude). Prova sul campione vero di Ragusa.
- **18/12/2026 – Liguria, PTCP del 1990.** Effetti confermati; articoli delle Norme di attuazione (D.C.R. 6/1990 e
  varianti) letti sul testo pubblicato dalla Regione
  (https://srvcarto.regione.liguria.it/repertoriocartografico/documentazione/ptcp_ass_ins_norme.pdf, citato dal
  metadato della mappa 1461): Conservazione art. 39 (NI-CE), 43 (ID-CE), 48 (IS-CE), 51 (ANI-CE), anche 36 (parchi
  urbani) e 57 (manufatti emergenti), art. 70 per l'assetto vegetazionale; Mantenimento art. 52 (ANI-MA) e 49 ter
  (IS-MA-CPA). Nel campo `norma` di `lig_ptcp_conservazione` e `lig_ptcp_mantenimento`.
- **18/12/2026 – Liguria, aree di crisi industriale complessa.** Regola `lig_3a12_crisi`: nota «Perimetro per comune
  intero: verificare la delimitazione nel decreto MIMIT dell'area di crisi».
- **18/12/2026 – Restano come sono:** zone di rispetto paesaggistico di Bolzano, regie trazzere, PIT toscano BY-SA,
  fossi senza nome, scelte RTN e le altre scelte minori.

**Sul server.** Nessuno scarico nuovo. Gli archivi `lzo_*` e `fvg_ppr_*` già costruiti con `mostrabile = false` nella
tabella `info` restano nascosti (l'archivio prevale sul registro) finché non si ricostruiscono o non si aggiorna la
tabella `info`:

    cd /srv/energia/eugenio/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/python - <<'FINE'
    import sqlite3, fv_vincoli as F
    for s in F.registro():
        p = F.file_archivio(s["id"])
        if s["id"].startswith(("lzo_", "fvg_ppr_")) and p.exists():
            db = sqlite3.connect(p)
            db.executemany("INSERT OR REPLACE INTO info VALUES (?, ?)", [("mostrabile", "true" if s["mostrabile"] else "false"),
                           ("licenza", s["licenza"]), ("attribuzione", s["attribuzione"])])
            db.commit(); db.close(); print("aggiornato", p.name)
    FINE

poi riavviare l'api (gli archivi si aprono con `immutable=1`).

## Campi con lo stesso nome negli shapefile (20/12/2026)

Il primo scarico della Toscana sul server (19/12) non ha costruito `tos_pit_142_umide`: nello shapefile
`vt_pae_lett_i` del PIT il campo «AP_RAMSAR_» compare due volte (nomi tagliati a 10 caratteri) e la lettura per nome del
blocco Arrow si fermava con `KeyError: Field "AP_RAMSAR_" exists 2 times in schema`. Ora `scaricatori.leggi_vettoriale`
(tramite `colonne_senza_doppioni`) salta i campi ripetuti con un avviso nel registro, per qualunque file; ogni blocco
tiene solo le colonne chieste (GDAL scarta una sola copia di un campo ripetuto). Provato sul file vero: 11 zone umide.
Prova `tests/test_campi_doppi.py` con uno shapefile costruito con due campi omonimi. Per ricostruire lo strato sul
server: `python -m fv_vincoli.regioni.toscana scarica --solo tos_pit_142_umide --dest … --tmp …`.

## Scaricamento OpenStreetMap più robusto (20/12/2026)

Sul server, la notte tra il 19 e il 20/12, due `strati_infrastrutture scarica` lanciati insieme sulla stessa cartella
dei temporanei si sono cancellati a vicenda l'estratto Italia (uno era rimasto aperto in una sessione tmux). Ora:

- un **blocco sul file** (`italy-latest.osm.pbf.blocco` nei temporanei) ferma subito il secondo «scarica» con un
  messaggio; il blocco cade da sé se il processo muore;
- la **data dell'estratto** si legge prima del filtro: un file sparito a metà non ferma più la costruzione;
- l'indirizzo di Geofabrik è quello nuovo, `europe/italy/italy-latest.osm.pbf` (il vecchio risponde 301);
- con un errore il comando esce con **1** (prima sempre 0).

Promemoria: la cartella dei dati deve essere scrivibile da chi lancia il comando (`sudo chown -R ubuntu:ubuntu
/srv/energia/dati/fv_vincoli` prima, `1000:1000` dopo); `--tieni-pbf` conserva l'estratto per ripartire con
`costruisci --pbf …` senza riscaricarlo. Esito del 20/12: 12 archivi, fra cui `reticolo_polizia_idraulica` con
510.507 tratti; DBSN IGM: autostrade 46.822, strade principali 874.347, ferrovie 131.281, aeroporti 639.
