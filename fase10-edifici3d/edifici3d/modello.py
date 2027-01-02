"""Corpi ed edifici (§ 7 della proposta), piani e superfici (§ 8), indicatori geometrici (§ 9, analisi 1).

Un **corpo** è un prisma: sagoma (poligono in metri, sistema proiettato), quota del terreno, altezza di gronda e di colmo
sopra il terreno, tetto (piano o a falde), piani, fonte e qualità di ogni dato, edificio di appartenenza e licenza della
sagoma. Un **edificio** è l'insieme dei suoi corpi: si seleziona, si somma e va nei report come un'unità.

Piani: valore dichiarato nel CSV → visura catastale → stima dall'altezza (interpiano per uso). Superficie lorda =
Σ area × piani; netta ≈ 0,80–0,85 × lorda (0,82 se non c'è altro). La fonte di ogni numero resta accanto al numero.

Indicatori geometrici: volume lordo, superficie disperdente (pareti esposte + tetto + pavimento a terra), S/V, pareti
per orientamento (8 settori), pareti in comune con altri corpi (dello stesso edificio o confinanti): non disperdono,
tranne la parte che sporge sopra il corpo vicino più basso. Dal 02/01/2027, come nel sito: le altezze dei corpi si confrontano
con la quota del terreno (`quota_terreno`; None = quota ignota, nessun salto) e dove due corpi dello stesso edificio occupano
la stessa pianta vale solo il più alto. Sono grandezze geometriche, non metodiche UNI.

Le stesse regole sono nel sito (`fase5-sito/sito/edifici_calcoli.js`); i test controllano che le tabelle coincidano.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

from shapely.geometry import LineString, Point, Polygon, MultiPolygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

# interpiano tipico per uso (m), § 8: residenziale e uso ignoto 3,5 (31/12/2026, come fonti/piani.toml); uffici e scuole 3,3–3,6; ospedali 3,8–4,5; capannoni un piano
INTERPIANI: dict[str, float] = {
    "residenziale": 3.5, "uffici": 3.4, "scuola": 3.5, "ospedale": 4.0, "commerciale": 4.0, "altro": 3.5,
}
UN_PIANO = {"capannone", "palestra", "industriale"}       # un solo piano, qualunque sia l'altezza
SOVRALZO = 0.3            # sovralzo del piano terra sul terreno (m)
NETTA_SU_LORDA = 0.82     # rapporto tipico 0,80–0,85
CAT_CATASTALI = {         # categoria catastale → uso, per la stima dei piani
    "A": "residenziale", "A/10": "uffici", "B/1": "altro", "B/4": "uffici", "B/5": "scuola", "B/2": "ospedale",
    "C/1": "commerciale", "D/1": "capannone", "D/4": "ospedale", "D/7": "capannone", "D/8": "commerciale",
    "C/2": "capannone", "C/3": "capannone",
}
SETTORI = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]
TOLLERANZA_COMUNE = 0.25  # m: due lati più vicini di così sono una parete in comune


@dataclass
class Valore:
    """Un numero con la sua fonte: «csv», «visura», «stima», «DBTR UVL», «utente», … e la qualità (testo libero)."""
    valore: float | int | None
    fonte: str
    qualita: str | None = None


@dataclass
class Corpo:
    id: str
    edificio: str
    sagoma: Polygon                    # metri, sistema proiettato
    quota_terreno: float | None        # m s.l.m. (minimo o mediana del DTM, o base del DBTR)
    gronda: float                      # m sopra il terreno
    colmo: float | None = None         # m sopra il terreno; None o = gronda per il tetto piano
    tetto: str = "piano"               # piano | capanna | padiglione
    falde: int = 0
    piani: int | None = None
    fonte_sagoma: str = ""
    licenza: str = ""                  # licenza della sagoma: «CC BY 4.0» o «ODbL 1.0»
    fonte_altezza: str = ""
    qualita: str = ""
    uso: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def area(self) -> float:
        return float(self.sagoma.area)

    @property
    def altezza_media(self) -> float:
        """Altezza media del volume: tetto piano = gronda; falde = gronda + metà del dislivello."""
        if self.colmo is None or self.colmo <= self.gronda or self.tetto == "piano":
            return self.gronda
        return self.gronda + (self.colmo - self.gronda) / (2 if self.tetto in ("capanna", "monofalda") else 3)

    def proprieta(self) -> dict:
        d = {k: v for k, v in asdict(self).items() if k not in ("sagoma", "extra")}
        d["area"] = round(self.area, 1)
        return d


# --------------------------------------------------------------------------------------------- piani e superfici
def uso_da(categoria: str | None = None, osm_building: str | None = None, dichiarato: str | None = None) -> str:
    """Uso del corpo: dichiarazione dell'utente → categoria catastale → tag OSM `building` → «altro»."""
    if dichiarato:
        return dichiarato.strip().lower()
    if categoria:
        c = categoria.strip().upper().replace(" ", "")
        if c in CAT_CATASTALI:
            return CAT_CATASTALI[c]
        if c[:1] in CAT_CATASTALI:
            return CAT_CATASTALI[c[:1]]
    osm = {"house": "residenziale", "apartments": "residenziale", "residential": "residenziale", "detached": "residenziale",
           "office": "uffici", "school": "scuola", "university": "scuola", "hospital": "ospedale",
           "retail": "commerciale", "commercial": "commerciale", "industrial": "capannone", "warehouse": "capannone",
           "sports_hall": "palestra"}
    return osm.get((osm_building or "").strip().lower(), "altro")


def stima_piani(gronda: float, uso: str = "altro") -> int:
    """piani ≈ (gronda − sovralzo) ÷ interpiano, arrotondato, almeno 1 (un solo piano per capannoni e palestre)."""
    if uso in UN_PIANO:
        return 1
    if gronda is None or not math.isfinite(gronda) or gronda <= 0:
        return 1
    return max(1, round((gronda - SOVRALZO) / INTERPIANI.get(uso, INTERPIANI["altro"])))


def scegli(csv=None, visura=None, stima=None, nomi=("csv", "visura", "stima")) -> Valore:
    """Precedenza del § 8: valore del CSV → visura catastale → stima. Vuoti, testi non numerici e ≤ 0 si saltano."""
    for v, nome in zip((csv, visura, stima), nomi):
        n = numero(v)
        if n is not None and n > 0:
            return Valore(n, nome)
    return Valore(None, "mancante")


def numero(v) -> float | None:
    """Numero anche all'italiana («1.234,5»); None per vuoti e testi."""
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    s = str(v).strip().replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        x = float(s)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


@dataclass
class Edificio:
    id: str
    corpi: list[Corpo]

    def superfici(self, csv: dict | None = None, visura: dict | None = None) -> dict:
        """Piani e superfici con fonte. csv / visura: dict con le colonne facoltative di Patrimonio (piani_fuori_terra,
        piani_interrati, superficie_lorda, superficie_netta, superficie_catastale, anno_costruzione)."""
        csv, visura = csv or {}, visura or {}
        per_corpo = []
        lorda_stimata = 0.0
        for c in self.corpi:
            p = c.piani if c.piani else stima_piani(c.gronda, c.uso or "altro")
            per_corpo.append({"corpo": c.id, "piani": p, "fonte": "dato del corpo" if c.piani else "stima"})
            lorda_stimata += _parte_libera(c, self.corpi)[1].area * p     # due corpi sulla stessa pianta: conta il più alto
        piani_max = max((x["piani"] for x in per_corpo), default=None)
        piani = scegli(csv.get("piani_fuori_terra"), visura.get("piani_fuori_terra"), piani_max)
        interrati = scegli(csv.get("piani_interrati"), visura.get("piani_interrati"), None)
        lorda = scegli(csv.get("superficie_lorda"), visura.get("superficie_lorda"), lorda_stimata or None)
        netta_st = lorda.valore * NETTA_SU_LORDA if lorda.valore else None
        netta = scegli(csv.get("superficie_netta"), visura.get("superficie_netta"), netta_st)
        catastale = scegli(csv.get("superficie_catastale"), visura.get("superficie_catastale"), None)
        anno = scegli(csv.get("anno_costruzione"), visura.get("anno_costruzione"), None)
        return {"piani_fuori_terra": piani, "piani_interrati": interrati, "superficie_lorda": lorda,
                "superficie_netta": netta, "superficie_catastale": catastale, "anno_costruzione": anno,
                "per_corpo": per_corpo}


# --------------------------------------------------------------------------------------------- indicatori geometrici
def _lati(p: Polygon):
    xs = list(p.exterior.coords)
    for a, b in zip(xs, xs[1:]):
        if a != b:
            yield a, b
    for anello in p.interiors:
        cs = list(anello.coords)
        for a, b in zip(cs, cs[1:]):
            if a != b:
                yield a, b


def orientamento(a, b, ccw: bool) -> float:
    """Azimut (gradi da nord, in senso orario) della normale esterna del lato a→b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    nx, ny = (dy, -dx) if ccw else (-dy, dx)     # anello antiorario: la normale esterna è a destra
    return (math.degrees(math.atan2(nx, ny)) + 360) % 360


def settore(az: float) -> str:
    return SETTORI[int(((az + 22.5) % 360) // 45)]


def _poligoni(g: BaseGeometry) -> list[Polygon]:
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return []


def in_comune(a, b, altro: Polygon) -> float:
    """Lunghezza del lato a→b affacciata a un lato di `altro` parallelo (entro 5°) e a meno di TOLLERANZA_COMUNE."""
    seg = LineString([a, b])
    lung = seg.length
    ux, uy = (b[0] - a[0]) / lung, (b[1] - a[1]) / lung
    tot = 0.0
    for p in _poligoni(altro):
        for c, d in _lati(p):
            l2 = math.dist(c, d)
            if l2 < 1e-6:
                continue
            vx, vy = (d[0] - c[0]) / l2, (d[1] - c[1]) / l2
            if abs(ux * vy - uy * vx) > 0.087:          # non paralleli (più di ~5°)
                continue
            if abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) > TOLLERANZA_COMUNE:   # troppo lontani
                continue
            t1 = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
            t2 = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy
            tot += max(0.0, min(lung, max(t1, t2)) - max(0.0, min(t1, t2)))
    return min(tot, lung)


def timpani(c: Corpo) -> list[tuple[float, float]]:
    """Pareti sopra la gronda, [(azimut, m²)]: i due triangoli della capanna e, con una falda, anche la parete alta.
    Gemello di timpani() in fase5-sito/sito/edifici_calcoli.js (02/01/2027)."""
    if not c.colmo or c.colmo <= c.gronda or c.tetto not in ("capanna", "monofalda"):
        return []
    xs = list(c.sagoma.minimum_rotated_rectangle.exterior.coords)
    l1, l2 = math.dist(xs[0], xs[1]), math.dist(xs[1], xs[2])
    az = math.degrees(math.atan2(xs[1][0] - xs[0][0], xs[1][1] - xs[0][1]))
    lungo = az if l1 >= l2 else az + 90
    giu, salto = lungo + 90, c.colmo - c.gronda
    if math.cos(math.radians(giu)) > 1e-9:
        giu += 180
    luce, traverso, pieno = min(l1, l2), max(l1, l2), min(1.0, c.area / max(1e-9, l1 * l2))
    out = [((giu + 90) % 360, luce * salto / 2 * pieno), ((giu - 90) % 360, luce * salto / 2 * pieno)]
    if c.tetto == "monofalda":
        out.append(((giu + 180) % 360, traverso * salto * pieno))
    return out


def salto_quota(c: Corpo, o: Corpo) -> float:
    """Quanto il terreno di `o` è più alto di quello di `c` (m); 0 se una delle due quote manca."""
    a, b = c.quota_terreno, o.quota_terreno
    return float(b - a) if a is not None and b is not None and math.isfinite(a) and math.isfinite(b) else 0.0


def _valida(g: BaseGeometry) -> BaseGeometry:
    return g if g.is_valid else g.buffer(0)


def _parte_libera(c: Corpo, corpi: list[Corpo]) -> tuple[list[Corpo], BaseGeometry]:
    """(corpi più alti dello stesso edificio sulla stessa pianta, almeno il 2 %; pianta che resta a `c`). Gemello di sovrapposti()."""
    p, k = _valida(c.sagoma), next(i for i, x in enumerate(corpi) if x is c)
    sopra = []
    for j, o in enumerate(corpi):
        if o is c or o.edificio != c.edificio:
            continue
        d = o.gronda + salto_quota(c, o) - c.gronda
        if (d > 1e-6 or (abs(d) <= 1e-6 and j < k)) and p.intersection(_valida(o.sagoma)).area > 0.02 * p.area:
            sopra.append(o)
    return sopra, p.difference(unary_union([_valida(o.sagoma) for o in sopra])) if sopra else p


def _tratti(a, b, az: float, sopra: list[Corpo], davanti: list[Corpo]):
    """Tratti del lato a→b (lunghezza, punto 35 cm fuori, punto 35 cm dentro) dove non cambia ciò che sta davanti e dietro."""
    lung = math.dist(a, b)
    nx, ny = math.sin(math.radians(az)) * 0.35, math.cos(math.radians(az)) * 0.35
    tagli = {0.0, lung}
    for segno, lista in ((1, davanti), (-1, sopra)):
        p0 = Point(a[0] + segno * nx, a[1] + segno * ny)
        linea = LineString([p0, (b[0] + segno * nx, b[1] + segno * ny)])
        for o in lista:
            x = linea.intersection(_valida(o.sagoma).boundary)
            for g in getattr(x, "geoms", [x]):
                tagli |= {min(lung, p0.distance(Point(q))) for q in g.coords} if not g.is_empty else set()
    t = sorted(tagli)
    for u, v in zip(t, t[1:]):
        if v - u > 1e-6:
            f = (u + v) / 2 / lung
            x, y = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
            yield v - u, Point(x + nx, y + ny), Point(x - nx, y - ny)


def indicatori(edificio: Edificio, vicini: list[Corpo] = ()) -> dict:
    """Volume lordo, superfici disperdenti, S/V, pareti per orientamento e in comune (analisi 1 del § 9).

    Ogni lato di ogni corpo è una parete alta quanto la gronda del corpo; per i tratti che toccano un altro corpo
    (dello stesso edificio o dei vicini) la parte fino alla gronda del vicino è «in comune» e non disperde; la parte
    che sporge sopra disperde. I tetti a falde contano con la superficie inclinata. Stesse chiavi e stesse regole di
    indicatori() in fase5-sito/sito/edifici_calcoli.js (che in più usa le falde del rilievo, se ci sono)."""
    from shapely.geometry.polygon import orient
    altri = [c for c in vicini if c.edificio != edificio.id]
    corpi = edificio.corpi
    libere = [_parte_libera(c, corpi) for c in corpi]
    strati = any(sopra for sopra, _ in libere)
    volume = tetti = pavimenti = sottotetto = perimetro = 0.0
    pareti = {s: 0.0 for s in SETTORI}
    alte = {s: 0.0 for s in SETTORI}
    comuni_stesso = comuni_vicini = 0.0
    for c, (sopra, libera) in zip(corpi, libere):
        p = _valida(c.sagoma)
        if isinstance(p, Polygon):
            p = orient(p, 1.0)          # esterno antiorario, fori orari: la normale dei lati dei cortili guarda il cortile
        area = libera.area
        quota = area / c.area if c.area else 0.0
        volume += area * c.altezza_media
        sottotetto += area * (c.altezza_media - c.gronda)
        pavimenti += area
        if c.colmo and c.colmo > c.gronda and c.tetto != "piano":
            # larghezza minore del rettangolo minimo come campata: falde inclinate di atan(dislivello / semi-campata)
            xs = list(p.minimum_rotated_rectangle.exterior.coords)
            luce = min(math.dist(xs[0], xs[1]), math.dist(xs[1], xs[2]))
            semi = max(luce / (1 if c.tetto == "monofalda" else 2), 0.5)
            tetti += area / math.cos(math.atan((c.colmo - c.gronda) / semi))
        else:
            tetti += area
        for az, a in timpani(c):
            pareti[settore(az)] += a * quota
            alte[settore(az)] += a * quota
        ccw = p.exterior.is_ccw
        for a, b in _lati(p):
            lung = math.dist(a, b)
            if lung <= 1e-6:
                continue
            az = orientamento(a, b, ccw)
            if strati:                     # corpi uno sopra l'altro: tratto per tratto
                for pezzo, fuori, dentro in _tratti(a, b, az, sopra, [o for o in corpi + altri if o is not c]):
                    if any(_valida(o.sagoma).contains(dentro) for o in sopra):
                        continue           # parete nascosta dentro un corpo più alto
                    def alto(lista):
                        return max(((o.gronda + salto_quota(c, o), -i) for i, o in enumerate(lista)
                                    if o is not c and o.gronda + salto_quota(c, o) > 0 and _valida(o.sagoma).contains(fuori)), default=(0.0, 0))
                    hs, ks = alto(corpi)
                    hv, _ = alto(altri)
                    g = min(c.gronda, max(hs, hv))
                    pareti[settore(az)] += pezzo * (c.gronda - g)
                    if g <= 0:
                        perimetro += pezzo
                    elif hs >= hv:         # il corpo davanti prosegue sotto c: il contatto si vede da un lato solo
                        comuni_stesso += pezzo * g / (1 if _valida(corpi[-ks].sagoma).contains(dentro) else 2)
                    else:
                        comuni_vicini += pezzo * g
                continue
            esposta, libero = lung * c.gronda, lung
            for o in corpi + altri:
                if o is c:
                    continue
                comune = in_comune(a, b, o.sagoma)
                if comune <= 0.01:
                    continue
                coperta = comune * max(0.0, min(c.gronda, o.gronda + salto_quota(c, o)))
                esposta -= coperta
                if coperta > 0:
                    libero -= comune
                if o.edificio == c.edificio:
                    comuni_stesso += coperta / 2       # vista dai due corpi: metà per lato
                else:
                    comuni_vicini += coperta
            pareti[settore(az)] += max(esposta, 0.0)
            perimetro += max(libero, 0.0)
    pareti_esposte = sum(pareti.values())
    disperdente = pareti_esposte + tetti + pavimenti
    return {
        "volume_lordo": volume, "superficie_pavimento_terra": pavimenti, "superficie_tetti": tetti,
        "pareti_esposte": pareti_esposte, "pareti_per_orientamento": pareti,
        "pareti_in_comune_tra_corpi": comuni_stesso, "pareti_in_comune_con_vicini": comuni_vicini,
        "superficie_disperdente": disperdente, "s_su_v": disperdente / volume if volume > 0 else None,
        "volume_sottotetto": sottotetto, "pareti_sopra_gronda": sum(alte.values()), "sopra_gronda_per_orientamento": alte,
        "perimetro_esposto": perimetro, "corpi_sovrapposti": strati,
    }
