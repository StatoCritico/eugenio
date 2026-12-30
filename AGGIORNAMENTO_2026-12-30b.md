# Aggiornamento del 30/12/2026 (b) – Cogenerazione: calcolo in autoconsumo e sei pagine nuove

Ramo `claude/2026-12-25-calcolo-chp` · pull request **@PR@** · release **`v2026.12.30b`** · sito **`?v=20261230b`**. Nessun archivio da costruire,
nessuna libreria nuova, `.env` invariato, nessuna rotta nuova. Pull request, merge e release li fa Claude (via di Paolo, 30/12 alle 21:43).

## Che cosa cambia
- **Calcolo CHP in autoconsumo** (`chp-autoconsumo.html`): quattro schede, foglio Excel con le formule, scheda di fattibilità in PDF e Word.
- **Le altre sei pagine di Cogenerazione** si aprono, sperimentali. I dati GME li carica l'utente e restano nel suo browser.
- **181 cogeneratori** con potenze, rendimenti e fonte, senza costi. Proposte di prezzo dai listini già pubblicati.

## Passi
1. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.30b installata`, `sito ?v=20261230b`.
2. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/chp-autoconsumo.html: premi **Prova con un edificio inventato**, apri **Grafici e risultati** e poi
   **Sintesi e download**. Scarica l'**Excel**.
3. **[PC] Excel**: apri il file, premi **Abilita modifica** e aspetta il ricalcolo. Atteso: nessun errore nelle celle e gli stessi risultati della pagina.
   Scarica anche la scheda in **Word** e aprila.
4. **[Browser]** Nella scheda **Valori** premi **Riempi dai listini**: devono comparire i prezzi con fonte e data. È la prima prova con i listini veri.
5. **[Browser]** Se hai un file di prezzi scaricato dal GME, caricalo nella prima scheda alla voce **Carica i prezzi scaricati dal GME**. Il lettore è stato
   provato solo con file inventati: se non lo legge, dimmi il nome del file e le intestazioni delle colonne.
6. **[Browser]** Apri le altre sei voci del menu Cogenerazione.
7. **[PC] Clone allineato** (se il PC è collegato lo fa Claude):
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
Manda a Claude il messaggio d'errore. Lo script torna da solo alla versione di prima se l'installazione non riesce.
