# Fase 18 – Valutazione vincoli per fotovoltaico a terra (30/11/2026, sperimentale)

Contratto tra gli agenti: [`CONTRATTO.md`](CONTRATTO.md).

## Rischi, suolo e sole

Agente B, 30/11/2026. Moduli `fv_vincoli/strati_rischi.py`, `fv_vincoli/strati_suolo.py`, `fv_vincoli/sole.py` e gli
attrezzi comuni per scaricare `fv_vincoli/scaricatori.py` (solo sull'host). Ricerca completa delle fonti, con indirizzi,
licenze, campi e prove: [`ricerche/B_rischi_suolo_sole.md`](ricerche/B_rischi_suolo_sole.md).

### Strati

| id | gruppo | effetto | fonte | licenza | copertura |
|---|---|---|---|---|---|
| `frane_pai_p3p4` | rischi | esclude | ISPRA, mosaicatura frane PAI v5.0 (2024), classi P4 e P3 | CC BY 4.0 | Italia |
| `frane_pai_p1p2` | rischi | condiziona | idem, P2, P1 e aree di attenzione AA | CC BY 4.0 | Italia |
| `alluvioni_p3` | rischi | esclude | ISPRA, mosaicatura idraulica v5.0 (2020), scenario elevato (Tr 20–50) | CC BY-SA 4.0 | Italia (manca la ex AdB Marche) |
| `alluvioni_p2` | rischi | condiziona | idem, scenario medio (Tr 100–200) | CC BY-SA 4.0 | Italia |
| `alluvioni_p1` | rischi | condiziona | idem, scenario basso | CC BY-SA 4.0 | Italia |
| `iffi_frane` | rischi | segnala | ISPRA e Regioni, inventario IFFI (498.182 frane) | CC BY-SA 4.0 | Italia |
| `vincolo_idrogeologico` | rischi | condiziona | Regioni (R.D. 3267/1923) | Piemonte CC BY 4.0; Puglia non dichiarata; FVG citazione | Piemonte, Puglia, Friuli-Venezia Giulia |
| `incendi_effis` | rischi | segnala | Copernicus EMS – EFFIS, aree percorse ≥ ~30 ha, dal 2016 (13.064 in Italia al 30/11/2026) | CC BY 4.0 | Italia |
| `sin` | rischi | idonea | perimetri dei Siti di interesse nazionale | da verificare | Italia (archivio da preparare) |
| `uso_suolo_agricolo` | suolo | informa | ISPRA, Carta nazionale di uso del suolo 2023 (10 m) | CC BY 4.0 | Italia |
| `uso_suolo_bosco` | suolo | segnala | idem, uso forestale (ripiego per i boschi) | CC BY 4.0 | Italia |
| `suolo_consumato` | suolo | informa | ISPRA, Carta nazionale del consumo di suolo (10 m, ultimo anno) | CC BY 4.0 | Italia |
| `cave_miniere` | suolo | idonea | uso del suolo 3 + consumo 123–124 | CC BY 4.0 | Italia |
| `pendenza_forte` | sole | segnala | DTM del server (regionali, HR-DTM-5m CNR-IRPI, Copernicus 90 m) | CC BY 4.0 | Italia |
| `esposizione_nord` | sole | segnala | idem | CC BY 4.0 | Italia |

Pesi (effetti) scelti con prudenza, **da confermare**: P3/P4 da frana e P3 idraulico escludono la parte coperta
(nelle norme dei PAI e dei PGRA le nuove opere lì sono vietate o ammesse solo in casi limitati); P2, P1 e AA, gli scenari
idraulici P2 e P1 e il vincolo idrogeologico condizionano (studio di compatibilità, autorizzazione); IFFI, incendi EFFIS,
pendenza ed esposizione segnalano. Le mosaicature ISPRA hanno valore tecnico-scientifico: la nota di ogni esito rimanda
alle carte delle Autorità di bacino. Le licenze **CC BY-SA** (alluvioni, IFFI) obbligano a distribuire con la stessa
licenza gli archivi derivati e gli estratti.

### Valutazione (api, solo sqlite3 + shapely + pyproj + rasterio)

- **rischi**: `strati_rischi.valuta(terreno, ctx)` usa la valutazione generica `archivio.valuta_strato` (agente E) e
  aggiunge le note: classi trovate, valore legale, regioni coperte dal vincolo idrogeologico (fuori da Piemonte, Puglia e
  Friuli-Venezia Giulia l'esito è `non_disponibile` con il motivo, mai «nessuna»), anni degli incendi e L. 353/2000.
- **suolo**: `strati_suolo.valuta` fa statistiche zonali sulle carte raster COG (finestra della particella, maschera del
  poligono, pixel col centro dentro; terreni più piccoli di un pixel: pixel toccati); `strati_suolo.quota_agricola(terreno,
  ctx)` dà all'agente C la quota agricola con le classi. È l'uso **rilevato**, non la zona urbanistica.
- **sole**: `sole.producibilita(terreno, ctx)` è l'oggetto `sole` del § 5 (kWh/kWp, MWh/anno alla potenza di riferimento,
  mesi, angoli ottimali, metodo, fonte, terreno); `sole.valuta` dà gli esiti di pendenza ed esposizione. Riusa il server:
  quote con `servizio.terreno.quote_punti` (DTM regionali → HR-DTM-5m → Copernicus, nessuna logica dei DTM ripetuta),
  PVGIS con `servizio.pvgis.pvcalc` (copia su disco e ritmo), orizzonte lontano con `servizio.orizzonte.calcola`; se PVGIS
  non risponde, radiazione globale del comune (`servizio.meteo.storico_orario`) × 0,90. Griglia di al più 2.500 punti
  (passo ≥ 5 m) in EPSG:3035; pendenza ed esposizione con differenze centrali; soglia di pendenza 20 %, esposizione nord
  da NO a NE con pendenza > 5 %.

### Preparazione sul server (host, venv della fase 18 con pyogrio e rasterio)

```bash
cd fase18-fv-vincoli
python -m fv_vincoli scarica --gruppo rischi        # ~2,1 GB scaricati in /srv/lavoro/fv_vincoli_tmp, cancellati alla fine
python -m fv_vincoli scarica --gruppo suolo         # carta d'uso dalla fase 16 (o dal groupware) e carta del consumo, in COG
# una fonte sola, tenendo i file per rifare gli archivi:
python -m fv_vincoli.strati_rischi scarica --solo alluvioni --tieni
python -m fv_vincoli.strati_rischi costruisci --solo alluvioni
python -m fv_vincoli.strati_suolo scarica --consumo /percorso/carta_consumo_2025.tif     # se il nome non si trova da solo
```

Archivi in `/srv/energia/dati/fv_vincoli/`: `frane_pai_p3p4.sqlite`, `frane_pai_p1p2.sqlite`, `alluvioni_p{1,2,3}.sqlite`,
`iffi_frane.sqlite`, `vincolo_idrogeologico.sqlite`, `incendi_effis.sqlite`, `sin.sqlite` e le carte `uso_suolo_ispra.tif`,
`consumo_suolo_ispra.tif` con le schede `.json`. Tempi: la sola lettura dello shapefile HPH (344 MB, 21 milioni di
vertici) dura ~2,5 minuti nel workspace; i poligoni enormi si tagliano su griglia prima di ripararli
(`scaricatori.pezzi`), altrimenti `make_valid` sul poligono intero dura decine di minuti.

Da fare sul server al primo giro: verificare il nome della carta annuale del consumo di suolo nel groupware ISPRA
(il workspace riceve 404), cercare il servizio dei perimetri dei SIN (`--solo sin`, o file in
`/srv/lavoro/fv_vincoli_tmp/rischi/sin/`), provare i servizi di Toscana, Basilicata e Veneto per il vincolo idrogeologico.

### Prove

`python -m pytest -q tests/test_rischi.py` (senza rete): frane da un FileGDB sintetico (Gravina in Puglia), alluvioni
annidate (Rimini), vincolo idrogeologico per regione (Altamura, Rimini, Matera), ArcGIS vecchio con Esri JSON, EFFIS
finto, SIN, carte raster sintetiche con le classi ISPRA, piano inclinato per pendenza ed esposizione, PVGIS finto e
ripieghi.
