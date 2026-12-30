# Trattamento aria, seconda serie di funzioni (dal 30/12/2026): contratto comune

Regole per chi sviluppa in parallelo. Ogni lavoro tocca **solo i suoi file**; ciò che serve in un file di un altro si
chiede nel foglio di consegna, non si modifica.

## Regole di tutte le pagine
- Struttura delle pagine aria: `main.strumento.pagina-aria`, mappa e diagramma a sinistra, passi a destra, regole di
  `sito/README_stile.md` (grafici con `EUGENIO_GRAFICI.registra/osserva`, tabelle `.tabella-scorre`, numeri con
  `EUGENIO_NUMERI`, «Collegamento a questa simulazione», tema chiaro e scuro, 1366 e 375 px, nessuno scorrimento laterale).
- Italiano semplice. Nei testi pubblici **solo EuGEnio**: niente nomi di persone, forum, date o sigle di decisioni, fasi, agenti.
- Mai testi o prospetti di norme UNI; le norme si citano per titolo. Valori tipici dichiarati come tali e modificabili.
- Nessun dato di borsa (GME, EEX). I prezzi li scrive l'utente o vengono da «Riempi dai listini».
- Calcolo in un modulo **senza DOM** (`window.EUGENIO_…` e `module.exports`), gemello Python in `aria/`, prove di parità in
  node e almeno un caso a mano o da fonte indipendente. Prova nel browser con `?prova=1` e, prima di consegnare, con serie vere.
- Le condizioni di progetto vengono sempre dagli anni reali; l'anno tipo serve solo per ore ed energia.
- Non si tocca `strumenti/psicro_UTA.xlsx` né la grafica dei suoi diagrammi: pagina Trasformazioni e foglio danno gli
  stessi numeri per i tipi 1–11.
- Ogni risultato grande deve essere vero o assente: mai «0 kW» quando il calcolo non è riuscito, ma «—» e il motivo.
- Avvisi, limiti del metodo e fonti scritti nella pagina.

## Chi fa cosa
| Lavoro | File propri | Domande |
|---|---|---|
| clima | `aria-ore`, `aria-latenti`, `aria_ore.js`, `aria_latenti.js`, `scelta_aria.js`, `gruppi_ore.js`, nuovi `clima_aria.js` (giornata tipo, BIN, plausibilità), `servizio/anno_tipo.py` (UR nelle ore), `dati.html` (solo il collegamento) | 04, 07, 11, 12, 13, 30 |
| trasformazioni | `aria-trasformazioni`, `aria_trasformazioni.js`, `psicro.js`, `diagramma_aria.js` e gemelli | 14, 15, 16, 26, 27, batteria a 0 kW nei climi secchi |
| progetto | `aria-progetto.*`, `aria_progetto.js`, `progetto_uta.js` | 18 (pagina), 19–22, 25, 29, 32, 35 |
| verifica | `aria-verifica.*`, `aria_verifica.js`, **`batterie_aria.js`** (usato anche da progetto) | 18 (calcolo), 23, 24, tre verifiche da misure |
| recuperatori | `aria-recuperatori.*`, `aria_recuperatori.js`, `recuperatori.js`, `aria-freecooling.html` e `.js` | 33, 34, 36–42 |
| pareti | `aria-condensa.*`, `aria-glaser.*`, `condensa.js`, `glaser.js` | 09, 10, 47 |
| destratificazione | `aria-destratificazione.*`, `destratificazione.js` | 48 |
| firma | `edificio-consumi.html` e suoi script, nuovo `firma_energetica.js` | 45 |

`stile.css`, menu (`parti/`), F.A.Q., Come funziona, Novità, Esempi, file per gli agenti, README, versione del sito: solo il coordinatore.
Gli stili nuovi stanno nel `<style>` della pagina, con un prefisso proprio.

## API condivise (firma fissa, si possono aggiungere campi)
Temperature °C, portate d'aria m³/h, portate in massa kg/s di aria secca, potenze kW, umidità specifica kg/kg, pressione Pa, UR %.

**`batterie_aria.js`** → `window.EUGENIO_BATTERIE` (gemello `aria/batterie.py`)
- `acqua(tm, { glicole: "nessuno"|"etilenico"|"propilenico", percento })` → `{ rho, cp, tGelo }`
- `lmtd(tIn, tOut, wIn, wOut, "controcorrente"|"equicorrente")` → K, oppure `null` se le temperature si incrociano
- `fredda({ ingresso:{t,x}, uscita:{t,x}, m, p, wIn, wOut, fluido, superficieFrontale? })` → `{ Qt, Qs, Ql, condensa, portataAcqua (l/h), tAdp, bf, lmtd, UA, velocita?, avvisi:[] }`
- `calda({ ingresso, tOut, m, p, wIn, wOut, fluido, superficieFrontale? })` → `{ Qt, portataAcqua, lmtd, UA, velocita?, avvisi }`
- `verifica({ tipo, misure, nuova })` → resa con altre temperature dell'acqua (ε-NTU)

**`clima_aria.js`** → `window.EUGENIO_CLIMA_ARIA` (gemello `aria/clima.py`)
- `giornataTipo(serie, "estate"|"inverno", livello, { giorni })` → `{ t:[24], x:[24], ur:[24], h:[24], giorniUsati, oraPiccoT, oraPiccoH }` (ora locale; media dei giorni reali vicini al livello)
- `bin(serie, indici, { passo:1, fasce:[[0,4],…] })` → righe classe × mese × fascia con ore, UR, x, h
- `plausibile(serie, t, ur)` → `{ ok, urMin, urMax, urTipica, ore }` (campo fra 0,5 % e 99,5 % delle ore entro ±1 °C; `ok: null` se le ore sono troppo poche)
- `annoTipo(istat)` → serie nello stesso formato di `scelta_aria.js`, con `annoTipo: true`

**`psicro.js`**: tipi nuovi **12** raffrescamento evaporativo diretto, **13** deumidificatore a ciclo frigorifero, **14** batteria a
espansione diretta, **15** ruota essiccante; `ventilatore({ V, dP:[…], etaVent, etaMot, motoreNelFlusso, rho })` →
`{ dPtot, Pel, SFP, SFPclasse?, dT }`; `gm3(t, x, p)` umidità in g/m³; `portataVolume(m, stato)` m³/h.

Finché un modulo di un altro lavoro non c'è, si scrive un sostituto minimo **solo nelle prove**.

## Consegna di ogni lavoro
1. Commit sul proprio ramo, senza push.
2. Foglio `/home/claude/lavoro/consegne/<lavoro>.md`: cosa fa, file toccati, prove passate, scelte fatte, limiti,
   richieste agli altri, e i testi pronti per F.A.Q., Come funziona, Novità, Esempi, file per gli agenti.
3. Immagini della pagina con dati veri nei due temi e a 375 px in `/home/claude/lavoro/consegne/img/`, **guardate** prima di consegnare.
