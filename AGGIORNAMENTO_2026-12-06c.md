# Aggiornamento del 06/12/2026 (c) – Impianti da fonti rinnovabili di Global Energy Monitor (vincoli FV)

> **Stato (07/12, 18:55): via di Paolo («pubblichiamo questa release»), pull request #41 aperta.** Ramo
> **`claude/2026-12-06-gem`** riportato su `main` = `8b8d2fc` (dopo la #40). Release **`v2026.12.07h`**, versione del sito
> **`20261207b`**, voce di Novità, GEM in Sitografia, file per gli agenti. Solo GEM: l'Atlante meteo resta sul suo ramo.

## 1. Che cosa c'è

GEM ha mandato il 06/12 lo zip dei tracker (richiesta del 04/12). Nella **Valutazione vincoli per fotovoltaico a terra**:

- **«Cosa c'è intorno?»**: nuova tabella «Altri impianti da fonti rinnovabili» per fascia (eolico in esercizio e in
  progetto, idroelettrico, bioenergia, geotermia; numero · MW) e i più vicini, con l'attribuzione di GEM (CC BY 4.0); una
  riga nella risposta alla domanda e l'esito dello strato `gem_impianti` (gruppo «cumulo», informativo).
- **Concorrenza sulla rete**: GEM è la quarta fonte dei progetti FV in iter (progetti da 20 MW in su, annunciati, in
  pre-costruzione o in costruzione): colonna «GEM» e candidato nel massimo per comune.
- **Mappa**: casella «Altri impianti rinnovabili – GEM», cerchi colorati per fonte (bordo scuro = in progetto), rotta
  `POST /api/fv-vincoli/impianti-gem`.
- **Relazione PDF** e **CSV dei numeri** con le stesse tabelle.
- Scartati: posizioni «segnaposto» (più progetti diversi sullo stesso punto approssimato: 1.094, quasi tutte FV in
  esercizio), annullati e dismessi, FV in esercizio di GEM (lo misurano già OSM e TZ-SAM). Le 34 righe del solare con
  «TZ ID» (CC BY-NC 4.0) stanno nell'archivio separato `gem_fv_tz.sqlite`, fuori dai numeri.

Dettagli: README della fase 18, § «Altri impianti da fonti rinnovabili – Global Energy Monitor».
Prove: fase 18 `test_gem.py` (6) e tutte le altre (240 passate; le 3 di `test_er.py` falliscono già su `main` per la
libreria mancante); fase 4 `test_fv_vincoli*.py` (37, con le 2 nuove di `test_fv_vincoli_gem.py`); fase 5
`test_fv_vincoli_browser.py` e `test_fv_vincoli_t5_browser.py` (9), `test_costruisci_pagine.py`.

## 2. Pubblicazione

Fatto da Claude il 07/12: rebase sull'ultimo `main`, versione `20261207b`, Novità, Sitografia, `EUGENIO_PER_AGENTI.md` (due
copie) e `llms.txt`. Prove: fase 18 246 passate (le 3 note di `test_er.py` fuori), fase 4 `test_fv_vincoli*` 35, fase 5
pagine, agenti e vincoli nel browser (una prova del browser a volte fallisce con tutta la serie, da sola passa).

- **K1** – [Browser] Merge della pull request #41: https://github.com/StatoCritico/eugenio/pull/41
- **K2** – [Browser] Release `v2026.12.07h` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07h&target=main&title=v2026.12.07h%20%E2%80%93%20Gli%20altri%20impianti%20rinnovabili%20intorno%20al%20terreno&body=%2A%2AGli%20altri%20impianti%20rinnovabili%20intorno%20al%20terreno%2A%2A%20%2807%2F12%2F2026%2C%20sito%2020261207b%29%0A%0AMigliorato%0A-%20Fotovoltaico%20%E2%80%BA%20Valutazione%20vincoli%20per%20fotovoltaico%20a%20terra%3A%20in%20%C2%ABCosa%20c%27%C3%A8%20intorno%3F%C2%BB%20compaiono%20anche%20i%20parchi%20eolici%20e%20le%20centrali%20idroelettriche%2C%20a%20bioenergia%20e%20geotermiche%20vicine%20al%20terreno%2C%20per%20fascia%20di%20distanza%2C%20con%20i%20pi%C3%B9%20vicini%20in%20elenco%20e%20uno%20strato%20da%20accendere%20sulla%20mappa.%20I%20dati%20sono%20di%20Global%20Energy%20Monitor%20%28CC%20BY%204.0%29.%0A-%20Fotovoltaico%20%E2%80%BA%20Valutazione%20vincoli%20per%20fotovoltaico%20a%20terra%3A%20la%20concorrenza%20sulla%20rete%20conta%20anche%20i%20grandi%20progetti%20fotovoltaici%20%28da%2020%20MW%20in%20su%29%20annunciati%20o%20in%20costruzione%20censiti%20da%20Global%20Energy%20Monitor.%20Le%20stesse%20tabelle%20sono%20nella%20relazione%20PDF%20e%20nel%20file%20dei%20numeri.%0A%0ADopo%20l%27installazione%3A%20passi%20K4%E2%80%93K8%20di%20AGGIORNAMENTO_2026-12-06c.md%20%28archivi%20di%20Global%20Energy%20Monitor%20sul%20server%29.
- **K3** – [Server] Installazione subito (oppure alle 4:40):

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

## 3. Archivi sul server (dopo K3)

- **K4** – [PC, PowerShell] Copia dello zip di GEM sul server (lo zip che hai mandato a Claude il 06/12; cambia il
  percorso se l'hai salvato altrove):

  ```powershell
  ssh eugenio "mkdir -p /srv/lavoro/fv_vincoli_tmp/gem"
  scp "$env:USERPROFILE\Downloads\gem-data.zip" eugenio:/srv/lavoro/fv_vincoli_tmp/gem/gem-data.zip
  ```

  Se `mkdir` dice «Permission denied»: `ssh eugenio "sudo mkdir -p /srv/lavoro/fv_vincoli_tmp/gem && sudo chown -R ubuntu:ubuntu /srv/lavoro/fv_vincoli_tmp"`.
- **K5** – [Server] Pacchetto per leggere i file Excel nel venv della fase 18 (pochi secondi):

  ```bash
  cd ~/energia/fase18-fv-vincoli && .venv/bin/pip install -q "openpyxl>=3.1" && .venv/bin/python -c "import openpyxl; print('ok')"
  ```

  Deve comparire `ok`.
- **K6** – [Server] Costruzione dei due archivi (circa 20–40 s):

  ```bash
  sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
  cd ~/energia/fase18-fv-vincoli && .venv/bin/python -m fv_vincoli.gem costruisci --sorgente /srv/lavoro/fv_vincoli_tmp/gem/gem-data.zip --dati /srv/energia/dati/fv_vincoli > ~/gem.txt 2>&1; tail -40 ~/gem.txt
  ```

  In fondo deve comparire `"gem_impianti": 1895` e `"gem_fv_tz": 34` (con lo zip del 06/12) e `"segnaposto": 1094`.
- **K7** – [Server] Proprietario degli archivi e pulizia:

  ```bash
  sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli && rm -f /srv/lavoro/fv_vincoli_tmp/gem/gem-data.zip && ls -lh /srv/energia/dati/fv_vincoli/gem_*.sqlite
  ```

  Due file, `gem_impianti.sqlite` (qualche MB) e `gem_fv_tz.sqlite` (piccolo). Lo zip resta sul PC.
- **K8** – [Browser] Prova: https://eugenio.statocritico.it/fv-vincoli.html, un terreno vicino a Troia (FG) (clic sulla
  mappa verso 15,31 E 41,36 N), «Analizza»: in «Cosa c'è intorno?» la tabella «Altri impianti da fonti rinnovabili» con
  circa 26 parchi eolici entro 20 km; accesa la casella «Altri impianti rinnovabili – GEM» compaiono i cerchi blu.

Aggiornamento dei dati: a ogni nuova edizione dei tracker si richiede il file a GEM col modulo del sito e si rifanno K4–K7
(i nomi dei file nuovi si riconoscono da soli).
