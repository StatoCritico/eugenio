"""Raccordo dei codici dei comuni con l'archivio storico di geojson-italy (ISTAT via geojson-italy, CC BY 4.0).

Decisione di Paolo del 29/11/2026 (via del 07/12/2026, quando `temporal/INDEX.csv` è risultato pubblicato): geojson-italy
(https://github.com/guglielmo/geojson-italy) si usa SOLO come tabella di raccordo dei codici dei comuni. Le geometrie
restano quelle di Gramscii (fase 3, `meteo_storico/territorio.lock.json`); da qui non si legge nessuna geometria.

Cosa serve dell'archivio `temporal/` (un file per regione, una riga per comune e intervallo di validità dal 21/10/2001):
  terr_key          primo codice catastale (Belfiore) del comune: la chiave che non cambia mai (Lonato è l'unico che
                    ha cambiato il proprio, E667 → M312 nel 2007; terr_key resta E667)
  com_catasto_code  codice catastale alla data; com_istat_code codice ISTAT alla data (cambia con la provincia: la
                    riforma sarda del 01/01/2026 ha cambiato tutti i 377 codici sardi, province 112–119)
  valid_from/valid_to  intervallo [dal, al), al vuoto = ancora valido; i buchi sono veri (Baranzate 2003–2004)
  version_reason    admin_* = variazione amministrativa vera; source_* = ISTAT ha ridisegnato o ripubblicato
  source_edition    file ISTAT della geometria; «(union of predecessors)» = comune nato da fusione non ancora disegnato

Versione bloccata come per Gramscii: commit del repository e impronte SHA-256 dei file in `geojson_italy.lock.json`
(accanto a questo modulo, così finisce anche nell'immagine del server); i file si scaricano da quel commit
(raw.githubusercontent.com), si verificano e restano in cache, fuori dal repository (~360 MB).

  python -m territorio comuni-raccordo --dest CARTELLA [--cache CARTELLA] [--aggiorna-repository]
      scrive in CARTELLA comuni_versioni.csv (tutte le versioni, senza geometrie), comuni_intervalli.csv (versioni
      consecutive con stessi codici, nome e provincia unite in un intervallo), cambi_codice_comuni.json e INDEX.csv;
      con --aggiorna-repository riscrive anche territorio/cambi_codice_comuni.json (il file piccolo nel repository)
  python -m territorio comuni-raccordo-blocca [--commit SHA] [--cache CARTELLA]
      blocca un'altra versione (predefinito: ultimo commit del ramo main), con le impronte dei file

Nel repository va solo `cambi_codice_comuni.json` (~770 cambi di codice dal 2001, poche decine di kB): ogni volta che lo
stesso comune (stesso terr_key) è passato da un codice ISTAT a un altro. Lo usa la fase 16 per abbinare i comuni sardi
di ISPRA (codici 2026) a quelli delle mappe del sito (codici fino al 2025) con il Belfiore invece che con il nome.
"""
from __future__ import annotations

import csv
import hashlib
import json
import logging
import re
from collections import defaultdict
from pathlib import Path

log = logging.getLogger(__name__)

REPOSITORY = "guglielmo/geojson-italy"
ATTRIBUZIONE = "ISTAT via geojson-italy, CC BY 4.0"
LICENZA = "CC BY 4.0 (limiti amministrativi © ISTAT)"
LOCK = Path(__file__).resolve().parent / "geojson_italy.lock.json"
CAMBI = Path(__file__).resolve().parent / "cambi_codice_comuni.json"
FILE_ARCHIVIO = ["temporal/INDEX.csv"] + [f"temporal/comuni/reg={r:02d}.geojson" for r in range(1, 21)]

# campi delle proprietà che servono al raccordo (le altre, e le geometrie, si scartano)
CAMPI = ["terr_key", "valid_from", "valid_to", "version_reason", "source_edition", "name", "com_istat_code",
         "com_catasto_code", "prov_istat_code", "prov_acr", "reg_istat_code"]
# un intervallo dura finché non cambia uno di questi
IDENTITA = ["com_istat_code", "com_catasto_code", "name", "prov_istat_code", "reg_istat_code"]

_PROPRIETA = re.compile(r'"properties"\s*:\s*(\{[^{}]*\})')


# ---------------------------------------------------------------------------------------------------- versione bloccata
def blocco() -> dict:
    return json.loads(LOCK.read_text(encoding="utf-8"))


def url(percorso: str, commit: str | None = None) -> str:
    return f"https://raw.githubusercontent.com/{REPOSITORY}/{commit or blocco()['commit']}/{percorso}"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _scarica_file(percorso: str, commit: str, dest: Path) -> Path:
    import httpx
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    log.info("Scarico %s (commit %s)", percorso, commit[:12])
    with httpx.stream("GET", url(percorso, commit), follow_redirects=True, timeout=300) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for b in r.iter_bytes(1 << 20):
                f.write(b)
    tmp.replace(dest)
    return dest


def scarica(cache: Path) -> Path:
    """Scarica (se mancano) e verifica con le impronte del blocco i file dell'archivio; restituisce la cartella che
    contiene `temporal/`. Impronta diversa: il file si riscarica una volta, poi errore."""
    b = blocco()
    base = Path(cache) / "geojson-italy" / b["commit"][:12]
    for percorso, attesa in b["file"].items():
        dest = base / percorso
        if dest.exists() and _sha256(dest) == attesa:
            continue
        _scarica_file(percorso, b["commit"], dest)
        if _sha256(dest) != attesa:
            dest.unlink()
            raise RuntimeError(f"Impronta SHA-256 non corrispondente per {percorso}: file alterato o incompleto")
    return base


def ultimo_commit(ramo: str = "main") -> dict:
    import httpx
    r = httpx.get(f"https://api.github.com/repos/{REPOSITORY}/commits/{ramo}", timeout=30,
                  headers={"Accept": "application/vnd.github+json"})
    r.raise_for_status()
    d = r.json()
    return {"commit": d["sha"], "data": d["commit"]["committer"]["date"][:10]}


def blocca(cache: Path, commit: str | None = None, data: str | None = None) -> dict:
    """Adotta un commit (predefinito: l'ultimo di main): scarica i file, ne calcola le impronte e riscrive il blocco.
    `temporal/INDEX.csv` deve esserci: senza, l'archivio non è pubblicato e il blocco non cambia."""
    if not commit:
        u = ultimo_commit()
        commit, data = u["commit"], u["data"]
    base = Path(cache) / "geojson-italy" / commit[:12]
    impronte = {}
    for percorso in FILE_ARCHIVIO:
        dest = base / percorso
        if not dest.exists():
            _scarica_file(percorso, commit, dest)
        impronte[percorso] = _sha256(dest)
    precedente = blocco() if LOCK.exists() else {}
    nuovo = {"repository": REPOSITORY, "commit": commit, "data_commit": data or precedente.get("data_commit"),
             "attribuzione": ATTRIBUZIONE, "licenza": LICENZA,
             "nota": precedente.get("nota", "solo raccordo dei codici; geometrie da Gramscii (fase 3)"),
             "file": impronte}
    LOCK.write_text(json.dumps(nuovo, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return nuovo


# ------------------------------------------------------------------------------------------------------------ lettura
def proprieta(testo: str) -> list[dict]:
    """Proprietà delle feature di un file regionale, senza leggere le geometrie (le proprietà sono piatte: niente
    graffe annidate). Controllo: tante proprietà quante feature, altrimenti il formato è cambiato."""
    out = [json.loads(m.group(1)) for m in _PROPRIETA.finditer(testo)]
    n = len(re.findall(r'"type"\s*:\s*"Feature"', testo))
    if len(out) != n:
        raise ValueError(f"lette {len(out)} proprietà su {n} feature: formato dell'archivio cambiato")
    return out


def leggi_versioni(base: Path) -> list[dict]:
    """Tutte le versioni dei comuni (solo i CAMPI), ordinate per terr_key e data di inizio. Un comune passato da una
    regione all'altra è in due file (ogni versione nel file della regione di allora): le versioni non si ripetono."""
    righe, viste = [], set()
    for f in sorted((Path(base) / "temporal" / "comuni").glob("reg=*.geojson")):
        for p in proprieta(f.read_text(encoding="utf-8")):
            v = {k: p.get(k) for k in CAMPI}
            k = (v["terr_key"], v["valid_from"])
            if k in viste:
                raise ValueError(f"versione ripetuta: {k}")
            viste.add(k)
            righe.append(v)
    righe.sort(key=lambda v: (v["terr_key"], v["valid_from"]))
    return righe


# ----------------------------------------------------------------------------------------------------------- raccordo
def intervalli(versioni: list[dict]) -> list[dict]:
    """Versioni consecutive (al = dal della successiva) con stessi codici, nome, provincia e regione unite in un solo
    intervallo. motivo = version_reason della prima versione; variazioni = gli altri admin_* dentro l'intervallo
    (es. una variazione territoriale che non cambia i codici); edizione = source_edition della prima versione."""
    out: list[dict] = []
    for v in versioni:
        u = out[-1] if out else None
        if (u and u["terr_key"] == v["terr_key"] and u["al"] == v["valid_from"]
                and all(u["_id"][i] == v[k] for i, k in enumerate(IDENTITA))):
            u["al"] = v["valid_to"]
            if v["version_reason"].startswith("admin_"):
                u["variazioni"].append(f"{v['valid_from']} {v['version_reason']}")
            continue
        out.append({"terr_key": v["terr_key"], "belfiore": v["com_catasto_code"], "istat": v["com_istat_code"],
                    "nome": v["name"], "provincia": v["prov_istat_code"], "sigla": v["prov_acr"],
                    "regione": v["reg_istat_code"], "dal": v["valid_from"], "al": v["valid_to"],
                    "motivo": v["version_reason"], "variazioni": [], "edizione": v["source_edition"],
                    "_id": tuple(v[k] for k in IDENTITA)})
    for u in out:
        del u["_id"]
        u["variazioni"] = "; ".join(u["variazioni"])
    return out


def cambi_codice(versioni: list[dict]) -> list[dict]:
    """Ogni passaggio dello stesso comune (terr_key) da un codice ISTAT a un altro, senza buchi in mezzo:
    {terr_key, belfiore (alla data del cambio), nome, vecchio, nuovo, prov_vecchia, prov_nuova, vecchio_dal, dal,
    nuovo_al, motivo}. vecchio vale in [vecchio_dal, dal), nuovo in [dal, nuovo_al) (nuovo_al None = ancora valido)."""
    periodi: list[dict] = []                       # tratti continui con lo stesso codice ISTAT
    for v in versioni:
        u = periodi[-1] if periodi else None
        if u and u["terr_key"] == v["terr_key"] and u["al"] == v["valid_from"] and u["istat"] == v["com_istat_code"]:
            u["al"] = v["valid_to"]
            continue
        periodi.append({"terr_key": v["terr_key"], "istat": v["com_istat_code"], "dal": v["valid_from"],
                        "al": v["valid_to"], "prima": v})
    out = []
    for a, b in zip(periodi, periodi[1:]):
        if a["terr_key"] != b["terr_key"] or a["al"] != b["dal"] or a["istat"] == b["istat"]:
            continue
        p = b["prima"]
        out.append({"terr_key": p["terr_key"], "belfiore": p["com_catasto_code"], "nome": p["name"],
                    "vecchio": a["istat"], "nuovo": b["istat"], "prov_vecchia": a["prima"]["prov_istat_code"],
                    "prov_nuova": p["prov_istat_code"], "vecchio_dal": a["dal"], "dal": b["dal"], "nuovo_al": b["al"],
                    "motivo": p["version_reason"]})
    out.sort(key=lambda c: (c["dal"], c["nuovo"]))
    return out


def documento_cambi(cambi: list[dict], b: dict | None = None) -> dict:
    b = b or blocco()
    campi = ["terr_key", "belfiore", "nome", "vecchio", "nuovo", "prov_vecchia", "prov_nuova", "vecchio_dal", "dal",
             "nuovo_al", "motivo"]
    return {"fonte": ATTRIBUZIONE, "licenza": LICENZA, "repository": b["repository"], "commit": b["commit"],
            "data_commit": b.get("data_commit"),
            "nota": "cambi del codice ISTAT dello stesso comune (terr_key = primo codice catastale); "
                    "il codice vecchio vale in [vecchio_dal, dal), il nuovo in [dal, nuovo_al)",
            "campi": campi, "righe": [[c[k] for k in campi] for c in cambi]}


def _csv(f: Path, righe: list[dict]) -> None:
    with open(f, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(righe[0]), delimiter=";")
        w.writeheader()
        w.writerows(righe)


def costruisci(base: Path, dest: Path, aggiorna_repository: bool = False) -> dict:
    """Dalla cartella scaricata (`scarica`) scrive in `dest` i file del raccordo; restituisce i conteggi."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    b = blocco()
    v = leggi_versioni(base)
    it = intervalli(v)
    cc = cambi_codice(v)
    _csv(dest / "comuni_versioni.csv", v)
    _csv(dest / "comuni_intervalli.csv", it)
    doc = documento_cambi(cc, b)
    testo = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).replace('],[', '],\n[') + "\n"
    (dest / "cambi_codice_comuni.json").write_text(testo, encoding="utf-8")
    indice = Path(base) / "temporal" / "INDEX.csv"
    if indice.exists():
        (dest / "INDEX.csv").write_bytes(indice.read_bytes())
    (dest / "fonte.json").write_text(json.dumps({k: b.get(k) for k in ("repository", "commit", "data_commit",
                                                                     "attribuzione", "licenza")},
                                                indent=1, ensure_ascii=False), encoding="utf-8")
    if aggiorna_repository:
        CAMBI.write_text(testo, encoding="utf-8")
    return {"versioni": len(v), "comuni": len({x["terr_key"] for x in v}), "intervalli": len(it), "cambi": len(cc),
            "correnti": sum(1 for x in it if x["al"] is None)}


# ----------------------------------------------------------------------------------------------------------- consulta
class Raccordo:
    """Consultazione di cambi_codice_comuni.json: codice ISTAT → terr_key e codici dello stesso comune nel tempo.
    Contiene solo i comuni che hanno cambiato codice almeno una volta (gli altri hanno sempre lo stesso codice)."""

    def __init__(self, percorso: Path | None = None, documento: dict | None = None):
        d = documento or json.loads(Path(percorso or CAMBI).read_text(encoding="utf-8"))
        self.fonte = d.get("fonte")
        self.righe = [dict(zip(d["campi"], r)) for r in d["righe"]]
        self.periodi: dict[str, list[tuple]] = defaultdict(list)    # codice → [(dal, al, terr_key)]
        for c in self.righe:
            self.periodi[c["vecchio"]].append((c["vecchio_dal"], c["dal"], c["terr_key"]))
            self.periodi[c["nuovo"]].append((c["dal"], c["nuovo_al"], c["terr_key"]))

    def chiave(self, codice: str) -> str | None:
        """terr_key del comune che ha avuto questo codice (None se il codice non è mai cambiato o è ambiguo)."""
        k = {t for _, _, t in self.periodi.get(codice, [])}
        return k.pop() if len(k) == 1 else None

    def codici(self, terr_key: str) -> list[str]:
        """Codici ISTAT del comune, dal più vecchio."""
        out: list[str] = []
        for c in sorted((c for c in self.righe if c["terr_key"] == terr_key), key=lambda c: c["dal"]):
            for x in (c["vecchio"], c["nuovo"]):
                if x not in out:
                    out.append(x)
        return out

    def codice_al(self, codice: str, data: str) -> str | None:
        """Codice dello stesso comune alla data (AAAA-MM-GG). None se il comune non è nella tabella."""
        k = self.chiave(codice)
        if not k:
            return None
        for x in self.codici(k):
            for dal, al, t in self.periodi[x]:
                if t == k and dal <= data and (al is None or data < al):
                    return x
        return None
