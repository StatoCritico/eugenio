# Scelta e taglia, calcoli 7–11 (`sito/pdc_scelta_b.js`)

Prove: `tests/test_pdc_scelta_b.py`. Fisica comune (COP, brina, curva dell'acqua, carico orario): `sito/pdc_base.js`.

**Riscaldamento acceso** (7, 9 e 8 se il solare aiuta anche il riscaldamento; nell'8 la chiave è `stagione`): mesi scelti dall'utente, di partenza ottobre–aprile, come nei calcoli 2–5 (`B.STAGIONI`).

## 7. Basta il contatore?
- `P = calore/COP + circolatori + resistenza + altri consumi + apparecchi a orario` [kW], ogni ora o ogni quarto d'ora (file con i quarti).
- Potenza disponibile = 1,1 · impegnata fino a 30 kW, poi uguale (oppure scritta). Livelli: 0,5 kW fino a 6, 1 kW fino a 10, 5 kW fino a 30 (ARERA); oltre, kW intero.
- Picchi: il più alto fra serie per l'energia e serie reale. Ore oltre: serie per l'energia, divise per gli anni.
- Gestore: si fermano apparecchi rinviabili, resistenza, pompa, in quest'ordine. Il calore mancato `D` si recupera con la potenza libera del contatore e della macchina. Gradi persi = `D / (τ·H)`, mai più di `20 − T progetto`, `H = picco/(20 − T progetto)`: stima prudente, perché trascura che una casa più fredda disperde meno.
- Curva dell'utente: stessa data e ora in ogni anno della serie; l'ora doppia di ottobre torna alla media; le ore mancanti non si contano. I giorni della settimana del file non coincidono con quelli della serie.
- Costi fissi = spesa/durata (15 anni se manca) + costi annui + quota · kW impegnati. Senza energia e senza interessi.
- Esempio: limite 3 kW; casa 1 + auto 1 + pompa 2 = 4 kW → rinviato 1 kWh dell'auto; casa 2 + pompa 2 (COP 3) → 1 kWh elettrico, 3 kWh di calore rinviati.
- Limiti: spunti, sbrinamenti e cotture brevi non si vedono.

## 8. Con il solare termico
- Sole del giorno sull'orizzontale `H = kRs·√(Tmax − Tmin)·Ra`, kRs 0,16 interno e 0,19 costa, `H/Ra` fra 0,05 e 0,75. Ra dalla latitudine e dal giorno.
- Diffusa `Hd/H = 1 − 1,13·H/Ra` (Page, minimo 0,1); ore con Collares-Pereira–Rabl e Liu-Jordan; piano verso sud, cielo uniforme, riflessione del terreno 0,2.
- Collettore [kWh/m²]: `η0·I − (a1·ΔT + a2·ΔT²)/1000`, temperatura media fissa. Oppure 12 valori mensili dell'utente, divisi in parti uguali fra i giorni.
- Serbatoio `1,163·V·(Tmax − Trete)/1000` kWh: passa il calore da un giorno all'altro; prima l'acqua calda, poi il riscaldamento.
- Elettricità risparmiata = Σ calore usato / COP del giorno − circolatore. Gas evitato per confronto: rendimento 0,9 e 9,525 kWh/Smc.
- Fotovoltaico sulla stessa superficie = sole sul piano · area · rendimento · resa · quota usata in casa.
- Esempio del serbatoio: 12 kWh al giorno, richiesti 10, capacità 3 → giorno 1 ne avanzano 2, giorno 2 se ne tengono 3 e se ne perde 1.
- Limiti: sole stimato dalla temperatura (ordine di grandezza); temperatura del collettore fissa; brina non contata.

## 9. Con teleriscaldamento o biomassa
- COP di pareggio = `prezzo elettricità · resa scambiatore / prezzo calore`. Rete prima della pompa se è in orario e il COP dell'ora (brina compresa) è sotto il pareggio; altrimenti la rete aiuta solo se la pompa non basta.
- Se lo scambiatore è meno caldo dell'acqua richiesta, la rete dà `(Tscamb − 20)/(Trichiesta − 20)` del calore.
- Temperatura di scambio: dal COP senza brina, per bisezione fra −25 e 20 °C.
- Legna: `avanzo = kg·PCI·η − Q·ore`; `m³ = avanzo/(1,163·(Tmax − Tini))`; ore sopra il limite = parte del fuoco + scarico `(Tfine − Tlim)·1,163·V/Q`.
- Esempio: 0,30 e 0,10 €/kWh, resa 0,9 → 2,7. Legna 60 kg · 4 · 0,85 = 204 kWh, 20 kW per 5 ore → 104 kWh, 1.987 litri da 40 a 85 °C; con 2.000 litri fermo di 6,8 ore.
- Limiti: serbatoio tutto alla stessa temperatura e senza perdite; niente verifica delle sicurezze.

## 10. Ripresa dopo un'assenza
- Due capacità: `Ca·dTa/dt = P − H·(Ta − Te) − G·(Ta − Tm)`, `Cm·dTm/dt = G·(Ta − Tm)`; passo implicito.
- Ipotesi di EuGEnio: Ca 10 Wh/(m²·K); Cm 40, 80 o 130; G 10 W/(m²·K); ritardo dei terminali 0,1, 0,3 o 3 ore (`P·(1 − e^(−t/ritardo))`).
- Anticipo: per bisezione, l'ultima accensione che porta l'aria a temperatura al rientro. Oltre 240 ore: «mai».
- Calore = `H·∫(Ta − Te)`; spegnere usa il COP con l'acqua della ripresa, tenere caldo quello normale.
- Con una temperatura minima: elettricità = `Qtenuto/COP normale + (Q − Qtenuto)/COP ripresa`, `Qtenuto` = calore dato prima della ripresa per non scendere sotto la minima. Esempio: 168 ore a 18 °C invece di 20 (casa di partenza, 5 °C fuori) → circa 22 kWh elettrici in meno.
- Esempio a una capacità: C 10 kWh/K, H 0,25 kW/K, 0 °C fuori: dopo 10 ore 15,6 °C; con 10 kW servono circa 8 ore.
- Limiti: esterno costante, niente sole, niente calore interno, niente brina.

## 11. Casi particolari
- **Uso saltuario**: settimana tipo ripetuta due volte con il modello del calcolo 10, giorni d'uso di fila; costo = energia/resa · prezzo + manutenzione + spesa/durata.
- **Radiante verso il basso**: `giù = (Ro·q + Ti − Ts)/Ru`; `base = (Ti − Ts)/(Ro + Ru)`; se il carico comprende già la base si aggiunge `giù − base`. Isolante per dimezzare: `λ·Ru`. Esempio: 50 W/m², 0,15, 2, portico a −5 °C → 16,25; 11,63; 4,62 W/m² (1,16 kW su 250 m²). Con Ru 0,5 e cantina a 10 °C: giù 35, base 15,4, da aggiungere 19,6 W/m².
- **Sfioro**: portata minima − zone sempre aperte; zone da lasciare aperte partendo dalle più grandi; pompa `m³/h · m/(367·η)`. Esempio: 1.200 − 150 = 1.050 l/h, 3 zone.
- **Aria di mare**: confronto con le distanze del manuale, scritte dall'utente; nessuna distanza proposta.
