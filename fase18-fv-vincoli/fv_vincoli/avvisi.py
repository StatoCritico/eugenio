"""Avvisi e licenze della tappa 2 (fase 18, 01/12/2026): paesaggio e beni culturali «ad uso interno», alluvioni e IFFI
in CC BY-SA.

- **Cartografia ricognitiva**: per gli strati dei gruppi «paesaggio» e «beni_culturali» (SITAP e Vincoli in Rete del MiC)
  la pagina e la relazione dicono che la cartografia è ricognitiva e non certificativa (lo scrive il Ministero) e danno il
  collegamento per il vincolo vero: visualizzatore del MiC e, dove c'è, geoportale della Regione.
- **Usi civici**: dove il dato manca (archivio non pronto) o è solo puntuale e indicativo (Regioni senza poligoni nel
  SITAP), l'esito dice «da chiedere al Comune».
- **Licenza dei risultati** (decisione di Paolo, 02/12/2026, D16): la relazione PDF, la pagina, il CSV dei numeri e il
  GeoJSON dell'area utile diventano CC BY-SA 4.0 **solo se uno strato CC BY-SA 4.0** (mosaicatura ISPRA delle alluvioni,
  inventario IFFI) **trova qualcosa** sul terreno o vicino (interferenza, fascia, vicino), non se è solo letto con esito
  «nessuna interferenza» (come i file con i dati pluviometrici del DPC: campo `licenza` di `report.Documento`). I numeri
  del cumulo con dati TZ-SAM (CC BY-NC 4.0) hanno la loro nota sotto la tabella e un asterisco dopo la licenza nel piè di
  pagina («CC BY 4.0*»): la licenza dei risultati non cambia. Gli strati con licenza non dichiarata o chiusa (`mostrabile = false`) si usano solo per le
  elaborazioni: di loro non esce nessuna geometria (`solo_elaborazioni`), la parte esclusa entra solo nel retino unico.

Niente rete, niente GDAL: lo usa anche l'api.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------------------------- cartografia ricognitiva
# Indirizzi: pagine del Ministero della cultura citate nelle ricerche dell'agente A (30/11/2026); dal workspace del 01/12
# cultura.gov.it e sitap.cultura.gov.it non rispondono: vanno riaperti dal browser alla prima occasione.
MIC_SITAP = {"testo": "SITAP – visualizzatore del Ministero della cultura (vincoli paesaggistici)",
             "url": "https://sitap.cultura.gov.it/"}
MIC_VIR = {"testo": "Vincoli in Rete – Ministero della cultura (beni culturali e aree archeologiche)",
           "url": "https://cultura.gov.it/vincoli-in-rete-ricerca-sia-di-tipo-alfanumerico-che-cartografico"}
# geoportali regionali con il piano paesaggistico (solo quelli già incontrati nelle ricerche della fase 18; le altre
# Regioni hanno il rimando generico al geoportale regionale)
GEOPORTALI = {
    "Emilia-Romagna": {"testo": "Geoportale dell'Emilia-Romagna (PTPR e tutele paesaggistiche)",
                       "url": "https://geoportale.regione.emilia-romagna.it/"},
    "Puglia": {"testo": "SIT della Puglia (PPTR, piano paesaggistico territoriale)", "url": "http://www.sit.puglia.it/"},
    "Basilicata": {"testo": "RSDI della Basilicata (piano paesaggistico regionale)", "url": "https://rsdi.regione.basilicata.it/"},
}
GRUPPI_RICOGNITIVI = ("paesaggio", "beni_culturali")
TESTO_RICOGNITIVA = ("cartografia ricognitiva, non certificativa (la banca dati del Ministero non è esaustiva e ha "
                     "precisione variabile); per il vincolo vero: visualizzatore del MiC / geoportale regionale")


def nota_ricognitiva(gruppo: str, regione: str = "") -> dict | None:
    """{"testo", "collegamenti": [{"testo", "url"}]} per i gruppi «paesaggio» e «beni_culturali»; None per gli altri."""
    if gruppo not in GRUPPI_RICOGNITIVI:
        return None
    coll = [dict(MIC_SITAP if gruppo == "paesaggio" else MIC_VIR)]
    if gruppo == "beni_culturali":
        coll.append(dict(MIC_SITAP))
    reg = GEOPORTALI.get(regione or "")
    testo = TESTO_RICOGNITIVA[:1].upper() + TESTO_RICOGNITIVA[1:]
    if reg:
        coll.append(dict(reg))
    else:
        testo += " (geoportale " + (f"della Regione {regione}" if regione else "della Regione") + ")"
    return {"testo": testo + ".", "collegamenti": coll}


# ---------------------------------------------------------------------------------------------- usi civici
STRATO_USI_CIVICI = "paesaggio_142_usi_civici"
# Regioni con poligoni degli usi civici (copie dei piani paesaggistici nel SITAP o servizi regionali: strati_paesaggio);
# altrove il SITAP ha solo 1.109 punti indicativi di tutta Italia
USI_CIVICI_POLIGONI = ("Campania", "Friuli Venezia Giulia", "Friuli-Venezia Giulia", "Lazio", "Calabria", "Umbria", "Veneto")
DA_CHIEDERE = "usi civici: da chiedere al Comune"


def nota_usi_civici(esito: dict, regione: str = "") -> str:
    """Testo da aggiungere all'esito degli usi civici: «da chiedere al Comune» dove il dato manca o è solo indicativo."""
    es = esito.get("esito")
    if es == "non_disponibile":
        return f"{DA_CHIEDERE} (dato non disponibile su questo server)"
    if regione and regione in USI_CIVICI_POLIGONI:
        if es in ("interferenza", "fascia"):
            return "usi civici: accertamento da confermare presso il Comune"
        return ""
    return (f"{DA_CHIEDERE} (per " + (f"la Regione {regione}" if regione else "questa Regione")
            + " la cartografia nazionale ha solo punti indicativi, non i perimetri)")


def arricchisci(esiti: list[dict], regione: str = "") -> list[dict]:
    """Aggiunge agli esiti di paesaggio e beni culturali `avviso` e `collegamenti` (cartografia ricognitiva) e all'esito
    degli usi civici la nota «da chiedere al Comune» (anche `da_chiedere = "Comune"`). Restituisce gli stessi esiti."""
    for e in esiti:
        n = nota_ricognitiva(e.get("gruppo", ""), regione)
        if n:
            e.setdefault("avviso", n["testo"])
            e.setdefault("collegamenti", n["collegamenti"])
        if e.get("strato") == STRATO_USI_CIVICI:
            t = nota_usi_civici(e, regione)
            if t and t not in (e.get("nota") or ""):
                e["nota"] = ((e.get("nota") or "").rstrip(". ") + ". " if e.get("nota") else "") + t[:1].upper() + t[1:]
                if DA_CHIEDERE in t:
                    e["da_chiedere"] = "Comune"
    return esiti


def note_gruppi(esiti: list[dict], regione: str = "") -> dict:
    """{gruppo: {"testo", "collegamenti"}} per i gruppi ricognitivi presenti negli esiti (pagina e relazione)."""
    out = {}
    for g in GRUPPI_RICOGNITIVI:
        if any(e.get("gruppo") == g for e in esiti):
            out[g] = nota_ricognitiva(g, regione)
    return out


# ---------------------------------------------------------------------------------------------- licenze
BY = "CC BY 4.0"
BY_SA = "CC BY-SA 4.0"
URL = {BY: "https://creativecommons.org/licenses/by/4.0/deed.it",
       BY_SA: "https://creativecommons.org/licenses/by-sa/4.0/deed.it"}


def _sa(testo) -> bool:
    t = str(testo or "").upper().replace(" ", "")
    return "BY-SA" in t and "NC" not in t


TROVATO = ("interferenza", "fascia", "vicino")
NOTA_NC = ("* I numeri degli impianti FV esistenti includono dati TZ-SAM di TransitionZero, con licenza CC BY-NC 4.0: "
           "quella parte si può riusare solo per scopi non commerciali.")


def strati_sa(esiti: list[dict], strati: list[dict] | None = None) -> list[dict]:
    """Strati CC BY-SA che hanno trovato qualcosa (interferenza, fascia o vicino): solo questi rendono CC BY-SA i risultati
    (D16, decisione di Paolo, 02/12/2026). Un esito «nessuna interferenza» o «non_disponibile» non conta."""
    per_id = {s.get("id"): s for s in strati or []}
    out, visti = [], set()
    for e in esiti:
        sid = e.get("strato")
        if e.get("esito") not in TROVATO or sid in visti:
            continue
        s = per_id.get(sid, {})
        if _sa(e.get("licenza")) or (not e.get("licenza") and _sa(s.get("licenza"))):
            visti.add(sid)
            out.append({"strato": sid, "nome": e.get("nome") or s.get("nome") or sid, "fonte": e.get("fonte") or s.get("fonte", ""),
                        "licenza": BY_SA})
    return out


def licenze(esiti: list[dict], strati: list[dict] | None = None, cumulo: dict | None = None) -> dict:
    """Licenze dei risultati di un'analisi (D16, decisione di Paolo, 02/12/2026): `relazione` (PDF e pagina), `numeri`
    (CSV) e `area_utile` (GeoJSON) sono la stessa, CC BY-SA 4.0 solo se uno strato CC BY-SA trova qualcosa, altrimenti
    CC BY 4.0. Con dati TZ-SAM nel cumulo (`nota_nc`) la licenza non cambia: `asterisco` = «CC BY 4.0*» nel piè di
    pagina e `nota_nc` (NOTA_NC) sotto la tabella del cumulo spiega l'asterisco."""
    sa = strati_sa(esiti, strati)
    nc = bool((cumulo or {}).get("nota_nc"))
    lic = BY_SA if sa else BY
    nomi = ", ".join(x["nome"] for x in sa)
    if sa:
        testo = (f"Licenza dei risultati: {BY_SA}, perché strati distribuiti con licenza {BY_SA} ({nomi}) trovano "
                 f"vincoli sul terreno o vicino: chi riusa o modifica la relazione, la pagina, il CSV o il GeoJSON "
                 f"dell'area utile deve distribuirli con la stessa licenza.")
    else:
        testo = f"Licenza dei risultati: {BY}."
    if nc:
        testo = testo.replace(f": {lic}", f": {lic}*", 1) + " " + NOTA_NC
    return {"relazione": lic, "numeri": lic, "area_utile": lic, "url": URL[lic], "strati_sa": sa, "nc": nc,
            "asterisco": nc, "nota_nc": NOTA_NC if nc else "", "testo": testo}


# ---------------------------------------------------------------------------------------------- solo elaborazioni
# Le sole chiavi di una risposta dell'analisi che possono portare una geometria: il terreno (dell'utente), l'area utile
# (calcolata da EuGEnio, già None se la taglia uno strato non mostrabile) e la parte esclusa come retino unico. Tutte
# devono stare dentro il terreno (salvo il terreno stesso).
CHIAVI_GEOMETRIA = {"terreno", "utilizzabile", "esclusa", "geometria", "esclusa_geometria"}
TOLLERANZA_GRADI = 2e-6            # ~0,2 m: arrotondamenti di EPSG:3035 ↔ EPSG:4326


def _e_geometria(x) -> bool:
    return isinstance(x, dict) and isinstance(x.get("type"), str) and "coordinates" in x


def solo_elaborazioni(risposta: dict, terreno=None) -> list[str]:
    """Controllo finale di una risposta dell'analisi («solo elaborazioni» per gli strati non mostrabili): toglie (mette a
    None) ogni geometria GeoJSON che stia sotto una chiave non ammessa o, se è dato il terreno, che esca dal terreno.
    Restituisce i percorsi tolti (vuoto se tutto è in regola). Modifica la risposta sul posto."""
    from shapely.geometry import shape
    dentro = terreno.buffer(TOLLERANZA_GRADI) if terreno is not None else None
    tolti: list[str] = []

    def visita(x, percorso: str, chiave: str):
        if isinstance(x, dict):
            for k in list(x):
                v = x[k]
                p = f"{percorso}.{k}" if percorso else str(k)
                if _e_geometria(v):
                    ok = k in CHIAVI_GEOMETRIA
                    if ok and dentro is not None and k != "terreno":
                        try:
                            ok = shape(v).within(dentro)
                        except Exception:   # noqa: BLE001 - geometria illeggibile: fuori
                            ok = False
                    if not ok:
                        x[k] = None
                        tolti.append(p)
                else:
                    visita(v, p, str(k))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                if _e_geometria(v):
                    x[i] = None
                    tolti.append(f"{percorso}[{i}]")
                else:
                    visita(v, f"{percorso}[{i}]", chiave)

    visita(risposta, "", "")
    if tolti:
        log.error("fv_vincoli: geometrie tolte dalla risposta (solo elaborazioni): %s", ", ".join(tolti[:20]))
    return tolti
