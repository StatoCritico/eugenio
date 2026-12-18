"""Ripiego delle portate da RiverATLAS → `portate_riveratlas.sqlite` (§ 2.2 del contratto, agente C, 18/12/2026).

Fonte: RiverATLAS v1.0, parte di HydroATLAS (Linke et al. 2019, «Global hydro-environmental sub-basin and river reach
characteristics at high spatial resolution», Scientific Data 6: 283, https://doi.org/10.1038/s41597-019-0300-6),
https://www.hydrosheds.org/hydroatlas, licenza CC BY 4.0. Portate «naturali» del modello WaterGAP (medie 1971–2000).

Campi usati (nomi verificati il 18/12/2026 nella documentazione di HydroATLAS e nelle tabelle di Google Earth Engine):
- `dis_m3_pyr`: portata naturale media annua al punto di chiusura del tratto (m³/s);
- `dis_m3_pmn`, `dis_m3_pmx`: minima e massima delle medie mensili (m³/s). **HydroATLAS non ha le 12 medie mensili
  della portata**: l'archivio le lascia vuote (`mensili = null`) e mette minima e massima in `extra`;
- `UPLAND_SKM`: area a monte del tratto (km²); `HYRIV_ID`: identificativo del tratto.
La curva di durata non si può stimare da questi dati: resta vuota (`durata = null`), e il motore lo dichiara.
Il punto di ogni tratto è l'ultimo vertice della linea (punto di chiusura: i tratti di HydroRIVERS vanno da monte a
valle); i valori del modello valgono lì.

Il file si scarica a mano (2,5 GB, mondiale) da https://www.hydrosheds.org/hydroatlas e si legge solo nel riquadro
dell'Italia (pyogrio, sull'host):

    python -m idro.riveratlas costruisci --sorgente /srv/lavoro/idro_tmp/RiverATLAS_v10.gdb [--layer …] [--dati …]
"""
from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Iterable
from pathlib import Path

from .portate import DATI, regole, scrivi_celle

log = logging.getLogger("idro.riveratlas")

CAMPI = ("HYRIV_ID", "UPLAND_SKM", "dis_m3_pyr", "dis_m3_pmn", "dis_m3_pmx")
FONTE = {"id": "riveratlas", "nome": "RiverATLAS v1.0 (HydroATLAS)",
         "fonte": "Linke et al. (2019), HydroATLAS – WWF/McGill, portate WaterGAP 1971–2000",
         "url": "https://www.hydrosheds.org/hydroatlas", "doi": "10.1038/s41597-019-0300-6",
         "licenza": "CC BY 4.0", "attribuzione": "RiverATLAS v1.0 (Linke et al. 2019), CC BY 4.0",
         "mostrabile": "true", "anni": "1971-2000",
         "note": "solo portata media annua; medie mensili non disponibili in HydroATLAS; curva di durata non stimabile"}


def punto_chiusura(geom) -> tuple[float, float]:
    """Ultimo vertice di una LineString (o dell'ultima parte di una MultiLineString)."""
    g = geom.geoms[-1] if hasattr(geom, "geoms") else geom
    x, y = g.coords[-1][:2]
    return float(x), float(y)


def celle_da_tratti(tratti: Iterable[tuple], soglia_km2: float = 0.0) -> Iterable[dict]:
    """(geometria, attributi) → celle dello schema § 2.2. Tratti senza portata o senza area scartati."""
    for geom, a in tratti:
        q = a.get("dis_m3_pyr")
        area = a.get("UPLAND_SKM")
        if q is None or area is None or geom is None or geom.is_empty or float(area) < soglia_km2:
            continue
        lon, lat = punto_chiusura(geom)
        extra = {"hyriv_id": int(a["HYRIV_ID"]) if a.get("HYRIV_ID") is not None else None,
                 "q_min_mensile": a.get("dis_m3_pmn"), "q_max_mensile": a.get("dis_m3_pmx")}
        yield {"lon": lon, "lat": lat, "area_ups_km2": float(area), "q_media": float(q), "durata": None,
               "mensili": None, "anni": "1971-2000", "extra": {k: v for k, v in extra.items() if v is not None}}


def leggi_sorgente(sorgente: Path, layer: str | None, riquadro: tuple[float, float, float, float]):
    """Tratti nel riquadro (ovest, sud, est, nord) dal GeoPackage/FileGDB/Shapefile di RiverATLAS (pyogrio)."""
    import pyogrio
    df = pyogrio.read_dataframe(sorgente, layer=layer, columns=list(CAMPI), bbox=riquadro)
    for geom, (_, riga) in zip(df.geometry, df.iterrows()):
        yield geom, {k: _valore(riga.get(k)) for k in CAMPI}


def _valore(v):
    """None per i valori mancanti (None o NaN); i numeri di numpy diventano numeri Python."""
    if v is None or v != v:
        return None
    return v.item() if hasattr(v, "item") else v


def costruisci(sorgente: Path, dati: Path, layer: str | None = None, r: dict | None = None) -> Path:
    p = (r or regole())["portate"]
    n_, o_, s_, e_ = p["area"]
    dest = Path(dati) / "portate_riveratlas.sqlite"
    n = scrivi_celle(dest, FONTE, celle_da_tratti(leggi_sorgente(Path(sorgente), layer, (o_, s_, e_, n_)),
                                                   float(p["soglia_area_efas_km2"])))
    log.info("scritto %s: %d tratti", dest, n)
    return dest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m idro.riveratlas", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("costruisci")
    c.add_argument("--sorgente", type=Path, required=True, help="RiverATLAS scaricato a mano (gdb, gpkg o shp)")
    c.add_argument("--layer", help="strato dentro il file (es. quello europeo se il file ne ha uno per continente)")
    c.add_argument("--dati", type=Path, default=DATI)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    costruisci(a.sorgente, a.dati, a.layer)
    return 0


def aggiungi_comandi(sub) -> None:
    """`python -m idro riveratlas costruisci --sorgente RiverATLAS.gdb [--layer …] [--dati …]`: stessi argomenti di `python -m idro.riveratlas`."""
    import argparse
    p = sub.add_parser("riveratlas", help="ripiego delle portate da RiverATLAS",
                       add_help=False)
    p.add_argument("argomenti", nargs=argparse.REMAINDER)
    p.set_defaults(funzione=lambda a: (main(a.argomenti), None)[1])


if __name__ == "__main__":
    raise SystemExit(main())
