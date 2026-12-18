# Fase 19 – Opportunità idroelettriche (18/12/2026, in lavorazione)

Mappa delle opportunità idroelettriche: **scouting** su un'area (comune, provincia, cabina primaria, fiume, bacino,
poligono) e **approfondimento** dell'alternativa scelta. Regione pilota Emilia-Romagna. Il lavoro è diviso fra più
agenti: il contratto comune (dove sta cosa, formato degli archivi, risposta dello scouting, rotte) è
[`CONTRATTO.md`](CONTRATTO.md). Ogni agente scrive qui la sua sezione.

Pacchetto Python `idro/` (`python -m idro <comando>`), regole e parametri in `idro/regole.toml`, prove in `tests/`.
Venv della fase sull'host:

```bash
cd ~/energia/fase19-idroelettrico && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## Rete di drenaggio e salti (agente B, 18/12/2026)

Moduli `idro/rete.py` (archivio `rete_<regione>.sqlite`, § 2.1 del contratto), `idro/d8.py` + `idro/_d8.c` (riempimento
delle depressioni, direzioni D8 e accumulo in C) e `idro/salti.py` (tipi A e B dello scouting e profilo per
l'approfondimento).

### Come si costruisce la rete

Un bacino **HydroBASINS di livello 8** alla volta (mai tutta la regione insieme), fra quelli che toccano la regione:

1. **DTM**: finestra del bacino più 1 km di margine letta dal COG dell'**HR-DTM-5m** del CNR-IRPI su Zenodo con
   `/vsicurl/` (lo stesso indirizzo della fase 4, `TERRENO_NAZIONALE_URL`), oppure da un file locale (`--dtm`). Se la
   finestra supera `celle_max` (60 milioni di celle, ~3 GB di memoria al massimo) il passo raddoppia da solo: 5 m → 10 m
   (panoramica del COG) → 20 m. Fuori dall'Italia e in mare il DTM non ha dato: lì l'acqua esce.
2. **Depressioni e direzioni**: «priority-flood» dai bordi (Barnes et al. 2014) senza pendenze artificiali; direzione di
   massima pendenza sulla quota riempita; nei laghi riempiti (dietro a rilevati, ponti senza luce nel DTM) l'inondazione
   risale prima il fondovalle vero, così il percorso segue il talweg e non taglia per i versanti. Nessun ciclo possibile.
3. **Apporti da monte**: per ogni bacino HydroBASINS che scarica in questo (`NEXT_DOWN`) la sua area totale a monte
   (`UP_AREA`, o la somma delle `SUB_AREA` risalendo i `NEXT_DOWN`) entra nel pixel dove il suo corso d'acqua attraversa
   il confine (la cella del bacino che riceve dalla cella del bacino a monte con l'accumulo più alto; in mancanza, la cella
   con l'accumulo più alto entro 300 m). L'accumulo conta solo le celle del bacino più questi apporti: nessuna area due
   volte, e l'area del Po a valle comprende anche il Piemonte, la Lombardia e la Svizzera.
4. **Tratti** dove l'area drenata è ≥ `area_min_km2` (2 km²), spezzati alle confluenze e ai punti d'ingresso; linee
   semplificate di 2,5 m.
5. **Profilo monotono**: quota del DTM lungo il percorso, poi minimo progressivo da monte (anche fra tratti diversi): i
   rilevati e il rumore non fanno mai risalire la quota verso valle. **Nodi ogni 100 m** (`passo_nodi_m`) con quota del
   profilo e area drenata.
6. **Gradini netti**: caduta ≥ `gradino_min_m` (1 m) **oltre la pendenza di fondo** in ≤ 50 m; la pendenza di fondo è
   quella media dei 250 m a monte e a valle del gradino, così un torrente ripido ma regolare non ha gradini e un cambio
   di pendenza non è un gradino. Tabella `gradini` (possibili salti esistenti, tipo A).
7. Alla fine (quando tutti i bacini sono fatti): **collegamento fra bacini** (l'ultimo punto di un tratto si aggancia,
   entro 150 m, all'inizio del tratto del bacino a valle con area almeno uguale), **ordine di Strahler**, **nomi e corpi
   idrici** dal reticolo regionale (facoltativi), indici R-tree, tabella `info`, copia con file temporaneo e `os.replace`.

**Ripresa**: ogni bacino finito si scrive subito nell'archivio di lavoro `/srv/lavoro/idro_tmp/rete_<regione>.lavoro.sqlite`
(una transazione per bacino, con la riga in `bacini`). Se il comando si ferma (rete, riavvio), lo stesso comando riparte
dal primo bacino non fatto. L'archivio finale si scrive solo quando non manca nessun bacino. Per rifare tutto da capo:
cancellare l'archivio di lavoro.

**Aggancio al reticolo regionale** (facoltativo, `--reticolo`, ripetibile): un tratto prende il nome della linea
regionale se almeno il 60 % dei suoi punti (ogni 25 m) sta entro `raggio_snap_m` (150 m) dalla stessa linea. Con
`--correggi-tracciato` la linea del tratto diventa la parte della linea regionale fra le proiezioni dei due estremi (se
la distanza di Hausdorff resta entro 300 m) e i nodi si spostano sulla nuova linea alla stessa frazione di lunghezza;
le quote restano quelle del DTM; `fonte_tracciato` = `reticolo_regionale`. Con `--corpi-idrici` il codice del corpo
idrico (PdG 2021) e, se manca il nome, il nome dell'asta.

### Aggiunte al formato del § 2.1 (agente B)

Oltre alle tabelle del contratto (`info`, `nodi`, `tratti`, `tratti_rt`, `nodi_rt`):

```sql
CREATE TABLE gradini (id INTEGER PRIMARY KEY, tratto INTEGER, lon REAL, lat REAL, progressiva_m REAL,
                      salto_m REAL,       -- caduta del profilo monotono fra inizio e fine del gradino
                      eccesso_m REAL,     -- caduta oltre la pendenza di fondo (il criterio)
                      lunghezza_m REAL, quota_monte_m REAL, quota_valle_m REAL);
CREATE TABLE bacini (hybas_id TEXT PRIMARY KEY, next_down TEXT, area_km2 REAL, apporto_km2 REAL, n_tratti INTEGER,
                     risoluzione_m REAL, secondi REAL, data TEXT);   -- bacini fatti (ripresa) e passo del DTM usato
```

`info` ha anche `n_nodi`, `n_gradini`, `n_bacini`, `km_tratti`, `risoluzioni_m`, `parametri` (JSON) e `dtm`. Il nodo
alla confluenza è il primo del tratto a valle (`progressiva_m` = 0); i nodi di un tratto vanno da 0 a meno della sua
lunghezza. La linea di un tratto finisce nel primo pixel del tratto a valle, così le linee si toccano.

### File da scaricare a mano (sull'host)

| File | Dove | Licenza | Serve a |
|---|---|---|---|
| HydroBASINS Europa livello 8, `hybas_eu_lev08_v1c.zip` (33 MB) | https://data.hydrosheds.org/file/HydroBASINS/standard/hybas_eu_lev08_v1c.zip (pagina: https://www.hydrosheds.org/products/hydrobasins) | HydroSHEDS License Agreement: uso libero, anche commerciale, con attribuzione | bacini e `NEXT_DOWN` (obbligatorio) |
| Confini ISTAT generalizzati 2026, `Limiti01012026_g.zip` (10 MB) | https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/2026/Limiti01012026_g.zip | CC BY 4.0 | confine della regione (`Reg01012026_g/Reg01012026_g_WGS84.shp`, filtro `COD_REG = 8`); senza, il riquadro della regione (77 bacini invece di 50) |
| Reticolo idrografico regionale (D.Lgs. 152/99) della Regione Emilia-Romagna, `idrografia.zip` (2 MB, 739 aste con `NOME`, `ETICHETTA`, `ORDINE`) | https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/a5cf356f-0f3c-43f4-974a-5dd1c164c190/resource/1f511c17-bcfc-47bd-a118-12971257094b/download/idrografia.zip | CC BY 4.0 | nomi dei fiumi e correzione del tracciato |
| Corpi idrici fluviali PdG 2021 della Regione Emilia-Romagna, `CI_fluviali_sintesi.gdb.zip` (2,5 MB, 574 corpi idrici con `thematicId` e `Asta_fluviale`) | https://mappegis.regione.emilia-romagna.it/moka/ckan/PdG_Acque/PdG_2021/CI_fluviali_sintesi.gdb.zip | CC BY 4.0 | codice del corpo idrico (`corpo_idrico`), utile per DE ed ERA |

L'**idrografia del DBTR** (linee della CTR 1:5.000) non si può scaricare senza credenziali (il WFS risponde 401, ricerca
ER_3 della fase 18: `fase18-fv-vincoli/fv_vincoli/regioni/er_dbtr.py`), quindi si usa il reticolo del D.Lgs. 152/99 dal
catalogo dei dati della Regione (lo stesso catalogo da cui la fase 18 scarica gli strati regionali,
`catalogCTA/api/3/action/`). Il DTM non si scarica: si legge dal COG di Zenodo (34 GB per tutta Italia).

```bash
mkdir -p /srv/lavoro/idro_tmp/fonti && cd /srv/lavoro/idro_tmp/fonti
curl -LO https://data.hydrosheds.org/file/HydroBASINS/standard/hybas_eu_lev08_v1c.zip && unzip -o hybas_eu_lev08_v1c.zip -d hybas
curl -LO https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/2026/Limiti01012026_g.zip && unzip -o Limiti01012026_g.zip 'Reg01012026_g/*'
curl -L -o idrografia_er.zip "https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/a5cf356f-0f3c-43f4-974a-5dd1c164c190/resource/1f511c17-bcfc-47bd-a118-12971257094b/download/idrografia.zip" && unzip -o idrografia_er.zip -d reticolo_er
curl -L -o ci_er.zip "https://mappegis.regione.emilia-romagna.it/moka/ckan/PdG_Acque/PdG_2021/CI_fluviali_sintesi.gdb.zip" && unzip -o ci_er.zip -d ci_er
```

### Comandi (sull'host, in tmux, uscita in un file)

```bash
tmux new -s idro-rete
cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro rete --regione emilia-romagna \
  --hydrobasins /srv/lavoro/idro_tmp/fonti/hybas/hybas_eu_lev08_v1c.shp \
  --confine /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp --confine-dove "COD_REG = 8" \
  --reticolo /srv/lavoro/idro_tmp/fonti/reticolo_er/idrografia.shp \
  --corpi-idrici /srv/lavoro/idro_tmp/fonti/ci_er/CI_fluviali_sintesi.gdb \
  > /srv/lavoro/idro_tmp/rete_er.json 2> /srv/lavoro/idro_tmp/rete_er.log
# staccarsi con Ctrl-b d; avanzamento: tail -f /srv/lavoro/idro_tmp/rete_er.log (una riga per bacino)
# se si ferma: rilanciare lo stesso comando (i bacini già fatti si saltano)
```

Prima, per provare su un bacino solo (il Savio, 694 km², ~3 minuti): aggiungere `--solo 2080013180 --dest /tmp/idro_prova
--lavoro /tmp/idro_prova`. Altre opzioni: `--risoluzione 10` (tutto a 10 m: 4 volte meno dati), `--area-min 1`,
`--limite N` (al più N bacini in questa corsa), `--dtm /percorso/dtm.tif` (DTM locale), `--correggi-tracciato`.
Archivio finale: `/srv/energia/dati/idro/rete_emilia-romagna.sqlite` (cambiano con `--dest`, `--lavoro` o le variabili
`IDRO_DATI`, `IDRO_LAVORO`). La libreria C si compila al primo uso in `~/.cache/eugenio_idro` (serve `gcc`;
`IDRO_CACHE` per cambiarla).

Salti e profilo da riga di comando (controlli; la portata qui è solo di prova, proporzionale all'area):

```bash
cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro salti --archivio /srv/energia/dati/idro/rete_emilia-romagna.sqlite \
  --riquadro 11.90,43.80,12.05,43.95 --q-specifica 0.02 --massimo 20 > /tmp/salti_savio.json
cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro profilo --archivio /srv/energia/dati/idro/rete_emilia-romagna.sqlite \
  --da <nodo_presa> --a <nodo_restituzione> --dtm-fine pst > /tmp/profilo.json
# i due nodi sono il campo «nodi» di un'alternativa di /tmp/salti_savio.json
```

### Stime per l'Emilia-Romagna (22.500 km²)

Con il confine ISTAT i bacini HydroBASINS che toccano la regione sono **50** (37.955 km² in tutto, perché i bacini di
confine si fanno interi): 21 a 5 m (618 milioni di celle), 27 a 10 m (823 milioni), 2 a 20 m (38 milioni).

- **Tempo**: misurato il 18/12/2026 dal workspace di Claude con il COG vero di Zenodo: bacino 2080551020 (28 km², 3,3
  milioni di celle a 5 m) in 15 s; Savio 2080013180 (694 km², 23,8 milioni di celle a 10 m) in 173 s, quasi tutto
  scaricamento. In proporzione **~2,5 ore** per la regione; sul server (2 core ARM, rete diversa) contare **3–6 ore**.
  Il calcolo in C è una parte piccola: 20 milioni di celle in ~6 s (riempimento 5 s, accumulo 0,5 s).
- **Memoria**: ~45–50 byte per cella, al più ~3 GB con `celle_max` = 60 milioni.
- **Spazio**: il Savio fa 1,0 MB (185 tratti, 386 km, 3.948 nodi, 820 gradini): per la regione **~50–100 MB**
  di archivio finale più altrettanto di archivio di lavoro (che si può cancellare dopo); durante la copia finale serve
  spazio per una copia in più. Dati scaricati da Zenodo: ~2–4 GB in tutto (non restano su disco). File a mano: ~50 MB.

### Funzioni per gli altri agenti

```python
from idro import rete, salti

# archivio (solo host)
rete.costruisci(regione, hydrobasins, dtm=None, dest=None, lavoro=None, confine=None, confine_dove=None, riquadro=None,
                reticolo=None, corpi_idrici=None, correggi=False, limite=None, solo=None, par=None) -> dict
# lettura (anche api: sqlite3, numpy, shapely, pyproj)
salti.leggi_rete(archivio, bbox=None, margine_m=0.0) -> salti.Rete          # .tratti, .nodi, .gradini, .per_tratto
salti.cerca_salti(archivio, bbox, q_nodo, sbarramenti=None, parametri_=None, entro=None, massimo=None)
    -> {"A": [alternativa…], "B": [alternativa…], "coppie_valutate": int}
salti.coppie(rete, L_max_m, H_min_m, prese=None) -> [{presa, restituzione, salto_m, lunghezza_m, area_km2, intervalli}]
salti.scelta_golosa(candidati, q_nodo, rete, rendimento=0.8, massimo=None) -> [coppia con q_presa, potenza_teorica_kw]
salti.salti_esistenti(rete, sbarramenti=None, par=None, entro=None) -> [alternativa di tipo A]
salti.profilo(archivio_o_rete, da_nodo, a_nodo, dtm_fine=None, passo_m=None)
    -> {punti: [{progressiva_m, lon, lat, quota_m, quota_monotona_m}], salto_m, lunghezza_m, fonte, gradini}
```

- `q_nodo(nodo) -> m³/s` riceve il nodo come dizionario `{id, lon, lat, quota_m, area_km2, tratto, progressiva_m}`
  (la fornisce `portate.py`); per ordinare le coppie si usa P = η·9,81·Q·H con η = `rendimento_ordine` (0,8): la potenza
  vera, l'energia e il DE sono dell'agente C.
- Alternative (campi del § 3 di competenza di questo modulo): `id` (`B-<presa>-<restituzione>`, `A-g<gradino>`,
  `A-s<id sbarramento>`), `tipo`, `fiume` («corso d'acqua senza nome» se il reticolo non lo dà), `presa` e
  `restituzione` ([lon, lat]), `tracciato` (GeoJSON LineString lungo il corso d'acqua), `salto_m`, `lunghezza_m`,
  `area_km2` (alla presa). In più: `nodi` ([presa, restituzione], per `profilo` e per le portate), `origine`
  (`derivazione`, `gradino_dtm`, `sbarramento`), `potenza_teorica_kw` (solo per l'ordine), per il tipo A `posizione`,
  `eccesso_m` o `salto_lordo_profilo_m` e `sbarramento` (le proprietà del punto passato).
- Sbarramenti: lista di dizionari `{lon, lat, id?, nome?, …}` o coppie (lon, lat), es. gli elementi `sbarramento`,
  `opera_idraulica` e `mulino` di `impianti.sqlite`; aggancio entro `raggio_sbarramento_m` (200 m); salto = differenza
  del profilo fra 50 m (almeno un nodo) a monte e a valle, meno la pendenza di fondo; sotto `H_min_A_m` (1 m) si scarta.
- `entro`: area dello scouting (shapely 4326): le prese (e i gradini/sbarramenti) devono stare dentro; le restituzioni
  possono uscire fino a `L_max_m`. La rete si legge dal riquadro allargato di `L_max_m`.
- `dtm_fine`: percorso o URL di un raster (GDAL), funzione `quote(lon, lat) -> array`, oppure `"pst"`: DTM 1 m del
  LiDAR PST del MASE scaricato sul momento con le funzioni della fase 10 (`edifici3d.dbsn.riquadro_pst` e
  `scarica_pst`), riquadro per riquadro, file cancellati alla fine; dove il DTM fine non ha dato restano le quote della rete.

### Parametri (`idro/regole.toml`, sezioni `[rete]` e `[salti]`)

`area_min_km2` = 2, `passo_nodi_m` = 100, `L_max_m` = 2.000, `H_min_m` = 3 (valori della proposta, **da confermare**),
`H_min_A_m` = 1, `gradino_min_m` = 1, `gradino_max_lunghezza_m` = 50, `gradino_finestra_fondo_m` = 500,
`raggio_snap_m` = 150, `risoluzione_m` = 5, `celle_max` = 60 milioni, `margine_m` = 1.000, `raggio_ingresso_m` = 300,
`raggio_collegamento_m` = 150, `raggio_sbarramento_m` = 200, `rendimento_ordine` = 0,8, `passo_profilo_fine_m` = 2.

### Limiti noti

- **Pianura**: con argini, canali e pensili il percorso dal DTM non segue sempre l'alveo vero (prova del 18/12/2026 su
  un bacino vicino al Po: tratti che scendono dall'argine verso la golena, «gradini» di 2–3 m sugli argini). In pianura i
  salti sono comunque piccoli; `--correggi-tracciato` aiuta dove c'è il reticolo regionale.
- **Gradini**: sono *possibili* salti esistenti (briglie, traverse, cascate, ma anche rilevati stradali senza tombino nel
  DTM): sul Savio 820 gradini in 386 km, metà con eccesso < 1,8 m. Vanno verificati con l'ortofoto o con il profilo da
  LiDAR (`profilo(..., dtm_fine="pst")`).
- Con il passo di 10 o 20 m (bacini grandi) gradini e quote sono meno precisi: il passo usato sta in `bacini.risoluzione_m`.
- **Ordine di Strahler**: contato solo sui tratti costruiti; un tratto che riceve un bacino a monte non costruito (fuori
  regione) riparte da 1. Per l'importanza di un tratto conviene l'area drenata.
- Le aree di HydroBASINS (15″, ~450 m) e il DTM a 5 m non coincidono ai bordi: un corso d'acqua che esce e rientra nel
  poligono del bacino si spezza in due tratti (collegati alla fine se l'inizio dell'uno è entro 150 m dalla fine dell'altro).

### Prove

```bash
cd ~/energia/fase19-idroelettrico && .venv/bin/python -m pytest -q tests > /tmp/prove_idro.txt 2>&1; tail -3 /tmp/prove_idro.txt
```

19 prove con **DTM sintetici** costruiti al momento (valle a V di 3 km a 10 m con un gradino di 4 m, due affluenti da
nord e da sud, un rilevato di 3 m e un bacino a monte simulato di 50 km²): C e Python danno lo stesso risultato,
direzioni e accumulo (all'uscita tutto il bacino più i 50 km²), punto d'ingresso del bacino a monte, tratti e
confluenze, profilo monotono uguale alle quote analitiche e senza il rilevato, gradino trovato (4,2 m in 10 m, eccesso
4,0 m), nessun gradino in un torrente ripido regolare, coppie con salto e lunghezza giusti (anche oltre la confluenza e
attraverso il gradino), scelta golosa senza sovrapposizioni, tipo A da gradini e sbarramenti, profilo con un DTM
migliore (funzione e raster), archivio con ripresa (prima corsa con `--limite 1`, poi il resto, poi niente da fare),
collegamento fra bacini, nomi e tracciato dal reticolo, riga di comando. Esito il 18/12/2026: **19 passate** (anche
senza C con `IDRO_SENZA_C=1`, 18 passate in 16 s).

### Licenze e attribuzioni

- **HR-DTM-5m** – M. Panza, M. Muto, I. Marchesini, M. Rossi, M. Alvioli, G. Iovine – CNR-IRPI (GEO-CNR), versione 1.3,
  CC BY 4.0, https://doi.org/10.5281/zenodo.24009736.
- **HydroBASINS** – Lehner, B., Grill G. (2013): Global river hydrography and network routing: baseline data and new
  approaches to study the world's large river systems. Hydrological Processes, 27(15): 2171–2186. Dati: HydroSHEDS,
  www.hydrosheds.org (HydroSHEDS License Agreement: uso libero, anche commerciale, con questa citazione).
- **Reticolo idrografico regionale (D.Lgs. 152/99)** e **Corpi idrici fluviali PdG 2021** – Regione Emilia-Romagna,
  CC BY 4.0.
- **LiDAR PST** (solo approfondimento) – Ministero dell'Ambiente e della Sicurezza Energetica, CC BY 4.0.
- **Confini ISTAT** (solo per scegliere i bacini) – ISTAT, CC BY 4.0.

La rete (tratti, nodi, gradini) è un'elaborazione di dati tutti aperti con attribuzione: si può mostrare in pagina e
nella relazione con le attribuzioni qui sopra (`info.attribuzione` dell'archivio le riporta).

### Cosa resta da fare sul server

1. Installare `gcc` se manca e creare il venv della fase (sopra).
2. Scaricare i quattro file a mano (sopra), provare su un bacino (`--solo 2080013180`), poi lanciare la regione in tmux.
3. Controllare nel registro le righe dei bacini (passo, celle, tratti, gradini) e alla fine `rete_er.json` (tratti, km,
   collegamenti, nomi).
4. Cancellare l'archivio di lavoro `/srv/lavoro/idro_tmp/rete_emilia-romagna.lavoro.sqlite` e i file scaricati quando
   l'archivio finale va bene.

## Impianti esistenti (agente D, 18/12/2026)

Modulo `idro/impianti.py`: lo strato che toglie dallo scouting i tratti di fiume già sfruttati (§ 2.3 del contratto).
Decisione di Paolo del 18/12/2026: **unione di tutte le fonti** (anche impianti dismessi e mulini di OpenStreetMap),
doppioni fusi per distanza e potenza, **copertura per regione** confrontata con il numero di impianti idroelettrici di
Terna; sotto `copertura_min` (70 %) un tratto senza impianti noti risulta **«da verificare»**, non «libero».

### Fonti

| Fonte | Cosa dà | Licenza | Stato |
|---|---|---|---|
| **JRC Hydro-power plants database** (CSV su GitHub, commit fisso `3e8a837`) | 375 righe italiane (≥ 1,5 MW), tipo HROR/HDAM/HPHS, `dam_height_m` = salto nominale | CC BY 4.0 | si scarica da solo (`--jrc scarica`) |
| **GEM** Global Hydropower Tracker | grandi impianti (≥ 75 MW e «Below Threshold»), stato | CC BY 4.0 | dall'archivio della fase 18 `gem_impianti.sqlite` (tipo «idro») |
| **OpenStreetMap** (Overpass) | centrali e generatori, dighe e traverse, mulini, impianti dismessi | ODbL 1.0 | `python -m idro impianti-osm` |
| **IAR-HP** (Galletti et al., ESSD 2025) | 338 grandi impianti alpini: serbatoi, prese, centrali collegati monte–valle, QMAX, deflusso minimo | CC BY 4.0 | a mano da Zenodo; **colonne da controllare** |
| **PoliMi** Italian Hydropower Programmable Plants Database v2 | salto, volume dei serbatoi | CC BY 4.0 | a mano da Zenodo; **colonne da controllare** |
| **GSE Atlaimpianti** | (tutti gli impianti incentivati) | riproduzione citando il GSE | **in attesa**: il servizio non risponde; lettore spento |
| **Terna**, Dati statistici 2025 – Impianti di generazione | numero di impianti idroelettrici per regione | solo elaborazioni («Fonte: Terna S.p.A.») | `idro/terna_impianti_idro_2025.csv` **da compilare** |

Regole di lettura:

- **JRC**: righe IT; righe di CH, AT, FR, SI entro `distanza_confine_km` (20 km) dall'Italia (bacini condivisi; servono i
  confini regionali). Le **42 righe italiane a 0 MW** («Contributo asta …») sono `opera_idraulica`, non centrali. Righe
  con le stesse coordinate → `posizione = approssimata (coordinate condivise)`; coordinate con ≤ 2 decimali →
  `approssimata`.
- **GEM**: centrali in esercizio, in costruzione e ferme; dismesse → tipo `dismesso`; annunciate, in pre-costruzione,
  sospese e annullate fuori (sul fiume non ci sono). Fasi e unità dello stesso progetto unite (MW sommati).
- **OSM**: `power=plant` + `plant:source=hydro` e `power=generator` + `generator:source=hydro` → `centrale` (con
  `disused=yes` → `dismesso`); `disused:`/`abandoned:power=plant|generator` idroelettrici → `dismesso`; `waterway=dam|weir`
  → `sbarramento`; `man_made=watermill` → `mulino` (`disused:`/`abandoned:`/`ruins:man_made=watermill` → mulino con
  `stato = dismesso`). I generatori entro 500 m da una centrale OSM sono parti della stessa centrale (`doppione_di`).
- **IAR-HP e PoliMi**: lettore configurabile (CSV, XLSX, GeoJSON, SHP, GPKG, cartelle e zip). Zenodo non si è potuto
  aprire dal workspace di Claude: le colonne si cercano con le **liste di nomi candidati** di `regole.toml`
  (`[impianti.iarhp.colonne]`, `[impianti.polimi.colonne]`, tipi e nomi dei file). Se mancano id o coordinate il comando
  si ferma e stampa tabelle e colonne trovate: si aggiungono i nomi giusti nel TOML e si rilancia. `collegato_a` =
  `[{verso: monte|valle, id}]` dalle colonne monte/valle. Coordinate in metri → `crs_metri` (EPSG:32632, da verificare).

### Fusione dei doppioni (`[impianti]` di `regole.toml`)

Solo le **centrali** si fondono (anche righe doppie della stessa fonte: nel JRC completo 11 gruppi, es. Barcis, Penna,
Fedio): distanza ≤ `raggio_fusione_m` (1 km) e potenza entro ±`tolleranza_potenza` (20 % della maggiore); se una delle due
non ha la potenza, nomi simili (`somiglianza_nomi` 0,6, parole come «centrale», «idroelettrica», «impianto» ignorate) o
distanza ≤ `raggio_senza_potenza_m` (150 m). **Aggiunta da confermare**: fino a `raggio_fusione_nomi_m` (10 km) si fondono
anche nomi quasi uguali (≥ 0,9) con potenze compatibili, perché le coordinate del JRC sono a volte a chilometri dalla
centrale vera (campione del 18/12/2026: Suviana a 5,4 km e Le Piane a 7,1 km dalla centrale di OpenStreetMap); in quel caso
`posizione = approssimata (fonti distanti)` e `distanza_fonti_m`. Priorità dei campi: **IAR-HP > PoliMi > JRC > GEM >
OSM** (ogni campo dalla prima fonte che lo ha, `campi_da` dice da dove; posizione dalla prima fonte con posizione esatta).

### Archivi (`/srv/energia/dati/idro/`)

Come la fase 18 separa OpenStreetMap (ODbL) dalle fonti CC BY, gli archivi sono due (formato `info` + `elementi` +
`elementi_rt` della fase 18, punti WGS84):

- `impianti.sqlite` – JRC, GEM, IAR-HP, PoliMi fusi (CC BY 4.0, mostrabile), più la tabella
  `copertura (regione, localizzati, terna, quota)`. Gli impianti fusi con OSM hanno solo gli id OSM (`osm`), nessun
  dato OSM.
- `impianti_osm.sqlite` – OpenStreetMap (ODbL 1.0, mostrabile con «© contributori OpenStreetMap»); i doppioni hanno
  `doppione_di` = `chiave` dell'impianto dell'altro archivio (o della centrale OSM di cui sono parte).

Attributi: `chiave` (`<fonte>:<id_fonte>`), `fonte`, `id_fonte`, `fonti`, `potenza_mw`, `salto_m`, `tipo_impianto`,
`posizione`, `collegato_a`, `licenza`, `regione`, e per fonte `volume_mm3`, `qmax_m3s`, `dmv_m3s`, `stato`, `paese`,
`oggetto` (OSM), `nota`. `tipo` ∈ {centrale, presa, restituzione, serbatoio, opera_idraulica, sbarramento, mulino, dismesso}.

**Copertura**: centrali dell'unione (senza doppioni, senza opere e dismessi) che cadono in ogni regione, divise per il
numero di impianti idroelettrici di Terna della regione. Senza i numeri di Terna `quota` è vuota e ogni tratto senza
impianti noti è «da verificare».

### Funzioni per lo scouting (sqlite3, numpy, shapely, pyproj: anche nell'api)

```python
from idro import impianti
impianti.vicini(archivio, bbox, tipi=None, osm=True) -> [dict]      # unione CC BY + OSM senza doppioni, con licenza
impianti.copertura(archivio, regione=None) -> dict | [dict] | None   # + sufficiente, copertura_min
impianti.esito_tratto(archivio, regione, impianti_noti) -> {stato: sfruttato|libero|da verificare, copertura, motivo}
impianti.tratto_sotteso(rete, impianto, presa=None, par=None) -> dict | None
impianti.sottesi(archivio, rete, bbox) -> [dict]                      # tutte le centrali del riquadro
```

`archivio` è `impianti.sqlite` o la cartella degli archivi; `rete` è una `salti.Rete` o il percorso di
`rete_<regione>.sqlite`. Tratti sottesi: con la **presa vera** di IAR-HP (`collegato_a`) dalla presa alla centrale lungo
la rete, `stato = sotteso` (se la centrale sta su un altro corso d'acqua: dalla presa verso valle fino alla quota della
centrale, `sotteso (restituzione fuori asta)`); con il **salto nominale** (JRC, PoliMi) e senza presa, **presa stimata**
risalendo l'asta principale (l'affluente con più area) dalla centrale fino alla quota centrale + salto entro
`risalita_max_m` (15 km): `sotteso stimato` (o `sotteso stimato (presa non raggiunta)`, tratto risalito comunque segnato).
Risultato: `impianto`, `stato`, `presa`, `restituzione`, `tracciato` (GeoJSON), `lunghezza_m`, `salto_m`. Gli
sbarramenti, le opere idrauliche e i mulini si passano a `salti.cerca_salti(..., sbarramenti=…)` per il tipo A.

### File da scaricare a mano (sull'host)

```bash
mkdir -p /srv/lavoro/idro_tmp/fonti/iarhp /srv/lavoro/idro_tmp/fonti/polimi
# IAR-HP (CC BY 4.0): guardare i nomi dei file nella pagina https://zenodo.org/records/14040971 e scaricarli tutti
cd /srv/lavoro/idro_tmp/fonti/iarhp && curl -s https://zenodo.org/api/records/14040971 \
  | python3 -c "import json,sys; [print(f['key'], f['links']['self']) for f in json.load(sys.stdin)['files']]" > elenco.txt \
  && while read n u; do curl -L -o "$n" "$u"; done < elenco.txt; ls -la
# PoliMi (CC BY 4.0): un XLSX
cd /srv/lavoro/idro_tmp/fonti/polimi && curl -s https://zenodo.org/api/records/14006948 \
  | python3 -c "import json,sys; [print(f['key'], f['links']['self']) for f in json.load(sys.stdin)['files']]" > elenco.txt \
  && while read n u; do curl -L -o "$n" "$u"; done < elenco.txt; ls -la
```

`elenco.txt` ha nome e indirizzo di ogni file (l'indirizzo dell'API finisce con `/content`, per questo `-o <nome>`).
Prima della costruzione, controllare le colonne:

```bash
cd ~/energia/fase19-idroelettrico && .venv/bin/python -c "
from idro import impianti; import sys
for nome, col, righe, crs, g in impianti._tabelle(sys.argv[1]): print(nome, crs, len(righe), col)" /srv/lavoro/idro_tmp/fonti/iarhp
```

e, se i nomi non sono fra i candidati, aggiungerli in `idro/regole.toml` (`[impianti.iarhp.colonne]` ecc.).

**Numeri di Terna**: scaricare il PDF https://download.terna.it/terna/03_IMPIANTI%20DI%20GENERAZIONE_new_8def475d1d0fd18.pdf
(il 18/12/2026 il workspace di Claude non ha potuto leggerlo), cercare la tabella del numero di impianti idroelettrici per
regione del 2025 e scrivere una riga per regione in `idro/terna_impianti_idro_2025.csv` (`regione,impianti_idro`; nomi
come Terna, Bolzano e Trento anche separati). Solo numeri letti dal PDF, mai stime. Poi commit nel repository.

**Atlaimpianti** (GSE): quando il servizio torna, guardare che cosa si può scaricare (formato, campi, condizioni d'uso),
salvare un campione vero in `tests/campioni/`, scrivere `leggi_atlaimpianti` su quel formato e mettere `attivo = true` in
`[impianti.atlaimpianti]`. Fino ad allora il lettore dà «in attesa».

### Comandi (sull'host, in tmux, uscita in un file)

```bash
tmux new -s idro-impianti
cd ~/energia/fase19-idroelettrico
# 1. OpenStreetMap: tutta Italia in una query (se fallisce passa da solo a tasselli di 2°), ~5–20 minuti
.venv/bin/python -m idro impianti-osm --uscita /srv/lavoro/idro_tmp/fonti/osm_idro.json \
  > /srv/lavoro/idro_tmp/impianti_osm.json 2> /srv/lavoro/idro_tmp/impianti_osm.log
# 2. archivi (JRC scaricato al commit fisso; le fonti che mancano si tolgono dal comando)
.venv/bin/python -m idro impianti --jrc scarica \
  --gem-archivio /srv/energia/dati/fv_vincoli/gem_impianti.sqlite \
  --osm /srv/lavoro/idro_tmp/fonti/osm_idro.json \
  --iarhp /srv/lavoro/idro_tmp/fonti/iarhp --polimi /srv/lavoro/idro_tmp/fonti/polimi \
  --regioni /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp \
  > /srv/lavoro/idro_tmp/impianti.json 2> /srv/lavoro/idro_tmp/impianti.log
# 3. controlli
.venv/bin/python -m idro impianti-copertura > /srv/lavoro/idro_tmp/copertura.json
.venv/bin/python -m idro impianti-vicini --riquadro 10.95,44.05,11.25,44.25 \
  --rete /srv/energia/dati/idro/rete_emilia-romagna.sqlite > /srv/lavoro/idro_tmp/vicini_suviana.json
```

Archivi in `/srv/energia/dati/idro/` (`--dest` o `IDRO_DATI` per cambiarla). I confini regionali sono quelli ISTAT già
scaricati per la rete (README, § «Rete di drenaggio e salti»; colonna `DEN_REG`, `--campo-regione` per un'altra). Senza
confini non ci sono regione, copertura e righe JRC dei paesi confinanti. Ripiego per GEM senza l'archivio della fase 18:
`--gem-xlsx /srv/lavoro/fv_vincoli_tmp/gem` (zip o cartella dei file Excel). Tempi: secondi per JRC/GEM/IAR-HP; la
query Overpass è la parte lunga.

### Prove

`tests/test_impianti.py`, 20 prove (in `tests/`, con quelle dell'agente B, 39 passate il 18/12/2026, anche con
`IDRO_SENZA_C=1`). Campioni **veri** in `tests/campioni/`: `jrc_estratto.csv` (14 righe del CSV JRC: Suviana, Bargi,
Le Piane, Bilancino, quattro «Contributo» a 0 MW, Chievo con 2 decimali, Chiotas con il salto, Solkan e Dravograd in
Slovenia, Kellerberg in Austria doppio), `overpass_suviana.json` (risposta di ovp.dresel.systems del 17/12/2026 per
10,95–11,25 E × 44,05–44,25 N: 8 centrali, 44 sbarramenti, 14 mulini) e `overpass_dismessi_it.json` (tutti i
disused/abandoned:power d'Italia: 13 idroelettrici su 65). Sintetici e dichiarati: confini regionali a riquadri, numeri di
Terna delle prove (solo nella cartella temporanea), tabelle «tipo IAR-HP», rete di drenaggio (DTM sintetico dell'agente B).
Provati: opere a 0 MW, salto, posizioni approssimate, paesi confinanti; tipi OSM e dismessi solo idroelettrici;
fusione (Bargi JRC+OSM a 7 m, Le Piane e Suviana per nome, Kellerberg doppio JRC) e le otto regole di potenza/nomi/
distanza; priorità dei campi; archivi separati, `vicini` senza doppioni con le licenze; copertura (Bolzano + Trento),
soglia del 70 % e `esito_tratto`; lettore configurabile ed errore con le colonne; coordinate UTM; Atlaimpianti spento;
presa stimata (salto 10 m → 500 m a monte, 14 m → appena sopra il gradino di 4 m, salto impossibile, limite di
risalita), sotteso con presa vera e `sottesi` dall'archivio.

### Licenze e attribuzioni

- **JRC Hydro-power plants database** – European Commission, Joint Research Centre, CC BY 4.0,
  https://github.com/energy-modelling-toolkit/hydro-power-database (commit 3e8a837).
- **Global Energy Monitor**, Global Hydropower Tracker (edizione nell'archivio della fase 18), CC BY 4.0.
- **IAR-HP** – Galletti, A., Zarghami Dastjerdi, S., Majone, B. (2025): Comprehensive inventory of large hydropower systems
  in the Italian Alpine Region, Earth Syst. Sci. Data 17, 3353–3373, https://doi.org/10.5194/essd-17-3353-2025; dati
  https://doi.org/10.5281/zenodo.14040971, CC BY 4.0.
- **Italian Hydropower Programmable Plants Database v2** – Politecnico di Milano, https://doi.org/10.5281/zenodo.14006948,
  CC BY 4.0 (autori da riportare dalla pagina Zenodo).
- **OpenStreetMap** – © contributori OpenStreetMap, ODbL 1.0 (archivio a parte).
- **Terna** – «Fonte: Terna S.p.A., Dati statistici 2025»: solo per la copertura (elaborazione), numeri grezzi non mostrati.
- **GSE Atlaimpianti** – «Fonte: GSE S.p.A.» quando sarà usato.

Voci complete in `idro/fonti.toml`; `info.attribuzione` di ogni archivio le riporta con le modifiche di EuGEnio.

### Cosa resta da fare sul server

1. Scaricare IAR-HP e PoliMi da Zenodo (sopra) e controllare le colonne; correggere le liste in `regole.toml` se servono.
2. Compilare `idro/terna_impianti_idro_2025.csv` dal PDF di Terna (senza, nessuna regione è «libera»).
3. Lanciare `impianti-osm` e `impianti` in tmux; guardare in `impianti.json` conteggi, `fusi`, `osm_doppioni` e la
   copertura per regione; controllare a campione alcune fusioni lontane (`posizione = approssimata (fonti distanti)`).
4. Quando c'è la rete dell'Emilia-Romagna: `impianti-vicini --rete …` su qualche valle nota (Suviana, Brasimone, Savio).
