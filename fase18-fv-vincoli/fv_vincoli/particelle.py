"""Particelle catastali dal WFS INSPIRE dell'Agenzia delle Entrate (cartografia catastale, CC BY 4.0, nessuna chiave).

Il WFS (`owfs01.php`, MapServer) risponde **solo per riquadro** (BBOX in EPSG:6706, ordine «lat lon»): i filtri sugli
attributi e la ricerca per identificativo (RESOURCEID, GetFeatureById) danno errore 500 o «Richiesta non valida» (prove del
30/11/2026). E il riquadro ha un limite: per le particelle oltre ~0,0002 gradi² (~1 × 1,6 km) la risposta è **vuota senza
errore**; per i fogli (CP:CadastralZoning) oltre ~0,005 gradi² (~6 × 6 km). Quindi, dai dati catastali:

  1. **foglio**: riquadri di FOGLI_LAT × FOGLI_LON gradi a spirale attorno al punto del comune (al più ANELLI giri), finché
     compare il foglio (riferimento `<belfiore><sezione o _><foglio 4 cifre><allegato><sviluppo>`; tutti gli allegati e gli
     sviluppi dello stesso numero); dal foglio solo il riquadro (boundedBy);
  2. **particella**: il riquadro del foglio diviso in celle di PART_LAT × PART_LON gradi, dal centro verso fuori, finché
     compare la particella (`….<numero>`); la geometria arriva intera anche se esce dalla cella.

Dal punto sulla mappa: un quadrato di 2 × RAGGIO_PUNTO_M attorno al punto e la particella (non strada né acqua) che lo
contiene. Nessuna rete qui dentro: le funzioni ricevono `wfs(parametri) -> testo XML | None` (l'api ci mette tetti, turni e
copie; la riga di comando una chiamata semplice). Geometrie shapely in EPSG:4326 (lon, lat).
"""
from __future__ import annotations

import math
import re
from collections.abc import Callable

from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

URL_WFS = "https://wfs.cartografia.agenziaentrate.gov.it/inspire/wfs/owfs01.php"
ATTRIBUZIONE = "Agenzia delle Entrate – Cartografia catastale (CC BY 4.0)"
FOGLI_LAT, FOGLI_LON = 0.05, 0.07          # ~0,0035 gradi² (limite ~0,005)
PART_LAT, PART_LON = 0.008, 0.012          # ~0,0001 gradi² (limite ~0,0002)
ANELLI = 2                                 # giri della spirale dei fogli: 5 × 5 riquadri, ~25 × 28 km
MAX_CELLE = 36                             # celle di un foglio al più (fogli grandi di montagna: ~5 × 5 km)
PAGINA = 1000                              # COUNT di una richiesta; con «next» si chiede la pagina dopo (al più MAX_PAGINE)
MAX_PAGINE = 5
RAGGIO_PUNTO_M = 15

Wfs = Callable[[dict], "str | None"]


class NonTrovata(LookupError):
    """Foglio o particella non trovati (messaggio in italiano per la pagina)."""


def _testo(x) -> str:
    return x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "")


def risposta_valida(xml) -> bool:
    t = _testo(xml)
    return "FeatureCollection" in t[:3000] and "ServiceException" not in t[:500]


def _successiva(xml: str) -> int | None:
    m = re.search(r'next="[^"]*STARTINDEX=(\d+)', xml[:4000])
    return int(m.group(1)) if m else None


def _anello(lista: str) -> list[tuple[float, float]]:
    v = [float(x) for x in lista.split()]
    return [(v[i + 1], v[i]) for i in range(0, len(v) - 1, 2)]       # «lat lon» → (lon, lat)


def leggi_particelle(xml) -> list[tuple[str, object]]:
    """[(riferimento, geometria shapely EPSG:4326)] di una risposta GetFeature di CP:CadastralParcel (GML 3.2)."""
    t = _testo(xml)
    out = []
    for m in re.finditer(r"<CP:CadastralParcel\b[^>]*>(.*?)</CP:CadastralParcel>", t, re.S):
        b = m.group(1)
        rif = re.search(r"<CP:NATIONALCADASTRALREFERENCE>([^<]*)<", b)
        if not rif:
            continue
        poligoni = []
        for pol in re.findall(r"<gml:Polygon\b.*?</gml:Polygon>", b, re.S):
            est, buchi = None, []
            for parte, lista in re.findall(r"<gml:(exterior|interior)>.*?<gml:posList[^>]*>([^<]*)</gml:posList>", pol, re.S):
                a = _anello(lista)
                if len(a) < 3:
                    continue
                if parte == "exterior":
                    est = a
                else:
                    buchi.append(a)
            if est:
                p = Polygon(est, buchi)
                poligoni.append(p if p.is_valid else p.buffer(0))
        if poligoni:
            g = unary_union(poligoni)
            out.append((rif.group(1).strip(), g))
    return out


def leggi_fogli(xml) -> list[tuple[str, tuple[float, float, float, float]]]:
    """[(riferimento del foglio, riquadro (ovest, sud, est, nord))] di una risposta di CP:CadastralZoning."""
    t = _testo(xml)
    out = []
    for m in re.finditer(r"<CP:CadastralZoning\b[^>]*>(.*?)</CP:CadastralZoning>", t, re.S):
        b = m.group(1)
        rif = re.search(r"<CP:NATIONALCADASTRALZONINGREFERENCE>([^<]*)<", b)
        lo = re.search(r"<gml:lowerCorner>([^<]*)<", b)
        hi = re.search(r"<gml:upperCorner>([^<]*)<", b)
        if not (rif and lo and hi):
            continue
        la0, lo0 = map(float, lo.group(1).split()[:2])
        la1, lo1 = map(float, hi.group(1).split()[:2])
        out.append((rif.group(1).strip(), (lo0, la0, lo1, la1)))
    return out


def parametri(tipo: str, s: float, o: float, n: float, e: float, inizio: int = 0, quante: int = PAGINA) -> dict:
    p = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": f"CP:{tipo}",
         "BBOX": f"{s:.6f},{o:.6f},{n:.6f},{e:.6f}", "COUNT": str(quante)}
    if inizio:
        p["STARTINDEX"] = str(inizio)
    return p


def _tutte(wfs: Wfs, tipo: str, s, o, n, e) -> list[str]:
    """Testi delle pagine di una richiesta (al più MAX_PAGINE). Una risposta non valida si ritenta (il WFS a volte risponde
    «Richiesta non valida» e poi va); dall'08/12/2026 i tentativi chiedono pagine più piccole, perché per alcuni riquadri
    l'Agenzia rifiuta sempre COUNT=1000 e accetta 100 (Forlì, foglio 137: «non risponde come dovrebbe» a ogni clic, segnalato
    da Paolo); se resta non valida: RuntimeError."""
    testi, inizio, quante = [], 0, PAGINA
    for _ in range(MAX_PAGINE * 10):
        xml = None
        for q in (quante, quante, 100, 50):
            xml = wfs(parametri(tipo, s, o, n, e, inizio, q))
            if xml is None:
                raise RuntimeError("cartografia catastale occupata o tetto orario raggiunto: riprova tra poco")
            if risposta_valida(xml):
                quante = q
                break
        if not risposta_valida(xml):
            raise RuntimeError("il servizio della cartografia catastale non risponde come dovrebbe: riprova tra poco")
        t = _testo(xml)
        testi.append(t)
        inizio = _successiva(t)
        if not inizio:
            break
    return testi


def norm_foglio(f) -> str:
    f = str(f or "").strip().upper()
    if not f:
        raise ValueError("manca il foglio")
    if not re.fullmatch(r"[0-9A-Z]{1,4}", f):
        raise ValueError(f"foglio «{f}» non valido")
    return f.zfill(4) if f.isdigit() else f.rjust(4, "0")


def norm_particella(p) -> str:
    p = str(p or "").strip().upper()
    if not re.fullmatch(r"[0-9A-Z]{1,8}", p):
        raise ValueError(f"particella «{p}» non valida")
    return (p.lstrip("0") or "0") if p.isdigit() else p


def _np(p: str) -> str:
    p = p.strip().upper()
    return (p.lstrip("0") or "0") if p.isdigit() else p


def norm_sezione(s) -> str:
    s = str(s or "").strip().upper()
    if s in ("", "_", "-"):
        return ""
    if not re.fullmatch(r"[A-Z0-9]", s):
        raise ValueError(f"sezione «{s}» non valida (una lettera)")
    return s


def scomponi(rif: str) -> dict:
    """'H294_007300.140' → belfiore H294, sezione '', foglio '73', allegato '0', sviluppo '0', particella '140'."""
    testa, _, par = rif.partition(".")
    if len(testa) < 9:
        return {}
    f = testa[5:9]
    return {"belfiore": testa[:4], "sezione": "" if testa[4] == "_" else testa[4],
            "foglio": str(int(f)) if f.isdigit() else f.lstrip("0"), "allegato": testa[9:10], "sviluppo": testa[10:11],
            "particella": par, "riferimento": rif}


def _stesso_foglio(rif: str, belfiore: str, sezione: str, foglio4: str) -> bool:
    return (rif[:4].upper() == belfiore and rif[5:9].upper() == foglio4
            and (rif[4].upper() == (sezione or "_") or not sezione))


def spirale(lon: float, lat: float, anelli: int, dlat: float, dlon: float):
    """(giro, riquadro (ovest, sud, est, nord)) attorno al punto, dal centro verso fuori."""
    for r in range(anelli + 1):
        for i in range(-r, r + 1):
            for j in range(-r, r + 1):
                if max(abs(i), abs(j)) != r:
                    continue
                o, s = lon - dlon / 2 + i * dlon, lat - dlat / 2 + j * dlat
                yield r, (o, s, o + dlon, s + dlat)


def cerca_fogli(wfs: Wfs, belfiore: str, sezione: str, foglio, centro: tuple[float, float],
                anelli: int = ANELLI) -> list[tuple[str, tuple]]:
    """Fogli (tutti gli allegati e sviluppi) con quel numero nel comune, dal punto del comune verso fuori. Si ferma alla fine
    del giro in cui li trova. NonTrovata se non ci sono entro `anelli` giri."""
    belfiore, sezione, f4 = belfiore.strip().upper(), norm_sezione(sezione), norm_foglio(foglio)
    trovati: dict[str, tuple] = {}
    giro_trovato = None
    for giro, (o, s, e, n) in spirale(centro[0], centro[1], anelli, FOGLI_LAT, FOGLI_LON):
        if giro_trovato is not None and giro > giro_trovato:
            break
        for t in _tutte(wfs, "CadastralZoning", s, o, n, e):
            for rif, bb in leggi_fogli(t):
                if _stesso_foglio(rif, belfiore, sezione, f4):
                    trovati[rif] = bb
        if trovati and giro_trovato is None:
            giro_trovato = giro
    if not trovati:
        raise NonTrovata(f"foglio {int(f4) if f4.isdigit() else f4} non trovato nella cartografia catastale del comune "
                         f"{belfiore}{' sezione ' + sezione if sezione else ''}: controlla comune, sezione e foglio, "
                         "oppure scegli il terreno sulla mappa")
    return sorted(trovati.items())


def celle(bb: tuple, dlat: float = PART_LAT, dlon: float = PART_LON) -> list[tuple]:
    """Celle del riquadro, dal centro verso fuori (la particella cercata è più spesso verso il centro del foglio)."""
    o, s, e, n = bb
    ni, nj = max(1, math.ceil((e - o) / dlon)), max(1, math.ceil((n - s) / dlat))
    wo, wl = (e - o) / ni, (n - s) / nj
    cx, cy = (ni - 1) / 2, (nj - 1) / 2
    tutte = [(o + i * wo, s + j * wl, o + (i + 1) * wo, s + (j + 1) * wl, (i - cx) ** 2 + (j - cy) ** 2)
             for i in range(ni) for j in range(nj)]
    return [c[:4] for c in sorted(tutte, key=lambda c: c[4])]


def particella_nei_fogli(wfs: Wfs, fogli: list[tuple[str, tuple]], particella) -> tuple[str, object]:
    """(riferimento, geometria) della particella nei riquadri dei fogli. Se compare in più sezioni: ValueError."""
    par = norm_particella(particella)
    teste = {rif[:11] for rif, _ in fogli}
    trovate: dict[str, object] = {}
    n = 0
    for _rif, bb in fogli:
        for o, s, e, nn in celle(bb):
            n += 1
            if n > MAX_CELLE * max(1, len(fogli)):
                break
            for t in _tutte(wfs, "CadastralParcel", s, o, nn, e):
                for rif, g in leggi_particelle(t):
                    testa, _, p = rif.partition(".")
                    if testa in teste and _np(p) == par:
                        trovate[rif] = g
            if trovate:
                break
        if trovate:
            break
    if not trovate:
        raise NonTrovata(f"particella {par} non trovata nel foglio: controlla il numero o scegli il terreno sulla mappa")
    sezioni = {scomponi(r)["sezione"] for r in trovate}
    if len(sezioni) > 1:
        raise ValueError(f"la particella {par} c'è in più sezioni ({', '.join(sorted(s or '_' for s in sezioni))}): indica la sezione")
    rif = sorted(trovate)[0]
    g = unary_union(list(trovate.values())) if len(trovate) > 1 else trovate[rif]
    return rif, g


def particella_da_catasto(wfs: Wfs, belfiore: str, sezione: str, foglio, particella, centro: tuple[float, float]) -> dict:
    """{riferimento, geometria, parti, fonte} della particella, dal WFS."""
    fogli = cerca_fogli(wfs, belfiore, sezione, foglio, centro)
    rif, g = particella_nei_fogli(wfs, fogli, particella)
    return {"riferimento": rif, "geometria": g, "parti": scomponi(rif), "fonte": ATTRIBUZIONE}


def particella_nel_punto(wfs: Wfs, lon: float, lat: float, raggio_m: float = RAGGIO_PUNTO_M) -> dict | None:
    """La particella (non strada né acqua) che contiene il punto; None se il punto cade su una strada o fuori."""
    dy = raggio_m / 110_574.0
    dx = raggio_m / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    from shapely.geometry import Point
    pt = Point(lon, lat)
    for t in _tutte(wfs, "CadastralParcel", lat - dy, lon - dx, lat + dy, lon + dx):
        for rif, g in leggi_particelle(t):
            if re.match(r"^(STRADA|ACQU)", rif.partition(".")[2], re.I):
                continue
            if g.covers(pt):
                return {"riferimento": rif, "geometria": g, "parti": scomponi(rif), "fonte": ATTRIBUZIONE}
    return None


def wfs_semplice(parametri_wfs: dict, timeout: float = 30) -> str | None:
    """Una chiamata al WFS senza tetti (solo per la riga di comando sull'host)."""
    import httpx
    r = httpx.get(URL_WFS, params=parametri_wfs, timeout=timeout, follow_redirects=True,
                  headers={"User-Agent": "EuGEnio/1.0 (+https://eugenio.statocritico.it) fase 18"})
    r.raise_for_status()
    return r.text


def particella_da_wfs(belfiore: str, sezione: str, foglio, particella, centro: tuple[float, float] | None = None) -> dict:
    """Per la riga di comando: il foglio si cerca attorno al punto del comune (`centro`, lon e lat), che serve."""
    if not centro:
        raise SystemExit("serve il punto del comune (--centro lon,lat) per cercare il foglio nella cartografia")
    return particella_da_catasto(wfs_semplice, belfiore, sezione, foglio, particella, centro)


def multipoligono(g) -> MultiPolygon:
    if isinstance(g, MultiPolygon):
        return g
    if isinstance(g, Polygon):
        return MultiPolygon([g])
    parti = [p for p in getattr(g, "geoms", []) if isinstance(p, (Polygon, MultiPolygon))]
    return multipoligono(unary_union(parti)) if parti else MultiPolygon()
