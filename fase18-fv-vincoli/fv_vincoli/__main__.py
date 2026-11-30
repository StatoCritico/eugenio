"""Comandi della fase 18 (parte dell'agente A: strati ambiente, paesaggio e beni culturali).

python -m fv_vincoli scarica    --gruppo ambiente|paesaggio|beni_culturali [--bbox lon0 lat0 lon1 lat1] [--strati id …]
python -m fv_vincoli costruisci --gruppo ambiente|paesaggio|beni_culturali [--bbox …] [--strati id …] [--pulisci]

I grezzi vanno in FV_VINCOLI_TMP (predefinita /srv/lavoro/fv_vincoli_tmp), gli archivi in DATI/fv_vincoli
(predefinita /srv/energia/dati/fv_vincoli). Se l'agente E scrive un __main__ con altri comandi, i due si uniscono:
questi due sottocomandi chiamano solo strati_ambiente.comando_scarica / comando_costruisci.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import strati_ambiente as A

GRUPPI = ("ambiente", "paesaggio", "beni_culturali")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fv_vincoli", description="Vincoli per FV a terra (fase 18)")
    s = p.add_subparsers(dest="comando", required=True)
    for nome, aiuto in (("scarica", "scarica i grezzi dai servizi pubblici"), ("costruisci", "costruisce gli archivi <id>.sqlite")):
        c = s.add_parser(nome, help=aiuto)
        c.add_argument("--gruppo", choices=GRUPPI, required=True, action="append",
                       help="si può ripetere: --gruppo ambiente --gruppo paesaggio")
        c.add_argument("--bbox", type=float, nargs=4, metavar=("LON0", "LAT0", "LON1", "LAT1"), default=None,
                       help="solo un riquadro (prove); senza, tutta Italia")
        c.add_argument("--strati", nargs="*", default=None, help="solo questi id del registro")
        c.add_argument("--lavoro", type=Path, default=A.LAVORO, help=f"grezzi (predefinita {A.LAVORO})")
        if nome == "costruisci":
            c.add_argument("--dest", type=Path, default=A.CARTELLA, help=f"archivi (predefinita {A.CARTELLA})")
            c.add_argument("--pulisci", action="store_true", help="cancella i grezzi degli strati costruiti")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    bbox = tuple(a.bbox) if a.bbox else None
    out = {}
    for g in a.gruppo:
        if a.comando == "scarica":
            out[g] = A.comando_scarica(g, bbox, a.lavoro, a.strati)
        else:
            out[g] = A.comando_costruisci(g, bbox, a.lavoro, a.dest, a.strati, a.pulisci)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
