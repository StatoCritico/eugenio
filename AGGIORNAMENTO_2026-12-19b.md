# Aggiornamento del 19/12/2026 b – impianti esistenti da Arpae e RSE, condotte, rete a 5 m

Richiesta di Paolo del 19/12 alle 12:34: verificare Atlaimpianti, rifare i bacini a 5 m, cercare fonti dei piccoli
impianti. Risultati:

- **Atlaimpianti del GSE**: ancora «attualmente non disponibile poiché in fase di aggiornamento» (pagina
  https://www.gse.it/dati-e-scenari/atlaimpianti, letta il 19/12 alle 12:35).
- **RSE, Atlante Integrato** (https://atlanteintegrato.rse-web.it, indicato da Paolo): strato WFS
  `new_atlante_integrato:impianti_idroelettrici_2024`, **1.263 impianti** in tutta Italia (dati al 31/12/2024; 505 sotto
  1 MW; Piemonte 328, Lombardia 327, Veneto 93, Trentino-Alto Adige 86, Emilia-Romagna 33), potenza, salto, portata,
  tipo, turbina, asta; **CC BY 4.0** (scheda dei metadati var_id=306). Nuova fonte `rse`, senza concessionari.
- **RESTOR Hydro** (eref-europe.org, indicato da Paolo): oltre 50.000 siti abbandonati o potenziali di piccolo idro
  nell'UE, solo come mappa (restor.eref-europe.org), senza licenza né scarico dichiarati: non usato.
- **Arpae Emilia-Romagna, Osservatorio energia**: servizio ArcGIS REST
  https://servizi-gis.arpae.it/server/rest/services/Geoportal/ENERGIAImpianti/MapServer, gruppo «Impianti idroelettrici»:
  **240 impianti** (235 attivi, anni fino al 2025, 162,9 MW di potenza nominale di concessione; potenza installata, salto,
  portata media e massima, producibilità, corso d'acqua, codice pratica, codice GSE) e **281 derivazioni** (279
  assentite; corpo idrico e scadenza), 254 condotte. Stesso contenuto del dataset «ENERGIA: Impianti idroelettrici –
  aggiornamento 2020» del catalogo regionale minERva, **CC BY 4.0** (il dataset non è più nel nuovo dati.arpae.it).
  Con 240 impianti contro i 225 di Terna la copertura dell'Emilia-Romagna passa dal 24 % a circa il 100 %.
  EuGEnio **non tiene i titolari** (TITOLARE degli impianti, NOME delle derivazioni: anche ditte individuali).

Cosa cambia nel codice (fase 19, sito):

- nuove fonti `rse` (`impianti --rse scarica`) e `arpae_er` (`impianti --arpae-er scarica`), Arpae prima nella priorità della fusione; le
  prese sono collegate alla centrale con il codice pratica (risalita dei tratti sottesi);
- **condotte Arpae** (strato 7, richiesta di Paolo delle 13:11 «integra i dati arpae»): 253 condotte su 254 agganciate alla
  presa della stessa pratica (lunghezza mediana 372 m, massima 11,8 km); in mappa con «Tratti sottesi», tratteggiate;
  restano fuori dal controllo H3 (non sono tratti di fiume);
- **strato «Tratti sottesi» vuoto da sempre** (il server trattava la chiave dell'impianto come un dizionario: ogni tratto
  finiva nell'eccezione): corretto, con una prova;
- attribuzioni di pagina, immagine e relazione con RSE e Arpae;
- comando `rete`: `--celle-max N` (limite della finestra per questa corsa) e `--rifai-oltre 5` (toglie dall'archivio di
  lavoro i bacini fatti a passo > 5 m e li rifà; gli altri 21 restano);
- Sitografia con la voce Arpae (CC BY 4.0), Novità, file per gli agenti; sito `?v=20261219b`.

Pull request: **#70** – https://github.com/StatoCritico/eugenio/pull/70 · release **`v2026.12.19b`** · sito
**`?v=20261219b`**. Prove: fase 19 90 (campioni veri dei servizi Arpae, condotte comprese, e RSE; rifacimento dei bacini), fase 4 558,
fase 5 69 + 9 nel browser.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/70 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.19b&target=main&title=v2026.12.19b+%E2%80%93+Opportunit%C3%A0+idroelettriche%3A+impianti+esistenti+dell%27Emilia-Romagna+dall%27Osservatorio+energia+regionale&body=Opportunit%C3%A0+idroelettriche%3A+impianti+esistenti+dell%27Emilia-Romagna+dall%27Osservatorio+energia+regionale%0A%0AMigliorato%0A-+Rinnovabili+%E2%80%BA+Opportunit%C3%A0+idroelettriche%3A+in+Emilia-Romagna+gli+impianti+gi%C3%A0+esistenti+vengono+dall%27Osservatorio+energia+dell%27Emilia-Romagna+%28240+impianti+con+potenza%2C+salto+e+portate%2C+e+le+loro+derivazioni%29%3A+i+tratti+gi%C3%A0+sfruttati+si+riconoscono+molto+meglio.%0A-+In+tutta+Italia+si+aggiungono+gli+impianti+idroelettrici+dell%27Atlante+Integrato+di+RSE+%281.263+impianti%2C+met%C3%A0+sotto+1+MW%29.%0A-+Con+%C2%ABTratti+sottesi%C2%BB+la+mappa+mostra+anche+le+condotte+forzate+delle+centrali+emiliano-romagnole%2C+tratteggiate.%0A-+Lo+strato+dei+tratti+sottesi+restava+vuoto%3A+ora+si+vede.%0A-+La+rete+dei+fiumi+dei+bacini+pi%C3%B9+grandi+dell%27Emilia-Romagna+%C3%A8+ricalcolata+alla+piena+risoluzione+del+rilievo+%285+m%29.%0A%0ASito+%3Fv%3D20261219b+%E2%80%93+pull+request+%2370.
3. **[Server]** Aggiornamento:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.19b installata`, `Sito aggiornato a ?v=20261219b`.
4. **[Server] Impianti con Arpae e RSE** (2–5 minuti; stesse fonti di ieri più Arpae e RSE):
   ```bash
   sudo chown -R ubuntu:ubuntu /srv/energia/dati/idro && cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro impianti --arpae-er scarica --rse scarica --jrc scarica --gem-archivio /srv/energia/dati/fv_vincoli/gem_impianti.sqlite --osm /srv/lavoro/idro_tmp/fonti/osm_idro.json --iarhp /srv/lavoro/idro_tmp/fonti/iarhp --polimi /srv/lavoro/idro_tmp/fonti/polimi --regioni /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp > /srv/lavoro/idro_tmp/impianti.json 2> /srv/lavoro/idro_tmp/impianti.log; grep -E "arpae_er|rse:|ERROR|Traceback" /srv/lavoro/idro_tmp/impianti.log; .venv/bin/python -m idro impianti-copertura 2>/dev/null | python3 -c "import json,sys; [print(r['regione'], r['localizzati'], '/', r['terna'], r['sufficiente']) for r in json.load(sys.stdin)]"
   ```
   Atteso: `arpae_er: impianti 240 elementi`, `derivazioni 281`, `condotte 254`, `253 condotte agganciate su 254`, `{'centrale': 240, 'presa': 281}`, `rse: 1263
   impianti` e per l'Emilia-Romagna una copertura vicina o sopra il 100 % (`sufficiente: True`).
5. **[Server] Memoria libera** prima della rete a 5 m:
   ```bash
   free -g | head -2
   ```
   Con `available` ≥ 6 GB va bene `--celle-max 160000000` (≈ 4 GB per il bacino più grande). Con meno, scrivi
   `--celle-max 100000000` nel comando sotto (≈ 2,5 GB: qualche bacino resterà a 10 m).
6. **[Server] Rete a 5 m** dei bacini fatti a passo più largo, in tmux (alcune ore: 29 bacini, 4 volte più celle):
   ```bash
   tmux new -s idro-rete5
   ```
   ```bash
   cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro rete --regione emilia-romagna --hydrobasins /srv/lavoro/idro_tmp/fonti/hybas/hybas_eu_lev08_v1c.shp --confine /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp --confine-dove "COD_REG = 8" --reticolo /srv/lavoro/idro_tmp/fonti/reticolo_er/idrografia.shp --corpi-idrici /srv/lavoro/idro_tmp/fonti/ci_er/CI_fluviali_sintesi.gdb --celle-max 160000000 --rifai-oltre 5 > /srv/lavoro/idro_tmp/rete_er_5m.json 2> /srv/lavoro/idro_tmp/rete_er_5m.log; tail -3 /srv/lavoro/idro_tmp/rete_er_5m.log; cat /srv/lavoro/idro_tmp/rete_er_5m.json
   ```
   Staccati con **Ctrl+b d**. Avanzamento da fuori: `grep -c "INFO idro.rete: bacino" /srv/lavoro/idro_tmp/rete_er_5m.log`
   (arriva a 29) e `grep -E "passo (10|20|40) m" /srv/lavoro/idro_tmp/rete_er_5m.log | wc -l` (dovrebbe restare 0).
   Se compare `Killed` (memoria finita): rilancia lo stesso comando con `--celle-max 100000000`, riparte dai bacini
   mancanti.
   Atteso alla fine: `"tolti_per_rifarli": 29`, `"mancano": 0` e l'archivio riscritto.
7. **[Server]** Archivi ai container e riavvio (dopo il passo 6; il passo 4 da solo si vede anche subito con lo stesso
   comando):
   ```bash
   sudo chown -R 1000:1000 /srv/energia/dati/idro && cd ~/energia/fase4-server && docker compose restart api worker
   ```
8. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/idro.html → **Bardi** → **Analizza**: nella tabella
   «Copertura dei dati sugli impianti» sopra il 70 %; le alternative sul Ceno vicino a impianti Arpae (es. Bardi/Pione
   sul Ceno, codice pratica PRPPA2437) diventano «tratto già sotteso» o «impianto vicino»; H3 non più «condiziona» per la
   sola copertura. Con **Tratti sottesi** acceso (zoom 11 o più) compaiono i tratti sottesi e, tratteggiate, le
   condotte. In **Sitografia** le voci «RSE – Atlante Integrato, impianti idroelettrici» e «Arpae Emilia-Romagna –
   Impianti idroelettrici».
9. **[PC] Clone allineato**: in `C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio`
   ```powershell
   git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
