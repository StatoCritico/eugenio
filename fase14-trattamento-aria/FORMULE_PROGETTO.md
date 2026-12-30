# Progetto UTA: formule

Definizione **unica** del calcolo della pagina `aria-progetto.html`: la seguono `fase5-sito/sito/progetto_uta.js`, il gemello
`aria/progetto.py` e, in futuro, il foglio Excel. Se cambia una formula, cambia prima qui. Gli ingressi `[nome]` sono in
`progetto_campi.csv` (partenza, limiti, condizione `quando`); dopo ogni modifica: `python progetto_campi.py`.

Unità: °C, x in kg/kg, h in kJ/kg, potenze in kW, `m` in kg/s di aria secca, p in Pa. `pos(a)` = max(0; a). Percentuali in punti.
Vuoto = automatico: `[est_t] [est_ur] [inv_t] [inv_ur] [quota]` dal clima del comune (senza comune 32/50, −5/80, 120 m).
Proprietà dell'aria (psat, x da UR, h, v, T di rugiada, T da h e x): quelle di `aria/psicro.py` e del README.
`cp(x)` = 1,006 + 1,86·x. Costanti: calore latente 2501 kJ/kg, entalpia del vapore immesso 2676 kJ/kg.
Potenza di una trasformazione: Qt = m·Δh; Ql = m·Δx·2501; Qs = Qt − Ql; acqua [kg/h] = m·Δx·3600.
`miscela(a; b; f)`: x e h pesate con f (quota di a) e 1 − f; T da h e x.

## 1. Portata
- vref = 0,287042·293,15/(p/1000) m³/kg (aria a 20 °C alla pressione del luogo); **kV** = 3600·vref; m = V/kV.
- Tutt'aria: V_est = [est_qs]/(cp(x_amb,est)·[est_dt])·kV; V_inv = [inv_qs]/(cp(x_amb,inv)·[inv_dt])·kV. Aria primaria: tutte e due 0.
- Rinnovo: persone = [persone]·[oa_persona]; ricambi = [oa_ricambi]·[superficie]·[altezza];
  CO₂ = [persone]·[co2_persona]·1000/([co2_max] − [co2_esterna]), 0 se [co2_max] = 0 o non maggiore di [co2_esterna] (avviso). V_rin = il maggiore.
- `calcolo` = aria primaria oppure [oa_modo] = calcolo.
- **V** = [v_imposta] se scritta; altrimenti max(V_est; V_inv), e con `calcolo` max(V_est; V_inv; V_rin). «Comanda» il maggiore (a parità il primo).
- **V_OA** = V con aria primaria; min(V; V_rin) con `calcolo`; altrimenti V·[oa_percento]/100. f = V_OA/V; m_OA = V_OA/kV.
- V = 0: nessun risultato, si scrive il motivo.

## 2. Immissione
- Estate, tutt'aria: T_imm = T_amb − [est_qs]/(m·cp(x_amb)); aria primaria: T_amb (neutra) o [prim_t_est] (fredda).
- x_imm = x_amb − [est_ql]/(m·2501), per l'aria primaria moltiplicando il latente per [prim_latente]/100.
- Inverno: T_imm = T_amb + [inv_qs]/(m·cp(x_amb)), aria primaria T_amb o [prim_t_inv]; x_imm = x_amb − [inv_ql]/(m·2501).
- **T_ob** = T_imm − [dt_ventilatore]: temperatura da avere prima del ventilatore, ultimo componente.
- Non realizzabile (nessun numero, solo il motivo): T_imm estiva ≤ 0 °C o x_imm ≤ 0; T_imm invernale > 60 °C.

## 3. Recuperatore
εs = [rec_eps_s]/100, εl = [rec_eps_l]/100, portate uguali: T_R = T_E + g·εs·(T_amb − T_E); x_R = x_E + g·εl·(x_amb − x_E).
- Estate: g = 1 se l'aria esterna è più calda dell'ambiente (con εl > 0: se ha più entalpia), altrimenti 0 (bypass).
- Inverno: g = 1 se T_E < T_amb. Se la miscela supererebbe T_lim (la maggiore tra T_ob e la temperatura voluta prima
  dell'umidificatore, § 5): g = pos[((T_lim − (1 − f)·T_amb)/f − T_E)/(εs·(T_amb − T_E))], al massimo 1.
- Aria espulsa: x = x_amb − (x_R − x_E); h = h_amb − (h_R − h_E). Se x supera la saturazione, l'aria esce satura con la stessa h.

## 4. Estate
### Batteria fredda `raffredda(ingresso; T_ob; x_ob; BF; doppia)`, sceglie da sola il modo
1. **Umidità** (x_in > x_ob): x_ADP = (x_ob − BF·x_in)/(1 − BF); se ≤ 0 impossibile. T_ADP = rugiada(x_ADP);
   T1 = max(T_ADP + BF·(T_in − T_ADP); rugiada(x_ob)). Se T1 ≤ T_ob l'uscita è (T1; x_ob), poi si riscalda fino a T_ob.
2. **Temperatura** o **sensibile** (se il caso 1 non vale o non basta, e T_in > T_ob): T_ADP = (T_ob − BF·T_in)/(1 − BF); se
   xsat(T_ADP) ≥ x_in la batteria è asciutta: uscita (T_ob; x_in). Altrimenti x = min(x_ADP + BF·(x_in − x_ADP); xsat(T_ob)).
3. **Nessuno**: T_in ≤ T_ob e x_in ≤ x_ob. Non serve freddo.

### Batteria doppia (solo sequenza A, caso 1)
k = cp(x_ob)/cp(x_in); D = T_ob − T1. Calore spostato, in gradi sull'aria in uscita:
q = min[ D/(1 − BF·k); ε·(T_in − T1)/(1 − ε·BF·k); (T_in − rugiada_in)/k ], con ε = [doppia_eps]/100.
Ingresso batteria T_in − k·q; uscita T1 − BF·k·q; dopo la batteria doppia si aggiunge q. Se l'uscita scende sotto la rugiada di x_ob
si usa la rugiada al posto di T1 e BF = 0 nella formula di q. Q_doppia = m·(h_in − h dopo il pre-raffreddamento).

### Sequenze
- **A**: R → M = miscela(R; ambiente; f) → batteria (portata m) → post fino a T_ob → ventilatore.
- **B**: R → batteria solo per l'umidità (portata m_OA) con x_ob = (x_imm − (1 − f)·x_amb)/f → miscela con l'ambiente →
  seconda batteria se la miscela è più calda di T_ob → post se è più fredda → ventilatore. Con f = 1 si usa A.
- Post = m·(h(T_ob) − h). Quando non serve freddo si scalda solo fino a min(T_ob; [t_imm_min] − [dt_ventilatore]).
- Condensazione: disponibile = Q_frigo·(1 + 1/[cond_eer])·[cond_quota]/100; copre min(post; disponibile). Post da fornire = post − coperto.
- Confronto: potenza frigorifera e riscaldamento dopo il freddo (post + batteria doppia) di A e B.

## 5. Inverno
Δx = pos(x_imm − x_M) (0 con «nessuna» umidificazione). Temperatura prima dell'umidificatore:
- senza umidificazione: T_ob;
- vapore: T da (h(T_ob; x_M + Δx) − Δx·2676; x_M); poi h aumenta di Δx·2676;
- adiabatica: T_b = rugiada alla pressione pw(x_imm)/([umid_ur]/100), h9 = h(T_b; x_imm), T = T da (h9; x_M); poi umidificazione a h costante e
  post-riscaldamento fino a T_ob.
Batteria calda = m·Δh (mai negativa). Potenza del vapore = m·Δx·2676.

UR in ambiente oltre il 100 %: avviso «ur_oltre_100» (il vapore prodotto non viene portato via).

## 6. Bilanci (sempre rispettati, provati su casi casuali)
- Estate: Q_frigo − post = m·(h_amb − h_I) + m_OA·(h_E − h_amb) − m_OA·(h_E − h_R) + Q_ventilatore.
- Inverno: Q_caldo + Q_vapore = m·(h_I − h_amb) + m_OA·(h_amb − h_E) − m_OA·(h_R − h_E) − Q_ventilatore.
Sono le righe «ambiente, aria esterna, recuperatore, ventilatore» della tabella «Da dove viene la potenza».
La condensa esce senza entalpia, come nel foglio psicrometrico. Il carico d'ambiente può differire di qualche centesimo da quello scritto,
perché qui si contano le entalpie e là cp e 2501.

## 7. Umidità che si ottiene in ambiente
Se la x immessa è quella richiesta: la UR scritta. Se nessun trattamento la cambia: x = x_E + d/(f·(1 − g·εl)), con d = latente/(m·2501).
Altrimenti x = x_I + d.

## 8. Terminali (aria primaria)
Dall'aria: sensibile m·cp(x_amb)·(T_amb − T_I), latente m·2501·(x_amb − x_I); il resto del carico va ai terminali. Avviso con i pannelli radianti
se restano più di 0,01 kW di latente.

## 9. Giornata tipo
Stesso calcolo per le 24 ore della giornata tipo (`EUGENIO_CLIMA_ARIA.giornataTipo`), con portate e carichi costanti.

## 10. Lato acqua
`EUGENIO_BATTERIE.fredda` e `.calda` (`aria/batterie.py`) su ogni batteria. Con il recupero dalla condensazione la portata d'acqua calda è
ridotta in proporzione al calore che resta da fornire.
