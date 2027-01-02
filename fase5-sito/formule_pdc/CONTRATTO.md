# Pagine «Pompe di calore»: come si aggiunge un calcolo

Ogni pagina `pdc-*.html` raccoglie più calcoli e ne mostra uno alla volta. Chi aggiunge un calcolo scrive solo la dichiarazione in `sito/pdc_<nome>.js`.
Modello da imitare: `sito/pdc_scelta_a.js` (calcolo 1, brina). API dei campi e del risultato: testa di `sito/pdc_pagina.js`. Fisica comune: `sito/pdc_base.js`.

## Regole del codice
- Un file IIFE `"use strict"`, senza librerie, usabile anche in node, con in fondo `push` in `EUGENIO_PDC_STRUMENTI` e `module.exports = { strumenti, …funzioni pure }`.
- Il conto vero sta in **funzioni pure esportate** (ingressi e uscite numerici), la dichiarazione le chiama. Una formula già in `pdc_base.js` si usa da lì.
- `calcola` non tocca il DOM, non usa `fetch`, orologio o memoria del browser (solo la data di oggi, scritta come campo, se serve una scadenza). Meno di 300 ms su 10 anni orari.
- `n` = numero del calcolo; `id` corto; `titolo` al più 42 caratteri; `domanda` = una frase che dice a che cosa risponde.
- Chiavi dei campi in italiano, brevi, mai: strumento, comune, anni, clima, prova, regione, quota, pressione.
- `clima: true` solo se servono davvero le temperature orarie. Le somme della serie vanno divise per `ctx.anni`. Per il freddo o il caldo di progetto usare `ctx.serieReale`. `ctx.ore.dow`: 0 = lunedì; `mese` 1–12; `ora` 0–23 locale.
- Numeri nei testi con `fmt(v, decimali)` di `pdc_pagina.js` (punto delle migliaia, virgola, «—», «mai» per Infinity). Mai `toFixed` nei testi.
- Dati impossibili → `{ errore: "frase che dice che cosa correggere" }`, mai NaN. Per rientri infiniti usare `Infinity` come numero.

- Nomi di persone, sedi o utenze: campo con `personale: true` (fuori dal collegamento; nel PDF solo con la spunta dell'utente). Nomi letti da un file: metterli in `personali` del risultato. Una colonna di testo che non è un nome: `pubblica: true`.

## Regole dei testi
- Italiano semplice, frasi brevi, unità fra parentesi quadre nell'etichetta. Prima la risposta (`frase`), poi le cifre (3–6), poi avvisi, grafici (0–2) e tabelle (1–3).
- Testi pubblici: mai nomi di persone, forum, discussioni, date di decisioni, fasi di lavoro, agenti. Le scelte prudenti sono «ipotesi di EuGEnio».
- Prezzi: li scrive l'utente (`null`, facoltativo: senza prezzo si vede solo l'energia). Nessun prezzo di mercato, nessun dato GME.
- Ogni valore di partenza è un esempio o un'ipotesi dichiarata. Valori dei costruttori (distanze, fattori di correzione, tassi di perdita, tabelle): campo vuoto facoltativo o esempio dichiarato «prendilo dal manuale», mai spacciati per dati.
- Norme tecniche UNI, EN, ISO: si cita il numero, **mai** coefficienti, prospetti o formule della norma. Le formule fisiche (bilanci, Carnot, rumore in campo libero) sì.
- Regole di legge (F-gas, detrazioni): in un oggetto dati `REGOLE` in testa al file con articolo, fonte ufficiale (URL) e data di verifica, mostrate nel risultato con «da verificare sul testo consolidato». Se la fonte non si apre, scriverlo.
- Fonti: pubbliche e aperte, con URL controllato. Meglio nessuna fonte che una inventata: un conto di sola fisica può avere `[["Bilancio di energia e di massa", null]]`.

## Prove
- `node tests/pdc_node.js sito/pdc_<nome>.js` deve dare `errori: []` per ogni calcolo.
- `tests/test_pdc_<nome>.py`: esempi numerici svolti a mano (quelli delle specifiche) contro le funzioni pure, con node; almeno un controllo di verso o di bilancio per calcolo.
- `formule_pdc/<nome>.md`: per ogni calcolo formule, unità, ipotesi, limiti, esempio svolto.
