"""Censimento ISTAT 2011 per sezione di censimento: tabella leggera per la stima dei piani (10/12/2026, decisione di Paolo).

Serve alla fase 10 (`edifici3d/piani.py`, comando `dbsn-piani`) per controllare i piani stimati dei corpi residenziali con
la distribuzione dei piani degli edifici residenziali della sezione. Fonte: «Fonte: ISTAT, Censimento 2011, dati per
sezione di censimento» (CC BY 4.0).

    python -m territorio istat-sezioni-2011 --dest /dati/istat2011 [--zip dati-cpa_2011.zip] [--confini] [--regioni 08,11]

File letti (formato verificato il 10/12/2026 sui file del sito ISTAT):
  * **variabili censuarie** `dati-cpa_2011.zip` (~52 MB): dentro, `Sezioni di Censimento/R<nn>_indicatori_2011_sezioni.csv`
    (uno per regione, separatore «;», intestazione in prima riga, testo ASCII/latin-1, righe CRLF). Colonne usate:
    `CODREG`, `PROCOM` (codice del comune, intero), `SEZ2011` (codice della sezione = PROCOM × 10⁷ + NSEZ, es.
    330010000001), `NSEZ`, e le variabili degli edifici residenziali (tracciato `tracciato_2011_sezioni.csv`):
      E3 edifici a uso residenziale; E5–E7 per materiale (muratura portante, calcestruzzo armato, altro);
      E8–E16 per epoca di costruzione (prima del 1919, 1919–45, 1946–60, 1961–70, 1971–80, 1981–90, 1991–2000,
      2001–05, dopo il 2005); **E17–E20 per numero di piani (1, 2, 3, 4 o più)**.
    Valori vuoti → 0. Si scartano le altre ~140 colonne (popolazione, famiglie, abitazioni).
  * **confini delle sezioni 2011** (basi territoriali, `--confini`), uno zip per regione:
    `basi_territoriali/WGS_84_UTM/2011/R<nn>_11_WGS84.zip` (Emilia-Romagna 33 MB) con lo shapefile
    `R<nn>_11_WGS84/R<nn>_11_WGS84.shp` in EPSG:32632 e i campi `SEZ2011` (intero, stesso codice), `PRO_COM`, `SEZ`. Gli zip
    restano come sono in DEST/confini: li legge `edifici3d dbsn-piani --confini DEST/confini`.

Uscita: DEST/sezioni_istat_2011.sqlite, tabella `sezioni_istat_2011(sez INTEGER PRIMARY KEY, procom, regione, E3, E5 …
E20)` (~402.000 sezioni, ~20 MB) e tabella `fonte(chiave, valore)` con attribuzione, licenza, URL e impronta dello zip.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import logging
import re
import sqlite3
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)

URL_DATI = "https://www.istat.it/storage/cartografia/variabili-censuarie/dati-cpa_2011.zip"
URL_CONFINI = "https://www.istat.it/storage/cartografia/basi_territoriali/WGS_84_UTM/2011/R{reg:02d}_11_WGS84.zip"
SCHEDA = "https://www.istat.it/notizia/basi-territoriali-e-variabili-censuarie/"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = "Fonte: ISTAT, Censimento 2011, dati per sezione di censimento"
USER_AGENT = "EuGEnio (https://eugenio.statocritico.it)"
VARIABILI = ["E3"] + [f"E{i}" for i in range(5, 21)]          # E3, E5–E7, E8–E16, E17–E20
NOME_CSV = re.compile(r"(?:^|/)R(\d{2})_indicatori_2011_sezioni\.csv$", re.I)
FILE_TABELLA = "sezioni_istat_2011.sqlite"


def scarica(url: str, dest: Path, client=None, timeout: float = 900) -> Path:
    """Scarica `url` in `dest` (file .part rinominato alla fine); se c'è già non lo riscarica."""
    import httpx
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    c = client or httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    try:
        with c.stream("GET", url) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for b in r.iter_bytes(1 << 20):
                    f.write(b)
    finally:
        if client is None:
            c.close()
    tmp.replace(dest)
    return dest


def _intero(v) -> int:
    s = str(v or "").strip()
    if not s:
        return 0
    try:
        return int(float(s.replace(",", ".")))
    except ValueError:
        return 0


def righe_csv(dati: bytes):
    """Righe di un CSV regionale → dict {sez, procom, regione, E3, E5 … E20}. Intestazione obbligatoria con PROCOM e
    SEZ2011 (o NSEZ) e le variabili E17–E20."""
    try:
        testo = dati.decode("utf-8-sig")
    except UnicodeDecodeError:
        testo = dati.decode("latin-1")
    r = csv.DictReader(io.StringIO(testo), delimiter=";")
    campi = {c.strip().upper(): c for c in (r.fieldnames or [])}
    mancano = [c for c in ["PROCOM", "E17", "E18", "E19", "E20"] if c not in campi]
    if mancano or not ("SEZ2011" in campi or "NSEZ" in campi):
        raise ValueError(f"CSV delle sezioni senza le colonne {', '.join(mancano) or 'SEZ2011/NSEZ'}")
    for x in r:
        procom = _intero(x[campi["PROCOM"]])
        sez = _intero(x[campi["SEZ2011"]]) if "SEZ2011" in campi else 0
        if not sez and "NSEZ" in campi:
            sez = procom * 10 ** 7 + _intero(x[campi["NSEZ"]])
        if not procom or not sez:
            continue
        yield {"sez": sez, "procom": procom, "regione": _intero(x.get(campi.get("CODREG", ""), 0)),
               **{v: _intero(x[campi[v]]) if v in campi else 0 for v in VARIABILI}}


def csv_dello_zip(zf: Path):
    """(regione, bytes) dei CSV regionali per sezione dentro lo zip (anche dentro zip annidati)."""
    def giro(z: zipfile.ZipFile):
        for n in sorted(z.namelist()):
            m = NOME_CSV.search(n)
            if m:
                yield int(m.group(1)), z.read(n)
            elif n.lower().endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(z.read(n))) as zz:
                    yield from giro(zz)
    with zipfile.ZipFile(zf) as z:
        yield from giro(z)


def _impronta(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as x:
        for b in iter(lambda: x.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tabella(zf: Path, dest: Path, regioni: list[int] | None = None) -> dict:
    """Zip delle variabili censuarie → DEST/sezioni_istat_2011.sqlite (riscritto da capo). Restituisce i conteggi."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / FILE_TABELLA
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    n, per_regione = 0, {}
    try:
        con.execute("CREATE TABLE sezioni_istat_2011 (sez INTEGER PRIMARY KEY, procom INTEGER NOT NULL, regione INTEGER, "
                    + ", ".join(f"{v} INTEGER" for v in VARIABILI) + ")")
        con.execute("CREATE TABLE fonte (chiave TEXT PRIMARY KEY, valore TEXT)")
        cols = ["sez", "procom", "regione"] + VARIABILI
        q = f"INSERT OR REPLACE INTO sezioni_istat_2011 ({', '.join(cols)}) VALUES ({','.join('?' * len(cols))})"
        for reg, dati in csv_dello_zip(Path(zf)):
            if regioni and reg not in regioni:
                continue
            righe = [tuple(r[c] for c in cols) for r in righe_csv(dati)]
            con.executemany(q, righe)
            per_regione[f"{reg:02d}"] = len(righe)
            n += len(righe)
            log.info("ISTAT 2011 regione %02d: %d sezioni", reg, len(righe))
        if not n:
            raise ValueError(f"nessun CSV R<nn>_indicatori_2011_sezioni.csv in {zf}")
        fonte = {"attribuzione": ATTRIBUZIONE, "licenza": LICENZA, "url": URL_DATI, "scheda": SCHEDA,
                 "sha256_zip": _impronta(Path(zf)), "sezioni": n, "per_regione": per_regione, "variabili": VARIABILI,
                 "creato": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        con.executemany("INSERT INTO fonte VALUES (?, ?)",
                        [(k, json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v) for k, v in fonte.items()])
        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()
    tmp.replace(out)
    return {"file": str(out), "sezioni": n, "per_regione": per_regione, "mb": round(out.stat().st_size / 1e6, 1)}


def scarica_confini(dest: Path, regioni: list[int], client=None) -> list[Path]:
    """Zip dei confini delle sezioni 2011 delle regioni in DEST (non si scompattano)."""
    return [scarica(URL_CONFINI.format(reg=r), Path(dest) / f"R{r:02d}_11_WGS84.zip", client) for r in regioni]


def prepara(dest: Path, zip_locale: Path | None = None, confini: bool = False, regioni: list[int] | None = None,
            client=None) -> dict:
    """Comando `istat-sezioni-2011`: scarica (se serve) lo zip delle variabili, crea la tabella e, con `confini`, scarica
    i confini delle regioni (tutte, se non indicate) in DEST/confini."""
    dest = Path(dest)
    zf = Path(zip_locale) if zip_locale else scarica(URL_DATI, dest / "sorgenti" / "dati-cpa_2011.zip", client)
    r = tabella(zf, dest, regioni)
    if confini:
        r["confini"] = [str(x) for x in scarica_confini(dest / "confini", regioni or list(range(1, 21)), client)]
    r["attribuzione"] = ATTRIBUZIONE
    return r
