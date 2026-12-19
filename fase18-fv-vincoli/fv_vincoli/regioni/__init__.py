"""Adattatori regionali della fase 18 (tappa 3): strati delle Regioni che si aggiungono a quelli nazionali o, dentro la
regione, li sostituiscono (campo di registro `sostituisce`).

Convenzione del registro (tappa 3, 01/12/2026; la usa anche l'Emilia-Romagna, il coordinatore unisce):

    [[strato]]
    id = "pug_pptr_bp_136"
    regione = "Puglia"                     # strato regionale: vale solo per i terreni in questa regione
    copertura = "Puglia"
    sostituisce = ["paesaggio_136"]        # dentro la regione prevale sugli strati nazionali dello stesso tema
    modulo = "regioni.puglia"              # moduli in fv_vincoli/regioni/<regione>.py (nome con il punto)

`applica(esiti, strati, ctx)` (chiamata alla fine di `analisi.esiti_strati`):
  * terreno in un'altra regione → gli esiti degli strati con `regione` diversa si tolgono (non sono «non disponibili»:
    non sono pertinenti, e non devono abbassare il giudizio);
  * regione ignota → restano solo gli esiti regionali che trovano qualcosa (interferenza, fascia, vicino), senza
    sostituzioni;
  * terreno nella regione e strato regionale disponibile → gli esiti degli strati in `sostituisce` si tolgono e l'esito
    regionale lo dice (`sostituisce`, nota); se lo strato regionale è «non_disponibile» restano quelli nazionali
    (ripiego) e la nota dell'esito regionale lo dice.

Attrezzi comuni per scaricare: ArcGIS REST (con riquadro, per le prove), WFS (con scelta dei typeName dal GetCapabilities
per parole chiave), costruzione dell'archivio con le informazioni del registro e valutazione con
`archivio.valuta_strato`. Scaricare gira solo sull'host (httpx); valutare usa solo sqlite3, shapely e pyproj.
"""
from __future__ import annotations

import json
import logging
import re
import time
import unicodedata
from pathlib import Path

import httpx

from .. import DATI, registro
from ..archivio import esito_vuoto, leggi_info, scrivi_archivio, valuta_strato

log = logging.getLogger(__name__)

TROVATO = ("interferenza", "fascia", "vicino")
NOTA_FUORI = "strato regionale: non pertinente fuori dalla regione"


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t)


def regione_ctx(ctx: dict) -> str | None:
    """Regione del terreno: ctx["regione"] o, se manca, dal codice ISTAT del comune (tabella di idonee.py)."""
    try:
        from ..idonee import regione
        return regione(ctx)
    except Exception:   # noqa: BLE001
        r = (ctx.get("regione") or "").strip()
        return r or None


def stessa(a: str | None, b: str | None) -> bool:
    return bool(a) and bool(b) and norm(a) == norm(b)


# (18/12/2026) Province autonome: il Trentino-Alto Adige ha fonti diverse a Trento e a Bolzano. Uno strato con
# `provincia` nel registro vale solo nella sua provincia (codice ISTAT della provincia del comune, prime tre cifre);
# con la provincia ignota vale come con la regione ignota (resta solo se trova qualcosa, senza sostituzioni).
PROVINCE_ISTAT = {"021": "Bolzano", "022": "Trento"}


def provincia_ctx(ctx: dict) -> str | None:
    p = (ctx.get("provincia") or "").strip()
    if p:
        return p
    istat = re.sub(r"\D", "", str(ctx.get("comune_istat") or ""))
    return PROVINCE_ISTAT.get(istat[:3]) if len(istat) == 6 else None


def pertinenza(s: dict, reg: str | None, prov: str | None) -> str:
    """«si», «no» o «ignota»: lo strato regionale `s` vale per il terreno (regione `reg`, provincia `prov`)?"""
    if not reg:
        return "ignota"
    if not stessa(s.get("regione"), reg):
        return "no"
    p = s.get("provincia")
    if not p:
        return "si"
    if not prov:
        return "ignota"
    return "si" if norm(prov).endswith(norm(p)) or norm(p).endswith(norm(prov)) else "no"


# ---------------------------------------------------------------------------------------------- sostituzioni
def sostituzioni_nazionali(esiti: list[dict], strati: list[dict]) -> list[dict]:
    """(18/12/2026, L7) `sostituisce` di uno strato SENZA `regione`: una fonte ufficiale nazionale che prende il posto di
    una non ufficiale dello stesso tema in tutta Italia (IGM al posto di OpenStreetMap). Esito della fonte ufficiale
    disponibile → gli esiti sostituiti si tolgono e l'esito lo dice (`sostituisce`, nota); non disponibile (archivio
    non ancora costruito) → si toglie lui e restano gli strati di prima, con la nota del ripiego: un archivio nuovo che
    manca non deve far diventare «incompleto» un controllo che prima era completo."""
    naz = {s["id"]: s for s in strati if s.get("sostituisce") and not s.get("regione")}
    if not naz:
        return esiti
    per_id = {s["id"]: s for s in strati}
    presenti = {e.get("strato"): e for e in esiti}
    via, note = set(), {}
    for sid, s in naz.items():
        e = presenti.get(sid)
        sost = [x for x in s["sostituisce"] if x in presenti]
        if e is None or not sost:
            continue
        if e.get("esito") == "non_disponibile":
            via.add(sid)
            for x in sost:
                note[x] = f"Fonte ufficiale «{s.get('nome', sid)}» non ancora disponibile: si usa questo strato."
        else:
            via.update(sost)
            note[sid] = ("Fonte ufficiale: prevale sugli strati " + ", ".join(f"«{per_id.get(x, {}).get('nome', x)}»"
                                                                              for x in sost) + ".")
            note[f"_{sid}"] = sost
    out = []
    for e in esiti:
        sid = e.get("strato")
        if sid in via:
            continue
        if sid in note:
            e = dict(e)
            base = (e.get("nota") or "").rstrip(" .")
            e["nota"] = ((base + ". ") if base else "") + note[sid]
            if f"_{sid}" in note:
                e["sostituisce"] = note[f"_{sid}"]
        out.append(e)
    return out


def applica(esiti: list[dict], strati: list[dict], ctx: dict) -> list[dict]:
    """Filtra gli esiti secondo `regione` e `sostituisce` del registro (vedi il docstring del modulo); prima le
    sostituzioni nazionali (`sostituisce` senza `regione`, 18/12/2026)."""
    esiti = sostituzioni_nazionali(esiti, strati)
    per_id = {s["id"]: s for s in strati}
    try:                                   # i moduli regionali danno gli esiti di tutti i loro strati del registro
        tutti = {s["id"]: s for s in registro() if s.get("regione")}
    except Exception:   # noqa: BLE001
        tutti = {}
    regionali = {**tutti, **{s["id"]: s for s in strati if s.get("regione")}}
    if not regionali:
        return esiti
    reg = regione_ctx(ctx)
    prov = provincia_ctx(ctx)
    out, via = [], set()
    if reg:
        for e in esiti:
            s = regionali.get(e.get("strato"))
            if s and pertinenza(s, reg, prov) == "si" and e.get("esito") != "non_disponibile":
                via.update(s.get("sostituisce") or [])
    for e in esiti:
        sid = e.get("strato")
        s = regionali.get(sid)
        if s is not None:
            pert = pertinenza(s, reg, prov)
            if pert == "no":
                continue
            if pert == "ignota" and e.get("esito") not in TROVATO:
                continue
            sost = [x for x in (s.get("sostituisce") or []) if x in per_id]
            if pert == "si" and sost:
                e = dict(e)
                base = (e.get("nota") or "").rstrip(" .")           # punto prima della frase aggiunta (02/12/2026)
                base = base + "." if base else ""
                if e.get("esito") == "non_disponibile":
                    e["nota"] = (base + " Si usano gli strati nazionali: "
                                 + ", ".join(per_id[x].get("nome", x) for x in sost) + ".").strip()
                else:
                    e["sostituisce"] = sost
                    e["nota"] = (base + " Fonte regionale: prevale sugli strati nazionali "
                                 + ", ".join(f"«{per_id[x].get('nome', x)}»" for x in sost) + ".").strip()
        elif sid in via:
            continue
        out.append(e)
    return out


# ---------------------------------------------------------------------------------------------- valutazione
def strati_modulo(nome_modulo: str, strati: list[dict] | None = None) -> list[dict]:
    return [s for s in (strati if strati is not None else registro()) if s["modulo"] == nome_modulo]


def letture(e: dict, s: dict) -> dict:
    """`effetto_prudente` e `letture` come negli altri moduli (formato dell'agente A)."""
    e["effetto_prudente"] = s.get("effetto_prudente") or s.get("effetto")
    tocca = e.get("esito") in ("interferenza", "fascia")
    e["letture"] = {k: {"effetto": eff,
                        "esclusa_m2": round(float(e.get("area_m2") or 0), 1) if eff == "esclude" and tocca else 0.0,
                        "quota_esclusa": round(float(e.get("quota") or 0), 4) if eff == "esclude" and tocca else 0.0}
                    for k, eff in (("norma", s.get("effetto")), ("prudente", e["effetto_prudente"]))}
    e["mostrabile"] = bool(s.get("mostrabile"))
    e["regione"] = s.get("regione")
    for k in ("idoneita", "norma_url", "valore_legale"):
        if s.get(k):
            e[k] = s[k]
    return e


def valuta(nome_modulo: str, terreno, ctx: dict, note=None) -> list[dict]:
    """Esiti degli strati del modulo regionale. Fuori dalla regione (regione nota) l'esito è «nessuna» con la nota
    NOTA_FUORI e `pertinente: False` (lo toglie `applica`; senza `applica` non abbassa il giudizio). `note(e, s)` può
    arricchire ogni esito."""
    dati = Path(ctx.get("dati") or DATI)
    ctx = {**ctx, "dati": dati}
    reg = regione_ctx(ctx)
    prov = provincia_ctx(ctx)
    out = []
    for s in strati_modulo(nome_modulo):
        if s.get("regione") and pertinenza(s, reg, prov) == "no":
            e = esito_vuoto(s, "nessuna", NOTA_FUORI)
            e["pertinente"] = False
            out.append(letture(e, s))
            continue
        try:
            e = valuta_strato(s, terreno, ctx)
        except Exception as ex:   # noqa: BLE001 - un archivio guasto non ferma gli altri
            log.exception("%s: %s non valutato", nome_modulo, s["id"])
            e = esito_vuoto(s, "non_disponibile", f"valutazione non riuscita ({ex.__class__.__name__})")
        info = leggi_info(dati / f"{s['id']}.sqlite")
        if info and str(info.get("mostrabile", "true")).lower() in ("false", "0", "no"):
            s = {**s, "mostrabile": False}
        if s.get("valore_legale") and e.get("esito") in TROVATO:
            e["nota"] = ((e.get("nota") or "") + " " + s["valore_legale"]).strip()
        if callable(note):
            e = note(e, s) or e
        out.append(letture(e, s))
    return out


# ---------------------------------------------------------------------------------------------- scarico (solo host)
def client(timeout: float = 300):
    from ..scaricatori import client as c
    return c(timeout)


def _get_json(c, url: str, params: dict, tentativi: int = 4) -> dict:
    err = None
    for k in range(tentativi):
        try:
            r = c.get(url, params=params)
            r.raise_for_status()
            d = r.json()
            if isinstance(d, dict) and "error" in d:
                raise RuntimeError(f"{url}: {d['error']}")
            return d
        except Exception as e:   # noqa: BLE001
            err = e
            time.sleep(2 * (k + 1))
    raise RuntimeError(f"{url} non risponde: {err}")


def arcgis_features(layer_url: str, c=None, where: str = "1=1", bbox: tuple | None = None, blocco: int = 200,
                    pausa: float = 0.3) -> list[dict]:
    """Feature GeoJSON (EPSG:4326) di uno strato ArcGIS REST (MapServer/<n>): prima gli identificativi (con il riquadro
    lon/lat se c'è), poi le feature a blocchi (server vecchi senza paginazione). Poligoni (anelli Esri) e punti."""
    from ..scaricatori import anelli_esri
    c = c or client()
    p = {"where": where, "returnIdsOnly": "true", "f": "json"}
    if bbox:
        p.update({"geometry": ",".join(f"{v:.6f}" for v in bbox), "geometryType": "esriGeometryEnvelope",
                  "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"})
    r = _get_json(c, f"{layer_url}/query", p)
    ids = sorted(r.get("objectIds") or [])
    campo_id = r.get("objectIdFieldName") or "OBJECTID"
    stato = {"per_where": False}   # alcuni strati (viste con join, es. ImpiantiFERDGR2122) rifiutano «objectIds»
    q = {"outFields": "*", "outSR": 4326, "returnGeometry": "true", "f": "json"}

    def _blocco(lista: list) -> list[dict]:
        """(07/12/2026) Un blocco rifiutato si divide a metà e si riprova: il SIT della Puglia risponde 400 «Unable to
        complete operation» con 200 poligoni dei siti contaminati e risponde con 20. Solo su un blocco piccolo che non
        passa nemmeno così si prova `where IN (…)` (le viste che rifiutano «objectIds»)."""
        testo = ",".join(map(str, lista))
        if not stato["per_where"]:
            try:
                return _get_json(c, f"{layer_url}/query", {**q, "objectIds": testo}, tentativi=2).get("features") or []
            except RuntimeError:
                if len(lista) > 10:
                    m = len(lista) // 2
                    return _blocco(lista[:m]) + _blocco(lista[m:])
                stato["per_where"] = True
        try:
            return _get_json(c, f"{layer_url}/query", {**q, "where": f"{campo_id} IN ({testo})"}, tentativi=2).get("features") or []
        except RuntimeError:
            if len(lista) > 1:
                m = len(lista) // 2
                return _blocco(lista[:m]) + _blocco(lista[m:])
            raise

    out = []
    for k in range(0, len(ids), blocco):
        d = {"features": _blocco(ids[k:k + blocco])}
        for f in d.get("features") or []:
            g = f.get("geometry") or {}
            if "rings" in g:
                geo = anelli_esri(g["rings"])
            elif "paths" in g:              # (18/12/2026) linee: reticolo idrografico, elettrodotti
                parti = [[tuple(x[:2]) for x in pp] for pp in g["paths"] if len(pp) >= 2]
                geo = ({"type": "LineString", "coordinates": parti[0]} if len(parti) == 1 else
                       {"type": "MultiLineString", "coordinates": parti} if parti else None)
            elif "x" in g and "y" in g:
                geo = {"type": "Point", "coordinates": [g["x"], g["y"]]}
            else:
                geo = None
            if geo:
                out.append({"type": "Feature", "geometry": geo, "properties": f.get("attributes") or {}})
        if pausa:
            time.sleep(pausa)
    return out


def arcgis_strati(servizio_url: str, c=None) -> list[dict]:
    """Elenco degli strati di un MapServer: [{"id", "name", "subLayerIds", "parentLayerId"}]."""
    c = c or client()
    return _get_json(c, servizio_url, {"f": "json"}).get("layers") or []


def wfs_typenames(url: str, c=None) -> list[tuple[str, str]]:
    """(name, title) dei FeatureType di un WFS (GetCapabilities 1.0.0)."""
    c = c or client()
    r = c.get(url, params={"service": "WFS", "version": "1.0.0", "request": "GetCapabilities"})
    r.raise_for_status()
    return typenames_da_capabilities(r.text)


def typenames_da_capabilities(xml: str) -> list[tuple[str, str]]:
    out = []
    for ft in re.findall(r"<(?:\w+:)?FeatureType\b.*?</(?:\w+:)?FeatureType>", xml, re.S):
        n = re.search(r"<(?:\w+:)?Name>(.*?)</(?:\w+:)?Name>", ft, re.S)
        t = re.search(r"<(?:\w+:)?Title>(.*?)</(?:\w+:)?Title>", ft, re.S)
        if n:
            out.append((n.group(1).strip(), (t.group(1).strip() if t else "")))
    return out


def scegli(typenames: list[tuple[str, str]], nomi: list[str], parole: list[str] | None = None) -> list[str]:
    """typeName da usare: quelli dell'elenco `nomi` presenti (con o senza prefisso del workspace); se nessuno c'è, quelli
    il cui nome o titolo contiene tutte le `parole` (normalizzate). Così un nome cambiato sul server si ritrova."""
    pres = {n: n for n, _t in typenames}
    pres.update({n.split(":")[-1]: n for n, _t in typenames})
    trovati = [pres[x] if x in pres else pres.get(x.split(":")[-1]) for x in nomi]
    trovati = [x for x in trovati if x]
    if trovati or not parole:
        return list(dict.fromkeys(trovati))
    pp = [norm(p) for p in parole]
    return [n for n, t in typenames if all(p in norm(n) + norm(t) for p in pp)]


def wfs_features(url: str, typename: str, c=None, bbox: tuple | None = None) -> list[dict]:
    from ..scaricatori import geojson_wfs
    return geojson_wfs(url, typename, c or client(600), bbox=bbox).get("features") or []


def wfs_features_a_pagine(url: str, typename: str, c=None, bbox: tuple | None = None, pagina: int = 50):
    """Le feature di un WFS GeoServer a pagine (`maxFeatures` + `startIndex`, accettati da GeoServer anche in WFS 1.0.0):
    una pagina alla volta, così la risposta intera (centinaia di MB per i boschi della Basilicata) non sta mai in memoria
    (07/12/2026: il processo veniva ucciso, «Killed», e il server smetteva di rispondere)."""
    from ..scaricatori import geojson_wfs
    c = c or client(600)
    inizio = 0
    while True:
        for tentativo in range(4):          # la RSDI a volte chiude la connessione a metà (07/12/2026): si riprova la pagina
            try:
                d = geojson_wfs(url, typename, c, bbox=bbox, extra={"maxFeatures": str(pagina), "startIndex": str(inizio)})
                break
            except httpx.TransportError:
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


def righe_da_feature(features: list[dict], nome, tipo, attributi=None, punti: bool = False) -> list[tuple]:
    """(geom, nome, tipo, attributi) da feature GeoJSON; `nome`, `tipo`, `attributi` sono funzioni delle proprietà o
    testi fissi. Solo poligoni (o solo punti con `punti=True`)."""
    from shapely.geometry import shape
    from ..scaricatori import feature_in_geometrie
    out = []
    if punti:
        it = []
        for ft in features:
            try:
                g = shape(ft["geometry"])
            except Exception:   # noqa: BLE001
                continue
            if g.geom_type in ("Point", "MultiPoint") and not g.is_empty:
                it.append((g, dict(ft.get("properties") or {})))
    else:
        it = feature_in_geometrie(features)
    for g, p in it:
        n = nome(p) if callable(nome) else nome
        t = tipo(p) if callable(tipo) else tipo
        a = attributi(p) if callable(attributi) else (attributi or {})
        out.append((g, " ".join(str(n or "").split()), str(t or ""), {k: v for k, v in a.items() if v not in (None, "")}))
    return out


def righe_geometrie(features: list[dict], nome, tipo, attributi=None, tipi_geom: tuple = ("Polygon", "LineString", "Point")
                    ) -> list[tuple]:
    """(18/12/2026) Come `righe_da_feature`, ma tiene anche linee e punti (reticolo, elettrodotti, beni puntuali):
    `tipi_geom` dice quali famiglie di geometrie tenere (le Multi* contano come le semplici)."""
    import shapely
    from shapely.geometry import shape
    out = []
    for ft in features:
        try:
            g = shapely.force_2d(shape(ft["geometry"]))
        except Exception:   # noqa: BLE001 - geometria mancante o rotta: si salta
            continue
        if g.is_empty or g.geom_type.replace("Multi", "") not in tipi_geom:
            continue
        if not g.is_valid:
            g = shapely.make_valid(g)
            if g.is_empty:
                continue
        p = dict(ft.get("properties") or {})
        n = nome(p) if callable(nome) else nome
        t = tipo(p) if callable(tipo) else tipo
        a = attributi(p) if callable(attributi) else (attributi or {})
        out.append((g, " ".join(str(n or "").split()), str(t or ""), {k: v for k, v in a.items() if v not in (None, "")}))
    return out


def costruisci_strato(s: dict, righe: list[tuple], dest: Path, **extra) -> int:
    """Archivio `<id>.sqlite` dello strato (formato § 2) con le informazioni del registro."""
    from ..scaricatori import elementi_spezzati
    if not righe:
        raise RuntimeError(f"{s['id']}: nessun elemento")
    info = {"id": s["id"], "nome": s["nome"], "fonte": s.get("fonte", ""), "url": s.get("url", ""),
            "licenza": s.get("licenza", ""), "attribuzione": s.get("attribuzione", ""),
            "copertura": s.get("copertura", ""), "regione": s.get("regione", ""),
            "mostrabile": "true" if s.get("mostrabile") else "false",
            **{k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v)
               for k, v in extra.items() if v is not None}}
    return scrivi_archivio(Path(dest) / f"{s['id']}.sqlite", info, elementi_spezzati(righe))


def costruisci_tutti(nome_modulo: str, raccogli: dict, dest: Path, solo: list[str] | None = None, **kw) -> dict:
    """Per ogni strato del modulo (o solo quelli in `solo`) chiama `raccogli[id](**kw)` → (righe, extra) e scrive
    l'archivio; un servizio che non risponde non ferma gli altri (finisce nell'uscita come errore)."""
    esito = {}
    for s in strati_modulo(nome_modulo):
        if solo and s["id"] not in solo:
            continue
        if s.get("archivi"):         # 18/12/2026: strato senza archivio proprio (legge quelli di altri strati)
            esito[s["id"]] = "nessun archivio proprio: legge " + ", ".join(s["archivi"])
            continue
        f = raccogli.get(s["id"])
        if f is None:
            esito[s["id"]] = "nessun adattatore"
            continue
        try:
            righe, extra = f(**kw)
            esito[s["id"]] = costruisci_strato(s, righe, dest, **(extra or {}))
        except Exception as e:   # noqa: BLE001
            log.exception("%s: %s non costruito", nome_modulo, s["id"])
            esito[s["id"]] = f"errore: {e.__class__.__name__}: {e}"[:300]
    return esito
