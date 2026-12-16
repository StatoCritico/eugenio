# Aggiornamento dell'11/12/2026 – Modelli 3D: falde lette dal rilievo; coda del LiDAR protetta

File unico da seguire (rigenerato l'11/12 alle 9:30 con la protezione della coda; di nuovo il 16/12 alle 10:50, dopo la
#64 «IRIDE spenta»: ramo allineato a `main` = `4e6151f`, versioni nuove). Due cose nella stessa pull request:

1. **Falde lette dal rilievo** (decisione di Paolo, 11/12 alle 00:40). A Padova, sulle quattro celle del centro, 1.192
   tetti erano «piani, forma non riconosciuta» (errore mediano 0,68 m contro 0,5): le sagome DBSN del centro storico sono
   isolati interi con molte case. Ora, quando nessuna forma semplice basta, le falde si cercano nel rilievo, quante
   servono. Le regole dei tetti passano alla versione 2: le celle già misurate si rifanno una volta.
2. **Protezione della coda** (Paolo, 11/12 alle 9:26). Il 10/12 sera la coda delle celle è rimasta ferma finché non si è
   riavviata l'api. Ora un guardiano controlla ogni minuto: se una cella dura più di 15 minuti la coda riparte da sola con
   un filo nuovo, e la cella bloccata si riprova dopo 24 ore.

Release **`v2026.12.16b`**, sito **`?v=20261216b`** (prima `v2026.12.11` / `?v=20261211a`, superate dalla #64).

- **Pull request #63**: https://github.com/StatoCritico/eugenio/pull/63
- **Release** (collegamento compilato): https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.16b&target=main&title=v2026.12.16b%20%E2%80%93%20Modelli%203D%3A%20falde%20lette%20dal%20rilievo%3B%20coda%20del%20LiDAR%20protetta&body=%23%23%20Modelli%203D%3A%20falde%20lette%20dal%20rilievo%20anche%20sugli%20isolati%20del%20centro%20storico%0A%0A%23%23%23%20Migliorato%0A-%20Territorio%20%E2%80%BA%20Modelli%203D%3A%20dove%20nessuna%20forma%20semplice%20spiega%20il%20rilievo%20%28isolati%20interi%20del%20centro%20storico%2C%20case%20a%20schiera%2C%20forme%20irregolari%29%20le%20falde%20si%20leggono%20direttamente%20dal%20rilievo%2C%20quante%20servono%2C%20invece%20di%20disegnare%20il%20tetto%20piano.%0A%0AInterno%3A%20la%20coda%20delle%20celle%20LiDAR%20riparte%20da%20sola%20se%20una%20cella%20resta%20bloccata%20pi%C3%B9%20di%2015%20minuti.%0A%0ASito%3A%20versione%20%60%3Fv%3D20261216b%60.%20Procedura%3A%20%60AGGIORNAMENTO_2026-12-11.md%60.

## 1. [browser] Merge
Apri https://github.com/StatoCritico/eugenio/pull/63 → **Merge pull request** → **Confirm merge**.
Deve comparire «Pull request successfully merged and closed».

## 2. [browser] Release
Apri il collegamento compilato qui sopra → **Publish release**. Deve comparire la pagina della release `v2026.12.16b`.

## 3. [server] Installazione
```bash
~/energia/fase4-server/aggiorna_da_github.sh
```
Cosa aspettarsi: `api e worker aggiornati e funzionanti`, `Sito aggiornato a ?v=20261216b` e `Release v2026.12.16b installata`.

## 4. [browser] Padova (finestra anonima nuova)
https://eugenio.statocritico.it/modelli3d.html, **Padova** centro, zoom 17, **Genera il 3D**. Le celle si rifanno una alla
volta (qualche minuto ciascuna): ripremi **Genera il 3D** dopo 10–15 minuti. Nella nota «Tetti: …» sotto la mappa i tetti
con falde devono crescere e i piani calare.

## 5. [server] Conteggio dei tetti e guardiano (dopo 10–15 minuti)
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
" ; docker compose logs --since 1h api | grep -E "bloccata da|guardiano" | tail -5
```
Mandami le righe: le celle rifatte hanno `tetti` = `2` (solo dal PST: IRIDE è spenta) (prima erano 1.192 «piano, forma non riconosciuta»). L'ultima parte
mostra le righe del guardiano: se non c'è niente, nessuna cella si è bloccata (va bene).

## 6. [PC] Copia locale allineata
La allineo io dall'app desktop quando mi dici che hai finito.
