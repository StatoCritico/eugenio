"""Motore dello scouting idroelettrico (§ 3 del contratto; agente E, 18/12/2026).

    analizza(area, parametri=None, archivi=None, *, dati_fv=None, rete_elettrica=None) -> dict

`area`: GeoJSON EPSG:4326 (geometria, Feature o FeatureCollection) del comune, della cabina primaria (poligono dell'area
GSE mandato dal browser **solo per il calcolo**: mai salvato né rimandato, nella risposta solo il codice COD_AC), del
tratto di fiume, del bacino o del poligono. `parametri`: valori dell'utente (vedi `parametri()`), più `tipo_area`
(comune | cabina | fiume | bacino | poligono), `nome_area`, `cod_ac`, `regione`, `lettura` (norma | prudente).
`archivi`: cartella degli archivi della fase 19 (`/srv/energia/dati/idro`). `dati_fv`: cartella degli archivi della
fase 18 (vincoli H5–H7 e strade H11). `rete_elettrica(lon, lat) -> dict`: funzione iniettata dall'api (fase 4: cabina
primaria più vicina, saturazione, inversione di flusso), vedi `_h10`.

Per ogni alternativa (tipi A–F) portata, deflusso ecologico, potenza, energia, regime e i controlli H1–H11 con gli esiti
`ok | segnala | condiziona | esclude | non_disponibile` nelle due letture (`norma`, `prudente`) e la classe
`idonea speditiva | da verificare | non idonea`. Regole e soglie in `regole.toml` (sezioni [scouting], [regime], …).

Decisioni di Paolo del 18/12/2026 applicate qui: regione pilota Emilia-Romagna (altrove regole nazionali e «non
disponibile» dichiarato); copertura degli impianti sotto 0,70 → tratto senza impianti noti «da verificare»; deflusso
ecologico del PTA in Emilia-Romagna e 20 % altrove; ERA (elevato non idonea sempre, buono da verificare); AMBER solo
elaborazioni (mai coordinate nella risposta); tutti i tipi A–F; area al più un comune; salto minimo 5 m e potenza minima
50 kW; nessun ricavo né prezzo dal motore (campi `costo_eur_kw` e `ricavo_eur_mwh` solo se li inserisce l'utente).
"""
from __future__ import annotations

import logging
import math
import sqlite3
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, mapping, shape

from . import CARTELLA, DATI, FONTI, regole, sezione
from . import amber as AMB
from . import canali as CAN
from . import corpi_idrici as CI
from . import archivi as ARCHIVI
from . import deflusso, energia, impianti, portate, salti
from .archivi import allarga, in_gradi, in_metri

log = logging.getLogger(__name__)

VERSIONE = 1
ESITI = ("ok", "segnala", "condiziona", "esclude", "non_disponibile")
LETTURE = ("norma", "prudente")
CLASSI = ("idonea speditiva", "da verificare", "non idonea")
GRAVITA = {"ok": 0, "non_disponibile": 1, "segnala": 1, "condiziona": 2, "esclude": 3}
# controlli il cui «non disponibile» rende la classe «da verificare» (gli altri valgono come «segnala»)
DECISIVI = ("H2", "H3", "H4", "H5", "H6", "H7")
NOMI_CONTROLLI = {"H1": "Salto e lunghezza", "H2": "Portata e potenza minima", "H3": "Tratto già sotteso o impianto vicino",
                  "H4": "Stato del corpo idrico (ERA)", "H5": "Aree non idonee e condizioni regionali",
                  "H6": "Natura 2000, parchi e riserve", "H7": "Paesaggio, beni culturali e PAI",
                  "H8": "Sbarramento esistente", "H9": "Regime amministrativo", "H10": "Rete elettrica",
                  "H11": "Accesso"}
TIPI = {"A": "salto esistente", "B": "derivazione", "C": "canale irriguo o di bonifica", "D": "acquedotto",
        "E": "rifacimento di un impianto esistente", "F": "mulino"}
TIPI_AREA = ("comune", "cabina", "fiume", "bacino", "poligono")
# parametri che l'utente può cambiare (con i nomi della risposta)
MODIFICABILI = ("L_max_m", "H_min_m", "H_min_A_m", "P_min_kw", "rendimento", "giorni_progetto", "minimo_tecnico",
                "lettura", "massimo_alternative", "tipi", "costo_eur_kw", "ricavo_eur_mwh")
NOTA_ECONOMIA = "valori inseriti dall'utente"
AVVISO_D = ("Acquedotti (tipo D): nessun dato aperto sulle condotte e sulle pressioni; un salto su una condotta esistente "
            "va chiesto al gestore del servizio idrico. Regime: PAS da 500 kW a 1 MW su condotte esistenti (D.Lgs. 190/2024 "
            "all. B lett. i-bis), PAS fino a 250 kW senza aumento di portata (lett. i-ter).")


class AreaNonAmmessa(ValueError):
    """Area dello scouting fuori dai limiti (decisione del 18/12/2026: al più un comune)."""


# ------------------------------------------------------------------------------------------------------- parametri
def parametri(utente: dict | None = None) -> dict:
    """Parametri usati: predefiniti di regole.toml ([salti], [energia], [scouting]) più quelli dell'utente (solo le
    chiavi in MODIFICABILI). ValueError per valori fuori campo."""
    s, e, c = salti.parametri(), sezione("energia"), sezione("scouting")
    p = {"L_max_m": float(s["L_max_m"]), "H_min_m": float(s["H_min_m"]), "H_min_A_m": float(s["H_min_A_m"]),
         "P_min_kw": float(c.get("P_min_kw", 50.0)), "rendimento": float(e.get("rendimento", 0.8)),
         "giorni_progetto": float(e.get("giorni_progetto", 120)), "minimo_tecnico": float(e.get("minimo_tecnico", 0.15)),
         "lettura": c.get("lettura", "prudente"), "massimo_alternative": int(c.get("massimo_alternative", 60)),
         "tipi": list(TIPI), "costo_eur_kw": None, "ricavo_eur_mwh": None}
    for k, v in (utente or {}).items():
        if k in MODIFICABILI and v is not None:
            p[k] = v
    for k in ("L_max_m", "H_min_m", "H_min_A_m", "P_min_kw", "rendimento", "giorni_progetto", "minimo_tecnico"):
        p[k] = float(p[k])
    if p["lettura"] not in LETTURE:
        raise ValueError(f"lettura «{p['lettura']}» non ammessa (norma, prudente)")
    if not (0 < p["rendimento"] <= 1) or not (0 <= p["minimo_tecnico"] < 1) or not (1 <= p["giorni_progetto"] <= 365):
        raise ValueError("rendimento in (0, 1], minimo tecnico in [0, 1), giorni di progetto fra 1 e 365")
    if not (100 <= p["L_max_m"] <= 20000) or p["H_min_m"] <= 0 or p["H_min_A_m"] <= 0 or p["P_min_kw"] < 0:
        raise ValueError("L_max_m fra 100 e 20.000 m, salti minimi positivi, potenza minima non negativa")
    p["tipi"] = [t for t in p["tipi"] if t in TIPI] or list(TIPI)
    for k in ("costo_eur_kw", "ricavo_eur_mwh"):
        if p[k] is not None:
            p[k] = float(p[k])
            if p[k] < 0:
                raise ValueError(f"{k} non può essere negativo")
    p["massimo_alternative"] = max(1, min(500, int(p["massimo_alternative"])))
    return p


# ----------------------------------------------------------------------------------------------------- area e archivi
def geometria(area) -> object:
    """Area GeoJSON (geometria, Feature, FeatureCollection) o shapely → (Multi)Polygon shapely EPSG:4326 valido."""
    if hasattr(area, "geom_type"):
        g = area
    elif isinstance(area, dict) and area.get("type") == "FeatureCollection":
        g = shapely.union_all([shape(f["geometry"]) for f in area.get("features", []) if f.get("geometry")])
    elif isinstance(area, dict) and area.get("type") == "Feature":
        g = shape(area["geometry"])
    elif isinstance(area, dict):
        g = shape(area)
    else:
        raise ValueError("area non riconosciuta: serve un GeoJSON in EPSG:4326")
    if not g.is_valid:
        g = shapely.make_valid(g)
    g = shapely.union_all([x for x in getattr(g, "geoms", [g]) if x.geom_type in ("Polygon", "MultiPolygon")]) \
        if g.geom_type == "GeometryCollection" else g
    if g.is_empty or g.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError("l'area dello scouting deve essere un poligono")
    o, s, e, n = g.bounds
    if not (-30 <= o <= e <= 45 and 30 <= s <= n <= 72):
        raise ValueError("coordinate fuori dall'Europa: l'area va data in EPSG:4326 (lon, lat)")
    return g


def controlla_area(g, tipo_area: str | None, area_max_km2: float) -> float:
    """Superficie (km²) e controllo della decisione del 18/12/2026: un comune passa sempre; le altre aree al più
    `area_max_km2`; province e regioni mai."""
    km2 = float(in_metri(g).area) / 1e6
    t = (tipo_area or "poligono").strip().lower()
    if t in ("provincia", "regione"):
        raise AreaNonAmmessa("lo scouting si fa su un comune alla volta (decisione del 18/12/2026): scegliere un comune "
                             "della provincia")
    if t != "comune" and km2 > area_max_km2:
        raise AreaNonAmmessa(f"area di {km2:,.0f} km² oltre il massimo di {area_max_km2:,.0f} km² per un'area che non è un "
                             "comune (decisione del 18/12/2026: al più un comune per analisi)".replace(",", "."))
    return km2


def _estensione(p: Path):
    try:
        db = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
        try:
            return db.execute("SELECT MIN(minx), MIN(miny), MAX(maxx), MAX(maxy) FROM tratti_rt").fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return None


def trova_rete(archivi: Path, g, regione: str | None = None) -> tuple[Path | None, str | None]:
    """Archivio della rete che copre l'area (`rete_<regione>.sqlite`) e il nome della regione."""
    from .rete import NOMI_REGIONI  # noqa: PLC0415
    cand = sorted(Path(archivi).glob("rete_*.sqlite"))
    o, s, e, n = g.bounds
    trovati = []
    for p in cand:
        slug = p.stem[len("rete_"):]
        nome = NOMI_REGIONI.get(slug, slug)
        x = _estensione(p)
        if x and x[0] is not None and not (x[2] < o or x[0] > e or x[3] < s or x[1] > n):
            trovati.append((p, nome))
    if regione:
        for p, nome in trovati:
            if _norm(nome) == _norm(regione):
                return p, nome
    if trovati:
        return trovati[0]
    return None, None


def _norm(s) -> str:
    return "".join(ch for ch in str(s or "").lower() if ch.isalnum())


def _er(regione) -> bool:
    return _norm(regione) in ("emiliaromagna", "er")


def importa_fv():
    """Pacchetto `fv_vincoli` della fase 18 (None se non c'è: H5–H7 diventano «non disponibile»)."""
    try:
        import fv_vincoli  # noqa: PLC0415
        return fv_vincoli
    except ImportError:
        cartella = CARTELLA.parents[1] / "fase18-fv-vincoli"
        if cartella.exists() and str(cartella) not in sys.path:
            sys.path.insert(0, str(cartella))
        try:
            import fv_vincoli  # noqa: PLC0415
            return fv_vincoli
        except ImportError:
            return None


# ------------------------------------------------------------------------------------------------------- contesto
class Contesto:
    """Dati letti una volta per tutta l'analisi (rete, impianti, AMBER, corpi idrici, vincoli) e funzioni di servizio."""

    def __init__(self, g, par: dict, archivi: Path, regione: str | None, rete_path: Path | None,
                 dati_fv: Path | None = None, rete_elettrica: Callable | None = None):
        self.g, self.par, self.archivi, self.regione = g, par, Path(archivi), regione
        self.sc = sezione("scouting")
        self.reg = sezione("regime")
        self.rete_path = rete_path
        self.dati_fv = Path(dati_fv) if dati_fv else None
        self.rete_elettrica = rete_elettrica
        self.avvisi: list[str] = []
        self.fonti_usate: set[str] = set()
        L = par["L_max_m"]
        self.bbox = g.bounds
        self.bbox_largo = allarga(self.bbox, L + 1000)
        self.rete = salti.leggi_rete(rete_path, self.bbox, margine_m=L) if rete_path else None
        # impianti (unione CC BY + OSM)
        ip, _ = impianti._percorsi(self.archivi)
        self.impianti_ok = ip.exists()
        self.impianti_info = ARCHIVI.leggi_info(ip) if self.impianti_ok else {}
        self.sbarramenti = impianti.vicini(self.archivi, self.bbox_largo, tipi=["sbarramento", "opera_idraulica", "mulino"]) \
            if self.impianti_ok else []
        self.centrali = impianti.vicini(self.archivi, self.bbox_largo, tipi=["centrale", "dismesso"]) if self.impianti_ok else []
        self.sottesi = []
        if self.impianti_ok and self.rete is not None:
            try:
                self.sottesi = impianti.sottesi(self.archivi, self.rete, self.bbox_largo)
            except Exception:   # noqa: BLE001
                log.exception("tratti sottesi non calcolati")
        # le condotte (Arpae) non sono tratti di fiume: restano fuori dai controlli H3
        self.sottesi_m = [(s, in_metri(shape(s["tracciato"]))) for s in self.sottesi
                          if s.get("tracciato") and s.get("stato") != "condotta"]
        self.copertura = impianti.copertura(self.archivi, regione) if (self.impianti_ok and regione) else None
        # AMBER (solo elaborazioni)
        self.amber = AMB.vicini(self.archivi, self.bbox_largo) if AMB.disponibile(self.archivi) else []
        if self.amber:
            self.fonti_usate.add("amber")
        self.amber_usati: set[int] = set()
        # corpi idrici
        self.ci_ok = (self.archivi / f"{CI.ID}.sqlite").exists()
        # vincoli della fase 18
        self.fv = importa_fv() if self.dati_fv else None
        self.registro = {}
        if self.fv is not None:
            try:
                self.registro = {s["id"]: s for s in self.fv.registro()}
            except Exception:   # noqa: BLE001
                log.exception("registro della fase 18 non letto")
        self._portate: dict = {}
        self._rete_el: dict = {}

    # -- portate
    def portata(self, lon: float, lat: float, area_km2: float) -> dict | None:
        k = (round(lon, 5), round(lat, 5), round(area_km2, 3))
        if k not in self._portate:
            try:
                self._portate[k] = portate.q_nodo(lon, lat, area_km2, self.archivi)
            except Exception:   # noqa: BLE001
                log.exception("portata non calcolata")
                self._portate[k] = None
        return self._portate[k]

    # -- archivi della fase 18
    def fv_file(self, sid: str) -> Path | None:
        if self.dati_fv is None:
            return None
        p = self.dati_fv / f"{sid}.sqlite"
        return p if p.exists() else None

    def strato_valido(self, sid: str) -> bool:
        """Strato del registro pertinente per la regione (i regionali solo nella loro regione)."""
        s = self.registro.get(sid)
        if s is None:
            return False
        r = s.get("regione")
        return not r or (self.regione is not None and _norm(r) == _norm(self.regione))

    def strati_attivi(self, ids: list[str]) -> list[str]:
        """Strati pertinenti con l'archivio presente, senza quelli sostituiti da uno regionale presente."""
        ok = [x for x in ids if self.strato_valido(x) and self.fv_file(x)]
        sost = set()
        for x in ok:
            sost.update(self.registro[x].get("sostituisce") or [])
        return [x for x in ok if x not in sost]

    def esito_strato(self, sid: str, terreno) -> dict | None:
        s = self.registro.get(sid)
        if s is None or self.fv_file(sid) is None:
            return None
        from fv_vincoli.archivio import valuta_strato  # noqa: PLC0415
        self.fonti_usate.add(f"fv:{sid}")
        return valuta_strato(s, terreno, {"dati": self.dati_fv, "regione": self.regione}, geometria=False)

    def elementi_fv(self, sid: str, terreno) -> list[tuple]:
        p = self.fv_file(sid)
        if p is None:
            return []
        from fv_vincoli.archivio import bbox_allargato, cerca  # noqa: PLC0415
        tm = in_metri(terreno)
        return [(g, nome, tipo, a) for g, nome, tipo, a in cerca(p, bbox_allargato(terreno, 20))
                if in_metri(g).intersects(tm)]

    def rete_el(self, lon: float, lat: float) -> dict | None:
        if self.rete_elettrica is None:
            return None
        k = (round(lon, 3), round(lat, 3))
        if k not in self._rete_el:
            try:
                self._rete_el[k] = self.rete_elettrica(lon, lat)
            except Exception:   # noqa: BLE001
                log.exception("rete elettrica non letta")
                self._rete_el[k] = None
        return self._rete_el[k]


# ------------------------------------------------------------------------------------------------------- controlli
def _c(cid: str, norma: str, prudente: str | None = None, motivo: str = "", fonte: str = "", **altro) -> dict:
    prudente = prudente or norma
    assert norma in ESITI and prudente in ESITI, (norma, prudente)
    return {"id": cid, "nome": NOMI_CONTROLLI[cid], "letture": {"norma": norma, "prudente": prudente},
            "motivo": motivo, "fonte": fonte, **altro}


def _peggiore(*esiti: str) -> str:
    return max(esiti, key=lambda e: GRAVITA[e]) if esiti else "ok"


def _terreno(alt: dict, ctx: Contesto):
    """Area delle opere: tracciato con una fascia più presa e restituzione (o il punto) con una fascia più larga."""
    f, fp = float(ctx.sc.get("fascia_opere_m", 15)), float(ctx.sc.get("fascia_punti_m", 30))
    parti = []
    if alt.get("tracciato"):
        parti.append(in_metri(shape(alt["tracciato"])).buffer(f))
    for k in ("presa", "restituzione"):
        if alt.get(k):
            parti.append(in_metri(Point(alt[k])).buffer(fp))
    return in_gradi(shapely.union_all(parti))


def _h1(alt, ctx) -> dict:
    p = ctx.par
    t = alt["tipo"]
    h, L = alt.get("salto_m"), alt.get("lunghezza_m") or 0.0
    if t in ("C", "E", "F") and not h:
        return _c("H1", "non_disponibile", motivo="salto non noto: da misurare sul posto")
    if h is None:
        return _c("H1", "non_disponibile", motivo="salto non noto")
    hmin = p["H_min_m"] if t == "B" else p["H_min_A_m"]
    if h < hmin:
        return _c("H1", "esclude", motivo=f"salto {h:.1f} m sotto il minimo di {hmin:.0f} m".replace(".", ","))
    if L > p["L_max_m"] + 1:
        return _c("H1", "esclude", motivo=f"lunghezza {L:.0f} m oltre il massimo di {p['L_max_m']:.0f} m")
    if alt.get("origine") == "gradino_dtm" and not alt.get("confermato"):
        return _c("H1", "segnala", motivo=f"gradino di {h:.1f} m letto dal DTM, non confermato da OSM o AMBER: verificare "
                  "con l'ortofoto o con il profilo LiDAR (approfondimento)".replace(".", ","), fonte="HR-DTM-5m CNR-IRPI")
    m = f"salto {h:.1f} m, lunghezza {L:.0f} m".replace(".", ",", 1)
    if alt.get("conferma"):
        m += f" ({alt['conferma']['esito']})"
    return _c("H1", "ok", motivo=m)


def _h2(alt, ctx) -> dict:
    if alt.get("q_media") is None:
        return _c("H2", "non_disponibile", motivo="portata non disponibile (archivi EFAS e RiverATLAS assenti o lontani)"
                  if alt["tipo"] in ("A", "B", "F") else "portata non disponibile: chiedere i dati al gestore")
    pk = alt.get("potenza_kw") or 0.0
    pmin = ctx.par["P_min_kw"]
    if pk < pmin:
        return _c("H2", "esclude", motivo=f"potenza {pk:.0f} kW sotto il minimo di {pmin:.0f} kW", fonte=alt.get("fonte_portata", ""))
    avv = [a for a in alt.get("avvisi_portata", []) if "poco affidabile" in a or "incerto" in a or "RiverATLAS" in a]
    if alt.get("stima_grezza") or avv:
        return _c("H2", "segnala", motivo=f"potenza {pk:.0f} kW; " + ("; ".join(avv) if avv else
                  "stima grezza senza curva di durata"), fonte=alt.get("fonte_portata", ""))
    return _c("H2", "ok", motivo=f"potenza {pk:.0f} kW ≥ {pmin:.0f} kW", fonte=alt.get("fonte_portata", ""))


def _h3(alt, ctx) -> dict:
    if not ctx.impianti_ok:
        return _c("H3", "non_disponibile", motivo="archivio degli impianti esistenti non ancora preparato sul server")
    terr = in_metri(shape(alt["tracciato"])) if alt.get("tracciato") else in_metri(Point(alt["presa"]))
    f = float(ctx.sc.get("fascia_sotteso_m", 25))
    for s, gm in ctx.sottesi_m:
        if alt["tipo"] in ("A", "B", "F") and gm.buffer(f).intersection(terr).length > max(f, 0.2 * (terr.length or 0)):
            return _c("H3", "esclude", motivo=f"tratto già sotteso da {s.get('nome') or s.get('impianto')} "
                      f"({s.get('stato')})", fonte=s.get("fonte") or "")
    r = float(ctx.sc.get("raggio_impianto_vicino_m", 500))
    pts = [in_metri(Point(alt[k])) for k in ("presa", "restituzione") if alt.get(k)]
    for c in ctx.centrali:
        if alt["tipo"] == "E" and c.get("chiave") == alt.get("chiave"):
            continue
        d = min(p.distance(in_metri(Point(c["lon"], c["lat"]))) for p in pts)
        if d <= r:
            return _c("H3", "condiziona", motivo=f"impianto noto a {d:.0f} m: {c.get('nome') or c.get('chiave')}",
                      fonte=c.get("fonte") or "", impianto=c.get("chiave"))
    e = impianti.esito_tratto(ctx.archivi, ctx.regione, False)
    if e["stato"] == "libero":
        return _c("H3", "ok", motivo=e["motivo"], fonte="unione delle fonti degli impianti; copertura con Terna")
    return _c("H3", "condiziona", motivo=e["motivo"] + " (decisione del 18/12/2026: «da verificare»)",
              fonte="unione delle fonti degli impianti; copertura con Terna")


def _h4(alt, ctx) -> dict:
    if not ctx.ci_ok:
        return _c("H4", "non_disponibile", motivo="stato ecologico dei corpi idrici non disponibile per quest'area")
    codice = None
    if ctx.rete is not None and alt.get("nodi") and alt["nodi"][0] in ctx.rete.nodi:
        codice = ctx.rete.tratti[ctx.rete.nodi[alt["nodi"][0]]["tratto"]].get("corpo_idrico")
    ci = CI.stato(ctx.archivi, codice, tuple(alt["presa"]))
    if ci is None:
        return _c("H4", "non_disponibile", motivo="nessun corpo idrico del Piano di gestione vicino alla presa")
    ctx.fonti_usate.add("corpi_idrici")
    era = sezione("scouting").get("era", {})
    st, nat = ci.get("stato_ecologico"), ci.get("natura")
    base = f"corpo idrico {ci['codice']} {ci['nome']}".strip()
    if nat in ("fortemente modificato", "artificiale"):
        e = era.get("modificato_o_artificiale", {"norma": "ok", "prudente": "ok"})
        return _c("H4", e["norma"], e["prudente"], motivo=f"{base}: {nat} (ERA: attrazione)", fonte=ci["fonte"], corpo_idrico=ci)
    if st is None:
        return _c("H4", "non_disponibile", motivo=f"{base}: stato ecologico non disponibile", fonte=ci["fonte"], corpo_idrico=ci)
    e = era.get(st, {"norma": "ok", "prudente": "ok"})
    spieg = {"elevato": "esclusione: nessun nuovo prelievo (decisione del 18/12/2026, in tutte e due le letture)",
             "buono": "repulsione: servono studi sul corpo idrico, da verificare"}.get(st, "attrazione")
    return _c("H4", e["norma"], e["prudente"], motivo=f"{base}: stato ecologico {st} (ERA: {spieg})", fonte=ci["fonte"],
              corpo_idrico=ci)


def _h5(alt, ctx, terreno) -> dict:
    if not _er(ctx.regione):
        return _c("H5", "non_disponibile", motivo=f"regole regionali per l'idroelettrico non disponibili per "
                  f"{ctx.regione or 'questa regione'} (regione pilota: Emilia-Romagna)")
    er = sezione("scouting").get("er", {})
    esiti, motivi = [], []
    # DGR 1793/2008 p. 2 (distanza dalle concessioni sullo stesso corso d'acqua) e p. 4 (non vale per il tipo A)
    if alt["tipo"] == "B":
        if not ctx.impianti_ok:
            esiti.append("non_disponibile")
            motivi.append("distanza dalle concessioni esistenti (DGR 1793/2008 p. 2) non verificabile")
        else:
            lim = max(float(er.get("dgr1793_fattore_sotteso", 2)) * float(alt.get("lunghezza_m") or 0),
                      float(er.get("dgr1793_distanza_min_m", 1000)))
            t = in_metri(shape(alt["tracciato"]))
            vicini = [(gm.distance(t), s) for s, gm in ctx.sottesi_m]
            vicini += [(t.distance(in_metri(Point(c["lon"], c["lat"]))), c) for c in ctx.centrali if c["tipo"] == "centrale"]
            vicini = [v for v in vicini if v[0] < lim]
            if vicini:
                d, x = min(vicini, key=lambda v: v[0])
                esiti.append(er.get("dgr1793_effetto", "esclude"))
                motivi.append(f"derivazione esistente ({x.get('nome') or x.get('impianto') or x.get('chiave')}) a {d:.0f} m, "
                              f"meno di {lim:.0f} m (DGR 1793/2008 p. 2: doppio del tratto sotteso e almeno 1 km; distanza in "
                              "linea d'aria, verificare che sia lo stesso corso d'acqua)")
        # p. 5: nuove traverse solo per la difesa idraulica
        if not alt.get("presa_su_sbarramento"):
            esiti.append(er.get("nuova_traversa_effetto", "condiziona"))
            motivi.append("nuova opera di presa: nuove traverse ammesse solo se necessarie alla difesa idraulica e previste "
                          "dalle autorità (DGR 1793/2008 p. 5); preferire prese senza traversa o su traverse esistenti")
    # L.R. 5/2026 art. 15: PTPR artt. 17 e 18
    art = er.get("ptpr_archivio", "er_tutele_ptpr")
    if ctx.fv_file(art) is not None:
        dal = er.get("dal51", {})
        visti = set()
        for _g, _nome, _tipo, a in ctx.elementi_fv(art, terreno):
            n = str(a.get("articolo", ""))
            if n in visti:
                continue
            visti.add(n)
            if n == "17":
                esiti.append(er.get("ptpr_17_effetto", "condiziona"))
                motivi.append("zona di tutela dei caratteri ambientali dei corsi d'acqua (PTPR art. 17): il progetto deve "
                              "verificare la compatibilità su un tratto significativo e un adeguato intorno (L.R. 5/2026 art. 15 c. 1 b)")
            elif n == "18":
                esiti.append(er.get("ptpr_18_effetto", "condiziona"))
                motivi.append("invasi ed alvei (PTPR art. 18): in alveo inciso opere integrate alla briglia, fuori alveo "
                              "completamente interrate, ripristino dei luoghi (L.R. 5/2026 art. 15 c. 1 c)")
            elif n in dal.get("articoli_ptpr", []):
                esiti.append("esclude" if dal.get("attiva") else "segnala")
                motivi.append(f"PTPR art. {n}: {dal.get('nota', '')}")
        ctx.fonti_usate.add("lr_er_5_2026")
    else:
        esiti.append("non_disponibile")
        motivi.append("tutele del PTPR (artt. 17 e 18) non disponibili: archivio della fase 18 assente")
    ctx.fonti_usate.add("dgr_er_1793_2008")
    if not esiti:
        return _c("H5", "ok", motivo="nessuna condizione regionale trovata", fonte="L.R. Emilia-Romagna 5/2026 art. 15; DGR 1793/2008")
    e = _peggiore(*esiti)
    return _c("H5", e, motivo="; ".join(motivi), fonte="L.R. Emilia-Romagna 5/2026 art. 15; DGR 1793/2008")


def _zona_parco(nome, tipo, a, campi) -> str | None:
    import re  # noqa: PLC0415
    for k in campi:
        v = str((a or {}).get(k) or "").strip().upper()
        if v:
            m = re.match(r"^(?:ZONA\s*)?([AB12])\b", v)
            if m:
                return {"1": "A", "2": "B"}.get(m.group(1), m.group(1))
    m = re.search(r"\bzona\s*([AB])\b", f"{nome} {tipo}", re.I)
    return m.group(1).upper() if m else None


def _h6(alt, ctx, terreno) -> dict:
    cfg = sezione("scouting").get("ambiente", {})
    n2k = ctx.strati_attivi(cfg.get("natura2000", []))
    parchi = ctx.strati_attivi(cfg.get("parchi", []))
    if not n2k and not parchi:
        return _c("H6", "non_disponibile", motivo="archivi di Natura 2000 e delle aree protette non disponibili")
    en, ep, motivi = ["ok"], ["ok"], []
    for sid in n2k:
        e = ctx.esito_strato(sid, terreno)
        if e and e["esito"] in ("interferenza", "fascia"):
            x = cfg.get("natura2000_effetto", {"norma": "condiziona", "prudente": "condiziona"})
            en.append(x["norma"])
            ep.append(x["prudente"])
            nomi = ", ".join(el["nome"] for el in e["elementi"][:3])
            motivi.append(f"sito Natura 2000 ({nomi}): valutazione di incidenza (VINCA, D.P.R. 357/1997 art. 5) con "
                          "attenzione al deflusso nei periodi critici per le specie")
        elif e and e["esito"] == "vicino":
            v = cfg.get("natura2000_vicino", "segnala")
            en.append(v)
            ep.append(v)
            motivi.append(f"sito Natura 2000 a {e['distanza_m']:.0f} m: la VINCA può servire anche fuori dal sito")
    for sid in parchi:
        for _g, nome, tipo, a in ctx.elementi_fv(sid, terreno):
            ctx.fonti_usate.add(f"fv:{sid}")
            testo = f"{nome} {tipo}".lower()
            if any(k in testo for k in ("contigu", "pre-parco", "preparco", "protezione esterna")):
                en.append("segnala")
                ep.append("segnala")
                motivi.append(f"area contigua o di protezione esterna ({nome}): nulla osta o parere dell'Ente")
                continue
            if "riserva" in testo:
                x, z = cfg.get("riserva", {"norma": "condiziona", "prudente": "esclude"}), "riserva naturale"
            else:
                zona = _zona_parco(nome, tipo, a, cfg.get("campi_zona", []))
                x = cfg.get({"A": "zona_a", "B": "zona_b"}.get(zona, "zona_ignota"),
                            {"norma": "condiziona", "prudente": "condiziona"})
                z = f"parco, zona {zona}" if zona else "parco, zona non nota (verificare il piano del parco: in zona A " \
                                                        "nessuna opera, in zona B vietate nuove opere)"
            en.append(x["norma"])
            ep.append(x["prudente"])
            motivi.append(f"{nome or 'area protetta'}: {z} (L. 394/1991 art. 12; L.R. Emilia-Romagna 6/2005)")
    return _c("H6", _peggiore(*en), _peggiore(*ep), motivo="; ".join(motivi) or "nessun sito Natura 2000 o area protetta",
              fonte="archivi della fase 18 (MASE, Regioni, EEA)")


def _h7(alt, ctx, terreno) -> dict:
    cfg = sezione("scouting").get("vincoli", {})
    gruppi = {k: v for k, v in cfg.items() if isinstance(v, dict) and "strati" in v}
    ff = ctx.strati_attivi(cfg.get("fascia_fluviale", []))
    tutti_ids = ff + [s for g in gruppi.values() for s in ctx.strati_attivi(g["strati"])]
    if not tutti_ids:
        return _c("H7", "non_disponibile", motivo="archivi di paesaggio, beni culturali e PAI non disponibili")
    en, ep, motivi = ["ok"], ["ok"], []
    for sid in ff:
        e = ctx.esito_strato(sid, terreno)
        if e and e["esito"] in ("interferenza", "fascia"):
            en.append("segnala")
            ep.append("segnala")
            motivi.append(cfg.get("nota_fascia_fluviale", "fascia fluviale di 150 m"))
            break
    for nome_g, gcfg in gruppi.items():
        for sid in ctx.strati_attivi(gcfg["strati"]):
            e = ctx.esito_strato(sid, terreno)
            if e and e["esito"] in ("interferenza", "fascia"):
                en.append(gcfg.get("norma", "condiziona"))
                ep.append(gcfg.get("prudente", gcfg.get("norma", "condiziona")))
                nomi = ", ".join(el["nome"] for el in e["elementi"][:2] if el.get("nome"))
                motivi.append(f"{e['nome']}" + (f" ({nomi})" if nomi else ""))
    return _c("H7", _peggiore(*en), _peggiore(*ep), motivo="; ".join(dict.fromkeys(motivi)) or
              "nessun vincolo di paesaggio, beni culturali o PAI sulle opere", fonte="archivi della fase 18")


def _h8(alt, ctx) -> dict:
    t = alt["tipo"]
    if t in ("A", "F") and (alt.get("origine") == "sbarramento" or alt.get("confermato")):
        conf = alt.get("conferma", {}).get("esito") or (alt.get("sbarramento") or {}).get("nome") or "sbarramento noto"
        return _c("H8", "ok", motivo=f"salto esistente ({conf}): favorisce", favorisce=True)
    if t == "B" and alt.get("presa_su_sbarramento"):
        return _c("H8", "ok", motivo=f"presa su uno sbarramento esistente ({alt['presa_su_sbarramento']}): favorisce",
                  favorisce=True)
    if t == "A":
        return _c("H8", "segnala", motivo="gradino non confermato da uno sbarramento censito")
    if t == "B":
        return _c("H8", "segnala", motivo="nessuno sbarramento noto alla presa: nuova opera di presa")
    if t == "C":
        return _c("H8", "ok", motivo=f"{alt.get('opera') or 'salto'} sul canale: opera esistente", favorisce=True)
    return _c("H8", "ok", motivo="impianto esistente")


def regime(potenza_kw: float | None, potenza_concessione_kw: float | None, tipo: str, r: dict | None = None) -> dict:
    """Derivazione (piccola|grande), titolo abilitativo e FER X (vedi [regime] di regole.toml)."""
    r = r or sezione("regime")
    p = float(potenza_kw or 0.0)
    pc = float(potenza_concessione_kw if potenza_concessione_kw is not None else p)
    der = "grande" if pc > float(r["grande_derivazione_kw"]) else "piccola"
    if potenza_kw is None:
        titolo = "da definire (potenza non nota)"
    elif tipo == "E":
        titolo = f"attività libera (modifiche entro +{float(r['attivita_libera_aumento']):.0%} di potenza); altrimenti PAS o AU"
    elif p <= float(r["pas_i_kw"]):
        titolo = "PAS (all. B lett. i, fino a 100 kW)"
    elif tipo == "C" and p <= float(r["pas_i_quater_kw"]):
        titolo = "PAS (all. B lett. i-quater, art. 166 D.Lgs. 152/2006, fino a 250 kW; o lett. i-ter su canali esistenti)"
    elif tipo == "D" and float(r["pas_i_bis_min_kw"]) <= p <= float(r["pas_i_bis_max_kw"]):
        titolo = "PAS (all. B lett. i-bis, condotte esistenti da 500 kW a 1 MW)"
    elif tipo == "D" and p <= float(r["pas_i_ter_kw"]):
        titolo = "PAS (all. B lett. i-ter, condotte esistenti senza aumento di portata, fino a 250 kW)"
    else:
        titolo = "AU (autorizzazione unica)"
    fx = "accesso diretto" if p <= float(r["fer_x_accesso_diretto_kw"]) else "asta"
    return {"derivazione": der, "titolo": titolo, "fer_x": fx,
            "norme": "R.D. 1775/1933 art. 6; D.Lgs. 190/2024 come modificato dal D.Lgs. 178/2025; D.M. FER X"}


def _h9(alt, ctx) -> dict:
    r = alt["regime"]
    e = "ok"
    motivi = [f"{r['derivazione']} derivazione, {r['titolo']}, FER X {r['fer_x']}"]
    if r["derivazione"] == "grande":
        e = ctx.reg.get("grande_derivazione_effetto", "condiziona")
        motivi.append("grande derivazione (oltre 3.000 kW di potenza nominale di concessione): concessione con procedura "
                      "a evidenza pubblica")
    elif r["titolo"].startswith("AU"):
        e = ctx.reg.get("au_effetto", "segnala")
    return _c("H9", e, motivo="; ".join(motivi), fonte=r["norme"])


def _h10(alt, ctx) -> dict:
    """`rete_elettrica(lon, lat)` → {"disponibile": bool, "piu_vicina": {"nome", "codice_cp", "distanza_m", "livello",
    "inversione"}, "fonti": [...]} (come `rete_vicina` di fase4-server/servizio/fv_vincoli.py)."""
    pt = alt.get("restituzione") or alt.get("presa")
    r = ctx.rete_el(pt[0], pt[1]) if pt else None
    if not r or not r.get("disponibile") or not r.get("piu_vicina"):
        return _c("H10", "non_disponibile", motivo=(r or {}).get("nota") or "posizioni delle cabine primarie non disponibili")
    c = r["piu_vicina"]
    d = float(c.get("distanza_m") or 0)
    liv = str(c.get("livello") or "").upper()
    e = "ok"
    m = [f"cabina primaria {c.get('nome') or c.get('codice_cp') or ''} a {d / 1000:.1f} km".replace(".", ",")]
    if d > float(ctx.sc.get("distanza_cabina_segnala_m", 10000)):
        e = _peggiore(e, "segnala")
        m.append("connessione lunga")
    if liv in ctx.sc.get("saturazione_condiziona", ["ROSSO"]):
        e = _peggiore(e, "condiziona")
        m.append(f"saturazione {liv.lower()}")
    elif liv in ctx.sc.get("saturazione_segnala", ["ARANCIONE"]):
        e = _peggiore(e, "segnala")
        m.append(f"saturazione {liv.lower()}")
    elif liv:
        m.append(f"saturazione {liv.lower()}")
    if c.get("inversione"):
        e = _peggiore(e, "segnala")
        m.append("inversione del flusso verso la rete AT")
    return _c("H10", e, motivo="; ".join(m), fonte="; ".join(r.get("fonti") or []), cabina={
        k: c.get(k) for k in ("nome", "codice_cp", "area_gse", "gestore", "distanza_m", "livello", "inversione")})


def _h11(alt, ctx) -> dict:
    pt = alt.get("restituzione") or alt.get("presa")
    p = in_metri(Point(pt))
    info = None
    for voce in ctx.sc.get("strade", []):
        cart = ctx.archivi if voce.get("cartella") == "idro" else ctx.dati_fv
        if cart is None:
            continue
        f = Path(cart) / f"{voce['archivio']}.sqlite"
        if not f.exists():
            continue
        from .archivi import cerca  # noqa: PLC0415
        el = cerca(f, allarga(tuple(pt) * 2, 5000))
        d = min((float(in_metri(x["geom"]).distance(p)) for x in el), default=None)
        if voce.get("completo"):
            if d is None:
                return _c("H11", "segnala", motivo="nessuna strada entro 5 km", fonte=voce["archivio"])
            lim = float(ctx.sc.get("distanza_strada_segnala_m", 500))
            return _c("H11", "segnala" if d > lim else "ok", motivo=f"strada più vicina a {d:.0f} m"
                      + (": pista di accesso da costruire" if d > lim else ""), fonte=voce["archivio"])
        if info is None and d is not None:
            info = f"solo strade principali: la più vicina a {d:.0f} m"
    return _c("H11", "non_disponibile", motivo=(info + "; " if info else "") + "archivio completo delle strade non disponibile")


def controlli(alt: dict, ctx: Contesto) -> list[dict]:
    terr = _terreno(alt, ctx)
    out = [_h1(alt, ctx), _h2(alt, ctx), _h3(alt, ctx), _h4(alt, ctx) if alt["tipo"] in ("A", "B", "F") else
           _c("H4", "ok", motivo="nessun nuovo prelievo dal corso d'acqua naturale")]
    for f in (_h5, _h6, _h7):
        try:
            out.append(f(alt, ctx, terr) if ctx.fv is not None or f is _h5 else
                       _c(f.__name__.upper()[1:], "non_disponibile", motivo="archivi della fase 18 non disponibili"))
        except Exception as e:   # noqa: BLE001
            log.exception("controllo %s non riuscito", f.__name__)
            out.append(_c(f.__name__.upper()[1:], "non_disponibile", motivo=f"controllo non riuscito ({e.__class__.__name__})"))
    out += [_h8(alt, ctx), _h9(alt, ctx), _h10(alt, ctx), _h11(alt, ctx)]
    return out


def classe(ctrl: list[dict], lettura: str) -> str:
    es = [(c["id"], c["letture"][lettura]) for c in ctrl]
    if any(e == "esclude" for _i, e in es):
        return "non idonea"
    if any(e == "condiziona" or (e == "non_disponibile" and i in DECISIVI) for i, e in es):
        return "da verificare"
    return "idonea speditiva"


def punteggio(alt: dict, ctrl: list[dict], lettura: str, sc: dict, p_min_kw: float = 50.0) -> int:
    """Punteggio 0–100 per ordinare (regole.toml [scouting.punteggio], rifatto il 19/12/2026): potenza in scala
    logaritmica da `p_min_kw` a `potenza_piena_kw`, ore equivalenti, facilità autorizzativa dai pesi degli esiti dei
    controlli; 0 con un controllo che esclude."""
    if any(c["letture"][lettura] == "esclude" for c in ctrl):
        return 0
    r = {"peso_potenza": 50.0, "potenza_piena_kw": 5000.0, "peso_ore": 20.0, "ore_piene": 5000.0, "peso_ostacoli": 30.0,
         "pesi": {"condiziona": 3.0, "segnala": 1.0, "non_disponibile": 0.5}, "bonus_sbarramento": 3.0,
         **(sc.get("punteggio") or {})}
    pesi = r["pesi"]
    pk = float(alt.get("potenza_kw") or 0)
    lo, hi = max(1.0, float(p_min_kw or 1.0)), max(float(r["potenza_piena_kw"]), float(p_min_kw or 1.0) + 1.0)
    quota_p = 0.0 if pk <= lo else min(1.0, math.log(pk / lo) / math.log(hi / lo))
    ore = float(alt.get("ore_equivalenti") or 0)
    quota_o = max(0.0, min(1.0, ore / float(r["ore_piene"])))
    ostacoli = sum(float(pesi.get(c["letture"][lettura], 0)) for c in ctrl)
    if any(c.get("favorisce") for c in ctrl):
        ostacoli = max(0.0, ostacoli - float(r["bonus_sbarramento"]))
    massimo = len(NOMI_CONTROLLI) * float(pesi.get("condiziona", 3.0))
    facile = max(0.0, 1.0 - ostacoli / massimo) if massimo > 0 else 1.0
    tot = float(r["peso_potenza"]) * quota_p + float(r["peso_ore"]) * quota_o + float(r["peso_ostacoli"]) * facile
    return int(round(max(0.0, min(100.0, tot))))


# --------------------------------------------------------------------------------------------- portata ed energia
def idraulica(alt: dict, ctx: Contesto) -> None:
    """Aggiunge portata, DE, potenza, energia e regime all'alternativa (tipi A, B, F con la rete)."""
    p = ctx.par
    alt.update({"q_media": None, "q_progetto": None, "de": None, "potenza_kw": None, "potenza_concessione_kw": None,
                "energia_mwh": None, "ore_equivalenti": None})
    nodo = ctx.rete.nodi.get(alt["nodi"][0]) if (ctx.rete is not None and alt.get("nodi")) else None
    lon, lat = (nodo["lon"], nodo["lat"]) if nodo else tuple(alt["presa"])
    area = float(alt.get("area_km2") or (nodo or {}).get("area_km2") or 0)
    q = ctx.portata(lon, lat, area) if area > 0 else None
    if not q or q.get("q_media") is None:
        alt["regime"] = regime(None, None, alt["tipo"], ctx.reg)
        return
    ctx.fonti_usate.add(q["fonte"])
    alt["q_media"] = round(q["q_media"], 4)
    alt["fonte_portata"] = q["fonte"]
    alt["avvisi_portata"] = q.get("avvisi", [])
    de = deflusso.deflusso_ecologico(q["q_media"], area, ctx.regione, corso=alt.get("fiume"))
    ctx.fonti_usate.add("pta_er_2005" if _er(ctx.regione) else "de_ripiego")
    alt["de"] = {"metodo": de["metodo"], "mensile": [round(v, 4) for v in de["mensile"]], "annuo": round(de["annuo"], 4),
                 "avvisi": de["avvisi"], "fonte": de["fonte"]}
    h = float(alt.get("salto_m") or 0)
    if q.get("durata") and all(v is not None for v in q["durata"]) and h > 0:
        en = energia.energia(q["durata"], de["mensile"], h, mensili=q.get("mensili"), rendimento=p["rendimento"],
                             giorni_progetto=p["giorni_progetto"], minimo_tecnico=p["minimo_tecnico"])
        alt.update({"q_progetto": round(en["q_progetto"], 4), "potenza_kw": round(en["potenza_kw"], 1),
                    "potenza_concessione_kw": round(en["potenza_concessione_kw"], 1),
                    "energia_mwh": round(en["energia_mwh"], 1), "ore_equivalenti": round(en["ore_equivalenti"]),
                    "energia_mensile_mwh": [round(v, 2) for v in en["mensile_mwh"]]})
    elif h > 0:
        qd = max(0.0, q["q_media"] - de["annuo"])
        alt.update({"q_progetto": round(qd, 4), "potenza_kw": round(p["rendimento"] * 9.81 * qd * h, 1),
                    "potenza_concessione_kw": round(9.81 * qd * h, 1), "stima_grezza": True})
    alt["regime"] = regime(alt["potenza_kw"], alt["potenza_concessione_kw"], alt["tipo"], ctx.reg)
    if p.get("costo_eur_kw") is not None or p.get("ricavo_eur_mwh") is not None:
        inv = p["costo_eur_kw"] * alt["potenza_kw"] if p.get("costo_eur_kw") is not None and alt["potenza_kw"] else None
        ric = p["ricavo_eur_mwh"] * alt["energia_mwh"] if p.get("ricavo_eur_mwh") is not None and alt["energia_mwh"] else None
        alt["economia"] = {"investimento_eur": None if inv is None else round(inv),
                           "ricavo_annuo_eur": None if ric is None else round(ric),
                           "ritorno_anni": round(inv / ric, 1) if inv and ric else None, "nota": NOTA_ECONOMIA}


# --------------------------------------------------------------------------------------------------- alternative
def _conferme(alts: list[dict], ctx: Contesto) -> None:
    """Gradini del DTM e sbarramenti OSM confermati da AMBER (solo l'esito) o, i gradini, da una traversa OSM."""
    ra = float(AMB.parametri()["raggio_conferma_m"])
    sb_m = [(in_metri(Point(s["lon"], s["lat"])), s) for s in ctx.sbarramenti]
    for a in alts:
        lon, lat = a["posizione"]
        c = AMB.conferma(ctx.amber, lon, lat, ra) if ctx.amber else None
        if c is not None:
            a["conferma"] = c
            a["confermato"] = True
            if c.get("altezza_m"):
                a["salto_dtm_m"] = a["salto_m"]
                a["salto_m"] = round(float(c["altezza_m"]), 2)
            for i, b in enumerate(ctx.amber):
                if abs(b["lon"] - lon) < 0.002 and abs(b["lat"] - lat) < 0.002:
                    ctx.amber_usati.add(i)
        elif a.get("origine") == "gradino_dtm":
            p = in_metri(Point(lon, lat))
            vic = [s for pm, s in sb_m if pm.distance(p) <= ra]
            if vic:
                a["confermato"] = True
                a["conferma"] = {"esito": f"{vic[0].get('nome') or vic[0]['tipo']} censito in OpenStreetMap",
                                 "fonte": "OpenStreetMap"}
            else:
                a["confermato"] = False
        else:
            a["confermato"] = True


def _presa_su_sbarramento(alt, ctx) -> str | None:
    r = float(ctx.sc.get("raggio_presa_sbarramento_m", 150))
    p = in_metri(Point(alt["presa"]))
    for s in ctx.sbarramenti:
        if s["tipo"] != "mulino" and in_metri(Point(s["lon"], s["lat"])).distance(p) <= r:
            return s.get("nome") or f"{s['tipo']} ({s.get('fonte')})"
    if ctx.amber:
        c = AMB.conferma(ctx.amber, alt["presa"][0], alt["presa"][1], r)
        if c:
            return c["esito"]
    return None


def _alternative_rete(ctx: Contesto) -> list[dict]:
    if ctx.rete is None:
        return []
    p = ctx.par
    o, s, e, n = ctx.bbox
    rete = ctx.rete
    prese = [i for i, x in rete.nodi.items() if o <= x["lon"] <= e and s <= x["lat"] <= n
             and ctx.g.covers(Point(x["lon"], x["lat"]))]
    out = []
    if "B" in p["tipi"]:
        def q_ord(nodo):
            q = ctx.portata(nodo["lon"], nodo["lat"], nodo["area_km2"])
            return (q or {}).get("q_media") or 0.01 * nodo["area_km2"]      # senza portate: solo per ordinare
        cand = salti.coppie(rete, p["L_max_m"], p["H_min_m"], prese)
        scelte = salti.scelta_golosa(cand, q_ord, rete, p["rendimento"], p["massimo_alternative"] * 2)
        out += [salti.alternativa_b(c, rete) for c in scelte]
    if "A" in p["tipi"] or "F" in p["tipi"]:
        sp = salti.parametri(H_min_A_m=p["H_min_A_m"])
        aa = salti.salti_esistenti(rete, ctx.sbarramenti, sp, ctx.g)
        for a in aa:
            if (a.get("sbarramento") or {}).get("tipo") == "mulino":
                a["tipo"] = "F"
                a["id"] = "F" + a["id"][1:]
        _conferme(aa, ctx)
        out += [a for a in aa if a["tipo"] in p["tipi"]]
    return out


def _alternative_mulini(ctx, gia: set) -> list[dict]:
    out = []
    for s in ctx.sbarramenti:
        if s["tipo"] != "mulino" or s.get("chiave") in gia or not ctx.g.covers(Point(s["lon"], s["lat"])):
            continue
        out.append({"id": f"F-{s.get('chiave') or s.get('id')}", "tipo": "F", "fiume": s.get("fiume") or "",
                    "nome": s.get("nome") or "mulino", "presa": [s["lon"], s["lat"]], "restituzione": [s["lon"], s["lat"]],
                    "tracciato": None, "salto_m": None, "lunghezza_m": 0.0, "area_km2": None, "origine": "mulino",
                    "stato": s.get("stato") or "", "fonte": s.get("fonte"), "licenza": s.get("licenza"),
                    "informativa": True})
    return out


def _alternative_canali(ctx) -> list[dict]:
    if not CAN.disponibile(ctx.archivi):
        ctx.avvisi.append("canali (tipo C): archivio dei canali di OpenStreetMap non ancora preparato sul server")
        return []
    ctx.fonti_usate.add("osm_canali")
    out = []
    for s in CAN.salti_nel(ctx.archivi, ctx.g):
        out.append({"id": f"C-{s['osm']}", "tipo": "C", "fiume": s["canale"], "nome": s["nome"], "opera": s["tipo"],
                    "presa": [s["lon"], s["lat"]], "restituzione": [s["lon"], s["lat"]], "tracciato": None,
                    "salto_m": s["altezza_m"], "lunghezza_m": 0.0, "area_km2": None, "origine": "canale",
                    "fonte": "OpenStreetMap", "licenza": "ODbL 1.0", "informativa": True})
    return out


def _alternative_impianti(ctx) -> list[dict]:
    out = []
    for c in ctx.centrali:
        if not ctx.g.covers(Point(c["lon"], c["lat"])):
            continue
        mw = c.get("potenza_mw")
        out.append({"id": f"E-{c.get('chiave') or c.get('id')}", "tipo": "E", "chiave": c.get("chiave"),
                    "fiume": c.get("fiume") or "", "nome": c.get("nome") or "", "presa": [c["lon"], c["lat"]],
                    "restituzione": [c["lon"], c["lat"]], "tracciato": None, "salto_m": c.get("salto_m"),
                    "lunghezza_m": 0.0, "area_km2": None, "origine": "impianto esistente",
                    "potenza_nota_kw": None if mw is None else round(float(mw) * 1000, 1),
                    "stato": "dismesso" if c["tipo"] == "dismesso" else (c.get("stato") or "in esercizio"),
                    "posizione_fonte": c.get("posizione"), "fonte": c.get("fonte"), "licenza": c.get("licenza"),
                    "informativa": True})
    return out


def _vuote(alt):
    for k in ("q_media", "q_progetto", "de", "potenza_kw", "potenza_concessione_kw", "energia_mwh", "ore_equivalenti"):
        alt.setdefault(k, None)


def valuta(alt: dict, ctx: Contesto) -> dict:
    """Completa un'alternativa: portata, DE, potenza, energia, regime, controlli, classi, punteggio."""
    t = alt["tipo"]
    if t in ("A", "B") or (t == "F" and alt.get("nodi")):
        idraulica(alt, ctx)
    else:
        _vuote(alt)
        pk = alt.get("potenza_nota_kw")
        alt["regime"] = regime(pk, pk, t, ctx.reg)
    if t == "B":
        alt["presa_su_sbarramento"] = _presa_su_sbarramento(alt, ctx)
    ctrl = controlli(alt, ctx)
    for c in ctrl:
        c["esito"] = c["letture"][ctx.par["lettura"]]
    alt["controlli"] = ctrl
    alt["classi"] = {l: classe(ctrl, l) for l in LETTURE}
    if alt.get("informativa") and alt["classi"]["norma"] == "idonea speditiva":
        alt["classi"] = {l: "da verificare" for l in LETTURE}
    alt["classe"] = alt["classi"][ctx.par["lettura"]]
    alt["punteggio"] = punteggio(alt, ctrl, ctx.par["lettura"], ctx.sc, ctx.par.get("P_min_kw", 50.0))
    alt["tipo_nome"] = TIPI[t]
    if not alt.get("avvisi_portata"):
        alt.pop("avvisi_portata", None)
    return alt


# ------------------------------------------------------------------------------------------------- fonti e licenze
def _fonti_toml() -> list[dict]:
    try:
        return tomllib.loads(Path(FONTI).read_text(encoding="utf-8")).get("fonte", [])
    except (OSError, tomllib.TOMLDecodeError):
        return []


def _fonti(ctx: Contesto) -> tuple[list[dict], list[dict]]:
    tutte = {f["id"]: f for f in _fonti_toml()}
    usate = {"hr_dtm_5m", "hydrobasins"} if ctx.rete is not None else set()
    mappa = {"efas": "efas", "riveratlas": "riveratlas", "pta_er_2005": "pta_er_2005", "corpi_idrici": "ci_er_pdg2021",
             "amber": "amber", "osm_canali": "osm_idro", "dgr_er_1793_2008": "dgr_er_1793_2008",
             "lr_er_5_2026": "lr_er_5_2026", "de_ripiego": "de_ripiego"}
    for x in ctx.fonti_usate:
        if x in mappa:
            usate.add(mappa[x])
    if ctx.impianti_ok:
        usate.update({"jrc_idro", "gem_idro", "osm_idro", "terna_impianti_2025"})
    fonti, licenze = [], []
    # (20/12/2026) attribuzione dell'archivio degli impianti com'è stato costruito (Arpae, RSE, catasti regionali…):
    # le fonti nuove non sono in fonti.toml e prima non comparivano in relazione
    inf = getattr(ctx, "impianti_info", None) or {}
    if inf.get("attribuzione"):
        fonti.append({"id": "impianti_archivio", "nome": "Impianti e derivazioni idroelettriche esistenti", "url": "",
                      "licenza": inf.get("licenza", ""), "attribuzione": inf["attribuzione"], "mostrabile": True})
        licenze.append({"fonte": "Impianti e derivazioni idroelettriche esistenti", "licenza": inf.get("licenza", ""),
                        "attribuzione": inf["attribuzione"], "solo_elaborazioni": False})
    for fid in sorted(usate):
        f = tutte.get(fid)
        if f is None:
            continue
        fonti.append({"id": fid, "nome": f["nome"], "url": f.get("url", ""), "licenza": f.get("licenza", ""),
                      "attribuzione": f.get("attribuzione", ""), "mostrabile": bool(f.get("mostrabile", True))})
        if f.get("licenza"):
            licenze.append({"fonte": f["nome"], "licenza": f["licenza"], "attribuzione": f.get("attribuzione", ""),
                            "solo_elaborazioni": not f.get("mostrabile", True)})
    fv = sorted(x[3:] for x in ctx.fonti_usate if x.startswith("fv:"))
    if fv:
        fonti.append({"id": "fase18", "nome": "Archivi dei vincoli della fase 18 (Valutazione vincoli FV)",
                      "strati": fv, "licenza": "vedi le attribuzioni degli strati della fase 18", "mostrabile": True})
    return fonti, licenze


# ------------------------------------------------------------------------------------------------------- analizza
def analizza(area, parametri_: dict | None = None, archivi: Path | None = None, *, dati_fv: Path | None = None,
             rete_elettrica: Callable[[float, float], dict] | None = None) -> dict:
    """Scouting su un'area (vedi il commento del modulo). AreaNonAmmessa (ValueError) se l'area supera i limiti."""
    utente = dict(parametri_ or {})
    par = parametri(utente)
    sc = sezione("scouting")
    g = geometria(area)
    tipo_area = (utente.get("tipo_area") or "poligono").strip().lower()
    km2 = controlla_area(g, tipo_area, float(sc.get("area_max_km2", 300)))
    archivi = Path(archivi or DATI)
    rete_path, reg_rete = trova_rete(archivi, g, utente.get("regione"))
    regione = impianti.nome_regione(utente.get("regione")) or utente.get("regione") or reg_rete
    if dati_fv is None:
        fv = importa_fv()
        dati_fv = getattr(fv, "DATI", None) if fv else None
    ctx = Contesto(g, par, archivi, regione, rete_path, dati_fv, rete_elettrica)
    avvisi = ctx.avvisi
    if rete_path is None:
        avvisi.append("rete di drenaggio non ancora preparata per quest'area: niente salti esistenti (tipo A) né "
                      "derivazioni (tipo B)")
    if not _er(regione):
        avvisi.append(f"fuori dalla regione pilota (Emilia-Romagna): regole nazionali, deflusso ecologico al 20 % della "
                      f"portata media e regole regionali «non disponibili» ({regione or 'regione non determinata'})")
    if not ctx.impianti_ok:
        avvisi.append("archivio degli impianti esistenti non ancora preparato sul server: H3 «non disponibile»")
    if ctx.fv is None:
        avvisi.append("archivi dei vincoli della fase 18 non disponibili: H5–H7 «non disponibile»")
    if not (archivi / "portate_efas.sqlite").exists() and not (archivi / "portate_riveratlas.sqlite").exists():
        avvisi.append("archivi delle portate non ancora preparati: portate, potenza ed energia «non disponibili»; le "
                      "derivazioni sono ordinate con una portata proporzionale all'area (solo per l'ordine)")
    alts = _alternative_rete(ctx)
    if "F" in par["tipi"]:
        gia = {(a.get("sbarramento") or {}).get("chiave") for a in alts}
        alts += _alternative_mulini(ctx, gia)
    if "C" in par["tipi"]:
        alts += _alternative_canali(ctx)
    if "E" in par["tipi"]:
        alts += _alternative_impianti(ctx)
    for a in alts:
        valuta(a, ctx)
    ordine = {c: i for i, c in enumerate(CLASSI)}
    alts.sort(key=lambda a: (a.get("informativa", False), ordine[a["classe"]], -a["punteggio"], a["id"]))
    alts = alts[:par["massimo_alternative"]]
    if ctx.amber:
        liberi = len(ctx.amber) - len(ctx.amber_usati)
        if liberi > 0:
            avvisi.append(f"{liberi} sbarramenti censiti da AMBER nell'area senza un gradino del DTM o una traversa "
                          "OpenStreetMap vicini (non mostrati: AMBER solo per elaborazioni)")
    if "D" in par["tipi"]:
        avvisi.append(AVVISO_D)
    # sfruttamento: potenza nota contro potenziale residuo
    nota_mw = sum(float(c.get("potenza_mw") or 0) for c in ctx.centrali
                  if c["tipo"] == "centrale" and g.covers(Point(c["lon"], c["lat"])))
    residuo_mw = sum(float(a.get("potenza_kw") or 0) for a in alts
                     if a["tipo"] in ("A", "B", "F") and a["classe"] != "non idonea") / 1000.0
    massimo = nota_mw + residuo_mw
    cop = (ctx.copertura or {}).get("quota") if isinstance(ctx.copertura, dict) else None
    sfr = {"potenza_nota_mw": round(nota_mw, 3), "potenziale_residuo_mw": round(residuo_mw, 3),
           "massimo_potenziale_mw": round(massimo, 3), "indice": round(nota_mw / massimo, 3) if massimo > 0 else None,
           # (20/12/2026, Paolo) al più 100 %: con più impianti localizzati che nel conteggio di Terna (Arpae in ER, 237 su
           # 225, perché conta anche derivazioni e impianti fermi) la copertura è piena, non «105 %»
           "copertura": None if cop is None else round(min(1.0, float(cop)), 3),
           "nota": "indice = potenza nota / (potenza nota + potenziale residuo delle alternative non escluse); con una "
                   "copertura sotto il 70 % la potenza nota è sottostimata"}
    fonti, licenze = _fonti(ctx)
    area_out = {"tipo": tipo_area, "km2": round(km2, 3)}
    if tipo_area == "cabina":
        area_out["cod_ac"] = utente.get("cod_ac")              # mai il poligono dell'area GSE
    elif utente.get("nome_area"):
        area_out["nome"] = utente["nome_area"]
    for a in alts:
        a.pop("posizione_fonte", None)
    return {"versione": VERSIONE, "area": area_out, "area_km2": round(km2, 3), "regione": regione,
            "lettura": par["lettura"], "parametri": par, "alternative": alts,
            "conteggi": {c: sum(1 for a in alts if a["classe"] == c) for c in CLASSI},
            "sfruttamento": sfr, "avvisi": list(dict.fromkeys(avvisi)), "licenze": licenze, "fonti": fonti}


# ------------------------------------------------------------------------------------------------- riga di comando
def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("scouting", help="scouting idroelettrico su un'area GeoJSON")
    p.add_argument("--area", required=True, help="file GeoJSON (EPSG:4326)")
    p.add_argument("--tipo-area", default="poligono", choices=TIPI_AREA)
    p.add_argument("--regione", default=None)
    p.add_argument("--lettura", default=None, choices=LETTURE)
    p.add_argument("--archivi", default=None)
    p.add_argument("--dati-fv", default=None)
    p.set_defaults(funzione=_comando)


def _comando(a) -> dict:
    import json  # noqa: PLC0415
    area = json.loads(Path(a.area).read_text(encoding="utf-8"))
    par = {"tipo_area": a.tipo_area, "regione": a.regione, "lettura": a.lettura}
    return analizza(area, {k: v for k, v in par.items() if v}, a.archivi, dati_fv=a.dati_fv)


__all__ = ["analizza", "valuta", "Contesto", "parametri", "regime", "classe", "AreaNonAmmessa", "np", "LineString",
           "mapping", "regole"]
