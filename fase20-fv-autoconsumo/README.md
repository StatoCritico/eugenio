# Fase 20 – Calcolo FV in autoconsumo: motore e formule

- `CONTRATTO.md`: file, API, forma di ingressi e risultati. `FORMULE.md`: definizione unica del calcolo, con le fonti.
- `catalogo.csv`, `campi.py`: ingressi (→ `sito/dati/fv/campi.json`).
- `fv/motore.py`, `fv/calcolo.py`: gemello Python, scritto dalle formule. Nel sito: `fv_motore.js` e `fv_autoconsumo_calcolo.js`.
- `casi/`: sei casi **sintetici** con i risultati attesi (`python casi/genera.py` li riscrive); `tests/`: prove.

    python -m pytest tests        # serve Node; con pvlib anche la verifica fisica, con shapely la coerenza con la fase 18

## Perdite allineate a PVGIS
Il «14 %» sono le sole perdite di sistema. Riflessione del vetro (Martin e Ruiz), spettro (+0,9 %), poco sole (k1 e k2 di PVGIS) e temperatura si calcolano ora per ora.
Lo stesso motore serve pagine 3D, CER e autoconsumo; la fase 18, che lavora sui giorni, usa il coefficiente equivalente 0,965.

| Verifica (clima EuGEnio 2024 e 2025) | Prima | Ora |
|---|---|---|
| Bologna 30° sud 2025, kWh/kWp | 1.404 | 1.351 |
| Palermo 30° sud 2025 | 1.636 | 1.586 |
| Rimini 10° sud, 2024 e 2025 (PVGIS 2005-2023: 1.238) | 1.284 e 1.334 | 1.223 e 1.272 |

- Contro la stessa catena montata con pvlib, su 8 piani: irradianza entro lo 0,1 % a parità di soglia sul sole basso, energia da −0,6 a −1,2 % (sempre per difetto).
- Rapporto energia/irradiazione 0,777–0,780 a 30° sud; nella risposta di PVGIS usata nelle prove della fase 4 è 0,782.
- PVGIS dal vivo era fermo (23/12/2026 – 03/01/2027): **da rifare** su alcuni comuni.
- Moduli: con coefficiente ≥ −0,32 %/°C valgono i coefficienti PVGIS «crystSi2025», sotto quelli «crystSi». Un modulo recente (−0,29 e NOCT 43, predefinito
  dell'autoconsumo) rende circa il 3 % in più di quello generico delle pagine 3D e della CER (−0,37 e 45): stesso motore, modulo diverso.
- Spettro: media dei rapporti PVGIS pubblicati per siti italiani a piano fisso (Sicilia +0,58 %, Salento +0,86 e +0,89, Molise +0,87, Milano +1,04, Abruzzo +1,22).

## Limiti dichiarati
Passo di un'ora: i picchi brevi non si vedono, quindi taglio dell'inverter e autoconsumo sono un po' ottimistici. Diretta a zero con il sole sotto 5°. Sabato e festivi dei profili,
costi residenziali e batteria sono valori indicativi. Gli anni dopo il primo scalano le energie dell'anno 1, senza rifare le ore. Tariffa premio costante anche se il prezzo zonale cresce.
