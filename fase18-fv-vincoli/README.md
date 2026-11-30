# Fase 18 – Valutazione vincoli per fotovoltaico a terra (30/11/2026, sperimentale)

Contratto tra gli agenti: [`CONTRATTO.md`](CONTRATTO.md) (dove sta cosa, formato degli archivi, registro, esiti, rotte).

## Scopo

Pagina **Fotovoltaico › Valutazione vincoli per fotovoltaico a terra** (`fase5-sito/sito/fv-vincoli.html`): l'utente indica
un terreno con i **dati catastali** (comune, sezione, foglio, particella; più particelle insieme) o lo sceglie sulla mappa,
scrive una **potenza di riferimento** e ottiene un primo controllo dei vincoli per un impianto FV a terra o agrivoltaico:
esiti in **tre blocchi come le tre domande** del webinar dell'ing. Amore («Si può fare?», «Dove sono i vincoli?», «Cosa
c'è intorno?»), **aree idonee** (in evidenza con la casella **CER**, che vale solo sotto 1 MWp, insieme all'area convenzionale
del GSE letta dal browser), **area utile** in due letture e due scenari con la tabella **per particella**, potenza
installabile, producibilità, impianti FV già realizzati **per le fasce in km scelte dall'utente**, cabina primaria più vicina
e un **giudizio sintetico** («fattibile», «fattibile con condizioni», «da verificare», «critico», «non fattibile») con i
motivi; poi la **relazione di fattibilità** in PDF e i file (numeri in CSV, area utile in GeoJSON). È un primo controllo
indicativo: non sostituisce il certificato di destinazione urbanistica, la consultazione degli strumenti di pianificazione e
il parere degli enti; le verifiche che **non** fa (CDU, usi civici, linee MT/BT, gasdotti, acquedotti) sono sempre elencate.

## Decisioni di Paolo applicate (30/11/2026, 20:00–21:38)

| | Decisione | Dove |
|---|---|---|
| V1 | l'utente sceglie la lettura «norma» o «prudente», **predefinita «prudente»**; area utile, giudizio e PDF seguono la lettura scelta (il PDF la dice). Prudente = `letture`/`effetto_prudente` degli esiti e `_geom_prudente` quando c'è (pendenza dal 15 %), altrimenti `_geom` | `analisi.effetto_letto`, `_parte`, `esiti_letti` |
| V2 | parte esclusa come **unico retino cumulativo** (unione delle parti escluse, senza distinguere gli strati) in mappa e PDF; `/strati` rispetta `mostrabile` del registro **e** dell'archivio; chiavi private `_…` mai fuori (`senza_private`, a ogni livello) | `analisi._scenario`, `servizio/fv_vincoli.py` |
| V3 | mappa del PDF con soli strati aperti + retino; area utile in GeoJSON solo se i vincoli che la tagliano sono tutti aperti | `geometria_riservata`, pagina |
| V4 | classi «idonea», «idonea_da_confermare», «da_verificare», «non_idonea», «ordinaria» con testi e colori distinti (pagina e PDF); «idonea da confermare» ed eccezione agricola da confermare sono **condizioni**, mai un via libera | `analisi.giudizio`, `stile.css`, `fv_vincoli_relazione.cartellini` |
| V5–V8 | Natura 2000 e parchi escludono («non idonea»), PAI come nel registro di B, incendi escludono sempre, siti potenzialmente inquinati «da_verificare»: nei registri e nei moduli di A, B e C; qui si leggono gli esiti |  |
| V6 | numeri del cumulo sommati con la nota «include dati TZ-SAM, CC BY-NC 4.0»; strato TZ-SAM accendibile con attribuzione e modifiche ai dati; CSV CC BY o CC BY-NC dichiarata | `intorno.py`, pagina, PDF |
| V7 | pezzo minimo utile predefinito = **20 % della superficie necessaria** per la potenza (1,4 ha/MWp a terra, 2,5 agrivoltaico), **almeno 2.000 m²**, senza tetto; margine 5 m; modificabili | `analisi.pezzo_minimo`, `REGOLA_PEZZO` |
| cumulo | niente radar: fasce in km dell'utente (1, 3, 5, 10, 20; al più 8 e 50 km), impianti come strati accendibili (OSM e TZ-SAM distinti), numeri per fascia (numero, ettari, MWp) e **distanza dalla cabina primaria più vicina** | `intorno.cumulo_fasce` (adattatore per `cumulo.cumulo` di D), `impianti_mappa` |
| 21:38 | **SIN idonei** (casella, predefinita sì → `ctx["sin_idonei"]`) e **soglie di pendenza** delle due letture (20 % e 15 %) modificabili: in ctx `soglia_pendenza_norma_pct` e `soglia_pendenza_prudente_pct`; `soglia_pendenza_pct` (che B applica a tutte e due le geometrie) solo se l'utente cambia la soglia della lettura scelta | `analisi.analizza`, pagina, PDF |

## Comandi

Sull'host, con il venv della fase (`python -m venv .venv && .venv/bin/pip install -r requirements.txt`), dalla cartella
`fase18-fv-vincoli`:

```bash
python -m fv_vincoli info [--dati /srv/energia/dati/fv_vincoli]       # strati, moduli presenti, archivi pronti
python -m fv_vincoli scarica --gruppo ambiente [--dest DIR]            # scarica(dest) dei moduli del gruppo (o --modulo X)
python -m fv_vincoli costruisci [--gruppo X] [--dest DIR]              # costruisci(dest) dei moduli (tutti se senza gruppo)
python -m fv_vincoli analizza --particella H294:_:73:140 --wfs --centro 12.5657,44.0594 --potenza 900 --cer
python -m fv_vincoli analizza --geojson terreno.geojson --potenza 5000 --agrivoltaico --fasce 1,5,20 --lettura norma
python -m fv_vincoli scarica --gruppo infrastrutture                   # strati OSM dell'agente C (modulo strati_infrastrutture)
```

I moduli si agganciano **per nome** dal campo `modulo` del registro: `scarica` e `costruisci` li chiamano solo se il modulo
esiste e ha la funzione (altrimenti «modulo assente» o «funzione non presente», senza errore). Gli archivi vanno in
`/srv/energia/dati/fv_vincoli/<id>.sqlite` (proprietario 1000:1000, regola dei comandi del README generale); i file
temporanei in `/srv/lavoro/fv_vincoli_tmp`, da cancellare alla fine.

Prove: `python -m pytest tests` (pacchetto), `fase4-server/tests/test_fv_vincoli.py` (rotte e relazione),
`fase5-sito/tests/test_fv_vincoli_browser.py` (pagina in Chromium con `?prova=1`). Tutte **senza rete**: nelle prove del
pacchetto una fixture spegne i moduli degli altri agenti (`sole.py` chiamerebbe PVGIS), chi ne vuole uno lo mette finto.

## Struttura

| File | Cosa fa |
|---|---|
| `fv_vincoli/__init__.py` | `registro()` (lettura e controllo di `registro.toml`), `modulo(nome)` (import solo se c'è), gruppi ed effetti ammessi, cartelle |
| `fv_vincoli/registro.toml` | registro degli strati: una tabella `[[strato]]` per strato, ognuno aggiunge i suoi **in fondo** sotto un commento col suo gruppo |
| `fv_vincoli/archivio.py` | `scrivi_archivio(percorso, info, elementi)` (WKB EPSG:4326, `make_valid`, pezzi su griglia di 0,05°, R*Tree, scrittura sicura), `cerca(percorso, bbox)`, `valuta_strato(strato, terreno, ctx)` (esito generico del § 4 con fascia e «vicino», aree e distanze in EPSG:3035), `geojson_elementi` per la mappa |
| `fv_vincoli/analisi.py` | `analizza(terreno, potenza_kwp, cer, agrivoltaico, dati, …)` (§ 5): esiti dei moduli (`valuta`) e generici per gli strati senza esito, `idonee.classifica` (con `comune_istat`, `regione`, `sin_idonei` nel ctx), cumulo per fasce, `sole.producibilita` (o stima per latitudine), area utile in due letture × due scenari (margine, parti «esclude» con le fasce, zona agricola nello scenario a terra se vietata, pezzi minimi), tabella per particella, potenza installabile, giudizi nelle due letture, fonti; `riassunto_gruppi` (semafori); `senza_private` |
| `fv_vincoli/intorno.py` | «Cosa c'è intorno?»: `cumulo_fasce` (usa `cumulo.cumulo` dell'agente D con l'adattatore `da_cumulo_d`; ripiego interno sugli archivi `impianti_fv_osm` e `impianti_fv_tzsam`), `impianti_mappa` (strato accendibile: `cumulo.strato_mappa` di D o lettura diretta), `fasce_valide` |
| `fv_vincoli/particelle.py` | particelle dal WFS INSPIRE dell'Agenzia delle Entrate (CC BY 4.0): dai dati catastali (fogli a spirale attorno al punto del comune, poi celle del foglio) e dal punto; senza rete propria (riceve la funzione che chiama il WFS) |
| `fv_vincoli/__main__.py` | riga di comando |
| `tests/` | prove del pacchetto; `tests/campioni/` per gli esempi sintetici degli altri agenti |

Il WFS catastale risponde **solo per riquadro** (filtri sugli attributi e ricerca per identificativo danno errore, prove del
30/11/2026) e con un riquadro troppo grande risponde **vuoto senza errore** (particelle oltre ~0,0002 gradi², fogli oltre
~0,005): per questo la ricerca dai dati catastali passa dai fogli (riquadri di 0,05 × 0,07 gradi, al più due giri attorno al
punto del comune) e poi dalle celle del foglio (0,008 × 0,012 gradi, dal centro verso fuori). Una particella di Rimini in
città: 3–4 chiamate, 10–20 secondi; dopo resta in copia in memoria (24 ore).

## Server

- Rotte in `fase4-server/servizio/fv_vincoli.py` (§ 8), relazione PDF in `fase4-server/servizio/fv_vincoli_relazione.py`;
  limite per IP `fv_vincoli` (300 all'ora; particella e strati 1, analisi 5, relazione 10).
- Il Dockerfile dell'api copia il pacchetto in `/app/fv_vincoli`; l'api legge gli archivi da `DATI/fv_vincoli`
  (`CARTELLA_FV_VINCOLI` per cambiarla) con sqlite3 + shapely + pyproj.
- Particella: prima il parquet delle particelle della fase 7 (`immobili_pa_<anno>_particelle.parquet` nella cartella degli
  immobili delle PA: solo particelle con beni pubblici), poi il WFS dal vivo con i tetti della ricerca di un luogo
  (`CATASTO_WFS_TETTO_ORA`, al più 4 chiamate insieme).
- Rete: cabine primarie più vicine dalla tabella di raccordo (`RETE_RACCORDO`), area del GSE **solo come codice**,
  saturazione di e-distribuzione se c'è.
- Mappa della relazione: tessere AGEA 2022-2024 (CC BY 4.0) dalla copia del proxy delle ortofoto o dalla fonte, con il
  contorno del terreno e la superficie utilizzabile; se non arrivano entro 25 s, uno schema senza ortofoto.
- `aggiorna_da_github.sh` copia anche `fase18-fv-vincoli`.

## Note per l'unione dei rami (30/11/2026)

- Il ramo B (`claude/fv18-b-rischi`) contiene **copie vecchie** (commit d36efd2) di `fv_vincoli/__init__.py`, `analisi.py` e
  `archivio.py`: nell'unione valgono quelle di questo ramo (E).
- `registro.toml`: ogni agente ha aggiunto i suoi strati in fondo; l'unione è la concatenazione dei blocchi (provata il
  30/11: 46 strati di A, B e C, id unici, `registro()` li legge).
- Prova d'integrazione del 30/11 sera (copia temporanea con i moduli di A 223d66f, B d0c5cce, C f0f0d7e, D f7f22a3, senza
  archivi): `analizza` gira con tutti i moduli (46 esiti «non_disponibile», classe di C «da_verificare», PVGIS di B,
  nessuna chiave `_…` nella risposta); `cumulo_fasce` e `impianti_mappa` con `cumulo.cumulo`/`strato_mappa` di D su archivi
  sintetici danno fasce, nota NC, cabina e modifiche TZ-SAM.

## Strati ambiente e paesaggio

## Rischi, suolo e sole

## Aree idonee

## Impianti esistenti e cumulo
