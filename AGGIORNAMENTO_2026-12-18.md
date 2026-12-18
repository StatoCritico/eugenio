# Aggiornamento del 18/12/2026 – Rinnovabili e Opportunità idroelettriche (procedura unica)

Pull request **#65**: https://github.com/StatoCritico/eugenio/pull/65 (ramo `claude/2026-12-18-rinnovabili-idro`).
Release **`v2026.12.18`**, sito **`?v=20261218a`**.

Contenuto: nuovo gruppo di menu **Rinnovabili** (Curve di carico, Cabine primarie, CER – Sviluppo impianti FV, Comunità
energetiche, Opportunità idroelettriche) e la pagina sperimentale **Rinnovabili › Opportunità idroelettriche**
(`idro.html`, rotte `/api/idro/*`, fase 19). La pagina va online subito, ma lo scouting dà risultati solo dopo che sul
server ci sono gli archivi (passi 6–12): prima risponde «archivi non presenti».

Ramo riallineato a `main` dopo la #63 (`v2026.12.16b`, falde dal rilievo) il 18/12 sera: nessun conflitto rimasto.

**Stato alle 22:15 del 18/12.** La #65 è unita e la release `v2026.12.18` è pubblicata. Il server però si è fermato al
controllo dei COPY del Dockerfile, perché lo script non copiava `fase19-idroelettrico`, ed è tornato da solo alla
`v2026.12.16b`: niente da sistemare a mano. La correzione è nella **#66**: https://github.com/StatoCritico/eugenio/pull/66
(release **`v2026.12.18b`**, sito invariato `?v=20261218a`). Riprendi dal passo **2-bis**.

## Parte A – Pubblicazione (10 minuti)

1. **[Browser]** Apri https://github.com/StatoCritico/eugenio/pull/65 → **Merge pull request** → **Confirm merge**.
   Deve comparire «Pull request successfully merged and closed».
2. **[Browser]** Apri il collegamento già compilato della release e premi **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.18&target=main&title=v2026.12.18+%E2%80%93+Rinnovabili%3A+opportunit%C3%A0+idroelettriche&body=Rinnovabili%3A+opportunit%C3%A0+idroelettriche%0A%0ANuovo%0A-+Rinnovabili+%E2%80%BA+Opportunit%C3%A0+idroelettriche+%28sperimentale%29%3A+scegli+un+comune%2C+l%27area+di+una+cabina+primaria%2C+un+tratto+di+fiume+o+disegna+un%27area%2C+e+la+pagina+cerca+dove+si+potrebbe+fare+un+piccolo+impianto+idroelettrico%3A+salti+gi%C3%A0+esistenti%2C+derivazioni+lungo+i+torrenti%2C+salti+sui+canali.+Per+ogni+alternativa+stima+salto%2C+portata%2C+deflusso+ecologico%2C+potenza+ed+energia%2C+controlla+vincoli%2C+stato+del+corpo+idrico%2C+impianti+gi%C3%A0+esistenti+e+rete+elettrica%2C+e+d%C3%A0+una+classe+con+i+motivi%3B+l%27approfondimento+aggiunge+profilo%2C+curva+di+durata%2C+turbina%2C+iter+e+rischi%3B+relazione+in+PDF+o+Word.+Regole+regionali+per+ora+solo+per+l%27Emilia-Romagna.%0A%0AMigliorato%0A-+Curve+di+carico%2C+Cabine+primarie%2C+CER+%E2%80%93+Sviluppo+impianti+FV+e+Comunit%C3%A0+energetiche+si+trovano+ora+nel+nuovo+gruppo+Rinnovabili%2C+con+gli+stessi+indirizzi.%0A%0ASito+%3Fv%3D20261218a+%E2%80%93+pull+request+%2365.
   *(Fatti il 18/12 alle 22:10.)*
2-bis. **[Browser]** Apri https://github.com/StatoCritico/eugenio/pull/66 → **Merge pull request** → **Confirm merge**,
   poi apri il collegamento già compilato della release correttiva e premi **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.18b&target=main&title=v2026.12.18b+%E2%80%93+Aggiornamento+dal+server%3A+copia+anche+la+fase+19&body=Aggiornamento+dal+server%3A+copia+anche+la+fase+19%0A%0ACorrezione+interna+della+v2026.12.18%3A+lo+script+di+aggiornamento+del+server+non+copiava+la+cartella+fase19-idroelettrico+e+la+release+si+fermava+prima+della+build.+Nessun+cambiamento+per+gli+utenti.%0A%0ASito+%3Fv%3D20261218a+%28invariato%29+%E2%80%93+pull+request+%2366.
3. **[Server]** Prova, poi aggiornamento vero (l'immagine dell'api si ricostruisce: ora contiene anche il pacchetto
   `idro`):

   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh --prova
   ```
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Aggiornamento da v2026.12.16b a v2026.12.18b`, `Dockerfile: tutti i percorsi dei COPY ci sono`,
   `Release v2026.12.18b installata`, `Sito aggiornato a ?v=20261218a`.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it → nella barra c'è **Rinnovabili** dopo Fotovoltaico, con le
   cinque voci; Fotovoltaico non ha più Cabine primarie e CER. Apri
   https://eugenio.statocritico.it/idro.html: la pagina si apre con la mappa; https://eugenio.statocritico.it/api/idro/info
   risponde un JSON con `archivi` quasi tutti assenti (normale fino alla parte B).

**Prima della parte B (22:40 del 18/12): pull request #67 e release `v2026.12.18c`.** Nel modulo ufficiale del dataset
EWDS l'area a monte si chiama `upstream_area` e non ha campi di tempo: il codice usava `upstream_area_v5_0` con anno,
mese, giorno e ora, e lo scarico EFAS (passo 9) sarebbe fallito subito. Prima della parte B:

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/67 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.18c&target=main&title=v2026.12.18c+%E2%80%93+EFAS%3A+richiesta+dell%27area+a+monte+corretta&body=EFAS%3A+richiesta+dell%27area+a+monte+corretta%0A%0ACorrezione+interna%3A+lo+scarico+delle+portate+EFAS+chiede+l%27area+a+monte+con+il+nome+giusto+%28upstream_area%2C+senza+anno%2C+mese%2C+giorno+e+ora%29+e+apre+da+solo+le+consegne+in+zip.+Nessun+cambiamento+per+gli+utenti.%0A%0ASito+%3Fv%3D20261218a+%28invariato%29+%E2%80%93+pull+request+%2367.
3. **[Server]**
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.18c installata` (sito invariato `?v=20261218a`).

**#67 unita da Paolo alle 22:32.** Poi, prima del passo degli impianti (non serve per rete dei fiumi ed EFAS):
**pull request #68 e release `v2026.12.18d`**: lettore di IAR-HP sul file vero, prese in catena, `openpyxl` nei requisiti.

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/68 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.18d&target=main&title=v2026.12.18d+%E2%80%93+IAR-HP+e+PoliMi+letti+sui+file+veri&body=IAR-HP+e+PoliMi+letti+sui+file+veri%0A%0ACorrezione+interna%3A+il+catalogo+degli+impianti+idroelettrici+alpini+IAR-HP+si+legge+dal+suo+file+Excel+con+la+struttura+vera+%28centrali%2C+prese%2C+serbatoi+e+deflusso+minimo+collegati%29%2C+le+prese+in+catena+si+risalgono+fino+alla+centrale%2C+il+database+del+Politecnico+di+Milano+%C3%A8+provato+sul+suo+foglio+vero.+Nessun+cambiamento+visibile+finch%C3%A9+gli+archivi+non+sono+costruiti.%0A%0ASito+%3Fv%3D20261218a+%28invariato%29+%E2%80%93+pull+request+%2368.
3. **[Server]**
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   ```bash
   cd ~/energia/fase19-idroelettrico && .venv/bin/pip install -q -r requirements.txt && .venv/bin/python -m pytest -q tests/test_impianti.py 2>&1 | tail -1
   ```
   Atteso: `Release v2026.12.18d installata`, poi `… passed`.

## Parte B – Dati sul server (una volta; i passi lunghi in tmux)

5. **[Browser] Account Copernicus EWDS (portate EFAS)**:
   1. https://ewds.climate.copernicus.eu → **Login / Register** → crea l'account e confermalo dall'email.
   2. Apri https://ewds.climate.copernicus.eu/datasets/efas-historical?tab=download e in fondo, in **Terms of use**,
      accetta la licenza («CEMS-FLOODS datasets licence»).
   3. *(Fatto da Paolo alle 22:21: la richiesta del sito coincide per la portata; l'area a monte è corretta nella
      #67.)*
   4. Apri https://ewds.climate.copernicus.eu/profile e copia l'**API Token**.
6. **[Server]** Metti il token nel `.env` (mai altrove):

   ```bash
   nano ~/energia/fase4-server/.env
   ```
   aggiungi una riga `EWDS_KEY=<il token>`, salva (Ctrl+O, Invio, Ctrl+X), poi:
   ```bash
   chmod 600 ~/energia/fase4-server/.env && grep -c '^EWDS_KEY=' ~/energia/fase4-server/.env
   ```
   Atteso: `1`.
7. **[Server]** Preparazione (venv, compilatore, cartelle):

   ```bash
   cd ~/energia/fase19-idroelettrico && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt > ~/idro_pip.txt 2>&1; tail -2 ~/idro_pip.txt
   ```
   ```bash
   which gcc unzip || sudo apt-get install -y gcc unzip
   ```
   ```bash
   sudo mkdir -p /srv/lavoro/idro_tmp/fonti /srv/energia/dati/idro && sudo chown -R ubuntu:ubuntu /srv/lavoro/idro_tmp /srv/energia/dati/idro && df -h /srv | tail -1
   ```
   Atteso: `Successfully installed …`, i percorsi di gcc e unzip, spazio libero ≥ 10 GB.
8. **[Server]** File da scaricare (pochi minuti):

   ```bash
   cd /srv/lavoro/idro_tmp/fonti && curl -LO https://data.hydrosheds.org/file/HydroBASINS/standard/hybas_eu_lev08_v1c.zip && unzip -o hybas_eu_lev08_v1c.zip -d hybas && curl -LO https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/2026/Limiti01012026_g.zip && unzip -o Limiti01012026_g.zip 'Reg01012026_g/*' && curl -L -o idrografia_er.zip "https://datacatalog.regione.emilia-romagna.it/catalogCTA/dataset/a5cf356f-0f3c-43f4-974a-5dd1c164c190/resource/1f511c17-bcfc-47bd-a118-12971257094b/download/idrografia.zip" && unzip -o idrografia_er.zip -d reticolo_er && curl -L -o ci_er.zip "https://mappegis.regione.emilia-romagna.it/moka/ckan/PdG_Acque/PdG_2021/CI_fluviali_sintesi.gdb.zip" && unzip -o ci_er.zip -d ci_er && ls
   ```
   ```bash
   cd /srv/lavoro/idro_tmp/fonti && python3 - <<'FINE' 2>&1 | tee ~/idro_zenodo.txt
   import json, pathlib, shutil, urllib.request
   def apri(url):   # segue i rimandi (il numero di IAR-HP è quello di tutte le versioni) e manda un User-Agent
       return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "EuGEnio", "Accept": "application/json"}), timeout=120)
   for rec, cartella in (("14040971", "iarhp"), ("14006948", "polimi")):
       d = pathlib.Path("/srv/lavoro/idro_tmp/fonti") / cartella
       d.mkdir(parents=True, exist_ok=True)
       r = json.load(apri(f"https://zenodo.org/api/records/{rec}"))
       print(cartella, r["id"], r["metadata"]["title"], r["metadata"].get("version", ""))
       for f in r["files"]:
           with apri(f["links"]["self"]) as sorgente, open(d / f["key"], "wb") as uscita:
               shutil.copyfileobj(sorgente, uscita)
           print("  ", f["key"], f["size"])
   FINE
   ```
   Atteso: le cartelle `hybas`, `Reg01012026_g`, `reticolo_er`, `ci_er`; in `iarhp` e `polimi` i file di Zenodo.
   *(Fatto da Paolo alle 22:27; strutture controllate alle 22:32: lettori corretti nella #68, da installare prima
   del passo degli impianti.)*
9. **[Server] Rete dei fiumi, prima una prova sul Savio (~3 minuti)**:

   ```bash
   cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro rete --regione emilia-romagna --hydrobasins /srv/lavoro/idro_tmp/fonti/hybas/hybas_eu_lev08_v1c.shp --solo 2080013180 --dest /tmp/idro_prova --lavoro /tmp/idro_prova > ~/idro_rete_prova.txt 2>&1; tail -5 ~/idro_rete_prova.txt
   ```
   Atteso: alcune centinaia di tratti, nessun errore. Poi l'Emilia-Romagna intera, **in tmux** (3–6 ore; se si ferma si
   rilancia lo stesso comando e riparte dai bacini mancanti):

   ```bash
   tmux new -s idro-rete
   ```
   ```bash
   cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro rete --regione emilia-romagna --hydrobasins /srv/lavoro/idro_tmp/fonti/hybas/hybas_eu_lev08_v1c.shp --confine /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp --confine-dove "COD_REG = 8" --reticolo /srv/lavoro/idro_tmp/fonti/reticolo_er/idrografia.shp --corpi-idrici /srv/lavoro/idro_tmp/fonti/ci_er/CI_fluviali_sintesi.gdb > /srv/lavoro/idro_tmp/rete_er.json 2> /srv/lavoro/idro_tmp/rete_er.log; tail -5 /srv/lavoro/idro_tmp/rete_er.log
   ```
   Staccati con Ctrl+b d; per vedere a che punto è: `tail -3 /srv/lavoro/idro_tmp/rete_er.log`.
10. **[Server] Portate EFAS, in un'altra finestra tmux** (da mezza giornata a 2–3 giorni, dipende dalla coda di EWDS;
    temporanei 1–3 GB alla volta, archivio finale 50–100 MB; si rilancia uguale se si ferma):

    ```bash
    tmux new -s idro-efas
    ```
    ```bash
    cd ~/energia/fase19-idroelettrico && export EWDS_KEY="$(grep '^EWDS_KEY=' ~/energia/fase4-server/.env | cut -d= -f2-)" && .venv/bin/python -m idro efas costruisci --anni 1992-2025 --tmp /srv/lavoro/idro_tmp/efas --dati /srv/energia/dati/idro > ~/idro_efas.txt 2>&1; tail -40 ~/idro_efas.txt
    ```
    Se EWDS rifiuta un anno intero perché troppo grande: `richiesta_per_mese = true` nella sezione `[portate]` di
    `idro/regole.toml` e rilancia.
11. **[Server] Impianti esistenti, corpi idrici e canali, in una terza finestra tmux** (10–30 minuti):

    ```bash
    tmux new -s idro-impianti
    ```
    ```bash
    cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro impianti-osm --uscita /srv/lavoro/idro_tmp/fonti/osm_idro.json > /srv/lavoro/idro_tmp/impianti_osm.json 2> /srv/lavoro/idro_tmp/impianti_osm.log && .venv/bin/python -m idro impianti --jrc scarica --gem-archivio /srv/energia/dati/fv_vincoli/gem_impianti.sqlite --osm /srv/lavoro/idro_tmp/fonti/osm_idro.json --iarhp /srv/lavoro/idro_tmp/fonti/iarhp --polimi /srv/lavoro/idro_tmp/fonti/polimi --regioni /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp > /srv/lavoro/idro_tmp/impianti.json 2> /srv/lavoro/idro_tmp/impianti.log; tail -5 /srv/lavoro/idro_tmp/impianti.log
    ```
    ```bash
    cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro corpi-idrici --sorgente /srv/lavoro/idro_tmp/fonti/ci_er/CI_fluviali_sintesi.gdb > /srv/lavoro/idro_tmp/corpi_idrici.json && .venv/bin/python -m idro canali-osm --uscita /srv/lavoro/idro_tmp/fonti/canali_osm.json > /srv/lavoro/idro_tmp/canali_osm.log 2>&1 && .venv/bin/python -m idro canali --osm /srv/lavoro/idro_tmp/fonti/canali_osm.json > /srv/lavoro/idro_tmp/canali.json && .venv/bin/python -m idro impianti-copertura; ls -la /srv/energia/dati/idro
    ```
    Atteso: nella copertura l'Emilia-Romagna con `terna` = 225 e la quota calcolata; in `/srv/energia/dati/idro`
    `impianti.sqlite`, `impianti_osm.sqlite`, `corpi_idrici.sqlite`, `canali_osm.sqlite`. Se `impianti` si ferma con
    «coordinate non trovate fra le colonne» per IAR-HP o PoliMi, mandami il messaggio e togli intanto quella fonte dal
    comando.
    **AMBER** (facoltativo, solo elaborazioni): quando avrai scaricato a mano il file dell'Atlas da
    https://amber.international/european-barrier-atlas/ in `/srv/lavoro/idro_tmp/fonti/amber/`:
    ```bash
    cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro amber --sorgente /srv/lavoro/idro_tmp/fonti/amber/<nome del file> > /srv/lavoro/idro_tmp/amber.json; tail -3 /srv/lavoro/idro_tmp/amber.json
    ```
12. **[Server] Fine dei lavori** (quando 9, 10 e 11 sono finiti): cartella all'utente dei container e riavvio dell'api:

    ```bash
    sudo chown -R 1000:1000 /srv/energia/dati/idro && cd ~/energia/fase4-server && docker compose restart api worker && sleep 20 && curl -s https://eugenio.statocritico.it/api/idro/info | head -c 600; echo
    ```
    Atteso: gli archivi elencati come presenti. Poi pulizia dei temporanei grandi:
    ```bash
    rm -rf /srv/lavoro/idro_tmp/efas /tmp/idro_prova && du -sh /srv/lavoro/idro_tmp /srv/energia/dati/idro
    ```
13. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/idro.html → scegli il comune **Bardi** (PR) → **Analizza**:
    compare la tabella delle alternative (tipi A, B, F…) con classi e motivi; apri un'alternativa → **Approfondisci**
    (profilo, curva di durata, turbina) → **Relazione PDF**. Mandami un'immagine se qualcosa non torna.

## Parte C – Copie

14. **[PC] Clone allineato**: in PowerShell

    ```powershell
    cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git switch main; git pull --ff-only
    ```
    (lo faccio io dall'app desktop se la cartella è collegata). Insieme si copiano nel clone `RIEPILOGO.md` e `DA_FARE.md`
    del Project.

## Note

- Decisioni applicate (domande del 18/12): RIEPILOGO, sezione 3, «Opportunità idroelettriche».
- Scelte di Claude e degli agenti da confermare: area massima 300 km² per cabina/tratto/poligono (un comune passa
  sempre); fusione degli impianti fino a 10 km con nomi quasi uguali (confermata, risposta 8); tariffa FER X oltre 1 MW
  90 €/MWh come ricavo predefinito (fonti secondarie, «da verificare con il GSE»), nessuna tariffa sotto 1 MW (ARERA non
  l'ha ancora pubblicata); turbine con i campi di salto ESHA 2004; soglie VIA oltre 100 kW, cabina oltre 10 km, strada
  oltre 500 m; DE in ER con M, Z, A, T = 1 finché non si legge l'Allegato D della DGR 2067/2015.
- Limiti noti: H11 (accesso stradale) «non disponibile»; fuori dall'Emilia-Romagna H5 «non disponibile» e quindi nessuna
  alternativa «idonea speditiva»; gradini del DTM numerosi (sul Savio 820 in 386 km): AMBER e OSM servono a separare i veri.
