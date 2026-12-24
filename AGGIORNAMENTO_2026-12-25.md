# Aggiornamento del 25/12/2026 – Download anni tipo

Richieste di Paolo del 24/12 (23:28, 23:34, 23:42) e del 25/12 alle 00:06: anno climatico tipico di ogni comune con le stesse
selezioni di Meteonorm, download libero, ultima voce di Clima e meteo, pagina a due metà con la mappa per scegliere il comune.

Ramo `claude/2026-12-24-anno-tipo` · pull request **#78** – https://github.com/StatoCritico/eugenio/pull/78 · release
**`v2026.12.25`** · sito **`?v=20261225a`**. Nessun archivio da costruire e niente da scrivere nel `.env`. L'immagine dell'api
installa una libreria nuova (`pvlib`), quindi l'aggiornamento dura qualche minuto in più. Comprende la `v2026.12.20e` e la
`v2026.12.20f`, se non sono ancora installate.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/78 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.25&target=main&title=v2026.12.25+%E2%80%93+Download+anni+tipo&body=Download+anni+tipo%3A+il+clima+tipico+di+ogni+comune+per+i+programmi+di+simulazione%0A%0ANuovo%0A-+Clima+e+meteo+%E2%80%BA+Download+anni+tipo%3A+un+anno+climatico+tipico+del+comune%2C+ora+per+ora+%28radiazione+solare%2C+temperatura%2C+umidit%C3%A0%2C+vento%29%2C+da+scaricare+liberamente+in+CSV%2C+EPW%2C+TMY3+e+nel+formato+per+PVsyst.+Il+comune+si+sceglie+sulla+mappa.%0A-+Si+possono+scegliere+inclinazione+e+orientamento+dei+moduli%2C+ombra+delle+montagne%2C+periodo+di+partenza%2C+anni+con+poco+o+molto+sole%2C+inverni+freddi+ed+estati+calde%2C+e+il+clima+futuro+secondo+quattro+scenari+dell%27IPCC+fino+al+2090.%0A-+Servizio+sperimentale%3A+il+file+per+PVsyst+non+%C3%A8+ancora+verificato+nel+programma%2C+e+i+valori+possono+differire+di+alcuni+punti+percentuali+da+quelli+di+Meteonorm+perch%C3%A9+i+dati+di+partenza+sono+diversi.%0A%0ASito+%3Fv%3D20261225a+%E2%80%93+pull+request+%2378.
3. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.25 installata`, `Sito aggiornato a ?v=20261225a`.
4. **[Server]** Prova del calcolo e del periodo storico (che legge il clima dal 1940 dalla cartella del sito):
   ```bash
   for q in "inclinazione=30" "periodo=storico"; do curl -s "https://eugenio.statocritico.it/api/anno-tipo/099014?$q" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('comune'), d.get('anni'), d.get('anno'), d.get('note'), d.get('detail',''))"; done
   ```
   Atteso: due righe che iniziano con `Rimini`; nella seconda la temperatura `t` è più bassa della prima. Nelle note non deve
   esserci «Ciclo giornaliero e distribuzione del vento con valori generici». Manda a Claude le due righe.
5. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/anni-tipo.html:
   - a sinistra la mappa dei comuni con la piccola mappa d'Italia, a destra le scelte;
   - clic su un comune, poi **Calcola**: compaiono i pulsanti dei file, le cifre e i due grafici;
   - clic su un'altra regione nella piccola mappa: la mappa cambia e le altre scelte restano;
   - **EPW** e **CSV orario** si scaricano; il CSV si apre in Excel con le colonne separate.
6. **[PC]** Se hai PVsyst: scarica il file **PVsyst**, importalo come file ASCII orario e confronta il totale annuo di radiazione
   globale con quello della pagina. Finché non è fatto, la pagina avvisa che il formato non è verificato.
7. **[PC] Clone allineato**:
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
