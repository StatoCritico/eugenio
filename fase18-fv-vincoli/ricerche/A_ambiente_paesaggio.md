# Fase 18 – Ricerca dell'agente A: ambiente, paesaggio, beni culturali (30/11/2026)

Fonti, licenze e lacune degli strati dei gruppi «ambiente», «paesaggio» e «beni_culturali» (registro:
`fv_vincoli/registro.toml`; codice: `strati_ambiente.py`, `strati_paesaggio.py`). Indirizzi interi. «Verificato» vuol dire
letto il 30/11/2026 sulla pagina o sui metadati indicati; «da verificare» vuol dire che non è stato possibile leggerlo.

## 1. Cosa risponde dal workspace (prove del 30/11/2026, sera)

| Servizio | Indirizzo | Esito dal workspace | Conseguenza |
|---|---|---|---|
| SITAP (MiC), WFS GeoServer | https://sitap.cultura.gov.it/geoserver/wfs?service=WFS&request=GetCapabilities | **nessuna risposta** (tempo scaduto; anche https://sitap.cultura.gov.it/) | i nomi degli strati e i conteggi nel README vengono dalla sessione precedente dell'agente A (stesso giorno): vanno ricontrollati sull'host con `scarica --bbox` prima della costruzione completa |
| Geoportale nazionale (MASE), WFS MapServer IBA, Ramsar, Natura 2000 | http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/IBA.map&service=WFS&request=GetCapabilities (e `RAMSAR.map`, `SIC_ZSC_ZPS.map`) | **«Access Denied»** (Akamai) a ogni richiesta; in https 403 | sull'host: pagine di 500 con 3 s di pausa e 5 tentativi (già nel codice). Se anche l'host è bloccato, IBA e Ramsar restano `non_disponibile` |
| EEA, cartelle WebDAV | https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natura2000_p_2024_v01_r00/ | **nessuna risposta** (tempo scaduto) | il codice prova la NatDA 2025-2026 e poi la 2024-2025; con l'EEA ferma scatta il ripiego (MASE per Natura 2000, SITAP per i parchi), segnato `mostrabile = false` |
| Vincoli in Rete | http://vincoliinrete.beniculturali.it/VincoliInRete/ | **503** | si usa la copia nel SITAP (`sitap_ws:tab_vir_v_geo_anagrafica_beni`, `tab_vir_geo_aree_archeol_vincolate`) |
| OpenStreetMap, terre emerse | https://osmdata.openstreetmap.de/download/land-polygons-split-4326.zip | **200** | fascia costiera di 300 m ricostruita: funziona anche da qui |

## 2. Fonti nazionali e licenze

| Strato | Fonte | Licenza | Dove si legge la licenza | `mostrabile` |
|---|---|---|---|---|
| `natura2000` | EEA «Natura 2000 (vector) – version end 2024» (pubblicato il 1/12/2025) | **CC BY 4.0**, titolare DG Environment | metadati EEA https://sdi.eea.europa.eu/catalogue/srv/api/records/91357f39-7866-41ce-b447-43905c364ec8 e pagina https://www.eea.europa.eu/data-and-maps/data/natura (verificato: «License CC-BY 4.0», versioni precedenti con lo stesso testo) | sì |
| `natura2000` (ripiego) | WFS MASE `SIC_ZSC_ZPS.map`; trasmissione di dicembre 2025 https://download.mase.gov.it/Natura2000/Trasmissione%20CE_dicembre2025/ | solo fini non commerciali, vietate distribuzione e modifiche (testo della cartella del MASE, letto dalla sessione precedente) | – | **no** |
| `aree_protette` | EEA «Nationally designated areas» (CDDA/NatDA), solo Italia | **CC BY 4.0** (come le altre banche dati EEA; i metadati della versione di maggio 2024 dicono «no limitations to public access»: https://sdi.eea.europa.eu/catalogue/srv/api/records/616ef48f-7196-4e30-b201-6c97808fa68a) | da riverificare sulla versione 2025-2026 quando l'EEA risponde | sì |
| `aree_protette` (ripiego) | SITAP `parchi_nazionali`, `parchi_regionali` | non dichiarata | – | **no** |
| `iba`, `ramsar` | Geoportale nazionale (MASE) | **ambigua**: le note legali del Geoportale citavano CC BY-SA 3.0 IT per i dati e CC BY-NC-SA 3.0 IT per il servizio di download (discussione pubblica: https://lists.openstreetmap.org/pipermail/talk-it/2017-March/058086.html); i GetCapabilities non si leggono da qui | lettera al MASE (decisione V10) | **no** |
| `paesaggio_136`, `paesaggio_142_*`, `unesco` | SITAP del MiC https://cultura.gov.it/sitap-sistema-informativo-territoriale-ambientale-e-paesaggistico | **non dichiarata**; i metadati INSPIRE del MiC dicono solo «Nessuna limitazione al pubblico accesso» (accesso, non riuso): https://inspire-geoportal.ec.europa.eu/srv/api/records/m_bac:00003:20130520:144205_DS4 | la pagina del MiC avverte che la banca dati **non è esaustiva** e ha accuratezza variabile: cartografia ricognitiva, non certificativa | **no** |
| `beni_culturali_*`, `aree_archeologiche` | Vincoli in Rete https://cultura.gov.it/vincoli-in-rete-ricerca-sia-di-tipo-alfanumerico-che-cartografico (copia nel SITAP) | non dichiarata | – | **no** |
| `paesaggio_142_acque` (costa ricostruita) | OpenStreetMap, terre emerse | **ODbL 1.0** | https://osmdata.openstreetmap.de/ | il pezzo OSM sì, ma l'archivio unico con il SITAP **no** (vince la licenza più chiusa) |

Regola applicata nel codice (decisione V2 ancora aperta, proposta come per Terna e AGREA): gli strati senza licenza
dichiarata o con licenza restrittiva si usano **solo per gli esiti** (quote, distanze, nomi, fasce); la sola funzione che
restituisce geometrie degli elementi (`strati_ambiente.elementi_mostrabili`) dà `PermissionError` se lo strato non è
mostrabile nel registro **o** nell'archivio (un archivio costruito da un ripiego chiuso non si mostra). Nell'esito c'è
`mostrabile`; la parte del terreno coperta (`_geom`, privata) serve solo all'analisi per la superficie utilizzabile e
`esiti_pubblici` la toglie (che cosa disegnare nel PDF è la decisione V3).

## 3. Due letture (decisione V1) e fasce

- `effetto` (contratto) = lettura **«norma»**; `effetto_prudente` = lettura **«prudente»** (criterio dell'analista: l'ing.
  Amore nel webinar del 25/11/2026 scarta sempre le aree degli artt. 136, 142, 143). Nel registro: artt. 136 e 142, beni
  culturali dichiarati, aree archeologiche, Ramsar, aree protette → «condiziona» / «esclude»; Natura 2000 → «condiziona»
  in entrambe (VINCA, proposta V5); IBA, UNESCO, beni solo catalogati → «segnala» / «condiziona».
- Ogni esito ha `letture = {"norma": {effetto, esclusa_m2, quota_esclusa}, "prudente": {…}}`: l'analisi calcola l'area
  utile in tutte e due senza che il modulo scelga.
- `fasce`: per ogni distanza (`fasce_m` del registro: 0, 150, 300, 500, 1.000, 3.000 m; 2.000 per gli strati ambientali;
  più `fascia_m`, `vicino_m` e le distanze di `regole_idonee.toml` dell'agente C, compresa `vincolo_beni_m` per i «beni
  tutelati») la quota del terreno entro quella distanza (`tutto` se ≥ 99,9 %), nel formato di `idonee.py`.
- Attenzione: con `effetto` = «norma» l'analisi dell'agente E, che oggi guarda solo `effetto`, toglie dalla superficie
  utilizzabile meno di prima (boschi, zone umide, parchi, aree archeologiche, Ramsar erano «esclude»): deve leggere
  `letture` o `effetto_prudente` per la seconda lettura.

## 4. Cosa manca, Regione per Regione

### 4.1 Piani paesaggistici con servizi aperti (da aggiungere come fonti principali e **mostrabili**)

Stato al 30/11/2026: il SITAP ha copie di strati regionali (elenco in `strati_paesaggio.py`), ma con la licenza non
dichiarata del SITAP. Dove la Regione pubblica lo stesso dato con licenza aperta conviene prenderlo dalla Regione.

| Regione | Servizio o scarico | Licenza | Stato |
|---|---|---|---|
| Piemonte | PPR, tavola P2 in shapefile, es. https://www.datigeo-piem-download.it/direct/Geoportale/RegionePiemonte/PPR/Bene_ex_L_1497_39_linee.zip (metadati https://inspire-geoportal.ec.europa.eu/srv/api/records/r_piemon:53d7561e-b2c9-49ee-8c45-f780c4bd5a11) | **CC BY 4.0** (verificato nei metadati) | da aggiungere; boschi: vale la Carta forestale 2016 del Geoportale Piemonte. **Art. 143: nessun ulteriore contesto in Piemonte** (https://www.regione.piemonte.it/web/node/16368) |
| Basilicata | WFS http://rsdi.regione.basilicata.it/rbgeoserver2016/b_paes_136/wfs?request=GetCapabilities&service=WFS&version=2.0.0 (metadati https://inspire-geoportal.ec.europa.eu/srv/api/records/r_basili:7ccb5ec5:15f2438228e:-7ab4) | **IODL 2.0** (verificato), dati validati da Regione e MiC | da aggiungere (art. 136; cercare gli strati gemelli per art. 142 e beni culturali). È la Regione del webinar |
| Toscana | PIT-PPR su Geoscopio https://www502.regione.toscana.it/geoscopio/pianopaesaggistico.html | **CC BY** per vari strati del PIT, **CC BY-SA 4.0** per altri (es. centri matrice): https://www502.regione.toscana.it/geonetwork/srv/api/records/r_toscan:532330fc-128d-4547-b39e-c8bae8c81678 | licenza dei soli strati dei beni paesaggistici (artt. 136/142) da verificare strato per strato |
| Friuli Venezia Giulia | WFS PPR https://serviziogc.regione.fvg.it/geoserver/PPR/wfs?request=GetCapabilities&service=wfs&version=2.0.0 (anche `PPR:v_beni_culturali`) | da verificare (metadati INSPIRE senza licenza nel riassunto letto) | promettente: c'è anche lo strato dei beni culturali |
| Emilia-Romagna | adeguamento del PTPR al Codice (ricognizione 136/142, **usi civici** con metodologia: https://mappegis.regione.emilia-romagna.it/moka/ckan/ADEGUAMENTO_PTPR/USICIVICI/Metodologia%20di%20ricognizione%20usi%20civici%20e%20universit%C3%A0%20agrarie.pdf); beni culturali del Segretariato MiC: WFS http://www.patrimonioculturale-er.it/wfs | Regione: in genere **CC BY 4.0** (es. https://inspire-geoportal.ec.europa.eu/srv/api/records/r_emiro:2014-10-07T084252), ma alcuni dati sono a «utilizzo ristretto»; patrimonioculturale-er: «open data», licenza da leggere | riuso della fase 17; è l'unica Regione con gli usi civici cartografati secondo il relatore del webinar |
| Lombardia | servizio di mappa https://www.cartografia.servizirl.it/arcgis2/rest/services/sistemiverdi/vincoli_paesaggistici/MapServer (metadati https://inspire-geoportal.ec.europa.eu/srv/api/records/r_lombar:b73516b7-0b00-4a34-b36e-8b9671d259d6) | da verificare | ArcGIS REST, non WFS: serve un lettore apposito |
| Veneto | Geoportale IDT-RV, condizioni https://www.regione.veneto.it/web/ambiente-e-territorio/condizioni-di-utilizzo-geoportale | **IODL 2.0** per i dati della Regione, altrimenti la licenza della scheda | strati del PTRC/beni paesaggistici da individuare |
| Lazio | GeoServer https://geoportale.regione.lazio.it/geoserver/ows (es. `geonode:rispetto_5_vincoli`) | da verificare | PTPR con WFS |
| Sardegna | WFS https://webgis.regione.sardegna.it/geoserver/ows?service=WFS&version=1.1.0&request=GetCapabilities; beni architettonici del repertorio 2017 (`dbu:rep2017_beni_architettonici`) | da verificare | PPR con WFS |
| Puglia | PPTR sul SIT http://www.sit.puglia.it (metadati https://inspire-geoportal.ec.europa.eu/srv/api/records/r_puglia:96cc1031-ba4c-43a4-9aab-b2afd8da4545) | da verificare | molti strati 142/143 (ulteriori contesti) già nel SITAP; licenza regionale non letta |
| Campania, Calabria, Liguria, Abruzzo, Marche, Umbria | solo copie nel SITAP | non dichiarata | cercare i geoportali regionali |
| Sicilia, Molise, Valle d'Aosta, Trentino-Alto Adige | **nulla** di regionale nel SITAP | – | fuori dagli strati nazionali del SITAP i laghi (art. 142 b) e la costa mancano: la costa la copre la ricostruzione da OSM |

### 4.2 Art. 143 (ulteriori contesti dei PPR)

Nessuno strato nel registro: gli ulteriori contesti (sorgenti, alberi monumentali, geositi, tratturi, coni visuali…) sono
diversi in ogni PPR. Primi candidati: **Puglia** (PPTR, ricchissimo di ulteriori contesti, alcuni già copiati nel
SITAP), **Basilicata** (IODL 2.0), **Sardegna**. Proposta: uno strato `paesaggio_143` per Regione (`copertura =
"<regione>"`), effetto «condiziona» / prudente «esclude»; fuori dalle Regioni coperte l'esito resta `non_disponibile`.

### 4.3 Usi civici (art. 142 c. 1 h)

Carta nazionale quasi vuota (1.109 punti indicativi del SITAP) e 7 Regioni con poligoni nel SITAP (Campania, Friuli
Venezia Giulia, Lazio, Calabria, Umbria, Veneto). Emilia-Romagna: ricognizione del PTPR (§ 4.1). Ovunque: **l'assenza
non prova nulla**, la relazione deve dire «chiedere al Comune o al Commissario per la liquidazione degli usi civici».

### 4.4 Beni culturali regionali da incrociare con Vincoli in Rete

Il webinar chiede di incrociare i beni del MiC con quelli regionali. Candidati con servizio: Friuli Venezia Giulia
(`PPR:v_beni_culturali`), Emilia-Romagna (patrimonioculturale-er), Sardegna (repertorio 2017), Puglia (Carta dei beni
culturali sul SIT). Già nel codice (dal SITAP): Basilicata, Calabria, Liguria.

## 5. Da fare sull'host

1. `python -m fv_vincoli scarica --gruppo paesaggio --bbox 16.3 40.6 16.8 41.0` per ricontrollare i nomi degli strati del
   SITAP (dal workspace non risponde); poi lo scarico completo e `costruisci --pulisci`.
2. Se l'EEA non risponde nemmeno dall'host, la costruzione usa i ripieghi: l'archivio lo dice (`ripiego`, `mostrabile`).
3. Lettere per la licenza (V10): MiC (SITAP, Vincoli in Rete) e MASE (Geoportale: IBA, Ramsar).
