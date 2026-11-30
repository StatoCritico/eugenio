# Aggiornamento del 30/11/2026 – Edifici 3D al Sud: sagome DBSN e altezze dal LiDAR PST

Release **`v2026.11.30`**, sito **`?v=20261130a`**, ramo `claude/2026-11-30-dbsn-lidar`.

Richiesta di Paolo del 30/11 alle 08:54: «applica le modifiche in una nuova push, archiviamo altezze e quote dbsn in
geopackage, dopo il download temporaneo ripuliamo, integriamo il lidar nelle zone utili con download sul momento, e
pubblichiamo su eugenio». Catena e spazio: `documenti/CATENA_SAGOME_2026-11-30.md` (nel Project).

Fatto:

- **Fase 10, `edifici3d/dbsn.py`** e comandi `dbsn` e `dbsn-lidar`: il DBSN dell'IGM si scarica per provincia in una
  cartella temporanea, lo strato degli edifici diventa `/srv/energia/dati/dbsn/<SIGLA>.gpkg` (GeoPackage con le colonne
  per altezza, quota e anno del volo LiDAR) e la cartella temporanea si cancella. ~250 byte per edificio.
- **LiDAR sul momento** (api, in sottofondo): quando una pagina 3D apre una zona di una provincia preparata, le celle di
  ~1 km non ancora misurate vanno in coda; per ognuna il server scarica DTM e DSM del PST dal servizio del MASE (~4 MB
  ciascuno), calcola altezza e quota di ogni sagoma, le scrive nel GeoPackage e cancella i raster. ~35 s per cella, una
  alla volta, al più 60 celle all'ora.
- **Rotta `/api/edifici/osm`**: fuori dalle regioni con le sagome al volo, nelle province preparate, sagome DBSN
  (ODbL) senza edifici OSM aggiunti; altezze LiDAR → OSM → vicini → 9 m; campo `lidar` con lo stato.
- **Pagina 3D**: messaggio «altezze in calcolo», nuova richiesta dopo il tempo indicato dal server e avviso quando
  arrivano; livello «sagome DBSN con altezze LiDAR»; fonti e report con l'attribuzione del MASE.
- Sitografia e Privacy (il server manda al MASE solo il centro della cella), Novità, file per gli agenti.

Prove: fase 10 `test_dbsn.py` (7), fase 4 `test_edifici_dbsn.py` (4) con le prove delle sagome regionali e del
ripiego OSM (tutte passate; nel workspace le sole prove fallite sono quelle che chiedono `fpdf` e `dpc_radar`, non
installati qui), fase 5 `test_mappe_browser.py` completo (36, con la nuova prova DBSN) e prove 3D del 09/11 e 19/11
(44). Prova dal vivo dal workspace: Rimini, riquadro D44051256_0101 (volo 2008), 1.812 sagome, 435 altezze, 35 s.

## Pubblicazione

- **PD1** – [Browser] Merge della pull request su GitHub (collegamento nella risposta di Claude).
- **PD2** – [Browser] Release `v2026.11.30` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.11.30&target=main&title=v2026.11.30%20%E2%80%93%20Edifici%203D%20al%20Sud%3A%20sagome%20dell%27IGM%20e%20altezze%20dal%20LiDAR&body=%2A%2AEdifici%203D%20al%20Sud%3A%20sagome%20dell%27IGM%20e%20altezze%20dal%20LiDAR%2A%2A%20%2830%2F11%2F2026%2C%20versione%2020261130a%29%0A%0AMigliorato%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20in%20Calabria%2C%20Puglia%2C%20Sicilia%2C%20Basilicata%20e%20Molise%2C%20dove%20la%20Regione%20non%20pubblica%20gli%20edifici%20con%20le%20altezze%2C%20le%20sagome%20vengono%20dal%20Database%20di%20Sintesi%20Nazionale%20dell%27Istituto%20Geografico%20Militare%20%28ODbL%29%20invece%20che%20da%20OpenStreetMap.%20Le%20altezze%20si%20misurano%20dal%20rilievo%20LiDAR%20del%20Ministero%20dell%27Ambiente%20%28voli%202008%E2%80%932014%29%20la%20prima%20volta%20che%20qualcuno%20apre%20la%20zona%3A%20in%20un%20paio%20di%20minuti%20arrivano%20e%20la%20pagina%20lo%20dice.%20Dove%20il%20LiDAR%20non%20c%27%C3%A8%20o%20l%27edificio%20%C3%A8%20pi%C3%B9%20recente%20del%20volo%2C%20resta%20l%27altezza%20di%20OpenStreetMap%20o%20la%20stima%2C%20sempre%20indicata%20per%20ogni%20corpo.%0A%0APagina%3A%20https%3A%2F%2Feugenio.statocritico.it%2Fmodelli3d.html%0A%0ADopo%20l%27installazione%3A%20passi%20DB1%E2%80%93DB7%20di%20AGGIORNAMENTO_2026-11-30.md%20%28preparazione%20del%20DBSN%20sul%20server%29.
- **PD3** – [Server] `~/energia/fase4-server/aggiorna_da_github.sh --forza` e poi `cat ~/.eugenio_versione`: deve
  dire `v2026.11.30`. (Oppure aspetta l'aggiornamento automatico delle 4:40 e fai i passi DB domani.)

## Correzione del 30/11 mattina: release `v2026.11.30b`

Al passo DB4 il comando si è fermato con `{"sigla": "CZ", "errore": "geopandas is required to use pyogrio.read_dataframe()"}`:
l'immagine della fase 10 non ha geopandas. Ora il geodatabase si legge con `pyogrio.raw` (prova nuova
`test_righe_dal_geodatabase_senza_geopandas`; provato su Catanzaro, 121.255 edifici in 16 s, e Rimini). Nessun cambiamento
per gli utenti né per il sito (resta `?v=20261130a`).

- **PE1** – [Browser] Merge della pull request (collegamento nella risposta di Claude).
- **PE2** – [Browser] Release `v2026.11.30b` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.11.30b&target=main&title=v2026.11.30b%20%E2%80%93%20Correzione%20della%20preparazione%20del%20DBSN&body=Correzione%20interna%20%28nessuna%20novit%C3%A0%20per%20gli%20utenti%29%3A%20il%20comando%20%60dbsn%60%20della%20fase%2010%20legge%20il%20geodatabase%20dell%27IGM%20senza%20geopandas%2C%20che%20l%27immagine%20della%20fase%2010%20non%20ha%20%28errore%20%C2%ABgeopandas%20is%20required%20to%20use%20pyogrio.read_dataframe%28%29%C2%BB%20al%20passo%20DB4%29.%0A%0ADopo%20l%27installazione%3A%20passi%20DB3b%2C%20DB4%20e%20DB6%20di%20AGGIORNAMENTO_2026-11-30.md.
- **PE3** – [Server] `~/energia/fase4-server/aggiorna_da_github.sh --forza` e poi `cat ~/.eugenio_versione`: deve dire
  `v2026.11.30b`.
- **DB3b** – [Server] di nuovo la build dell'immagine della fase 10 (il codice nuovo entra solo così):
  `cd ~/energia/fase4-server && docker compose --profile edifici build edifici-lidar`
- Poi **DB4** di nuovo (Catanzaro) e DB5, quindi DB6.

## Passi del DBSN (dopo PD3)

**DB1 – Server**: spazio libero (servono ~2 GB sul disco principale e ~1,5 GB su `/srv/lavoro`):

```bash
df -h / /srv/lavoro
```

**DB2 – Server**: cartelle del GeoPackage e temporanea, dell'utente 1000 (quello dei container):

```bash
sudo mkdir -p /srv/energia/dati/dbsn /srv/lavoro/dbsn_tmp && sudo chown 1000:1000 /srv/energia/dati/dbsn /srv/lavoro/dbsn_tmp
```

**DB3 – Server**: ricostruisci l'immagine della fase 10 (lo script di aggiornamento rifà solo l'api):

```bash
cd ~/energia/fase4-server && docker compose --profile edifici build edifici-lidar
```

**DB4 – Server**: prima provincia, Catanzaro (~4 minuti: lo zip arriva a ~1 MB/s):

```bash
cd ~/energia/fase4-server && docker compose --profile edifici run --rm -v /srv/lavoro/dbsn_tmp:/lavoro edifici-lidar \
    dbsn --province CZ --lavoro /lavoro --uscita /dati/dbsn
```

Alla fine una riga come `{"sigla": "CZ", "edifici": 121615, "gpkg_mb": 30, …}`; `ls -la /srv/energia/dati/dbsn` mostra
`CZ.gpkg` e `indice.json`; `/srv/lavoro/dbsn_tmp` è vuota.

**DB5 – Browser**: https://eugenio.statocritico.it/modelli3d.html, cerca «piazza Matteotti», «Catanzaro»: compaiono le
sagome con il messaggio «Sagome dal DBSN dell'Istituto Geografico Militare…» e «altezze … in calcolo sul server». Dopo
un paio di minuti la pagina dice «Altezze dal LiDAR del MASE arrivate per N edifici». Se compare «OpenStreetMap»
invece del DBSN, mandami `docker compose logs api --since 10m | grep -i -E "dbsn|lidar"`.

**DB6 – Server**: le altre 23 province delle cinque regioni dentro **tmux** (qualche ora: lo zip dell'IGM arriva a
~1 MB/s; se chiudi il terminale o cade la connessione il lavoro continua). Una provincia fallita non ferma le altre.

1. Apri una sessione tmux con un nome:

   ```bash
   tmux new -s dbsn
   ```

   Si apre un terminale con la barra verde in fondo.

2. Nella sessione lancia la preparazione e tieni il registro in un file:

   ```bash
   cd ~/energia/fase4-server && docker compose --profile edifici run --rm -v /srv/lavoro/dbsn_tmp:/lavoro edifici-lidar \
       dbsn --regioni calabria,puglia,sicilia,basilicata,molise --lavoro /lavoro --uscita /dati/dbsn 2>&1 | tee ~/dbsn.log
   ```

   Compare una riga `{"sigla": "CS", "edifici": …}` per provincia (Catanzaro si rifà: pochi minuti in più).

3. Stacca la sessione senza fermarla: premi **Ctrl+B**, lascia, poi premi **D**. Torni al terminale normale con
   `[detached (from session dbsn)]`. Ora puoi chiudere il terminale.

4. Per vedere a che punto è, da un terminale qualsiasi:

   ```bash
   grep -c '"edifici"' ~/dbsn.log; grep errore ~/dbsn.log; ls -la /srv/energia/dati/dbsn
   ```

   Il primo numero sale fino a 24; la seconda riga deve restare vuota.

5. Per rientrare nella sessione: `tmux attach -t dbsn` (uscita di nuovo con Ctrl+B, poi D).

6. Alla fine (24 righe, il comando è tornato al prompt dentro tmux) chiudi la sessione: rientra con
   `tmux attach -t dbsn` e scrivi `exit`.

7. Se qualche provincia ha dato errore, rilancia solo quelle (stesso comando con `--province BA,LE` al posto di
   `--regioni …`, dentro una nuova sessione tmux). Controlla che `/srv/lavoro/dbsn_tmp` sia vuota: `ls /srv/lavoro/dbsn_tmp`.

Se `tmux` non c'è: `sudo apt-get install -y tmux`.

**DB7 – Server**, dopo qualche giorno: spazio usato e celle misurate:

```bash
du -sh /srv/energia/dati/dbsn
python3 -c "import sqlite3; print(sqlite3.connect('/srv/energia/dati/dbsn/CZ.gpkg').execute('select stato, count(*) from celle_lidar group by stato').fetchall())"
```

Note:
- Il LiDAR si scarica **solo** quando qualcuno apre una zona (niente download in blocco). Con `LIDAR_PST=false` nel
  `.env` (e il rebuild dell'api) si spegne; con `EDIFICI_DBSN=false` tornano gli edifici OSM.
- Peso a regime per le cinque regioni: ~1–1,6 GB (stima del 30/11). Nuova edizione del DBSN: rilanciare DB6 con
  `--data AAAA-MM-GG` (le altezze già misurate si perdono e si rimisurano sul momento).
