"""«Stato della rete elettrica» e «Cabine primarie» (17/11/2026, contratto comune dei tre agenti).

Database SQLite in C.RETE_DB (sul server /srv/energia/dati/rete/rete.sqlite), scritto **solo dal worker**:
  * interruzioni ogni C.RETE_INTERRUZIONI_MIN minuti (15) dallo strato pubblico di e-distribuzione
    `ITA_power_cut_map_layer_View/FeatureServer/0` (`raccogli_interruzioni`): una riga per `id_interruzione` con
    prima e ultima lettura in cui compare e `chiusa_il` (prima lettura completa in cui non compare più), più una riga
    per cabina secondaria (`cod_cs`) coinvolta; clienti = massimo visto. Date «gg/mm/aaaa HH:MM» in ora italiana → ISO.
    Durata stimata = ultima lettura in cui compare − `data_interruzione` (dichiarata nelle risposte). Chiusa dopo un buco
    nelle letture di più di BUCO_MIN minuti (09/12/2026): durata «non nota», fuori da medie e massimi (`durata_incerta`).
  * saturazione ogni notte (`aggiorna_saturazione`): `comuniServiti` di e-distribuzione per tutte le province
    (gettone nuovo per ogni chiamata, intestazioni Origin/Referer, pausa ≥ 4 s, chi fallisce si ritenta alla fine;
    **il gettone non viene mai registrato**), `ProvinceCritiche_View` (elenco province) e `View_ComuniGestitiED2021Is`
    (`servitoed`: comuni dove il distributore è un altro). Una fotografia per mese e provincia (l'ultima del mese).
    Una risposta «OK» senza comuni (vista dal vivo per 099 e 040 il 10/12/2026) è un errore della provincia: si ritenta e
    la fotografia di prima resta.
  * inversione di flusso (10/12/2026, richiesta di Paolo; `aggiorna_inversioni`, nello stesso giro notturno dopo la
    saturazione): `livelloCP.NTH` di e-distribuzione per provincia (sezioni AT/MT con inversione del flusso verso la rete
    nazionale per almeno l'1 % e il 5 % delle ore dell'anno precedente, TICA art. 4.2 lett. c). Stesso gettone, stesse
    intestazioni e pause, registro a parte (`tentativi_inversioni`: nessuna email). Una fotografia per mese e provincia.
    Abbinamento con la saturazione su cabina, trasformatore e montante (`_abbina_inversioni`).
Letture: rotte /api/rete/… (in fondo al file) e la tabella di raccordo C.RETE_RACCORDO (`raccordo_cp.csv` dell'agente
DATI: posizioni OSM → ODbL, `COD_AC` del GSE, gestore). Nessuna geometria del GSE passa dal server.
Servizio delle aree convenzionali del GSE (`URL_GSE_AREE`, 20/11/2026): letto solo dal browser; qui il controllo mensile
del worker (`controlla_servizio_gse`, una richiesta ?f=json, nessun dato salvato).

Criticità del comune: `classe_comune` (regola del contratto; copia identica di `fase7-territorio/territorio/cabine.py`,
da unificare al merge).

  python -m servizio.worker rete-interruzioni | rete-saturazione | rete-inversioni      una sola esecuzione
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import logging
import re
import sqlite3
import threading
import time
import unicodedata
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from . import config as C, protezione as P

log = logging.getLogger("rete")
ROMA = ZoneInfo("Europe/Rome")

# ---------------------------------------------------------------------------------------------- fonti (un solo punto)
ARCGIS = "https://dpa-portalgis.enel.com/server/rest/services/Hosted"
URL_INTERRUZIONI = f"{ARCGIS}/ITA_power_cut_map_layer_View/FeatureServer/0/query"
URL_PROVINCE = f"{ARCGIS}/ProvinceCritiche_View/FeatureServer/0/query"
URL_COMUNI_ED = f"{ARCGIS}/View_ComuniGestitiED2021Is/FeatureServer/0/query"
PAGINA_AREE = "https://www.e-distribuzione.it/a-chi-ci-rivolgiamo/produttori/aree-critiche.html"
URL_GETTONE = "https://www.e-distribuzione.it/content/e-distribuzione/it/homepage/_jcr_content.tokenservice.html"
URL_COMUNI_SERVITI = "https://xs-portale-pubblico-api-mngmt.de-c1.eu1.cloudhub.io/v1/precar/determina40/comuniServiti"
# (10/12/2026) scheda «Sezioni AT/MT con inversione del flusso di energia» della stessa pagina (aree-critiche.js, selLivelloCP)
URL_LIVELLO_CP = "https://xs-portale-pubblico-api-mngmt.de-c1.eu1.cloudhub.io/aui/v1/AreeCritiche/livelloCP.NTH"
INTESTAZIONI = {"User-Agent": "EuGEnio/1.0 (+https://eugenio.statocritico.it) - stato della rete elettrica",
                "Origin": "https://www.e-distribuzione.it", "Referer": PAGINA_AREE}
# (20/11/2026) servizio pubblico del GSE con le aree convenzionali delle cabine primarie (strato 0 = AC_2025): i perimetri
# li legge SOLO il browser dell'utente (rete.js, GSE.SERVIZIO, stesso indirizzo); qui serve solo al controllo mensile del
# worker (`controlla_servizio_gse`). Quando il GSE pubblicherà AC_Comuni_2027 il nome cambierà: va cambiato qui e in rete.js.
URL_GSE_AREE = "https://services-eu1.arcgis.com/sawHMGY9o8rHlY2j/arcgis/rest/services/AC_Comuni_2025/FeatureServer"
PAGINA_GSE_AREE = "https://www.gse.it/servizi-per-te/autoconsumo/mappa-interattiva-delle-cabine-primarie"
PAGINA_ARCGIS = 1000          # maxRecordCount degli strati e-distribuzione
MIN_COMUNI_ED = 1000          # sotto questa soglia la lettura dei comuni gestiti è incompleta: si tiene quella di prima

CAMPI_INTERRUZIONI = ("id_interruzione", "cod_cs", "latitudine", "longitudine", "comune", "provincia", "regione",
                      "descrizione_territoriale", "causa_disalimentazione", "causa_interruzione", "num_cli_disalim",
                      "data_interruzione", "data_prev_ripristino", "dataultimoaggiornamento", "cft", "note")

FONTE_ED = "Fonte: e-distribuzione S.p.A., mappa delle Aree critiche e mappa delle interruzioni"
FONTE_INV = "Fonte: e-distribuzione S.p.A., mappa delle Aree critiche (sezioni AT/MT con inversione del flusso)"
NOTA_INV = ("Inversione di flusso: sezioni AT/MT delle cabine primarie in cui l'energia è risalita verso la rete di "
            "trasmissione nazionale per almeno l'1 % o il 5 % delle ore dell'anno di riferimento (TICA, art. 4.2 lett. c). "
            "Anno di riferimento: l'anno precedente al periodo pubblicato da e-distribuzione.")
NOTA_ABBINAMENTO_INV = ("Abbinamento con la saturazione: stessa cabina (Codice = CodCabinaPrimaria), stesso trasformatore "
                        "(IdTrasf = CodTrasformatore, zeri iniziali ignorati) e stesso montante (Montante = IdSezioneATMT o "
                        "CodiceMontante). Se il montante non si ritrova vale il dato peggiore del trasformatore; se nemmeno il "
                        "trasformatore si ritrova, quello peggiore della cabina (campo `inversione_abbinata`).")
LICENZE = {
    "e-distribuzione": {
        "attribuzione": FONTE_ED,
        "condizioni": "dati pubblici di e-distribuzione S.p.A. riproposti per uso non commerciale, con la fonte "
                      "citata; rimossi su richiesta del titolare",
        "url": [PAGINA_AREE, "https://www.e-distribuzione.it/mappa-interruzioni.html"]},
    "posizioni_cabine": {
        "attribuzione": "© contributori OpenStreetMap",
        "licenza": "ODbL 1.0 – https://opendatacommons.org/licenses/odbl/1-0/",
        "nota": "posizioni delle cabine primarie dalle sottostazioni OpenStreetMap (tabella di raccordo di EuGEnio)"},
    "codici_gse": {
        "attribuzione": "Codici delle aree convenzionali (COD_AC): GSE S.p.A., mappa interattiva delle cabine primarie",
        "nota": "solo i codici: i perimetri delle aree non passano dal server di EuGEnio"},
    # (10/12/2026) sezioni AT/MT con inversione del flusso: stessa fonte e stesse condizioni
    "inversione_flusso": {
        "attribuzione": FONTE_INV,
        "condizioni": "dati pubblici di e-distribuzione S.p.A. riproposti per uso non commerciale, con la fonte "
                      "citata; rimossi su richiesta del titolare",
        "url": [PAGINA_AREE], "nota": NOTA_INV},
    "classificazione": {
        "attribuzione": "Criticità dei comuni: classificazione di EuGEnio sui livelli dei trasformatori di "
                        "e-distribuzione"},
}
NOTA_IN_PARTE = "servito in parte da un altro distributore"
REGOLA = ("Classificazione di EuGEnio: L = livello più alto tra i trasformatori che servono il comune (VERDE < GIALLO < "
          "ARANCIONE < ROSSO), q = quota dei trasformatori con livello L. L = VERDE: nessun riempimento; q > 0,5: colore "
          "pieno di L; altrimenti strisce tra il livello precedente e L (VERDE si disegna bianco).")
NOTA_DURATA = ("Durata stimata = ultima lettura in cui l'interruzione compare sulla mappa di e-distribuzione (letta ogni "
               f"{C.RETE_INTERRUZIONI_MIN} minuti) − data di inizio dichiarata: errore fino a una lettura.")
# (09/12/2026, decisione di Paolo) interruzione chiusa dopo un buco nelle letture (raccolta ferma, come dal 06 al 09/12/2026):
# la fine è avvenuta in un momento ignoto tra l'ultima lettura in cui compare e la chiusura. Oltre BUCO_MIN minuti tra le due
# la durata è «non nota»: resta nell'elenco con la durata minima, ma non entra in medie e massimi. Calcolato in lettura dalle
# colonne che ci sono già (nessuna modifica allo schema): vale anche per le interruzioni raccolte prima di questa regola.
BUCO_MIN = 4 * C.RETE_INTERRUZIONI_MIN
NOTA_BUCO = ("Durata non nota: la raccolta di EuGEnio era ferma quando l'interruzione è finita; la durata indicata è "
             "quella minima (fino all'ultima lettura in cui compariva). Non entra in medie e massimi.")

# ---------------------------------------------------------------------------------------------- regola (contratto)
LIVELLI = ("VERDE", "GIALLO", "ARANCIONE", "ROSSO")


def classe_comune(conteggi: dict) -> dict:
    """Criticità di un comune dai conteggi dei suoi trasformatori per livello (regola del contratto del 17/11/2026).
    Identica a `territorio.cabine.classe_comune` (fase 7): da unificare al merge."""
    c = {l: 0 for l in LIVELLI}
    for k, v in (conteggi or {}).items():
        k = str(k).strip().upper()
        if k in c:
            c[k] += int(v or 0)
    tot = sum(c.values())
    if tot <= 0:
        return {"livello": None, "quota": None, "pieno": None, "strisce": None}
    L = max((l for l in LIVELLI if c[l] > 0), key=LIVELLI.index)
    q = c[L] / tot
    out = {"livello": L, "quota": round(q, 3), "pieno": None, "strisce": None}
    if L == "VERDE":
        return out
    if q > 0.5:
        out["pieno"] = L
    else:
        out["strisce"] = [LIVELLI[LIVELLI.index(L) - 1], L]
    return out


def livello_cabina(conteggi: dict) -> str | None:
    """Livello peggiore tra i trasformatori della cabina; None senza dato (grigio sulla mappa)."""
    presenti = [l for l in LIVELLI if int((conteggi or {}).get(l) or 0) > 0]
    return presenti[-1] if presenti else None


def _livello(x) -> str | None:
    x = str(x or "").strip().upper()
    return x if x in LIVELLI else None


# ---------------------------------------------------------------------------------------------- database
SCHEMA_VERSIONE = 2
_SCHEMA = {1: """
CREATE TABLE IF NOT EXISTS meta (chiave TEXT PRIMARY KEY, valore TEXT);
CREATE TABLE IF NOT EXISTS province (
    cod TEXT PRIMARY KEY, nome TEXT, regione_cod TEXT, regione TEXT,
    livello_criticita INTEGER, livello_criticita2 INTEGER, letto_il TEXT);
CREATE TABLE IF NOT EXISTS comuni_ed (
    istat_2021 TEXT PRIMARY KEY, istat TEXT, nome TEXT, cod_prov TEXT, regione_cod TEXT, servitoed INTEGER,
    letto_il TEXT);
CREATE INDEX IF NOT EXISTS comuni_ed_istat ON comuni_ed (istat);
CREATE TABLE IF NOT EXISTS saturazione (
    mese TEXT, provincia TEXT, comune TEXT, comune_nome TEXT, cod_cp TEXT, nome_cp TEXT, cod_trasf TEXT,
    cod_montante TEXT, id_sezione TEXT, livello TEXT, letto_il TEXT,
    PRIMARY KEY (mese, comune, cod_cp, cod_trasf, cod_montante, id_sezione));
CREATE INDEX IF NOT EXISTS saturazione_prov ON saturazione (provincia, mese);
CREATE INDEX IF NOT EXISTS saturazione_cp ON saturazione (cod_cp);
CREATE TABLE IF NOT EXISTS saturazione_province (
    mese TEXT, provincia TEXT, letto_il TEXT, n_comuni INTEGER, n_righe INTEGER, PRIMARY KEY (mese, provincia));
CREATE TABLE IF NOT EXISTS tentativi_province (
    provincia TEXT PRIMARY KEY, ultimo_tentativo TEXT, esito TEXT, errore TEXT, ultimo_ok TEXT, in_errore_dal TEXT);
CREATE TABLE IF NOT EXISTS interruzioni (
    id_interruzione INTEGER PRIMARY KEY, causa_disalimentazione TEXT, causa_interruzione TEXT,
    data_interruzione TEXT, data_prev_ripristino TEXT, prev_ripristino_testo TEXT, descrizione_territoriale TEXT,
    provincia TEXT, area TEXT, comune TEXT, comuni TEXT, lat REAL, lon REAL, num_cli_disalim INTEGER, n_cs INTEGER,
    cft TEXT, note TEXT, aggiornato_fonte TEXT, prima_lettura TEXT, ultima_lettura TEXT, chiusa_il TEXT);
CREATE INDEX IF NOT EXISTS interruzioni_aperte ON interruzioni (chiusa_il);
CREATE INDEX IF NOT EXISTS interruzioni_inizio ON interruzioni (data_interruzione);
CREATE TABLE IF NOT EXISTS interruzioni_cs (
    id_interruzione INTEGER, cod_cs TEXT, comune TEXT, lat REAL, lon REAL, num_cli_disalim INTEGER,
    descrizione_territoriale TEXT, prima_lettura TEXT, ultima_lettura TEXT, PRIMARY KEY (id_interruzione, cod_cs));
CREATE INDEX IF NOT EXISTS interruzioni_cs_comune ON interruzioni_cs (comune);
CREATE TABLE IF NOT EXISTS letture (
    quando TEXT PRIMARY KEY, esito TEXT, righe INTEGER, interruzioni INTEGER, nuove INTEGER, chiuse INTEGER,
    durata_s REAL, errore TEXT);
""", 2: """
CREATE TABLE IF NOT EXISTS inversioni (
    mese TEXT, provincia TEXT, periodo TEXT, cod_cp TEXT, nome_cp TEXT, id_trasf TEXT, montante TEXT, inv1 INTEGER,
    inv5 INTEGER, letto_il TEXT, PRIMARY KEY (mese, provincia, cod_cp, id_trasf, montante));
CREATE INDEX IF NOT EXISTS inversioni_prov ON inversioni (provincia, mese);
CREATE INDEX IF NOT EXISTS inversioni_cp ON inversioni (cod_cp);
CREATE TABLE IF NOT EXISTS inversioni_province (
    mese TEXT, provincia TEXT, periodo TEXT, letto_il TEXT, n_cabine INTEGER, n_righe INTEGER, PRIMARY KEY (mese, provincia));
CREATE TABLE IF NOT EXISTS tentativi_inversioni (
    provincia TEXT PRIMARY KEY, ultimo_tentativo TEXT, esito TEXT, errore TEXT, ultimo_ok TEXT, in_errore_dal TEXT);
"""}
_blocco_schema = threading.Lock()


def connetti(percorso: Path | None = None, scrittura: bool = True) -> sqlite3.Connection:
    """Connessione al database; in scrittura crea cartella, file e schema (versione in PRAGMA user_version)."""
    p = Path(percorso or C.RETE_DB)
    if not scrittura and not p.exists():
        raise FileNotFoundError(p)
    if scrittura:
        p.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(p, timeout=30, isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout=30000")
    if scrittura:
        with _blocco_schema:
            prepara_schema(db)
    else:
        db.execute("PRAGMA query_only=1")
    return db


def prepara_schema(db: sqlite3.Connection) -> int:
    v = db.execute("PRAGMA user_version").fetchone()[0]
    if v > SCHEMA_VERSIONE:
        raise RuntimeError(f"database della rete in versione {v}, il codice conosce fino alla {SCHEMA_VERSIONE}")
    if v < SCHEMA_VERSIONE:
        db.execute("PRAGMA journal_mode=WAL")       # il worker scrive mentre l'api legge
        for n in range(v + 1, SCHEMA_VERSIONE + 1):
            db.executescript(_SCHEMA[n])
            db.execute(f"PRAGMA user_version={n}")
            log.info("Database della rete: schema alla versione %d", n)
    return SCHEMA_VERSIONE


@contextmanager
def transazione(db: sqlite3.Connection):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def _meta(db, chiave, valore=None):
    if valore is None:
        r = db.execute("SELECT valore FROM meta WHERE chiave=?", (chiave,)).fetchone()
        return r[0] if r else None
    db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (chiave, str(valore)))


def adesso() -> dt.datetime:
    return dt.datetime.now(ROMA).replace(microsecond=0)


def iso(t: dt.datetime) -> str:
    return t.astimezone(ROMA).replace(microsecond=0).isoformat()


def data_it(testo) -> str | None:
    """«17/11/2026 14:00» in ora italiana → «2026-11-17T14:00:00+01:00»; None se non è una data
    (es. «In corso di definizione»)."""
    if not testo or not isinstance(testo, str):
        return None
    try:
        d = dt.datetime.strptime(testo.strip(), "%d/%m/%Y %H:%M")
    except ValueError:
        return None
    return d.replace(tzinfo=ROMA).isoformat()


def _minuti(da: str | None, a: str | None) -> int | None:
    if not da or not a:
        return None
    try:
        return max(0, int(round((dt.datetime.fromisoformat(a) - dt.datetime.fromisoformat(da)).total_seconds() / 60)))
    except ValueError:
        return None


def _istat6(x) -> str | None:
    if x is None or x == "":
        return None
    s = str(x).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s.zfill(6) if s.isdigit() and int(s) > 0 else None


def _norm(nome) -> str:
    s = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


# ---------------------------------------------------------------------------------------------- anagrafica comuni
@lru_cache(maxsize=2)
def _anagrafica_file(percorso: str, mtime: float) -> dict:
    import pandas as pd
    try:
        t = pd.read_parquet(percorso)
    except Exception:
        return {}
    col = [c for c in ("istat", "nome", "regione_cod", "provincia") if c in t.columns]
    if "istat" not in col:
        return {}
    t = t[col].astype(object).where(t[col].notna(), None)
    return {str(r["istat"]).zfill(6): {"nome": r.get("nome"), "regione_cod": (str(r["regione_cod"]).zfill(2)
                                                                            if r.get("regione_cod") else None)}
            for r in t.to_dict(orient="records")}


def anagrafica() -> dict:
    """ISTAT attuale → {nome, regione_cod} da DATI/comuni.parquet (tutti i comuni, fase 3); {} se manca."""
    p = C.DATI / "comuni.parquet"
    try:
        m = p.stat().st_mtime
    except OSError:
        return {}
    return _anagrafica_file(str(p), m)


def _regioni_province(db) -> dict:
    return {r["cod"]: r["regione_cod"] for r in db.execute("SELECT cod, regione_cod FROM province")}


def regione_di(istat: str | None, ana: dict, prov: dict) -> str | None:
    if not istat:
        return None
    a = ana.get(istat)
    if a and a.get("regione_cod"):
        return a["regione_cod"]
    return prov.get(istat[:3])


# ---------------------------------------------------------------------------------------------- client HTTP
def client(**kw) -> httpx.Client:
    return httpx.Client(headers=INTESTAZIONI, timeout=60, follow_redirects=True, **kw)


def controlla_servizio_gse(cl: httpx.Client | None = None) -> dict:
    """(20/11/2026) Il servizio delle aree convenzionali del GSE risponde? Una sola richiesta `URL_GSE_AREE?f=json`
    (descrizione del FeatureServer, nessun dato delle aree), niente salvato. Solleva RuntimeError se non risponde, se
    risponde con un errore ArcGIS o se lo strato 0 non c'è più (es. servizio rinominato in AC_Comuni_2027)."""
    proprio = cl is None
    cl = cl or httpx.Client(headers={"User-Agent": INTESTAZIONI["User-Agent"]}, timeout=30, follow_redirects=True)
    try:
        try:
            r = cl.get(URL_GSE_AREE, params={"f": "json"})
        except httpx.HTTPError as e:
            raise RuntimeError(f"servizio del GSE non raggiungibile: {type(e).__name__}: {e}") from e
        if r.status_code != 200:
            raise RuntimeError(f"servizio del GSE: HTTP {r.status_code}")
        try:
            j = r.json()
        except ValueError as e:
            raise RuntimeError("servizio del GSE: risposta non JSON") from e
        if not isinstance(j, dict) or j.get("error"):
            err = j.get("error") if isinstance(j, dict) else None
            raise RuntimeError(f"servizio del GSE: errore {((err or {}).get('code'))} {((err or {}).get('message') or '')}".strip())
        strati = {x.get("id"): x.get("name") for x in (j.get("layers") or []) if isinstance(x, dict)}
        if 0 not in strati:
            raise RuntimeError(f"servizio del GSE: manca lo strato 0 delle aree convenzionali (strati: {strati})")
        return {"ok": True, "servizio": URL_GSE_AREE, "strato_0": strati[0], "strati": len(strati)}
    finally:
        if proprio:
            cl.close()


def _arcgis_tutto(cl: httpx.Client, url: str, params: dict) -> list[dict]:
    """Tutte le righe di uno strato ArcGIS a pagine (resultOffset); solleva se una pagina dà errore."""
    righe, offset = [], 0
    while True:
        q = {"f": "json", "returnGeometry": "false", "resultOffset": offset, "resultRecordCount": PAGINA_ARCGIS,
             **params}
        r = cl.get(url, params=q)
        r.raise_for_status()
        j = r.json()
        if "error" in j:
            raise RuntimeError(f"ArcGIS: {j['error'].get('code')} {j['error'].get('message')}")
        f = j.get("features") or []
        righe += [x.get("attributes") or {} for x in f]
        if not j.get("exceededTransferLimit") or not f:
            return righe
        offset += len(f)
        if offset > 200_000:
            raise RuntimeError("ArcGIS: troppe pagine")


# ---------------------------------------------------------------------------------------------- interruzioni
def raccogli_interruzioni(cl: httpx.Client | None = None, ora: dt.datetime | None = None,
                          percorso: Path | None = None) -> dict:
    """Una lettura completa delle interruzioni in corso: aggiorna le righe viste, chiude quelle sparite."""
    ora = ora or adesso()
    quando = iso(ora)
    t0 = time.monotonic()
    proprio = cl is None
    cl = cl or client()
    db = connetti(percorso)
    try:
        try:
            righe = _arcgis_tutto(cl, URL_INTERRUZIONI, {"where": "1=1", "outFields": ",".join(CAMPI_INTERRUZIONI),
                                                         "orderByFields": "objectid1"})
        except Exception as e:
            with transazione(db):
                db.execute("INSERT OR REPLACE INTO letture VALUES (?, 'errore', NULL, NULL, NULL, NULL, ?, ?)",
                           (quando, time.monotonic() - t0, f"{type(e).__name__}: {e}"[:500]))
            raise
        esito = _registra_interruzioni(db, righe, quando)
        esito["durata_s"] = round(time.monotonic() - t0, 1)
        with transazione(db):
            db.execute("INSERT OR REPLACE INTO letture VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
                       (quando, esito["esito"], esito["righe"], esito["interruzioni"], esito["nuove"],
                        esito["chiuse"], esito["durata_s"]))
            if esito["esito"] == "ok":
                _meta(db, "interruzioni_aggiornate", quando)
            if _meta(db, "raccolta_dal") is None:
                _meta(db, "raccolta_dal", quando)
            # registro delle letture: basta poco più di un anno
            limite = iso(ora - dt.timedelta(days=400))
            db.execute("DELETE FROM letture WHERE quando < ?", (limite,))
        log.info("Interruzioni: %s", esito)
        return esito
    finally:
        db.close()
        if proprio:
            cl.close()


def _registra_interruzioni(db: sqlite3.Connection, righe: list[dict], quando: str) -> dict:
    gruppi: dict[int, list[dict]] = {}
    for r in righe:
        try:
            i = int(r.get("id_interruzione"))
        except (TypeError, ValueError):
            continue
        gruppi.setdefault(i, []).append(r)
    aperte_prima = db.execute("SELECT COUNT(*) FROM interruzioni WHERE chiusa_il IS NULL").fetchone()[0]
    # nessuna riga mentre ne erano aperte molte: più probabile un guasto della fonte che un'Italia senza interruzioni
    sospetta = not gruppi and aperte_prima >= 10
    nuove = 0
    with transazione(db):
        for i, gr in gruppi.items():
            nuove += _registra_una(db, i, gr, quando)
        chiuse = 0
        if not sospetta:
            visti = set(gruppi)
            aperte = [r[0] for r in db.execute("SELECT id_interruzione FROM interruzioni WHERE chiusa_il IS NULL")]
            da_chiudere = [i for i in aperte if i not in visti]
            db.executemany("UPDATE interruzioni SET chiusa_il=? WHERE id_interruzione=?",
                           [(quando, i) for i in da_chiudere])
            chiuse = len(da_chiudere)
    return {"esito": "sospetta" if sospetta else "ok", "righe": len(righe), "interruzioni": len(gruppi),
            "nuove": nuove, "chiuse": chiuse}


def _registra_una(db, i: int, gr: list[dict], quando: str) -> int:
    for r in gr:
        cs = str(r.get("cod_cs") or "").strip() or "?"
        n = int(r.get("num_cli_disalim") or 0)
        db.execute("""INSERT INTO interruzioni_cs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id_interruzione, cod_cs) DO UPDATE SET comune=excluded.comune, lat=excluded.lat,
              lon=excluded.lon, num_cli_disalim=MAX(num_cli_disalim, excluded.num_cli_disalim),
              descrizione_territoriale=excluded.descrizione_territoriale, ultima_lettura=excluded.ultima_lettura""",
                   (i, cs, _istat6(r.get("comune")), r.get("latitudine"), r.get("longitudine"), n,
                    r.get("descrizione_territoriale"), quando, quando))
    princ = max(gr, key=lambda r: int(r.get("num_cli_disalim") or 0))
    clienti = sum(int(r.get("num_cli_disalim") or 0) for r in gr)
    inizi = [d for d in (data_it(r.get("data_interruzione")) for r in gr) if d]
    inizio = min(inizi, key=dt.datetime.fromisoformat) if inizi else None
    prev = [d for d in (data_it(r.get("data_prev_ripristino")) for r in gr) if d]
    prev_iso = max(prev, key=dt.datetime.fromisoformat) if prev else None
    prev_testo = None if prev_iso else (str(princ.get("data_prev_ripristino") or "").strip() or None)
    comuni = {c for c in (_istat6(r.get("comune")) for r in gr) if c}
    ex = db.execute("SELECT comuni, data_interruzione, num_cli_disalim, n_cs FROM interruzioni WHERE id_interruzione=?",
                    (i,)).fetchone()
    if ex:
        comuni |= set(filter(None, (ex["comuni"] or "").split(";")))
        if ex["data_interruzione"] and (not inizio or dt.datetime.fromisoformat(ex["data_interruzione"])
                                        < dt.datetime.fromisoformat(inizio)):
            inizio = ex["data_interruzione"]
        clienti = max(clienti, ex["num_cli_disalim"] or 0)
    n_cs = db.execute("SELECT COUNT(*) FROM interruzioni_cs WHERE id_interruzione=?", (i,)).fetchone()[0]
    valori = dict(causa_disalimentazione=princ.get("causa_disalimentazione"),
                  causa_interruzione=princ.get("causa_interruzione"), data_interruzione=inizio,
                  data_prev_ripristino=prev_iso, prev_ripristino_testo=prev_testo,
                  descrizione_territoriale=princ.get("descrizione_territoriale"), provincia=princ.get("provincia"),
                  area=princ.get("regione"), comune=_istat6(princ.get("comune")), comuni=";".join(sorted(comuni)),
                  lat=princ.get("latitudine"), lon=princ.get("longitudine"), num_cli_disalim=clienti, n_cs=n_cs,
                  cft=princ.get("cft"), note=(princ.get("note") or None),
                  aggiornato_fonte=data_it(princ.get("dataultimoaggiornamento")), ultima_lettura=quando)
    if ex:
        # ricompare dopo una chiusura (fonte che salta una lettura): si riapre
        db.execute(f"UPDATE interruzioni SET {', '.join(f'{k}=?' for k in valori)}, chiusa_il=NULL "
                   "WHERE id_interruzione=?", (*valori.values(), i))
        return 0
    valori.update(id_interruzione=i, prima_lettura=quando, chiusa_il=None)
    db.execute(f"INSERT INTO interruzioni ({', '.join(valori)}) VALUES ({', '.join('?' * len(valori))})",
               tuple(valori.values()))
    return 1


# ---------------------------------------------------------------------------------------------- saturazione
def data_richiesta() -> str:
    return dt.datetime.now(ROMA).isoformat(timespec="seconds")


def _chiama_con_gettone(cl: httpx.Client, url: str, messaggio: str, corpo: dict, nome: str) -> dict:
    """Gettone nuovo dal `tokenservice` (messaggio «DataRichiesta:…Provincia:…» come la pagina), poi POST del corpo con il
    gettone. **Il gettone non viene mai scritto**: gli errori riportano solo il nome del servizio, codici ed esiti HTTP."""
    r = cl.post(URL_GETTONE, json={"data": messaggio, "service": "areecritiche"}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"servizio del gettone: HTTP {r.status_code}")
    try:
        tk = r.json()
        gettone = tk["responseData"]["token"]
    except Exception:
        raise RuntimeError("servizio del gettone: risposta non valida") from None
    if str(tk.get("responseCode")) != "0" or not gettone:
        raise RuntimeError(f"gettone rifiutato (codice {tk.get('responseCode')})")
    r = cl.post(url, content=json.dumps({"Token": gettone, **corpo}), headers={"Content-Type": "application/json"},
                timeout=60)
    del gettone
    if r.status_code != 200:
        raise RuntimeError(f"{nome}: HTTP {r.status_code}")
    try:
        j = r.json()
    except ValueError:
        raise RuntimeError(f"{nome}: risposta non JSON") from None
    if not isinstance(j, dict):
        raise RuntimeError(f"{nome}: risposta non valida")
    if str(j.get("CodiceEsito", "0")) != "0":
        raise RuntimeError(f"{nome}: esito {j.get('CodiceEsito')} {j.get('DescrizioneEsito') or ''}".strip())
    return j


class DatoNonPubblicato(RuntimeError):
    """(10/12/2026) comuniServiti risponde «OK» senza comuni: e-distribuzione non ha (ancora) il dato della provincia.
    Se capita a quasi tutte le province nella stessa notte è un trimestre non ancora pubblicato (vedi
    `aggiorna_saturazione`), non un guasto di EuGEnio."""


NOTA_NON_PUBBLICATA = ("e-distribuzione non ha ancora pubblicato i dati di saturazione del nuovo periodo (la sua mappa delle "
                       "Aree critiche è vuota): restano quelli dell'ultima lettura riuscita, con la loro data.")


def chiama_provincia(cl: httpx.Client, prov: str) -> dict:
    """comuniServiti di una provincia (ISTAT a 3 cifre). Gettone nuovo a ogni chiamata, mai scritto nei log:
    gli errori riportano solo codici e stati HTTP. (10/12/2026) Una risposta «OK» senza comuni (`ElencoComuni` nullo o
    vuoto, vista dal vivo per 099 e 040) è un **errore** della provincia: si ritenta come le altre e la fotografia già
    salvata resta (prima `_salva_provincia` la cancellava e non scriveva nulla)."""
    dr = data_richiesta()
    j = _chiama_con_gettone(cl, URL_COMUNI_SERVITI, f"DataRichiesta:{dr}Provincia:{prov}",
                            {"DataRichiesta": dr, "Provincia": prov}, "comuniServiti")
    if not j.get("ElencoComuni"):
        raise DatoNonPubblicato("comuniServiti: risposta senza comuni (esito OK ma ElencoComuni vuoto)")
    return j


def leggi_province(cl: httpx.Client) -> list[dict]:
    righe = _arcgis_tutto(cl, URL_PROVINCE, {"where": "1=1", "outFields": "cod_pro,f1,f2,f4,livellocriticita,"
                                                                          "livellocriticita2",
                                             "orderByFields": "cod_pro"})
    out = {}
    for r in righe:
        try:
            cod = f"{int(r['cod_pro']):03d}"
        except (KeyError, TypeError, ValueError):
            continue
        out[cod] = {"cod": cod, "nome": r.get("f4"), "regione": r.get("f2"),
                    "regione_cod": f"{int(r['f1']):02d}" if r.get("f1") not in (None, "") else None,
                    "livello_criticita": r.get("livellocriticita"), "livello_criticita2": r.get("livellocriticita2")}
    return sorted(out.values(), key=lambda x: x["cod"])


def leggi_comuni_ed(cl: httpx.Client) -> list[dict]:
    righe = _arcgis_tutto(cl, URL_COMUNI_ED, {"where": "pro_com>0", "outFields": "pro_com_t,pro_com,comune,cod_prov,"
                                                                                "cod_reg,servitoed",
                                              "orderByFields": "pro_com"})
    out = {}
    for r in righe:
        istat = _istat6(r.get("pro_com_t") or r.get("pro_com"))
        if not istat:
            continue
        out[istat] = {"istat_2021": istat, "nome": (r.get("comune") or "").strip() or None,
                      "cod_prov": f"{int(r['cod_prov']):03d}" if r.get("cod_prov") else istat[:3],
                      "regione_cod": f"{int(r['cod_reg']):02d}" if r.get("cod_reg") else None,
                      "servitoed": int(r.get("servitoed") or 0)}
    return list(out.values())


def codici_attuali(comuni: list[dict], ana: dict) -> None:
    """ISTAT 2021 → codice attuale: uguale se esiste ancora, altrimenti per nome nella stessa regione; None se non
    si trova (comuni fusi dopo il 2021: restano fuori dalla mappa)."""
    if not ana:
        for c in comuni:
            c["istat"] = c["istat_2021"]
        return
    per_nome = {}
    for k, v in ana.items():
        per_nome.setdefault((_norm(v.get("nome")), v.get("regione_cod")), k)
    for c in comuni:
        if c["istat_2021"] in ana:
            c["istat"] = c["istat_2021"]
        else:
            c["istat"] = per_nome.get((_norm(c["nome"]), c["regione_cod"]))


def aggiorna_saturazione(cl: httpx.Client | None = None, percorso: Path | None = None, pausa: float | None = None,
                         ora: dt.datetime | None = None, ripassi: int = 2) -> dict:
    """Aggiornamento notturno: province, comuni serviti da e-distribuzione, saturazione per provincia."""
    pausa = C.RETE_PAUSA_S if pausa is None else pausa
    ora = ora or adesso()
    quando, mese = iso(ora), ora.strftime("%Y-%m")
    proprio = cl is None
    cl = cl or client()
    db = connetti(percorso)
    try:
        try:
            cl.get(PAGINA_AREE, timeout=30)          # come il browser: prima la pagina (biscotti)
        except Exception as e:
            log.warning("Pagina delle Aree critiche non raggiungibile: %s", type(e).__name__)
        province = leggi_province(cl)
        if not province:
            raise RuntimeError("elenco delle province vuoto")
        with transazione(db):
            db.executemany("INSERT OR REPLACE INTO province VALUES (?, ?, ?, ?, ?, ?, ?)",
                           [(p["cod"], p["nome"], p["regione_cod"], p["regione"], p["livello_criticita"],
                             p["livello_criticita2"], quando) for p in province])
        esito_comuni = None
        try:
            ced = leggi_comuni_ed(cl)
            if len(ced) < MIN_COMUNI_ED:
                raise RuntimeError(f"solo {len(ced)} comuni")
            codici_attuali(ced, anagrafica())
            with transazione(db):
                db.execute("DELETE FROM comuni_ed")
                db.executemany("INSERT INTO comuni_ed VALUES (?, ?, ?, ?, ?, ?, ?)",
                               [(c["istat_2021"], c["istat"], c["nome"], c["cod_prov"], c["regione_cod"],
                                 c["servitoed"], quando) for c in ced])
                _meta(db, "comuni_ed_aggiornati", quando)
            esito_comuni = len(ced)
        except Exception as e:
            log.warning("Comuni gestiti da e-distribuzione non aggiornati: %s", e)
            esito_comuni = f"errore: {type(e).__name__}"
        def una(prov):
            _salva_provincia(db, prov, chiama_provincia(cl, prov), mese, quando)

        def errore(prov, testo):
            with transazione(db):
                _segna_errore(db, prov, quando, testo)
        non_servite = province_non_servite(db)
        da_fare = [p["cod"] for p in province if p["cod"] not in non_servite]
        if non_servite:
            log.info("Saturazione: province senza comuni serviti da e-distribuzione, saltate: %s", ",".join(sorted(non_servite)))
            with transazione(db):
                _segna_non_servite(db, non_servite, quando, "tentativi_province")
        ok, falliti = _giro_province(da_fare, una, errore, pausa, ripassi, "Saturazione")
        # (10/12/2026, decisione di Paolo, scelta B) quasi tutte le province «OK» ma senza comuni e nessuna riuscita: è
        # e-distribuzione che non ha ancora pubblicato il periodo (visto dal 01/12/2026 col trimestre dic–feb), non un
        # guasto. Si segna il giorno d'inizio; le email delle province ferme partono solo dopo RETE_NON_PUBBLICATO_GIORNI.
        vuote = [c for c, e in falliti.items() if e.startswith("DatoNonPubblicato")]
        # nessuna provincia riuscita e almeno metà delle fallite «OK ma vuota» (le altre di solito HTTP 500, come Torino);
        # se il servizio è proprio giù (tutte HTTP 500) restano gli errori di sempre, con l'email dopo 72 ore
        non_pubblicata = bool(not ok and vuote and len(vuote) >= 0.5 * len(falliti))
        with transazione(db):
            if ok:
                _meta(db, "saturazione_aggiornata", quando)
                db.execute("DELETE FROM meta WHERE chiave='saturazione_non_pubblicata_dal'")
            elif non_pubblicata and not _meta(db, "saturazione_non_pubblicata_dal"):
                _meta(db, "saturazione_non_pubblicata_dal", quando)
            _meta(db, "saturazione_ultimo_giro", json.dumps({"quando": quando, "ok": len(ok), "falliti": falliti,
                                                             "comuni_ed": esito_comuni,
                                                             "non_pubblicata": non_pubblicata,
                                                             "non_servite": sorted(non_servite)}))
        esito = {"province": len(province), "ok": len(ok), "falliti": falliti, "comuni_ed": esito_comuni,
                 "non_pubblicata": non_pubblicata, "non_servite": sorted(non_servite)}
        if non_pubblicata:
            log.warning("Saturazione: dato non ancora pubblicato da e-distribuzione (%d province senza comuni)", len(vuote))
        log.info("Saturazione: %d province su %d, fallite %s", len(ok), len(province), ",".join(falliti) or "nessuna")
        # (10/12/2026) inversione di flusso nello stesso giro, con le stesse province: un errore qui non tocca la
        # saturazione né le email (registro a parte, tentativi_inversioni)
        try:
            time.sleep(pausa)
            esito["inversioni"] = _giro_inversioni(cl, db, [p["cod"] for p in province if p["cod"] not in non_servite],
                                                   ora, pausa, ripassi)
        except Exception as e:
            log.warning("Inversione di flusso non aggiornata: %s", type(e).__name__)
            esito["inversioni"] = {"errore": type(e).__name__}
        return esito
    finally:
        db.close()
        if proprio:
            cl.close()


def _giro_province(da_fare: list[str], una, errore, pausa: float, ripassi: int, nome: str) -> tuple[list, dict]:
    """Una chiamata per provincia con la pausa in mezzo; chi fallisce si ritenta alla fine `ripassi` volte (pausa ≥ 15 s).
    Una provincia che fallisce non ferma le altre. → (riuscite, {provincia: errore})"""
    ok, falliti = [], {}
    for passo in range(1 + max(0, ripassi)):
        if not da_fare:
            break
        if passo:
            log.info("%s: nuovo tentativo per %s", nome, ",".join(da_fare))
            time.sleep(max(pausa, 15 if pausa else 0))
        rimasti = []
        for k, prov in enumerate(da_fare):
            if k:
                time.sleep(pausa)
            try:
                una(prov)
                ok.append(prov)
                falliti.pop(prov, None)
            except Exception as e:
                falliti[prov] = f"{type(e).__name__}: {e}"[:300]
                rimasti.append(prov)
                errore(prov, falliti[prov])
        da_fare = rimasti
    return ok, falliti


def _salva_provincia(db, prov: str, j: dict, mese: str, quando: str) -> None:
    righe = []
    comuni = j.get("ElencoComuni") or []
    for c in comuni:
        istat = _istat6(c.get("CodiceIstat"))
        if not istat:
            continue
        for t in c.get("ElencoTrasformatori") or []:
            righe.append((mese, prov, istat, c.get("Descrizione"), t.get("CodCabinaPrimaria"),
                          t.get("NomeCabinaPrimaria"), str(t.get("CodTrasformatore") or ""),
                          str(t.get("CodiceMontante") or ""), str(t.get("IdSezioneATMT") or ""),
                          _livello(t.get("LivSaturTraformatore")) or str(t.get("LivSaturTraformatore") or ""),
                          quando))
    if not comuni:              # (10/12/2026) mai cancellare la fotografia per una risposta vuota: è un errore
        raise RuntimeError("comuniServiti: risposta senza comuni")
    with transazione(db):
        # una fotografia per mese: l'ultima lettura riuscita del mese sostituisce quella di prima
        db.execute("DELETE FROM saturazione WHERE mese=? AND provincia=?", (mese, prov))
        db.executemany("INSERT OR REPLACE INTO saturazione VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", righe)
        db.execute("INSERT OR REPLACE INTO saturazione_province VALUES (?, ?, ?, ?, ?)",
                   (mese, prov, quando, len(comuni), len(righe)))
        db.execute("""INSERT INTO tentativi_province VALUES (?, ?, 'ok', NULL, ?, NULL)
            ON CONFLICT (provincia) DO UPDATE SET ultimo_tentativo=excluded.ultimo_tentativo, esito='ok',
              errore=NULL, ultimo_ok=excluded.ultimo_ok, in_errore_dal=NULL""", (prov, quando, quando))


def _segna_errore(db, prov: str, quando: str, errore: str) -> None:
    """Tentativo fallito: `in_errore_dal` resta quello del primo errore dopo l'ultima lettura riuscita."""
    db.execute("""INSERT INTO tentativi_province VALUES (?, ?, 'errore', ?, NULL, ?)
        ON CONFLICT (provincia) DO UPDATE SET ultimo_tentativo=excluded.ultimo_tentativo, esito='errore',
          errore=excluded.errore, in_errore_dal=COALESCE(in_errore_dal, excluded.in_errore_dal)""",
               (prov, quando, errore, quando))


def province_non_servite(db) -> set[str]:
    """(10/12/2026) Province in cui nessun comune è servito da e-distribuzione secondo View_ComuniGestitiED (in pratica
    Aosta, Bolzano e Trento, con Deval, Edyna e SET): non si chiedono né saturazione né inversione e non contano come
    ferme. Vale solo se l'elenco dei comuni è completo (almeno MIN_COMUNI_ED righe), altrimenti nessuna."""
    try:
        n = db.execute("SELECT COUNT(*) FROM comuni_ed").fetchone()[0]
        if n < MIN_COMUNI_ED:
            return set()
        tutte = {r[0] for r in db.execute("SELECT DISTINCT cod_prov FROM comuni_ed WHERE cod_prov IS NOT NULL")}
        servite = {r[0] for r in db.execute("SELECT DISTINCT cod_prov FROM comuni_ed WHERE servitoed > 0")}
    except sqlite3.OperationalError:
        return set()
    return {str(c).zfill(3) for c in tutte - servite}


def _segna_non_servite(db, province: set[str], quando: str, tabella: str) -> None:
    for c in province:
        db.execute(f"""INSERT INTO {tabella} VALUES (?, ?, 'non_servita', NULL, NULL, NULL)
            ON CONFLICT (provincia) DO UPDATE SET ultimo_tentativo=excluded.ultimo_tentativo, esito='non_servita',
              errore=NULL, in_errore_dal=NULL""", (c, quando))


def saturazione_non_pubblicata(db) -> str | None:
    """Data d'inizio del «dato non ancora pubblicato» da e-distribuzione, o None."""
    return _meta(db, "saturazione_non_pubblicata_dal")


def segna_giro_fallito(errore: str, ora: dt.datetime | None = None, percorso: Path | None = None) -> int:
    """Giro notturno interrotto prima delle province (elenco non letto, rete giù): tutte le province note contano come
    fallite, così l'avviso delle 72 ore vale anche in questo caso."""
    quando = iso(ora or adesso())
    db = connetti(percorso)
    try:
        prov = [r[0] for r in db.execute("SELECT cod FROM province")]
        with transazione(db):
            for p in prov:
                _segna_errore(db, p, quando, errore[:300])
        return len(prov)
    finally:
        db.close()


# ---------------------------------------------------------------------------------------------- inversione di flusso
def periodo_trimestre(ora: dt.datetime) -> str:
    """Periodo «MM/AAAA» che la pagina delle Aree critiche chiede per il trimestre in corso (aree-critiche.js,
    setDataTrimestri(getMonth())): gen–mar → 09 dell'anno prima, apr–giu → 12 dell'anno prima, lug–set → 03, ott–dic → 06."""
    y, m = ora.year, ora.month - 1
    return {0: f"09/{y - 1}", 1: f"12/{y - 1}", 2: f"03/{y}", 3: f"06/{y}"}[m // 3]


def anno_riferimento(periodo: str | None) -> int | None:
    """Anno a cui si riferisce l'inversione: l'anno precedente al periodo («06/2026» → 2025; decisione del 10/12/2026)."""
    m = re.fullmatch(r"\d{2}/(\d{4})", str(periodo or ""))
    return int(m.group(1)) - 1 if m else None


def _norm_codice(x) -> str:
    """Codice di trasformatore o montante confrontabile: maiuscolo, senza spazi, senza zeri iniziali se è un numero."""
    t = str(x if x is not None else "").strip().upper()
    return str(int(t)) if t.isdigit() else t


def _si(x) -> int:
    return 1 if str(x or "").strip().upper() == "S" else 0


def chiama_inversioni(cl: httpx.Client, prov: str, periodo: str) -> list[dict]:
    """livelloCP.NTH di una provincia: una riga per sezione AT/MT (Codice, Descrizione, IdTrasf, Montante, InvFlusso1,
    InvFlusso5). Gettone nuovo con il messaggio «DataRichiesta:…Periodo:…Provincia:…», mai scritto. Senza righe → errore."""
    dr = data_richiesta()
    j = _chiama_con_gettone(cl, URL_LIVELLO_CP, f"DataRichiesta:{dr}Periodo:{periodo}Provincia:{prov}",
                            {"DataRichiesta": dr, "Periodo": periodo, "Provincia": prov}, "livelloCP")
    cp = (j.get("CabinePrimarie") or {}).get("CabinaPrimaria") if isinstance(j.get("CabinePrimarie"), dict) else None
    if isinstance(cp, dict):          # un solo elemento: oggetto invece di elenco
        cp = [cp]
    righe = [r for r in (cp or []) if isinstance(r, dict) and str(r.get("Codice") or "").strip()]
    if not righe:
        raise RuntimeError("livelloCP: risposta senza cabine (esito OK ma CabinaPrimaria vuoto)")
    return righe


def _salva_inversioni(db, prov: str, righe: list[dict], mese: str, periodo: str, quando: str) -> None:
    valori = {}
    for r in righe:
        k = (str(r.get("Codice")).strip().upper(), str(r.get("IdTrasf") or "").strip(), str(r.get("Montante") or "").strip())
        valori[k] = (mese, prov, periodo, k[0], (r.get("Descrizione") or "").strip() or None, k[1], k[2],
                     _si(r.get("InvFlusso1")) or _si(r.get("InvFlusso5")), _si(r.get("InvFlusso5")), quando)
    with transazione(db):
        # una fotografia per mese e provincia, come la saturazione
        db.execute("DELETE FROM inversioni WHERE mese=? AND provincia=?", (mese, prov))
        db.executemany("INSERT OR REPLACE INTO inversioni VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", list(valori.values()))
        db.execute("INSERT OR REPLACE INTO inversioni_province VALUES (?, ?, ?, ?, ?, ?)",
                   (mese, prov, periodo, quando, len({k[0] for k in valori}), len(valori)))
        db.execute("""INSERT INTO tentativi_inversioni VALUES (?, ?, 'ok', NULL, ?, NULL)
            ON CONFLICT (provincia) DO UPDATE SET ultimo_tentativo=excluded.ultimo_tentativo, esito='ok',
              errore=NULL, ultimo_ok=excluded.ultimo_ok, in_errore_dal=NULL""", (prov, quando, quando))


def _segna_errore_inversioni(db, prov: str, quando: str, errore: str) -> None:
    db.execute("""INSERT INTO tentativi_inversioni VALUES (?, ?, 'errore', ?, NULL, ?)
        ON CONFLICT (provincia) DO UPDATE SET ultimo_tentativo=excluded.ultimo_tentativo, esito='errore',
          errore=excluded.errore, in_errore_dal=COALESCE(in_errore_dal, excluded.in_errore_dal)""",
               (prov, quando, errore, quando))


def _giro_inversioni(cl: httpx.Client, db, province: list[str], ora: dt.datetime, pausa: float, ripassi: int) -> dict:
    quando, mese, periodo = iso(ora), ora.strftime("%Y-%m"), periodo_trimestre(ora)
    non_servite = province_non_servite(db)
    if non_servite:
        with transazione(db):
            _segna_non_servite(db, non_servite, quando, "tentativi_inversioni")

    def una(prov):
        _salva_inversioni(db, prov, chiama_inversioni(cl, prov, periodo), mese, periodo, quando)

    def errore(prov, testo):
        with transazione(db):
            _segna_errore_inversioni(db, prov, quando, testo)
    ok, falliti = _giro_province(list(province), una, errore, pausa, ripassi, "Inversione di flusso")
    with transazione(db):
        if ok:
            _meta(db, "inversioni_aggiornate", quando)
        _meta(db, "inversioni_ultimo_giro", json.dumps({"quando": quando, "periodo": periodo, "ok": len(ok),
                                                         "falliti": falliti}))
    log.info("Inversione di flusso (periodo %s): %d province su %d, fallite %s", periodo, len(ok), len(province),
             ",".join(falliti) or "nessuna")
    return {"periodo": periodo, "anno_riferimento": anno_riferimento(periodo), "ok": len(ok), "falliti": falliti}


def aggiorna_inversioni(cl: httpx.Client | None = None, percorso: Path | None = None, pausa: float | None = None,
                        ora: dt.datetime | None = None, ripassi: int = 2) -> dict:
    """Solo l'inversione di flusso (comando a mano `rete-inversioni`): province già nel database, altrimenti l'elenco
    di e-distribuzione. Di notte gira dentro `aggiorna_saturazione`."""
    pausa = C.RETE_PAUSA_S if pausa is None else pausa
    ora = ora or adesso()
    proprio = cl is None
    cl = cl or client()
    db = connetti(percorso)
    try:
        province = [r[0] for r in db.execute("SELECT cod FROM province ORDER BY cod")]
        if not province:
            try:
                cl.get(PAGINA_AREE, timeout=30)
            except Exception as e:
                log.warning("Pagina delle Aree critiche non raggiungibile: %s", type(e).__name__)
            province = [p["cod"] for p in leggi_province(cl)]
        if not province:
            raise RuntimeError("elenco delle province vuoto")
        non_servite = province_non_servite(db)         # (10/12/2026) Aosta, Bolzano, Trento: non si chiedono
        return _giro_inversioni(cl, db, [c for c in province if c not in non_servite], ora, pausa, ripassi)
    finally:
        db.close()
        if proprio:
            cl.close()


def province_ferme(ore: float | None = None, ora: dt.datetime | None = None, percorso: Path | None = None) -> list[str]:
    """Province non aggiornate con successo da più di `ore` ore consecutive (predefinito C.RETE_AVVISO_ORE)."""
    ore = C.RETE_AVVISO_ORE if ore is None else ore
    limite = (ora or adesso()) - dt.timedelta(hours=ore)
    db = connetti(percorso)
    try:
        righe = db.execute("SELECT provincia, in_errore_dal FROM tentativi_province WHERE esito='errore'").fetchall()
        dal = saturazione_non_pubblicata(db)
    finally:
        db.close()
    # (10/12/2026, scelta B) dato non ancora pubblicato da e-distribuzione: niente province «ferme» (e quindi niente
    # email) finché non passano RETE_NON_PUBBLICATO_GIORNI dal primo giro vuoto
    if dal and (ora or adesso()) - dt.datetime.fromisoformat(dal) < dt.timedelta(days=C.RETE_NON_PUBBLICATO_GIORNI):
        return []
    return sorted(r[0] for r in righe if r[1] and dt.datetime.fromisoformat(r[1]) < limite)


def avviso_una_volta(chiave: str, attivo: bool, percorso: Path | None = None) -> bool:
    """True solo la prima volta che la condizione `chiave` diventa vera (stato nel database, sopravvive ai riavvii);
    quando torna falsa si riarma."""
    db = connetti(percorso)
    try:
        with transazione(db):
            gia = _meta(db, f"avviso_{chiave}") == "1"
            _meta(db, f"avviso_{chiave}", "1" if attivo else "0")
        return attivo and not gia
    finally:
        db.close()


def ultima_lettura_ok(percorso: Path | None = None) -> dt.datetime | None:
    """Ora dell'ultima lettura riuscita delle interruzioni, None se non ce n'è (o il database non c'è)."""
    p = Path(percorso or C.RETE_DB)
    if not p.exists():
        return None
    db = connetti(p, scrittura=False)
    try:
        v = _meta(db, "interruzioni_aggiornate")
        return dt.datetime.fromisoformat(v) if v else None
    except sqlite3.Error:
        return None
    finally:
        db.close()


def ha_saturazione(percorso: Path | None = None) -> bool:
    p = Path(percorso or C.RETE_DB)
    if not p.exists():
        return False
    db = connetti(p, scrittura=False)
    try:
        return db.execute("SELECT 1 FROM saturazione_province LIMIT 1").fetchone() is not None
    except sqlite3.Error:
        return False
    finally:
        db.close()


# ---------------------------------------------------------------------------------------------- tabella di raccordo
# (18/12/2026, decisione di Paolo, opzione B) stazione RTN più vicina a ogni cabina: colonne del raccordo della fase 7
# (`cabine.stazioni_rtn_vicine`) o, se mancano, calcolata al volo dall'archivio `stazioni_elettriche` della fase 18
CAMPI_RTN = ("rtn_nome", "rtn_tensione", "rtn_gestore", "rtn_distanza_m", "rtn_lat", "rtn_lon")
CAMPI_RACCORDO = ("cod_ac", "gestore", "cod_cp_ed", "nome_cp_ed", "comuni_serviti", "osm_id", "osm_nome", "lat", "lon",
                  "punteggio_nome", "distanza_m", "esito", "data_raccordo", "versione_ac") + CAMPI_RTN
NOTA_RTN = "Distanza in linea d'aria; posizioni da OpenStreetMap (ODbL), indicative"
CAPACITA_RTN = "Capacità di connessione: non ancora pubblicata da Terna"


@lru_cache(maxsize=2)
def _raccordo_file(percorso: str, mtime: float) -> tuple[dict, list]:
    per_cp, altre = {}, []
    with open(percorso, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            r = {k: (r.get(k) or "").strip() for k in CAMPI_RACCORDO}
            for k in ("lat", "lon", "punteggio_nome", "distanza_m", "rtn_distanza_m", "rtn_lat", "rtn_lon"):
                try:
                    r[k] = float(r[k]) if r[k] != "" else None
                except ValueError:
                    r[k] = None
            if r["cod_cp_ed"]:
                per_cp[r["cod_cp_ed"]] = r
            else:
                altre.append(r)
    return per_cp, altre


def raccordo() -> tuple[dict, list]:
    """(cabine e-distribuzione per codice, altre righe senza codice e-distribuzione: aree GSE di altri gestori)."""
    p = C.RETE_RACCORDO
    try:
        m = p.stat().st_mtime
    except OSError:
        return {}, []
    try:
        return _raccordo_file(str(p), m)
    except Exception:
        log.exception("Tabella di raccordo %s non leggibile", p)
        return {}, []


def _archivio_stazioni() -> Path:
    return Path(getattr(C, "CARTELLA_FV_VINCOLI", None) or (C.DATI / "fv_vincoli")) / "stazioni_elettriche.sqlite"


@lru_cache(maxsize=2)
def _rtn_file(rac: str, rac_mtime: float, arch: str, arch_mtime: float) -> dict:
    """{(lon, lat) arrotondati: stazione RTN più vicina} per le cabine del raccordo senza le colonne rtn_* (al volo, una
    volta per versione del raccordo e dell'archivio; ~2.500 punti in meno di un secondo con l'albero STR)."""
    try:
        from fv_vincoli import rete_rtn as RT
    except ImportError:   # pragma: no cover - immagine senza la fase 18
        return {}
    per_cp, altre = raccordo()
    punti = sorted({(r["lon"], r["lat"]) for r in list(per_cp.values()) + list(altre)
                    if r.get("lon") is not None and r.get("lat") is not None and r.get("rtn_distanza_m") is None})
    if not punti:
        return {}
    try:
        trovate = RT.stazioni_rtn_punti(Path(arch).parent, punti)
    except Exception:   # noqa: BLE001 - senza stazioni RTN le cabine restano come prima
        log.exception("Stazioni RTN non lette da %s", arch)
        return {}
    return {(round(lo, 6), round(la, 6)): x for (lo, la), x in zip(punti, trovate) if x}


def stazione_rtn(rac: dict | None) -> dict:
    """Campi rtn_* di una riga del raccordo: dalle colonne se ci sono, altrimenti al volo dall'archivio della fase 18
    ({} se nessuno dei due c'è)."""
    rac = rac or {}
    if rac.get("rtn_distanza_m") is not None:
        return {k: rac.get(k) for k in CAMPI_RTN}
    if rac.get("lon") is None or rac.get("lat") is None:
        return {}
    a = _archivio_stazioni()
    try:
        am, rm = a.stat().st_mtime, C.RETE_RACCORDO.stat().st_mtime
    except OSError:
        return {}
    x = _rtn_file(str(C.RETE_RACCORDO), rm, str(a), am).get((round(rac["lon"], 6), round(rac["lat"], 6)))
    if not x:
        return {}
    return {"rtn_nome": x["nome"], "rtn_tensione": x["tensione"], "rtn_gestore": x["gestore"],
            "rtn_distanza_m": x["distanza_m"], "rtn_lat": x["lat"], "rtn_lon": x["lon"]}


# ---------------------------------------------------------------------------------------------- letture per le rotte
def _db() -> sqlite3.Connection:
    try:
        return connetti(scrittura=False)
    except (FileNotFoundError, sqlite3.Error):
        raise HTTPException(503, "i dati della rete elettrica non sono ancora sul server: riprova più tardi")


_cache: dict[str, tuple] = {}
_blocco_cache = threading.Lock()


def _chiave_saturazione(db) -> tuple:
    rp = C.RETE_RACCORDO
    try:
        mr = rp.stat().st_mtime
    except OSError:
        mr = 0
    ap = C.DATI / "comuni.parquet"
    try:
        ma = ap.stat().st_mtime
    except OSError:
        ma = 0
    return (str(C.RETE_DB), _meta(db, "saturazione_aggiornata"), _meta(db, "comuni_ed_aggiornati"),
            _meta(db, "inversioni_aggiornate"), mr, ma)


def stato_saturazione(db) -> dict:
    """Fotografia attuale (ultimo mese riuscito di ogni provincia) con comuni e cabine calcolati; in memoria finché
    il database o la tabella di raccordo non cambiano."""
    k = _chiave_saturazione(db)
    with _blocco_cache:
        if _cache.get("sat", (None,))[0] == k:
            return _cache["sat"][1]
    s = _calcola_saturazione(db)
    with _blocco_cache:
        _cache["sat"] = (k, s)
    return s


def _calcola_saturazione(db) -> dict:
    ana = anagrafica()
    prov_reg = _regioni_province(db)
    righe = db.execute("""WITH u AS (SELECT provincia, MAX(mese) AS mese FROM saturazione_province WHERE n_righe > 0
                   GROUP BY provincia)
        SELECT s.*, p.letto_il AS data FROM saturazione s JOIN u ON s.provincia=u.provincia AND s.mese=u.mese
        JOIN saturazione_province p ON p.provincia=s.provincia AND p.mese=s.mese""").fetchall()
    trasf_cp: dict[str, dict] = {}         # cod_cp → {cod_trasf: livello}
    trasf_com: dict[str, dict] = {}        # comune → {(cod_cp, cod_trasf): livello}
    cabine: dict[str, dict] = {}
    nomi_comuni: dict[str, str] = {}
    for r in righe:
        cp, tr, liv, com = r["cod_cp"], r["cod_trasf"], _livello(r["livello"]), r["comune"]
        cab = cabine.setdefault(cp, {"cod_cp_ed": cp, "nome_cp_ed": r["nome_cp"], "comuni": set(), "data": r["data"],
                                     "province": set()})
        cab["comuni"].add(com)
        cab["province"].add(r["provincia"])
        cab["data"] = max(cab["data"], r["data"])
        trasf_cp.setdefault(cp, {})
        if liv:
            trasf_cp[cp][tr] = liv
            trasf_com.setdefault(com, {})[(cp, tr)] = liv
        else:
            trasf_com.setdefault(com, {})
        nomi_comuni.setdefault(com, r["comune_nome"])
    data_prov = {r["provincia"]: r["letto_il"] for r in db.execute(
        """SELECT provincia, MAX(letto_il) AS letto_il FROM saturazione_province GROUP BY provincia""")}
    per_comune = {}
    for com, tt in trasf_com.items():
        cont = {l: 0 for l in LIVELLI}
        for liv in tt.values():
            cont[liv] += 1
        per_comune[com] = {"trasf": cont, **classe_comune(cont),
                           "cabine": sorted({cp for cp, _ in tt} | {cp for cp, c in cabine.items() if com in c["comuni"]}),
                           "data": data_prov.get(com[:3])}
    for cp, cab in cabine.items():
        cont = {l: 0 for l in LIVELLI}
        for liv in trasf_cp.get(cp, {}).values():
            cont[liv] += 1
        cab["trasf"] = cont
        cab["livello"] = livello_cabina(cont)
    servito0 = {r["istat"] for r in db.execute("SELECT istat FROM comuni_ed WHERE servitoed=0 AND istat IS NOT NULL")}
    # (17/11/2026, decisione di Paolo) un comune con trasformatori e-distribuzione nel dato mensile non è mai «non
    # concessionario»: se View_ComuniGestitiED2021Is lo segna servitoed = 0 (35 comuni, soprattutto milanesi) è
    # «servito in parte da un altro distributore» e si colora con la sua criticità
    in_parte = servito0 & set(trasf_com)
    non_conc = servito0 - in_parte
    ed_nomi = {r["istat"]: (r["nome"], r["regione_cod"]) for r in db.execute(
        "SELECT istat, nome, regione_cod FROM comuni_ed WHERE istat IS NOT NULL")}
    return {"cabine": cabine, "comuni": per_comune, "nomi": nomi_comuni, "non_concessionari": non_conc, "in_parte": in_parte,
            "ed": ed_nomi, "ana": ana, "prov_reg": prov_reg, "data_prov": data_prov,
            "data": max(data_prov.values()) if data_prov else None, "inversioni": _inversioni_attuali(db)}


# ---------------------------------------------------------------------------------------------- inversione: letture
ORDINE_INV = {None: 0, "1%": 1, "5%": 2}


def _livello_inv(inv1, inv5) -> str | None:
    return "5%" if inv5 else ("1%" if inv1 else None)


def _peggiore(valori) -> str | None:
    return max(valori, key=lambda v: ORDINE_INV[v], default=None)


def _inversioni_attuali(db) -> dict:
    """Fotografia attuale dell'inversione (ultimo mese riuscito di ogni provincia): {cod_cp: {nome, periodo, anno, data,
    sezioni: {(trasf, montante) normalizzati: {id_trasf, montante, inversione}}}}; {} se le tabelle non ci sono ancora
    (database della versione 1, prima del primo giro del worker aggiornato)."""
    try:
        righe = db.execute("""WITH u AS (SELECT provincia, MAX(mese) AS mese FROM inversioni_province WHERE n_righe > 0 GROUP BY provincia)
            SELECT i.*, p.letto_il AS data FROM inversioni i JOIN u ON i.provincia=u.provincia AND i.mese=u.mese
            JOIN inversioni_province p ON p.provincia=i.provincia AND p.mese=i.mese""").fetchall()
    except sqlite3.OperationalError:
        return {}
    out: dict[str, dict] = {}
    for r in righe:
        c = out.setdefault(r["cod_cp"], {"nome": r["nome_cp"], "periodo": r["periodo"], "data": r["data"], "sezioni": {}})
        if (r["data"] or "") > (c["data"] or ""):
            c.update(data=r["data"], periodo=r["periodo"])
        k = (_norm_codice(r["id_trasf"]), _norm_codice(r["montante"]))
        v = _livello_inv(r["inv1"], r["inv5"])
        prima = c["sezioni"].get(k)
        if not prima or ORDINE_INV[v] > ORDINE_INV[prima["inversione"]]:
            c["sezioni"][k] = {"id_trasf": r["id_trasf"], "montante": r["montante"], "inversione": v}
    for c in out.values():
        c["anno"] = anno_riferimento(c["periodo"])
    return out


def _campi_inversione(inv: dict | None) -> dict:
    """Proprietà della cabina: inversione peggiore tra le sue sezioni AT/MT e quante sezioni ce l'hanno."""
    if not inv:
        return {"inversione": None, "inversione_letta": False, "sezioni_inversione": None, "sezioni_inversione_5": None,
                "sezioni_inversione_lette": None, "anno_inversione": None, "data_inversione": None}
    sez = [x["inversione"] for x in inv["sezioni"].values()]
    return {"inversione": _peggiore(sez), "inversione_letta": True,
            "sezioni_inversione": sum(1 for x in sez if x), "sezioni_inversione_5": sum(1 for x in sez if x == "5%"),
            "sezioni_inversione_lette": len(sez), "anno_inversione": inv["anno"], "data_inversione": inv["data"]}


def _abbina_inversioni(inv: dict | None, cod_trasf, montanti: list[dict]) -> tuple[str | None, str | None]:
    """Abbinamento di un trasformatore della saturazione con le sezioni dell'inversione della stessa cabina
    (NOTA_ABBINAMENTO_INV). Scrive `inversione` e `inversione_abbinata` in ogni montante; → (inversione del
    trasformatore, livello dell'abbinamento: "trasformatore" | "cabina" | None se la cabina non è stata letta)."""
    if not inv:
        for m in montanti:
            m.update(inversione=None, inversione_abbinata=None)
        return None, None
    t = _norm_codice(cod_trasf)
    sue = {k[1]: v["inversione"] for k, v in inv["sezioni"].items() if k[0] == t}
    if sue:
        val, liv = _peggiore(sue.values()), "trasformatore"
    else:           # trasformatore non ritrovato: dato peggiore della cabina, dichiarato
        val, liv = _peggiore(v["inversione"] for v in inv["sezioni"].values()), "cabina"
    for m in montanti:
        chiavi = [_norm_codice(m.get("id_sezione")), _norm_codice(m.get("cod_montante"))]
        trovato = next((c for c in chiavi if c and c in sue), None)
        if trovato is not None:
            m.update(inversione=sue[trovato], inversione_abbinata="montante")
        else:
            m.update(inversione=val, inversione_abbinata=liv)
    return val, liv


def _regioni_comuni(comuni, s) -> set:
    return {r for r in (regione_di(c, s["ana"], s["prov_reg"]) for c in comuni) if r}


def _cod_regione(regione: str | None) -> str | None:
    if regione is None or regione == "":
        return None
    if not re.fullmatch(r"\d{1,2}", regione) or not 1 <= int(regione) <= 20:
        raise HTTPException(422, "regione: codice ISTAT a 2 cifre (01–20)")
    return regione.zfill(2)


def _istat_param(istat: str) -> str:
    if not re.fullmatch(r"\d{6}", istat or ""):
        raise HTTPException(422, "codice ISTAT del comune a 6 cifre")
    return istat


def _risposta(dati, max_age: int) -> JSONResponse:
    return JSONResponse(dati, headers={"Cache-Control": f"public, max-age={max_age}"})


def _proprieta_cabina(cab: dict | None, rac: dict | None, inv: dict | None = None) -> dict:
    rac = rac or {}
    p = {k: rac.get(k) for k in CAMPI_RACCORDO if k not in ("lat", "lon")}
    p.update(stazione_rtn(rac))              # (18/12/2026) stazione RTN più vicina, se si sa
    for k in CAMPI_RTN:
        if p.get(k) == "":
            p[k] = None
    if cab:
        p["cod_cp_ed"] = cab["cod_cp_ed"]
        p["nome_cp_ed"] = p.get("nome_cp_ed") or cab["nome_cp_ed"]
        p["comuni_serviti"] = ";".join(sorted(cab["comuni"]))
        p["gestore"] = p.get("gestore") or "e-distribuzione"
    p["livello"] = cab["livello"] if cab else None
    p["trasf"] = cab["trasf"] if cab else {l: 0 for l in LIVELLI}
    p["data_saturazione"] = cab["data"] if cab else None
    p.update(_campi_inversione(inv))         # (10/12/2026) inversione di flusso
    return p


def cabine_geojson(regione: str | None = None) -> dict:
    db = _db()
    try:
        s = stato_saturazione(db)
    finally:
        db.close()
    per_cp, altre = raccordo()
    feat, senza = [], 0
    voci = [(cp, cab, per_cp.get(cp)) for cp, cab in s["cabine"].items()]
    voci += [(cp, None, r) for cp, r in per_cp.items() if cp not in s["cabine"]]
    voci += [(None, None, r) for r in altre]
    for cp, cab, rac in voci:
        comuni = cab["comuni"] if cab else set(filter(None, ((rac or {}).get("comuni_serviti") or "").split(";")))
        if regione and regione not in _regioni_comuni(comuni, s):
            continue
        if not rac or rac.get("lat") is None or rac.get("lon") is None:
            senza += 1
            continue
        inv = s["inversioni"].get(cp) if cp else None
        feat.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [rac["lon"], rac["lat"]]},
                     "properties": _proprieta_cabina(cab, rac, inv)})
    return {"type": "FeatureCollection", "features": feat, "senza_posizione": senza,
            "data_saturazione": s["data"], "regione": regione, **_testata_inversione(s),
            "attribuzione": f"{LICENZE['posizioni_cabine']['attribuzione']}; {FONTE_ED}; {FONTE_INV}; "
                            f"{LICENZE['codici_gse']['attribuzione']}",
            "licenza": LICENZE["posizioni_cabine"]["licenza"], "licenze": LICENZE, **_testata_rtn()}


def _testata_rtn() -> dict:
    """(18/12/2026) diciture fisse della stazione RTN più vicina (posizioni OSM, ODbL)."""
    return {"rtn": {"nota_distanza": NOTA_RTN, "nota_capacita": CAPACITA_RTN,
                    "attribuzione": "Stazioni RTN: © contributori OpenStreetMap (ODbL 1.0), www.openstreetmap.org/copyright"}}


def comuni_regione(regione: str | None) -> list[dict]:
    db = _db()
    try:
        s = stato_saturazione(db)
    finally:
        db.close()
    elenco: dict[str, str | None] = {}
    for k, v in s["ana"].items():
        if not regione or v.get("regione_cod") == regione:
            elenco[k] = v.get("nome")
    for k in list(s["comuni"]) + list(s["ed"]):
        if k not in elenco and (not regione or regione_di(k, s["ana"], s["prov_reg"]) == regione
                                or (k in s["ed"] and s["ed"][k][1] == regione)):
            elenco[k] = s["nomi"].get(k) or (s["ed"].get(k) or (None,))[0]
    out = []
    vuoto = {"trasf": {l: 0 for l in LIVELLI}, **classe_comune({}), "cabine": [], "data": None}
    for k in sorted(elenco):
        c = s["comuni"].get(k) or vuoto
        conc = k not in s["non_concessionari"]
        out.append({"istat": k, "nome": elenco[k], "concessionario": conc, "servito_in_parte": k in s["in_parte"],
                    "pieno": c["pieno"],
                    "strisce": c["strisce"], "livello": c["livello"], "quota": c["quota"], "trasf": c["trasf"],
                    "cabine": c["cabine"], "data": c["data"] or s["data_prov"].get(k[:3]),
                    "dato_disponibile": conc and k[:3] in s["data_prov"]})
    return out


def cabine_comune(istat: str) -> dict:
    db = _db()
    try:
        s = stato_saturazione(db)
        righe = db.execute("""WITH u AS (SELECT provincia, MAX(mese) AS mese FROM saturazione_province
                                         WHERE n_righe > 0 GROUP BY provincia)
            SELECT s.* FROM saturazione s JOIN u ON s.provincia=u.provincia AND s.mese=u.mese WHERE s.comune=?
            ORDER BY s.cod_cp, s.cod_trasf""", (istat,)).fetchall()
    finally:
        db.close()
    per_cp, altre = raccordo()
    cab: dict[str, dict] = {}
    for r in righe:
        c = cab.setdefault(r["cod_cp"], {"trasformatori": {}})
        c["trasformatori"].setdefault(r["cod_trasf"], {"cod_trasf": r["cod_trasf"], "livello": _livello(r["livello"]),
                                                       "montanti": []})
        c["trasformatori"][r["cod_trasf"]]["montanti"].append({"cod_montante": r["cod_montante"],
                                                               "id_sezione": r["id_sezione"]})
    out = []
    for cp, c in cab.items():
        info = s["cabine"].get(cp)
        rac = per_cp.get(cp)
        inv = s["inversioni"].get(cp)
        p = _proprieta_cabina(info, rac, inv)
        for t in c["trasformatori"].values():          # (10/12/2026) inversione per trasformatore e montante
            t["inversione"], t["inversione_abbinata"] = _abbina_inversioni(inv, t["cod_trasf"], t["montanti"])
        p.update(lat=(rac or {}).get("lat"), lon=(rac or {}).get("lon"),
                 trasformatori_del_comune=list(c["trasformatori"].values()))
        out.append(p)
    for r in altre:
        if istat in (r.get("comuni_serviti") or "").split(";"):
            p = _proprieta_cabina(None, r)
            p.update(lat=r.get("lat"), lon=r.get("lon"), trasformatori_del_comune=[])
            out.append(p)
    crit = s["comuni"].get(istat)
    nome = (s["ana"].get(istat) or {}).get("nome") or s["nomi"].get(istat) or (s["ed"].get(istat) or (None,))[0]
    return {"istat": istat, "nome": nome, "concessionario": istat not in s["non_concessionari"],
            "servito_in_parte": istat in s["in_parte"],
            "nota": NOTA_IN_PARTE if istat in s["in_parte"] else None,
            "criticita": ({k: crit[k] for k in ("trasf", "livello", "quota", "pieno", "strisce")} if crit
                          else {"trasf": {l: 0 for l in LIVELLI}, **classe_comune({})}),
            "data_saturazione": (crit or {}).get("data") or s["data_prov"].get(istat[:3]),
            "cabine": out, "regola": REGOLA, "fonte": FONTE_ED,
            # (10/12/2026) cabine che servono il comune con almeno una sezione AT/MT in inversione di flusso
            "inversione_flusso": {
                "cabine": sum(1 for x in out if x.get("inversione")),
                "cabine_5": sum(1 for x in out if x.get("inversione") == "5%"),
                "cabine_lette": sum(1 for x in out if x.get("inversione_letta")),
                "sezioni": sum(x.get("sezioni_inversione") or 0 for x in out),
                "sezioni_5": sum(x.get("sezioni_inversione_5") or 0 for x in out),
                "sezioni_lette": sum(x.get("sezioni_inversione_lette") or 0 for x in out),
                **_testata_inversione(s), "nota": NOTA_INV, "abbinamento": NOTA_ABBINAMENTO_INV, "fonte": FONTE_INV},
            "attribuzione_posizioni": LICENZE["posizioni_cabine"]["attribuzione"],
            "licenza_posizioni": LICENZE["posizioni_cabine"]["licenza"], "licenze": LICENZE, **_testata_rtn()}


def _testata_inversione(s: dict) -> dict:
    """Data della lettura e anno di riferimento dell'inversione nella fotografia attuale (il più recente)."""
    inv = s.get("inversioni") or {}
    ultima = max(inv.values(), key=lambda c: c["data"] or "", default=None)
    return {"data_inversione": ultima["data"] if ultima else None,
            "anno_inversione": ultima["anno"] if ultima else None}


def _nomi(db, ana: dict) -> dict:
    """ISTAT → nome del comune: elenco del sito (fase 3) e, dove manca, quello di e-distribuzione."""
    out = {r["istat"]: r["nome"] for r in db.execute("SELECT istat, nome FROM comuni_ed WHERE istat IS NOT NULL")}
    out.update({k: v.get("nome") for k, v in ana.items() if v.get("nome")})
    return out


def durata_incerta(r) -> bool:
    """Chiusa dopo un buco nelle letture di più di BUCO_MIN minuti: fine (e durata) non nota."""
    if r["chiusa_il"] is None:
        return False
    buco = _minuti(r["ultima_lettura"], r["chiusa_il"])
    return buco is not None and buco > BUCO_MIN


def _interruzione(r, ora: dt.datetime, nomi: dict) -> dict:
    attiva = r["chiusa_il"] is None
    fine = iso(ora) if attiva else r["ultima_lettura"]
    incerta = durata_incerta(r)
    durata = _minuti(r["data_interruzione"], fine)
    extra = {"durata_incerta": incerta}
    if incerta:
        extra.update(durata_almeno_min=durata, nota=NOTA_BUCO)
        durata = None
    return {**_interruzione_campi(r, nomi), "attiva": attiva,
            ("durata_finora_min" if attiva else "durata_min"): durata, **extra}


def _interruzione_campi(r, nomi: dict) -> dict:
    return {"id": r["id_interruzione"], "comune": r["comune"],
            "nome_comune": nomi.get(r["comune"] or ""),
            "comuni": [c for c in (r["comuni"] or "").split(";") if c],
            "descrizione": r["descrizione_territoriale"], "causa": r["causa_disalimentazione"],
            "codice_causa": r["causa_interruzione"], "clienti": r["num_cli_disalim"], "cabine_secondarie": r["n_cs"],
            "inizio": r["data_interruzione"], "ripristino_previsto": r["data_prev_ripristino"],
            "ripristino_testo": r["prev_ripristino_testo"], "aggiornato_fonte": r["aggiornato_fonte"],
            "prima_lettura": r["prima_lettura"], "ultima_lettura": r["ultima_lettura"], "chiusa_il": r["chiusa_il"]}


def interruzioni_attive(regione: str | None = None, bbox: tuple | None = None) -> dict:
    db = _db()
    try:
        righe = db.execute("SELECT * FROM interruzioni WHERE chiusa_il IS NULL ORDER BY data_interruzione").fetchall()
        prov_reg = _regioni_province(db)
        agg = _meta(db, "interruzioni_aggiornate")
        ana = anagrafica()
        nomi = _nomi(db, ana)
    finally:
        db.close()
    ora, feat = adesso(), []
    for r in righe:
        if r["lat"] is None or r["lon"] is None:
            continue
        if bbox and not (bbox[0] <= r["lon"] <= bbox[2] and bbox[1] <= r["lat"] <= bbox[3]):
            continue
        comuni = [c for c in (r["comuni"] or "").split(";") if c] or [r["comune"]]
        if regione and regione not in {regione_di(c, ana, prov_reg) for c in comuni}:
            continue
        feat.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                     "properties": _interruzione(r, ora, nomi)})
    return {"type": "FeatureCollection", "features": feat, "aggiornate": agg, "nota_durata": NOTA_DURATA,
            "nota_posizione": "punto della cabina secondaria con più clienti disalimentati",
            "attribuzione": FONTE_ED, "licenze": {"e-distribuzione": LICENZE["e-distribuzione"]}}


def interruzioni_periodo(da: dt.datetime, a: dt.datetime, bbox: tuple | None = None) -> dict:
    """(22/11/2026) Interruzioni in corso in qualche momento tra `da` e `a` (aware), per l'animazione della pagina «Dati
    pluviometrici»: inizio dichiarato e fine stimata (ultima lettura in cui compare; per le attive, adesso). Al più 8 giorni."""
    if a <= da or a - da > dt.timedelta(days=8):
        raise HTTPException(422, "periodo: da prima di a, al più 8 giorni")
    db = _db()
    try:
        righe = db.execute("SELECT * FROM interruzioni WHERE data_interruzione <= ? AND "
                           "(chiusa_il IS NULL OR ultima_lettura >= ?) ORDER BY data_interruzione",
                           (iso(a), iso(da))).fetchall()
        agg = _meta(db, "interruzioni_aggiornate")
        nomi = _nomi(db, anagrafica())
    finally:
        db.close()
    ora, feat = adesso(), []
    for r in righe:
        if r["lat"] is None or r["lon"] is None:
            continue
        if bbox and not (bbox[0] <= r["lon"] <= bbox[2] and bbox[1] <= r["lat"] <= bbox[3]):
            continue
        p = _interruzione(r, ora, nomi)
        p["fine_stimata"] = iso(ora) if p["attiva"] else r["ultima_lettura"]
        feat.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                     "properties": p})
    return {"type": "FeatureCollection", "features": feat, "da": iso(da), "a": iso(a), "aggiornate": agg,
            "nota_durata": NOTA_DURATA, "attribuzione": FONTE_ED,
            "licenze": {"e-distribuzione": LICENZE["e-distribuzione"]}}


def _istante(x: str | None, nome: str) -> dt.datetime:
    try:
        t = dt.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, f"{nome}: data e ora ISO (es. 2026-11-22T08:00:00Z)") from None
    return t if t.tzinfo else t.replace(tzinfo=ROMA)


def _mese(x: str | None, nome: str) -> str | None:
    if not x:
        return None
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", x):
        raise HTTPException(422, f"{nome}: mese nel formato aaaa-mm")
    return x


def interruzioni_comune(istat: str, da: str | None = None, a: str | None = None) -> dict:
    db = _db()
    try:
        righe = db.execute("""SELECT i.*, SUM(cs.num_cli_disalim) AS clienti_comune FROM interruzioni i
            JOIN interruzioni_cs cs ON cs.id_interruzione=i.id_interruzione WHERE cs.comune=?
            GROUP BY i.id_interruzione ORDER BY i.data_interruzione DESC""", (istat,)).fetchall()
        dal = _meta(db, "raccolta_dal")
        nomi = _nomi(db, anagrafica())
    finally:
        db.close()
    ora = adesso()
    sel = []
    for r in righe:
        m = (r["data_interruzione"] or r["prima_lettura"] or "")[:7]
        if (da and m < da) or (a and m > a):
            continue
        sel.append((m, r))

    def _somma(gruppo):
        # (09/12/2026) le chiuse dopo un buco nelle letture non entrano in medie e massimi: si contano a parte
        incerte = sum(1 for _, r in gruppo if durata_incerta(r))
        chiuse = [_minuti(r["data_interruzione"], r["ultima_lettura"]) for _, r in gruppo
                  if r["chiusa_il"] and not durata_incerta(r)]
        chiuse = [d for d in chiuse if d is not None]
        cause = [(r["causa_disalimentazione"] or "").lower() for _, r in gruppo]
        return {"n": len(gruppo), "guasti": sum("guasto" in c for c in cause),
                "programmati": sum("programm" in c for c in cause),
                "clienti": sum(int(r["clienti_comune"] or 0) for _, r in gruppo),
                "durata_media_min": round(sum(chiuse) / len(chiuse)) if chiuse else None,
                "durata_max_min": max(chiuse) if chiuse else None,
                "durata_non_nota": incerte}

    mesi: dict[str, list] = {}
    for m, r in sel:
        mesi.setdefault(m, []).append((m, r))
    per_causa, per_codice = {}, {}
    for _, r in sel:
        per_causa[r["causa_disalimentazione"] or "non indicata"] = per_causa.get(r["causa_disalimentazione"]
                                                                                 or "non indicata", 0) + 1
        per_codice[r["causa_interruzione"] or "?"] = per_codice.get(r["causa_interruzione"] or "?", 0) + 1

    def _voce(r):
        v = _interruzione(r, ora, nomi)
        v["clienti_comune"] = int(r["clienti_comune"] or 0)
        return v

    totale = _somma(sel)
    totale["attive"] = sum(1 for _, r in sel if r["chiusa_il"] is None)
    return {"istat": istat, "nome": nomi.get(istat), "dal": dal, "da": da, "a": a,
            "totale": totale,
            "per_mese": [{"mese": m, **_somma(g)} for m, g in sorted(mesi.items())],
            "per_causa": per_causa, "per_codice_causa": per_codice,
            "attive": [_voce(r) for _, r in sel if r["chiusa_il"] is None],
            "ultime": [_voce(r) for _, r in sel[:50]],
            "nota_durata": NOTA_DURATA + " Le medie e i massimi contano solo le interruzioni chiuse con la durata nota.",
            "nota_buco": NOTA_BUCO,
            "nota_clienti": "clienti disalimentati nel comune: massimo visto per ogni cabina secondaria, sommato",
            "fonte": FONTE_ED, "licenze": {"e-distribuzione": LICENZE["e-distribuzione"]}}


def stato() -> dict:
    p = C.RETE_DB
    out = {"saturazione_aggiornata": None, "interruzioni_aggiornate": None, "attive": 0, "province_mancanti": [],
             "province_non_aggiornate": {}, "raccolta_dal": None,
             "inversione_flusso": {"aggiornata": None, "periodo": None, "anno_riferimento": None, "province_mancanti": [],
                                   "province_non_aggiornate": {}, "fonte": FONTE_INV, "nota": NOTA_INV,
                                   "abbinamento": NOTA_ABBINAMENTO_INV}}
    if p.exists():
        db = _db()
        try:
            prov = [r["cod"] for r in db.execute("SELECT cod FROM province ORDER BY cod")]
            con_dato = {r[0] for r in db.execute("SELECT DISTINCT provincia FROM saturazione_province WHERE n_righe > 0")}
            non_servite = province_non_servite(db)
            tent = {r["provincia"]: r for r in db.execute("SELECT * FROM tentativi_province")}
            non_agg = {c: tent[c]["ultimo_ok"] for c in prov if c in tent and tent[c]["esito"] == "errore" and c in con_dato}
            try:        # (10/12/2026) tabelle dello schema 2: mancano finché il worker aggiornato non gira
                inv_prov = {r["provincia"]: r for r in db.execute(
                    """WITH u AS (SELECT provincia, MAX(mese) AS mese FROM inversioni_province WHERE n_righe > 0 GROUP BY provincia)
                       SELECT p.* FROM inversioni_province p JOIN u ON p.provincia=u.provincia AND p.mese=u.mese""")}
                tent_inv = {r["provincia"]: r for r in db.execute("SELECT * FROM tentativi_inversioni")}
            except sqlite3.OperationalError:
                inv_prov, tent_inv = {}, {}
            periodo = max((r["periodo"] for r in inv_prov.values() if r["periodo"]),
                          key=lambda x: (x[3:], x[:2]), default=None)
            out["inversione_flusso"] = {
                "aggiornata": _meta(db, "inversioni_aggiornate"), "periodo": periodo,
                "anno_riferimento": anno_riferimento(periodo),
                "province_mancanti": [c for c in prov if c not in inv_prov and c not in non_servite],
                "province_non_aggiornate": {c: tent_inv[c]["ultimo_ok"] for c in prov if c in tent_inv
                                            and tent_inv[c]["esito"] == "errore" and c in inv_prov},
                "fonte": FONTE_INV, "nota": NOTA_INV, "abbinamento": NOTA_ABBINAMENTO_INV}
            out.update(saturazione_aggiornata=_meta(db, "saturazione_aggiornata"),
                         interruzioni_aggiornate=_meta(db, "interruzioni_aggiornate"),
                         attive=db.execute("SELECT COUNT(*) FROM interruzioni WHERE chiusa_il IS NULL").fetchone()[0],
                         province_mancanti=[c for c in prov if c not in con_dato and c not in non_servite],
                         province_non_servite=sorted(non_servite), province_non_aggiornate=non_agg,
                         saturazione_non_pubblicata_dal=saturazione_non_pubblicata(db),
                         nota_non_pubblicata=NOTA_NON_PUBBLICATA if saturazione_non_pubblicata(db) else None,
                         raccolta_dal=_meta(db, "raccolta_dal"), comuni_ed_aggiornati=_meta(db, "comuni_ed_aggiornati"))
        finally:
            db.close()
    per_cp, altre = raccordo()
    tutte = list(per_cp.values()) + altre
    out["raccordo"] = {"righe": len(tutte), "con_posizione": sum(1 for r in tutte if r.get("lat") is not None),
                         "data_raccordo": max((r["data_raccordo"] for r in tutte if r.get("data_raccordo")), default=None),
                         "versione_ac": max((r["versione_ac"] for r in tutte if r.get("versione_ac")), default=None)}
    out.update(intervallo_interruzioni_min=C.RETE_INTERRUZIONI_MIN, regola=REGOLA, nota_servito_in_parte=NOTA_IN_PARTE, nota_durata=NOTA_DURATA,
                 fonti={"interruzioni": URL_INTERRUZIONI.rsplit("/query", 1)[0],
                        "saturazione": "e-distribuzione, mappa delle Aree critiche (servizio comuniServiti)",
                        "inversione_flusso": "e-distribuzione, mappa delle Aree critiche (servizio livelloCP, sezioni "
                                             "AT/MT con inversione del flusso)",
                        "comuni_gestiti": URL_COMUNI_ED.rsplit("/query", 1)[0],
                        "province": URL_PROVINCE.rsplit("/query", 1)[0],
                        "pagina_aree_critiche": PAGINA_AREE,
                        # (20/11/2026) solo l'indirizzo: le aree le legge il browser dal GSE, mai il server
                        "aree_convenzionali_gse": URL_GSE_AREE, "pagina_aree_convenzionali_gse": PAGINA_GSE_AREE},
                 licenze=LICENZE)
    return out


# ---------------------------------------------------------------------------------------------- rotte
router = APIRouter(prefix="/api/rete")


def _bbox(x: str | None) -> tuple | None:
    if not x:
        return None
    try:
        v = tuple(float(p) for p in x.split(","))
    except ValueError:
        v = ()
    if len(v) != 4 or not (v[0] < v[2] and v[1] < v[3]):
        raise HTTPException(422, "bbox: lon_min,lat_min,lon_max,lat_max")
    return v


@router.get("/stato")
def rotta_stato(request: Request):
    P.limita(request, "rete")
    return _risposta(stato(), 60)


@router.get("/cabine")
def rotta_cabine(request: Request, regione: str | None = None):
    P.limita(request, "rete")
    return _risposta(cabine_geojson(_cod_regione(regione)), 1800)


@router.get("/cabine/comune/{istat}")
def rotta_cabine_comune(request: Request, istat: str):
    P.limita(request, "rete")
    return _risposta(cabine_comune(_istat_param(istat)), 1800)


@router.get("/comuni")
def rotta_comuni(request: Request, regione: str | None = None):
    P.limita(request, "rete")
    return _risposta(comuni_regione(_cod_regione(regione)), 1800)


@router.get("/interruzioni/attive")
def rotta_attive(request: Request, regione: str | None = None, bbox: str | None = None):
    P.limita(request, "rete")
    return _risposta(interruzioni_attive(_cod_regione(regione), _bbox(bbox)), 120)


@router.get("/interruzioni/periodo")
def rotta_interruzioni_periodo(request: Request, da: str, a: str, bbox: str | None = None):
    P.limita(request, "rete")
    return _risposta(interruzioni_periodo(_istante(da, "da"), _istante(a, "a"), _bbox(bbox)), 300)


@router.get("/interruzioni/comune/{istat}")
def rotta_interruzioni_comune(request: Request, istat: str, da: str | None = None, a: str | None = None):
    P.limita(request, "rete")
    return _risposta(interruzioni_comune(_istat_param(istat), _mese(da, "da"), _mese(a, "a")), 300)
