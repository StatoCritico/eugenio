# Aggiornamento del 07/12/2026 (b) – Suolo: mappa colorata, ringraziamento a marvin e correzioni aperte

Release **`v2026.12.07g`**, ramo `claude/2026-12-07-suolo-comuni`, pull request **#40**, versione del sito **`20261207a`**.
Parte da `main` dopo la #39 (Basilicata in https). Nessun dato nuovo sul server. L'Atlante meteo e GEM **non** sono in
questa release.

## 1. Che cosa c'è

- **Statistiche › Suolo e aree agricole** (Paolo: «mettila come scheda»): due schede sopra la mappa, **Istogrammi**
  (predefinita) e **Mappa colorata** (`?scheda=colorata`): i 7.896 comuni per % di suolo consumato all'anno finale, sette
  classi e colori del Rapporto ISPRA/SNPA (≤ 3, 3–5, 5–7, 7–9, 9–15, 15–30, > 30), resto d'Italia sbiadito con una regione o
  una provincia scelta, legenda anche nell'immagine scaricata. Dettagli: `fase5-sito/README.md`.
- **Contributi**: marvin tra gli utenti del forum ringraziati (Paolo, 07/12), anche nelle Novità e nella release.
- **Correzioni che erano in `DA_FARE.md`** (Paolo: «aggiungi anche le correzioni in da fare»):
  - Overpass: un'istanza andata in timeout si prova per ultima per 3 ore (`_lente` in `servizio/strati.py`); non si salta;
  - fase 10, `fonti/regioni.toml`: ortofoto 2013 della Basilicata in https (risponde 200; resta «in attesa» del suo TOML);
  - fase 18, `requirements.txt`: `fpdf2==2.8.9` e `omfiles==1.2.0` come l'api (passo M5);
  - `test_tabella_arera_2022_23_e_storico` e `test_puglia_ctr_divide_gli_isolati` si saltano se il file manca.
- **Già a posto, da chiudere in `DA_FARE.md`**: separatore delle migliaia nei PDF (`report.numero`); elenco ISTAT di riserva
  della fase 17 quando `comuni.parquet` non ha la colonna `belfiore` (non serve più `--comuni`).

Prove: fase 5 intera 322 passate, 2 saltate, 1 fallita (`test_modelli3d_vista_senza_edificio_e_piu_edifici`: da sola passa,
anche su `main`); fasi 4, 6 e 10 sulle parti toccate.

## 2. Pubblicazione e installazione

- **M1** – [Browser] Merge della pull request #40: https://github.com/StatoCritico/eugenio/pull/40
- **M2** – [Browser] Release `v2026.12.07g` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07g&target=main&title=v2026.12.07g%20%E2%80%93%20Mappa%20del%20suolo%20consumato%2C%20comune%20per%20comune&body=%2A%2AMappa%20del%20suolo%20consumato%2C%20comune%20per%20comune%2A%2A%20%2807%2F12%2F2026%2C%20sito%2020261207a%29%0A%0AMigliorato%0A-%20Statistiche%20%E2%80%BA%20Suolo%20e%20aree%20agricole%3A%20due%20schede%20sopra%20la%20mappa.%20%C2%ABIstogrammi%C2%BB%20%C3%A8%20la%20mappa%20di%20prima%3B%20%C2%ABMappa%20colorata%C2%BB%20mostra%20tutti%20i%20comuni%20d%27Italia%20per%20percentuale%20di%20suolo%20consumato%2C%20nelle%20sette%20classi%20del%20Rapporto%20ISPRA%2FSNPA%2C%20dal%202006%20al%202025.%0A-%20Ricerca%20degli%20indirizzi%20e%20Modelli%203D%3A%20quando%20un%20servizio%20di%20OpenStreetMap%20non%20risponde%20in%20tempo%2C%20le%20richieste%20successive%20passano%20subito%20all%27altro.%0A%0ARingraziamenti%0A-%20Grazie%20a%20%5Bmarvin%5D%28https%3A%2F%2Fforum.edilclima.it%2Fmemberlist.php%3Fmode%3Dviewprofile%26u%3D5026%29%2C%20utente%20del%20forum%20di%20Edilclima%2C%20per%20il%20suo%20prezioso%20contributo.%0A%0ACorrezioni%20interne%3A%20indirizzo%20https%20dell%27ortofoto%202013%20della%20Basilicata%2C%20versioni%20delle%20librerie%20della%20fase%2018%2C%20prove.%0A%0ADopo%20l%27installazione%3A%20passi%20M3%E2%80%93M5%20di%20AGGIORNAMENTO_2026-12-07b.md.
- **M3** – [Server] Installazione subito (oppure da sola alle 4:40). Se è in corso lo scarico della Basilicata (BA3),
  aspettare che finisca:

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  Ultima riga: `v2026.12.07g`.
- **M4** – [Browser] Prova: https://eugenio.statocritico.it/suolo.html?regione=16&scheda=colorata deve mostrare la Puglia
  colorata con la legenda; https://eugenio.statocritico.it/contributi.html#ringraziamenti deve mostrare Esa e marvin, e il
  collegamento di marvin deve aprire il suo profilo.
- **M5** – [Server, facoltativo] Librerie del venv della fase 18 (se il venv esiste):

  ```bash
  cd ~/energia/fase18-fv-vincoli && .venv/bin/pip install -q "fpdf2==2.8.9" "omfiles==1.2.0" && .venv/bin/python -c "import fpdf, omfiles; print('ok', fpdf.__version__)"
  ```

  Deve comparire `ok 2.8.9`.

## 3. Voci di `DA_FARE.md` lasciate fuori

Chiedono una decisione di Paolo, dati o un servizio che oggi non risponde: soglia dei pixel e anno del volo del LiDAR PST,
semplificazione di `TN.gpkg`, altezza anomala a Palermo, scritte «In attesa di autorizzazione dal GME», strati di EEA e ISPRA.
