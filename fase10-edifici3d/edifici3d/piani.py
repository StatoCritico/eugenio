"""Numero dei piani stimato per ogni corpo (10/12/2026 e 31/12/2026, decisioni di Paolo).

Nessuna fonte dà i piani su larga scala: il DBSN non ha il campo, OSM ha `building:levels` sullo 0,6–3 % degli edifici
(`documenti/PROPOSTA_FACCIATE_3D_2026-11-30.md`). I piani si stimano dalla **gronda** e dall'interpiano per uso, con le
regole pubbliche di `fonti/piani.toml` (abitazioni 3,5 m dal 31/12/2026). La distribuzione dei piani del Censimento ISTAT
2011 della sezione (E17–E20: edifici residenziali con 1, 2, 3, 4 o più piani) è un controllo mostrato.

Precedenza per corpo (`piani_corpo`): piani dichiarati dall'utente (Patrimonio, `piani_fuori_terra`) → OSM
`building:levels` (origine `osm_piani`) → stima (`piani_stimati`).

Gronda per la stima (`gronda_per_piani`): gronda misurata sul tetto dal DSM (`tetto.gronda`) → altezza di un DB
topografico regionale o di un'altra fonte non LiDAR p90 (già gronda) → altezza LiDAR al 90° percentile − correzione
dichiarata (1,5 m: Rimini −1,2 m, Lodi −1,7 m; il p90 sui tetti a falde sta vicino al colmo).

Stima (`piani_stimati`): piani = 1 + arrotonda((gronda − sovralzo − piano_terra) ÷ interpiano), almeno 1; un piano per
capannoni, palestre, tettoie e simili; **nessuna stima** (`piani: None` con il motivo) per monumenti, chiese e luoghi di
culto. Risultato: {piani, interpiano, piano_terra, motivo, fonte}.

Calibrazione per sezione (`calibra_interpiano`), **spenta** con `[calibrazione] attiva = false`: resta lo scarto come
controllo e `interpiano_sezione` si ignora ovunque. Accesa: se la distribuzione dei piani stimati nei residenziali della sezione si
scosta da quella ISTAT (somma dei |differenze| delle quote delle 4 classi oltre la soglia), si cerca l'interpiano fra 2,8 e
3,6 m (passo 0,05) che la avvicina di più; deterministico (a parità vince il più vicino alla base, poi il più basso).

Gemello nel sito: `fase5-sito/sito/edifici_calcoli.js` (`pianiStimati`, `pianiCorpo`, `grondaPerPiani`,
`calibraInterpiano`, costante `REGOLE_PIANI` = questo TOML): `tests/test_piani.py` controlla la parità in node.

GeoPackage DBSN (comando `dbsn-piani`, per provincia, come `dbsn-altezze`): colonne `sez_istat` (codice della sezione
2011, 13 cifre: PRO_COM a 6 + numero della sezione a 7), `piani_stima`, `interpiano_stima` aggiunte con `ALTER TABLE`
(i GeoPackage già fatti restano validi). Fino a «GeoPackage» solo la libreria standard: il modulo gira anche
nell'immagine dell'api (fase 4), che legge `fonti/piani.toml` accanto.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import math
import sqlite3
import time
import tomllib
from collections import defaultdict
from pathlib import Path

log = logging.getLogger(__name__)

FILE_REGOLE = Path(__file__).resolve().parent.parent / "fonti" / "piani.toml"
_regole: dict = {}


def regole(file: Path | None = None) -> dict:
    """Regole di `fonti/piani.toml` (lette una volta)."""
    f = Path(file or FILE_REGOLE)
    if str(f) not in _regole:
        _regole[str(f)] = tomllib.loads(f.read_text(encoding="utf-8"))
    return _regole[str(f)]


def _arr(x: float, d: int = 2) -> float:
    """Math.round(x · 10^d) / 10^d di JavaScript (metà verso +∞)."""
    f = 10 ** d
    return math.floor(x * f + 0.5) / f


def testo_metri(x: float) -> str:
    """3.0 → «3», 3.25 → «3,25», 1.5 → «1,5» (uguale in JavaScript)."""
    s = f"{_arr(x, 2):.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _numero(v) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _testo(*v) -> str:
    return " ".join(str(x) for x in v if x is not None and x != "").lower()


# ------------------------------------------------------------------------------------------------------ categoria
def categoria(uso=None, tipo_edificio=None, monumentale=False, codice_uso=None, R: dict | None = None) -> str:
    """«nessuna» (monumenti e culto), «un_piano» (capannoni, tettoie…) o la categoria dell'interpiano."""
    R = R or regole()
    u = str(uso or "").strip().lower()
    t = _testo(tipo_edificio)
    ns, up = R["nessuna_stima"], R["un_piano"]
    cod = str(codice_uso or "").strip()
    if monumentale or u in ns["usi"] or any(k in t for k in ns["tipi"]) or (cod and any(cod.startswith(c) for c in ns.get("codici_uso", []))):
        return "nessuna"
    if u in up["usi"] or any(k in t for k in up["tipi"]):
        return "un_piano"
    return R["usi"].get(u, "altro")


def calibrazione_attiva(R: dict | None = None) -> bool:
    """Interruttore `[calibrazione] attiva` di `fonti/piani.toml`."""
    return bool((R or regole())["calibrazione"].get("attiva", True))


def _n_piani(g: float, piano_terra: float, interpiano: float, R: dict) -> int:
    x = (g - R["sovralzo"] - piano_terra) / interpiano
    return max(1, 1 + math.floor(x + 1 - R["frazione_minima"] + R["tolleranza"]))


def piani_stimati(gronda, uso=None, tipo_edificio=None, monumentale=False, area=None, *, interpiano_sezione=None,
                  codice_uso=None, nota_gronda=None, R: dict | None = None) -> dict:
    """Piani fuori terra stimati dalla gronda (m sopra il terreno) → {piani, interpiano, piano_terra, motivo, fonte}.
    `interpiano_sezione`: interpiano adattato alla sezione ISTAT (vale solo per le categorie `calibrabile` e con
    la calibrazione accesa);
    `nota_gronda`: da dove viene la gronda (si aggiunge alla fonte)."""
    R = R or regole()
    cat = categoria(uso, tipo_edificio, monumentale, codice_uso, R)
    vuoto = {"piani": None, "interpiano": None, "piano_terra": None, "fonte": None}
    if cat == "nessuna":
        return {**vuoto, "motivo": "monumento o luogo di culto: piani non stimati"}
    a = _numero(area)
    if a is not None and a < R["area_minima"]:
        return {**vuoto, "motivo": f"corpo sotto {testo_metri(R['area_minima'])} m²"}
    g = _numero(gronda)
    coda = f"; {nota_gronda}" if nota_gronda else ""
    if cat == "un_piano":                       # un piano anche senza gronda (l'altezza del piano solo se c'è)
        h = _arr(max(g - R["sovralzo"], 0.0)) if g is not None else None
        return {"piani": 1, "interpiano": h, "piano_terra": h, "motivo": "uso produttivo, sportivo o tettoia: un piano",
                "fonte": f"stima: un piano{f' (gronda {testo_metri(g)} m)' if g is not None else ''}{coda}"}
    if g is None or g < R["gronda_minima"]:
        return {**vuoto, "motivo": "gronda non disponibile" if g is None else f"gronda sotto {testo_metri(R['gronda_minima'])} m"}
    c = R["categoria"][cat]
    ip = float(c["interpiano"])
    adattato = False
    s = _numero(interpiano_sezione)
    if calibrazione_attiva(R) and c.get("calibrabile") and s is not None and s > 0:
        ip, adattato = s, abs(s - ip) > 1e-9
    pt = float(c["piano_terra"]) if "piano_terra" in c else ip
    n = _n_piani(g, pt, ip, R)
    fonte = (f"stima dalla gronda {testo_metri(g)} m: interpiano {testo_metri(ip)} m"
             + (f", piano terra {testo_metri(pt)} m" if abs(pt - ip) > 1e-9 else "") + f" ({cat})"
             + (f"; {R['calibrazione']['fonte']} 2011" if adattato else "") + coda)
    return {"piani": n, "interpiano": _arr(ip), "piano_terra": _arr(pt), "motivo": None, "fonte": fonte}


# ------------------------------------------------------------------------------------------------- gronda e corpo
def gronda_per_piani(p: dict, R: dict | None = None) -> tuple[float | None, str | None]:
    """Gronda da usare per i piani dalle proprietà di un corpo (feature delle pagine 3D) e la nota sulla sua origine."""
    R = R or regole()
    t = p.get("tetto")
    gm = _numero(t.get("gronda")) if isinstance(t, dict) else None
    if gm is not None and gm > 0:
        return gm, "gronda misurata sul tetto (DSM)"
    h = _numero(p.get("gronda"))
    if h is None:
        h = _numero(p.get("altezza"))
    if h is None:
        return None, None
    gr = R["gronda"]
    if p.get("origine_altezza") in gr["origini_p90"] or gr["testo_p90"] in str(p.get("fonte_altezza") or ""):
        return _arr(h - gr["correzione_p90"]), f"gronda = altezza LiDAR al 90° percentile − {testo_metri(gr['correzione_p90'])} m"
    return h, None


def piani_corpo(p: dict, piani_utente=None, interpiano_sezione=None, R: dict | None = None) -> dict:
    """Piani di un corpo con la precedenza: utente (Patrimonio) → OSM building:levels → stima."""
    R = R or regole()
    g, nota = gronda_per_piani(p, R)

    def dato(n, fonte):
        n = int(n)
        ip = _arr(max(g - R["sovralzo"], 0.0) / n) if g is not None and g > R["sovralzo"] else None
        return {"piani": n, "interpiano": ip, "piano_terra": ip, "motivo": None, "fonte": fonte}
    u = _numero(piani_utente)
    if u is not None and u >= 1:
        return dato(math.floor(u + 0.5), "piani dichiarati dall'utente (Patrimonio)")
    if p.get("origine_altezza") == "osm_piani":
        o = _numero(p.get("piani_osm") if p.get("piani_osm") is not None else p.get("piani"))
        if o is not None and o >= 1:
            return dato(math.floor(o + 0.5), "OpenStreetMap building:levels (ODbL 1.0)")
    return piani_stimati(g, p.get("uso"), _testo(p.get("tipo_edificio"), p.get("destinazione")) or None,
                         bool(p.get("monumentale")), p.get("area"), interpiano_sezione=interpiano_sezione,
                         codice_uso=p.get("codice_uso"), nota_gronda=nota, R=R)


# ------------------------------------------------------------------------------------------------- calibrazione
def classi(piani: list[int]) -> list[int]:
    """Conteggi 1, 2, 3, 4+ piani."""
    c = [0, 0, 0, 0]
    for n in piani:
        c[min(max(int(n), 1), 4) - 1] += 1
    return c


def scarto(a: list, b: list) -> float:
    """Somma dei |differenze| delle quote delle 4 classi (0 = uguali, 2 = disgiunte)."""
    ta, tb = sum(a), sum(b)
    if not ta or not tb:
        return 0.0
    return sum(abs(x / ta - y / tb) for x, y in zip(a, b))


def calibra_interpiano(gronde: list[float], istat: list[int], R: dict | None = None) -> dict:
    """Interpiano dei residenziali di una sezione: gronde dei corpi residenziali e conteggi ISTAT [E17, E18, E19, E20] →
    {interpiano, adattato, scarto_prima, scarto_dopo, motivo}. Con la calibrazione spenta l'interpiano resta la base e lo
    scarto è solo un controllo."""
    R = R or regole()
    k = R["calibrazione"]
    base = float(R["categoria"]["residenziale"]["interpiano"])
    gs = [g for g in (_numero(x) for x in gronde) if g is not None and g >= R["gronda_minima"]]
    ist = [int(x or 0) for x in istat]

    def esito(ip, adattato, s0, s1, motivo):
        return {"interpiano": _arr(ip), "adattato": adattato, "scarto_prima": None if s0 is None else _arr(s0, 3),
                "scarto_dopo": None if s1 is None else _arr(s1, 3), "motivo": motivo}
    if len(gs) < k["minimo_corpi"]:
        return esito(base, False, None, None, f"meno di {k['minimo_corpi']} corpi residenziali con la gronda")
    if sum(ist) < k["minimo_edifici"]:
        return esito(base, False, None, None, f"meno di {k['minimo_edifici']} edifici residenziali ISTAT")

    def sc(ip):
        return scarto(classi([_n_piani(g, ip, ip, R) for g in gs]), ist)
    s0 = sc(base)
    if s0 <= k["soglia"] + 1e-9:
        return esito(base, False, s0, s0, "distribuzione vicina a quella ISTAT")
    if not calibrazione_attiva(R):
        return esito(base, False, s0, s0, "distribuzione lontana da quella ISTAT: solo controllo")
    passi = int(round((k["interpiano_max"] - k["interpiano_min"]) / k["passo"]))
    cand = [_arr(k["interpiano_min"] + i * k["passo"], 4) for i in range(passi + 1)]
    migliore = min(cand, key=lambda ip: (_arr(sc(ip), 9), abs(ip - base), ip))
    s1 = sc(migliore)
    if s1 <= s0 - k["miglioramento_minimo"] + 1e-9:
        return esito(migliore, abs(migliore - base) > 1e-9, s0, s1, R["calibrazione"]["fonte"])
    return esito(base, False, s0, s0, "nessun interpiano fra i limiti avvicina la distribuzione ISTAT")


# ------------------------------------------------------------------------------------------------- GeoPackage DBSN
COLONNE = (("sez_istat", "TEXT"), ("piani_stima", "INTEGER"), ("interpiano_stima", "REAL"))
VOCE_INFO = "piani_istat"
REGIONI_ISTAT = {"piemonte": 1, "valle_d_aosta": 2, "lombardia": 3, "bolzano": 4, "trento": 4, "veneto": 5,
                 "friuli_venezia_giulia": 6, "liguria": 7, "emilia_romagna": 8, "toscana": 9, "umbria": 10, "marche": 11,
                 "lazio": 12, "abruzzo": 13, "molise": 14, "campania": 15, "puglia": 16, "basilicata": 17, "calabria": 18,
                 "sicilia": 19, "sardegna": 20}
H_MIN_REG, H_MAX_REG = 1.5, 150.0       # come altezze_regionali.regionale_valida


def aggiungi_colonne(file: Path) -> list[str]:
    """Colonne sez_istat, piani_stima, interpiano_stima se mancano (ALTER TABLE); restituisce quelle aggiunte."""
    con = sqlite3.connect(file, timeout=60)
    try:
        ci = {r[1] for r in con.execute("PRAGMA table_info(edifici)")}
        nuove = [(n, t) for n, t in COLONNE if n not in ci]
        for n, t in nuove:
            con.execute(f"ALTER TABLE edifici ADD COLUMN {n} {t}")
        con.commit()
        return [n for n, _ in nuove]
    finally:
        con.close()


def gia_fatta(file: Path, R: dict | None = None) -> bool:
    """Voce `piani_istat` nella tabella info con la stessa versione delle regole."""
    R = R or regole()
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        r = con.execute("SELECT valore FROM info WHERE chiave = ?", (VOCE_INFO,)).fetchone()
    except sqlite3.Error:
        return False
    finally:
        con.close()
    try:
        return bool(r) and json.loads(r[0]).get("versione") == R["versione"]
    except ValueError:
        return False


def codice_sezione(sez2011=None, pro_com=None, nsez=None) -> str | None:
    """Codice della sezione 2011 a 13 cifre: SEZ2011 dei confini (numero) o PRO_COM (6) + numero della sezione (7)."""
    v = _numero(sez2011)
    if v is not None and v > 0:
        return f"{int(round(v)):013d}"
    pc, ns = _numero(pro_com), _numero(nsez)
    if pc is not None and ns is not None:
        return f"{int(pc):06d}{int(ns):07d}"
    return None


def leggi_confini(cartella: Path, riquadro: tuple[float, float, float, float], solo: Path | None = None) -> tuple[list[str], list]:
    """Sezioni di censimento 2011 (confini ISTAT, file `R<nn>_11_WGS84.zip` o `.shp` nella cartella) che toccano il
    riquadro WGS84 → (codici, geometrie shapely in WGS84). Si leggono solo i file la cui estensione tocca il riquadro
    (anche le regioni vicine: comuni passati di regione dopo il 2011, es. Montecopiolo e Sassofeltrio, Sappada)."""
    import zipfile
    import numpy as np
    import pyogrio
    import pyogrio.raw as PR
    import shapely
    from pyproj import CRS, Transformer
    cartella = Path(cartella)
    sorgenti = []
    for f in ([Path(solo)] if solo else sorted(cartella.glob("*"))):
        if f.suffix.lower() == ".shp":
            sorgenti.append(str(f))
        elif f.suffix.lower() == ".zip":
            with zipfile.ZipFile(f) as z:
                sorgenti += [f"/vsizip/{f}/{n}" for n in z.namelist() if n.lower().endswith(".shp")]
    codici, geoms = [], []
    for s in sorgenti:
        info = pyogrio.read_info(s)
        crs = CRS.from_user_input(info.get("crs") or "EPSG:32632")
        avanti = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
        xs, ys = avanti.transform([riquadro[0], riquadro[2], riquadro[0], riquadro[2]],
                                  [riquadro[1], riquadro[1], riquadro[3], riquadro[3]])
        bb = (min(xs), min(ys), max(xs), max(ys))
        tb = info.get("total_bounds")
        if tb is not None and (tb[2] < bb[0] or tb[0] > bb[2] or tb[3] < bb[1] or tb[1] > bb[3]):
            continue
        campi = [c.upper() for c in info["fields"]]
        voluti = [c for c in info["fields"] if c.upper() in ("SEZ2011", "PRO_COM", "SEZ")]
        _, _, wkb, dati = PR.read(s, columns=voluti, bbox=bb)
        if wkb is None or not len(wkb):
            continue
        val = {c.upper(): d for c, d in zip(voluti, dati)}
        g = shapely.from_wkb(wkb)
        indietro = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        g = shapely.transform(g, lambda xy: np.column_stack(indietro.transform(xy[:, 0], xy[:, 1])))
        for i in range(len(g)):
            c = codice_sezione(val["SEZ2011"][i] if "SEZ2011" in val else None,
                               val["PRO_COM"][i] if "PRO_COM" in val else None, val["SEZ"][i] if "SEZ" in val else None)
            if c is not None and g[i] is not None and not g[i].is_empty:
                codici.append(c)
                geoms.append(g[i])
        log.info("confini ISTAT %s: %d sezioni nel riquadro (%s)", s, len(g), ",".join(campi))
    return codici, geoms


def assegna_sezioni(geoms: list, codici: list[str], sezioni: list) -> list[str | None]:
    """Codice della sezione che contiene il punto interno di ogni sagoma (None se nessuna)."""
    import numpy as np
    import shapely
    out: list[str | None] = [None] * len(geoms)
    if not geoms or not sezioni:
        return out
    punti = shapely.point_on_surface(np.array(geoms, dtype=object))
    albero = shapely.STRtree(sezioni)
    ii, jj = albero.query(punti, predicate="within")
    for i, j in zip(ii.tolist(), jj.tolist()):
        if out[i] is None or codici[j] < out[i]:        # sezioni sovrapposte (bordi): la più bassa, deterministico
            out[i] = codici[j]
    return out


def leggi_istat(file: Path, codici) -> dict[str, list[int]]:
    """Righe della tabella `sezioni_istat_2011` (fase 7) per i codici: {sez: [E17, E18, E19, E20]}."""
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        out = {}
        cs = sorted(set(c for c in codici if c))
        for i in range(0, len(cs), 500):
            parte = cs[i:i + 500]
            q = ("SELECT sez, E17, E18, E19, E20 FROM sezioni_istat_2011 WHERE sez IN "
                 f"({','.join('?' * len(parte))})")
            for r in con.execute(q, [int(c) for c in parte]):
                out[f"{int(r[0]):013d}"] = [int(x or 0) for x in r[1:]]
        return out
    finally:
        con.close()


def _uso_dbsn(edi_uso) -> str | None:
    from .sagome_regionali import uso_da_codice
    return uso_da_codice(edi_uso)


def gronda_riga(r: dict, R: dict | None = None) -> tuple[float | None, str | None]:
    """Gronda per i piani da una riga del GeoPackage: altezza regionale valida (gronda) → LiDAR p90 − correzione."""
    R = R or regole()
    h = _numero(r.get("h_regionale"))
    if h is not None and H_MIN_REG <= h <= H_MAX_REG:
        return h, None
    h = _numero(r.get("h_lidar"))
    if h is not None:
        return gronda_per_piani({"gronda": h, "origine_altezza": "pst_lidar"}, R)
    return None, None


def calcola(righe: list[dict], sez: list[str | None], istat: dict[str, list[int]], R: dict | None = None) -> tuple[list, dict]:
    """Righe del GeoPackage (fid, edi_uso, edi_ty, area, h_regionale, h_lidar) e sezione di ognuna → righe per l'UPDATE
    (sez_istat, piani_stima, interpiano_stima, fid) e i conteggi. Deterministico."""
    R = R or regole()
    gronde_sez: dict[str, list[float]] = defaultdict(list)
    info = []
    for r, s in zip(righe, sez):
        uso = _uso_dbsn(r.get("edi_uso"))
        g, _ = gronda_riga(r, R)
        cat = categoria(uso, None, False, r.get("edi_uso"), R)
        info.append((uso, g, cat))
        if s and g is not None and cat == "residenziale":
            gronde_sez[s].append(g)
    cal = {s: calibra_interpiano(gronde_sez.get(s, []), istat[s], R) for s in sorted(set(x for x in sez if x)) if s in istat}
    out, n = [], defaultdict(int)
    for r, s, (uso, g, cat) in zip(righe, sez, info):
        c = cal.get(s) if s else None
        ip = c["interpiano"] if c and c["adattato"] else None
        e = piani_stimati(g, uso, None, False, r.get("area"), interpiano_sezione=ip, codice_uso=r.get("edi_uso"), R=R)
        calibrabile = R["categoria"].get(cat, {}).get("calibrabile", False)
        out.append((s, e["piani"], ip if ip is not None and calibrabile else e["interpiano"], r["fid"]))
        n["sagome"] += 1
        n["con_sezione"] += bool(s)
        n["con_istat"] += bool(s and s in istat)
        n["con_piani"] += e["piani"] is not None
        n["interpiano_adattato"] += bool(ip is not None and calibrabile)
    n["sezioni"] = len(set(x for x in sez if x))
    n["sezioni_adattate"] = sum(1 for c in cal.values() if c["adattato"])
    confronti = [c["scarto_prima"] for c in cal.values() if c["scarto_prima"] is not None]     # controllo mostrato
    n["sezioni_controllate"] = len(confronti)
    n["sezioni_vicine_istat"] = sum(1 for x in confronti if x <= R["calibrazione"]["soglia"] + 1e-9)
    return out, dict(n)


def elabora_provincia(file: Path, confini: Path, tabella_istat: Path, R: dict | None = None) -> dict:
    """Sezione ISTAT 2011, piani stimati, interpiano e controllo ISTAT di tutte le sagome di un GeoPackage DBSN."""
    from . import dbsn as DB
    R = R or regole()
    file = Path(file)
    t0 = time.time()
    aggiunte = aggiungi_colonne(file)
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=30)
    try:
        presenti = {r[1] for r in con.execute("PRAGMA table_info(edifici)")}
        nomi = ["fid", "geom", "edi_uso", "edi_ty", "area"] + [c for c in ("h_regionale", "h_lidar") if c in presenti]
        righe, geoms = [], []
        for row in con.execute(f"SELECT {', '.join(nomi)} FROM edifici"):
            g, _ = DB.da_blob(row[1])
            righe.append(dict(zip(nomi, (row[0], None) + tuple(row[2:]))))
            geoms.append(g)
    finally:
        con.close()
    if not righe:
        return {"sigla": file.stem, "sagome": 0, "colonne_aggiunte": aggiunte}
    import shapely
    import numpy as np
    b = shapely.total_bounds(np.array(geoms, dtype=object))
    codici, sezioni = leggi_confini(confini, tuple(float(x) for x in b))
    sez = assegna_sezioni(geoms, codici, sezioni)
    istat = leggi_istat(tabella_istat, sez)
    agg, n = calcola(righe, sez, istat, R)
    con = sqlite3.connect(file, timeout=60)
    try:
        con.executemany("UPDATE edifici SET sez_istat = ?, piani_stima = ?, interpiano_stima = ? WHERE fid = ?", agg)
        voce = {"versione": R["versione"], **n, "attribuzione": R["calibrazione"]["attribuzione"], "licenza": "CC BY 4.0",
                "aggiornato": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        con.execute("INSERT OR REPLACE INTO info VALUES (?, ?)", (VOCE_INFO, json.dumps(voce, ensure_ascii=False)))
        con.commit()
    finally:
        con.close()
    return {"sigla": file.stem, **n, "colonne_aggiunte": aggiunte, "sezioni_lette": len(codici),
            "secondi": round(time.time() - t0, 1)}
