# Gas refrigeranti: formule, regole, limiti (calcoli 29–36)

Codice: `sito/pdc_refrigeranti.js`. Prove: `tests/test_pdc_refrigeranti.py`. Nessun calcolo usa il meteo.

## Dati
- **GWP** (100 e 20 anni): Reg. (UE) 2024/573, allegati I, II e VI. Miscele: `GWP = Σ quota in massa × GWP` (allegato VI). R22: 1.960, allegato I del Reg. (UE) 2024/590.
  Le tabelle dei produttori danno 1–5 punti in più perché usano R1234yf = 4 e R1234ze = 7: la prova riporta i nostri valori a quella base e li confronta (scarto ≤ 1).
- **Composizioni**: elenco ASHRAE delle sigle. **Densità** del liquido a 40 °C e **pressioni** di bolla a 50 °C: CoolProp 8.2 (calcolate una volta, scritte nel file).
- **Limite di infiammabilità (LFL)**: % in volume dalla tabella ESCO Institute; `kg/m³ = % × M / 24,465` a 25 °C. Miscele: Le Chatelier, `1/LFL = Σ y/LFL`. La CO2 conta come gas che non brucia: il risultato sta sotto il vero.
  R1234ze(E) e R452B non hanno un valore in pagina: lo scrive l'utente.

## Regole di legge
Oggetti `REGOLE` (articolo, testo, URL, data, `verificata`), `DIVIETI` (allegato IV, una riga per punto), `DEROGHE` (atto, punti, potenze, scadenza). Verifica: 02/01/2027.
Letto il testo della Gazzetta ufficiale su EUR-Lex con estrazione automatica; il testo consolidato non si è aperto. Le deroghe sono lette sulle copie della Gazzetta pubblicate da certifico.com.
`verificata: false`: miscele e circuiti (agenzia tedesca per l'ambiente), D.P.R. 146/2018 (non letto su Normattiva), R22 (Reg. 2024/590, letto in parte).

Letture scelte (ipotesi di EuGEnio, prudenti):
- miscele: HFC in t di CO2eq, HFO in kg, vale la classe più severa; circuiti sommati salvo che siano del tutto separati;
- 3 kg delle ermetiche negli edifici residenziali: esenzione in più rispetto a 10 t o 2 kg, non al loro posto;
- punto 8 d: compresi i 50 kW esatti; punti 7 b e 7 d: «fino a 12 kW» e «da 750», come negli atti di deroga, perché il testo italiano dice «pari a»;
- monoblocco ad acqua caldo e freddo: si mostrano le due letture (gruppo frigo e pompa di calore).

Non trattati: refrigerazione domestica, commerciale e centralizzata, trasporti, usi sotto −50 °C, materiale militare.

## 29 Controlli
`t = kg × GWP / 1000`; classi 5/50/500 t (HFC) e 1/10/100 kg (HFO): 12, 6, 3 mesi, doppi con rilevatore. Scadenza = ultimo controllo + mesi (a fine mese si ferma all'ultimo giorno).
Esempio: 21,5 kg di R410A → 44,9 t → 12 mesi. 1,4 kg di R455A → 1,06 kg di HFO → 12 mesi, pur con 0,2 t.

## 30 Divieti
Una riga vale se tipo, potenza, carica e GWP rientrano e la data è passata; sicurezza e deroghe la sospendono. Ricarica: art. 13, par. 3, 4 e 5.
Esempio: split aria-acqua da 10 kW a R32 → vietato dal 01/01/2027; una macchina già sul mercato si può ancora fornire, dal 01/01/2028 con la prova.

## 31 Censimento
Per riga: 29 e 30. `perdita % = kg aggiunti / kg`; `punti = età/vita × peso + perdita/10 × peso + peso se il gas nuovo è vietato`. File: fino a 5.000 righe, UTF-8 o Windows-1252, separatore `;`, tabulazione o virgola.
I nomi non entrano nel collegamento; il PDF passa dal server e li contiene (scritto in pagina).

## 32 Locale
`C = kg/(A·H)`; `soglia = min(quota·LFL, limite del manuale)`; `V = kg/soglia`; `A = V/H`; `circuiti = ⌈kg/(soglia·V)⌉`; nube `= kg/(LFL·A)`, solo per gas più pesanti dell'aria; ossigeno `= 20,9·(1 − y)`.
Le formule di EN 378 ed EN 60335-2-40 **non** sono applicate né pubblicate. Esempio: R32 in 30 m³ al 20 % → 1,84 kg.

## 33 Sala macchine
`V·dC/dt = m/τ − Q·C`; picco `= (m/V)·(1 − e^−a)/a`, `a = Q·τ/V`; rientro `= ln(picco/limite)·V/Q`. La portata si cerca per bisezione.
Esempio: 115 kg in 1.330 m³ → 0,086 kg/m³ a sala ferma, strato di 2,0 m; 690 kg → 0,519 kg/m³.

## 34 Effetto serra
`t = [GWP·kg·p·n + GWP·kg·(1 − r) + n·kWh·fe] / 1000`. Esempio: R410A 10 kg, 2 %, 15 anni, recupero 80 %, 30.000 kWh, 0,25 → 6,3 + 4,2 + 112,5 t.

## 35 Tubi
`aggiunta = g/m × (L − compresi)`; controllo `π/4·d²·ρ`. Esempio: 20 m a 40 g/m → 0,80 kg; dal volume (7,92 mm, 893 kg/m³) 0,88 kg.

## 36 Cambio del gas
`annuo = spesa/fattore(tasso, anni) + kWh·prezzo + manutenzione`, `kWh = utile/resa`. Esempio: 5.000 €, 10 anni, 3 % → 586 €/anno. Tubi: scelta a regole, decide sempre il costruttore.
