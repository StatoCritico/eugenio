# Aggiornamento del 25/12/2026 e – Il comune si scrive in tutte le pagine

Richiesta di Paolo del 25/12 alle 11:21 («in una nuova pull e pubblica»). Ramo `claude/2026-12-25-scelta-comune-pagine` · pull request
**#82** · release **`v2026.12.25e`** · sito **`?v=20261225e`**. Cambia solo il sito.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/82 → se non è già unita, **Merge pull request** → **Confirm merge**.
2. **[Browser]** https://github.com/StatoCritico/eugenio/releases/tag/v2026.12.25e → se non c'è ancora, release già compilata →
   **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.25e&target=main&title=v2026.12.25e+%E2%80%93+Il+comune+si+scrive+in+tutte+le+pagine&body=Il+comune+si+scrive+in+tutte+le+pagine+con+la+mappa+di+una+regione%0A%0AMigliorato%0A-+Previsioni%2C+Legge+10%2C+Trattamento+aria+e+Stato+della+rete+elettrica%3A+si+scrive+il+nome+del+comune+e+si+sceglie+tra+le+proposte%2C+in+tutta+Italia+e+non+solo+nella+regione+della+mappa.+La+mappa+si+sposta+da+sola%2C+senza+ricaricare+la+pagina.%0A-+Dati+storici%3A+si+aggiungono+scrivendoli+comuni+di+qualunque+regione.%0A-+Previsioni%3A+anche+la+ricerca+dell%27indirizzo+trova+comuni+e+indirizzi+fuori+dalla+regione+della+mappa.%0A%0ASito+%3Fv%3D20261225e
3. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.25e installata`, `Sito aggiornato a ?v=20261225e`.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/legge10.html: scrivi `paler` nel campo Comune e premi **Invio**. La mappa passa
   alla Sicilia e compaiono i dati di Palermo. Prova uguale in https://eugenio.statocritico.it/previsioni.html.
5. **[PC] Clone allineato**:
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
