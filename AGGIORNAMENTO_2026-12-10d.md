# Aggiornamento del 10/12/2026 d – Toscana: L.R. 35/2026 sulle aree idonee nella Valutazione vincoli FV

Richiesta di Paolo del 10/12/2026 (22:31 «verifichiamo se siamo aggiornati», 22:35 «anche le regole sulla mappa»). Ramo
**`claude/2026-12-10-toscana-aree-idonee`** (da `main` = `99545c1`, merge della #60), **solo pushato**: niente pull
request, versione del sito e voce di Novità finché Paolo non dà il via (regola del 20/11). Al via Claude apre la pull
request, prepara versione, Novità, file per gli agenti e il collegamento compilato della release, e li scrive qui.

## 1. Cosa contiene

La **L.R. Toscana 3/12/2026 n. 35** (BURT n. 69 del 09/12/2026, parte prima:
https://www.regione.toscana.it/documents/d/guest/parte-i-n-69-del-09-12-2026) è in vigore dal **10/12/2026**; EuGEnio la
dava ancora per «approvata, non pubblicata». Fase 18 (`fase18-fv-vincoli/README.md`, § «Toscana – L.R. 35/2026»):

1. **Tre strati nuovi** della Regione Toscana, CC BY 4.0 (`fv_vincoli/regioni/toscana.py`, registro): strade regionali a
   doppia carreggiata (FI-PI-LI), ferrovie in esercizio, siti con procedimento di bonifica attivo (SISBON, punti).
2. **Regole** in `regole_idonee.toml`: fasce di 300 m da strade regionali a doppia carreggiata e ferrovie (oltre 5 MW
   «da verificare» per gli edifici residenziali entro 150 m), 200 m dai siti in bonifica, CER, agrivoltaico fino a 20 MW,
   soglie della SAU in ettari (con la SAU ISTAT 2020 per comune), informazioni su quadro SAU, fasce dell'art. 8, altre
   lettere, frazionamento e procedimenti in corso. Tutte al più «idonea da confermare» (Cammini Toscani non controllabili).
3. **Motore** (`idonee.py`): campi `controllo_manuale`, `vincoli`, `soglie_sau`; anche l'Emilia-Romagna ora mostra le
   soglie della SAU in ettari.
4. **Allegati**: Allegato 1 della Toscana dal BURT; quattro voci nuove dell'allegato 2.

Prove (workspace): fase 18 `tests/test_toscana.py` 11 passate, serie della fase 18 317 passate (1 già rotta anche su
`main`, `test_ambiente.py::test_pagine_contate_senza_leggere_il_json`), fase 4 `test_fv_vincoli*.py` 41 passate.
Nessuna modifica alla pagina: gli strati nuovi compaiono da soli (mostrabili).

## 2. Passi (dopo il via di Paolo)

> **Passi da seguire: solo `AGGIORNAMENTO_2026-12-10e.md`** (file unico, 10/12 alle 23:31). Qui sotto resta la spiegazione.

**Via dato il 10/12 alle 23:18: il ramo è unito nella pull request #61** (https://github.com/StatoCritico/eugenio/pull/61),
release `v2026.12.10n`, sito `?v=20261210j`. T1–T3 sono X1–X3 di `AGGIORNAMENTO_2026-12-10c.md`, § 5 (collegamento
compilato della release lì); qui restano T4–T6.

- **T1** – [Browser] Merge della pull request (collegamento qui al via).
- **T2** – [Browser] Release dal collegamento compilato (qui al via).
- **T3** – [Server] Installazione subito (oppure alle 4:40):

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

- **T4** – [Server] Archivi della Toscana (scarica 460 MB dal Geoscopio, qualche minuto; dentro `tmux`):

  ```bash
  tmux new -s toscana
  ```

  poi nella finestra di tmux:

  ```bash
  sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp && cd ~/energia/fase18-fv-vincoli && FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp .venv/bin/python -m fv_vincoli.regioni.toscana scarica --dest /srv/energia/dati/fv_vincoli --tmp /srv/lavoro/fv_vincoli_tmp > ~/toscana.txt 2>&1; tail -20 ~/toscana.txt
  ```

  In fondo deve comparire (numeri del grafo e del SISBON di oggi):

  ```
  "tos_strade_regionali_doppie": 233,
  "tos_ferrovie": 3374,
  "tos_siti_bonifica": 2228
  ```

- **T5** – [Server] Proprietario degli archivi e pulizia dei temporanei (tengono ~1 GB):

  ```bash
  sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli && rm -rf /srv/lavoro/fv_vincoli_tmp/toscana && ls -lh /srv/energia/dati/fv_vincoli/tos_*.sqlite && df -h /
  ```

  Tre file, in tutto circa 2 MB. Chiudi tmux con `exit`.
- **T6** – [Browser] Prova: https://eugenio.statocritico.it/fv-vincoli.html, comune **Cascina**, clic sulla mappa vicino
  alla FI-PI-LI (verso 10,535 E 43,660 N, un campo a meno di 300 m dalla strada), potenza 900 kWp, «Analizza». Atteso in
  «Si può fare?»: **«Area idonea da confermare»** con «Aree entro 300 m dalla rete stradale regionale a doppia
  carreggiata (L.R. Toscana 35/2026 art. 3 c. 1 lett. g)» e, fra le cose da controllare, la fascia dei Cammini Toscani;
  il FV a terra in zona agricola resta non ammesso (serve l'agrivoltaico o una CER). Fra le informazioni le **soglie della
  SAU**: Cascina 4.386 ha, 3 % = 132 ha. Nella relazione PDF, Allegato 1: Toscana «in vigore dal 10/12/2026».

## 3. Aggiornare i dati

Il grafo stradale e ferroviario della Regione è del 2019 (archivio del 10/10/2025); il SISBON è un'estrazione al
31/12/2024. Quando la Regione pubblica edizioni nuove si rifanno T4–T5 (lo scarico riconosce lo stesso file e non lo
riscarica). Quando escono le delibere attuative (calcolo della SAU occupata entro l'08/02/2027) si rivedono la regola
`tos_5_soglie_sau` e il file `sau_istat_2020.csv`.
