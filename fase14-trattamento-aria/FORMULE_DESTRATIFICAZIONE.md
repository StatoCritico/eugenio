# Destratificazione dei capannoni: formule, fonti, limiti

Calcolo: `fase5-sito/sito/destratificazione.js` (senza DOM) e gemello `aria/destratificazione.py`. Prove:
`tests/test_destratificazione.py` (caso a mano, parità in node, plausibilità) e
`fase5-sito/tests/test_aria_destratificazione_browser.py`.

## Formule
**Profilo dell'aria.** T(z) = T_b fino alla quota in basso z_r (termostato, 1,5 m), poi T_b + g·(z − z_r).
**Gradiente dell'ora.** g(T_e) = g_rif · min(1, (T_b − T_e)/ΔT_rif), ΔT_rif = 20 K; con le misure ΔT_rif è quello delle ore
misurate. In alternativa costante. È un'ipotesi prudente: Ahmed ha visto un gradiente quasi costante.

**Dispersioni.** Q = H·(T_b − T_e) + K·g − apporti, mai negativo:
- H = Σ U·A + n·V/3600·ρ·c_p, con ρ alla pressione del comune e a T_b;
- K = Σ U·A·(z̄ − z_r) + n·V/3600·ρ·c_p·max(0, z_uscita − z_r); z̄ = altezza media della superficie: tetto a falde
  (h_trave + h_colmo)/2, pareti alte (h_trave + z_r)/2, timpani h_trave + (h_colmo − h_trave)/3.

**Tre conti** nelle stesse ore: uniforme (g = 0), stratificato, con ventilatori. Accesi se g·(z_alto − z_r) ≥ soglia e
g > g_res; allora g = g_res (0,1 °C/m; almeno 0,25 se soffiano verso l'alto). Mai zero.

**Macchine.** N = maggiore fra ricircolo·V/Q e griglia con passo massimo. Potenza d'inverno P·(0,1 + 0,9·s³), piena a s = 1.
Rendimento della macchina = 2·ρ·Q·v²/P (disco attuatore libero): oltre 1 dato impossibile, oltre 0,7 dubbio.

**Aria sulle persone.** M = 2·Q·v; velocità sull'asse v_c = min(1,4·v; K·√M/x)·√(1 − (x/x_max)²), K = 7 (getto concentrato) o
3,5 (alette, ipotesi). Penetrazione del getto caldo verso il basso x_max = 1,85·M^¾/F^½, F = g·ΔT/T·Q. Il coefficiente 1,85 (Turner 1966,
J. Fluid Mech. 26) è confermato il 30/12/2026 da https://people.eng.unimelb.edu.au/imarusic/proceedings/15/AFMC00151.pdf; la
costante 7 del getto tondo è quella classica dei testi sui getti, non ricontrollata sulla fonte.

**Conto.** Netto = calore/η/PCI·prezzo − elettricità·prezzo − manutenzione; VAN = netto·(1 − (1+i)^−n)/i − spesa; i = 6 % reale,
n = 15 anni. Il gradiente di pareggio (VAN = 0) si cerca per bisezione fra 0 e 3 °C/m.

## Valori di partenza
| Dato | Valore (forbice) | Da dove viene | Incertezza |
|---|---|---|---|
| Gradiente, aria calda | 0,5 (0,2–1,0) °C/m | centrale: Saïd sopra i 2 m; basso: Ahmed; alto: manuali citati da Ahmed («5 volte») | molto alta |
| Gradiente, radianti | 0,2 (0,1–0,4) | Ahmed 0,2; la scheda francese dà al radiante circa un terzo del risparmio | alta |
| Gradiente, pavimento | 0,1 (0,05–0,2) | **ipotesi**, nessuna misura trovata | molto alta |
| Altro o misto | 0,4 (0,2–1,0) | **ipotesi** | molto alta |
| Gradiente residuo | 0,1 °C/m | Armstrong: meno di 0,5 °C in tutto su 8,4 m (0,06), aumentato | media |
| Residuo soffiando in su | almeno 0,25 | Armstrong: il salto si riduce di 4 °C invece di 5,5 | alta |
| Ricircolo | 3 volumi/ora | solo EDF | alta |
| Passo HVLS | 24 m (4 diametri) | Armstrong: 19,3 % misurato e 45,9 % esteso a tutto → coperti circa 3.600 m² su 8.600 con 5 macchine | alta |
| Passo piccoli | 14 m (2 volte l'altezza) | **ipotesi** | alta |
| Macchine generiche | nella pagina | **ordini di grandezza nostri**, controllati con il disco attuatore | alta |
| Corrente d'aria | 0,2 m/s a 1 m | scheda francese IND-BA-110 | – |
| Forbice con misura | ±25 % | **ipotesi** | – |

## Fonti e dove non concordano
- Saïd, MacDonald, Durrant, Energy and Buildings 24 (1996) 105–115 (riassunto AIVC): otto hangar, 4–11 °C fra pavimento e
  tetto; 0,8–2,6 °C/m fino a 2 m, 0,5 sopra; fino a +38 % di calore con 8 °C (calcolato).
- Ahmed e altri, Building Simulation (2018) (riassunto): circa 0,2 °C/m in due capannoni di 10 m, aria e radiante.
- Armstrong, Chihata, MacDonald, ASHRAE LO-09-048 (2009): −19,3 % di gas; elettricità 2.965 kWh a stagione, simulata.
- Polander e altri, Purdue (2018): un magazzino con solo 0,2–0,5 °C di salto nei mesi freddi: lì i ventilatori non servono.
- Scheda IND-BA-110 (Francia, 2025): altezza ≥ 5 m, termostato sotto il tetto, 0,2 m/s, 15 anni; 7.200 (aria) e 2.500
  (radiante) kWh cumulati per kW in zona H1. **Esclude magazzini logistici e ventilatori a pale da soffitto.**
- EDF: 1,5 °C/m oltre i 4 m e fino al 30 % di risparmio, senza misure nella pagina: più alto delle misure, non usato.
- CBE Berkeley: velocità massima in ambiente 1,3–1,5 volte quella media sotto le pale. DOE: potenza con il cubo.

Saïd, Ahmed e la scheda EDF sono stati letti come riassunti o pagine web, non come articoli completi.

## Plausibilità
- Hangar tipo Saïd (8 °C, −4 °C fuori): il modello dà fra 15 e 38 % di calore in più.
- Magazzino tipo Armstrong: fra 10 e 22 % di risparmio dove c'è copertura completa. Il 45,9 % esteso a tutto il magazzino
  **non è spiegabile** con le sole dispersioni di questo modello.
- Scheda francese: 623 kWh/anno per kW installato (4 % su 15 anni). Con riscaldamento continuo e gradiente alto il modello sta fra
  1/5 e 1,5 volte. Con un turno e gradiente centrale dà molto meno: è voluto.

## Limiti
Profilo lineare; niente sole sul tetto, inerzia, ore spente, calore dei ventilatori. Pavimento verso la T esterna. La velocità
dell'aria è un ordine di grandezza e vale solo sotto la macchina. Nessuna indicazione antincendio.
