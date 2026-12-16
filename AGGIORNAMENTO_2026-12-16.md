# Aggiornamento del 16/12/2026 – IRIDE spenta: niente più altezze e tetti dal DSM dell'ASI

Richiesta di Paolo del 16/12 alle 10:07: «dobbiamo disattivare l'utilizzo delle altezze e di eventuali altri dati
provenienti da iride … prepara e applica immediatamente la modifica». Ramo **`claude/2026-12-16-iride-spenta`** (da
`main` = `93cb6a9`, merge della #62), release **`v2026.12.16`**, sito **`?v=20261216a`**. Indipendente dalla #63 (ancora
aperta): questa va pubblicata **prima**; la #63 la riallinea Claude dopo (versione e Novità nuove).

- **Pull request #64**: https://github.com/StatoCritico/eugenio/pull/64
- **Release** (collegamento compilato): https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.16&target=main&title=v2026.12.16%20%E2%80%93%20Modelli%203D%3A%20niente%20pi%C3%B9%20dati%20IRIDE&body=%23%23%20Modelli%203D%3A%20niente%20pi%C3%B9%20dati%20IRIDE%0A%0A%23%23%23%20Migliorato%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20le%20altezze%20degli%20edifici%20e%20le%20forme%20dei%20tetti%20non%20vengono%20pi%C3%B9%20dal%20modello%20delle%20superfici%20IRIDE%20dell%27Agenzia%20Spaziale%20Italiana.%20Dove%20non%20c%27%C3%A8%20un%20rilievo%20LiDAR%20con%20licenza%20aperta%20l%27altezza%20torna%20a%20venire%20dal%20DB%20topografico%20regionale%2C%20da%20OpenStreetMap%20o%20dalla%20stima%20%28mediana%20degli%20edifici%20vicini%2C%20GHSL%29%2C%20sempre%20dichiarata%20nella%20scheda%20dell%27edificio%3B%20i%20tetti%20di%20quegli%20edifici%20tornano%20piani.%0A%0ASito%3A%20versione%20%60%3Fv%3D20261216a%60.%20Pull%20request%3A%20https%3A%2F%2Fgithub.com%2FStatoCritico%2Feugenio%2Fpull%2F64

Cosa cambia:
- Fonte `iride_hrdem` **spenta** nel registro LiDAR (`stato = "in_attesa"`): nessuna cella la usa più, nemmeno con la
  chiave nel `.env`.
- Dal momento dell'installazione il server **non serve più** altezze, quote e forme dei tetti IRIDE già scritte nei
  GeoPackage (le ignora in lettura), anche prima della pulizia del passo 4.
- La pulizia del passo 4 le cancella davvero (altezze **e** forme dei tetti) e rimette in coda le celle toccate, che si
  rifanno con PST, Trento o Bolzano dove ci sono; altrove l'altezza torna da DB regionale, OSM, vicini o GHSL.
- Sitografia senza la voce IRIDE; voce di Novità; file per gli agenti. Le altre fonti non cambiano.

## 1. [browser] Merge
Apri https://github.com/StatoCritico/eugenio/pull/64 → **Merge pull request** → **Confirm merge**.

## 2. [browser] Release
Apri il collegamento compilato qui sopra → **Publish release** (`v2026.12.16`).

## 3. [server] Installazione
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi: `Sito aggiornato a ?v=20261216a` e `Release v2026.12.16 installata`. Da qui in poi IRIDE non si vede più.

## 4. [server] Pulizia dei dati IRIDE nei GeoPackage
Toglie altezze e forme dei tetti IRIDE da tutte le province e rimette in coda le celle (può durare qualche minuto):
```bash
cd ~/energia/fase4-server && docker compose exec -T api python -c "
from pathlib import Path
from edifici3d import dbsn as DB
tot = [0, 0, 0]
for f in sorted(Path('/dati/dbsn').glob('*.gpkg')):
    if DB.SIGLA.match(f.stem):
        e = DB.togli_fonte(f, 'iride_hrdem'); tot[0] += e['sagome']; tot[1] += e['tetti']; tot[2] += e['celle']
        if e['sagome'] or e['tetti'] or e['celle']: print(f.stem, e)
print('sagome', tot[0], 'tetti', tot[1], 'celle', tot[2])
"
```
Cosa aspettarsi: una riga per ogni provincia toccata (almeno **PD** e **BO**) e l'ultima con i totali. Mandami l'ultima riga.

## 5. [server] Controllo: nessun dato IRIDE rimasto
```bash
cd ~/energia/fase4-server && docker compose exec -T api python -c "
import sqlite3
from pathlib import Path
n = [0, 0]
for f in sorted(Path('/dati/dbsn').glob('*.gpkg')):
    c = sqlite3.connect(f'file:{f}?mode=ro', uri=True)
    try:
        n[0] += c.execute(\"SELECT count(*) FROM edifici WHERE fonte_lidar = 'iride_hrdem'\").fetchone()[0]
        n[1] += c.execute(\"SELECT count(*) FROM edifici WHERE tetto LIKE '%iride_hrdem%'\").fetchone()[0]
    except sqlite3.OperationalError:
        pass
    c.close()
print('altezze IRIDE', n[0], 'tetti IRIDE', n[1])
"
```
Cosa aspettarsi: `altezze IRIDE 0 tetti IRIDE 0`.

## 6. [server] Chiave IRIDE tolta dal `.env`
La fonte è già spenta; togliere la chiave evita che resti in giro. Apri il file:
```bash
nano ~/energia/fase4-server/.env
```
Nella riga `IRIDE_API_KEY=…` cancella tutto quello che c'è dopo `=` (resta `IRIDE_API_KEY=`), poi **Ctrl+O**, **Invio**,
**Ctrl+X**. Poi:
```bash
chmod 600 ~/energia/fase4-server/.env && cd ~/energia/fase4-server && docker compose up -d api worker
```
Cosa aspettarsi: `Container … api Started` e `Container … worker Started` (o `Running`).

## 7. [browser] Modelli 3D a Padova (finestra anonima nuova)
https://eugenio.statocritico.it/modelli3d.html, **Padova** centro, zoom 17, clic su un edificio: nella scheda la fonte
dell'altezza non deve mai essere «DSM IRIDE dell'ASI» (al suo posto PST, OSM, vicini o GHSL). In
https://eugenio.statocritico.it/sitografia.html non c'è più la voce IRIDE.

## 8. [PC] Copia locale allineata
La allineo io dall'app desktop quando mi dici che hai finito (indietro di #61, #62 e di questa), con `RIEPILOGO.md` e
`DA_FARE.md` del Project.
