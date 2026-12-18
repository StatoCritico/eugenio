"""Fase 18 – Valutazione vincoli per fotovoltaico a terra (30/11/2026, contratto in `../CONTRATTO.md`).

Pacchetto comune ai cinque agenti: ognuno scrive i suoi moduli di gruppo (`strati_ambiente`, `idonee`, `cumulo`, …) e
aggiunge i suoi strati al registro (`registro.toml`, una tabella `[[strato]]` per strato). Qui (agente E):
  * `registro()` legge il registro e lo controlla (campi obbligatori, gruppi ed effetti ammessi, id unici);
  * `modulo(nome)` carica un modulo del pacchetto per nome **solo se c'è** (None se manca: gli altri agenti lo aggiungono
    nei loro rami, l'analisi va avanti senza);
  * `archivio.py` scrive e legge gli archivi `<id>.sqlite` (§ 2 del contratto) e valuta in modo generico uno strato;
  * `analisi.py` fa l'analisi complessiva (§ 5): superficie utilizzabile, potenza installabile, giudizio sintetico.

Gli archivi si costruiscono sull'host (`python -m fv_vincoli scarica|costruisci`); l'api li legge con sqlite3 + shapely +
pyproj (niente GDAL, niente geopandas nell'api).
"""
from __future__ import annotations

import importlib
import importlib.util
import logging
import os
import tomllib
from pathlib import Path

log = logging.getLogger(__name__)

VERSIONE = "2026.11.30"
QUI = Path(__file__).resolve().parent
REGISTRO = QUI / "registro.toml"
# cartella degli archivi: sul server /srv/energia/dati/fv_vincoli (nel container /dati/fv_vincoli)
DATI = Path(os.environ.get("FV_VINCOLI_DATI") or (Path(os.environ.get("DATI", "/srv/energia/dati")) / "fv_vincoli"))
TEMPORANEI = Path(os.environ.get("FV_VINCOLI_TMP", "/srv/lavoro/fv_vincoli_tmp"))

GRUPPI = ("ambiente", "paesaggio", "beni_culturali", "rischi", "suolo", "idonee", "cumulo", "rete", "sole")
NOMI_GRUPPI = {"ambiente": "Ambiente", "paesaggio": "Paesaggio", "beni_culturali": "Beni culturali",
               "rischi": "Rischi naturali", "suolo": "Suolo e uso agricolo", "idonee": "Aree idonee",
               "cumulo": "Impianti esistenti e cumulo", "rete": "Rete elettrica", "sole": "Sole e producibilità"}
EFFETTI = ("esclude", "condiziona", "segnala", "idonea", "informa")
# D17 (decisione di Paolo, 02/12/2026): origine dell'effetto e ordine di gravità degli effetti che tolgono o condizionano
ORIGINI = ("legge", "decisione")
GRAVITA = {"segnala": 1, "condiziona": 2, "esclude": 3}
OBBLIGATORI = ("id", "nome", "gruppo", "effetto", "fonte", "licenza", "modulo")


def legge(strato: dict | None) -> dict:
    """Minimo di legge di uno strato (D17): {"origine": «legge» | «decisione», "effetto": effetto minimo imposto dalla
    legge nella lettura «norma» ("" se nessuno), "norma": riferimento}. Con origine «legge» il minimo è l'effetto della
    lettura «norma» (o `effetto_legge` se dichiarato); con «decisione» solo `effetto_legge`, se c'è. Senza il campo
    (strati sintetici delle prove) l'origine è «decisione»: nessun lucchetto."""
    s = strato or {}
    o = s.get("origine_effetto") or "decisione"
    eff = s.get("effetto_legge") or (s.get("effetto") if o == "legge" else "")
    if eff not in GRAVITA:
        eff = ""
    return {"origine": o, "effetto": eff, "norma": s.get("norma_effetto") or s.get("norma") or ""}


def registro(percorso: Path | None = None) -> list[dict]:
    """Strati del registro, con i valori predefiniti (fascia 0, vicino 0, mostrabile false, copertura nazionale,
    effetto_prudente = effetto se manca: lettura «prudente» del criterio dell'analista, decisione V1 aperta).
    ValueError se uno strato è scritto male: meglio fermarsi che valutare un vincolo a metà."""
    p = Path(percorso or REGISTRO)
    d = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    out, visti = [], set()
    for s in d.get("strato", []):
        manca = [k for k in OBBLIGATORI if not s.get(k)]
        if manca:
            raise ValueError(f"{p.name}: strato {s.get('id', '?')} senza {', '.join(manca)}")
        if s["gruppo"] not in GRUPPI:
            raise ValueError(f"{p.name}: gruppo «{s['gruppo']}» non ammesso per {s['id']} ({', '.join(GRUPPI)})")
        if s["effetto"] not in EFFETTI:
            raise ValueError(f"{p.name}: effetto «{s['effetto']}» non ammesso per {s['id']} ({', '.join(EFFETTI)})")
        if s.get("effetto_prudente") and s["effetto_prudente"] not in EFFETTI:
            raise ValueError(f"{p.name}: effetto_prudente «{s['effetto_prudente']}» non ammesso per {s['id']} ({', '.join(EFFETTI)})")
        if s.get("origine_effetto") and s["origine_effetto"] not in ORIGINI:
            raise ValueError(f"{p.name}: origine_effetto «{s['origine_effetto']}» non ammessa per {s['id']} ({', '.join(ORIGINI)})")
        if s.get("effetto_legge") and (s["effetto_legge"] not in GRAVITA or s["effetto"] in GRAVITA
                                       and GRAVITA[s["effetto_legge"]] > GRAVITA[s["effetto"]]):
            raise ValueError(f"{p.name}: effetto_legge «{s['effetto_legge']}» di {s['id']} non ammesso o più severo dell'effetto")
        fpt = s.get("fasce_per_tipo")          # 18/12/2026: fascia per tipo di elemento (archivio.valuta_strato)
        if fpt is not None and (not isinstance(fpt, dict) or not all(
                isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 for v in fpt.values())):
            raise ValueError(f"{p.name}: fasce_per_tipo di {s['id']} deve essere una tabella tipo = metri (≥ 0)")
        if s.get("archivi") is not None and (not isinstance(s["archivi"], list) or not s["archivi"]):
            raise ValueError(f"{p.name}: archivi di {s['id']} deve essere un elenco di id di archivi")
        for k in ("solo_tipi", "senza_tipi"):
            if s.get(k) is not None and not (isinstance(s[k], list) and all(isinstance(x, str) for x in s[k])):
                raise ValueError(f"{p.name}: {k} di {s['id']} deve essere un elenco di tipi")
        if s["id"] in visti:
            raise ValueError(f"{p.name}: strato {s['id']} ripetuto")
        visti.add(s["id"])
        out.append({"fascia_m": 0.0, "vicino_m": 0.0, "mostrabile": False, "copertura": "nazionale", "norma": "",
                    "url": "", "attribuzione": "", "note": "", **s,
                    "effetto_prudente": s.get("effetto_prudente") or s["effetto"],
                    "fascia_m": float(s.get("fascia_m", 0) or 0), "vicino_m": float(s.get("vicino_m", 0) or 0)})
    return out


def modulo(nome: str):
    """Il modulo `fv_vincoli.<nome>` se esiste, altrimenti None (senza errore: lo scrive un altro agente). Un modulo che
    esiste ma non si importa (errore nel codice) fa scrivere l'errore nel registro e vale come assente."""
    # nomi con il punto per i sottopacchetti (tappa 3: «regioni.puglia»), ogni parte alfanumerica
    if not nome or not all(x.replace("_", "").isalnum() for x in nome.split(".")):
        return None
    pieno = f"{__name__}.{nome}"
    if importlib.util.find_spec(pieno) is None:
        return None
    try:
        return importlib.import_module(pieno)
    except Exception:   # noqa: BLE001
        log.exception("fv_vincoli: modulo %s non importabile", pieno)
        return None


def moduli(strati: list[dict] | None = None) -> list[str]:
    """Nomi dei moduli citati nel registro, nell'ordine in cui compaiono, senza doppioni."""
    return list(dict.fromkeys(s["modulo"] for s in (strati if strati is not None else registro())))


def file_archivio(sid: str, dati: Path | None = None) -> Path:
    return Path(dati or DATI) / f"{sid}.sqlite"


def archivi_strato(s: dict) -> list[str]:
    """(18/12/2026) Archivi che uno strato legge: i suoi `archivi` (strati senza archivio proprio, es. le fasce del
    Codice della strada dagli archivi IGM) oppure il suo `<id>.sqlite`."""
    return [str(x) for x in (s.get("archivi") or [s["id"]])]
