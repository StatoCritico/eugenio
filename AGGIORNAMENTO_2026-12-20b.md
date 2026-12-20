# Aggiornamento del 20/12/2026 b – idroelettrico: ortofoto vuota saltata, impianti Arpae e RSE da rifare

Segnalazione di Paolo del 20/12 alle 09:11 (Bardi, dopo la procedura 2026-12-19b):

1. **Copertura sempre 24 %, nessun tratto sotteso.** Controllo dal browser alle 09:15: `/api/idro/info` dà
   `impianti.sqlite` del **18/12 con 1.588 elementi**, cioè l'archivio di prima. Il passo 4 della procedura 2026-12-19b
   (impianti con Arpae e RSE) non ha scritto l'archivio: o non è stato lanciato, o si è fermato con un errore (il file
   resta quello vecchio perché si scrive su un temporaneo e si sostituisce solo alla fine). Senza Arpae mancano le prese e
   le condotte dell'Emilia-Romagna, quindi a Bardi non ci sono tratti sottesi da mostrare. **Nessuna modifica al codice:
   si rifà il passo (sotto, passo 4) e si legge l'errore se c'è.**
2. **Ortofoto sfocata.** Le tessere della RER 2023-24 in val Ceno (9,745 E 44,62 N) sono tutte vuote dallo zoom 13 al 19
   (`X-Ortofoto-Vuota: 1`), mentre AGEA risponde. La pagina sceglieva comunque la RER e si vedeva solo il fondo Sentinel-2
   a 10 m. Ora la pagina prova la tessera nel centro della mappa e, se il server la dichiara vuota, passa da sola alla
   fonte successiva (AGEA), come già fanno Ortofoto e Modelli 3D. Prova nuova nel browser.

Rete a 5 m (procedura 2026-12-19b, fatta da Paolo tra il 19 e il 20/12): 47 bacini a 5 m (31.498 km²) e 3 a 10 m
(6.457 km², i più grandi: oltre 200 milioni di celle a 5 m); archivio di 10.139 tratti, 25.454 km, 24.611 gradini.

Pull request: **#73** – https://github.com/StatoCritico/eugenio/pull/73 · release **`v2026.12.20b`** · sito
**`?v=20261220a`**. Prove: fase 5 69 + 10 nel browser (idro e menu; la prova nuova fallisce senza la correzione).

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/73 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.20b&target=main&title=v2026.12.20b+%E2%80%93+Opportunit%C3%A0+idroelettriche%3A+ortofoto+nitida+anche+dove+manca+quella+regionale&body=Opportunit%C3%A0+idroelettriche%3A+ortofoto+nitida+anche+dove+manca+quella+regionale%0A%0AMigliorato%0A-+Rinnovabili+%E2%80%BA+Opportunit%C3%A0+idroelettriche%3A+dove+l%27ortofoto+regionale+non+ha+immagini+%28per+esempio+in+val+Ceno%29+la+mappa+passa+da+sola+alla+fonte+successiva%2C+invece+di+mostrare+solo+il+fondo+satellitare+sfocato.%0A%0ASito+%3Fv%3D20261220a+%E2%80%93+pull+request+%2373.
3. **[Server]** Aggiornamento:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.20b installata`, `Sito aggiornato a ?v=20261220a`.
4. **[Server] Impianti con Arpae e RSE** (2–5 minuti):
   ```bash
   sudo chown -R ubuntu:ubuntu /srv/energia/dati/idro && cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro impianti --arpae-er scarica --rse scarica --jrc scarica --gem-archivio /srv/energia/dati/fv_vincoli/gem_impianti.sqlite --osm /srv/lavoro/idro_tmp/fonti/osm_idro.json --iarhp /srv/lavoro/idro_tmp/fonti/iarhp --polimi /srv/lavoro/idro_tmp/fonti/polimi --regioni /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp > /srv/lavoro/idro_tmp/impianti.json 2> /srv/lavoro/idro_tmp/impianti.log; grep -E "arpae_er|rse:|ERROR|Traceback|Error" /srv/lavoro/idro_tmp/impianti.log | tail -15; ls -l /srv/energia/dati/idro/impianti.sqlite
   ```
   Atteso: righe `arpae_er: impianti 240 elementi`, `derivazioni 281`, `condotte 254`, `253 condotte agganciate su
   254`, `rse: 1263 impianti`, nessun `Traceback`, e `impianti.sqlite` con la data di oggi. **Se compare un errore,
   manda a Claude le ultime 15 righe** e salta i passi successivi.
5. **[Server]** Copertura dell'Emilia-Romagna:
   ```bash
   cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro impianti-copertura 2>/dev/null | python3 -c "import json,sys; [print(r['regione'], r['localizzati'], '/', r['terna'], r['sufficiente']) for r in json.load(sys.stdin)]"
   ```
   Atteso: Emilia-Romagna sopra 200 / 225, `True`; più alte anche le altre regioni (RSE).
6. **[Server]** Archivi ai container e riavvio:
   ```bash
   sudo chown -R 1000:1000 /srv/energia/dati/idro && cd ~/energia/fase4-server && docker compose restart api worker
   ```
7. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/idro.html → **Bardi** → **Analizza**:
   - copertura dei dati sugli impianti sopra il 70 % e «Potenza degli impianti noti» diversa da 0;
   - avvicinandoti al Ceno (zoom 15–17) l'ortofoto passa da sola ad **AGEA** e si vede nitida;
   - con **Tratti sottesi** acceso (zoom 11 o più) i tratti sottesi in rosso e le condotte tratteggiate, dove ci sono
     impianti Arpae.
8. **[PC] Clone allineato**: in `C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio`
   ```powershell
   git checkout main; git pull --ff-only
   ```
