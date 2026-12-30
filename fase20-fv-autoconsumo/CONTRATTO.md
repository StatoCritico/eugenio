# Fase 20 – «Calcolo FV in autoconsumo»: contratto tra pagina, motore ed Excel

Una sola fonte per ogni cosa: gli **ingressi** stanno in `catalogo.csv` (→ `sito/dati/fv/campi.json`, con la cella del foglio
`Dati`), le **formule** in `FORMULE.md`, i **casi di riferimento** in `casi/`.

## File e proprietà
| Pezzo | File |
|---|---|
| Ingressi | `catalogo.csv`, `campi.py`, `../fase5-sito/sito/dati/fv/campi.json` |
| Motore FV comune a tutte le pagine | `../fase5-sito/sito/fv_motore.js` (`window.EUGENIO_FV`, anche `module.exports`), senza DOM |
| Bilancio, batteria, economia, avvisi | `../fase5-sito/sito/fv_autoconsumo_calcolo.js` (`window.EUGENIO_AUTOCONSUMO`, anche `module.exports`), senza DOM |
| Gemello Python e casi | `fv/`, `casi/`, `tests/` |
| Lettori delle curve nel browser | `../fase5-sito/sito/curve_locali.js` (`window.EUGENIO_CURVE`) |
| Modello Excel | `foglio/` (generatore), `../fase5-sito/sito/strumenti/FV_autoconsumo.xlsx` |
| Compilatore dell'Excel nel browser | `../fase5-sito/sito/xlsx_compila.js` (`window.EUGENIO_XLSX`) |
| Pagina | `../fase5-sito/sito/fv-autoconsumo.html`, `fv_autoconsumo.js`, `schede.js` |

## Regole
- Azimut: 0 = sud, −90 = est, 90 = ovest, ovunque in questa fase. `edifici_calcoli.js` usa 180 = sud: si converte in un punto solo.
- Calendario: 8.760 ore **civili** italiane, ora d'inizio, anno non bisestile. L'ora mancante di marzo vale 0, la doppia di ottobre si somma.
- Vuoto = `null`, mai zero. Percentuali come numeri 0–100, come nel catalogo; prezzi e unità come nel catalogo.
- La curva di carico e i consumi non lasciano mai il browser: né richieste, né collegamento.
- Nessun prezzo di borsa precompilato. Nessun dato CTI. Nessun consumo reale nei casi: solo dati sintetici.
- Niente numeri casuali né funzioni volatili nell'Excel.

## Ingressi
`{ valori: { <id>: valore | matrice righe×colonne }, serie: { curva_consumi, irradianza, irradianza_diffusa, temperatura, curva_membri } }`
con gli `id` di `campi.json`; chi manca vale il predefinito. Le serie sono vettori di 8.760 numeri o `null`.

## API JavaScript
- `EUGENIO_FV.produzione({ lat, lon, quota, anno, meteo:{ghi,dhi,t}, campi:[{kwp,inclinazione,azimut,ombre}], impianto })`
  → `{ ac:[8760], dc:[8760], piano:[8760], tagliata:[8760], perCampo:[…] }` in ore civili, kWh.
- `EUGENIO_AUTOCONSUMO.calcola(ingressi)` → risultati (sotto). `.confronti(ingressi)` → taglie, capacità, DC/AC, sensibilità (più lento).
- `EUGENIO_CURVE.leggi(file)` → `{ anno, passoMinuti, ore:[8760], copertura, avvisi }`, tutto nel browser (CSV, xlsx, ods).
- `EUGENIO_XLSX.compila(fflate, bufferModello, campi, ingressi, risultati)` → `Uint8Array`.

## Risultati
```json
{"ore":{"produzione":[],"consumo":[],"autoconsumo":[],"da_batteria":[],"in_batteria":[],"immissione":[],"prelievo":[],"soc":[],"tagliata":[],"origine_consumo":[]},
 "mesi":[{"mese":1,"produzione":0,"consumo":0,"autoconsumo":0,"da_batteria":0,"immissione":0,"prelievo":0,"tagliata":0,"irradiazione_piano":0}],
 "fasce":{"consumo":[0,0,0],"autoconsumo":[0,0,0],"immissione":[0,0,0],"prelievo":[0,0,0]},
 "anno":{"produzione":0,"resa":0,"pr":0,"consumo":0,"autoconsumo":0,"autoconsumo_pct":0,"autosufficienza_pct":0,"immissione":0,"prelievo":0,"tagliata":0,"picco_prelievo":0,"picco_immissione":0,"cicli":0},
 "giorno_tipo":{"produzione":"12×24","consumo":"12×24","autoconsumo":"12×24"},
 "taglie":[],"capacita":[],"dc_ac":[],"sensibilita":[],
 "economia":{"investimento":0,"risparmio_1":0,"ricavi_1":0,"costi_1":0,"flussi":[],"cumulato":[],"van":0,"tir":null,"pbt":null,"pbt_attualizzato":null,"lcoe":0,"voci":[]},
 "ambiente":{"co2_evitata":0,"tep":0,"ep_nren":0},
 "obbligo":{"potenza_minima":null,"rispettato":null},
 "avvisi":[{"codice":"","livello":"errore|avviso|nota","campo":"","testo":""}]}
```
Se mancano consumi o prezzo di prelievo, `economia` è `null` e gli avvisi dicono quale dato serve.
`dove` arrotondare: mai nel calcolo, solo a video.

## Uguaglianza pagina ed Excel
JS = Python = Excel ricalcolato con LibreOffice sui casi di `casi/`: scarto relativo sotto 1e-6 sui totali mensili e annui, sotto 1e-4 su VAN e TIR.
Nel file scaricato una sezione «Controllo» scrive i risultati della pagina accanto a quelli del foglio, con lo scarto.

## Passaggio tra pagine
`sessionStorage["eugenio-fv-aree"]` = `{versione:1, origine, comune:{istat,nome}, lat, lon, aree:[{id,kwp,inclinazione,azimut,ombre,ombre_mensili:[12]}]}`.
Nei collegamenti: `istat, lat, lon, kwp, incl, az, perdite, da`. Mai indirizzi, POD, consumi o file.
