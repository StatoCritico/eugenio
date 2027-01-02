# Pagine di Edifici: formule e scelte (31/12/2026, ampliate il 02/01/2027)

Codice: `sito/edificio_energia.js` (energia), `sito/incentivi_calcolo.js` (Ecobonus, Conto Termico), `sito/edificio_pagine.js` (parte comune delle cinque pagine di energia), `sito/vista3d.js` (finestre).
Dal 02/01/2027 ogni pagina ha il suo modulo: `edificio_fabbisogno.js` con `edificio_analisi.js`, `edificio_involucro.js`, `edificio_impianti.js`, `edificio_incentivi.js`; comuni `edificio_ombre.js` ed `edificio_ponti.js`; `edificio_geometria.js`, `edificio_consumi.js` con `consumi_calcoli.js`, `obblighi_intervento.js`. Calcoli senza DOM, provati con node.
Prove: `tests/test_edifici_energia.py` (node, casi con soluzione nota, gemello del bilancio riscritto in Python), `tests/test_edifici_energia_browser.py`.

**Non è un calcolo UNI** (decisione di Paolo, 31/12/2026, 23:00 circa): il modulo privato aspetta il permesso di UNI. La rotta `/api/analisi` e `analisi_uni.js` restano
per quando ci sarà. Nessun prospetto UNI nel codice: i valori di partenza sono tipici, scelti da EuGEnio, tutti modificabili.

## 1. Bilancio orario
Due nodi: aria (Ti) e strutture (Tm), Eulero implicito a un'ora, due giri dell'anno (il primo avvia le masse).

- `Ca·dTi/dt = (Hv + Hve)(Te − Ti) + His(Tm − Ti) + 0,5·Qi + 0,1·Qs + Q`
- `Cm·dTm/dt = His(Ti − Tm) + Hms(Teq − Tm) + 0,5·Qi + 0,9·Qs + Qas`
- `Hop = Up·Ap + Ht + Hg + Hponti + Hinterne` (§ 1 bis); `Hponti` = 10 % di pareti e tetto, modificabile, oppure W/K da lunghezze e ψ: non prende sole; `His = 15 W/K` per m² netto; `1/Hms = 1/Hop − 1/His`: in serie torna Hop.
- Teq: media di aria esterna (pareti, tetto) e terreno (media mobile di 90 giorni), pesata sulle dispersioni. Con il perimetro noto il terreno sta a `media annua + 0,35·(media di 90 giorni − media annua)`.
- Sole dalle finestre: `Av · 0,75 (telaio) · g · 0,9 (incidenza) · I`; schermature chiuse con I > 200 W/m² se non serve calore.
- Sole sulle parti opache: `Hms/Hop · U·A·0,04·(α·I − perdita verso il cielo)`, con 40 W/m² persi dal tetto e 15 W/m² dalle pareti.
- Aria: `0,335·V·n`; recupero solo quando conviene; d'estate finestre aperte (+2 vol/h; 0 se restano chiuse, 4 con un ventilatore) se dentro ci sono più di 24 °C e fuori è più fresco di almeno 1 °C.
- Q ideale fino alla temperatura voluta, limitata a 1,3 volte la dispersione a regime con il freddo di progetto (0,4 % delle ore più fredde).
- Capacità: 30 / 60 / 100 Wh/K per m² netto (leggera, media, pesante). Volume d'aria di partenza: 72 % del lordo. Ora solare tutto l'anno.

Il bilancio annuo chiude: calore − freddo + sole + apporti + sole sulle opache = trasmissione + ventilazione.

## 1 bis. Parti non riscaldate, usi, lavori (02/01/2027)
- **Sottotetto freddo**: nodo in equilibrio. `Hi = U·A` del solaio, `He = 2,0·A falde + 0,335·n·V` (n 0,5 chiuso, 5 ventilato); `Ht = Hi·He/(Hi + He)`; del sole sulle falde passa la quota `2,0·A falde/He`. Se sul 3D il tetto è piano, il sottotetto vale un metro d'altezza sulla pianta.
- **Terreno**: `Hg = A/(1/U + Rt)`, `Rt = (0,05 + 0,18·B′)·2/λ`, `B′ = A/(perimetro/2)`, λ del terreno 2 (1,5 sabbia asciutta, 3,5 roccia). Retta ricavata da EuGEnio con un calcolo alle differenze finite della sezione muro–terreno. Senza perimetro resta il 60 % della U.
- **Cantina e garage** alti 2,5 m: nodo in equilibrio fra la casa, l'aria (n 0,5 e 2) e, per la cantina, il terreno; muri U 1,4. **Portico**: aria esterna.
- **Vani scala e locali freddi**: `U·A·0,5`. **Piani bassi non riscaldati**: escono volume, pareti e finestre di quei piani; il piano riscaldato più basso sta su un garage.
- **Quota riscaldata**: riduce insieme superficie, volume, pareti, tetto, pavimento, ponti in W/K e cassonetti.
- **Usi diversi**: una zona per uso, con la sua quota di superfici e volume e i suoi orari; le ore si sommano, le zone non si scambiano calore.
- **Chiusure di notte** (22–7, d'inverno): 0,05 tende pesanti, 0,15 scuri, 0,20 m²K/W tapparelle in più sulle finestre. **Cassonetto** non isolato 1,5 W/K. **Aria delle lavorazioni**: `0,335·m³/h` nelle ore scritte.
- **Ponti termici dopo i lavori**: restano in W/K; il cappotto ne toglie metà, l'intercapedine un quinto, l'isolante interno niente e riduce la massa utile al 60 %. Lavori su una parte: U media pesata.
- **Epoche**: muri, tetto e finestre possono avere epoche diverse; «dopo il 2015» è una classe in più di EuGEnio, fuori dal censimento.

- `ed.vicini = { H, T }`: locali riscaldati dei vicini a T fissa, sul nodo aria, solo nella stagione di riscaldamento; `r.anno.vicini` entra nel bilancio che chiude.
- `uso.processo.recupero` (0–1): recupero sull'aria estratta, non d'estate quando fuori è più fresco.
- Intercapedine riempita: `U' = 1/(1/U − 0,05/0,28 + d/λ)`; l'aria ferma (5 cm, λ equivalente 0,28, come nei materiali della verifica di Glaser) non c'è più. Mai peggio di prima.
- `applica`: `cassonetti: true` (resta 1/3 della dispersione), `pontiWK` (W/K dopo i lavori).
- Quota riscaldata: riduce anche i ponti scritti in W/K e i cassonetti, che si scrivono per tutto l'edificio.

## 1 ter. Strumenti del Fabbisogno (02/01/2027)
### Ponti termici a metri
- `W/K = Σ L·ψ`, superfici esterne (angolo sporgente con ψ negativo). Metri: spigoli liberi con giro oltre 30°; solai = facciate/interpiano − perimetro; tetto e pavimento = perimetro libero; finestre = area vetrata / (L×H) × contorno; balconi scritti, tolti dal bordo dei solai.
- ψ e fattore di temperatura senza isolante: interpolati sulla U della parete (0,49–1,99), calcolo di EuGEnio alle differenze finite (maglia 2 cm): muro 30 cm, solaio 24 cm λ 1,0, cordolo λ 2,0, telaio U 2,0. Con isolante: 12 cm fuori, 8 cm dentro o nell'intercapedine.
- DM 28/10/2025, All. 1, App. B: tabella 6 completa (isolante interno, valori «est») e, della tabella 5 (esterno), angolo convesso, davanzale, spalla, architrave. Le altre righe della 5 e tutta la 7 non sono leggibili nel testo consultato: vale il calcolo. La tabella mostra la fonte di ogni ψ.
- Bordo del pavimento: 0 su terreno (già nella resistenza del terreno), ψ del tetto per il portico, metà per cantina e garage. Parete con U ≤ 0,45: si suppone il cappotto. Totale negativo = 0.
- Se il campo W/K contiene il totale calcolato, dopo i lavori il conto si rifà con i ψ del nuovo isolante (fino al telaio); altrimenti restano 50 % / 80 % / 100 %.
### Taratura
- Limiti: ±2 °C (16–24), ±4 ore, aria ×0,5–1,5, U ×0,8–1,2, rendimento ±10 punti. Un dato alla volta (bisezione), poi tutti i dati non scritti dall'utente spostati della stessa quota del loro intervallo. «Spiega» = 1 − scarto dopo / scarto prima.
- Applicata solo col pulsante; `M.taratura` tiene prima e dopo, mostrati in avvisi, report e indirizzo in tutte le 5 pagine; «Annulla la taratura» rimette i valori.
### Altri strumenti
- Gestione: gradi, ore, fuori orario −2 °C, spento (5 °C), continuo, 5 giorni, aria −20 %. Minima in casa = 5° percentile delle ore d'uso da dicembre a febbraio.
- Ordine: sequenza golosa (kWh per € se ci sono tutte le spese, altrimenti kWh); combinazione migliore entro la spesa su tutte le combinazioni (fino a 7 lavori).
- Spessore: 0–30 cm a passi di 2; «oltre, poco» quando un cm toglie meno dello 0,25 % del calore di oggi.
- Isolante interno: superficie persa = m² pareti opache / interpiano × (isolante + lastra 1,5 cm).
- Muffa: mese più freddo, soglia 80 %, superficie da condensa.js; ricambi ridotti: vapore in più rispetto a fuori proporzionale a 1/n.
- Piani: piani uguali, pavimento solo al più basso, tetto solo all'ultimo, solai adiabatici. Distacco: alloggio a T scelta accoppiato ai vicini con U·A dei solai; quota fissa per superficie, resto per calore.
- Sole/ombra: due metà non accoppiate, E e O divisi. Nicchie: metà della resistenza del muro se U non è scritta. Quota fissa: perdite iniziali = quota fissa, costanti.

## 2. Sole con le ombre
Al più 6 punti per orientamento e 12 per i tetti, ognuno con il suo orizzonte (edifici entro 250 m, alberi accesi, terreno). Diretta per la quota di punti che vede il sole,
diffusa e riflessa con il cielo visto in media; trasposizione di Perez.

## 3. Finestre
`vista3d.js`, `latiDi`/`passoLato`/`vetroCampata`: la **stessa** suddivisione in campate disegna le finestre e ne somma i metri quadri. Con una quota scritta a mano per orientamento
vale quella. Limite: un lato in aderenza a un corpo più basso resta senza finestre anche nella parte che sporge.

### Ombre vicine, schermature, elenco (02/01/2027)
Il sole sulla facciata (parti opache) non cambia; cambia quello sulle sole finestre (`sole.vetri`). Per ogni ora: `Ivetro = D·(1 − ombra) + C·cielo + R`, con D diretta e alone del sole,
C diffusa del cielo, R riflesso del suolo. γ = azimut del sole rispetto alla normale, `tan Ω = tan(altezza)/cos γ`: il raggio dal punto (x, z) del vetro, a distanza y, passa per `x + y·tan γ`, `z + y·tan Ω`.
- Sporto profondo P, a distanza G dal bordo alto, continuo o largo quanto la finestra più i fianchi: in verticale l'ombra scende di `y·tan Ω`.
- Tenda a sbalzo inclinata di β: il piano scende anche di `y·tan β`; passa la quota scritta; aperta da maggio a settembre o sempre.
- Spalle a distanza d: ombra se `y = (distanza dal fianco)/|tan γ| ≤ profondità` e il raggio passa sotto il bordo alto. Vetro rientrato: architrave e fianchi profondi quanto il rientro.
- Unione delle ombre: esatta in verticale, 24 colonne in orizzontale. Diffusa: la stessa ombra su celle di cielo di 5° (cielo uniforme), contando solo il cielo sopra gli ostacoli lontani.
- Sporto continuo, sole di fronte: quota in ombra `(P·tan Ω − G)/h`; cielo visto `(√(P² + (G+h)²) − √(P² + G²))/h`. Sono i casi della prova a mano.
- Le finestre che hanno quelle ombre si danno in percento (per esempio l'ultimo piano senza balcone sopra).

### Schermature per lato
`M.schermi[lato]` = quota di sole che passa quando sono chiuse; gtot = g del vetro × quota; scrivendo il gtot della scheda la quota è gtot/g. Quote di partenza scelte da EuGEnio, modificabili:
nessuna 100 %, tenda interna 75, veneziana interna chiara 60, veneziana dentro il vetro 45, tenda esterna a caduta 30, frangisole o veneziana esterna 25, persiane 25, tapparelle 20.
Confronto con 0,35 solo per lati da 90° a 270° (azimut medio pesato, tolleranza 0,5°) e non per i capannoni.

### Elenco delle finestre
Per i lati presenti la quota di vetro è somma(larghezza × altezza × numero)/facciata esposta, al più 90 %. U e g: medie sull'area di tutto l'edificio (i lati senza righe entrano con i valori dell'edificio).
Schermature: media per lato pesata su area × g. Le ombre usano le misure vere di ogni finestra; il disegno 3D usa le misure medie del lato e la stessa quota.

## 4. Tetti ed estate
Assorbimento 0,85 scuro, 0,65 medio, 0,25 freddo. Tetto verde: 0,75, il 45 % del calore tolto dall'evaporazione, 0,35 m²K/W in più.

### Estate (02/01/2027)
Con: kWh di freddo, elettricità = freddo/EER (3 di partenza, scelta di EuGEnio). Senza: ore d'uso oltre soglia fuori dalla stagione di riscaldamento, temperatura massima; nessun risparmio di energia estivo.

### Settimana calda, sottotetto, tetto
- Settimana: i sette giorni interi con la media esterna più alta. Superficie del tetto: `Te + 0,04·(α·(1 − evaporazione)·I − 40)`, come nel bilancio.
- Sottotetto: `T = (Hi·Ti + Hf·Tsup + Ha·Te)/(Hi + Hf + Ha)`, 0,5 ricambi/h chiuso, 5 ventilato, ventilatore = m³/h ÷ volume in più; calore che scende: `Σ Hi·max(0, T − Ti)` da giugno a settembre.
- Tetto per la relazione tecnica: α = 1 − riflettanza del prodotto; risparmio = freddo/EER × prezzo − gas × prezzo; valore attuale con durata e tasso scritti (20 anni, 3 %).

## 5. Pompa di calore
`COP = η · (Tw + 5 + 273,15)/(Tw + 5 − Te + 7)`, η tarato sul COP di catalogo a 7/35 °C. Potenza −2,2 % per grado sotto i 7 °C e −0,5 % per grado di acqua oltre 35 °C. Brina: perdita
scritta dall'utente fra −5 e +5 °C con UR ≥ 75 %. Mandata: retta climatica fino a 25 °C con 20 °C fuori, mai sotto 28 °C. Bivalenza: dove la retta del carico medio giornaliero incontra la potenza.
Potenza proposta (02/01/2027): quella di catalogo a 7/35 °C che dà la dispersione a regime con l'aria di progetto e la mandata scelta (`tagliaPdc`); prima era la dispersione stessa, cioè una macchina troppo piccola.

## 6. Solare termico
Accumulo mescolato, quattro passi all'ora, `η = η0 − a1·ΔT/G − a2·ΔT²/G`, 10 % perso nei tubi, 85 °C al massimo, perdite dell'accumulo `0,16·√litri` W/K.

## 7. Incentivi
`REGOLE` in `incentivi_calcolo.js`, con fonte e data. **Quando cambia una norma si cambia lì.**
- **Ecobonus**: art. 360-ter del testo unico delle imposte sui redditi (L. 242/2026, art. 1, c. 19): 50 % abitazione principale, 36 % altri; 96.000 € di **spesa** per unità, 40.000 € × unità sulle parti
  comuni; dieci rate; opache oltre il 25 % della superficie disperdente. Trasmittanze e COP: DM 6/8/2020, All. E e F. Il comma 2 richiama ancora il DM 11/3/2008, il comma 7 il DM 6/8/2020: si usano i
  valori del 2020. Previsti decreti nuovi (comma 11).
- **Conto Termico**: DM 7/8/2025, All. 1 e 2. **Manca il decreto correttivo** firmato il 26/11/2026: quando esce in Gazzetta aggiornare `REGOLE.conto`, le prove e l'avviso, poi aprire la voce in `parti/testata.html`.
  Da ricontrollare allora: soglia della rata unica per i privati (non applicata), requisiti delle schermature, il 10 % per i componenti europei.

Dal 02/01/2027 (sostituisce, dove è diverso, ciò che è scritto sopra):

### Pompe di calore, tabella unica `REGOLE.pdc`
- Lavori iniziati dal 4/2/2026: COP (DM 6/8/2020, All. F; −5 % con inverter) **e** SCOP o ηs (D.Lgs. 5/2026, All. IV). Prima del 4/2/2026: solo COP. Senza SCOP né ηs l'esito è «da verificare».
- `ηs = 40·SCOP − c`: c = 3 per aria e salamoia, 8 per macchine ad acqua. Controllo: ai minimi di tabella SCOP e ηs coincidono per ogni riga.
- VRF oltre 12 kW, split fino a 12 kW. Rooftop e acqua/aria: nel Conto Termico il Ci lo scrive l'utente. Salamoia/aria: 3,8 (149 %) fino a 12 kW, 3,625 (137 %) oltre.
- Potenza proposta: nominale a 7/35 °C che al freddo di progetto copre la dispersione dopo i lavori (`tagliaPdc`). Oltre +10 % sul generatore di oggi: «da verificare».
### Ecobonus
- 25 % = m² opachi isolati / superficie disperdente dell'involucro riscaldato; con una sola unità (unità > 1 o quota riscaldata < 100 %) si usa il campo dell'unità, senza il quale è «da verificare». Mancano `0,25·S − m²`. Se i m² superano l'involucro: «da verificare».
- Proposta per l'unità (scelta di EuGEnio): facciate × quota; tetto all'ultimo piano e pavimento al piano terra × min(1, quota × piani). Quota = parte riscaldata, altrimenti 1/unità. Le pareti verso altre unità non contano.
- U prima dei lavori maggiore del limite (stretto). Se è già sotto: nessuno spessore proposto. Il testo dice se viene dall'epoca.
- Sottotetto freddo: la voce «tetto» diventa «ultimo solaio», con l'area in pianta.
- Schermature: lati con azimut medio 90–270° (tolleranza 0,5°); fino a 22,5° oltre, avviso «chiedi a ENEA». Dopo i lavori, per lato ammesso: `oggi·(1−k) + min(oggi, nuova)·k`, k = m² lavorati / m² ammessi, nuova = gtot/g (0,2 se manca il gtot, scelta di EuGEnio). Gli altri lati restano come scritti.
- Congruità: con i beni scritti, `fuori = max(0, beni − massimo·quantità)·(1 + IVA)`, IVA solo se scritta; con il solo totale nessun taglio, un avviso.
- Aliquota parti comuni = q·50 % + (1−q)·36 %, q dai millesimi o dal numero di unità principali; se manca vale 0.
- Residuo = tetto − già detratte. Scadenza ENEA = fine lavori + 90 giorni, file .ics generato nel browser con promemoria a 15 giorni.
- Bonus casa: stessa aliquota, 96.000 € per unità, spesa intera dei lavori accesi, solo residenziale.
### Energia
Pompa «al posto dell'impianto»: integrazione elettrica con rendimento 1; ibrida: integrazione a gas. Acqua calda dalla pompa (di partenza), dallo scaldacqua (COP scritto, altrimenti 2,6) o a gas. Solare: falda migliore che contiene almeno l'80 % dei collettori; su tetto piano telai a 40° verso sud con le ombre del punto.
### Conto Termico (DM 7/8/2025)
- Ogni riga: min(formula, quota della spesa); tabella «Quanto conta la spesa» per pompe, solare e biomassa, con spesa utile = formula / quota.
- Privati fino a 15.000 €: una rata. Se fine lavori + 90 giorni cade nell'anno dopo, il primo incasso slitta di un anno (scelta di EuGEnio).
- Imprese: al più 25 % (edificio) e 45 % (rinnovabili), sempre «da verificare»; indizio sul calore −10 % / −20 %; ibridi a gas esclusi.
- Stufe e termocamini: `3,35·ln(Pn)·ore·Ci·Ce`, due anni; prova 12 kW, zona E, 0,055, 1,5 → 1.168 €/anno. Caldaie: solo i requisiti (20 l/kW), nessun importo.
- Scaldacqua: l'importo lo scrive l'utente; non si somma alla pompa se c'era una sola caldaia.

### Limiti degli incentivi
- Ibridi, caldaie a biomassa, scaldacqua e fotovoltaico nel Conto Termico: importo assente o non specifico. Isolamento in intercapedine non proposto qui.
- Solare: manca il costo massimo dei collettori. SEER ed EER non controllati. ENEA può trattare diversamente la superficie verso locali non riscaldati.
- I m² di schermature fuori dai lati ammessi sono segnalati, ma la spesa non viene tagliata.
- Domande e combinazioni del Conto Termico sono indicazioni pratiche 2024–2026, non lette su un testo ufficiale.

### Fonti degli incentivi e che cosa ricontrollare
Nessun testo di legge è stato riaperto: i valori vengono da una lettura precedente; quelli con (*) dai soli estratti di una ricerca web.
- D.Lgs. 5/2026, All. IV (SCOP, ηs; riproduzione non ufficiale; da leggere anche la soglia ridotta degli split a basso GWP): https://www.studiotecnicopagliai.it/wp-content/uploads/2026/09/DLgs_5_2026_parti_grafiche_art30.pdf
- DM 14/2/2022, All. A (m² e scaldacqua): https://biblus.acca.it/massimali-superbonus-ecco-la-lista-dei-costi-massimi-ammissibili-in-pdf/
- (*) €/kW: aria/aria 720 https://studiomadera.it/news/405-massimali-superbonus ; altre 1.560, geotermiche 2.280, ibridi 1.860 https://www.pmi.it/impresa/contabilita-e-fisco/378413/prezzario-lavori-edilizi-e-superbonus-scontro-sui-massimali-per-le-asseverazioni.html
- (*) Rata unica 15.000 €: https://ance.it/wp-content/uploads/allegati/Approfondimento_Conto_Termico_3_0.pdf ; 50.000 € nello schema: https://www.lavoripubblici.it/news/conto-termico-3-0-decreto-correttivo-novita-39001
- (*) Imprese 25 % e 45 %: https://www.infobuildenergia.it/wp-content/uploads/2026/04/IBE_Conto-Termico-3.0.pdf
- (*) Bonus casa 2027, aliquote e tetto separato (articoli sul disegno di legge, non sulla legge): https://www.pmi.it/?p=503240
- Vademecum ENEA: https://ance.it/wp-content/uploads/allegati/Vademecum_Ecobonus_ott_26.pdf ; L. 242/2026, c. 19 (c. 8 su asseverazione e APE): https://www.gazzettaufficiale.it/eli/gu/2026/12/30/302/so/48/sg/pdf
- Ore della biomassa: riscontrate solo per la zona E (1.700); per le altre zone si usa la tabella delle pompe di calore.

## 8. Epoca ISTAT
`GET /api/edifici/epoca` (fase 4) legge `/dati/istat2011/epoca_sezioni.sqlite`, preparato con `python -m edifici3d epoca-istat` (fase 10). Senza il file la pagina chiede l'epoca a mano.

## 9. Geometria e luce naturale (02/01/2027)
### Geometria (edifici_calcoli.js, gemello fase10 modello.py)
- **Corpi uno sopra l'altro**: dove due corpi dello stesso edificio occupano la stessa pianta (almeno il 2 %) conta solo il più alto; a pari altezza il primo. La pianta libera si misura a strisce orizzontali fra vertici e incroci dei lati: è esatta. Vale per volume, pareti, tetti e, da oggi, anche per la superficie lorda dei piani (`superfici`).
- **Pareti con corpi sovrapposti**: ogni lato si spezza dove cambia ciò che sta 35 cm davanti e 35 cm dietro (`tratti`).
- **Quota del terreno**: le altezze dei corpi vicini si confrontano con il salto di quota; quota mancante = nessun salto.
- **Dettaglio**: `indicatori(corpi, vicini, { dettaglio: true })` aggiunge `voci`: corpo, tipo, confine, azimut, settore, inclinazione, area. Le pareti in comune vi compaiono intere, viste da ogni corpo; nel totale ogni contatto conta una volta.
- **Vetri, una stima sola**: `quotaVetrataStimata(g, uso, vetrate)`. Con finestre disegnate (`vista3d.js`) valgono i loro m² (al più il 90 % delle pareti), `fonte: "disegnate"`; altrimenti il rapporto per uso, `fonte: "uso"`.

### Superficie utile piano per piano (`EUGENIO_GEOMETRIA.pianiUtili`)
- Lorda di ogni piano = pianta dei corpi che arrivano a quel piano; se l'utente ha scritto la lorda totale, si ripartisce in proporzione. Netta = lorda × 82 % (scelta di EuGEnio), oppure lorda − muri in m².
- Interrati = pianta intera, non scaldati; sottotetto solo con tetto a falde, non scaldato, solaio alla gronda.
- Parte alta del sottotetto (altezza h, dislivello H, x = h/H): capanna e una falda 1 − x; padiglione (1 − x)(1 − x · lato corto/lato lungo). h = 1,50 m.

### Luce naturale (`cieloFinestra`, `luce`)
- F = 100 · A · t · (ε·ψ) / (S · (1 − r)); A solo vetro, S tutte le superfici interne, r riflessione media pesata.
- ε·ψ è un numero solo: quota di cielo uniforme vista dal vetro, integrata su 72 × 90 direzioni e 9 punti del vetro. Senza ostacoli 0,5; ostacolo lungo e parallelo sotto l'angolo α: (1 − sen α)/2. Comprende orizzonte vero del 3D (case, alberi accesi, rilievi), imbotte e sporto, considerato largo senza fine.
- Lucernario: cielo visto da un piano orizzontale (1 se libero).
- Scelte di EuGEnio, modificabili: vetro 70 %, telaio 25 %, vetro arretrato di 20 cm, riflessioni 30/60/70 % (pavimento, pareti, soffitto), vetro 10 %. Avviso se la profondità supera 2,5 volte l'altezza dell'architrave.
- Non c'è la luce riflessa da facciate e strada.

### Rapporto fra finestra e pavimento (`aria`)
- Foro, vetro (foro × (1 − telaio)), parte apribile (100 % battente, 50 % scorrevole, 0 fissa: scelta di EuGEnio), divisi per il pavimento. Dopo i lavori: (L − 2r)(H − r). Margine = r che porta il foro a 1/8.
- Altezze minime: 2,70 m; 2,55 m oltre 1.000 m; 2,40 m per bagni, corridoi e ripostigli.

### Prima e dopo il cappotto (`cappotto`)
- s spessore fuori, K = Σ tan(φ/2) · altezza esposta sugli spigoli (1 per uno retto che sporge, −1 per uno che rientra), K₀ lo stesso alla base, P₀ perimetro esposto, t isolante del tetto.
- Sagoma′ = sagoma + P₀·s + K₀·s²; tetti′ = tetti · sagoma′/sagoma; pareti′ = pareti + 2·s·K + gronda esposta · t/cos(pendenza); volume′ = volume + pareti·s + K·s² + tetti′·t. Controllato con la sagoma allargata da shapely (scatola, elle, ruotata, trapezio, cortile).
- Dall'interno: persa = s · (perimetro esposto − 2 · muro · k) − s² · k per ogni piano; muro 40 cm di partenza.
- Distanza = minima fra le sagome, meno s. Le pareti in aderenza non si isolano.
- **Timpani, una falda, pendio**: i triangoli della capanna e la parete alta del tetto a una falda entrano nelle pareti; il volume a una falda è gronda + metà del dislivello; `involucroRiscaldato` toglie sottotetto freddo e piani bassi.
- Limiti: I tetti di questa pagina partono piani: sottotetto e timpani compaiono solo dopo aver scelto un tetto a falde in «Coperture». Il GeoJSON contiene sagome e altezze, non solidi; quando si rilegge nella pagina i cortili si perdono. Cappotto: il vicino più alto che tocca solo una parte di un lato e i corpi sovrapposti che si incrociano fuori dagli spigoli danno errori di pochi dm² per angolo. Il gemello Python non usa le falde del rilievo, il sito sì. Scuole, ospedali e CAM: nessuna soglia proposta, la scrive l'utente.

Fonti:
- DM 5/7/1975, artt. 1, 3, 5 (letto): https://www.lavoripubblici.it/documenti2022/lvpb2/dm-05071975.pdf
- Circolare LL.PP. 3151/1967: testo originale **non trovato**; formula letta in due dispense universitarie concordi: https://iuav.it/Ateneo1/docenti/docenti201/Carbonari-/materiali-1/claSA-06-0/luc2_naturale.pdf e https://moodle2.units.it/pluginfile.php/788330/mod_resource/content/1/Lezione%2005D.%20Comportamento%20ambientale.%20Illuminazione%20naturale.pdf (formule in parte ricostruite dal testo estratto).
- Riflessione del vetro 0,1: https://ocw.mit.edu/courses/4-493-natural-light-in-design-january-iap-2006/4831413217a9befba7a5db3d8ad9e8aa_3daylightfactor.pdf
- DPR 380/2001, art. 24, commi 5-bis e 5-ter: https://parlamento.it/service/PDF/PDFServer/DF/438059.pdf (testo parlamentare; l'indirizzo di Normattiva nella pagina non è stato aperto)
- DM 28/10/2025, all. 1, par. 2.3, comma 4 (10 cm): https://prod-energia.regione.fvg.it/export/sites/energia/documents/DM-28-ottobre-2025.pdf
- Superficie utile, 1,50 m: https://www.cened.it/documents/22239/5160783/3+Approfondimento+-+Superficie+e+volume.pdf (definizione lombarda, vista nei risultati di ricerca)

## 10. Consumi, firma, classifica (02/01/2027)
**Combustibili.** Tutto sul potere calorifico inferiore. Gas 9,525 kWh/Smc; 1 Nmc = 1,055 Smc; i mc al contatore valgono come Smc. GPL 45,858 GJ/t (12,738 kWh/kg), 0,56 kg/l, 2,3 kg/mc di vapore. Gasolio 42,873 GJ/t (11,909 kWh/kg), 0,84 kg/l. Olio 41,069 GJ/t. Pellet 4,667 e legna al 25 % di umidità 3,833 kWh/kg. 1 GJ = 277,8 kWh. Valori modificabili nella pagina. Unità sconosciuta: nessuna conversione, con il motivo. «4.170» vale 4170, tranne che in MWh e GJ.

**Letture.** `dal;al;consumo` (giorno «al» compreso; se un periodo comincia nel giorno in cui finisce un altro, quel giorno conta una volta) oppure `data;lettura` del contatore. Punto della firma = potenza media e temperatura media sulle stesse ore; i punti pesano in proporzione alla durata.

**Stagioni.** Dal 1° luglio al 30 giugno. GG = Σ max(0, 20 − T media del giorno) nei soli giorni di accensione della zona (DPR 74/2013). Consumo = base × giorni + parte climatica; base scritta, oppure media dei periodi con meno di 0,5 GG al giorno (almeno 20 giorni), oppure base della firma, oppure zero dichiarato. Un periodo a cavallo si divide: base per giorni, resto per GG. Consumo di un anno a clima medio = base × 365 + parte climatica × GG medi dell'anno / GG della stagione, solo se la stagione copre almeno il 90 % dei GG medi. Clima medio: fino a 10 anni.

**Anno da mesi sparsi (firma mensile).** Dodici mesi diversi: somma delle medie di ogni mese. Se ne mancano: base + pendenza × GG medi del mese mancante, solo con R² ≥ 0,5 e almeno un mese con meno di un terzo dei GG del mese più freddo. Altrimenti il valore manca e la pagina dice perché. Mai più somma × 12 / numero di mesi.

**Potenza del generatore.** P = pendenza × (T di inizio − T di progetto) × kWh per unità × rendimento, senza la base. Errore al 95 % dalla covarianza di pendenza e T di inizio. Con H ore: P × 24/H. Potenza da scegliere = P(H) × (1 + margine). Partenza: T di progetto = quantile 0,4 % delle ore degli ultimi 10 anni; rendimento del generatore 90 % (calore 100 %, elettricità: COP da scrivere); 24 ore; margine 10 %. Installata/da scegliere: fino a 1,5 in linea, fino a 2,5 abbondante, oltre molto grande; sotto P(H) piccola.

**Quanto fidarsi.** Voti per numero di punti, R² (0,8/0,5), CV(RMSE) (15/35 %), incertezza della pendenza (15/40 %), campo di temperature (15/8 °C), punti lontani (3/10 %), scarti ripetuti (0,3/0,6). Scelte di EuGEnio.

**Il mio consumo è normale?** Bilancio orario con i valori dell'epoca, sull'edificio della mappa o su uno semplificato (piani da 3 m, netta/lorda 0,82, finestre 1/8 del pavimento, pareti divise fra i quattro lati, nessuna ombra). Atteso = (calore/GG dell'anno × GG degli stessi giorni + acqua calda × giorni/365) / rendimento (75 %; calore 83 % = 75/90). In linea fra 70 e 130 %. Per scuole e uffici anche i consumi misurati, solo con un inverno intero.

**Usi elettrici.** W × ore × giorni × quanti / 1000; torna se fra 90 e 110 % del consumo vero (prelievo + autoconsumo).

**Classifica.** Termico ed elettrico separati, entrambi per m² lordo. Termico a pari clima = t × (b + (1 − b) × GG medi delle sedi / GG del comune), GG del DPR 412/93, b = quota di base se nota. Posto fra le sedi dello stesso uso se almeno tre, altrimenti fra tutte. Pesi: termico 0,25, elettrico 0,10, sensibilità 0,20, base 0,10, costo 0,20, FV 0,15.

Limiti: Periodi lunghi smussano il freddo. Il gemello Python `aria/firma.py` non ha i pesi dei punti (servono solo alle letture). Senza edificio sulla mappa il sole si calcola alle coordinate 42,5 N 12,5 E. I riferimenti ENEA sono vecchi. Il rapporto ENEA sugli uffici dà il termico «al netto» in una tabella e «al lordo» in un'altra: i numeri tornano come energia del gas (mc × 9,6).

Fonti (numeri da ricontrollare sui PDF):
- Parametri standard nazionali, ISPRA 2023, medie 2020–2022: https://dufercoenergia.com/wp-content/uploads/2025/06/Tabella_coefficienti_standard_nazionali_2020-2022_v1-8.pdf (copia di un fornitore; non trovata un'edizione più recente)
- D.Lgs. 115/2008, All. I, sostituito dall'art. 20 del D.Lgs. 73/2020: https://www.gazzettaufficiale.it/eli/gu/2020/07/14/175/sg/pdf (tabella letta nell'estratto https://certifico.com/component/attachments/download/18701)
- Densità e Nmc/Smc: https://www.agenziademanio.it/export/sites/demanio/download/documentigare_2022_4bis/221230_SP_Scheda-Conversione.pdf
- Scuole, ENEA–CRESME RdS/PAR2013/126, Tab. 7 e 11: https://www2.enea.it/it/Ricerca_sviluppo/documenti/ricerca-di-sistema-elettrico/edifici-pa/2013/rds-par2013-126.pdf
- Uffici, ENEA RSE/2009/121, Tab. 4.1 e 5.1: https://www2.enea.it/it/Ricerca_sviluppo/documenti/ricerca-di-sistema-elettrico/governance/rse121.pdf
- Abitazioni: ENEA RdS/PAR2015/143 dà valori calcolati, non misurati; SIAPE dà indici di progetto. Non usati.

## 11. Obblighi di legge (02/01/2027)
### Che intervento è
- Involucro = `involucroRiscaldato`: pareti esposte, tetto (o pianta dell'ultimo solaio se il sottotetto è freddo), pavimento più basso. Finestre tolte dalle pareti per orientamento e contate a parte, una volta sola.
- Quota = Σ m² toccati / superficie disperdente lorda di tutto l'edificio. Oltre 50 % con tutto l'impianto: primo livello; oltre 25 %: secondo; altrimenti impianto rifatto → ristrutturazione dell'impianto; resto → riqualificazione o solo generatore. Le soglie si superano, non basta raggiungerle.
- Pavimento rifatto per l'impianto: due quote, con e senza; si propone il livello più severo (scelta di EuGEnio).
- Il livello compila l'elenco «Intervento»; se l'utente sceglie altro vale la sua scelta, con avviso e pulsante per tornare indietro.
### U massime e centimetri
- U massime (A-B, C, D, E, F): pareti 0,40 0,36 0,32 0,28 0,26; coperture 0,32 0,32 0,26 0,24 0,22; pavimenti 0,42 0,38 0,32 0,29 0,28; finestre 3,00 2,00 1,80 1,40 1,10 W/m²K. Da dentro o in intercapedine × 1,3, solo pareti e solo riqualificazioni.
- `cm = 100·λ·(1/U_serve − 1/U)`, arrotondati per eccesso; λ 0,035 di partenza. Secondo livello: `U_serve = limite/(1 + ponti)`, perché il limite comprende i ponti termici (10 %, modificabile: scelta di EuGEnio). Intercapedine: si toglie prima la resistenza dell'aria, come nel Fabbisogno.
### H'T
- `requisitoHt`: nuovo e demolizione Tabella 10; primo livello Tabella 11; ampliamento oltre soglia Tabella 10 con S/V della sola parte nuova; secondo livello, riqualificazione, solo impianto, solo generatore: non richiesto. Titoli prima del 3/6/2026: tabelle del DM 26/6/2015 non comprese.
- Stima = (W/K di pareti, tetto, pavimento, finestre, ponti) / superficie disperdente, con `versoSopra`, `versoSotto`, `pontiWK` e `applica` del motore. Combinazioni: le 15 dei quattro elementi, ciascuno intero; prima quelle con meno elementi, poi con meno m². La prima sotto il massimo è quella mostrata.
### Ampliamento
- Come nuovo se volume nuovo > 15 % del volume riscaldato esistente (edificio se centralizzato, unità se autonomo) o > 500 m³, o se nasce un'unità accatastata a parte. Sotto soglia: quota = (m² toccati + superficie della parte nuova) / involucro che la comprende; contarla come tutta toccata è una lettura di EuGEnio.
- Parte nuova da corpi del 3D: volume = tutto − esistente; non disperdono le pareti e il solaio verso l'esistente. Sottotetto recuperato: falde e timpani.
### Margine
Gronda e colmo ± 3 m (modificabile; al più 1 m per i corpi corretti), gronda minima 2,5 m; vicini fermi, quote di finestre uguali. Avviso se cambiano livello o H'T massimo.
### Area solare equivalente estiva
`Σ m² · (1 − telaio) · g · schermatura · (sole di luglio / sole medio annuo di Roma in piano) / superficie utile`. Sole di luglio sulle facciate con ombre di case e rilievi, dall'anno tipo; Roma dall'anno tipo di EuGEnio (058091), modificabile. Limiti 0,030 abitazioni, 0,040 altri usi. Non contano balconi, sporti e la scheda delle finestre di «Facciate e tetti».
### Tappe
Quota di ogni tappa e di tutte insieme; una superficie rifatta due volte conta una volta. Nessuna regola di cumulo trovata: si mostrano le due quote.

### Limiti degli obblighi
- Conta tutto l'edificio solo se sono scelte tutte le sue sagome. Nessuna regola regionale su H'T e U: la decorrenza dell'Emilia-Romagna non è stata letta.
- Pavimento: la U è confrontata come verso l'esterno, quindi i centimetri possono essere troppi. Altezze dei vicini ferme nel margine.
- Le tappe non calcolano l'effetto sul fabbisogno. Gli usi esclusi dal decreto non sono elencati.

### Da ricontrollare sul testo in Gazzetta
(I punti 1, 2 e 3, la riflettanza e i ψ delle tabelle 5 e 6 sono stati riletti il 02/01/2027 sul PDF del decreto e coincidono; la diagnosi da 100 kW è al punto 5.3, c. 1.)
1. Valori delle U massime (Appendice B) e il + 30 % (par. 1.4.3, c. 2). 2. Soglie 25/50 % (1.4.1) e 15 %/500 m³ con la base edificio o unità (1.3). 3. Limiti e formula dell'area solare (Appendice A, par. 2.2, Tabella 12). 4. Diagnosi da 100 kW (par. 5.3): letta in un articolo. 5. Conto Termico (art. 15 DM 7/8/2025) e CAM (DM 24/11/2025): letti solo in estratti, nella pagina sono «da verificare». 6. CAM 2022 e primo livello a energia quasi zero: non riscontrato, scritto «da verificare». 7. Intonaco sotto il 10 % e finiture.

### Fonti degli obblighi
Non riaperte il 02/01/2027: valori presi da una lettura precedente.
- DM 28/10/2025: https://ance.it/wp-content/uploads/allegati/DM_28_ottobre_2025_Requisiti_minimi.pdf
- ANCE, approfondimento: https://ance.it/wp-content/uploads/allegati/Approfondimento_DM_Requisiti_Minimi_2025.pdf
- MASE, indicazioni del 12/6/2026 (copia): https://www.anit.it/wp-content/uploads/2025/12/Indicazioni_operatori_RM_20260612_signed_prot.pdf
- Edificio di riferimento per nuovi e primo livello (riassunto in una ricerca): https://ance.it/2026/03/nuovi-requisiti-minimi-di-prestazione-energetica-degli-edifici-al-via-dal-3-giugno/
- Diagnosi: https://www.condominioweb.com/diagnosi-energetica-condominio-cos-cosa-diversa-dall-ape-conviene-farla-votare-lavori.25997 ; Conto Termico: https://www.lavoripubblici.it/news/amp/diagnosi-energetica-conto-termico-3-0-37228 ; CAM: https://ediltecnico.it/nuovi-cam-edilizia-2025/
