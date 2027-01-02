"""Norme regionali nuove (02/01/2027): lavoro «normativa» del worker. Lettura delle fonti in fase21-archivio-normativo/normativa."""
from __future__ import annotations

import datetime as dt
import json
import logging
from zoneinfo import ZoneInfo

from . import avvisi, config as C

log = logging.getLogger(__name__)


def _stato() -> dict:
    p = C.NORMATIVA_DATI / "stato.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def aggiorna(client=None) -> dict:
    import httpx
    from normativa import sorveglia as S
    arch = json.loads((C.SITO_DATI / "normativa/archivio.json").read_text(encoding="utf-8"))
    stato, oggi = _stato(), dt.datetime.now(ZoneInfo("Europe/Rome")).date()
    with client or httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": S.AGENTE}) as c:
        esito = S.giro(arch, stato, oggi, c)
    if not esito["lette"]:            # rete giù: resta in linea l'elenco di prima, con la sua data
        raise RuntimeError("nessuna fonte letta")
    S.scrivi(C.NORMATIVA_DATI / "stato.json", stato)
    S.scrivi(C.NORMATIVA_SITO / "indice.json", S.indice(stato, esito))
    if esito["nuove"]:
        righe = [f"{v['e']}\n  {v['o']}\n  {v['u']}\n  fonte: {v['fonte']}\n  per toglierlo: docker compose exec worker "
                 f"python -m servizio.worker normativa-nascondi {v['k']}" for v in esito["nuove"]]
        avvisi.invia(f"archivio normativo: {len(righe)} atti nuovi pubblicati",
                     "Atti trovati e pubblicati in " + C.SITO_URL + "/normativa.html, segnati «non ancora controllato». La copertura "
                     "sulla mappa non è cambiata: se serve, va aggiornata nell'archivio.\n\n" + "\n\n".join(righe)
                     + f"\n\nFonti lette: {esito['lette']} su {esito['fonti']}.")
    return {"fonti": esito["fonti"], "lette": esito["lette"], "nuove": [v["k"] for v in esito["nuove"]], "errori": esito["errori"]}


def nascondi(chiave: str) -> dict:
    """Toglie una voce dalla pagina e non la ripropone più."""
    from normativa import sorveglia as S
    stato = _stato()
    if chiave not in stato.get("voci", {}):
        raise SystemExit(f"Nessuna voce {chiave}")
    del stato["voci"][chiave]
    stato.setdefault("nascoste", []).append(chiave)
    p = C.NORMATIVA_SITO / "indice.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["voci"] = [v for v in d["voci"] if v["k"] != chiave]
    S.scrivi(C.NORMATIVA_DATI / "stato.json", stato)
    S.scrivi(p, d)
    return {"nascosta": chiave}
