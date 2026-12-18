"""Veneto (18/12/2026, agente veneto-fvg): strati regionali dal geoserver dell'IDT della Regione del Veneto
(https://idt2-geoserver.regione.veneto.it/geoserver/ows, WFS 1.0.0, workspace «rv») e dal geoserver dell'ARPAV
(https://gaia.arpa.veneto.it/geoserver/ows). Licenza letta dataset per dataset nei metadati del catalogo IDT
(https://idt2.regione.veneto.it/geoportal/rest/document?id=<id>), il 18/12/2026:

| id                          | typeName                                                   | licenza (metadati)   | sostituisce |
|-----------------------------|------------------------------------------------------------|----------------------|-------------|
| ven_paesaggio_142_acque     | rv:c110212400x2_<prov>fiumiv / …fiumipv (corsi d'acqua      | IODL 2.0 (fiumi,     | paesaggio_142_acque |
|                             | vincolati e parzialmente vincolati, art. 142 c. 1 c: fascia  | laghi); CC BY        |             |
|                             | di 150 m calcolata qui), rv:c11030141181_10pervinlaghi       | (linea di costa)     |             |
|                             | (perimetro di vincolo dei laghi, PTRC 1992), rv:c0401042_    |                      |             |
|                             | limitecosta (linea di costa: fascia di 300 m calcolata qui)  |                      |             |
| ven_paesaggio_142_montagne  | rv:c1102031_ambiti1600m (aree oltre 1.600 m)                 | IODL 2.0             | paesaggio_142_montagne |
| ven_vincolo_idrogeologico   | rv:c1102011_vincoloidrogeolog (aree soggette a vincolo)      | CC BY                | vincolo_idrogeologico |
| ven_elettrodotti_at         | rv:linee_elettriche (CTR, solo «alta tensione», 010200)      | IODL 2.0             | – (si somma a OSM) |
| ven_reticolo                | ARPAV geonode:v_idrografia_rete (grafo idrografico 1:10.000) | CC BY 3.0            | reticolo_polizia_idraulica |

Non costruiti (voci nell'Allegato 2, vedi allegati.toml): beni art. 136 (in IDT solo la tavola 10 del PTRC 1992, «aree
vincolate L. 1497/39»: resta il SITAP), boschi e zone umide art. 142 (solo PTRC 1992 o non nel WFS), siti contaminati e
bonifiche (metadati «CCBY NC ND»: licenza non commerciale, non riusabile), aree idonee (nessuna legge regionale in vigore).
Il PTRC 2020 NON è un piano paesaggistico (art. 143): gli strati qui sono ricognitivi.

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.veneto
    python -m fv_vincoli.regioni.veneto scarica [--dest DIR] [--solo ven_reticolo …] [--bbox lon1 lat1 lon2 lat2]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from functools import partial
from pathlib import Path

import httpx

from .. import DATI
from ..archivio import in_gradi, in_metri
from . import client, costruisci_tutti, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.veneto"
REGIONE = "Veneto"
IDT = "https://idt2-geoserver.regione.veneto.it/geoserver/ows"
ARPAV = "https://gaia.arpa.veneto.it/geoserver/ows"
METADATI = "https://idt2.regione.veneto.it/geoportal/rest/document?id="

# corsi d'acqua dell'art. 142 c. 1 c per provincia (catalogo IDT, codici c11021240xx2): vincolati (V) e parzialmente
# vincolati (PV). I parzialmente vincolati si prendono interi (prudenza): il tratto escluso è descritto solo a parole
# nel campo «descriz» (es. «Irrilevante a valle della strada …»), che finisce nell'elemento.
FIUMI = {"BL": ("c11021240032_blfiumiv", "c11021240022_blfiumipv"),
         "PD": ("c11021240062_pdfiumiv", "c11021240052_pdfiumipv"),
         "RO": ("c11021240092_rofiumiv", "c11021240082_rofiumipv"),
         "TV": ("c11021240122_tvfiumiv", "c11021240112_tvfiumipv"),
         "VE": ("c11021240152_vefiumiv", "c11021240142_vefiumipv"),
         "VI": ("c11021240182_vifiumiv", "c11021240172_vifiumipv"),
         "VR": ("c11021240212_vrfiumiv", "c11021240202_vrfiumipv")}
FASCIA_FIUMI_M = 150.0      # D.Lgs. 42/2004 art. 142 c. 1 c
FASCIA_COSTA_M = 300.0      # art. 142 c. 1 a
LINEE_AT = "010200"         # CTR: «linea elettrica ad alta tensione» (010100 = bassa-media tensione, non presa)


# ---------------------------------------------------------------------------------------------- scarico (solo host)
def pagine(url: str, typename: str, c=None, bbox=None, extra: dict | None = None, pagina: int = 1000,
           ordina: str | None = None):
    """Feature GeoJSON (EPSG:4326) di un WFS GeoServer a pagine (maxFeatures + startIndex); `extra` (es. CQL_FILTER)
    solo senza riquadro (GeoServer non accetta bbox e CQL_FILTER insieme). `ordina`: campo per `sortBy`, necessario
    sulle viste senza chiave primaria (ARPAV: «Cannot do natural order without a primary key»)."""
    c = c or client(600)
    inizio = 0
    while True:
        p = {"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": typename,
             "outputFormat": "application/json", "srsName": "EPSG:4326", "maxFeatures": str(pagina),
             "startIndex": str(inizio)}
        if ordina:
            p["sortBy"] = ordina
        if bbox:
            p["bbox"] = ",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4326"
        elif extra:
            p.update(extra)
        for tentativo in range(4):
            try:
                r = c.get(url, params=p)
                r.raise_for_status()
                d = r.json()
                break
            except (httpx.TransportError, httpx.HTTPStatusError, ValueError):
                if tentativo == 3:
                    raise
                time.sleep(5 * (tentativo + 1))
        fs = d.get("features") or []
        if not fs:
            return
        yield fs
        inizio += len(fs)
        tot = d.get("totalFeatures")
        if len(fs) < pagina or (isinstance(tot, int) and inizio >= tot):
            return


def geometrie(features, tipi=("Polygon", "MultiPolygon", "LineString", "MultiLineString", "Point", "MultiPoint")):
    """(geometria shapely 2D riparata, proprietà) delle feature con geometria dei tipi indicati."""
    import shapely
    from shapely.geometry import shape
    for f in features:
        if not f.get("geometry"):
            continue
        try:
            g = shapely.force_2d(shape(f["geometry"]))
        except Exception:   # noqa: BLE001 - geometria rotta nel servizio
            continue
        if g.is_empty or g.geom_type not in tipi:
            continue
        if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_valid:
            from ..scaricatori import solo_poligoni
            g = solo_poligoni(shapely.make_valid(g))
            if g is None or g.is_empty:
                continue
        yield g, dict(f.get("properties") or {})


def fascia(g, metri: float):
    """Fascia di `metri` attorno a una geometria EPSG:4326, calcolata in EPSG:3035 e riportata in EPSG:4326."""
    return in_gradi(in_metri(g).buffer(metri, quad_segs=8))


def testo(*v) -> str:
    return " ".join(" ".join(str(x).split()) for x in v if x not in (None, "", "N.D.")).strip()


def righe_fiumi(features, provincia: str, parziale: bool) -> list[tuple]:
    out = []
    for g, p in geometrie(features, ("LineString", "MultiLineString")):
        nome = testo(p.get("denom")) or "corso d'acqua vincolato"
        tipo = "fiume_142c_parziale" if parziale else "fiume_142c"
        out.append((fascia(g, FASCIA_FIUMI_M), f"{nome} (fascia di 150 m)", tipo,
                    {"provincia": provincia, "codice": p.get("cod"), "vincolo": p.get("descriz")}))
    return out


def righe_laghi(features) -> list[tuple]:
    return [(g, "perimetro di vincolo dei laghi (PTRC 1992)", "lago_142b", {})
            for g, _p in geometrie(features, ("Polygon", "MultiPolygon"))]


def righe_costa(features) -> list[tuple]:
    import shapely
    linee = [g for g, _p in geometrie(features, ("LineString", "MultiLineString"))]
    if not linee:
        return []
    return [(fascia(shapely.union_all(linee), FASCIA_COSTA_M), "fascia di 300 m dalla linea di costa", "costa_142a",
             {"nota": "fascia calcolata da EuGEnio sulla linea di costa regionale"})]


def raccogli_acque(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(600)
    out, nomi = [], []
    for prov, (v, pv) in FIUMI.items():
        for tn, parz in ((v, False), (pv, True)):
            for fs in pagine(IDT, f"rv:{tn}", c, bbox):
                out += righe_fiumi(fs, prov, parz)
            nomi.append(f"rv:{tn}")
    for fs in pagine(IDT, "rv:c11030141181_10pervinlaghi", c, bbox):
        out += righe_laghi(fs)
    costa = [f for fs in pagine(IDT, "rv:c0401042_limitecosta", c, bbox) for f in fs]
    out += righe_costa(costa)
    return out, {"typenames": nomi + ["rv:c11030141181_10pervinlaghi", "rv:c0401042_limitecosta"],
                 "edizione": "IDT Regione del Veneto (corsi d'acqua vincolati 2015, PTRC 1992 tav. 10, linea di costa 2010)"}


def righe_montagne(features) -> list[tuple]:
    return [(g, "territori oltre 1.600 m", "montagna_142d", {}) for g, _p in geometrie(features, ("Polygon", "MultiPolygon"))]


def righe_vincolo_idrogeologico(features) -> list[tuple]:
    return [(g, f"vincolo idrogeologico – {testo(p.get('b_nome'))}".rstrip(" –"), "vincolo_idrogeologico",
             {"istat": p.get("a_codice"), "superficie_ha": p.get("c_supha")})
            for g, p in geometrie(features, ("Polygon", "MultiPolygon"))]


def righe_elettrodotti(features) -> list[tuple]:
    out = []
    for g, p in geometrie(features, ("LineString", "MultiLineString")):
        if str(p.get("tipol_cod") or "") != LINEE_AT:
            continue
        out.append((g, "linea elettrica ad alta tensione (CTR)", "linea_at_ctr",
                    {"classe_altezza": p.get("cl_alt_des"), "altezza_max_m": p.get("altez_max")}))
    return out


def righe_reticolo(features) -> list[tuple]:
    out = []
    for g, p in geometrie(features, ("LineString", "MultiLineString")):
        nome = testo(p.get("legenda")) or testo(p.get("tipo_fiume"), p.get("nome_fiume")) or "corso d'acqua"
        out.append((g, nome, "reticolo", {"tipo": p.get("tipo_fiume"), "ramo": p.get("tipo_ramo"),
                                          "elemento": p.get("tipo_elem")}))
    return out


def _semplice(tn: str, conv, url: str = IDT, extra: dict | None = None, ordina: str | None = None):
    def f(c=None, bbox=None, **_k):
        out = []
        for fs in pagine(url, tn, c or client(600), bbox, extra, ordina=ordina):
            out += conv(fs)
        return out, {"typenames": [tn]}
    return f


def raccogli(c=None, bbox=None) -> dict:
    c = c or client(600)
    fun = {"ven_paesaggio_142_acque": raccogli_acque,
           "ven_paesaggio_142_montagne": _semplice("rv:c1102031_ambiti1600m", righe_montagne),
           "ven_vincolo_idrogeologico": _semplice("rv:c1102011_vincoloidrogeolog", righe_vincolo_idrogeologico),
           "ven_elettrodotti_at": _semplice("rv:linee_elettriche", righe_elettrodotti,
                                            extra={"CQL_FILTER": f"tipol_cod='{LINEE_AT}'"}),
           "ven_reticolo": _semplice("geonode:v_idrografia_rete", righe_reticolo, url=ARPAV, ordina="hydroid")}
    return {sid: partial(f, c=c, bbox=bbox) for sid, f in fun.items()}


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    return costruisci_tutti(MODULO, raccogli(client(600), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
def valuta(terreno, ctx: dict) -> list[dict]:
    return valuta_regione(MODULO, terreno, ctx)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.veneto")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, x.bbox), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
