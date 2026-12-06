# Aggiornamento del 06/12/2026 (c) – Impianti da fonti rinnovabili di Global Energy Monitor (vincoli FV)

> **Stato: pronto sul ramo, NON pubblicato.** Paolo, 06/12 pomeriggio: «preparazione completa, anche idro bio e geo
> energie. ora sto finendo un'altra fase». Ramo **`claude/2026-12-06-gem`** su GitHub, partito da `main` = `1b47c2d`
> (dopo la #33). **Niente pull request, niente release, niente voce di Novità** finché Paolo non dà il via.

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

## 2. Alla pubblicazione (quando Paolo dà il via)

**Claude**: `git fetch`, ripartire dall'ultimo `main` (rebase del ramo), nuova versione del sito (`?v=`), voce di Novità
(«Migliorato: Fotovoltaico › Valutazione vincoli per fotovoltaico a terra: altri impianti da fonti rinnovabili di Global
Energy Monitor»), riga in `EUGENIO_PER_AGENTI.md` (due copie) e `llms.txt` (rotta `impianti-gem`, `impianti_fer`), GEM in
Sitografia, pull request e qui sotto i collegamenti della pull request e della release già compilata.

- **K1** – [Browser] Merge della pull request: *(collegamento da scrivere alla pubblicazione)*
- **K2** – [Browser] Release dal collegamento già compilato: *(da scrivere alla pubblicazione)*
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
