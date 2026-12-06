# Aggiornamento del 04/12/2026 – Vincoli FV a terra, fonti per zona (ENTSO-E), CTI, falso allarme ISTAT

Release **`v2026.12.04`**, sito **`?v=20261204a`**, ramo `claude/2026-11-30-fv-vincoli`, pull request **#30**.

Contenuto (dettagli nei README delle fasi 4, 5, 15 e 18):
- **Fase 18 – Valutazione vincoli per fotovoltaico a terra** (pagina nuova, sperimentale): codice, rotte `/api/fv-vincoli`,
  relazione PDF; decisioni del 02/12 (D1–D19) e del 04/12 (alluvioni «condiziona» in tutte e due le letture, misure di
  salvaguardia del PGRA III ciclo, linee MT, punto di consumo della CER). Gli archivi si costruiscono sul server con la
  **parte B** (lunga: ore, spezzabile in più giorni; la pagina funziona già e dice «archivio non ancora preparato» per
  quelli che mancano).
- **Carichi elettrici nazionali**: fonti per zona di mercato dalla ENTSO-E (token nel `.env`, passo P4).
- **Anni tipo CTI**: attribuzione obbligatoria (risposta del CTI del 04/12).
- **Falso allarme dei comuni ISTAT**: il worker rimette da solo i testi «None» e «NA»; **non** rilanciare `comuni` né
  `territorio-blocca`.
- Pagina CER: Natura 2000 della Regione di nuovo letto (strato rinominato).

Le sette procedure della fase 18 scritte nei giorni scorsi sono riunite qui nella parte B (prima erano i file
`AGGIORNAMENTO_FV18_*.md`), con i percorsi uniformati: repository in `~/energia`, venv della fase 18 in
`~/energia/fase18-fv-vincoli/.venv` (passo V4), comandi come utente `ubuntu` e proprietario `1000` sistemato alla fine (V14,
R6 e passo B-fine).

## Parte A – Pubblicazione e installazione

- **P1** – [Browser] Merge della pull request #30: https://github.com/StatoCritico/eugenio/pull/30
- **P2** – [Browser] Release `v2026.12.04` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.04&target=main&title=v2026.12.04%20%E2%80%93%20Valutazione%20vincoli%20per%20il%20fotovoltaico%20a%20terra%2C%20fonti%20per%20zona%20nei%20carichi%20elettrici&body=%2A%2AValutazione%20vincoli%20per%20il%20fotovoltaico%20a%20terra%2C%20fonti%20per%20zona%20nei%20carichi%20elettrici%2A%2A%20%2804%2F12%2F2026%2C%20versione%2020261204a%29%0A%0ANuovo%0A-%20Fotovoltaico%20%E2%80%BA%20Valutazione%20vincoli%20per%20fotovoltaico%20a%20terra%20%28sperimentale%29%3A%20dato%20un%20terreno%20%28dati%20catastali%20o%20mappa%29%20e%20la%20potenza%2C%20controllo%20di%20paesaggio%2C%20ambiente%2C%20pericolosit%C3%A0%2C%20aree%20idonee%20e%20impianti%20vicini%2C%20con%20relazione%20di%20fattibilit%C3%A0%20in%20PDF%2C%20due%20letture%20%28%C2%ABnorma%C2%BB%20e%20%C2%ABprudente%C2%BB%29%20e%20giudizio%20sintetico.%0A-%20Con%20la%20casella%20CER%2C%20l%27indirizzo%20dell%27utenza%20che%20condivide%20l%27energia%3A%20stessa%20area%20convenzionale%20del%20GSE%20%28stessa%20cabina%20primaria%29%20s%C3%AC%20o%20no.%0A%0AMigliorato%0A-%20Statistiche%20%E2%80%BA%20Carichi%20elettrici%20nazionali%3A%20con%20una%20zona%20di%20mercato%20scelta%2C%20fonti%20ed%20energia%20rinnovabile%20della%20zona%20%28ENTSO-E%20Transparency%20Platform%2C%20dati%20di%20Terna%29.%0A-%20Clima%20e%20meteo%20%E2%80%BA%20Legge%2010%3A%20indicatori%20degli%20anni%20tipo%20CTI%20con%20il%20permesso%20del%20CTI%20e%20l%27attribuzione%20obbligatoria.%0A-%20Fotovoltaico%20%E2%80%BA%20CER%20%E2%80%93%20Sviluppo%20impianti%20FV%3A%20di%20nuovo%20letti%20i%20siti%20Rete%20Natura%202000%20della%20Regione%20Emilia-Romagna.%0A%0APagine%3A%20https%3A%2F%2Feugenio.statocritico.it%2Ffv-vincoli.html%20%C2%B7%20https%3A%2F%2Feugenio.statocritico.it%2Fcarichi.html%0A%0ADopo%20l%27installazione%3A%20passi%20P3%E2%80%93P8%20e%20parte%20B%20di%20AGGIORNAMENTO_2026-12-04.md.
- **P3** – [Server] aggiorna il codice (ricostruisce l'api e il worker; copia anche le fasi 15 e 18):

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  Ultima riga: `v2026.12.04`.
- **P4** – [Server] token ENTSO-E nel `.env` (**non** incollarlo in chat). Apri il file, aggiungi la riga in fondo con il
  tuo token al posto di `…`, salva:

  ```bash
  nano ~/energia/fase4-server/.env
  ```

  Riga da aggiungere: `ENTSOE_TOKEN=…`. Poi permessi e riavvio del worker:

  ```bash
  chmod 600 ~/energia/fase4-server/.env && cd ~/energia/fase4-server && docker compose up -d worker
  ```

- **P5** – [Server] primo scarico ENTSO-E subito, invece di aspettare il lavoro delle 6:30 (3–6 minuti; al più 350
  richieste, il resto il giorno dopo):

  ```bash
  cd ~/energia/fase4-server && docker compose exec worker python -c "from servizio import worker as W; import json; e=W.entsoe(); print(json.dumps({k: v for k, v in e.items() if k != 'scaricati'}))" && docker compose exec worker python -c "from servizio import worker as W; print(W.carichi())" | tail -c 300
  ```

  Deve comparire `"richieste": 350, ...` (o meno) e niente `errore`; se compare `token ENTSO-E rifiutato (401)`, il token
  nel `.env` è sbagliato. Se il primo comando dice `"interrotto": true`, il resto arriva nei giorni seguenti da solo.
- **P6** – [Browser] https://eugenio.statocritico.it/carichi.html?zona=SICI (Ctrl+F5): i due grafici delle fonti hanno
  il titolo «– Sicilia» e la nota gialla «manca la produzione per fonte della ENTSO-E» non c'è (per i mesi già scaricati).
- **P7** – [Browser] https://eugenio.statocritico.it/legge10.html: sotto gli indicatori CTI il riquadro «Attribuzione
  obbligatoria». https://eugenio.statocritico.it/fv-cer.html: nessun avviso sulle aree non idonee.
- **P8** – [Browser] https://eugenio.statocritico.it/fv-vincoli.html: la pagina si apre (avviso sperimentale); prima
  della parte B le analisi dicono che molti archivi non sono ancora preparati. Poi la **parte B**.

Il falso allarme ISTAT non chiede passi: dopo la pubblicazione, il 2/1/2027 nessuna email; facoltativo
`docker compose exec worker python -m servizio.worker territorio` (nel registro «territorio: 93 testi persi rimessi»).

## Parte B – Archivi della Valutazione vincoli per fotovoltaico a terra (server)

Ordine: B1 tappa 1 (nucleo nazionale), B2 tappa 2 (paesaggio, alluvioni, IFFI), B3 Emilia-Romagna, B4 Puglia,
Basilicata, Umbria, B5 iter e concorrenza, B6 UCP del PPTR, B7 decisioni del 02/12. I passi «codice aggiornato» delle
procedure (U0, D0 e simili) sono già fatti con P3: saltarli. Ogni gruppo si può fare un giorno diverso.

**Proprietario delle cartelle (corretto il 05/12/2026)**: i comandi della parte B girano come `ubuntu`. **All'inizio di
ogni gruppo** (e se un comando si ferma con «Permission denied») dare le cartelle a `ubuntu`:

```bash
sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
```

I `chown 1000:1000` alla fine dei gruppi (V14, W12, R6, C6, U3, D2) restano: servono all'api; il gruppo dopo ridà le
cartelle a `ubuntu` con questo comando. L'ultimo è B-fine.

---

### B1 – Tappa 1: nucleo nazionale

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

**V3 – Server**: cartelle dei dati e dei temporanei, dell'utente `ubuntu` per tutta la parte B (i comandi girano come
`ubuntu`; il proprietario 1000 dei container si rimette alla fine, V14 e B-fine). Corretto il 05/12/2026: con `1000:1000`
lo scarico di V6 si fermava con «Permission denied».

```bash
sudo mkdir -p /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp && sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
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

#### Controlli finali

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

#### Aggiornamenti successivi

OSM (V6–V8, V10) una volta al mese; TZ-SAM a ogni rilascio pubblico (V9 con il nuovo GeoPackage e l'edizione); frane PAI
alla nuova mosaicatura ISPRA (V11); EEA una volta l'anno (V12). Ogni comando riscrive l'archivio in un file temporaneo e
lo sostituisce solo alla fine: il sito continua a rispondere durante l'aggiornamento.

---

### B2 – Tappa 2: paesaggio e beni culturali, alluvioni, IFFI

Ramo `claude/fv18-tappa-t2` (da `claude/2026-11-30-fv-vincoli`, commit `e07333c`). Pagina sperimentale
**Fotovoltaico › Valutazione vincoli per fotovoltaico a terra**.

#### Che cosa cambia

1. **Nomi degli strati del SITAP e del Geoportale nazionale**: dal workspace il SITAP (`sitap.cultura.gov.it`), l'EEA
   (`sdi.eea.europa.eu`) e `cultura.gov.it` chiudono la connessione (riprovato il 01/12 con pause di 25 s e intestazioni da
   browser: sempre chiusa), il Geoportale del MASE risponde «Access Denied» (Akamai: blocco esplicito, non aggirato).
   Più tardi il SITAP ha risposto: nomi verificati (tutti giusti) e archivi di prova di Murgia e Rimini costruiti nel
   workspace (fuori dal repository); EEA e MASE restano da fare dal server. Nuovo comando **`verifica`**: legge i GetCapabilities, dice quali nomi
   mancano e propone il più simile; le correzioni sicure finiscono in `/srv/lavoro/fv_vincoli_tmp/correzioni_nomi.json`
   e `scarica`/`costruisci` le applicano da sole, senza cambiare il codice. Nuova opzione **`--zona murgia|rimini`**
   (riquadri di ~20 km attorno a 40,80 N 16,45 E e a Rimini) per gli archivi di prova ritagliati.
2. **«Solo elaborazioni»**: gli strati con `mostrabile = false` (SITAP, Vincoli in Rete, IBA, Ramsar, ripieghi chiusi) non
   lasciano nessuna geometria in analisi, rotte e PDF: un controllo finale (`fv_vincoli.avvisi.solo_elaborazioni`, nel
   pacchetto e nella rotta) toglie ogni geometria che stia fuori dal terreno o sotto una chiave non prevista; la parte
   esclusa entra solo nel retino unico (dentro il terreno). Prove su tutta la catena.
3. **Licenza CC BY-SA 4.0**: se l'analisi usa gli esiti di strati CC BY-SA (alluvioni ISPRA, IFFI) la relazione PDF (anche
   i testi di licenza e il piè di pagina, come i file con i dati pluviometrici del DPC), il CSV dei numeri e la pagina
   dichiarano CC BY-SA 4.0. Il GeoJSON dell'area utile resta CC BY 4.0. I numeri del cumulo con TZ-SAM restano dichiarati
   CC BY-NC 4.0 a parte.
4. **Nota «cartografia ricognitiva, non certificativa»** per paesaggio e beni culturali, con i collegamenti al
   visualizzatore del MiC (SITAP, Vincoli in Rete) e al geoportale regionale (Emilia-Romagna, Puglia, Basilicata; le
   altre Regioni con il rimando generico); usi civici: «da chiedere al Comune» dove il dato manca o è solo puntuale.

#### Procedura sul server

Ogni passo: dove si fa, che cosa scrivere, che cosa deve comparire. Il repository sul server è `~/energia`; gli archivi
in `/srv/energia/dati/fv_vincoli/` (utente 1000), i temporanei in `/srv/lavoro/fv_vincoli_tmp/`.

- **W1** – [Browser] Merge della pull request della fase 18 (la tappa 2 entra con le altre).
- **W2** – [Server] `~/energia/fase4-server/aggiorna_da_github.sh --forza` e poi `cat ~/.eugenio_versione`: deve dire la
  versione della release nuova.
- **W3** – [Server] venv della fase 18, se non c'è già:
  `cd ~/energia/fase18-fv-vincoli && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
  → finisce con «Successfully installed …» (o niente da installare).
- **W4** – [Server] cartelle: `sudo mkdir -p /srv/lavoro/fv_vincoli_tmp /srv/energia/dati/fv_vincoli && sudo chown -R ubuntu:ubuntu /srv/lavoro/fv_vincoli_tmp /srv/energia/dati/fv_vincoli`
  → nessun messaggio.
- **W5** – [Server] il server raggiunge il SITAP? `curl -s -o /dev/null -w "%{http_code}\n" "https://sitap.cultura.gov.it/geoserver/wfs?service=WFS&request=GetCapabilities"`
  → `200`. Lo stesso con `"http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/IBA.map&service=WFS&request=GetCapabilities"`
  → `200` (se dà `403`, il MASE blocca anche il server: IBA e Ramsar restano «non disponibili», vai avanti).
- **W6** – [Server] verifica dei nomi:
  `cd ~/energia/fase18-fv-vincoli && .venv/bin/python -m fv_vincoli.strati_ambiente verifica --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali`
  → un JSON con `servizi` (numero di strati letti per servizio), `ok`, `corretti`, `da_decidere`, `errori`.
  (Dal workspace, il 01/12 nel pomeriggio, il SITAP ha risposto: 271 strati, **tutti i 121 nomi giusti**; il controllo
  serve per gli aggiornamenti futuri e per IBA e Ramsar del MASE, che dal workspace davano errore sul GetFeature.)
  **Mandami l'uscita intera**: se `da_decidere` non è vuoto scelgo io il nome giusto e ti do la riga da aggiungere a
  `/srv/lavoro/fv_vincoli_tmp/correzioni_nomi.json`.
- **W7** – [Server] prova ritagliata sulla Murgia (archivi in una cartella di prova, **non** in quella dell'api: un archivio
  ritagliato direbbe «nessun vincolo» fuori dal riquadro):
  `.venv/bin/python -m fv_vincoli.strati_ambiente scarica --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --zona murgia`
  → JSON con `fonti` (elementi per fonte) ed eventuali `errori`; poi
  `.venv/bin/python -m fv_vincoli.strati_ambiente costruisci --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --zona murgia --dest /srv/lavoro/fv_vincoli_tmp/prova_murgia`
  → per ogni strato `elementi` e `mb` (atteso: `paesaggio_136`, `paesaggio_142_acque`, `beni_culturali_*` con elementi).
- **W8** – [Server] analisi di prova sulla Murgia con quegli archivi:
  `printf '{"type":"Polygon","coordinates":[[[16.45,40.80],[16.456,40.80],[16.456,40.804],[16.45,40.804],[16.45,40.80]]]}' > /srv/lavoro/fv_vincoli_tmp/murgia.geojson && .venv/bin/python -m fv_vincoli analizza --geojson /srv/lavoro/fv_vincoli_tmp/murgia.geojson --potenza 900 --dati /srv/lavoro/fv_vincoli_tmp/prova_murgia --regione Puglia | grep -E '"giudizio"|"relazione"|non certificativa' | head`
  → il giudizio, `"relazione": "CC BY 4.0"` (le alluvioni non sono in quella cartella) e la nota «non certificativa».
- **W9** – [Server] lo stesso per Rimini: W7 con `--zona rimini` e `--dest /srv/lavoro/fv_vincoli_tmp/prova_rimini`.
  Mandami le uscite di W7–W9: controllo nomi, tipi e numeri prima della costruzione completa.
- **W10** – [Server] costruzione completa (dopo il mio via; ore di scarico, ~1,5–2 GB di archivi, fino a ~4 GB di
  temporanei):
  `.venv/bin/python -m fv_vincoli.strati_ambiente scarica --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali`
  e poi
  `.venv/bin/python -m fv_vincoli.strati_ambiente costruisci --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --pulisci`
  → archivi in `/srv/energia/dati/fv_vincoli/` (`ls -la /srv/energia/dati/fv_vincoli/*.sqlite`).
- **W11** – [Server] alluvioni e IFFI (CC BY-SA), se non già fatti con la tappa 1:
  `.venv/bin/python -m fv_vincoli.strati_rischi scarica --solo alluvioni && .venv/bin/python -m fv_vincoli.strati_rischi costruisci --solo alluvioni`
  e lo stesso con `--solo iffi` → `alluvioni_p1/p2/p3.sqlite` e `iffi_frane.sqlite`. Per questi strati è già `scarica` a
  costruire gli archivi e a cancellare i temporanei: il `costruisci` dopo risponde «nessun file nella cartella
  temporanea: usare scarica», ed è normale (06/12/2026: alluvioni P3 35.621, P2 37.799, P1 36.258; IFFI 498.246).
- **W12** – [Server] proprietario e pulizia: `sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli && rm -rf /srv/lavoro/fv_vincoli_tmp/prova_murgia /srv/lavoro/fv_vincoli_tmp/prova_rimini /srv/lavoro/fv_vincoli_tmp/murgia.geojson`
  (il file `correzioni_nomi.json` resta: serve agli aggiornamenti).
- **W13** – [Browser] https://eugenio.statocritico.it/api/fv-vincoli/info → `paesaggio_136`, `beni_culturali_vincolati`,
  `alluvioni_p3` con `"pronto": true`; https://eugenio.statocritico.it/api/fv-vincoli/strati?id=paesaggio_136&bbox=16.44,40.79,16.47,40.81
  → **403** («si usa solo per l'analisi»).
- **W14** – [Browser] pagina Valutazione vincoli, un terreno nella Murgia o a Rimini, «Analizza»: in «Dove sono i vincoli?»
  sotto Paesaggio e Beni culturali la nota «Cartografia ricognitiva, non certificativa…» con i collegamenti; in «Fonti e
  licenze» «Licenza dei risultati: CC BY-SA 4.0…» (se ci sono le alluvioni); la relazione PDF lo dice nelle avvertenze
  e nel piè di pagina; nessuno strato del SITAP tra quelli accendibili sulla mappa.

Note: i comandi di gruppo dell'agente A vanno lanciati con `python -m fv_vincoli.strati_ambiente …` (il comando comune
`python -m fv_vincoli scarica|costruisci` non conosce `--bbox`, `--zona` e `--strati`).

---

### B3 – Emilia-Romagna

Archivi regionali dell'Emilia-Romagna per la pagina **Fotovoltaico › Valutazione vincoli per fotovoltaico a terra**
(modulo `fase18-fv-vincoli/fv_vincoli/regioni/emilia_romagna.py`, dettagli nella sezione «Emilia-Romagna (tappa 3a)» di
`fase18-fv-vincoli/README.md`). Tutte le fonti sono CC BY 4.0. Il DBTR (strade, ferrovie, cimiteri, aeroporti, linee
elettriche) **non** ha archivi: l'api lo interroga dal vivo. Un'azione per passo; «server» = terminale SSH sul server.

Prima: il ramo della fase 18 con la tappa 3a deve essere già sul server (aggiornamento da GitHub del coordinatore) e il
venv della fase 18 deve esistere (`~/energia/fase18-fv-vincoli/.venv`, sezione «Strati ambiente e paesaggio» del README). Il percorso
del repository sotto è `/srv/energia/eugenio`: se sul server è un altro, usare quello.

#### R1 – cartelle (server)

```bash
sudo mkdir -p /srv/lavoro/fv_vincoli_tmp/er /srv/energia/dati/fv_vincoli
sudo chown -R ubuntu:ubuntu /srv/lavoro/fv_vincoli_tmp /srv/energia/dati/fv_vincoli
```
Deve comparire: nessun messaggio.

#### R2 – controllo del modulo (server)

```bash
cd ~/energia/fase18-fv-vincoli && ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.emilia_romagna elenco
```
Deve comparire: un JSON con 40 «strati», 3 «ausiliari» (`er_comuni`, `er_uom`, `er_ms_comuni`) e 5 «dal_vivo».

#### R3 – prova su un riquadro piccolo (server, ~5 minuti)

```bash
cd ~/energia/fase18-fv-vincoli && ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.emilia_romagna costruisci \
  --dest /srv/lavoro/fv_vincoli_tmp/er/prova --tmp /srv/lavoro/fv_vincoli_tmp/er/tmp_prova --bbox 12.38 43.96 12.62 44.08
```
Deve comparire: un JSON con, per ogni strato, «elementi» (anche 0 per montagne, parchi, zone umide, fasce PAI, RIR) e
nessun «errore». Se uno strato ha «errore», annotare il testo e passare comunque al passo R4 (gli altri vanno avanti).
Poi: `rm -rf /srv/lavoro/fv_vincoli_tmp/er/prova /srv/lavoro/fv_vincoli_tmp/er/tmp_prova`.

#### R4 – tutta la regione (server, 1–2 ore; ~1,5 GB temporanei, ~1 GB di archivi)

```bash
cd ~/energia/fase18-fv-vincoli && nohup ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.emilia_romagna scarica \
  --dest /srv/energia/dati/fv_vincoli --tmp /srv/lavoro/fv_vincoli_tmp/er > /srv/lavoro/fv_vincoli_tmp/er.json 2> /srv/lavoro/fv_vincoli_tmp/er.log &
```
Gli zip del PTPR che la fase 17 ha già in `/srv/energia/dati/vincoli/` si leggono da lì (non si riscaricano). L'uso del
suolo 2023 si scarica a tessere di 10 km (~300 richieste): se si interrompe, rilanciare lo stesso comando con `--tieni`
aggiunto e le tessere già scaricate restano.

#### R5 – controllo (server, alla fine di R4)

```bash
cat /srv/lavoro/fv_vincoli_tmp/er.json | grep -c errore ; ls -la /srv/energia/dati/fv_vincoli/er_*.sqlite | wc -l
```
Deve comparire `0` errori. Il numero di file è cresciuto con gli strati aggiunti dopo (non è più 43): dal
04/12/2026 controllare che ci sia `er_natura2000.sqlite` (`ls /srv/energia/dati/fv_vincoli/er_natura2000.sqlite`). Se ci sono errori, rifare solo quegli strati: `… regioni.emilia_romagna scarica --solo <id> <id> …`.

#### R6 – proprietario (server)

```bash
sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/er_*.sqlite && rm -rf /srv/lavoro/fv_vincoli_tmp/er
```

#### R7 – prova dall'api (browser)

Aprire la pagina Valutazione vincoli FV, cercare la particella Verucchio (L797) foglio 9 particella 348, potenza 300 kWp,
CER spuntata. Deve comparire, tra i vincoli: «Pericolosità di alluvione P2 … PGRA vigente, Autorità di bacino del Po» su
tutto il terreno, «Capacità d'uso … classe II», «Strade e fasce di rispetto stradale (DBTR)»; e **non** gli strati ISPRA
delle alluvioni (sostituiti). Per un terreno fuori regione nessuno strato «er_» deve comparire.

#### R8 – DBTR dal vivo (solo se crea problemi)

Se il WMS regionale è lento o non risponde, spegnerlo aggiungendo `FV_VINCOLI_DBTR=0` alle variabili d'ambiente dell'api
(gli esiti DBTR diventano «non disponibile» con il motivo) e riavviare l'api come di consueto.

#### Aggiornamenti

Una volta l'anno (aprile, dopo il nuovo catasto incendi) e a ogni nuova edizione delle fonti: ripetere R4–R6. Per i soli
incendi: `… regioni.emilia_romagna scarica --solo er_incendi`.

---

### B4 – Puglia, Basilicata, Umbria

Ramo `claude/fv18-tappa-t3b`. Cosa c'è: adattatori regionali `fase18-fv-vincoli/fv_vincoli/regioni/` (Puglia,
Basilicata, Umbria), convenzione di registro `regione` / `sostituisce`, regole della L.R. Puglia 26/2026 e dell'Umbria.
Ricerca: `fase18-fv-vincoli/ricerche/T3b_basilicata_puglia_umbria.md`. Il server non è stato toccato.

Si parte con il codice aggiornato sul server (`aggiorna_da_github.sh`, dopo l'unione del coordinatore) e con il venv
della fase 18 (`~/energia/fase18-fv-vincoli/.venv`, sezione «Strati ambiente e paesaggio» del README della fase). Un'azione per passo.

#### S1 – Puglia: scarico e costruzione (server)
1. **Server**: `cd ~/energia/fase18-fv-vincoli`
2. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.puglia scarica --dest /srv/energia/dati/fv_vincoli`
   (tutta la regione: 20–60 minuti; il PPTR ha ~60 strati e il servizio a volte chiude la connessione, le chiamate si
   ripetono da sole).
3. Deve comparire un JSON con un numero di elementi per ogni id `pug_…`; un «errore: …» su uno strato non ferma gli
   altri: si rilancia solo quello con `--solo <id>`.
4. **Server**: `ls -la /srv/energia/dati/fv_vincoli/pug_*.sqlite` → 14 file di proprietà 1000:1000 (dal 02/12/2026 gli UCP sono tre archivi `pug_pptr_ucp_*`) (se no:
   `sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/pug_*.sqlite`). Peso atteso: PPTR UCP ~150–300 MB, PPTR 142
   ~50–100 MB, gli altri pochi MB.

#### S2 – Basilicata: controllo dei servizi della RSDI (server)
1. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.basilicata capabilities > /srv/lavoro/fv_vincoli_tmp/rsdi_capabilities.json`
2. Aprire il file: per `…/ppr/ows` deve comparire l'elenco dei typeName (`ppr:beni_paesaggistici_136`, …). Se compare
   «errore» la RSDI non risponde neanche dal server: fermarsi e segnalarlo (dal workspace dava 503).
3. Se i nomi sono diversi da quelli della tabella in `regioni/basilicata.py`, mandare il file al coordinatore: le parole
   chiave di ripiego li ritrovano quasi sempre, ma va controllato.

#### S3 – Basilicata: scarico e costruzione (server)
1. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.basilicata scarica --dest /srv/energia/dati/fv_vincoli`
2. Deve comparire un JSON con il numero di elementi per `bas_ppr_*`, `bas_sin`, `bas_capacita_uso_suoli`. `bas_sin` e
   `bas_capacita_uso_suoli` possono dare «nessun typeName trovato»: va bene (il catalogo ha solo il WMS), lo strato resta
   «non disponibile».
3. **Server**: incendi della Basilicata dell'agente B: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.strati_rischi scarica --solo incendi_regionali`
   → nell'uscita `incendi_regionali` con un numero; nella tabella info dell'archivio `regioni` deve contenere «Basilicata».

#### S4 – Umbria: indirizzo del servizio (browser, poi server)
1. **Browser** (PC): aprire https://siat.regione.umbria.it/webgisimpfer, strumenti per sviluppatori (F12) → scheda
   Rete, accendere lo strato «Aree idonee» e copiare l'indirizzo delle richieste (`…/MapServer/export` o `…/wms?`).
2. Nella stessa pagina cercare le note legali o le condizioni d'uso: annotare la **licenza** (se non c'è, resta «da
   verificare» e lo strato si usa solo per le elaborazioni).
3. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.umbria strati --url <indirizzo fino a …/MapServer>`
   (per un WMS/WFS di GeoServer: `--tipo wfs --url <…/ows>`) → elenco degli strati; devono esserci nomi con «idone» e
   «accelera».
4. **Server**: `FV_UMBRIA_URL=<indirizzo> ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.umbria scarica --dest /srv/energia/dati/fv_vincoli`
   → `umb_aree_idonee` e `umb_zone_accelerazione` con un numero di elementi.
5. Se il servizio espone solo immagini (nessun «query» o WFS): fermarsi; lo strato resta «non disponibile» e si scrive
   alla Regione (proposta nel resoconto).

#### S5 – Prova (server)
1. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli analizza --particella A225:_:123:15 --wfs --centro 16.521,40.850 --potenza 900 --cer --comune-istat 072004 > /srv/lavoro/fv_vincoli_tmp/prova_murgia.json`
2. Nel file, negli `esiti`: ci sono `pug_pptr_bp_142`, `pug_pptr_ucp_esclude` (dal 02/12/2026 gli UCP sono tre strati, vedi il gruppo B6) e **non** c'è `paesaggio_142_acque` (sostituito);
   nell'`idoneita` compare la regola `pug_stazioni_300` con «L.R. Puglia 24/11/2026 n. 26».
3. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli analizza --particella D547:_:66:220 --wfs --centro 16.403,40.473 --potenza 900 --comune-istat 077008 > /srv/lavoro/fv_vincoli_tmp/prova_ferrandina.json`
4. Negli `esiti` ci sono i `bas_ppr_*` (o, se S3 non è riuscito, i nazionali `paesaggio_*` con la nota «Si usano gli
   strati nazionali»); nessun `pug_*`.
5. **Server**: `rm -f /srv/lavoro/fv_vincoli_tmp/prova_*.json /srv/lavoro/fv_vincoli_tmp/rsdi_capabilities.json`

#### S6 – Aggiornamenti
- PPTR, PAI e censimento FER della Puglia: ogni 3 mesi (S1). Incendi della Puglia: ogni anno. Basilicata: ogni 6 mesi.
- Umbria: a ogni aggiornamento del WebGIS e dopo la sentenza della Corte costituzionale sulla L.R. 7/2025.

---

### B5 – Iter e concorrenza

Ramo `claude/fv18-tappa-t4`. Pagina **Fotovoltaico › Valutazione vincoli per fotovoltaico a terra**, terzo gruppo «Cosa
c'è intorno?»: nuovo blocco **«Concorrenza sulla rete»** (progetti FV in iter nei comuni dentro le fasce dell'utente:
procedure di VIA del MASE e dell'Emilia-Romagna, richieste di connessione a Terna, anagrafe FER della Puglia; per comune
il massimo tra le fonti, senza doppi conteggi; cabina primaria più vicina con la saturazione) e **IPC** del Criterio A
pugliese corretto (S_IT senza l'impianto in valutazione; con gli autorizzati e quelli in valutazione dell'anagrafe FER),
mostrato solo per i terreni in Puglia. Stessi blocchi nella relazione PDF. Ricerca:
`fase18-fv-vincoli/ricerche/T4_iter_concorrenza.md`.

Tutti gli archivi nuovi sono **solo per elaborazioni** (licenze non dichiarate o «tutti i diritti riservati»): stanno
solo sul server, mai nel repository, e la pagina mostra solo numeri aggregati.

#### Passi sul server (dopo l'aggiornamento del codice)

I comandi usano il venv della fase 18 (`~/energia/fase18-fv-vincoli/.venv`, vedi il README della fase); la cartella dei dati è
`/srv/energia/dati/fv_vincoli/` (proprietario 1000:1000), le pagine scaricate vanno in `/srv/lavoro/fv_vincoli_tmp/`.

**C1 – Server**: controlla che il codice nuovo ci sia:

```bash
ls ~/energia/fase18-fv-vincoli/fv_vincoli/progetti_via.py ~/energia/fase18-fv-vincoli/fv_vincoli/concorrenza.py
```

Devono comparire i due file.

**C2 – Server**: progetti FV e agrivoltaici in VIA statale (portale del MASE, ~1.730 schede con 1,5 s di pausa: **~1 ora**,
il sito risponde lentamente; meglio dentro `tmux` o `screen`):

```bash
cd ~/energia/fase18-fv-vincoli && ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.progetti_via mase \
  --uscita /srv/energia/dati/fv_vincoli/progetti_via_mase.sqlite --cache /srv/lavoro/fv_vincoli_tmp/progetti_via/mase
```

Alla fine stampa un riassunto JSON: `"progetti"` intorno a 1.700, `"stati"` con `in_corso`, `positivo`, `preliminare`,
`negativo`; `"n_non_abbinati"` deve essere piccolo (poche decine di nomi di comuni scritti in modo diverso). Se si ferma
(rete), rilancia lo stesso comando: le schede già scaricate restano nella cartella `--cache`.

**C3 – Server**: procedure VIA regionali dell'Emilia-Romagna (ViaVas, ~290 procedure: **~10 minuti**; alcune schede
rispondono «500» e si saltano dopo 4 tentativi):

```bash
cd ~/energia/fase18-fv-vincoli && ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.progetti_via er \
  --uscita /srv/energia/dati/fv_vincoli/progetti_via_er.sqlite --cache /srv/lavoro/fv_vincoli_tmp/progetti_via/er
```

Riassunto con `"progetti"` sotto 290 (le procedure dello stesso progetto si riuniscono).

**C4 – Server**: anagrafe FER della Puglia (SIT Puglia, ~3.700 poligoni: **~1 minuto**):

```bash
cd ~/energia/fase18-fv-vincoli && ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.progetti_via puglia \
  --uscita /srv/energia/dati/fv_vincoli/impianti_fer_puglia.sqlite
```

Riassunto con `"categorie"`: circa `realizzato` 3.200, `autorizzato` 300, `in_valutazione` 160, `escluso` 40.

**C5 – Server**: Econnextion, se non è già stato preparato (passo della tappa 1, ~5 secondi):

```bash
ls -l /srv/energia/dati/fv_vincoli/econnextion.sqlite || (cd ~/energia/fase18-fv-vincoli && \
  ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.econnextion --uscita /srv/energia/dati/fv_vincoli/econnextion.sqlite)
```

**C6 – Server**: proprietario dei file e pulizia dei temporanei:

```bash
sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/progetti_via_*.sqlite /srv/energia/dati/fv_vincoli/impianti_fer_puglia.sqlite \
  /srv/energia/dati/fv_vincoli/econnextion.sqlite && rm -rf /srv/lavoro/fv_vincoli_tmp/progetti_via
```

**C7 – Server**: prova veloce (un terreno vicino a Cerignola, fasce fino a 10 km):

```bash
cd ~/energia/fase18-fv-vincoli && ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.concorrenza 15.90 41.27 \
  /srv/energia/dati/fv_vincoli | head -60
```

Deve comparire `"disponibile": true`, una voce in `"fasce"` per ogni fascia con `stima_mw`, `econnextion`, `via` e
`puglia`, e in `"archivi"` le quattro fonti. Nessun titolo di progetto.

**C8 – Browser**: apri `https://eugenio.statocritico.it/fv-vincoli.html`, scegli un terreno in Puglia e premi «Analizza»:
nel terzo gruppo compaiono «Concorrenza sulla rete» (tabella per fascia) e la riga dell'IPC; scarica la relazione PDF e
controlla le stesse sezioni.

**C9 – Server (una volta al mese)**: aggiornamento. Ripeti C2 (con `--cache` su una cartella vuota, così le schede si
riscaricano), C3, C4, C6.

---

### B6 – UCP del PPTR Puglia

Ramo `claude/fv18-pptr-ucp`. Cosa cambia: lo strato unico `pug_pptr_ucp` (tutti gli UCP «condiziona») diventa tre strati
secondo le NTA del PPTR: `pug_pptr_ucp_esclude` (esclude / esclude), `pug_pptr_ucp_condiziona` (condiziona / esclude),
`pug_pptr_ucp_segnala` (segnala / segnala). Ricerca e tabella per tipo: `fase18-fv-vincoli/ricerche/UCP_PPTR_Puglia.md`.
Il server non è stato toccato.

Un'azione per passo. Fra U0 e U1 la pagina mostra i tre strati UCP come «non disponibili» per qualche minuto: va bene.

#### U0 – Codice aggiornato (server, dopo l'unione del coordinatore)
1. **Server**: `~/energia/fase4-server/aggiorna_da_github.sh` (copia anche `fase18-fv-vincoli` e ricostruisce
   l'immagine dell'api, che contiene il registro e il modulo `regioni/puglia.py`).
2. Deve finire senza «torna indietro»; poi `cat ~/.eugenio_versione` mostra il commit unito.

#### U1 – Tre archivi dal vecchio archivio (server, senza rete, 1–3 minuti)
Se sul server c'è già `pug_pptr_ucp.sqlite` (tappa 3b, passo S1):
1. **Server**: `cd ~/energia/fase18-fv-vincoli`
2. **Server**: `ls -la /srv/energia/dati/fv_vincoli/pug_pptr_ucp.sqlite` → deve esistere. Se non c'è, saltare a U2.
3. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.puglia ripartisci-ucp --dest /srv/energia/dati/fv_vincoli`
4. Deve comparire un JSON con tre numeri: `pug_pptr_ucp_esclude` (la gran parte), `pug_pptr_ucp_condiziona`,
   `pug_pptr_ucp_segnala`. Nella prova sul riquadro della Murgia: 1.509, 94, 2 (somma = elementi del vecchio archivio).
5. Saltare U2 e andare a U3.

#### U2 – Oppure: scarico nuovo dal SIT (server, 10–30 minuti)
Se il vecchio archivio non c'è, o per prendere l'aggiornamento più recente del PPTR:
1. **Server**: `cd ~/energia/fase18-fv-vincoli`
2. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.puglia scarica --dest /srv/energia/dati/fv_vincoli --solo pug_pptr_ucp`
   (il vecchio id vale ancora e costruisce i tre archivi con un solo scarico).
3. Deve comparire un JSON con un numero per ciascuno dei tre id. Un «errore: …» su uno strato: rilanciare il passo 2.
4. Nel log, una riga «ulteriore contesto «…» non classificato» vuol dire che la Regione ha aggiunto un tipo nuovo: va
   nell'archivio «condiziona»; mandare il nome al coordinatore (va letto nelle NTA e aggiunto alla tabella).

#### U3 – Controllo e pulizia (server)
1. **Server**: `ls -la /srv/energia/dati/fv_vincoli/pug_pptr_ucp_*.sqlite` → tre file di proprietà 1000:1000 (se no:
   `sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/pug_pptr_ucp_*.sqlite`).
2. **Server**: `sqlite3 /srv/energia/dati/fv_vincoli/pug_pptr_ucp_esclude.sqlite "SELECT tipo, COUNT(*) FROM elementi GROUP BY tipo"`
   → righe «UCP – Versanti», «UCP – Prati e pascoli naturali», «UCP – Siti di rilevanza naturalistica», … e nessuna
   «UCP – Citta consolidata» o «UCP – Doline».
3. **Server**: spostare il vecchio archivio (non è più nel registro):
   `sudo mv /srv/energia/dati/fv_vincoli/pug_pptr_ucp.sqlite /srv/lavoro/fv_vincoli_tmp/`

#### U4 – Prova (browser, server)
L'api legge gli archivi a ogni richiesta: non serve riavviarla.
1. **Browser**: https://eugenio.statocritico.it/api/fv-vincoli/info → negli strati ci sono `pug_pptr_ucp_esclude`
   (`"effetto": "esclude"`, `"origine_effetto": "legge"`; prima del 02/12/2026 `"vieta": true`), `pug_pptr_ucp_condiziona`, `pug_pptr_ucp_segnala`, tutti con
   `"pronto": true`, e **non** c'è `pug_pptr_ucp`.
2. **Server**: `cd ~/energia/fase18-fv-vincoli && ~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli analizza --particella A225:_:123:15 --wfs --centro 16.521,40.850 --potenza 900 --cer --comune-istat 072004 > /srv/lavoro/fv_vincoli_tmp/prova_ucp.json`
3. Nel file, fra gli `esiti`: `pug_pptr_ucp_esclude` con `"esito": "interferenza"`, `"effetto": "esclude"` e la nota
   «Contesti: Siti di rilevanza naturalistica (NTA art. 73 …); Aree di rispetto dei boschi (NTA art. 63 …)»; il giudizio
   è «non fattibile».
4. **Browser**: pagina Fotovoltaico › Valutazione vincoli, Altamura foglio 123 particella 15, 900 kWp: fra gli esiti del
   paesaggio compare «PPTR Puglia – ulteriori contesti dove gli impianti FER non sono ammissibili» con l'area esclusa
   nel retino cumulativo.
5. **Server**: `rm -f /srv/lavoro/fv_vincoli_tmp/prova_ucp.json` e, se la prova è andata bene,
   `rm -f /srv/lavoro/fv_vincoli_tmp/pug_pptr_ucp.sqlite`

#### U5 – Aggiornamenti
- Con il PPTR (ogni 3 mesi, passo S1 della tappa 3b): lo scarico completo costruisce già i tre archivi.
- A ogni nuovo tipo di contesto segnalato al passo U2.4, o a ogni variante delle NTA o dell'elaborato 4.4.1: rivedere la
  tabella `UCP_CONTESTI` di `regioni/puglia.py` e `ricerche/UCP_PPTR_Puglia.md`.

---

### B7 – Decisioni del 02/12/2026

Ramo `claude/fv18-decisioni`. Cosa cambia sul server: il codice (rotte, relazione, pagina, registro) e **tre gruppi di
archivi**: i tre UCP del PPTR Puglia da ripartire con la tabella nuova (doline e reticolo RER passano a «esclude»), due
strati nuovi del PTPR dell'Emilia-Romagna (D15) e le fasce fluviali della variante PAI 2025 (GeoPackage dell'AdBPo, solo
elaborazioni). Il server non è stato toccato. Un'azione per passo.

#### D0 – Codice aggiornato (server, dopo l'unione del coordinatore)
1. **Server**: `~/energia/fase4-server/aggiorna_da_github.sh` (copia anche `fase18-fv-vincoli` e ricostruisce l'api).
2. Deve finire senza «torna indietro»; `cat ~/.eugenio_versione` mostra il commit unito.

#### D1 – UCP del PPTR con la tabella nuova (server, senza rete, 1–3 minuti)
1. **Server**: `cd ~/energia/fase18-fv-vincoli`
2. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.puglia ripartisci-ucp --dest /srv/energia/dati/fv_vincoli`
   (legge il vecchio `pug_pptr_ucp.sqlite` se c'è ancora, altrimenti i tre archivi già costruiti, e li riscrive).
3. Deve comparire un JSON con `pug_pptr_ucp_esclude` (più di prima: ora con doline e reticolo RER),
   `pug_pptr_ucp_condiziona` (molti meno, solo aree a rischio archeologico e contesti nuovi; può essere `0`) e
   `pug_pptr_ucp_segnala`.
4. **Server**: `sqlite3 /srv/energia/dati/fv_vincoli/pug_pptr_ucp_condiziona.sqlite "SELECT tipo, COUNT(*) FROM elementi GROUP BY tipo"`
   → **nessuna** riga «UCP – Doline» o «UCP – Reticolo idrografico…».

#### D2 – Strati nuovi dell'Emilia-Romagna (server, con rete, 5–20 minuti)
1. **Server**: `cd ~/energia/fase18-fv-vincoli`
2. **Server**: `~/energia/fase18-fv-vincoli/.venv/bin/python -m fv_vincoli.regioni.emilia_romagna scarica --solo er_tutele_ptpr_sistemi er_tutele_ptpr_29 er_fasce_pai_var_a er_fasce_pai_var_b er_fasce_pai_var_c --tmp /srv/lavoro/fv_vincoli_tmp/er`
3. Deve comparire un JSON con `"elementi"` per ognuno dei cinque id (prova del 02/12/2026 sul GeoPackage: fasce A 32,
   B 886, C 373 poligoni prima della divisione in pezzi). Un «errore»: rilanciare solo quell'id.
4. **Server**: `ls -la /srv/energia/dati/fv_vincoli/er_tutele_ptpr_*.sqlite /srv/energia/dati/fv_vincoli/er_fasce_pai_var_*.sqlite`
   → file di proprietà 1000:1000 (se no: `sudo chown 1000:1000` sugli stessi file).
5. **Server**: `sqlite3 /srv/energia/dati/fv_vincoli/er_fasce_pai_var_a.sqlite "SELECT valore FROM info WHERE chiave='mostrabile'"`
   → `false` (licenza non dichiarata: solo elaborazioni).
6. Lo scarico cancella da solo `/srv/lavoro/fv_vincoli_tmp/er`.

#### D3 – Prova (browser)
L'api legge gli archivi a ogni richiesta: non serve riavviarla.
1. **Browser**: https://eugenio.statocritico.it/api/fv-vincoli/info → ogni strato ha `origine_effetto` («legge» o
   «decisione»), `effetto_legge`, `norma_legge`, `bloccato`; non c'è più `vieta` né `nota_tetto`; c'è
   `"fascia_strade_senza_classifica_m": 20`; `er_fasce_pai_var_a` ha `"mostrabile": false` e `"pronto": true`.
2. **Browser**: pagina Fotovoltaico › Valutazione vincoli, «Personalizza gli effetti dei vincoli», gruppo Ambiente →
   accanto a «Rete Natura 2000» il lucchetto e «per legge condiziona (D.P.R. 357/1997 art. 5 …)»; nel menu l'opzione
   «da verificare (non sotto la legge)» è spenta.
3. **Browser**: Rimini foglio 73 particella 140, 900 kWp, «Analizza» → nel terzo blocco «Concorrenza sulla rete» non c'è
   più la colonna «Pesata»; c'è la tabella «Progetti in VIA per stato» con «Scadute*» ed «Esito non noto*» (se ci sono
   archivi VIA). «Scarica i numeri (CSV)» → nel file la sezione «Concorrenza sulla rete: progetti FV in iter per fascia».
4. **Browser**: «Scarica la relazione (PDF)» → nei «Parametri scelti» la riga «Fascia delle strade senza classifica
   (DBTR)»; sotto la tabella degli impianti esistenti la nota «* I numeri degli impianti FV esistenti includono dati
   TZ-SAM…» e nel piè di pagina «CC BY 4.0*» (o «CC BY-SA 4.0*»).

---

### B-fine – proprietario e spazio (server)

```bash
sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli && du -sh /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp && df -h /
```

Deve comparire ~3,5 GB per `fv_vincoli` e pochi kB di temporanei. Poi https://eugenio.statocritico.it/api/fv-vincoli/info:
gli strati preparati hanno `"archivio": true`; mandami l'elenco di quelli con `false`.
