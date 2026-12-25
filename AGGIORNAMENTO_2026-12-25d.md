# Aggiornamento del 25/12/2026 d – Download anni tipo: il comune si scrive

Richiesta di Paolo del 25/12 alle 11:02. Ramo `claude/2026-12-25-scelta-comune` · pull request **#81** · release **`v2026.12.25d`** ·
sito **`?v=20261225d`**. Cambia solo il sito.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/81 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.25d&target=main&title=v2026.12.25d+%E2%80%93+Anni+tipo%3A+il+comune+si+scrive&body=Download+anni+tipo%3A+il+comune+si+scrive%0A%0AMigliorato%0A-+Clima+e+meteo+%E2%80%BA+Download+anni+tipo%3A+si+scrive+il+nome+del+comune+e+si+sceglie+tra+le+proposte%2C+in+tutta+Italia+e+non+solo+nella+regione+della+mappa.+La+mappa+si+sposta+da+sola+e+le+altre+scelte+restano.%0A%0ASito+%3Fv%3D20261225d
3. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.25d installata`, `Sito aggiornato a ?v=20261225d`.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/anni-tipo.html: con la mappa sull'Emilia-Romagna scrivi `paler` nel campo
   Comune. Compare «Palermo (PA) Sicilia»: premi **Invio** e la mappa passa alla Sicilia. Scrivi `rom` e premi **Esc**: torna Palermo.
5. **[PC] Clone allineato**:
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
