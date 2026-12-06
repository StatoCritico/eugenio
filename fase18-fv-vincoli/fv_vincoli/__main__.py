"""Riga di comando della fase 18 (sull'host, venv della fase 18).

  python -m fv_vincoli info [--dati DIR]                    strati del registro, moduli presenti e archivi pronti
  python -m fv_vincoli scarica --gruppo ambiente [--dest DIR]   chiama scarica(dest) dei moduli del gruppo (o --modulo X;
                                                                --gruppo infrastrutture = modulo strati_infrastrutture)
  python -m fv_vincoli costruisci [--gruppo X] [--dest DIR]     chiama costruisci(dest) dei moduli (tutti se senza gruppo)
  python -m fv_vincoli analizza --particella H294:_:73:140 [--particella …] --potenza 900 [--cer] [--agrivoltaico]
                                [--geojson terreno.geojson] [--dati DIR] [--wfs --centro LON,LAT] [--fasce 1,3,5,10,20]
                                [--lettura norma|prudente] [--margine 5] [--pezzo-min 5000] [--comune-istat 099014]
                                [--pendenza-norma 20] [--pendenza-prudente 15] [--sin-non-idonei] [--fascia-strade 20] [--pdf relazione.pdf]
      analisi completa da riga di comando (JSON). La particella si legge da un GeoJSON (--geojson) o, con --wfs, dal
      WFS catastale dell'Agenzia delle Entrate (CC BY 4.0) con la stessa ricerca dell'api (fogli del comune, poi particelle
      del foglio): «belfiore:sezione:foglio:particella», sezione «_» se non c'è. Con --punto LON,LAT (ripetibile, con
      --wfs) la particella che contiene il punto.
      Tappa 1 (01/12/2026): se c'è il repository intero, il comando usa i moduli del server della fase 4 (`servizio`:
      quote dal DTM con l'HR-DTM-5m o il Copernicus, PVGIS con la copia su disco, cabine primarie dalla tabella di
      raccordo; con fastapi nel venv), altrimenti PVGIS diretto e le cabine primarie dell'archivio OpenStreetMap
      `stazioni_elettriche`; il comune (ISTAT e regione) si ricava dal centro del terreno se non è indicato; --pdf scrive
      la relazione con le funzioni della fase 4.

I moduli si agganciano per nome dal registro (campo `modulo`): si chiamano solo se esistono, senza importare quelli che
mancano (li scrivono gli altri agenti nei loro rami).
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import DATI, GRUPPI, REGISTRO, file_archivio, modulo, moduli, registro


def _moduli_scelti(strati: list[dict], gruppo: str | None, nome: str | None) -> list[str]:
    """Moduli da chiamare: quello indicato, oppure quelli degli strati del gruppo; `--gruppo X` vale anche come nome breve
    del modulo (`strati_X` o `X`, es. `--gruppo infrastrutture` → `strati_infrastrutture`, i cui strati stanno nel gruppo
    «idonee»)."""
    if nome:
        return [nome]
    scelti = moduli([s for s in strati if not gruppo or s["gruppo"] == gruppo])
    if gruppo:
        trovati = [n for n in (f"strati_{gruppo}", gruppo) if n in moduli(strati) or modulo(n) is not None]
        if not trovati and gruppo not in GRUPPI:
            trovati = [f"strati_{gruppo}"]          # così il resoconto dice «modulo assente» invece di non dire niente
        scelti += [n for n in trovati[:1] if n not in scelti]
    return scelti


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


def _riga_particella(d: dict, geom) -> dict:
    """Voce della tabella per particella (analisi.aree_utili) da una particella del WFS o da un GeoJSON."""
    # dal WFS i dati catastali stanno in «parti»; in un GeoJSON possono stare anche al primo livello (04/12/2026: con
    # le proprietà piatte la relazione usciva con «foglio  particella» vuoti)
    parti = d.get("parti") or d
    return {"riferimento": d.get("riferimento") or "terreno", "geometria": geom,
            "comune": parti.get("belfiore") or parti.get("comune") or "", "sezione": parti.get("sezione") or "",
            "foglio": str(parti.get("foglio") or ""), "particella": str(parti.get("particella") or "")}


def _terreno(a) -> tuple[object, list[dict]]:
    """(terreno, particelle per la tabella)."""
    from shapely.geometry import shape
    from shapely.ops import unary_union
    pezzi, righe = [], []
    if a.geojson:
        d = json.loads(Path(a.geojson).read_text(encoding="utf-8"))
        feats = d.get("features") or [d if d.get("type") == "Feature" else {"type": "Feature", "geometry": d}]
        for f in feats:
            g = shape(f["geometry"])
            pezzi.append(g)
            righe.append(_riga_particella(f.get("properties") or {}, g))
    if (a.particella or a.punto) and not a.wfs:
        raise SystemExit("per leggere una particella dai dati catastali o da un punto serve --wfs (o un --geojson)")
    for p in a.particella or []:
        from .particelle import particella_da_wfs
        b, sez, fog, par = (p.split(":") + ["", "", ""])[:4]
        centro = tuple(float(x) for x in a.centro.split(",")) if a.centro else None
        d = particella_da_wfs(b, "" if sez == "_" else sez, fog, par, centro)
        pezzi.append(d["geometria"])
        righe.append(_riga_particella(d, d["geometria"]))
    for pt in a.punto or []:
        from .particelle import particella_nel_punto, wfs_semplice
        lon, lat = (float(x) for x in pt.split(","))
        d = particella_nel_punto(wfs_semplice, lon, lat)
        if not d:
            raise SystemExit(f"nessuna particella nel punto {pt}")
        pezzi.append(d["geometria"])
        righe.append(_riga_particella(d, d["geometria"]))
    if not pezzi:
        raise SystemExit("indica il terreno: --particella … --wfs, --punto LON,LAT --wfs oppure --geojson")
    return unary_union(pezzi), righe


def aggancia_server() -> bool:
    """Rende importabile `servizio` (fase 4) se il pacchetto sta nel repository intero e fastapi c'è: così sole.py legge le
    quote dal DTM del server (regionali → HR-DTM-5m → Copernicus) e PVGIS passa dalla copia su disco. False se no."""
    try:
        import importlib.util
        if importlib.util.find_spec("fastapi") is None:
            return False
        radice = Path(__file__).resolve().parents[2] / "fase4-server"
        if (radice / "servizio").is_dir() and str(radice) not in sys.path:
            sys.path.append(str(radice))
        import servizio.terreno  # noqa: F401
        return True
    except Exception:   # noqa: BLE001
        logging.info("fv_vincoli: moduli del server non disponibili, PVGIS diretto e niente DTM del server")
        return False


# Gestori di rete riconosciuti nel ripiego OSM (04/12/2026: a Coriano la «cabina primaria più vicina» era «Hera
# Coriano», sottostazione privata a 132 kV del termovalorizzatore di Hera Ambiente).
import re as _re  # noqa: E402
GESTORI_RETE = _re.compile(r"e-?distribuzione|enel|terna|areti|unareti|inrete|ireti|edyna|set distribuzione|"
                           r"acegas|deval|a2a reti|reti distribuzione|distribuzione", _re.I)


def gestore_di_rete(attr: dict) -> bool | None:
    """True se la stazione OSM è di un distributore o di Terna (o `substation=distribution`), False se ha un gestore che
    non lo è (stazione di un utente), None se il gestore non c'è."""
    op = str((attr or {}).get("operator") or "").strip()
    if (attr or {}).get("substation") == "distribution" or (op and GESTORI_RETE.search(op)):
        return True
    return False if op else None


def cabine_vicine(terreno, dati: Path, n: int = 12, raggio_km: float = 60.0) -> tuple[list[dict], str]:
    """Cabine primarie più vicine al terreno: dalla tabella di raccordo del server (servizio.rete, posizioni OSM con il
    codice dell'area GSE) se c'è, altrimenti dall'archivio `stazioni_elettriche` (OpenStreetMap, ODbL: cabine primarie
    e stazioni della RTN). (elenco, fonte)."""
    c = terreno.centroid
    try:
        from servizio.fv_vincoli import cabine_vicine as dal_server
        cab = dal_server(c.x, c.y, n)
        if cab:
            return cab, "tabella di raccordo delle cabine primarie del server (OpenStreetMap, ODbL)"
    except Exception:   # noqa: BLE001
        pass
    from .archivio import bbox_allargato, cerca, in_metri
    f = file_archivio("stazioni_elettriche", dati)
    if not f.exists():
        return [], ""
    t_m = in_metri(terreno)
    voci = []
    for g, nome, tipo, attr in cerca(f, bbox_allargato(terreno, raggio_km * 1000)):
        if tipo not in ("cabina_primaria", "stazione_rtn"):
            continue
        rete = gestore_di_rete(attr)
        if rete is False:                     # stazione di un utente (industria, termovalorizzatore…): non è una CP
            continue
        p = g.representative_point() if g.geom_type != "Point" else g
        voci.append((float(t_m.distance(in_metri(g))), {"lon": round(p.x, 6), "lat": round(p.y, 6), "nome": nome or "",
                     "codice_cp": "", "area_gse": "",
                     "gestore": (attr or {}).get("operator") or "non indicato in OpenStreetMap: da verificare", "tipo": tipo,
                     "fonte": "OpenStreetMap (ODbL 1.0)"}))
    voci.sort(key=lambda v: v[0])
    return [v for _d, v in voci[:n]], "archivio stazioni_elettriche (OpenStreetMap, ODbL 1.0)"


URL_GSE_AREE = "https://services-eu1.arcgis.com/sawHMGY9o8rHlY2j/arcgis/rest/services/AC_Comuni_2025/FeatureServer/0/query"


def area_gse_nel_punto(lon: float, lat: float, timeout: float = 20.0) -> str | None:
    """(04/12/2026) Codice dell'area convenzionale del GSE che contiene il punto (servizio pubblico del GSE), o None."""
    import json
    import urllib.parse
    import urllib.request
    q = urllib.parse.urlencode({"f": "json", "geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "inSR": "4326",
                                "spatialRel": "esriSpatialRelIntersects", "outFields": "COD_AC", "returnGeometry": "false"})
    try:
        with urllib.request.urlopen(f"{URL_GSE_AREE}?{q}", timeout=timeout) as r:
            d = json.load(r)
        f = (d.get("features") or [None])[0]
        return (f or {}).get("attributes", {}).get("COD_AC") or None
    except Exception as e:   # noqa: BLE001
        logging.warning("fv_vincoli: area GSE non letta (%s)", e)
        return None


def comune_del_punto(lon: float, lat: float) -> dict:
    """{istat, nome, regione} del comune che contiene il punto (confini ISTAT generalizzati dei file di mappa del sito)."""
    try:
        from .impianti_fv import Comuni, comuni_mappa
        c = Comuni(comuni_mappa()).trova(lon, lat)
        return {"istat": c["istat"], "nome": c["nome"], "regione": c["regione_nome"]} if c else {}
    except Exception:   # noqa: BLE001 - senza i file di mappa: comune non indicato
        return {}


def scrivi_pdf(esito: dict, uscita: Path) -> bool:
    """Relazione PDF con le funzioni della fase 4 (fv_vincoli_relazione: mappa con le ortofoto AGEA se arrivano, altrimenti
    lo schema)."""
    try:
        import asyncio
        from servizio import fv_vincoli_relazione as REL
    except Exception as e:   # noqa: BLE001
        logging.warning("relazione PDF non scritta: moduli della fase 4 non disponibili (%s)", e)
        return False
    try:
        m = asyncio.run(REL.mappa(esito))
    except Exception as e:   # noqa: BLE001
        logging.warning("mappa della relazione non preparata (%s): schema senza ortofoto", e)
        m = None
    Path(uscita).write_bytes(REL.pdf(esito, m))
    return True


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
    a_.add_argument("--punto", action="append", help="lon,lat: la particella che contiene il punto (con --wfs, ripetibile)")
    a_.add_argument("--potenza", type=float, required=True, help="potenza di riferimento in kWp")
    a_.add_argument("--cer", action="store_true")
    a_.add_argument("--agrivoltaico", action="store_true")
    a_.add_argument("--consumo", default=None, help="lon,lat del punto di consumo della CER: stessa area GSE del terreno?")
    a_.add_argument("--fasce", default=None, help="fasce del cumulo in km separate da virgole (predefinite 1,3,5,10,20; al più 50)")
    a_.add_argument("--raggio", type=float, default=None, help="(vecchio) raggio del cumulo in km: fasce predefinite fino a lì")
    a_.add_argument("--lettura", choices=("norma", "prudente"), default="prudente")
    a_.add_argument("--margine", type=float, default=5.0, help="margine dai confini in m (predefinito 5)")
    a_.add_argument("--pezzo-min", type=float, default=None, help="pezzo minimo utile in m² (predefinito: 20 %% della superficie necessaria, almeno 2.000)")
    a_.add_argument("--pendenza-norma", type=float, default=None, help="soglia di pendenza della lettura «norma» in %% (20)")
    a_.add_argument("--pendenza-prudente", type=float, default=None, help="soglia della lettura «prudente» in %% (15)")
    a_.add_argument("--sin-non-idonei", action="store_true", help="non considerare i SIN aree idonee (predefinito: idonei)")
    a_.add_argument("--fascia-strade", type=float, default=None,
                    help="fascia in m delle strade senza classifica del DBTR (20; decisione di Paolo, 02/12/2026, D13)")
    a_.add_argument("--senza-server", action="store_true", help="non usare i moduli della fase 4 (DTM, PVGIS, cabine)")
    a_.add_argument("--pdf", type=Path, default=None, help="scrive anche la relazione PDF (funzioni della fase 4)")
    a_.add_argument("--uscita", type=Path, default=None, help="scrive il JSON in questo file invece che a schermo")
    a_.add_argument("--comune-istat", default="", help="codice ISTAT del comune (per le regole regionali)")
    a_.add_argument("--regione", default="", help="regione (se manca si ricava dal codice ISTAT)")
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
        server = False if a.senza_server else aggancia_server()
        terreno, righe = _terreno(a)
        istat, regione = a.comune_istat, a.regione
        c = terreno.centroid
        com = comune_del_punto(c.x, c.y)
        if not istat:
            istat, regione = com.get("istat", ""), regione or com.get("regione", "")
        cabine, fonte_cabine = cabine_vicine(terreno, a.dati)
        rete = None
        if server:
            try:
                from servizio.fv_vincoli import rete_vicina as rete
            except Exception:   # noqa: BLE001
                rete = None
        out = analizza(terreno, a.potenza, a.cer, a.agrivoltaico, a.dati, strati=strati, raggio_cumulo_km=a.raggio,
                       fasce_km=a.fasce, lettura=a.lettura, margine_m=a.margine, pezzo_min_m2=a.pezzo_min,
                       comune_istat=istat, regione=regione, particelle=righe or None, rete=rete,
                       pendenza_norma_pct=a.pendenza_norma, pendenza_prudente_pct=a.pendenza_prudente,
                       sin_idonei=not a.sin_non_idonei, cabine=cabine or None,
                       fascia_strade_senza_classifica_m=a.fascia_strade)
        # come la rotta POST /api/fv-vincoli/analisi (servizio.fv_vincoli.esegui): particelle, comune, gruppi, avvertenza
        from .analisi import LETTURE, riassunto_gruppi
        from .archivio import area_m2
        out["particelle"] = [{"riferimento": r_["riferimento"], **{k: r_.get(k, "") for k in ("sezione", "foglio", "particella")},
                              "comune": com.get("nome", "") if r_.get("comune") else "", "istat": istat,
                              "area_m2": round(area_m2(r_["geometria"]), 1), "origine": "wfs" if a.wfs else "geojson"}
                             for r_ in righe]
        out["comune"] = ({"istat": istat, "nome": com.get("nome", ""), "provincia": "", "regione": regione}
                         if istat else None)
        cp = (out.get("rete") or {}).get("piu_vicina")
        if cp and isinstance(out.get("cumulo"), dict):
            out["cumulo"]["cabina_primaria"] = {**(out["cumulo"].get("cabina_primaria") or {}),
                                                **{k: cp.get(k) for k in ("nome", "codice_cp", "gestore", "distanza_m",
                                                                          "livello", "area_gse")}}
        if a.cer:                    # (04/12/2026) area GSE del terreno e, con --consumo, del punto di consumo
            out["area_gse"] = area_gse_nel_punto(c.x, c.y)
            if out["area_gse"]:
                out["nota_area_gse"] = "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE"
            if a.consumo:
                lon_c, lat_c = (float(v) for v in a.consumo.split(","))
                try:
                    from servizio.fv_vincoli import confronto_consumo
                    out["consumo"] = confronto_consumo(out["area_gse"], {"indirizzo": f"punto {lat_c:.5f}, {lon_c:.5f}",
                                                                         "area_gse": area_gse_nel_punto(lon_c, lat_c)})
                except ImportError:
                    pass
        out["gruppi"] = riassunto_gruppi(out["esiti"], a.lettura)
        out["gruppi_letture"] = {l: riassunto_gruppi(out["esiti"], l) for l in LETTURE}
        try:
            from servizio.fv_vincoli import AVVERTENZA
        except Exception:   # noqa: BLE001
            AVVERTENZA = ("Primo controllo indicativo: non sostituisce il certificato di destinazione urbanistica, la "
                          "consultazione degli strumenti di pianificazione e il parere degli enti.")
        out["avvertenza"] = AVVERTENZA
        out["riga_di_comando"] = {"moduli_server": server, "cabine": fonte_cabine}
        if a.pdf:
            try:
                out["riga_di_comando"]["pdf"] = str(a.pdf) if scrivi_pdf(out, a.pdf) else ""
            except Exception as e:   # noqa: BLE001  (06/12/2026: un errore del PDF non fa perdere l'analisi)
                print(f"relazione PDF non scritta: {type(e).__name__}: {e}", file=sys.stderr)
                out["riga_di_comando"]["pdf"] = ""
                out["riga_di_comando"]["errore_pdf"] = f"{type(e).__name__}: {e}"
    testo = json.dumps(out, ensure_ascii=False, indent=1, default=str)
    if getattr(a, "uscita", None):
        Path(a.uscita).write_text(testo, encoding="utf-8")
    else:
        print(testo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
