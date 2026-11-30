# Fase 18 – Valutazione vincoli per fotovoltaico a terra (30/11/2026, sperimentale)

Contratto tra gli agenti: [`CONTRATTO.md`](CONTRATTO.md) (dove sta cosa, formato degli archivi, registro, esiti, rotte).

## Scopo

Pagina **Fotovoltaico › Valutazione vincoli per fotovoltaico a terra** (`fase5-sito/sito/fv-vincoli.html`): l'utente indica
un terreno con i **dati catastali** (comune, sezione, foglio, particella; più particelle insieme) o lo sceglie sulla mappa,
scrive una **potenza di riferimento** e ottiene un primo controllo dei vincoli per un impianto FV a terra o agrivoltaico:
esiti per gruppo (ambiente, paesaggio, beni culturali, rischi, suolo), **aree idonee** (in evidenza con la casella **CER**,
che vale solo sotto 1 MWp, insieme all'area convenzionale del GSE letta dal browser), **superficie utilizzabile** e
**potenza installabile**, producibilità, impianti FV già realizzati nel raggio del cumulo (30 km di predefinito), cabina
primaria più vicina e un **giudizio sintetico** («fattibile», «fattibile con condizioni», «critico», «non fattibile») con i
motivi; poi la **relazione di fattibilità** in PDF. È un primo controllo indicativo: non sostituisce il certificato di
destinazione urbanistica, la consultazione degli strumenti di pianificazione e il parere degli enti.

## Comandi

Sull'host, con il venv della fase (`python -m venv .venv && .venv/bin/pip install -r requirements.txt`), dalla cartella
`fase18-fv-vincoli`:

```bash
python -m fv_vincoli info [--dati /srv/energia/dati/fv_vincoli]       # strati, moduli presenti, archivi pronti
python -m fv_vincoli scarica --gruppo ambiente [--dest DIR]            # scarica(dest) dei moduli del gruppo (o --modulo X)
python -m fv_vincoli costruisci [--gruppo X] [--dest DIR]              # costruisci(dest) dei moduli (tutti se senza gruppo)
python -m fv_vincoli analizza --particella H294:_:73:140 --wfs --centro 12.5657,44.0594 --potenza 900 --cer
python -m fv_vincoli analizza --geojson terreno.geojson --potenza 5000 --agrivoltaico --raggio 20
```

I moduli si agganciano **per nome** dal campo `modulo` del registro: `scarica` e `costruisci` li chiamano solo se il modulo
esiste e ha la funzione (altrimenti «modulo assente» o «funzione non presente», senza errore). Gli archivi vanno in
`/srv/energia/dati/fv_vincoli/<id>.sqlite` (proprietario 1000:1000, regola dei comandi del README generale); i file
temporanei in `/srv/lavoro/fv_vincoli_tmp`, da cancellare alla fine.

Prove: `python -m pytest tests` (pacchetto), `fase4-server/tests/test_fv_vincoli.py` (rotte e relazione),
`fase5-sito/tests/test_fv_vincoli_browser.py` (pagina in Chromium con `?prova=1`).

## Struttura

| File | Cosa fa |
|---|---|
| `fv_vincoli/__init__.py` | `registro()` (lettura e controllo di `registro.toml`), `modulo(nome)` (import solo se c'è), gruppi ed effetti ammessi, cartelle |
| `fv_vincoli/registro.toml` | registro degli strati: una tabella `[[strato]]` per strato, ognuno aggiunge i suoi **in fondo** sotto un commento col suo gruppo |
| `fv_vincoli/archivio.py` | `scrivi_archivio(percorso, info, elementi)` (WKB EPSG:4326, `make_valid`, pezzi su griglia di 0,05°, R*Tree, scrittura sicura), `cerca(percorso, bbox)`, `valuta_strato(strato, terreno, ctx)` (esito generico del § 4 con fascia e «vicino», aree e distanze in EPSG:3035), `geojson_elementi` per la mappa |
| `fv_vincoli/analisi.py` | `analizza(terreno, potenza_kwp, cer, agrivoltaico, dati)` (§ 5): esiti dei moduli (`valuta`) e generici per gli strati senza esito, `idonee.classifica`, `cumulo.radar`, `sole.producibilita` (o stima per latitudine), superficie utilizzabile (margine di 5 m, parti «esclude» tolte con la geometria), potenza installabile (1,4 ha/MWp a terra, 2,5 agrivoltaico), giudizio e motivi, fonti; `riassunto_gruppi` (semafori) |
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

## Strati ambiente e paesaggio

## Rischi, suolo e sole

## Aree idonee

## Impianti esistenti e cumulo
