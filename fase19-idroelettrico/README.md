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
