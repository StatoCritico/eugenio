# Aggiornamento del 07/12/2026 – Umbria nei vincoli FV e seguito della parte B

Release **`v2026.12.07`**, ramo `claude/2026-12-07-umbria-siat`, pull request **#34**. Sito invariato (`?v=20261204a`),
nessuna voce di Novità.

## 1. Dove siamo (07/12, 09:30)

| Cosa | Stato |
|---|---|
| #30, #31, #32, #33 | ✅ unite e pubblicate (`v2026.12.04`, `05`, `06`, `06b`) |
| ENTSO-E (E5) | ✅ nessuna email il 06 e il 07/12: la correzione del 599 funziona |
| Parte B, **B1** | ✅ (Natura 2000 e aree protette dai ripieghi: l'EEA dà 503) |
| Parte B, **B2** | ✅ D5–D6 (16 strati, nessun errore), W11 (alluvioni, IFFI), W13–W14 |
| Parte B, **B3** Emilia-Romagna | R1–R3 ✅ (52 strati, prova di Rimini senza errori); **R4 avviato il 07/12 alle 08:57** |
| Parte B, **B4** | S2: la RSDI della **Basilicata va in timeout** anche dal server → S3 rimandato (B4-bis); S4 Umbria: servizio trovato, **#34**; S1 Puglia dopo R4 |
| B5, B6, B7, B-fine | da fare |

Archivi: `fv_vincoli` ~6 GB dopo B2 (IFFI 944 MB, boschi 1,2 GB, acque 0,8 GB, art. 136 0,6 GB). Il `chown 1000:1000`
si fa solo a B-fine (il sito legge gli archivi lo stesso).

## 2. Che cosa corregge la #34

Il WebGIS umbro «Impianti a Fonti Rinnovabili – Aree di Accelerazione e Aree Idonee»
(https://siat.regione.umbria.it/webgisimpfer) usa il servizio ArcGIS https://siat.regione.umbria.it/arcgis/rest/services/public/WEBGIS_IMPFER_ETRS89_UTM33N/MapServer
(`Map,Query,Data`, EPSG:25833, al più 1.000 elementi per richiesta; copyright «Regione Umbria Servizio Transizione
energetica e sviluppo sostenibile – Elaborazioni SIAT», **nessuna licenza dichiarata**: resta «da verificare», solo per
le elaborazioni). Le parole «idone» e «accelera» stanno solo nei gruppi: l'adattatore ora guarda anche i gruppi, prende
solo «IMPIANTI FOTOVOLTAICI», salta i gruppi vuoti e i punti. Strati: aree idonee 10, 12, 13, 16, 17; zone di
accelerazione 2, 3, 6.

## 3. Pubblicazione e installazione

- **U1** – [Browser] Merge della pull request #34: https://github.com/StatoCritico/eugenio/pull/34
- **U2** – [Browser] Release `v2026.12.07` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07&target=main&title=v2026.12.07%20%E2%80%93%20Vincoli%20FV%3A%20aree%20idonee%20e%20di%20accelerazione%20dell%27Umbria&body=%2A%2AVincoli%20FV%3A%20aree%20idonee%20e%20di%20accelerazione%20dell%27Umbria%2A%2A%20%2807%2F12%2F2026%2C%20correzione%2C%20sito%20invariato%29%0A%0A-%20Fotovoltaico%20%E2%80%BA%20Valutazione%20vincoli%20per%20fotovoltaico%20a%20terra%3A%20per%20i%20terreni%20in%20Umbria%20si%20leggono%20le%20aree%20idonee%20%28art.%2011-bis%20D.Lgs.%20190%2F2024%29%20e%20le%20zone%20di%20accelerazione%20%28PRIZAT%20preadottato%29%20del%20WebGIS%20regionale%2C%20come%20cartografia%20ricognitiva%20%28%C2%ABidonea%20da%20confermare%C2%BB%29.%0A%0ADopo%20l%27installazione%3A%20passi%20U1%E2%80%93U6%20di%20AGGIORNAMENTO_2026-12-07.md.
- **U3** – [Server, finestra normale, **dopo la fine di R4**]:

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  Ultima riga: `v2026.12.07`.
- **U4** – [Server, in tmux] il server raggiunge il SIAT? E quali strati sceglie:

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati && sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
  curl -s -o /dev/null -m 30 -w "%{http_code}\n" "https://siat.regione.umbria.it/arcgis/rest/services/public/WEBGIS_IMPFER_ETRS89_UTM33N/MapServer?f=json"
  ```

  Deve comparire `200`. Se va in timeout, il SIAT non risponde al server (come dal workspace a dicembre): fermarsi e
  dirlo a Claude.
- **U5** – [Server, in tmux] scarico (pochi minuti):

  ```bash
  FV_UMBRIA_URL=https://siat.regione.umbria.it/arcgis/rest/services/public/WEBGIS_IMPFER_ETRS89_UTM33N/MapServer .venv/bin/python -m fv_vincoli.regioni.umbria scarica --dest /srv/energia/dati/fv_vincoli > ~/u5.txt 2>&1; tail -20 ~/u5.txt
  ```

  Devono comparire `umb_aree_idonee` (circa 2.900 elementi) e `umb_zone_accelerazione` (circa 2.300).
- **U6** – [Browser] https://eugenio.statocritico.it/fv-vincoli.html, un terreno in un'area industriale umbra (per esempio
  vicino a Terni), «Analizza»: fra le aree idonee «Aree idonee Umbria» con la classe al più «idonea da confermare».

## 4. Poi

- **R4** (Emilia-Romagna): quando finisce, R5 (`grep -c errore /srv/lavoro/fv_vincoli_tmp/er.json` = `0`,
  `er_natura2000.sqlite` presente), R7 nel browser (Verucchio foglio 9 particella 348). R6 (`chown`) a B-fine.
- **S1** (Puglia, 20–60 minuti) e gli incendi della Basilicata (S3 punto 3), dopo R4.
- **B4-bis**: S2 e S3 della Basilicata fra qualche giorno.
- Poi B5, B6, B7 e B-fine (`AGGIORNAMENTO_2026-12-04.md`).

## 5. Certificato del SIAT (pull request #35, `v2026.12.07b`) e strati di rischio mancanti

**U4 del 07/12, 10:54**: dal server `000`. Non è un blocco: il server della Regione non manda il certificato intermedio
«DigiCert Global G2 TLS RSA SHA256 2020 CA1» (lo emette DigiCert, la radice è in certifi). I browser lo scaricano da
soli, `curl` e Python no («unable to get local issuer certificate»). La #35 lo aggiunge al client della fase 18
(`fv_vincoli/certificati/`, verificato con `openssl verify`), con il controllo dei certificati acceso.

**R7 del 07/12 (Verucchio fg. 9 part. 348, 300 kWp)**: P2 PGRA vigente e III ciclo sul 100 %, capacità d'uso classe II,
strade DBTR 14 %, Natura 2000 regionale a 792 m; giudizio «non fattibile» (3.256 m², pezzo utile sotto i 2.000 m²).
**B3 chiusa.** La pagina dice «8 strati non disponibili»: 5 arrivano con B5 o dipendono da ISPRA, ma **vincolo
idrogeologico, incendi EFFIS e SIN non erano in nessun passo della parte B** → passo C4 (B2-bis).

- **C1** – [Browser] Merge della pull request #35: https://github.com/StatoCritico/eugenio/pull/35
- **C2** – [Browser] Release `v2026.12.07b` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07b&target=main&title=v2026.12.07b%20%E2%80%93%20Vincoli%20FV%3A%20certificato%20del%20servizio%20umbro&body=%2A%2AVincoli%20FV%3A%20certificato%20del%20servizio%20umbro%2A%2A%20%2807%2F12%2F2026%2C%20correzione%20interna%2C%20sito%20invariato%29%0A%0A-%20Lo%20scarico%20delle%20aree%20idonee%20dell%27Umbria%20funziona%20anche%20dal%20server%3A%20il%20servizio%20della%20Regione%20non%20manda%20il%20certificato%20intermedio%2C%20che%20ora%20EuGEnio%20aggiunge%20da%20s%C3%A9%20%28il%20controllo%20dei%20certificati%20resta%20acceso%29.%0A%0ADopo%20l%27installazione%3A%20passi%20C1%E2%80%93C3%20di%20AGGIORNAMENTO_2026-12-07.md.
- **C3** – [Server, finestra normale] installazione, poi in tmux di nuovo U4 e U5:

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati && sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
  FV_UMBRIA_URL=https://siat.regione.umbria.it/arcgis/rest/services/public/WEBGIS_IMPFER_ETRS89_UTM33N/MapServer .venv/bin/python -m fv_vincoli.regioni.umbria scarica --dest /srv/energia/dati/fv_vincoli > ~/u5.txt 2>&1; tail -20 ~/u5.txt
  ```

  (`curl` di U4 continua a dare `000`: è normale, il certificato in più lo usa solo la fase 18.)
- **C4 (B2-bis)** – [Server, in tmux] vincolo idrogeologico, incendi EFFIS e regionali (anche la Basilicata del passo
  S3.3), SIN, siti in bonifica:

  ```bash
  .venv/bin/python -m fv_vincoli.strati_rischi scarica --solo vincolo incendi incendi_regionali sin bonifiche --dest /srv/energia/dati/fv_vincoli > ~/b2bis.txt 2>&1; tail -25 ~/b2bis.txt
  ```

Poi S1 (Puglia), B5, B6, B7 e B-fine.

## 6. Strati umbri non trovati (pull request #36, `v2026.12.07c`)

**C3 del 07/12, 11:02**: con la #35 il server raggiunge il SIAT (`/layers?f=json` → 200), ma lo scarico ha risposto
«nessuno strato con ['idone']». In `/layers` il gruppo di ogni strato sta in `parentLayer: {id}`, non in
`parentLayerId` come nell'elenco del servizio: la prova della #34 usava solo il secondo formato. Ora si leggono tutti e
due; nuova prova con la risposta vera del SIAT (`tests/campioni/umbria_siat_layers.json`).

- **C5** – [Browser] Merge della pull request #36: https://github.com/StatoCritico/eugenio/pull/36 e release
  `v2026.12.07c` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07c&target=main&title=v2026.12.07c%20%E2%80%93%20Vincoli%20FV%3A%20strati%20umbri%20riconosciuti&body=%2A%2AVincoli%20FV%3A%20strati%20umbri%20riconosciuti%2A%2A%20%2807%2F12%2F2026%2C%20correzione%20interna%2C%20sito%20invariato%29%0A%0A-%20Lo%20scarico%20delle%20aree%20idonee%20e%20delle%20zone%20di%20accelerazione%20dell%27Umbria%20riconosce%20gli%20strati%20del%20servizio%20regionale%20%28prima%20non%20ne%20trovava%20nessuno%29.%0A%0ADopo%20l%27installazione%3A%20passi%20C5%E2%80%93C6%20di%20AGGIORNAMENTO_2026-12-07.md.
- **C6** – [Server] installazione (finestra normale), poi in tmux lo scarico:

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati && FV_UMBRIA_URL=https://siat.regione.umbria.it/arcgis/rest/services/public/WEBGIS_IMPFER_ETRS89_UTM33N/MapServer .venv/bin/python -m fv_vincoli.regioni.umbria scarica --dest /srv/energia/dati/fv_vincoli > ~/u5.txt 2>&1; tail -20 ~/u5.txt
  ```

  Devono comparire `umb_aree_idonee` (circa 2.900 elementi) e `umb_zone_accelerazione` (circa 2.300). Poi C4 (B2-bis).

## 7. Esiti di C6, U6 e C4; blocchi ArcGIS (pull request #37, `v2026.12.07d`)

- **C6 (Umbria)**: `umb_aree_idonee` 2.886, `umb_zone_accelerazione` 2.294. **U6**: Terni fg. 105 part. 876 (area
  industriale): la riga «Area idonea nella cartografia regionale dell'Umbria» compare, esito «no» perché entro 500 m da
  beni tutelati (art. 11-bis c. 4): la legge nazionale prevale. In Umbria il vincolo idrogeologico resta «non
  disponibile» (la Regione non lo pubblica).
- **C4 (B2-bis)**: vincolo idrogeologico 4.802, incendi EFFIS 13.074, incendi regionali 5.646 (anche Basilicata). **SIN**:
  SDI dell'ISPRA 503 (come il groupware): da riprovare. **Siti in bonifica**: il SIT della Puglia rifiuta i blocchi di
  200 elementi (400) e accetta quelli di 20 → la #37 divide i blocchi rifiutati. Lo stesso server serve il PPTR (S1):
  meglio installare la #37 prima di S1.

- **C7** – [Browser] Merge della pull request #37: https://github.com/StatoCritico/eugenio/pull/37 e release
  `v2026.12.07d` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07d&target=main&title=v2026.12.07d%20%E2%80%93%20Vincoli%20FV%3A%20scarico%20ArcGIS%20a%20blocchi%20pi%C3%B9%20piccoli&body=%2A%2AVincoli%20FV%3A%20scarico%20ArcGIS%20a%20blocchi%20pi%C3%B9%20piccoli%2A%2A%20%2807%2F12%2F2026%2C%20correzione%20interna%2C%20sito%20invariato%29%0A%0A-%20Gli%20strati%20ArcGIS%20che%20rifiutano%20richieste%20troppo%20grandi%20%28siti%20contaminati%20della%20Puglia%29%20si%20scaricano%20a%20blocchi%20pi%C3%B9%20piccoli.%0A%0ADopo%20l%27installazione%3A%20passi%20C7%E2%80%93C8%20di%20AGGIORNAMENTO_2026-12-07.md.
- **C8** – [Server] installazione (finestra normale), poi in tmux i siti in bonifica e la Puglia (S1, 20–60 minuti):

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati
  .venv/bin/python -m fv_vincoli.strati_rischi scarica --solo bonifiche --dest /srv/energia/dati/fv_vincoli > ~/bonifiche.txt 2>&1; tail -5 ~/bonifiche.txt
  .venv/bin/python -m fv_vincoli.regioni.puglia scarica --dest /srv/energia/dati/fv_vincoli > ~/s1.txt 2>&1; grep -c errore ~/s1.txt; tail -25 ~/s1.txt; ls /srv/energia/dati/fv_vincoli/pug_*.sqlite | wc -l
  ```

  Bonifiche: un numero di elementi per `siti_bonifica`. S1: 0 errori, 14 archivi `pug_*`. Il SIN si riprova con
  `--solo sin` quando `https://sdi.isprambiente.it/geoserver/wfs?service=WFS&request=GetCapabilities` risponde 200.

## 8. Siti in bonifica, secondo scaricatore (pull request #38, `v2026.12.07e`)

**C8 del 07/12, 13:07**: con la #37 installata i siti in bonifica hanno dato lo stesso errore: passano da
`scaricatori.geojson_arcgis`, un secondo scaricatore ArcGIS con lo stesso blocco fisso di 200, che la #37 non toccava.
Corretto allo stesso modo. S1 (Puglia) usa `regioni.arcgis_features`, già corretto dalla #37.

- **C9** – [Browser] Merge della pull request #38: https://github.com/StatoCritico/eugenio/pull/38 e release
  `v2026.12.07e` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07e&target=main&title=v2026.12.07e%20%E2%80%93%20Vincoli%20FV%3A%20scarico%20ArcGIS%20a%20blocchi%20pi%C3%B9%20piccoli%20anche%20per%20i%20siti%20in%20bonifica&body=%2A%2AVincoli%20FV%3A%20scarico%20ArcGIS%20a%20blocchi%20pi%C3%B9%20piccoli%20anche%20per%20i%20siti%20in%20bonifica%2A%2A%20%2807%2F12%2F2026%2C%20correzione%20interna%2C%20sito%20invariato%29%0A%0A-%20Anche%20il%20secondo%20scaricatore%20degli%20strati%20ArcGIS%20%28siti%20in%20bonifica%20e%20altri%20strati%20di%20rischio%29%20divide%20le%20richieste%20che%20il%20server%20rifiuta.%0A%0ADopo%20l%27installazione%3A%20passo%20C9%20di%20AGGIORNAMENTO_2026-12-07.md.
  Poi [Server] installazione (finestra normale; **dopo la fine di S1**, che sta lavorando) e in tmux:

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati && .venv/bin/python -m fv_vincoli.strati_rischi scarica --solo bonifiche --dest /srv/energia/dati/fv_vincoli > ~/bonifiche.txt 2>&1; tail -5 ~/bonifiche.txt
  ```

## 9. Siti che non rispondevano: prova del 07/12 e come riprovare

Prova dal server il 07/12 alle 16:50 (si riprova fra qualche giorno o settimana: Paolo). Blocco da rilanciare uguale
(finestra normale, fuori da tmux, al massimo qualche minuto):

```bash
cd /tmp
prova() { printf '%-14s ' "$1"; curl -s -o /dev/null -m 60 -w '%{http_code}  %{time_total}s  %{size_download} byte\n' "$2" || echo "nessuna risposta"; }
prova EEA_N2K    "https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natura2000_p_2024_v01_r00/"
prova EEA_NatDA  "https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natda-poly_p_2025-2026_v24_r00/"
prova ISPRA_SIN  "https://sdi.isprambiente.it/geoserver/wfs?service=WFS&request=GetCapabilities&version=2.0.0"
prova ISPRA_suolo "https://groupware.sinanet.isprambiente.it/uso-copertura-e-consumo-di-suolo/library/consumo-di-suolo"
prova BAS_ppr    "http://rsdi.regione.basilicata.it/rbgeoserver2016/ppr/ows?service=WFS&request=GetCapabilities&version=2.0.0"
prova BAS_sin    "http://rsdi.regione.basilicata.it/rbgeoserver2016/sin/ows?service=WFS&request=GetCapabilities&version=2.0.0"
prova BAS_suolo  "http://rsdi.regione.basilicata.it/rbgeoserver2016/carte_suolo/ows?service=WFS&request=GetCapabilities&version=2.0.0"
prova BAS_fuoco  "http://rsdi.regione.basilicata.it/rbgeoserver2016/aree_percorse_dal_fuoco/ows?service=WFS&request=GetCapabilities&version=2.0.0"
```

| Sito | 07/12, 16:50 | Quando risponde 200 |
|---|---|---|
| EEA WebDAV | 503 (pagina di manutenzione, 187 KB) | V12 di `AGGIORNAMENTO_2026-12-04.md` (Natura 2000 e aree protette al posto dei ripieghi) |
| ISPRA SDI | 503 | `strati_rischi scarica --solo sin` (chown ubuntu prima, 1000:1000 dopo) |
| ISPRA groupware | 404 (area tolta) | V13 `suolo_consumato` e scarico della fase 16; in alternativa gli zip di `sdi.isprambiente.it/download_ogc/cs/` indicati nei metadati INSPIRE, quando quel server torna |
| RSDI Basilicata | http: nessuna risposta in 60 s; **https: 200** | sezione 10 (#39), poi S2/S3 (11 strati `bas_*`) |

**Basilicata**: risolto alle 16:58 (era solo http contro https): sezione 10.

## 10. Basilicata in https (pull request #39, `v2026.12.07f`)

**07/12, 16:58**: dal PC la RSDI risponde; le sue capabilities indicano gli indirizzi in **https**. Dal server: http
nessuna risposta in 60 s, **https 200 in 0,2 s** (capabilities 124 KB, 5 elementi delle zone umide 236 KB). La #39 porta
in https tutti gli indirizzi della RSDI nella fase 18 (`regioni/basilicata.py`, `registro.toml`, `strati_rischi.py`).

- **BA1** – [Browser] Merge della pull request #39: https://github.com/StatoCritico/eugenio/pull/39 e release
  `v2026.12.07f` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.07f&target=main&title=v2026.12.07f%20%E2%80%93%20Vincoli%20FV%3A%20RSDI%20della%20Basilicata%20in%20https&body=%2A%2AVincoli%20FV%3A%20RSDI%20della%20Basilicata%20in%20https%2A%2A%20%2807%2F12%2F2026%2C%20correzione%20interna%2C%20sito%20invariato%29%0A%0A-%20Gli%20strati%20della%20Regione%20Basilicata%20%28Piano%20paesaggistico%2C%20SIN%2C%20capacit%C3%A0%20d%27uso%20dei%20suoli%2C%20aree%20percorse%20dal%20fuoco%29%20si%20leggono%20in%20https%3A%20in%20http%20il%20servizio%20regionale%20non%20risponde%20al%20server.%0A%0ADopo%20l%27installazione%3A%20passi%20BA1%E2%80%93BA3%20di%20AGGIORNAMENTO_2026-12-07.md.
- **BA2** – [Server, finestra normale] installazione:

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  Ultima riga: `v2026.12.07f`.
- **BA3** – [Server, in tmux] S2/S3, gli strati della Basilicata (da qualche minuto a mezz'ora: i boschi sono grandi):

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati && sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
  .venv/bin/python -m fv_vincoli.regioni.basilicata scarica --dest /srv/energia/dati/fv_vincoli > ~/bas.txt 2>&1; grep -c errore ~/bas.txt; tail -25 ~/bas.txt; ls /srv/energia/dati/fv_vincoli/bas_*.sqlite | wc -l
  sudo chown -R 1000:1000 /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
  ```

  Atteso: 0 errori e 11 archivi `bas_*` (mandare a Claude l'uscita). Poi nel browser un terreno in Basilicata (per
  esempio nella piana di Metaponto) con «Analizza»: le righe regionali della Basilicata non sono più «non disponibile».
