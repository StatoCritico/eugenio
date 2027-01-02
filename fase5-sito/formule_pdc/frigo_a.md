# Gruppi frigo, calcoli 18–23 (`sito/pdc_frigo_a.js`)

Unità: °C (K nei rapporti di Carnot), kW, kWh, kg/s di aria secca, x in kg/kg. Prove: `tests/test_pdc_frigo_a.py`. I valori segnati (i) sono ipotesi di EuGEnio.

## Motore comune
- Pieno carico: `EER = η·Tev/(Tco − Tev)`; `Tev = Tw − 4`; `Tco = Taria + 12` oppure `Tacqua di torre + 5` (i). `η` dalla targa: aria 35 °C o acqua 30 °C, acqua fredda 7 °C. `Tco ≥ 25 °C` (i). Tetto 9 in aria, 14 in acqua (`pdc_base.js`).
- Esempio: EER 3,1 → η = 3,1·44/276,15 = 0,494; con aria a 25 °C EER = 3,1·44/34 = 4,01; con acqua a 10 °C invece di 7 (aria 35 °C) +8,5 %.
- Potenza: `P = Ptarga·[1 − 0,01·(Ts − Ts,targa) + 0,03·(Tw − 7)]`, fra 0,5 e 1,3 (i).
- Acqua di torre = bulbo umido + avvicinamento.
- Carico parziale a gradini (n = 1/primo gradino): `g = φ·n`; `f = g/(pieni + q/(1 − Cd·(1 − q)))`, q = parte di gradino che alterna. Esempio φ 0,375, n 4, Cd 0,15: 1,5/(1 + 0,5/0,925) = 0,974.
- Regolazione continua: `f = 1 + guadagno·(1 − φ)/(1 − φmin)`; sotto φmin `(1 + guadagno)·[1 − Cd·(1 − φ/φmin)]`.
- Punti di catalogo: `r = EERletto/EERcalcolato` alla stessa temperatura, interpolato su φ; 1 a pieno carico se manca. Sostituisce il guadagno.

## 18. Consumo annuo
`E = Σ q/(EER·f)`; ausiliari = kW × ore accese; resa media = Σq/ΣE. Tre letture con lo stesso freddo: Q/SEER, conto orario, Q/EER di targa.
Limite: il conto orario descrive una macchina pulita; la targa è la lettura prudente, non una misura. Se il conto orario sta sotto la targa (molti accendi e spegni, acqua fredda, caldo) la pagina lo dice e non chiama più prudente la targa.

## 19. Acqua refrigerata più alta
1. Dalla scheda della batteria: punto di superficie `ts` sulla saturazione (retta ingresso–uscita), bypass `BF = (t2 − ts)/(t1 − ts)`, `K = (ts − Tw,in)/Q`.
2. Umidità massima immessa: `xmax = xamb − G/m`.
3. Per ora: `xs = (xmax − BF·x)/(1 − BF)` → `ts` = rugiada di xs; per il sensibile `ts = (tmax − BF·t)/(1 − BF)`; vale la minore. `Tw,max = ts − K·Q`.
4. Portata d'acqua relativa: `Kw/[(ts − Tw)/Q − (K − Kw)]`, `Kw = (Tw,out − Tw,in)/(2Q)` di progetto. Pompe ∝ portata², minimo 20 % (i).
5. «Ora per ora»: fra l'acqua di oggi e Tw,max (9 valori) quella con meno elettricità di frigo e pompe. Il valore fisso migliore si propone solo se consuma meno di oggi, pompe comprese.

Esempio: 20.000 m³/h, 33 °C 50 % → 13 °C 95 %, acqua 7/12: ts 10,98 °C, BF 0,092, Q 259 kW, K 0,0154 K/kW. Con aria a 22 °C 85 % e xmax 10,4 g/kg basta acqua a 12,3 °C. Il modello ε-NTU di `batterie_aria.js`, con la stessa acqua, dà 10,43 g/kg: scarto 0,03.
Limiti: portata d'aria costante, frigo a pieno carico, altri terminali non verificati.

## 20. Sequenza e riserva
Per ogni combinazione con potenza sufficiente: `W = Σ Qi/(EERi·fi) + Σ ausiliari`, a pari φ oppure tutte piene tranne una. Si cambia solo se il risparmio supera la soglia. Ore raggruppate per 1 K e 0,5 % del carico massimo (scarto dal conto esatto < 0,5 % nelle prove).
Esempio: due macchine da 100 kW, EER 4, 2 kW di ausiliari ciascuna, 125 kW: A piena + B al 25 % con resa +20 % → 4 + 25 + 25/4,8 = 34,2 kW.
Riserva: `mancante = q − Σ P(altre)` ora per ora sulla serie reale, anche per la sola quota essenziale. Le portate d'acqua non sono controllate.

## 21. Polivalente e recupero
`EERr = η·Tev/(Tcalda + 5 − Tev)`; calore disponibile `Lf·(1 + 1/EERr)`; `Qrec` = minimo fra disponibile e richiesto, con accumulo `1,163·V·ΔT` senza perdite. Elettricità = freddo in recupero/EERr + freddo restante/EER + calore restante/COP (o gas = calore/rendimento). Desurriscaldatore: quota del calore smaltito, EER invariato. Macchina di base: freddo usabile superato per le ore scritte; ferma sotto il 25 %.
Esempio: EER 3,1, acqua a 45 °C → Tco 50: EERr = 0,494·276,15/47 = 2,90; 100 kW di freddo danno 134 kW di calore; resa in recupero pieno 2·2,90 + 1 = 6,8.
Limiti: potenze sempre sufficienti, pieno carico, solo costo di energia.

## 22. Post-riscaldamento
Batteria calda da un punto noto: `ε = (t2 − t1)/(w1 − t1)`, `r = (w1 − w2)/(t2 − t1)`, `NTU = ln[(1 − ε·r)/(1 − ε)]/(1 − r)` (controcorrente); resistenza 2/3 aria, 1/3 acqua, quest'ultima corretta con la temperatura come in `batterie_aria.js`.
Per ora: `serve = m·cp·(Timm − Tuscita fredda)`; coperto = minimo fra serve, calore disponibile, resa della batteria. Elettricità in più = freddo in recupero·(1/EERr − 1/EER).
Esempio: 12 → 30 °C con 80/60; con acqua a 45 °C e aria a 13 °C esce a 20,9 °C; per 20 °C bastano 41,6 °C.

## 23. Sostituzione
Stesso freddo Q per le due macchine: risparmio = Q/EERvecchia − Q/EERnuova con rese medie orarie; con il consumo misurato Q è corretto per ritrovarlo. Quattro letture: targa contro SEER (preventivo), targa contro targa, oraria, oraria senza guadagno a carico ridotto. Quota sulla carta = 1 − orario/preventivo.
Rientro = spesa/risparmio; valore attuale = risparmio·[1 − (1 + i)^−n]/i − spesa. Esempio: 5.000 €/anno, 15 anni, 3 % → 59.690 €.
