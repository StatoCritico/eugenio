# Posizione e rumore (calcoli 53–56) – `sito/pdc_posizione.js`

Prove: `tests/test_pdc_posizione.py`. Nessun calcolo usa il comune: distanze e misure le scrive l'utente.

## 53 Rumore alla finestra del vicino
- Una macchina: `Lp = LwA + 10·log10(Q/(4π·r²)) + 10·log10(n) − D + A`. Q = 1 libera, 2 a terra, 4 contro un muro, 8 in angolo; r = √(pianta² + dislivello²); D schermo; A echi e toni.
  Esempi: 60 dB(A), 5 m, Q 2 → 38,0; 65 dB(A), Q 4 → 46,0 a 5 m e 40,0 a 10 m.
- Più macchine: `10·log10 Σ 10^(Lp/10)`. Notte = giorno − riduzione del modo notturno.
- Schermo (Maekawa): `D = 10·log10(3 + 20·N)`, `N = 2·δ·f/343`, δ = percorso sopra il bordo − percorso diretto, negativo se la macchina si vede. Minimo 0, massimo 20 dB (ipotesi). Frequenza di partenza 250 Hz (ipotesi prudente).
  Esempio: macchina e finestra a 1 m, 5 m di distanza, schermo alto 2 m a 1 m, 500 Hz: δ = 0,537 m, N = 1,57, D = 15,4 dB.
- Differenza = insieme − fondo; limite L: 5 dB di giorno, 3 di notte. Sola macchina ammessa dalla differenza: `fondo + 10·log10(10^(L/10) − 1)`.
  Soglia a finestre aperte S (50/40 dB(A)): ammessa `10·log10(10^(S/10) − 10^(fondo/10))`. Esito «oltre» se non passa nessuna delle due.
- LwA massima, distanza e dB da togliere usano **solo la differenza** (più severa): la soglia vale insieme a quella a finestre chiuse, che qui non si calcola.
- Limiti assoluti: media sul periodo `L + 10·log10(ore/16)` o `/8`; tabella B (sola macchina) e C (con il fondo).
- Limiti del metodo: campo libero, niente cortili, schermo lungo e pesante, niente toni puri. I livelli sono alla finestra, i limiti dentro la stanza: prudente.

## 54 Tubi, neve e condensa
- Lunghezza = (piano + |dislivello|)·(1 + margine); equivalente = lunghezza + curve · metri per curva. Limiti del manuale vuoti di partenza: senza limite nessun giudizio.
  Esempio: 11 m + 5,5 m, +15 % → 19,0 m; con 6 curve da 0,3 m → 20,8 m.
- Condensa d'estate `m = P·(1 − SHR)·3600/2500` [kg/h]: 5,3 kW a 0,7 → 2,29 l/h. Inverno: `P·(1 − 1/COP)·brina(te, UR)` di `pdc_base.js`.
- Base da terra ≥ neve + spazio per il ghiaccio (10 cm, ipotesi). Scarico: dislivello necessario [cm] = metri · pendenza [%].
- Il totale dei tubi conta ogni unità per intero: nei sistemi a derivazioni è per eccesso.

## 55 Zona di rispetto del propano
- Nessuna distanza predefinita. Zona = distanza orizzontale del manuale × da sopra la macchina fino a terra e sotto (o fino alla misura scritta).
- Dentro se `distanza < richiesta` e l'intervallo bordo basso–bordo alto tocca la zona. Distanza propria di una riga: vince su quella generale.
  Esempio: zona 2 m e 0,5 m sopra, macchina da 0,3 a 1,3 m: finestra a 1,2 m (1–2,3 m) dentro, mancano 0,8 m; finestra a 1 m ma da 1,9 m in su fuori.
- Volume del gas puro = `kg/0,0441 · R·T/p` a 15 °C: 1,2 kg → 0,64 m³. Peso rispetto all'aria 44,1/29 = 1,52.

## 56 Locale tecnico e canali
- `v = Q/(3600·A·f)`; `A = Q/(3600·v·f)`; griglia `Δp = ζ·1,2·v²/2`; canale `(0,02·L/Dh + n·ζc)·1,2·v²/2`.
  Esempio: 10.200 m³/h in 0,5 m² liberi → 5,67 m/s; servono 1,13 m² liberi a 2,5 m/s e 1,89 a 1,5 m/s.
- Se Δp > prevalenza: portata · √(prevalenza/Δp) (pressione del ventilatore costante: prudente).
- Salto dell'aria `ΔT = kW·3600/(1,2·1,006·Q)`; aria che rientra: bilancio `T_in = (1 − r)·T_e + r·T_out`, `T_out = T_in + ΔT` → `T_in − T_e = r·ΔT/(1 − r)`.
  Esempio: ΔT 12 K, r 20 % → 3 K.
- Resa: Carnot di `pdc_base.js` a T esterna spostata di `r·ΔT'/(1 − r) + (ΔT' − ΔT)`, con ΔT' alla portata vera. Ventilatori: `Q·Δp/rendimento`.
- r la scrive l'utente: non si può calcolare dalla geometria con un conto semplice.
