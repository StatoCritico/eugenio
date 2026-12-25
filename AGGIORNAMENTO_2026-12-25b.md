# Aggiornamento del 25/12/2026 b – Anni tipo con direzione del vento e pioggia oraria

Richiesta di Paolo del 25/12 alle 00:40. Ramo `claude/2026-12-25-anno-tipo-vento-pioggia` · pull request **#79** · release
**`v2026.12.25b`** · sito **`?v=20261225b`**. Nessun archivio da costruire: la tabella delle direzioni (2,8 MB) è nel codice.
Nessuna libreria nuova. Nei file già scaricati sole, temperatura e velocità del vento restano uguali; cambia di poco l'umidità.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/79 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.25b&target=main&title=v2026.12.25b+%E2%80%93+Anni+tipo+con+direzione+del+vento+e+pioggia+oraria&body=Download+anni+tipo%3A+anche+direzione+del+vento+e+pioggia+ora+per+ora%0A%0AMigliorato%0A-+Clima+e+meteo+%E2%80%BA+Download+anni+tipo%3A+i+file+orari+%28CSV%2C+EPW+e+TMY3%29+hanno+anche+la+direzione+del+vento+e+la+pioggia%2C+utili+per+la+ventilazione+naturale+e+per+la+pioggia+battente+sulle+facciate.+Sole%2C+temperatura+e+velocit%C3%A0+del+vento+non+cambiano%3B+l%27umidit%C3%A0+sale+un+po%27+nelle+ore+di+pioggia.%0A%0ASito+%3Fv%3D20261225b.
3. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.25b installata`, `Sito aggiornato a ?v=20261225b`.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/anni-tipo.html: scegli un comune e premi **Calcola**. Tra le cifre
   compaiono la pioggia dell'anno e la direzione da cui soffia più spesso il vento; nel **CSV orario** ci sono le colonne
   «direzione del vento» e «pioggia mm».
5. **[PC] Clone allineato** (vale anche per il passo 7 della procedura del 25/12, se non è ancora fatto):
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
