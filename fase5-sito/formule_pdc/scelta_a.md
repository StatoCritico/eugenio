# Scelta e taglia, calcoli 1–6

Codice: `sito/pdc_scelta_a.js`. Prove: `tests/test_pdc_scelta_a.py`. Fisica comune: `sito/pdc_base.js`.
Simboli: `te` aria esterna, `tp` progetto, `tz` temperatura sopra cui non serve calore, `tw` mandata, `tr` ritorno [°C]; `q` carico [kW]; `φ = (tz − te)/(tz − tp)`, fra 0 e 1,5. Carico `q = φ·picco`, solo nei mesi scelti.
Ogni valore di partenza è un esempio o un'ipotesi di EuGEnio. Le somme sulla serie sono divise per gli anni.

**Comune a 3, 4, 5.** COP = COP di targa · Carnot(te, tw)/Carnot(7, 35), fra 1 e 9. Potenza: `potenzaRel` (−2,2 %/K d'aria sotto 7 °C, −0,5 %/K d'acqua sopra 35 °C). Brina ora per ora: `COP netto = COP − perdita·(COP − 1)`,
potenza · `(1 − perdita·(1 − 1/COP))`. Acqua: `curvaAcqua` (retta fino a 25 °C con 20 °C fuori, minimo 28 °C).

## 1. Brina
Superficie `Ts = te − 8`. Se `Ts < 0` e `Δx = x(te, UR) − x_ghiaccio(Ts) > 0`: ghiaccio `g = 3600·Δx/(1,006·8 + 2834·Δx)` [kg per kWh preso dall'aria]; perdita `= g·0,093/0,5`, al più 0,5.
Carico solo nei mesi scelti (di partenza ottobre–aprile), come nei calcoli 2–5.
Limiti: crescita della brina e comando dello sbrinamento dipendono dal costruttore.

## 2. Radiatori
- Acqua media per la stanza: `ti + 50·(φ·P/Q50)^(1/n)`; mandata = media + `φ·salto/2` (portata fissa). Decide la stanza con P/Q50 più alto: con lo stesso esponente è la stessa a ogni carico.
- Elementi da aggiungere a mandata `T`: `f = ((T − salto/2 − ti)/50)^n`, `⌈(P − Q50·f)/(Qelemento·f)⌉`; se `T − salto/2 ≤ ti`: impossibile.
- Retta per la centralina: tangente alla curva nel punto di progetto: a `tz` vale `ti + ΔT·(1 − 1/n)`, dove ΔT è quello di progetto. La curva è concava: la corda fra i due estremi lascerebbe freddo a metà stagione, la tangente mai.
- Prova in un giorno freddo: `φ = (tz + ti_prova − ti − te_prova)/(tz − tp)`; `ΔT progetto = ΔT prova/φ^(1/n)`; salto/φ. Sotto φ = 0,2 non si estrapola.
- **Esempio**: 1.500 W, radiatore da 2.000 W, n 1,3, salto 10: ΔT = 50·0,75^0,769 = 40,07, mandata 65,1 °C. A 50 °C: f = 0,4061, resa 812 W, mancano 688 W, 40,6 W a elemento → 17 elementi.
- Dopo l'isolamento (dispersione al quoziente r): `ti + ΔT·r^(1/n) + r·salto/2`. Con ΔT 40, salto 10 e r 0,7: 53,9 °C invece di 65.
- Acceso sempre, un grado in meno o spento fuori orario: casa a un nodo (come al n. 3), ripresa al massimo con la potenza di progetto; acqua dalla potenza dell'ora, COP e brina ora per ora. Il continuo usa acqua meno calda e SCOP più alto, ma più calore: chi vince dipende dai dati.
- Limiti: ΔT medio aritmetico; nella tabella a orari la casa è un volume solo.

## 3. Taglie
- Potenza vera nel freddo scritta dall'utente: la potenza stimata si moltiplica per un fattore che va da 1 (7 °C) al rapporto dichiarato/stimato (tp), costante sotto.
- Energia: `calore = min(q, potenza)`, resto integrazione; sotto la potenza minima `caricoParziale` (fino a −15 %). SCOP = calore/elettricità della pompa, senza integrazione.
- Temperatura in casa senza aiuti: `H = picco/(tz − tp)`; `C = H·τ`; equilibrio `te + P/H + ti − tz` (gli apporti sono quelli che portano da tz a ti); passo esatto di un'ora `e^(−1/τ)`; mai sopra ti. Sugli anni veri anche se l'energia usa l'anno tipo.
- Tre criteri, in kW di targa: picco; media del giorno peggiore (Σq/Σresa relativa su 24 ore); ora per ora (bisezione sulla taglia finché le ore sotto la minima stanno in quelle ammesse).
- Intermittenza sopra `tz − Pmin/picco·(tz − tp)`. In nota: la più piccola che copre almeno il 95 % del calore (soglia: ipotesi di EuGEnio) e quella che copre tutto.
- Bivalenza: prima temperatura, scendendo, in cui il carico supera la potenza con la brina media di quel grado.
- **Esempio**: picco 10 kW fra −5 e 16 °C, H = 0,476 kW/K, macchina che dà 8 kW a −5 °C: la casa scende di 2/H = 4,2 K, a 15,8 °C; con τ 50 h passa sotto 19 °C dopo 13,6 ore.
- Limiti: un solo volume, niente acqua calda, non è il carico di norma.

## 4. Passaggio alla caldaia
- Rendimento della caldaia sul PCI: retta fra ritorno a 30 e a 60 °C. Ritorno `tr = tw − φ·salto`.
- `COP di pareggio = p_el·η·9,525/p_gas` (€/kWh, €/Smc).
- Alternate: solo pompa se `te ≥` cambio e basta da sola, altrimenti solo caldaia. Isteresi: torna alla pompa sopra cambio + scarto. Si contano i cambi di macchina fra ore consecutive con carico.
- Insieme (pompa sul ritorno): `d = min(potenza, q·(tmax − tr)/(tw − tr))`, esce a `ti = tr + (tw − tr)·d/q`; COP a `ti`; caldaia `(q − d)/η(ti)`. La potenza si ricalcola una volta alla `ti` trovata.
- Spesa per ogni cambio fra −15 e 15 °C a passi di 0,5 K (ore raggruppate a mezzo grado); a parità si tiene il cambio più basso.
- CO₂: ISPRA 2024, 2,026 kg/Smc e 192,6 g/kWh.
- **Esempio**: 0,25 €/kWh, 1,00 €/Smc, η 1,00 → 2,38. 10 kW con acqua 50/40 e pompa da 5 kW: esce a 45 °C, caldaia 5/1,01 = 4,95 kW di gas.
- Limiti: dati orari, portata unica, niente canone del gas, né cicli di accensione.

## 5. Due macchine in serie
- `E2 = Q/COP2`, `Q1 = Q·(1 − 1/COP2)`, `E1 = Q1/COP1`, `COP = COP1·COP2/(COP1 + COP2 − 1)`.
- Acqua tiepida: quella che dà il COP più alto fra 15 °C e il massimo scritto, a passi di 1 K, per ogni temperatura esterna; oppure fissa. Se la prima macchina arriva da sola a `tw` con COP più alto, la seconda resta ferma.
- Macchina unica, o prima macchina, oltre la sua massima: quota `(tmax − tr)/(tw − tr)`, resto resistenza; zero se `tr ≥ tmax`.
- Ore raggruppate a mezzo grado: lo scarto sull'elettricità annua rispetto al conto ora per ora è sotto lo 0,3 % (prova).
- **Esempi**: 4 e 4,3 → 2,36; 5 e 5 → 2,78; 3,2 e 4 → 2,06; 3,5 e 4,5 → 2,25 (per 350 kW la prima dà 272 kW).
- Limiti: macchine senza limite di potenza; niente pompe, perdite di rete e del serbatoio intermedio.

## 6. COP di sistema
- `COP = Q/(Q/COPm + Σ perdite·(1 − recupero)/COPm + Σ W·ore/1000 + attesa)`. Pompe senza watt: `1000·G·H/(367·η)`.
- Le ore in attesa sono solo quelle a macchina ferma: usare 8.760 conterebbe due volte il consumo durante la marcia.
- **Esempio**: 20,1 kW con 4,26 kW → 4,72; con 1,3 kW di pompe → 20,1/5,56 = 3,62.
- Limiti: il calore ceduto dalle pompe all'acqua non è contato a favore.
