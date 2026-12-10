# Aggiornamento del 10/12/2026 e – pull request #61 (Modelli 3D e Toscana): cosa fare, in ordine

Unico file da seguire per la #61 (sostituisce, per questi passi, il § 5 di `AGGIORNAMENTO_2026-12-10c.md` e il § 2 di
`AGGIORNAMENTO_2026-12-10d.md`, che restano solo come spiegazione). Contiene i tetti leggibili dall'alto in Modelli 3D e
le aree idonee della L.R. Toscana 35/2026. Release **`v2026.12.10n`**, sito **`?v=20261210j`**.

- **Pull request #61**: https://github.com/StatoCritico/eugenio/pull/61
- **Release** (collegamento compilato): https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.10n&target=main&title=v2026.12.10n%20%E2%80%93%20Modelli%203D%3A%20tetti%20a%20falde%20pi%C3%B9%20leggibili%3B%20aree%20idonee%20della%20Toscana&body=%23%23%20Modelli%203D%3A%20tetti%20a%20falde%20pi%C3%B9%20leggibili%3B%20aree%20idonee%20della%20Toscana%0A%0A%23%23%23%20Migliorato%0A-%20Fotovoltaico%20%E2%80%BA%20Valutazione%20vincoli%20per%20fotovoltaico%20a%20terra%3A%20in%20Toscana%20le%20aree%20idonee%20della%20nuova%20L.R.%2035%2F2026%20%28in%20vigore%20dal%2010%2F12%2F2026%29%3A%20fasce%20di%20300%20m%20da%20strade%20regionali%20a%20doppia%20carreggiata%20e%20ferrovie%2C%20200%20m%20dai%20siti%20in%20bonifica%2C%20soglie%20della%20superficie%20agricola%20mostrate%20in%20ettari%20per%20comune%2C%20verifiche%20da%20fare%20nell%27allegato%20della%20relazione.%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20le%20falde%20dei%20tetti%20hanno%20i%20contorni%20segnati%20%28colmi%2C%20displuvi%20e%20gronde%29%20e%20un%20chiaroscuro%20fisso%20secondo%20l%27orientamento%2C%20cos%C3%AC%20si%20leggono%20anche%20guardando%20dall%27alto%20e%20col%20sole%20a%20mezzogiorno.%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20i%20tetti%20stimati%20dal%20rilievo%20compaiono%20subito%20anche%20nelle%20zone%20misurate%20da%20poco%20%28prima%2C%20in%20qualche%20zona%2C%20si%20vedevano%20piani%20fino%20al%20giorno%20dopo%29.%0A%0ASito%3A%20versione%20%60%3Fv%3D20261210j%60.%20Procedure%3A%20%60AGGIORNAMENTO_2026-12-10c.md%60%2C%20%C2%A7%205%2C%20e%20%60AGGIORNAMENTO_2026-12-10d.md%60%20%28archivi%20della%20Toscana%29.

## 1. [browser] Merge
Apri https://github.com/StatoCritico/eugenio/pull/61 → **Merge pull request** → **Confirm merge**.
Deve comparire «Pull request successfully merged and closed».

## 2. [browser] Release
Apri il collegamento compilato qui sopra → **Publish release**. Deve comparire la pagina della release `v2026.12.10n`.

## 3. [server] Installazione
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi: `Sito aggiornato a ?v=20261210j` e `Release v2026.12.10n installata`.

## 4. [server] Archivi della Toscana (scarico di 460 MB dal Geoscopio, qualche minuto)
Apri tmux:
```bash
tmux new -s toscana
```
poi nella finestra di tmux:
```bash
sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp && cd ~/energia/fase18-fv-vincoli && FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp .venv/bin/python -m fv_vincoli.regioni.toscana scarica --dest /srv/energia/dati/fv_vincoli --tmp /srv/lavoro/fv_vincoli_tmp > ~/toscana.txt 2>&1; tail -20 ~/toscana.txt
```
In fondo deve comparire:
```
"tos_strade_regionali_doppie": 233,
"tos_ferrovie": 3374,
"tos_siti_bonifica": 2228
```
Se la connessione cade: `tmux attach -t toscana`.

## 5. [server] Proprietario degli archivi e pulizia
Sempre nella finestra di tmux:
```bash
sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli && rm -rf /srv/lavoro/fv_vincoli_tmp/toscana && ls -lh /srv/energia/dati/fv_vincoli/tos_*.sqlite && df -h /
```
Devono comparire tre file `tos_*.sqlite`, in tutto circa 2 MB. Poi chiudi tmux con `exit`.

## 6. [browser] Modelli 3D da Padova (finestra anonima nuova)
https://eugenio.statocritico.it/modelli3d.html, comune **Padova**, centro, zoom 17, **Genera il 3D**; poi guarda dall'alto
(tasto destro e trascina finché la vista è verticale). Ogni falda deve avere i bordi segnati e le falde rivolte a
nord-ovest devono essere più chiare di quelle rivolte a sud-est.

## 7. [browser] Toscana a Cascina
https://eugenio.statocritico.it/fv-vincoli.html, comune **Cascina**, clic sulla mappa vicino alla FI-PI-LI (verso 10,535 E
43,660 N, un campo a meno di 300 m dalla strada), potenza 900 kWp, **Analizza**. Atteso in «Si può fare?»: **«Area idonea
da confermare»** con «Aree entro 300 m dalla rete stradale regionale a doppia carreggiata (L.R. Toscana 35/2026 art. 3
c. 1 lett. g)» e, fra le cose da controllare, la fascia dei Cammini Toscani. Fra le informazioni le **soglie della SAU**:
Cascina 4.386 ha, 3 % = 132 ha. Nella relazione PDF, Allegato 1: Toscana «in vigore dal 10/12/2026».

## 8. [PC] Copia locale allineata
Lo faccio io dall'app desktop (con `RIEPILOGO.md` e `DA_FARE.md` del Project) se la cartella è collegata; altrimenti in
PowerShell:
```powershell
cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git switch main; git pull --ff-only
```
Cosa aspettarsi: `Fast-forward` e, con `git log --oneline -1`, il merge della #61.

Se qualcosa va male: mandami le righe che compaiono (per il passo 4 `tail -40 ~/toscana.txt`).
