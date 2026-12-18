"""Approfondimento di un'alternativa dello scouting (§ 4 del contratto; agente E, 18/12/2026).

    approfondisci(alternativa, parametri=None, archivi=None, *, dati_fv=None, rete_elettrica=None, dtm_fine=None) -> dict

`alternativa`: un elemento di `analizza(...)["alternative"]` (bastano id, tipo, presa, restituzione, tracciato, salto_m,
lunghezza_m, area_km2, nodi, origine e, per il tipo A, conferma/confermato). `parametri`: come lo scouting, più
`regione`. `dtm_fine`: None (profilo della rete), "pst" (LiDAR PST del MASE scaricato sul momento, come la fase 10), un
percorso/URL di raster o una funzione `quote(lon, lat)`.

Risposta: l'alternativa rivalutata (portata, DE, potenza, energia, controlli H1–H11, classe) più
`profilo` (salti.profilo), `curva_durata` (37 punti: naturale, disponibile, turbinata), `mesi` (12 righe: portata media
naturale, DE, portata disponibile, energia), `turbina` (scelta dal diagramma salto–portata con i campi d'impiego di
[[turbina]] in regole.toml), `iter` (passi amministrativi), `registro_rischi` (come l'Allegato 4 della fase 18),
`avvisi`, `fonti`. Nessun ricavo né prezzo dal motore (solo i campi dell'utente, come lo scouting).
"""
from __future__ import annotations

import copy
import logging
import math
from collections.abc import Callable
from pathlib import Path

import numpy as np
from shapely.geometry import Point, shape

from . import DATI, regole, salti
from . import scouting as S
from .archivi import in_gradi, in_metri
from .portate import GIORNI_DURATA

log = logging.getLogger(__name__)

MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre")
CAMPI_GEOMETRIA = ("id", "tipo", "fiume", "nome", "presa", "restituzione", "tracciato", "salto_m", "lunghezza_m",
                   "area_km2", "nodi", "origine", "eccesso_m", "posizione", "sbarramento", "conferma", "confermato",
                   "salto_dtm_m", "salto_lordo_profilo_m", "opera", "chiave", "potenza_nota_kw", "stato", "fonte",
                   "licenza", "informativa")
EFFETTI_TESTO = {"esclude": "non idonea", "condiziona": "da verificare", "segnala": "da segnalare",
                 "non_disponibile": "dato non disponibile"}
# condizione per procedere e chi la verifica, per controllo (registro dei rischi)
CONDIZIONI = {
    "H1": ("Misurare il salto sul posto o con il profilo LiDAR (approfondimento con il DTM PST).", "progettista"),
    "H2": ("Misurare la portata (campagna di misure o stazione idrometrica sulla stessa asta) e rifare la curva di durata.",
           "progettista; Arpae o servizio idrografico regionale"),
    "H3": ("Verificare le concessioni di derivazione esistenti sul corso d'acqua presso l'ufficio regionale delle "
           "concessioni (catasto delle derivazioni).", "Regione – ufficio concessioni demaniali (in Emilia-Romagna Arpae SAC)"),
    "H4": ("Valutazione ERA del corpo idrico (Direttiva Derivazioni dell'Autorità di distretto): con stato elevato la "
           "derivazione è esclusa; con stato buono servono studi che dimostrino il non deterioramento.",
           "Autorità di bacino distrettuale; Regione"),
    "H5": ("Verificare le condizioni regionali per l'idroelettrico (distanze dalle derivazioni esistenti, opere di presa, "
           "tutele del piano paesaggistico regionale).", "Regione; Comune"),
    "H6": ("Valutazione di incidenza (VINCA) per i siti Natura 2000; nulla osta dell'Ente di gestione dell'area protetta "
           "e verifica della zonizzazione del piano del parco.", "Regione o Ente di gestione del sito; Ente parco"),
    "H7": ("Autorizzazione paesaggistica (D.Lgs. 42/2004 art. 146) e, nelle aree del PAI, studio di compatibilità "
           "idraulica o geologica.", "Soprintendenza e Comune; Autorità di bacino distrettuale"),
    "H8": ("Progettare l'opera di presa (preferibilmente senza nuova traversa o su una traversa esistente) e il passaggio "
           "per i pesci.", "progettista; Regione"),
    "H9": ("Concessione di derivazione (R.D. 1775/1933) e titolo per l'impianto (D.Lgs. 190/2024); per le grandi "
           "derivazioni procedura a evidenza pubblica.", "Regione"),
    "H10": ("Chiedere il preventivo di connessione al gestore di rete e verificare la capacità della cabina.",
            "gestore di rete (e-distribuzione o altro concessionario)"),
    "H11": ("Verificare l'accesso al cantiere e alla centrale (servitù, pista, ponti).", "progettista; Comune"),
}
RISCHI_FISSI = [
    {"controllo": "idrologia", "rischio": "portata stimata dal modello (EFAS o RiverATLAS), non misurata",
     "fonte": "EFAS v5 / RiverATLAS", "norma": "", "effetto": "segnala",
     "condizione": "Campagna di misure di portata di almeno un anno prima della domanda di concessione.",
     "chi": "progettista"},
    {"controllo": "deflusso ecologico", "rischio": "deflusso ecologico da confermare nel disciplinare di concessione",
     "fonte": "PTA Emilia-Romagna 2005 art. 54 o regola del 20 %", "norma": "D.Lgs. 152/2006 art. 95; DM 13/02/2017",
     "effetto": "segnala", "condizione": "Calcolo del deflusso ecologico secondo la regola regionale vigente (in "
     "Emilia-Romagna fattori M, Z, A, T da completare dalla DGR 2067/2015).", "chi": "Regione; Autorità di distretto"},
]


def scegli_turbina(salto_m: float | None, portata_m3s: float | None, turbine: list[dict] | None = None) -> dict:
    """Turbina dal diagramma salto–portata: quelle il cui campo d'impiego contiene (H, Q), ordinate per «centralità» in
    scala logaritmica (la prima è la scelta). Fuori da tutti i campi: la più vicina, con l'avviso."""
    turbine = turbine if turbine is not None else regole().get("turbina", [])
    if not salto_m or not portata_m3s or salto_m <= 0 or portata_m3s <= 0:
        return {"scelta": None, "alternative": [], "nota": "salto o portata non noti: turbina non scelta"}

    def scarto(t):
        def uno(v, a, b):
            la, lb, lv = math.log(a), math.log(b), math.log(v)
            if la <= lv <= lb:
                return abs(lv - (la + lb) / 2) / max(1e-9, (lb - la) / 2) - 1.0      # ≤ 0 dentro il campo
            return min(abs(lv - la), abs(lv - lb)) * 10
        return max(uno(salto_m, t["h_min_m"], t["h_max_m"]), uno(portata_m3s, t["q_min_m3s"], t["q_max_m3s"]))

    def dentro(t):
        return t["h_min_m"] <= salto_m <= t["h_max_m"] and t["q_min_m3s"] <= portata_m3s <= t["q_max_m3s"]

    ok = sorted([t for t in turbine if dentro(t)], key=scarto)
    voce = lambda t: {"id": t["id"], "nome": t["nome"], "campo": f"H {t['h_min_m']:g}–{t['h_max_m']:g} m, Q "  # noqa: E731
                      f"{t['q_min_m3s']:g}–{t['q_max_m3s']:g} m³/s", "nota": t.get("nota", "")}
    if ok:
        return {"scelta": voce(ok[0]), "alternative": [voce(t) for t in ok[1:]], "salto_m": round(salto_m, 2),
                "portata_m3s": round(portata_m3s, 4),
                "nota": "prima scelta dai campi d'impiego tipici (ESHA 2004, tab. 6.1; portate indicative): la scelta "
                        "definitiva la fa il costruttore sulla curva di durata",
                "fonte": "ESHA, Guide on How to Develop a Small Hydropower Plant (2004)"}
    vicina = min(turbine, key=scarto) if turbine else None
    return {"scelta": voce(vicina) if vicina else None, "alternative": [], "salto_m": round(salto_m, 2),
            "portata_m3s": round(portata_m3s, 4), "fuori_campo": True,
            "nota": "salto e portata fuori dai campi d'impiego tipici: indicata la turbina più vicina, da verificare"}


def _curva(q: dict | None, alt: dict, par: dict) -> list[dict]:
    if not q or not q.get("durata") or alt.get("q_progetto") is None:
        return []
    de = float((alt.get("de") or {}).get("annuo") or 0.0)
    qp = float(alt["q_progetto"])
    qmin = par["minimo_tecnico"] * qp
    out = []
    for g, v in zip(GIORNI_DURATA, q["durata"]):
        disp = max(0.0, float(v) - de)
        turb = 0.0 if disp < qmin else min(disp, qp)
        out.append({"giorni": g, "q_naturale": round(float(v), 4), "q_disponibile": round(disp, 4),
                    "q_turbinata": round(turb, 4)})
    return out


def _mesi(q: dict | None, alt: dict) -> list[dict]:
    de = (alt.get("de") or {}).get("mensile") or [None] * 12
    en = alt.get("energia_mensile_mwh") or [None] * 12
    men = (q or {}).get("mensili") or [None] * 12
    out = []
    for i in range(12):
        qn = men[i]
        out.append({"mese": MESI[i], "q_naturale": None if qn is None else round(float(qn), 4),
                    "de": None if de[i] is None else round(float(de[i]), 4),
                    "q_disponibile": None if qn is None or de[i] is None else round(max(0.0, float(qn) - float(de[i])), 4),
                    "energia_mwh": None if en[i] is None else round(float(en[i]), 2)})
    return out


def iter_amministrativo(alt: dict, regione: str | None) -> list[dict]:
    """Passi dell'iter secondo il regime e gli esiti dei controlli."""
    r = alt.get("regime") or {}
    ctrl = {c["id"]: c for c in alt.get("controlli") or []}
    rg = regole().get("regime", {})
    pc = alt.get("potenza_concessione_kw")
    passi = []
    if alt["tipo"] != "E":
        passi.append({"passo": "Concessione di derivazione d'acqua pubblica",
                      "norma": "R.D. 1775/1933 (artt. 6 e 7); in Emilia-Romagna R.R. 41/2001 e DGR 1793/2008"
                      if S._er(regione) else "R.D. 1775/1933 (artt. 6 e 7) e regolamento regionale",
                      "quando": f"sempre: {r.get('derivazione', 'piccola')} derivazione"
                      + (" (procedura a evidenza pubblica)" if r.get("derivazione") == "grande" else ""),
                      "chi": "Regione (in Emilia-Romagna Arpae, Struttura autorizzazioni e concessioni)"})
    passi.append({"passo": "Titolo abilitativo dell'impianto", "norma": "D.Lgs. 190/2024 come modificato dal D.Lgs. 178/2025",
                  "quando": r.get("titolo", "da definire"), "chi": "Comune (PAS) o Regione (AU)"})
    if pc is not None and pc > float(rg.get("via_verifica_kw", 100)):
        passi.append({"passo": "Verifica di assoggettabilità a VIA", "norma": "D.Lgs. 152/2006 art. 19 e allegato IV "
                      "(punto 2 lett. m); legge regionale (in Emilia-Romagna L.R. 4/2018)",
                      "quando": f"potenza nominale di concessione {pc:.0f} kW oltre {rg.get('via_verifica_kw', 100):g} kW "
                      "(soglia da verificare per i casi speciali)", "chi": "Regione"})
    if ctrl.get("H7", {}).get("letture", {}).get("norma") not in (None, "ok", "non_disponibile") or alt.get("tracciato"):
        passi.append({"passo": "Autorizzazione paesaggistica", "norma": "D.Lgs. 42/2004 art. 146 (fascia di 150 m dei corsi "
                      "d'acqua, art. 142 c. 1 lett. c)", "quando": "quasi sempre per le opere sul corso d'acqua",
                      "chi": "Comune con il parere della Soprintendenza"})
    if ctrl.get("H6", {}).get("letture", {}).get("norma") not in (None, "ok", "non_disponibile"):
        passi.append({"passo": "Valutazione di incidenza (VINCA) e nulla osta dell'area protetta",
                      "norma": "D.P.R. 357/1997 art. 5; L. 394/1991 art. 13", "quando": ctrl["H6"]["motivo"],
                      "chi": "Regione o Ente di gestione"})
    if alt["tipo"] in ("A", "B", "F"):
        passi.append({"passo": "Valutazione ERA (Esclusione, Repulsione, Attrazione)",
                      "norma": "Direttiva Derivazioni dell'Autorità di bacino distrettuale (CIP del 14/12/2017)",
                      "quando": ctrl.get("H4", {}).get("motivo", "sempre per una nuova derivazione"),
                      "chi": "Autorità di bacino distrettuale"})
        passi.append({"passo": "Deflusso ecologico nel disciplinare", "norma": "D.Lgs. 152/2006 art. 95; "
                      + ("PTA Emilia-Romagna 2005 art. 54" if S._er(regione) else "regola regionale"),
                      "quando": (alt.get("de") or {}).get("metodo", "da calcolare"), "chi": "Regione"})
    passi.append({"passo": "Connessione alla rete", "norma": "TICA (ARERA)", "quando": "preventivo del gestore di rete",
                  "chi": "gestore di rete"})
    passi.append({"passo": "Incentivo FER X", "norma": "D.M. FER X", "quando": r.get("fer_x", "da definire"), "chi": "GSE"})
    return passi


def registro_rischi(alt: dict, lettura: str) -> dict:
    """Registro dei rischi come l'Allegato 4 della fase 18: righe dei controlli che escludono, condizionano, segnalano o
    non hanno il dato, nelle due letture, più i rischi sempre presenti (idrologia, deflusso ecologico)."""
    per = {}
    for l in S.LETTURE:
        righe = []
        for c in alt.get("controlli") or []:
            e = c["letture"][l]
            if e == "ok":
                continue
            cond, chi = CONDIZIONI.get(c["id"], ("Verificare presso l'ente competente.", "ente competente"))
            righe.append({"controllo": c["id"], "rischio": f"{c['nome']}: {c['motivo']}", "fonte": c.get("fonte") or "",
                          "norma": "", "effetto": e, "effetto_testo": EFFETTI_TESTO.get(e, e), "condizione":
                          ("Condizione per procedere (se ammessa): " if e == "esclude" else "") + cond, "chi": chi})
        if alt["tipo"] in ("A", "B", "F"):
            righe += [{**r, "effetto_testo": EFFETTI_TESTO[r["effetto"]]} for r in RISCHI_FISSI]
        ordine = {"esclude": 0, "condiziona": 1, "non_disponibile": 2, "segnala": 3}
        righe.sort(key=lambda r: ordine.get(r["effetto"], 9))
        per[l] = righe
    return {"titolo": "Registro dei rischi", "introduzione": "Rischi dell'alternativa e condizioni per procedere, dai "
            "controlli dello scouting e dai dati usati. Primo controllo indicativo: non sostituisce i pareri degli enti.",
            "nessuno": "Nessun rischio trovato dai controlli automatici.", "lettura": lettura, "righe": per[lettura],
            "letture": per}


def approfondisci(alternativa: dict, parametri_: dict | None = None, archivi: Path | None = None, *,
                  dati_fv: Path | None = None, rete_elettrica: Callable | None = None, dtm_fine=None) -> dict:
    utente = dict(parametri_ or {})
    par = S.parametri(utente)
    archivi = Path(archivi or DATI)
    alt = {k: copy.deepcopy(v) for k, v in alternativa.items() if k in CAMPI_GEOMETRIA}
    if alt.get("tipo") not in S.TIPI or not alt.get("presa"):
        raise ValueError("alternativa non valida: servono almeno tipo (A–F) e presa")
    pts = [Point(alt[k]) for k in ("presa", "restituzione") if alt.get(k)]
    base = shape(alt["tracciato"]) if alt.get("tracciato") else pts[0]
    area = in_gradi(in_metri(base).buffer(500))
    rete_path, reg_rete = S.trova_rete(archivi, area, utente.get("regione"))
    regione = utente.get("regione") or reg_rete
    if dati_fv is None:
        fv = S.importa_fv()
        dati_fv = getattr(fv, "DATI", None) if fv else None
    ctx = S.Contesto(area, par, archivi, regione, rete_path, dati_fv, rete_elettrica)
    avvisi = ctx.avvisi
    # profilo
    prof = None
    if alt.get("nodi") and rete_path is not None and None not in alt["nodi"]:
        try:
            prof = salti.profilo(rete_path, int(alt["nodi"][0]), int(alt["nodi"][1]), dtm_fine=dtm_fine)
            if dtm_fine is not None and prof.get("fonte") != "rete" and alt["tipo"] == "B":
                alt["salto_rete_m"] = alt.get("salto_m")
                alt["salto_m"] = prof["salto_m"]
                avvisi.append(f"salto dal profilo con il DTM migliore ({prof['fonte']}): {prof['salto_m']:.1f} m")
        except Exception as e:   # noqa: BLE001
            log.exception("profilo non calcolato")
            avvisi.append(f"profilo non calcolato ({e.__class__.__name__}: {e})")
    elif alt["tipo"] in ("A", "B"):
        avvisi.append("profilo non disponibile: rete di drenaggio assente o nodi mancanti")
    S.valuta(alt, ctx)
    # portata alla presa (stessa di valuta, dalla cache)
    q = None
    if alt.get("q_media") is not None:
        nodo = ctx.rete.nodi.get(alt["nodi"][0]) if (ctx.rete is not None and alt.get("nodi")) else None
        lon, lat = (nodo["lon"], nodo["lat"]) if nodo else tuple(alt["presa"])
        q = ctx.portata(lon, lat, float(alt.get("area_km2") or (nodo or {}).get("area_km2") or 0))
    curva = _curva(q, alt, par)
    if alt.get("q_media") is not None and not curva:
        avvisi.append("curva di durata non disponibile (RiverATLAS ha solo la portata media): energia non calcolata")
    tur = scegli_turbina(alt.get("salto_m"), alt.get("q_progetto"))
    fonti, licenze = S._fonti(ctx)
    return {"versione": S.VERSIONE, "regione": regione, "lettura": par["lettura"], "parametri": par, "alternativa": alt,
            "profilo": prof, "curva_durata": curva, "mesi": _mesi(q, alt), "turbina": tur,
            "iter": iter_amministrativo(alt, regione), "registro_rischi": registro_rischi(alt, par["lettura"]),
            "avvisi": list(dict.fromkeys(avvisi)), "fonti": fonti, "licenze": licenze,
            "nota": "Primo controllo indicativo: non sostituisce il progetto, le misure di portata e i pareri degli enti."}


def aggiungi_comandi(sub) -> None:
    p = sub.add_parser("approfondisci", help="approfondimento di un'alternativa dello scouting (JSON)")
    p.add_argument("--alternativa", required=True, help="file JSON con un'alternativa dello scouting")
    p.add_argument("--regione", default=None)
    p.add_argument("--dtm-fine", default=None, help="raster, URL o «pst»")
    p.add_argument("--archivi", default=None)
    p.add_argument("--dati-fv", default=None)
    p.set_defaults(funzione=_comando)


def _comando(a) -> dict:
    import json  # noqa: PLC0415
    alt = json.loads(Path(a.alternativa).read_text(encoding="utf-8"))
    return approfondisci(alt, {"regione": a.regione} if a.regione else None, a.archivi, dati_fv=a.dati_fv,
                         dtm_fine=a.dtm_fine)


__all__ = ["approfondisci", "scegli_turbina", "iter_amministrativo", "registro_rischi", "np"]
