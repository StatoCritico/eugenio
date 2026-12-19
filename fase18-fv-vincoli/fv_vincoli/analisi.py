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

from . import GRAVITA, NOMI_GRUPPI, VERSIONE, avvisi, legge, modulo, moduli, registro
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
# fascia di rispetto delle strade senza classifica del Codice della strada (DBTR dell'Emilia-Romagna): 20 m come le strade
# di tipo F, modificabile dall'utente come margine e pendenza (decisione di Paolo, 02/12/2026, D13)
FASCIA_STRADE_SENZA_CLASSIFICA_M = 20.0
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
     "testo": "impianti FV già realizzati per fascia, altri impianti da fonti rinnovabili (eolico, idroelettrico, "
             "bioenergia, geotermia), concorrenza sulla rete (progetti in iter), cabina primaria più vicina, producibilità"},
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

# ------------------------------------------------------------------ tappa 5 (01/12/2026): strumenti dell'analista
# «Personalizza»: l'utente cambia l'effetto di un GRUPPO o di uno STRATO rispetto alla lettura scelta (`effetti_utente`,
# {id: effetto}; lo strato prevale sul suo gruppo). Si applica DOPO la lettura, a tutte e due le letture, e non tocca la
# classificazione delle aree idonee (che segue le regole di legge, non il criterio dell'analista).
EFFETTI_UTENTE = ("esclude", "condiziona", "segnala")
SIGLE_EFFETTI = {"e": "esclude", "c": "condiziona", "s": "segnala"}   # forma compatta del collegamento della pagina
# Effetti di legge e decisioni (decisione di Paolo, 02/12/2026, D17): ogni strato del registro dice se l'effetto della
# lettura «norma» è imposto dalla legge (`origine_effetto = "legge"`) o è una decisione di Paolo/EuGEnio («decisione»:
# letture prudenti, Natura 2000 e parchi V5, soglie, criteri tecnici), con l'eventuale minimo di legge (`effetto_legge`,
# `norma_effetto`; vedi fv_vincoli.legge). Le decisioni si possono cambiare fino al minimo di legge, non sotto: una scelta
# che scenderebbe sotto la legge si applica solo fino all'effetto di legge (o si ignora del tutto) con un avviso. Al posto
# della vecchia regola «al più critico» (tolta: non serve più, D17). Un esito può portare il suo minimo di legge
# (`effetto_legge`, `norma_legge` e la chiave privata `_geom_legge`, parte esclusa per legge) quando dipende dagli elementi
# trovati (es. UCP del PPTR: doline e reticolo RER per decisione, gli altri contesti per legge).
NOTA_LEGGE = "«{nome}» {effetto} per legge ({norma})"
AVVISO_IGNORATA = "scelta ignorata: " + NOTA_LEGGE + ", effetto non modificabile"
AVVISO_FINO_LEGGE = "scelta applicata solo fino all'effetto di legge: " + NOTA_LEGGE
# alias di id del registro per i collegamenti salvati (D19: il vecchio strato unico degli UCP del PPTR ora sono tre; DB:
# il PS267 dell'Emilia-Romagna ora è diviso per zona)
ALIAS_STRATI = {"pug_pptr_ucp": ("pug_pptr_ucp_esclude", "pug_pptr_ucp_condiziona", "pug_pptr_ucp_segnala"),
                "er_ps267": ("er_ps267_z1", "er_ps267_z2")}
# Nota del registro (`nota_scelta`) quando l'analista abbassa l'effetto di uno strato rispetto alla lettura (decisione di
# Paolo, 02/12/2026, DA–DE: aree PAI, PS267 zona 2, fasce stradali, parchi): nella riga delle scelte e nella nota
# dell'esito, così la relazione e la pagina la mostrano.
# Area utile scaricabile (V3, Paolo 30/11; licenza CC BY 4.0 per decisione di Paolo): solo se tutti gli strati che la
# tagliano sono «mostrabili» e senza stime. CC BY-SA 4.0 quando lo è la relazione, cioè se uno strato CC BY-SA trova
# qualcosa (decisione di Paolo, 02/12/2026, D16: GeoJSON allineato alla relazione).
LICENZA_AREA_UTILE = "CC BY 4.0"
CONFRONTO_MAX = 5                # analisi messe a confronto nella pagina e nell'appendice del PDF (questa compresa)


def producibilita_indicativa(lat: float) -> dict:
    """Producibilità specifica indicativa (kWh/kWp all'anno) di un impianto a terra fisso ben orientato, per latitudine:
    da ~1.150 a 46° N a ~1.650 a 37° N (ordine di grandezza dei valori PVGIS in Italia). Solo per il primo controllo."""
    kwh = 1150 + (46.0 - max(36.0, min(47.5, lat))) * 55
    return {"kwh_kwp": round(kwh), "metodo": "stima indicativa per latitudine (lo storico meteo del comune e PVGIS non "
                                             "erano disponibili): da verificare con la pagina Producibilità",
            "fonte": "elaborazione EuGEnio", "nota": "Stima indicativa, non sostituisce un calcolo di producibilità."}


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
    # strati regionali (tappa 3): fuori regione si tolgono, dentro prevalgono su quelli in `sostituisce`
    reg = modulo("regioni")
    if reg is not None and callable(getattr(reg, "applica", None)):
        try:
            esiti = reg.applica(esiti, strati, ctx)
        except Exception:   # noqa: BLE001
            log.exception("fv_vincoli: sostituzioni regionali non applicate")
    ordine = {g: i for i, g in enumerate(NOMI_GRUPPI)}
    esiti.sort(key=lambda e: (ordine.get(e.get("gruppo"), 99), e.get("strato", "")))
    return esiti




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


# ---------------------------------------------------------------------------------------------- scelte dell'analista
def personalizzabile(e: dict, strato: dict | None = None) -> bool:
    """Vero se l'effetto dello strato si può cambiare: «esclude», «condiziona» o «segnala» in almeno una lettura (non le
    aree idonee e gli strati informativi, che non tolgono e non condizionano superficie)."""
    return any(effetto_letto(e, strato, l) in EFFETTI_UTENTE for l in LETTURE)


def esito_registro(strato: dict) -> dict:
    """Esito «vuoto» con gli effetti del registro (per chiedere a `personalizzabile` e `bloccato` dello strato in sé)."""
    return {"strato": strato.get("id"), "effetto": strato.get("effetto"),
            "effetto_prudente": strato.get("effetto_prudente") or strato.get("effetto")}


def effetti_validi(effetti_utente: dict | None, strati: list[dict]) -> dict:
    """{id: effetto} controllato: chiavi = id di uno strato del registro (o un suo alias, ALIAS_STRATI) o nome di un gruppo,
    effetti in EFFETTI_UTENTE (anche nella forma compatta «e», «c», «s»). ValueError se qualcosa non va (meglio dirlo che
    ignorarlo in silenzio). Gli effetti di legge non sono un errore: `applica_scelte` li rispetta e lo dice (D17)."""
    out = {}
    ids = {s["id"]: s for s in strati}
    for k, v in (effetti_utente or {}).items():
        k, v = str(k).strip(), SIGLE_EFFETTI.get(str(v).strip(), str(v).strip())
        if v not in EFFETTI_UTENTE:
            raise ValueError(f"effetto «{v}» non ammesso per «{k}» ({', '.join(EFFETTI_UTENTE)})")
        if k in ALIAS_STRATI and k not in ids:
            for x in ALIAS_STRATI[k]:
                if x in ids and x not in (effetti_utente or {}):
                    out.setdefault(x, v)
            continue
        if k in ids:
            if not personalizzabile(esito_registro(ids[k]), ids[k]):
                raise ValueError(f"l'effetto dello strato «{k}» non si può cambiare (area idonea o informativo)")
        elif k not in NOMI_GRUPPI:
            raise ValueError(f"strato o gruppo «{k}» sconosciuto")
        out[k] = v
    return out


def minimo_legge(e: dict, strato: dict | None) -> dict:
    """Minimo di legge dell'esito (D17): {"effetto" ("" se nessuno), "norma", "origine", "geom" (parte esclusa per legge,
    EPSG:4326, solo se l'effetto è «esclude»), "esclusa_m2", "quota"}. L'esito può dichiararlo lui (`effetto_legge`,
    `norma_legge`, `_geom_legge`, `esclusa_legge_m2`); altrimenti dal registro: con origine «legge» è l'effetto della
    lettura «norma» dell'esito, con la sua parte esclusa."""
    lg = legge(strato)
    eff = e.get("effetto_legge") if "effetto_legge" in e else (
        effetto_letto(e, strato, "norma") if lg["origine"] == "legge" else lg["effetto"])
    eff = eff if eff in GRAVITA else ""
    out = {"effetto": eff, "norma": e.get("norma_legge") or lg["norma"] or e.get("norma") or "",
           "origine": e.get("origine_effetto") or lg["origine"], "geom": None, "esclusa_m2": 0.0, "quota": 0.0}
    if eff == "esclude":
        let = ((e.get("letture") or {}).get("norma") or {}) if isinstance(e.get("letture"), dict) else {}
        out["geom"] = e.get("_geom_legge") if e.get("_geom_legge") is not None else e.get("_geom")
        out["esclusa_m2"] = float(e.get("esclusa_legge_m2") if e.get("esclusa_legge_m2") is not None
                                  else let.get("esclusa_m2", e.get("area_m2")) or 0)
        out["quota"] = float(e.get("quota_legge") if e.get("quota_legge") is not None
                             else let.get("quota_esclusa", e.get("quota")) or 0)
    return out


def bloccato(strato: dict) -> bool:
    """Vero se nessuna scelta può cambiare l'effetto dello strato: esclude per legge già nella lettura «norma» e in tutte e
    due le letture (lucchetto nella pagina)."""
    return legge(strato)["effetto"] == "esclude" and all(effetto_letto(esito_registro(strato), strato, l) == "esclude"
                                                         for l in LETTURE)


def _differenza(prima: str, dopo: str) -> str:
    if prima == dopo:
        return "uguale"
    if prima not in GRAVITA:
        return "cambiata"
    return "più severa" if GRAVITA.get(dopo, 0) > GRAVITA[prima] else "meno severa"


def applica_scelte(esiti: list[dict], per_id: dict, effetti_utente: dict | None, lettura: str = LETTURA_PREDEFINITA
                   ) -> tuple[list[dict], list[dict]]:
    """Esiti con gli effetti scelti dall'utente (tappa 5) e righe della tabella «Scelte dell'analista».

    L'effetto scelto vale in tutte e due le letture, ma **mai sotto il minimo di legge** (D17, `minimo_legge`): in quella
    lettura vale l'effetto di legge, con la sua parte esclusa, e la riga ha l'avviso. Risultato in `effetto` (lettura
    «norma»), `effetto_prudente` e `letture[*].effetto`; l'effetto originale resta in `effetti_originali`. Se lo strato
    passa a «esclude» per scelta, la parte esclusa è quella della lettura che già escludeva o, se nessuna, tutta la parte
    coperta; se passa a un effetto più lieve non esclude più niente. Una riga per strato toccato dalla scelta (con la chiave
    usata: strato o gruppo), la differenza rispetto alle due letture, l'effetto applicato, il minimo di legge, `bloccata`
    per lettura e `avviso`."""
    eu = effetti_utente or {}
    if not eu:
        return esiti, []
    out, righe = [], []
    for e in esiti:
        sid, s = e.get("strato"), per_id.get(e.get("strato"))
        chiave = sid if sid in eu else e.get("gruppo") if e.get("gruppo") in eu else None
        if chiave is None or not personalizzabile(e, s):
            out.append(e)
            continue
        scelto = eu[chiave]
        orig = {l: effetto_letto(e, s, l) for l in LETTURE}
        ml = minimo_legge(e, s)
        g_min = GRAVITA.get(ml["effetto"], 0)
        applicato = {l: scelto if GRAVITA[scelto] >= g_min else ml["effetto"] for l in LETTURE}
        bloccata = {l: GRAVITA[scelto] < g_min for l in LETTURE}
        x = {**e, "effetto": applicato["norma"], "effetto_prudente": applicato["prudente"], "effetti_originali": orig,
             "effetto_utente": scelto, "scelta_da": "strato" if chiave == sid else "gruppo",
             "effetto_legge": ml["effetto"], "norma_legge": ml["norma"]}
        let = e.get("letture") if isinstance(e.get("letture"), dict) else None
        nuove = {}
        for l in LETTURE:
            lo = dict((let or {}).get(l) or {})
            if applicato[l] == "esclude" and bloccata[l]:          # minimo di legge: la parte esclusa per legge
                lo["esclusa_m2"], lo["quota_esclusa"] = round(ml["esclusa_m2"], 1), round(ml["quota"], 4)
            elif applicato[l] == "esclude":
                fonte = lo if orig[l] == "esclude" else next(
                    (dict((let or {}).get(k) or {}) for k in LETTURE if orig[k] == "esclude"), {})
                lo["esclusa_m2"] = fonte.get("esclusa_m2", e.get("area_m2") or 0)
                lo["quota_esclusa"] = fonte.get("quota_esclusa", e.get("quota") or 0)
            else:
                lo["esclusa_m2"], lo["quota_esclusa"] = 0, 0
            lo["effetto"] = applicato[l]
            nuove[l] = lo
        x["letture"] = {**(let or {}), **nuove}
        g_leg = ml["geom"]
        if applicato["norma"] == "esclude" and bloccata["norma"] and g_leg is not None:
            x["_geom"] = g_leg
        if applicato["prudente"] == "esclude" and bloccata["prudente"]:
            if g_leg is not None:
                x["_geom_prudente"] = g_leg
            else:
                x.pop("_geom_prudente", None)
        nome = e.get("nome") or sid
        nota_scelta = ""
        if (s or {}).get("nota_scelta") and any(GRAVITA.get(applicato[l], 0) < GRAVITA.get(orig[l], 0) for l in LETTURE):
            nota_scelta = s["nota_scelta"]
            if nota_scelta not in (x.get("nota") or ""):
                x["nota"] = ((x.get("nota") or "").rstrip() + " " + nota_scelta).strip()
        avviso = ""
        if any(bloccata.values()):
            testo = {"effetto": EFFETTI_TESTO.get(ml["effetto"], ml["effetto"]), "nome": nome, "norma": ml["norma"] or "norma"}
            ignorata = applicato == orig and e.get("_geom_legge") is None    # niente cambia, nemmeno la parte esclusa
            avviso = (AVVISO_IGNORATA if ignorata else AVVISO_FINO_LEGGE).format(**testo)
        righe.append({"strato": sid, "nome": nome, "gruppo": e.get("gruppo"), "gruppo_nome": NOMI_GRUPPI.get(e.get("gruppo"), ""),
                      "scelta_da": x["scelta_da"], "chiave": chiave, "norma": orig["norma"], "prudente": orig["prudente"],
                      "scelto": scelto, "applicato": applicato, "bloccata": bloccata,
                      "legge": {"origine": ml["origine"], "effetto": ml["effetto"], "norma": ml["norma"]},
                      "differenza": {l: _differenza(orig[l], applicato[l]) for l in LETTURE},
                      "differenza_lettura": _differenza(orig[lettura], applicato[lettura]), "esito": e.get("esito"),
                      "quota": e.get("quota"), "avviso": avviso, "nota": avviso, "nota_scelta": nota_scelta})
        out.append(x)
    return out, righe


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
                    "mostrabile": _mostrabile(e, s), "fascia": e.get("esito") == "fascia",
                    "licenza": e.get("licenza") or (s or {}).get("licenza", ""),
                    "attribuzione": (s or {}).get("attribuzione", "")})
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
                        "area_m2": float(e.get("area_m2") or 0), "mostrabile": _mostrabile(e, s), "fascia": False,
                        "licenza": e.get("licenza") or (s or {}).get("licenza", ""), "attribuzione": (s or {}).get("attribuzione", "")})
    if not out:
        q = agricolo.get("quota")
        out.append({"strato": "agricolo", "nome": "zona agricola: FV con moduli a terra non ammesso (art. 11-bis c. 2)",
                    "geom": None, "area_m2": sup * (float(q) if q is not None else 1.0), "mostrabile": True, "fascia": False,
                    "licenza": "", "attribuzione": ""})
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
            "geometria_riservata": riservata,
            # tappa 5: chi taglia l'area utile (licenza del GeoJSON scaricabile, spiegazione del pulsante spento)
            "tagliata_da": _tagliata_da(voci),
            "motivo_non_scaricabile": _motivo_non_scaricabile(utile_g, riservata, stima)}


def _tagliata_da(voci: list[dict]) -> list[dict]:
    out = {}
    for v in voci:
        if v.get("geom") is not None or v.get("area_m2", 0) > 0:
            out.setdefault(v["strato"], {"strato": v["strato"], "nome": v["nome"], "licenza": v.get("licenza", ""),
                                         "attribuzione": v.get("attribuzione", ""), "mostrabile": bool(v["mostrabile"])})
    return list(out.values())


def _motivo_non_scaricabile(utile_g, riservata: bool, stima: float) -> str:
    if utile_g is None or utile_g.is_empty:
        return "non resta area utile"
    if riservata:
        return ("la tagliano strati con licenza chiusa o non dichiarata: se ne danno solo le superfici, non la geometria "
                "(decisione V3)")
    if stima:
        return "alcune parti escluse sono note solo come superficie (stima): la geometria non sarebbe esatta"
    return ""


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


def _fonti(esiti: list[dict], strati: list[dict], *altri: dict, regione: str | None = None) -> list[dict]:
    """Fonti e attribuzioni; senza le fonti regionali degli strati non disponibili fuori dalle regioni che coprono
    (es. SIT Puglia per un terreno nelle Marche, 02/12/2026; `regione` None = nessun filtro)."""
    from .allegati import fuori_copertura
    per_id = {s["id"]: s for s in strati}
    out, visti = [CATASTO], {CATASTO["testo"]}
    for e in esiti:
        s = per_id.get(e.get("strato"), {})
        if regione is not None and e.get("esito") == "non_disponibile" and fuori_copertura(s, regione):
            continue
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


def rete_rtn(terreno, dati) -> dict:
    """Linea AT/AAT e stazione RTN più vicine al terreno (`rete_rtn.vicine`) con la fonte ODbL per «Fonti e licenze»;
    mai un errore che fermi l'analisi."""
    from . import rete_rtn as RT
    try:
        r = RT.vicine(terreno, dati)
    except Exception as e:   # noqa: BLE001
        log.exception("fv_vincoli: linee AT e stazioni RTN non lette")
        r = RT._vuota(f"linee AT e stazioni RTN non lette ({e.__class__.__name__})")
    if r.get("disponibile"):
        r["fonti"] = [{"testo": f"Linee AT/AAT e stazioni della RTN (posizioni indicative): {RT.ATTRIBUZIONE}",
                       "url": RT.URL_LICENZA, "licenza": RT.LICENZA}]
    return r


def analizza(terreno, potenza_kwp: float, cer: bool = False, agrivoltaico: bool = False, dati: Path | None = None, *,
             strati: list[dict] | None = None, raggio_cumulo_km: float | None = None, fasce_km=None,
             lettura: str = LETTURA_PREDEFINITA, margine_m: float = MARGINE_M, pezzo_min_m2: float | None = None,
             ha_mwp: float | dict | None = None, comune_istat: str = "", regione: str = "", rete=None,
             particelle: list[dict] | None = None, soglia_pendenza_pct: float | None = None,
             pendenza_norma_pct: float | None = None, pendenza_prudente_pct: float | None = None,
             sin_idonei: bool = SIN_IDONEI, cabine: list[dict] | None = None, effetti_utente: dict | None = None,
             fascia_strade_senza_classifica_m: float | None = None) -> dict:
    """Analisi completa (risposta di POST /api/fv-vincoli/analisi, § 5). `terreno`: shapely (Multi)Polygon EPSG:4326;
    `fasce_km`: distanze del cumulo scelte dall'utente (predefinite 1, 3, 5, 10, 20; al più 50 km); `lettura`: «norma» o
    «prudente» (le aree e i giudizi si calcolano in tutte e due, i campi principali sono quelli della lettura scelta);
    `particelle`: [{riferimento, geometria (EPSG:4326), comune, sezione, foglio, particella}] per la tabella per particella;
    `rete`: funzione facoltativa (terreno, ctx) -> dict (la cabina primaria più vicina: la dà il server);
    `effetti_utente`: {id strato o gruppo: «esclude» | «condiziona» | «segnala»} scelti dall'utente nel riquadro
    «Personalizza» (tappa 5), applicati dopo la lettura, mai sotto il minimo di legge (vedi `applica_scelte`, D17)."""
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
    eu = effetti_validi(effetti_utente, strati)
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
    fascia_strade = (FASCIA_STRADE_SENZA_CLASSIFICA_M if fascia_strade_senza_classifica_m is None
                     else max(0.0, min(100.0, float(fascia_strade_senza_classifica_m))))
    ctx["fascia_strade_senza_classifica_m"] = fascia_strade   # D13: per regioni.er_dbtr
    if cabine:                                             # per cumulo.cumulo (agente D): cabina primaria più vicina
        ctx["cabine"] = cabine
    ctx["effetti_utente"] = dict(eu)                       # tappa 5: scelte dell'analista (applicate dopo la lettura)

    esiti = esiti_strati(terreno, ctx, strati)
    avvisi.arricchisci(esiti, regione)                     # tappa 2: cartografia ricognitiva, usi civici «da chiedere»
    pulite = [{k: v for k, v in e.items() if not str(k).startswith("_")} for e in esiti]   # chiavi private: mai fuori
    idoneita, motivo = _chiama("idonee", "classifica", pulite, ctx)
    if not isinstance(idoneita, dict):
        idoneita = {"regime": "cer" if cer else "ordinario", "classe": "da_verificare", "criteri": [], "procedura": "",
                    "nota": motivo or NOTA_MODULO, "disponibile": False, "in_evidenza": cer, "motivi": [], "avvertenze": []}
    if not sin_idonei:
        idoneita.setdefault("avvertenze", [])
        idoneita["avvertenze"] = list(idoneita["avvertenze"]) + [
            "scelta dell'utente: i siti di interesse nazionale (SIN) non sono considerati aree idonee"]
    # scelte dell'analista: dopo la lettura e dopo le aree idonee (che seguono le regole di legge)
    esiti, scelte = applica_scelte(esiti, per_id, eu, lettura)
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
    # quota, pendenza media e superficie per fasce di pendenza (10/12/2026, richiesta di Paolo): stessa lettura del DTM
    pendenza, motivo_p = _chiama("sole", "pendenza", terreno, ctx)
    if not isinstance(pendenza, dict):
        pendenza = {"disponibile": False, "nota": motivo_p or NOTA_MODULO}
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
    # linea AT/AAT e stazione RTN più vicine, a qualunque distanza (18/12/2026, decisione di Paolo, opzione B): solo
    # informazione, gli effetti degli strati non cambiano; posizioni OpenStreetMap (ODbL)
    r_rtn = rete_rtn(terreno, ctx.get("dati"))
    # «Concorrenza sulla rete» (tappa 4): progetti in iter nei comuni delle fasce, con la cabina primaria della rete
    try:
        from .concorrenza import _cabina, concorrenza as _conc
        conc = ctx.pop("_concorrenza", None)              # già calcolata da concorrenza.valuta (esiti del registro)
        if isinstance(conc, dict) and conc.get("fasce_km") == fasce:
            _cabina(conc, r_rete)
        else:
            conc = _conc(terreno, ctx, fasce, r_rete)
    except Exception as e:   # noqa: BLE001
        log.exception("fv_vincoli: concorrenza non calcolata")
        conc = {"disponibile": False, "fasce_km": fasce, "fasce": [], "nota": f"concorrenza non calcolata ({e.__class__.__name__})"}
    # altri impianti da fonti rinnovabili (Global Energy Monitor, 06/12/2026): già calcolati da gem.valuta, se c'è
    try:
        gem_r = ctx.pop("_gem", None)
        if not isinstance(gem_r, dict) or gem_r.get("fasce_km") != fasce:
            from .gem import intorno as _gem_intorno
            gem_r = _gem_intorno(terreno, ctx, fasce)
    except Exception as e:   # noqa: BLE001
        log.exception("fv_vincoli: impianti GEM non letti")
        gem_r = {"disponibile": False, "fasce_km": fasce, "fasce": [], "vicini": [],
                 "nota": f"altri impianti non letti ({e.__class__.__name__})"}
    giudizi = {}
    for l in LETTURE:
        a = aree[l][tipo]
        g, m = giudizio(sup, a["utile_m2"], potenza_kwp, a["potenza_kwp"], esiti_letti(esiti, per_id, l), idoneita, cer,
                        bool(agrivoltaico))
        giudizi[l] = {"giudizio": g, "motivi": m}
    fonti = _fonti(esiti, strati, idoneita, cumulo, conc, sole, r_rete, r_rtn, regione=ctx.get("regione") or "")
    nota_sup = ("per alcuni vincoli la parte esclusa è tolta come superficie (stima: le parti potrebbero sovrapporsi)"
                if scelta["stima"] else "parti escluse tolte con la loro geometria")
    if scelta["geometria_riservata"]:
        nota_sup += "; " + NOTA_RISERVATA
    esiti_out = [{**{k: v for k, v in e.items() if not str(k).startswith("_")},
                  "effetto_prudente": effetto_letto(e, per_id.get(e.get("strato")), "prudente"),
                  # D17: effetto di legge o decisione, con il minimo di legge (pagina: lucchetto e norma)
                  "origine_effetto": e.get("origine_effetto") or legge(per_id.get(e.get("strato")))["origine"],
                  "effetto_legge": minimo_legge(e, per_id.get(e.get("strato")))["effetto"],
                  "norma_legge": minimo_legge(e, per_id.get(e.get("strato")))["norma"]} for e in esiti]
    out = senza_private({
        "terreno": mapping(terreno), "superficie_m2": round(sup, 1), "utilizzabile_m2": utile,
        "utilizzabile": scelta["geometria"], "esclusa": scelta["esclusa_geometria"], "margine_m": margine_m,
        "pezzo_min_m2": pezzi[tipo], "pezzo_min_automatico": pezzo_auto,
        "pezzo_min_regola": REGOLA_PEZZO,
        "parametri": {"margine_m": margine_m, "pezzo_min_m2": pezzi[tipo], "pezzo_min_automatico": pezzo_auto,
                      "pendenza_norma_pct": pend["norma"], "pendenza_prudente_pct": pend["prudente"],
                      "pendenza_pct_usata": ctx.get("soglia_pendenza_pct", pend[lettura]), "sin_idonei": bool(sin_idonei),
                      "fascia_strade_senza_classifica_m": fascia_strade,
                      "fasce_km": fasce, "lettura": lettura, "effetti_utente": dict(eu)},
        "effetti_utente": dict(eu), "scelte_analista": scelte,
        "avvisi_scelte": list(dict.fromkeys(r["avviso"] for r in scelte if r.get("avviso"))),
        "note_scelte": list(dict.fromkeys(r["nota_scelta"] for r in scelte if r.get("nota_scelta"))),
        "sin_idonei": bool(sin_idonei),
        "nota_superficie": nota_sup,
        "potenza_kwp": potenza_kwp, "cer": cer, "agrivoltaico": bool(agrivoltaico), "tipo": tipo, "ha_mwp": ha,
        "potenza_installabile_kwp": installabile, "superficie_necessaria_m2": round(necessaria, 1),
        "basta": installabile >= potenza_kwp if potenza_kwp else True,
        "lettura": lettura, "letture": list(LETTURE), "scenari": list(SCENARI), "aree": aree, "particelle_tabella": tabella,
        "giudizio": giudizi[lettura]["giudizio"], "motivi": giudizi[lettura]["motivi"], "giudizi": giudizi,
        "paesaggio_verificato": paesaggio_verificato(esiti),
        "esiti": esiti_out,
        "idoneita": idoneita, "cumulo": cumulo, "concorrenza": conc, "impianti_fer": gem_r, "rete": r_rete, "rete_rtn": r_rtn, "sole": sole,
        "pendenza": pendenza, "fonti": fonti,
        "domande": [{**d, "gruppi": list(d["gruppi"])} for d in DOMANDE], "verifiche_non_fatte": [dict(v) for v in VERIFICHE_NON_FATTE],
        "centroide": [round(c.x, 6), round(c.y, 6)], "comune_istat": comune_istat or "", "regione": regione,
        "versione": VERSIONE,
        # tappa 2: nota «cartografia ricognitiva» per paesaggio e beni culturali; licenza dei risultati (CC BY-SA 4.0 se
        # si usano esiti di strati CC BY-SA: alluvioni ISPRA, IFFI; GeoJSON dell'area utile sempre CC BY 4.0)
        "note_gruppi": avvisi.note_gruppi(esiti_out, regione),
        "licenze": avvisi.licenze(esiti_out, strati, cumulo),
    })
    out["proprieta_area_utile"] = proprieta_area_utile(out)
    out["risposte"] = {l: risposte_domande(out, l) for l in LETTURE}
    # scheda riassuntiva per tema (10/12/2026, richiesta di Paolo): in cima ai risultati e in prima pagina della relazione
    out["scheda"] = {l: scheda_riassuntiva(out, l) for l in LETTURE}
    # allegati della relazione (decisione di Paolo, 02/12/2026, D9): legislazione regionale, verifiche non fatte, licenze
    out["allegati"] = calcola_allegati(out, strati)
    # «solo elaborazioni» (tappa 2): nessuna geometria fuori dal terreno né sotto chiavi non previste
    avvisi.solo_elaborazioni(out, terreno)
    return out


# ---------------------------------------------------------------------------------------------- area utile scaricabile
AVVERTENZA_FILE = ("Primo controllo indicativo, non sostituisce il certificato di destinazione urbanistica, la consultazione "
                   "degli strumenti di pianificazione e il parere degli enti.")
EFFETTI_TESTO = {"esclude": "esclude", "condiziona": "condiziona", "segnala": "da verificare", "idonea": "area idonea",
                 "informa": "informativo"}


def calcola_allegati(esito: dict, strati: list[dict] | None = None) -> dict | None:
    """I tre allegati della relazione (D9, `allegati.allegati`); None se non si possono comporre (l'analisi va avanti)."""
    try:
        from .allegati import allegati
        return allegati(esito, strati)
    except Exception:   # noqa: BLE001
        log.exception("fv_vincoli: allegati non composti")
        return None


def _rif_particella(p: dict) -> str:
    if p.get("foglio"):
        sez = f" sez. {p['sezione']}" if p.get("sezione") else ""
        return f"{p.get('comune') or ''}{sez} fg. {p['foglio']} part. {p.get('particella', '')}".strip()
    return str(p.get("riferimento") or "terreno")


def particelle_testo(esito: dict) -> list[str]:
    """Riferimenti leggibili delle particelle dell'analisi (quelle trovate dal server, o la tabella per particella)."""
    ps = esito.get("particelle") or esito.get("particelle_tabella") or []
    return [_rif_particella(p) for p in ps] or ["terreno indicato sulla mappa"]


def proprieta_area_utile(esito: dict) -> dict:
    """Proprietà comuni del GeoJSON dell'area utile (uguali per le due letture e i due scenari): la pagina e
    `area_utile_geojson` ci aggiungono quelle dello scenario. Solo dati pubblici: niente geometrie degli strati."""
    par = esito.get("parametri") or {}
    eu = par.get("effetti_utente") or {}
    return {"titolo": "Area utile per fotovoltaico a terra o agrivoltaico calcolata da EuGEnio",
            "fonte": "EuGEnio – https://eugenio.statocritico.it", "particelle": particelle_testo(esito),
            "superficie_terreno_m2": esito.get("superficie_m2"), "potenza_riferimento_kwp": esito.get("potenza_kwp"),
            "margine_m": par.get("margine_m"), "pezzo_min_automatico": bool(par.get("pezzo_min_automatico")),
            "pendenza_norma_pct": par.get("pendenza_norma_pct"), "pendenza_prudente_pct": par.get("pendenza_prudente_pct"),
            "sin_idonei": par.get("sin_idonei", True),
            "fascia_strade_senza_classifica_m": par.get("fascia_strade_senza_classifica_m", FASCIA_STRADE_SENZA_CLASSIFICA_M),
            "effetti_utente": "; ".join(f"{k}={v}" for k, v in eu.items()),
            "fonti": [f.get("testo") for f in esito.get("fonti") or [] if f.get("testo")],
            "attribuzione_particelle": CATASTO["testo"], "avvertenza": AVVERTENZA_FILE, "versione": esito.get("versione", VERSIONE)}


def licenza_area_utile(area: dict, esito: dict | None = None) -> str:
    """Licenza del GeoJSON dell'area utile (D16, decisione di Paolo, 02/12/2026): la stessa della relazione
    (`esito["licenze"]["area_utile"]`), CC BY-SA 4.0 se uno strato CC BY-SA trova qualcosa; senza l'esito, CC BY-SA 4.0
    se la tagliano strati CC BY-SA (che quindi hanno trovato qualcosa), altrimenti CC BY 4.0."""
    lic = ((esito or {}).get("licenze") or {}).get("area_utile")
    if lic in ("CC BY 4.0", "CC BY-SA 4.0"):
        return lic
    return "CC BY-SA 4.0" if any("SA" in str(t.get("licenza", "")).upper() for t in area.get("tagliata_da") or []) \
        else LICENZA_AREA_UTILE


def area_utile_geojson(esito: dict, lettura: str | None = None) -> dict:
    """FeatureCollection dell'area utile nella lettura (predefinita: quella dell'analisi), un elemento per scenario (FV a
    terra, agrivoltaico) **solo** dove la geometria si può dare (V3: tutti gli strati che la tagliano mostrabili, senza
    stime); gli scenari tolti sono in `non_inclusi` con il motivo. Proprietà: particelle, superficie, scenario, lettura,
    parametri, fonti, attribuzioni, licenza. Gemella di `scaricaUtile` della pagina (fv_vincoli.js)."""
    l = lettura or esito.get("lettura") or LETTURA_PREDEFINITA
    pr = esito.get("proprieta_area_utile") or proprieta_area_utile(esito)
    feats, fuori, licenze = [], [], []
    for sc in SCENARI:
        a = ((esito.get("aree") or {}).get(l) or {}).get(sc) or {}
        if not a.get("geometria"):
            fuori.append({"scenario": NOMI_SCENARI[sc], "motivo": a.get("motivo_non_scaricabile") or "geometria non disponibile"})
            continue
        lic = licenza_area_utile(a, esito)
        licenze.append(lic)
        attr = [pr["attribuzione_particelle"]] + [t.get("attribuzione") or f"{t['nome']} ({t.get('licenza', '')})"
                                                  for t in a.get("tagliata_da") or []]
        feats.append({"type": "Feature", "geometry": a["geometria"], "properties": {
            "scenario": sc, "scenario_nome": NOMI_SCENARI[sc], "lettura": l, "particelle": "; ".join(pr["particelle"]),
            "superficie_terreno_m2": pr["superficie_terreno_m2"], "superficie_utile_m2": a.get("utile_m2"),
            "quota_utile": a.get("quota_utile"), "condizionata_m2": a.get("condizionata_m2"), "pezzi": a.get("pezzi"),
            "potenza_installabile_kwp": a.get("potenza_kwp"), "ha_mwp": a.get("ha_mwp"),
            "potenza_riferimento_kwp": pr["potenza_riferimento_kwp"], "margine_m": pr["margine_m"],
            "pezzo_min_m2": a.get("pezzo_min_m2"), "pendenza_norma_pct": pr["pendenza_norma_pct"],
            "pendenza_prudente_pct": pr["pendenza_prudente_pct"], "sin_idonei": pr["sin_idonei"],
            "fascia_strade_senza_classifica_m": pr.get("fascia_strade_senza_classifica_m"),
            "effetti_utente": pr["effetti_utente"],
            "tagliata_da": "; ".join(t["nome"] for t in a.get("tagliata_da") or []),
            "fonti": " · ".join(pr["fonti"]), "attribuzioni": " · ".join(dict.fromkeys(attr)),
            "licenza": lic, "fonte": pr["fonte"], "avvertenza": pr["avvertenza"], "versione": pr["versione"]}})
    return {"type": "FeatureCollection", "name": f"area_utile_{l}", "titolo": pr["titolo"], "lettura": l,
            "licenza": "CC BY-SA 4.0" if "CC BY-SA 4.0" in licenze else LICENZA_AREA_UTILE,
            "fonte": pr["fonte"], "avvertenza": pr["avvertenza"], "non_inclusi": fuori, "features": feats}


# ---------------------------------------------------------------------------------------------- confronto tra analisi
def _fascia(cumulo: dict, km: float | None) -> dict | None:
    fs = [f for f in (cumulo or {}).get("fasce") or [] if f.get("km") is not None]
    if not fs:
        return None
    if km is None:                       # predefinita: 5 km se c'è, altrimenti la più lontana
        return next((f for f in fs if abs(float(f["km"]) - 5) < 1e-6), fs[-1])
    return next((f for f in fs if abs(float(f["km"]) - float(km)) < 1e-6), None)


def riga_confronto(esito: dict, lettura: str | None = None, fascia_km: float | None = None) -> dict:
    """Una riga della tabella «Confronto» (tappa 5: più terreni analizzati nella stessa sessione, ognuno con la sua analisi;
    più particelle della stessa analisi restano un terreno solo): superficie, utile nei due scenari, classe d'idoneità,
    giudizio, cumulo nella fascia scelta, distanza dalla cabina primaria. Gemella di `rigaConfronto` della pagina."""
    l = lettura if lettura in LETTURE else esito.get("lettura") or LETTURA_PREDEFINITA
    a = (esito.get("aree") or {}).get(l) or {}
    f = _fascia(esito.get("cumulo") or {}, fascia_km)
    cu = esito.get("cumulo") or {}
    cp = cu.get("cabina_primaria") or (esito.get("rete") or {}).get("piu_vicina") or {}
    return {"terreno": "; ".join(particelle_testo(esito)), "superficie_m2": esito.get("superficie_m2"),
            "potenza_kwp": esito.get("potenza_kwp"), "lettura": l,
            "utile_terra_m2": (a.get("terra") or {}).get("utile_m2"), "utile_agrivoltaico_m2": (a.get("agrivoltaico") or {}).get("utile_m2"),
            "classe": (esito.get("idoneita") or {}).get("classe") or "",
            "giudizio": ((esito.get("giudizi") or {}).get(l) or {}).get("giudizio") or esito.get("giudizio") or "",
            "fascia_km": f.get("km") if f else fascia_km, "impianti": f.get("n") if f else None,
            "impianti_ettari": f.get("ettari") if f else None, "impianti_mwp": f.get("mwp") if f else None,
            "cabina_m": cp.get("distanza_m"), "cabina": cp.get("nome") or cp.get("codice_cp") or "",
            # 18/12/2026: linea AT/AAT e stazione RTN più vicine (numeri in metri, in linea d'aria)
            "linea_at_m": ((esito.get("rete_rtn") or {}).get("linea") or {}).get("distanza_m"),
            "stazione_rtn_m": ((esito.get("rete_rtn") or {}).get("stazione") or {}).get("distanza_m"),
            "stazione_rtn": ((esito.get("rete_rtn") or {}).get("stazione") or {}).get("nome") or "",
            "scelte_analista": len(esito.get("scelte_analista") or []), "nc": bool(cu.get("nota_nc"))}


# ---------------------------------------------------------------------------------------------- le tre domande in breve
def risposte_domande(esito: dict, lettura: str | None = None) -> list[dict]:
    """Risposta breve a ciascuna delle tre domande (riassunto di una pagina della relazione e riquadro «In breve» della
    pagina): {id, titolo, semaforo, risposta, punti}. Solo testo dai numeri già calcolati: niente di nuovo."""
    l = lettura if lettura in LETTURE else esito.get("lettura") or LETTURA_PREDEFINITA
    tipo = esito.get("tipo") or ("agrivoltaico" if esito.get("agrivoltaico") else "terra")
    a = (esito.get("aree") or {}).get(l) or {}
    sc = a.get(tipo) or {}
    sup = float(esito.get("superficie_m2") or 0) or 1.0
    pot = float(esito.get("potenza_kwp") or 0)
    i = esito.get("idoneita") or {}
    agr = i.get("agricolo") or {}
    cl = i.get("classe") or "da_verificare"
    utile, inst = float(sc.get("utile_m2") or 0), float(sc.get("potenza_kwp") or 0)
    g = ((esito.get("giudizi") or {}).get(l) or {}).get("giudizio") or esito.get("giudizio") or ""
    # 1. Si può fare?
    punti = [f"Aree idonee: classe «{i.get('classe_testo') or cl.replace('_', ' ')}»"
             + (f", procedura indicativa {i['procedura']}" if i.get("procedura") else "") + "."]
    for s_ in SCENARI:
        x = a.get(s_) or {}
        if x:
            punti.append(f"Area utile {NOMI_SCENARI[s_]}{' (scenario scelto)' if s_ == tipo else ''}: {_num(x.get('utile_m2') or 0, 0)} m² "
                         f"({round(100 * float(x.get('utile_m2') or 0) / sup)} % del terreno), {_kw(float(x.get('potenza_kwp') or 0))}.")
    if pot:
        punti.append(f"Potenza di riferimento {_kw(pot)}: " + ("la superficie utile basta." if inst >= pot else
                                                              f"la superficie utile non basta (ne servono {_num(esito.get('superficie_necessaria_m2') or 0, 0)} m²)."))
    if agr.get("nota"):
        punti.append(f"Zona agricola: {agr['nota']}")
    if utile <= 1 or g == "non fattibile":
        sem, risp = "rosso", "No, con i dati disponibili: " + ("non resta superficie utile." if utile <= 1 else "giudizio «non fattibile».")
    elif cl == "non_idonea":
        sem, risp = "rosso", "Con forti limiti: l'area non è idonea secondo le regole delle aree idonee."
    elif g == "critico":
        sem, risp = "arancione", "Con forti limiti: giudizio «critico» (i motivi sono nel giudizio sintetico)."
    elif agr.get("fv_a_terra") == "vietato" and tipo == "terra":
        sem, risp = "arancione", "Solo come agrivoltaico: in zona agricola il FV con moduli a terra non è ammesso."
    elif pot and inst < pot:
        sem, risp = "arancione", f"In parte: la superficie utile basta per {_kw(inst)}, meno della potenza di riferimento."
    elif cl in ("da_verificare", "idonea_da_confermare") or agr.get("fv_a_terra") in ("da_verificare", "ammesso_eccezione_da_confermare"):
        sem, risp = "giallo", "Probabilmente sì, con verifiche: idoneità o zona agricola da confermare."
    else:
        sem, risp = "verde", "Sì, secondo i dati disponibili (restano CDU e pareri degli enti)."
    out = [{"id": "si_puo_fare", "titolo": "Si può fare?", "semaforo": sem, "risposta": risp, "punti": punti}]
    # 2. Dove sono i vincoli?
    gruppi_v = next((d["gruppi"] for d in DOMANDE if d["id"] == "vincoli"), ())
    es = [e for e in esito.get("esiti") or [] if e.get("gruppo") in gruppi_v]
    tocca = [e for e in es if e.get("esito") in ("interferenza", "fascia")]
    escl = sorted([e for e in tocca if effetto_letto(e, None, l) == "esclude"], key=lambda e: -float(e.get("quota") or 0))
    cond = [e for e in tocca if effetto_letto(e, None, l) in ("condiziona", "segnala")]
    vic = [e for e in es if e.get("esito") == "vicino" and effetto_letto(e, None, l) in ("esclude", "condiziona")]
    manca = [e for e in es if e.get("esito") == "non_disponibile"]
    punti = [f"«{e.get('nome') or e.get('strato')}» esclude il {max(1, round(100 * float(e.get('quota') or 0)))} % del terreno"
             + (" (con la fascia di rispetto)" if e.get("esito") == "fascia" else "") + "." for e in escl[:4]]
    if cond:
        punti.append("Condizionano o sono da verificare: " + ", ".join(f"«{e.get('nome') or e.get('strato')}»" for e in cond[:5])
                     + (f" e altri {len(cond) - 5}" if len(cond) > 5 else "") + ".")
    if vic:
        punti.append("Vicini al terreno: " + ", ".join(f"«{e.get('nome') or e.get('strato')}» a {_m(e.get('distanza_m'))}" for e in vic[:4]) + ".")
    if manca:
        punti.append(f"Dati non ancora disponibili per {len(manca)} strati: non vuol dire «nessun vincolo».")
    if not esito.get("paesaggio_verificato", True):
        punti.append("Paesaggio e beni culturali non ancora verificati: il giudizio non può essere migliore di «da verificare».")
    if escl:
        sem, risp = "rosso", f"Vincoli che escludono parte del terreno ({_num(float(sc.get('vincoli_m2') or 0), 0)} m² nello scenario scelto)."
    elif cond or vic:
        sem, risp = "giallo", "Nessuna esclusione, ma vincoli che chiedono autorizzazioni o verifiche."
    elif es and len(manca) == len(es):
        sem, risp = "grigio", "Non si sa ancora: gli strati dei vincoli non sono disponibili su questo server."
    else:
        sem, risp = "verde", "Nessun vincolo negli strati disponibili."
    sa = esito.get("scelte_analista") or []
    if sa:
        punti.append(f"Scelte dell'analista: effetto cambiato per {len(sa)} strati (tabella «Scelte dell'analista»).")
    out.append({"id": "vincoli", "titolo": "Dove sono i vincoli?", "semaforo": sem, "risposta": risp, "punti": punti})
    # 3. Cosa c'è intorno?
    cu = esito.get("cumulo") or {}
    fs = cu.get("fasce") or []
    cp = cu.get("cabina_primaria") or (esito.get("rete") or {}).get("piu_vicina") or {}
    punti = []
    if fs and cu.get("disponibile") is not False:
        f = fs[-1]
        risp = f"{_num(f.get('n') or 0, 0)} impianti FV a terra entro {_num(float(f['km']), 1 if float(f['km']) % 1 else 0)} km ({_num(float(f.get('mwp') or 0), 1)} MWp stimati)"
        punti += [f"Entro {_num(float(x['km']), 1 if float(x['km']) % 1 else 0)} km: {_num(x.get('n') or 0, 0)} impianti, "
                  f"{_num(float(x.get('ettari') or 0), 1)} ha, {_num(float(x.get('mwp') or 0), 1)} MWp." for x in fs[:4]]
        if cu.get("piu_vicino_m") is not None:
            punti.append(f"Impianto più vicino a {_m(cu['piu_vicino_m'])}.")
        sem = "giallo" if (fs[0].get("n") or 0) > 0 else "verde"
    else:
        risp, sem = "censimento degli impianti non ancora disponibile", "grigio"
    if cp.get("distanza_m") is not None:
        risp += f"; cabina primaria più vicina a {_m(cp['distanza_m'])}"
        punti.append(f"Cabina primaria più vicina: {cp.get('nome') or cp.get('codice_cp') or 'senza nome'}, a {_m(cp['distanza_m'])} "
                     f"in linea d'aria" + (f", saturazione {cp['livello']}" if cp.get("livello") else "") + ".")
    rt = esito.get("rete_rtn") or {}
    if rt.get("disponibile"):                              # 18/12/2026: linea AT/AAT e stazione RTN più vicine
        from .rete_rtn import testo_linea, testo_stazione
        punti.append(f"Linea AT/AAT più vicina: {testo_linea(rt.get('linea'))}; stazione RTN più vicina: "
                     f"{testo_stazione(rt.get('stazione'))}. {rt.get('nota_distanza')}. {rt.get('nota_capacita')}.")
    gm = esito.get("impianti_fer") or {}
    if gm.get("disponibile") and gm.get("fasce"):          # altri impianti FER di Global Energy Monitor (06/12/2026)
        from .gem import riassunto as _gem_riassunto
        punti.append(_gem_riassunto(gm) + " (Global Energy Monitor).")
    so = esito.get("sole") or {}
    if so.get("kwh_kwp"):
        punti.append(f"Producibilità: {_num(so['kwh_kwp'], 0)} kWh/kWp all'anno ({so.get('metodo') or 'stima'}).")
    if cu.get("nota_nc"):
        punti.append(f"I numeri del cumulo {cu['nota_nc']}.")
    out.append({"id": "intorno", "titolo": "Cosa c'è intorno?", "semaforo": sem, "risposta": risp[:1].upper() + risp[1:] + ".",
                "punti": punti})
    return out


# ---------------------------------------------------------------------------------------------- scheda riassuntiva
# (10/12/2026, richiesta di Paolo) una riga per tema con l'esito, nelle classi e coi colori delle aree idonee (V4), e una
# frase breve; riassume gli esiti e il giudizio sintetico, non li sostituisce (nessuna regola nuova: solo presentazione)
CLASSI_SCHEDA = {"idonea": "idonea", "idonea_da_confermare": "idonea da confermare", "da_verificare": "da verificare",
                 "non_idonea": "non idonea", "ordinaria": "ordinaria"}
ORDINE_SCHEDA = ("idonea", "ordinaria", "idonea_da_confermare", "da_verificare", "non_idonea")   # dal migliore
TEMI_SCHEDA = (
    {"id": "paesaggio", "tema": "Vincoli paesaggistici e culturali", "gruppi": ("paesaggio", "beni_culturali")},
    {"id": "ambiente", "tema": "Aree protette e Natura 2000", "gruppi": ("ambiente",)},
    {"id": "rischi", "tema": "Rischio idrogeologico, alluvioni e frane", "gruppi": ("rischi",)},
    {"id": "pendenza", "tema": "Pendenza del terreno", "gruppi": ()},
    {"id": "suolo", "tema": "Uso del suolo e zona agricola", "gruppi": ("suolo",)},
    {"id": "idonee", "tema": "Aree idonee (regole nazionali e regionali)", "gruppi": ()},
    {"id": "rete", "tema": "Rete elettrica e cabina primaria più vicina", "gruppi": ()},
    {"id": "cumulo", "tema": "Impianti esistenti, concorrenza e cumulo", "gruppi": ()},
)
STRATI_PENDENZA = ("pendenza_forte", "pendenza_area_utile", "esposizione_nord")


def _peggiore(*classi: str) -> str:
    return max(classi, key=lambda c: ORDINE_SCHEDA.index(c) if c in ORDINE_SCHEDA else 0)


def _q(x) -> str:
    return f"{max(1, round(100 * float(x or 0)))} %"


def _sotto_pezzo(esito: dict | None, quota_esclusa: float) -> bool:
    """(10/12/2026, decisione di Paolo, scelta B) un tema è «non idonea» solo se la parte del terreno che resta libera da
    quel tema è più piccola del pezzo minimo (V7: 20 % della superficie necessaria, almeno 2.000 m²), la stessa regola del
    giudizio sintetico, così scheda e giudizio non si contraddicono. Senza superficie o pezzo nell'esito vale ancora la
    metà del terreno. La quota esclusa del tema è la più grande fra i suoi strati (gli strati di un tema si sovrappongono
    spesso: sommarli conterebbe due volte la stessa area)."""
    sup = float((esito or {}).get("superficie_m2") or 0)
    pezzo = float((esito or {}).get("pezzo_min_m2") or 0)
    if sup <= 0 or pezzo <= 0:
        return quota_esclusa >= 0.5
    return quota_esclusa > 0 and sup * (1 - min(1.0, quota_esclusa)) < pezzo


def _tema_strati(es: list[dict], lettura: str, esito: dict | None = None) -> tuple[str, str]:
    """(classe, frase) di un tema dagli esiti dei suoi strati nella lettura scelta."""
    if not es:
        return "da_verificare", "nessuno strato di questo tema nel registro: da verificare presso gli enti"
    nome = lambda e: e.get("nome") or e.get("strato")
    tocca = [e for e in es if e.get("esito") in ("interferenza", "fascia")]
    escl = sorted([e for e in tocca if effetto_letto(e, None, lettura) == "esclude"], key=lambda e: -float(e.get("quota") or 0))
    cond = [e for e in tocca if effetto_letto(e, None, lettura) in ("condiziona", "segnala")]
    vic = [e for e in es if e.get("esito") == "vicino" and effetto_letto(e, None, lettura) in ("esclude", "condiziona")]
    manca = [e for e in es if e.get("esito") == "non_disponibile"]
    parti = []
    if escl:
        parti.append(f"«{nome(escl[0])}» esclude il {_q(escl[0].get('quota'))} del terreno"
                     + (f" (e altri {len(escl) - 1})" if len(escl) > 1 else ""))
    if cond:
        parti.append(("condiziona o è da verificare: " if len(cond) == 1 else "condizionano o sono da verificare: ")
                     + ", ".join(f"«{nome(e)}»" for e in cond[:2]) + (f" e altri {len(cond) - 2}" if len(cond) > 2 else ""))
    if vic and not escl and not cond:
        parti.append("vicino al terreno: " + ", ".join(f"«{nome(e)}» a {_m(e.get('distanza_m'))}" for e in vic[:2]))
    if escl and _sotto_pezzo(esito, max(float(e.get("quota") or 0) for e in escl)):
        classe = "non_idonea"
    elif escl or cond or vic:
        classe = "da_verificare"
    elif len(manca) == len(es):
        return "da_verificare", (f"dati non ancora disponibili su questo server ({len(es)} "
                                 f"{'strato' if len(es) == 1 else 'strati'}): non vuol dire «nessun vincolo»")
    elif manca:
        return "idonea_da_confermare", (f"nessuna interferenza negli strati disponibili; {len(manca)} "
                                        f"{'strato non disponibile' if len(manca) == 1 else 'strati non disponibili'}")
    else:
        return "idonea", "nessuna interferenza negli strati disponibili"
    if manca:
        parti.append(f"{len(manca)} {'strato non disponibile' if len(manca) == 1 else 'strati non disponibili'}")
    return classe, "; ".join(parti)


def _tema_pendenza(esito: dict, lettura: str) -> tuple[str, str]:
    p = esito.get("pendenza") or {}
    es = [e for e in esito.get("esiti") or [] if e.get("strato") in STRATI_PENDENZA]
    if not p.get("disponibile"):
        return _tema_strati(es, lettura, esito) if es else ("da_verificare", "quote del terreno non disponibili: rilievo da fare")
    sg = float(p.get(f"soglia_{lettura}_pct") or p.get("soglia_lettura_pct") or PENDENZA_PCT.get(lettura, 20.0))
    fs = p.get("fasce") or []
    q = (sum(float(f.get("quota") or 0) for f in fs if float(f.get("da") or 0) >= sg) if fs
         else float(p.get("oltre_lettura_quota") or 0))
    testo = f"pendenza media {_num(float(p.get('pendenza_media_pct') or 0), 1)} %, quota media {_num(float(p.get('quota_media_m') or 0), 0)} m"
    if q > 0:
        testo += f"; {_q(q)} del terreno oltre il {_num(float(sg), 0)} % (tolto dall'area utile)"
    else:
        testo += f"; nessuna parte oltre il {_num(float(sg), 0)} %"
    nord = next((e for e in es if e.get("strato") == "esposizione_nord" and e.get("esito") == "interferenza"), None)
    if nord:
        testo += f"; versanti esposti a nord sul {_q(nord.get('quota'))}"
    classe = "non_idonea" if _sotto_pezzo(esito, q) else "da_verificare" if q > 0 or nord else "idonea"
    return classe, testo


def _tema_suolo(esito: dict, lettura: str) -> tuple[str, str]:
    es = [e for e in esito.get("esiti") or [] if e.get("gruppo") == "suolo"]
    agr = (esito.get("idoneita") or {}).get("agricolo") or {}
    terra = (esito.get("tipo") or ("agrivoltaico" if esito.get("agrivoltaico") else "terra")) == "terra"
    v = agr.get("fv_a_terra")
    ca = {"vietato": "non_idonea" if terra else "idonea", "ammesso_eccezione_da_confermare": "idonea_da_confermare",
          "da_verificare": "da_verificare"}.get(v, "idonea" if v else None)
    # gli strati informativi (uso agricolo, suolo consumato) non sono vincoli: contano solo esclude, condiziona, segnala
    vincoli = [e for e in es if effetto_letto(e, None, lettura) in ("esclude", "condiziona", "segnala")]
    cs, fs = _tema_strati(vincoli, lettura, esito) if vincoli else ("idonea", "")
    parti = []
    if agr.get("zona_agricola") in ("si", "in_parte"):
        parti.append(("zona agricola" if agr["zona_agricola"] == "si" else "zona agricola in parte")
                     + (f" ({_q(agr['quota'])} del terreno)" if agr.get("quota") else ""))
    if agr.get("nota"):
        parti.append(str(agr["nota"]).split(";")[0])
    if fs and cs != "idonea":
        parti.append(fs)
    if ca is None and cs == "idonea" and not vincoli:
        return "da_verificare", "uso del suolo e zona agricola non accertati: CDU da chiedere al Comune"
    return _peggiore(ca or "idonea", cs), "; ".join(parti) or "nessuna zona agricola né bosco rilevati negli strati"


def _tema_idonee(esito: dict) -> tuple[str, str]:
    i = esito.get("idoneita") or {}
    cl = i.get("classe") if i.get("classe") in CLASSI_SCHEDA else "da_verificare"
    m = [str(x) for x in i.get("motivi") or []]
    testo = (m[0] if m else i.get("nota") or "classificazione delle aree idonee")
    if i.get("procedura"):
        testo += f"; procedura indicativa {i['procedura']}"
    return cl, testo


def _tema_rete(esito: dict) -> tuple[str, str]:
    cu = esito.get("cumulo") or {}
    cp = cu.get("cabina_primaria") or (esito.get("rete") or {}).get("piu_vicina") or ((esito.get("rete") or {}).get("cabine") or [None])[0]
    if not cp or cp.get("distanza_m") is None:
        return "da_verificare", (esito.get("rete") or {}).get("nota") or "dati della rete non disponibili: chiedere al gestore"
    liv = str(cp.get("livello") or "").lower()
    testo = (f"cabina {cp.get('nome') or cp.get('codice_cp') or 'senza nome'} a {_m(cp['distanza_m'])} in linea d'aria, "
             f"saturazione {liv or 'senza dato'}")
    st_rtn = (esito.get("rete_rtn") or {}).get("stazione")
    if st_rtn and st_rtn.get("distanza_m") is not None:   # 18/12/2026: solo informazione, la classe non cambia
        testo += f"; stazione RTN più vicina a {_m(st_rtn['distanza_m'])}"
    if liv in ("rosso", "arancione"):
        return "da_verificare", testo + ": capacità da verificare con il preventivo del gestore"
    return "ordinaria", testo + "; la connessione si verifica con il preventivo del gestore"


def _tema_cumulo(esito: dict) -> tuple[str, str]:
    cu = esito.get("cumulo") or {}
    fs = [f for f in cu.get("fasce") or [] if f.get("km") is not None]
    if not fs or cu.get("disponibile") is False:
        return "da_verificare", cu.get("nota") or "censimento degli impianti non ancora disponibile"
    km = lambda f: _num(float(f["km"]), 1 if float(f["km"]) % 1 else 0)
    f0, fu = fs[0], fs[-1]
    imp = lambda n: f"{_num(n, 0)} {'impianto' if n == 1 else 'impianti'}"
    testo = (f"{imp(f0.get('n') or 0)} FV entro {km(f0)} km, {_num(fu.get('n') or 0, 0)} entro {km(fu)} km "
             f"({_num(float(fu.get('mwp') or 0), 1)} MWp stimati dalla superficie)")
    co = [f for f in (esito.get("concorrenza") or {}).get("fasce") or [] if f.get("stima_mw")]
    if co:
        testo += f"; {_num(float(co[-1]['stima_mw']), 1)} MW in iter entro {km(co[-1])} km"
    ipc = (cu.get("indici") or {}).get("ipc_puglia") or {}
    oltre = bool(ipc.get("applicabile") and (ipc.get("supera") or ipc.get("supera_con_progetto")))
    if oltre:
        testo += "; indice di pressione cumulativa (Puglia) oltre la soglia"
    if cu.get("nota_nc"):
        testo += " (include dati TZ-SAM, CC BY-NC 4.0)"
    c0 = next((f for f in (esito.get("concorrenza") or {}).get("fasce") or [] if f.get("km") == f0.get("km")), {})
    vicini = (f0.get("n") or 0) > 0 or float(c0.get("stima_mw") or 0) > 0       # nella fascia più vicina
    return ("da_verificare" if oltre or vicini else "ordinaria"), testo + ("; valutare gli impatti cumulativi" if oltre or vicini else "")


def scheda_riassuntiva(esito: dict, lettura: str | None = None) -> list[dict]:
    """Scheda riassuntiva per tema (10/12/2026): [{id, tema, classe, classe_testo, frase}] per gli otto temi di
    TEMI_SCHEDA, con le classi e i colori delle aree idonee (V4). Usa solo esiti e numeri già calcolati."""
    l = lettura if lettura in LETTURE else esito.get("lettura") or LETTURA_PREDEFINITA
    out = []
    for t in TEMI_SCHEDA:
        if t["id"] == "pendenza":
            cl, fr = _tema_pendenza(esito, l)
        elif t["id"] == "suolo":
            cl, fr = _tema_suolo(esito, l)
        elif t["id"] == "idonee":
            cl, fr = _tema_idonee(esito)
        elif t["id"] == "rete":
            cl, fr = _tema_rete(esito)
        elif t["id"] == "cumulo":
            cl, fr = _tema_cumulo(esito)
        else:
            cl, fr = _tema_strati([e for e in esito.get("esiti") or [] if e.get("gruppo") in t["gruppi"]], l, esito)
            if t["id"] == "paesaggio" and not esito.get("paesaggio_verificato", True) and cl in ("idonea", "idonea_da_confermare"):
                cl = "da_verificare"
        fr = str(fr or "").strip().rstrip(".")
        out.append({"id": t["id"], "tema": t["tema"], "classe": cl, "classe_testo": CLASSI_SCHEDA[cl],
                    "frase": (fr[:1].upper() + fr[1:])[:300] + "."})
    return out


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
