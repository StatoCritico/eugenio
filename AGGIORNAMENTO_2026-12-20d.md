# Aggiornamento del 20/12/2026 d – catasti regionali delle derivazioni idroelettriche

Richieste di Paolo del 20/12: alle 11:01 «avvia l'integrazione di tutti i catasti regionali, tutti insieme in un'unica
pull»; alle 11:05 «la pagina mostra al massimo il 100 % di impianti identificati quando il numero di quelli trovati supera
quello che c'è su Terna».

## Contenuto

- **Catasti regionali** (fase 19, cartella nuova `idro/catasti/`, un modulo per fonte con lo stesso contratto; lavoro di
  quattro agenti in parallelo, scarichi provati dal vero il 20/12; ricerca delle fonti in
  `documenti/DERIVAZIONI_REGIONALI_2026-12-19.md`). Solo uso idroelettrico, una centrale per pratica (alla restituzione se
  c'è), prese collegate verso valle (servono ai tratti sottesi), potenza di concessione in `potenza_concessione_kw`; **mai
  titolari, codici fiscali, riferimenti catastali** (le prove li cercano negli elementi):

  | Fonte | Licenza | Elementi (20/12) |
  |---|---|---|
  | Bolzano, Derivazioni (`cat_bolzano`) | CC0 1.0 | 941 centrali, 1.043 prese, 14 restituzioni in più; salto per 800 |
  | Trento, Grandi derivazioni + PUP P017 (`cat_trento`) | CC BY 4.0 | 48 centrali (33 con potenza), 204 prese, 416 condotte |
  | Veneto, PTRC 2020 (`cat_veneto`) | IODL 2.0 | 17 centrali > 10 MW (821,5 MW) |
  | Friuli Venezia Giulia, catasto delle utilizzazioni d'acqua (`cat_fvg`) | IODL 2.0 (*) | 446 centrali, 281 prese, 247 restituzioni |
  | Liguria, M1916 (`cat_liguria`) | CC BY 4.0 | 254 centrali, 315 prese |
  | Piemonte, SIRI (`cat_piemonte`) | CC BY 4.0 | 1.052 centrali, 1.324 prese (scarico ~4 minuti) |
  | Città metropolitana di Milano (`cat_milano`) | CC0 1.0 | 16 centrali, 21 prese |
  | Toscana, BDSRI (`cat_toscana`) | CC BY 4.0 | 33 centrali e 10 mulini (Massa-Carrara, dati 2007) |
  | Calabria, Derivazioni superficiali (`cat_calabria`) | CC BY 4.0 | 26 centrali, 19 prese |

  (*) FVG: il metadato del dataset dice «Non indicato», il catalogo IRDAT dichiara la IODL 2.0 come licenza standard della
  Regione (D.G.R. 2626/2014): applicata come per il PPR del FVG (decisione del 18/12). Conferma da chiedere a
  irdat@regione.fvg.it. **Non integrati**: Basilicata (nessuna licenza dichiarata per i due strati), Valle d'Aosta
  (servizio con token, senza pratica né potenza), Lombardia e Veneto piccole derivazioni (non pubblici).
  Opzione nuova `impianti --catasti tutti` (solo licenze confermate; `--catasti nome` per sceglierli, `nome=file.json` da
  file); un catasto che non risponde si salta con un avviso.
- **Fusione**: due centrali della stessa fonte con pratiche diverse non si fondono più (in Calabria 26 centrali
  diventavano 21 per la somiglianza dei nomi); priorità in `regole.toml` con Arpae e i catasti prima (Arpae e RSE prima
  mancavano dall'elenco e finivano in fondo).
- **Copertura al più 100 %** nella risposta (`sfruttamento.copertura`), nella pagina e nella relazione.
- Attribuzioni: pagina, immagine, Sitografia (una voce per catasto), fonti della relazione con l'attribuzione
  dell'archivio degli impianti com'è stato costruito.

Pull request: **#75** – https://github.com/StatoCritico/eugenio/pull/75 · release **`v2026.12.20d`** · sito
**`?v=20261220b`**. Prove: fase 19 152, fase 4 576, fase 5 69 + 10 nel browser.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/75 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.20d&target=main&title=v2026.12.20d+%E2%80%93+Opportunit%C3%A0+idroelettriche%3A+impianti+e+derivazioni+dai+catasti+regionali&body=Opportunit%C3%A0+idroelettriche%3A+impianti+e+derivazioni+dai+catasti+regionali%0A%0AMigliorato%0A-+Rinnovabili+%E2%80%BA+Opportunit%C3%A0+idroelettriche%3A+impianti+e+derivazioni+esistenti+anche+dai+catasti+regionali+delle+concessioni+di+Bolzano%2C+Trento%2C+Veneto%2C+Friuli+Venezia+Giulia%2C+Liguria%2C+Piemonte%2C+Toscana%2C+Calabria+e+della+Citt%C3%A0+metropolitana+di+Milano+%28titolari+non+riportati%29.%0A-+Con+le+centrali+piccole+censite+i+tratti+gi%C3%A0+sfruttati+si+riconoscono+meglio%2C+e+la+copertura+dei+dati+sugli+impianti+sale+in+pi%C3%B9+regioni.%0A-+La+copertura+dei+dati+sugli+impianti+si+ferma+al+100+%25%2C+anche+quando+gli+impianti+localizzati+sono+pi%C3%B9+di+quelli+contati+da+Terna.%0A%0ASito+%3Fv%3D20261220b+%E2%80%93+pull+request+%2375.
3. **[Server]** Aggiornamento:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.20d installata`, `Sito aggiornato a ?v=20261220b`.
4. **[Server] Impianti con Arpae, catasti e RSE** (circa 10 minuti, il Piemonte da solo ~4):
   ```bash
   sudo chown -R ubuntu:ubuntu /srv/energia/dati/idro && cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro impianti --arpae-er scarica --catasti tutti --rse scarica --jrc scarica --gem-archivio /srv/energia/dati/fv_vincoli/gem_impianti.sqlite --osm /srv/lavoro/idro_tmp/fonti/osm_idro.json --iarhp /srv/lavoro/idro_tmp/fonti/iarhp --polimi /srv/lavoro/idro_tmp/fonti/polimi --regioni /srv/lavoro/idro_tmp/fonti/Reg01012026_g/Reg01012026_g_WGS84.shp > /srv/lavoro/idro_tmp/impianti.json 2> /srv/lavoro/idro_tmp/impianti.log; grep -E "catasto|arpae_er:|rse|WARNING|Traceback|Error" /srv/lavoro/idro_tmp/impianti.log | tail -25; ls -l /srv/energia/dati/idro/impianti.sqlite
   ```
   Atteso: una riga `catasto <nome>: N elementi` per bolzano, trento, veneto, fvg, liguria, piemonte, milano, toscana e
   calabria, nessun `Traceback`, `impianti.sqlite` con la data di oggi. Un `WARNING … catasto <nome> non letto` vuol dire che
   quel servizio non ha risposto: gli altri sono dentro; manda a Claude la riga.
5. **[Server]** Copertura per regione:
   ```bash
   cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro impianti-copertura 2>/dev/null | python3 -c "import json,sys; [print(r['regione'], r['localizzati'], '/', r['terna'], r['sufficiente']) for r in json.load(sys.stdin)]"
   ```
   Atteso: valori più alti di stamattina in Trentino-Alto Adige, Friuli Venezia Giulia, Liguria, Piemonte, Veneto,
   Lombardia, Toscana e Calabria.
6. **[Server]** Archivi ai container e riavvio:
   ```bash
   sudo chown -R 1000:1000 /srv/energia/dati/idro && cd ~/energia/fase4-server && docker compose restart api worker
   ```
7. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/idro.html:
   - **Bardi** → **Analizza**: «Copertura dei dati sugli impianti» **100 %** (non più 105 %);
   - sposta la mappa sulla Val d'Ossola (Premia, VB) a zoom 12 o più con **Impianti esistenti** acceso: i punti del
     catasto piemontese (l'analisi resta solo in Emilia-Romagna, dove c'è la rete dei fiumi);
   - **Sitografia**: le voci dei nove catasti.
8. **[PC] Clone allineato**: in `C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio`
   ```powershell
   git checkout main; git pull --ff-only
   ```
