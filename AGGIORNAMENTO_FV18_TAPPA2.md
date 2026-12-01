# Fase 18, tappa 2 – Paesaggio e beni culturali ad uso interno, alluvioni e IFFI in CC BY-SA (01/12/2026)

Ramo `claude/fv18-tappa-t2` (da `claude/2026-11-30-fv-vincoli`, commit `e07333c`). Pagina sperimentale
**Fotovoltaico › Valutazione vincoli per fotovoltaico a terra**.

## Che cosa cambia

1. **Nomi degli strati del SITAP e del Geoportale nazionale**: dal workspace il SITAP (`sitap.cultura.gov.it`), l'EEA
   (`sdi.eea.europa.eu`) e `cultura.gov.it` chiudono la connessione (riprovato il 01/12 con pause di 25 s e intestazioni da
   browser: sempre chiusa), il Geoportale del MASE risponde «Access Denied» (Akamai: blocco esplicito, non aggirato).
   Più tardi il SITAP ha risposto: nomi verificati (tutti giusti) e archivi di prova di Murgia e Rimini costruiti nel
   workspace (fuori dal repository); EEA e MASE restano da fare dal server. Nuovo comando **`verifica`**: legge i GetCapabilities, dice quali nomi
   mancano e propone il più simile; le correzioni sicure finiscono in `/srv/lavoro/fv_vincoli_tmp/correzioni_nomi.json`
   e `scarica`/`costruisci` le applicano da sole, senza cambiare il codice. Nuova opzione **`--zona murgia|rimini`**
   (riquadri di ~20 km attorno a 40,80 N 16,45 E e a Rimini) per gli archivi di prova ritagliati.
2. **«Solo elaborazioni»**: gli strati con `mostrabile = false` (SITAP, Vincoli in Rete, IBA, Ramsar, ripieghi chiusi) non
   lasciano nessuna geometria in analisi, rotte e PDF: un controllo finale (`fv_vincoli.avvisi.solo_elaborazioni`, nel
   pacchetto e nella rotta) toglie ogni geometria che stia fuori dal terreno o sotto una chiave non prevista; la parte
   esclusa entra solo nel retino unico (dentro il terreno). Prove su tutta la catena.
3. **Licenza CC BY-SA 4.0**: se l'analisi usa gli esiti di strati CC BY-SA (alluvioni ISPRA, IFFI) la relazione PDF (anche
   i testi di licenza e il piè di pagina, come i file con i dati pluviometrici del DPC), il CSV dei numeri e la pagina
   dichiarano CC BY-SA 4.0. Il GeoJSON dell'area utile resta CC BY 4.0. I numeri del cumulo con TZ-SAM restano dichiarati
   CC BY-NC 4.0 a parte.
4. **Nota «cartografia ricognitiva, non certificativa»** per paesaggio e beni culturali, con i collegamenti al
   visualizzatore del MiC (SITAP, Vincoli in Rete) e al geoportale regionale (Emilia-Romagna, Puglia, Basilicata; le
   altre Regioni con il rimando generico); usi civici: «da chiedere al Comune» dove il dato manca o è solo puntuale.

## Procedura sul server

Ogni passo: dove si fa, che cosa scrivere, che cosa deve comparire. Il repository sul server è `~/energia`; gli archivi
in `/srv/energia/dati/fv_vincoli/` (utente 1000), i temporanei in `/srv/lavoro/fv_vincoli_tmp/`.

- **W1** – [Browser] Merge della pull request della fase 18 (la tappa 2 entra con le altre).
- **W2** – [Server] `~/energia/fase4-server/aggiorna_da_github.sh --forza` e poi `cat ~/.eugenio_versione`: deve dire la
  versione della release nuova.
- **W3** – [Server] venv della fase 18, se non c'è già:
  `cd ~/energia/fase18-fv-vincoli && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
  → finisce con «Successfully installed …» (o niente da installare).
- **W4** – [Server] cartelle: `sudo mkdir -p /srv/lavoro/fv_vincoli_tmp /srv/energia/dati/fv_vincoli && sudo chown 1000:1000 /srv/lavoro/fv_vincoli_tmp /srv/energia/dati/fv_vincoli`
  → nessun messaggio.
- **W5** – [Server] il server raggiunge il SITAP? `curl -s -o /dev/null -w "%{http_code}\n" "https://sitap.cultura.gov.it/geoserver/wfs?service=WFS&request=GetCapabilities"`
  → `200`. Lo stesso con `"http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/IBA.map&service=WFS&request=GetCapabilities"`
  → `200` (se dà `403`, il MASE blocca anche il server: IBA e Ramsar restano «non disponibili», vai avanti).
- **W6** – [Server] verifica dei nomi:
  `cd ~/energia/fase18-fv-vincoli && .venv/bin/python -m fv_vincoli.strati_ambiente verifica --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali`
  → un JSON con `servizi` (numero di strati letti per servizio), `ok`, `corretti`, `da_decidere`, `errori`.
  (Dal workspace, il 01/12 nel pomeriggio, il SITAP ha risposto: 271 strati, **tutti i 121 nomi giusti**; il controllo
  serve per gli aggiornamenti futuri e per IBA e Ramsar del MASE, che dal workspace davano errore sul GetFeature.)
  **Mandami l'uscita intera**: se `da_decidere` non è vuoto scelgo io il nome giusto e ti do la riga da aggiungere a
  `/srv/lavoro/fv_vincoli_tmp/correzioni_nomi.json`.
- **W7** – [Server] prova ritagliata sulla Murgia (archivi in una cartella di prova, **non** in quella dell'api: un archivio
  ritagliato direbbe «nessun vincolo» fuori dal riquadro):
  `.venv/bin/python -m fv_vincoli.strati_ambiente scarica --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --zona murgia`
  → JSON con `fonti` (elementi per fonte) ed eventuali `errori`; poi
  `.venv/bin/python -m fv_vincoli.strati_ambiente costruisci --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --zona murgia --dest /srv/lavoro/fv_vincoli_tmp/prova_murgia`
  → per ogni strato `elementi` e `mb` (atteso: `paesaggio_136`, `paesaggio_142_acque`, `beni_culturali_*` con elementi).
- **W8** – [Server] analisi di prova sulla Murgia con quegli archivi:
  `printf '{"type":"Polygon","coordinates":[[[16.45,40.80],[16.456,40.80],[16.456,40.804],[16.45,40.804],[16.45,40.80]]]}' > /srv/lavoro/fv_vincoli_tmp/murgia.geojson && .venv/bin/python -m fv_vincoli analizza --geojson /srv/lavoro/fv_vincoli_tmp/murgia.geojson --potenza 900 --dati /srv/lavoro/fv_vincoli_tmp/prova_murgia --regione Puglia | grep -E '"giudizio"|"relazione"|non certificativa' | head`
  → il giudizio, `"relazione": "CC BY 4.0"` (le alluvioni non sono in quella cartella) e la nota «non certificativa».
- **W9** – [Server] lo stesso per Rimini: W7 con `--zona rimini` e `--dest /srv/lavoro/fv_vincoli_tmp/prova_rimini`.
  Mandami le uscite di W7–W9: controllo nomi, tipi e numeri prima della costruzione completa.
- **W10** – [Server] costruzione completa (dopo il mio via; ore di scarico, ~1,5–2 GB di archivi, fino a ~4 GB di
  temporanei):
  `.venv/bin/python -m fv_vincoli.strati_ambiente scarica --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali`
  e poi
  `.venv/bin/python -m fv_vincoli.strati_ambiente costruisci --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --pulisci`
  → archivi in `/srv/energia/dati/fv_vincoli/` (`ls -la /srv/energia/dati/fv_vincoli/*.sqlite`).
- **W11** – [Server] alluvioni e IFFI (CC BY-SA), se non già fatti con la tappa 1:
  `.venv/bin/python -m fv_vincoli.strati_rischi scarica --solo alluvioni && .venv/bin/python -m fv_vincoli.strati_rischi costruisci --solo alluvioni`
  e lo stesso con `--solo iffi` → `alluvioni_p1/p2/p3.sqlite` e `iffi_frane.sqlite`.
- **W12** – [Server] proprietario e pulizia: `sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli && rm -rf /srv/lavoro/fv_vincoli_tmp/prova_murgia /srv/lavoro/fv_vincoli_tmp/prova_rimini /srv/lavoro/fv_vincoli_tmp/murgia.geojson`
  (il file `correzioni_nomi.json` resta: serve agli aggiornamenti).
- **W13** – [Browser] https://eugenio.statocritico.it/api/fv-vincoli/info → `paesaggio_136`, `beni_culturali_vincolati`,
  `alluvioni_p3` con `"pronto": true`; https://eugenio.statocritico.it/api/fv-vincoli/strati?id=paesaggio_136&bbox=16.44,40.79,16.47,40.81
  → **403** («si usa solo per l'analisi»).
- **W14** – [Browser] pagina Valutazione vincoli, un terreno nella Murgia o a Rimini, «Analizza»: in «Dove sono i vincoli?»
  sotto Paesaggio e Beni culturali la nota «Cartografia ricognitiva, non certificativa…» con i collegamenti; in «Fonti e
  licenze» «Licenza dei risultati: CC BY-SA 4.0…» (se ci sono le alluvioni); la relazione PDF lo dice nelle avvertenze
  e nel piè di pagina; nessuno strato del SITAP tra quelli accendibili sulla mappa.

Note: i comandi di gruppo dell'agente A vanno lanciati con `python -m fv_vincoli.strati_ambiente …` (il comando comune
`python -m fv_vincoli scarica|costruisci` non conosce `--bbox`, `--zona` e `--strati`).
