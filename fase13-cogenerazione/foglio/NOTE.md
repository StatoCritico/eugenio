# Foglio Excel del piano CHP: note di costruzione (25/12/2026)

Base del nuovo foglio, con un caso d'esempio inventato. Nessun dato vero in questa cartella.

| File | Contenuto |
|---|---|
| `campi.json` | definizione unica degli ingressi: 171 voci (103 attive, 68 previste), 20 tabelle, 9 serie. L'`id` è il nome definito del foglio, uguale a quello del v5 |
| `disposizione_v4.json` | foglio originale: testi, formule, stili, larghezze, unioni, convalide, stampa, 13 grafici (XML senza valori). Le celle che contenevano un dato hanno solo «ingresso» |
| `calcolo.py` | tutte le formule: catena con nomi, celle di Piano con il motivo del cambio, colonne orarie |
| `costruisci_piano.py` | genera il file. `--caso FILE.json`, `--vuoto`, `--mappa` |
| `mappa_celle.json` | generato: indirizzo in Dati di ogni ingresso, celle di Piano cambiate con il motivo, risultati con nome |
| `verifica.py` | struttura, fedeltà al v4, cicli, bilanci, parità con `simula.py` (indicare la cartella: non è nel repository) |
| `tests/test_foglio.py` | 14 varianti sintetiche; con `--privato` cerca dati veri nei file |

```
python3 costruisci_piano.py --out piano_CHP.xlsx --mappa
python3 verifica.py piano_CHP.xlsx --simula CARTELLA
python3 tests/test_foglio.py --simula CARTELLA
```
Servono openpyxl, numpy e LibreOffice. Il file nasce da openpyxl; LibreOffice calcola solo i valori, riportati poi nel file.

## 1. Celle dubbie del progetto, lette sul v4

«Errore del progetto» = il progetto del 25/12 supponeva altro.

| Cella | Che cos'è davvero | Voce in Dati | Errore del progetto |
|---|---|---|---|
| E2 | potenza delle caldaie, MW | `PotCaldaie` | |
| A3 | lettera del modello nella gamma R28:T45 | `ModelloScelto` | |
| G3, E3 | formule: kWe e kWt del modello | – | |
| K2 | maggiorazione della taglia consigliata | `MaggTaglia` | |
| U1, U2 | quota di ore e soglia di carico per la taglia consigliata | `PercTaglia`, `SogliaTaglia` | |
| K3 | formula: rapporto elettrico/termico per taglia | – | |
| I3 | potenza dell'assorbitore, kWf | `PotAss` | |
| I4 | COP dell'assorbitore, % | `COPass` | sì: indicata come quota di calore |
| I5 | ore al giorno dell'assorbitore | – | ora è un risultato |
| I6 | **prezzo dell'acqua, €/m³**, senza effetto | `PrezzoAcqua` (prevista) | sì: indicata come COP o EER |
| L3, L4 | recupero a bassa temperatura dall'assorbitore: kWt e % | `PotRecBT`, `QuotaRecBT` | |
| S2, T2 | moltiplicatori dei carichi | `MoltTh`, `MoltEl` | |
| T4:T6 | **profili di utenza**: termico, frigorifero, elettrico | `CatTermico`, `CatFrigo`, `CatElettrico` | sì: T4 indicata come modello |
| V3:X3 | ore settimanali della fascia (55/41/72) | – | ora calcolate |
| A7 | regime 1–20 | `RegimeScelto`, `UsaPers` | |
| A8 | intestazione «R» (raffrescamento), non un ingresso | – | |
| A10:A21 | **«x» = mese con freddo: era un ingresso** | `FrigoMese` > 0 | sì: mancava |
| E23 | prezzo del gas | `PGcald` | sì: indicata come fascia elettrica |
| F23:H23 | elettricità acquistata F1–F3 | `PrezzoAcqF` | |
| E24 | formula: costo dell'energia prodotta | – | sì: indicata come ingresso |
| F24:H24 | elettricità immessa F1–F3 | `PrezzoCesF` | sì: il progetto la cercava in E36:G36 |
| C26, G26 | accumulo di ghiaccio: giorni coperti, calore latente | `CopGhiaccio`, `FrigKg` | sì: collegate allo scambio sul posto |
| E28, G28 | CO₂ del gas (g/Sm³) e della rete (g/kWh) | `CO2gas`, `SelCO2` | |
| I28 | formula 0,25 × 0,88 = 0,22 Sm³/kWh | `SC` | |
| L29 | formula dal PCI in E61 | `PCI` | sì: indicata come ingresso |
| E30 | **zona climatica A–F** (serve solo alla 21bis) | `ZonaDPR412` | sì: indicata come combustibile |
| G30, I30, L30 | accisa gas, accisa elettrica, prezzo TEE | `AccGasTh`+`AddizReg`, `AccEl1`, `PrezzoTEE` | |
| E31, I31 | rendimento caldaie, COP dei frigo | `EtaCaldaie`, `EERfrigo` | |
| G35 | manutenzione, €/h per kWe = €/kWh a pieno carico | `ManutOverride` o modello | |
| E36, G36 | olio: kg/MWhe, €/kg | `OlioKg`, `OlioPrezzo` | sì: indicate come prezzi d'immissione |
| G38 | calore dissipato per kWh dei ventilatori | `RappDissip` | |
| E41, G41 | tasso di sconto, durata (F41 e F42 sono unità di misura) | `Tasso`, `Durata` | |
| E42 | investimento, k€ | `InvestOverride` o €/kWe del modello | |
| C43 | BT o MT (D43 è nascosta e vuota) | `Tensione` | |
| E46, I46, N46 | combustibile, recupero, zona A/B | `Combustibile`, `TipoRecupero`, `ZonaClima` | |
| C55, C59 | combustibile (scheda 21bis) | `Combustibile` | |
| J54, J55 | tep/MWh elettrico e termico | `TepEl`, `TepCB` | |
| E65 | certificati verdi, sempre 0 | – | |
| E174 | vita utile, h | `VitaOre` | sì: indicata fra tassi e anni |
| C176, C177 | costo della revisione e momento, in quota | `RevPerc`; ore dal modello | sì: come sopra |
| J185:N187 | 4 scenari (J base, L, M, N); K è nascosta e spuria | `Tasso…4`, `CrescEl…4`, `CrescGas…4` | |
| V27:V72 | tre blocchi: 27–38 F1, 44–55 F2, 61–72 F3; tra i blocchi totali e titoli | `ElFattMF` | |
| AB4:AB8763 | gas ora per ora, vuota ma **usata** dalla formula di AC | `GasOrarioMis` | sì: mancava |
| AX4:AX8763 | elettricità dei frigo ora per ora, vuota | `FrigoMis` | sì: non era tutta libera |
| AL | formula mese × 10 + fascia, nascosta: **non è libera** | – | sì |
| AG:AK, BF+ | ore, numero d'ora, mese, fascia; da BF in poi vuote | – | |

Altre correzioni al progetto:
- **E40 è negativo quando si risparmia**: la formula proposta per G42 (`SE(E40>0;…)`) avrebbe detto «non rientra» per i progetti buoni.
- **E32 è combustibile, non fabbisogno termico**: la copertura L23 va divisa anche per il rendimento.
- W10 non si divide per S2, perché W22 è anche il consumo usato nei costi; S2 entra solo nello scarto X.
- Il fermo **non** è più una riduzione proporzionale: è un blocco di ore vere, come nel v5.
- `auto!L164:Y182` contiene 9 modelli con dati, non 7.

Uso reale delle colonne: tutte le formule orarie sono uguali lungo la colonna, tranne BD e BE (vedi punto 2).

## 2. Errori del v4 corretti

I 16 di `ANALISI.md`, nella stessa cella (elenco completo con il motivo in `mappa_celle.json`), più tre trovati ora:
- **17** da riga 368 in poi BD (residuo) e BE (carico %) leggono l'ora successiva;
- **18** E143 dimentica manutenzione, olio e ventilatori: E143 + F143 non dava G143;
- **19** il grafico «orario» fa partire il calore dalla riga 8 e l'elettricità dalla 4.

Anche F126:G137 sono cambiate: prima erano differenze di medie su basi diverse, ora vengono dalle ore simulate.

## 3. Grafici

12 in Piano più «orario»: posizione, tipo, serie, titoli, assi e colori recuperati dalla conversione di LibreOffice, che contiene **anche «orario»** (nel progetto risultava perso).
- «orario» era senza titolo: aggiunti titolo e citazione; tolta la griglia verticale, che con 8.784 ore copriva le curve in nero. Non recuperati: eventuali particolari del BIFF che la conversione non riporta; non ho un Excel per confrontare.
- Tolte 4 serie che puntavano a colonne nascoste (D nei grafici 2–4, K nei flussi di cassa): non si vedevano nemmeno prima e in LibreOffice svuotavano il grafico.
- I grafici 3, 6 e 7 sono più bassi di una riga, per far posto alla citazione.

## 4. Scelte

- **Nome «Piano»** al posto della sigla originale (domanda aperta).
- **PCI 9,525 kWh/Sm³ e CO₂ 2,026 kg/Sm³** (ISPRA 430/2026, già nel repository) al posto di 9,849 e 2,004 del v5. Le due voci vanno cambiate insieme.
- Regimi 17–20: quelli del v5, al posto dei quattro personalizzati (vuoti nel v4).
- Voci «solo foglio» (`solo_foglio: true`): non sono in `simula.py`; con i predefiniti non cambiano i risultati. Se la pagina le usa, il motore deve calcolarle.
- **Recupero a bassa temperatura (L3, L4, N10:N21): oggi vale sempre 0.** Con la logica del v5 l'assorbitore usa solo calore in eccesso, cioè nelle ore in cui il carico è già coperto. Avrà effetto solo con la priorità all'assorbitore (proposta T3).
- `auto`: restano solo le tabelle usate, nelle stesse posizioni; da AH in poi la catena di calcolo con nomi.
- La tabella dei flussi mostra 20 anni come l'originale; il VAN li conta tutti, fino a 30.
- Nomi con numero in fondo: `VAN_2`, `TIR_2`. Senza trattino sarebbero indirizzi di cella (VAN2) e Excel li rifiuta.
- Modelli: 4 taglie generiche. Il database completo si passa con `"modelli"` nel file del caso.

## 5. Posti lasciati per le risposte

- Parti nuove (10 taglie, sensibilità, controlli, consuntivo): nota in Piano!B214; nessun foglio «Approfondimenti» creato.
- Scheda 21bis A50:M78: al suo posto, in grigio, con il titolo «superata, riquadro in attesa di decisione».
- 68 voci del forum e 3 serie con `attivo: false`: gruppo 17 di Dati, in grigio. Nessuna formula le usa, tranne `PrezzoAcqua`, che I6 mostra soltanto.

## 6. Verifiche (25/12/2026, LibreOffice 24.2)

| Prova | Esito |
|---|---|
| ricalcolo | 446.938 formule, 0 errori |
| cicli | 0, da analisi delle dipendenze su 15.325 celle (righe orarie 4–12 e 8785–8787, il resto è uguale) |
| etichette v4 al loro posto | Piano 512 su 543 identiche; le altre 31 cambiate di proposito (23 da € a k€, più H35, H40, F48, A50 e i 4 nomi degli scenari in riga 189) |
| larghezze, unioni, formati | tutti uguali, tranne l'allineamento di A10:A21 |
| parità sul caso sintetico | 60 grandezze, scarto massimo 3e-12; ora per ora sotto 1e-8 kWh |
| 14 varianti sintetiche | tutte in parità (bisestile, senza misure, gradi giorno, accumulo, economico, assorbitore, regime 16, in perdita, fermo, senza prezzi, taglia 1,3…) |
| caso reale, solo in locale | 10 varianti su 10 contro gli esiti del v5: 44 grandezze ciascuna, scarto massimo 4,4e-12 |
| peso | 7,4 MB |
| dati veri | nessuno trovato nei file; controprova riuscita su un file che li contiene |

Il numero 1.200.000 che la ricerca segnala è la soglia di legge dell'accisa elettrica, in kWh al mese.
Gli scarti dell'ordine di 1e-12 vengono dai valori salvati con 12 cifre.

**Non provato**: apertura in Excel; pulsanti dei gruppi, elenchi a discesa e foglio grafico in Excel. `simula.py` e il v5 sono dello stesso autore: la parità prova che le formule sono state riportate bene, non che il modello sia giusto. Gas orario e frigo misurati sono provati con un caso apposito (totali attesi e bilanci tornano), non con `simula.py`. L'accumulo di ghiaccio ripete la formula del v4, senza riscontro.

**Limiti**: senza anno o senza modello scelto il foglio mostra errori #N/D (circa 134.000 celle): la colonna Stato segnala «MANCA». Restano 0,6 MB di margine sugli 8 MB. Il file riempito dalla pagina deve togliere i valori salvati delle formule, altrimenti LibreOffice mostra i numeri dell'esempio.
