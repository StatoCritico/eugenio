# Acqua calda sanitaria: calcoli 43–47 (`sito/pdc_acqua_calda.js`)

Unità: °C, K, kW, kWh, litri, m³/h. `L = 1,163/1000` kWh/(litro·K). Pagina senza scelta del comune: le temperature medie le scrive l'utente.
Nessun coefficiente o prospetto di norma. Prezzi solo dell'utente. Prove: `tests/test_pdc_acqua_calda.py`.

## 43. Accumulo e potenza dai prelievi
- Calore di un prelievo = litri · L · (T usata − T rete). Il carico continuo (ricircolo, perdite) si somma.
- Deficit: `s(t) = max(0, s + (prelievi − potenza)·dt)`, giorno ripetuto tre volte, tratti esatti a potenza costante. `E = max s`. È il massimo di prelievi − produzione su ogni intervallo. Se il calore del giorno supera 24 h · potenza la potenza non basta.
- `litri = E / (L · salto · quota utile)`. Salto: sanitaria `Tacc − Trete`; tecnica con ritorno freddo `Tacc − (Trete + scarto)`; tecnica mescolata `Tacc − (Tprodotta + scarto)`, senza quota utile (è già tutta mescolata).
- Potenza vuota: una punta → `E punta / (punta + ricarica)`; prelievi orari → calore del giorno / ore di marcia.
- Serpentino: l'acqua del bollitore è a una sola temperatura, quindi `Tmandata = Tb + ΔT / (1 − e^(−U·S·ΔT/P))` è esatta. La forma corrente `Tb + P/(U·S) + ΔT/2` sta un po' sotto.
- Esempi: 91 kW per 1,5 h con 14 kW → 115,5 kWh; 2.422 litri con 41 K, 4.966 con 20 K. 3.750 litri a 40 °C da 10, punta 18 min, ricarica 1,5 h → 72,7 kW e 2.344 litri a 50 °C. 74 kWh → 1.414 litri con 45 K, 9.090 con 7 K, 2.121 con 30 K.
- Limiti: potenza costante durante la carica; lo scambio di punta di serpentino e scambiatore non è verificato; non è il dimensionamento secondo UNI 9182 o UNI EN 806.

## 44. Ricircolo e perdite
- Tubo isolato: `q [W/m] = 2π(T − Ta) / (ln(De/Di)/λ + 2/(h·De))`, h = 10 W/m²K (ipotesi), parete del tubo trascurata.
- Misura: `P = 1,163 · m³/h · (Tand − Trit)`; `W/m = 1000·P/metri`.
- Portata possibile: Darcy-Weisbach, coefficiente di Haaland, acqua a 50 °C (0,55·10⁻⁶ m²/s), tubo **liscio**: se non passa nemmeno così, la portata scritta è impossibile.
- Accumulo: `UA = kWh/24 h · 1000 / 24 / K della prova`, oppure `0,16·√litri` W/K (ipotesi di EuGEnio). `kWh/anno = UA · ΔT · 8,76`.
- A orari: ore accese più, a ogni fermata, `C·ΔT·(1 − e^(−t/τ))`, `C = litri dei tubi · L`, `τ = C·ΔT/P`. Spento: a ogni prelievo si raffredda l'acqua del tratto fino al rubinetto, mai più della perdita continua.
- Esempi: 22 mm, 13 mm di isolante 0,04, 52/18 °C → 9,03 W/m. 1 m³/h e 10 K su 200 m → 58 W/m e 4.885 kWh al mese (14 h al giorno), ma in DN20 servirebbero 6,4 m (liscio) o 9,7 m (acciaio) di prevalenza. 200 litri a 52 °C in un locale a 18 → 674 kWh/anno.
- Limiti: il calore perso in locali riscaldati non è scontato; ponti termici di staffe e valvole esclusi.

## 45. Costo delle strategie antilegionella (solo energia)
- Per ogni strategia: acqua usata + perdite dell'accumulo + ricircolo, prodotti a `T accumulo + 5 °C` (ipotesi). Sopra la T massima della macchina la parte di salto in più è a COP 1.
- Ciclo: `(litri + litri nei tubi) · L · (Tciclo − Tacc)` + perdite maggiori nelle ore a caldo. Il calore del ciclo poi usato dalle docce si può togliere (campo, di partenza 0: caso prudente).
- Esempio: 2.000 litri da 50 a 65 °C → 34,9 kWh a ciclo, 1.814 kWh/anno se settimanale.
- Linee guida 7/5/2015, par. 5.2, pag. 55 (lette il 02/01/2027 sul testo pubblicato da unipr.it): accumulo ≥ 60 °C, base delle colonne di ricircolo ≥ 50 °C.
- Limiti: le strategie **non** sono equivalenti sul piano sanitario; la pagina lo scrive sempre.

## 46. Estate: minuti senza fresco
- `t = [litri·L·(Tacc − Tin) + tubi·L·(Tacc − Tfredda)] / (kW acqua calda + resistenza) + cambio di modo + tubi·L·(Tacc − Tfredda) / kW freddo`. L'ultimo termine conta il ritorno al freddo dei tubi in comune.
- Serbatoio freddo: copre `litri·L·gradi / carico` ore. Salita della casa: `carico · ore scoperte / (Wh/m²K · m²)`, valore massimo. Ripresa: `carico · ore / (kW freddo − carico)`.
- Recupero: `fresco · (1 + 1/EER)`.
- Esempio: 300 litri da 15 a 50 °C con 8 kW → 1,53 h.

## 47. Scaldacqua: da dove prende l'aria
- Casa, aria resa in casa: inverno `1 / [1/COP + (1 − 1/COP)/COPrisc]`; estate, se raffrescata, il calore tolto vale `/EER` in meno.
- Casa, aria **espulsa**: conta solo la ventilazione `0,34 · m³/h · ore · (Ti − Te)`. Il calore tolto a quell'aria non si somma: l'aria esce comunque. Se è già la ventilazione obbligatoria, nemmeno la sua perdita va contata di nuovo: resta solo il consumo dello scaldacqua.
- Cantina: `T = (Σ UA·T − calore tolto) / Σ UA`, risolta insieme al COP; il riscaldamento paga `UAcasa · (T prima − T dopo)`.
- Due macchine in serie: `COP1·COP2/(COP1 + COP2 − 1)`; d'estate la sorgente è il ritorno dell'acqua fredda.
- COP con l'aria presa: Carnot tarato sul dato di prova. Le perdite del serbatoio sono già nel COP di prova.
- Esempi: COP 3 e riscaldamento 3,5 → 1,91. 4 kWh tolti al giorno, 80 W/K → 2,08 °C in meno in cantina.
- Limiti: medie di stagione, brina non contata con aria esterna.
