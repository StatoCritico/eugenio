"""Gruppo «suolo» (agente B, 30/11/2026): uso agricolo, boschi, suolo consumato, cave e miniere, dalle carte raster
nazionali a 10 m di ISPRA/SNPA (CC BY 4.0), con statistiche zonali sulla particella (rasterio).

Si riusa quello che fa già la fase 16 («Suolo e aree agricole», `fase16-suolo/suolo`): le classi (`suolo.classi`) e la
ricerca dei file più recenti nel groupware di ISPRA (`suolo.scarica.carte_recenti`); se il worker della fase 16 ha già
scaricato la carta d'uso (`/srv/energia/dati/suolo/carte/Uso_del_suolo_<anno>.tif`) la si converte senza riscaricarla.

Archivi raster (non .sqlite: proposta di estensione del contratto nel resoconto), nella cartella dei dati:
  uso_suolo_ispra.tif   + .json   Carta nazionale di uso del suolo ISPRA (2023, 10 m, EPSG:3035, int16): usi agricoli 11
                                  seminativi, 12 foraggere, 13 colture permanenti, 14 aree agroforestali, 16 altri usi
                                  agricoli; 2 forestale; 3 cave e miniere; 4 urbano; 5 acque; 61 zone umide; 62 altri usi
  consumo_suolo_ispra.tif + .json Carta nazionale del consumo di suolo ISPRA (ultimo anno, 10 m): classi 111–126 suolo
                                  consumato (125 fotovoltaico a terra, 123–124 aree estrattive), 2xx non consumato
Entrambi convertiti in COG (tasselli 512 × 512, DEFLATE) perché la lettura a finestra di una particella costi poco.

Strati del registro (gruppo «suolo», campo `archivio` = file raster):
  uso_suolo_agricolo   informa    quota agricola del terreno (dato per l'agente C: FV con moduli a terra in zone agricole,
                                  D.Lgs. 190/2024 art. 11-bis c. 2, introdotto dal D.L. 175/2025, conv. L. 4/2026; l'art.
                                  20 c. 1-bis del D.Lgs. 199/2021 è abrogato dal 22/11/2025)
  uso_suolo_bosco      segnala    uso forestale (ripiego: il vincolo paesaggistico dei boschi, art. 142 c. 1 lett. g, è
                                  dell'agente A con le carte forestali regionali)
  suolo_consumato      informa    suolo già consumato/artificiale (per le aree idonee: superfici già impermeabilizzate,
                                  piazzali, aree produttive)
  cave_miniere         idonea     cave e miniere (uso 3, consumo 123–124): idonee se cessate, non recuperate o abbandonate
                                  (D.Lgs. 190/2024 art. 11-bis c. 1 lett. c): da verificare lo stato della cava. Esito con
                                  `fasce` (quota del terreno entro 100, 150, 300, 500 m e le distanze delle regole) dai
                                  pixel delle due carte trasformati in poligoni

Ogni esito porta anche `effetto_prudente` (lettura «prudente», decisione V1 aperta) dal registro.

Uso:
    python -m fv_vincoli scarica --gruppo suolo [--dest DIR]
    python -m fv_vincoli.strati_suolo scarica [--uso FILE.tif] [--consumo FILE.tif] [--dest DIR]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import shapely

from . import DATI, TEMPORANEI, registro
from .archivio import NOTA_MANCA, esito_vuoto, in_metri
from .strati_rischi import distanze_fasce, fasce, letture

log = logging.getLogger(__name__)
MODULO = "strati_suolo"
QUI = Path(__file__).resolve().parent
FILE_USO = "uso_suolo_ispra.tif"
FILE_CONSUMO = "consumo_suolo_ispra.tif"
# carte già scaricate dal worker della fase 16 (SUOLO_DATI/carte)
CARTE_FASE16 = Path(os.environ.get("SUOLO_DATI") or (Path(os.environ.get("DATI", "/srv/energia/dati")) / "suolo")) / "carte"
# Bosco nella carta dell'uso del suolo (decisione di Paolo, 02/12/2026, DH): resta «segnala» come minimo, con questa nota
# (anche per er_uso_suolo_bosco dell'Emilia-Romagna).
NOTA_BOSCO = ("La carta dell'uso del suolo rileva un bosco: se lo è ai sensi del D.Lgs. 34/2018 servono l'autorizzazione "
              "alla trasformazione e la compensazione (art. 8).")
SOGLIA_QUOTA = 0.005          # sotto lo 0,5 % del terreno (bordi, pixel misti) l'uso non si conta
NOMI_CONSUMO = {"edifici": "Edifici", "strade": "Strade e infrastrutture", "piazzali": "Piazzali e aree produttive",
                "cantieri": "Cantieri", "cave": "Cave e discariche", "fv": "Fotovoltaico a terra", "altro": "Altro"}


def _fase16():
    """Il pacchetto `suolo` della fase 16 con `classi` e `scarica` (nell'immagine dell'api è /app/suolo; sull'host si
    prende dal repository)."""
    import importlib
    try:
        importlib.import_module("suolo.classi")
    except ImportError:
        p = QUI.parents[1] / "fase16-suolo"
        if p.is_dir() and str(p) not in sys.path:
            sys.path.insert(0, str(p))
        importlib.import_module("suolo.classi")
    try:
        importlib.import_module("suolo.scarica")
    except ImportError:            # noqa: S110 - serve solo per scaricare (sull'host)
        pass
    return importlib.import_module("suolo")


def classi():
    """(usi agricoli, altri usi, gruppo di consumo per classe) dalla fase 16."""
    s = _fase16()
    return s.classi.USI_AGRICOLI, s.classi.USI_ALTRI, s.classi.GRUPPO_DI


def miei_strati(strati: list[dict] | None = None) -> list[dict]:
    return [s for s in (strati if strati is not None else registro()) if s["modulo"] == MODULO]


# ---------------------------------------------------------------------------------------------- statistiche zonali
def conta_classi(tif: Path, terreno) -> dict:
    """Pixel della carta dentro il terreno (shapely EPSG:4326): {"classi": {valore: m²}, "valida_m2", "pixel_m2",
    "superficie_m2"}. Lettura a finestra (rasterio), maschera dal poligono riproiettato nel sistema della carta: pixel
    contati se il centro è dentro; per un terreno più piccolo di un pixel, tutti i pixel toccati."""
    import rasterio
    from rasterio.features import geometry_mask
    from rasterio.windows import from_bounds
    from pyproj import Transformer
    from shapely.geometry import mapping
    with rasterio.open(tif) as src:
        t = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
        g = shapely.transform(terreno, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))
        o, s, e, n = g.bounds
        a = src.transform
        w = from_bounds(o - abs(a.a), s - abs(a.e), e + abs(a.a), n + abs(a.e), a)
        w = w.round_offsets().round_lengths()
        w = w.intersection(rasterio.windows.Window(0, 0, src.width, src.height))
        dati = src.read(1, window=w)
        tw = src.window_transform(w)
        pix = abs(a.a * a.e)
        geom = [mapping(g)]
        m = geometry_mask(geom, out_shape=dati.shape, transform=tw, invert=True)
        if not m.any():
            m = geometry_mask(geom, out_shape=dati.shape, transform=tw, invert=True, all_touched=True)
        nd = src.nodata
    valori = dati[m]
    if nd is not None:
        valori = valori[valori != nd]
    v, c = np.unique(valori, return_counts=True)
    sup = float(in_metri(terreno).area)
    tot = float(c.sum()) * pix
    # le quote si riferiscono ai pixel validi, riportati alla superficie vera del terreno
    fatt = sup / tot if tot > 0 else 0.0
    return {"classi": {int(k): float(n) * pix * fatt for k, n in zip(v, c)}, "valida_m2": min(sup, tot * fatt) if tot else 0.0,
            "pixel_m2": pix, "superficie_m2": sup, "pixel": int(c.sum())}


def poligoni_classi(tif: Path, terreno, valori, margine_m: float) -> list:
    """Poligoni (shapely EPSG:4326) dei pixel della carta con valore in `valori` entro `margine_m` dal terreno (finestra
    allargata, rasterio.features.shapes): servono per le `fasce` (distanza delle cave dal terreno)."""
    import rasterio
    from rasterio.features import shapes
    from rasterio.windows import Window, from_bounds
    from pyproj import Transformer
    from shapely.geometry import shape
    with rasterio.open(tif) as src:
        t = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
        g = shapely.transform(terreno, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))
        o, s, e, n = g.buffer(margine_m + 2 * abs(src.transform.a)).bounds
        w = from_bounds(o, s, e, n, src.transform).round_offsets().round_lengths()
        w = w.intersection(Window(0, 0, src.width, src.height))
        dati = src.read(1, window=w)
        tw = src.window_transform(w)
        indietro = Transformer.from_crs(src.crs, "EPSG:4326", always_xy=True)
    m = np.isin(dati, list(valori))
    if not m.any():
        return []
    out = []
    for geo, _v in shapes(m.astype("uint8"), mask=m, transform=tw):
        p = shape(geo)
        out.append(shapely.transform(p, lambda c: np.column_stack(indietro.transform(c[:, 0], c[:, 1]))))
    return out


def scheda(tif: Path) -> dict:
    j = Path(tif).with_suffix(".json")
    try:
        return json.loads(j.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _esito(s: dict, area: float, sup: float, elementi: list[dict], info: dict, nota: str = "") -> dict:
    e = esito_vuoto(s, "nessuna", nota, info)
    q = area / sup if sup > 0 else 0.0
    if q >= SOGLIA_QUOTA:
        e.update(esito="interferenza", area_m2=round(area, 1), quota=round(min(1.0, q), 4), distanza_m=0.0,
                 elementi=sorted(elementi, key=lambda x: -x["area_m2"])[:10])
    return e


def quota_agricola(terreno, ctx: dict) -> dict:
    """Dato per l'agente C (aree agricole): {"disponibile", "quota", "area_m2", "classi": {nome: m²}, "fonte", "anno"}."""
    dati = Path(ctx.get("dati") or DATI)
    tif = dati / FILE_USO
    if not tif.exists():
        return {"disponibile": False, "nota": NOTA_MANCA}
    agr, _altri, _ = classi()
    r = conta_classi(tif, terreno)
    cl = {agr[k]: round(a, 1) for k, a in r["classi"].items() if k in agr}
    area = sum(cl.values())
    info = scheda(tif)
    return {"disponibile": True, "quota": round(area / r["superficie_m2"], 4) if r["superficie_m2"] else 0.0,
            "area_m2": round(area, 1), "classi": cl, "fonte": info.get("fonte", "ISPRA/SNPA"), "anno": info.get("anno", "")}


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti degli strati del gruppo «suolo» (§ 4) dalle carte raster in ctx["dati"]."""
    dati = Path(ctx.get("dati") or DATI)
    strati = {s["id"]: s for s in miei_strati()}
    out = []
    sup = float(in_metri(terreno).area)
    try:
        agr, altri, gruppo_di = classi()
    except ImportError:
        return [letture(esito_vuoto(s, "non_disponibile", "classi della fase 16 non trovate"), s) for s in strati.values()]
    uso = cons = None
    tif_uso, tif_cons = dati / FILE_USO, dati / FILE_CONSUMO
    try:
        uso = conta_classi(tif_uso, terreno) if tif_uso.exists() else None
    except Exception as e:           # noqa: BLE001 - carta illeggibile: non disponibile, mai «nessuna»
        log.exception("suolo: carta d'uso non letta")
        uso = e
    try:
        cons = conta_classi(tif_cons, terreno) if tif_cons.exists() else None
    except Exception as e:           # noqa: BLE001
        log.exception("suolo: carta del consumo non letta")
        cons = e
    iu, ic = scheda(tif_uso), scheda(tif_cons)

    def manca(s, r):
        return esito_vuoto(s, "non_disponibile", NOTA_MANCA if r is None else f"carta non leggibile ({r.__class__.__name__})")

    for sid, s in strati.items():
        if sid in ("uso_suolo_agricolo", "uso_suolo_bosco"):
            if not isinstance(uso, dict):
                out.append(manca(s, uso))
                continue
            scelte = agr if sid == "uso_suolo_agricolo" else {k: v for k, v in altri.items() if k == 2}
            el = [{"nome": scelte[k], "tipo": str(k), "distanza_m": 0.0, "area_m2": round(a, 1)}
                  for k, a in uso["classi"].items() if k in scelte]
            area = sum(x["area_m2"] for x in el)
            nota = ""
            if sid == "uso_suolo_agricolo":
                nota = (f"Quota agricola {round(100 * area / sup) if sup else 0} % (Carta di uso del suolo ISPRA "
                        f"{iu.get('anno', '')}, 10 m): uso del suolo rilevato, non la destinazione urbanistica (zona E "
                        "del PRG): fa fede il certificato di destinazione urbanistica.")
            else:
                nota = ("Uso forestale nella carta ISPRA (ripiego): la qualifica di bosco e il vincolo paesaggistico "
                        "(D.Lgs. 42/2004 art. 142 c. 1 lett. g) vanno verificati sulla carta forestale regionale. " + NOTA_BOSCO)
            out.append(_esito(s, area, sup, el, iu, nota if area / max(sup, 1) >= SOGLIA_QUOTA else ""))
        elif sid == "suolo_consumato":
            if not isinstance(cons, dict):
                out.append(manca(s, cons))
                continue
            per = {}
            for k, a in cons["classi"].items():
                if 100 <= k < 200 or k == 1:
                    g = gruppo_di.get(k, "altro")
                    per[g] = per.get(g, 0.0) + a
            el = [{"nome": NOMI_CONSUMO.get(g, g), "tipo": g, "distanza_m": 0.0, "area_m2": round(a, 1)} for g, a in per.items()]
            area = sum(per.values())
            nota = ("Suolo già consumato (Carta nazionale del consumo di suolo ISPRA): favorevole per le aree idonee se "
                    "piazzale, area produttiva o superficie edificata (D.Lgs. 190/2024 art. 11-bis).") if area else ""
            if per.get("fv"):
                nota += f" Fotovoltaico a terra già presente: {round(per['fv'])} m²."
            out.append(_esito(s, area, sup, el, ic, nota.strip()))
        elif sid == "cave_miniere":
            if not isinstance(uso, dict) and not isinstance(cons, dict):
                out.append(manca(s, uso if uso is not None else cons))
                continue
            a_uso = uso["classi"].get(3, 0.0) if isinstance(uso, dict) else 0.0
            a_cons = sum(a for k, a in cons["classi"].items() if k in (123, 124)) if isinstance(cons, dict) else 0.0
            el = []
            if a_uso:
                el.append({"nome": "Cave e miniere (uso del suolo)", "tipo": "uso 3", "distanza_m": 0.0, "area_m2": round(a_uso, 1)})
            if a_cons:
                el.append({"nome": "Aree estrattive (consumo di suolo)", "tipo": "123-124", "distanza_m": 0.0,
                           "area_m2": round(a_cons, 1)})
            # due carte con griglie diverse: si prende la più estesa delle due (non la somma, per non contare due volte)
            area = max(a_uso, a_cons)
            e = _esito(s, area, sup, el, iu or ic,
                       "Area idonea solo se la cava o miniera è cessata, non recuperata o abbandonata o non più "
                       "sfruttabile (D.Lgs. 190/2024 art. 11-bis c. 1 lett. c): verificare con la Regione." if area else "")
            try:
                dist = distanze_fasce(s)
                geo = []
                if isinstance(uso, dict):
                    geo += poligoni_classi(tif_uso, terreno, {3}, max(dist))
                if isinstance(cons, dict):
                    geo += poligoni_classi(tif_cons, terreno, {123, 124}, max(dist))
                e["fasce"] = fasce(terreno, geo, dist)
                d = next((f["distanza_m"] for f in e["fasce"] if f["distanza_m"] is not None), None)
                if e["esito"] == "nessuna" and d is not None and d <= float(s.get("vicino_m") or 0):
                    e.update(esito="vicino", distanza_m=d,
                             nota=f"Cava o miniera a {round(d)} m dal terreno (carte ISPRA): vedi le fasce per le aree "
                                  "idonee che dipendono dalla distanza.")
            except Exception as ex:      # noqa: BLE001 - fasce non calcolate: l'esito resta
                log.exception("suolo: fasce delle cave non calcolate")
                e["nota"] = (e.get("nota") or "") + f" Fasce non calcolate ({ex.__class__.__name__})."
            out.append(e)
        else:
            out.append(esito_vuoto(s, "non_disponibile", "strato senza valutazione"))
    return [letture(e, strati[e["strato"]]) for e in out]


# ---------------------------------------------------------------------------------------------- preparazione
def prepara_cog(src: Path, dst: Path, info: dict) -> Path:
    """Copia la carta in COG (tasselli 512, DEFLATE, senza panoramiche: servono solo letture a finestra) con scrittura
    sicura, e scrive la scheda <id>.json accanto."""
    import rasterio.shutil
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.tmp{os.getpid()}.tif")
    tmp.unlink(missing_ok=True)
    rasterio.shutil.copy(str(src), str(tmp), driver="COG", COMPRESS="DEFLATE", BLOCKSIZE=512, OVERVIEWS="NONE",
                         BIGTIFF="IF_SAFER", NUM_THREADS="ALL_CPUS")
    os.replace(tmp, dst)
    with rasterio.open(dst) as r:
        info = {**info, "crs": str(r.crs), "passo_m": abs(r.transform.a), "larghezza": r.width, "altezza": r.height,
                "data_costruzione": dt.date.today().isoformat(), "formato": "COG"}
    dst.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return dst


RE_CARTA = re.compile(r'href="([^"]*/download/[^"]*/([^"/]*?(\d{4})[^"/]*\.tif))"', re.I)


def carta_consumo_recente(c) -> dict | None:
    """La carta annuale del consumo di suolo più recente nel groupware (cartella carta-nazionale-consumo-suolo-<anno>):
    un .tif col nome che contiene l'anno, non un periodo («2024-2025»), a 10 m (non «2_5m»). Da verificare dal server:
    i nomi dei file cambiano tra le edizioni (ricerche/B_rischi_suolo_sole.md)."""
    S = _fase16().scarica
    anno = S._piu_recente(S.RE_CARTA_ANNO, S._testo(c, S.CARTELLA_CONSUMO))
    if not anno:
        return None
    html = S._testo(c, anno["url"])
    cand = [m for m in RE_CARTA.finditer(html)
            if not re.search(r"\d{4}\s*[-_]\s*\d{4}", m.group(2)) and not re.search(r"2[_.,]5", m.group(2))]
    if not cand:
        return None
    m = max(cand, key=lambda m: int(m.group(3)))
    return {"url": m.group(1), "nome": m.group(2), "anno": int(m.group(3))}


def scarica(dest: Path = DATI, uso: Path | None = None, consumo: Path | None = None, tmp: Path | None = None) -> dict:
    """Prepara uso_suolo_ispra.tif e consumo_suolo_ispra.tif in `dest`. Carta d'uso: `uso` se dato, poi quella del worker
    della fase 16 (SUOLO_DATI/carte), altrimenti la più recente del groupware ISPRA. Carta del consumo: `consumo` se
    dato, altrimenti la più recente del groupware. ~1,5 GB temporanei, cancellati alla fine."""
    from .scaricatori import client, scarica_file
    dest, tmp = Path(dest), Path(tmp or TEMPORANEI) / "suolo"
    tmp.mkdir(parents=True, exist_ok=True)
    esito: dict = {}
    c = None
    base = {"fonte": "ISPRA/SNPA", "licenza": "CC BY 4.0",
            "attribuzione": "ISPRA/SNPA (CC BY 4.0); la carta d'uso integra dati Copernicus (© Unione europea)"}
    try:
        # carta d'uso
        try:
            f_uso, anno_uso, url_uso = (Path(uso), None, "") if uso else (None, None, "")
            if f_uso is None:
                locali = sorted(CARTE_FASE16.glob("Uso_del_suolo_*.tif")) if CARTE_FASE16.exists() else []
                if locali:
                    f_uso = locali[-1]
            if f_uso is None:
                c = c or client(1800)
                k = _fase16().scarica.carte_recenti(c)["uso"]
                if not k:
                    raise RuntimeError("carta d'uso non trovata nel groupware ISPRA")
                f_uso, url_uso = tmp / k["nome"], k["url"]
                scarica_file(k["url"], f_uso, c)
            m = re.search(r"(\d{4})", f_uso.name)
            anno_uso = m.group(1) if m else ""
            prepara_cog(f_uso, dest / FILE_USO, {**base, "id": "uso_suolo_ispra", "nome": "Carta nazionale di uso del suolo",
                                                   "anno": anno_uso, "url": url_uso, "origine": f_uso.name})
            esito["uso"] = {"file": f_uso.name, "anno": anno_uso}
        except Exception as e:      # noqa: BLE001
            log.exception("suolo: carta d'uso non preparata")
            esito["uso"] = f"errore: {e.__class__.__name__}: {e}"[:300]
        # carta del consumo
        try:
            if consumo:
                f_c, url_c = Path(consumo), ""
            else:
                c = c or client(1800)
                k = carta_consumo_recente(c)
                if not k:
                    raise RuntimeError("carta annuale del consumo di suolo non trovata nel groupware ISPRA")
                f_c, url_c = tmp / k["nome"], k["url"]
                scarica_file(k["url"], f_c, c)
            m = re.search(r"(\d{4})", f_c.name)
            prepara_cog(f_c, dest / FILE_CONSUMO, {**base, "id": "consumo_suolo_ispra",
                                                    "nome": "Carta nazionale del consumo di suolo",
                                                    "anno": m.group(1) if m else "", "url": url_c, "origine": f_c.name})
            esito["consumo"] = {"file": f_c.name}
        except Exception as e:      # noqa: BLE001
            log.exception("suolo: carta del consumo non preparata")
            esito["consumo"] = f"errore: {e.__class__.__name__}: {e}"[:300]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return esito


def costruisci(dest: Path = DATI) -> dict:
    """Niente da costruire oltre alle carte (scarica le prepara già): dice cosa c'è."""
    dest = Path(dest)
    return {f: (dest / f).exists() for f in (FILE_USO, FILE_CONSUMO)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fv_vincoli.strati_suolo", description="Carte del gruppo «suolo» (agente B)")
    p.add_argument("comando", choices=("scarica", "costruisci"))
    p.add_argument("--dest", type=Path, default=DATI)
    p.add_argument("--uso", type=Path, default=None, help="carta d'uso già scaricata (Uso_del_suolo_<anno>.tif)")
    p.add_argument("--consumo", type=Path, default=None, help="carta del consumo di suolo già scaricata")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    r = scarica(a.dest, a.uso, a.consumo) if a.comando == "scarica" else costruisci(a.dest)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
