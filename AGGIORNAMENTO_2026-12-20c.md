# Aggiornamento del 20/12/2026 c – impianti RSE scaricabili dal server

Passo 4 della procedura 2026-12-20b, 20/12 alle 09:20: Arpae scaricato (240 impianti, 281 derivazioni, 253 condotte su
254 agganciate), poi lo scarico di RSE si è fermato con `CERTIFICATE_VERIFY_FAILED: unable to get local issuer
certificate`: il server `gis3.rse-web.it` manda solo il proprio certificato, senza l'intermedio. I browser completano la
catena da soli (per questo l'Atlante si apre), Python no. L'archivio degli impianti non è stato riscritto (resta quello
del 18/12).

Correzione (fase 19, `idro/impianti.py`): `_apri(url)` fa la richiesta con la verifica dei certificati accesa; se la
verifica fallisce per la catena, legge dal certificato del sito il campo «Authority Information Access», scarica
l'intermedio indicato e ripete la richiesta fidandosi in più di quell'intermedio, sempre con la verifica (mai senza).
Prova nuova `tests/test_catena_incompleta.py`: server HTTPS di prova che manda solo il proprio certificato, intermedio
servito dall'indirizzo AIA; senza l'intermedio l'errore resta. Sito invariato (`?v=20261220a`), nessuna voce di Novità.

Pull request: **#74** – https://github.com/StatoCritico/eugenio/pull/74 · release **`v2026.12.20c`**. Prove: fase 19 91.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/74 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.20c&target=main&title=v2026.12.20c+%E2%80%93+Impianti+RSE+scaricabili+dal+server&body=Opportunit%C3%A0+idroelettriche%3A+scarico+degli+impianti+RSE+anche+dal+server+%28catena+dei+certificati+di+gis3.rse-web.it+completata+con+l%27intermedio+indicato+dal+sito%2C+verifica+sempre+accesa%29.+Nessuna+modifica+al+sito+%28resta+%3Fv%3D20261220a%29.+Pull+request+%2374.
3. **[Server]** Aggiornamento:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.20c installata`.
4. **[Server] Impianti con Arpae e RSE** (2–5 minuti):
   ```bash
   sudo chown -R ubuntu:ubuntu /srv/energia/dati/idro && cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro impianti --arpae-er scarica --rse scarica --jrc scarica --gem-archivio /srv/energia/dati/fv_vincoli/gem_impianti.sqlite --osm /srv/lavoro/idro_tmp/fonti/osm_idro.json --iarhp /srv/lavoro/idro_tmp/fonti/iarhp --polimi /srv/lavoro/idro_tmp/fonti/polimi --regioni /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp > /srv/lavoro/idro_tmp/impianti.json 2> /srv/lavoro/idro_tmp/impianti.log; grep -E "arpae_er|rse|catena|ERROR|Traceback|Error" /srv/lavoro/idro_tmp/impianti.log | tail -15; ls -l /srv/energia/dati/idro/impianti.sqlite
   ```
   Atteso: le righe di Arpae come stamattina, poi `catena dei certificati incompleta, completata…`, `rse: 1263 impianti
   scaricati`, nessun `Traceback`, `impianti.sqlite` con la data di oggi. Se c'è ancora un errore, manda a Claude le
   righe stampate.
5. Passi 5–8 della procedura `AGGIORNAMENTO_2026-12-20b.md` (copertura, `chown` e riavvio, prova su Bardi, clone).
