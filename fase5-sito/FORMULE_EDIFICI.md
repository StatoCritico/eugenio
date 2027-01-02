# Pagine di Edifici: formule e scelte (31/12/2026)

Codice: `sito/edificio_energia.js` (energia), `sito/incentivi_calcolo.js` (Ecobonus, Conto Termico), `sito/edificio_pagine.js` (pagine), `sito/vista3d.js` (finestre).
Prove: `tests/test_edifici_energia.py` (node, casi con soluzione nota, gemello del bilancio riscritto in Python), `tests/test_edifici_energia_browser.py`.

**Non è un calcolo UNI** (decisione di Paolo, 31/12/2026, 23:00 circa): il modulo privato aspetta il permesso di UNI. La rotta `/api/analisi` e `analisi_uni.js` restano
per quando ci sarà. Nessun prospetto UNI nel codice: i valori di partenza sono tipici, scelti da EuGEnio, tutti modificabili.

## 1. Bilancio orario
Due nodi: aria (Ti) e strutture (Tm), Eulero implicito a un'ora, due giri dell'anno (il primo avvia le masse).

- `Ca·dTi/dt = (Hv + Hve)(Te − Ti) + His(Tm − Ti) + 0,5·Qi + 0,1·Qs + Q`
- `Cm·dTm/dt = His(Ti − Tm) + Hms(Teq − Tm) + 0,5·Qi + 0,9·Qs + Qas`
- `Hop = 1,1·(Up·Ap + Ut·At) + 0,6·Ug·Ag` (ponti termici 10 %, pavimento verso terra al 60 %); `His = 15 W/K` per m² netto; `1/Hms = 1/Hop − 1/His`: in serie torna Hop.
- Teq: media di aria esterna (pareti, tetto) e terreno (media mobile di 90 giorni), pesata sulle dispersioni.
- Sole dalle finestre: `Av · 0,75 (telaio) · g · 0,9 (incidenza) · I`; schermature chiuse con I > 200 W/m² se non serve calore.
- Sole sulle parti opache: `Hms/Hop · U·A·0,04·(α·I − perdita verso il cielo)`, con 40 W/m² persi dal tetto e 15 W/m² dalle pareti.
- Aria: `0,335·V·n`; recupero solo quando conviene; d'estate finestre aperte (+2 vol/h) se dentro ci sono più di 24 °C e fuori è più fresco di almeno 1 °C.
- Q ideale fino alla temperatura voluta, limitata a 1,3 volte la dispersione a regime con il freddo di progetto (0,4 % delle ore più fredde).
- Capacità: 30 / 60 / 100 Wh/K per m² netto (leggera, media, pesante). Volume d'aria di partenza: 72 % del lordo. Ora solare tutto l'anno.

Il bilancio annuo chiude: calore − freddo + sole + apporti + sole sulle opache = trasmissione + ventilazione.

## 2. Sole con le ombre
Al più 6 punti per orientamento e 12 per i tetti, ognuno con il suo orizzonte (edifici entro 250 m, alberi accesi, terreno). Diretta per la quota di punti che vede il sole,
diffusa e riflessa con il cielo visto in media; trasposizione di Perez.

## 3. Finestre
`vista3d.js`, `latiDi`/`passoLato`/`vetroCampata`: la **stessa** suddivisione in campate disegna le finestre e ne somma i metri quadri. Con una quota scritta a mano per orientamento
vale quella. Limite: un lato in aderenza a un corpo più basso resta senza finestre anche nella parte che sporge.

## 4. Tetti
Assorbimento 0,85 scuro, 0,65 medio, 0,25 freddo. Tetto verde: 0,75, il 45 % del calore tolto dall'evaporazione, 0,35 m²K/W in più.

## 5. Pompa di calore
`COP = η · (Tw + 5 + 273,15)/(Tw + 5 − Te + 7)`, η tarato sul COP di catalogo a 7/35 °C. Potenza −2,2 % per grado sotto i 7 °C e −0,5 % per grado di acqua oltre 35 °C.
Mandata: retta climatica fino a 25 °C con 20 °C fuori, mai sotto 28 °C. Bivalenza: dove la retta del carico medio giornaliero incontra la potenza (senza brina).

**Brina** (corretta il 2/1/2027). Prima: quota fissa fra −5 e +5 °C con UR ≥ 75 %. Ora si calcola ogni ora dall'umidità: superficie della batteria `Ts = Te − 8`; se `Ts < 0` e l'aria contiene più acqua
della saturazione sul ghiaccio a Ts, `Δx = x(Te, UR) − x_ghiaccio(Ts)`; ghiaccio `g = 3600·Δx/(1,006·8 + 2834·Δx)` kg per kWh preso dall'aria; perdita `= g·0,093/0,5`, al più 0,5; quota della resa persa
`= perdita·(1 − 1/COP)`, tolta a potenza e COP. È la formula di `EUGENIO_PDC_BASE.brina` (`formule_pdc/scelta_a.md`), riscritta in `edificio_energia.js` perché la pagina non carica `psicro.js`;
la prova `test_brina_dalla_umidita_come_pdc_base` confronta le due. Pressione 101.325 Pa. Il campo «Perdita per la brina» è il **ripiego**: vale fra −5 e +5 °C solo nelle ore senza umidità.
`GET /api/edifici/clima-orario` deve dare anche `ur`: finché non la dà, la pagina usa il ripiego e lo scrive accanto alle ore di brina.

**Taglia di partenza** (corretta il 2/1/2027). La dispersione a regime è la potenza che serve con il freddo di progetto, non quella di targa: `targa = regime / (1 − 0,022·(7 − Tprogetto) − 0,005·(mandata − 35))`.
Con −5 °C e acqua a 55 °C il fattore è 0,636: 12 kW di dispersione chiedono 18,9 kW di targa. Prima la macchina proposta era troppo piccola e l'integrazione troppo alta. Vale anche per Ecobonus e Conto Termico
quando la potenza è lasciata vuota. La brina non è compresa nel fattore.

## 6. Solare termico
Accumulo mescolato, quattro passi all'ora, `η = η0 − a1·ΔT/G − a2·ΔT²/G`, 10 % perso nei tubi, 85 °C al massimo, perdite dell'accumulo `0,16·√litri` W/K.

## 7. Incentivi
`REGOLE` in `incentivi_calcolo.js`, con fonte e data. **Quando cambia una norma si cambia lì.**
- **Ecobonus**: art. 360-ter del testo unico delle imposte sui redditi (L. 242/2026, art. 1, c. 19): 50 % abitazione principale, 36 % altri; 96.000 € di **spesa** per unità, 40.000 € × unità sulle parti
  comuni; dieci rate; opache oltre il 25 % della superficie disperdente. Trasmittanze e COP: DM 6/8/2020, All. E e F. Il comma 2 richiama ancora il DM 11/3/2008, il comma 7 il DM 6/8/2020: si usano i
  valori del 2020. Previsti decreti nuovi (comma 11).
- **Conto Termico**: DM 7/8/2025, All. 1 e 2. **Manca il decreto correttivo** firmato il 26/11/2026: quando esce in Gazzetta aggiornare `REGOLE.conto`, le prove e l'avviso, poi aprire la voce in `parti/testata.html`.
  Da ricontrollare allora: soglia della rata unica per i privati (non applicata), requisiti delle schermature, il 10 % per i componenti europei.

## 8. Epoca ISTAT
`GET /api/edifici/epoca` (fase 4) legge `/dati/istat2011/epoca_sezioni.sqlite`, preparato con `python -m edifici3d epoca-istat` (fase 10). Senza il file la pagina chiede l'epoca a mano.
