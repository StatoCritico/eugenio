#!/usr/bin/env python3
"""Copia parametri_chp.json in fase5-sito/sito/dati/chp/ per la pagina «Calcolo CHP in autoconsumo»: stessi valori, con atto,
articolo, indirizzo e stato, senza le note di lavoro.   python3 pubblica_parametri.py [--controlla]"""
import json
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
USCITA = QUI.parent / "fase5-sito" / "sito" / "dati" / "chp" / "parametri_chp.json"
CAMPI = ("chiave", "parametro", "valore", "unita", "atto", "articolo", "url", "stato", "verificato_il")


def pubblico() -> str:
    d = json.loads((QUI / "parametri_chp.json").read_text(encoding="utf-8"))
    m = d["meta"]
    meta = {"titolo": m["titolo"], "versione": m["versione"], "avviso": m["avviso"], "mappa_tensioni_dm": m["mappa_tensioni_dm"], "nota_mappa": m["nota_mappa"]}
    return json.dumps({"meta": meta, "parametri": [{k: p[k] for k in CAMPI if p.get(k) is not None} for p in d["parametri"]]}, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    t = pubblico()
    if "--controlla" in sys.argv:
        sys.exit(0 if USCITA.exists() and USCITA.read_text(encoding="utf-8") == t else 1)
    USCITA.write_text(t, encoding="utf-8")
