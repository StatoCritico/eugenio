# Fase 21 – Archivio normativo regionale

Pagina **Statistiche › Archivio normativo** (`fase5-sito/sito/normativa.html`, `normativa.js`), sperimentale. Richiesta di
Paolo dell'1/1/2027: schede per argomento, mappa colorata con la copertura, riquadretto «Legge regionale: sì / no» al passaggio
del mouse, clic con pagine regionali, norme e bollettino.

## File

| File | Contenuto |
|---|---|
| `coperture.toml` | **da correggere a mano**: per ogni argomento e per 21 enti la copertura, gli atti e le note |
| `atti_aggiunti.toml` | atti che non stanno in AURA (chiavi `x-…`) |
| `pagine_regionali.toml` | pagine dei siti regionali dedicate a un argomento |
| `atti_aura.json` | estratto dell'archivio di AURA con i soli atti citati; lo scrive `--estrai` |
| `verifiche.toml` | esito della verifica atto per atto (02/01/2027) e correzioni: vale sopra gli altri due file di atti |
| `portali.toml` | correzioni ai portali degli enti |
| `costruisci.py` | costruisce `fase5-sito/sito/dati/normativa/archivio.json` |

```bash
python costruisci.py                      # dopo ogni correzione
python costruisci.py --estrai <clone AURA> # quando si cita un atto nuovo di AURA o AURA si aggiorna (serve PyYAML)
python costruisci.py --controlla
```

Il file costruito sta nel repository: sul server non c'è niente da fare oltre all'aggiornamento del sito.

## Regole

- **Argomenti** (10): efficienza energetica degli edifici, APE, impianti termici e catasto, emissioni in atmosfera,
  autorizzazioni, aree idonee e non idonee, zone di accelerazione; in più comunità energetiche, piano energetico e
  inquinamento luminoso, proposti da Claude.
- **Copertura**: T totale, P parziale, N nessuna norma trovata, V da verificare. Il significato di T e P cambia con
  l'argomento (campi `totale` e `parziale`). È una classificazione di EuGEnio, fatta su estremi, titoli e descrizioni degli
  atti: i testi non sono stati riletti uno per uno.
- **Legge regionale sì/no**: ricavata dagli atti. Le proposte di legge non contano.
- **Trento e Bolzano** sono separate, con i confini delle province di `dati/mappa/04.json`.
- **Verifica del 02/01/2027** (agenti, 21 enti): 365 atti di partenza, 173 confermati, 100 corretti, 92 non controllabili perché il
  sito non rispondeva (GSE in manutenzione; Regione Umbria, Regione Toscana, Molise e altri chiusi fuori dall'Italia). 156 testi aperti;
  per gli altri fa fede il risultato di ricerca sul sito ufficiale. 94 atti aggiunti. `letto` in `verifiche.toml` dice quali.
- **Casi limite, scelta prudente**: un solo articolo sulle autorizzazioni = parziale; catasto degli impianti previsto ma non in
  funzione = parziale; norme sulla luce dentro una legge più ampia = parziale.

## Licenza

Gli atti vengono da [AURA](https://github.com/StatoCritico/AURA), versione modificata di **«atti-pa – Francesco Bertozzi»**
(AGPL-3.0 con termini aggiuntivi): l'attribuzione va conservata qui, in `atti_aura.json` e nel piè della pagina.
