# Fase 19 – Opportunità idroelettriche (18/12/2026, in lavorazione)

Mappa delle opportunità idroelettriche: **scouting** su un'area (comune, provincia, cabina primaria, fiume, bacino,
poligono) e **approfondimento** dell'alternativa scelta. Regione pilota Emilia-Romagna. Il lavoro è diviso fra più
agenti: il contratto comune (dove sta cosa, formato degli archivi, risposta dello scouting, rotte) è
[`CONTRATTO.md`](CONTRATTO.md). Ogni agente scrive qui la sua sezione.

Pacchetto Python `idro/` (`python -m idro <comando>`), regole e parametri in `idro/regole.toml`, fonti in `idro/fonti.toml`,
prove in `tests/`. Sezioni: rete e salti (B), impianti esistenti (D), portate e deflusso ecologico (C), scouting e
approfondimento (E).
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
**Bacini a passo più largo** (19/12/2026: 29 bacini su 50 dell'Emilia-Romagna fatti a 10 m o più perché la finestra
superava `celle_max` = 60 milioni di celle, ≈ 1,5 GB): `--celle-max 160000000` (≈ 4 GB) alza il limite per questa corsa e
`--rifai-oltre 5` toglie dall'archivio di lavoro i bacini fatti a passo > 5 m (tratti, nodi e gradini) e li rifà; gli
altri restano. Alla fine l'archivio si ricostruisce da tutto l'archivio di lavoro.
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

`area_min_km2` = 2, `passo_nodi_m` = 100, `L_max_m` = 2.000 (confermati da Paolo il 18/12/2026), `H_min_m` = 5
(decisione del 18/12/2026, «più stretti»: la proposta diceva 3),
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
| **IAR-HP** (Galletti et al., ESSD 2025) | 338 grandi impianti alpini: serbatoi, prese, centrali collegati monte–valle, QMAX, deflusso minimo | CC BY 4.0 | a mano da Zenodo (si legge `IAR-HP.xlsx`, lettore dedicato; struttura controllata il 18/12) |
| **PoliMi** Italian Hydropower Programmable Plants Database v2 | potenza, salto, volume dei serbatoi | CC BY 4.0 | a mano da Zenodo (foglio «List of Plants», controllato il 18/12) |
| **Arpae ER** (`arpae_er`) | impianti (240), derivazioni (281) e condotte (254) idroelettriche dell'Emilia-Romagna: potenza di concessione e installata, salto, portate, producibilità, pratica, stato; la condotta va sulla presa della stessa pratica (`condotta`, `condotta_m`) e `sottesi` la restituisce con stato «condotta» (fuori dai controlli H3) | CC BY 4.0 | `impianti --arpae-er scarica` (servizio ArcGIS REST ENERGIAImpianti, strati 6, 7 e 8); niente titolari; prima nella priorità della fusione |
| **RSE** (`rse`) | 1.263 impianti in tutta Italia (dati al 31/12/2024; 505 sotto 1 MW; Piemonte 328, Lombardia 327, Emilia-Romagna 33): potenza, salto, portata, tipo, turbina, asta | CC BY 4.0 (metadati var_id=306) | `impianti --rse scarica` (WFS di gis3.rse-web.it, EPSG:32632); niente concessionari |
| **Catasti regionali** (`cat_<nome>`, cartella `idro/catasti/`, 20/12) | derivazioni d'acqua a uso idroelettrico: Bolzano 941 centrali e 1.043 prese (CC0 1.0); Trento 48 grandi centrali, 204 prese, 416 condotte (CC BY 4.0); Veneto 17 centrali > 10 MW (IODL 2.0); Friuli Venezia Giulia 446 centrali, 281 prese, 247 restituzioni (IODL 2.0, licenza standard regionale come per il PPR); Liguria 254 centrali e 315 prese (CC BY 4.0); Piemonte 1.052 centrali e 1.324 prese (SIRI, CC BY 4.0, scarico ~4 minuti a pagine con ripresa); Città metropolitana di Milano 16 centrali (CC0 1.0); Toscana 33 centrali e 10 mulini in provincia di Massa-Carrara (BDSRI, dati 2007, CC BY 4.0); Calabria 26 centrali e 19 prese (CC BY 4.0). Una centrale per pratica (alla restituzione se c'è), prese collegate verso valle; potenza di concessione in `potenza_concessione_kw` | vedi colonna | `impianti --catasti tutti` (solo licenze confermate), `--catasti bolzano,liguria` o `--catasti nome=file.json`; un catasto che non risponde si salta. Mai titolari, codici fiscali, riferimenti catastali. Non integrati: Basilicata (licenza non dichiarata), Valle d'Aosta (servizio con token, senza pratica né potenza), Lombardia e Veneto piccole derivazioni (non pubblici). Due centrali della stessa fonte con pratiche diverse non si fondono |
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

**Mappa dei siti** (20/12/2026): la pagina Rinnovabili › Siti idroelettrici (`idro-siti.html`) legge gli stessi due archivi
dalla rotta `GET /api/idro/siti` della fase 4 (`servizio/idro.py`, funzioni `tipologia`, `potenza_sito`,
`siti_idroelettrici`): solo le centrali (`tipo = centrale`), solo in Italia, OSM senza `doppione_di`; potenza installata
(`potenza_mw`) o nominale di concessione (`potenza_concessione_kw`); tipologia da `tipo_impianto` (HROR, HDAM, HPHS) o dal
testo della fonte (`tipologia_arpae`, `tecnologia`). Gli archivi non cambiano formato: un archivio nuovo vale dalla prima
richiesta dopo la sostituzione (la rotta guarda la data di modifica dei file).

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

**Numeri di Terna**: già in `idro/terna_impianti_idro_2025.csv` (Tabella 22 dei Dati statistici 2025, colonna IDRICA,
letta il 18/12/2026: 4.946 impianti; Emilia-Romagna 225). Solo per l'elaborazione della copertura.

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

## Portate e deflusso ecologico (agente C, 18/12/2026)

Portate, curve di durata, deflusso ecologico ed energia. Moduli in `idro/`:

| File | Cosa fa |
|---|---|
| `efas.py` | scarica EFAS v5 historical da EWDS (solo il riquadro dell'Italia, un anno alla volta, con ripresa), calcola portata media, 12 medie mensili e curva di durata (37 valori) nelle celle di fiume, scrive `portate_efas.sqlite` e cancella i NetCDF |
| `riveratlas.py` | ripiego: `portate_riveratlas.sqlite` da RiverATLAS v1.0 (solo portata media annua) |
| `portate.py` | schema degli archivi, `q_nodo(lon, lat, area_km2, archivi)`, correzione con le stazioni (`correggi`) |
| `deflusso.py` | deflusso ecologico mese per mese: formula del PTA Emilia-Romagna, 20 % della portata media altrove |
| `energia.py` | potenza installata, potenza nominale di concessione, energia annua, ore equivalenti, producibilità mensile |
| `regole.toml` | parametri (sezioni `[portate]`, `[deflusso_ecologico]`, `[energia]`; unite il 18/12/2026) |
| `fonti.toml` | fonti, licenze e attribuzioni (voci `efas`, `riveratlas`, `pta_er_2005`, `dde_po_2017`, `arpae_annali`) |
| `stazioni_correzione.csv` | stazioni di misura per la correzione (per ora solo l'intestazione) |

### Archivi

`/srv/energia/dati/idro/portate_efas.sqlite` e `portate_riveratlas.sqlite`, schema del § 2.2 del contratto più una
colonna facoltativa `extra` (JSON; RiverATLAS vi mette la minima e la massima mensile):

```sql
CREATE TABLE celle (id INTEGER PRIMARY KEY, lon REAL, lat REAL, area_ups_km2 REAL, q_media REAL,
                    durata TEXT, mensili TEXT, anni TEXT, extra TEXT);
CREATE VIRTUAL TABLE celle_rt USING rtree(id, minx, maxx, miny, maxy);
```

- **Curva di durata** (`durata`): portata superata per 10, 20, …, 360, 365 giorni. È la **curva media annua**: per
  ogni anno si ordinano le portate giornaliere (media dei 4 valori a 6 ore) e si prende il valore di rango
  ⌈d·n/365⌉ (n = giorni dell'anno con dato), poi si fa la media sugli anni. Un anno con meno di 300 giorni validi non
  entra nella curva di quella cella. Così basta tenere un riassunto per anno, mai la serie intera.
- **Celle di fiume**: area a monte EFAS ≥ 10 km² (`soglia_area_efas_km2`; una cella di 1′ è circa 2,4 km²).
- RiverATLAS non ha le 12 medie mensili della portata (solo `dis_m3_pyr`, `dis_m3_pmn`, `dis_m3_pmx`) né una curva di
  durata: in quell'archivio `mensili` e `durata` sono `null`, e il motore lo dichiara negli avvisi.

### Funzioni

```python
q_nodo(lon, lat, area_km2, archivi=None, r=None) -> dict | None
#  {"q_media", "durata": [37] | None, "mensili": [12] | None, "fonte": "efas"|"riveratlas", "cella": {...},
#   "fattore_area", "anni", "avvisi": [...]}
correggi(q, stazione, r=None) -> dict                   # q × fattore della stazione (misurata / modello)
leggi_stazioni(percorso=None) -> list[dict]
fattore_stazione(stazione, archivi=None) -> dict        # aggiunge q_modello e fattore
stazione_vicina(lon, lat, area_km2, stazioni) -> dict | None
deflusso_ecologico(q_media, area_km2, regione, r=None, *, quota_media_m=None, affluente_po=None, corso=None) -> dict
#  {"metodo", "mensile": [12], "annuo", "da_confermare", "avvisi", "fonte", ...}
energia(durata, de, salto_m, *, mensili=None, q_progetto=None, r=None, rendimento=None, giorni_progetto=None,
        minimo_tecnico=None) -> dict
#  {"q_progetto", "q_minimo_tecnico", "q_media_derivata", "potenza_kw", "potenza_concessione_kw", "energia_mwh",
#   "ore_equivalenti", "giorni_funzionamento", "mensile_mwh": [12], ...}
```

- **Aggancio**: fra le celle EFAS entro `raggio_aggancio_km` (3 km) si sceglie quella con l'area a monte più simile a
  quella del nodo (a parità la più vicina); vale se il rapporto delle aree è entro `rapporto_area_max` (2). Poi
  **scala per area**: Q_nodo = Q_cella × area_nodo / area_cella (media, mensili e curva). Se nessuna cella va bene si
  prova RiverATLAS (entro 5 km); se neanche quello va bene si usa la cella meno diversa con l'avviso «aggancio incerto».
  Se entro 3 km non c'è nessuna cella EFAS e nessun tratto RiverATLAS (rii di testata: l'archivio ha solo celle con
  almeno 10 km² a monte), si cerca la cella EFAS più simile fino a `raggio_esteso_km` (10 km) e si scala per area, con
  l'avviso «aggancio incerto, da verificare» (19/12/2026, dopo le alternative senza portata sul Rio Rosta a Bardi).
  Sotto i 50 km² (`soglia_affidabile_km2`) c'è sempre l'avviso «portata del modello poco affidabile».
- **Energia**: P = η·9,81·Q_progetto·H; Q_progetto = portata disponibile (naturale − DE) superata per 120 giorni;
  minimo tecnico 15 % di Q_progetto; energia = somma giorno per giorno sulla curva (interpolata fra i 37 punti);
  potenza di concessione = 9,81·Q_media_derivata·H (senza η); producibilità mensile = energia annua divisa in
  proporzione alla portata utile media di ogni mese (approssimata). Il DE nella curva è la media dei 12 valori mensili.

### Deflusso ecologico

- **Emilia-Romagna** (regione pilota): PTA regionale 2005 (DAL n. 40 del 21/12/2005), Norme, Titolo IV, **art. 54**:
  DMV = k·Qm·M·Z·A·T; k = ko − 2,24·10⁻⁵·S con ko = 0,086 per gli affluenti emiliani del Po e 0,075 altrove (c. 3);
  bacini < 50 km²: collinari (quota media ≤ 600 m) k = ko con minimo 50 l/s, montani k = 0,5 (c. 2); valori fissi per
  Taro e Secchia oltre 1.830 km² e 10 % della portata media per il Po (c. 4; il Reno da Bastia alla foce, 1,03 m³/s,
  è nel TOML ma spento perché la rete non sa dov'è Bastia). M, Z, A, T non hanno valori nella norma (si fissano con
  indagini, art. 55): qui valgono 1, con l'avviso di controllare il DMV di riferimento dell'Allegato D della
  DGR 2067/2015 e il disciplinare. Testo: https://ambiente.regione.emilia-romagna.it/it/acque/consultazione/documenti/piano-di-tutela-delle-acque-2005/norme/titolo-iv/@@download/file
- La **Direttiva Deflussi Ecologici** dell'Autorità di bacino distrettuale del fiume Po (CIP n. 4 del 14/12/2017) chiede
  alle Regioni di adeguare i metodi: per l'Emilia-Romagna non abbiamo trovato un atto con una formula diversa da quella
  del PTA 2005 (gli atti Arpae del 2025 citano ancora PTA e DGR 2067/2015). Se c'è, si cambiano i numeri nel TOML.
- **Fuori dall'Emilia-Romagna**: **20 % della portata media naturale** tutti i mesi (decisione di Paolo del 18/12/2026,
  «più prudente altrove»; la proposta diceva 10 %), con l'avviso «regola regionale non disponibile». Lo stesso 20 % vale
  in Emilia-Romagna dove la formula esce dal suo campo (k ≤ 0 nei bacini molto grandi).
- In Emilia-Romagna M, Z, A, T = 1 con l'avviso «da completare dalla DGR 2067/2015» (Allegato D, non letto).

### Cosa fa Paolo: account EWDS e licenza (una volta sola)

1. Apri https://ewds.climate.copernicus.eu e scegli **Login / Register** in alto a destra; crea l'account ECMWF
   (nome, e-mail, password) e conferma dal messaggio di posta.
2. Entra con l'account e apri https://ewds.climate.copernicus.eu/datasets/efas-historical?tab=download
3. In fondo alla scheda **Download**, nel riquadro **Terms of use**, accetta la licenza (al 18/12/2026 la pagina indica
   la «CEMS-FLOODS datasets licence», https://ewds.climate.copernicus.eu/licences/cems-floods). Senza questo passo
   ogni richiesta viene rifiutata.
4. (Fatto il 18/12/2026, non serve più.) Nomi e campi della richiesta controllati sul modulo del dataset
   (`form.json` e `constraints.json` del catalogo EWDS) e con «Show API request code»: la portata è
   `river_discharge_in_the_last_6_hours` con anno, mese, giorno e ora; l'area a monte è `upstream_area`, **senza** campi
   di tempo (dato ausiliario). Se EWDS consegna uno zip (più file per richiesta), `idro/efas.py` lo apre da solo.
5. Apri https://ewds.climate.copernicus.eu/profile e copia l'**API Token** (Personal Access Token).
6. Sull'host aggiungi la chiave **solo** nel `.env` (mai nel repository, mai in chat):

   ```bash
   nano ~/energia/fase4-server/.env        # aggiungere una riga: EWDS_KEY=<il token copiato>
   chmod 600 ~/energia/fase4-server/.env
   ```

   In alternativa il file `~/.cdsapirc` (due righe: `url: https://ewds.climate.copernicus.eu/api` e
   `key: <il token>`, poi `chmod 600 ~/.cdsapirc`); se c'è `EWDS_KEY` vale quella.

### Comandi sull'host

Preparazione (una volta):

```bash
cd ~/energia/fase19-idroelettrico && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
sudo mkdir -p /srv/lavoro/idro_tmp /srv/energia/dati/idro && sudo chown "$USER" /srv/lavoro/idro_tmp /srv/energia/dati/idro
```

Scarico ed elaborazione EFAS, in tmux (se si interrompe basta rilanciare lo stesso comando: riparte dal primo anno non
fatto):

```bash
tmux new -s efas
cd ~/energia/fase19-idroelettrico && export EWDS_KEY="$(grep '^EWDS_KEY=' ~/energia/fase4-server/.env | cut -d= -f2-)" && .venv/bin/python -m idro efas costruisci --anni 1992-2025 --tmp /srv/lavoro/idro_tmp/efas --dati /srv/energia/dati/idro > ~/idro_efas.txt 2>&1; tail -40 ~/idro_efas.txt
```

(staccarsi da tmux con Ctrl-b d; per vedere a che punto è: `tail -5 ~/idro_efas.txt` oppure
`cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro efas stato --tmp /srv/lavoro/idro_tmp/efas`).
Se EWDS rifiuta la richiesta di un anno intero perché troppo grande, mettere `richiesta_per_mese = true` in
`idro/regole.toml` (sezione `[portate]`) e rilanciare.

RiverATLAS (ripiego): scaricare a mano il file mondiale in formato geodatabase (2,3 GB) da
https://www.hydrosheds.org/hydroatlas (collegamento «Global RiverATLAS in geodatabase format»,
https://figshare.com/ndownloader/files/20087321), poi:

```bash
mkdir -p /srv/lavoro/idro_tmp/riveratlas && cd /srv/lavoro/idro_tmp/riveratlas && wget -O RiverATLAS_gdb.zip https://figshare.com/ndownloader/files/20087321 && unzip -q RiverATLAS_gdb.zip
cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro riveratlas costruisci --sorgente "$(find /srv/lavoro/idro_tmp/riveratlas -maxdepth 3 -name '*.gdb' | head -1)" --dati /srv/energia/dati/idro > ~/idro_riveratlas.txt 2>&1; tail -40 ~/idro_riveratlas.txt
rm -rf /srv/lavoro/idro_tmp/riveratlas
```

(se il geodatabase ha più strati, `--layer` con il nome che si vede in `ogrinfo`, o il messaggio d'errore.)

#### Tempo e spazio (stime)

| | EFAS | RiverATLAS |
|---|---|---|
| Temporanei | un anno alla volta: 1–3 GB di NetCDF (circa 500.000 celle × 1.464 passi a 6 ore; meno se compressi), cancellato appena riassunto; riassunti annuali 20–40 MB l'uno (0,7–1,4 GB per 34 anni), cancellati alla fine | 2,3 GB lo zip + ~5 GB scompattato, da cancellare a mano |
| Finale | `portate_efas.sqlite` 50–100 MB (80–120 mila celle di fiume) | `portate_riveratlas.sqlite` < 10 MB |
| Tempo | dipende dalla coda EWDS: da 10 minuti a qualche ora per anno, più 2–5 minuti di calcolo; in tutto **da mezza giornata a 2–3 giorni** per 34 anni | 10–20 minuti |
| Memoria | < 2 GB | < 2 GB |

### Stazioni di misura (`idro/stazioni_correzione.csv`)

Colonne: `codice,nome,lon,lat,area_km2,q_media_misurata,periodo,fonte,licenza` (lon/lat in gradi WGS84, area in km²,
portata media in m³/s, periodo es. `2001-2020`). Il file per ora ha solo l'intestazione: **nessun numero inventato**.

Come riempirlo per l'Emilia-Romagna: le portate medie annue delle stazioni idrometriche sono negli **Annali
idrologici** di Arpae (Struttura IdroMeteoClima, Parte II, sezione portate), pubblicati ogni anno sul sito di Arpae
(https://www.arpae.it, sezione dati idrologici/annali). Per ogni stazione utile si copiano: nome e codice, coordinate,
area del bacino sotteso, portata media del periodo più lungo disponibile, il periodo, la fonte
(«Arpae Emilia-Romagna, Annali idrologici AAAA») e la licenza. Arpae ha adottato la **CC BY 4.0** per i dati
osservativi della Struttura IdroMeteoClima (determinazione DET-2020-412, https://apps.arpae.it/documento/DET2020412):
da confermare che valga anche per le tabelle degli annali. Il fattore (misurata / modello) si calcola da solo con
`fattore_stazione`; un fattore fuori da [0,5; 2] produce un avviso.

### Licenze e attribuzioni

- **EFAS** (Copernicus Emergency Management Service, JRC/ECMWF), dataset https://ewds.climate.copernicus.eu/datasets/efas-historical,
  DOI 10.24381/cds.e3458969, licenza «CEMS-FLOODS datasets licence»: uso, ridistribuzione e prodotti derivati ammessi;
  attribuzione per i dati elaborati: **«Contains modified Copernicus Emergency Management Service information 2026»**
  (in pagina, nella relazione e nella Sitografia). I dati sono informativi, non allerte ufficiali.
- **RiverATLAS v1.0** (HydroATLAS), CC BY 4.0: «Linke et al. (2019), Scientific Data 6: 283,
  https://doi.org/10.1038/s41597-019-0300-6».
- **PTA Emilia-Romagna 2005** e **Direttiva Deflussi Ecologici del Po** (CIP n. 4/2017): atti pubblici, citati come fonte.
- **Arpae, Annali idrologici**: «Fonte: Arpae Emilia-Romagna – Struttura IdroMeteoClima», CC BY 4.0 (da confermare).

### Prove

```bash
cd ~/energia && fase19-idroelettrico/.venv/bin/python -m pytest -q fase19-idroelettrico/tests/test_portate*.py   # 18 prove, solo dati sintetici
```

NetCDF finti generati nelle prove (portata nota giorno per giorno: percentili, medie mensili, ripresa, cancellazione
dei temporanei), aggancio e scala per area, ripiego RiverATLAS, stazioni, DE (formula ER e 20 % altrove), energia su curve
calcolate a mano, potenza di concessione.

### Da fare

- Paolo: account EWDS, licenza, controllo dei nomi con «Show API request code», chiave nel `.env`, lancio dello scarico.
- Paolo: conferma di η = 0,80, 120 giorni e minimo tecnico 15 % (la decisione ID5, DE al 20 % fuori dall'ER, è presa).
- Paolo: stazioni Arpae nel CSV (facoltativo, migliora le portate dove c'è una stazione sulla stessa asta).
- Fatto il 18/12/2026 (agente E): file comuni uniti (`regole.toml`, `fonti.toml`, `requirements.txt`, questa sezione) e
  comandi `python -m idro efas …` / `python -m idro riveratlas …` in `__main__.py`.

## Scouting e approfondimento (agente E, 18/12/2026)

Moduli `idro/scouting.py` (motore, § 3 del contratto), `idro/approfondisci.py` (§ 4), `idro/corpi_idrici.py` (stato
ecologico per l'ERA), `idro/amber.py` (AMBER Barrier Atlas, solo elaborazioni), `idro/canali.py` (canali di
OpenStreetMap, tipo C) e `idro/archivi.py` (archivi nel formato della fase 18). Tutto si legge con sqlite3, numpy,
shapely e pyproj (va bene nell'api); i vincoli H5–H7 e le strade H11 usano gli archivi e il codice della fase 18
(`fv_vincoli.archivio`, `fv_vincoli.registro`).

### Firme

```python
from idro import scouting, approfondisci
scouting.analizza(area: dict GeoJSON 4326, parametri: dict | None = None, archivi: Path | None = None, *,
                  dati_fv: Path | None = None, rete_elettrica: Callable[[lon, lat], dict] | None = None) -> dict
approfondisci.approfondisci(alternativa: dict, parametri: dict | None = None, archivi: Path | None = None, *,
                            dati_fv=None, rete_elettrica=None, dtm_fine=None) -> dict
scouting.regime(potenza_kw, potenza_concessione_kw, tipo) -> {derivazione, titolo, fer_x, norme}
approfondisci.scegli_turbina(salto_m, portata_m3s) -> {scelta, alternative, nota, fonte}
```

- `parametri` (tutti facoltativi): `tipo_area` (comune | cabina | fiume | bacino | poligono), `nome_area`, `cod_ac`
  (cabina), `regione`, `lettura` (norma | prudente, predefinita prudente), `L_max_m`, `H_min_m`, `H_min_A_m`,
  `P_min_kw`, `rendimento`, `giorni_progetto`, `minimo_tecnico`, `massimo_alternative`, `tipi` (lista fra A–F),
  `costo_eur_kw`, `ricavo_eur_mwh`. Chiavi sconosciute ignorate; valori fuori campo → `ValueError`.
- **Area** (decisione del 18/12/2026, «solo un comune»): un comune passa sempre; cabina, fiume, bacino e poligono al più
  `area_max_km2` (300 km², proposta da confermare); provincia e regione mai: `scouting.AreaNonAmmessa` (sottoclasse di
  `ValueError`) con il messaggio per l'utente. La **cabina primaria** usa il poligono dell'area GSE mandato dal browser
  solo per il calcolo: la risposta non lo contiene (`"area": {"tipo": "cabina", "km2", "cod_ac"}`).
- `rete_elettrica(lon, lat)` la fornisce l'api (fase 4, come `rete_vicina` di `servizio/fv_vincoli.py`):
  `{"disponibile": bool, "piu_vicina": {"nome", "codice_cp", "area_gse", "gestore", "distanza_m", "livello",
  "inversione"}, "fonti": [...]}`; senza la funzione H10 è «non disponibile».
- `dati_fv`: cartella degli archivi della fase 18 (predefinita `fv_vincoli.DATI`, `/srv/energia/dati/fv_vincoli`).

Risposta dello scouting: quella del § 3 più `area` (tipo, km², nome o `cod_ac`), `lettura`, `conteggi` per classe; ogni
alternativa ha anche `tipo_nome`, `classi` (norma e prudente), `letture` di ogni controllo, `energia_mensile_mwh`,
`presa_su_sbarramento` (tipo B), `conferma`/`confermato` (tipo A: esito di AMBER o OSM, mai coordinate AMBER),
`informativa` (tipi C, E, F senza portata), `economia` solo se l'utente ha dato costo o ricavo
(`{investimento_eur, ricavo_annuo_eur, ritorno_anni, nota: "valori inseriti dall'utente"}`: i predefiniti del ricavo li
mette la pagina dalle tariffe FER X; il motore non usa prezzi, mai dati GME). Approfondimento: l'alternativa rivalutata
più `profilo`, `curva_durata` (37 punti: naturale, disponibile, turbinata), `mesi` (12 righe: portata naturale, DE,
disponibile, energia), `turbina`, `iter`, `registro_rischi` (`{titolo, introduzione, nessuno, lettura, righe, letture}`
come l'Allegato 4 della fase 18; righe `{controllo, rischio, fonte, norma, effetto, effetto_testo, condizione, chi}`).

### Tipi di alternativa

| Tipo | Da dove | Note |
|---|---|---|
| A salto esistente | gradini del DTM (rete) e sbarramenti di `impianti.sqlite` (OSM: dighe, traverse; JRC: opere a 0 MW) | gradino **confermato** se entro 60 m c'è uno sbarramento AMBER (tipo diga, traversa, chiusa, rampa, altro) o una traversa OSM; con l'altezza AMBER il salto è quello censito (`salto_dtm_m` resta) |
| B derivazione | coppie presa–restituzione della rete (`salti.coppie` + scelta golosa) | ordinate con la portata EFAS (senza archivi: portata proporzionale all'area, solo per l'ordine) |
| C canale | salti e chiuse sui canali di OSM (`canali_osm.sqlite`) | portata ed energia «non disponibili» (dati del Consorzio di bonifica); PAS fino a 250 kW (lett. i-quater, i-ter) |
| D acquedotto | nessun dato aperto | solo una voce negli avvisi |
| E rifacimento | centrali e impianti dismessi dello strato impianti | informativi; attività libera entro +15 % di potenza |
| F mulino | mulini di OSM (`man_made=watermill`, anche dismessi) | con un salto sulla rete diventano come un tipo A |

### Controlli H1–H11 (sezioni `[scouting]`, `[regime]` di `regole.toml`)

| | Regola | Esiti |
|---|---|---|
| H1 | salto ≥ `H_min_m` (B, 5 m) o `H_min_A_m` (A, 1 m), lunghezza ≤ `L_max_m` | esclude; gradino non confermato → segnala |
| H2 | potenza ≥ `P_min_kw` (50 kW) | esclude; avvisi delle portate (bacino piccolo, aggancio incerto, RiverATLAS) → segnala; senza portata non disponibile |
| H3 | tratto già sotteso (`impianti.sottesi`), centrale entro 500 m, `impianti.esito_tratto` | esclude / condiziona; copertura < 70 % → condiziona («da verificare», decisione del 18/12/2026) |
| H4 | ERA dallo stato ecologico (`corpi_idrici.sqlite`) | elevato → esclude in tutte e due le letture; buono → condiziona; sufficiente o peggiore, HMWB, artificiale → ok; senza stato non disponibile |
| H5 | Emilia-Romagna: DGR 1793/2008 (p. 2 distanza dalle derivazioni esistenti < doppio del sotteso e < 1 km → esclude; p. 4 non vale per il tipo A; p. 5 nuova traversa → condiziona) e L.R. 5/2026 art. 15 (PTPR artt. 17 e 18 → condiziona); fuori dall'ER non disponibile | |
| H6 | Natura 2000 → condiziona (VINCA), vicino → segnala; parchi zona A → esclude sempre, zona B norma condiziona / prudente esclude, zona ignota condiziona; riserve norma condiziona / prudente esclude | |
| H7 | fascia di 150 m (art. 142 c) → solo segnala con la nota sull'autorizzazione paesaggistica; altri beni paesaggistici e culturali → condiziona; frane P3–P4 norma condiziona / prudente esclude; altre frane segnala / condiziona; alluvioni e fascia A → segnala | |
| H8 | salto esistente o presa su sbarramento noto → ok (favorisce, +10 punti); nuova opera di presa → segnala | |
| H9 | piccola/grande derivazione (3.000 kW di concessione), titolo (attività libera, PAS lett. i, i-bis, i-ter, i-quater, AU), FER X (accesso diretto fino a 1 MW) | grande → condiziona; AU → segnala |
| H10 | cabina primaria: oltre 10 km segnala; saturazione rossa condiziona, arancione segnala; inversione di flusso segnala | |
| H11 | strada più vicina (archivio completo: `strade_osm.sqlite` in idro o `er_dbtr_strade` della fase 18): oltre 500 m segnala; con le sole strade principali non disponibile | |

Classe (per lettura): un «esclude» → **non idonea**; un «condiziona», o un «non disponibile» in H2–H7 → **da
verificare**; altrimenti **idonea speditiva**. Le alternative informative (C, E, F senza portata) non sono mai idonee
speditive. Punteggio 0–100 solo per ordinare, rifatto il 19/12/2026 (prima toglieva 15 punti per ogni «condiziona» e a
Bardi dava 0 a quasi tutte): **potenza** fino a 50 punti in scala logaritmica fra P_min (0) e 5 MW, **ore equivalenti**
fino a 20 (5.000 ore = pieno), **facilità autorizzativa** fino a 30 = 30 × (1 − ostacoli / 33), con ostacoli = 3 per ogni
«condiziona», 1 per «da verificare», 0,5 per «dato non disponibile» (meno 3 se la presa è su uno sbarramento esistente);
0 se un controllo esclude. Pesi in `regole.toml` [scouting.punteggio].
Sfruttamento: potenza nota delle centrali nell'area, potenziale residuo delle alternative A, B, F non escluse, massimo
potenziale (somma), indice = nota / massimo, copertura della regione.

### Fonti trovate il 18/12/2026

- **Stato ecologico (ERA)**: lo strato dei corpi idrici fluviali PdG 2021 della Regione Emilia-Romagna già usato da
  `rete.py` **ha lo stato**: `Stato_Potenziale_Ecologico_PdG_2021` (Elevato 7, Buono 128, Sufficiente 179, Scarso 135,
  Cattivo 9, vuoto 116 su 574) e `Natura_C_I_` (Naturale, HMWB, Artificiale), CC BY 4.0,
  https://mappegis.regione.emilia-romagna.it/moka/ckan/PdG_Acque/PdG_2021/CI_fluviali_sintesi.gdb.zip.
  Campione vero in `tests/campioni/ci_er_estratto.geojson` (7 corpi idrici, geometrie semplificate).
- **Aree non idonee ER**: la DAL 51/2011 (allegato I, punto 5) elencava le aree non idonee per l'idroelettrico (PTPR artt.
  25, 10, 20, 9 c. 5, 21, beni dell'art. 136, aree percorse dal fuoco, zone A dei parchi, riserve) e le condizioni (DGR
  1793/2008, PTPR artt. 17 e 18, VINCA) – testo: https://territorio.regione.emilia-romagna.it/paesaggio/risorse/studi-analisi-e-approfondimenti-tematici/fonte-rinnovabile/DEL_2011_51_v1.pdf/@@download/file.
  **Però** la L.R. Emilia-Romagna 29/05/2026 n. 5 (BURERT n. 135 del 29/05/2026) all'art. 21 dice che la DAL 51/2011 non
  si applica più dall'entrata in vigore del D.L. 175/2025, e all'art. 15 ripete solo le condizioni (derivazioni
  regionali, PTPR artt. 17 e 18): https://bur.regione.emilia-romagna.it/area-bollettini/n-135-del-29-05-2026-parte-prima/bollettino_view/++widget++form.widgets.pdf_firmato/@@download.
  Quindi H5 applica la L.R. 5/2026 e la DGR 1793/2008; le aree della DAL 51 restano in `regole.toml`
  (`[scouting.er.dal51]`, `attiva = false`) come avviso; zone A dei parchi e riserve sono comunque in H6. Nessuno
  strato cartografico regionale delle aree non idonee per l'idroelettrico: si usano gli archivi della fase 18
  (`er_tutele_ptpr` con l'articolo del PTPR, parchi, Natura 2000). **DGR 1793/2008**: testo letto nella copia del GSE
  (https://gse.it/normativa_site/GSE%20Documenti%20normativa/EMILIA_ROMAGNA_DGR_n1793__03_11_2008_idroelettrico.PDF).
- **AMBER**: la pagina https://amber.international/european-barrier-atlas/ non si è potuta aprire dal workspace; l'EEA lo
  cita come «copyright-protected» (https://www.eea.europa.eu/en/analysis/maps-and-charts/man-made-river-barriers-in).
  Campi presi dal servizio EEA «amber_data» (`guid`, `db_name`, `label_atla`, `country`, `h_class`, `height`, `type`,
  `cc`) e dalla copia dell'IGB (https://geo.igb-berlin.de/layers/geonode:amber_atlas_snapped); il lettore ha le liste di
  nomi candidati in `[amber.colonne]`: **da controllare sul file vero**.
- **Turbine**: ESHA 2004, tab. 6.1 per i salti; portate indicative (`[[turbina]]` di `regole.toml`).

### File da scaricare a mano e comandi (sull'host)

```bash
cd ~/energia/fase19-idroelettrico
# corpi idrici con lo stato (stesso file scaricato per la rete)
.venv/bin/python -m idro corpi-idrici --sorgente /srv/lavoro/idro_tmp/fonti/ci_er/CI_fluviali_sintesi.gdb > /srv/lavoro/idro_tmp/corpi_idrici.json
# AMBER: scaricare a mano il file dell'Atlas dalla pagina https://amber.international/european-barrier-atlas/ (o dal sito
# della Blue Rivers Foundation che lo gestisce) in /srv/lavoro/idro_tmp/fonti/amber/ e poi (MAI nel repository):
.venv/bin/python -m idro amber --sorgente /srv/lavoro/idro_tmp/fonti/amber/<file scaricato> > /srv/lavoro/idro_tmp/amber.json
# se si ferma con «coordinate non trovate fra le colonne …»: aggiungere i nomi in [amber.colonne] di idro/regole.toml
# canali (tipo C): Overpass per l'Emilia-Romagna a tasselli di 0,5°, poi l'archivio
.venv/bin/python -m idro canali-osm --uscita /srv/lavoro/idro_tmp/fonti/canali_osm.json > /srv/lavoro/idro_tmp/canali_osm.log 2>&1
.venv/bin/python -m idro canali --osm /srv/lavoro/idro_tmp/fonti/canali_osm.json > /srv/lavoro/idro_tmp/canali.json
# prova dello scouting su un poligono (GeoJSON 4326) e dell'approfondimento della prima alternativa
.venv/bin/python -m idro scouting --area /tmp/area.geojson --tipo-area comune --regione Emilia-Romagna > /tmp/scouting.json
python3 -c "import json; json.dump(json.load(open('/tmp/scouting.json'))['alternative'][0], open('/tmp/alt.json','w'))"
.venv/bin/python -m idro approfondisci --alternativa /tmp/alt.json --regione Emilia-Romagna --dtm-fine pst > /tmp/approfondisci.json
```

Archivi in `/srv/energia/dati/idro/`: `corpi_idrici.sqlite` (CC BY 4.0, mostrabile), `amber.sqlite` (`mostrabile =
false`, solo elaborazioni), `canali_osm.sqlite` (ODbL). Tempi: secondi per corpi idrici e AMBER; Overpass ~2–10 minuti.

### Prove

`tests/test_scouting.py`, 21 prove (78 in tutta la fase, passate il 18/12/2026, anche con `IDRO_SENZA_C=1`): archivi
sintetici costruiti nella prova (rete del DTM sintetico dell'agente B con due affluenti e il gradino di 4 m, cella EFAS,
centrale nel formato JRC con il suo tratto sotteso, corpi idrici nel formato regionale con l'affluente nord «Elevato»,
AMBER con una traversa di 3,2 m vicino al gradino, parco in zona A e in zona B, fascia fluviale, PTPR art. 18) e
campioni veri (`ci_er_estratto.geojson`, `overpass_canali_bologna.json`: canali di Bologna del 18/12/2026). Provati:
formato della risposta, gradino confermato da AMBER con l'esito «traversa censita, 3,2 m, fonte AMBER» e **nessuna
coordinata né id AMBER** nella risposta, idonea speditiva nelle due letture, tratto sotteso escluso, ERA elevato non
idonea nelle due letture, parco zona A escluso e zona B diverso fra norma e prudente, regole ER (DGR 1793, PTPR art. 18,
DE del PTA), fuori ER DE al 20 % e H5 non disponibile, archivi assenti, area massima (poligono, provincia, comune,
cabina con il solo COD_AC), parametri, regime nei casi soglia (100/100,1 kW, 250/251 kW su canale, i-bis 600 kW, i-ter,
3.000 kW, FER X 1 MW), classe, economia solo con i valori dell'utente, tipi E e C (campione vero dei canali),
lettori di corpi idrici, AMBER e canali, approfondimento (profilo, curva di durata, 12 mesi, turbina, iter, registro dei
rischi), profilo con un DTM migliore, scelta della turbina, comandi.

### Cosa resta da fare

- Sul server: costruire `corpi_idrici.sqlite`, `amber.sqlite` (dopo aver scaricato l'Atlas a mano) e `canali_osm.sqlite`
  con i comandi sopra; controllare le colonne vere di AMBER.
- Api (fase 4, `servizio/idro.py`): rotte del § 5 con `rete_elettrica` dalla tabella di raccordo e dalla saturazione
  (come `rete_vicina`), limite di 10 analisi all'ora per IP e Turnstile, `AreaNonAmmessa` → errore 400 con il
  messaggio, poligono della cabina mai salvato.
- Paolo: confermare `area_max_km2` = 300, la lettura della L.R. 5/2026 al posto della DAL 51/2011, le soglie di H10
  (10 km) e H11 (500 m); M, Z, A, T dalla DGR 2067/2015; soglie della verifica di VIA per l'idroelettrico.
- Archivio completo delle strade (OSM `highway`) per H11 fuori dal DBTR: oggi H11 è «non disponibile».

## Rotte, pagina e relazione (agente F, 18/12/2026)

- Rotte in `fase4-server/servizio/idro.py` (README della fase 4, § «Opportunità idroelettriche»), relazione in
  `fase4-server/servizio/idro_relazione.py`, ricavo FER X in `fase4-server/servizio/idro_fer_x.toml`; pagina
  `fase5-sito/sito/idro.html` + `idro.js`. Il pacchetto `idro` si copia nell'immagine dell'api (`COPY
  fase19-idroelettrico/idro /app/idro`).
- L'api passa al motore `parametri` con `tipo_area`, `nome_area`, `cod_ac`, `regione` (comune) e, solo se l'utente li
  inserisce, `costo_eur_kw`/`ricavo_eur_mwh`; `dati_fv` = cartella della fase 18; `rete_elettrica` nella forma di
  `rete_vicina`. L'economia della risposta la ricalcola l'api per alternativa (ricavo FER X per classe di potenza dove c'è un
  valore verificabile), con anche i nomi del motore (`ricavo_annuo_eur`, `ritorno_anni`, `nota`).
- Tariffe FER X trovate il 18/12/2026: idroelettrico oltre 1 MW prezzo di esercizio 90 €/MWh (superiore 105, inferiore 80;
  DM 18/06/2026, Allegato 1); fino a 1 MW prezzi di ARERA non ancora pubblicati → nessun predefinito.
- Sul server: nessun passo in più oltre alla ricostruzione dell'immagine dell'api (`IDRO_ORA`, `CARTELLA_IDRO` facoltativi
  nel `.env`).
