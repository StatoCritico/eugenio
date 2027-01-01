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
- I collegamenti vengono da AURA (censiti il 22/12/2026) e dalle ricerche: non sono stati riaperti uno per uno.
  Molte delibere puntano alla copia sul sito del GSE, non al bollettino.

## Licenza

Gli atti vengono da [AURA](https://github.com/StatoCritico/AURA), versione modificata di **«atti-pa – Francesco Bertozzi»**
(AGPL-3.0 con termini aggiuntivi): l'attribuzione va conservata qui, in `atti_aura.json` e nel piè della pagina.
