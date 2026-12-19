"""Lombardia (18/12/2026): strati regionali con licenza aperta del Geoportale della Lombardia.

Licenze lette una per una nei metadati del catalogo del Geoportale (CSW
https://www.geoportale.regione.lombardia.it/geoportal/csw, «limitazioni d'uso», 18/12/2026). Il Geoportale ha licenze
diverse per dataset: CC-BY 4.0 per alcuni, CC-BY-NC-SA 3.0 per altri (le note legali del portale elencano oggi
CC-BY 4.0 e CC-BY-NC-ND 4.0). I dati con clausola NC (non commerciale) NON si costruiscono (regola del progetto):
stanno nell'Allegato 2 (voce `lom_dati_nc`).

Costruiti (licenza CC-BY 4.0, mostrabili):

  lom_reticolo_polizia_idraulica  Reticolo Idrografico Regionale Unificato (RIRU, metadato r_lombar:279640CD…),
                                  archivio open data `reticolo_idrografico_regionale_unificato.zip` (01/08/2024, 109 MB,
                                  quattro shapefile: reticolo principale RIP, principale di competenza AIPO, di bonifica
                                  RIB, minore RIM). Fascia di 10 m (R.D. 523/1904 art. 96 lett. f): sostituisce
                                  `reticolo_polizia_idraulica`. Il servizio di mappa `territorio/ReticoloIdrografico_RIRU`
                                  riferisce la classificazione alla D.g.r. 16/12/2024 n. XII/3668 ma NASCONDE la geometria
                                  del reticolo minore (strato 7: geometry null, prova del 18/12/2026): per questo l'archivio.
  lom_boschi_carta_forestale      Carta forestale (perimetro del bosco, r_lombar:B46B9DB9…), MapServer
                                  `agricoltura/carta_forestale`, un sottostrato per tipo forestale (47 foglie, ~316.000
                                  poligoni): art. 142 c. 1 lett. g, sostituisce `paesaggio_142_boschi`.

Linee elettriche: il DBT regionale (CC-BY 4.0) ha lo strato «Tratto di linea della rete elettrica» (MapServer
`territorio/DBTR_VINCOL`, strato 10: ~75.000 tratte AT e ~91.000 MT) ma il servizio nasconde la geometria (geometry null):
restano le linee di OpenStreetMap; lo scarico del DBT per comune non è stato provato.

NON costruiti (licenza CC-BY-NC-SA 3.0 nel metadato): «Vincoli paesaggistici» (SIBA, artt. 136 e 142,
r_lombar:60E84C4A…), «Piano paesaggistico regionale» (componenti del PPR, r_lombar:60A14790…), «Carta delle aree soggette
a vincolo idrogeologico» (r_lombar:98EA7391…), «Siti bonificati e contaminati» (r_lombar:8163051A…). L'elenco dei siti
contaminati di dati.lombardia.it (npku-858g) è CC0 ma senza coordinate (solo indirizzi). La mappatura delle aree idonee
della L.R. 21/05/2026 n. 10 (D.g.r. XII/6874 del 05/10/2026) non è fra i servizi aperti del Geoportale (catalogo CSW e
cartelle ArcGIS REST cercati il 18/12/2026).

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.lombardia
    python -m fv_vincoli.regioni.lombardia scarica [--dest DIR] [--tmp DIR] [--solo lom_boschi_carta_forestale] [--bbox o s e n]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .. import DATI, TEMPORANEI
from . import arcgis_features, arcgis_strati, client, costruisci_tutti, righe_geometrie, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.lombardia"
REGIONE = "Lombardia"
SERVIZI = "https://www.cartografia.servizirl.it"
FORESTALE = f"{SERVIZI}/arcgis2/rest/services/agricoltura/carta_forestale/MapServer"

URL_RIRU = "https://www.cartografia.servizirl.it/download/opendata/reticolo_idrografico_regionale_unificato.zip"
# shapefile dell'archivio del RIRU → (classe, campo del nome)
RIRU_FILE = {
    "Corsi_acqua_RIP": ("RIP", "NOME_PRINC"),     # Reticolo idrico principale
    "Corsi_acqua_AIPO": ("RIP_AIPO", "NOME"),     # Reticolo principale di competenza AIPO
    "Corsi_acqua_RIB": ("RIB", "NOME_C_ACQ"),     # Reticolo idrico di bonifica
    "Corsi_acqua_RIM": ("RIM", "NOME_RIM"),       # Reticolo idrico minore (documenti di polizia idraulica comunali)
}
TIPI_RIRU = {"RIP": "reticolo principale", "RIP_AIPO": "reticolo principale di competenza AIPO",
             "RIB": "reticolo di bonifica", "RIM": "reticolo minore comunale"}
# (18/12/2026) carta 1:10.000: semplificare di 1 m le linee del RIRU e di ~0,5 m (5e-6°) i boschi toglie buona parte
# dei vertici (archivi più piccoli) restando molto sotto l'errore della carta (±5 m)
SEMPLIFICA_M = 1.0
TOLLERANZA_GRADI = 5e-6
CAMPI_RIRU = ("IDT_N", "COD_AIPO", "COD_RIB", "COD_RIM", "N_AAPP", "N_ACQUE_PU", "GESTIONE", "F_RISPETTO")


# ---------------------------------------------------------------------------------------------- scarico (solo host)
def _attributi_riru(cl: str, a: dict) -> dict:
    out = {"classe": TIPI_RIRU[cl]}
    for k in CAMPI_RIRU:
        v = a.get(k)
        if v in (None, "") or (isinstance(v, float) and v != v):
            continue
        out["fascia_comunale_m" if k == "F_RISPETTO" else k.lower()] = v
    return out


def righe_reticolo(tmp: Path, bbox=None) -> tuple[list, dict]:
    """Tratti dei quattro shapefile dell'archivio del RIRU (EPSG:32632), con la classe e i codici."""
    import zipfile
    import shapely
    from ..scaricatori import leggi_vettoriale, scarica_file
    tmp.mkdir(parents=True, exist_ok=True)
    z = tmp / "reticolo_idrografico_regionale_unificato.zip"
    if not z.exists() or z.stat().st_size == 0:
        scarica_file(URL_RIRU, z)
    cartella = tmp / "riru"
    with zipfile.ZipFile(z) as zz:
        zz.extractall(cartella)
    b = None
    if bbox:
        from pyproj import Transformer
        t = Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
        x0, y0 = t.transform(bbox[0], bbox[1])
        x1, y1 = t.transform(bbox[2], bbox[3])
        b = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
    out, conti = [], {}
    for nome, (cl, campo) in RIRU_FILE.items():
        shp = next(iter(sorted(cartella.rglob(f"{nome}.shp"))), None)
        if shp is None:
            raise RuntimeError(f"RIRU: manca {nome}.shp nell'archivio")
        n = 0
        for g, a in leggi_vettoriale(shp, semplifica_m=SEMPLIFICA_M, bbox=b):
            if g.geom_type not in ("LineString", "MultiLineString"):
                continue
            g = shapely.force_2d(g)
            out.append((g, " ".join(str(a.get(campo) or TIPI_RIRU[cl]).split()), cl, _attributi_riru(cl, a)))
            n += 1
        conti[cl] = n
    if not out and not bbox:
        raise RuntimeError("RIRU: nessun tratto")
    return out, {"edizione": "RIRU, archivio open data del 01/08/2024", "elementi_per_classe": conti}


def foglie_forestali(c=None) -> list[int]:
    """Sottostrati «foglia» della carta forestale (quelli senza sottostrati: i gruppi non si interrogano)."""
    return [x["id"] for x in arcgis_strati(FORESTALE, c) if not x.get("subLayerIds")]


def righe_boschi(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(300)
    out, conti = [], {}
    nomi = {x["id"]: x["name"] for x in arcgis_strati(FORESTALE, c)}
    for n in foglie_forestali(c):
        fs = arcgis_features(f"{FORESTALE}/{n}", c, bbox=bbox, blocco=200)
        r = righe_geometrie(fs, lambda p, n=n: f"bosco: {nomi.get(n, 'tipo forestale')}", "bosco",
                            lambda p: {k.lower(): p[k] for k in ("CATEGORIA", "LEGENDA_1", "TIP_RL") if p.get(k)},
                            tipi_geom=("Polygon",))
        r = [(g.simplify(TOLLERANZA_GRADI, preserve_topology=True), *resto) for g, *resto in r]
        conti[nomi.get(n, str(n))] = len(r)
        out += r
    return out, {"edizione": "Carta forestale della Lombardia (perimetro del bosco)", "elementi_per_tipo": conti}


def raccogli(tmp: Path, c=None, bbox=None) -> dict:
    return {"lom_reticolo_polizia_idraulica": lambda **_k: righe_reticolo(tmp, bbox),
            "lom_boschi_carta_forestale": lambda **_k: righe_boschi(c, bbox)}


def scarica(dest: Path = DATI, solo: list[str] | None = None, tmp: Path | None = None, bbox=None) -> dict:
    tmp = Path(tmp or TEMPORANEI) / "lombardia"
    return costruisci_tutti(MODULO, raccogli(tmp, client(300), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "lom_reticolo_polizia_idraulica": "Fascia di 10 m misurata dall'asse del tracciato del RIRU: la legge la misura dal "
                                      "piede dell'argine o dal ciglio della sponda; per il reticolo minore vale la "
                                      "fascia del documento di polizia idraulica del Comune, per quello di bonifica il "
                                      "regolamento del Consorzio.",
    "lom_boschi_carta_forestale": "Perimetro del bosco della carta forestale regionale: fa fede il Piano di indirizzo "
                                  "forestale vigente (o la definizione di bosco della legge forestale).",
}


def valuta(terreno, ctx: dict) -> list[dict]:
    def nota(e, s):
        if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(s["id"]):
            e["nota"] = ((e.get("nota") or "") + " " + NOTE[s["id"]]).strip()
        return e
    return valuta_regione(MODULO, terreno, ctx, nota)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.lombardia")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--tmp", type=Path, default=None)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None, help="o s e n in gradi (prove su un riquadro)")
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, x.tmp, x.bbox), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
