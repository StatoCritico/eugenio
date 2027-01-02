# VRF e split (calcoli 37–42) – `sito/pdc_vrf.js`

Prove: `tests/test_pdc_vrf.py`. Unità: kW, °C, m³/h, kg/h; umidità specifica in kg/kg.

## Macchina aria-aria (comune ai calcoli 37, 38, 41, 42)
Targa 7/20 °C in caldo, 35/27 °C in freddo. Ciclo di Carnot di `pdc_base.js` tarato sulla targa, con salti fra gas e aria: in caldo evaporazione a T esterna − 7, **condensazione a T stanza + 22**; in freddo **evaporazione a T stanza − 17**, condensazione a T esterna + 12. I 22 e 17 K sono ipotesi di EuGEnio.
Esempio: COP 4 a 7/20; a −5 °C 4 · (42 − 0)/(42 + 12) = 3,11.

Potenza piena: retta fra i punti di catalogo; oltre l'ultimo punto stessa pendenza (mai in crescita, mai sotto il 20 %); dal lato facile costante. Con il solo dato di targa: −2,2 %/K sotto 7 °C, −1 %/K sopra 35 °C (ipotesi).

## 37 Potenza vera
`P = P_cat(Te) · f_altro · f_tubi · (1 − brina) · (1 − cautela)`, poi `P_utile = min(P, Σ interne accese)`.
`L_eq = L_principale · k + L_ramo`. Senza fattore del manuale `f_tubi = max(0,60; 1 − 0,0025 · L_eq)`, limite prudente; a fianco il valore senza perdite. Il dislivello si confronta con il limite; colonna di liquido ≈ 0,098 bar/m.
Brina: `pdc_base.brina`, perdita sul calore preso dall'aria, quindi · (1 − 1/COP).
Esempio: 25,5 kW a −5 °C, tubi 0,9, cautela 10 % → 20,7 kW.
Controllo della tabella: potenza parziale > piena alla stessa T; quota di Carnot fuori da 20–70 %, con i salti ridotti in proporzione al carico (minimo 30 %); resa massima sotto il 25 % di carico; potenza piena che cresce verso il lato difficile o cala più del 4 %/K. Soglie: ipotesi.

## 38 Una macchina o più
`φ = Q / (accese · P_unità(Te))`, resa = Carnot · `caricoParziale(φ)`. Sotto il minimo `x = φ/φ_min`, avviamenti/h `4 · N_max · x · (1 − x)` per macchina accesa. Logica: numero più conveniente ora per ora, in sequenza, tutte insieme. Assorbimento da ferma sulle macchine spente.
Esempio: 10 kW su 100 kW, minimo 20 %, N_max 6, perdita 20 %: x = 0,5, 6 avviamenti/h, resa · 0,9.
Limite: taglia totale uguale in tutti i confronti; le potenze vanno già corrette con il 37.

## 39 Umidità
Bilancio stabile di ogni ora: `G + m_e · (x_e − x_i) = K · (x_i − x_b)`, con `K = 3600 · Q_s / (c_p · (T_i − T_b))`, `x_b` saturazione a T_b. Quindi `x_i = (G + m_e · x_e + K · x_b) / (m_e + K)`; se la batteria non condensa `x_i = x_e + G/m_e`, al massimo la saturazione.
T_b si ricava da sensibile/totale di targa a 27 °C e 19 °C di bulbo umido: `2500 · (x − x_sat(T_b)) / (1,02 · (27 − T_b)) = 1/SHR − 1`. SHR 0,75 → circa 11,3 °C. Il campo parte da 0,66: sotto circa 0,63 non c'è soluzione fisica.
Ventilatore «segue»: T_b costante, K segue il carico. «Sempre uguale»: K costante, `T_b = T_i − 3600 · Q_s/(c_p · K)`.
Acqua da togliere in più: bilancio scritto con x_i al limite di umidità; si mostra il valore del 99 % delle ore.
Limiti: niente inerzia, sole medio; se la potenza non basta la stanza si scalda e il conto è indicativo (avviso).

## 40 Ripartizione
`quota = f · base/Σbase + (1 − f) · (kW · ore · apertura)/Σ`. f dato o `W · ore / 1000 / kWh`. Righe con lo stesso nome sommate. Arrotondamento con i resti maggiori: 100 in tre parti uguali → 34, 33, 33. I nomi non entrano nel collegamento (`personale: true`).

## 41 Calore dal contatore elettrico
`Q = (E − E_ferma) · resa_mese · k`, `resa_mese = Σq / Σ(q/resa(Te))` sulle ore di accensione, in caldo con la brina. Con due punti la quota di Carnot va in retta dall'uno all'altro.
`u² = u_resa² + (u_cont · E/(E − E_f))² + (u_f · E_f/(E − E_f))²`. L'errore della resa è comune ai mesi: si applica al totale, non si media.
Esempio: E 1.100, ferma 100, 20 %, 2 %, 50 % → u = 20,7 %. Con 30 kWh richiesti, 10 a resa 2 e 20 a resa 4, la resa media è 3.

## 42 Quattro casi
- Aria esterna: `quota = V_e/V_unità`; `T_mix = T_i + quota · (T_e' − T_i)`; inverno `0,34 · V · ΔT`, estate `0,33 · V · Δh` [W]. Ricircolo = V_unità/volume: l'aria esterna è già dentro la portata dell'unità. Esempio: 432 su 1.100 m³/h, −5 °C → miscela 10,2 °C, 3,7 kW.
- Porta aperta: `V = 0,6 · L/3 · H^1,5 · √(g · ΔT/T)`, `Q = ρ · c · V · ΔT`. Porta 0,8 × 2,1 m: 302 W a 2 K, 555 a 3 K, 1.194 a 5 K. Con il ventilatore `0,34 · V · ΔT`; conta la via migliore, non la somma.
- Caldo e freddo insieme: quota in equilibrio `q = min(Q_c, Q_f/(1 − 1/COP_i))` con COP_i fra 9 e 42 °C del gas; il resto con l'aria esterna. Risparmio = separati − insieme − selettori.
- Split al posto dei radiatori (acqua calda esclusa): `q_h = E · quota · (T_zero − Te)/Σ(T_zero − Te)`, limitato dalla potenza dello split; COP aria-aria tarato a 7/20, meno la brina. `COP_pareggio = p_el · η / p_comb`, con p_comb in €/kWh. Soglia = temperatura (passo 0,5 °C) con la spesa annua più bassa; quella scritta dall'utente ha la precedenza; senza prezzi né soglia gli split restano sempre accesi. Esempio: 0,35 €/kWh, η 0,9, 0,09 €/kWh → COP 3,5.
  Il calcolo 42 chiede quindi il comune, che conta solo per questo caso.
