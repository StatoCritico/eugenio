"""Riga di comando della fase 18 (sull'host, venv della fase 18).

  python -m fv_vincoli info [--dati DIR]                    strati del registro, moduli presenti e archivi pronti
  python -m fv_vincoli scarica --gruppo ambiente [--dest DIR]   chiama scarica(dest) dei moduli del gruppo (o --modulo X)
  python -m fv_vincoli costruisci [--gruppo X] [--dest DIR]     chiama costruisci(dest) dei moduli (tutti se senza gruppo)
  python -m fv_vincoli analizza --particella H294:_:73:140 [--particella …] --potenza 900 [--cer] [--agrivoltaico]
                                [--geojson terreno.geojson] [--dati DIR] [--wfs --centro LON,LAT]
      analisi completa da riga di comando (JSON). La particella si legge da un GeoJSON (--geojson) o, con --wfs, dal
      WFS catastale dell'Agenzia delle Entrate (CC BY 4.0) con la stessa ricerca dell'api (fogli del comune, poi particelle
      del foglio): «belfiore:sezione:foglio:particella», sezione «_» se non c'è.

I moduli si agganciano per nome dal registro (campo `modulo`): si chiamano solo se esistono, senza importare quelli che
mancano (li scrivono gli altri agenti nei loro rami).
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import DATI, REGISTRO, file_archivio, modulo, moduli, registro


def _moduli_scelti(strati: list[dict], gruppo: str | None, nome: str | None) -> list[str]:
    if nome:
        return [nome]
    return moduli([s for s in strati if not gruppo or s["gruppo"] == gruppo])


def _esegui(funzione: str, strati: list[dict], gruppo: str | None, nome: str | None, dest: Path) -> dict:
    esito = {}
    for n in _moduli_scelti(strati, gruppo, nome):
        m = modulo(n)
        f = getattr(m, funzione, None) if m else None
        if not callable(f):
            esito[n] = "modulo assente" if m is None else f"{funzione}() non presente"
            continue
        logging.info("%s.%s(%s)", n, funzione, dest)
        esito[n] = f(dest)
    return esito


def _info(strati: list[dict], dati: Path) -> dict:
    out = []
    for s in strati:
        f = file_archivio(s["id"], dati)
        out.append({"id": s["id"], "gruppo": s["gruppo"], "effetto": s["effetto"], "modulo": s["modulo"],
                    "modulo_presente": modulo(s["modulo"]) is not None, "archivio": f.exists(),
                    "mb": round(f.stat().st_size / 1e6, 2) if f.exists() else None})
    return {"registro": str(REGISTRO), "dati": str(dati), "strati": out,
            "moduli": {n: modulo(n) is not None for n in moduli(strati)}}


def _terreno(a) -> object:
    from shapely.geometry import shape
    from shapely.ops import unary_union
    pezzi = []
    if a.geojson:
        d = json.loads(Path(a.geojson).read_text(encoding="utf-8"))
        feats = d.get("features") or [d if d.get("type") == "Feature" else {"geometry": d}]
        pezzi += [shape(f["geometry"]) for f in feats]
    for p in a.particella or []:
        if not a.wfs:
            raise SystemExit("per leggere una particella dai dati catastali serve --wfs (o un --geojson)")
        from .particelle import particella_da_wfs
        b, sez, fog, par = (p.split(":") + ["", "", ""])[:4]
        centro = tuple(float(x) for x in a.centro.split(",")) if a.centro else None
        pezzi.append(particella_da_wfs(b, "" if sez == "_" else sez, fog, par, centro)["geometria"])
    if not pezzi:
        raise SystemExit("indica il terreno: --particella … --wfs oppure --geojson")
    return unary_union(pezzi)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fv_vincoli", description="Valutazione vincoli per fotovoltaico a terra (fase 18)")
    p.add_argument("--registro", type=Path, default=None, help="registro degli strati (predefinito quello del pacchetto)")
    s = p.add_subparsers(dest="comando", required=True)
    i = s.add_parser("info", help="strati, moduli e archivi")
    i.add_argument("--dati", type=Path, default=DATI)
    for nome in ("scarica", "costruisci"):
        x = s.add_parser(nome, help=f"chiama {nome}(dest) dei moduli")
        x.add_argument("--gruppo", default=None, help="solo i moduli degli strati di questo gruppo")
        x.add_argument("--modulo", default=None, help="solo questo modulo")
        x.add_argument("--dest", type=Path, default=DATI, help=f"predefinita {DATI}")
    a_ = s.add_parser("analizza", help="analisi completa di un terreno (JSON)")
    a_.add_argument("--particella", action="append", help="belfiore:sezione:foglio:particella (ripetibile)")
    a_.add_argument("--geojson", type=Path, default=None)
    a_.add_argument("--wfs", action="store_true", help="leggi le particelle dal WFS catastale dell'Agenzia delle Entrate")
    a_.add_argument("--centro", default=None, help="lon,lat del comune: da lì si cercano i fogli (con --wfs)")
    a_.add_argument("--potenza", type=float, required=True, help="potenza di riferimento in kWp")
    a_.add_argument("--cer", action="store_true")
    a_.add_argument("--agrivoltaico", action="store_true")
    a_.add_argument("--raggio", type=float, default=30, help="raggio del cumulo in km (1–50)")
    a_.add_argument("--dati", type=Path, default=DATI)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    strati = registro(a.registro)
    if a.comando == "info":
        out = _info(strati, a.dati)
    elif a.comando in ("scarica", "costruisci"):
        out = _esegui(a.comando, strati, a.gruppo, a.modulo, a.dest)
    else:
        from .analisi import analizza
        out = analizza(_terreno(a), a.potenza, a.cer, a.agrivoltaico, a.dati, strati=strati, raggio_cumulo_km=a.raggio)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
