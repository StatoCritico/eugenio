# Aggiornamento del 31/12/2026 – Trattamento aria, serie prima del 2015, D.G.R. Veneto 1540/2026

Ramo `claude/2026-12-30-trattamento-aria` · pull request **#87** (https://github.com/StatoCritico/eugenio/pull/87) · release **`v2026.12.31`** ·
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
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.31&target=main&title=v2026.12.31+%E2%80%93+Trattamento+aria%3A+cinque+pagine+nuove+e+firma+energetica+con+la+temperatura&body=Trattamento+aria%3A+cinque+pagine+nuove+e+firma+energetica+con+la+temperatura%0A%0ANuovo%0A-+Trattamento+aria+%E2%80%BA+Progetto+UTA+%28sperimentale%29%3A+dai+carichi+del+locale+si+ricavano+portata%2C+aria+di+rinnovo%2C+schema+della+macchina%2C+potenze+delle+batterie+d%27estate+e+d%27inverno+e+confronto+tra+due+sequenze.+Si+scaricano+una+relazione+in+PDF+e+un+foglio+Excel+con+tutte+le+formule.%0A-+Trattamento+aria+%E2%80%BA+Verifica+UTA+esistente+%28sperimentale%29%3A+dalle+misure+fatte+in+centrale%2C+resa+della+batteria+oggi+e+con+una+pompa+di+calore%2C+efficienza+vera+del+recuperatore%2C+quota+di+aria+esterna%2C+SFP+del+ventilatore+e+stato+dell%27ambiente%2C+con+l%27incertezza+degli+strumenti.%0A-+Trattamento+aria+%E2%80%BA+Destratificazione+%28sperimentale%29%3A+quanto+costa+l%27aria+calda+ferma+sotto+il+tetto+di+un+capannone+e+quali+ventilatori+servono%2C+con+risparmio+e+rientro.%0A-+Trattamento+aria+%E2%80%BA+Condensa+e+muffa+%28sperimentale%29%3A+se+una+parete+%C3%A8+a+rischio+e+quando+conviene+aprire+le+finestre.%0A-+Trattamento+aria+%E2%80%BA+Verifica+di+Glaser+%28sperimentale%29%3A+la+condensa+dentro+la+parete%2C+strato+per+strato+e+mese+per+mese.%0A-+Edifici+%E2%80%BA+Consumi%2C+firma+energetica+e+priorit%C3%A0%3A+nuovo+passo+%C2%ABFirma+con+la+temperatura%C2%BB.+Carichi+una+curva+di+carico%2C+scegli+ora%2C+giorno%2C+settimana+o+mese%2C+controlli+i+dati+prima+dei+risultati+e+confronti+due+periodi+a+parit%C3%A0+di+clima.+Il+file+resta+nel+tuo+browser.%0A%0AMigliorato%0A-+Trattamento+aria+%E2%80%BA+Recuperatori+e+free+cooling%3A+cinque+recuperatori+a+confronto+con+il+clima+del+comune%2C+antigelo%2C+portata+variabile%2C+raffrescamento+evaporativo+indiretto%2C+convenienza+in+euro+e+controllo+del+regolamento+europeo.+Free+cooling+e+recupero+%C3%A8+una+scheda+della+stessa+pagina%3A+i+vecchi+collegamenti+funzionano.%0A-+Trattamento+aria+%E2%80%BA+Trasformazioni+%28UTA%29%3A+quattro+trattamenti+nuovi%2C+ventilatore+dalle+perdite+di+carico%2C+portata+e+umidit%C3%A0+in+volume+a+ogni+punto.+Quando+l%27aria+esterna+%C3%A8+gi%C3%A0+secca+la+pagina+lo+dice+e+propone+la+correzione%2C+invece+di+mostrare+0+kW.%0A-+Trattamento+aria+%E2%80%BA+Ore+di+funzionamento+e+Carichi+latenti%3A+anno+tipo%2C+tabella+BIN%2C+giornata+tipo+di+progetto%2C+ore+a+rischio+di+brina+per+le+pompe+di+calore%2C+avviso+sulle+condizioni+irreali+e+potenza+frigorifera+totale+dell%27aria+esterna.%0A-+Diagrammi+dell%27aria%3A+vista+adatta+ai+punti%2C+linee+di+densit%C3%A0%2C+scala+%CE%94h%2F%CE%94x.%0A-+Trattamento+aria%2C+dati+prima+del+2015%3A+temperatura+e+umidit%C3%A0+hanno+ora+la+stessa+correzione+degli+anni+successivi.+Con+20+anni+o+tutta+la+serie+i+risultati+cambiano%2C+soprattutto+in+montagna+e+in+pianura+padana%3B+fino+a+10+anni+restano+in+pratica+uguali.%0A-+Fotovoltaico+%E2%80%BA+Valutazione+vincoli+per+fotovoltaico+a+terra%2C+Veneto%3A+la+relazione+cita+la+D.G.R.+1540%2F2026+su+regimi+autorizzativi%2C+oneri+e+garanzie.+Il+giudizio+sui+terreni+non+cambia.%0A%0ASito+%3Fv%3D20261231a%0A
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
