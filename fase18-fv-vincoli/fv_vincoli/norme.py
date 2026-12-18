"""Registro normativo FER (decisione di Paolo del 18/12/2026, opzione A).

Legge `norme.toml`: un elemento per atto (leggi regionali, decreti nazionali) con i soli estremi (numero, data,
pubblicazione, entrata in vigore, titolo ufficiale), il link ufficiale, la data della verifica (o «da confermare»), lo
stato (in vigore / impugnata / in attesa del BUR / progetto di legge / abrogata), la prossima scadenza con la sua fonte e
i collegamenti alle regole di `regole_idonee.toml` e alla voce dell'Allegato 1. Nessuna interpretazione: le sintesi
stanno in `allegati.toml`.

Funzioni:
- `atti()` – tutti gli atti; `atto(id)`;
- `per_regione(regione)` – {"regione", "atti", "nazionali", "senza_atto", "verificato"} per la pagina e l'Allegato 1;
- `per_regola(id_regola)` – atti che una regola cita;
- `scadenze()` – elenco ordinato per data delle scadenze note (per DA_FARE.md e per la pagina);
- `estremi(atto)` – riga breve «L.R. 24/11/2026 n. 26 (BURP n. 94 del 26/11/2026)».

Solo libreria standard: lo usa anche l'api.
"""
from __future__ import annotations

import datetime as _dt
import re
import tomllib
from pathlib import Path

QUI = Path(__file__).resolve().parent
FILE = QUI / "norme.toml"
STATI = ("in vigore", "impugnata", "in attesa del BUR", "progetto di legge", "abrogata")
SIGLE = {"legge regionale": "L.R.", "legge provinciale": "L.P.", "regolamento regionale": "R.R.",
         "decreto legislativo": "D.Lgs.", "decreto-legge": "D.L.", "legge": "L.", "decreto ministeriale": "D.M.",
         "delibera della Giunta": "D.G.R.", "proposta di legge": "PdL", "disegno di legge": "DDL"}

_cache: dict[tuple, dict] = {}


def dati(percorso: Path | None = None) -> dict:
    """Contenuto di `norme.toml` (letto una volta per versione del file)."""
    p = Path(percorso or FILE)
    chiave = (str(p), p.stat().st_mtime_ns)
    if chiave not in _cache:
        _cache[chiave] = tomllib.loads(p.read_text(encoding="utf-8"))
    return _cache[chiave]


def _norm(x) -> str:
    return re.sub(r"[^a-z]", "", str(x or "").lower())


def _nome_regione(regione: str) -> str:
    try:
        from .allegati import nome_regione
        return nome_regione(regione)
    except Exception:   # noqa: BLE001
        return regione or ""


def data_iso(testo: str) -> str:
    """«25/01/2027» → «2027-01-25»; "" se la data non c'è o non è leggibile."""
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", str(testo or ""))
    if not m:
        return ""
    try:
        return _dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    except ValueError:
        return ""


def estremi(a: dict) -> str:
    """Estremi brevi di un atto: «L.R. 24/11/2026 n. 26 (BURP n. 94 del 26/11/2026)»."""
    sigla = SIGLE.get(a.get("tipo", ""), a.get("tipo", ""))
    parti = [sigla]
    if a.get("ambito") not in ("nazionale", "", None) and a.get("tipo") in ("legge regionale", "regolamento regionale",
                                                                            "proposta di legge", "disegno di legge"):
        parti.append(a["ambito"])
    if a.get("data"):
        parti.append(a["data"])
    if a.get("numero"):
        parti.append(f"n. {a['numero']}")
    t = " ".join(p for p in parti if p)
    return t + (f" ({a['pubblicazione']})" if a.get("pubblicazione") else "")


def _arricchisci(a: dict) -> dict:
    x = dict(a)
    sc = dict(a.get("scadenza") or {})
    sc["data_iso"] = data_iso(sc.get("data", ""))
    x["scadenza"] = sc
    x["estremi"] = estremi(a)
    x["da_confermare"] = str(a.get("verificato") or "").strip().lower() in ("", "da confermare")
    x["altre_scadenze"] = [{**s, "data_iso": data_iso(s.get("data", ""))} for s in a.get("altre_scadenze") or []]
    return x


def atti(percorso: Path | None = None) -> list[dict]:
    return [_arricchisci(a) for a in dati(percorso).get("atto") or []]


def atto(aid: str, percorso: Path | None = None) -> dict | None:
    return next((a for a in atti(percorso) if a["id"] == aid), None)


RANGO = {"in vigore": 0, "impugnata": 0, "in attesa del BUR": 1, "progetto di legge": 2, "abrogata": 3}


def ordina(lista: list[dict]) -> list[dict]:
    """Prima gli atti in vigore o impugnati, poi quelli in attesa del BUR, i progetti, gli abrogati; i più recenti prima."""
    piu_recenti = sorted(lista, key=lambda a: data_iso(a.get("data", "")) or "0000", reverse=True)
    return sorted(piu_recenti, key=lambda a: RANGO.get(a.get("stato"), 9))


def per_regione(regione: str, percorso: Path | None = None) -> dict:
    """Atti della regione del terreno e atti nazionali, con le regioni «senza atto»."""
    d = dati(percorso)
    reg = _nome_regione(regione)
    k = _norm(reg)
    tutti = atti(percorso)
    propri = ordina([a for a in tutti if k and _norm(a.get("ambito")) == k])
    naz = [a for a in tutti if a.get("ambito") == "nazionale"]
    senza = next((s for s in d.get("senza_atto") or [] if k and _norm(s.get("regione")) == k), None)
    return {"regione": reg or "", "atti": propri, "nazionali": naz, "senza_atto": dict(senza) if senza else None,
            "verificato": d.get("data_verifica", ""), "versione": d.get("versione", ""),
            "stati": list(STATI)}


def corrisponde_regola(rid: str, modello: str) -> bool:
    return rid.startswith(modello[:-1]) if modello.endswith("*") else rid == modello


def per_regola(rid: str, percorso: Path | None = None) -> list[dict]:
    return [a for a in atti(percorso) if any(corrisponde_regola(rid, m) for m in a.get("regole") or [])]


def scadenze(percorso: Path | None = None, dal: str = "") -> list[dict]:
    """Scadenze note, ordinate per data (prima quelle con data, poi le altre): una riga per scadenza con l'atto, la
    regione, che cosa scade e la fonte. `dal` (aaaa-mm-gg) toglie quelle con data anteriore."""
    out = []
    for a in atti(percorso):
        for s in [a["scadenza"]] + a["altre_scadenze"]:
            if not (s.get("cosa") or s.get("data")):
                continue
            if dal and s.get("data_iso") and s["data_iso"] < dal:
                continue
            out.append({"data": s.get("data", ""), "data_iso": s.get("data_iso", ""), "cosa": s.get("cosa", ""),
                        "fonte": s.get("fonte", ""), "atto": a["id"], "estremi": a["estremi"],
                        "ambito": a.get("ambito", ""), "stato": a.get("stato", "")})
    out.sort(key=lambda x: (x["data_iso"] == "", x["data_iso"], x["ambito"]))
    return out


def per_allegato(regione: str, percorso: Path | None = None) -> dict:
    """Righe brevi per l'Allegato 1 (atti della regione e nazionali), solo estremi, stato, scadenza e link."""
    r = per_regione(regione, percorso)

    def riga(a):
        return {"id": a["id"], "estremi": a["estremi"], "oggetto": a.get("oggetto", ""), "stato": a.get("stato", ""),
                "entrata_in_vigore": a.get("entrata_in_vigore", ""), "url": a.get("url", ""),
                "url_copia": a.get("url_copia", ""), "verificato": a.get("verificato", ""),
                "scadenza": {k: a["scadenza"].get(k, "") for k in ("data", "cosa", "fonte")},
                "altre_scadenze": [{k: s.get(k, "") for k in ("data", "cosa", "fonte")} for s in a["altre_scadenze"]],
                "nota": a.get("nota", ""), "regole": list(a.get("regole") or [])}
    return {"regione": r["regione"], "atti": [riga(a) for a in r["atti"]], "nazionali": [riga(a) for a in r["nazionali"]],
            "senza_atto": r["senza_atto"], "verificato": r["verificato"]}
