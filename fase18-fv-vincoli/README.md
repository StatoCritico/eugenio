# Fase 18 – Valutazione dei vincoli per il fotovoltaico a terra

Contratto comune tra gli agenti: `CONTRATTO.md`. Le sezioni di questo README le scrive ciascun agente per la sua parte.

## Impianti esistenti e cumulo

Stato al 30/11/2026 (agente D, ramo `claude/fv18-d-cumulo`): costruttore dell'archivio, radar, Econnextion e prove pronti;
archivi da costruire sul server. Ricerca, fonti, licenze e confronto Murgia: `ricerche/D_impianti_cumulo.md`.

| File | Che cosa fa |
|---|---|
| `fv_vincoli/impianti_fv.py` | scarica l'estratto OSM Italia (e, a richiesta, TZ-SAM da Zenodo), costruisce `impianti_fv.sqlite` (formato § 2 del contratto), calibra la densità MWp/ha, confronta i totali per provincia con Terna (CSV interno) |
| `fv_vincoli/cumulo.py` | `radar(terreno, ctx, raggio_km=30)` (§ 7) e `valuta(terreno, ctx)` (esito § 4 dello strato `impianti_fv`) |
| `fv_vincoli/econnextion.py` | progetti FV in iter di connessione per comune (Terna Econnextion) → `econnextion.sqlite`, **solo sul server** |
| `tests/test_cumulo.py` | 15 prove con campioni sintetici (unione, fasce, distanze, IPC, 20.000 impianti < 2 s, Econnextion) |

### Archivio `impianti_fv.sqlite`

- **Fonti**: OpenStreetMap (aree `power=plant` + `plant:source=solar`, aree `power=generator` + `generator:source=solar`;
  ODbL); facoltative TZ-SAM (`--tzsam`, **CC BY-NC 4.0**, vedi sotto) e la carta dei cambiamenti ISPRA (`--ispra-cambi`,
  pixel passati alla classe 125 «fotovoltaico a terra», CC BY 4.0: gli impianti dell'ultimo anno).
- **Unione senza doppioni** (EPSG:3035): i generatori dentro un recinto si scartano, gli altri si raggruppano (chiusura di
  10 m); due poligoni sono lo stesso impianto se si sovrappongono per almeno il 30 % del più piccolo. La geometria OSM ha la
  precedenza: TZ-SAM e ISPRA confermano gli impianti OSM (fonte aggiunta in `attributi["fonti"]`) o ne aggiungono di nuovi;
  un «cluster» TZ-SAM che copre più impianti OSM non li fonde. I poligoni TZ-SAM si erodono di 10 m (alone del pixel
  Sentinel-2: in Puglia sono in mediana 1,28 volte il recinto OSM, dopo l'erosione 1,01).
- **Solo impianti a terra**: superficie ≥ **2.000 m²** (≈ 0,1 MWp; sotto ci sono quasi solo tetti e pensiline) e niente aree
  OSM con `location=roof|rooftop`, `generator:place=roof` o `building=*`.
- **Potenza stimata** = superficie × densità per epoca: **0,45 MWp/ha** entro il 2017 (Conto Energia, quasi tutti gli
  impianti a terra esistenti), **0,65** dal 2018, **0,50** se l'anno non si sa. In OSM la potenza c'è quasi mai (6 recinti
  su 1.821 in Puglia, Basilicata e Lazio: gli altri hanno `yes`), quindi la calibrazione usa i totali per provincia di Terna
  e TZ-SAM (ricerca, § 4). In `attributi`: `area_m2`, `mwp_stimati`, `densita_mwp_ha`, `mwp_osm`, `mwp_tzsam`, `anno` con
  `anno_fonte`, `fonti`, `rif` (id OSM, cluster TZ-SAM), `comune_istat`, `comune`, `prov`, `regione`, `lon`, `lat`.
- Un impianto = una riga (i poligoni non si spezzano: gli impianti misurano al più pochi km), così il radar conta giusto.
- **Licenza**: con OSM l'archivio è ODbL (`mostrabile = true`, attribuzione «© OpenStreetMap contributors»). **TZ-SAM è
  CC BY-NC 4.0** (non commerciale; Zenodo e condizioni d'uso di TransitionZero), non CC BY 4.0: unito a OSM produrrebbe una
  banca dati derivata che l'ODbL obbliga a condividere senza il vincolo NC. Finché Paolo non decide (licenza commerciale o
  permesso di TransitionZero, oppure solo uso interno), l'archivio pubblico si costruisce **senza `--tzsam`**.

### Radar (`cumulo.radar`)

Impianti con distanza minima dal **bordo del terreno** ≤ raggio (1–50 km, predefinito 30), ordinati per distanza (al più
300 nell'elenco, i totali li contano tutti); fasce cumulative 1, 3, 5, 10, 20, 30 km con numero, ettari, MWp stimati e
quota della superficie coperta; indici: area di studio, quota di superficie coperta, MWp/km², superficie e MWp medi,
impianti sovrapposti al terreno, **IPC indicativo** del Criterio A pugliese (D.G.R. 2122/2012 e D.D. 162/2014:
IPC = 100·S_IT/AVA, R_AVA = 6·√(S_i/π), soglia 3; qui senza togliere le aree non idonee e senza gli impianti solo autorizzati,
quindi è un valore minimo; `applicabile` solo in Puglia). Con `econnextion.sqlite` aggiunge `progetti_iter`: comuni toccati
dal cerchio con la quota di superficie dentro, MW per stato dell'iter ripartiti per quella quota, somma pesata per maturità
(pesi in `econnextion.PESI_STATO`, da confermare). Solo somme: nessuna riga del file Terna. Tempo: 0,01–0,04 s a 30 km in
Puglia e nel Viterbese (R*Tree + trasformazioni vettoriali); prova con 20.000 impianti < 2 s.

### Comandi sul server

```sh
cd fase18-fv-vincoli                                        # venv della fase 18 (pyosmium, shapely, pyproj, pyogrio, httpx)
python -m fv_vincoli.impianti_fv scarica --cartella /srv/lavoro/fv_vincoli_tmp            # ~2 GB, Geofabrik
python -m fv_vincoli.impianti_fv costruisci --osm /srv/lavoro/fv_vincoli_tmp/italy-latest.osm.pbf \
        --uscita /srv/energia/dati/fv_vincoli/impianti_fv.sqlite                          # ~15 minuti
python -m fv_vincoli.econnextion --uscita /srv/energia/dati/fv_vincoli/econnextion.sqlite  # ~5 s, solo server
python -m fv_vincoli.impianti_fv province --archivio /srv/energia/dati/fv_vincoli/impianti_fv.sqlite \
        --anno 2025 --csv /srv/lavoro/fv_vincoli_tmp/province_fv.csv                      # controllo interno
rm -f /srv/lavoro/fv_vincoli_tmp/italy-latest.osm.pbf
```

Con la carta dei cambiamenti ISPRA già scaricata dalla fase 16 si aggiunge
`--ispra-cambi <raw>/carte/consumo_suolo_2024-2025.tif --periodo-ispra 2024-2025` (serve rasterio). Aggiornamento
consigliato: una volta al mese (OSM) e a ogni edizione ISPRA; Econnextion una volta al mese.
