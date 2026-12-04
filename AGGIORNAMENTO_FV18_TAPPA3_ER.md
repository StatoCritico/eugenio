# Fase 18, tappa 3a – strati dell'Emilia-Romagna: procedura per il server (01/12/2026)

Archivi regionali dell'Emilia-Romagna per la pagina **Fotovoltaico › Valutazione vincoli per fotovoltaico a terra**
(modulo `fase18-fv-vincoli/fv_vincoli/regioni/emilia_romagna.py`, dettagli nella sezione «Emilia-Romagna (tappa 3a)» di
`fase18-fv-vincoli/README.md`). Tutte le fonti sono CC BY 4.0. Il DBTR (strade, ferrovie, cimiteri, aeroporti, linee
elettriche) **non** ha archivi: l'api lo interroga dal vivo. Un'azione per passo; «server» = terminale SSH sul server.

Prima: il ramo della fase 18 con la tappa 3a deve essere già sul server (aggiornamento da GitHub del coordinatore) e il
venv della fase 18 deve esistere (`/srv/energia/venv-fv18`, sezione «Strati ambiente e paesaggio» del README). Il percorso
del repository sotto è `/srv/energia/eugenio`: se sul server è un altro, usare quello.

## R1 – cartelle (server)

```bash
sudo mkdir -p /srv/lavoro/fv_vincoli_tmp/er /srv/energia/dati/fv_vincoli
sudo chown 1000:1000 /srv/lavoro/fv_vincoli_tmp/er /srv/energia/dati/fv_vincoli
```
Deve comparire: nessun messaggio.

## R2 – controllo del modulo (server)

```bash
cd /srv/energia/eugenio/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.emilia_romagna elenco
```
Deve comparire: un JSON con 40 «strati», 3 «ausiliari» (`er_comuni`, `er_uom`, `er_ms_comuni`) e 5 «dal_vivo».

## R3 – prova su un riquadro piccolo (server, ~5 minuti)

```bash
cd /srv/energia/eugenio/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.emilia_romagna costruisci \
  --dest /srv/lavoro/fv_vincoli_tmp/er/prova --tmp /srv/lavoro/fv_vincoli_tmp/er/tmp_prova --bbox 12.38 43.96 12.62 44.08
```
Deve comparire: un JSON con, per ogni strato, «elementi» (anche 0 per montagne, parchi, zone umide, fasce PAI, RIR) e
nessun «errore». Se uno strato ha «errore», annotare il testo e passare comunque al passo R4 (gli altri vanno avanti).
Poi: `rm -rf /srv/lavoro/fv_vincoli_tmp/er/prova /srv/lavoro/fv_vincoli_tmp/er/tmp_prova`.

## R4 – tutta la regione (server, 1–2 ore; ~1,5 GB temporanei, ~1 GB di archivi)

```bash
cd /srv/energia/eugenio/fase18-fv-vincoli && nohup /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.emilia_romagna scarica \
  --dest /srv/energia/dati/fv_vincoli --tmp /srv/lavoro/fv_vincoli_tmp/er > /srv/lavoro/fv_vincoli_tmp/er.json 2> /srv/lavoro/fv_vincoli_tmp/er.log &
```
Gli zip del PTPR che la fase 17 ha già in `/srv/energia/dati/vincoli/` si leggono da lì (non si riscaricano). L'uso del
suolo 2023 si scarica a tessere di 10 km (~300 richieste): se si interrompe, rilanciare lo stesso comando con `--tieni`
aggiunto e le tessere già scaricate restano.

## R5 – controllo (server, alla fine di R4)

```bash
cat /srv/lavoro/fv_vincoli_tmp/er.json | grep -c errore ; ls -la /srv/energia/dati/fv_vincoli/er_*.sqlite | wc -l
```
Deve comparire `0` errori. Il numero di file è cresciuto con gli strati aggiunti dopo (non è più 43): dal
04/12/2026 controllare che ci sia `er_natura2000.sqlite` (`ls /srv/energia/dati/fv_vincoli/er_natura2000.sqlite`). Se ci sono errori, rifare solo quegli strati: `… regioni.emilia_romagna scarica --solo <id> <id> …`.

## R6 – proprietario (server)

```bash
sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/er_*.sqlite && rm -rf /srv/lavoro/fv_vincoli_tmp/er
```

## R7 – prova dall'api (browser)

Aprire la pagina Valutazione vincoli FV, cercare la particella Verucchio (L797) foglio 9 particella 348, potenza 300 kWp,
CER spuntata. Deve comparire, tra i vincoli: «Pericolosità di alluvione P2 … PGRA vigente, Autorità di bacino del Po» su
tutto il terreno, «Capacità d'uso … classe II», «Strade e fasce di rispetto stradale (DBTR)»; e **non** gli strati ISPRA
delle alluvioni (sostituiti). Per un terreno fuori regione nessuno strato «er_» deve comparire.

## R8 – DBTR dal vivo (solo se crea problemi)

Se il WMS regionale è lento o non risponde, spegnerlo aggiungendo `FV_VINCOLI_DBTR=0` alle variabili d'ambiente dell'api
(gli esiti DBTR diventano «non disponibile» con il motivo) e riavviare l'api come di consueto.

## Aggiornamenti

Una volta l'anno (aprile, dopo il nuovo catasto incendi) e a ogni nuova edizione delle fonti: ripetere R4–R6. Per i soli
incendi: `… regioni.emilia_romagna scarica --solo er_incendi`.
