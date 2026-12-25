# Motore di calcolo del cogeneratore – note (25/12/2026)

Moduli senza pagina, usabili nel browser, in un worker e con Node. Ordine degli script: `car_calcolo.js`, `chp_calcolo.js`, `chp_consumi.js` (in `fase5-sito/sito/`). Nessuna libreria, nessuna rotta del server, nessun dato di mercato.

| File | Contenuto |
|---|---|
| `chp_calcolo.js` (`EUGENIO_CHP`) | porto di `simula.py` (foglio v5): calendario, carichi, sei modalità, accumulo, assorbitore, economia in 3 scenari (un quarto se compilato), emissioni, 10 taglie, modelli, sensibilità; proposte aggiuntive in `OPZIONI`, tutte spente |
| `car_calcolo.js` (`EUGENIO_CAR`) | rendimenti di riferimento, PES, quota CHP, soglie, RISP, certificati, accise, budget di dissipazione (formula chiusa e bisezione) |
| `chp_consumi.js` (`EUGENIO_CHP_CONSUMI`) | curve elettriche orarie e a 15 minuti, gas giornaliero e mensile, 12 mesi × F1/F2/F3 |
| `parametri_chp.json` | valori di norma con atto, articolo, URL, stato; elenco `differenze` tra la verifica del 13/11 e la rilettura del 25/12 |

La pagina deve caricare `parametri_chp.json`: va copiato (o generato) sotto `sito/dati/`, perché la fase 13 non è servita dal sito.

## Uso
```js
const norme = EUGENIO_CAR.tabelle(json);                 // da parametri_chp.json
const p = EUGENIO_CHP.prepara(ingressi, norme);          // ingressi con i nomi definiti del foglio (campi.json)
const r = EUGENIO_CHP.esegui(p, { dettaglio: true });    // totali, matrice mese × fascia, ore, avvisi, taglie
```
Mancano dati obbligatori → errore con `mancanti` (elenco dei nomi). Prezzo dell'immessa o dei certificati vuoto → 0 € e un avviso; acquisto, gas → errore. `r.matrice` ha 36 valori per grandezza (mese × 3 + fascia).

Opzioni: `p.opz = { R4: { attiva: true, … } }` oppure `R4 = "Sì"` e `R4_OrigineCarico = …`; valgono anche i nomi già presenti in `foglio/campi.json` (per esempio `LimImmissione` per C1). In `OPZIONI` ogni ingresso ha `pred` (applicato: soglie e scenari delle proposte) oppure `prop` (solo da mostrare). Senza `pred` l'ingresso è obbligatorio.

## Parità
Con `simula.py` e con i valori del foglio ricalcolato, sul caso di riferimento (dati fuori dal repository): 10 varianti su 10, scarto relativo massimo 9·10⁻¹⁴ su totali, economia dei 3 scenari, CO₂, 10 taglie e 10 modelli; sensibilità ±30 % uguale al foglio in 4 celle controllate e nei prezzi di pareggio.
Nel repository: 11 casi sintetici (`caso_sintetico` in `test_chp_calcolo.py`, seme fisso) con i valori attesi scritti da `simula.py`, tolleranza 10⁻⁹. Coprono anche accumulo e assorbitore insieme, rendimento globale sotto 75 %, IVA detraibile, vapore, zona B, anno 2025 e 2024.
Per rifare gli attesi: eseguire `simula.esegui` sostituendo `leggi_parametri` con il dizionario di `caso_sintetico()` più ogni variante, e scrivere i valori nell'ordine di `CHIAVI` e `CHIAVI_TAGLIE`.

## Scelte da conoscere
- **Modo economico**: resta la regola del foglio (piena potenza se il margine dell'ora è positivo, altrimenti segue il calore, altrimenti spento). Non cerca il minimo assoluto e non conta avviamenti, CO₂, acqua della torre e certificati.
- **C1** tiene conto del risparmio dell'assorbitore e del fotovoltaico: l'immissione non supera mai il limite; se serve, si taglia il fotovoltaico.
- **C2** confronta funzionamento fisso, regolazione rifatta e impianto spento. La regolazione cambia solo con il modo economico o con `MARGINE`; altrimenti lo dice.
- **C8** offre due basi: tutto il gas del cogeneratore (`chp`, come la proposta) o la differenza rispetto alle caldaie (`differenza`). Va scelta.
- **C10**: sul calore venduto si toglie il gas di caldaia evitato, che altrimenti si conterebbe due volte.
- **D14**: vince la potenza più alta con meno unità accese; ore di macchina divise in parti uguali. PES, soglia di 1 MWe e K guardano la potenza totale: da verificare se per la norma conta la singola unità.
- **E3**: la disponibilità si applica alle ore già al netto dei fermi programmati (`FermoOre`): non mettere gli stessi fermi in tutti e due.
- **R1, R2, R3**: l'intercooler si toglie una volta sola; R3 riduce solo la quota ad alta temperatura.
- **R4**: con `bollette` le perdite sono già nel carico e cambia solo il calore utile per il PES; con `fabbisogno` serve la serie alle utenze, altrimenti errore.
- **R5** chiede il costo dell'accumulo (€/kWh), che il foglio non aveva: entra nell'investimento.
- **R6**: gli ausiliari del cogeneratore non pagano l'accisa elettrica (art. 52 c. 3 lett. a, D.Lgs. 504/1995).
- **X5**: con ηel e ηth ridotti dello stesso fattore il calore per kWh elettrico non cambia; sale il gas.
- **FV**: serie facoltativa, uguale prima e dopo. Se la curva elettrica è il solo prelievo di un sito che ha già i pannelli, il fotovoltaico è già dentro e la serie non va aggiunta.
- **Accumulo**: come nel foglio non cambia la regolazione, salvo `R5_SegueAccumulo`.
- **4 ottobre**: festivo dal 2026 solo se scritto in `FestaExtra` (come il foglio); il motore avvisa.
- **Ora legale** (`chp_consumi.js`): 24 ore al giorno; l'ora doppia di ottobre si dimezza, quella mancante di marzo è la media delle vicine; con `cambioOra: "somma"` resta l'energia scritta nel file.
- **Budget di dissipazione**: di solito limita prima il 75 % di rendimento globale, non il PES. Sotto soglia l'unità si divide, non si perde la CAR.

## Limiti
- Passo orario: avviamenti e picchi dentro l'ora non si vedono; autoconsumo un po' ottimistico.
- `GasOrarioMis` e `FrigoMis` di `campi.json` non sono ancora letti dal motore; nemmeno il dettaglio di ghiaccio e bassa temperatura.
- Le proposte C4, C5 (oltre al prezzo), C6, C7, C9, C11, C12, D5, D7, D9, D10, D15, E2, E5-E9, T5, T6, X1, X6-X10 e L1-L5, L8-L10 non sono in questo motore.
- I formati del portale sono provati su file sintetici costruiti dalla descrizione della skill load-curve, non su un'esportazione vera.
- `numero()` di `cer_fv_calcolo.js` legge «0.250» come 250 (il punto con tre cifre è preso per migliaia); non toccato qui. `chp_consumi.js` decide il segno decimale sull'intero file.

## Tempi (Node 22, 2 core, mediana)
Un caso 3-4 ms · 10 taglie + 10 modelli 42-44 ms · 10 taglie × 4 assorbitori 0,11-0,22 s · C2 con pareggio rifatto 0,19-0,31 s · 302 modelli 0,6 s (due misure, la seconda con la macchina occupata). Un telefono può essere alcune volte più lento (non misurato).

## Questioni aperte
1. PCI e CO₂ del gas: 9,849 kWh/Sm³ e 2,004 kg/Sm³ (foglio v5) o 9,525 e 2,026 (ISPRA, pagina Emissioni, `campi.json`). Sono due coppie da non mescolare.
2. IVA sul gas del cogeneratore (10 o 22 %) e accisa per gli ospedali: stato «da verificare».
3. C8: base `chp` o `differenza`.
4. Perdite di rete per i certificati (DM 2011 o Reg. UE) e K medio pesato: «da verificare».
