# Resa misurata: calcoli 57–63

Codice: `sito/pdc_misure.js`. Prove: `tests/test_pdc_misure.py`. Unità: °C, K, kW, kWh, m³, m³/h. Capacità dell'acqua: 1,163 kWh/(m³·K).
Le funzioni fra parentesi sono pure ed esportate. I calcoli 58 e 62 usano `firma_energetica.js` (firma a tratti, calendario, incertezza) e, se c'è, `curve_locali.js`.

## Lettura dei file (`leggiTabella`, `leggiMisure`, `leggiMinuti`, `leggiCurva`)
- Il file si legge solo nel browser. Testo UTF-8, UTF-16 o Windows-1252; separatore `;`, tabulazione, `|` o `,`; riga `sep=` e commenti `#` accettati.
- Date: `31/01/2026 08:15`, `31/01/26 8.15`, ISO con o senza secondi e fuso, `20260131`, `01/2026`; ora anche in colonna separata. Il mese prima del giorno si usa solo se il file lo dimostra. Le date impossibili si saltano e si contano.
- Numeri, colonna per colonna: con virgole decimali il punto è delle migliaia se è sempre seguito da tre cifre; se i due segni sono mescolati valgono tutti e due come decimali, con un avviso.
- Le colonne si riconoscono dai titoli (elettricità, calore o freddo, portata, metri cubi, mandata, ritorno, salto, temperatura esterna, umidità). Unità dai titoli: Wh, kWh, MWh, W, kW, MW, GJ; m³/h, l/min, l/h, l/s. Le potenze si moltiplicano per il passo, cioè la differenza di tempo più frequente.
- Letture progressive: riconosciute dal titolo («lettura», «contatore»…) o da almeno 30 valori sempre crescenti a piccoli passi; si usano le differenze.
- Limiti: gli orari sono civili, senza correzione per l'ora legale (nel calcolo 63 un salto all'indietro interrompe la marcia in corso). Solo le curve dei calcoli 58 e 62 accettano `.xlsx` e `.ods`, se la pagina carica `curve_locali.js`; `fflate` si carica da solo quando serve.

## 57. Resa dai contatori (`resaContatori`, `giornalieri`)
- Resa = ΣQ / ΣE, mai la media delle rese. Q = kWh letti, oppure 1,163 · V · ΔT. Lo sbrinamento ha ΔT negativo e si sottrae.
- Incertezza con due contatori: √(e_cal² + e_el²). Con acqua e salto: √[(√2·e_sonda/ΔT)² + e_portata² + e_el²], con ΔT medio pesato sui metri cubi. L'errore di calibrazione è sempre dalla stessa parte: non si riduce con il numero di righe.
- Atteso: η sul Carnot tarato sulla targa (`pdc_base.js`), alla sorgente e alla mandata di ogni riga; atteso del periodo = ΣQ / Σ(Q/resa attesa). Giudizio «in linea» entro √(incertezza² + 10 %²): il 10 % è un'ipotesi.
- Le righe con ΔT sotto 1 K restano nei totali e vengono segnalate: toglierle cancellerebbe elettricità consumata davvero e alzerebbe la resa.
- Costo = (E · prezzo + quota fissa) / Q. Pareggio = prezzo dell'elettricità / costo del calore dell'altra fonte.
- Esempio: 212 kWh termici con 83 elettrici → 2,55. Salto 5 K, sonde ±0,2 K, portata ±3 %, elettricità ±1 % → ±6,5 %.

## 58. Consumi dalla sola curva elettrica (`firmaGiorni`, `macchinaGiorno`)
- Un punto per giorno completo (almeno il 90 % delle ore): kWh e temperatura media delle stesse ore, dagli anni reali del comune.
- E = base + sh·max(0, Th − T) + sc·max(0, T − Tc), scelta automatica del modello in `firma_energetica.js`. Se vince una retta senza soglia si rilegge come solo caldo o solo freddo.
- Caldo e freddo = parte sopra la base. Base notturna = mediana delle ore 0–4 nei giorni fra Th e Tc. Giorni fuori posto: residuo oltre 3,5 volte la dispersione robusta.
- Consumo normale: q = picco·(Tzero − T)/(Tzero − Tprog); acqua dalla curva climatica; COP dal ciclo di Carnot; ore di marcia = calore / potenza a quella temperatura; oltre la potenza, resistenza con COP 1. Si aggiungono gli altri usi.
- Freddo nel giorno più caldo = sc · EER · (T media del giorno più caldo − Tc): media del giorno, non picco.
- Limiti: l'umidità estiva non entra; i carichi sempre accesi stanno nella base.

## 59. Scheda del costruttore (`parziale`, `leggiPunto`, `tara`)
- Carico chiesto = (T − 16)/(Tprogetto − 16), definizione del Reg. (UE) 813/2013, allegato I; clima medio −10, più caldo +2, più freddo −22 °C. A −7, 2, 7, 12 °C: 88, 54, 35, 15 %.
- kW dichiarati / kW chiesti: fra 0,9 e 1,1 = carico ridotto (potenza massima se T ≤ bivalente); oltre 1,1 = macchina al minimo, accesa per la quota 1/rapporto; sotto 0,9 = manca potenza. Tolleranza del 10 %: ipotesi.
- Limiti di Carnot senza salti: caldo (Tw + 273,15)/(Tw − Ts), freddo (Tw + 273,15)/(Ts − Tw). Impossibile oltre il limite, sospetto oltre il 65 % (ipotesi).
- «EER circa uguale a COP − 1» vale solo alle stesse temperature: il controllo è una domanda da fare, non un errore.
- Taratura su più punti: η di ogni punto con i salti agli scambiatori; η lineare nella differenza acqua − sorgente, costante fuori. Con due punti passa esattamente per entrambi. Pieno carico e carico ridotto restano separati.
- Esempio: 7/35 → limite 11,0; COP 4,6 = 42 %.

## 60. Verbale di collaudo (`collaudo`, `esitoProva`)
- Potenza netta = (1,163·G·ΔT·t − kWh di sbrinamento)/(t + t sbrinamento). Resa = potenza netta / potenza elettrica media su tutto il tempo.
- Alle condizioni dichiarate: resa per il rapporto delle rese di Carnot tarate; potenza in caldo ad aria con `potenzaRel`; in freddo o ad acqua la potenza non si corregge. Si aggiunge il 30 % della correzione all'incertezza (ipotesi).
- Conforme: m(1 − u) ≥ soglia. Non conforme: m(1 + u) < soglia. Altrimenti non decidibile. Soglia s = dichiarato · (1 − tolleranza scritta dall'utente).
- Sonde che servono per decidere: l'incertezza ammessa è `|1 − s/m|`; quindi `e = ΔT/√2 · √[(1 − s/m)² − portata² − elettricità² − (0,3 · correzione)²]`, con l'elettricità solo per la resa. Esempio: COP 3,602 contro 3,45 (salto 5 K, portata ±1 %, elettricità ±1 %, correzione 4,4 %) → ±0,13 K.
- Impianto: Gs = Gp(Tm − Tri)/(Tmi − Tri); ritorno mescolato = (Tm − Tmi)/(Tm − Tri).
- Esempio: 1,72 m³/h · 5 K = 10,0 kW; con 40/35/39/35 °C l'impianto fa 2,15 m³/h e la mandata contiene il 20 % di ritorno. Sonde ±0,1 K e portata ±2 % → ±3,6 %.

## 61. Diagnosi guidata (`diagnosi`)
- Ogni sintomo dà punti di partenza alle cause frequenti; misure e risposte ne aggiungono. Ordine per punteggio: 5 o più «forte», 3–5 «medio», sotto «debole». Punti e soglie sono ipotesi, non statistiche.
- Soglie principali: salto oltre 8 K = poca acqua; sotto 3 K con accensioni continue = richiesta piccola; pressione sotto 1 bar; portata sotto il 60 % di quella a 5 K; gradi persi oltre quelli del bilancio di almeno 2 K = attacchi da controllare.
- Esempio: macchina 1 m³/h a 45 °C, impianto 2 m³/h con ritorno a 35 °C → 40 °C; 5 K persi sono spiegati dal solo bilancio.

## 62. Sospetta perdita di gas (`deriva`, `caloMisure`)
- Firma sul periodo sano; si giudicano solo i giorni con temperatura già vista e almeno il 30 % di consumo dipendente dalla temperatura.
- Primo segnale: media di 14 giorni di lavoro oltre la maggiore fra soglia scritta e 2 volte l'oscillazione del periodo sano. Data del cambio: divisione che massimizza (media dopo − media prima)·√(k(n − k)/n). Il sospetto resta se da quella data l'aumento medio supera la soglia e la sua incertezza al 95 %.
- Calo apparente della resa = 1 − atteso sopra la base / reale sopra la base. Giorni miti in aumento, un solo lato in aumento, sporco e uso cambiato tolgono punti al sospetto.
- Con misure: η = resa / Carnot alle stesse temperature; calo = 1 − η adesso / η prima; incertezza √2·u.
- Esempio (curva inventata): +35 % sul consumo di caldo e freddo → calo di circa 1 − 1/1,35 = 26 %, trovato entro 6 punti e con la data entro 45 giorni. Senza guasto nessun sospetto.
- Limiti: un aumento sotto il 10 % o una curva più corta di due anni possono non bastare.

## 63. Accensioni e sbrinamenti (`cicli`)
- Soglia automatica = P5 + max(0,05 kW; 20 % di P95 − P5); si spegne sotto l'80 % della soglia. Un buco oltre 5 passi interrompe la marcia, che non entra nelle durate.
- Sbrinamento: mandata − ritorno < −0,5 K a macchina accesa. kWh tolti = 1,163·G·|ΔT|·t.
- Aria che non dà brina: `brina(T, UR)` nulla con la superficie 8 K sotto l'aria. Intervalli regolari: deviazione / media sotto 0,08 con almeno 4 intervalli (ipotesi).
- Oltre 2 minuti di passo c'è un avviso; da 10 minuti in su il conto è dichiarato non affidabile.
- Esempio: 10 minuti accesa e 10 spenta per 4 ore → 12 accensioni, 11 marce intere da 10 minuti.
