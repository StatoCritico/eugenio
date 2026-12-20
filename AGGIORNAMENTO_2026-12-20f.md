# Aggiornamento del 20/12/2026 f – Siti idroelettrici (mappa nazionale delle centrali)

Richiesta di Paolo del 20/12 alle 14:43: «aggiungi una funzione mappa dei siti idroelettrici, funziona come la mappa delle
cabine primarie, ma consente la selezione con uno slider della potenza dei siti (due controlli, da un minimo in su e da un
massimo in giù, scala automatica con le potenze del db); mappa nazionale predefinita, clic su una regione, i soliti strati
e comandi; punto pieno e cerchio semitrasparente colorati per tipologia; a destra sotto lo slider una ricerca con filtri per
regione, comune, potenza, tipologia e la tabella ordinabile cliccando sulle intestazioni».

## Contenuto

- **Pagina nuova** Rinnovabili › **Siti idroelettrici** (`idro-siti.html`, `idro_siti.js`), sperimentale, dopo
  «Opportunità idroelettriche». Mappa come Cabine primarie (ortofoto scelta da sola, particelle ed edifici, frecce,
  righello, confini ISTAT, minimappa, immagine scaricabile); si apre su tutta Italia; sotto lo zoom 9 un clic su una regione
  la porta in primo piano e la mette nel filtro, «Tutta Italia» torna indietro.
- Ogni centrale: **punto pieno** e **cerchio semitrasparente** dello stesso colore per **tipologia** (acqua fluente blu, a
  bacino magenta, pompaggio arancione, non indicata grigio); il cerchio cresce con la potenza in scala logaritmica.
- **Slider a due indicatori** su gradini logaritmici dalla potenza più piccola alla più grande dell'archivio (si scala da
  solo), casella per i siti senza potenza nota.
- **Ricerca** per regione, comune (ricalcolato dai confini ISTAT), nome, potenza (gli stessi valori dello slider) e
  tipologia: i filtri valgono per mappa e tabella. **Tabella ordinabile** con un clic sulle intestazioni, 300 righe per
  volta, clic su una riga = mappa sul sito; scheda del sito scelto; **CSV ed Excel** della ricerca con fonti e licenze.
- **Rotta nuova** `GET /api/idro/siti` (fase 4, `servizio/idro.py`): tutte le centrali in Italia dall'unione degli
  archivi già sul server (`impianti.sqlite` CC BY e `impianti_osm.sqlite` OSM senza doppioni), potenza installata o
  nominale di concessione («conc.»), mai AMBER, Terna né titolari. **Nessun archivio nuovo da costruire.**
- Menu, pagina iniziale, Esempi, Come funziona, Novità, file per gli agenti, README delle fasi 4, 5 e 19.

Ramo `claude/2026-12-20-siti-idroelettrici` · pull request **#77** – https://github.com/StatoCritico/eugenio/pull/77 ·
release **`v2026.12.20f`** · sito **`?v=20261220c`**. Prove: fase 4 `test_idro.py` 21 (nuova
`test_siti_idroelettrici`), fase 5 `test_costruisci_pagine.py` 40 e `test_idro_siti_browser.py` 4 nel browser.

Se la release `v2026.12.20e` (OSM robusto, #76) non è ancora pubblicata non serve farlo prima: questa la comprende, e la
procedura 20e non aveva passi sul server.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/77 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.20f&target=main&title=v2026.12.20f+%E2%80%93+Siti+idroelettrici%3A+le+centrali+d%27Italia+su+una+mappa%2C+per+potenza+e+tipologia&body=Siti+idroelettrici%3A+le+centrali+d%27Italia+su+una+mappa%2C+per+potenza+e+tipologia%0A%0ANuovo%0A-+Rinnovabili+%E2%80%BA+Siti+idroelettrici%3A+la+mappa+nazionale+delle+centrali+idroelettriche+esistenti%2C+ognuna+con+un+punto+e+un+cerchio+grande+quanto+la+potenza%2C+colorati+per+tipologia+%28acqua+fluente%2C+a+bacino%2C+pompaggio%2C+non+indicata%29.+Un+clic+su+una+regione+la+porta+in+primo+piano.%0A-+Uno+slider+a+due+indicatori+sceglie+i+siti+da+una+potenza+in+su+e+fino+a+una+potenza%3B+la+scala+va+dalla+centrale+pi%C3%B9+piccola+alla+pi%C3%B9+grande+dell%27archivio.%0A-+Sotto+lo+slider+la+ricerca+per+regione%2C+comune%2C+potenza%2C+nome+e+tipologia%2C+con+l%27elenco+dei+siti+ordinabile+cliccando+sulle+intestazioni+e+da+scaricare+in+CSV+o+Excel.%0A%0ASito+%3Fv%3D20261220c+%E2%80%93+pull+request+%2377.
3. **[Server]** Aggiornamento:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.20f installata`, `Sito aggiornato a ?v=20261220c`.
4. **[Server]** Controllo della rotta (numero di centrali e intervallo delle potenze):
   ```bash
   curl -s https://eugenio.statocritico.it/api/idro/siti | python3 -c "import json,sys; d=json.load(sys.stdin); import collections; print(d['n'], d['potenza_kw']); print(collections.Counter(r[d['colonne'].index('tipologia')] for r in d['righe'])); print(collections.Counter(r[d['colonne'].index('potenza_da')] or 'senza' for r in d['righe']))"
   ```
   Atteso: qualche migliaio di centrali (non 0), `potenza_kw` con min e max, i conteggi per tipologia
   (`fluente`, `bacino`, `pompaggio`, `nd`) e per origine della potenza (`installata`, `concessione`, `senza`).
   Manda a Claude le tre righe.
5. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/idro-siti.html:
   - si apre su tutta Italia con i punti e i cerchi colorati; a destra lo slider «Potenza da … a …»;
   - sposta l'indicatore di sinistra verso destra (per esempio a 1 MW): spariscono i siti piccoli, nella tabella le potenze
     partono da lì; quello di destra verso sinistra toglie i più grandi;
   - clic su una regione dove non ci sono punti sotto il mouse (per esempio il Piemonte): la mappa va lì e il menu
     «Regione» della ricerca la mostra; **Tutta Italia** torna indietro;
   - scrivi un comune (per esempio «Bardi») e togli «Acqua fluente»: mappa e tabella seguono i filtri;
   - clic sull'intestazione **Potenza (kW)** due volte: ordine decrescente; clic su una riga: la mappa va sul sito e compare
     «Sito scelto»;
   - **Scarica i dati: CSV**: il file ha le fonti e la licenza di ogni riga.
6. **[PC] Clone allineato**: in `C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio`
   ```powershell
   git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
