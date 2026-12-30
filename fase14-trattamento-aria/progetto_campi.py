"""Catalogo unico degli ingressi di «Progetto UTA»: progetto_campi.csv -> fase5-sito/sito/progetto_campi.js, che la pagina e
progetto_uta.js leggono (il gemello Python e il futuro foglio Excel leggono direttamente il CSV).

Uso:  python progetto_campi.py              riscrive il file del sito
      python progetto_campi.py --controlla  esce con 1 se il file non è aggiornato
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
USCITA = QUI.parent / "fase5-sito" / "sito" / "progetto_campi.js"


def _n(s: str):
    return float(s) if s.strip() else None


def campi() -> list[dict]:
    out = []
    with open(QUI / "progetto_campi.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            num = r["tipo"] == "numero"
            v = _n(r["partenza"]) if num else (r["partenza"] or None)
            out.append({"nome": r["nome"], "gruppo": r["gruppo"], "etichetta": r["etichetta"], "unita": r["unita"], "tipo": r["tipo"],
                        "partenza": int(v) if num and v is not None and v == int(v) else v, "min": _n(r["minimo"]), "max": _n(r["massimo"]),
                        "scelte": [s.split("=", 1) for s in r["scelte"].split("|")] if r["scelte"] else None,
                        "decimali": int(r["decimali"]) if r["decimali"] else None, "quando": r["quando"] or None,
                        "perche": r["perche"] or None, "spiegazione": r["spiegazione"]})
    return out


def testo() -> str:
    righe = ",\n".join("    " + json.dumps(c, ensure_ascii=False) for c in campi())
    return ('"use strict";\n// Ingressi di «Progetto UTA»: file generato da fase14-trattamento-aria/progetto_campi.py, non modificare a mano.\n'
            "(function (radice) {\n  const CAMPI = [\n" + righe + "\n  ];\n  radice.EUGENIO_PROGETTO_CAMPI = CAMPI;\n"
            '  if (typeof module !== "undefined" && module.exports) module.exports = CAMPI;\n'
            '})(typeof self !== "undefined" ? self : globalThis);\n')


if __name__ == "__main__":
    if "--controlla" in sys.argv:
        sys.exit(0 if USCITA.exists() and USCITA.read_text(encoding="utf-8") == testo() else 1)
    USCITA.write_text(testo(), encoding="utf-8")
