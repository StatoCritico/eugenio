# Aggiornamento del 02/01/2027 – Edifici: fabbisogno, facciate e tetti, pompe di calore, Ecobonus

Ramo `claude/2026-12-31-edifici` · pull request **#90** (https://github.com/StatoCritico/eugenio/pull/90) · release **`v2027.01.02`** ·
sito **`?v=20270102a`**. Nessuna libreria nuova. Una tabella facoltativa sul server (epoca degli edifici, ISTAT 2011).

## Che cosa cambia
- Quattro pagine nuove nel menu Edifici, **sperimentali**: Fabbisogno di energia, Facciate e tetti, Pompe di calore e solare termico, Ecobonus.
- **Conto Termico** resta in lavorazione finché il decreto correttivo non è in Gazzetta Ufficiale.
- Le pagine nuove sono state provate solo sulla demo sintetica: il passo 6 è la prima prova su un edificio vero.

## Passi
1. **[Browser]** Apri https://github.com/StatoCritico/eugenio/pull/90 e premi **Squash and merge**, poi **Confirm**. Deve comparire «Merged».
2. **[Browser]** Se sul server sta ancora lavorando `passi_server_2026-12-31c.sh` (altezze e tetti), aspetta che finisca: dopo la pubblicazione l'installazione
   parte da sola alle 4:40. Poi apri il collegamento già compilato e premi **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2027.01.02&target=main&title=v2027.01.02+%E2%80%93+Edifici%3A+fabbisogno+di+energia%2C+facciate+e+tetti%2C+pompe+di+calore%2C+Ecobonus&body=Edifici%3A+fabbisogno+di+energia%2C+facciate+e+tetti%2C+pompe+di+calore%2C+Ecobonus%0A%0ANuovo%0A-+Edifici+%E2%80%BA+Fabbisogno+di+energia+%28sperimentale%29%3A+quanto+calore+e+quanto+freddo+serve+all%27edificio%2C+ora+per+ora%2C+con+il+clima+del+comune.+Mostra+da+dove+esce+il+calore%2C+che+cosa+cambia+con+gli+interventi+e+il+confronto+con+il+consumo+vero.+%C3%88+una+stima+con+il+metodo+di+EuGEnio%2C+non+un+calcolo+UNI+n%C3%A9+un+attestato+energetico.%0A-+Edifici+%E2%80%BA+Facciate+e+tetti+%28sperimentale%29%3A+le+finestre+disegnate+sul+3D+sono+quelle+usate+nei+calcoli+e+si+possono+correggere+facciata+per+facciata.+Mostra+il+sole+che+entra+d%27inverno+e+d%27estate%2C+le+ore+troppo+calde+e+l%27effetto+di+schermature%2C+vetri+selettivi%2C+tetti+chiari+e+tetti+verdi.%0A-+Edifici+%E2%80%BA+Pompe+di+calore+e+solare+termico+%28sperimentale%29%3A+potenza+necessaria%2C+resa+nella+stagione+con+le+temperature+del+comune%2C+confronto+di+spesa+con+la+caldaia%2C+collettori+per+l%27acqua+calda+con+le+ombre+degli+edifici+vicini.%0A-+Edifici+%E2%80%BA+Ecobonus+%28sperimentale%29%3A+requisiti+principali%2C+detrazione+per+le+spese+del+2027%2C+risparmio+e+tempo+di+ritorno.+Non+%C3%A8+una+consulenza+fiscale.%0A%0ADopo+l%27installazione%3A+passi+4+e+5+di+AGGIORNAMENTO_2027-01-02.md.%0A%0ASito+%3Fv%3D20270102a%0A
3. **[Server]** Installazione:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2027.01.02 installata`, `Sito aggiornato a ?v=20270102a`. Se non lo lanci, parte da solo alle 4:40.
4. **[Server]** Dati ISTAT sull'epoca degli edifici. Prima lo spazio: servono almeno 3 GB liberi.
   ```bash
   sudo mkdir -p /srv/energia/dati/istat2011 && sudo chown 1000:1000 /srv/energia/dati/istat2011 && df -h /srv/energia/dati
   tmux new -s epoca
   ```
   Dentro `tmux`, lo scarico dal sito dell'ISTAT (un file nazionale da 52 MB e i confini di 20 regioni; tempo non misurato sul server):
   ```bash
   cd ~/energia/fase4-server && docker compose exec -T api python -m territorio istat-sezioni-2011 --dest /dati/istat2011 --confini > ~/istat2011.txt 2>&1; tail -5 ~/istat2011.txt; ls /srv/energia/dati/istat2011/confini | wc -l
   ```
   Atteso: nessun errore e, come ultima riga, `20`.
5. **[Server, dentro tmux]** Tabella dell'epoca (circa 0,3 GB, stima):
   ```bash
   cd ~/energia/fase4-server && docker compose --profile edifici build edifici-lidar && docker compose --profile edifici run --rm edifici-lidar epoca-istat > ~/epoca.txt 2>&1; tail -5 ~/epoca.txt; ls -lh /srv/energia/dati/istat2011/epoca_sezioni.sqlite
   curl -s "https://eugenio.statocritico.it/api/edifici/epoca?lat=44.0594&lon=12.5683" | head -c 300; echo
   ```
   Atteso: il file `epoca_sezioni.sqlite` e una risposta con `"sezione"` e `"probabile"`. Finché la tabella manca le pagine funzionano lo stesso: l'epoca si
   sceglie a mano.
6. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/edificio-fabbisogno.html, su un edificio di cui conosci il consumo annuo di gas:
   - cerca l'indirizzo, scegli l'edificio, premi **Genera il 3D**;
   - l'epoca viene proposta (dopo il passo 5): confermala o cambiala; scrivi il consumo vero;
   - **manda a Claude** il collegamento in fondo alla pagina e il consumo, così si vede quanto la stima si avvicina;
   - apri anche https://eugenio.statocritico.it/edificio-involucro.html, https://eugenio.statocritico.it/edificio-impianti.html e
     https://eugenio.statocritico.it/edificio-ecobonus.html: in alto deve esserci l'avviso «sperimentale».
7. **[PC] Clone allineato** (se il PC è collegato lo fa Claude):
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
- Manda a Claude il messaggio d'errore. Lo script del passo 3 torna da solo alla versione di prima se l'installazione non riesce.
- I passi 4 e 5 si possono ripetere senza danni: i file già scaricati non si riscaricano.
- I passi della procedura del 31/12 c (altezze e tetti) restano validi e si fanno allo stesso modo, prima o dopo questa.
