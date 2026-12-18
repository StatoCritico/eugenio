"""Riga di comando della fase 19 (sull'host, venv della fase 19): `python -m idro <comando> …`.

Ogni modulo che ha comandi espone `aggiungi_comandi(sub)` e si aggancia da solo se è nella lista MODULI e si può
importare (così ogni agente aggiunge i suoi comandi senza toccare gli altri). Comandi dell'agente B:

  python -m idro rete --hydrobasins hybas_eu_lev08_v1c.shp [--regione emilia-romagna] [--dtm FILE|URL]
                      [--confine FILE | --riquadro O,S,E,N] [--reticolo idrografia.shp] [--corpi-idrici CI.gdb]
                      [--correggi-tracciato] [--dest DIR] [--lavoro DIR] [--risoluzione 5|10] [--limite N] [--solo ID]
      costruisce (o riprende) rete_<regione>.sqlite, un bacino HydroBASINS alla volta
  python -m idro salti --archivio rete_emilia-romagna.sqlite --riquadro O,S,E,N [--q-specifica 0.02] [--sbarramenti F]
      salti di tipo A e B nel riquadro (portata di prova proporzionale all'area)
  python -m idro profilo --archivio rete_emilia-romagna.sqlite --da NODO --a NODO [--dtm-fine FILE|URL|pst]
      profilo fra due nodi, anche con un DTM migliore

Comandi dell'agente C (portate): `python -m idro efas costruisci|stato …`, `python -m idro riveratlas costruisci …`
(stessi argomenti di `python -m idro.efas` e `python -m idro.riveratlas`). Comandi degli agenti D ed E: vedi il README
(`impianti`, `impianti-osm`, `corpi-idrici`, `amber`, `canali-osm`, `scouting`, `approfondisci`).

Il risultato di ogni comando esce in JSON sull'uscita standard; l'avanzamento nel registro (stderr).
"""
from __future__ import annotations

import argparse
import importlib
import json
import logging
import sys

MODULI = ("rete", "salti", "efas", "riveratlas", "portate", "deflusso", "energia", "impianti", "corpi_idrici", "amber",
          "canali", "scouting", "approfondisci")


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(prog="python -m idro", description="Fase 19 – opportunità idroelettriche")
    sub = ap.add_subparsers(dest="comando", required=True)
    for nome in MODULI:
        try:
            m = importlib.import_module(f"idro.{nome}")
        except ImportError as e:
            if getattr(e, "name", "") == f"idro.{nome}":
                continue
            logging.warning("modulo %s non importato: %s", nome, e)
            continue
        f = getattr(m, "aggiungi_comandi", None)
        if callable(f):
            f(sub)
    a = ap.parse_args(argv)
    r = a.funzione(a)
    if r is not None:
        json.dump(r, sys.stdout, ensure_ascii=False, indent=1, default=str)
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
