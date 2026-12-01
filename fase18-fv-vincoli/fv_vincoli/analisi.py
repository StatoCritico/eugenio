"""Analisi complessiva di un terreno per un impianto FV a terra o agrivoltaico (§ 5 del contratto; agente E).

    analizza(terreno, potenza_kwp, cer, agrivoltaico, dati) -> dict

1. per ogni modulo citato nel registro, se c'è ed espone `valuta(terreno, ctx)`, i suoi esiti; gli strati del registro
   senza esito (modulo assente, o senza `valuta`) si valutano in modo generico dall'archivio (`archivio.valuta_strato`),
   che dà «non_disponibile» se l'archivio non c'è ancora sul server: **mai** letto come «nessun vincolo»;
2. `idonee.classifica(esiti, ctx)` (agente C), con `ctx["comune_istat"]` e `ctx["regione"]` dalla particella;
   `intorno.cumulo_fasce` (impianti esistenti per le fasce in km scelte dall'utente, OSM e TZ-SAM sommati senza doppioni;
   usa `cumulo.per_fasce` dell'agente D se c'è); `sole.producibilita(terreno, ctx)` (agente B), se c'è, altrimenti una
   stima indicativa per latitudine;
3. area utile in due **letture** (V1, Paolo 30/11 ore 21:16: la sceglie l'utente, predefinita «prudente»; «norma» con
   `effetto`, «prudente» con `letture`/`effetto_prudente` dell'esito o del registro, ripiego su `effetto`) e due **scenari** («FV a terra», «agrivoltaico»: nel primo si toglie anche la zona agricola se le regole
   dicono che il FV a terra vi è vietato): terreno − margine dai confini (5 m) − parti escluse (con le fasce) − pezzi più
   piccoli del pezzo minimo (V7, Paolo 30/11 ore 21:31: 20 % della superficie necessaria per la potenza e almeno 2.000 m²,
   senza tetto, `pezzo_minimo`), margine (5 m) e pezzo modificabili dall'utente; la parte esclusa come unico poligono
   cumulativo (V2); tabella per particella. Nella lettura «prudente» la parte coperta è `_geom_prudente` dell'esito se c'è
   (es. pendenza oltre il 15 % invece del 20 %), altrimenti `_geom`;
4. potenza installabile con la superficie specifica (1,4 ha/MWp a terra, 2,5 ha/MWp agrivoltaico, come la pagina CER) e
   confronto con la potenza di riferimento;
5. giudizio sintetico: «fattibile», «fattibile con condizioni», «da verificare» (il migliore possibile finché paesaggio e
   beni culturali non sono verificati), «critico», «non fattibile», con i motivi, in tutte e due le letture.

Le geometrie degli strati con `mostrabile = false` non escono mai: l'area utile ha la geometria solo se nessuno di quegli
strati la taglia (altrimenti solo le superfici, `geometria_riservata`).

I moduli degli altri agenti si caricano per nome (`fv_vincoli.modulo`): se mancano o falliscono l'analisi va avanti e lo
dice. Un esito può portare le chiavi private `_geom` e `_geom_prudente` (shapely EPSG:4326, parte del terreno coperta
nelle due letture): si usano qui e si tolgono prima della risposta (`senza_private`, su tutta la risposta, anche dentro
idoneità, cumulo e sole).
"""
from __future__ import annotations

import logging
from pathlib import Path

import shapely
from shapely.geometry import mapping

from . import NOMI_GRUPPI, VERSIONE, modulo, moduli, registro
from .archivio import area_m2, esito_vuoto, in_gradi, in_metri, ripara, valuta_strato
from .intorno import FASCE_KM, cumulo_fasce, fasce_valide

log = logging.getLogger(__name__)

MARGINE_M = 5.0                 # margine dai confini (V7, 30/11 ore 21:16: 5 m, modificabile)
PEZZO_MIN_M2 = 5000.0           # solo per chi lo passa esplicitamente; il predefinito dipende dalla potenza: pezzo_minimo()
PEZZO_QUOTA, PEZZO_MIN_ASSOLUTO = 0.20, 2000.0   # V7 (30/11 ore 21:31): 20 % della superficie necessaria, almeno 2.000 m²
HA_MWP = {"terra": 1.4, "agrivoltaico": 2.5}
LIMITE_CER_KWP = 1000.0
RAGGIO_CUMULO_KM = 20.0         # solo per compatibilità: ora contano le fasce dell'utente (la più lontana fa da raggio)
LETTURE = ("norma", "prudente")  # V1 (30/11 ore 21:16): la sceglie l'utente, predefinita «prudente»
LETTURA_PREDEFINITA = "prudente"
# soglie di pendenza delle due letture (Paolo 30/11 ore 21:31: «norma» dal 20 %, «prudente» dal 15 %), modificabili
# dall'utente (Paolo 30/11 ore 21:38), come la casella «Considera i SIN aree idonee» (predefinita sì)
PENDENZA_PCT = {"norma": 20.0, "prudente": 15.0}
SIN_IDONEI = True
SCENARI = ("terra", "agrivoltaico")
NOMI_SCENARI = {"terra": "FV a terra", "agrivoltaico": "agrivoltaico"}
GIUDIZI = ("fattibile", "fattibile con condizioni", "da verificare", "critico", "non fattibile")
GRUPPI_PAESAGGIO = ("paesaggio", "beni_culturali")
MOTIVO_PAESAGGIO = ("vincoli paesaggistici e beni culturali non ancora verificati (strati non disponibili su questo "
                    "server): il giudizio non può essere migliore di «da verificare»")
NOTA_MODULO = "valutazione del gruppo non ancora disponibile in questa versione"
NOTA_RISERVATA = ("geometria non mostrata: la tagliano strati la cui licenza non permette di mostrarne le geometrie "
                  "(si danno solo le superfici)")
# le tre domande del webinar (ing. Amore, 25/11/2026): quali gruppi vanno sotto ciascuna, nella pagina e nella relazione
DOMANDE = (
    {"id": "si_puo_fare", "titolo": "Si può fare?", "gruppi": ("suolo", "idonee"),
     "testo": "uso del suolo, aree idonee, divieto del FV a terra in area agricola, superficie utile nei due scenari"},
    {"id": "vincoli", "titolo": "Dove sono i vincoli?", "gruppi": ("ambiente", "paesaggio", "beni_culturali", "rischi"),
     "testo": "ambiente, paesaggio, beni culturali, pericolosità"},
    {"id": "intorno", "titolo": "Cosa c'è intorno?", "gruppi": ("cumulo", "rete", "sole"),
     "testo": "impianti FV già realizzati per fascia, cabina primaria più vicina, producibilità"},
)
# verifiche che EuGEnio NON fa (dati non aperti o non cartografati): sempre nella pagina e nella relazione
VERIFICHE_NON_FATTE = (
    {"voce": "Destinazione urbanistica", "come": "certificato di destinazione urbanistica (CDU) e norme del piano comunale",
     "chi": "Comune"},
    {"voce": "Usi civici", "come": "quasi mai cartografati: chiederli subito", "chi": "Comune e Regione"},
    {"voce": "Linee elettriche di media e bassa tensione (MT/BT)", "come": "tracciati e fasce non aperti",
     "chi": "gestore della rete di distribuzione"},
    {"voce": "Gasdotti", "come": "tracciati e fasce di rispetto non aperti", "chi": "gestore della rete del gas"},
    {"voce": "Acquedotti e fognature", "come": "tracciati e fasce non aperti", "chi": "gestore del servizio idrico"},
)
CATASTO = {"testo": "Particelle: Agenzia delle Entrate – cartografia catastale (CC BY 4.0)",
           "url": "https://www.agenziaentrate.gov.it/portale/web/guest/schede/fabbricatiterreni/consultazione-cartografia-catastale",
           "licenza": "CC BY 4.0"}


def producibilita_indicativa(lat: float) -> dict:
    """Producibilità specifica indicativa (kWh/kWp all'anno) di un impianto a terra fisso ben orientato, per latitudine:
    da ~1.150 a 46° N a ~1.650 a 37° N (ordine di grandezza dei valori PVGIS in Italia). Solo per il primo controllo."""
    kwh = 1150 + (46.0 - max(36.0, min(47.5, lat))) * 55
    return {"kwh_kwp": round(kwh), "metodo": "stima indicativa per latitudine (non PVGIS): da verificare con PVGIS o "
                                             "con la pagina Producibilità", "fonte": "elaborazione EuGEnio"}


def _chiama(nome: str, funzione: str, *a, **k):
    """mod.funzione(*a, **k) se il modulo e la funzione ci sono; (None, motivo) altrimenti o se fallisce."""
    m = modulo(nome)
    f = getattr(m, funzione, None) if m else None
    if not callable(f):
        return None, NOTA_MODULO
    try:
        return f(*a, **k), ""
    except Exception as e:   # noqa: BLE001 - l'analisi va avanti senza quel gruppo
        log.exception("fv_vincoli: %s.%s non riuscita", nome, funzione)
        return None, f"valutazione non riuscita ({e.__class__.__name__})"


def esiti_strati(terreno, ctx: dict, strati: list[dict]) -> list[dict]:
    """Esiti di tutti gli strati del registro (moduli dei gruppi, poi la valutazione generica per quelli che mancano)."""
    esiti: list[dict] = []
    for nome in moduli(strati):
        miei = [s for s in strati if s["modulo"] == nome]
        r, motivo = _chiama(nome, "valuta", terreno, ctx)
        if r is None and motivo != NOTA_MODULO:
            esiti += [esito_vuoto(s, "non_disponibile", motivo) for s in miei]
        elif r:
            esiti += [dict(x) for x in r if isinstance(x, dict) and x.get("strato")]
    fatti = {e["strato"] for e in esiti}
    for s in strati:
        if s["id"] not in fatti:
            try:
                esiti.append(valuta_strato(s, terreno, ctx))
            except Exception as e:   # noqa: BLE001
                log.exception("fv_vincoli: strato %s non valutato", s["id"])
                esiti.append(esito_vuoto(s, "non_disponibile", f"valutazione non riuscita ({e.__class__.__name__})"))
    esiti, ctx["strati_sostituiti"] = scegli_copertura(esiti, strati, terreno, ctx)
    ordine = {g: i for i, g in enumerate(NOMI_GRUPPI)}
    esiti.sort(key=lambda e: (ordine.get(e.get("gruppo"), 99), e.get("strato", "")))
    return esiti


# ---------------------------------------------------------------------------------------------- strati regionali
# Proposta di contratto della tappa 3a (01/12/2026): campi `sostituisce` e `solo_in_copertura` del registro.
def _norm_regione(t) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in t if ch.isalpha())


def _nazionale(s: dict) -> bool:
    return _norm_regione(s.get("copertura") or "nazionale") in ("nazionale", "italia", "")


def dentro_copertura(s: dict, terreno, ctx: dict, cache: dict | None = None) -> bool:
    """Il terreno è nella copertura dello strato? Strati nazionali: sempre. Strati regionali: dalla regione del contesto
    (`ctx["regione"]`, nome con o senza trattino); se manca, dalla funzione `copre(terreno, ctx)` del modulo dello strato
    (es. confini dei Comuni dall'archivio regionale), altrimenti no."""
    if _nazionale(s):
        return True
    coperte = {_norm_regione(x) for x in str(s.get("copertura")).split(",") if x.strip()}
    reg = _norm_regione(ctx.get("regione"))
    if reg:
        return reg in coperte
    cache = {} if cache is None else cache
    nome = s.get("modulo") or ""
    if nome not in cache:
        m = modulo(nome)
        f = getattr(m, "copre", None) if m else None
        try:
            cache[nome] = bool(f(terreno, ctx)) if callable(f) else False
        except Exception:   # noqa: BLE001
            log.exception("fv_vincoli: copre() di %s non riuscita", nome)
            cache[nome] = False
    return cache[nome]


def scegli_copertura(esiti: list[dict], strati: list[dict], terreno, ctx: dict) -> tuple[list[dict], list[dict]]:
    """Strati regionali che prevalgono sui nazionali dello stesso tema (registro: `sostituisce = ["<id nazionale>"]`,
    `solo_in_copertura = true`):
      * fuori dalla copertura lo strato regionale non compare (non è un dato mancante: vale il nazionale);
      * dentro, se l'esito regionale c'è, gli esiti nazionali che sostituisce escono dall'elenco (restano in
        `strati_sostituiti`, con il motivo) e l'esito regionale ha `sostituisce`;
      * dentro, se l'esito regionale è «non_disponibile» (archivio non preparato, o la fonte non copre il terreno, es. la
        variante PAI fuori dalle sue Unità di gestione), resta il nazionale con una nota, e l'esito regionale esce; se manca
        anche il nazionale resta solo l'esito regionale (un solo «non_disponibile» per tema).
    Gli strati senza questi campi (anche quelli regionali degli agenti A–D) non cambiano."""
    per_esito = {e.get("strato"): e for e in esiti}
    tolti: set = set()
    sostituiti: list[dict] = []
    cache: dict = {}
    for s in strati:
        sost = [x for x in (s.get("sostituisce") or []) if x]
        if not (sost or s.get("solo_in_copertura")) or _nazionale(s):
            continue
        e = per_esito.get(s["id"])
        if not dentro_copertura(s, terreno, ctx, cache):
            tolti.add(s["id"])
            continue
        if not sost or e is None:
            continue
        naz = [per_esito[x] for x in sost if x in per_esito]
        if e.get("esito") == "non_disponibile":
            if any(n.get("esito") != "non_disponibile" for n in naz):
                tolti.add(s["id"])
                for n in naz:
                    n["nota"] = (f"{n.get('nota') or ''} Dato regionale «{s.get('nome', s['id'])}» non usabile qui "
                                 f"({e.get('nota') or 'non disponibile'}): vale questo strato.").strip()
            else:
                tolti.update(n.get("strato") for n in naz)
            continue
        e["sostituisce"] = [n.get("strato") for n in naz] or sost
        for n in naz:
            tolti.add(n.get("strato"))
            sostituiti.append({"strato": n.get("strato"), "nome": n.get("nome"), "esito": n.get("esito"),
                               "sostituito_da": s["id"], "nome_sostituto": s.get("nome", s["id"]),
                               "copertura": s.get("copertura")})
    return [e for e in esiti if e.get("strato") not in tolti], sostituiti




# ---------------------------------------------------------------------------------------------- letture e area utile
def pezzo_minimo(potenza_kwp: float, scenario: str = "terra", ha_mwp: dict | None = None) -> float:
    """Pezzo minimo utile predefinito in m² (V7, decisione di Paolo del 30/11 ore 21:31; QUI soltanto, così si cambia in
    un punto): 20 % della superficie necessaria per la potenza di riferimento (1,4 ha/MWp a terra, 2,5 agrivoltaico) e
    almeno 2.000 m², senza tetto. L'utente lo può cambiare (campo della pagina, collegamento, `pezzo_min_m2`)."""
    ha = {**HA_MWP, **(ha_mwp or {})}[scenario]
    necessaria = max(0.0, float(potenza_kwp or 0)) / 1000 * ha * 10000
    return round(max(PEZZO_MIN_ASSOLUTO, PEZZO_QUOTA * necessaria), 0)


REGOLA_PEZZO = (f"{round(100 * PEZZO_QUOTA)} % della superficie necessaria per la potenza di riferimento, almeno "
                f"{PEZZO_MIN_ASSOLUTO:,.0f} m²".replace(",", "."))


def senza_private(x):
    """Copia di x senza le chiavi che cominciano con «_» (geometrie interne `_geom`, `_geom_prudente`, `_g`…), a ogni
    livello: quello che resta può andare in una risposta, in un file o nel PDF."""
    if isinstance(x, dict):
        return {k: senza_private(v) for k, v in x.items() if not str(k).startswith("_")}
    if isinstance(x, (list, tuple)):
        return [senza_private(v) for v in x]
    return x


def effetto_letto(e: dict, strato: dict | None, lettura: str = "norma") -> str:
    """Effetto di un esito nella lettura scelta: «norma» = `effetto`; «prudente» = `effetto_prudente` dell'esito o del
    registro (criterio dell'analista: es. paesaggio «condiziona» per legge, «esclude» per prudenza), con ripiego su
    `effetto`. Se l'esito ha `letture` (moduli dell'agente A: {"norma": {"effetto", …}, "prudente": {…}}) vale quella."""
    let = (e.get("letture") or {}).get(lettura) if isinstance(e.get("letture"), dict) else None
    if isinstance(let, dict) and let.get("effetto"):
        return let["effetto"]
    if lettura == "prudente":
        return e.get("effetto_prudente") or (strato or {}).get("effetto_prudente") or e.get("effetto") or ""
    return e.get("effetto") or ""


def esiti_letti(esiti: list[dict], per_id: dict, lettura: str) -> list[dict]:
    """Esiti con l'`effetto` della lettura scelta (quello di legge resta in `effetto_norma`) e, se l'esito ha `letture` con
    la quota esclusa di quella lettura (es. pendenza oltre il 15 % nella «prudente»), quella quota."""
    out = []
    for e in esiti:
        x = {**e, "effetto_norma": e.get("effetto"), "effetto": effetto_letto(e, per_id.get(e.get("strato")), lettura)}
        let = (e.get("letture") or {}).get(lettura) if isinstance(e.get("letture"), dict) else None
        if x["effetto"] == "esclude" and isinstance(let, dict) and let.get("quota_esclusa") not in (None, ""):
            x["quota"] = float(let["quota_esclusa"])
        out.append(x)
    return out


def _poligoni(g) -> list:
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for x in getattr(g, "geoms", []) for p in _poligoni(x)]


def _unione(gs: list):
    gs = [g for g in gs if g is not None and not g.is_empty]
    return shapely.union_all(gs) if gs else None


def _toccate(esiti: list[dict], per_id: dict, lettura: str, effetti: tuple) -> list[dict]:
    """Parti del terreno toccate dagli strati con un dato effetto nella lettura: geometria in EPSG:3035 se c'è, altrimenti
    solo la superficie (stima)."""
    out = []
    for e in esiti:
        if e.get("esito") not in ("interferenza", "fascia"):
            continue
        s = per_id.get(e.get("strato"))
        if effetto_letto(e, s, lettura) not in effetti:
            continue
        g, area = _parte(e, lettura, "esclude" in effetti)
        if g is None and area <= 0 and e.get("_geom_prudente") is not None:
            continue                       # coperto solo nell'altra lettura (es. pendenza tra il 15 e il 20 %)
        out.append({"strato": e.get("strato"), "nome": e.get("nome") or e.get("strato"),
                    "geom": in_metri(g) if g is not None and not g.is_empty else None, "area_m2": area,
                    "mostrabile": _mostrabile(e, s), "fascia": e.get("esito") == "fascia"})
    return out


def _parte(e: dict, lettura: str, esclusione: bool) -> tuple:
    """(geometria EPSG:4326 o None, m²) della parte del terreno coperta nella lettura: «prudente» usa `_geom_prudente` e la
    superficie di `letture.prudente.esclusa_m2` quando ci sono (modulo della pendenza dell'agente B), altrimenti `_geom` e
    `area_m2` dell'esito."""
    g, area = e.get("_geom"), float(e.get("area_m2") or 0)
    if lettura == "prudente" and e.get("_geom_prudente") is not None:
        g = e["_geom_prudente"]
        area = area_m2(g) if not g.is_empty else 0.0
    let = (e.get("letture") or {}).get(lettura) if isinstance(e.get("letture"), dict) else None
    if esclusione and isinstance(let, dict) and let.get("esclusa_m2") not in (None, "") and (g is None or g.is_empty):
        area = float(let["esclusa_m2"] or 0)
    if g is not None and g.is_empty:
        g = None
    return g, area


def _mostrabile(e: dict, s: dict | None) -> bool:
    """Mostrabile solo se lo dicono il registro e l'esito (un archivio da un ripiego chiuso lo spegne nell'esito)."""
    return bool(s and s.get("mostrabile")) and e.get("mostrabile", True) is not False


def _agricola(esiti: list[dict], per_id: dict, agricolo: dict, sup: float) -> list[dict]:
    """Esclusione della zona agricola nello scenario «FV a terra» quando le regole (agente C) dicono «vietato»."""
    if (agricolo or {}).get("fv_a_terra") != "vietato":
        return []
    ids = set(agricolo.get("strati") or [])
    out = []
    for e in esiti:
        if e.get("strato") in ids and e.get("esito") in ("interferenza", "fascia"):
            g = e.get("_geom")
            s = per_id.get(e.get("strato"))
            out.append({"strato": e["strato"], "nome": "zona agricola: FV con moduli a terra non ammesso (art. 11-bis c. 2)",
                        "geom": in_metri(g) if g is not None and not g.is_empty else None,
                        "area_m2": float(e.get("area_m2") or 0), "mostrabile": _mostrabile(e, s), "fascia": False})
    if not out:
        q = agricolo.get("quota")
        out.append({"strato": "agricolo", "nome": "zona agricola: FV con moduli a terra non ammesso (art. 11-bis c. 2)",
                    "geom": None, "area_m2": sup * (float(q) if q is not None else 1.0), "mostrabile": True, "fascia": False})
    return out


def _scenario(t_m, base, voci: list[dict], cond: list[dict], pezzo_min_m2: float) -> dict:
    sup = float(t_m.area) or 1.0
    escl = _unione([v["geom"] for v in voci])
    stima = sum(v["area_m2"] for v in voci if v["geom"] is None)
    resto = base.difference(escl) if escl is not None else base
    pezzi = _poligoni(resto)
    tenuti = [p for p in pezzi if p.area >= pezzo_min_m2]
    scartati = [p for p in pezzi if p.area < pezzo_min_m2]
    utile_g = _unione(tenuti)
    utile = max(0.0, (float(utile_g.area) if utile_g is not None else 0.0) - stima)
    cg = _unione([v["geom"] for v in cond])
    condizionata = float(utile_g.intersection(cg).area) if utile_g is not None and cg is not None else 0.0
    condizionata += sum(min(v["area_m2"], utile) for v in cond if v["geom"] is None)
    riservata = any(not v["mostrabile"] for v in voci)
    esclusa_t = t_m.intersection(escl) if escl is not None else None
    return {"_utile": utile_g, "_escl": escl, "_stima": stima, "pezzo_min_m2": round(pezzo_min_m2, 0),
            # V2 (30/11 ore 21:16): retino unico cumulativo delle parti escluse, senza distinguere gli strati
            "esclusa_geometria": (mapping(in_gradi(esclusa_t)) if esclusa_t is not None and not esclusa_t.is_empty else None),
            "utile_m2": round(utile, 1), "quota_utile": round(utile / sup, 4),
            "vincoli_m2": round(min(sup, (float(t_m.intersection(escl).area) if escl is not None else 0.0) + stima), 1),
            "margine_m2": round(float(t_m.area - base.area), 1),
            "scartata_m2": round(sum(p.area for p in scartati), 1), "pezzi": len(tenuti), "pezzi_scartati": len(scartati),
            "condizionata_m2": round(min(condizionata, utile), 1), "stima": bool(stima),
            "motivi": list(dict.fromkeys(v["nome"] for v in voci)),
            "geometria": (mapping(in_gradi(utile_g)) if utile_g is not None and not riservata and not stima else None),
            "geometria_riservata": riservata}


def aree_utili(terreno, esiti: list[dict], per_id: dict, agricolo: dict | None = None, margine_m: float = MARGINE_M,
               pezzo_min_m2: float | dict | None = PEZZO_MIN_M2, particelle: list[dict] | None = None,
               ha_mwp: dict | None = None) -> tuple[dict, list[dict]]:
    """Area utile nelle due letture («norma», «prudente») e nei due scenari («terra», «agrivoltaico»), e tabella per
    particella. Area utile = terreno − margine dai confini − parti escluse (con le fasce; nello scenario a terra anche la
    zona agricola se il FV a terra vi è vietato) − pezzi più piccoli del pezzo minimo. Una geometria si restituisce solo se
    tutti gli strati che la tagliano sono «mostrabili» e non ci sono stime (altrimenti `geometria` è None e
    `geometria_riservata` lo dice); la parte esclusa c'è sempre come **unico** poligono cumulativo (`esclusa_geometria`,
    retino della mappa e del PDF: non si risale ai singoli strati). `pezzo_min_m2`: numero, o {scenario: numero}."""
    pezzi = pezzo_min_m2 if isinstance(pezzo_min_m2, dict) else {sc: float(pezzo_min_m2 or 0) for sc in SCENARI}
    ha = {**HA_MWP, **(ha_mwp or {})}
    t_m = in_metri(terreno)
    sup = float(t_m.area) or 1.0
    base = t_m.buffer(-margine_m) if margine_m > 0 else t_m
    agr = _agricola(esiti, per_id, agricolo or {}, sup)
    aree, interne = {}, {}
    for l in LETTURE:
        escl = _toccate(esiti, per_id, l, ("esclude",))
        cond = _toccate(esiti, per_id, l, ("condiziona", "segnala"))
        aree[l], interne[l] = {}, {"escl": escl, "cond": cond}
        for sc in SCENARI:
            r = _scenario(t_m, base, escl + (agr if sc == "terra" else []), cond, float(pezzi.get(sc) or 0))
            r["potenza_kwp"] = round(r["utile_m2"] / 10000 / ha[sc] * 1000, 1)
            r["ha_mwp"] = ha[sc]
            interne[l][sc] = r
            aree[l][sc] = {k: v for k, v in r.items() if not k.startswith("_")}
    righe = []
    for p in particelle or [{"riferimento": "terreno", "geometria": terreno}]:
        p_m = in_metri(p["geometria"]).intersection(t_m)
        a = float(p_m.area)
        quota = a / sup
        riga = {"riferimento": p.get("riferimento", ""), "comune": p.get("comune", ""), "foglio": p.get("foglio", ""),
                "particella": p.get("particella", ""), "sezione": p.get("sezione", ""), "superficie_m2": round(a, 1), "letture": {}}
        for l in LETTURE:
            x = interne[l]
            escl_g = _unione([v["geom"] for v in x["escl"]])
            stima_e = sum(v["area_m2"] for v in x["escl"] if v["geom"] is None) * quota
            motivi = [v["nome"] for v in x["escl"] if (v["geom"] is not None and v["geom"].intersects(p_m)) or
                      (v["geom"] is None and v["area_m2"] > 0)]
            cond_g = _unione([v["geom"] for v in x["cond"]])
            cmotivi = [v["nome"] for v in x["cond"] if (v["geom"] is not None and v["geom"].intersects(p_m)) or v["geom"] is None]
            r = {"esclusa_m2": round(min(a, (float(p_m.intersection(escl_g).area) if escl_g is not None else 0.0) + stima_e), 1),
                 "motivi": list(dict.fromkeys(motivi)),
                 "condizionata_m2": round(float(p_m.intersection(cond_g).area) if cond_g is not None else 0.0, 1),
                 "motivi_condizione": list(dict.fromkeys(cmotivi)), "stima": bool(stima_e)}
            for sc in SCENARI:
                u = x[sc]["_utile"]
                v = (float(p_m.intersection(u).area) if u is not None else 0.0) - x[sc]["_stima"] * quota
                r[f"utile_{sc}_m2"] = round(max(0.0, v), 1)
            riga["letture"][l] = r
        righe.append(riga)
    return aree, righe


def superficie_utilizzabile(terreno, esiti: list[dict], margine_m: float = MARGINE_M,
                            pezzo_min_m2: float = 0.0) -> tuple[float, object, str]:
    """(m² utilizzabili, geometria EPSG:4326 o None, nota) nella lettura «norma», scenario agrivoltaico (nessuna esclusione
    agricola): forma semplice per chi la usava prima."""
    per_id = {e.get("strato"): {"mostrabile": True} for e in esiti}
    aree, _ = aree_utili(terreno, esiti, per_id, None, margine_m, pezzo_min_m2)
    r = aree["norma"]["agrivoltaico"]
    g = r["geometria"]
    nota = ("per alcuni vincoli la parte esclusa è tolta come superficie (stima: le parti potrebbero sovrapporsi)"
            if r["stima"] else "parti escluse tolte con la loro geometria")
    from shapely.geometry import shape
    return r["utile_m2"], (shape(g) if g else None), nota


# ---------------------------------------------------------------------------------------------- giudizio
def paesaggio_verificato(esiti: list[dict]) -> bool:
    """Vero solo se ci sono strati del paesaggio o dei beni culturali e nessuno è «non_disponibile»."""
    gp = [e for e in esiti if e.get("gruppo") in GRUPPI_PAESAGGIO]
    return bool(gp) and not any(e.get("esito") == "non_disponibile" for e in gp)


def giudizio(superficie_m2: float, utilizzabile_m2: float, potenza_kwp: float, installabile_kwp: float,
             esiti: list[dict], idoneita: dict, cer: bool, agrivoltaico: bool = False) -> tuple[str, list[str]]:
    """Giudizio sintetico e motivi, dal più grave. Gli `esiti` hanno già l'effetto della lettura scelta. Al più «da
    verificare» se il paesaggio e i beni culturali non sono verificati (strati assenti o non disponibili). Il testo sulle
    aree idonee viene da `idonee.classifica` (motivi, avvertenze, agricolo): con la CER (`in_evidenza`) i motivi entrano
    sempre, una classe «ordinaria» non è una condizione (per la CER l'area idonea non serve per la deroga agricola)."""
    gravi, critici, condizioni, info = [], [], [], []
    esclusa = 1 - utilizzabile_m2 / superficie_m2 if superficie_m2 else 1
    for e in esiti:
        eff, es, nome = e.get("effetto"), e.get("esito"), e.get("nome") or e.get("strato")
        q = float(e.get("quota") or 0)
        if es in ("interferenza", "fascia") and eff == "esclude":
            if q >= 0.999:
                gravi.append(f"tutto il terreno ricade in «{nome}»" + (" (con la fascia di rispetto)" if es == "fascia" else ""))
            elif q > 0.5:
                critici.append(f"«{nome}» copre il {round(100 * q)} % del terreno")
            else:
                condizioni.append(f"«{nome}» copre il {max(1, round(100 * q))} % del terreno (parte esclusa)")
        elif es in ("interferenza", "fascia") and eff == "condiziona":
            condizioni.append(f"«{nome}»: servono autorizzazioni o condizioni particolari")
        elif es in ("interferenza", "fascia") and eff == "segnala":
            condizioni.append(f"«{nome}»: da verificare")
        elif es == "vicino" and eff in ("esclude", "condiziona"):
            d = e.get("distanza_m")
            condizioni.append(f"«{nome}» a {_m(d)} dal terreno" if d is not None else f"«{nome}» vicino al terreno")
    mancano = [e.get("nome") or e.get("strato") for e in esiti if e.get("esito") == "non_disponibile"]
    if utilizzabile_m2 <= 1:
        gravi.append("nessuna superficie utilizzabile dopo vincoli, margini e pezzi troppo piccoli")
    elif esclusa > 0.5 and not critici:
        critici.append(f"resta utilizzabile solo il {round(100 * (1 - esclusa))} % del terreno")
    if potenza_kwp > 0 and installabile_kwp < potenza_kwp:
        (gravi if installabile_kwp < 0.1 * potenza_kwp else critici).append(
            f"la superficie utilizzabile basta per {_kw(installabile_kwp)}, meno della potenza di riferimento ({_kw(potenza_kwp)})")
    i = idoneita or {}
    cl = i.get("classe")
    evid = bool(i.get("in_evidenza", cer))
    motivi_i = [str(m) for m in (i.get("motivi") or [])]
    if cl == "non_idonea":
        critici.append("area non idonea secondo le regole delle aree idonee" + (" (CER)" if cer else "")
                       + (f": {motivi_i[0]}" if motivi_i else ""))
    elif cl == "da_verificare" and evid:
        condizioni += [f"aree idonee: {m}" for m in motivi_i] or ["aree idonee: idoneità da verificare"]
    elif cl == "idonea_da_confermare":                  # V4 (30/11 ore 21:31): mai via libera, sempre una condizione
        condizioni += ([f"area idonea da confermare: {m}" for m in motivi_i] if evid else []) or \
            ["area idonea da confermare: fonte non ufficiale o dipendente dal piano comunale, effetti da verificare"]
    elif evid and cl in ("ordinaria", "idonea"):
        info += [f"aree idonee: {m}" for m in motivi_i]
    if evid:
        info += [f"aree idonee: {a}" for a in (i.get("avvertenze") or [])]
    agr = i.get("agricolo") or {}
    if not agrivoltaico and agr.get("fv_a_terra") == "vietato":
        critici.append(agr.get("nota") or "zona agricola: FV con moduli a terra non ammesso (art. 11-bis c. 2)")
    elif not agrivoltaico and agr.get("fv_a_terra") == "ammesso_eccezione_da_confermare":
        condizioni.append(agr.get("nota") or "zona agricola: FV a terra ammesso solo se l'eccezione è confermata")
    elif not agrivoltaico and agr.get("fv_a_terra") == "da_verificare":
        condizioni.append(agr.get("nota") or "zona agricola o eccezioni non accertate")
    if mancano:
        condizioni.append(f"dati non ancora disponibili sul server per {len(mancano)} strati: controllo incompleto")
    if gravi:
        return "non fattibile", gravi + critici + condizioni + info
    if critici:
        return "critico", critici + condizioni + info
    if not paesaggio_verificato(esiti):
        return "da verificare", [MOTIVO_PAESAGGIO] + condizioni + info
    if condizioni:
        return "fattibile con condizioni", condizioni + info
    return "fattibile", ["nessun vincolo rilevato negli strati disponibili; restano le verifiche presso gli enti"] + info


def _kw(x: float) -> str:
    return f"{_num(x / 1000, 2)} MWp" if x >= 1000 else f"{_num(x, 0)} kWp"


def _m(x) -> str:
    return f"{_num(x / 1000, 1)} km" if x and x >= 1000 else f"{_num(x or 0, 0)} m"


def _num(x: float, d: int) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", "\u0001").replace(".", ",").replace("\u0001", ".")


def _fonti(esiti: list[dict], strati: list[dict], *altri: dict) -> list[dict]:
    per_id = {s["id"]: s for s in strati}
    out, visti = [CATASTO], {CATASTO["testo"]}
    for e in esiti:
        s = per_id.get(e.get("strato"), {})
        testo = s.get("attribuzione") or f"{e.get('nome') or e.get('strato')}: {e.get('fonte', '')}"
        lic = e.get("licenza") or s.get("licenza", "")
        if lic and lic not in testo:
            testo += f" ({lic})"
        if testo not in visti:
            visti.add(testo)
            out.append({"testo": testo, "url": s.get("url", ""), "licenza": lic, "strato": e.get("strato")})
    for d in altri:
        for f in (d or {}).get("fonti") or []:
            f = {"testo": f} if isinstance(f, str) else dict(f)
            if not f.get("testo") and f.get("attribuzione"):
                f["testo"] = f["attribuzione"]
            if f.get("testo") and f["testo"] not in visti:
                visti.add(f["testo"])
                out.append(f)
    return out


def _regione(comune_istat: str, regione: str) -> str:
    """Regione dal nome o, se manca, dal codice ISTAT del comune (con la tabella delle aree idonee dell'agente C)."""
    if regione or not comune_istat:
        return regione or ""
    m = modulo("idonee")
    f = getattr(m, "regione", None) if m else None
    try:
        return (f({"comune_istat": comune_istat}) or "") if callable(f) else ""
    except Exception:   # noqa: BLE001
        return ""


def analizza(terreno, potenza_kwp: float, cer: bool = False, agrivoltaico: bool = False, dati: Path | None = None, *,
             strati: list[dict] | None = None, raggio_cumulo_km: float | None = None, fasce_km=None,
             lettura: str = LETTURA_PREDEFINITA, margine_m: float = MARGINE_M, pezzo_min_m2: float | None = None,
             ha_mwp: float | dict | None = None, comune_istat: str = "", regione: str = "", rete=None,
             particelle: list[dict] | None = None, soglia_pendenza_pct: float | None = None,
             pendenza_norma_pct: float | None = None, pendenza_prudente_pct: float | None = None,
             sin_idonei: bool = SIN_IDONEI, cabine: list[dict] | None = None) -> dict:
    """Analisi completa (risposta di POST /api/fv-vincoli/analisi, § 5). `terreno`: shapely (Multi)Polygon EPSG:4326;
    `fasce_km`: distanze del cumulo scelte dall'utente (predefinite 1, 3, 5, 10, 20; al più 50 km); `lettura`: «norma» o
    «prudente» (le aree e i giudizi si calcolano in tutte e due, i campi principali sono quelli della lettura scelta);
    `particelle`: [{riferimento, geometria (EPSG:4326), comune, sezione, foglio, particella}] per la tabella per particella;
    `rete`: funzione facoltativa (terreno, ctx) -> dict (la cabina primaria più vicina: la dà il server)."""
    terreno = ripara(terreno)
    if terreno is None or terreno.is_empty or terreno.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError("il terreno deve essere un poligono")
    if lettura not in LETTURE:
        raise ValueError(f"lettura «{lettura}» non ammessa ({', '.join(LETTURE)})")
    potenza_kwp = max(0.0, float(potenza_kwp or 0))
    cer = bool(cer) and potenza_kwp < LIMITE_CER_KWP
    if fasce_km is None and raggio_cumulo_km:
        r = max(0.1, min(50.0, float(raggio_cumulo_km)))
        fasce_km = [f for f in FASCE_KM if f < r] + [r]
    fasce = fasce_valide(fasce_km)
    margine_m = max(0.0, float(margine_m if margine_m is not None else MARGINE_M))
    if isinstance(ha_mwp, (int, float)) and ha_mwp:
        ha_mwp = {"agrivoltaico" if agrivoltaico else "terra": float(ha_mwp)}
    ha_d = ha_mwp if isinstance(ha_mwp, dict) else None
    pezzo_auto = pezzo_min_m2 is None
    pezzi = ({sc: pezzo_minimo(potenza_kwp, sc, ha_d) for sc in SCENARI} if pezzo_auto
             else {sc: max(0.0, float(pezzo_min_m2)) for sc in SCENARI})
    strati = registro() if strati is None else strati
    per_id = {s["id"]: s for s in strati}
    regione = _regione(comune_istat or "", regione or "")
    sup = area_m2(terreno)
    c = terreno.centroid
    ctx = {"dati": Path(dati) if dati else None, "potenza_kwp": potenza_kwp, "cer": cer, "agrivoltaico": bool(agrivoltaico),
           "comune_istat": comune_istat or "", "regione": regione, "centroide": (c.x, c.y), "superficie_m2": sup,
           "fasce_km": fasce, "raggio_cumulo_km": max(fasce), "lettura": lettura}
    # pendenza (strato pendenza_area_utile dell'agente B): le soglie delle due letture vanno in ctx con le loro chiavi;
    # `soglia_pendenza_pct` (che B applica a tutte e due le geometrie) solo se l'utente ha cambiato la soglia della lettura
    # scelta (o la passa nella forma vecchia), così con i valori predefiniti ogni lettura tiene la sua (20 % e 15 %)
    pend = {"norma": float(pendenza_norma_pct) if pendenza_norma_pct else PENDENZA_PCT["norma"],
            "prudente": float(pendenza_prudente_pct) if pendenza_prudente_pct else PENDENZA_PCT["prudente"]}
    ctx["soglia_pendenza_norma_pct"], ctx["soglia_pendenza_prudente_pct"] = pend["norma"], pend["prudente"]
    if soglia_pendenza_pct is not None:
        ctx["soglia_pendenza_pct"] = float(soglia_pendenza_pct)
    elif pend[lettura] != PENDENZA_PCT[lettura]:
        ctx["soglia_pendenza_pct"] = pend[lettura]
    ctx["sin_idonei"] = bool(sin_idonei)                   # per idonee.classifica (agente C)
    if cabine:                                             # per cumulo.cumulo (agente D): cabina primaria più vicina
        ctx["cabine"] = cabine

    esiti = esiti_strati(terreno, ctx, strati)
    pulite = [{k: v for k, v in e.items() if not str(k).startswith("_")} for e in esiti]   # chiavi private: mai fuori
    idoneita, motivo = _chiama("idonee", "classifica", pulite, ctx)
    if not isinstance(idoneita, dict):
        idoneita = {"regime": "cer" if cer else "ordinario", "classe": "da_verificare", "criteri": [], "procedura": "",
                    "nota": motivo or NOTA_MODULO, "disponibile": False, "in_evidenza": cer, "motivi": [], "avvertenze": []}
    if not sin_idonei:
        idoneita.setdefault("avvertenze", [])
        idoneita["avvertenze"] = list(idoneita["avvertenze"]) + [
            "scelta dell'utente: i siti di interesse nazionale (SIN) non sono considerati aree idonee"]
    aree, tabella = aree_utili(terreno, esiti, per_id, idoneita.get("agricolo"), margine_m, pezzi, particelle, ha_d)
    try:
        cumulo = cumulo_fasce(terreno, ctx, fasce, strati)
    except Exception as e:   # noqa: BLE001
        log.exception("fv_vincoli: cumulo non calcolato")
        cumulo = {"disponibile": False, "fasce_km": fasce, "fasce": [], "archivi": [],
                  "nota": f"cumulo non calcolato ({e.__class__.__name__})"}
    sole, _ = _chiama("sole", "producibilita", terreno, ctx)
    if not isinstance(sole, dict):
        sole = producibilita_indicativa(c.y)
    tipo = "agrivoltaico" if agrivoltaico else "terra"
    scelta = aree[lettura][tipo]
    ha = scelta["ha_mwp"]
    installabile = scelta["potenza_kwp"]
    utile = scelta["utile_m2"]
    necessaria = potenza_kwp / 1000 * ha * 10000
    if sole.get("kwh_kwp"):
        sole = {**sole, "energia_mwh_riferimento": round(potenza_kwp * sole["kwh_kwp"] / 1000, 1),
                "energia_mwh_installabile": round(installabile * sole["kwh_kwp"] / 1000, 1)}
    r_rete = {}
    if callable(rete):
        try:
            r_rete = rete(terreno, ctx) or {}
        except Exception as e:   # noqa: BLE001
            log.exception("fv_vincoli: rete non letta")
            r_rete = {"disponibile": False, "nota": f"rete elettrica non letta ({e.__class__.__name__})"}
    giudizi = {}
    for l in LETTURE:
        a = aree[l][tipo]
        g, m = giudizio(sup, a["utile_m2"], potenza_kwp, a["potenza_kwp"], esiti_letti(esiti, per_id, l), idoneita, cer,
                        bool(agrivoltaico))
        giudizi[l] = {"giudizio": g, "motivi": m}
    fonti = _fonti(esiti, strati, idoneita, cumulo, sole, r_rete)
    nota_sup = ("per alcuni vincoli la parte esclusa è tolta come superficie (stima: le parti potrebbero sovrapporsi)"
                if scelta["stima"] else "parti escluse tolte con la loro geometria")
    if scelta["geometria_riservata"]:
        nota_sup += "; " + NOTA_RISERVATA
    return senza_private({
        "terreno": mapping(terreno), "superficie_m2": round(sup, 1), "utilizzabile_m2": utile,
        "utilizzabile": scelta["geometria"], "esclusa": scelta["esclusa_geometria"], "margine_m": margine_m,
        "pezzo_min_m2": pezzi[tipo], "pezzo_min_automatico": pezzo_auto,
        "pezzo_min_regola": REGOLA_PEZZO,
        "parametri": {"margine_m": margine_m, "pezzo_min_m2": pezzi[tipo], "pezzo_min_automatico": pezzo_auto,
                      "pendenza_norma_pct": pend["norma"], "pendenza_prudente_pct": pend["prudente"],
                      "pendenza_pct_usata": ctx.get("soglia_pendenza_pct", pend[lettura]), "sin_idonei": bool(sin_idonei),
                      "fasce_km": fasce, "lettura": lettura},
        "sin_idonei": bool(sin_idonei),
        "nota_superficie": nota_sup,
        "potenza_kwp": potenza_kwp, "cer": cer, "agrivoltaico": bool(agrivoltaico), "tipo": tipo, "ha_mwp": ha,
        "potenza_installabile_kwp": installabile, "superficie_necessaria_m2": round(necessaria, 1),
        "basta": installabile >= potenza_kwp if potenza_kwp else True,
        "lettura": lettura, "letture": list(LETTURE), "scenari": list(SCENARI), "aree": aree, "particelle_tabella": tabella,
        "giudizio": giudizi[lettura]["giudizio"], "motivi": giudizi[lettura]["motivi"], "giudizi": giudizi,
        "paesaggio_verificato": paesaggio_verificato(esiti),
        "strati_sostituiti": ctx.get("strati_sostituiti") or [],   # tappa 3a: nazionali sostituiti dai regionali
        "esiti": [{**e, "effetto_prudente": effetto_letto(e, per_id.get(e.get("strato")), "prudente")} for e in pulite],
        "idoneita": idoneita, "cumulo": cumulo, "rete": r_rete, "sole": sole, "fonti": fonti,
        "domande": [{**d, "gruppi": list(d["gruppi"])} for d in DOMANDE], "verifiche_non_fatte": [dict(v) for v in VERIFICHE_NON_FATTE],
        "centroide": [round(c.x, 6), round(c.y, 6)], "comune_istat": comune_istat or "", "regione": regione,
        "versione": VERSIONE,
    })


def riassunto_gruppi(esiti: list[dict], lettura: str = "norma") -> list[dict]:
    """Per gruppo: semaforo («rosso», «giallo», «verde», «grigio»), conteggi e domanda del webinar, per pagina e relazione.
    Con lettura «prudente» conta `effetto_prudente` dell'esito (se c'è)."""
    dom = {g: d["id"] for d in DOMANDE for g in d["gruppi"]}
    out = []
    for g, nome in NOMI_GRUPPI.items():
        es = [e for e in esiti if e.get("gruppo") == g]
        if not es:
            continue
        eff = (lambda e: effetto_letto(e, None, lettura))
        rosso = any(e["esito"] in ("interferenza", "fascia") and eff(e) == "esclude" for e in es)
        giallo = any(e["esito"] in ("interferenza", "fascia") and eff(e) in ("condiziona", "segnala")
                     or e["esito"] == "vicino" and eff(e) in ("esclude", "condiziona") for e in es)
        grigio = all(e["esito"] == "non_disponibile" for e in es)
        sem = "grigio" if grigio else "rosso" if rosso else "giallo" if giallo else "verde"
        out.append({"gruppo": g, "nome": nome, "semaforo": sem, "n": len(es), "domanda": dom.get(g, "vincoli"),
                    "non_disponibili": sum(e["esito"] == "non_disponibile" for e in es)})
    return out
