# Aggiornamento del 10/12/2026 c – Modelli 3D: tetti dal rilievo, piani, finestre ipotetiche e orologio

Richieste e decisioni di Paolo del 10/12/2026 (20:26–21:36). Ramo **`claude/2026-12-10-modelli3d-tetti-orologio`** (da
`main` = `46f5bc0`, merge della #58), release **`v2026.12.10l`**, sito **`?v=20261210i`**. Voce di Novità, README delle fasi
4, 5, 7 e 10 e file per gli agenti fatti.

- **Pull request #59**: https://github.com/StatoCritico/eugenio/pull/59 (aperta il 10/12 alle 22:17, via di Paolo delle 22:16)
- **Release** (collegamento compilato, da usare dopo il merge):
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.10l&target=main&title=v2026.12.10l%20%E2%80%93%20Modelli%203D%3A%20tetti%20veri%2C%20finestre%20ipotetiche%20e%20orologio%20del%20sole&body=%23%23%20Modelli%203D%3A%20tetti%20veri%2C%20finestre%20ipotetiche%20e%20orologio%20del%20sole%0A%0A%23%23%23%20Nuovo%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20orologio%20sopra%20la%20mappa.%20Scegli%20il%20giorno%20%28con%20solstizi%20ed%20equinozi%20a%20un%20clic%29%20e%20trascina%20le%20lancette%3A%20ombre%20e%20luce%20seguono%20il%20sole%3B%20dopo%20il%20tramonto%20le%20finestre%20si%20accendono.%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20da%20vicino%20gli%20edifici%20hanno%20finestre%20ipotetiche%2C%20disegnate%20dal%20numero%20dei%20piani%20e%20dal%20minimo%20di%20legge%20di%201%2F8%20della%20superficie%20in%20pianta%20%28al%20piano%20terra%20alcune%20arrivano%20fino%20a%20terra%29.%20Non%20sono%20rilevate%3A%20si%20spengono%20con%20la%20casella%20%C2%ABFinestre%20%28stima%29%C2%BB.%20Niente%20finestre%20su%20capannoni%2C%20chiese%20e%20monumenti.%0A%0A%23%23%23%20Migliorato%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20i%20tetti%20non%20partono%20pi%C3%B9%20tutti%20piani.%20Dove%20c%27%C3%A8%20un%20rilievo%20%28LiDAR%20o%20modello%20delle%20superfici%20IRIDE%29%20la%20forma%20si%20ricava%20dal%20rilievo%3A%20una%20falda%20%28anche%20appoggiata%20a%20un%20edificio%20pi%C3%B9%20alto%2C%20come%20le%20verande%29%2C%20capanna%2C%20padiglione%2C%20piramide%2C%20case%20a%20L%2C%20T%2C%20U%20o%20a%20corte%2C%20e%20nei%20capannoni%20shed%2C%20capanne%20ripetute%20e%20volte%20a%20botte.%20Gli%20edifici%20con%20altezze%20diverse%20sono%20divisi%20in%20pezzi%2C%20ognuno%20col%20suo%20tetto.%20Se%20la%20forma%20non%20si%20riconosce%20il%20tetto%20resta%20piano%2C%20e%20negli%20edifici%20non%20residenziali%20si%20vedono%20i%20volumi%20tecnici%20sul%20tetto%20%28impianti%2C%20vani%20scala%29.%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20il%20numero%20dei%20piani%20%C3%A8%20stimato%20dall%27altezza%20di%20gronda%2C%20secondo%20l%27uso%20dell%27edificio%2C%20e%20controllato%20con%20i%20dati%20del%20Censimento%20ISTAT%202011%20della%20sezione%20di%20censimento.%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20gli%20strumenti%20per%20scegliere%20a%20mano%20i%20tetti%20a%20falde%20restano%20nelle%20pagine%20del%20gruppo%20Edifici.%0A%0ASito%3A%20versione%20%60%3Fv%3D20261210i%60.%20Procedura%3A%20%60AGGIORNAMENTO_2026-12-10c.md%60.

## 1. Cosa contiene

Decisioni che cambiano: **Modelli 3D non resta com'è** (decisione del 30/11 sulle facciate) e **i tetti non partono più
tutti piani** (09/11 c). Gli strumenti per modellare i tetti a mano («Coperture», tegola) restano **solo** nelle pagine di
Edificio; in Modelli 3D solo le stime.

1. **Tetti dal rilievo** (fase 10 `edifici3d/tetti_dsm.py`, `fonti/tetti_dsm.toml`; fase 4 rotta `/api/edifici/osm`): nella
   misura sul momento delle celle, sugli stessi raster dell'altezza (PST, Bolzano, Trento, IRIDE), per ogni sagoma DBSN:
   divisione in pezzi dove il rilievo cambia quota (20:41); falde (una falda libera o **appoggiata**, capanna, padiglione,
   **piramide**, padiglione su pianta qualsiasi, **case a L, T, U e a corte** in rettangoli: 21:03, 21:04); **capannoni**
   industriali rettangolari da 1.000 m² con **shed, capanne ripetute, volte a botte** (21:36); se non c'è un buon
   adattamento, **piano alla gronda con i volumi tecnici a scatola** (20:50), ma **non per i residenziali** (20:51). Le celle
   già misurate **tornano in coda una volta** e si rifanno tutte (carico in più una volta per cella). L'api ora ha bisogno
   di **scipy** (in `requirements.txt`): la build dura qualche minuto in più.
2. **Piani stimati** (fase 10 `piani.py`, `fonti/piani.toml`, gemello JS in `edifici_calcoli.js`; fase 7 comando
   `istat-sezioni-2011`; fase 10 comando `dbsn-piani`): piani dalla gronda e dall'interpiano per uso, controllati con il
   Censimento ISTAT 2011 per sezione (CC BY 4.0) dove la tabella è sul server (passo facoltativo, in `DA_FARE.md`). La
   rotta dà `piani` come oggetto `{n, interpiano, piano_terra, fonte, motivo}`.
3. **Vista three.js in Modelli 3D** (`vista3d.js`, three.js 0.186.1 MIT in `lib/three/`): da vicino volumi con tetti
   inclinati veri, pezzi, volumi tecnici, **finestre ipotetiche** (1/8 della superficie in pianta per piano, 40 % delle
   finestre del piano terra fino a terra, niente finestre su capannoni e monumenti), casella **«Finestre (stima)»** accesa
   in partenza; luce e ombre dal sole, **finestre accese** col sole sotto −6° (fine del crepuscolo civile).
4. **Orologio sopra la mappa** (`orologio.js`): data con frecce, «Oggi», solstizi ed equinozi; quadrante con lancette
   trascinabili (mouse e dito), ora in cifre, alba e tramonto; ombre, luce e finestre seguono l'ora. Per ora solo in Modelli
   3D; le pagine di Edificio restano come sono.

Prove (workspace): fase 10 `test_tetti_dsm.py` 14, `test_piani.py` 8, `test_dbsn.py`, `test_iride.py`,
`test_lidar_momento.py` (63 passate in tutto); fase 4 `test_edifici_dbsn.py` 24, `test_agenti.py` 5; fase 7
`test_istat_sezioni.py` 4; fase 5 nel browser: `test_vista3d_browser.py` 8, `test_orologio_browser.py`,
`test_collegamento_browser.py`, `test_mappe_browser.py`, `test_prove_0911c/0911d/1911_browser.py` (109 passate),
`test_costruisci_pagine.py`. Rilievi sintetici: **nessuna prova ancora su un rilievo vero**.

## 2. Passi

### Z1. [browser] Merge della pull request
Apri il collegamento della pull request (sopra) e premi **Merge pull request**, poi **Confirm merge**. Deve comparire
«Pull request successfully merged and closed».

### Z2. [browser] Release
Apri il collegamento compilato della release (sopra) e premi **Publish release**. Deve comparire la pagina della release
`v2026.12.10l`.

### Z3. [server] Prova dell'aggiornamento
```bash
~/energia/fase4-server/aggiorna_da_github.sh --prova
```
Cosa aspettarsi: `Release v2026.12.10l da installare (sito ?v=20261210i)` e `Prova finita: niente è stato cambiato.`

### Z4. [server] Aggiornamento
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi (la build installa scipy: qualche minuto in più): `api e worker aggiornati e funzionanti`, `Sito aggiornato
a ?v=20261210i`, `Release v2026.12.10l installata`.

### Z5. [server] Controllo del modulo dei tetti nell'api
```bash
cd ~/energia/fase4-server && docker compose exec -T api python -c "from edifici3d import tetti_dsm as T; print(T.VERSIONE, T.regole()['rmse_max'], T.regole('fotogrammetria')['rmse_max'])"
```
Cosa aspettarsi: `1 0.5 0.9`.

### Z6. [browser] Prova in Modelli 3D (finestra anonima)
1. Apri https://eugenio.statocritico.it/modelli3d.html e cerca il comune **Padova** (centro: celle già misurate col PST il
   01/12, ora tornano in coda per la forma dei tetti).
2. Avvicinati al centro (zoom 17) e premi **Genera il 3D**. La prima volta i tetti possono essere ancora piani: la nota
   sotto la mappa dice che il rilievo è in arrivo. Aspetta un minuto e premi di nuovo **Genera il 3D**.
3. Deve comparire: tetti a falde sulle case, finestre sui muri, la nota «Tetti: N con falde stimate dal rilievo, M piani
   (con volumi tecnici), …» e la casella **Finestre (stima)** accesa. Spegnendola le finestre spariscono.
4. Sopra la mappa, l'**orologio**: trascina la lancetta delle ore verso sera; le ombre si allungano, dopo il tramonto le
   finestre si accendono di giallo. Prova un solstizio con il pulsante «21 dic».
5. Nella colonna di destra **non** c'è più la sezione «Coperture»; apri `https://eugenio.statocritico.it/edificio-geometria.html`:
   lì «Coperture» c'è ancora.

Cosa fare se va male: pagina vecchia (c'è ancora «Coperture» in Modelli 3D) → Ctrl+F5; tetti sempre piani dopo qualche
minuto → sul server `cd ~/energia/fase4-server && docker compose logs --since 15m api | grep -i -E "tetti|lidar" | tail -30` e
mandami le righe; errori in console del browser (F12 → Console) → screenshot con le righe intere.

## 3. Limiti noti (in `DA_FARE.md`)

- Le forme dei tetti si misurano solo sulle sagome DBSN (dove c'è un rilievo): negli **archivi DBTR dell'Emilia-Romagna** e
  nelle 15 città resta il tetto dal colmo del DBTR (dove c'è) o piano.
- Prove solo su rilievi sintetici: da confrontare su edifici veri (Padova, Bolzano, una zona IRIDE).
- Prestazioni della vista three.js misurate solo sulla demo (pochi corpi): da guardare in un quartiere denso e su un
  telefono.

## 4. Correzione delle 22:40: tetti piani a Padova (#60, release `v2026.12.10m`)

Prova di Paolo delle 22:31 (Padova, dopo Z1–Z5): ombre e finestre funzionano, **tetti a falde no**. Causa: le celle di
Padova erano state rifatte il 10/12 per IRIDE (alle 19); una cella senza la forma dei tetti tornava in coda solo dopo
`LIDAR_PST_RIPROVA_ORE` (24 ore) dall'ultimo calcolo, come per gli errori. Ora la forma dei tetti la rimette in coda
**subito** (`fase4-server/servizio/edifici_osm.py`, `accoda_lidar`; prova in `test_edifici_dbsn.py`). Sito invariato.

- **Pull request #60**: https://github.com/StatoCritico/eugenio/pull/60
- **Release** (collegamento compilato): https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.10m&target=main&title=v2026.12.10m%20%E2%80%93%20Modelli%203D%3A%20tetti%20dal%20rilievo%20anche%20nelle%20zone%20misurate%20da%20poco&body=%23%23%20Correzione%3A%20tetti%20dal%20rilievo%20subito%20anche%20nelle%20celle%20misurate%20da%20poco%0A%0ALe%20celle%20LiDAR%20misurate%20prima%20della%20forma%20dei%20tetti%20tornano%20in%20coda%20subito%2C%20anche%20se%20calcolate%20da%20meno%20di%2024%20ore%20%28a%20Padova%2C%20celle%20rifatte%20per%20IRIDE%20il%2010%2F12%2C%20i%20tetti%20restavano%20piani%20fino%20al%20giorno%20dopo%29.%20Nessun%20cambiamento%20del%20sito%20%28resta%20%60%3Fv%3D20261210i%60%29.%20Procedura%3A%20%60AGGIORNAMENTO_2026-12-10c.md%60%2C%20%C2%A7%204.

### W1. [browser] Merge della #60
Apri https://github.com/StatoCritico/eugenio/pull/60 → **Merge pull request** → **Confirm merge**.

### W2. [browser] Release
Apri il collegamento compilato qui sopra → **Publish release** (`v2026.12.10m`).

### W3. [server] Aggiornamento
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi: `api e worker aggiornati e funzionanti` e `Release v2026.12.10m installata`.

### W4. [browser] Di nuovo Padova (finestra anonima nuova)
Come Z6: Padova centro, zoom 17, **Genera il 3D**; aspetta uno o due minuti (le celle si rifanno: PST e IRIDE di nuovo)
e premi ancora **Genera il 3D**. Devono comparire le falde.

### W5. [server] Se i tetti restano piani
```bash
cd ~/energia/fase4-server && docker compose logs --since 20m api | grep -i -E "tetti|lidar|cella" | tail -30
```
```bash
cd ~/energia/fase4-server && docker compose exec -T api python -c "
import sqlite3, glob
for f in glob.glob('/dati/dbsn/PD.gpkg'):
    c = sqlite3.connect('file:' + f + '?mode=ro', uri=True)
    print(c.execute(\"SELECT cella, stato, quando, fonti_provate, tetti FROM celle_lidar WHERE cella IN ('1186_4540','1187_4540')\").fetchall())
    print(c.execute(\"SELECT count(*), sum(tetto IS NOT NULL) FROM edifici WHERE cella IN ('1186_4540','1187_4540')\").fetchall())
"
```
Mandami le righe: la prima tabella deve avere `tetti` = `1`, la seconda un numero di edifici con il tetto vicino al totale.

## 5. Tetti leggibili dall'alto, aree idonee della Toscana e clone del PC (#61, release `v2026.12.10n`, sito `?v=20261210j`)

> **Passi da seguire: solo `AGGIORNAMENTO_2026-12-10e.md`** (file unico, 10/12 alle 23:31). Qui sotto resta la spiegazione.

Prova di Paolo delle 22:48 dopo W1–W4: le falde ci sono ma «non si leggono», soprattutto dall'alto. Correzione in
`fase5-sito/sito/vista3d.js`: **contorni** di ogni falda (colmi, displuvi, gronde) come linee scure sopra il tetto e
**chiaroscuro fisso per orientamento** (luce da nord-ovest, come le carte del rilievo), anche sull'edificio scelto. Voce di
Novità, file per gli agenti, README della fase 5. **Regola nuova** (Paolo, 22:48): a ogni release si allinea anche il clone
del PC (README generale, «Clone sul PC allineato a ogni release»); fatto da Claude alle 22:55 per la `v2026.12.10m`
(clone su `99545c1`).

**Pull request unica** (Paolo, 23:18: «fondi… prepara un'unica pull, la unisco domattina»): nella #61 è unito anche il ramo
`claude/2026-12-10-toscana-aree-idonee` (`556a815`, aree idonee della L.R. Toscana 35/2026, solo fase 18; procedura
`AGGIORNAMENTO_2026-12-10d.md`). Una sola voce di Novità con la riga «Migliorato» della Toscana, file per gli agenti
aggiornati. Dopo l'installazione servono gli archivi toscani (X3b), altrimenti gli strati toscani risultano «non
disponibili».

- **Pull request #61**: https://github.com/StatoCritico/eugenio/pull/61
- **Release** (collegamento compilato): https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.10n&target=main&title=v2026.12.10n%20%E2%80%93%20Modelli%203D%3A%20tetti%20a%20falde%20pi%C3%B9%20leggibili%3B%20aree%20idonee%20della%20Toscana&body=%23%23%20Modelli%203D%3A%20tetti%20a%20falde%20pi%C3%B9%20leggibili%3B%20aree%20idonee%20della%20Toscana%0A%0A%23%23%23%20Migliorato%0A-%20Fotovoltaico%20%E2%80%BA%20Valutazione%20vincoli%20per%20fotovoltaico%20a%20terra%3A%20in%20Toscana%20le%20aree%20idonee%20della%20nuova%20L.R.%2035%2F2026%20%28in%20vigore%20dal%2010%2F12%2F2026%29%3A%20fasce%20di%20300%20m%20da%20strade%20regionali%20a%20doppia%20carreggiata%20e%20ferrovie%2C%20200%20m%20dai%20siti%20in%20bonifica%2C%20soglie%20della%20superficie%20agricola%20mostrate%20in%20ettari%20per%20comune%2C%20verifiche%20da%20fare%20nell%27allegato%20della%20relazione.%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20le%20falde%20dei%20tetti%20hanno%20i%20contorni%20segnati%20%28colmi%2C%20displuvi%20e%20gronde%29%20e%20un%20chiaroscuro%20fisso%20secondo%20l%27orientamento%2C%20cos%C3%AC%20si%20leggono%20anche%20guardando%20dall%27alto%20e%20col%20sole%20a%20mezzogiorno.%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20i%20tetti%20stimati%20dal%20rilievo%20compaiono%20subito%20anche%20nelle%20zone%20misurate%20da%20poco%20%28prima%2C%20in%20qualche%20zona%2C%20si%20vedevano%20piani%20fino%20al%20giorno%20dopo%29.%0A%0ASito%3A%20versione%20%60%3Fv%3D20261210j%60.%20Procedure%3A%20%60AGGIORNAMENTO_2026-12-10c.md%60%2C%20%C2%A7%205%2C%20e%20%60AGGIORNAMENTO_2026-12-10d.md%60%20%28archivi%20della%20Toscana%29.

### X1. [browser] Merge della #61
Apri https://github.com/StatoCritico/eugenio/pull/61 → **Merge pull request** → **Confirm merge**.

### X2. [browser] Release
Apri il collegamento compilato qui sopra → **Publish release** (`v2026.12.10n`).

### X3. [server] Aggiornamento
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi: `Sito aggiornato a ?v=20261210j` e `Release v2026.12.10n installata`.

### X3b. [server] Archivi della Toscana
Passi **T4** e **T5** di `AGGIORNAMENTO_2026-12-10d.md`, § 2 (scarico di 460 MB dal Geoscopio dentro `tmux`, poi `chown` e
pulizia dei temporanei). T1–T3 di quella procedura sono X1–X3 qui sopra.

### X4. [browser] Padova dall'alto (finestra anonima nuova)
Padova centro, zoom 17, **Genera il 3D**, poi guarda dall'alto (tasto destro e trascina finché la vista è verticale): ogni
falda ha i bordi segnati e le falde rivolte a nord-ovest sono più chiare di quelle rivolte a sud-est.

### X4b. [browser] Toscana
Passo **T6** di `AGGIORNAMENTO_2026-12-10d.md`: Valutazione vincoli a Cascina vicino alla FI-PI-LI.

### X5. [PC] Clone allineato
Lo faccio io dall'app desktop se la cartella `C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio` è collegata;
altrimenti in PowerShell:
```powershell
cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git switch main; git pull --ff-only
```
Cosa aspettarsi: `Fast-forward` (o `Already up to date.`) e, con `git log --oneline -1`, il merge della #61.
