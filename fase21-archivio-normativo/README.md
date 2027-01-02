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

Il file costruito sta nel repository. Gli aggiornamenti automatici li scrive invece il worker (sotto).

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

## Aggiornamenti automatici (02/01/2027, richiesta di Paolo)

Il worker (`python -m servizio.worker normativa`; lunedì e giovedì dalle 7, e subito se manca l'elenco) cerca atti nuovi e li
pubblica da solo nella pagina, senza rilascio. Codice in `normativa/sorveglia.py`, lavoro in
`fase4-server/servizio/normativa_novita.py`.

- **Fonti** (189): feed della Gazzetta Ufficiale, serie Regioni (tutte le Regioni, con mesi di ritardo), feed del BURERT, pagine
  regionali, bollettini e banche dati delle leggi di `archivio.json`. Dal workspace di Claude il 02/01/2027 se ne leggevano 121: le
  altre non rispondono fuori dall'Italia o chiedono una verifica anti-robot (Marche), che **non si aggira**. Dal server: da misurare.
- **Un atto si pubblica se** ha tipo, numero e data (o anno), la data è al più 120 giorni prima della verifica dell'archivio
  (400 per la Gazzetta), non è già in archivio, cita parole di un argomento (o sta in una pagina dedicata a un solo argomento) e
  non riguarda un singolo impianto, un bando o una persona.
- **Campi**: regione, argomento, tipo, estremi, data, oggetto, fonte, giorno in cui è stato trovato; etichetta «non ancora controllato».
- **La copertura non cambia da sola**: è una valutazione. Email a Paolo con gli atti trovati; quando un atto entra in
  `coperture.toml` sparisce dagli aggiornamenti.
- **Togliere un errore**: `docker compose exec worker python -m servizio.worker normativa-nascondi <chiave>` (la chiave è nell'email).
- **File sul server**: `/srv/energia/dati/normativa/stato.json` e `/srv/energia/sito/dati/normativa_novita/indice.json`, mai nel repository.
- **Limiti**: pagine costruite dal browser (JavaScript) e PDF non si leggono; i bollettini regionali senza feed per atto si coprono
  solo con le pagine tematiche e, in ritardo, con la Gazzetta.
- Variabili: `NORMATIVA_ATTIVA`, `NORMATIVA_GIORNI` (0,3), `NORMATIVA_ORA` (7), `NORMATIVA_DATI`, `NORMATIVA_SITO`.
- Prove: `python -m pytest tests` (campioni veri dei feed), `fase4-server/tests/test_normativa_novita.py`.

## Licenza

Gli atti vengono da [AURA](https://github.com/StatoCritico/AURA), versione modificata di **«atti-pa – Francesco Bertozzi»**
(AGPL-3.0 con termini aggiuntivi): l'attribuzione va conservata qui, in `atti_aura.json` e nel piè della pagina.
