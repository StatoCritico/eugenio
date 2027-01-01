"""Torino – «Edificato del DBGT» della Città di Torino (WFS comunale, CC BY 4.0), 31/12/2026, attivo per decisione di Paolo dello stesso giorno.

Serve a rifare l'archivio di Torino: `un_vol_av` del BDTRE (adattatore `piemonte_bdtre`, DSM − DTM dell'Arpa sulle sagome
catastali) coincide dove esiste il LiDAR PST e sta circa 6 m sotto la gronda dove manca, in gran parte del sud-ovest della
città (prove in `fonti/torino.toml`).

Strato `Edificato` (WFS 1.1.0, GML, EPSG:32632): `altezza_edificio` = `qt_gronda` − `qt_suolo` (m), `numero_piani`,
`epoca_costruzione` (classi), `categoria_uso`, `gruppo` (principali o minori), `descrizione`, `valenza_storica`. I piani sono
quelli del Comune, dove ci sono; altrimenti nessuno. Edifici minori senza altezza: scartati, tranne
bassi fabbricati, box e baracche (volumi veri nei cortili), che prendono la mediana dei **minori** misurati vicini.
Edifici principali senza altezza e altezze **non plausibili** (regola di `plausibilita.py`, più quota oltre 40 m con più di
20 m per piano; i grattacieli e le chiese sono salvi): mediana delle altezze misurate entro 200 m, sempre dichiarata «stima».

Il servizio non ha pagine e a tratti chiude la connessione: `scarica` chiede quadrati di `lato` m, riprova con pause
crescenti, tiene i quadrati già scritti (un lavoro interrotto riprende) e toglie i doppioni sul bordo con il `gml:id`.
Un rifiuto esplicito (401, 403, 429) ferma tutto: non si insiste.

  python -m edifici3d.adattatori.torino --riquadro 388500 4984000 402500 4999000 --lavoro <temporanea> \\
      --uscita torino_dbgt.geojson --forza
  python -m edifici3d --zona torino prepara-regione --file torino_dbgt.geojson --archivio … --comune torino \\
      --istat 001272 --nome "Torino – Edificato del DBGT della Città"
"""
from __future__ import annotations

import argparse
import json
import math
import re
import time
import tomllib
from pathlib import Path

from .. import regionali as _R  # noqa: F401  (registra gli adattatori prima, come venezia.py)
from ..regionali import numero
from .a_dbgt import Nomi, adattatore, corpo_dbgt, minuscole, primo

TOML = Path(__file__).resolve().parents[2] / "fonti" / "torino.toml"
CAMPI = ("gruppo", "descrizione", "categoria_uso", "epoca_costruzione", "numero_piani", "altezza_edificio", "valenza_storica",
         "nome", "qt_gronda", "qt_suolo")
IGNOTO = "non conosciuto"
RIFIUTI = (401, 403, 429)
MIN_ALTEZZA = 1.5
MINORI_DA_STIMARE = ("basso fabbricato", "garage", "baracca")
STIMA_PROVVISORIA = 9.0
CONTROLLO = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")
# categorie del Comune → usi del modello (solo quelle senza dubbi; le altre restano «altro», col testo in `extra`)
USI = {"residenziale": "residenziale", "industriale": "capannone", "commerciale": "commerciale", "amministrativo": "uffici"}
USI_SERVIZI = (("servizi - istruzione", "scuola"), ("servizi - sede di ospedale", "ospedale"),
               ("sede di attività sportive - palestra", "palestra"))
RAGGIO_STIMA, MINIMO_STIMA = 200.0, 3
PIANI_ALTI_M, METRI_PER_PIANO = 40.0, 20.0


def _minore(gruppo) -> bool:
    return "principali" not in str(gruppo or "").lower()


def _corpo_torino(p: dict, g, z, quota_dtm, *, ad):
    pm = minuscole(p)
    h = numero(primo(pm, ("altezza_edificio",)))
    manca = h is None or h < MIN_ALTEZZA
    if manca:
        if _minore(primo(pm, ("gruppo",))) and not str(primo(pm, ("descrizione",)) or "").lower().startswith(MINORI_DA_STIMARE):
            return None
        p = {**p, "altezza_edificio": STIMA_PROVVISORIA}           # la sostituisce `_dopo_torino` con i vicini
    c = corpo_dbgt(p, g, None, quota_dtm, ad=ad)       # file 2D: la base è qt_suolo
    if c is None:
        return None
    c.fonte_altezza = c.fonte_altezza.replace("(gronda o colmo da verificare)", "(altezza di gronda)")
    if manca:
        c.extra["_da_stimare"] = "altezza assente nel DBGT"
    testo = str(primo(pm, ("numero_piani",)) or "").strip()
    n = re.match(r"\d+", testo)                         # «5», «5+s»: si legge il numero, il testo resta in `extra`
    if n and 1 <= int(n[0]) <= 60:
        c.piani = int(n[0])
        c.extra["piani_testo"] = testo
        c.extra["fonte_piani"] = "DBGT Città di Torino, numero_piani"
    uso = str(primo(pm, ("categoria_uso",)) or "").strip().lower()
    c.uso = next((u for t, u in USI_SERVIZI if uso.startswith(t)), None) or USI.get(uso.split(" - ")[0], "altro")
    if uso and uso != IGNOTO:
        c.extra["destinazione"] = uso
    epoca = str(primo(pm, ("epoca_costruzione",)) or "").strip()
    if epoca and epoca != IGNOTO:
        c.extra["epoca"] = epoca
    return c


TORINO = adattatore(
    "torino_dbgt", fonte="DBGT Città di Torino – Edificato", licenza="CC BY 4.0",
    attribuzione="Città di Torino – Edificato del DBGT (CC BY 4.0)", crs_file="EPSG:32632",
    campi_attesi=("altezza_edificio", "qt_gronda", "qt_suolo", "gruppo"),
    nomi=Nomi(id=("gml_id",), edificio=("gml_id",), altezza=("altezza_edificio",), estrusione=(), base=("qt_suolo",),
              porzione=(), altri=("gruppo", "descrizione", "valenza_storica")),
    regione="Piemonte", nome_breve="DBGT Città di Torino", etichetta_altezza="altezza_edificio",
    qualita="DBGT comunale, altezza di gronda")


def _dopo_torino(corpi: list) -> dict:
    """Altezze assenti o non plausibili → mediana dei corpi misurati entro RAGGIO_STIMA (o stima dall'uso), dichiarata."""
    from shapely import STRtree
    from ..plausibilita import giudica, mediana, mezzo_metro, stima_uso, testo_metri, verticale
    buoni = [c for c in corpi if "_da_stimare" not in c.extra]
    el = [{"anello": list(c.sagoma.exterior.coords)[:-1], "area": c.area, "gronda": c.gronda, "uso": c.uso,
           "destinazione": c.extra.get("destinazione"), "tipo": c.extra.get("descrizione")} for c in buoni]
    strani = set(giudica(el))
    for i, c in enumerate(buoni):
        if (c.piani and c.gronda > PIANI_ALTI_M and c.gronda / c.piani > METRI_PER_PIANO
                and not verticale(el[i]["destinazione"], el[i]["tipo"])):
            strani.add(i)
    for i in strani:
        c = buoni[i]
        c.extra["h_dbtr_scartata"] = round(c.gronda, 2)
        c.extra["_da_stimare"] = f"altezza DBGT non plausibile ({testo_metri(c.gronda)} m)"
    veri = [c for i, c in enumerate(buoni) if i not in strani]
    gruppi = {}                                        # i minori si stimano dai minori, i principali dai principali
    for m in (False, True):
        v = [c for c in veri if _minore(c.extra.get("gruppo")) == m]
        gruppi[m] = v, STRtree([c.sagoma.representative_point() for c in v])
    conta = {"assenti": len(corpi) - len(buoni), "non_plausibili": len(strani), "da_vicini": 0, "da_uso": 0}
    for c in corpi:
        motivo = c.extra.pop("_da_stimare", None)
        if motivo is None:
            continue
        m = _minore(c.extra.get("gruppo"))
        fonti, albero = gruppi[m]
        j = albero.query(c.sagoma.representative_point(), predicate="dwithin", distance=RAGGIO_STIMA)
        if len(j) >= MINIMO_STIMA:
            c.gronda, da = max(2.0, mezzo_metro(mediana([fonti[k].gronda for k in j]))), f"mediana di {len(j)} corpi entro {RAGGIO_STIMA:g} m"
            c.extra["stima_altezza"] = "vicini"
            conta["da_vicini"] += 1
        else:
            c.gronda, da = (3.0, "un piano") if m else (stima_uso(c.uso), "dall'uso")
            c.extra["stima_altezza"] = "uso"
            conta["da_uso"] += 1
        c.fonte_altezza = f"stima: {motivo}; {da}"
        c.qualita = "altezza stimata"
    return conta


TORINO.dopo = _dopo_torino
TORINO.corpo = lambda p, g, z, q, _ad=TORINO: _corpo_torino(p, g, z, q, ad=_ad)


def _coerenza(righe) -> str:
    n = ok = con_h = 0
    for p, _ in righe:
        pm = minuscole(p)
        h, qg, qs = (numero(primo(pm, (k,))) for k in ("altezza_edificio", "qt_gronda", "qt_suolo"))
        con_h += h is not None and h > 0
        if None in (h, qg, qs):
            continue
        n += 1
        ok += abs(qg - qs - h) < 0.05
    return f"altezza > 0 in {con_h} su {len(righe)}; qt_gronda − qt_suolo = altezza_edificio in {ok} su {n}"


TORINO.coerenza = _coerenza
ADATTATORI = (TORINO,)


# --------------------------------------------------------------------------------------------------------- scarico
def fonte(file: Path | None = None) -> dict:
    return tomllib.loads(Path(file or TOML).read_text(encoding="utf-8"))["fonti"]["edifici"]


def quadrati(riquadro, lato: float) -> list[tuple]:
    x0, y0, x1, y1 = riquadro
    return [(x0 + i * lato, y0 + j * lato, min(x1, x0 + (i + 1) * lato), min(y1, y0 + (j + 1) * lato))
            for i in range(math.ceil((x1 - x0) / lato)) for j in range(math.ceil((y1 - y0) / lato))]


def url(f: dict, q) -> str:
    from urllib.parse import urlencode
    crs = f["crs_servizio"]
    return f["servizio"] + "?" + urlencode({
        "service": "WFS", "version": "1.1.0", "request": "GetFeature", "typeName": f["strato"], "srsName": crs,
        "bbox": ",".join(f"{v:g}" if v != int(v) else str(int(v)) for v in q) + f",{crs}"})


def leggi_gml(testo: bytes) -> list[dict]:
    """GML del servizio → Feature GeoJSON con `gml_id`; errore se non è una FeatureCollection completa (file troncato)."""
    import xml.etree.ElementTree as ET
    if b"FeatureCollection" not in testa(testo) or b"</wfs:FeatureCollection>" not in testo[-400:]:
        raise ValueError("risposta non GML o troncata")
    if b"<!DOCTYPE" in testa(testo) or b"<!ENTITY" in testo:
        raise ValueError("GML con dichiarazioni non ammesse")
    testo = CONTROLLO.sub(b" ", testo)                 # il servizio lascia passare caratteri di controllo (31/12/2026: un \\x17 in `nome`)
    try:
        radice = ET.fromstring(testo)
    except ET.ParseError as e:
        raise ValueError(f"GML non leggibile: {e}") from e
    out = []
    for e in radice.iter():
        if e.tag.rsplit("}", 1)[-1] != "Edificato":
            continue
        gid = next((v for k, v in e.attrib.items() if k.endswith("}id")), None)
        prop, poli = {"gml_id": gid}, []
        for c in e:
            nome = c.tag.rsplit("}", 1)[-1]
            if nome in CAMPI:
                prop[nome] = (c.text or "").strip() or None
            elif nome == "msGeometry":
                poli = [_poligono(x) for x in c.iter() if x.tag.rsplit("}", 1)[-1] == "Polygon"]
        poli = [x for x in poli if x]
        if poli:
            out.append({"type": "Feature", "id": gid, "properties": prop,
                        "geometry": {"type": "MultiPolygon", "coordinates": poli} if len(poli) > 1
                        else {"type": "Polygon", "coordinates": poli[0]}})
    return out


def testa(b: bytes) -> bytes:
    return b[:3000]


def _poligono(e) -> list | None:
    esterno, interni = None, []
    for lato in e:
        nome = lato.tag.rsplit("}", 1)[-1]
        for pl in lato.iter():
            if pl.tag.rsplit("}", 1)[-1] == "posList" and pl.text:
                v = [float(x) for x in pl.text.split()]
                anello = [[v[i], v[i + 1]] for i in range(0, len(v) - 1, 2)]
                if len(anello) < 4:
                    continue
                if nome == "exterior":
                    esterno = anello
                elif nome == "interior":
                    interni.append(anello)
    return [esterno, *interni] if esterno else None


def _chiedi(cl, u: str, tentativi: int, pausa: float) -> list[dict]:
    import httpx
    errore = None
    for k in range(tentativi):
        if k:
            time.sleep(pausa * 2 ** k)
        try:
            r = cl.get(u)
            if r.status_code in RIFIUTI:
                raise RuntimeError(f"il servizio rifiuta la richiesta ({r.status_code}): ci si ferma")
            r.raise_for_status()
            return leggi_gml(r.content)
        except (httpx.HTTPError, ValueError) as e:
            errore = e
    raise ConnectionError(f"quadrato non scaricato dopo {tentativi} tentativi: {type(errore).__name__}")


def scarica(f: dict, riquadro, lavoro: Path, uscita: Path, lato: float = 800.0, client=None, tentativi: int = 5,
            pausa: float = 1.0, forza: bool = False) -> dict:
    """Quadrati → GeoJSON unico con il sistema dichiarato. Se qualche quadrato manca, `uscita` non si scrive: si rilancia
    lo stesso comando e si riprende da quelli mancanti."""
    import httpx
    if f.get("stato") != "attiva" and not forza:
        raise RuntimeError("fonte in attesa: non si usa finché non è attiva")
    lavoro, uscita = Path(lavoro), Path(uscita)
    lavoro.mkdir(parents=True, exist_ok=True)
    cl = client or httpx.Client(timeout=httpx.Timeout(30, read=120), follow_redirects=True,
                                headers={"User-Agent": "EuGEnio (https://eugenio.statocritico.it)"})
    visti, feat, mancano, qs = set(), [], [], quadrati(riquadro, lato)
    try:
        for q in qs:
            p = lavoro / ("q_" + "_".join(str(int(v)) for v in q) + ".json")
            if p.exists():
                fs = json.loads(p.read_text(encoding="utf-8"))
            else:
                try:
                    fs = _chiedi(cl, url(f, q), tentativi, pausa)
                except ConnectionError:
                    mancano.append(q)
                    continue
                t = p.with_suffix(".tmp")
                t.write_text(json.dumps(fs, ensure_ascii=False), encoding="utf-8")
                t.replace(p)
                time.sleep(pausa)
            for x in fs:
                if x["id"] is None or x["id"] not in visti:
                    visti.add(x["id"])
                    feat.append(x)
    finally:
        if client is None:
            cl.close()
    esito = {"quadrati": len(qs), "mancano": len(mancano), "edifici": len(feat)}
    if mancano:
        return {**esito, "uscita": None}
    uscita.write_text(json.dumps({"type": "FeatureCollection", "name": "torino_dbgt", "crs": {"type": "name", "properties": {
        "name": f["crs_servizio"]}}, "features": feat}, ensure_ascii=False), encoding="utf-8")
    return {**esito, "uscita": str(uscita)}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="scarico dell'edificato del DBGT della Città di Torino")
    a.add_argument("--riquadro", nargs=4, type=float, required=True, metavar=("X0", "Y0", "X1", "Y1"), help="EPSG:32632")
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--uscita", type=Path, required=True)
    a.add_argument("--forza", action="store_true", help="usa la fonte anche se è in attesa")
    o = a.parse_args(argv)
    r = scarica(fonte(), o.riquadro, o.lavoro, o.uscita, forza=o.forza)
    print(json.dumps(r, ensure_ascii=False))
    return 1 if r["mancano"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
