# Fase 20 – Calcolo FV in autoconsumo: motore e formule

- `CONTRATTO.md`: file, API, forma di ingressi e risultati. `FORMULE.md`: definizione unica del calcolo, con le fonti.
- `catalogo.csv`, `campi.py`: ingressi (→ `sito/dati/fv/campi.json`).
- `fv/motore.py`, `fv/calcolo.py`: gemello Python, scritto dalle formule. Nel sito: `fv_motore.js` e `fv_autoconsumo_calcolo.js`.
- `casi/`: sei casi **sintetici** con i risultati attesi (`python casi/genera.py` li riscrive); `tests/`: prove.

    python -m pytest tests        # serve Node; con pvlib anche la verifica fisica, con shapely la coerenza con la fase 18

## Perdite allineate a PVGIS
Il «14 %» sono le sole perdite di sistema. Riflessione del vetro (Martin e Ruiz), spettro (+0,9 %), poco sole (k1 e k2 di PVGIS) e temperatura si calcolano ora per ora.
Lo stesso motore serve pagine 3D, CER e autoconsumo; la fase 18, che lavora sui giorni, usa il coefficiente equivalente 0,98 (0,965 con i moduli di prima).

| Verifica (clima EuGEnio 2024 e 2025) | Prima | Ora |
|---|---|---|
| Bologna 30° sud 2025, kWh/kWp | 1.404 | 1.351 |
| Palermo 30° sud 2025 | 1.636 | 1.586 |
| Rimini 10° sud, 2024 e 2025 (PVGIS 2005-2023: 1.238) | 1.284 e 1.334 | 1.223 e 1.272 |

- Contro la stessa catena montata con pvlib, su 8 piani: irradianza entro lo 0,1 % a parità di soglia sul sole basso, energia da −0,6 a −1,2 % (sempre per difetto).
- Rapporto energia/irradiazione 0,777–0,780 a 30° sud; nella risposta di PVGIS usata nelle prove della fase 4 è 0,782.
- PVGIS dal vivo era fermo (23/12/2026 – 03/01/2027): **da rifare** su alcuni comuni.
- Moduli: con coefficiente ≥ −0,32 %/°C valgono i coefficienti PVGIS «crystSi2025», sotto quelli «crystSi». Dal 30/12/2026 tutto il sito parte dal
  **modulo medio di oggi** (TOPCon: −0,29 %/°C, NOCT 43, 450 W, 1.762 × 1.134 mm): rende circa il 3 % in più di quello generico di prima (−0,37 e 45). La tabella qui sopra è con quello di prima.
- Spettro: media dei rapporti PVGIS pubblicati per siti italiani a piano fisso (Sicilia +0,58 %, Salento +0,86 e +0,89, Molise +0,87, Milano +1,04, Abruzzo +1,22).

## Scelte del 30/12/2026
- **Consumi**: con «automatico» la curva se c'è, altrimenti le bollette divise nelle ore con il profilo del tipo di edificio, altrimenti il consumo annuo. Gli zeri della curva sono zeri veri.
- **Tasso di sconto** reale di partenza 6 %.
- **Inverter**: a mano oppure «ottimizzata», cioè il rapporto con il VAN più alto tra quelli del gruppo 10 (calcolo senza batteria).
- **Indicatori** in più: TIR modificato (MIRR), indice di profitto, benefici/costi, rendita annua equivalente, ROI, TIR prima del debito, LLCR (`FORMULE.md`, E6).

## Quarti d'ora (30/12/2026)
Inverter, autoconsumo diretto, immissione, limiti e picchi si calcolano a quarti d'ora in pagina, Python ed Excel (`FORMULE.md`, A7 e C); batteria, scaldacqua e prezzi restano a ore.
Il sole è orario: dentro l'ora si ricostruiscono quattro quarti con la stessa media, dalla pendenza delle ore vicine e dalla variabilità tipica delle nuvole. I due coefficienti vengono
da un mese di misure al minuto della stazione BSRN di Payerne (Svizzera, giugno 2016; file di prova di pvlib, non copiato qui). Energia tagliata dall'inverter, moduli −0,29/43 a 30° sud:

| Moduli / inverter | vero, 1 minuto | vero, 15 minuti | calcolo a ore | calcolo di oggi |
|---|---|---|---|---|
| 1,2 | 0,76 % | 0,22 % | 0,01 % | 0,4 % |
| 1,3 | 2,24 % | 1,34 % | 0,82 % | 1,5 % |
| 1,4 | 4,32 % | 3,17 % | 2,36 % | 3,3 % |
| 1,5 | 6,59 % | 5,26 % | 4,38 % | 5,3 % |

Limiti del confronto: un solo mese e una sola stazione, la stessa usata per ricavare i coefficienti; con ore già medie su celle di alcuni chilometri (ERA5, ICON) la variabilità può essere sottostimata.
La curva quartoraria dei consumi (portale e-distribuzione) dà la forma dentro l'ora; senza, il consumo dell'ora è costante.

## Limiti dichiarati
Gli sbalzi sotto il quarto d'ora non si vedono: l'inverter vero taglia ancora un po' di più. Diretta a zero con il sole sotto 5°. Sabato e festivi dei profili,
costi residenziali e batteria sono valori indicativi. Gli anni dopo il primo scalano le energie dell'anno 1, senza rifare le ore. Tariffa premio costante anche se il prezzo zonale cresce.
