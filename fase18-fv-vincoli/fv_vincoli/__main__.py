"""Comandi della fase 18 (parte dell'agente A: strati ambiente, paesaggio e beni culturali).

python -m fv_vincoli scarica    --gruppo ambiente|paesaggio|beni_culturali [--bbox lon0 lat0 lon1 lat1] [--strati id …]
python -m fv_vincoli costruisci --gruppo ambiente|paesaggio|beni_culturali [--bbox …] [--strati id …] [--pulisci]

Gli stessi comandi ci sono in `python -m fv_vincoli.strati_ambiente …`. Quando si unisce il ramo dell'agente E, vale il
suo `__main__.py` (che chiama `strati_ambiente.scarica(dest)` / `costruisci(dest)` e `strati_paesaggio.scarica(dest)` /
`costruisci(dest)`, già pronti): questo file si può lasciare cadere senza perdere nulla.

I grezzi vanno in FV_VINCOLI_TMP (predefinita /srv/lavoro/fv_vincoli_tmp), gli archivi in FV_VINCOLI_DATI o
DATI/fv_vincoli (predefinita /srv/energia/dati/fv_vincoli).
"""
from __future__ import annotations

import sys

from .strati_ambiente import main

if __name__ == "__main__":
    sys.exit(main())
