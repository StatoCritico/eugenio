# Foglio Excel «Calcolo CHP in autoconsumo»: note di costruzione (30/12/2026)

Genera `fase5-sito/sito/strumenti/CHP_autoconsumo.xlsx`, con un caso d'esempio inventato. Nessun dato vero in questa cartella.

| File | Contenuto |
|---|---|
| `campi.json` | definizione unica degli ingressi per foglio, pagina e motore: gruppi, campi, tabelle, serie, `correzioni`, `opzioni`. Si modifica qui; il blocco `excel` (celle) lo scrive il generatore, che copia tutto in `sito/dati/chp/campi.json` |
| `disposizione_v4.json` | foglio di partenza: testi, formule, stili, larghezze, unioni, stampa, 13 grafici. Le celle che contenevano un dato hanno solo «ingresso» |
| `calcolo.py` | formule: catena con nomi, celle di Piano, colonne orarie, `riquadro_car()` |
| `analisi.py` | foglio Analisi e seconda simulazione oraria |
| `costruisci_piano.py` | genera il file. `--pubblica` scrive modello del sito, `campi.json` e `mappa_celle.json`; `--caso FILE.json --out FILE.xlsx` per altri dati, fuori dal repository |
| `verifica.py` | struttura, fedeltà alla disposizione di partenza, cicli, bilanci, parità con `simula.py` |
| `tests/` | `test_foglio.py` (26 casi), `test_riempimento.py` (modello riempito come fa la pagina), `parita.js` e `riempi.js` |

```
python3 costruisci_piano.py --pubblica
python3 verifica.py ../../fase5-sito/sito/strumenti/CHP_autoconsumo.xlsx
python3 tests/test_foglio.py --js [--simula CARTELLA] [--solo NOME …]
python3 tests/test_riempimento.py
```
Servono openpyxl, numpy, LibreOffice e node. Dopo ogni modifica a `campi.json`, `calcolo.py`, `analisi.py` o `sito/dati/chp/modelli.json` rifare `--pubblica`: pagina e modello devono avere le stesse celle.

## Fogli
- **Dati**: tutti gli ingressi, 21 gruppi richiudibili; le serie in fondo. **Piano**: celle nelle posizioni di partenza. **orario**: grafico. **Analisi**: avvisi, confronto, indicatori, sensibilità, forbice, fermi, energia, tabella mensile, dati GME, imposte. **auto**: tabelle e catena di calcolo. **Guida**.
- Un solo modello e una sola taglia: niente confronti di taglie o modelli.

## Prezzi dai dati GME
- L'utente incolla `PrezzoZonaleOra` (gruppo 21) e `PrezzoGasGiorno` (gruppo 20) e nel gruppo 7 sceglie «medie dei dati GME». Il file pubblicato non contiene dati GME.
- `PrezzoCesUso` = media aritmetica della fascia − `CostoVendita`; alimenta F24:H24 di Piano. Fascia senza dati: valore scritto a mano e avviso; se manca anche quello, «manca» in Piano e avviso. I prezzi mensili scritti a mano prevalgono.
- `PGcaldUso` = `PGchpUso` = media dei giorni × `PCSgas` (0,0107 MWh/Sm³) + `GasSpread`.
- Il file del GME conta 23 ore a marzo e 25 a ottobre: a mano l'ora di marzo va ripetuta e quelle di ottobre mediate (è scritto sopra le serie). La pagina lo fa da sola.

## Correzioni prudenti
- Tre interruttori nel gruppo 17: `UsaRendReali`, `UsaMonostadio`, `UsaCaldaieCHP`. Il loro predefinito in `campi.json` è l'unico punto da cambiare per farle partire accese.
- Il riquadro affiancato rifà davvero le ore: `analisi.py` copia le formule di Piano con gli interruttori rovesciati (nomi `…_alt`, colonne dalla riga 1004). «Prudente» = correzioni accese, oppure tutte e tre se nessuna è accesa; la pagina mostra sempre tutte e tre.
- Ritorno, ventilazione, perdite di rete e torre: `attivo: false`, fuori dal foglio.

## Riquadro A50:M78
Tutto in `calcolo.py`, funzione `riquadro_car()`. C59, F60, E61 e F61 servono ad altre celle: vanno lasciate dove sono.

## Che cosa il foglio non ricalcola
- Forbice con funzionamento rifatto quando il regime contiene la modalità «Economico»: valore della pagina (`PagForbiceRisp`, `PagForbiceVAN`), con la nota accanto. Negli altri regimi è uguale alla forbice semplice e si calcola.
- Gruppo 19, solo nella pagina: unità in cascata, carica dell'accumulo in F1, priorità all'assorbitore, impianto esistente, causa che limita la macchina, costo marginale. Accanto c'è il controllo «pagina / foglio» che segnala ogni differenza.

## Scelte
- Tassi al netto dell'inflazione 6 / 8 / 4 / 5 %; crescite 0 nel caso base, gas +2 % nel prudente, elettricità +2 % nel favorevole.
- Costo della CO₂ sulla differenza di gas tra prima e dopo. Detrazione in 10 rate su un massimo di 100.000 €.
- Assorbitore sotto `CaricoMinAss`: COP −10 %, come nel motore.
- Modelli dei costruttori: senza costi; ore tra revisioni mancanti = 40.000, segnate «stimate».
- I6 e J6 di Piano (prezzo dell'acqua) sono vuote: non entravano in nessun calcolo.
- 31 etichette di Piano cambiate rispetto alla partenza: € in k€, nomi degli scenari, H35, H40, F48.

## Tecnica
- openpyxl non conta il foglio grafico in `localSheetId`: `travasa()` lo corregge, altrimenti le aree di stampa finiscono sul foglio sbagliato.
- Nel file pubblicato le ore di Analisi e le colonne di appoggio di Piano (da BG) non hanno valori salvati: si calcolano all'apertura. Le colonne orarie di Piano hanno 7 cifre, i risultati 12.
- Il file riempito dalla pagina non ha valori salvati: prima di «Abilita modifica» le formule sono vuote.
- `simula.py` non è nel repository. Con i valori `STORICI` di `test_foglio.py` il foglio dà gli stessi numeri.

## Limiti
- Mai aperto in Excel: provato con LibreOffice 24.2. Restano da guardare in Excel gruppi, elenchi, grafici e tempo di calcolo (circa 730.000 formule).
- Senza anno o senza modello il foglio mostra #N/D: la colonna Stato segnala «MANCA».
- Senza costo del modello né importo a mano l'investimento vale 0 e gli indicatori non valgono: stato «MANCA» e avviso.
