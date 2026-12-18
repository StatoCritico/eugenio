"""«Famiglie raggiunte da FTTH (stima)» per comune dalla AGCOM Broadband Map (18/12/2026, decisione di Paolo, opzione A).

Fonte: AGCOM, Broadband Map, rapporto trimestrale sulla connettività in fibra FTTH (ultimo noto al 18/12/2026: 4Q25,
rilevazione dell'08/01/2026) e dati per comune della sezione «Reportistica & Open Maps» (maps.agcom.it, geo.agcom.it).
Il valore è una **copertura tecnica** (famiglie che si potrebbero collegare), **non abbonamenti attivi**.

LICENZA «DA CONFERMARE». La determina AGCOM 1/16/DSD e il capitolo «Termini e condizioni» del rapporto 4Q25 dichiarano
CC BY 4.0, ma il rapporto aggiunge divieti d'uso: finché AGCOM non chiarisce (lettera del 18/12/2026) il valore si mostra
**solo a video** (schede delle pagine), mai in CSV, Excel, PDF, Word o newsletter. Niente collegamento a edifici o
particelle: un numero per comune.

Archivio (sul server /srv/energia/dati/agcom, nel container AGCOM_DATI = /dati/agcom; MAI nel repository):
  ftth_comuni.json      {"trimestre": "4Q25", "rilevazione": "2026-01-08", "origine": …, "costruito": …,
                         "n_comuni": …, "comuni": {"037006": {"f": famiglie FTTH, "t": famiglie totali, "q": quota %}}}
  grezzi/<nome>         il file per comune com'è arrivato (CSV o XLSX), per rifare l'archivio
  ingresso/             file per comune messi a mano (il download per comune di AGCOM si chiede per email a
                        opendata.bbmap@agcom.it): il lavoro li legge, poi li sposta in grezzi/
  catalogo.json         ultima rilevazione vista nel catalogo ArcGIS della Broadband Map (per non scrivere due volte)

Lavoro del worker (`python -m servizio.worker agcom`, trimestrale, config AGCOM_*):
  1. legge il catalogo ArcGIS pubblico della Broadband Map (geo3.agcom.it/MapET-SFS/rest/services, cartelle
     Grid20_<anno>, servizi grid20_speed_down_<AAAAMMGG>): la data più recente è l'ultima rilevazione pubblicata;
  2. se c'è un file per comune (AGCOM_FTTH_URL o ingresso/) lo legge (colonne riconosciute per nome, vedi ALIAS) e
     pubblica l'archivio nuovo solo se è completo (almeno il 90 % dei comuni dell'archivio di prima);
  3. se la rilevazione nel catalogo è più nuova dell'archivio e non c'è un file nuovo: UNA email all'amministratore per
     rilevazione («scaricare il file per comune»), nessun errore.

Rotta dell'api (limite per IP «dati»):
  GET /api/banda-larga/{istat}      uno o più codici ISTAT (6 cifre, separati da virgole, al più 50) →
        {"disponibile": true, "trimestre", "rilevazione", "attribuzione", "nota", "licenza", "solo_a_video": true,
         "comuni": [{"istat", "famiglie_ftth", "famiglie", "quota_pct"} | {"istat", "presente": false}]}
        {"disponibile": false} se l'archivio manca.

ATTENZIONE: al 18/12/2026 maps.agcom.it e geo.agcom.it non rispondono (connessione chiusa): il formato del file per comune
non si è potuto vedere. Il lettore riconosce i nomi di colonna più probabili (ALIAS) e la prova usa un file SINTETICO:
«da rifare con risposta vera» appena il portale risponde (tests/test_banda_larga.py).
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import logging
import re
import shutil
import unicodedata
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from . import config as C, protezione as P

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/banda-larga")

NOME_ARCHIVIO = "ftth_comuni.json"
LICENZA = "da confermare"
NOTA = "copertura tecnica, non abbonamenti attivi"
PAGINA_FONTE = "https://www.agcom.it/broadband-map"
MAX_CODICI = 50
FORMATI = (".csv", ".txt", ".xlsx")

# nomi di colonna riconosciuti (dopo _norma: minuscole, senza accenti, «%» → «perc», resto → «_»)
ALIAS = {
    "istat": ("pro_com_t", "pro_com", "procom", "procom_2021", "cod_istat", "codice_istat", "istat", "codice_comune",
              "cod_comune", "cod_istat_comune", "codice_istat_comune"),
    "famiglie_ftth": ("famiglie_ftth", "fam_ftth", "n_famiglie_ftth", "num_famiglie_ftth", "famiglie_raggiunte_ftth",
                      "famiglie_coperte_ftth", "ftth_famiglie", "famiglie_con_ftth", "famiglie_servite_ftth"),
    "famiglie": ("famiglie", "famiglie_totali", "n_famiglie", "num_famiglie", "tot_famiglie", "totale_famiglie"),
    "quota": ("perc_ftth", "ftth_perc", "copertura_ftth", "copertura_ftth_perc", "quota_ftth", "percentuale_ftth",
              "perc_famiglie_ftth", "famiglie_ftth_perc", "ftth_perc_famiglie"),
    "rilevazione": ("data_rilevazione", "rilevazione", "data"),
}
_DATA_NEL_NOME = re.compile(r"(20\d{2})(0[1-9]|1[0-2])([0-3]\d)")
_SERVIZIO_GRID = re.compile(r"grid20_speed_down_(20\d{6})$")


# ------------------------------------------------------------------------------------------------ attrezzi
def _norma(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower().replace("%", " perc ")
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def _numero(v, migliaia: bool = True) -> float | None:
    """Numero anche all'italiana («1.234», «73,4», «73,4 %»); None se vuoto o non leggibile. Con migliaia=False (quote)
    «73.400» resta 73,4."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v == v else None
    t = str(v).strip().replace("%", "").replace("\u00a0", "").replace(" ", "")
    if not t or t in ("-", "–", "n.d.", "nd"):
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif t.count(".") > 1 or (migliaia and re.fullmatch(r"\d{1,3}\.\d{3}", t)):
        t = t.replace(".", "")                                   # «1.234» = mille: nei file italiani il punto è migliaia
    try:
        return float(t)
    except ValueError:
        return None


def _istat(v) -> str | None:
    t = re.sub(r"\D", "", str(v if v is not None else "").split(".")[0])
    return t.zfill(6) if 1 <= len(t) <= 6 and int(t) > 0 else None


def trimestre_di(rilevazione: dt.date) -> str:
    """Trimestre a cui si riferisce una rilevazione (si fa all'inizio del trimestre dopo): 08/01/2026 → «4Q25»,
    03/07/2025 → «2Q25», 05/10/2026 → «3Q26»."""
    q = (rilevazione.month - 1) // 3
    anno = rilevazione.year if q else rilevazione.year - 1
    return f"{q or 4}Q{anno % 100:02d}"


def data_nel_nome(nome: str) -> dt.date | None:
    m = _DATA_NEL_NOME.search(nome or "")
    if not m:
        return None
    try:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def attribuzione(trimestre: str | None) -> str:
    return f"Fonte: AGCOM, Broadband Map, {trimestre or 'trimestre non indicato'} – licenza {LICENZA}"


# ------------------------------------------------------------------------------------------------ lettura del file
def _righe(dati: bytes, nome: str) -> list[list]:
    if nome.lower().endswith(".xlsx"):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(dati), read_only=True, data_only=True)
        return [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    for cod in ("utf-8-sig", "cp1252"):
        try:
            testo = dati.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    prima = testo.splitlines()[0] if testo else ""
    sep = max(";,\t|", key=prima.count)
    return list(csv.reader(io.StringIO(testo), delimiter=sep))


def leggi_tabella(dati: bytes, nome: str) -> dict:
    """File per comune (CSV o XLSX) → {"comuni": {istat: {"f", "t", "q"}}, "rilevazione": data o None, "colonne": {…}}.
    La riga dei titoli è la prima che contiene una colonna ISTAT e una delle famiglie FTTH (o la quota)."""
    righe = _righe(dati, nome)
    for i, r in enumerate(righe[:30]):
        titoli = [_norma(x) for x in r]
        col = {k: next((titoli.index(a) for a in al if a in titoli), None) for k, al in ALIAS.items()}
        if col["istat"] is not None and (col["famiglie_ftth"] is not None or col["quota"] is not None):
            break
    else:
        raise ValueError(f"{nome}: nessuna riga dei titoli con codice ISTAT e famiglie FTTH (colonne riconosciute: "
                         f"{', '.join(ALIAS['istat'][:3])}… e {', '.join(ALIAS['famiglie_ftth'][:3])}…)")
    cella = lambda r, k: r[col[k]] if col[k] is not None and col[k] < len(r) else None  # noqa: E731
    comuni, date = {}, set()
    for r in righe[i + 1:]:
        cod = _istat(cella(r, "istat"))
        if not cod:
            continue
        f, t, q = _numero(cella(r, "famiglie_ftth")), _numero(cella(r, "famiglie")), _numero(cella(r, "quota"), migliaia=False)
        if q is not None and q <= 1 and f is None and (t is None or t > 1):
            q *= 100                                             # quota scritta come frazione (0,734)
        if q is None and f is not None and t:
            q = 100 * f / t
        if f is None and q is not None and t:
            f = round(q * t / 100)
        if f is None and q is None:
            continue
        if (f is not None and f < 0) or (q is not None and not 0 <= q <= 100.5) or (f and t and f > t * 1.005):
            raise ValueError(f"{nome}: valori fuori misura per il comune {cod} (famiglie FTTH {f}, totali {t}, quota {q})")
        comuni[cod] = {"f": None if f is None else int(round(f)), "t": None if t is None else int(round(t)),
                       "q": None if q is None else round(min(q, 100.0), 2)}
        v = cella(r, "rilevazione")
        if isinstance(v, (dt.date, dt.datetime)):
            date.add(v if isinstance(v, dt.date) and not isinstance(v, dt.datetime) else v.date())
        elif v:
            try:
                date.add(dt.date.fromisoformat(str(v).strip()[:10]))
            except ValueError:
                pass
    if not comuni:
        raise ValueError(f"{nome}: nessun comune con un valore")
    return {"comuni": comuni, "rilevazione": max(date) if date else None,
            "colonne": {k: (righe[i][v] if v is not None else None) for k, v in col.items()}}


# ------------------------------------------------------------------------------------------------ catalogo ArcGIS
def rilevazioni_nel_catalogo(cartelle: dict[str, dict]) -> list[dt.date]:
    """Date delle rilevazioni dai servizi grid20_speed_down_<AAAAMMGG> delle cartelle Grid20_<anno> del catalogo."""
    date = set()
    for d in cartelle.values():
        for s in d.get("services") or []:
            m = _SERVIZIO_GRID.search(str(s.get("name", "")))
            if m:
                g = data_nel_nome(m[1])
                if g:
                    date.add(g)
    return sorted(date)


def leggi_catalogo(client=None) -> dict:
    """Ultima rilevazione pubblicata secondo il catalogo ArcGIS della Broadband Map (cartelle dell'anno e di quello prima)."""
    import httpx
    chiudi = client is None
    client = client or httpx.Client(timeout=60, headers={"User-Agent": "EuGEnio (eugenio.statocritico.it)"})
    try:
        anno = dt.date.today().year
        cartelle = {}
        for a in (anno, anno - 1):
            r = client.get(f"{C.AGCOM_CATALOGO}/Grid20_{a}", params={"f": "json"})
            if r.status_code == 200 and r.content.strip():
                cartelle[f"Grid20_{a}"] = r.json()
    finally:
        if chiudi:
            client.close()
    date = rilevazioni_nel_catalogo(cartelle)
    if not cartelle:
        raise RuntimeError(f"catalogo della Broadband Map non letto ({C.AGCOM_CATALOGO})")
    return {"ultima": date[-1] if date else None, "date": date}


# ------------------------------------------------------------------------------------------------ archivio
def percorso() -> Path:
    return C.AGCOM_DATI / NOME_ARCHIVIO


_cache: dict = {"mtime": None, "dati": None}


def archivio() -> dict | None:
    """Archivio pubblicato (letto una volta e riletto solo se il file cambia); None se manca."""
    p = percorso()
    try:
        m = p.stat().st_mtime
    except OSError:
        return None
    if _cache["mtime"] != m:
        _cache["dati"], _cache["mtime"] = json.loads(p.read_text(encoding="utf-8")), m
    return _cache["dati"]


def costruisci(dati: bytes, nome: str, rilevazione: dt.date | None = None, origine: str = "") -> dict:
    """File per comune → archivio pubblicato (scrittura atomica). Rifiuta un file con meno del 90 % dei comuni di prima."""
    t = leggi_tabella(dati, nome)
    ril = rilevazione or t["rilevazione"] or data_nel_nome(nome)
    if not ril:
        raise ValueError(f"{nome}: data di rilevazione sconosciuta (né nel file, né nel nome come AAAAMMGG)")
    prima = archivio()
    if prima and len(t["comuni"]) < 0.9 * prima.get("n_comuni", 0):
        raise RuntimeError(f"{nome}: file incompleto ({len(t['comuni'])} comuni contro {prima['n_comuni']}), resta l'archivio di prima")
    out = {"trimestre": trimestre_di(ril), "rilevazione": ril.isoformat(), "origine": origine or nome,
           "costruito": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "licenza": LICENZA,
           "colonne": t["colonne"], "n_comuni": len(t["comuni"]), "comuni": t["comuni"]}
    C.AGCOM_DATI.mkdir(parents=True, exist_ok=True)
    tmp = percorso().with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(percorso())
    g = C.AGCOM_DATI / "grezzi"
    g.mkdir(exist_ok=True)
    (g / Path(nome).name).write_bytes(dati)
    return {k: out[k] for k in ("trimestre", "rilevazione", "n_comuni", "origine")}


def _file_in_ingresso() -> Path | None:
    cart = C.AGCOM_DATI / "ingresso"
    file = sorted((p for p in cart.glob("*") if p.suffix.lower() in FORMATI), key=lambda p: p.stat().st_mtime) if cart.exists() else []
    return file[-1] if file else None


def aggiorna(client=None) -> dict:
    """Lavoro trimestrale del worker (vedi in testa). Email solo per una rilevazione nuova senza file per comune."""
    from . import avvisi
    esito: dict = {"catalogo": None, "archivio": None}
    try:
        cat = leggi_catalogo(client)
        esito["catalogo"] = cat["ultima"].isoformat() if cat["ultima"] else None
    except Exception as e:                                       # il portale a volte non risponde: non è un guasto nostro
        log.warning("AGCOM: catalogo non letto: %s: %s", type(e).__name__, e)
        esito["errore_catalogo"] = f"{type(e).__name__}: {e}"
    nuovo = None
    ing = _file_in_ingresso()
    if ing:
        nuovo = (ing.read_bytes(), ing.name, f"file messo a mano ({ing.name})")
    elif C.AGCOM_FTTH_URL:
        import httpx
        r = (client or httpx).get(C.AGCOM_FTTH_URL, follow_redirects=True, timeout=120)
        r.raise_for_status()
        nome = Path(C.AGCOM_FTTH_URL.split("?")[0]).name or "agcom_ftth_comuni.csv"
        nuovo = (r.content, nome, C.AGCOM_FTTH_URL)
    if nuovo:
        esito["archivio"] = costruisci(nuovo[0], nuovo[1], origine=nuovo[2])
        if ing:
            ing.unlink()                                         # la copia resta in grezzi/
        log.info("AGCOM: archivio FTTH rifatto: %s", esito["archivio"])
    a = archivio()
    ult = esito.get("catalogo")
    if ult and (not a or a.get("rilevazione", "") < ult):
        stato_p = C.AGCOM_DATI / "catalogo.json"
        visto = json.loads(stato_p.read_text()).get("avvisato") if stato_p.exists() else None
        if visto != ult:
            avvisi.invia("AGCOM Broadband Map: nuova rilevazione da scaricare",
                         f"Nel catalogo della Broadband Map c'è la rilevazione del {ult}; l'archivio di EuGEnio è "
                         f"{'fermo al ' + a['rilevazione'] if a else 'vuoto'}.\n\nScaricare il file per comune (famiglie "
                         "raggiunte da FTTH) da «Reportistica & Open Maps» (maps.agcom.it) o chiederlo a "
                         "opendata.bbmap@agcom.it, e metterlo in /srv/energia/dati/agcom/ingresso/ con la data AAAAMMGG "
                         "nel nome; poi `docker compose run --rm worker python -m servizio.worker agcom`.\n"
                         "Licenza ancora «da confermare»: il valore resta solo a video.")
            C.AGCOM_DATI.mkdir(parents=True, exist_ok=True)
            stato_p.write_text(json.dumps({"avvisato": ult}))
            esito["avvisato"] = ult
    return esito


# ------------------------------------------------------------------------------------------------ rotta
@router.get("/{codici}")
def valori(codici: str, request: Request):
    """Valore per comune: solo a video (licenza da confermare), nessun file scaricabile."""
    P.limita(request, "dati")
    lista = [c.strip() for c in codici.split(",") if c.strip()]
    if not lista or len(lista) > MAX_CODICI or not all(re.fullmatch(r"\d{6}", c) for c in lista):
        raise HTTPException(422, f"Indicare da 1 a {MAX_CODICI} codici ISTAT di 6 cifre, separati da virgole")
    a = archivio()
    if not a:
        return {"disponibile": False, "nota": "Dati AGCOM non ancora scaricati su questo server."}
    out = []
    for c in dict.fromkeys(lista):
        v = a["comuni"].get(c)
        out.append({"istat": c, "presente": False} if v is None else
                   {"istat": c, "famiglie_ftth": v.get("f"), "famiglie": v.get("t"), "quota_pct": v.get("q")})
    return {"disponibile": True, "trimestre": a["trimestre"], "rilevazione": a["rilevazione"],
            "attribuzione": attribuzione(a["trimestre"]), "nota": NOTA, "licenza": LICENZA, "pagina_fonte": PAGINA_FONTE,
            "solo_a_video": True, "comuni": out}
