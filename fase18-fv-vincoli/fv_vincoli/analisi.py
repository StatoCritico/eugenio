"""Analisi complessiva di un terreno per un impianto FV a terra o agrivoltaico (§ 5 del contratto; agente E).

    analizza(terreno, potenza_kwp, cer, agrivoltaico, dati) -> dict

1. per ogni modulo citato nel registro, se c'è ed espone `valuta(terreno, ctx)`, i suoi esiti; gli strati del registro
   senza esito (modulo assente, o senza `valuta`) si valutano in modo generico dall'archivio (`archivio.valuta_strato`),
   che dà «non_disponibile» se l'archivio non c'è ancora sul server: **mai** letto come «nessun vincolo»;
2. `idonee.classifica(esiti, ctx)` (agente C) e `cumulo.radar(terreno, ctx, raggio_km)` (agente D), se ci sono;
   `sole.producibilita(terreno, ctx)` (agente B), se c'è, altrimenti una stima indicativa per latitudine;
3. superficie utilizzabile = terreno − margine perimetrale (5 m) − parti degli strati con effetto «esclude» (con le loro
   fasce): con la geometria `_geom` dell'esito quando c'è, altrimenti togliendo `area_m2` (stima, detta nella nota);
4. potenza installabile con la superficie specifica (1,4 ha/MWp a terra, 2,5 ha/MWp agrivoltaico, come la pagina CER) e
   confronto con la potenza di riferimento;
5. giudizio sintetico: «fattibile», «fattibile con condizioni», «critico», «non fattibile», con i motivi.

I moduli degli altri agenti si caricano per nome (`fv_vincoli.modulo`): se mancano o falliscono l'analisi va avanti e lo
dice. Un esito può portare la chiave privata `_geom` (shapely EPSG:4326, parte del terreno coperta): si usa qui e si
toglie prima della risposta.
"""
from __future__ import annotations

import logging
from pathlib import Path

import shapely
from shapely.geometry import mapping

from . import NOMI_GRUPPI, VERSIONE, modulo, moduli, registro
from .archivio import area_m2, esito_vuoto, in_gradi, in_metri, ripara, valuta_strato

log = logging.getLogger(__name__)

MARGINE_M = 5.0
HA_MWP = {"terra": 1.4, "agrivoltaico": 2.5}
LIMITE_CER_KWP = 1000.0
RAGGIO_CUMULO_KM = 30.0
GIUDIZI = ("fattibile", "fattibile con condizioni", "critico", "non fattibile")
NOTA_MODULO = "valutazione del gruppo non ancora disponibile in questa versione"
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
    ordine = {g: i for i, g in enumerate(NOMI_GRUPPI)}
    esiti.sort(key=lambda e: (ordine.get(e.get("gruppo"), 99), e.get("strato", "")))
    return esiti


def superficie_utilizzabile(terreno, esiti: list[dict], margine_m: float = MARGINE_M) -> tuple[float, object, str]:
    """(m² utilizzabili, geometria utilizzabile EPSG:4326 o None, nota)."""
    t_m = in_metri(terreno)
    base = t_m.buffer(-margine_m) if margine_m > 0 else t_m
    via, stima = [], 0.0
    for e in esiti:
        if e.get("effetto") != "esclude" or e.get("esito") not in ("interferenza", "fascia"):
            continue
        g = e.get("_geom")
        if g is not None and not g.is_empty:
            via.append(in_metri(g))
        elif e.get("area_m2"):
            stima += float(e["area_m2"])
    if via:
        base = base.difference(shapely.union_all(via))
    a = max(0.0, float(base.area) - stima)
    nota = "parti escluse tolte con la loro geometria"
    if stima:
        nota = "per alcuni vincoli la parte esclusa è tolta come superficie (stima: le parti potrebbero sovrapporsi)"
    return a, (in_gradi(base) if not base.is_empty else None), nota


def giudizio(superficie_m2: float, utilizzabile_m2: float, potenza_kwp: float, installabile_kwp: float,
             esiti: list[dict], idoneita: dict, cer: bool) -> tuple[str, list[str]]:
    """Giudizio sintetico e motivi, dal più grave."""
    gravi, critici, condizioni = [], [], []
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
        gravi.append("nessuna superficie utilizzabile dopo vincoli e margini")
    elif esclusa > 0.5 and not critici:
        critici.append(f"resta utilizzabile solo il {round(100 * (1 - esclusa))} % del terreno")
    if potenza_kwp > 0 and installabile_kwp < potenza_kwp:
        (gravi if installabile_kwp < 0.1 * potenza_kwp else critici).append(
            f"la superficie utilizzabile basta per {_kw(installabile_kwp)}, meno della potenza di riferimento ({_kw(potenza_kwp)})")
    cl = (idoneita or {}).get("classe")
    if cl == "non_idonea":
        critici.append("area non idonea secondo le regole delle aree idonee" + (" (CER)" if cer else ""))
    elif cl in ("ordinaria", "da_verificare") and cer:
        condizioni.append("idoneità per la CER " + ("da verificare" if cl == "da_verificare" else "non riconosciuta: regime ordinario"))
    if mancano:
        condizioni.append(f"dati non ancora disponibili sul server per {len(mancano)} strati: controllo incompleto")
    if gravi:
        return "non fattibile", gravi + critici + condizioni
    if critici:
        return "critico", critici + condizioni
    if condizioni:
        return "fattibile con condizioni", condizioni
    return "fattibile", ["nessun vincolo rilevato negli strati disponibili; restano le verifiche presso gli enti"]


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
            if f.get("testo") and f["testo"] not in visti:
                visti.add(f["testo"])
                out.append(f)
    return out


def analizza(terreno, potenza_kwp: float, cer: bool = False, agrivoltaico: bool = False, dati: Path | None = None, *,
             strati: list[dict] | None = None, raggio_cumulo_km: float = RAGGIO_CUMULO_KM, margine_m: float = MARGINE_M,
             ha_mwp: float | None = None, comune_istat: str = "", regione: str = "", rete=None) -> dict:
    """Analisi completa (risposta di POST /api/fv-vincoli/analisi, § 5). `terreno`: shapely (Multi)Polygon EPSG:4326;
    `rete`: funzione facoltativa (terreno, ctx) -> dict (la cabina primaria più vicina: la dà il server)."""
    terreno = ripara(terreno)
    if terreno is None or terreno.is_empty or terreno.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError("il terreno deve essere un poligono")
    potenza_kwp = max(0.0, float(potenza_kwp or 0))
    cer = bool(cer) and potenza_kwp < LIMITE_CER_KWP
    raggio_cumulo_km = max(1.0, min(50.0, float(raggio_cumulo_km or RAGGIO_CUMULO_KM)))
    strati = registro() if strati is None else strati
    sup = area_m2(terreno)
    c = terreno.centroid
    ctx = {"dati": Path(dati) if dati else None, "potenza_kwp": potenza_kwp, "cer": cer, "agrivoltaico": bool(agrivoltaico),
           "comune_istat": comune_istat or "", "regione": regione or "", "centroide": (c.x, c.y), "superficie_m2": sup,
           "raggio_cumulo_km": raggio_cumulo_km}

    esiti = esiti_strati(terreno, ctx, strati)
    utile, geom_utile, nota_sup = superficie_utilizzabile(terreno, esiti, margine_m)

    idoneita, motivo = _chiama("idonee", "classifica", [{k: v for k, v in e.items() if k != "_geom"} for e in esiti], ctx)
    if not isinstance(idoneita, dict):
        idoneita = {"regime": "cer" if cer else "ordinario", "classe": "da_verificare", "criteri": [], "procedura": "",
                    "nota": motivo or NOTA_MODULO, "disponibile": False}
    cumulo, motivo = _chiama("cumulo", "radar", terreno, ctx, raggio_km=raggio_cumulo_km)
    if not isinstance(cumulo, dict):
        cumulo = {"disponibile": False, "raggio_km": raggio_cumulo_km, "fasce": [], "impianti": [], "nota": motivo or NOTA_MODULO}
    sole, _ = _chiama("sole", "producibilita", terreno, ctx)
    if not isinstance(sole, dict):
        sole = producibilita_indicativa(c.y)
    tipo = "agrivoltaico" if agrivoltaico else "terra"
    ha = float(ha_mwp) if ha_mwp else HA_MWP[tipo]
    installabile = utile / 10000 / ha * 1000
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
    giud, motivi = giudizio(sup, utile, potenza_kwp, installabile, esiti, idoneita, cer)
    fonti = _fonti(esiti, strati, idoneita, cumulo, sole, r_rete)
    pulite = [{k: v for k, v in e.items() if k != "_geom"} for e in esiti]
    return {
        "terreno": mapping(terreno), "superficie_m2": round(sup, 1), "utilizzabile_m2": round(utile, 1),
        "utilizzabile": mapping(geom_utile) if geom_utile is not None else None,
        "margine_m": margine_m, "nota_superficie": nota_sup,
        "potenza_kwp": potenza_kwp, "cer": cer, "agrivoltaico": bool(agrivoltaico), "tipo": tipo, "ha_mwp": ha,
        "potenza_installabile_kwp": round(installabile, 1), "superficie_necessaria_m2": round(necessaria, 1),
        "basta": installabile >= potenza_kwp if potenza_kwp else True,
        "giudizio": giud, "motivi": motivi, "esiti": pulite, "idoneita": idoneita, "cumulo": cumulo, "rete": r_rete,
        "sole": sole, "fonti": fonti, "centroide": [round(c.x, 6), round(c.y, 6)],
        "comune_istat": comune_istat or "", "regione": regione or "", "versione": VERSIONE,
    }


def riassunto_gruppi(esiti: list[dict]) -> list[dict]:
    """Per gruppo: semaforo («rosso», «giallo», «verde», «grigio») e conteggi, per pagina e relazione."""
    out = []
    for g, nome in NOMI_GRUPPI.items():
        es = [e for e in esiti if e.get("gruppo") == g]
        if not es:
            continue
        rosso = any(e["esito"] in ("interferenza", "fascia") and e.get("effetto") == "esclude" for e in es)
        giallo = any(e["esito"] in ("interferenza", "fascia") and e.get("effetto") in ("condiziona", "segnala")
                     or e["esito"] == "vicino" and e.get("effetto") in ("esclude", "condiziona") for e in es)
        grigio = all(e["esito"] == "non_disponibile" for e in es)
        sem = "grigio" if grigio else "rosso" if rosso else "giallo" if giallo else "verde"
        out.append({"gruppo": g, "nome": nome, "semaforo": sem, "n": len(es),
                    "non_disponibili": sum(e["esito"] == "non_disponibile" for e in es)})
    return out
