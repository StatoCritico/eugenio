# Aggiornamento del 30/12/2026 – Inverter ottimizzato e nuovi indicatori economici per il fotovoltaico

Richiesta di Paolo del 30/12 alle 14:02. Ramo `claude/2026-12-30-fv-scelte` · pull request **#85** · release **`v2026.12.30`** · sito
**`?v=20261230a`**. Nessun archivio da costruire, nessuna libreria nuova, `.env` invariato. La pull request si apre quando Paolo dà il via.

## Che cosa cambia
- **Consumi**: con «automatico» (valore di partenza) la curva se c'è, altrimenti le bollette divise nelle ore con il profilo del tipo di edificio, altrimenti il
  totale annuo. Gli zeri della curva sono zeri veri.
- **Modulo di partenza** medio di oggi in tutto il sito: 450 W, 1,13 × 1,76 m, −0,29 %/°C, NOCT 43 (prima 430 W, −0,37, 45). Producibilità +3 % circa,
  anche in CER e in Valutazione vincoli.
- **Tasso di sconto** di partenza 6 %.
- **Inverter**: scelta «ottimizzata» (VAN più alto tra i rapporti del gruppo 10).
- **Quarti d'ora** (Paolo, 30/12 alle 19:11): inverter, autoconsumo diretto, immissione e picchi a quarti d'ora in pagina ed Excel; curve di carico
  quartorarie usate per intero; batteria, scaldacqua e prezzi a ore. Il foglio passa da 8 a 11 MB.
- **Indicatori** in più: MIRR, indice di profitto, benefici/costi, rendita annua equivalente, ROI, TIR prima del debito, LLCR.
- **Facciate**: quota utile di partenza 0 % (niente moduli).

## Passi

1. **[PC] Prova del foglio in Excel**, prima di unire: apri `Calcolo_FV_autoconsumo_ospedale.xlsx`, premi **Abilita modifica** e aspetta il ricalcolo.
   Atteso: nessun errore nelle celle e, nel foglio `Analisi`, gli stessi risultati scritti da Claude nella conversazione.
2. **[Browser]** https://github.com/StatoCritico/eugenio/pull/85 → **Merge pull request** → **Confirm merge**.
3. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.30&target=main&title=v2026.12.30+%E2%80%93+Inverter+ottimizzato+e+nuovi+indicatori+economici+per+il+fotovoltaico&body=Inverter+ottimizzato+e+nuovi+indicatori+economici+per+il+fotovoltaico%0A%0ANuovo+%28sperimentale%29%0A-+Fotovoltaico+%E2%80%BA+Calcolo+FV+in+autoconsumo%3A+scelta+automatica+della+taglia+dell%27inverter+pi%C3%B9+conveniente%3B+tabella+degli+indicatori+economici+con+TIR+%28IRR%29%2C+TIR+modificato+%28MIRR%29%2C+indice+di+profitto%2C+benefici%2Fcosti%2C+rendita+annua%2C+ROI+e+copertura+del+debito%2C+anche+nel+foglio+Excel.%0A%0AMigliorato%0A-+Calcolo+FV+in+autoconsumo%3A+inverter%2C+autoconsumo+e+picchi+calcolati+a+quarti+d%27ora.%0A-+Calcolo+FV+in+autoconsumo%3A+si+usa+la+curva+di+carico+se+c%27%C3%A8%2C+altrimenti+le+bollette+divise+nelle+ore+con+il+profilo+del+tipo+di+edificio.+Tasso+di+sconto+di+partenza+6+%25.%0A-+Producibilit%C3%A0%3A+modulo+medio+di+oggi+in+tutte+le+pagine+%28450+W%2C+%E2%88%920%2C29+%25%2F%C2%B0C%29.+I+valori+salgono+di+circa+il+3+%25.%0A-+Sole+e+irradiazione+su+tetti+e+facciate%3A+di+partenza+niente+moduli+sulle+facciate%2C+la+quota+si+imposta+nella+pagina.%0A%0ASito+%3Fv%3D20261230a
4. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.30 installata`, `Sito aggiornato a ?v=20261230a`.
5. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/fv-autoconsumo.html: scegli **Rimini**; nella scheda **Valori** consumo annuo 120.000, prezzo F1
   0,21, potenza 60 kWp e «Come scegliere la taglia dell'inverter» = **ottimizzata**. In **Grafici e risultati** devono comparire «inverter scelto
   dal calcolo» e la tabella **Indicatori economici**. Scarica l'Excel: in fondo a `Dati` la colonna «Scarto» dice che pagina e foglio coincidono.
6. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/fv-irradiazione.html: nel passo 3 la quota utile delle facciate è 0.
7. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/fv-producibilita.html: il modulo di partenza è 450 W, −0,29 %/°C, NOCT 43.
8. **[PC] Clone allineato** (se il PC è collegato lo fa Claude):
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
Manda a Claude il messaggio d'errore del passo che si è fermato. Lo script dell'aggiornamento torna da solo alla versione di prima se
l'installazione non riesce.
