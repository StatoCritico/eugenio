# Fase 18 – Valutazione vincoli per fotovoltaico a terra (30/11/2026, sperimentale)

Contratto tra gli agenti: [`CONTRATTO.md`](CONTRATTO.md).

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
  mesi, angoli ottimali, metodo, fonte, terreno); `sole.valuta` dà gli esiti di pendenza ed esposizione. Riusa il server:
  quote con `servizio.terreno.quote_punti` (DTM regionali → HR-DTM-5m → Copernicus), PVGIS con `servizio.pvgis.pvcalc`
  (copia su disco e ritmo), orizzonte lontano con `servizio.orizzonte.calcola`; se PVGIS non risponde, radiazione globale
  del comune (`servizio.meteo.storico_orario`) × 0,90. Griglia di al più 2.500 punti (passo ≥ 5 m) in EPSG:3035;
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
