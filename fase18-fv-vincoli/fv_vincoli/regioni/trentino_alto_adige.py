"""Trentino-Alto Adige (18/12/2026): strati delle Province autonome di Trento e di Bolzano.

Regione «Trentino-Alto Adige» nel registro, con il campo `provincia` («Trento» o «Bolzano»): ogni strato vale solo nella
sua provincia (`regioni.pertinenza`, provincia dal codice ISTAT del comune: 022 Trento, 021 Bolzano).

Provincia autonoma di Trento – GeoCatalogo PAT (GeoNetwork, CSW https://siat.provincia.tn.it/geonetwork/srv/ita/csw),
archivi https://siatservices.provincia.tn.it/idt/vector/p_TN_<uuid>.zip; licenze lette nei metadati il 18/12/2026:

  tn_pup_tutele_paesistiche  PUP (L.P. 27/05/2008 n. 5), carta delle tutele paesistiche: aree di tutela ambientale
                             (Z201_P_PUP, art. 11 NTA), beni ambientali (Z322_N_PUP, punti, art. 12 NTA), aree oltre
                             1.600 m (P030_P_PUP). CC BY 4.0. Il PUP comprende fra le aree di tutela ambientale le aree
                             dell'art. 142 del Codice (legge provinciale per il governo del territorio, L.P. 15/2015),
                             bosco escluso: sostituisce paesaggio_136 e paesaggio_142_acque/_montagne/_umide.
  tn_vincolo_idrogeologico   «Vincolo idrogeologico» (Servizio foreste, 2011). CC0 1.0. Sostituisce vincolo_idrogeologico.
  tn_siti_bonifica           «Siti oggetto di procedimento di bonifica» (APPA, perimetri, aggiornati al 03/02/2026),
                             solo procedimenti aperti (potenzialmente inquinati, inquinati; come la D14). CC0 1.0.
                             Sostituisce siti_bonifica.
  tn_reticolo_polizia_idraulica  PUP, «Idrografia principale» (Z104_L_PUP, linee). CC BY 4.0. Fascia di rispetto
                             idraulico di 10 m (L.P. 8/07/1976 n. 18 e D.P.P. 20/09/2013 n. 22-124/Leg: interventi
                             soggetti ad autorizzazione del Servizio Bacini montani). Sostituisce reticolo_polizia_idraulica.
  tn_pup_linee_at            PUP, «Linee elettriche ad alta tensione» (F444_L_PUP, 60/132/220 kV). CC BY 4.0. Segnala.

Provincia autonoma di Bolzano – open data della Provincia (data.civis.bz.it, licenza CC0 per ogni dataset usato), WFS
GeoServer di geoservices*.civis.bz.it:

  bz_pp_tutele               Piani paesaggistici comunali (L.P. 10/07/2018 n. 9): zone di tutela paesaggistica, di
                             rispetto paesaggistico, degli insiemi, con autorizzazione provinciale
                             (LandscapePlan-ProtectedAreas), elementi paesaggistici protetti (zone umide, castagneti,
                             vincolo archeologico, boschi ripariali, prati aridi), monumenti naturali, giardini e parchi.
                             Sostituisce paesaggio_136.
  bz_vincolo_idrogeologico   Vincolo idrogeologico-forestale (L.P. 21/10/1996 n. 21): solo le zone soggette (codici 1 e 4).
                             Sostituisce vincolo_idrogeologico.
  bz_reticolo_polizia_idraulica  Rete idrografica INSPIRE (HY.Network, tratti): fascia di 10 m (R.D. 523/1904 art. 96
                             lett. f; attribuzioni di polizia idraulica alla Provincia, L.P. 12/07/1975 n. 35).
  bz_linee_at, bz_linee_mt   Piani urbanistici comunali, «Infrastrutture a rete»: linee ad alta e media tensione. Segnala.

Non trovati come dati aperti (Allegato 2): anagrafe dei siti contaminati di Bolzano; cartografia delle aree idonee
(Trento: L.P. 4/2022 all. B senza carta; Bolzano: nessuna legge sulle aree idonee).

Sull'host (venv della fase 18, con pyogrio):
    python -m fv_vincoli scarica --modulo regioni.trentino_alto_adige
    python -m fv_vincoli.regioni.trentino_alto_adige scarica [--dest DIR] [--tmp DIR] [--solo …] [--bbox o s e n]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import zipfile
from pathlib import Path

from .. import DATI, TEMPORANEI
from . import client, costruisci_tutti, righe_geometrie, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.trentino_alto_adige"
REGIONE = "Trentino-Alto Adige"
SIAT = "https://siatservices.provincia.tn.it/idt/vector"
# uuid dei dataset del GeoCatalogo PAT (metadati p_TN:<uuid>)
TN_ZIP = {
    "z201": "6fef4e2f-5333-4f5f-8ceb-99a2361fc18d",     # Tutela ambientale (Z201_P_PUP)
    "z322": "d2eabccd-aac6-40d3-a171-cc923e3fc522",     # Beni ambientali (Z322_N_PUP)
    "p030": "a1423319-eb32-4576-8f9b-26049354187e",     # Aree di altitudine superiore a 1600 m (P030_P_PUP)
    "vincolo": "531feb01-3aa0-4f87-8902-649df9d72f00",  # Vincolo idrogeologico
    "bonifica": "49ae19d8-17d6-4096-9461-e245005344b1",  # Siti oggetto di procedimento di bonifica
    "z104": "612a1e42-d4ed-477b-bf0f-3099262c2d57",     # Idrografia principale (Z104_L_PUP)
    "f444": "98a44a97-d7ae-4cc1-ba64-ba5fc7a2165e",     # Linee elettriche ad alta tensione (F444_L_PUP)
}
BZ_PIANI = "https://geoservices1.civis.bz.it/geoserver/p_bz-TerritorialPlans/ows"
BZ_FORESTE = "https://geoservices6.civis.bz.it/geoserver/p_bz-Forestry/ows"
BZ_INSPIRE = "https://geoservices8.civis.bz.it/geoserver/p_bz-Inspire/ows"
BZ_TUTELE = ["p_bz-TerritorialPlans:LandscapePlan-ProtectedAreas",
             "p_bz-TerritorialPlans:LandscapePlan-LandscapeProtectedElements-Polygons",
             "p_bz-TerritorialPlans:LandscapePlan-NaturalMonuments-Polygons",
             "p_bz-TerritorialPlans:LandscapePlan-GardensAndParks"]
# procedimenti aperti dell'anagrafe APPA (D14): non i bonificati né i «non contaminati»
TN_APERTI = ("potenzialmente inquinato", "siti inquinati", "sito inquinato", "contaminat")
BZ_VINCOLO_SI = (1, 4)       # 1 zona soggetta, 4 biotopo soggetto; 2 non soggetta, 3 vincolo soppresso


# ---------------------------------------------------------------------------------------------- Trento (archivi ZIP)
def _zip(nome: str, tmp: Path) -> Path:
    """Scarica ed estrae l'archivio del GeoCatalogo; restituisce lo shapefile (o il GeoPackage) dentro."""
    from ..scaricatori import scarica_file
    tmp.mkdir(parents=True, exist_ok=True)
    uuid = TN_ZIP[nome]
    z = tmp / f"p_TN_{uuid}.zip"
    if not z.exists() or z.stat().st_size == 0:
        scarica_file(f"{SIAT}/p_TN_{uuid}.zip", z)
    cartella = tmp / nome
    with zipfile.ZipFile(z) as zz:
        zz.extractall(cartella)
    f = next(iter(sorted(cartella.rglob("*.shp"))), None) or next(iter(sorted(cartella.rglob("*.gpkg"))), None)
    if f is None:
        raise RuntimeError(f"{z.name}: nessuno shapefile né GeoPackage")
    return f


def _leggi(f: Path, bbox=None):
    """(geometria 4326, attributi) con un riquadro in gradi tradotto nel sistema del file."""
    from ..scaricatori import leggi_vettoriale
    b = None
    if bbox:
        from pyogrio import read_info
        from pyproj import Transformer
        crs = read_info(f).get("crs") or "EPSG:4326"
        t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
        x0, y0 = t.transform(bbox[0], bbox[1])
        x1, y1 = t.transform(bbox[2], bbox[3])
        b = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
    return leggi_vettoriale(f, bbox=b)


def righe_tn_tutele(tmp: Path, bbox=None) -> tuple[list, dict]:
    out = []
    for g, a in _leggi(_zip("z201", tmp), bbox):
        out.append((g, "Area di tutela ambientale (PUP, art. 11)", "tutela_ambientale",
                    {"codice": a.get("codice"), "articolo_nta": a.get("articolo")}))
    for g, a in _leggi(_zip("z322", tmp), bbox):
        out.append((g, f"Bene ambientale: {a.get('descr') or a.get('label') or ''}".strip(" :"), "bene_ambientale",
                    {"codice": a.get("codice"), "articolo_nta": a.get("articolo"),
                     "nota": str(a.get("note") or "")[:160]}))
    for g, a in _leggi(_zip("p030", tmp), bbox):
        out.append((g, "Territorio oltre 1.600 m (art. 142 c. 1 lett. d)", "oltre_1600", {}))
    if not out and not bbox:
        raise RuntimeError("PUP: nessuna area di tutela")
    return out, {"edizione": "PUP (L.P. 5/2008), carta delle tutele paesistiche", "elementi": len(out)}


def righe_tn_vincolo(tmp: Path, bbox=None) -> tuple[list, dict]:
    out = [(g, "Vincolo idrogeologico (Provincia autonoma di Trento)", "vincolo_idrogeologico",
            {"struttura": a.get("STRUTTURA")}) for g, a in _leggi(_zip("vincolo", tmp), bbox)]
    return out, {"edizione": "Servizio foreste della Provincia autonoma di Trento (2011)"}


def aperto_tn(a: dict) -> bool:
    c = str(a.get("classifica") or "").lower()
    return any(x in c for x in TN_APERTI) and "non contaminat" not in c and "bonificat" not in c


def righe_tn_bonifica(tmp: Path, bbox=None) -> tuple[list, dict]:
    out, tutti = [], 0
    for g, a in _leggi(_zip("bonifica", tmp), bbox):
        tutti += 1
        if not aperto_tn(a):
            continue
        out.append((g, f"{a.get('codice_sit') or ''} {a.get('denominazi') or 'sito'}".strip(), "sito_procedimento_aperto",
                    {"codice": a.get("codice_sit"), "comune": a.get("comune_di"), "stato": a.get("classifica"),
                     "tipologia": a.get("tipologia_"), "matrice": a.get("matrice_am")}))
    return out, {"edizione": "APPA, anagrafe dei siti oggetto di procedimento di bonifica", "siti_totali": tutti,
                 "siti_aperti": len(out)}


def righe_tn_reticolo(tmp: Path, bbox=None) -> tuple[list, dict]:
    out = [(g, a.get("descr") or "corso d'acqua (PUP)", "corso_acqua", {"codice": a.get("codice")})
           for g, a in _leggi(_zip("z104", tmp), bbox) if g.geom_type in ("LineString", "MultiLineString")]
    return out, {"edizione": "PUP, idrografia principale (Z104_L_PUP)"}


def righe_tn_linee(tmp: Path, bbox=None) -> tuple[list, dict]:
    import re
    out = []
    for g, a in _leggi(_zip("f444", tmp), bbox):
        m = re.search(r"Tensio=(\d+)", str(a.get("note") or ""))
        kv = int(m.group(1)) if m else None
        out.append((g, f"linea {kv} kV: {a.get('descr') or ''}".strip(" :") if kv else (a.get("descr") or "linea AT"),
                    f"linea_{kv}kv" if kv else "linea_at", {"tensione_kv": kv, "codice": a.get("codice")}))
    return out, {"edizione": "PUP, linee elettriche ad alta tensione (F444_L_PUP)"}


# ---------------------------------------------------------------------------------------------- Bolzano (WFS)
CRS_BZ = "EPSG:25832"


def _wfs(url: str, typename: str, c, bbox=None, pagina: int = 1000) -> list[dict]:
    """Feature GeoJSON in EPSG:4326 da un WFS della Provincia di Bolzano, a pagine. Si chiedono nel sistema nativo
    (EPSG:25832) e si trasformano qui: chieste in EPSG:4326 il GeoServer le arrotonda a 4 decimali (~10 m, prova del
    18/12/2026); il riquadro va con il suo sistema in coda, altrimenti il GeoServer lo legge nel sistema nativo."""
    import httpx
    import shapely
    from pyproj import Transformer
    from shapely.geometry import mapping, shape
    from ..scaricatori import geojson_wfs
    avanti = Transformer.from_crs("EPSG:4326", CRS_BZ, always_xy=True)
    indietro = Transformer.from_crs(CRS_BZ, "EPSG:4326", always_xy=True)
    extra = {}
    if bbox:
        x0, y0 = avanti.transform(bbox[0], bbox[1])
        x1, y1 = avanti.transform(bbox[2], bbox[3])
        extra["bbox"] = f"{min(x0, x1):.1f},{min(y0, y1):.1f},{max(x0, x1):.1f},{max(y0, y1):.1f},{CRS_BZ}"

    def a_4326(xy):
        import numpy as np
        x, y = indietro.transform(xy[:, 0], xy[:, 1])
        return np.column_stack([x, y])

    out, inizio = [], 0
    while True:
        for tentativo in range(4):
            try:
                d = geojson_wfs(url, typename, c, srs=CRS_BZ,
                                extra={**extra, "maxFeatures": str(pagina), "startIndex": str(inizio)})
                break
            except httpx.TransportError:
                if tentativo == 3:
                    raise
                import time
                time.sleep(5 * (tentativo + 1))
        fs = d.get("features") or []
        for f in fs:
            if f.get("geometry"):
                try:
                    f["geometry"] = mapping(shapely.transform(shape(f["geometry"]), a_4326))
                except Exception:   # noqa: BLE001 - geometria rotta: si salta
                    f["geometry"] = None
        out += fs
        inizio += len(fs)
        tot = d.get("totalFeatures")
        if not fs or len(fs) < pagina or (isinstance(tot, int) and inizio >= tot):
            return out


def righe_bz_tutele(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(600)
    out, conti = [], {}
    for tn in BZ_TUTELE:
        fs = _wfs(BZ_PIANI, tn, c, bbox)
        r = righe_geometrie(fs, lambda p: p.get("BEZ_I") or "tutela paesaggistica", lambda p: str(p.get("BEZ_I") or tn).strip(),
                            lambda p: {"comune_istat": p.get("ISTAT_CODE"), "piano": p.get("PP_CODE"),
                                       "codice": p.get("CODE")}, tipi_geom=("Polygon",))
        conti[tn.split(":")[-1]] = len(r)
        out += r
    return out, {"edizione": "Piani paesaggistici comunali (Provincia autonoma di Bolzano)", "elementi_per_strato": conti}


def righe_bz_vincolo(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(600)
    fs = [f for f in _wfs(BZ_FORESTE, "p_bz-Forestry:ForestHydrogeologicalRestrictions", c, bbox)
          if (f.get("properties") or {}).get("CODE") in BZ_VINCOLO_SI]
    r = righe_geometrie(fs, lambda p: p.get("STATUS_IT") or "vincolo idrogeologico-forestale", "vincolo_idrogeologico",
                        lambda p: {"codice": p.get("CODE")}, tipi_geom=("Polygon",))
    return r, {"edizione": "Vincolo idrogeologico-forestale (Provincia autonoma di Bolzano)", "codici": list(BZ_VINCOLO_SI)}


def righe_bz_reticolo(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(600)
    fs = _wfs(BZ_INSPIRE, "p_bz-Inspire:HY.Network", c, bbox)
    r = righe_geometrie(fs, "corso d'acqua (rete idrografica)", "corso_acqua",
                        lambda p: {"tratto": p.get("HYDRO_LINK_ID") or p.get("ID")}, tipi_geom=("LineString",))
    return r, {"edizione": "INSPIRE HY.Network (Provincia autonoma di Bolzano)"}


def _righe_bz_linee(tipi: tuple[str, ...], tipo: str, c=None, bbox=None) -> tuple[list, dict]:
    c = c or client(600)
    fs = [f for f in _wfs(BZ_PIANI, "p_bz-TerritorialPlans:UrbanPlan-InfrastructurePlan-Network", c, bbox)
          if (f.get("properties") or {}).get("BEZ_I") in tipi]
    r = righe_geometrie(fs, lambda p: p.get("BEZ_I") or tipo, tipo,
                        lambda p: {"comune": p.get("GEM_TEXT_I"), "comune_istat": p.get("ISTAT_CODE")},
                        tipi_geom=("LineString",))
    return r, {"edizione": "Piani urbanistici comunali, infrastrutture a rete", "tipi": list(tipi)}


# ---------------------------------------------------------------------------------------------- scarico
def raccogli(tmp: Path, c=None, bbox=None) -> dict:
    return {
        "tn_pup_tutele_paesistiche": lambda **_k: righe_tn_tutele(tmp, bbox),
        "tn_vincolo_idrogeologico": lambda **_k: righe_tn_vincolo(tmp, bbox),
        "tn_siti_bonifica": lambda **_k: righe_tn_bonifica(tmp, bbox),
        "tn_reticolo_polizia_idraulica": lambda **_k: righe_tn_reticolo(tmp, bbox),
        "tn_pup_linee_at": lambda **_k: righe_tn_linee(tmp, bbox),
        "bz_pp_tutele": lambda **_k: righe_bz_tutele(c, bbox),
        "bz_vincolo_idrogeologico": lambda **_k: righe_bz_vincolo(c, bbox),
        "bz_reticolo_polizia_idraulica": lambda **_k: righe_bz_reticolo(c, bbox),
        "bz_linee_at": lambda **_k: _righe_bz_linee(("Linea ad alta tensione",), "linea_at", c, bbox),
        "bz_linee_mt": lambda **_k: _righe_bz_linee(("Linea a media tensione",), "linea_mt", c, bbox),
    }


def scarica(dest: Path = DATI, solo: list[str] | None = None, tmp: Path | None = None, bbox=None) -> dict:
    tmp = Path(tmp or TEMPORANEI) / "trentino_alto_adige"
    return costruisci_tutti(MODULO, raccogli(tmp, client(600), bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "tn_pup_tutele_paesistiche": "Carta delle tutele paesistiche del PUP: interventi soggetti ad autorizzazione "
                                 "paesaggistica provinciale o comunale (fa fede il PUP vigente).",
    "tn_reticolo_polizia_idraulica": "Fascia di 10 m dall'asse dell'idrografia del PUP: la fascia di rispetto idraulico "
                                     "si misura dal limite del demanio idrico e vale per le acque pubbliche (Servizio "
                                     "Bacini montani).",
    "tn_siti_bonifica": "Anagrafe APPA: valore indicativo, lo stato del procedimento va chiesto al Comune o all'APPA.",
    "bz_pp_tutele": "Piano paesaggistico del Comune: nelle zone di rispetto paesaggistico il piano vieta di regola "
                    "nuove costruzioni; nelle altre serve l'autorizzazione paesaggistica.",
    "bz_reticolo_polizia_idraulica": "Fascia di 10 m dall'asse della rete idrografica INSPIRE: vale per le acque "
                                     "pubbliche e si misura dalla sponda o dal piede dell'argine (Agenzia per la "
                                     "Protezione civile, polizia idraulica).",
    "tn_pup_linee_at": "Tracciato del PUP: la fascia vera (DPA) la dà il gestore.",
    "bz_linee_at": "Tracciato dal piano urbanistico comunale: la fascia vera (DPA) la dà il gestore.",
    "bz_linee_mt": "Tracciato dal piano urbanistico comunale: la fascia vera (DPA) la dà il gestore.",
}


def valuta(terreno, ctx: dict) -> list[dict]:
    def nota(e, s):
        if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(s["id"]):
            e["nota"] = ((e.get("nota") or "") + " " + NOTE[s["id"]]).strip()
        e["provincia"] = s.get("provincia")
        return e
    return valuta_regione(MODULO, terreno, ctx, nota)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.trentino_alto_adige")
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
