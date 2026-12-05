# Fase 18 – Ricerca dell'agente B: rischi, suolo e sole (30/11/2026)

Fonti nazionali (o il meglio disponibile) per i gruppi «rischi», «suolo» e «sole» della valutazione dei vincoli per il
fotovoltaico a terra. Verifiche fatte dal workspace il 30/11/2026 (indirizzi, licenze lette nei PDF o nelle pagine delle
licenze, dimensioni con richieste HEAD, campi letti dai file veri con richieste a intervalli, senza scaricarli interi).

## 1. Pericolosità idrogeologica – ISPRA, piattaforma IdroGEO

Pagina «Open data»: https://idrogeo.isprambiente.it/app/page/open-data (il testo viene da
`https://idrogeo.isprambiente.it/api/cms/page/open-data`).

| Dataset | File | Dimensione | Sistema | Licenza (dal PDF nello zip) | Campi |
|---|---|---|---|---|---|
| Mosaicatura frane PAI **v5.0 – 2024** | `/opendata/wms/Mosaicatura_ISPRA_2024_pericolosita_frana_PAI.zip` (FileGDB) | 789 MB (898 MB la tabella) | WGS84 UTM 32N (EPSG:32632) | **CC BY 4.0** | `per_fr_ita` = «Molto elevata P4», «Elevata P3», «Media P2», «Moderata P1», «Aree di Attenzione AA» |
| Mosaicatura idraulica **v5.0 – 2020** | `/opendata/wms/Mosaicatura_ISPRA_2020_aree_pericolosita_idraulica.zip` (3 shapefile HPH/MPH/LPH) | 753 MB (344+386+356 MB di .shp) | ETRS89 LAEA (EPSG:3035) | **CC BY-SA 4.0** | `scenario` (es. «Pericolosita' idraulica elevata - HighProbabilityHazard»); HPH 28.791 poligoni |
| Inventario frane **IFFI** (poligoni) | `/opendata/frane/frane_poly_ispra_opendata.zip` | 573 MB (778 MB .shp) | EPSG:32632 | **CC BY-SA 4.0** (PDF per regione, tutti uguali) | `id_frana`, `nome_tipo`, `nome_reg`, `nome_com`, …; 498.182 poligoni |

Note:
- La licenza delle frane PAI è cambiata: la v4.0 (2020-2021) era CC BY-SA, la v5.0 (2024) è **CC BY 4.0**. Le alluvioni
  (v5.0 – 2020) e l'IFFI restano **CC BY-SA 4.0**: gli archivi derivati (`alluvioni_p*.sqlite`, `iffi_frane.sqlite`) e
  gli eventuali estratti serviti vanno distribuiti con la stessa licenza (scritto nel registro e nelle note).
- Per le alluvioni nel 2020 mancava lo scenario elevato per la ex Autorità di bacino regionale delle Marche. ISPRA ha
  annunciato nuove mappe nazionali delle alluvioni per il 2026: lo scaricatore usa l'indirizzo della v5.0; quando
  esce la nuova versione basta cambiare `URL_ALLUVIONI` (il nome del file contiene l'anno).
- Entrambe le mosaicature hanno «valenza tecnico-scientifica»: per il valore legale e le norme d'uso vigenti valgono
  le carte delle Autorità di bacino distrettuali (art. 65 D.Lgs. 152/2006). La nota è in ogni esito.
- Il geoserver di IdroGEO (`/geoserver/idrogeo/wfs`) chiede l'accesso (401): si usano i file.
- I poligoni idraulici sono enormi (fino a 2,76 milioni di vertici, 21 milioni in tutto nel solo HPH): `make_valid` o
  `is_valid` sul poligono intero durano minuti. `scaricatori.pezzi()` taglia prima su griglia (ricorsivo a metà, con
  `clip_by_rect`) e ripara solo i pezzi finali; la semplificazione a 1 m si fa solo sui poligoni sotto 100.000 vertici.

**Effetto per classe (decisione V8 confermata da Paolo il 30/11 alle 21:31):** uno strato per classe, con il campo
`classi` nel registro; l'effetto si cambia nel registro (`effetto` = lettura «norma», `effetto_prudente` = lettura
«prudente», decisione V1 del 30/11: sceglie l'utente, predefinita «prudente»).

| Classe | Strato | Norma / prudente | Perché |
|---|---|---|---|
| Frana P4 | `frane_pai_p4` | esclude / esclude | nelle norme dei PAI (es. NTA PAI Puglia art. 13–14, PAI Po «Ee/Fa») nuove opere vietate salvo eccezioni |
| Frana P3 | `frane_pai_p3` | esclude / esclude | idem; alcune NTA ammettono opere di interesse pubblico non altrimenti localizzabili |
| Frana P2 | `frane_pai_p2` | condiziona / esclude | ammesse con studio di compatibilità geologica |
| Frana P1 | `frane_pai_p1` | condiziona / condiziona | di regola rinvio agli strumenti urbanistici |
| Frana AA | `frane_pai_aa` | condiziona / esclude | aree da studiare; alcuni PAI le equiparano a P4 fino allo studio |
| Idraulica P3 (Tr 20–50) | `alluvioni_p3` | esclude / esclude | aree «ad alta probabilità», vincoli più severi nei PAI/PGRA |
| Idraulica P2 (Tr 100–200) | `alluvioni_p2` | condiziona / esclude | studio di compatibilità idraulica |
| Idraulica P1 | `alluvioni_p1` | condiziona / condiziona | molti PAI qui lasciano libertà ai Comuni |
| Frane IFFI | `iffi_frane` | segnala / condiziona | inventario conoscitivo, non vincolo |

Scenari idraulici verificati sul testo vigente del D.Lgs. 49/2010 art. 6 c. 2 (Normattiva, 30/11/2026): a) scarsa
probabilità o eventi estremi; b) alluvioni poco frequenti, Tr 100–200 anni (media probabilità); c) alluvioni frequenti,
Tr 20–50 anni (elevata probabilità). Il c. 5 rinvia per il rischio alle 4 classi del D.P.C.M. 29/09/1998 (R1–R4).
Spiegazione per la pagina nel README (§ «Classi PAI»).

Gli scenari idraulici sono annidati (P3 ⊂ P2 ⊂ P1): la pagina non deve sommarli.

## 2. Vincolo idrogeologico (R.D. 3267/1923)

Nessun mosaico nazionale. Censimento delle fonti regionali (30/11/2026):

| Regione | Fonte | Stato | Licenza |
|---|---|---|---|
| **Piemonte** | `https://www.datigeo-piem-download.it/direct/Geoportale/RegionePiemonte/Vincolo_idrogeologico/Vinc_idro_10k_2016.zip` (shapefile EPSG:32632, 288 poligoni, 3,8 MB; trovato con la ricerca del geoportale `geonetwork/srv/ita/q`) | **fatto**, provato | CC BY 4.0 (metadati) |
| **Puglia** | ArcGIS REST `https://webapps.sit.puglia.it/arcgis/rest/services/Operationals2/AreeVincoloIdrogeologico/MapServer`, strati «Zone» 2 Bari, 3 Brindisi, 6 Foggia, 9 Lecce, 10 Taranto (609 elementi); server 10.x vecchio: solo Esri JSON, niente paginazione (si leggono gli id e poi blocchi di 200) | **fatto**, provato | **non dichiarata** → `mostrabile = false` |
| **Friuli-Venezia Giulia** | WFS `https://serviziogc.regione.fvg.it/geoserver/ZONE_VINC/wfs`, `ZONE_VINC:VINCOLO_IDROGEOLOGICO` (8,7 MB GeoJSON) | **fatto**, provato | «citazione della fonte» (metadati RNDT) |
| Emilia-Romagna | nessun dataset regionale nel catalogo (CKAN `datacatalog.regione.emilia-romagna.it`, ricerche «idrogeologico», «vincolo», «3267»): i perimetri sono di Comuni e Unioni | non disponibile | – |
| Toscana | «Regione Toscana – Vincolo Idrogeologico (RD 3267/1923)» (geonetwork `r_toscan:ad806fa8-…`), Geoscopio; il geonetwork risponde 403 al workspace | da collegare dal server | da verificare |
| Basilicata | webGIS RSDI del vincolo (digitalizzazione 2023–2024, Ufficio Foreste); `rsdi.regione.basilicata.it` risponde 503 al workspace | da collegare dal server | da verificare |
| Lombardia | «Carta delle aree soggette a vincolo idrogeologico» nel Geoportale: download a pacchetti con richiesta | non automatizzato | da verificare |
| Veneto | PTRC 1992 tav. 10, WFS `idt2-geoserver.regione.veneto.it` (non raggiungibile dal workspace) | da collegare dal server | da verificare |
| **Sardegna** | geoserver del Geoportale `https://webgis2.regione.sardegna.it/geoserver/dbu/ows`, `dbu:vincolo_idrogeologico_sardegna_rdl_3267_1923` (798 perimetri, 21 MB GeoJSON; campi comune, normativa art. 17/47, vigente_da); i vecchi indirizzi dei metadati davano 404 | **fatto**, provato il 30/11 sera | IODL 2.0 (condizioni del Geoportale, da confermare per lo strato) |

Archivio unico `vincolo_idrogeologico.sqlite` (2.936 pezzi con le prime tre regioni, più la Sardegna), regione e licenza negli attributi,
elenco delle regioni coperte e dei motivi delle altre nella tabella `info`. Effetto **condiziona** (il vincolo non vieta:
serve l'autorizzazione ai movimenti di terreno). Fuori dalle regioni coperte l'esito è `non_disponibile` con il motivo
(mai «nessuna»); se la regione non è nel contesto e non c'è nessun perimetro nei dintorni, idem.

## 3. Uso e copertura del suolo

- **Corine Land Cover 2018** (Copernicus CLMS): il download dei file richiede un account (API con token) e
  `land.copernicus.eu` / `image.discomap.eea.europa.eu` non rispondono dal workspace. **Non usato**: la Carta nazionale
  di uso del suolo ISPRA 2023 **integra già** Copernicus 2018 e la carta del consumo di suolo, a 10 m invece che a 100 m.
- **Carta nazionale di uso del suolo ISPRA** (`Uso_del_suolo_2023.tif`, 10 m, EPSG:3035, int16, 630 MB, CC BY 4.0): già
  scaricata ogni mese dal worker della fase 16 in `/srv/energia/dati/suolo/carte/`; classi (da `fase16-suolo/suolo/classi.py`):
  11 seminativi, 12 foraggere, 13 colture permanenti, 14 aree agroforestali, 16 altri usi agricoli; 2 forestale;
  3 cave e miniere; 4 urbano e aree assimilate; 5 acque; 61 zone umide; 62 altri usi non economici.
- **Carta nazionale del consumo di suolo ISPRA** (annuale, 10 m, CC BY 4.0): classi 111–126 consumato (125 fotovoltaico
  a terra, 123–124 aree estrattive), 2xx non consumato. La fase 16 scarica solo la **carta dei cambiamenti**; per il suolo
  consumato serve la carta annuale: `strati_suolo.carta_consumo_recente()` la cerca nella cartella
  `carta-nazionale-consumo-suolo-<anno>` del groupware (nome con l'anno, non un periodo, non la versione a 2,5 m).
  **Il groupware risponde 404 al workspace**: il nome del file va verificato dal server al primo giro; in alternativa
  `--consumo FILE.tif`.

Statistiche zonali (`strati_suolo.conta_classi`): finestra della carta sul riquadro del terreno riproiettato nel sistema
della carta, maschera `rasterio.features.geometry_mask` (centro del pixel dentro; per terreni più piccoli di un pixel,
tutti i pixel toccati), conteggio per classe × area del pixel, riportato alla superficie vera del terreno.
**Preparazione**: le carte si convertono in **COG** (tasselli 512, DEFLATE, senza panoramiche) con il driver COG di GDAL
incluso in rasterio (`strati_suolo.prepara_cog`), così l'api legge solo i tasselli della particella (pochi kB).

Uso per gli altri agenti:
- quota agricola del terreno (divieto del FV con moduli a terra in zone agricole: D.Lgs. 190/2024 art. 11-bis c. 2,
  introdotto dal D.L. 175/2025, conv. L. 4/2026; l'art. 20 c. 1-bis del D.Lgs. 199/2021, dal D.L. 63/2024, è abrogato
  dal 22/11/2025, correzione segnalata dall'agente C): esito
  `uso_suolo_agricolo` (`quota`, `elementi` per classe) o `strati_suolo.quota_agricola(terreno, ctx)`; è l'uso
  **rilevato**, non la zona E del PRG (lo dice la nota);
- boschi: `uso_suolo_bosco` (segnala, ripiego: il vincolo art. 142 c. 1 lett. g è del gruppo paesaggio);
- suolo consumato: `suolo_consumato` (informa, con le classi; c'è anche il fotovoltaico a terra già presente);
- cave e miniere: `cave_miniere` (idonea, art. 11-bis c. 1 lett. c, solo se cessate: nota).

## 4. Incendi (L. 353/2000)

- Il **catasto delle aree percorse dal fuoco** è comunale (art. 10 c. 2): nessun mosaico nazionale aperto. I rilievi
  dei Carabinieri forestali (SIM) non sono open data.
- **EFFIS** (Copernicus EMS, JRC): WFS `https://maps.effis.emergency.copernicus.eu/effis`, strato `ms:modis.ba.poly`
  (GeoJSON con `outputFormat=application/json; subtype=geojson`), campi `FIREDATE`, `AREA_HA`, `COUNTRY`, `COMMUNE`,
  `AGRIAREAS`, …; 20.723 elementi nel riquadro dell'Italia (con i Paesi vicini); nel campione della Murgia incendi dal
  2016 al 2026. Licenza **CC BY 4.0** (pagina «Data License»: contenuti UE sotto CC BY 4.0). Solo incendi di almeno
  ~30 ha, non quelli solo agricoli: **ripiego segnalato** (effetto «segnala»). Archivio vero costruito dal workspace il
  30/11/2026: **13.064** aree in Italia, ma **solo dal 2016** (il WFS non serve gli anni prima: i 15 anni della legge
  non sono coperti per il 2011–2015; nell'esito il periodo dei dati è dichiarato).

### 4.1 Testo della legge e fonti regionali (30/11/2026, sera)

L. 353/2000 art. 10 c. 1, testo in vigore dal 9/11/2021 (versione 6 su Normattiva,
https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:2000-11-21;353~art10!vig=2026-11-30): «Le zone boscate ed i
pascoli i cui soprassuoli siano stati percorsi dal fuoco non possono avere una destinazione diversa da quella preesistente
all'incendio per almeno quindici anni»; «è inoltre vietata per dieci anni, sui predetti soprassuoli, la realizzazione di
edifici nonché di strutture e infrastrutture finalizzate ad insediamenti civili ed attività produttive, fatti salvi i casi
in cui detta realizzazione sia stata prevista in data precedente l'incendio dagli strumenti urbanistici». Dunque: oggetto
**boschi e pascoli** (i seminativi no), **15 anni** destinazione, **10 anni** edificazione (il relatore del webinar
citava solo i 10 anni); in più 5 anni per rimboschimenti pubblici, 10 anni pascolo e caccia (solo boschi), 3 anni
prodotti del sottobosco. Il c. 2 affida ai Comuni il catasto, aggiornato ogni anno.

| Regione | Servizio | Prova dal workspace | Licenza | Uso |
|---|---|---|---|---|
| Sardegna | geoserver `webgis2.regione.sardegna.it/geoserver/dbu/ows`: `dbu:areeincendiatetipol2005…2025` (tipologie: BOSCO, PASCOLO, ALTRO; campo `tipologia` dal 2024, `tipozona` prima) e `areeincendiateperim<anno>`; zip `webgis.regione.sardegna.it/scaricocartografiaETL/cfva/areeIncendiateTipol<anno>.zip` (2005–2025) | ok (2025: 1.515 poligoni) | IODL 2.0 dal 2014 per i dati del Geoportale; metadati CFVA «fare riferimento alle specifiche»: da confermare | **fatto** |
| Friuli-Venezia Giulia | WFS `serviziogc.regione.fvg.it/geoserver/ZONE_RISC/wfs`: `SUPERFICIE_BOSCATA_BRUCIATA` (728), `SUPERFICIE_BRUCIATA_PASCOLO` (22), `SUPERFICIE_NON_BOSCATA_BRUCIATA` (542, non usata); campo `ANNO_FNIB` (2010–2026, pochi casi dal 1964) | ok | «non indicato» nei metadati | **fatto** |
| Basilicata | RSDI `rsdi.regione.basilicata.it/rbgeoserver2016/aree_percorse_dal_fuoco/ows`, uno strato per anno `incendi_<anno>` (boschi e pascoli dal 2004; il webinar cita 2005–2025) | 503 / timeout | IODL 2.0 (metadati INSPIRE) | **fatto**, da provare dal server |
| Liguria | WFS annuali `geoservizi.regione.liguria.it/geoserver/M<id>/wfs` (es. `M2563:L9976` incendi 2020, 106 poligoni) e archivi 1996–2002, 2003–2019 | ok | «nessuna condizione» | da fare |
| Puglia | nessun servizio nel SIT (ArcGIS `Operationals*`: nessuno strato incendi); ARPA usa i file della Protezione civile | – | – | no |
| Sicilia | SIF (`sif.regione.sicilia.it`), webGIS del catasto incendi; mappe «previa convenzione» | – | – | no |
| Calabria | nessun dataset regionale trovato | – | – | no |
| Toscana | nessun dataset regionale; dopo la chiusura del SIM (febbraio 2025) i rilievi sono nel SIAN, catasto incendi per i Comuni | – | – | no |
| Piemonte | WMS degli incendi boschivi (aree ≥ 10 ha) | – | – | no (solo WMS) |

Archivio `incendi_regionali.sqlite`: solo boschi e pascoli degli ultimi 15 anni, `tipo` = anno, attributi regione,
data, soprassuolo, `destinazione_fino_al`, `edificazione_fino_al`; effetto **esclude** in entrambe le letture (la legge
vieta strutture per attività produttive per 10 anni e il cambio di destinazione per 15). Da ricostruire ogni anno.

## 5. Siti contaminati, cave e miniere

- **Siti contaminati regionali**: SIT Puglia, ArcGIS `Operationals/SitiContaminati/MapServer/0` «Siti Potenzialmente
  Inquinati» (393 poligoni: 135 punti vendita, 98 discariche, 54 siti industriali, …; licenza non dichiarata →
  `mostrabile = false`) → strato `siti_bonifica` (effetto «segnala», `idoneita = "da_verificare"` per decisione di
  Paolo del 30/11, 21:31; con `fasce`). «Potenzialmente inquinato» non vuol dire «oggetto
  di bonifica»: nota nell'esito. Nello stesso servizio `Operationals/Cave` (3.322 cave autorizzate, campi FASC_CAVA,
  MATERIALE, COMUNE): possibile aggiunta per lo stato delle cave in Puglia.
- **Fasce** (proposta dell'agente C): SIN, siti contaminati e cave hanno nell'esito `fasce` con la quota del terreno
  entro 0, 100, 150, 300, 500 m e le distanze delle regole delle aree idonee (100 m dai siti di bonifica in
  Emilia-Romagna e Piemonte).


- **SIN**: perimetri decretati dal MASE (42 siti). ISPRA dice che dal 2025 i servizi WMS/WFS di MOSAICO sono nel suo
  catalogo dei metadati, ma `mosaicositicontaminati.isprambiente.it` e `sdi.isprambiente.it` non rispondono dal
  workspace. Lo scaricatore cerca i layer «SIN» nel GetCapabilities del geoserver di ISPRA o prende un file messo a
  mano in `<temporanei>/rischi/sin/`. Effetto **idonea** (D.Lgs. 190/2024 art. 11-bis c. 1 lett. b). Licenza da verificare.
- **Cave e miniere**: dalle carte ISPRA (uso 3, consumo 123–124) in tutta Italia; i catasti regionali delle cave (es.
  Puglia, ArcGIS `Operationals/Cave`) dicono se sono attive o dismesse: possibile aggiunta.

## 6. Terreno e sole

- Quote dal DTM con `servizio.terreno.quote_punti(punti, ripiego=True)` (fase 4): DTM regionali → HR-DTM-5m CNR-IRPI
  (Zenodo, /vsicurl, CC BY 4.0) → Copernicus DEM 90 m. Griglia in EPSG:3035 con al più 2.500 punti (passo ≥ 5 m),
  pendenza ed esposizione con differenze centrali. Soglie di pendenza decise il 30/11 (21:31): 20 % nella lettura «norma», 15 % nella «prudente»; esposizione nord = da NO a
  NE con pendenza > 5 %.
- Producibilità con PVGIS 5.3 (`servizio.pvgis.pvcalc`, copia su disco e ritmo): `optimalangles=1`, perdite 14 %,
  orizzonte di EuGEnio se disponibile. Prova del 30/11 a Gravina in Puglia: 1.469 kWh/kWp, 35°, azimut −7°, SARAH3
  2005–2023. Il parametro `trackingtype` di PVcalc è ignorato (inseguitori non calcolabili con PVcalc).
- Ripiego: radiazione globale orizzontale dell'archivio orario del comune × 0,90.
