# Aggiornamento del 27/12/2026 – Fotovoltaico: calcolo in autoconsumo e pagine sui tetti

Richiesta di Paolo del 25/12 alle 22:39, risposte del 26/12. Ramo `claude/2026-12-26-fotovoltaico` · pull request **#84** · release
**`v2026.12.27`** · sito **`?v=20261227a`**. Contiene anche le correzioni della **#83**: se non l'hai ancora pubblicata puoi unire la #83 e
poi la #84 e fare **solo questa release**. Nessun archivio da costruire, nessuna libreria nuova, `.env` invariato.

Dal 30/12 contiene anche i testi di relazioni e fogli senza riferimenti interni e la lettura più robusta dei **dati
pluviometrici** (link del DPC rifiutati richiesti di nuovo, email di guasto senza il link, email quando la lettura riprende):
modifiche interne, non compaiono nelle Novità.

## Passi

1. **[PC] Prova del foglio in Excel**, prima di unire: apri `Calcolo_FV_autoconsumo_ospedale.xlsx`, premi **Abilita modifica** e aspetta il
   ricalcolo. Atteso: nessun errore nelle celle, i 23 grafici del foglio `PV` al loro posto, in `Dati` riga 363 VAN circa 421.000 €.
2. **[Browser]** Se la #83 è ancora aperta: https://github.com/StatoCritico/eugenio/pull/83 → **Merge pull request** → **Confirm merge**.
3. **[Browser]** https://github.com/StatoCritico/eugenio/pull/84 → **Merge pull request** → **Confirm merge**.
4. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.27&target=main&title=v2026.12.27+%E2%80%93+Calcolo+del+fotovoltaico+in+autoconsumo+e+pagine+sui+tetti&body=Calcolo+del+fotovoltaico+in+autoconsumo+e+pagine+sui+tetti%0A%0ANuovo+%28sperimentale%29%0A-+Fotovoltaico+%E2%80%BA+Calcolo+FV+in+autoconsumo%3A+luogo+e+meteo%2C+valori%2C+grafici+e+risultati%2C+sintesi%3B+curva+di+carico%2C+batteria%2C+ritiro+dedicato%2C+comunit%C3%A0+energetica%3B+foglio+Excel+con+tutte+le+formule.+Consumi+e+curve+restano+nel+browser.%0A-+Fotovoltaico+%E2%80%BA+Ombre+e+percorso+del+sole%2C+Sole+e+irradiazione+su+tetti+e+facciate%2C+Producibilit%C3%A0+con+le+ombre%3A+vista+3D+con+l%27orologio%2C+tetti+correggibili+a+mano%2C+confronto+con+PVGIS+come+ultimo+passo.%0A-+Fotovoltaico+%E2%80%BA+Obbligo+di+rinnovabili+%28D.Lgs.+199%2F2021%29+e+Dati+per+le+certificazioni+ambientali.%0A%0AMigliorato%0A-+La+producibilit%C3%A0+del+fotovoltaico+conta+in+tutto+il+sito+anche+le+perdite+del+vetro%2C+dello+spettro+e+del+poco+sole%2C+come+PVGIS%3A+i+valori+scendono+di+circa+il+3%E2%80%934+%25%2C+anche+in+CER+%E2%80%93+Sviluppo+impianti+FV.%0A-+Modelli+3D+e+Edifici%3A+ombre+dei+tetti+e+luce+sulle+facciate+pi%C3%B9+precise.%0A%0ASito+%3Fv%3D20261227a
5. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.27 installata`, `Sito aggiornato a ?v=20261227a`.
6. **[Browser]** https://eugenio.statocritico.it/api/edifici/clima-orario/099014: all'inizio `"anno":2025` (correzione della #83).
7. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/fv-autoconsumo.html: scegli **Rimini**, scheda **Valori** con consumo annuo 120.000,
   prezzo F1 0,21, potenza 60 kWp; nella scheda **Sintesi** devono comparire autoconsumo, rientro e VAN. Premi **Scarica l'Excel con le
   formule** e aprilo: in fondo a `Dati` la colonna «Scarto» deve dire che pagina e foglio coincidono.
8. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/fv-producibilita.html: un edificio vero, «Genera il 3D», aree dei moduli, calcolo.
   PVGIS è in manutenzione fino al 3/1/2027: fino ad allora la pagina lo scrive.
9. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/fv-dlgs199.html e https://eugenio.statocritico.it/fv-certificazioni.html.
10. **[Browser]**, almeno 40 minuti dopo il passo 5: https://eugenio.statocritico.it/api/radar/stato. Atteso: `ultimo_ok` di meno di
   40 minuti fa (l'ora è UTC, una in meno di quella italiana).
11. **[PC] Clone allineato** (se il PC è collegato lo fa Claude):
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
Manda a Claude il messaggio d'errore del passo che si è fermato. Lo script dell'aggiornamento torna da solo alla versione di prima
se l'installazione non riesce.
