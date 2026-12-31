# Aggiornamento del 31/12/2026 c – Altezze, piani e tetti stimati di Modelli 3D

Ramo `claude/2026-12-31-altezze-tetti` · pull request **#NN** (https://github.com/StatoCritico/eugenio/pull/NN) · release **`v2026.12.31c`** ·
sito **`?v=20261231c`**. Una libreria nuova (`pyarrow`), solo nell'immagine `edifici`. Un archivio da sostituire (Torino), uno da togliere (Calderara).

## Che cosa cambia
- **Emilia-Romagna**: altezze del DB topografico regionale (edizione 2021, da EUBUCCO, ODbL) sulle sagome IGM: 88 % degli edifici. Sei comuni con
  altezze sbagliate all'origine sono esclusi.
- **Torino**: archivio rifatto con i dati della Città. **Calderara di Reno**: archivio tolto (altezze gonfiate).
- **Capoluoghi** senza DB regionale né LiDAR: gronda dell'edificato 2003 del Ministero, con l'anno in vista.
- **Piani**: 3,5 m per piano (anche per le altezze ricavate dai piani di OpenStreetMap); correzione ISTAT spenta.
- **Tetti stimati** da ortofoto AGEA e LiDAR: installati ma **spenti**. Si accendono al passo 8, dopo la prova del passo 7.

## Passi
1. **[Browser]** Solo se la release non risulta già in https://github.com/StatoCritico/eugenio/releases: apri il collegamento già compilato e premi
   **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.31c&target=main&title=v2026.12.31c+%E2%80%93+Modelli+3D%3A+altezze+migliori+in+Emilia-Romagna%2C+a+Torino+e+nei+capoluoghi%2C+piani+stimati+meglio&body=Modelli+3D%3A+altezze+migliori+in+Emilia-Romagna%2C+a+Torino+e+nei+capoluoghi%2C+piani+stimati+meglio%0A%0AMigliorato%0A-+Territorio+%E2%80%BA+Modelli+3D%2C+Emilia-Romagna%3A+quasi+nove+edifici+su+dieci+prendono+l%27altezza+dal+DB+topografico+della+Regione+%28edizione+2021%29%2C+anche+fuori+dai+comuni+che+l%27avevano+gi%C3%A0.+Dove+quel+dato+%C3%A8+risultato+sbagliato%2C+come+a+Calderara+di+Reno%2C+Anzola+dell%27Emilia+e+altri+quattro+comuni+della+provincia+di+Bologna%2C+non+si+usa+e+valgono+il+LiDAR+o+gli+edifici+vicini.%0A-+Territorio+%E2%80%BA+Modelli+3D%2C+Torino%3A+edifici+rifatti+con+i+dati+della+Citt%C3%A0+di+Torino.+Prima%2C+in+alcune+zone+tra+cui+il+centro%2C+le+altezze+erano+di+circa+6+metri+troppo+basse.%0A-+Territorio+%E2%80%BA+Modelli+3D%2C+capoluoghi+senza+altre+misure%3A+altezza+di+gronda+dall%27edificato+del+Ministero+dell%27Ambiente%2C+un+dato+del+2003.+La+scheda+dell%27edificio+scrive+sempre+l%27anno.%0A-+Modelli+3D+e+pagine+degli+edifici%3A+numero+di+piani+stimato+con+3%2C5+metri+per+piano+invece+di+3%2C+dopo+il+confronto+con+decine+di+migliaia+di+edifici+di+cui+si+conoscono+i+piani.+Prima+se+ne+contava+spesso+uno+di+troppo%3A+cambiano+finestre+e+superfici.%0A%0ADopo+l%27installazione%3A+passi+3%E2%80%938+di+AGGIORNAMENTO_2026-12-31c.md.%0A%0ASito+%3Fv%3D20261231c%0A
2. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40), poi l'immagine degli edifici:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   cd ~/energia/fase4-server && docker compose --profile edifici build edifici-lidar
   ```
   Atteso: `Release v2026.12.31c installata`, `Sito aggiornato a ?v=20261231c`. La costruzione dell'immagine può durare qualche minuto.
3. **[PC, PowerShell]** Scarica dalla chat `edifici_pie_torino_2026-12-31.tar.gz` (39 MB) e copialo sul server:
   ```powershell
   scp "$env:USERPROFILE\Downloads\edifici_pie_torino_2026-12-31.tar.gz" eugenio:edifici_pie_torino_2026-12-31.tar.gz
   ```
4. **[Server]** Torino nuovo al posto del vecchio, Calderara da parte, elenco rifatto. Le cartelle vecchie restano nella tua home finché non è tutto a posto:
   ```bash
   cd ~ && echo "b976d2def30ec680eaff64e0e92ee9258577ce8f73ab1e40b6db5b9cbb247c0f  edifici_pie_torino_2026-12-31.tar.gz" | sha256sum -c -
   ```
   Deve dire `OK`. Se non lo dice, fermati e ripeti il passo 3. Poi:
   ```bash
   E=/srv/energia/dati/edifici; cp $E/archivi.json ~/archivi_prima_20261231c.json
   sudo mv $E/cc-by/pie/torino ~/torino_20261108 && sudo mv $E/cc-by/er/calderara-di-reno ~/calderara_20261109
   sudo tar -xzf ~/edifici_pie_torino_2026-12-31.tar.gz -C $E && sudo chown -R --reference=$E/cc-by/er $E/cc-by/pie/torino
   cd ~/energia/fase4-server && docker compose --profile edifici run --rm edifici-lidar archivi-json --archivio /dati/edifici
   grep -c calderara $E/archivi.json; grep -c "pie/torino" $E/archivi.json
   ```
   Atteso: le ultime due righe sono `0` e un numero maggiore di zero.
5. **[Server]** Altezze dell'Emilia-Romagna (345 MB da scaricare; sul server i tempi non sono misurati, lascia lavorare `tmux`):
   ```bash
   sudo mkdir -p /srv/energia/dati/eubucco && sudo chown 1000:1000 /srv/energia/dati/eubucco && df -h /srv/energia/dati
   tmux new -s altezze
   ```
   Servono almeno 3 GB liberi. Dentro `tmux`:
   ```bash
   cd ~/energia/fase4-server && docker compose --profile edifici run --rm -v /srv/lavoro/dbsn_tmp:/lavoro edifici-lidar eubucco --regione emilia_romagna --uscita /dati/eubucco > ~/eubucco.txt 2>&1; tail -3 ~/eubucco.txt
   cd ~/energia/fase4-server && docker compose --profile edifici run --rm -v /srv/lavoro/dbsn_tmp:/lavoro edifici-lidar dbsn-altezze --regione emilia_romagna --uscita /dati/dbsn > ~/altezze_er.txt 2>&1; tail -12 ~/altezze_er.txt
   ```
   Atteso: una riga per ognuna delle 9 province, senza errori.
6. **[Server, dentro tmux]** Altezze 2003 dei capoluoghi (il servizio del Ministero è lento: può durare ore):
   ```bash
   cd ~/energia/fase4-server && docker compose --profile edifici run --rm -v /srv/lavoro/dbsn_tmp:/lavoro edifici-lidar dbsn-mase --province tutte > ~/mase2003.txt 2>&1; grep -c '"errore"' ~/mase2003.txt; tail -3 ~/mase2003.txt
   ```
   Se qualche capoluogo dà errore, manda a Claude `grep errore ~/mase2003.txt`. Per staccarti senza fermare: **Ctrl+B**, poi **D**.
7. **[Server] Prova dei tetti stimati** su una cella di Padova. Non tocca i dati del sito:
   ```bash
   cd ~/energia/fase4-server && docker compose run --rm --no-deps -e TETTI_STIMATI=true api python -m servizio.prova_tetti --cella 1187_4540 > ~/tetti.txt 2>&1; tail -40 ~/tetti.txt
   ```
   Atteso: circa 245 pezzi stimati, circa 86 piani con la nota, tempo sotto i 900 secondi. **Manda a Claude il risultato prima del passo 8.**
8. **[Server] Accensione dei tetti stimati**, solo se la prova va bene:
   ```bash
   cd ~/energia/fase4-server && (grep -q '^TETTI_STIMATI=' .env && sed -i 's/^TETTI_STIMATI=.*/TETTI_STIMATI=true/' .env || printf '\nTETTI_STIMATI=true\n' >> .env) && docker compose up -d --force-recreate api worker
   ```
   Le zone si rifanno quando qualcuno le apre. Per spegnerli: la stessa riga con `false`.
9. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/modelli3d.html:
   - **Torino**, piazza Castello: edifici con l'altezza della Città di Torino;
   - **Calderara di Reno**: sagome IGM, nessuna altezza dal DB regionale;
   - **Parma** o un altro comune che prima non aveva l'archivio: «con l'altezza di gronda dal DB topografico della Regione»;
   - dopo il passo 8, **Padova** centro: spigoli rossi e voce «tetto stimato da ortofoto e LiDAR».
10. **[PC] Clone allineato** (se il PC è collegato lo fa Claude):
    ```powershell
    cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
    ```
    e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
- Manda a Claude il messaggio d'errore. Lo script del passo 2 torna da solo alla versione di prima se l'installazione non riesce.
- Per annullare il passo 4:
  ```bash
  E=/srv/energia/dati/edifici; sudo rm -rf $E/cc-by/pie/torino; sudo mv ~/torino_20261108 $E/cc-by/pie/torino; sudo mv ~/calderara_20261109 $E/cc-by/er/calderara-di-reno; cp ~/archivi_prima_20261231c.json $E/archivi.json
  ```
- Quando è tutto a posto da qualche giorno: `sudo rm -rf ~/torino_20261108 ~/calderara_20261109 ~/edifici_pie_torino_2026-12-31.tar.gz`
