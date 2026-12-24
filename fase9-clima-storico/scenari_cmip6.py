#!/usr/bin/env python3
"""Variazioni climatiche mensili future per «Anni tipo» (fase 4, servizio/anno_tipo.py), dagli aggregati regionali CMIP6
dell'Atlante IPCC-WGI (Iturbide et al. 2021, https://github.com/SantanderMetGroup/ATLAS, CC BY 4.0).

Per le due regioni IPCC che coprono l'Italia (MED = Mediterraneo, sotto i 45° N; WCE = Europa centro-occidentale, da 45° N)
e per ogni scenario SSP: mediana fra i modelli della differenza di temperatura (°C) e del rapporto di precipitazione, mese
per mese, fra il ventennio centrato sul decennio scelto e il 2011-2030. L'archivio non ha la radiazione solare.

  git clone --depth 1 --filter=blob:none --sparse https://github.com/SantanderMetGroup/ATLAS atlas
  cd atlas && git sparse-checkout set datasets-aggregated-regionally/data/CMIP6/CMIP6_{tas,pr}_land
  python scenari_cmip6.py atlas ../fase3-storico/meteo_storico/scenari_cmip6.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REGIONI, SCENARI, DECENNI, RIF = ("MED", "WCE"), ("ssp126", "ssp245", "ssp370", "ssp585"), tuple(range(2030, 2091, 10)), (2011, 2030)


def serie(cartella: Path, var: str) -> dict:
    """{(modello, esperimento): DataFrame anno, mese, MED, WCE}"""
    out = {}
    for f in sorted(cartella.glob(f"CMIP6_{var}_land/*.csv")):
        m = re.match(rf"CMIP6_(.+)_(historical|ssp\d+)_(r\w+)\.csv", f.name)
        if not m:
            continue
        d = pd.read_csv(f, comment="#", usecols=["date", *REGIONI])
        d["anno"], d["mese"] = d.date.str[:4].astype(int), d.date.str[5:7].astype(int)
        out[(f"{m[1]}_{m[3]}", m[2])] = d
    return out


def media(d: pd.DataFrame, a: int, b: int) -> pd.DataFrame | None:
    s = d[d.anno.between(a, b)]
    return s.groupby("mese")[list(REGIONI)].mean() if s.anno.nunique() == b - a + 1 and len(s) == 12 * (b - a + 1) else None


def main(radice: Path, dest: Path) -> None:
    base = radice / "datasets-aggregated-regionally" / "data" / "CMIP6"
    out = {"fonte": "CMIP6, aggregati regionali dell'Atlante interattivo IPCC-WGI (Iturbide et al. 2021, doi:10.5281/zenodo.3691645), CC BY 4.0",
           "riferimento": list(RIF), "finestra": "ventennio centrato sul decennio (2050 = 2041-2060)", "statistica": "mediana fra i modelli",
           "scenari": {}}
    dati = {v: serie(base, v) for v in ("tas", "pr")}
    for sc in SCENARI:
        out["scenari"][sc] = {}
        for dec in DECENNI:
            voce = {}
            for v in ("tas", "pr"):
                diff = []
                for (mod, esp), d in dati[v].items():
                    if esp != sc or (mod, "historical") not in dati[v]:
                        continue
                    unita = pd.concat([dati[v][(mod, "historical")].query("anno < 2015"), d.query("anno >= 2015")])
                    r, f = media(unita, *RIF), media(unita, dec - 9, dec + 10)
                    if r is not None and f is not None:
                        diff.append((f - r if v == "tas" else f / r.clip(lower=0.05)).to_numpy())
                M = np.stack(diff)
                voce[f"modelli_{v}"] = len(diff)
                for k, reg in enumerate(REGIONI):
                    voce.setdefault(reg, {})["dt" if v == "tas" else "rp"] = np.round(np.median(M[:, :, k], axis=0), 2).tolist()
                    if v == "tas":
                        voce[reg]["dt_anno_p10_p90"] = np.round(np.quantile(M[:, :, k].mean(axis=1), [.1, .9]), 2).tolist()
            out["scenari"][sc][str(dec)] = voce
    dest.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
