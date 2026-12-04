# Fase 18, tappa 1 – archivi aperti della «Valutazione vincoli per fotovoltaico a terra» sul server

Ramo `claude/fv18-tappa-t1` (01/12/2026). Che cosa c'è e come è stato provato: `fase18-fv-vincoli/README.md`, sezione
«Tappa 1», e `fase18-fv-vincoli/ricerche/T1_prove_dati_veri.md` (prove su dati veri di Murgia e Rimini, pesi e tempi
misurati).

Questa procedura **costruisce sul server gli archivi del nucleo aperto** della tappa 1 in `/srv/energia/dati/fv_vincoli`:
infrastrutture e linee AT da OpenStreetMap, impianti FV esistenti (OpenStreetMap e TZ-SAM, in due archivi), frane PAI
dell'ISPRA, Natura 2000 e aree protette dell'EEA, carte ISPRA di uso del suolo. Particelle (WFS dell'Agenzia delle
Entrate), pendenza (DTM del server) e producibilità (PVGIS) non hanno archivi: si leggono al momento.

**Quando**: dopo i passi **AI1–AI37** delle altezze (piano altezze in Italia): quei passi usano lo stesso spazio
temporaneo di `/srv/lavoro` e la stessa banda. Non serve fermare il sito: l'api legge gli archivi a ogni richiesta e
finché un archivio manca dice «archivio non ancora preparato sul server».

**Spazio**: ~1,4 GB in `/srv/energia/dati/fv_vincoli` alla fine; al più ~3,5 GB temporanei in `/srv/lavoro/fv_vincoli_tmp`
(uno scarico alla volta), cancellati passo per passo. **Tempo**: ~1–1,5 ore, quasi tutte d'attesa (le frane ~20–40 minuti
con lo scarico).

Ogni passo dice **dove** si fa e **che cosa deve comparire**. I comandi lunghi vanno dentro `tmux` (se la connessione cade
il lavoro continua: per rientrare `tmux attach -t fv18`).

---

**V1 – Server**: controlla che la release con la tappa 1 sia installata (lo script di aggiornamento copia anche
`fase18-fv-vincoli`):

```bash
cat ~/.eugenio_versione
ls ~/energia/fase18-fv-vincoli/fv_vincoli/strati_infrastrutture.py ~/energia/fase18-fv-vincoli/ricerche/T1_prove_dati_veri.md
```

Devono comparire la release annunciata da Claude e i due file (nessun «No such file»).

**V2 – Server**: spazio libero (servono almeno **3 GB** su `/` e **4 GB** su `/srv/lavoro`):

```bash
df -h / /srv/lavoro
```

**V3 – Server**: cartelle dei dati e dei temporanei, dell'utente 1000 (quello dei container):

```bash
sudo mkdir -p /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp && sudo chown 1000:1000 /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
```

**V4 – Server**: venv della fase 18 (5–10 minuti sul processore ARM; se `venv` manca: `sudo apt install -y python3-venv`):

```bash
cd ~/energia/fase18-fv-vincoli && python3 -m venv .venv && .venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r requirements.txt
.venv/bin/python -c "import osmium, rasterio, pyogrio, shapely, fastapi, fpdf; print('venv pronto')"
```

Deve comparire `venv pronto`. Se pip si ferma su `osmium` o `rasterio` (ruote ARM mancanti), copia il messaggio a Claude.

**V5 – Server**: apri una sessione `tmux` e imposta le cartelle (da rifare se riapri la sessione):

```bash
tmux new -s fv18
cd ~/energia/fase18-fv-vincoli
export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati
.venv/bin/python -m fv_vincoli info | grep -c '"archivio": true'
```

Deve comparire `0` (o il numero di archivi già preparati, se rifai la procedura).

**V6 – Server**: scarica l'estratto OpenStreetMap dell'Italia (Geofabrik, ripiego openstreetmap.fr; ~2–2,6 GB, 5–15
minuti) e il rilascio Q1 2024 di TZ-SAM da Zenodo (33 MB):

```bash
.venv/bin/python -m fv_vincoli.impianti_fv scarica --cartella $FV_VINCOLI_TMP --tzsam-zenodo
```

Alla fine un JSON con `"osm": "/srv/lavoro/fv_vincoli_tmp/italy-latest.osm.pbf"` e `"tzsam": "…/2024Q1_final_analysis_polygons.gpkg"`.

**V7 – Server**: archivi delle infrastrutture (autostrade, strade principali, ferrovie, zone industriali, stabilimenti,
aeroporti, discariche, servizio idrico, stazioni elettriche, **linee AT** e, dal 04/12/2026, **linee MT**; ~6 minuti, fino a 3–4 GB di memoria):

```bash
.venv/bin/python -m fv_vincoli.strati_infrastrutture costruisci --pbf $FV_VINCOLI_TMP/italy-latest.osm.pbf --dest $FV_VINCOLI_DATI
```

Alla fine un JSON con undici numeri (dal 04/12/2026 anche `linee_elettriche_mt`) (in Puglia, Basilicata, Emilia-Romagna e Marche erano: ferrovie 17.955, zone
industriali 10.683, autostrade 6.034, linee AT 6.874, stazioni 735; per l'Italia aspettati numeri ~4–6 volte più
grandi). In `$FV_VINCOLI_DATI` undici file `.sqlite` (~110 MB in tutto) e `LEGGIMI_ODbL_infrastrutture.txt`.

**V8 – Server**: archivio degli impianti FV esistenti da OpenStreetMap (~15 minuti):

```bash
.venv/bin/python -m fv_vincoli.impianti_fv costruisci --osm $FV_VINCOLI_TMP/italy-latest.osm.pbf --uscita $FV_VINCOLI_DATI/impianti_fv_osm.sqlite
```

Alla fine una riga `impianti_fv_osm: {… 'impianti': …, 'ha': …, 'mwp': …}` (nelle quattro regioni di prova 3.396
impianti, 8.639 ha, 4.323 MWp stimati); file di ~8 MB.

**V9 – Server**: archivio TZ-SAM (CC BY-NC 4.0, separato da OSM; 5 secondi):

```bash
.venv/bin/python -m fv_vincoli.impianti_fv costruisci-tzsam --tzsam $FV_VINCOLI_TMP/2024Q1_final_analysis_polygons.gpkg --edizione "Q1 2024" --uscita $FV_VINCOLI_DATI/impianti_fv_tzsam.sqlite
```

Deve comparire `'impianti': 4549, 'fuori_italia': 381` (file di 3,3 MB).

**V10 – Server**: cancella l'estratto OSM e il file di TZ-SAM:

```bash
rm -f $FV_VINCOLI_TMP/italy-latest.osm.pbf $FV_VINCOLI_TMP/2024Q1_final_analysis_polygons.gpkg && du -sh $FV_VINCOLI_TMP
```

Deve comparire pochi kB.

**V11 – Server**: frane PAI dell'ISPRA (mosaicatura 2024, CC BY 4.0): scarica lo zip di 789 MB, lo estrae (875 MB),
costruisce i cinque archivi per classe e cancella i temporanei. **~20–40 minuti** con lo scarico (misurato nel workspace il
02/12/2026: costruzione dei cinque archivi di tutta Italia in 7–7,5 minuti, P4 in 1,5 minuti; sul processore ARM del
server prevedere 2–3 volte tanto); memoria ~1,1 GB al massimo:

```bash
.venv/bin/python -m fv_vincoli.strati_rischi scarica --solo frane --dest $FV_VINCOLI_DATI
```

Sono normali molte righe `RuntimeWarning: organizePolygons() received a polygon with more than 100 parts`. Alla fine
`{"frane": {"frane_pai_p4": …, "frane_pai_p3": …, "frane_pai_p2": …, "frane_pai_p1": …, "frane_pai_aa": …}}` (ordine di
grandezza degli elementi: P4 149.106, P3 269.088, P2 388.972, P1 225.372, AA 33.769; sono un po' più dei poligoni della
mosaicatura, P4 148.294, P3 267.808, P2 387.312, P1 223.582, AA 33.088, perché i poligoni grandi si spezzano); nel
registro a schermo la riga `frane PAI: elementi per classe {'P4': 148294, 'P3': 267808, 'P2': 387312,
'P1': 223582, 'AA': 33088}` deve dare **esattamente** questi numeri (la versione di prima del 01/12 ne leggeva copie e ne
perdeva: se i numeri sono diversi, copia la riga a Claude). In `$FV_VINCOLI_DATI` cinque file `frane_pai_*.sqlite`,
~1,16 GB in tutto (P4 157 MB, P3 330, P2 357, P1 268, AA 49). Se compare `errore`, copia la riga a Claude.

**V12 – Server**: Natura 2000 e aree protette dall'EEA (CC BY 4.0). Dal workspace di Claude l'EEA non risponde: è la
**prima prova vera**, tempi non misurati (grezzo ~1–2 GB):

```bash
.venv/bin/python -m fv_vincoli.strati_ambiente scarica --gruppo ambiente --strati natura2000 aree_protette
.venv/bin/python -m fv_vincoli.strati_ambiente costruisci --gruppo ambiente --strati natura2000 aree_protette --dest $FV_VINCOLI_DATI --pulisci
```

Alla fine `natura2000.sqlite` (~60–100 MB) e `aree_protette.sqlite` (~40 MB) in `$FV_VINCOLI_DATI`. Se nel JSON
compare un errore o la parola `ripiego` (fonte del MASE, licenza chiusa: l'archivio è solo per le elaborazioni), copia
l'uscita a Claude.

**V13 – Server**: carte ISPRA dell'uso e del consumo di suolo (la carta d'uso è quella già scaricata dalla fase 16 in
`/srv/energia/dati/suolo/carte`; quella del consumo si cerca nel groupware ISPRA, che dal 04/12/2026 risponde 404 su tutta l'area: per ora il
`"consumo"` darà errore e lo strato `suolo_consumato` resterà «non disponibile», come previsto più sotto):

```bash
.venv/bin/python -m fv_vincoli.strati_suolo scarica --dest $FV_VINCOLI_DATI
```

Deve comparire `"uso": {"file": "Uso_del_suolo_2023.tif", …}` e in `$FV_VINCOLI_DATI` `uso_suolo_ispra.tif` con la sua
scheda `.json` (~0,6 GB). Se `"consumo"` dà errore (nome del file cambiato nel groupware) va bene lo stesso: il suolo
consumato e le cave restano «non disponibili»; copia la riga a Claude.

**V14 – Server**: proprietario e pulizia dei temporanei:

```bash
sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli && rm -rf /srv/lavoro/fv_vincoli_tmp/* && du -sh /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp && df -h /
```

Deve comparire ~1,4–2 GB per `fv_vincoli` e pochi kB per i temporanei.

## Controlli finali

**V15 – Server**: elenco degli archivi pronti:

```bash
cd ~/energia/fase18-fv-vincoli && .venv/bin/python -m fv_vincoli info --dati /srv/energia/dati/fv_vincoli | python3 -c "import json,sys; d=json.load(sys.stdin); print(sorted(s['id'] for s in d['strati'] if s['archivio']))"
```

Devono esserci almeno: `aeroporti`, `autostrade`, `aree_protette`, `discariche`, `ferrovie`, `frane_pai_aa`,
`frane_pai_p1`, `frane_pai_p2`, `frane_pai_p3`, `frane_pai_p4`, `impianti_fv_osm`, `impianti_fv_tzsam`,
`linee_elettriche_at`, `linee_elettriche_mt`, `natura2000`, `servizio_idrico`, `stabilimenti`, `stazioni_elettriche`, `strade_principali`,
`zone_industriali` (le carte raster dell'uso del suolo sono `.tif` e non compaiono qui).

**V16 – Server**: due analisi di prova sulle particelle già controllate nel workspace (20–40 s ciascuna):

```bash
cd ~/energia/fase18-fv-vincoli && export DATI=/srv/energia/dati
.venv/bin/python -m fv_vincoli analizza --punto 12.475407,44.079422 --wfs --potenza 800 --cer --uscita /tmp/fv_r2.json --pdf /tmp/fv_r2.pdf
python3 -c "import json; d=json.load(open('/tmp/fv_r2.json')); print(d['particelle'][0]['riferimento'], round(d['superficie_m2']), d['giudizio'], d['idoneita']['classe'], d['riga_di_comando'])"
.venv/bin/python -m fv_vincoli analizza --punto 16.45426,40.82383 --wfs --potenza 800 --cer --uscita /tmp/fv_m2.json
python3 -c "import json; d=json.load(open('/tmp/fv_m2.json')); print([(e['strato'], e['esito']) for e in d['esiti'] if e['strato'] in ('natura2000','zone_industriali')], d['idoneita']['classe'])"
```

Primo comando: `H294_004200.701 54880 da verificare …` (Rimini, a 30 m dall'A14) con `'moduli_server': True` e
`'pdf': '/tmp/fv_r2.pdf'`. Secondo comando (Gravina in Puglia, accanto alla zona P.I.P.): `('natura2000',
'interferenza')`, `('zone_industriali', 'vicino')` e classe **`non_idonea`** (la particella è nella ZSC/ZPS IT9120007
«Murgia Alta»: nel workspace non si poteva vedere). Se la classe non è `non_idonea`, copia l'uscita a Claude.

**V17 – Browser** (solo se la pagina della fase 18 è già pubblicata): apri
`https://eugenio.statocritico.it/api/fv-vincoli/info`: gli strati dell'elenco di V15 devono avere `"archivio": true`.

**V18 – Server**: chiudi `tmux` con `exit` e cancella le prove: `rm -f /tmp/fv_r2.json /tmp/fv_r2.pdf /tmp/fv_m2.json`.

## Aggiornamenti successivi

OSM (V6–V8, V10) una volta al mese; TZ-SAM a ogni rilascio pubblico (V9 con il nuovo GeoPackage e l'edizione); frane PAI
alla nuova mosaicatura ISPRA (V11); EEA una volta l'anno (V12). Ogni comando riscrive l'archivio in un file temporaneo e
lo sostituisce solo alla fine: il sito continua a rispondere durante l'aggiornamento.
