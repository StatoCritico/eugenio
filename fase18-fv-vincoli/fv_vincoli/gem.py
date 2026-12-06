"""Impianti da fonti rinnovabili di Global Energy Monitor (GEM): eolico, fotovoltaico, idroelettrico, bioenergia,
geotermia (fase 18, dati ricevuti da GEM il 06/12/2026; piano in `documenti/REBASE_GRID_VALUTAZIONE_2026-12-02.md`).

Fonte: i tracker di https://globalenergymonitor.org (Global Wind Power Tracker, Global Solar Power Tracker, Global
Hydropower Tracker, Global Bioenergy Power Tracker, Geothermal Power Tracker), file Excel scaricati da GEM dopo un modulo
(non c'è uno scaricamento automatico). Licenza **CC BY 4.0**, tranne le righe del solare con «TZ ID» nella colonna
«Other IDs (unit/phase)», che vengono in tutto o in parte dal Solar Asset Mapper di TransitionZero e sono **CC BY-NC 4.0**.

Due archivi (formato § 2 del contratto, punti WGS84):
  * `gem_impianti.sqlite` tutte le righe italiane dei cinque tracker tranne quelle con «TZ ID» (CC BY 4.0, mostrabile);
  * `gem_fv_tz.sqlite`    le righe del solare con «TZ ID» (CC BY-NC 4.0), in un archivio separato come TZ-SAM (decisione
    del 30/11/2026). Oggi sono solo impianti FV in esercizio, che il cumulo conta già con OpenStreetMap e TZ-SAM: l'archivio
    resta sul server ma **non entra nei numeri**.

Posizioni (campo «Location accuracy» di GEM): «esatta», «approssimata» e, da EuGEnio, «segnaposto»: una posizione
approssimata su cui GEM mette più progetti diversi dello stesso tracker (centro del comune, della provincia o del paese).
Le posizioni segnaposto **si scartano** da distanze, conteggi e mappa (piano del 02/12/2026); restano nell'archivio con il
loro attributo.

Cosa entra nell'analisi (`intorno`, `valuta`, `progetti_fv`):
  * **eolico**: parchi in esercizio e in progetto (annunciati, in pre-costruzione, in costruzione), a terra e in mare,
    per fascia di distanza dal bordo del terreno (contesto paesaggistico e impatti cumulativi tra fonti diverse);
  * **idroelettrico, bioenergia, geotermia**: impianti in esercizio per fascia (contesto);
  * **fotovoltaico in progetto da 20 MW in su** (soglia di GEM per i progetti): seconda fonte della «concorrenza sulla
    rete» accanto a Econnextion e alle procedure di VIA (`concorrenza.py`), per stato del progetto. Il FV in esercizio di
    GEM **non** si usa: OpenStreetMap e TZ-SAM lo misurano meglio (poligoni invece di punti);
  * impianti annullati e dismessi: nell'archivio, fuori dai numeri; sospesi e fermi: nella riga «altri» dei numeri.

Riga di comando (sull'host, venv della fase 18; serve `openpyxl`):

    python -m fv_vincoli.gem costruisci --sorgente /srv/lavoro/fv_vincoli_tmp/gem/gem-data.zip [--dati DIR]
    python -m fv_vincoli costruisci --modulo gem          (cerca zip o xlsx in $FV_VINCOLI_TMP/gem/)
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import logging
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict
from fnmatch import fnmatch
from pathlib import Path

import shapely

from .archivio import NOTA_MANCA, bbox_allargato, cerca, in_metri, leggi_info, scrivi_archivio

log = logging.getLogger(__name__)

ID = "gem_impianti"            # CC BY 4.0
ID_TZ = "gem_fv_tz"            # righe del solare con «TZ ID»: CC BY-NC 4.0, archivio separato, fuori dai numeri
URL = "https://globalenergymonitor.org/projects/global-integrated-power-tracker/"
LICENZA = "CC BY 4.0"
LICENZA_TZ = "CC BY-NC 4.0"
PAESE = "Italy"
SOGLIA_FV_MW = 20.0            # GEM censisce i progetti FV (non ancora in esercizio) da 20 MW in su
VICINO_M = 3000.0              # esito «vicino» dello strato (come il cumulo FV)
MAX_VICINI = 15
MAX_MAPPA = 3000
MODIFICHE = ("dati modificati da EuGEnio: solo le righe dell'Italia; stati tradotti in italiano; posizioni «segnaposto» "
             "(più progetti diversi sulla stessa posizione approssimata) segnate e scartate da distanze e conteggi; "
             "comune ISTAT aggiunto dalla posizione; righe con «TZ ID» separate")
NOTA_TZ = ("righe del Global Solar Power Tracker con «TZ ID»: dati in tutto o in parte del Solar Asset Mapper di "
           "TransitionZero (CC BY-NC 4.0, solo uso non commerciale); impianti FV in esercizio, non usati nei numeri "
           "(il cumulo li conta con OpenStreetMap e TZ-SAM)")

# fonte → file, fogli e nome del tracker; i nomi dei file cambiano a ogni edizione, quindi si cercano per modello
TRACKER = {
    "eolico": {"modelli": ("*wind*power*tracker*.xlsx",), "fogli": ("Data", "Below Threshold"),
               "nome": "Global Wind Power Tracker"},
    "fv": {"modelli": ("*solar*power*tracker*.xlsx",), "fogli": ("Utility-Scale (1 MW+)",),
           "nome": "Global Solar Power Tracker"},
    "idro": {"modelli": ("*hydropower*tracker*.xlsx",), "fogli": ("Data", "Below Threshold"),
             "nome": "Global Hydropower Tracker"},
    "bio": {"modelli": ("*bioenergy*power*tracker*.xlsx", "*gbpt*.xlsx"), "fogli": ("Data",),
            "nome": "Global Bioenergy Power Tracker"},
    "geo": {"modelli": ("*geothermal*tracker*.xlsx",), "fogli": ("Data",), "nome": "Global Geothermal Power Tracker"},
}
FONTI = tuple(TRACKER)
NOMI_FONTI = {"eolico": "eolico", "fv": "fotovoltaico", "idro": "idroelettrico", "bio": "bioenergia",
              "geo": "geotermia"}
STATI = {"operating": "esercizio", "construction": "costruzione", "pre-construction": "pre_costruzione",
         "announced": "annunciato", "shelved": "sospeso", "mothballed": "fermo", "cancelled": "annullato",
         "retired": "dismesso"}
NOMI_STATI = {"esercizio": "in esercizio", "costruzione": "in costruzione",
              "pre_costruzione": "in pre-costruzione (autorizzazioni, connessione o finanziamento avviati)",
              "annunciato": "annunciato", "sospeso": "sospeso", "fermo": "fermo", "annullato": "annullato",
              "dismesso": "dismesso", "sconosciuto": "stato non noto"}
IN_PROGETTO = ("annunciato", "pre_costruzione", "costruzione")
ALTRI = ("sospeso", "fermo", "sconosciuto")
FUORI = ("annullato", "dismesso")
PRECISIONI = {"exact": "esatta", "approximate": "approssimata"}
METODO = ("impianti di Global Energy Monitor (punti): distanza minima dal bordo del terreno; posizioni «segnaposto» "
          "(più progetti diversi sulla stessa posizione approssimata) scartate; impianti annullati e dismessi esclusi; "
          "fotovoltaico di GEM solo per i progetti da 20 MW in su (quello in esercizio è nel cumulo da OpenStreetMap e "
          "TZ-SAM); potenze dichiarate da GEM (MW), non stimate")


# --------------------------------------------------------------------------------------------- lettura dei tracker
def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def _colonna(intestazioni: list[str], *nomi: str) -> int | None:
    """Indice della prima colonna che si chiama come uno dei nomi (senza maiuscole e punteggiatura)."""
    n = [_norm(x) for x in intestazioni]
    for nome in nomi:
        k = _norm(nome)
        if k in n:
            return n.index(k)
    return None


def _num(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        x = float(str(v).replace(",", "."))
    except ValueError:
        return None
    return x if x == x else None          # NaN


def _anno(v) -> int | None:
    x = _num(v)
    return int(x) if x and 1880 <= x <= 2100 else None


def _testo(v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)                                     # «Unit Name» 1.0 → «1»
    s = "" if v is None else str(v).strip()
    return "" if s.lower() in ("nan", "none", "unknown", "not found", "-") else s


def stato(v) -> str:
    """Stato di GEM → stato di EuGEnio (anche «shelved - inferred 2 y», «cancelled - inferred 4 y»)."""
    s = _testo(v).lower()
    for k, x in STATI.items():
        if s == k or s.startswith(k + " "):
            return x
    return "sconosciuto"


def file_tracker(sorgente: Path) -> dict[str, tuple[str, object]]:
    """{fonte: (nome del file, file aperto in memoria o percorso)} dei tracker trovati in uno zip o in una cartella."""
    sorgente = Path(sorgente)
    candidati: list[tuple[str, object]] = []
    if sorgente.is_file() and zipfile.is_zipfile(sorgente):
        with zipfile.ZipFile(sorgente) as z:
            for n in z.namelist():
                if n.lower().endswith(".xlsx") and not Path(n).name.startswith("~$"):
                    candidati.append((Path(n).name, io.BytesIO(z.read(n))))
    elif sorgente.is_file():
        candidati.append((sorgente.name, sorgente))
    elif sorgente.is_dir():
        candidati += [(p.name, p) for p in sorted(sorgente.rglob("*.xlsx")) if not p.name.startswith("~$")]
        for p in sorted(sorgente.rglob("*.zip")):
            candidati += list(file_tracker(p).values())
    out: dict[str, tuple[str, object]] = {}
    for nome, f in candidati:
        for fonte, t in TRACKER.items():
            if fonte not in out and any(fnmatch(nome.lower(), m) for m in t["modelli"]):
                out[fonte] = (nome, f)
    return out


def _edizione(wb, nome_file: str, nome: str) -> str:
    """Edizione dal foglio «About» (prima riga, es. «Global Wind Power Tracker - February 2026»), o dal nome del file."""
    if "About" in wb.sheetnames:
        for riga in wb["About"].iter_rows(max_row=5, values_only=True):
            for v in riga:
                t = _testo(v)
                m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|"
                              r"December)(?:\s+\d{1,2},)?\s+(\d{4})", t)
                if m:
                    return f"{m.group(1)} {m.group(2)}"        # «September 23, 2026» → «September 2026»
    m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)[-_ ]?(\d{4})",
                  nome_file, re.I)
    return f"{m.group(1).capitalize()} {m.group(2)}" if m else (re.search(r"v\d+", nome_file) or [""])[0]


def leggi_tracker(fonte: str, nome_file: str, f, paese: str = PAESE) -> tuple[list[dict], str]:
    """Righe di un paese da un tracker GEM, già normalizzate; restituisce anche l'edizione."""
    from openpyxl import load_workbook
    wb = load_workbook(f, read_only=True, data_only=True)
    try:
        edizione = _edizione(wb, nome_file, TRACKER[fonte]["nome"])
        out = []
        for foglio in TRACKER[fonte]["fogli"]:
            if foglio not in wb.sheetnames:
                continue
            righe = wb[foglio].iter_rows(values_only=True)
            intest = [str(x or "") for x in next(righe, [])]
            c = {k: _colonna(intest, *n) for k, n in {
                "paese": ("Country/Area", "Country/Area 1", "Country"), "paese2": ("Country/Area 2",),
                "mw": ("Capacity (MW)", "Unit Capacity (MW)"), "mw1": ("Country/Area 1 Capacity (MW)",),
                "mw2": ("Country/Area 2 Capacity (MW)",), "nome": ("Project Name",), "fase": ("Phase Name", "Unit Name"),
                "stato": ("Status",), "anno": ("Start year", "Start Year"), "lat": ("Latitude",), "lon": ("Longitude",),
                "precisione": ("Location accuracy", "Location Accuracy"),
                "tecnologia": ("Installation Type", "Technology Type", "Technology", "Fuel"),
                "comune": ("City", "City 1"), "provincia": ("Major area (prefecture, district)", "Major Area 1",
                                                            "Major Area (prefecture, district)"),
                "regione": ("State/Province", "State/Province 1"),
                "operatore": ("Operator", "Operator(s)"), "proprietario": ("Owner", "Owner(s)"),
                "id": ("GEM phase ID", "GEM unit ID", "GEM unit/phase ID"), "id_luogo": ("GEM location ID",),
                "altri_id": ("Other IDs (unit/phase)",), "wiki": ("Wiki URL",),
                "ricerca": ("Date Last Researched", "Date last researched")}.items()}
            if c["paese"] is None or c["lat"] is None or c["lon"] is None:
                log.warning("GEM %s, foglio %s: colonne di paese o coordinate non trovate", fonte, foglio)
                continue

            def v(r, k):
                i = c[k]
                return r[i] if i is not None and i < len(r) else None

            for r in righe:
                p1, p2 = _testo(v(r, "paese")), _testo(v(r, "paese2"))
                if paese not in (p1, p2):
                    continue
                lat, lon = _num(v(r, "lat")), _num(v(r, "lon"))
                if lat is None or lon is None:
                    continue
                mw = _num(v(r, "mw"))
                if p2 == paese and p1 != paese and _num(v(r, "mw2")) is not None:     # idroelettrico binazionale
                    mw = _num(v(r, "mw2"))
                elif p2 and p1 == paese and _num(v(r, "mw1")) is not None:
                    mw = _num(v(r, "mw1"))
                tecn = _testo(v(r, "tecnologia"))
                out.append({
                    "fonte": fonte, "nome": _testo(v(r, "nome")), "fase": _testo(v(r, "fase")), "mw": mw,
                    "stato": stato(v(r, "stato")), "stato_gem": _testo(v(r, "stato")), "anno": _anno(v(r, "anno")),
                    "lat": lat, "lon": lon, "precisione": PRECISIONI.get(_testo(v(r, "precisione")).lower(), "approssimata"),
                    "tecnologia": tecn, "offshore": fonte == "eolico" and tecn.lower().startswith("offshore"),
                    "comune_gem": _testo(v(r, "comune")), "provincia_gem": _testo(v(r, "provincia")),
                    "regione_gem": _testo(v(r, "regione")), "operatore": _testo(v(r, "operatore")),
                    "proprietario": _testo(v(r, "proprietario")), "gem_id": _testo(v(r, "id")),
                    "gem_luogo": _testo(v(r, "id_luogo")), "wiki": _testo(v(r, "wiki")),
                    "ricerca": _testo(v(r, "ricerca"))[:10], "tz": bool(re.search(r"\bTZ\s*:", _testo(v(r, "altri_id")))),
                    "foglio": foglio, "tracker": TRACKER[fonte]["nome"], "edizione": edizione})
        return out, edizione
    finally:
        wb.close()


def segna_segnaposto(righe: list[dict]) -> int:
    """Posizione «segnaposto»: approssimata e condivisa, nello stesso tracker, da progetti con nomi diversi (le fasi
    dello stesso progetto sulla stessa posizione non contano). Restituisce quante righe ha segnato."""
    gruppi: dict[tuple, set] = defaultdict(set)
    for r in righe:
        if r["precisione"] == "approssimata":
            gruppi[(r["fonte"], round(r["lat"], 4), round(r["lon"], 4))].add(_norm(r["nome"]))
    n = 0
    for r in righe:
        if r["precisione"] == "approssimata" and len(gruppi[(r["fonte"], round(r["lat"], 4), round(r["lon"], 4))]) > 1:
            r["precisione"] = "segnaposto"
            n += 1
    return n


def _attributi(r: dict) -> dict:
    a = {k: r[k] for k in ("fonte", "nome", "mw", "stato", "stato_gem", "anno", "precisione", "tecnologia", "offshore",
                           "comune_gem", "provincia_gem", "regione_gem", "operatore", "proprietario", "gem_id",
                           "gem_luogo", "wiki", "ricerca", "tracker", "edizione") if r.get(k) not in (None, "")}
    a["progetto"] = a.pop("nome", "")
    a["offshore"] = bool(r.get("offshore"))
    if r.get("fase"):
        a["fase"] = r["fase"]
    for k in ("istat", "comune", "prov", "regione"):
        if r.get(k):
            a[k] = r[k]
    return a


def _nome(r: dict) -> str:
    n = r["nome"] or NOMI_FONTI[r["fonte"]].capitalize()
    return f"{n} – {r['fase']}" if r.get("fase") and _norm(r["fase"]) not in _norm(n) else n


def costruisci_da(sorgente: Path, dati: Path, mappa: Path | None = None) -> dict:
    """Legge i tracker da `sorgente` (zip o cartella) e scrive `gem_impianti.sqlite` e `gem_fv_tz.sqlite` in `dati`."""
    trovati = file_tracker(sorgente)
    if not trovati:
        raise FileNotFoundError(f"nessun tracker GEM in {sorgente} (servono i file .xlsx o lo zip di GEM)")
    righe, edizioni = [], {}
    for fonte in FONTI:
        if fonte not in trovati:
            log.warning("GEM: tracker «%s» non trovato in %s", TRACKER[fonte]["nome"], sorgente)
            continue
        nome_file, f = trovati[fonte]
        r, ed = leggi_tracker(fonte, nome_file, f)
        log.info("GEM %s (%s, %s): %d righe italiane", fonte, nome_file, ed, len(r))
        righe += r
        edizioni[fonte] = {"tracker": TRACKER[fonte]["nome"], "edizione": ed, "file": nome_file, "righe": len(r)}
    n_seg = segna_segnaposto(righe)
    # comune ISTAT dalla posizione (non per le posizioni segnaposto): per la concorrenza per comune
    try:
        from .impianti_fv import MAPPA, Comuni, comuni_mappa
        trova = Comuni(comuni_mappa(mappa or MAPPA)).trova
    except Exception as e:   # noqa: BLE001 - senza i comuni l'archivio resta usabile (solo distanze)
        log.warning("GEM: comuni ISTAT non letti (%s): niente comune nelle righe", e)
        trova = None
    if trova:
        for r in righe:
            if r["precisione"] != "segnaposto":
                c = trova(r["lon"], r["lat"])
                if c:
                    r.update({"istat": c["istat"], "comune": c["nome"], "prov": c["prov"], "regione": c["regione_nome"]})
    ed_testo = "; ".join(f"{e['tracker']}, {e['edizione']}" for e in edizioni.values())
    oggi = dt.date.today().isoformat()
    base = {"fonte": "Global Energy Monitor (GEM)", "url": URL, "copertura": "nazionale", "edizione": ed_testo,
            "tracker": json.dumps(edizioni, ensure_ascii=False), "modifiche": MODIFICHE, "metodo": METODO,
            "data_dati": oggi}
    cc = [r for r in righe if not r["tz"]]
    tz = [r for r in righe if r["tz"]]
    conta = {f: dict(Counter(r["stato"] for r in cc if r["fonte"] == f)) for f in FONTI}
    info = {**base, "id": ID, "nome": "Impianti da fonti rinnovabili – Global Energy Monitor", "licenza": LICENZA,
            "attribuzione": "Global Energy Monitor, " + ed_testo + " (CC BY 4.0); " + MODIFICHE, "mostrabile": "true",
            "n_segnaposto": sum(1 for r in cc if r["precisione"] == "segnaposto"), "conteggi": json.dumps(conta)}
    scrivi_archivio(Path(dati) / f"{ID}.sqlite", info,
                    ((shapely.Point(r["lon"], r["lat"]), _nome(r), r["fonte"], _attributi(r)) for r in cc))
    info_tz = {**base, "id": ID_TZ, "nome": "Impianti FV di Global Energy Monitor con dati TZ-SAM (TZ ID)",
               "licenza": LICENZA_TZ, "attribuzione": ("Global Energy Monitor, Global Solar Power Tracker, "
                                                        f"{edizioni.get('fv', {}).get('edizione', '')}; righe con dati "
                                                        "TransitionZero Solar Asset Mapper (CC BY-NC 4.0, uso non commerciale); "
                                                        + MODIFICHE),
               "mostrabile": "true", "nota": NOTA_TZ}
    scrivi_archivio(Path(dati) / f"{ID_TZ}.sqlite", info_tz,
                    ((shapely.Point(r["lon"], r["lat"]), _nome(r), r["fonte"], _attributi(r)) for r in tz))
    return {"archivi": {ID: len(cc), ID_TZ: len(tz)}, "segnaposto": n_seg, "tracker": edizioni,
            "per_fonte": {f: {"righe": sum(1 for r in cc if r["fonte"] == f),
                              "mw_esercizio": round(sum(r["mw"] or 0 for r in cc if r["fonte"] == f and r["stato"] == "esercizio"), 1),
                              "segnaposto": sum(1 for r in cc if r["fonte"] == f and r["precisione"] == "segnaposto"),
                              "senza_comune": sum(1 for r in cc if r["fonte"] == f and not r.get("istat"))}
                          for f in FONTI},
            "dati": str(dati)}


def costruisci(dest: Path) -> dict:
    """Per `python -m fv_vincoli costruisci --modulo gem --dest DIR`: tracker in $FV_VINCOLI_TMP/gem/ (zip o xlsx; GEM
    non ha uno scaricamento automatico: il file si chiede con il modulo del sito e si copia lì a mano)."""
    from . import TEMPORANEI
    sorgente = Path(os.environ.get("FV_GEM_SORGENTE") or (TEMPORANEI / "gem"))
    return costruisci_da(sorgente, Path(dest))


def scarica(dest: Path) -> dict:
    return {"gem": "nessuno scaricamento automatico: chiedere i file a GEM con il modulo del sito e copiarli in "
                   f"{Path(os.environ.get('FV_VINCOLI_TMP', '/srv/lavoro/fv_vincoli_tmp')) / 'gem'}"}


# --------------------------------------------------------------------------------------------- analisi
def _cartella(dati) -> Path | None:
    if not dati:
        return None
    d = Path(dati)
    for p in (d / f"{ID}.sqlite", d / "fv_vincoli" / f"{ID}.sqlite"):
        if p.exists():
            return p
    return None


def _fasce(fasce_km) -> list[float]:
    from .intorno import fasce_valide
    return fasce_valide(fasce_km)


def impianti_vicini(terreno, ctx: dict, r_m: float) -> tuple[list[dict], dict]:
    """Impianti dell'archivio CC BY entro r_m dal bordo del terreno, con distanza (m): tutti, anche segnaposto, annullati
    e dismessi (li filtra chi li usa). ([], {}) se l'archivio manca."""
    p = _cartella((ctx or {}).get("dati"))
    if p is None:
        return [], {}
    info = leggi_info(p)
    t = in_metri(terreno)
    elementi = cerca(p, bbox_allargato(terreno, r_m + 100))
    if not elementi:
        return [], info
    punti = in_metri([g for g, *_ in elementi])
    d = shapely.distance(punti, t)
    out = []
    for (g, nome, tipo, a), dist in zip(elementi, d):
        if dist <= r_m:
            out.append({**a, "nome": nome, "fonte": a.get("fonte") or tipo, "distanza_m": round(float(dist), 0),
                        "lon": round(g.x, 5), "lat": round(g.y, 5)})
    out.sort(key=lambda x: (x["distanza_m"], -(x.get("mw") or 0)))
    return out, info


def usabile(x: dict) -> bool:
    """Nei numeri e in mappa: posizione non segnaposto, non annullato né dismesso, FV solo in progetto da 20 MW in su."""
    if x.get("precisione") == "segnaposto" or x.get("stato") in FUORI:
        return False
    if x.get("fonte") == "fv":
        return x.get("stato") in IN_PROGETTO and float(x.get("mw") or 0) >= SOGLIA_FV_MW
    return True


def _chiave(x: dict) -> str:
    """Un progetto GEM può avere più fasi o unità (righe): si contano i progetti, si sommano i MW di tutte le righe."""
    return f"{x.get('fonte')}|{x.get('gem_luogo') or x.get('progetto') or x.get('nome')}"


def _nmw(lista: list[dict]) -> dict:
    return {"n": len({_chiave(x) for x in lista}), "mw": round(sum(float(x.get("mw") or 0) for x in lista), 1)}


def per_progetto(lista: list[dict]) -> list[dict]:
    """Righe unite per progetto (già in ordine di distanza): la distanza della fase più vicina, i MW di tutte le fasi
    con lo stesso stato; fasi con stati diversi restano righe distinte."""
    out: dict[tuple, dict] = {}
    for x in lista:
        k = (_chiave(x), x.get("stato"))
        if k in out:
            out[k]["mw"] = round(float(out[k].get("mw") or 0) + float(x.get("mw") or 0), 1)
            out[k]["fasi"] += 1
        else:
            out[k] = {**x, "nome": x.get("progetto") or x["nome"], "fasi": 1}
    return list(out.values())


def intorno(terreno, ctx: dict, fasce_km=None) -> dict:
    """Altri impianti da fonti rinnovabili (GEM) per fascia di distanza dal bordo del terreno (solo numeri e un elenco dei
    più vicini, nessuna geometria)."""
    fasce = _fasce(fasce_km if fasce_km is not None else (ctx or {}).get("fasce_km"))
    out = {"disponibile": False, "fasce_km": fasce, "fasce": [], "vicini": [], "segnaposto_esclusi": 0, "fonti": [],
           "licenza": LICENZA, "metodo": METODO, "nota": "", "soglia_fv_mw": SOGLIA_FV_MW}
    tutti, info = impianti_vicini(terreno, ctx, fasce[-1] * 1000.0)
    if not info:
        out["nota"] = NOTA_MANCA
        return out
    out["disponibile"] = True
    out["segnaposto_esclusi"] = sum(1 for x in tutti if x.get("precisione") == "segnaposto")
    validi = [x for x in tutti if usabile(x)]
    for f in fasce:
        d = [x for x in validi if x["distanza_m"] <= f * 1000]
        eol = [x for x in d if x["fonte"] == "eolico"]
        riga = {"km": f,
                "eolico": {"esercizio": _nmw([x for x in eol if x["stato"] == "esercizio"]),
                           "in_progetto": _nmw([x for x in eol if x["stato"] in IN_PROGETTO]),
                           "in_progetto_mare": _nmw([x for x in eol if x["stato"] in IN_PROGETTO and x.get("offshore")]),
                           "altri": _nmw([x for x in eol if x["stato"] in ALTRI])},
                "fv_in_progetto": {**_nmw([x for x in d if x["fonte"] == "fv"]),
                                   "per_stato": [{"stato": s, "nome": NOMI_STATI[s],
                                                  **_nmw([x for x in d if x["fonte"] == "fv" and x["stato"] == s])}
                                                 for s in IN_PROGETTO]}}
        for fonte in ("idro", "bio", "geo"):
            riga[fonte] = {"esercizio": _nmw([x for x in d if x["fonte"] == fonte and x["stato"] == "esercizio"]),
                           "in_progetto": _nmw([x for x in d if x["fonte"] == fonte and x["stato"] in IN_PROGETTO])}
        out["fasce"].append(riga)
    out["vicini"] = [{"nome": x["nome"], "fonte": x["fonte"], "fonte_nome": NOMI_FONTI.get(x["fonte"], x["fonte"]),
                      "mw": x.get("mw"), "stato": x.get("stato"), "stato_nome": NOMI_STATI.get(x.get("stato"), ""),
                      "anno": x.get("anno"), "distanza_m": x["distanza_m"], "precisione": x.get("precisione"),
                      "offshore": bool(x.get("offshore")), "comune": x.get("comune") or x.get("comune_gem") or "",
                      "fasi": x["fasi"]}
                     for x in per_progetto(validi)[:MAX_VICINI]]
    out["piu_vicino_m"] = validi[0]["distanza_m"] if validi else None
    out["fonti"] = [{"testo": info.get("attribuzione") or "Global Energy Monitor (CC BY 4.0)", "licenza": LICENZA,
                     "url": URL, "edizione": info.get("edizione", "")}]
    if out["segnaposto_esclusi"]:
        out["nota"] = (f"{out['segnaposto_esclusi']} impianti con posizione «segnaposto» (più progetti sullo stesso punto "
                       "approssimato) non contati")
    return out


def progetti_fv(terreno, ctx: dict, r_m: float) -> tuple[list[dict], dict]:
    """Progetti FV (non ancora in esercizio) da 20 MW in su entro r_m, per la concorrenza sulla rete."""
    tutti, info = impianti_vicini(terreno, ctx, r_m)
    return [x for x in tutti if x["fonte"] == "fv" and usabile(x)], info


def riassunto(g: dict) -> str:
    """Una riga per l'esito dello strato, la pagina e la relazione: fascia più ampia."""
    if not g or not g.get("disponibile") or not g.get("fasce"):
        return (g or {}).get("nota") or NOTA_MANCA
    f = g["fasce"][-1]
    km = f"{f['km']:g}".replace(".", ",")
    e = f["eolico"]
    pezzi = []
    if e["esercizio"]["n"] or e["in_progetto"]["n"]:
        pezzi.append(f"eolico: {_n(e['esercizio']['n'], 'parco', 'parchi')} in esercizio ({_mw(e['esercizio']['mw'])})"
                     + (f", {e['in_progetto']['n']} in progetto ({_mw(e['in_progetto']['mw'])})" if e["in_progetto"]["n"] else ""))
    for fonte in ("idro", "bio", "geo"):
        if f[fonte]["esercizio"]["n"]:
            pezzi.append(f"{NOMI_FONTI[fonte]}: {_n(f[fonte]['esercizio']['n'], 'impianto', 'impianti')} in esercizio "
                         f"({_mw(f[fonte]['esercizio']['mw'])})")
    if f["fv_in_progetto"]["n"]:
        pezzi.append(f"fotovoltaico in progetto da 20 MW in su: {_n(f['fv_in_progetto']['n'], 'progetto', 'progetti')} "
                     f"({_mw(f['fv_in_progetto']['mw'])})")
    if not pezzi:
        return f"Nessun altro impianto da fonti rinnovabili di GEM entro {km} km"
    return f"Entro {km} km " + "; ".join(pezzi)


def _n(n: int, uno: str, molti: str) -> str:
    return f"{n} {uno if n == 1 else molti}"


def _mw(x) -> str:
    s = f"{float(x or 0):,.1f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return (s[:-2] if s.endswith(",0") else s) + " MW"


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esito § 4 dello strato «gem_impianti» (gruppo «cumulo», effetto «informa»); il calcolo resta in ctx["_gem"]."""
    from . import registro
    try:
        s = next((x for x in registro() if x["id"] == ID), {})
    except Exception:   # noqa: BLE001
        s = {}
    g = intorno(terreno, ctx)
    if isinstance(ctx, dict):
        ctx["_gem"] = g
    base = {"strato": ID, "nome": s.get("nome", "Altri impianti da fonti rinnovabili (Global Energy Monitor)"),
            "gruppo": s.get("gruppo", "cumulo"), "effetto": "informa", "norma": s.get("norma", ""),
            "fonte": s.get("fonte", "Global Energy Monitor"), "licenza": LICENZA, "area_m2": 0, "quota": 0}
    if not g["disponibile"]:
        return [{**base, "esito": "non_disponibile", "distanza_m": None, "elementi": [], "anno": "", "nota": g["nota"]}]
    v = g["vicini"]
    dmin = v[0]["distanza_m"] if v else None
    esito = "interferenza" if dmin == 0 else ("vicino" if dmin is not None and dmin <= float(s.get("vicino_m") or VICINO_M)
                                              else "nessuna")
    nota = riassunto(g) + (f"; {g['nota']}" if g.get("nota") else "")
    anno = ""
    m = re.search(r"(20\d\d)", (g["fonti"][0].get("edizione") if g["fonti"] else "") or "")
    if m:
        anno = m.group(1)
    return [{**base, "esito": esito, "distanza_m": dmin, "anno": anno, "nota": nota,
             "elementi": [{"nome": x["nome"], "tipo": f"{x['fonte_nome']}, {x['stato_nome']}"
                           + (f", {_mw(x['mw'])}" if x.get("mw") else ""), "distanza_m": x["distanza_m"], "area_m2": 0}
                          for x in v[:10]]}]


def strato_mappa(terreno, ctx: dict, fasce_km=None, massimo: int = MAX_MAPPA) -> dict:
    """GeoJSON (punti) degli impianti usati nei numeri, dentro la fascia più ampia, per lo strato accendibile della mappa."""
    fasce = _fasce(fasce_km if fasce_km is not None else (ctx or {}).get("fasce_km"))
    tutti, info = impianti_vicini(terreno, ctx, fasce[-1] * 1000.0)
    validi = [x for x in tutti if usabile(x)]
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [x["lon"], x["lat"]]},
              "properties": {"nome": x["nome"], "fonte": x["fonte"], "fonte_nome": NOMI_FONTI.get(x["fonte"], x["fonte"]),
                             "mw": x.get("mw"), "stato": x.get("stato"), "stato_nome": NOMI_STATI.get(x.get("stato"), ""),
                             "in_progetto": x.get("stato") in IN_PROGETTO, "anno": x.get("anno"),
                             "distanza_m": x["distanza_m"], "precisione": x.get("precisione"),
                             "offshore": bool(x.get("offshore"))}} for x in validi[:massimo]]
    return {"type": "FeatureCollection", "features": feats, "troppi": len(validi) > massimo, "disponibile": bool(info),
            "fonte": "Global Energy Monitor", "licenza": LICENZA,
            "attribuzione": info.get("attribuzione") or "Global Energy Monitor (CC BY 4.0)",
            "edizione": info.get("edizione", ""), "modifiche": info.get("modifiche", MODIFICHE), "fasce_km": fasce}


# --------------------------------------------------------------------------------------------- riga di comando
def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m fv_vincoli.gem", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("costruisci", help="archivi gem_impianti (CC BY 4.0) e gem_fv_tz (CC BY-NC 4.0)")
    c.add_argument("--sorgente", type=Path, required=True, help="zip di GEM o cartella con i file .xlsx dei tracker")
    c.add_argument("--dati", type=Path, default=Path(os.environ.get("FV_VINCOLI_DATI", "/srv/energia/dati/fv_vincoli")))
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    r = costruisci_da(a.sorgente, a.dati)
    json.dump(r, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
