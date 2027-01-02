"""Configurazione da variabili d'ambiente (file .env letto da docker compose)."""
from __future__ import annotations

import os
from pathlib import Path

DATI = Path(os.environ.get("DATI", "/dati"))
# regioni SERVITE dal sito (comuni, meteo, Legge 10, Dati climatici): codici ISTAT separati da virgola, vuoto = tutta Italia
REGIONI = [r.strip().zfill(2) for r in os.environ.get("REGIONI", "08").split(",") if r.strip()]
# regioni di cui il worker AGGIORNA ogni giorno previsioni (Open-Meteo) e storico (04/11/2026): vuoto = tutte quelle
# servite (comportamento di prima). Con l'archivio nazionale si può servire tutta Italia (REGIONI vuoto) e aggiornare
# ogni giorno solo una parte (es. REGIONI_AGGIORNATE=08), per stare nei limiti dell'API gratuita di Open-Meteo; le
# regioni aggiornate valgono solo tra quelle servite.
REGIONI_AGGIORNATE = [r.strip().zfill(2) for r in os.environ.get("REGIONI_AGGIORNATE", "").split(",") if r.strip()]
SOLO_COMUNI = [c.strip() for c in os.environ.get("SOLO_COMUNI", "").split(",") if c.strip()]  # per prove
ORE_PREVISIONI = int(os.environ.get("ORE_PREVISIONI", "6"))          # ogni quante ore aggiornare le previsioni
ORA_STORICO_UTC = int(os.environ.get("ORA_STORICO_UTC", "5"))        # aggiornamento giornaliero dello storico
ZORNADE_API_KEY = os.environ.get("ZORNADE_API_KEY", "")
ZORNADE_URL = os.environ.get("ZORNADE_URL", "https://api.zornade.com/api/v2")
OPEN_METEO_LOCALE = os.environ.get("OPEN_METEO_LOCALE") or None     # es. http://open-meteo:8080
MAX_UPLOAD_MB = float(os.environ.get("MAX_UPLOAD_MB", "5"))
MAX_RIGHE = int(os.environ.get("MAX_RIGHE", "200000"))
DISPOSITIVO = os.environ.get("TIREX_DEVICE", "cpu")
MODELLO = os.environ.get("TIREX_MODELLO", "NX-AI/TiRex-2")
ORIGINI_CORS = [o for o in os.environ.get("ORIGINI_CORS", "").split(",") if o]

# previsioni meteo
MODELLO_BREVE = "italia_meteo_arpae_icon_2i"   # Arpae ICON-2I, 2,2 km, fino a 72 h
MODELLO_LUNGO = "ecmwf_ifs025"                 # ECMWF IFS 0,25°, fino a 15 giorni
MISCELA_DA_H, MISCELA_A_H = 48, 72             # transizione lineare ICON-2I → IFS
GIORNI_PREVISIONE = 15

# limiti di contesto per TiRex-2
CONTESTO_ORARIO = 24 * 90       # 90 giorni di storia oraria
CONTESTO_GIORNALIERO = 365 * 3  # 3 anni di storia giornaliera
MAX_ORIZZONTE_ORE = 24 * 15
MAX_ORIZZONTE_GIORNI = 365

# dati di mercato (fase 6)
MERCATI_CONFIG = os.environ.get("MERCATI_CONFIG", "/dati/mercati/config.toml")
ORA_MERCATI_LOCALE = os.environ.get("ORA_MERCATI", "02:30")          # aggiornamento notturno, ora italiana
ORA_MERCATO_MGP = os.environ.get("ORA_MERCATO_MGP", "04:15")    # MGP: offerte pubbliche e curve (20/11/2026)
# I dati GME e TTF/EEX sono solo per uso interno (simulazioni e analisi): nessuna rotta li espone.

# patrimonio edilizio (fase 7)
MAX_EDIFICI = int(os.environ.get("MAX_EDIFICI", "500"))               # righe per singolo caricamento
ANNCSU_FILE = DATI / "anncsu" / "anncsu_civici.parquet"               # indirizzario ANNCSU (civici georeferenziati)
ANNCSU_GIORNO = int(os.environ.get("ANNCSU_GIORNO", "12"))            # giorno del mese in cui riscaricarlo

# file statici del sito aggiornati dal worker (montati in scrittura solo nel worker: /srv/energia/sito/dati)
SITO_DATI = Path(os.environ.get("SITO_DATI", "/sito/dati"))
# indicatori della sanità (fase 8): una volta al mese
INDICATORI_GIORNO = int(os.environ.get("INDICATORI_GIORNO", "5"))       # giorno del mese, dalle 6
# clima dal 1940 (fase 9): due volte l'anno, giorno/mese separati da virgola. Il 10 luglio la stagione di
# riscaldamento 1/7–30/6 è finita da 10 giorni (ERA5T arriva con ~5 giorni di ritardo): entrano i suoi gradi
# giorno. Il 10 gennaio è finito l'anno solare: entrano i mensili, le temperature di progetto e la tendenza annua.
CLIMA_DATE = [tuple(int(x) for x in d.split("/")) for d in os.environ.get("CLIMA_DATE", "10/01,10/07").split(",") if d.strip()]
CLIMA_LAVORO = Path(os.environ.get("CLIMA_LAVORO", str(DATI / "clima_lavoro")))   # comuni.parquet, cache, registri
CLIMA_CODICE = Path(os.environ.get("CLIMA_CODICE", "/app/clima_storico"))           # script della fase 9

# archivio psicrometrico (menu «Trattamento aria», 14/11/2026; servizio/psicro.py, fase 3 meteo_storico/psicro.py):
# temperatura e umidità orarie dal 1940 per comune, un file per comune (cartella nel container; sul server
# /srv/energia/dati/psicro). Serie per IP all'ora (oltre ai limiti delle rotte dei dati: una serie lunga pesa ~1,5 MB
# compressa). Aggiornamento notturno dal worker dopo lo storico: ore ICON del server e, per gli altri comuni, ERA5 da S3
# (PSICRO_S3=false: solo ICON); al più PSICRO_GIORNI_MAX giorni indietro.
CARTELLA_PSICRO = Path(os.environ.get("CARTELLA_PSICRO") or str(DATI / "psicro"))
PSICRO_ORA = int(os.environ.get("PSICRO_ORA", "120"))
# (24/12/2026) «Download anni tipo» (servizio/anno_tipo.py): calcoli diversi per IP all'ora
ANNO_TIPO_ORA = int(os.environ.get("ANNO_TIPO_ORA", "60"))
# (25/12/2026) pioggia e neve del giornaliero riportate ai valori misurati in ciò che si mostra (servizio/pioggia.py)
PIOGGIA_MISURATA = os.environ.get("PIOGGIA_MISURATA", "true").lower() not in ("false", "0", "no", "spento")
PSICRO_S3 = os.environ.get("PSICRO_S3", "true").lower() not in ("false", "0", "no", "spento")
# (31/12/2026) serie oraria: ore ERA5 grezze (prima del 2015 e ultime ore da S3) corrette verso ICON alla lettura; false = com'erano
PSICRO_CORREZIONE = os.environ.get("PSICRO_CORREZIONE", "true").lower() not in ("false", "0", "no", "spento")
PSICRO_GIORNI_MAX = int(os.environ.get("PSICRO_GIORNI_MAX", "45"))

# report scaricabili (pdf, xlsx, ods; docx e odt spenti dal 28/10/2026): limiti del documento ricevuto e font per il PDF
REPORT_MAX_MB = float(os.environ.get("REPORT_MAX_MB", "5"))                    # corpo JSON della richiesta
REPORT_MAX_SEZIONI = int(os.environ.get("REPORT_MAX_SEZIONI", "50"))
REPORT_MAX_BLOCCHI = int(os.environ.get("REPORT_MAX_BLOCCHI", "100"))          # blocchi per sezione
REPORT_MAX_RIGHE = int(os.environ.get("REPORT_MAX_RIGHE", "5000"))             # righe per tabella
REPORT_MAX_RIGHE_TOTALI = int(os.environ.get("REPORT_MAX_RIGHE_TOTALI", "10000"))
REPORT_MAX_COLONNE = int(os.environ.get("REPORT_MAX_COLONNE", "30"))
REPORT_MAX_TESTO = int(os.environ.get("REPORT_MAX_TESTO", "20000"))            # caratteri per testo
REPORT_MAX_IMMAGINI = int(os.environ.get("REPORT_MAX_IMMAGINI", "10"))
REPORT_MAX_IMMAGINE_KB = int(os.environ.get("REPORT_MAX_IMMAGINE_KB", "1500"))
REPORT_FONT_DIR = Path(os.environ.get("REPORT_FONT_DIR", "/usr/share/fonts/truetype/dejavu"))  # fonts-dejavu-core
# Formati dei report offerti dalle rotte /api/report (decisione del 28/10/2026): il servizio gratuito produce solo il
# PDF e i dati grezzi (Excel .xlsx e OpenDocument .ods). Word (docx) e ODT restano nel codice ma sono spenti: le rotte
# rispondono 410. Per riaccenderli basta, nel .env, REPORT_FORMATI=pdf,xlsx,ods,docx,odt (poi riavviare l'api).
REPORT_FORMATI = tuple(f.strip().lower() for f in os.environ.get("REPORT_FORMATI", "pdf,xlsx,ods").split(",")
                       if f.strip())

# newsletter automatica dei dati (listmonk) e avvisi all'amministratore
LISTMONK_URL = os.environ.get("LISTMONK_URL", "http://listmonk:9000")
LISTMONK_API_UTENTE = os.environ.get("LISTMONK_API_UTENTE", "")
LISTMONK_API_TOKEN = os.environ.get("LISTMONK_API_TOKEN", "")
LISTA_MENSILE = int(os.environ.get("LISTA_MENSILE", "0") or 0)
NOTIZIARIO_INVIO_AUTOMATICO = os.environ.get("NOTIZIARIO_INVIO_AUTOMATICO", "true").lower() == "true"
NOTIZIARIO_GIORNO = int(os.environ.get("NOTIZIARIO_GIORNO", "12"))     # giorno del mese del numero mensile
# mese d'invio (AAAA-MM) del primo numero: benvenuto e tutte le novità dall'inizio (11/11/2026)
NOTIZIARIO_PRIMO_NUMERO = os.environ.get("NOTIZIARIO_PRIMO_NUMERO", "2026-11")
# (14/11/2026, decisione di Paolo) tre servizi separati, ognuno con la sua lista in listmonk e la scelta dell'area nella
# pagina del sito «Dati per email» (servizio/preferenze_email.py): mensile (fino a EMAIL_MAX_REGIONI regioni, indicatori
# regionali e prezzi nazionali), settimanale (previsioni della settimana dopo per fino a EMAIL_MAX_COMUNI comuni) e avvisi
# meteo (domani: pioggia forte, neve, vento molto forte; non sono allerte). Liste: 0 = cercata per nome, creata se manca.
LISTA_SETTIMANALE = int(os.environ.get("LISTA_SETTIMANALE", "0") or 0)
LISTA_AVVISI = int(os.environ.get("LISTA_AVVISI", "0") or 0)
NOME_LISTA_SETTIMANALE = "EuGEnio settimanale"
NOME_LISTA_AVVISI = "EuGEnio avvisi meteo"
# messaggi personali (API transazionale di listmonk, un messaggio per iscritto con i dati delle sue aree); false = il
# mensile torna alla campagna unica di prima, uguale per tutti (settimanale e avvisi non partono)
NOTIZIE_PERSONALI = os.environ.get("NOTIZIE_PERSONALI", "true").lower() not in ("false", "0", "no", "spento")
NOTIZIE_PAUSA_S = float(os.environ.get("NOTIZIE_PAUSA_S", "0.3"))       # pausa tra un messaggio e l'altro
EMAIL_MAX_REGIONI = int(os.environ.get("EMAIL_MAX_REGIONI", "3"))
EMAIL_MAX_COMUNI = int(os.environ.get("EMAIL_MAX_COMUNI", "5"))
SETTIMANALE_GIORNO = int(os.environ.get("SETTIMANALE_GIORNO", "6"))     # 0 = lunedì … 6 = domenica
SETTIMANALE_ORA = int(os.environ.get("SETTIMANALE_ORA", "17"))         # ora italiana; previsioni da lunedì a domenica
AVVISI_ORA = int(os.environ.get("AVVISI_ORA", "15"))                   # ora italiana del controllo delle previsioni di domani
# soglie degli avvisi meteo (14/11/2026): pioggia forte, neve, vento molto forte, sulle previsioni del giorno dopo
AVVISO_PIOGGIA_24H_MM = float(os.environ.get("AVVISO_PIOGGIA_24H_MM", "40"))
AVVISO_PIOGGIA_1H_MM = float(os.environ.get("AVVISO_PIOGGIA_1H_MM", "15"))
AVVISO_NEVE_CM = float(os.environ.get("AVVISO_NEVE_CM", "2"))
AVVISO_VENTO_KMH = float(os.environ.get("AVVISO_VENTO_KMH", "75"))
# firma dei collegamenti personali delle email (pagina delle preferenze, cancellazione): vuota = SESSIONE_CHIAVE; tutte e
# due vuote = pagina spenta (con una chiave casuale i collegamenti già spediti smetterebbero di funzionare a ogni riavvio)
NOTIZIE_CHIAVE = os.environ.get("NOTIZIE_CHIAVE", "")
EMAIL_LINK_ORA = int(os.environ.get("EMAIL_LINK_ORA", "10"))            # collegamenti chiesti per IP all'ora
EMAIL_LINK_GIORNO = int(os.environ.get("EMAIL_LINK_GIORNO", "3"))       # collegamenti spediti allo stesso indirizzo in 24 ore
EMAIL_LINK_GIORNI = int(os.environ.get("EMAIL_LINK_GIORNI", "7"))       # validità del collegamento chiesto dalla pagina
# il worker aggiorna ogni giorno lo storico anche dei capoluoghi di tutte le regioni (circa 110 punti), per gli
# indicatori regionali del mensile, anche se REGIONI_AGGIORNATE ne contiene solo alcune
STORICO_CAPOLUOGHI_ITALIA = os.environ.get("STORICO_CAPOLUOGHI_ITALIA", "true").lower() not in ("false", "0", "no")
# (08/12/2026, Atlante meteo dettagliato) gli altri comuni serviti (fuori da REGIONI_AGGIORNATE e dai capoluoghi) hanno lo
# storico giornaliero da ERA5 letto dai file .om di Open-Meteo su S3 (~5 giorni di ritardo, nessuna quota d'API), ogni
# giorno dopo lo storico: STORICO_S3=false lo spegne; al più STORICO_S3_GIORNI_MAX giorni indietro per volta.
STORICO_S3 = os.environ.get("STORICO_S3", "true").lower() not in ("false", "0", "no", "spento")
STORICO_S3_GIORNI_MAX = int(os.environ.get("STORICO_S3_GIORNI_MAX", "90"))
SMTP_SERVER = os.environ.get("SMTP_SERVER", "")
SMTP_PORTA = int(os.environ.get("SMTP_PORTA", "587"))
SMTP_UTENTE = os.environ.get("SMTP_UTENTE", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_MITTENTE = os.environ.get("SMTP_MITTENTE", "")
EMAIL_AMMINISTRATORE = os.environ.get("EMAIL_AMMINISTRATORE", "")
SITO_URL = os.environ.get("SITO_URL", "https://eugenio.statocritico.it")
# registro delle versioni del sito (07/11/2026; fase5-sito/novita.toml, copiato nell'immagine): voci del mese nella newsletter
NOVITA_TOML = Path(os.environ.get("NOVITA_TOML", "/app/novita.toml" if Path("/app/novita.toml").exists()
                                   else str(Path(__file__).resolve().parents[2] / "fase5-sito" / "novita.toml")))
NOTIZIE_URL = os.environ.get("NOTIZIE_URL", "https://notizie.statocritico.it")

# dati storici scaricabili (pagina "Dati storici", servizio/storici.py): solo dati ridistribuibili con attribuzione
STORICI_MAX_RIGHE_CSV = int(os.environ.get("STORICI_MAX_RIGHE_CSV", "500000"))     # righe per file CSV
STORICI_MAX_RIGHE_XLSX = int(os.environ.get("STORICI_MAX_RIGHE_XLSX", "300000"))   # righe per file Excel
STORICI_MAX_CELLE_XLSX = int(os.environ.get("STORICI_MAX_CELLE_XLSX", "3000000"))  # righe × colonne in Excel (~40 s di scrittura)
# OpenDocument (ods): scritto a flusso, ~9 s per 3 milioni di celle sul PC di prova (più lento sul server ARM);
# lo stesso tetto dell'Excel tiene il file apribile senza fatica in LibreOffice
STORICI_MAX_RIGHE_ODS = int(os.environ.get("STORICI_MAX_RIGHE_ODS", "300000"))     # righe per file ods
STORICI_MAX_CELLE_ODS = int(os.environ.get("STORICI_MAX_CELLE_ODS", "3000000"))    # righe × colonne in ods
STORICI_MAX_COMUNI = int(os.environ.get("STORICI_MAX_COMUNI", "2000"))             # comuni elencati uno per uno
STORICI_MAX_COMUNI_LEGGE10 = int(os.environ.get("STORICI_MAX_COMUNI_LEGGE10", "400"))
STORICI_COPERTURA = int(os.environ.get("STORICI_COPERTURA", "90"))      # % minima di dati per un periodo valido
STORICI_ESTRAZIONI_ORA = int(os.environ.get("STORICI_ESTRAZIONI_ORA", "30"))   # download per IP all'ora
STORICI_STIME_ORA = int(os.environ.get("STORICI_STIME_ORA", "600"))            # stime per IP all'ora
STORICI_PARALLELE = int(os.environ.get("STORICI_PARALLELE", "2"))              # estrazioni contemporanee

# protezione dell'API (servizio/protezione.py): limiti per IP (gli IPv6 contano per rete /64), tetti per tutti gli
# utenti insieme, verifica anti-robot Cloudflare Turnstile sulle rotte che costano, avvisi all'amministratore
LIMITE_DATI_ORA = int(os.environ.get("LIMITE_DATI_ORA", "600"))          # meteo, Legge 10, mappa, comuni per IP all'ora
ZORNADE_TETTO_ORA = int(os.environ.get("ZORNADE_TETTO_ORA", "6000"))     # chiamate Zornade all'ora per tutto il sito
ZORNADE_AVVISO_QUOTA = float(os.environ.get("ZORNADE_AVVISO_QUOTA", "0.7"))   # email quando l'ora supera il 70 %
# ricerca di un luogo nelle pagine di mappa (17/11/2026, servizio/luogo.py): particella del civico dal WFS catastale
# dell'Agenzia delle Entrate (CC BY 4.0) e metà della via dalle strade di OpenStreetMap (Overpass). LUOGO=false la spegne.
LUOGO = os.environ.get("LUOGO", "true").lower() not in ("false", "0", "no", "spento")
LUOGO_ORA = int(os.environ.get("LUOGO_ORA", "300"))                       # ricerche di un luogo per IP all'ora
# (22/11/2026) Edifici pubblici, ricerca per ente: richieste all'ora per tutto il sito (oltre: 503), contro le copie sistematiche
IMMOBILI_PA_ENTE_TETTO_ORA = int(os.environ.get("IMMOBILI_PA_ENTE_TETTO_ORA", "30000"))
CATASTO_WFS_URL = os.environ.get("CATASTO_WFS_URL", "https://wfs.cartografia.agenziaentrate.gov.it/inspire/wfs/owfs01.php")
CATASTO_WFS_TETTO_ORA = int(os.environ.get("CATASTO_WFS_TETTO_ORA", "3000"))   # chiamate al WFS catastale all'ora, tutto il sito
LUOGO_TIMEOUT_S = float(os.environ.get("LUOGO_TIMEOUT_S", "20"))          # per chiamata (WFS, ogni istanza di Overpass)
LUOGO_ATTESA_S = float(os.environ.get("LUOGO_ATTESA_S", "10"))            # attesa massima del turno (una chiamata alla volta)
LUOGO_COPIA_ORE = float(os.environ.get("LUOGO_COPIA_ORE", "24"))          # copia in memoria delle risposte
PREVISIONI_PARALLELE = int(os.environ.get("PREVISIONI_PARALLELE", "2"))  # ammesse insieme: modello.py ne calcola una, l'altra in fila
PREVISIONI_ATTESA_S = float(os.environ.get("PREVISIONI_ATTESA_S", "30"))  # attesa massima in coda, poi 503
# Turnstile: chiave del sito (pubblica) e chiave segreta (solo nel .env). Senza le due chiavi la verifica è spenta
# (prove, mirror). TURNSTILE_HOSTNAME: nomi accettati nella risposta di Cloudflare (vuoto = nessun controllo).
TURNSTILE_SITEKEY = os.environ.get("TURNSTILE_SITEKEY", "")
TURNSTILE_SECRET = os.environ.get("TURNSTILE_SECRET", "")
TURNSTILE_HOSTNAME = [h.strip() for h in os.environ.get("TURNSTILE_HOSTNAME", "eugenio.statocritico.it").split(",")
                      if h.strip()]
TURNSTILE_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
# gettone di sessione rilasciato dopo la verifica: firmato con SESSIONE_CHIAVE (vuota = chiave casuale a ogni avvio,
# le sessioni aperte si rinnovano da sole), valido SESSIONE_MINUTI e legato alla rete di chi l'ha chiesto
SESSIONE_CHIAVE = os.environ.get("SESSIONE_CHIAVE", "")
# (09/11/2026 e) 30 → 60 minuti: il gettone è legato anche al browser (User-Agent); con SESSIONE_CHIAVE nel .env le
# sessioni restano valide anche dopo un riavvio dell'api (senza, la chiave casuale cambia e ogni riavvio rifà la verifica)
SESSIONE_MINUTI = int(os.environ.get("SESSIONE_MINUTI", "60"))
SESSIONI_ORA = int(os.environ.get("SESSIONI_ORA", "60"))                 # verifiche per IP all'ora
# avviso email solo quando la stessa rete supera i limiti almeno AVVISO_429_SOGLIA volte al giorno per
# AVVISO_429_GIORNI giorni consecutivi; i conteggi (con gli IP) restano AVVISO_429_CONSERVA_GIORNI giorni
AVVISO_429_SOGLIA = int(os.environ.get("AVVISO_429_SOGLIA", "20"))
AVVISO_429_GIORNI = int(os.environ.get("AVVISO_429_GIORNI", "3"))
AVVISO_429_CONSERVA_GIORNI = int(os.environ.get("AVVISO_429_CONSERVA_GIORNI", "7"))
PROTEZIONE_DIR = Path(os.environ.get("PROTEZIONE_DIR", str(DATI / "protezione")))

# ortofoto (fase 10, Fase B; servizio/ortofoto.py): TOML delle fonti (copiati nell'immagine da fase10-edifici3d/ortofoto),
# copia su disco delle tessere, fonti spente senza toccare i TOML, limite per IP
_FONTI_REPO = Path(__file__).resolve().parents[2] / "fase10-edifici3d" / "ortofoto"
ORTOFOTO_FONTI = Path(os.environ.get("ORTOFOTO_FONTI") or ("/app/ortofoto_fonti" if Path("/app/ortofoto_fonti").exists()
                                                           else str(_FONTI_REPO)))
CARTELLA_ORTOFOTO = Path(os.environ.get("CARTELLA_ORTOFOTO_INTERNA", str(DATI / "ortofoto")))
ORTOFOTO_SPENTE = {s.strip() for s in os.environ.get("ORTOFOTO_SPENTE", "").split(",") if s.strip()}
ORTOFOTO_SOLO_CONFERMATE = os.environ.get("ORTOFOTO_SOLO_CONFERMATE", "false").lower() == "true"
ORTOFOTO_GIORNI = int(os.environ.get("ORTOFOTO_GIORNI", "180"))          # validità della copia di una tessera
ORTOFOTO_MAX_GB = float(os.environ.get("ORTOFOTO_MAX_GB", "15"))          # tetto della copia su disco
ORTOFOTO_CACHE_S = int(os.environ.get("ORTOFOTO_CACHE_S", "2592000"))     # Cache-Control verso browser e Cloudflare (30 giorni)
# (09/11/2026, prove J10: migliaia di 429 in Modelli 3D) contano solo le tessere chieste davvero alla fonte (non in copia);
# una sessione intensa in 3D (viste inclinate, più fonti, più zoom) ne chiede facilmente qualche migliaio all'ora
ORTOFOTO_ORA = int(os.environ.get("ORTOFOTO_ORA", "12000"))               # tessere scaricate dalla fonte per IP all'ora
STRATI_ORA = int(os.environ.get("STRATI_ORA", "12000"))                   # tessere di particelle e contorni dalla fonte per IP all'ora
# tessere servite dalla copia su disco (ortofoto, strati, terreno insieme): non toccano le fonti esterne, tetto anti-abuso
TESSERE_COPIA_ORA = int(os.environ.get("TESSERE_COPIA_ORA", "60000"))
ORTOFOTO_ATTESA_S = float(os.environ.get("ORTOFOTO_ATTESA_S", "8"))       # attesa massima del turno verso la fonte (09/11/2026: 6 → 8)
# (09/11/2026 c) tempo massimo di una chiamata alla fonte: attesa del turno + chiamata restano sotto i 30 s di Caddy
# (09/11/2026 d) 12 → 18 s: in Q5 AGEA 2012 dal server era lenta (tessere «fonte»); attesa 8 + 18 < 30 s di Caddy
ORTOFOTO_TIMEOUT_S = float(os.environ.get("ORTOFOTO_TIMEOUT_S", "18"))
# (31/12/2026) tetti stimati da ortofoto e LiDAR (fase 10, tetti_stimati.py): tessere AGEA scaricate all'ora per leggere i
# tetti quando non sono già in copia (~90 per cella). L'interruttore è TETTI_STIMATI (true/false), letto dalla fase 10
TETTI_TESSERE_ORA = int(os.environ.get("TETTI_TESSERE_ORA", "2000"))
# strati sopra le ortofoto (particelle catastali, contorni degli edifici; servizio/strati.py, 05/11/2026): spenti dal .env
STRATI_SPENTI = {s.strip() for s in os.environ.get("STRATI_SPENTI", "").split(",") if s.strip()}

# ripiego OpenStreetMap per Modelli 3D (servizio/edifici_osm.py, decisione di Paolo del 07/11/2026): edifici OSM intorno
# al punto dall'API Overpass dove non c'è un archivio DBTR. EDIFICI_OSM=false lo spegne (la rotta risponde 404).
EDIFICI_OSM = os.environ.get("EDIFICI_OSM", "true").lower() not in ("false", "0", "no", "spento")
# (09/11/2026) EDIFICI_OSM_ORA conta solo le richieste che vanno davvero a Overpass o al WFS regionale (cella non in copia),
# comprese le tessere OSM dei «Contorni degli edifici»; le celle in copia contano in EDIFICI_OSM_COPIA_ORA
EDIFICI_OSM_ORA = int(os.environ.get("EDIFICI_OSM_ORA", "300"))            # richieste a Overpass per IP all'ora
EDIFICI_OSM_COPIA_ORA = int(os.environ.get("EDIFICI_OSM_COPIA_ORA", "3000"))  # richieste servite dalla copia per IP all'ora
EDIFICI_OSM_TETTO_ORA = int(os.environ.get("EDIFICI_OSM_TETTO_ORA", "300"))  # chiamate a Overpass all'ora per tutto il sito
EDIFICI_OSM_GIORNI = int(os.environ.get("EDIFICI_OSM_GIORNI", "30"))       # validità della copia su disco di una cella
EDIFICI_OSM_ATTESA_S = float(os.environ.get("EDIFICI_OSM_ATTESA_S", "15"))  # attesa massima del turno (una chiamata alla volta)
EDIFICI_OSM_TIMEOUT_S = float(os.environ.get("EDIFICI_OSM_TIMEOUT_S", "30"))  # per istanza di Overpass (due istanze + attesa < 100 s di Cloudflare)
# istanze di Overpass (separate da virgola, in ordine); vuoto = quelle dello strato «osm_edifici» (ortofoto/strati/edifici.toml)
EDIFICI_OSM_URL = [u.strip() for u in os.environ.get("EDIFICI_OSM_URL", "").split(",") if u.strip()]
# sagome regionali al volo con le altezze OSM (08/11/2026, servizio/edifici_osm.py, edifici3d/sagome_regionali.py): dove la
# Regione pubblica le sagome aperte senza altezze (Veneto, IODL 2.0) la rotta /api/edifici/osm dà quelle sagome con le
# altezze di OpenStreetMap. EDIFICI_REGIONALI=false le spegne (resta il ripiego OSM di prima).
EDIFICI_REGIONALI = os.environ.get("EDIFICI_REGIONALI", "true").lower() not in ("false", "0", "no", "spento")
EDIFICI_REGIONALI_TETTO_ORA = int(os.environ.get("EDIFICI_REGIONALI_TETTO_ORA", "300"))   # chiamate ai WFS regionali all'ora
EDIFICI_REGIONALI_TIMEOUT_S = float(os.environ.get("EDIFICI_REGIONALI_TIMEOUT_S", "30"))
# (30/11/2026) sagome del DBSN dell'IGM con le altezze del LiDAR PST (servizio/edifici_osm.py, edifici3d/dbsn.py): nelle
# province preparate (`edifici3d dbsn`, GeoPackage in CARTELLA_DBSN) la rotta /api/edifici/osm dà le sagome DBSN al posto
# di quelle OSM; le altezze si misurano dal LiDAR del MASE sul momento, una cella di 0,01° alla volta in sottofondo
# (raster in CARTELLA_DBSN/_tmp, cancellati subito). EDIFICI_DBSN=false spegne le sagome, LIDAR_PST=false le misure.
EDIFICI_DBSN = os.environ.get("EDIFICI_DBSN", "true").lower() not in ("false", "0", "no", "spento")
CARTELLA_DBSN = Path(os.environ.get("CARTELLA_DBSN", str(DATI / "dbsn")))
LIDAR_PST = os.environ.get("LIDAR_PST", "true").lower() not in ("false", "0", "no", "spento")
LIDAR_PST_TETTO_ORA = int(os.environ.get("LIDAR_PST_TETTO_ORA", "60"))      # celle misurate all'ora per tutto il sito
LIDAR_PST_CODA_MAX = int(os.environ.get("LIDAR_PST_CODA_MAX", "40"))        # celle in attesa al massimo
LIDAR_PST_RIPROVA_ORE = float(os.environ.get("LIDAR_PST_RIPROVA_ORE", "24"))  # dopo un errore si riprova la cella dopo
# (11/12/2026, Paolo: «aggiungi anche la protezione alla coda») una cella che dura più di tanti secondi è considerata
# bloccata (il 10/12 sera la coda di Padova è rimasta ferma finché non si è riavviata l'api): la coda riparte con un filo
# nuovo e la cella bloccata si riprova dopo LIDAR_PST_RIPROVA_ORE
LIDAR_PST_LAVORO_MAX_S = float(os.environ.get("LIDAR_PST_LAVORO_MAX_S", "900"))
# (30/11/2026, tappa 4) altezze GHSL GHS-BUILT-H del JRC (edifici3d/ghsl.py): ultimo gradino prima dei 9 m per le sagome
# DBSN (colonna h_ghsl), regionali al volo e OSM al volo, se il raster è sul server. GHSL=false le spegne.
GHSL = os.environ.get("GHSL", "true").lower() not in ("false", "0", "no", "spento")
GHSL_FILE = Path(os.environ.get("GHSL_FILE", str(DATI / "ghsl" / "ghs_built_h_italia.tif")))
# istanza di riserva di Overpass comune allo strato OSM e al ripiego (07/11/2026: Overpass API Europa, ovp.dresel.systems,
# al posto di maps.mail.ru): assente = quella del TOML; presente ma vuota = nessuna riserva (se dal server non risponde)
OVERPASS_RISERVA = ([u.strip() for u in os.environ["OVERPASS_RISERVA"].split(",") if u.strip()]
                    if "OVERPASS_RISERVA" in os.environ else None)

# confronto PVGIS (fase 10, Fase B; servizio/pvgis.py): chiamato dal server (PVGIS non ha CORS), con copia delle risposte
PVGIS_URL = os.environ.get("PVGIS_URL", "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc")
PVGIS_AL_SECONDO = float(os.environ.get("PVGIS_AL_SECONDO", "20"))       # il JRC ammette 30 chiamate/s per IP: margine
PVGIS_ORA = int(os.environ.get("PVGIS_ORA", "60"))                        # confronti per IP all'ora
PVGIS_CACHE_GIORNI = int(os.environ.get("PVGIS_CACHE_GIORNI", "90"))
# orizzonte lontano dal Copernicus DEM 90 m (servizio/orizzonte.py, stessi file .om su S3 della fase 3)
# terreno della pagina 3D su richiesta (07/11/2026, servizio/terreno.py): DTM come COG in CARTELLA_TERRENO (comando
# dtm-server della fase 10), tessere Terrarium copiate in CARTELLA_TERRENO_TESSERE
TERRENO_ATTIVO = os.environ.get("TERRENO_ATTIVO", "true").lower() != "false"
CARTELLA_TERRENO = Path(os.environ.get("CARTELLA_TERRENO", str(DATI / "terreno")))
CARTELLA_TERRENO_TESSERE = Path(os.environ.get("CARTELLA_TERRENO_TESSERE", str(DATI / "terreno_tessere")))
TERRENO_ZOOM_MIN = int(os.environ.get("TERRENO_ZOOM_MIN", "8"))
TERRENO_MAX_GB = float(os.environ.get("TERRENO_MAX_GB", "5"))
TERRENO_CACHE_S = int(os.environ.get("TERRENO_CACHE_S", "2592000"))      # 30 giorni
TERRENO_ORA = int(os.environ.get("TERRENO_ORA", "6000"))                 # tessere da generare per IP all'ora (09/11/2026: 3000 → 6000)
TERRENO_PARALLELE = int(os.environ.get("TERRENO_PARALLELE", "2"))        # tessere generate insieme
TERRENO_ATTESA_S = float(os.environ.get("TERRENO_ATTESA_S", "10"))
# (19/11/2026) DTM nazionale 5 m HR-DTM-5m del CNR-IRPI (Zenodo, doi:10.5281/zenodo.24009736, versione 1.3, CC BY 4.0),
# letto a distanza (COG, 34 GB: non si copia sul server) dopo i DTM regionali e prima del Copernicus; "" lo spegne.
# Dopo un errore di rete la fonte si salta per TERRENO_NAZIONALE_PAUSA_S secondi (si usa il Copernicus)
TERRENO_NAZIONALE_URL = os.environ.get(
    "TERRENO_NAZIONALE_URL", "https://zenodo.org/records/24009736/files/HRDM5m_20261030_cog.tif?download=1")
TERRENO_NAZIONALE_PAUSA_S = float(os.environ.get("TERRENO_NAZIONALE_PAUSA_S", "600"))
TERRENO_NAZIONALE_TIMEOUT_S = int(os.environ.get("TERRENO_NAZIONALE_TIMEOUT_S", "10"))
ORIZZONTE_RAGGIO_KM = float(os.environ.get("ORIZZONTE_RAGGIO_KM", "25"))
ORIZZONTE_ORA = int(os.environ.get("ORIZZONTE_ORA", "120"))               # profili per IP all'ora

# pagina di stato interna degli edifici (fase 10, Fase C; servizio/interno.py): Cloudflare Access verificato sul server.
# Team domain (es. <team>.cloudflareaccess.com) e audience (AUD tag dell'applicazione Access) solo nel .env; senza i due
# valori le rotte /api/interno/* rispondono 503. CF_ACCESS_EMAIL: email ammesse (facoltativo, separate da virgola).
CF_ACCESS_TEAM_DOMAIN = os.environ.get("CF_ACCESS_TEAM_DOMAIN", "")
CF_ACCESS_AUD = os.environ.get("CF_ACCESS_AUD", "")
CF_ACCESS_EMAIL = os.environ.get("CF_ACCESS_EMAIL", "")
EDIFICI_STATO = Path(os.environ.get("EDIFICI_STATO", str(DATI / "edifici_stato")))          # stato.json della pipeline
CARTELLA_EDIFICI_INTERNA = Path(os.environ.get("CARTELLA_EDIFICI_INTERNA", str(DATI / "edifici")))
INTERNO_ORA = int(os.environ.get("INTERNO_ORA", "300"))                   # richieste per IP all'ora alle rotte interne

# «Aggiungi DBTR» (07/11/2026, decisione di Paolo; servizio/dbtr_coda.py): DB topografici caricati dagli utenti (solo con
# il loro consenso) in una coda sul server, preparati dal servizio edifici-coda e messi nell'archivio comune solo dopo
# l'approvazione nella pagina interna. File a pezzi (Cloudflare accetta al più 100 MB per richiesta; Caddy 40 MB su
# /api/dbtr/*). DBTR_CODA=false spegne il caricamento (404); la lettura nel browser resta.
DBTR_CODA = os.environ.get("DBTR_CODA", "true").lower() not in ("false", "0", "no", "spento")
CARTELLA_CODA_DBTR = Path(os.environ.get("CARTELLA_CODA_DBTR", str(DATI / "edifici_coda")))
DBTR_MAX_MB = float(os.environ.get("DBTR_MAX_MB", "300"))                 # dimensione massima di un file (zip o GeoPackage)
DBTR_PEZZO_MB = float(os.environ.get("DBTR_PEZZO_MB", "32"))              # pezzo di ogni richiesta (sotto i 40 MB di Caddy)
DBTR_CARICAMENTI_GIORNO = int(os.environ.get("DBTR_CARICAMENTI_GIORNO", "3"))  # file proposti per IP ogni 24 ore
DBTR_PEZZI_ORA = int(os.environ.get("DBTR_PEZZI_ORA", "60"))              # pezzi per IP all'ora (60 × 32 MB)
DBTR_CODA_MAX = int(os.environ.get("DBTR_CODA_MAX", "20"))                # richieste aperte (non ancora approvate o rifiutate)
DBTR_CODA_MAX_GB = float(os.environ.get("DBTR_CODA_MAX_GB", "4"))         # spazio occupato dalla coda
DBTR_LIBERO_MIN_GB = float(os.environ.get("DBTR_LIBERO_MIN_GB", "10"))    # spazio libero che deve restare sul disco

# «Stato della rete elettrica» e «Cabine primarie» (17/11/2026; servizio/rete.py). Database SQLite scritto solo dal worker
# (nel container /dati/rete/rete.sqlite, sul server /srv/energia/dati/rete/rete.sqlite) e letto dalle rotte /api/rete/…:
# interruzioni e-distribuzione ogni RETE_INTERRUZIONI_MIN minuti, saturazione dei trasformatori (comuniServiti) ogni notte
# alle RETE_SATURAZIONE_ORA (ora italiana; 1:15, prima dei mercati delle 2:30, del LiDAR delle 3:30 e dell'aggiornamento
# da GitHub delle 4:40), pausa di almeno 4 s tra le province. Tabella di raccordo (posizioni OSM, ODbL; codici GSE) in
# RETE_RACCORDO. RETE_ATTIVA=false spegne i due lavori del worker (le rotte restano e leggono il database com'è).
RETE_DB = Path(os.environ.get("RETE_DB") or str(DATI / "rete" / "rete.sqlite"))
RETE_RACCORDO = Path(os.environ.get("RETE_RACCORDO") or str(RETE_DB.parent / "raccordo_cp.csv"))
RETE_ATTIVA = os.environ.get("RETE_ATTIVA", "true").lower() not in ("false", "0", "no", "spento")
RETE_INTERRUZIONI_MIN = max(5, int(os.environ.get("RETE_INTERRUZIONI_MIN", "15")))
RETE_SATURAZIONE_ORA = os.environ.get("RETE_SATURAZIONE_ORA", "01:15")
RETE_PAUSA_S = max(4.0, float(os.environ.get("RETE_PAUSA_S", "4")))     # mai sotto i 4 s (contratto del 17/11/2026)
RETE_ORA = int(os.environ.get("RETE_ORA", "1200"))                      # richieste /api/rete/… per IP all'ora
# (17/11/2026, decisione di Paolo) email all'amministratore SOLO se le interruzioni non si leggono da più di RETE_AVVISO_ORE
# ore consecutive, oppure se più di RETE_AVVISO_PROVINCE province non sono aggiornate con successo da più di RETE_AVVISO_ORE
# ore consecutive; una sola email per episodio, nessun'altra
RETE_AVVISO_ORE = float(os.environ.get("RETE_AVVISO_ORE", "72"))
RETE_AVVISO_PROVINCE = int(os.environ.get("RETE_AVVISO_PROVINCE", "5"))
# (10/12/2026, scelta B di Paolo) e-distribuzione non ha ancora pubblicato il periodo (quasi tutte le province «OK» ma
# senza comuni): niente email delle province ferme per questi giorni dal primo giro vuoto
RETE_NON_PUBBLICATO_GIORNI = float(os.environ.get("RETE_NON_PUBBLICATO_GIORNI", "30"))
# (20/11/2026) aree convenzionali del GSE: le legge solo il browser (pagine Cabine primarie e Comunità energetiche); il
# worker controlla una volta al mese, il giorno GSE_CONTROLLO_GIORNO dalle GSE_CONTROLLO_ORA (ora italiana), che il
# servizio risponda (una sola richiesta ?f=json, nessun dato salvato) e manda un'email solo se non risponde
GSE_CONTROLLO_GIORNO = int(os.environ.get("GSE_CONTROLLO_GIORNO", "3"))
GSE_CONTROLLO_ORA = int(os.environ.get("GSE_CONTROLLO_ORA", "7"))

# (20/11/2026) dati di Terna (servizio/terna.py; pagine «Produzione e consumi di elettricità» e «Carichi elettrici»).
# Decisione di Paolo: si caricano sul server per le elaborazioni del sito ma non si scaricano dal sito; mai nel repository.
# Niente dati di prezzo o di mercato di Terna (cataloghi Market e Fees esclusi: solo uso interno come GME ed EEX).
TERNA_DATI = Path(os.environ.get("TERNA_DATI") or str(DATI / "terna"))
# statistiche annuali dal Download Center (fase 15, terna_dc.scarica; nessuna chiave, nessuna quota): una volta al mese,
# il giorno ELETTRICITA_GIORNO dalle ELETTRICITA_ORA (ora italiana); subito se l'archivio delle statistiche è vuoto
ELETTRICITA_GIORNO = int(os.environ.get("ELETTRICITA_GIORNO", "5"))
ELETTRICITA_ORA = os.environ.get("ELETTRICITA_ORA", "05:00")
# API ufficiale (https://developer.terna.it, OAuth2 client_credentials). Le due chiavi stanno SOLO nel .env del server;
# senza, la parte dell'API non parte (riga nel registro, nessuna email). Una sola applicazione: mai altre chiavi per
# aggirare i limiti di Terna (1 richiesta al secondo, 300 al giorno). TERNA_API_TETTO è il nostro tetto giornaliero
# (contatore in TERNA_DATI/quota_api.json, azzerato a mezzanotte, ora italiana), mai sopra 300.
TERNA_CLIENT_ID = os.environ.get("TERNA_CLIENT_ID", "")
# (04/12/2026) ENTSO-E Transparency Platform: produzione per fonte di ogni zona di mercato (A75) per «Carichi elettrici».
# Token personale di Paolo, SOLO nel .env (mai nel codice, nei documenti, nei registri). Vuoto = niente ENTSO-E (la
# pagina resta con le fonti dell'Italia). Archivio in ENTSOE_DATI (mai servito, mai nel repository). Al primo giro si
# scarica da ENTSOE_DA (predefinito: il primo mese dell'archivio di Terna) al più ENTSOE_RICHIESTE richieste per giorno
# (7 per mese); ogni giorno si rifanno gli ultimi ENTSOE_RIFAI mesi (i dati di ENTSO-E si correggono nei giorni dopo).
ENTSOE_TOKEN = os.environ.get("ENTSOE_TOKEN", "")
ENTSOE_DATI = Path(os.environ.get("ENTSOE_DATI") or str(DATI / "entsoe"))
ENTSOE_DA = os.environ.get("ENTSOE_DA", "")
ENTSOE_RICHIESTE = max(7, int(os.environ.get("ENTSOE_RICHIESTE", "350")))
ENTSOE_RIFAI = max(1, int(os.environ.get("ENTSOE_RIFAI", "2")))
# (10/12/2026) flussi fisici A11 tra le zone e alle frontiere (intensità di carbonio del consumo e frecce dei flussi):
# 16 collegamenti, 2 richieste per collegamento e mese (fino a 4 alle frontiere dove si prova anche l'Italia intera), al
# più ENTSOE_RICHIESTE_FLUSSI richieste al giorno; stessi mesi e stesso ENTSOE_RIFAI della A75.
ENTSOE_RICHIESTE_FLUSSI = max(40, int(os.environ.get("ENTSOE_RICHIESTE_FLUSSI", "350")))
TERNA_CLIENT_SECRET = os.environ.get("TERNA_CLIENT_SECRET", "")
TERNA_API_TETTO = max(0, min(300, int(os.environ.get("TERNA_API_TETTO", "250"))))
TERNA_PAUSA_S = max(1.0, float(os.environ.get("TERNA_PAUSA_S", "1.1")))     # mai sotto 1 s (vale anche per il Download Center)
# lavoro terna-api: ogni giorno dalle TERNA_API_ORA (ora italiana) il giorno prima dall'API (e quelli rimasti indietro,
# al più TERNA_API_GIORNI_MAX), l'IMCEI del mese, TERNA_STORICO_MESI mesi di storico dal Download Center (dal
# TERNA_STORICO_INIZIO, ripreso da dove era rimasto), poi i file di «Carichi elettrici». Dopo un 429 o un 5xx si riprova
# dopo TERNA_RIPROVA_MIN minuti (al più TERNA_RIPROVA_MAX volte al giorno), senza ripetere subito le richieste.
# (22/11/2026) «Suolo e aree agricole» (fase 16): dati ISPRA/SNPA e ISTAT (CC BY 4.0) in SUOLO_DATI, controllati una volta
# al mese il giorno SUOLO_GIORNO dalle SUOLO_ORA (ora italiana), subito se il sito non ha ancora i file; si ricostruisce
# solo quando cambia il file ISPRA (nome con anno e versione) o un dataset ISTAT. Con SUOLO_CARTE=1 (predefinito) il lavoro
# scarica anche la carta dei cambiamenti più recente e la carta di uso del suolo (~800 MB, di solito una volta l'anno) e
# fa l'incrocio del suolo agricolo consumato (fase16-suolo/suolo/agricolo.py, ~2 minuti); 0 per saltarlo.
SUOLO_DATI = Path(os.environ.get("SUOLO_DATI") or str(DATI / "suolo"))
SUOLO_GIORNO = int(os.environ.get("SUOLO_GIORNO", "6"))
SUOLO_ORA = os.environ.get("SUOLO_ORA", "05:30")
SUOLO_CARTE = os.environ.get("SUOLO_CARTE", "1") not in ("0", "", "no", "false")
TERNA_API_ORA = os.environ.get("TERNA_API_ORA", "06:30")
TERNA_API_GIORNI_MAX = max(1, int(os.environ.get("TERNA_API_GIORNI_MAX", "7")))
TERNA_STORICO_INIZIO = os.environ.get("TERNA_STORICO_INIZIO", "2021-01")
TERNA_STORICO_MESI = max(0, int(os.environ.get("TERNA_STORICO_MESI", "6")))
TERNA_IMCEI_GIORNO = int(os.environ.get("TERNA_IMCEI_GIORNO", "20"))       # dal giorno 20 si cerca il mese nuovo dell'IMCEI
TERNA_RIPROVA_MIN = max(15, int(os.environ.get("TERNA_RIPROVA_MIN", "60")))
TERNA_RIPROVA_MAX = int(os.environ.get("TERNA_RIPROVA_MAX", "4"))
# (22/11/2026, Paolo: il buco del 14-15 gennaio 2026) giorni mancanti dentro i mesi già archiviati (carico, produzione,
# rinnovabili): a ogni giro si riprovano al più TERNA_BUCHI_MESI mesi (un tentativo al giorno per mese), dall'API giorno
# per giorno se c'è quota, altrimenti il mese intero dal Download Center; dopo TERNA_BUCHI_PROVE tentativi il buco è
# «definitivo» (Terna non ha i dati) e non si riprova più.
TERNA_BUCHI_MESI = max(0, int(os.environ.get("TERNA_BUCHI_MESI", "3")))
TERNA_BUCHI_PROVE = max(1, int(os.environ.get("TERNA_BUCHI_PROVE", "14")))
# email all'amministratore una volta per episodio se né l'API né il Download Center aggiornano l'archivio da più di
# TERNA_AVVISO_GIORNI giorni (le chiavi mancanti non contano: è una configurazione, non un guasto)
TERNA_AVVISO_GIORNI = float(os.environ.get("TERNA_AVVISO_GIORNI", "3"))
# (22/11/2026) «Dati pluviometrici» (Clima e meteo, servizio/radar.py): solo il «Merging» del Dipartimento della Protezione
# Civile (radar corretto con i pluviometri, CUM3/6/12/24, CC BY-SA 4.0), letto con la libreria dpc-radar (Apache-2.0); fini
# statistici, non di allerta (decisioni di Paolo del 22/11/2026). Il worker, in un thread a parte ogni RADAR_MIN minuti
# (30, come il DPC): ultimo frame di ogni prodotto controllato contro quello di 30 minuti prima, immagini PNG della mappa
# per RADAR_GIORNI_MAPPA giorni in RADAR_SITO, archivio delle mappe CUM3 e CUM24 per RADAR_ARCHIVIO_ANNI anni (10,
# decisione di Paolo; ~250 MB l'anno) e valori per comune per sempre in RADAR_DATI, recupero all'indietro fino a
# RADAR_RECUPERO_GIORNI giorni (il DPC tiene le mappe ~5 mesi), al più RADAR_SCARICHI frame per giro. Sotto
# RADAR_SPAZIO_MIN_GB GB liberi l'archivio delle mappe si ferma (email una volta). RADAR_ATTIVO=false spegne il lavoro.
RADAR_ATTIVO = os.environ.get("RADAR_ATTIVO", "true").lower() not in ("false", "0", "no", "spento")
RADAR_DATI = Path(os.environ.get("RADAR_DATI") or str(DATI / "radar"))
RADAR_SITO = Path(os.environ.get("RADAR_SITO") or str(SITO_DATI / "radar"))
RADAR_MIN = max(30, int(os.environ.get("RADAR_MIN", "30")))
RADAR_GIORNI_MAPPA = max(1, int(os.environ.get("RADAR_GIORNI_MAPPA", "7")))
RADAR_ARCHIVIO_ANNI = max(1, int(os.environ.get("RADAR_ARCHIVIO_ANNI", "10")))
RADAR_RECUPERO_GIORNI = max(0, int(os.environ.get("RADAR_RECUPERO_GIORNI", "150")))
RADAR_SCARICHI = max(1, int(os.environ.get("RADAR_SCARICHI", "60")))
RADAR_SPAZIO_MIN_GB = float(os.environ.get("RADAR_SPAZIO_MIN_GB", "5"))
ATLANTE_ORA = int(os.environ.get("ATLANTE_ORA", "300"))                   # (06/12/2026) richieste /api/atlante/… per IP all'ora
RADAR_ORA = int(os.environ.get("RADAR_ORA", "1200"))                     # richieste /api/radar/… per IP all'ora
RADAR_AVVISO_ORE = float(os.environ.get("RADAR_AVVISO_ORE", "12"))      # email se nessun giro riesce da tante ore

# (18/12/2026, decisione di Paolo, opzione A) «Famiglie raggiunte da FTTH (stima)» per comune dalla AGCOM Broadband Map
# (servizio/banda_larga.py). Archivio in AGCOM_DATI (sul server /srv/energia/dati/agcom, mai nel repository). Lavoro
# trimestrale del worker nei mesi AGCOM_MESI, il giorno AGCOM_GIORNO dalle AGCOM_ORA (ora italiana): controlla nel catalogo
# ArcGIS della Broadband Map l'ultima rilevazione pubblicata; se c'è un file per comune (AGCOM_FTTH_URL, oppure un file
# messo a mano in AGCOM_DATI/ingresso) lo legge e rifà l'archivio. Licenza «da confermare»: valore SOLO A VIDEO.
AGCOM_DATI = Path(os.environ.get("AGCOM_DATI") or str(DATI / "agcom"))
AGCOM_FTTH_URL = os.environ.get("AGCOM_FTTH_URL", "").strip()          # file per comune (CSV o XLSX) di «Reportistica & Open Maps»
AGCOM_CATALOGO = os.environ.get("AGCOM_CATALOGO", "https://geo3.agcom.it/MapET-SFS/rest/services").rstrip("/")
AGCOM_ATTIVO = os.environ.get("AGCOM_ATTIVO", "true").lower() not in ("false", "0", "no", "spento")
AGCOM_MESI = [int(m) for m in os.environ.get("AGCOM_MESI", "1,4,7,10").split(",") if m.strip()]
AGCOM_GIORNO = int(os.environ.get("AGCOM_GIORNO", "20"))
AGCOM_ORA = int(os.environ.get("AGCOM_ORA", "7"))

# (02/01/2027, fase 21, richiesta di Paolo) Statistiche › «Archivio normativo»: il worker cerca atti regionali nuovi nei giorni
# NORMATIVA_GIORNI (0 = lunedì) dalle NORMATIVA_ORA (ora italiana) e li pubblica da solo in NORMATIVA_SITO/indice.json, letto
# dalla pagina; la memoria del giro sta in NORMATIVA_DATI. La copertura sulla mappa non cambia da sola.
NORMATIVA_ATTIVA = os.environ.get("NORMATIVA_ATTIVA", "true").lower() not in ("false", "0", "no", "spento")
NORMATIVA_GIORNI = [int(g) for g in os.environ.get("NORMATIVA_GIORNI", "0,3").split(",") if g.strip()]
NORMATIVA_ORA = int(os.environ.get("NORMATIVA_ORA", "7"))
NORMATIVA_DATI = Path(os.environ.get("NORMATIVA_DATI") or str(DATI / "normativa"))
NORMATIVA_SITO = Path(os.environ.get("NORMATIVA_SITO") or str(SITO_DATI / "normativa_novita"))

# (18/12/2026, fase 19, decisione di Paolo) Rinnovabili › «Opportunità idroelettriche» (servizio/idro.py): al massimo
# IDRO_ORA scouting all'ora per IP (limite «idro_valutazioni»; approfondimenti e relazioni della stessa analisi non contano
# di nuovo). Archivi in CARTELLA_IDRO (rete, portate, impianti; vedi fase19-idroelettrico/CONTRATTO.md).
IDRO_ORA = int(os.environ.get("IDRO_ORA", "10"))
CARTELLA_IDRO = Path(os.environ.get("CARTELLA_IDRO") or (DATI / "idro"))
