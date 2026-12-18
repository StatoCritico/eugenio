# Fase 19 – Portate, curve di durata, deflusso ecologico ed energia (agente C, 18/12/2026)

Sezione del README della fase 19 scritta a parte: il coordinatore la unirà al `README.md`. Moduli in `idro/`:

| File | Cosa fa |
|---|---|
| `efas.py` | scarica EFAS v5 historical da EWDS (solo il riquadro dell'Italia, un anno alla volta, con ripresa), calcola portata media, 12 medie mensili e curva di durata (37 valori) nelle celle di fiume, scrive `portate_efas.sqlite` e cancella i NetCDF |
| `riveratlas.py` | ripiego: `portate_riveratlas.sqlite` da RiverATLAS v1.0 (solo portata media annua) |
| `portate.py` | schema degli archivi, `q_nodo(lon, lat, area_km2, archivi)`, correzione con le stazioni (`correggi`) |
| `deflusso.py` | deflusso ecologico mese per mese: formula del PTA Emilia-Romagna, ripiego 10 % altrove |
| `energia.py` | potenza installata, potenza nominale di concessione, energia annua, ore equivalenti, producibilità mensile |
| `regole_portate.toml` | parametri (sezioni `[portate]`, `[deflusso_ecologico]`, `[energia]`): da unire a `regole.toml` |
| `fonti_portate.toml` | fonti, licenze e attribuzioni: da unire a `fonti.toml` |
| `stazioni_correzione.csv` | stazioni di misura per la correzione (per ora solo l'intestazione) |

## Archivi

`/srv/energia/dati/idro/portate_efas.sqlite` e `portate_riveratlas.sqlite`, schema del § 2.2 del contratto più una
colonna facoltativa `extra` (JSON; RiverATLAS vi mette la minima e la massima mensile):

```sql
CREATE TABLE celle (id INTEGER PRIMARY KEY, lon REAL, lat REAL, area_ups_km2 REAL, q_media REAL,
                    durata TEXT, mensili TEXT, anni TEXT, extra TEXT);
CREATE VIRTUAL TABLE celle_rt USING rtree(id, minx, maxx, miny, maxy);
```

- **Curva di durata** (`durata`): portata superata per 10, 20, …, 360, 365 giorni. È la **curva media annua**: per
  ogni anno si ordinano le portate giornaliere (media dei 4 valori a 6 ore) e si prende il valore di rango
  ⌈d·n/365⌉ (n = giorni dell'anno con dato), poi si fa la media sugli anni. Un anno con meno di 300 giorni validi non
  entra nella curva di quella cella. Così basta tenere un riassunto per anno, mai la serie intera.
- **Celle di fiume**: area a monte EFAS ≥ 10 km² (`soglia_area_efas_km2`; una cella di 1′ è circa 2,4 km²).
- RiverATLAS non ha le 12 medie mensili della portata (solo `dis_m3_pyr`, `dis_m3_pmn`, `dis_m3_pmx`) né una curva di
  durata: in quell'archivio `mensili` e `durata` sono `null`, e il motore lo dichiara negli avvisi.

## Funzioni

```python
q_nodo(lon, lat, area_km2, archivi=None, r=None) -> dict | None
#  {"q_media", "durata": [37] | None, "mensili": [12] | None, "fonte": "efas"|"riveratlas", "cella": {...},
#   "fattore_area", "anni", "avvisi": [...]}
correggi(q, stazione, r=None) -> dict                   # q × fattore della stazione (misurata / modello)
leggi_stazioni(percorso=None) -> list[dict]
fattore_stazione(stazione, archivi=None) -> dict        # aggiunge q_modello e fattore
stazione_vicina(lon, lat, area_km2, stazioni) -> dict | None
deflusso_ecologico(q_media, area_km2, regione, r=None, *, quota_media_m=None, affluente_po=None, corso=None) -> dict
#  {"metodo", "mensile": [12], "annuo", "da_confermare", "avvisi", "fonte", ...}
energia(durata, de, salto_m, *, mensili=None, q_progetto=None, r=None, rendimento=None, giorni_progetto=None,
        minimo_tecnico=None) -> dict
#  {"q_progetto", "q_minimo_tecnico", "q_media_derivata", "potenza_kw", "potenza_concessione_kw", "energia_mwh",
#   "ore_equivalenti", "giorni_funzionamento", "mensile_mwh": [12], ...}
```

- **Aggancio**: fra le celle EFAS entro `raggio_aggancio_km` (3 km) si sceglie quella con l'area a monte più simile a
  quella del nodo (a parità la più vicina); vale se il rapporto delle aree è entro `rapporto_area_max` (2). Poi
  **scala per area**: Q_nodo = Q_cella × area_nodo / area_cella (media, mensili e curva). Se nessuna cella va bene si
  prova RiverATLAS (entro 5 km); se neanche quello va bene si usa la cella meno diversa con l'avviso «aggancio incerto».
  Sotto i 50 km² (`soglia_affidabile_km2`) c'è sempre l'avviso «portata del modello poco affidabile».
- **Energia**: P = η·9,81·Q_progetto·H; Q_progetto = portata disponibile (naturale − DE) superata per 120 giorni;
  minimo tecnico 15 % di Q_progetto; energia = somma giorno per giorno sulla curva (interpolata fra i 37 punti);
  potenza di concessione = 9,81·Q_media_derivata·H (senza η); producibilità mensile = energia annua divisa in
  proporzione alla portata utile media di ogni mese (approssimata). Il DE nella curva è la media dei 12 valori mensili.

## Deflusso ecologico

- **Emilia-Romagna** (regione pilota): PTA regionale 2005 (DAL n. 40 del 21/12/2005), Norme, Titolo IV, **art. 54**:
  DMV = k·Qm·M·Z·A·T; k = ko − 2,24·10⁻⁵·S con ko = 0,086 per gli affluenti emiliani del Po e 0,075 altrove (c. 3);
  bacini < 50 km²: collinari (quota media ≤ 600 m) k = ko con minimo 50 l/s, montani k = 0,5 (c. 2); valori fissi per
  Taro e Secchia oltre 1.830 km² e 10 % della portata media per il Po (c. 4; il Reno da Bastia alla foce, 1,03 m³/s,
  è nel TOML ma spento perché la rete non sa dov'è Bastia). M, Z, A, T non hanno valori nella norma (si fissano con
  indagini, art. 55): qui valgono 1, con l'avviso di controllare il DMV di riferimento dell'Allegato D della
  DGR 2067/2015 e il disciplinare. Testo: https://ambiente.regione.emilia-romagna.it/it/acque/consultazione/documenti/piano-di-tutela-delle-acque-2005/norme/titolo-iv/@@download/file
- La **Direttiva Deflussi Ecologici** dell'Autorità di bacino distrettuale del fiume Po (CIP n. 4 del 14/12/2017) chiede
  alle Regioni di adeguare i metodi: per l'Emilia-Romagna non abbiamo trovato un atto con una formula diversa da quella
  del PTA 2005 (gli atti Arpae del 2025 citano ancora PTA e DGR 2067/2015). Se c'è, si cambiano i numeri nel TOML.
- **Fuori dall'Emilia-Romagna**: ripiego **10 % della portata media naturale** tutti i mesi, «da confermare»
  (decisione ID5 aperta), con l'avviso «regola regionale non disponibile».

## Cosa fa Paolo: account EWDS e licenza (una volta sola)

1. Apri https://ewds.climate.copernicus.eu e scegli **Login / Register** in alto a destra; crea l'account ECMWF
   (nome, e-mail, password) e conferma dal messaggio di posta.
2. Entra con l'account e apri https://ewds.climate.copernicus.eu/datasets/efas-historical?tab=download
3. In fondo alla scheda **Download**, nel riquadro **Terms of use**, accetta la licenza (al 18/12/2026 la pagina indica
   la «CEMS-FLOODS datasets licence», https://ewds.climate.copernicus.eu/licences/cems-floods). Senza questo passo
   ogni richiesta viene rifiutata.
4. Sempre nella scheda **Download** scegli: *System version* 5.0, *Variable* «River discharge in the last 6 hours» e
   l'area statica «Upstream area», un anno, un mese e un giorno qualunque, *Format* NetCDF, poi **Show API request
   code**: controlla che i nomi coincidano con quelli di `idro/regole_portate.toml` (`variabile`,
   `variabile_area_monte`, `system_version`, `data_format`, `download_format`). Se uno è diverso, scrivimelo (o
   correggilo nel TOML): quello dell'area a monte (`upstream_area_v5_0`) è ricavato dagli esempi ECMWF ed è il più
   incerto.
5. Apri https://ewds.climate.copernicus.eu/profile e copia l'**API Token** (Personal Access Token).
6. Sull'host aggiungi la chiave **solo** nel `.env` (mai nel repository, mai in chat):

   ```bash
   nano ~/energia/fase4-server/.env        # aggiungere una riga: EWDS_KEY=<il token copiato>
   chmod 600 ~/energia/fase4-server/.env
   ```

   In alternativa il file `~/.cdsapirc` (due righe: `url: https://ewds.climate.copernicus.eu/api` e
   `key: <il token>`, poi `chmod 600 ~/.cdsapirc`); se c'è `EWDS_KEY` vale quella.

## Comandi sull'host

Preparazione (una volta):

```bash
cd ~/energia/fase19-idroelettrico && python3 -m venv .venv && .venv/bin/pip install -r requirements_portate.txt
sudo mkdir -p /srv/lavoro/idro_tmp /srv/energia/dati/idro && sudo chown "$USER" /srv/lavoro/idro_tmp /srv/energia/dati/idro
```

Scarico ed elaborazione EFAS, in tmux (se si interrompe basta rilanciare lo stesso comando: riparte dal primo anno non
fatto):

```bash
tmux new -s efas
cd ~/energia/fase19-idroelettrico && export EWDS_KEY="$(grep '^EWDS_KEY=' ~/energia/fase4-server/.env | cut -d= -f2-)" && .venv/bin/python -m idro.efas costruisci --anni 1992-2025 --tmp /srv/lavoro/idro_tmp/efas --dati /srv/energia/dati/idro > ~/idro_efas.txt 2>&1; tail -40 ~/idro_efas.txt
```

(staccarsi da tmux con Ctrl-b d; per vedere a che punto è: `tail -5 ~/idro_efas.txt` oppure
`cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro.efas stato --tmp /srv/lavoro/idro_tmp/efas`).
Se EWDS rifiuta la richiesta di un anno intero perché troppo grande, mettere `richiesta_per_mese = true` in
`idro/regole_portate.toml` e rilanciare.

RiverATLAS (ripiego): scaricare a mano il file mondiale in formato geodatabase (2,3 GB) da
https://www.hydrosheds.org/hydroatlas (collegamento «Global RiverATLAS in geodatabase format»,
https://figshare.com/ndownloader/files/20087321), poi:

```bash
mkdir -p /srv/lavoro/idro_tmp/riveratlas && cd /srv/lavoro/idro_tmp/riveratlas && wget -O RiverATLAS_gdb.zip https://figshare.com/ndownloader/files/20087321 && unzip -q RiverATLAS_gdb.zip
cd ~/energia/fase19-idroelettrico && .venv/bin/python -m idro.riveratlas costruisci --sorgente "$(find /srv/lavoro/idro_tmp/riveratlas -maxdepth 3 -name '*.gdb' | head -1)" --dati /srv/energia/dati/idro > ~/idro_riveratlas.txt 2>&1; tail -40 ~/idro_riveratlas.txt
rm -rf /srv/lavoro/idro_tmp/riveratlas
```

(se il geodatabase ha più strati, `--layer` con il nome che si vede in `ogrinfo`, o il messaggio d'errore.)

### Tempo e spazio (stime)

| | EFAS | RiverATLAS |
|---|---|---|
| Temporanei | un anno alla volta: 1–3 GB di NetCDF (circa 500.000 celle × 1.464 passi a 6 ore; meno se compressi), cancellato appena riassunto; riassunti annuali 20–40 MB l'uno (0,7–1,4 GB per 34 anni), cancellati alla fine | 2,3 GB lo zip + ~5 GB scompattato, da cancellare a mano |
| Finale | `portate_efas.sqlite` 50–100 MB (80–120 mila celle di fiume) | `portate_riveratlas.sqlite` < 10 MB |
| Tempo | dipende dalla coda EWDS: da 10 minuti a qualche ora per anno, più 2–5 minuti di calcolo; in tutto **da mezza giornata a 2–3 giorni** per 34 anni | 10–20 minuti |
| Memoria | < 2 GB | < 2 GB |

## Stazioni di misura (`idro/stazioni_correzione.csv`)

Colonne: `codice,nome,lon,lat,area_km2,q_media_misurata,periodo,fonte,licenza` (lon/lat in gradi WGS84, area in km²,
portata media in m³/s, periodo es. `2001-2020`). Il file per ora ha solo l'intestazione: **nessun numero inventato**.

Come riempirlo per l'Emilia-Romagna: le portate medie annue delle stazioni idrometriche sono negli **Annali
idrologici** di Arpae (Struttura IdroMeteoClima, Parte II, sezione portate), pubblicati ogni anno sul sito di Arpae
(https://www.arpae.it, sezione dati idrologici/annali). Per ogni stazione utile si copiano: nome e codice, coordinate,
area del bacino sotteso, portata media del periodo più lungo disponibile, il periodo, la fonte
(«Arpae Emilia-Romagna, Annali idrologici AAAA») e la licenza. Arpae ha adottato la **CC BY 4.0** per i dati
osservativi della Struttura IdroMeteoClima (determinazione DET-2020-412, https://apps.arpae.it/documento/DET2020412):
da confermare che valga anche per le tabelle degli annali. Il fattore (misurata / modello) si calcola da solo con
`fattore_stazione`; un fattore fuori da [0,5; 2] produce un avviso.

## Licenze e attribuzioni

- **EFAS** (Copernicus Emergency Management Service, JRC/ECMWF), dataset https://ewds.climate.copernicus.eu/datasets/efas-historical,
  DOI 10.24381/cds.e3458969, licenza «CEMS-FLOODS datasets licence»: uso, ridistribuzione e prodotti derivati ammessi;
  attribuzione per i dati elaborati: **«Contains modified Copernicus Emergency Management Service information 2026»**
  (in pagina, nella relazione e nella Sitografia). I dati sono informativi, non allerte ufficiali.
- **RiverATLAS v1.0** (HydroATLAS), CC BY 4.0: «Linke et al. (2019), Scientific Data 6: 283,
  https://doi.org/10.1038/s41597-019-0300-6».
- **PTA Emilia-Romagna 2005** e **Direttiva Deflussi Ecologici del Po** (CIP n. 4/2017): atti pubblici, citati come fonte.
- **Arpae, Annali idrologici**: «Fonte: Arpae Emilia-Romagna – Struttura IdroMeteoClima», CC BY 4.0 (da confermare).

## Prove

```bash
cd /home/claude/wt-portate && python -m pytest -q fase19-idroelettrico/tests     # 18 prove, solo dati sintetici
```

NetCDF finti generati nelle prove (portata nota giorno per giorno: percentili, medie mensili, ripresa, cancellazione
dei temporanei), aggancio e scala per area, ripiego RiverATLAS, stazioni, DE (formula ER e 10 %), energia su curve
calcolate a mano, potenza di concessione.

## Da fare

- Paolo: account EWDS, licenza, controllo dei nomi con «Show API request code», chiave nel `.env`, lancio dello scarico.
- Paolo: decisione ID5 (DE fuori dall'Emilia-Romagna) e conferma di η = 0,80, 120 giorni e minimo tecnico 15 %.
- Paolo: stazioni Arpae nel CSV (facoltativo, migliora le portate dove c'è una stazione sulla stessa asta).
- Coordinatore: unire `regole_portate.toml`, `fonti_portate.toml`, `requirements_portate.txt` e questa sezione; il
  sottocomando in `__main__.py` può chiamare `idro.efas.main` e `idro.riveratlas.main`.
