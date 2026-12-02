# Fase 18 – Ulteriori contesti del PPTR Puglia per tipo: procedura per il server (02/12/2026)

Ramo `claude/fv18-pptr-ucp`. Cosa cambia: lo strato unico `pug_pptr_ucp` (tutti gli UCP «condiziona») diventa tre strati
secondo le NTA del PPTR: `pug_pptr_ucp_esclude` (esclude / esclude), `pug_pptr_ucp_condiziona` (condiziona / esclude),
`pug_pptr_ucp_segnala` (segnala / segnala). Ricerca e tabella per tipo: `fase18-fv-vincoli/ricerche/UCP_PPTR_Puglia.md`.
Il server non è stato toccato.

Un'azione per passo. Fra U0 e U1 la pagina mostra i tre strati UCP come «non disponibili» per qualche minuto: va bene.

## U0 – Codice aggiornato (server, dopo l'unione del coordinatore)
1. **Server**: `~/energia/fase4-server/aggiorna_da_github.sh` (copia anche `fase18-fv-vincoli` e ricostruisce
   l'immagine dell'api, che contiene il registro e il modulo `regioni/puglia.py`).
2. Deve finire senza «torna indietro»; poi `cat ~/.eugenio_versione` mostra il commit unito.

## U1 – Tre archivi dal vecchio archivio (server, senza rete, 1–3 minuti)
Se sul server c'è già `pug_pptr_ucp.sqlite` (tappa 3b, passo S1):
1. **Server**: `cd /srv/energia/eugenio/fase18-fv-vincoli`
2. **Server**: `ls -la /srv/energia/dati/fv_vincoli/pug_pptr_ucp.sqlite` → deve esistere. Se non c'è, saltare a U2.
3. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.puglia ripartisci-ucp --dest /srv/energia/dati/fv_vincoli`
4. Deve comparire un JSON con tre numeri: `pug_pptr_ucp_esclude` (la gran parte), `pug_pptr_ucp_condiziona`,
   `pug_pptr_ucp_segnala`. Nella prova sul riquadro della Murgia: 1.509, 94, 2 (somma = elementi del vecchio archivio).
5. Saltare U2 e andare a U3.

## U2 – Oppure: scarico nuovo dal SIT (server, 10–30 minuti)
Se il vecchio archivio non c'è, o per prendere l'aggiornamento più recente del PPTR:
1. **Server**: `cd /srv/energia/eugenio/fase18-fv-vincoli`
2. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.puglia scarica --dest /srv/energia/dati/fv_vincoli --solo pug_pptr_ucp`
   (il vecchio id vale ancora e costruisce i tre archivi con un solo scarico).
3. Deve comparire un JSON con un numero per ciascuno dei tre id. Un «errore: …» su uno strato: rilanciare il passo 2.
4. Nel log, una riga «ulteriore contesto «…» non classificato» vuol dire che la Regione ha aggiunto un tipo nuovo: va
   nell'archivio «condiziona»; mandare il nome al coordinatore (va letto nelle NTA e aggiunto alla tabella).

## U3 – Controllo e pulizia (server)
1. **Server**: `ls -la /srv/energia/dati/fv_vincoli/pug_pptr_ucp_*.sqlite` → tre file di proprietà 1000:1000 (se no:
   `sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/pug_pptr_ucp_*.sqlite`).
2. **Server**: `sqlite3 /srv/energia/dati/fv_vincoli/pug_pptr_ucp_esclude.sqlite "SELECT tipo, COUNT(*) FROM elementi GROUP BY tipo"`
   → righe «UCP – Versanti», «UCP – Prati e pascoli naturali», «UCP – Siti di rilevanza naturalistica», … e nessuna
   «UCP – Citta consolidata» o «UCP – Doline».
3. **Server**: spostare il vecchio archivio (non è più nel registro):
   `sudo mv /srv/energia/dati/fv_vincoli/pug_pptr_ucp.sqlite /srv/lavoro/fv_vincoli_tmp/`

## U4 – Prova (browser, server)
L'api legge gli archivi a ogni richiesta: non serve riavviarla.
1. **Browser**: https://eugenio.statocritico.it/api/fv-vincoli/info → negli strati ci sono `pug_pptr_ucp_esclude`
   (`"effetto": "esclude"`, `"origine_effetto": "legge"`; prima del 02/12/2026 `"vieta": true`), `pug_pptr_ucp_condiziona`, `pug_pptr_ucp_segnala`, tutti con
   `"pronto": true`, e **non** c'è `pug_pptr_ucp`.
2. **Server**: `cd /srv/energia/eugenio/fase18-fv-vincoli && sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli analizza --particella A225:_:123:15 --wfs --centro 16.521,40.850 --potenza 900 --cer --comune-istat 072004 > /srv/lavoro/fv_vincoli_tmp/prova_ucp.json`
3. Nel file, fra gli `esiti`: `pug_pptr_ucp_esclude` con `"esito": "interferenza"`, `"effetto": "esclude"` e la nota
   «Contesti: Siti di rilevanza naturalistica (NTA art. 73 …); Aree di rispetto dei boschi (NTA art. 63 …)»; il giudizio
   è «non fattibile».
4. **Browser**: pagina Fotovoltaico › Valutazione vincoli, Altamura foglio 123 particella 15, 900 kWp: fra gli esiti del
   paesaggio compare «PPTR Puglia – ulteriori contesti dove gli impianti FER non sono ammissibili» con l'area esclusa
   nel retino cumulativo.
5. **Server**: `rm -f /srv/lavoro/fv_vincoli_tmp/prova_ucp.json` e, se la prova è andata bene,
   `rm -f /srv/lavoro/fv_vincoli_tmp/pug_pptr_ucp.sqlite`

## U5 – Aggiornamenti
- Con il PPTR (ogni 3 mesi, passo S1 della tappa 3b): lo scarico completo costruisce già i tre archivi.
- A ogni nuovo tipo di contesto segnalato al passo U2.4, o a ogni variante delle NTA o dell'elaborato 4.4.1: rivedere la
  tabella `UCP_CONTESTI` di `regioni/puglia.py` e `ricerche/UCP_PPTR_Puglia.md`.
