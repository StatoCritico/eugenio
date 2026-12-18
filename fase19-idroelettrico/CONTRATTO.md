# Fase 19 – Opportunità idroelettriche: contratto comune (18/12/2026)

Richiesta di Paolo del 14/12/2026 (proposta `documenti/PROPOSTA_IDROELETTRICO_2026-12-14.md` nel Project) e del
18/12/2026: mappa delle opportunità idroelettriche con **scouting** su un'area (comune, provincia, cabina primaria, fiume,
bacino, poligono) e **approfondimento** dell'alternativa scelta. Scelte di Paolo del 18/12 alle 00:40: **tutto il piano**
(IDR1–IDR7: EFAS, curve di durata, approfondimento, turbine) nella prima pubblicazione; **regione pilota Emilia-Romagna**
per le regole regionali (il resto d'Italia con le regole nazionali e «non disponibile» dichiarato). Alle 00:47: nuovo
gruppo di menu **Rinnovabili** con la pagina idroelettrica e le quattro voci delle CER; il resto resta in Fotovoltaico.

Questo file è il **contratto tra gli agenti**: chi lo cambia lo dice nel suo resoconto. Le decisioni ID2–ID13 della
proposta arrivano da Paolo una alla volta: finché una decisione non c'è, il codice la tiene come **parametro nel TOML**
con il valore della proposta e la nota «da confermare».

## 1. Dove sta cosa

| Cosa | Dove |
|---|---|
| Pacchetto Python | `fase19-idroelettrico/idro/` (`python -m idro …`), `requirements.txt` della fase |
| Regole e parametri | `fase19-idroelettrico/idro/regole.toml` (soglie, η, DE, ERA, regimi, tipi A–F, limiti) |
| Fonti | `fase19-idroelettrico/idro/fonti.toml` (una tabella `[[fonte]]` per fonte: id, nome, url, licenza, attribuzione, mostrabile, note) |
| Archivi sul server | `/srv/energia/dati/idro/` (`C.DATI / "idro"`); temporanei in `/srv/lavoro/idro_tmp`, cancellati alla fine |
| Rotte | `fase4-server/servizio/idro.py`, `router = APIRouter(prefix="/api/idro")`, limite per IP `idro` |
| Pagina | `fase5-sito/sito/idro.html` + `idro.js` (menu **Rinnovabili**, voce «Opportunità idroelettriche», sperimentale) |
| Prove | `fase19-idroelettrico/tests/` (campioni **sintetici** in `tests/campioni/`), `fase4-server/tests/test_idro*.py`, `fase5-sito/tests/test_idro*.py` |

Gli archivi si **costruiscono sull'host** con il venv della fase 19 (può usare rasterio, numpy, scipy, pyogrio; per le
direzioni di flusso `pysheds` o un algoritmo D8 proprio in numpy/C); l'**api legge** solo SQLite + numpy + shapely + pyproj
(nessun GDAL o geopandas nuovo nell'immagine dell'api; rasterio solo se già presente: controllare `fase4-server`).

## 2. Archivi (`/srv/energia/dati/idro/`)

Tutti con la tabella `info (chiave TEXT PRIMARY KEY, valore TEXT)` come la fase 18 (id, nome, fonte, url, licenza,
attribuzione, edizione, data_costruzione, n_elementi, versione_formato=1). Scrittura con file temporaneo e `os.replace`.
Geometrie in WKB EPSG:4326; aree e distanze in EPSG:3035 (`always_xy=True`).

### 2.1 `rete_<regione>.sqlite` – rete di drenaggio (agente B)

```sql
CREATE TABLE nodi (id INTEGER PRIMARY KEY, lon REAL, lat REAL, quota_m REAL, area_km2 REAL, tratto INTEGER,
                   progressiva_m REAL);           -- un nodo ogni `passo_nodi_m` (100 m) lungo i tratti, quota del profilo reso monotono
CREATE TABLE tratti (id INTEGER PRIMARY KEY, wkb BLOB, valle INTEGER, ordine INTEGER, nome TEXT, corpo_idrico TEXT,
                     bacino TEXT, area_monte_km2 REAL, area_valle_km2 REAL, lunghezza_m REAL,
                     quota_monte_m REAL, quota_valle_m REAL, fonte_tracciato TEXT);   -- fonte_tracciato: dtm | reticolo_regionale | hydrorivers
CREATE VIRTUAL TABLE tratti_rt USING rtree(id, minx, maxx, miny, maxy);
CREATE VIRTUAL TABLE nodi_rt USING rtree(id, minx, maxx, miny, maxy);
```

- DTM: HR-DTM-5m (CNR-IRPI, CC BY 4.0) letto per bacino; reticolo regionale (DBTR ER, idrografia) per agganciare i
  tracciati e i nomi; bacini e apporti da monte con **HydroBASINS** (livello 8) e i suoi `NEXT_DOWN`.
- Profilo **monotono** (mai in salita verso valle) prima di cercare i salti; i gradini netti (≥ 1 m in ≤ 50 m) restano
  segnati come possibili salti esistenti (tipo A).
- Soglia dei tratti: area drenata ≥ `area_min_km2` (predefinito 2 km²).
- Aggiunte dell'agente B (18/12/2026): tabella `gradini (id, tratto, lon, lat, progressiva_m, salto_m, eccesso_m,
  lunghezza_m, quota_monte_m, quota_valle_m)` con i gradini netti (tipo A) e tabella `bacini (hybas_id, next_down,
  area_km2, apporto_km2, n_tratti, risoluzione_m, secondi, data)` con i bacini fatti (ripresa) e il passo del DTM usato.
  Il nodo alla confluenza è il primo del tratto a valle (`progressiva_m` = 0). Lettura e salti: `idro.salti`
  (`leggi_rete`, `cerca_salti`, `profilo`; firme nel README, § «Rete di drenaggio e salti»).

### 2.2 `portate_efas.sqlite` – portate e curve di durata (agente C)

```sql
CREATE TABLE celle (id INTEGER PRIMARY KEY, lon REAL, lat REAL, area_ups_km2 REAL,
                    q_media REAL, durata TEXT,     -- JSON: portata superata per 10,20,…,360,365 giorni (37 valori, m³/s)
                    mensili TEXT,                  -- JSON: 12 medie mensili
                    anni TEXT);                    -- es. "1992-2025"
CREATE VIRTUAL TABLE celle_rt USING rtree(id, minx, maxx, miny, maxy);
```

- Fonte: EFAS v5 historical (Copernicus EWDS, griglia 1′), scaricata con le credenziali di Paolo (variabile
  `EWDS_KEY` nel `.env` del **solo host**, mai nel repository) solo per l'Italia, poi **cancellata**: restano i percentili.
- Deflusso ecologico: PTA Emilia-Romagna art. 54 nella regione pilota, **20 %** della portata media altrove
  (decisione del 18/12/2026).
- Ripiego: **RiverATLAS** (HydroATLAS, CC BY 4.0, WaterGAP 1971–2000) per la portata media e le medie mensili.
- Portata in un nodo della rete: cella EFAS con area a monte più simile entro `raggio_aggancio_km`, poi **scalata per
  area** (Q_nodo = Q_cella × area_nodo / area_cella); fattore di correzione per stazione (annali Arpae) dove disponibile.

### 2.3 `impianti.sqlite` – impianti e derivazioni esistenti (agente D)

Formato degli archivi della fase 18 (`elementi` + `elementi_rt`, vedi `fase18-fv-vincoli/CONTRATTO.md` § 2), con
`tipo` ∈ {centrale, presa, restituzione, serbatoio, opera_idraulica, sbarramento, mulino, dismesso} e negli `attributi`:
`fonte`, `id_fonte`, `potenza_mw`, `salto_m`, `tipo_impianto` (HROR/HDAM/HPHS), `posizione` (esatta | approssimata),
`collegato_a` (id del nodo a monte/valle quando la fonte lo dà, es. IAR-HP), `licenza`.
Più la tabella `copertura (regione TEXT PRIMARY KEY, localizzati INTEGER, terna INTEGER, quota REAL)`.

Aggiunta dell'agente D (18/12/2026): come la fase 18, OpenStreetMap (ODbL) sta in un archivio a parte,
`impianti_osm.sqlite` (stesso formato, senza righe in `copertura`); i suoi doppioni hanno `doppione_di` = `chiave`
(`<fonte>:<id_fonte>`) dell'impianto di `impianti.sqlite`. L'unione senza doppioni la fa `idro.impianti.vicini`; la
copertura conta le centrali dell'unione. Altri attributi: `chiave`, `fonti`, `regione`, `campi_da`, `osm`. Firme nel
README, § «Impianti esistenti».

## 3. Motore dello scouting (`idro.scouting.analizza`)

```python
analizza(area: dict GeoJSON 4326, parametri: dict | None = None, archivi: Path | None = None, *,
         dati_fv: Path | None = None, rete_elettrica: Callable[[lon, lat], dict] | None = None) -> dict
```

Aggiunte dell'agente E (18/12/2026): `dati_fv` (archivi della fase 18 per H5–H7 e H11) e `rete_elettrica` (funzione
iniettata dall'api per H10, stessa forma di `rete_vicina` della fase 4: `{"disponibile", "piu_vicina": {"nome",
"codice_cp", "distanza_m", "livello", "inversione"}, "fonti"}`). `parametri`: `tipo_area` (comune | cabina | fiume |
bacino | poligono), `nome_area`, `cod_ac`, `regione`, `lettura`, i parametri tecnici (`L_max_m`, `H_min_m` = 5,
`H_min_A_m`, `P_min_kw` = 50, `rendimento`, `giorni_progetto`, `minimo_tecnico`), `tipi`, `costo_eur_kw`,
`ricavo_eur_mwh`. Area (decisione del 18/12/2026): un comune sempre, le altre aree al più `area_max_km2` (300 km²),
province mai → `scouting.AreaNonAmmessa` (ValueError). La cabina primaria manda il poligono dell'area GSE solo per il
calcolo: nella risposta solo `cod_ac`.

Risposta (JSON):

```json
{"versione": 1, "area_km2": 0, "regione": "Emilia-Romagna",
 "parametri": {...usati, con i predefiniti...},
 "alternative": [
   {"id": "B-123", "tipo": "B",                       // A salto esistente, B derivazione, C canale, D acquedotto, E rifacimento, F mulino
    "fiume": "…", "presa": [lon, lat], "restituzione": [lon, lat], "tracciato": GeoJSON LineString,
    "salto_m": 0, "lunghezza_m": 0, "area_km2": 0,
    "q_media": 0, "q_progetto": 0, "de": {"metodo": "…", "mensile": [12]},
    "potenza_kw": 0, "potenza_concessione_kw": 0, "energia_mwh": 0, "ore_equivalenti": 0,
    "regime": {"derivazione": "piccola|grande", "titolo": "attività libera|PAS (lett. …)|AU", "fer_x": "accesso diretto|asta"},
    "controlli": [{"id": "H1", "esito": "ok|segnala|condiziona|esclude|non_disponibile", "motivo": "…", "fonte": "…"}],
    "classe": "idonea speditiva|da verificare|non idonea",
    "punteggio": 0}
 ],
 "sfruttamento": {"potenza_nota_mw": 0, "potenziale_residuo_mw": 0, "indice": 0, "copertura": 0},
 "avvisi": ["…"], "licenze": [...], "fonti": [...]}
```

- Controlli H1–H11 della proposta (§ 5); i vincoli H5–H7 riusano **gli archivi e il motore della fase 18**
  (`fv_vincoli.archivio.cerca` e il registro `fv_vincoli/registro.toml`), con gli effetti propri dell'idroelettrico in
  `regole.toml` (la fascia fluviale di 150 m è attesa e non penalizza).
- Potenza: P = η·9,81·Q·H (kW con Q in m³/s, H in m); potenza nominale di concessione = 9,81·Q_media_derivata·H (senza η).
- Energia: somma sulla curva di durata della portata disponibile (naturale − DE) limitata fra minimo tecnico e Q_progetto.
- Nessun ricavo e nessun prezzo dal motore (dati GME solo uso interno, licenza non presa). Decisione del 18/12/2026:
  se l'utente dà `costo_eur_kw` o `ricavo_eur_mwh`, ogni alternativa ha `economia` = `{investimento_eur,
  ricavo_annuo_eur, ritorno_anni, nota: "valori inseriti dall'utente"}`; i predefiniti del ricavo li mette la pagina
  dalle tariffe FER X.
- Aggiunte alla risposta (agente E): `area` (`{tipo, km2, nome | cod_ac}`), `lettura`, `conteggi`; per alternativa
  `tipo_nome`, `classi` (norma e prudente), `letture` di ogni controllo (l'`esito` è quello della lettura scelta),
  `energia_mensile_mwh`, `presa_su_sbarramento`, `conferma`/`confermato` (solo l'esito, mai coordinate AMBER),
  `informativa`, `economia`; `sfruttamento.massimo_potenziale_mw` e `nota`. Firme e regole nel README, § «Scouting e
  approfondimento».

## 4. Approfondimento (`idro.approfondisci`)

```python
approfondisci(alternativa: dict, parametri: dict | None = None, archivi: Path | None = None, *, dati_fv=None,
              rete_elettrica=None, dtm_fine=None)   # dtm_fine: None | "pst" | raster | funzione
  -> {versione, regione, lettura, parametri, alternativa (rivalutata), profilo, curva_durata, mesi, turbina, iter,
      registro_rischi, avvisi, fonti, licenze, nota}
```

Su una alternativa: profilo dal DTM migliore (LiDAR PST 1 m se c'è, come la fase 10), bacino delineato, curva di durata
completa, DE mese per mese, turbina dal diagramma H–Q (Pelton, Francis, Kaplan, Banki, coclea), producibilità mensile,
iter (concessione R.D. 1775/1933, PAS/AU del D.Lgs. 190/2024 come modificato dal D.Lgs. 178/2025, VIA, paesaggio,
VINCA, ERA), registro dei rischi come l'Allegato 4 della fase 18.

## 5. Rotte (`/api/idro`, agente E)

```
GET  /api/idro/info                  fonti, archivi presenti, copertura per regione, versione
POST /api/idro/scouting              {"area": GeoJSON | "comune" | "provincia" | "cod_ac" | "fiume", "parametri"} → § 3
POST /api/idro/approfondisci         {"alternativa": {...}, "parametri"} → § 4
POST /api/idro/relazione?formato=pdf|docx   stesso corpo → relazione (report.py, come la fase 18)
GET  /api/idro/strati?id=&bbox=      GeoJSON degli strati mostrabili (rete, impianti con licenza aperta)
```

Turnstile e limite per IP come la fase 18 (valori in `config.py`, `IDRO_ORA`).

## 6. Regole fisse del progetto (valgono per tutti)

- Dati GME/EEX mai usati; nessun prezzo zonale.
- Segreti solo nel `.env` (EWDS_KEY sul solo host); mai nel codice, nei test o nei documenti.
- Licenze: CC BY 4.0 con attribuzione in pagina, relazione e Sitografia; strati senza licenza dichiarata (AMBER, catasti
  senza licenza) **solo elaborazioni**, mai serviti; Terna solo per elaborazioni («Fonte: Terna S.p.A.»).
- Numeri con il punto delle migliaia nelle pagine e nei PDF; italiano semplice; pagine con la struttura delle altre
  (mappa e comandi a sinistra con ortofoto, catasto, edifici, righello; istruzioni ed esiti a destra).
- Prove con risposte vere dei servizi esterni (campioni salvati), mai strutture immaginate.
- Ogni agente aggiorna il README della fase 19 (sezione sua) e scrive nel resoconto cosa resta da fare sul server.
