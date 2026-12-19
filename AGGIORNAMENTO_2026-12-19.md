# Aggiornamento del 19/12/2026 – tabella delle alternative idroelettriche compatta

Richiesta di Paolo del 19/12 alle 10:24, dopo la prova su Bardi: in Rinnovabili › Opportunità idroelettriche la tabella
delle alternative veniva con una riga e poi un blocco vuoto, perché tutto il testo stava nell'ultima colonna dei motivi; e
per scegliere un'alternativa e arrivare ad «Approfondisci» bisognava scorrere fino in fondo senza saperlo.

Cosa cambia (solo il sito, nessun passo sul server oltre all'aggiornamento):

- colonna **Motivi** con i soli codici H1–H11 dei controlli non «ok», colorati per esito (rosso esclude, arancio
  condiziona, giallo da verificare, bordato dato non disponibile), legenda sotto la tabella;
- **clic** su una riga: si apre sotto la riga il dettaglio con i motivi per esteso (un altro clic lo chiude);
  **doppio clic** (o Invio): sceglie l'alternativa; nel dettaglio anche il pulsante «Scegli e apri la scheda» (telefono);
- scelta un'alternativa (dalla tabella o dalla mappa) un **riquadro in basso a destra** «Vai alla scheda ↓» porta alla
  scheda con i dati e il pulsante **Approfondisci**; si chiude da solo dopo 10 secondi o con ×;
- nel componente comune delle tabelle (`tabella_ordinabile.js`) le opzioni `dettaglio`, `suDoppioClic`, `chiave`: le
  altre pagine (Edifici pubblici) non cambiano.

Pull request: **#69** – https://github.com/StatoCritico/eugenio/pull/69 · release **`v2026.12.19`** · sito **`?v=20261219a`**.
Prove: fase 5 69 + 1 saltata; nel browser Opportunità idroelettriche e menu 9, Edifici pubblici 6.

## Passi

1. **[Browser]** Apri https://github.com/StatoCritico/eugenio/pull/69 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Apri il collegamento già compilato della release e premi **Publish release**:
   LINK_RELEASE
3. **[Server]** Aggiornamento:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Aggiornamento da v2026.12.18d a v2026.12.19`, `Release v2026.12.19 installata`, `Sito aggiornato a ?v=20261219a`.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/idro.html → **Bardi** → **Analizza**: nella tabella la colonna
   «Motivi» ha i codici colorati e le righe sono basse; un clic su una riga apre i motivi per esteso; un doppio clic
   compare il riquadro «Vai alla scheda ↓» in basso a destra; premendolo si arriva alla scheda con **Approfondisci**.
5. **[PC] Clone allineato**: in `C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio`
   ```powershell
   git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
