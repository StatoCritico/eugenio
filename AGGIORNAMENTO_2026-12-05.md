# Aggiornamento del 05/12/2026 – ENTSO-E: lo scarico non si ferma su un mese che non risponde

Release **`v2026.12.05`**, ramo `claude/2026-12-05-entsoe-599`, pull request **#31**. Sito invariato (`?v=20261204a`),
nessuna voce di Novità: è una correzione interna del worker.

Il primo scarico ENTSO-E (passo P5 di `AGGIORNAMENTO_2026-12-04.md`, 05/12 sera) si è fermato con l'email «ENTSO-E ha
risposto 599 per SICI 2022-01». Con il codice della #30 un solo mese che non risponde ferma tutto il giro, ogni giorno.
Ora (dettagli nel README della fase 15, «Errori»):
- 429 e tutte le 5xx (anche 599) si riprovano 3 volte;
- un mese che continua a fallire resta senza file (`falliti`), va nel registro del worker e si riprova al giro dopo;
- il giro si ferma, con l'email, solo con il token rifiutato (401) o dopo 10 richieste fallite di fila.

Prove: fase 15 35 passate (3 nuove), fase 4 `test_terna` 41.

## Pubblicazione e installazione

- **E1** – [Browser] Merge della pull request #31: https://github.com/StatoCritico/eugenio/pull/31
- **E2** – [Browser] Release `v2026.12.05` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.05&target=main&title=v2026.12.05%20%E2%80%93%20ENTSO-E%3A%20lo%20scarico%20non%20si%20ferma%20su%20un%20mese%20che%20non%20risponde&body=%2A%2AENTSO-E%3A%20lo%20scarico%20non%20si%20ferma%20su%20un%20mese%20che%20non%20risponde%2A%2A%20%2805%2F12%2F2026%2C%20correzione%20interna%2C%20sito%20invariato%29%0A%0A-%20Le%20risposte%20429%20e%205xx%20della%20ENTSO-E%20%28anche%20599%29%20si%20riprovano%3B%20un%20mese%20che%20continua%20a%20fallire%20si%20riprova%20il%20giorno%20dopo%20senza%20fermare%20gli%20altri.%0A-%20Email%20solo%20con%20il%20token%20rifiutato%20o%20con%20la%20ENTSO-E%20che%20non%20risponde%20del%20tutto.%0A%0ADopo%20l%27installazione%3A%20passi%20E3%E2%80%93E5%20di%20AGGIORNAMENTO_2026-12-05.md.
- **E3** – [Server] Niente da fare subito: l'aggiornamento automatico delle 4:40 installa la release e il lavoro ENTSO-E
  delle 6:30 riparte dal punto in cui si era fermato. Per installarla subito (va bene anche con la parte B in corso: lo
  script non tocca `.venv` né `/srv/lavoro`; meglio però non durante V7 o V11, che usano molta memoria):

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  Ultima riga: `v2026.12.05`.
- **E4** – [Server, facoltativo, dopo E3] scarico subito invece delle 6:30 (stesso comando di P5):

  ```bash
  cd ~/energia/fase4-server && docker compose exec worker python -c "from servizio import worker as W; import json; e=W.entsoe(); print(json.dumps({k: v for k, v in e.items() if k != 'scaricati'}))" && docker compose exec worker python -c "from servizio import worker as W; print(W.carichi())" | tail -c 300
  ```

  Deve comparire `"falliti": N` (anche 0) e niente `errore`. I mesi falliti sono nel registro del worker:
  `docker compose logs worker | grep "mese non scaricato"`.
- **E5** – [Domani mattina] nessuna email «ENTSO-E: produzione per zona non scaricata». Il numero dei file cresce:
  `ls /srv/energia/dati/entsoe/A75_*.json | wc -l`.
