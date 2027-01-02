# Gruppi frigo, calcoli 24–28

Codice: `sito/pdc_frigo_b.js`. Prove: `tests/test_pdc_frigo_b.py`. Unità: °C, kW, kWh, m³, m³/h.

## Parti comuni
- **Carico**: `B.carico`, retta fra «T senza freddo» e «T di progetto» (al massimo 1,5 volte il progetto) nelle ore e nei giorni scelti, più una parte costante presente sempre.
- **EER**: `B.frigo`, ciclo di Carnot con salti fissi, tarato sulla targa scritta dall'utente, che vale per acqua fredda a 7 °C (calcoli 25, 27 e 28: poi si porta alla mandata scritta, circa +3 % per grado, come nei calcoli 18–23). Nei calcoli 25–28 le macchine ad aria tengono la condensazione costante (25 °C, come nei calcoli 18–23) sotto 13 °C fuori (ipotesi di EuGEnio: senza, l'EER invernale sarebbe irreale).
- Nessuna perdita a carico parziale, salvo il gruppo grande del calcolo 27.
- Medie annue = somme della serie / anni della serie.

## 24. Ondate di caldo (`ondate`)
- Aria che torna indietro: `T = Te + posto + r/(1 − r)·ΔT`; `ΔT = 1000·P·(1 + 1/EER)/(0,34·V)`, V in m³/h.
- Potenza: `P(T) = P35·(1 − calo·(T − 35))`. Fra taglio e arresto scende in linea retta fino a `resto·P35`; oltre l'arresto vale 0. Con il secondo punto di catalogo: `calo = (1 − P2/P35)/(T2 − 35)`.
- Pompa di calore: `P35 = potenza in caldo a 7/35 · quota` (70 %, ipotesi), ridotta di `ore ACS/24` nel confronto con il carico.
- Ore scoperte: `carico > P`, sulla **serie reale** (`ctx.serieReale`), per anno di calendario; anni con meno di 30 giorni esclusi, quelli incompleti segnati. Taglia al 99 %: quantile di `carico/P(T)·P35`.
- Pompa di calore, due stagioni: carico · quota di stanze raffrescate insieme; `taglia in caldo = max(inverno; taglia estiva al 99 % / quota freddo)`. Elettricità estiva: `Σ min(carico; P)/EER`.
- **Esempio due stagioni**: 15 kW di picco · 60 % = 9 kW; inverno 6 kW, quota 70 % → max(6; 9/0,7) = 12,9 kW, 2,1 volte l'inverno.
- **Esempio**: ΔT 10 °C, r = 10 % → +1,1 °C; r = 20 % → +2,5 °C. 100 kW, EER 3, 39.216 m³/h → ΔT 10 °C. Con calo 1 %, taglio 43, arresto 46, resto 50 %: 42 °C → 93 kW; 44,5 °C → (92 + 50)/2 = 71 kW; 46,1 °C → 0.
- **Limiti**: carico solo sensibile (il latente va aggiunto dall'utente); taglio e arresto sono esempi, il dato vero è sul manuale.

## 25. Aria, torre o dry cooler (`condensa`)
- Acqua al condensatore: torre `Tbu + avv`; dry cooler `Te + avv`; adiabatico `Te − eff·(Te − Tbu) + avv` sopra la soglia; mai sotto il minimo (di partenza 20 °C, cioè condensazione a 25 °C come nei calcoli 18–23).
- Calore `Qc = Qf,gruppo·(1 + 1/EER) + Qf,gratis`. Evaporata `Qc/675` m³ (2.430 kJ/kg); spurgo `evaporata/(C − 1)`; reintegro `evaporata·C/(C − 1)`.
- Adiabatico: l'aria scambia Qc scaldandosi di ΔTa; raffreddarla prima di δ gradi costa `Qc·δ/ΔTa/675` m³, più lo spurgo. ΔTa deve stare sotto avvicinamento + 5 °C.
- Ausiliari: kW fissi, oppure proporzionali al carico e mai sotto il 30 %.
- Freddo gratis: `quota = (Tr − T)/(Tr − Tm)` fra 0 e 1, con `T = T acqua + scambiatore`.
- Acqua a perdere: `m³ = Qc/(1,163·ΔT)`. L'EER è tarato con 5 °C di salto al condensatore: la temperatura equivalente è `T ingresso + ΔT − 5`.
- Brina sul dry cooler d'inverno: `B.brina > 0`, da ottobre ad aprile.
- **Esempio**: 26 kW, EER 4, 30 °C → 32,5/(1,163·30) = 0,93 m³/h. 10 kW, EER 4, 7,2 °C → 1,49 m³/h. Cicli 4 → reintegro = 4/3 dell'evaporata.
- **Limiti**: avvicinamento costante (quello della torre cresce con il freddo); l'evaporata è un massimo; glicole e sporco esclusi.
- Legionella: solo il rimando alle linee guida nazionali.

## 26. Pompe che girano per niente (`pompe`)
- `G = P/(1,163·ΔT)`; `Ppompa = G·H/(367·η)`, H in metri.
- Portata variabile: `G = P/(1,163·ΔTprogetto)` fra il minimo e la portata di oggi; `H = Hn·[f + (1 − f)·(G/Gn)²]`, `f` = prevalenza fissa (A) oppure 0 (B); perdite fisse di motore e inverter = quota della potenza di targa.
- Il calore delle pompe si somma al carico: kWh in più del gruppo = kWh pompe · media di 1/EER.
- **Esempio**: 50 m³/h, 30 m, 68 % → 6,0 kW. A metà portata con f = 50 %: 6,0·0,5·0,625 = 1,9 kW; con f = 0: 1/8.
- **Limiti**: rendimento della pompa costante; servono valvole a due vie.

## 27. Piccolo freddo fuori stagione (`fuori-stagione`)
- Solo i mesi in cui la centrale non è accesa per l'edificio.
- Gruppo grande: `L/(EER·k) + pompe`, `k = B.caricoParziale(L/P)`. Piccolo: `L/EER + ausiliari`. Freddo gratis: quota come sopra, resto al piccolo; usato solo nelle ore in cui consuma meno.
- Carico oltre cui conviene la centrale: uguaglianza fra i due consumi, con ausiliari del piccolo in proporzione al carico (bisezione).
- Banchi frigo: condensatore nel locale `E + M·c·ΔT/3600`; fuori `M·c·ΔT/3600 − E·EER`. `E` è l'elettricità **misurata**, che comprende già il lavoro per la merce: moltiplicare la merce per (1 + 1/EER) la conterebbe due volte.
- **Esempio**: 20 kW su 400, minimo 25 %, perdita 15 % → k = 1 − 0,15·(1 − 0,2) = 0,88. Con EER 3 e 8 kW di pompe: 20/2,64 + 8 = 15,6 kW; piccolo EER 4 e 0,5 kW: 5,5 kW. Merce 100 kg/h, 18 °C, 3,5 kJ/(kg·°C) → 1,75 kW.

## 28. Freddo di notte e accumulo (`accumulo`)
- Capacità: acqua `1,163·V·ΔT·utile`; ghiaccio `V·kWh/m³` (45, ipotesi).
- Costo di un kWh di freddo: diretto `prezzo/EER`; accumulato `prezzo·(1/EERcarica + pompe)/(1 − perdita)`.
- Ogni ciclo va dall'inizio della carica alla stessa ora del giorno dopo. Le ore di carica in ordine di costo crescente si abbinano a quelle di uso in ordine di costo decrescente, finché conviene, entro capacità, potenza libera e carico.
- Potenza: −1 % per °C d'aria sopra 35, −3 % per °C d'acqua più fredda (ipotesi).
- La potenza di targa vale per acqua a 7 °C: +3 % per °C di mandata in più.
- Fasce: deliberazione 181/06, con feste nazionali (dal 2026 anche il 4 ottobre, legge 151/2025) e lunedì di Pasqua. Prezzi solo dell'utente; senza prezzi si minimizzano i kWh.
- **Esempio**: capacità 100 kWh; uso 50 kWh a 0,10 e 80 kWh a 0,20; carica 60 kWh a 0,05 e poi a 0,08 → si tolgono 80 + 20 kWh, guadagno 16 + 2 − 3 − 3,2 = 11,8. Serbatoio da 60 m³, 7 °C, 90 % → 440 kWh.
- **Limiti**: conosce già il giorno dopo; quote di potenza e fotovoltaico non contati.
