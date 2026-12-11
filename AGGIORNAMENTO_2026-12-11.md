# Aggiornamento dell'11/12/2026 – Modelli 3D: falde lette dal rilievo

Prova di Paolo a Padova (10/12 notte): la gran parte dei tetti risultava piana pur essendo a falde. Sulle quattro celle del
centro 1.192 tetti erano «piani, forma non riconosciuta» (errore mediano 0,68 m contro 0,5): le sagome DBSN del centro
storico sono isolati interi con molte case. Decisione di Paolo (11/12, 00:40): **falde lette dal rilievo**, quante servono,
quando nessuna forma semplice basta. Le celle già misurate si rifanno una volta (regole dei tetti alla versione 2).
Release **`v2026.12.11`**, sito **`?v=20261211a`**.

- **Pull request #63**: https://github.com/StatoCritico/eugenio/pull/63
- **Release** (collegamento compilato): https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.11&target=main&title=v2026.12.11%20%E2%80%93%20Modelli%203D%3A%20falde%20lette%20dal%20rilievo&body=%23%23%20Modelli%203D%3A%20falde%20lette%20dal%20rilievo%20anche%20sugli%20isolati%20del%20centro%20storico%0A%0A%23%23%23%20Migliorato%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20dove%20nessuna%20forma%20semplice%20spiega%20il%20rilievo%20%28isolati%20interi%20del%20centro%20storico%2C%20case%20a%20schiera%2C%20forme%20irregolari%29%20le%20falde%20si%20leggono%20direttamente%20dal%20rilievo%2C%20quante%20servono%2C%20invece%20di%20disegnare%20il%20tetto%20piano.%0A%0ASito%3A%20versione%20%60%3Fv%3D20261211a%60.%20Procedura%3A%20%60AGGIORNAMENTO_2026-12-11.md%60.

## 1. [browser] Merge
Apri https://github.com/StatoCritico/eugenio/pull/63 → **Merge pull request** → **Confirm merge**.

## 2. [browser] Release
Apri il collegamento compilato qui sopra → **Publish release** (`v2026.12.11`).

## 3. [server] Installazione
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi: `api e worker aggiornati e funzionanti`, `Sito aggiornato a ?v=20261211a` e `Release v2026.12.11 installata`.

## 4. [browser] Padova (finestra anonima nuova)
https://eugenio.statocritico.it/modelli3d.html, **Padova** centro, zoom 17, **Genera il 3D**. Le celle si rifanno una alla
volta (qualche minuto ciascuna): ripremi **Genera il 3D** dopo 5–10 minuti. Nella nota «Tetti: …» sotto la mappa i tetti con
falde devono crescere e i piani calare.

## 5. [server] Conteggio dei tetti (dopo una decina di minuti)
```bash
cd ~/energia/fase4-server && docker compose exec -T api python -c "
import sqlite3, json, collections
c = sqlite3.connect('file:/dati/dbsn/PD.gpkg?mode=ro', uri=True)
print(c.execute(\"SELECT cella, tetti, quando FROM celle_lidar WHERE cella IN ('1186_4539','1186_4540','1187_4539','1187_4540')\").fetchall())
n = collections.Counter()
for (t,) in c.execute(\"SELECT tetto FROM edifici WHERE cella IN ('1186_4539','1186_4540','1187_4539','1187_4540') AND tetto IS NOT NULL\"):
    d = json.loads(t)
    for p in (d.get('pezzi') or [d]):
        n[(p.get('forma'), p.get('motivo'))] += 1
print(n.most_common(12))
"
```
Mandami le due righe: le celle rifatte hanno `tetti` = `2`; prima erano 1.192 «piano, forma non riconosciuta».

## 6. [PC] Copia locale allineata
La allineo io dall'app desktop quando mi dici che hai finito.
