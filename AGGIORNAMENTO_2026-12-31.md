# Aggiornamento del 31/12/2026 – Trattamento aria, serie prima del 2015, D.G.R. Veneto 1540/2026

Ramo `claude/2026-12-30-trattamento-aria` · pull request **#PRNUM** (https://github.com/StatoCritico/eugenio/pull/PRNUM) · release **`v2026.12.31`** ·
sito **`?v=20261231a`**. Nessun archivio da costruire, nessuna libreria nuova. Server e sito si aggiornano insieme con lo stesso comando.

## Che cosa cambia
- **Trattamento aria**: Progetto UTA (con foglio Excel e PDF), Verifica UTA esistente, Destratificazione, Condensa e muffa, Verifica di Glaser; Recuperatori
  e free cooling; quattro trattamenti nuovi, anno tipo, tabella BIN, brina, altitudine a mano.
- **Edifici › Consumi**: firma energetica con la temperatura.
- **Serie oraria prima del 2015** corretta verso ICON alla lettura. L'archivio non cambia. Si spegne con `PSICRO_CORREZIONE=false` nel `.env`.
- **Vincoli FV, Veneto**: D.G.R. 1540/2026 come informazione nella relazione. Soglie e giudizi invariati.

## Passi
1. **[Browser]** Solo se la release non risulta già in https://github.com/StatoCritico/eugenio/releases: apri il collegamento già compilato e premi
   **Publish release**:
   RELEASEURL
2. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.31 installata`, `Sito aggiornato a ?v=20261231a`.
3. **[Browser]** https://eugenio.statocritico.it/api/psicro/disponibilita/015146: in `fonte` deve comparire «corretto verso ICON alla lettura». Se non c'è, manda a
   Claude la risposta di:
   ```bash
   ls -l /srv/energia/dati/parametri_correzione.parquet
   ```
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/aria-ore.html, comune Milano: scegli **Anno tipo**. Deve calcolare senza errori.
5. **[Browser]** https://eugenio.statocritico.it/aria-progetto.html: scarica l'**Excel** e la relazione in **PDF**.
6. **[PC] Excel**: apri `progetto_UTA.xlsx`, premi **Abilita modifica**. Atteso: nessun errore, menu a tendina in `Dati`, grafico in `Diagramma`. Poi nella
   pagina premi **Copia gli ingressi per Excel** e incolla in `Dati`, cella D7: i risultati devono essere quelli della pagina.
7. **[Browser]** https://eugenio.statocritico.it/edificio-consumi.html, passo «Firma con la temperatura»: prova una curva di carico vera, se ne hai una.
8. **[PC] Clone allineato** (se il PC è collegato lo fa Claude):
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
Manda a Claude il messaggio d'errore. Lo script torna da solo alla versione di prima se l'installazione non riesce.
