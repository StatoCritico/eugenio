# Impianto e terminali (calcoli 12–17)

File: `sito/pdc_impianto.js`. Prove: `tests/test_pdc_impianto.py`. Serve `pdc_base.js`, `psicro.js`; per il glicole `batterie_aria.js` (se manca, il calcolo 17 salta solo la parte sul glicole e lo scrive).
Stagioni: riscaldamento ottobre–aprile, raffrescamento maggio–settembre. Il carico è in linea retta con la temperatura esterna (`B.carico`). 1,163 = kWh/(m³·K).

## 12 Volano e accensioni
- Q = carico, Pmin = potenza minima [kW], ΔT = gradi fra spegnimento e riaccensione [K], V = acqua in circolo [m³].
- Ore accesa = 1,163·V·ΔT/(Pmin − Q); ore spenta = 1,163·V·ΔT/Q; accensioni/h = Q·(Pmin − Q)/(1,163·V·ΔT·Pmin), zero se Q ≥ Pmin. Somma su tutte le ore, divisa per gli anni.
- Litri = massimo fra: 1.000·Pmin/(4·1,163·ΔT·N); Pmin·minuti/60 con carico nullo; kW tolti·minuti/60 con il calo ammesso (sbrinamento); minimo del costruttore.
- Da aggiungere = litri − (acqua con le testine chiuse + volano che c'è).
- **Esempio**: 4 kW, 10 minuti, 5 K → 115 litri. 10 kW tolti per 5 minuti con calo di 10 K → 72 litri. Pmin 5 kW, carico 1,5 kW, 100 litri → 10 minuti accesa, 23 spenta.
- **Limiti**: serbatoio mescolato, Pmin costante, niente acqua calda sanitaria.

## 13 Tubi e circolatori esistenti
- G = P/(1,163·ΔT); Δp/L = f/d·ρ·v²/2; f di Darcy con Churchill (1977), laminare e turbolento; curve e valvole ζ·ρ·v²/2; circolatore = G·H/(367·η).
- Densità: formula empirica, entro 0,02 % da CoolProp fra 5 e 80 °C; viscosità: 2,414·10⁻⁵·10^(247,8/(T − 140)), T in K (entro 1–1,5 % da CoolProp fra 5 e 80 °C).
- Portata massima e diametro minimo: per bisezione sui due limiti scelti (Pa/m e m/s).
- Isolante: Ts = Ta − (Ta − Tw)·Re/(Ri + Re), Ri = ln(r2/r1)/(2πλ), Re = 1/(2π·r2·h). Gocciola se Ts è sotto la rugiada.
- **Esempio**: 430 l/h in 16 mm → 0,59 m/s e circa 380 Pa/m a 10 °C. 7 °C in aria a 28 °C e 60 %: rugiada 19,5 °C, 6 mm al limite, 9 mm circa 2 K di margine.
- **Ipotesi**: rugosità 0,0015 / 0,007 / 0,045 / 0,2 mm; 250 Pa/m e 1 m/s sono valori di partenza, non obblighi.

## 14 Miscelazione fra primario e secondario
- Gs > Gp: mandata impianto = [Gp·Tm + (Gs − Gp)·Tr]/Gs. Gs ≤ Gp: mandata invariata, ritorno macchina = [Gs·Tr + (Gp − Gs)·Tm]/Gp.
- Dalle temperature: r = Gs/Gp = (Tp1 − Tp2)/(Ts1 − Ts2); mandata attesa dalla formula sopra; il resto è rimescolamento interno. Per r > 1 il resto vale (Tp2 − Ts2)/r.
- Errori: r ± r·√2·e·√(1/ΔTp² + 1/ΔTs²); rimescolamento ± √2·e/max(1, r). Si segnala oltre 1,5 volte l'errore.
- Costo = Σ Q·[1/resa(T che serve ± gradi persi) − 1/resa(T che serve)]. A portate fisse i gradi persi sono proporzionali al carico; nella scelta «solo i gradi persi» sono costanti.
- **Esempio**: 10 m³/h a 6 °C e 20 m³/h con ritorno a 12 °C → 9 °C. Misure 9/12 e 13/13,5: r = 6, attesi 12,75, rimescolamento 0,25 K.
- **Limiti**: senza brina, pompe e carico parziale.

## 15 Pannelli radianti d'estate
- Vapore: ρV·k·dx/dt = ρV·n·(xe − x) + G − D, risolta in forma esatta su ogni ora (x in kg/kg, k = effetto di arredi e materiali).
- D = quanto serve per portare la rugiada a (mandata − margine), al massimo la capacità; questa cala come (x − xb)/(xt − xb), xb = aria satura a 10 °C, xt = 26 °C e 60 % (ipotesi).
- Mandata minima = rugiada interna + margine. Resa = (Tint − Tmandata − salto/2)/(1/h + R). h = irraggiamento 4·0,9·σ·297³ = 5,3 più convezione 1,5 (pavimento) o 5,5 (soffitto), ipotesi.
- «Ora bloccata» = mandata voluta sotto la mandata minima: comprende il margine, quindi non è ancora condensa certa.
- Rientro: aria interna uguale a quella esterna di luglio–agosto (mediana e 90° percentile), finestre chiuse.
- **Esempio**: 26 °C, R 0,10, h 7, salto 3 K: 18 °C → 26,8 W/m²; 22 °C → 10,3 W/m². Rugiada a 26 °C: 14,8 °C al 50 %, 17,6 °C al 60 %.
- **Limiti**: un volume mescolato a temperatura costante; senza sole né inerzia.

## 16 Ventilconvettori
- Freddo: dal punto di catalogo si trovano la temperatura della superficie S (retta di lavorazione che incontra la saturazione, `psicro.adpRetta`), la quota d'aria che la tocca e = (Tin − Tout)/(Tin − S) e la resistenza (S − T acqua media)/P. In altre condizioni si cerca S che chiude il bilancio. Se i dati di catalogo non stanno insieme: solo sensibile, in linea retta con (Taria − Tacqua).
- Caldo = P catalogo·(Tacqua media − Taria)/(stessa differenza di catalogo). Rumore di n apparecchi = Lp + 10·log₁₀ n.
- Ore per velocità: la più bassa che copre il carico sensibile dell'ora. D'inverno, con l'acqua della curva climatica sotto la soglia, il ventilatore è fermo.
- **Esempio**: alle condizioni di catalogo il conto ridà il catalogo; 1,50 kW a 42,5/20 °C diventano 0,75 kW a 31,25/20 °C; due apparecchi da 30 dB(A) → 33.
- **Limiti**: portata d'acqua vicina a quella di catalogo.

## 17 Gelo
- τ = C/UA per metro: C = 1,163·litri [Wh/K], 1/UA = ln(r2/r1)/(2πλ) + 1/(2π·r2·h). Ore fino a 0 °C = τ·ln[(Tw − Te)/(−Te)]. Ghiaccio completo: 93·litri/(UA·|Te|).
- Ore a rischio: per ogni ora della serie reale si segue il raffreddamento per la durata dell'interruzione.
- Glicole, a pari calore e salto: G'/G = (ρc)acqua/(ρc)miscela; Δp' da Darcy-Weisbach; pompa ∝ G'·Δp'. ρ, c e gelo da `batterie_aria.js`.
- Viscosità [mPa·s]: ln μ = k₀ + k₁c + k₂c² + k₃z + k₄cz + k₅c²z + k₆z² + k₇cz², z = 100/(t + 133), c in % in volume, 10–60. Minimi quadrati su CoolProp 8.2 (AEG, APG), da −30 a 80 °C: scarto massimo 5 % e 10 %.
- Resa persa dalla macchina `x` (dal manuale): `COP' = COP·(1 − x)`, elettricità in più `E·[1/(1 − x) − 1]`. Con 20 % in meno di COP si consuma il 25 % in più.
- Scambiatore: la macchina lavora più calda dei gradi persi, ora per ora.
- **Esempio**: propilenico 30 % → gelo a −13 °C; a 0 °C portata +7 %, perdita di carico +73 % (tubo da 26 mm, 1,7 m³/h).
- **Limiti**: un metro di tubo diritto; valvole, curve e scambiatore della macchina gelano prima. Costo delle valvole diviso 15 anni (ipotesi).
