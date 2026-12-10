# Aggiornamento del 10/12/2026 f – Modelli 3D: spigoli segnati e controllo dei tetti

Prova di Paolo delle 23:47 dopo la #61: «bisogna che siano segnati con linee sottili gli spigoli sia orizzontali sia
verticali sia inclinati, sia degli edifici che dei tetti, altrimenti non si colgono i volumi. non sono sicuro che i tetti
siano effettivamente mostrati». In `vista3d.js` tutti gli spigoli (muri in alto e al piede, verticali, falde, volumi
tecnici) sono linee sottili quasi nere. Release **`v2026.12.10o`**, sito **`?v=20261210k`**.

- **Pull request #62**: https://github.com/StatoCritico/eugenio/pull/62
- **Release** (collegamento compilato): https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.10o&target=main&title=v2026.12.10o%20%E2%80%93%20Modelli%203D%3A%20spigoli%20degli%20edifici%20e%20dei%20tetti%20segnati&body=%23%23%20Modelli%203D%3A%20spigoli%20degli%20edifici%20e%20dei%20tetti%20segnati%0A%0A%23%23%23%20Migliorato%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20da%20vicino%20tutti%20gli%20spigoli%20degli%20edifici%20e%20dei%20tetti%20%28orizzontali%2C%20verticali%20e%20inclinati%29%20sono%20segnati%20con%20linee%20sottili%20scure%2C%20cos%C3%AC%20i%20volumi%20si%20leggono%20da%20ogni%20inquadratura%2C%20anche%20dall%27alto.%0A%0ASito%3A%20versione%20%60%3Fv%3D20261210k%60.%20Procedura%3A%20%60AGGIORNAMENTO_2026-12-10f.md%60.

## 1. [browser] Merge
Apri https://github.com/StatoCritico/eugenio/pull/62 → **Merge pull request** → **Confirm merge**.

## 2. [browser] Release
Apri il collegamento compilato qui sopra → **Publish release** (`v2026.12.10o`).

## 3. [server] Installazione
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi: `Sito aggiornato a ?v=20261210k` e `Release v2026.12.10o installata`.

## 4. [server] Ci sono i tetti di Padova nel database?
```bash
cd ~/energia/fase4-server && docker compose exec -T api python -c "
import sqlite3, json, collections
c = sqlite3.connect('file:/dati/dbsn/PD.gpkg?mode=ro', uri=True)
print(c.execute(\"SELECT cella, stato, tetti FROM celle_lidar WHERE cella IN ('1186_4540','1187_4540')\").fetchall())
n = collections.Counter()
for (t,) in c.execute(\"SELECT tetto FROM edifici WHERE cella IN ('1186_4540','1187_4540')\"):
    n[json.loads(t).get('forma') if t else 'nessuno'] += 1
print(n.most_common())
"
```
Mandami le due righe: la prima deve avere `tetti` = `1`; la seconda dice quante forme di tetto ci sono (`capanna`,
`padiglione`, `piano`, … e `nessuno` per gli edifici senza forma).

## 5. [browser] Modelli 3D a Padova (finestra anonima nuova)
https://eugenio.statocritico.it/modelli3d.html, **Padova** centro, zoom 17, **Genera il 3D**. Ogni edificio deve avere gli
spigoli segnati da linee sottili scure (verticali, gronde, colmi, falde). Poi premi **F12** → **Console**, scrivi
```
EUGENIO_VISTA3D.info()
```
e premi Invio: mandami i numeri `corpi`, `conFalde` e `contorni`, insieme alla nota «Tetti: …» sotto la mappa.

## 6. [PC] Copia locale allineata
La allineo io dall'app desktop quando mi dici che hai finito.
