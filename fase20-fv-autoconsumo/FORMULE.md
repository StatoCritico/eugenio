# Fase 20 – Formule di «Calcolo FV in autoconsumo» (versione 5, 30/12/2026)

Definizione **unica**: la seguono alla lettera `fv_motore.js` e `fv_autoconsumo_calcolo.js` (pagina), `fv/` (gemello Python) e il
foglio Excel. Se una formula cambia, cambia prima qui.

Convenzioni. `[id]` è il campo di `campi.json`. Percentuali in punti (14 = 14 %). **Vuoto** (`null`) non è zero: quando il testo dice «vuoto = …» vale la
regola scritta. `h` = ora civile 0…8759 (inizio dell'ora), `m` = mese 1…12, `f` = fascia 1…3. `pos(x)` = max(0; x). Angoli in gradi, salvo dove si vede π.
Nessun arrotondamento nel calcolo. Potenza media di un'ora in kW = energia dell'ora in kWh.
`q` = quarto d'ora 1…4 dentro l'ora: potenza media del quarto in kW = 4 × kWh del quarto. **Dalla versione 5 (30/12/2026) si calcolano a quarti d'ora** inverter, produzione, autoconsumo diretto, immissione, limiti e
picchi; restano a ore il sole sul piano (i dati meteo sono orari), la batteria, lo scaldacqua e i prezzi.
Ogni grandezza oraria si scrive con funzioni presenti in Excel 2010: SE, MIN, MAX, RESTO, INDICE, CONFRONTA, SOMMA.PIÙ.SE, MEDIA.PIÙ.SE, SEN, COS, LN, EXP, IRR.

---

# A. Ore, sole, produzione

## A1. Calendario
- Anno = `[anno]`. 365 giorni: con un bisestile il 29 febbraio **si salta** (non il 31 dicembre). `gs` = giorno della settimana vero della data.
- **Ora legale** `ol(h)`: 1 dalle 2:00 dell'ultima domenica di marzo (compresa) alle 3:00 dell'ultima domenica di ottobre (esclusa); altrimenti 0. Con `[ora_legale]` = no
  sempre 0.
- **Ore fisiche** `o(h)`: 0 per le 2:00 dell'ultima domenica di marzo (non esiste), 2 per le 2:00 dell'ultima domenica di ottobre (c'è due volte), altrimenti 1.
  Con `[ora_legale]` = no sempre 1. A quell'ora in Italia è sempre buio: `ol` di ottobre alle 2:00 = 1 e la produzione è 0 in tutti e due i casi.
- **Festivi**: elenco `[festivi]` (MM-GG) più «pasquetta» = Pasqua + 1. `10-04` conta solo se `[festivo_4_ottobre]` = sì, oppure vuoto e anno ≥ 2026.
  Pasqua (Meeus, calendario gregoriano; `div` = parte intera): a = anno mod 19; b = anno div 100; c = anno mod 100; d = b div 4; e = b mod 4; g = (8b+13) div 25;
  j = (19a+b−d−g+15) mod 30; k = c div 4; l = c mod 4; n = (32+2e+2k−j−l) mod 7; q = (a+11j+22n) div 451; mese = (j+n−7q+114) div 31;
  giorno = (j+n−7q+114) mod 31 + 1.
- **Fasce** (delibera 181/06): festivo o domenica → 3; sabato → 2 dalle 7 alle 23, altrimenti 3; lunedì-venerdì → 1 dalle 8 alle 19, 2 dalle 7 alle 8 e dalle 19 alle 23,
  altrimenti 3. L'ora è quella civile d'inizio: «dalle 8 alle 19» = ore 8…18.

## A2. Meteo dell'ora
Le serie `irradianza`, `irradianza_diffusa`, `temperatura` hanno 8.760 valori, indice = ora d'**inizio**, ognuno media di quell'ora, nel riferimento
`[riferimento_orario_meteo]`. Riga da leggere per l'ora civile h (con giro: resto della divisione per 8760):
`civile`: h · `solare`: h − ol(h) · `utc`: h − 1 − ol(h).
- GHI = valore, vuoto → 0 (si contano le ore vuote per l'avviso).
- DHI = min(valore; GHI). Vuota → Erbs (1982): kt = min(1; GHI/(E0·cos z)); kt ≤ 0,22: 1 − 0,09·kt; kt ≤ 0,80: 0,9511 − 0,1604·kt + 4,388·kt² − 16,638·kt³ + 12,336·kt⁴;
  oltre: 0,165. DHI = GHI × frazione. Con cos z ≤ 0,01 la frazione è 1.
- Temperatura Ta. Vuota → `[temperatura_mensile]`(m) + `[escursione_mensile]`(m)/2 · cos(2π·(ora − 15)/24); se manca anche la mensile → 15.

## A3. Sole (NOAA) a metà dell'ora
Istante UTC t = data + (ora + 0,5 − 1 − ol)/24. `jd` = giorno giuliano = numero seriale di Excel di t + 2415018,5.
```
T   = (jd − 2451545)/36525
L0  = RESTO(280,46646 + T·(36000,76983 + T·0,0003032); 360)
M   = 357,52911 + T·(35999,05029 − 0,0001537·T)
e   = 0,016708634 − T·(0,000042037 + 0,0000001267·T)
C   = sin(M)·(1,914602 − T·(0,004817 + 0,000014·T)) + sin(2M)·(0,019993 − 0,000101·T) + sin(3M)·0,000289
om  = 125,04 − 1934,136·T ;  lam = L0 + C − 0,00569 − 0,00478·sin(om)
eps = 23 + (26 + (21,448 − T·(46,815 + T·(0,00059 − T·0,001813)))/60)/60 + 0,00256·cos(om)
decl = arcsen(sin(eps)·sin(lam)) ;  y = tan(eps/2)²
eqt = 4·(180/π)·( y·sin(2·L0) − 2e·sin(M) + 4·e·y·sin(M)·cos(2·L0) − 0,5·y²·sin(4·L0) − 1,25·e²·sin(2M) )     [minuti]
ha  = (minuti_UTC_del_giorno + eqt + 4·[lon])/4 − 180                                                       [gradi]
cz0 = sin(lat)·sin(decl) + cos(lat)·cos(decl)·cos(ha)   (limitato a −1…1)
az  = ATAN2( y: sin(ha) ; x: cos(ha)·sin(lat) − tan(decl)·cos(lat) ) + 180        gradi da nord, orario, 0…360
alt0 = 90 − arccos(cz0) ;  se alt0 > −0,575:  alt = alt0 + 1,02/tan(alt0 + 10,3/(alt0 + 5,11))/60 ;  altrimenti alt = alt0
E0  = 1367·(1 + 0,033·cos(2π·INT(RESTO(jd − 2451544,5; 365,25))/365,25))
```
In Excel `ATAN2` vuole prima x e poi y. `cz` = sin(alt) (altezza **con** rifrazione), `z` = 90 − alt. Se alt ≤ 0 o GHI ≤ 0 tutto quello che segue vale 0.

## A4. Irradianza sul piano di ogni campo
Campo k = 1…3 con potenza `[potenza_kwp]`, `[inclinazione]` β, `[azimut]` (0 = sud, −90 = est, 90 = ovest; azimut da nord = valore + 180), `[ombre]`; per 2 e 3 i campi `_2`, `_3`.
```
DNI   = se cz > 0,087:  min(1100; pos(GHI − DHI)/cz) ;  altrimenti 0
cosi  = cos(alt)·sin(β)·cos(az − [azimut] − 180) + cz·cos(β)
Dir   = DNI·pos(cosi)
Rif   = GHI·[albedo](m)·(1 − cos β)/2
```
**Perez 1990** (`[trasposizione]` = perez; coefficienti «allsitescomposite1990»). Con zr = z in radianti:
```
AM = 1/(cos z + 0,50572·(96,07995 − z)^(−1,6364))
ε  = ((DHI + DNI)/DHI + 1,041·zr³)/(1 + 1,041·zr³) ;  Δ = DHI·AM/E0        (DHI = 0 → tutta la diffusa vale 0)
riga i = 1 se ε < 1,065; 2 se < 1,23; 3 se < 1,5; 4 se < 1,95; 5 se < 2,8; 6 se < 4,5; 7 se < 6,2; altrimenti 8
F1 = pos(F11 + F12·Δ + F13·zr) ;  F2 = F21 + F22·Δ + F23·zr
Iso = DHI·(1 − F1)·(1 + cos β)/2 ;  Circ = DHI·F1·pos(cosi)/max(cos 85°; cos z) ;  Oriz = DHI·F2·sin β
se Iso + Circ + Oriz < 0 → tutti e tre 0
```
| i | F11 | F12 | F13 | F21 | F22 | F23 |
|---|---|---|---|---|---|---|
| 1 | −0,008 | 0,588 | −0,062 | −0,060 | 0,072 | −0,022 |
| 2 | 0,130 | 0,683 | −0,151 | −0,019 | 0,066 | −0,029 |
| 3 | 0,330 | 0,487 | −0,221 | 0,055 | −0,064 | −0,026 |
| 4 | 0,568 | 0,187 | −0,295 | 0,109 | −0,152 | −0,014 |
| 5 | 0,873 | −0,392 | −0,362 | 0,226 | −0,462 | 0,001 |
| 6 | 1,132 | −1,237 | −0,412 | 0,288 | −0,823 | 0,056 |
| 7 | 1,060 | −1,600 | −0,359 | 0,264 | −1,127 | 0,131 |
| 8 | 0,678 | −0,327 | −0,250 | 0,156 | −1,377 | 0,251 |

**Hay-Davies** (`haydavies`): AI = min(1; DNI/E0); Circ = DHI·AI·pos(cosi)/max(cz; 0,01745); Iso = DHI·(1 − AI)·(1 + cos β)/2; Oriz = 0.

`POA` = Dir + Iso + Circ + Oriz + Rif: irradianza sul piano, quella che PVGIS chiama H(i).
**Retro dei bifacciali**, solo con `[bifaccialita]` φ > 0: Retro = DNI·pos(−cosi) + DHI·(1 − cos β)/2 + GHI·[albedo](m)·(1 + cos β)/2 (orizzonte libero). Non entra in POA.

## A5. Vetro, spettro, poco sole: la stessa catena di PVGIS
PVGIS toglie a parte riflessione del vetro, spettro, temperatura e poco sole; il suo «14 %» sono **solo** cavi, inverter, differenze tra moduli, sporco e invecchiamento.
```
ar = 0,16
Kb = (1 − EXP(−pos(cosi)/ar))/(1 − EXP(−1/ar))                              diretta e circumsolare (Martin e Ruiz)
c1 = 4/(3π) ; c2 = 0,5·ar − 0,154 ; con β in radianti (βr), minimo 0,000001
tc = sin β + (π − βr − sin β)/(1 + cos β) ;  Kd = 1 − EXP(−(c1 + c2·tc)·tc/ar)     cielo
tt = sin β + (βr − sin β)/(1 − cos β)     ;  Kr = 1 − EXP(−(c1 + c2·tt)·tt/ar)     terreno
Geff = Kb·(Dir + Circ) + Kd·(Iso + Oriz) + Kr·Rif + φ·Retro
G    = pos(Geff)·1,009/1000                                                 1,009 = spettro, silicio cristallino in Italia
L    = pos(1 + k1·LN(G) + k2·LN(G)²)                                          poco sole (Huld), 0 se G = 0
Tc   = Ta + POA·([noct] − 20)/800                                             cella
Pdc_k = kWp·G·L·(1 + [gamma]/100·(Tc − 25))·(1 − ombre/100)                      mai sotto 0
```
| Moduli | quando | k1 | k2 |
|---|---|---|---|
| recenti (PVGIS «crystSi2025») | `[gamma]` ≥ −0,32 | −0,006756 | −0,016444 |
| precedenti (PVGIS «crystSi») | `[gamma]` < −0,32 | −0,017237 | −0,040465 |

Fonti: vetro, N. Martin e J.M. Ruiz, Solar Energy Materials & Solar Cells 70 (2001) 25-38 e 110 (2013) 154, con ar 0,16 (valore di pvlib; per la diffusa c2 di IEC 61853-3);
poco sole, k1 e k2 della tabella «c-Si» di [PVGIS, metodi di calcolo, § 5.2.3](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/pvgis-data-sources-calculation-methods_en)
(Huld e altri 2011; Chatzipanagi e altri 2025). Spettro: PVGIS usa dati satellitari per banda che qui non ci sono; +0,9 % è la media dei rapporti PVGIS
pubblicati per siti italiani a piano fisso (da +0,58 % in Sicilia a +1,22 % in Abruzzo; elenco in `README.md`). La temperatura usa NOCT e coefficiente della scheda del modulo e non k3-k6:
con −0,37 %/°C e NOCT 45 (moduli precedenti) si ritrova PVGIS «crystSi» a montaggio libero, con −0,29 e 43 «crystSi2025» (scarti in `README.md`).

## A6. Perdite di sistema e inverter
```
Prif = [potenza_ac] ;  vuoto → kWp totali/[dc_ac]                      inverter di riferimento, quello scritto
Pac  = Prif ;  con [scelta_inverter] = ottimizzata: il Pac′ con il VAN più alto tra i rapporti [dc_ac_confronto] (§ F, a parità il primo)
Ks   = min(1; (1 − [perdite]/100)/([rendimento_inverter]/100))     il rendimento dell'inverter è già dentro il 14 %: si toglie qui e si rimette sotto
Pin  = Ks·Σk Pdc_k ;  x = 100·Pin·[rendimento_inverter]/100/Pac       carico %
rel(x) = [curva_inverter] interpolata in modo lineare; sotto il primo punto vale il primo, sopra l'ultimo l'ultimo  (la curva di partenza ha media 100 con i pesi europei)
Pu   = 0 se x < [soglia_avvio] ;  altrimenti Pin·[rendimento_inverter]/100·rel(x)/100
k_q  = 1 + t·τ_q + σ·u_q                                                  forma dentro l'ora, § A7 (media 1)
Pinv_q = min(Pu·k_q; Pac) ;  Tinv = Σq pos(Pu·k_q − Pac)/4 ;  Pinv = Pu − Tinv      Tinv = energia tagliata dall'inverter
kc   = 0 se [cavo_lunghezza] = 0 o [cavo_sezione] vuota ; trifase: 0,0225·L·Pac·1000/(S·400²) ; monofase: 2·0,0225·L·Pac·1000/(S·230²)     ([fornitura])
Pc_q = Pinv_q − kc·Pinv_q²/Pac                                           perdita del cavo; kc·100 è anche la caduta di tensione % a piena potenza
P_q  = Pc_q·(1 − [perdita_distacchi]/100)/4 se Pinv_q > 0,7·Pac ; altrimenti Pc_q/4   kWh del quarto; distacchi per tensione alta
P    = Σq P_q
P    = 0 e Tinv = 0 se o(h) = 0
```
`P` è la **produzione**. Resa = ΣP/kWp. PR = ΣP/Σ_k(kWp_k·ΣPOA_k/1000). Irradiazione sul piano = media dei campi pesata sui kWp.

## A7. Forma dentro l'ora: i quarti d'ora
I dati del sole sono medie orarie: la media nasconde i picchi, e l'inverter taglia più di quanto si veda a ore. Dentro ogni ora si ricostruiscono quattro quarti con la stessa media:
```
h    = min(1,2; GHI/(1098·cz·EXP(−0,057/cz)))  se il sole è attivo, cz > 0,1 e o(h) > 0 ; altrimenti vuoto        indice di cielo sereno (Haurwitz)
σ3   = RADQ(((h − h prec)² + (h − h succ)²)/2)                                                               vicina vuota → vale h
σ    = min(0,45; 0,8·h·pos(1 − h) + 0,5·σ3)  ;  0 con h vuoto                                                  variabilità relativa per le nuvole
t    = min(1; max(−1; (Pin succ − Pin prec)/2/Pin))  ;  0 con Pin = 0                                           pendenza tra le ore vicine
τ_q  = −0,375 | −0,125 | 0,125 | 0,375 ;   u_q = (1 | −3 | 3 | −1)/RADQ(5)                                       u: media 0, scarto 1, senza legame con τ
```
0,8 e 0,5 sono arrotondati dalla regressione sui quarti d'ora veri della stazione BSRN di Payerne (Svizzera, 46,8° N), giugno 2016, dati al minuto (0,82 e 0,50); confronto in `README.md`.
È una stima della variabilità tipica, non la sequenza vera delle nuvole di quel giorno: vale per i totali, non per il singolo quarto d'ora. Gli sbalzi sotto il quarto d'ora non ci sono.

---

# B. Consumi

## B1. Pesi orari
w(h) = o(h) · `[profili_orari]`(ora; colonna di `[profilo_f]`) · kg(giorno; profilo) · kc(m).
kg = 1 nei giorni lunedì-venerdì non festivi; altrimenti (valori indicativi nostri):

| profilo | costante | abitazione | albergo | commercio | cinema | industria | ospedale | scuola | ufficio | universita | personale |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sabato non festivo | 1 | 1 | 1 | 1 | 1 | 0,4 | 0,9 | 0,3 | 0,3 | 0,5 | 1 |
| domenica e festivi | 1 | 1 | 1 | 0,4 | 1 | 0,3 | 0,85 | 0,3 | 0,3 | 0,3 | 1 |

kc = `[consumo_base_chiusura]`/100 nei mesi segnati (= 1) in `[mesi_chiusi]`, altrimenti 1. **Le chiusure contano solo con il consumo annuo**: le bollette e la curva le contengono già.

## B2. Consumo di base Cb(h)
`[modo_consumi]` = **automatico** (valore di partenza): la **curva** se ha almeno un'ora scritta; altrimenti **mensili_fasce** se c'è almeno una bolletta; altrimenti **annuo**. Bollette e
consumo annuo si dividono nelle ore con il profilo del tipo di edificio (§ B1). Le altre scelte forzano la fonte. **Uno zero nella curva è un consumo nullo misurato** (per esempio un
cogeneratore che copre tutto); solo la cella vuota è un'ora mancante.
- **annuo**: Cb = `[consumo_annuo]`·w(h)/Σw. Vuoto → errore, niente consumi.
- **mensili_fasce**: Cb = B(m,f)·w(h)/Σw nelle ore di quel mese e fascia; B = `[consumi_f1]`…`[consumi_f3]`. Cella vuota → media delle celle presenti della stessa fascia,
  in kWh per ora fisica, per le ore fisiche del mese (con avviso). Fascia tutta vuota → errore.
- **curva**: valore di `curva_consumi`. Le ore vuote (con o(h) = 0 → 0, non mancanti):
  1. metodo `fatture` o `automatico`, se B(m,f) c'è **ed è ≥ Σ ore misurate di m,f**: resto = B(m,f) − Σ ore misurate di m,f; Cb = resto·w(h)/Σw delle sole ore mancanti di m,f;
  2. altrimenti (bolletta mancante o più bassa del misurato, o metodo `media_misurata`): media delle ore misurate con lo stesso mese, fascia e ora del giorno; se non ce ne sono, stesso mese e ora; poi stessa ora in tutto l'anno; poi media di tutte.
  Nessuna ora misurata → errore. w senza kc (le chiusure non contano).
- **Quarti d'ora**: con la curva quartoraria (`curva_quarto_1`…`curva_quarto_4`, kWh di ogni quarto) z_q = quarto/Σ dei quattro; senza, con Σ = 0 o senza fonte «curva» z_q = 1/4. Il consumo del quarto è C(h)·z_q: danno solo la forma, il totale dell'ora resta quello di Cb e delle correzioni che seguono.
- `origine_consumo`: 0 misurato, 1 dalle bollette, 2 media, 3 profilo.

Poi Ce(h) = Cb(h)·`[fattore_consumi]`. `[fattore_termico]` non è usato.

## B3. Pompa di calore in più (`[pdc_fabbisogno]` > 0)
GG = pos(`[pdc_t_base]` − Ta) nei mesi da ottobre ad aprile, altrimenti 0; r = max(0,3; 1 + `[pdc_cop_pendenza]`/100·(Ta − 7)); v = o(h)·GG/r.
Epdc(h) = `[pdc_fabbisogno]`/`[pdc_scop]`·v(h)/Σv. Così la resa media stagionale è proprio `[pdc_scop]`.  Cq = Ce + Epdc.

## B4. Carichi spostati (`[quota_spostabile]` s > 0), giorno per giorno
U = Σ_giorno s/100·Cq(h) nelle ore con P(h) = 0; e(h) = min(pos(P − Cq); `[potenza_spostabile]`) (vuota = senza limite); S = Σ_giorno e; X = min(U; S).
Ore con P = 0: C = Cq·(1 − s/100·X/U). Altre ore: C = Cq + e·X/S. (U o S = 0 → C = Cq.) Il totale del giorno non cambia. `C` è il consumo prima dello scaldacqua.

---

# C. Bilancio: quarti d'ora per l'uso diretto, ore per scaldacqua e batteria

Ordine: consumi → scaldacqua → batteria → immissione fino al limite → taglio.
```
e_q = pos(P_q − C·z_q) ;  E1 = Σq e_q ;  D = P − E1 ;  N = pos(C − D)              nella stessa ora ci possono essere eccedenza e prelievo
Elim = Σq pos(e_q − [limite_immissione]/4)                                       eccedenza oltre il limite (0 senza limite)
Npk = max(0; max_q 4·(C·z_q − P_q)) ;  Epk = 4·max_q e_q                             picchi del quarto d'ora in kW
```
**C1. Scaldacqua con l'energia in eccesso** (`[diverter]` ≠ no). cop = 1 con `resistenza`, `[diverter_cop]` con `scaldacqua_pdc`.
q = min(E1; `[diverter_kw]`; pos(`[acs_giorno]` − calore già dato nel giorno)/cop); calore = q·cop. Contatore a zero alle 0:00.
È un consumo **in più** che senza impianto si prenderebbe dalla rete: Ct = C + q, e vale il prezzo dell'ora. S1 = E1 − q.

**C2. Batteria** (`[capacita]` B > 0). η = RADQ(`[rendimento_batteria]`/100); Pb = `[potenza_batteria]`, vuota → 0,5·B; Emin = B·max(`[soc_minimo]`; `[riserva_emergenza]`)/100;
E(−1) = max(Emin; B·`[soc_iniziale]`/100). E = carica all'inizio dell'ora:
```
Td  = Tinv se [accoppiamento] = dc ; altrimenti 0
car = min(S1 + Td; Pb; pos(B − E)/η) ;  carT = min(Td; car) ;  carS = car − carT
lim = se dc: pos(Pac − Pinv), e 0 se Td > 0 ; se ac: senza limite
Eo  = se [taglio_picchi] = sì e [potenza_impegnata] scritta: Emin + (B − Emin)/2 ; altrimenti Emin
sca = min(N; Pb; lim; pos(E − Eo)·η)
con [taglio_picchi] e Npk > [potenza_impegnata]:  sca = max(sca; min(Npk − [potenza_impegnata]; N; Pb; lim; pos(E − Emin)·η))
E dopo = E + car·η − sca/η
```
La batteria non si carica mai dalla rete e a fine anno non si chiude il ciclo (la carica finale resta nel bilancio).

**C3. Rete**. Ecc = S1 − carS; Tlim = min(Ecc; pos(Elim − q − carS)) (scaldacqua e batteria assorbono prima l'eccedenza oltre il limite); I = Ecc − Tlim (limite vuoto = nessuno; 0 = immissione zero); R = N − sca.
```
autoconsumo A = D + q + sca        (totale: diretto + scaldacqua + batteria)      da_batteria = sca      in_batteria = car
immissione I ;  prelievo R ;  tagliata = (Tinv − carT) + Tlim ;  soc = E dopo ;  consumo = Ct
Chiusure per ogni ora:  P + carT = D + q + car + I + Tlim ;  Ct = A + R ;  E dopo − E = car·η − sca/η
```
Mesi, fasce, giorno tipo (media di tutti i giorni del mese) e anno sono somme di queste. autoconsumo % = 100·A/ΣP; autosufficienza % = 100·A/ΣCt; picchi = massimi dei quarti d'ora: prelievo pos(Npk − sca), immissione min(limite; pos(Epk − q − carS)), consumo 4·C·max z_q + q;
cicli = Σsca/η/(B − Emin); ore oltre la potenza impegnata = ore con il picco di prelievo > `[potenza_impegnata]`.
**Bilancio mensile a confronto** (quello di Legge 10): Σ_m min(ΣP_m; ΣCt_m), accanto a quello orario ΣD + Σq.

**C4. Energia condivisa** (scenario cer): Icond(h) = min(I; `curva_membri`(h)) con la curva (vuoto = 0); senza curva I·`[quota_condivisa]`/100.

---

# D. Prezzi e automatismi

## D1. Valori automatici dal soggetto (`[tipo_soggetto]`), se il campo è vuoto
| Campo | regola |
|---|---|
| `[iva_detraibile]` | sì per impresa, no per gli altri. `ivaS`: moltiplicatore = 1 se detraibile, altrimenti 1 + aliquota/100 |
| `[iva_bolletta]` | 10 per abitazione_principale, altra_abitazione, condominio; 22 per gli altri |
| `[imposte]` | sì per impresa, no per gli altri |
| `[tip_tassata]` | sì per impresa, no per gli altri (conta solo con imposte = sì) |
| `[detrazione_aliquota]` | abitazione_principale 50 (spesa fino al 2026) o 36 (dal 2027); altra_abitazione e condominio 36 o 30; altri 0 |
| `[costo_kwp]` | `[tab_costo_copertura]` (`posa` copertura o facciata) o `[tab_costo_terra]`: prima colonna con limite ≥ kWp/`[n_impianti]` |
| `[costo_batteria]` | 650 fino a 20 kWh, 350 oltre |
| `[costi_fissi]` | 20 fino a 20 kWp, 1.000 oltre |
| `[zona_incentivi]` | la scrive la pagina dal comune; se resta vuota vale sud, con avviso |
| `[prezzo_f2]`, `[prezzo_f3]`, `[prezzo_mercato_f2]`, `[prezzo_mercato_f3]` | come F1 |

PZ(m,f) = `[prezzi_zonali_mf]`, cella vuota → `[prezzo_zonale]`, vuoto → manca. PUN(m,f) uguale con `[pun_mf]` e `[pun]`. `mancaPZ` = manca in almeno un mese-fascia con immissione > 0.

## D2. Anno 1: energie per mese e fascia
I(m,f), Icond(m,f), R(m,f), e per fascia: Ad(f) = Σ(D + q), As(f) = Σsca, più ΣP, ΣI, Σcar.
Prezzo pieno in fascia pf = `[prezzo_f1..3]`·ivaB; onere sull'autoconsumo on = (`[oneri_autoconsumo]`·`[quota_oneri_autoconsumo]`/100 + `[accisa_autoconsumo]`)·ivaB (€/kWh).
`RDd` = Σf Ad(f)·(pf − on) ; `RDs` = Σf As(f)·(pf − on). Con `[taglio_picchi]` = sì: `RPot` = pos(max Ct − max R)·`[quota_potenza]`·ivaB, altrimenti 0.
**Risparmio dell'anno 1** = RDd + RDs + RPot. `[quota_fissa]` non si risparmia.

## D3. Vendita dell'energia immessa, anno n
In(kWh) dal § E1; En = In/1000 (MWh); V1 = Σ I(m,f)·PZ(m,f)/1000; pz1 = V1/(ΣI/1000); se ΣI < 0,001 kWh (batteria che assorbe tutto l'eccesso) ΣI = 0 e pz1 = media semplice dei 36 PZ, 0 se ne manca uno.
Indici: ii(n) = (1 + infl)^(n−1); ip(n) = ((1 + infl)(1 + `[crescita_prezzo]`))^(n−1); ie(n) = ((1 + infl)(1 + `[crescita_prezzo_immessa]`))^(n−1). kW = kWp totali.
- **Ritiro dedicato** RID(n) = max(En·pz1·ie; PMG(n)·min(En; 1500) + pz1·ie·pos(En − 1500)) − Crid. PMG(n) = `[pmg]`·ii(n) se kW ≤ soglia, altrimenti il solo primo termine.
  Soglia = `[pmg_soglia]` (1.000 kW); **nello scenario cer** min(`[pmg_soglia]`; 100). `mancaPZ` → solo PMG(n)·min(En; 1500) (0 oltre la soglia), con avviso.
  Crid = `[rid_corrispettivo]`; vuoto → 0 fino a 3 kW, altrimenti min(10000; 0,70·min(kW; 20) + 0,65·min(pos(kW − 20); 180) + 0,60·pos(kW − 200)). Con In sotto 0,001 kWh (residui di arrotondamento) anche Crid = 0.
- **Mercato** = Σf I(f)·`[prezzo_mercato_f]`·(In/ΣI)·ie(n). Manca F1 → errore.
- **CER**: RID (con la soglia detta) + energia condivisa:
  TIP(m,f) = [min(tetto; base + pos(`[tip_soglia]` − PZ)) + zona]·(1 − Fc)·fn; base e tetto da `[tip_base]`, `[tip_tetto]`, vuoti → `[tab_tip]` (prima colonna con limite ≥ kW; oltre → 0);
  zona `[tip_zona]`, vuota → sud 0, centro 4, nord 10; `mancaPZ` → la parte variabile vale 0. Fc = 0,5·min(`[contributo]`; 40)/40·(1 − `[quota_enti_esenti]`/100).
  fn = pos(kW − P0)/kW se P0 > 0 e `[tipo_intervento]` è nuova_costruzione o demolizione_ricostruzione; altrimenti 1. P0 = potenza minima (§ F).
  Inc1 = Σ Icond·TIP/1000·`[quota_produttore]`/100. Val1 = Σ Icond·val/1000·`[quota_produttore]`/100, con val = `[valorizzazione]`, e per `[configurazione]` = gruppo
  + `[valorizzazione_gruppo]` + PZ·`[perdite_evitate]`/100 (vuota: 2,6 fino a 100 kW, 1,2 oltre).
  Anno n: Inc(n) = Inc1·In/ΣI per n ≤ N_tip, poi 0; Val(n) = Val1·In/ΣI·ii(n). N_tip = pos(`[durata_tip]` − INT((`[data_adesione]` − `[data_esercizio]`)/365,25)), date vuote → 0 anni passati.
  Costo GSE Ccer: 0 fino a 3 kW; 15 fino a 20; oltre 15 + 1·(kW − 20). Oltre 1.000 kW Inc = 0 e avviso. Ai consumatori: (Inc1 + Val1)·(100/qp − 1)/`[n_consumatori]`.
- **FER X** (fino a 1.000 kW; oltre → come RID con avviso): tariffa tx = `[ferx_prezzo]`, vuoto → `[tab_ferx]` della zona, + 27 con `[ferx_amianto]`; Fx = 0,35·min(`[contributo]`; 40)/40.
  Anni 1…20: En·fn·tx·(1 − Fx) + En·(1 − fn)·pz1·ie (PZ mancante → 0). Tariffa costante. Dopo 20 anni RID.
- **Scambio sul posto**: N_ssp = pos(15 − INT((`[data_esercizio]` − `[ssp_prima_firma]`)/365,25)); prima firma vuota → 0 con errore. Anni ≤ N_ssp:
  Oe = Σ R·PUN/1000·(Rn/ΣR)·ip(n); CEi = En·pz1·ie(n); min(Oe; CEi) + CUSf·min(In; Rn)/1000 + (se `[ssp_liquida]`) pos(CEi − Oe) − Cssp. Poi RID.
  CUSf (€/MWh) = `[cusf]`; vuoto → da `[tab_cusf]` per `[ssp_utenza]`: fino a 20 kW reti + oneri; fino a 200 reti + (0 se `[ssp_incentivi]`, altrimenti min(oneri; pos(`[ssp_limite]` − reti))); oltre solo reti.
  Cssp: 0 fino a 3 kW; 30 fino a 20; oltre 30 + 1·(kW − 20). PUN o PZ mancanti → errore.

**Prezzo minimo garantito, verificato il 26/12/2026.** Delibera 280/07, Allegato A, art. 7.1, testo integrato con le modifiche fino alla 468/2024/R/efr: il limite di **100 kW** riguarda gli impianti fotovoltaici «che
accedono a strumenti incentivanti» a carico delle tariffe; gli impianti «alimentati dalle altre fonti rinnovabili», fotovoltaico compreso, che **non** hanno quegli incentivi arrivano a
**1 MW** ([testo](https://www.arera.it/fileadmin/allegati/docs/07/280-07ti.pdf)). La relazione 301/2026/I/efr, § 4.1, ripete la stessa divisione
([testo](https://www.arera.it/fileadmin/allegati/docs/26/301-2026-I-efr.pdf)). Limite 1.500 MWh l'anno; oltre, prezzo zonale; a fine anno conguaglio se il mercato dà di più (art. 7.2 e 7.4).
**Dubbio**: se la tariffa premio delle comunità sia uno «strumento incentivante» ai fini dell'art. 7.1. Non trovato un chiarimento: nello scenario cer si usa il valore prudente (100 kW) con avviso.
**Corrispettivo del GSE**: non più quello della 280/07 del 2007 (0,5 %), ma gli scaglioni progressivi del DM 24/12/2014, a cui rinvia l'art. 4 della stessa delibera
(regole GSE sulle tariffe, [copia](https://www.infobuildenergia.it/wp-content/uploads/2020/05/727.pdf); 350 kW → 14 + 117 + 90 = 221 €).

---

# E. Economia (euro correnti)

## E1. Energie dell'anno n = 1…`[vita]`
```
fp(n) = 1 se n = 1 ;  altrimenti (1 − [degrado_1]/100)·(1 − [degrado]/100)^(n−2)
Nb    = durata della batteria = max(1; INT(min([anni_batteria]; [cicli_garantiti]/cicli)))     (cicli dell'anno 1; 0 cicli → [anni_batteria])
Kb    = INT(([vita] − Nb/4)/Nb)              quante volte si cambia: non si cambia se resta meno di un quarto della sua durata
fb(n) = (1 − [degrado_batteria]/100)^(n − 1 − Nb·min(INT((n−1)/Nb); Kb))
Pn = ΣP·fp ;  An = ΣAd·fp + ΣAs·fb ;  In = pos(ΣI·fp + Σcar·(fp − fb)) ;  Rn = pos(ΣCt − An)
```
## E2. Investimento
```
Cfv = kWp·costo_kwp + [n_impianti]·[costo_fisso] + [costo_connessione] + [costo_quadri] + [costo_sicurezza_tetto] + [costo_strutture] + [costo_amianto]
      + [costo_copertura_m2]·kWp·1000/[potenza_modulo]·[lato_lungo]·[lato_corto]/1000000 + [costo_diverter] (se diverter ≠ no) − [costo_evitato_tetto] + [costo_inverter]·(Pac − Prif)
Cbat = [capacita]·costo_batteria
Lordo = Cfv·ivaI + Cbat·ivaBt        ivaI con [iva_impianto], ivaBt con [iva_batteria]
I0 = Lordo·(1 − [contributo]/100)
```
## E3. Voci dell'anno n
```
Risp(n)  = (RDd·fp + RDs·fb + RPot)·ip(n)
Vend(n)  = scenario del § D3 ;  Inc(n), Val(n) solo cer
Cost(n)  = ([om_kwp]·kWp + [assicurazione]/100·(Cfv + Cbat) + costi_fissi + [pulizia] + [accantonamento_guasti]·kWp + ([costi_cer] solo cer))·ivaSv·ii(n) + (Ccer solo cer)
Ki       = INT(([vita] − [anno_inverter]/4)/[anno_inverter])  (0 se [anno_inverter] = 0)
Sost(n)  = se n multiplo di [anno_inverter] e n/[anno_inverter] ≤ Ki:  ([costo_inverter]·Pac + [quota_revisione]/100·Cfv)·ivaSv·ii(n)
         + se B > 0 e n multiplo di Nb e n/Nb ≤ Kb:  Cbat·[costo_sostituzione_batteria]/100·ivaBt·ii(n)
Fine(n)  = se n = vita:  [valore_residuo]/100·Cfv − [costo_smaltimento]·kWp·ii(n)
Detr(n)  = se n ≤ [detrazione_rate]:  min(aliquota/100·min(I0; [detrazione_tetto]·[unita_immobiliari])/[detrazione_rate]; [irpef_capiente])     (vuoto = nessun limite)
Altro(n) = [altro_beneficio] se n ≤ [altro_beneficio_anni]
```
## E4. Imposte (solo se `[imposte]` = sì)
```
qa(n) = pos(min([ammortamento]/100; 1 − [ammortamento]/100·(n−1)))        quota di ammortamento
Base(n) = Risp + Vend + Val + Altro + (Inc se tip_tassata) − Cost − Sost + Fine − I0·qa(n)
IRAP(n) = [irap]/100·Base ;  IRES(n) = [ires]/100·(Base − Int(n) − Iper·qa(n))      possono essere negative: si suppone che il soggetto abbia altri redditi
```
Iper (solo con `[iper]` = sì): Bfv = min(Cfv; kWp·massimo di `[tab_iper_b]` o `[tab_iper_c]`); Bbt = min(Cbat; Bfv·`[tab_iper_alfa]`) (colonna: prima con limite ≥ kWp); X = (Bfv + Bbt)·(1 − contributo/100);
Iper = a1/100·min(X; 2,5 milioni) + a2/100·(parte tra 2,5 e 10) + a3/100·(parte tra 10 e 20), con a1…a3 = `[iper_aliquote]`.

## E5. Debito
De = I0·`[quota_debito]`/100; i = `[tasso_debito]`/100; Nd = `[durata_debito]`; Rata = De·i/(1 − (1+i)^(−Nd)) (i = 0 → De/Nd) per n ≤ Nd. Residuo prima dell'anno n: De·(1+i)^(n−1) − Rata·((1+i)^(n−1) − 1)/i; Int(n) = residuo·i.

## E6. Flussi e indicatori
```
Fo(n) = Risp + Vend + Inc + Val + Detr + Altro − Cost − Sost + Fine − IRAP − IRES           prima del debito
F(0)  = −I0 + De ;  F(n) = Fo(n) − Rata(n)
rn    = (1 + [tasso_sconto]/100)·(1 + [inflazione]/100) − 1                                  tasso nominale (quello del campo è reale)
VAN   = Σ F(n)/(1+rn)^n
TIR   = tasso nominale che annulla Σ F(n)/(1+x)^n, in %; **nullo se F(0) ≥ 0 o se la somma dei flussi è ≤ 0** (IRR in Excel italiano è TIR.COST; Excel: SE(O(F0>=0;SOMMA(flussi)<=0);"";SE.ERRORE(IRR(flussi;0,1);"")))
PBT   = **ultimo** n in cui il cumulato U passa da negativo a ≥ 0: n − 1 + (−U(n−1))/F(n) ; nullo se U(vita) < 0 ; 0 se U non è mai negativo. PBT attualizzato uguale sui flussi scontati
LCOE  = [I0 + Σ (Cost + Sost − Fine)/(1+rn)^n]/Σ Pn/(1+rn)^n                                  €/kWh
DSCR(n) = Fo(n)/Rata(n), minimo e medio negli anni del debito
TIRM  = (Σ pos(F(n))·(1+rn)^(vita−n) / Σ pos(−F(n))/(1+rn)^n)^(1/vita) − 1, n = 0…vita          TIR modificato (MIRR): guadagni reinvestiti al tasso di sconto; nullo senza entrate o senza uscite
IP    = VAN/I0                                                                              indice di profitto
B/C   = Σ (Risp + Vend + Inc + Val + Detr + Altro)/(1+rn)^n / [I0 + Σ (Cost + Sost − Fine)/(1+rn)^n]       prima di imposte e debito
REA   = VAN·r/(1 − (1+r)^(−vita)), r = [tasso_sconto]/100 (r = 0 → VAN/vita)                    rendita annua equivalente, € di oggi all'anno
ROI   = 100·Σ F(n)/I0                                                                       somma dei flussi, senza sconto
TIRP  = TIR della serie −I0, Fo(1), … Fo(vita)                                              prima del debito
LLCR  = Σ_{n ≤ Nd} Fo(n)/(1+i)^n / De                                                       solo con il debito
```
In uscita `ricavi_1` = Vend(1) + Inc(1) + Val(1), `costi_1` = Cost(1), `tir_reale` = (1 + TIR)/(1 + infl) − 1.

## E7. Terzo investitore (`[terzo]` = sì), accanto al caso con mezzi propri
Tre ipotesi j = 1, 2, 3. Prezzo in fascia senza IVA: j = 1: `[ppa_modo]` sconto → `[prezzo_f]`·(1 − `[ppa_sconto]`/100), prezzo → `[ppa_prezzo]`;
j = 2, 3: `[ppa_prezzi_ipotesi]`(f; j−1), vuoto → `[prezzo_f]`·(1 − `[ppa_sconto_2|3]`/100).
q = min(1; `[ppa_quota_max]`/100·ΣCt/ΣA). Cliente anno 1 = q·Σf A(f)·(prezzo_f − ppa_f)·ivaB. Ricavo del terzo Rt = q·Σf A(f)·ppa_f.
Flussi del terzo (senza IVA, sempre con IRES e IRAP, senza debito né detrazione): −(Cfv + Cbat)(1 − contributo); poi Rt·ip(n)·An/ΣA + Vend + Inc + Val − Cost − Sost + Fine (con moltiplicatori IVA = 1)
− `[affitto_tetto]`·ii(n) − (IRES + IRAP)·(somma − ammortamento). La parte (1 − q)·A non venduta al cliente non dà ricavo (prudente).

---

# F. Obbligo, ambiente, confronti, avvisi

**Potenza minima** P0: `[potenza_minima]` se scritta; altrimenti, con `[obbligo_attivo]` = sì e S = `[superficie_pianta]`, P0 = k·S·(1,1 se `[edificio_pubblico]`; vuoto = sì per ente_pubblico).
k dalla `[data_titolo]`: dal 03/08/2026 0,05 per nuova_costruzione e demolizione_ricostruzione, 0,025 per gli altri; dal 13/06/2022 al 02/08/2026 0,05 nuova, 0,025 demolizione, 0 per gli altri; prima, solo
nuova e demolizione: 1/50 dal 2017, 1/65 dal 2014, 1/80 dal 31/05/2012, 0 prima. Si prende il maggiore tra k e `[k_locale]`. Rispettato = kWp ≥ P0. Casi regionali: pagina dell'obbligo.

**Ambiente** (anno 1): co2_evitata (t) = (A·`[co2_rete]` + I·`[co2_immessa]`)/10⁶; tep = P·`[tep]`/1000; ep_nren, ep_tot (MWh) = P·`[fp_nren|fp_tot]`/1000; co2_netta (t) = (R·`[co2_rete]` − I·`[co2_immessa]`)/10⁶;
co2_alternativa (t) = P·`[co2_alternativo]`/10⁶; ritorno_energetico (anni) = `[energia_incorporata]`/(resa·`[fp_nren]`); co2_vita (t) = Σn co2(n) − `[co2_incorporata]`·kWp/1000, con co2(n) su An e In.

**Confronti** (foglio «Analisi»; approssimazioni volute, uguali in pagina e foglio). Pinv, P, C sono quelli del caso base (C = dopo i carichi spostati, **senza** scaldacqua); un caso «solo FV» non ha scaldacqua né batteria.
- **Taglie** `[taglie]` (% della potenza, k = %/100), **solo FV**: P′ = k·P; D′ = min(P′; C); I′ = min(P′ − D′; limite); R′ = C − D′. Costi e soglie con kWp·k, Pac·k e Prif·k.
- **DC/AC** `[dc_ac_confronto]`, solo FV: parte dall'inverter di riferimento, così la scelta automatica non dipende da se stessa. Pur = Pu calcolata con Prif; Pac′ = kWp/rapporto; i_q = min(Pur·k_q; Pac′);
  P′_q = (i_q − (kc/Pac)·i_q²)·(1 − `[perdita_distacchi]`/100 se i_q > 0,7·Pac′)/4; C = Cq (**prima** dei carichi spostati, che dipendono dall'inverter scelto); tagliata = Σ pos(Pur·k_q − Pac′)/4;
  Cfv′ = Cfv di riferimento + `[costo_inverter]`·(Pac′ − Prif). Con l'inverter scelto la produzione del caso base si ricalcola con il suo carico: può scostarsi di qualche millesimo dalla riga della tabella.
- **Capacità** `[capacita_confronto]` (kWh per kWp): § C2 e C3 rifatti con B′ = valore·kWp e Pb′ = 0,5·B′ (`[potenza_batteria]` vale solo per la capacità scelta), scaldacqua compreso. Valore marginale = differenza di risparmio + vendita dell'anno 1 per kWh aggiunto.
- **Batteria da sola**: flussi del caso base meno flussi dello stesso caso con B = 0. VAN, TIR, PBT della differenza.
  Capacità suggerita = min(mediana delle eccedenze giornaliere ΣS1; mediana dei prelievi ΣN nelle ore con P = 0 dello stesso giorno)/η, calcolata senza batteria.
- **Sensibilità** (VAN basso e alto): prezzo dell'energia ×0,8 / ×1,2 (pf e pmercato e PZ no: solo pf); energia prodotta ×0,9 / ×1,1 (Ad, As, ΣI, Σcar, ΣP); costo dell'impianto ×0,8 / ×1,2 (Cfv e Cbat);
  costi annui ×0,8 / ×1,2 (Cost); valore dell'immessa ×0,8 / ×1,2 (Vend); tasso di sconto −1 / +1 punto. Una voce alla volta.
- **Scenari**: base, poi j = 1…3 con `[scenari_tasso_sconto]`(j) e `[scenari_crescita_prezzo]`(j) al posto di tasso e crescita del prezzo.
- **Tutto a sud**: stessa potenza in un campo solo, inclinazione del campo 1, azimut 0 (solo pagina e Python).

Ogni confronto economico è una riga di E1–E6 con le energie di quella riga: nessun calcolo orario per gli anni successivi.

**Avvisi**: elenco e soglie in `fv_autoconsumo_calcolo.js`, funzione `avvisi`; non fanno parte dell'uguaglianza con il foglio.
