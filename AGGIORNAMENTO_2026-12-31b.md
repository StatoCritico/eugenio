# Aggiornamento del 31/12/2026 b – Curve con punti e virgole mescolati e ritocchi

Ramo `claude/2026-12-31-curve-e-ritocchi` · pull request **#NUM** (https://github.com/StatoCritico/eugenio/pull/NUM) · release **`v2026.12.31b`** ·
sito **`?v=20261231b`**. Nessun archivio da costruire, nessuna libreria nuova. Server e sito si aggiornano insieme con lo stesso comando.

## Che cosa cambia
- **Curve di carico** (Consumi, FV in autoconsumo, CHP in autoconsumo, CER): un file che mescola punto e virgola decimali si legge bene, con un avviso.
- **Firma con la temperatura**: meno falsi avvisi sui salti di unità.
- **Ore di funzionamento**: con l'anno tipo nomi dei gruppi giusti e tabella BIN su 8.760 ore.
- **Foglio `progetto_UTA.xlsx`**: legenda del diagramma a colori sopra il grafico, numeri interi senza virgola in fondo.
- **Archivio orario di Trattamento aria**: l'aggiornamento notturno riempie anche le ore mancanti degli ultimi 90 giorni.
- **Skill load-curve** da scaricare dal sito: scrive un solo segno decimale.

## Passi
1. **[Browser]** Apri il collegamento già compilato e premi **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.31b&target=main&title=v2026.12.31b+%E2%80%93+Curve+di+carico+lette+bene+anche+con+punti+e+virgole+mescolati&body=Curve+di+carico+lette+bene+anche+con+punti+e+virgole+mescolati%0A%0AMigliorato%0A-+Curve+di+carico+%28Edifici+%E2%80%BA+Consumi%2C+Calcolo+FV+in+autoconsumo%2C+Calcolo+CHP+in+autoconsumo+e+CER+%E2%80%93+Sviluppo+impianti+FV%29%3A+se+il+file+mescola+la+virgola+e+il+punto+come+segno+decimale%2C+i+valori+si+leggono+bene+e+compare+un+avviso.+Prima+una+parte+dei+consumi+poteva+risultare+mille+volte+pi%C3%B9+grande%3A+se+avevi+usato+un+file+cos%C3%AC%2C+ricarica+la+curva.%0A-+Edifici+%E2%80%BA+Consumi%2C+%C2%ABFirma+con+la+temperatura%C2%BB%3A+meno+falsi+avvisi+sui+salti+di+unit%C3%A0+quando+i+consumi+calano+di+colpo+per+le+feste+o+la+stagione.%0A-+Trattamento+aria+%E2%80%BA+Ore+di+funzionamento%3A+con+l%27anno+tipo+i+gruppi+si+chiamano+%C2%ABanno+tipo%C2%BB+e+la+tabella+BIN+conta+le+sue+8.760+ore.%0A-+Trattamento+aria+%E2%80%BA+Progetto+UTA%2C+foglio+Excel%3A+legenda+del+diagramma+pi%C3%B9+chiara+e+numeri+interi+senza+virgola+in+fondo.%0A-+Trattamento+aria%2C+dati+orari%3A+le+ore+mancanti+degli+ultimi+tre+mesi+si+riempiono+da+sole+ogni+notte.%0A%0ASito+%3Fv%3D20261231b%0A
2. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.31b installata`, `Sito aggiornato a ?v=20261231b`.
3. **[Server, facoltativo]** Riempie subito le ore mancanti del 10/11 (altrimenti lo fa il giro della notte):
   ```bash
   cd ~/energia/fase4-server && docker compose exec worker python -m servizio.worker psicro
   ```
   Atteso: una riga con `'buchi':` seguito da un numero maggiore di zero.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/edificio-consumi.html, passo «Firma con la temperatura»: carica il CSV `_15min` di Cervia. Atteso:
   1.353.635 kWh e l'avviso sui segni decimali.
5. **[PC] Clone allineato**:
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
Manda a Claude il messaggio d'errore. Lo script torna da solo alla versione di prima se l'installazione non riesce.
