# Fase 18 – Valutazione dei vincoli per il fotovoltaico a terra

Contratto comune tra gli agenti: `CONTRATTO.md`. Le sezioni di questo README le scrive ciascun agente per la sua parte.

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
| `tests/test_cumulo.py` | 20 prove con campioni sintetici (unione, fasce, unione al volo, strato in mappa, cabina, IPC, 30.000 impianti < 2 s, Econnextion) |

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

### Cumulo per fasce (`cumulo.cumulo`)

- Fasce scelte dall'utente (cumulative, distanza minima dal **bordo del terreno**, da 0,1 a 50 km; predefinite 1, 3, 5,
  10, 20). Per ogni fascia: `osm`, `tzsam_solo` e `totale`, ciascuno con numero, ettari e MWp stimati; nel totale anche la
  quota della superficie della fascia coperta da impianti.
- **Unione al volo** (`impianti_fv.doppioni`): un impianto TZ-SAM è un doppione se si sovrappone a un impianto OSM per
  ≥ 30 % dell'area del più piccolo, o se gli impianti OSM ne coprono ≥ 30 %; conta una volta con area e potenza OSM.
- `licenza` dei numeri («ODbL 1.0 …» e, se ci sono numeri TZ-SAM, «+ CC BY-NC 4.0 …») e `nota` «include dati TZ-SAM,
  CC BY-NC 4.0 (solo uso non commerciale)» quando ci sono; `fonti` con attribuzione, edizione e modifiche.
- Elenco dei più vicini (al più 300, con `fonte`), indici (area di studio, quota coperta, MWp/km², superficie e MWp
  medi, impianti sovrapposti al terreno) e **IPC indicativo** del Criterio A pugliese (D.G.R. 2122/2012 e D.D. 162/2014:
  IPC = 100·S_IT/AVA, R_AVA = 6·√(S_i/π), soglia 3; senza togliere le aree non idonee e senza gli impianti solo
  autorizzati, quindi è un valore minimo; `applicabile` solo in Puglia).
- `progetti_iter` (se c'è `econnextion.sqlite`): comuni toccati dalla fascia più ampia con la quota di superficie dentro,
  MW per stato dell'iter ripartiti per quella quota, somma pesata per maturità (pesi in `econnextion.PESI_STATO`). Solo
  numeri: nessuna riga del file Terna.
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
