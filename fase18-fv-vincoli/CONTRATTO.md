# Fase 18 – Valutazione vincoli per fotovoltaico a terra: contratto comune (30/11/2026)

Richiesta di Paolo del 30/11/2026, 18:21: l'utente inserisce i dati catastali di un terreno (o lo sceglie sulla mappa),
indica una **potenza di riferimento** e ottiene tutte le analisi di un primo controllo dei vincoli per un impianto FV a
terra o agrivoltaico, poi **visualizza e scarica una relazione di fattibilità** (PDF). Con potenza < 1 MWp compare la
casella **CER**: se spuntata si valutano automaticamente le **aree idonee** e l'area convenzionale del GSE.

Riferimenti da cui nasce: post del «Radar GIS» (censimento degli impianti FV già realizzati entro 30 km, distanza,
superficie, potenza stimata dalla superficie: impatti cumulativi) e webinar «Analisi vincolistica in QGIS per impianti
fotovoltaici e agrivoltaici» (GIS specialist, 25/11/2026: quali vincoli verificare, come misurarli sulla particella,
quali superfici restano utilizzabili).

Questo file è il **contratto tra gli agenti** che lavorano in parallelo: chi lo cambia lo dice nel suo resoconto.

## 1. Dove sta cosa

| Cosa | Dove |
|---|---|
| Pacchetto Python della fase | `fase18-fv-vincoli/fv_vincoli/` (`python -m fv_vincoli …`) |
| Registro degli strati | `fase18-fv-vincoli/fv_vincoli/registro.toml` (una tabella `[[strato]]` per strato) |
| Regole delle aree idonee | `fase18-fv-vincoli/fv_vincoli/regole_idonee.toml` |
| Archivi sul server | `/srv/energia/dati/fv_vincoli/<id>.sqlite` (`C.DATI / "fv_vincoli"`); temporanei in `/srv/lavoro/fv_vincoli_tmp` cancellati alla fine |
| Rotte | `fase4-server/servizio/fv_vincoli.py`, `router = APIRouter(prefix="/api/fv-vincoli")`, limite per IP `fv_vincoli` |
| Pagina | `fase5-sito/sito/fv-vincoli.html` + `fv_vincoli.js` (Fotovoltaico, dopo «CER – Sviluppo impianti FV», sperimentale) |
| Prove | `fase18-fv-vincoli/tests/`, `fase4-server/tests/test_fv_vincoli*.py`, `fase5-sito/tests/test_fv_vincoli*.py` |
| Esempi sintetici (mai dati veri con licenza chiusa) | `fase18-fv-vincoli/tests/campioni/` |

Gli archivi si **costruiscono sull'host** con il venv della fase 18 (può usare pyogrio/geopandas); l'api li **legge** con
`sqlite3` + `shapely` + `pyproj` (già nell'immagine dell'api: **niente GDAL, niente geopandas nell'api**).

## 2. Formato di ogni archivio `<id>.sqlite`

```sql
CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);   -- id, nome, fonte, url, licenza, attribuzione, anno, edizione,
                                                            -- copertura, data_costruzione, n_elementi, versione_formato=1
CREATE TABLE elementi (id INTEGER PRIMARY KEY, wkb BLOB NOT NULL, nome TEXT, tipo TEXT, attributi TEXT);  -- attributi JSON
CREATE VIRTUAL TABLE elementi_rt USING rtree(id, minx, maxx, miny, maxy);
```

- Geometrie in **WKB, EPSG:4326** (lon, lat), già riparate (`make_valid`), poligoni grandi **spezzati** in pezzi (es. griglia
  di 0,05°) perché la ricerca per riquadro resti veloce; `nome` e `tipo` leggibili per la relazione.
- Scrittura sicura: file temporaneo nella stessa cartella e `os.replace`.
- Funzione comune (in `fv_vincoli/archivio.py`, la scrive l'agente E ma tutti la possono usare/importare):
  `scrivi_archivio(percorso, info: dict, elementi: Iterable[(geom_shapely_4326, nome, tipo, attributi_dict)])` e
  `cerca(percorso, bbox_4326) -> list[(geom, nome, tipo, attributi)]`.
- Calcoli di aree e distanze in **EPSG:3035** (ETRS89-LAEA), con `pyproj.Transformer(..., always_xy=True)`.

## 3. Registro degli strati (`registro.toml`)

```toml
[[strato]]
id = "natura2000"                    # nome del file <id>.sqlite
nome = "Rete Natura 2000 (SIC, ZSC, ZPS)"
gruppo = "ambiente"                  # ambiente | paesaggio | beni_culturali | rischi | suolo | idonee | cumulo | rete | sole
effetto = "esclude"                  # esclude | condiziona | segnala | idonea | informa
norma = "Dir. 92/43/CEE e 2009/147/CE; D.Lgs. 190/2024 art. 11-bis …"   # riferimento breve, verificato
fascia_m = 0                         # fascia di rispetto attorno all'elemento (0 = solo sovrapposizione)
vicino_m = 3000                      # entro questa distanza l'esito è «vicino» (segnalato, non escluso)
fonte = "MASE"
url = "https://…"
licenza = "CC BY 4.0"
attribuzione = "…"
copertura = "nazionale"              # nazionale | <regione>
mostrabile = true                    # false se la licenza non permette di mostrare/servire le geometrie
modulo = "strati_ambiente"           # modulo che lo scarica e costruisce
note = "…"
```

Campi aggiunti il 01–02/12/2026 (proposte degli agenti delle tappe e delle decisioni, accolte il 02/12/2026):

```toml
origine_effetto = "legge"            # legge | decisione (D17): l'effetto della lettura «norma» è imposto dalla legge o è una
                                     # decisione di Paolo/EuGEnio (modificabile in «Personalizza» fino al minimo di legge)
effetto_legge = "condiziona"         # facoltativo: minimo di legge più lieve dell'effetto «norma» (es. Natura 2000, V5)
norma_effetto = "D.P.R. 357/1997 art. 5"   # facoltativo: norma del minimo di legge (altrimenti vale `norma`)
regione = "Puglia"                   # strato regionale: solo per i terreni di quella regione (tappa 3b)
sostituisce = ["paesaggio_136"]      # strati nazionali che lo strato regionale sostituisce dentro la regione
valore_legale = "ufficiale (vigente)"  # ufficiale | adottato, in salvaguardia | ricognitivo | tecnico … (pagina, relazione
                                       # e Allegato 1; senza il campo valgono le regole [[valore_legale]] di allegati.toml)
fonte_altrove = "…"                    # facoltativo (02/12/2026): testo della fonte da citare fuori dalle regioni coperte
                                       # (allegato 2 e «Fonti e attribuzioni» non citano fonti di altre regioni)
```

Licenze chiuse o non dichiarate: `mostrabile = false`, si usano solo per le elaborazioni (decisione del 20/11 per Terna, del
24/11 per AGREA), e la relazione cita la fonte. Mai geometrie con licenza chiusa nel repository o nelle risposte.

## 4. Esito di uno strato (JSON restituito dall'analisi)

```json
{"strato": "natura2000", "nome": "Rete Natura 2000 (SIC, ZSC, ZPS)", "gruppo": "ambiente", "effetto": "esclude",
 "esito": "interferenza",            // interferenza | fascia | vicino | nessuna | non_disponibile
 "area_m2": 1234.5, "quota": 0.12,   // parte del terreno coperta (con la fascia, se c'è)
 "distanza_m": 0,                    // distanza minima dal terreno (0 se si sovrappone)
 "elementi": [{"nome": "IT4090001 Onferno", "tipo": "ZSC", "distanza_m": 0, "area_m2": 1234.5}],   // al più 10
 "norma": "…", "fonte": "MASE", "licenza": "CC BY 4.0", "anno": "2025", "nota": "…"}
```

Chiavi aggiunte il 02/12/2026 (D17): `origine_effetto`, `effetto_legge`, `norma_legge` nell'esito pubblico (minimo di legge
dello strato o dell'esito, per il lucchetto della pagina) e la chiave privata `_geom_legge` (parte esclusa per legge quando
il minimo di legge dipende dagli elementi trovati, es. UCP del PPTR: doline e reticolo RER per decisione, gli altri
contesti per legge). Un esito può avere anche `valore_legale` e `mostrabile` (moduli regionali), letti dagli allegati.

Ogni modulo di gruppo espone:

```python
def valuta(terreno, ctx) -> list[dict]   # terreno: shapely (Multi)Polygon EPSG:4326; ctx: dict (vedi § 5)
```

Se l'archivio manca sul server l'esito è `non_disponibile` con la nota «archivio non ancora preparato sul server»: la pagina
e la relazione lo dicono, **non** lo trattano come «nessun vincolo».

## 5. Contesto (`ctx`) e analisi complessiva

```python
ctx = {"dati": Path, "potenza_kwp": float, "cer": bool, "agrivoltaico": bool, "comune_istat": "099014",
       "regione": "Emilia-Romagna", "centroide": (lon, lat), "superficie_m2": float}
```

Chiavi aggiunte il 30/11 sera (agente E, decisioni di Paolo): `fasce_km`, `lettura`, `soglia_pendenza_norma_pct` (20),
`soglia_pendenza_prudente_pct` (15), `soglia_pendenza_pct` (solo se l'utente cambia la soglia della lettura scelta),
`sin_idonei` (bool, predefinito true), `cabine` (elenco {lon, lat, nome, codice_cp, area_gse, gestore} per `cumulo.cumulo`).
Un esito può avere, oltre a `_geom`, la chiave privata `_geom_prudente` (parte coperta nella lettura «prudente»).
Chiavi aggiunte il 02/12/2026: `fascia_strade_senza_classifica_m` (D13, predefinita 20, 0–100: fascia delle strade DBTR
senza classifica, parametro dell'utente), `effetti_utente` (tappa 5, scelte dell'analista).

`fv_vincoli/analisi.py` (agente E): `analizza(terreno, potenza_kwp, cer, agrivoltaico, dati) -> dict` chiama tutti i
moduli, poi `idonee.classifica(esiti, ctx)` (agente C) e `cumulo.radar(terreno, ctx)` (agente D), e calcola:

- **superficie utilizzabile** = terreno − parti con effetto `esclude` (con fasce) − margine perimetrale (predefinito 5 m);
- **potenza installabile** sulla superficie utilizzabile (1,4 ha/MWp a terra, 2,5 ha/MWp agrivoltaico, come la pagina CER,
  modificabili) e confronto con la potenza di riferimento (basta / non basta / quanta superficie serve);
- **giudizio sintetico**: «fattibile», «fattibile con condizioni», «critico», «non fattibile», con i motivi in elenco.

Risposta di `POST /api/fv-vincoli/analisi`:
`{"terreno": GeoJSON, "superficie_m2", "utilizzabile_m2", "potenza_kwp", "potenza_installabile_kwp", "giudizio", "motivi": [...],
 "esiti": [esito…], "idoneita": {...}, "cumulo": {...}, "rete": {...}, "sole": {...}, "fonti": [...], "versione": "…"}`

Dal 02/12/2026 (D9) la risposta ha anche `allegati` = `fv_vincoli.allegati.allegati(esito, strati)`:
`{"versione", "regione", "legislazione": {"titolo", "regione", "specifica", "modulo", "verificata", "affidabilita",
"autorita_bacino", "voci": [{"tema", "testo"}], "note", "collegamenti", "cartografie": [{"classe", "spiegazione", "regole",
"strati": [{"strato", "nome", "dettaglio", "trovato"}]}], "nazionale": {...}}, "verifiche": {"titolo", "introduzione",
"voci": [{"id", "categoria", "categoria_nome", "voce", "motivo", "chi", "rif", "strati"}], "categorie", "in_ogni_caso"},
"licenze": {"titolo", "licenza", "asterisco", "testo_licenza", "mostrati": [{"licenza", "fonti"}], "aggregati": [{"strato",
"nome", "licenza", "motivo"}], "non_mostrati": [{"strato", "nome", "licenza", "motivo", "esito", "trovato"}], "note"}}`.
Testi e voci in `fv_vincoli/allegati.toml` (una voce `[[regione]]` per regione, voci `[[verifica]]` con le condizioni
`quando`); nessuna geometria, nessun dato GME/EEX.

Dal 10/12/2026 (richiesta di Paolo; solo presentazione e calcoli nuovi, regole dei vincoli invariate) la risposta ha anche:
`scheda` = `{"norma": [...], "prudente": [...]}` (`analisi.scheda_riassuntiva`: otto temi `{id, tema, classe, classe_testo,
frase}` con le classi delle aree idonee), `pendenza` (`sole.pendenza`: quota e pendenza media, superficie per fasce
0–5/5–10/10–15/15–20/oltre 20 % più i confini delle soglie scelte, parte oltre la soglia di ciascuna lettura), `sole` con
la producibilità dallo storico giornaliero del comune (ERA5, ultimi 10 anni, 30° sud, perdite 14 %: `sole.da_era5`) e la
`nota` «stima indicativa», e in `allegati` la chiave `rischi` (Allegato 4 – Registro dei rischi: `{titolo, introduzione,
nessuno, lettura, righe, letture}`, righe `{strato, rischio, fonte, licenza, norma, effetto, effetto_testo, condizione, chi,
ufficio, ufficio_nome, in_allegato_2}`; condizioni in `[[condizione]]` di `allegati.toml`).

## 6. Aree idonee (agente C) – `idonee.classifica(esiti, ctx) -> dict`

```json
{"regime": "ordinario|aree_idonee|cer", "classe": "idonea|non_idonea|ordinaria|da_verificare",
 "criteri": [{"codice": "art.11-bis c.1 lett. x", "testo": "…", "soddisfatto": true, "misura": "distanza 230 m da autostrada"}],
 "procedura": "PAS | AU | DILA | …", "agricolo": {...}, "nota": "…"}
```

Con `cer = true` e potenza < 1 MWp la classificazione si fa **sempre** e compare in evidenza; senza CER compare comunque
come informazione. Le regole stanno in `regole_idonee.toml` (nazionali + regionali), con la fonte normativa e la data di
verifica di ogni regola.

## 7. Cumulo (agente D) – `cumulo.radar(terreno, ctx, raggio_km=30) -> dict`

(30/11 sera: si usano `cumulo.cumulo(terreno, ctx, fasce_km)` e `cumulo.strato_mappa(terreno, ctx, fasce_km)`; l'analisi li
legge con l'adattatore `intorno.da_cumulo_d` e la rotta `POST /api/fv-vincoli/impianti`.)

Impianti FV a terra **già realizzati** entro il raggio (archivio `impianti_fv.sqlite`: poligoni da TZ-SAM CC BY 4.0 e
OpenStreetMap ODbL, uniti e senza doppioni), con distanza, superficie e potenza stimata dalla superficie; conteggi e somme
per fascia (1, 3, 5, 10, 20, 30 km); se disponibili, progetti in iter per comune (Econnextion di Terna: **solo
elaborazioni**, mai il file). Il raggio si può cambiare (1–50 km).

## 8. Rotte (agente E)

- `GET  /api/fv-vincoli/info` → strati disponibili (dal registro + presenza degli archivi), versione.
- `GET  /api/fv-vincoli/norme?regione=<nome>&scadenze=true` → registro normativo FER (18/12/2026, `fv_vincoli/norme.toml`):
  `{disponibile, regione, atti[], nazionali[], senza_atto, verificato[, scadenze[]]}`; ogni atto con `estremi`, `oggetto`,
  `stato`, `entrata_in_vigore`, `url`, `verificato`, `scadenza {data, cosa, fonte}`, `regole`. Solo estremi, nessuna
  interpretazione. L'analisi lo riporta anche in `allegati.legislazione.norme`.
- `GET  /api/fv-vincoli/particella?comune=<nome o istat o belfiore>&sezione=&foglio=&particella=` → GeoJSON della particella.
- `GET  /api/fv-vincoli/particella/punto?lon=&lat=` → particella che contiene il punto.
- `POST /api/fv-vincoli/analisi` `{"particelle": [{comune, sezione, foglio, particella}…] | "geometria": GeoJSON,
  "potenza_kwp", "cer", "agrivoltaico", "raggio_cumulo_km"}` → § 5.
- `POST /api/fv-vincoli/relazione?formato=pdf` (stesso corpo) → PDF della relazione con `report.py` (attribuzioni di tutte le
  fonti usate, avvertenza: «primo controllo indicativo, non sostituisce il certificato di destinazione urbanistica, la
  consultazione degli strumenti di pianificazione e il parere degli enti»). Dal 02/12/2026 (D9) la relazione termina con
  tre allegati, ognuno su una pagina nuova: «Allegato 1 – Nota sulla legislazione regionale», «Allegato 2 – Verifiche non
  fatte automaticamente», «Allegato 3 – Nota sulle licenze» (`fv_vincoli_relazione.sezioni_allegati`). Dal 10/12/2026
  la scheda riassuntiva per tema è in prima pagina e dopo l'Allegato 3 c'è l'«Allegato 4 – Registro dei rischi» (stessi
  numeri dei primi tre). Stessa relazione in Word (`formato=docx`, dall'08/12/2026).
- `GET  /api/fv-vincoli/strati?id=&bbox=` → GeoJSON degli elementi di uno strato `mostrabile` nel riquadro (per la mappa).
- `POST /api/fv-vincoli/impianti-gem` `{"terreno": GeoJSON, "fasce_km"}` → punti degli altri impianti da fonti rinnovabili
  di Global Energy Monitor (CC BY 4.0) nel cerchio della fascia più lontana (06/12/2026, `gem.strato_mappa`). La risposta
  dell'analisi ha in più `impianti_fer` (`gem.intorno`) e, nella concorrenza, la colonna `gem` di ogni fascia.

## 9. Regole del progetto da rispettare

- Si scrive in italiano, numeri col punto delle migliaia nel sito (`numeri.js`), indirizzi interi.
- Pagina con la struttura delle altre (mappa a sinistra con ortofoto, livelli, righello; istruzioni ed esiti a destra; barre
  di scorrimento distinte); collegamento salvabile in fondo (mai file o dati personali); guardarla nel browser prima di
  consegnare.
- Aree convenzionali del GSE: poligoni **solo dal browser**, nei file e nel PDF **solo il codice** (decisione del 17/11).
- Nessun segreto nel codice. Nessun dato GME. Niente Atlaimpianti nei risultati pubblici (licenza: banca dati, download
  limitati): al più come confronto interno.
- Ogni agente lavora in una sua `git worktree` (le copie isolate automatiche non sono permesse) su un ramo
  `claude/fv18-<lettera>-<tema>` partito da `claude/2026-11-30-fv-vincoli`; fa i commit lì, **non fa push**.
