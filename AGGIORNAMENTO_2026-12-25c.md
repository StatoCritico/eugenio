# Aggiornamento del 25/12/2026 c – Pioggia e neve riportate alle quantità misurate

Richiesta di Paolo del 25/12 alle 09:37. Ramo `claude/2026-12-25-pioggia-neve` · pull request **#80** · release **`v2026.12.25c`** ·
sito **`?v=20261225c`**. Nessun archivio da costruire, nessuna libreria nuova, `giornaliero.parquet` non si tocca. Dopo l'aggiornamento
cambiano pioggia e neve degli anni passati in Dati storici, Atlante meteo e anni tipo. Previsioni dei consumi e dati orari no.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/80 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.25c&target=main&title=v2026.12.25c+%E2%80%93+Pioggia+e+neve+pi%C3%B9+vicine+alle+misure&body=Pioggia+e+neve+pi%C3%B9+vicine+alle+misure+in+tutta+Italia%0A%0AMigliorato%0A-+Dati+storici%2C+Atlante+meteo+e+Download+anni+tipo%3A+la+pioggia+giornaliera+%C3%A8+riportata+alle+quantit%C3%A0+misurate%2C+comune+per+comune.+Prima+al+Centro-Sud+era+spesso+troppo+bassa.+I+totali+degli+anni+passati+quindi+cambiano.%0A-+La+neve+fresca+si+ricava+dalla+pioggia+e+dalla+temperatura+alla+quota+del+comune%3A+pi%C3%B9+giusta+nelle+valli+e+in+Appennino.%0A-+Pagina+Metodo%3A+come+si+calcolano+e+quanto+sbagliano.%0A%0ALe+previsioni+dei+consumi+e+i+dati+meteo+orari+non+cambiano.%0A%0ASito+%3Fv%3D20261225c
3. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.25c installata`, `Sito aggiornato a ?v=20261225c`.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/anni-tipo.html: scegli **Palermo** e premi **Calcola**. La pioggia dell'anno
   era 281 mm: ora deve stare intorno a 700–800 mm.
5. **[PC] Clone allineato**:
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
Per tornare subito alla pioggia di prima, senza cambiare versione: aggiungi `PIOGGIA_MISURATA=false` al file
`~/energia/fase4-server/.env`, poi
```bash
cd ~/energia/fase4-server && docker compose up -d
```
