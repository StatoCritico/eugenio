"""Corpi idrici fluviali con lo stato ecologico (controllo H4, metodo ERA; agente E, 18/12/2026).

Decisione di Paolo del 18/12/2026 (domanda 3 di 10): corpo idrico in stato ecologico **elevato → «non idonea» in tutte
e due le letture**; **buono → «da verificare»**; sufficiente o peggiore, o fortemente modificato / artificiale → nessun
effetto. Fonte dello stato: i corpi idrici dei Piani di gestione.

Emilia-Romagna: lo strato «Corpi idrici fluviali – sintesi» del Piano di gestione 2021 della Regione
(`CI_fluviali_sintesi.gdb.zip`, CC BY 4.0), lo stesso che `rete.py` usa per il codice del corpo idrico; verificato il
18/12/2026: 574 corpi idrici, campo `Stato_Potenziale_Ecologico_PdG_2021` (Elevato 7, Buono 128, Sufficiente 179,
Scarso 135, Cattivo 9, vuoto 116) e `Natura_C_I_` (Naturale, HMWB, Artificiale). Per le altre regioni il lettore è
configurabile (`[corpi_idrici.colonne]` di `regole.toml`); senza un archivio lo stato è «non disponibile».

Archivio `corpi_idrici.sqlite` (formato della fase 18, linee WGS84): nome = asta, tipo = natura, attributi
`codice`, `stato_ecologico` (elevato|buono|sufficiente|scarso|cattivo|None), `stato_testo`, `natura` (naturale|
fortemente modificato|artificiale|None), `obiettivo`, `stato_chimico`, `regione`, `fonte`.

    python -m idro corpi-idrici --sorgente CI_fluviali_sintesi.gdb [--regione Emilia-Romagna] [--fonte ci_er_pdg2021]
"""
from __future__ import annotations

import json
import logging
import zipfile
from pathlib import Path

import shapely
from shapely.geometry import Point, shape

from . import DATI, sezione
from .archivi import allarga, cerca, in_metri, leggi_info, scrivi, tutti

log = logging.getLogger(__name__)

ID = "corpi_idrici"
STATI = ("elevato", "buono", "sufficiente", "scarso", "cattivo")
FONTI = {
    "ci_er_pdg2021": {
        "nome": "Corpi idrici fluviali – sintesi, Piano di gestione delle acque 2021 (Regione Emilia-Romagna)",
        "url": "https://mappegis.regione.emilia-romagna.it/moka/ckan/PdG_Acque/PdG_2021/CI_fluviali_sintesi.gdb.zip",
        "licenza": "CC BY 4.0",
        "attribuzione": "Regione Emilia-Romagna, Corpi idrici fluviali PdG 2021 (CC BY 4.0)",
    },
}
COLONNE = {"codice": ["thematicId", "COD_CI", "codice", "euSurfaceWaterBodyCode", "CODICE"],
           "nome": ["Asta_fluviale", "nome", "NOME", "surfaceWaterBodyName"],
           "stato": ["Stato_Potenziale_Ecologico_PdG_2021", "stato_ecologico", "STATO_ECO",
                     "swEcologicalStatusOrPotentialValue"],
           "natura": ["Natura_C_I_", "natura", "NATURA", "naturalAWBHMWB"],
           "obiettivo": ["Obiettivo_Ecologico_PdG_2021", "obiettivo_ecologico"],
           "chimico": ["Stato_Chimico_", "stato_chimico", "swChemicalStatusValue"]}


def parametri(**sovrascritti) -> dict:
    p = {"raggio_m": 300.0, "colonne": {}}
    p.update(sezione("corpi_idrici"))
    p.update({k: v for k, v in sovrascritti.items() if v is not None})
    return p


def stato_normale(v) -> str | None:
    """«Elevato», «Buono », «SUFFICIENTE»… → elevato | buono | sufficiente | scarso | cattivo; None se vuoto o ignoto."""
    t = str(v or "").strip().lower()
    for s in STATI:
        if t.startswith(s):
            return s
    inglese = dict(zip(("high", "good", "moderate", "poor", "bad"), STATI))
    return inglese.get(t)


def natura_normale(v) -> str | None:
    t = str(v or "").strip().lower()
    if not t or t == "nan" or t == "none":
        return None
    if t.startswith("art") or t == "awb":
        return "artificiale"
    if t == "hmwb" or "modific" in t:
        return "fortemente modificato"
    if t.startswith("nat"):
        return "naturale"
    return t


def _campo(props: dict, candidati) -> str | None:
    low = {k.lower(): k for k in props}
    for c in candidati:
        if c in props:
            return c
        if c.lower() in low:
            return low[c.lower()]
    return None


def _testo(v) -> str:
    if v is None or (isinstance(v, float) and v != v):
        return ""
    return str(v).strip()


def leggi_righe(sorgente: Path) -> list[tuple[dict, object]]:
    """[(proprietà, geometria shapely 4326)] da GeoJSON (json) o da FileGDB/SHP/GPKG/zip (pyogrio, solo host)."""
    s = Path(sorgente)
    if s.suffix.lower() in (".geojson", ".json"):
        d = json.loads(s.read_text(encoding="utf-8"))
        return [(f.get("properties") or {}, shape(f["geometry"]) if f.get("geometry") else None) for f in d["features"]]
    import pyogrio  # noqa: PLC0415 - solo sull'host
    percorso = str(s)
    if s.suffix.lower() == ".zip":
        with zipfile.ZipFile(s) as z:
            nomi = z.namelist()
        gdb = next((n.split(".gdb/")[0] + ".gdb" for n in nomi if ".gdb/" in n), None)
        percorso = f"/vsizip/{s}/{gdb}" if gdb else f"/vsizip/{s}"
    df = pyogrio.read_dataframe(percorso)
    if df.crs is not None and df.crs.to_epsg() != 4326:
        df = df.to_crs(4326)
    out = []
    for _, r in df.iterrows():
        g = r.geometry
        out.append(({k: r[k] for k in df.columns if k != "geometry"}, None if g is None else shapely.force_2d(g)))
    return out


def elementi(righe, regione: str, fonte: str, par: dict | None = None):
    par = par or parametri()
    cand = {k: (par.get("colonne") or {}).get(k, v) for k, v in COLONNE.items()}
    for props, g in righe:
        if g is None or g.is_empty:
            continue
        k = {x: _campo(props, c) for x, c in cand.items()}
        if k["codice"] is None:
            raise ValueError(f"colonna del codice non trovata fra {sorted(props)}: aggiungerla in [corpi_idrici.colonne]")
        st = _testo(props.get(k["stato"])) if k["stato"] else ""
        nat = natura_normale(props.get(k["natura"])) if k["natura"] else None
        yield g, _testo(props.get(k["nome"])) if k["nome"] else "", nat or "", {
            "codice": _testo(props.get(k["codice"])), "stato_ecologico": stato_normale(st), "stato_testo": st,
            "natura": nat, "obiettivo": _testo(props.get(k["obiettivo"])) if k["obiettivo"] else "",
            "stato_chimico": _testo(props.get(k["chimico"])) if k["chimico"] else "", "regione": regione, "fonte": fonte}


def costruisci(sorgente: Path, dest: Path | None = None, regione: str = "Emilia-Romagna",
               fonte: str = "ci_er_pdg2021") -> dict:
    """Scrive `corpi_idrici.sqlite` (cartella `dest`, predefinita quella degli archivi)."""
    f = FONTI.get(fonte, {"nome": fonte, "url": "", "licenza": "da verificare", "attribuzione": fonte})
    righe = leggi_righe(Path(sorgente))
    dest = Path(dest or DATI) / f"{ID}.sqlite"
    n = scrivi(dest, {"id": ID, "nome": f["nome"], "fonte": fonte, "url": f["url"], "licenza": f["licenza"],
                      "attribuzione": f["attribuzione"], "regione": regione, "mostrabile": "true",
                      "edizione": "PdG 2021" if fonte == "ci_er_pdg2021" else ""},
               elementi(righe, regione, fonte))
    log.info("scritto %s: %d corpi idrici", dest, n)
    return {"archivio": str(dest), "corpi_idrici": n}


def _archivio(archivio: Path | None) -> Path:
    a = Path(archivio or DATI)
    return a if a.suffix == ".sqlite" else a / f"{ID}.sqlite"


def stato(archivio: Path | None, codice: str | None = None, punto: tuple[float, float] | None = None,
          raggio_m: float | None = None) -> dict | None:
    """Corpo idrico per codice (quello del tratto della rete) o, in mancanza, il più vicino al punto (lon, lat) entro
    `raggio_m`. Risposta: {codice, nome, stato_ecologico, stato_testo, natura, obiettivo, regione, fonte, licenza,
    attribuzione, distanza_m} oppure None (archivio assente o nessun corpo idrico)."""
    p = _archivio(archivio)
    if not p.exists():
        return None
    info = leggi_info(p)
    r = float(raggio_m if raggio_m is not None else parametri()["raggio_m"])
    cand = cerca(p, allarga((punto[0], punto[1], punto[0], punto[1]), r)) if punto is not None else []
    if codice:
        stessi = [x for x in cand if x.get("codice") == codice] or [x for x in tutti(p) if x.get("codice") == codice]
        if stessi:
            return _risposta(stessi[0], info, None if punto is None else _dist(stessi[0], punto))
    if punto is None or not cand:
        return None
    meglio = min(cand, key=lambda x: _dist(x, punto))
    d = _dist(meglio, punto)
    return _risposta(meglio, info, d) if d <= r else None


def _dist(x: dict, punto) -> float:
    return float(in_metri(x["geom"]).distance(in_metri(Point(punto))))


def _risposta(x: dict, info: dict, d: float | None) -> dict:
    return {"codice": x.get("codice"), "nome": x.get("nome") or "", "stato_ecologico": x.get("stato_ecologico"),
            "stato_testo": x.get("stato_testo") or "", "natura": x.get("natura"), "obiettivo": x.get("obiettivo") or "",
            "regione": x.get("regione"), "fonte": info.get("nome") or x.get("fonte"),
            "licenza": info.get("licenza", ""), "attribuzione": info.get("attribuzione", ""),
            "distanza_m": None if d is None else round(d, 1)}


# ------------------------------------------------------------------------------------------------- riga di comando
def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("corpi-idrici", help="corpi_idrici.sqlite con lo stato ecologico (ERA, controllo H4)")
    p.add_argument("--sorgente", required=True, help="CI_fluviali_sintesi.gdb (o .zip, .shp, .gpkg, .geojson)")
    p.add_argument("--regione", default="Emilia-Romagna")
    p.add_argument("--fonte", default="ci_er_pdg2021")
    p.add_argument("--dest", default=None)
    p.set_defaults(funzione=lambda a: costruisci(Path(a.sorgente), a.dest, a.regione, a.fonte))
