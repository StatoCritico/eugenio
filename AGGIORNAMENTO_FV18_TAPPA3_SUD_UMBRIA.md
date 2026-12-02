# Fase 18, tappa 3b – Basilicata, Puglia, Umbria: procedura per il server (01/12/2026)

Ramo `claude/fv18-tappa-t3b`. Cosa c'è: adattatori regionali `fase18-fv-vincoli/fv_vincoli/regioni/` (Puglia,
Basilicata, Umbria), convenzione di registro `regione` / `sostituisce`, regole della L.R. Puglia 26/2026 e dell'Umbria.
Ricerca: `fase18-fv-vincoli/ricerche/T3b_basilicata_puglia_umbria.md`. Il server non è stato toccato.

Si parte con il codice aggiornato sul server (`aggiorna_da_github.sh`, dopo l'unione del coordinatore) e con il venv
della fase 18 (`/srv/energia/venv-fv18`, sezione «Strati ambiente e paesaggio» del README della fase). Un'azione per passo.

## S1 – Puglia: scarico e costruzione (server)
1. **Server**: `cd /srv/energia/eugenio/fase18-fv-vincoli`
2. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.puglia scarica --dest /srv/energia/dati/fv_vincoli`
   (tutta la regione: 20–60 minuti; il PPTR ha ~60 strati e il servizio a volte chiude la connessione, le chiamate si
   ripetono da sole).
3. Deve comparire un JSON con un numero di elementi per ogni id `pug_…`; un «errore: …» su uno strato non ferma gli
   altri: si rilancia solo quello con `--solo <id>`.
4. **Server**: `ls -la /srv/energia/dati/fv_vincoli/pug_*.sqlite` → 14 file di proprietà 1000:1000 (dal 02/12/2026 gli UCP sono tre archivi `pug_pptr_ucp_*`) (se no:
   `sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/pug_*.sqlite`). Peso atteso: PPTR UCP ~150–300 MB, PPTR 142
   ~50–100 MB, gli altri pochi MB.

## S2 – Basilicata: controllo dei servizi della RSDI (server)
1. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.basilicata capabilities > /srv/lavoro/fv_vincoli_tmp/rsdi_capabilities.json`
2. Aprire il file: per `…/ppr/ows` deve comparire l'elenco dei typeName (`ppr:beni_paesaggistici_136`, …). Se compare
   «errore» la RSDI non risponde neanche dal server: fermarsi e segnalarlo (dal workspace dava 503).
3. Se i nomi sono diversi da quelli della tabella in `regioni/basilicata.py`, mandare il file al coordinatore: le parole
   chiave di ripiego li ritrovano quasi sempre, ma va controllato.

## S3 – Basilicata: scarico e costruzione (server)
1. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.basilicata scarica --dest /srv/energia/dati/fv_vincoli`
2. Deve comparire un JSON con il numero di elementi per `bas_ppr_*`, `bas_sin`, `bas_capacita_uso_suoli`. `bas_sin` e
   `bas_capacita_uso_suoli` possono dare «nessun typeName trovato»: va bene (il catalogo ha solo il WMS), lo strato resta
   «non disponibile».
3. **Server**: incendi della Basilicata dell'agente B: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.strati_rischi scarica --solo incendi_regionali`
   → nell'uscita `incendi_regionali` con un numero; nella tabella info dell'archivio `regioni` deve contenere «Basilicata».

## S4 – Umbria: indirizzo del servizio (browser, poi server)
1. **Browser** (PC): aprire https://siat.regione.umbria.it/webgisimpfer, strumenti per sviluppatori (F12) → scheda
   Rete, accendere lo strato «Aree idonee» e copiare l'indirizzo delle richieste (`…/MapServer/export` o `…/wms?`).
2. Nella stessa pagina cercare le note legali o le condizioni d'uso: annotare la **licenza** (se non c'è, resta «da
   verificare» e lo strato si usa solo per le elaborazioni).
3. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.umbria strati --url <indirizzo fino a …/MapServer>`
   (per un WMS/WFS di GeoServer: `--tipo wfs --url <…/ows>`) → elenco degli strati; devono esserci nomi con «idone» e
   «accelera».
4. **Server**: `sudo -u '#1000' FV_UMBRIA_URL=<indirizzo> /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.umbria scarica --dest /srv/energia/dati/fv_vincoli`
   → `umb_aree_idonee` e `umb_zone_accelerazione` con un numero di elementi.
5. Se il servizio espone solo immagini (nessun «query» o WFS): fermarsi; lo strato resta «non disponibile» e si scrive
   alla Regione (proposta nel resoconto).

## S5 – Prova (server)
1. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli analizza --particella A225:_:123:15 --wfs --centro 16.521,40.850 --potenza 900 --cer --comune-istat 072004 > /srv/lavoro/fv_vincoli_tmp/prova_murgia.json`
2. Nel file, negli `esiti`: ci sono `pug_pptr_bp_142`, `pug_pptr_ucp_esclude` (dal 02/12/2026 gli UCP sono tre strati, vedi `AGGIORNAMENTO_FV18_UCP.md`) e **non** c'è `paesaggio_142_acque` (sostituito);
   nell'`idoneita` compare la regola `pug_stazioni_300` con «L.R. Puglia 24/11/2026 n. 26».
3. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli analizza --particella D547:_:66:220 --wfs --centro 16.403,40.473 --potenza 900 --comune-istat 077008 > /srv/lavoro/fv_vincoli_tmp/prova_ferrandina.json`
4. Negli `esiti` ci sono i `bas_ppr_*` (o, se S3 non è riuscito, i nazionali `paesaggio_*` con la nota «Si usano gli
   strati nazionali»); nessun `pug_*`.
5. **Server**: `rm -f /srv/lavoro/fv_vincoli_tmp/prova_*.json /srv/lavoro/fv_vincoli_tmp/rsdi_capabilities.json`

## S6 – Aggiornamenti
- PPTR, PAI e censimento FER della Puglia: ogni 3 mesi (S1). Incendi della Puglia: ogni anno. Basilicata: ogni 6 mesi.
- Umbria: a ogni aggiornamento del WebGIS e dopo la sentenza della Corte costituzionale sulla L.R. 7/2025.
